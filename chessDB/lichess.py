import berserk
from . import codec, enums
import chess.pgn
import io, re

class LichessBot:
    def __init__(self, token: str, study_id: str = None):
        self._session = berserk.TokenSession(token)
        self._client = berserk.Client(session=self._session)
        self._study_id = study_id

    def set_study(self, study_id: str) -> None:
        """
        Sets the bot's default study ID

        Args:
            study_id: The ID of the study.
        """
        self._study_id = study_id

    def upload_table(self, encoding_table: codec.EncodingTable, chapter_name: str | None = None) -> list[str]:
        """
        Uploads an encoding table to Lichess, optionally specifying a chapter name.

        Args:
            encoding_table: The encoded table of data to upload to Lichess.
            chapter_name: The chapter name. Defaults to the table's ID, which is a
                randomly generated hexadecimal token.

        Raises:
            OverflowError: If the table needs to be split across more than 64 chapters.

        Returns:
            A list of uploaded chapter IDs.
        """
        if chapter_name is None: chapter_name = encoding_table.id
        splits = encoding_table.get_game_bounds(50000, 2900) # split games by ~50kb pgn files or 2900 moves

        if len(splits) > 64: 
            raise OverflowError("Data is too large to fit inside a singular study")

        chapters = []
        split_number = 1

        for start_game, end_game in splits:
            link = self._upload_individual(
                encoding_table, 
                start_game, 
                end_game, 
                f"{chapter_name} (split: {split_number})"
            )
            chapters.append(link)
            split_number += 1

        return chapters

    def _delete_chapter(self, chapter_id: str, study_id: str = None) -> None:
        """
        Deletes a chapter using the specified chapter ID, optionally include a study ID or use the bot's internal study id.

        Args:
            chapter_id: The ID of the chapter to be deleted
            study_id: The ID of the study the chapter is in. Defaults to the bot's internal study ID.
        """
        study_id = study_id or self._study_id
        resp = self._session.delete(f"https://lichess.org/api/study/{study_id}/{chapter_id}")
        resp.raise_for_status()


    def _upload_individual(self, encoding_table: codec.EncodingTable, start: int, end: int, chapter_name: str) -> str:
        """
        Uploads the pgn of a set of games to Lichess. Start is exclusive unless less than 1. End is inclusive.

        Args:
            encoding_table: The table to grab the games from.
            start: Exclusive unless less than 1; the starting game (from the table) to include in the pgn.
            end: Inclusive; the ending game (from the table) to include in the pgn.
            chapter_name (str): The name of the chapter to upload.

        Raises:
            e: general berserk error, could be rate limit, could be a lot of other things.

        Returns:
            id of newly uploaded chapter or -1
        """
        comb_pgn = encoding_table.combined_pgn(start, end)

        try:
            links = self._client.studies.import_pgn(
                study_id=self._study_id,
                chapter_name=chapter_name,
                pgn=comb_pgn
            )
        except berserk.exceptions.ResponseError as e:
            raise e

        if links[0] == []:
            return "-1"
        
        return links[0]["id"]

    def parse_chapter(self, chapter_id: str, delete_chapter: bool = False) -> codec.EncodingTable:
        """
        Reads a Lichess chapter and outputs the corresponding EncodingTable.

        Args:
            chapter_id: The ID of the chapter to read
            delete_chapter: Whether to delete the chapter or not after reading it. Defaults to False.

        Returns:
            The table corresponding to the chapter.
        """
        pgn = self._client.studies.export_chapter(self._study_id, chapter_id)
        pgn_stream = io.StringIO(pgn)
        read_game = chess.pgn.read_game(pgn_stream)

        games = self._flatten_game_pgn(read_game)
        table = codec.EncodingTable(enums.CompressionType.UNDETERMINED)

        for i, move_path in enumerate(games):
            for move in move_path:
                table.push_move(move.uci())

            if i < len(games) - 1:
                table.push_game_end()

        if delete_chapter: self._delete_chapter(chapter_id)

        return table

    def parse_chapters(self, chapter_ids: list[str], delete_chapters: bool = False) -> codec.EncodingTable:
        """
        Reads a set of Lichess chapters and outputs the corresponding EncodingTable.

        Args:
            chapter_ids: The list of chapter IDs to read.
            delete_chapters: Whether to delete the chapters after reading or not. Defaults to False.

        Returns:
            The table corresponding to the chapter ids.
        """
        chapter_games = []

        for chapter_id in chapter_ids:
            pgn = self._client.studies.export_chapter(self._study_id, chapter_id)
            pgn_stream = io.StringIO(pgn)
            chapter_games.append(chess.pgn.read_game(pgn_stream))

        all_lines = self._flatten_game_pgns(chapter_games)
        table = codec.EncodingTable(enums.CompressionType.UNDETERMINED)
        
        for i, move_path in enumerate(all_lines):
            for move in move_path:
                table.push_move(move.uci())

            if i < len(all_lines) - 1:
                table.push_game_end()

        if delete_chapters:
            for chapter in chapter_ids:
                self._delete_chapter(chapter)

        return table


    def _flatten_game_pgns(self, games: list[chess.pgn.Game]) -> list[list[chess.Move]]:
        """
        Collect root-to-leaf move lines across multiple PGN game trees into one list.

        Args:
            games: PGN game trees to extract variation lines from.

        Returns:
            Combined list of move sequences, where each inner list is one line of
            ``chess.Move`` objects from a game's root to a leaf node.
        """
        total_lines = []

        for game in games:
            total_lines.extend(self._flatten_game_pgn(game))

        return total_lines

    def _flatten_game_pgn(self, game: chess.pgn.Game) -> list[list[chess.Move]]:
        """Collect every complete move sequence from the root to each leaf node.

        Uses an explicit stack to traverse ``game.variations`` in pre-order
        depth-first order without recursion limits.

        Args:
            game: Root or starting node of a ``python-chess`` PGN game tree.

        Returns:
            A list of move lists, where each inner list is one full variation
            path of ``chess.Move`` instances.
        """
        lines = []
        stack = [(game, [])]

        while stack:
            node, move_path = stack.pop()

            if not node.variations:
                lines.append(move_path)
                continue

            for child in reversed(node.variations):
                stack.append((child, move_path + [child.move]))

        return lines

    def list_personal_studies(self) -> list[dict[str, str | int]]:
        """
        Lists the personal studies of the user the bot is logged in as.

        Returns:
            A list of dictionaries featuring the name, id, updated time, and creation time of the user's studies.
        """
        username = self._client.account.get()["username"]
        studies = list(self._client.studies._r.get(f"api/study/by/{username}", fmt=berserk.formats.NDJSON))
        # this is equal to the v0.14.0 get_by_user endpoint
        return studies

    def get_chapters_from_study(self, study_id: str | None = None) -> list[dict[str,str]]:
        """
        Grabs and returns every chapter id and name from a study

        Args:
            study_id: the study_id to read from. Defaults to the bot's internal study ID.

        Returns:
            a list of dictionaries mapping the name and id of a chapter.
        """
        if study_id == None: study_id = self._study_id

        pgns = self._client.studies.export(study_id)
        #can be shorter when v0.14.0 releases with the parameters
        study_data = []

        for pgn in pgns:
            chapter_match = re.search(r'\[ChapterName "(.+?)"\]', pgn)
            site_match = re.search(r'\[ChapterURL "https://lichess\.org/study/[^/]+/([^"]+)"\]', pgn)
            
            if chapter_match and site_match:
                chapter_id = site_match.group(1)
                chapter_name = chapter_match.group(1)
                study_data.append({"id": chapter_id, "name": chapter_name})

        return study_data

    def get_estimated_payloads(self, study_id: str | None = None) -> dict[str, list[str]]:
        """
        Groups chapters in a study by their name. Uses ` (split: ` to determine whether the start of the name matches.

        Args:
            study_id: The study ID to analyze. Defaults to the bot's internal study ID.

        Returns:
            returns a dictionary mapping the payload names to their chapter IDs. 
        """
        study_data = self.get_chapters_from_study(study_id)

        found_names = set()
        grouped_chapters = {}

        for study_set in study_data:
            chapter_id = study_set["id"]
            chapter_name = study_set["name"]

            grouped_name = chapter_name.split(" (split: ", 1)[0]

            if grouped_name in found_names:
                grouped_chapters[grouped_name].append(chapter_id)
            else:
                grouped_chapters[grouped_name] = []
                grouped_chapters[grouped_name].append(chapter_id)
                found_names.add(grouped_name)

        return grouped_chapters