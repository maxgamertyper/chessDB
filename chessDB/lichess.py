import berserk
from . import codec, enums
import chess.pgn
import io, re

class LichessBot:
    def __init__(self, token: str, studyID: str = None):
        self._session = berserk.TokenSession(token)
        self._client = berserk.Client(session=self._session)
        self._study_id = studyID

    def set_study(self, studyId: str) -> None:
        """
        Sets the bot's default study ID

        Args:
            study_id: The ID of the study.
        """
        self._study_id = studyId

    def upload_table(self, encodingTable: codec.EncodingTable, chapter_name: str | None = None) -> list[str]:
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
        if chapter_name == None: chapter_name = encodingTable.id
        splits = encodingTable.get_game_bounds(50000, 2900) # split games by ~50kb pgn files or 2900 moves

        if len(splits) > 64: 
            raise OverflowError("Data is too large to fit inside a singular study")

        chapters = []
        split_number = 1

        for start_game, end_game in splits:
            link = self._upload_individual(
                encodingTable, 
                start_game, 
                end_game, 
                f"{chapter_name} (split: {split_number})"
            )
            chapters.append(link)
            split_number += 1

        return chapters

    def _delete_chapter(self, chapter_id: str, study_id: str = None):
        study_id = study_id or self._study_id
        resp = self._session.delete(f"https://lichess.org/api/study/{study_id}/{chapter_id}")
        resp.raise_for_status()


    def _upload_individual(self, encodingTable, start, end, chapter_name):
        comb_pgn = encodingTable.combined_pgn(start, end)

        try:
            links = self._client.studies.import_pgn(
                study_id=self._study_id,
                chapter_name=chapter_name,
                pgn=comb_pgn
            )
        except berserk.exceptions.ResponseError as e:
            raise e

        if links[0] == []:
            return -1
        
        return links[0]["id"]

    def parse_chapter(self, chapter_id: str, delete_chapter: bool = False):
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

    def parse_chapters(self, chapter_ids, delete_chapters: bool = False):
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


    def _flatten_game_pgns(self, games):
        total_lines = []

        for game in games:
            total_lines.extend(self._flatten_game_pgn(game))

        return total_lines

    def _flatten_game_pgn(self, game: chess.pgn.Game) -> list[list[chess.Move]]:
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

    def list_personal_studies(self):
        username = self._client.account.get()["username"]
        studies = list(self._client.studies._r.get(f"api/study/by/{username}", fmt=berserk.formats.NDJSON))
        # this is equal to the v0.14.0 get_by_user endpoint
        return studies

    def get_chapters_from_study(self, studyId: str = None):
        if studyId == None: studyId = self._study_id

        pgns = self._client.studies.export(studyId)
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

    def get_estimated_payloads(self, studyID: str = None):
        study_data = self.get_chapters_from_study(studyID)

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