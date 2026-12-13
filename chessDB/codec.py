import chess, chess.pgn
import bisect
from datetime import date
from .enums import CompressionType
from . import header_info
import secrets
from itertools import groupby
import math

DEFAULT_FEN_NOTATION = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
STARTING_BYTE_SENTINEL = b"\x01"

class EncodingTable:
    def __init__(self, compression_type: CompressionType, game_end_sentinel: str = "GEnd"):
        self.moves = []
        self.game_count = 1
        self.game_end_sentinel = game_end_sentinel
        self.id = secrets.token_hex(8)
        self._game_indexes = []
        # this is technically "1-indexed" really it just labels the end of each game

        self.compression_type = compression_type

    def push_move(self, move: str) -> None:
        self.moves.append(move)

    def push_game_end(self) -> None:
        self.moves.append(self.game_end_sentinel)
        self.game_count += 1
        self._game_indexes.append(len(self.moves))

    def get_raw_moves(self) -> list[str]:
        return self.moves

    def _make_nice_pgn(self, board: chess.Board, game_number: int) -> str:
        """
        Makes the pgn of the game provided with set pgn headers.

        Args:
            board: The game board to get moves from.
            game_number: The game number.

        Returns:
            The pgn of the uploaded game.
        """
        game = chess.pgn.Game.from_board(board)
        game.headers["Event"] = f"Chess-Steganography {self.id}"
        game.headers["Site"] = "https://github.com/maxgamertyper/chessDB"
        game.headers["Date"] = date.today().strftime("%Y.%m.%d")
        game.headers["Round"] = game_number
        game.headers["White"] = "Hermes"
        game.headers["Black"] = "Sphinx"
        return str(game)

    def to_pgns(self) -> list[str]:
        """
        Split the internal moves by game and return as a list of pgns.

        Returns:
            a list of pgns representing each game in the move set.
        """
        board = chess.Board()
        game_pgns = []

        for move in self.moves:
            if move==self.game_end_sentinel:
                game_pgns.append(self._make_nice_pgn(board, len(game_pgns)))
                board.reset()
                continue
            board.push_uci(move)

        if board.move_stack:
            game_pgns.append(self._make_nice_pgn(board, len(game_pgns)))

        return game_pgns

    def _get_starting_pgn_length(self) -> int:
        """
        Calculates the byte-length of a pgn; Used to split games for Lichess uploads

        Returns:
            The length of the pgn in terms of bytes
        """
        empty_table = EncodingTable(self.compression_type,self.game_end_sentinel)
        pgn = empty_table.combined_pgn()

        return len(pgn.encode("utf-8"))

    def get_game_bounds(self, size: int, nodes: int) -> list[tuple[int, int]]:
        """
        Calculates how the games in self.moves should be split using pgn size and node count.

        Args:
            size: The maximum size of the pgn in terms of bytes.
            nodes: The maximum number of nodes to be included in the pgn.

        Returns:
            a list of tuples representing a starting and ending game to split the pgn into following the given parameter rules.
        """
        overhead = 6
        base = self._get_starting_pgn_length()
        bounds = []
        split_start = 1
        split_bytes, split_moves = base, 0
        game_number, game_bytes, game_moves = 1, 0, 0

        def close_game() -> None:
            nonlocal split_start, split_bytes, split_moves
            if (split_bytes + game_bytes > size or split_moves + game_moves > nodes) and split_start < game_number:
                bounds.append((split_start, game_number - 1))
                split_start = game_number
                split_bytes, split_moves = base, 0
            split_bytes += game_bytes
            split_moves += game_moves

        for move in self.moves:
            if move == self.game_end_sentinel:
                close_game()
                game_number += 1
                game_bytes = game_moves = 0
                continue
            game_moves += 1
            game_bytes += len(move.encode("utf-8")) + overhead

        close_game()
        bounds.append((split_start, game_number))
        return bounds

    def combined_pgn(self, first_game: int = -1, last_game: int = math.inf) -> str:
        """
        Returns a pgn of the games from first_game (exclusive unless less than 1) and last_game (inclusive). 
        To include multiple games into one pgn, they are represented as variations.

        Args:
            first_game: exclusive unless less than 1. The game before analysis into the pgn. Defaults to -1.
            last_game (int, optional): _description_. Defaults to math.inf.

        Returns:
            The pgn of the combined games.
        """
        master_game = chess.pgn.Game()
        board = chess.Board()

        master_game.headers["Event"] = f"Chess-Stenography {self.id}"
        master_game.headers["Site"] = "https://github.com/maxgamertyper/chessDB"
        master_game.headers["Date"] = date.today().strftime("%Y.%m.%d")
        master_game.headers["Round"] = 0
        master_game.headers["White"] = "Hermes"
        master_game.headers["Black"] = "Sphinx"

        def flush_board():
            if not board.move_stack:
                return
            node = master_game
            for stack_move in board.move_stack:
                if node.has_variation(stack_move):
                    node = node.variation(stack_move)
                else:
                    node = node.add_variation(stack_move)
            board.reset()

        start = self._game_indexes[first_game - 2] if first_game > 1 else 0
        game_number = first_game

        for i in range(start,len(self.moves)):
            move = self.moves[i]
            if move == self.game_end_sentinel:
                flush_board()
                game_number += 1
                if game_number > last_game:
                    break
                continue
            board.push_uci(move)

        flush_board()

        return str(master_game)

    def split_games(self) -> list[list[str]]:
        """
        Splits the table's moves by the game end sentinel and returns each game as a list of moves.

        Returns:
            a list of each game as a list of moves.
        """
        games = [
            list(group)
            for is_sentinel, group in groupby(
                self.moves, key=lambda m: m == self.game_end_sentinel
            )
            if not is_sentinel
        ]
        return games


    def __len__(self):
        return len(self.moves)

    def __str__(self):
        return (
                f"[EncodingTable -> Sentinel: {self.game_end_sentinel}"
                f"; Type: {self.compression_type.name}"
                f"; Games: {self.game_count}"
                f"; Moves: {len(self.moves)}; {self.moves}"
            )


class BaseChessCodec:
    def __init__(self, fen: str = DEFAULT_FEN_NOTATION):
        self._board = chess.Board(fen)

    def _get_legal_moves(self):
        # this must be deterministic and the same in both the decoder and encoder.
        sorted_moves = sorted(self._board.legal_moves, key=self._board.san)
        # sorts legal moves by their san representation then returns their uci counterpart
        return [move.uci() for move in sorted_moves]

    def _get_next_move(self):
        return self._move_queue.pop(0)
    
    def _count_legal_moves(self):
        return self._board.legal_moves.count()

    def _build_weighted_table(
            self, legal_moves: list[str]
        ) -> tuple[list[tuple[str, int, int, int]], int]:
        """
        Generates a weighted table using the available legal moves.
        Used for CompressionType.WEIGHTED_ARITHMETIC.

        Calculates the weight of each move by counting the legal moves
        available after making that move. Appends each move, its start,
        end, and weight to the table.

        Args:
            legal_moves: A list of UCI move strings that are legal
                in the current board state.

        Returns:
            A tuple containing the weighted table and the total
            weight calculated for the current move set.
        """
        weighted_table = []
        total_weight = 0

        for move in legal_moves:
            self._board.push_uci(move)
            weight = max(1, self._count_legal_moves())
            self._board.pop()

            start = total_weight
            total_weight += weight
            weighted_table.append((move, start, total_weight, weight))

        return weighted_table, total_weight


class ChessEncoder(BaseChessCodec):
    def __init__(self, data: bytes, compression_type: CompressionType = CompressionType.MIXED_RADIX, include_metadata: bool = True, fen: str = DEFAULT_FEN_NOTATION):
        self._board = chess.Board(fen)
        self._encode_data = STARTING_BYTE_SENTINEL + data
        self._include_metadata = include_metadata

        self._bit_buffer = 0
        self._data_head = 0
        self._bits_in_buffer = 0
        self._bytes_in_array = len(self._encode_data)

        if compression_type == CompressionType.UNDETERMINED:
            compression_type = CompressionType.MIXED_RADIX # the middle ground for speed and compressibility
        self._compression_type = compression_type
        #used for radix_mixed and weighted_average
        self._remaining_quotient = int.from_bytes(self._encode_data, "big")
        self._finished = False

        super().__init__(fen)

    def _get_next_data_byte(self) -> int:
        """returns the next byte inside of the data"""
        byte_data = self._encode_data[self._data_head]
        self._data_head += 1
        self._bytes_in_array -= 1
        return byte_data

    def _get_next_bits(self, bits: int) -> int:
        """returns the next N bits inside of the data and adds them to a buffer if need be"""
        while self._bits_in_buffer < bits:
            if self._bytes_in_array > 0:
                next_byte = self._get_next_data_byte() & 0xFF
                self._bit_buffer |= next_byte << self._bits_in_buffer
                self._bits_in_buffer += 8
            else:
                self._bits_in_buffer = bits

        mask = (1 << bits) - 1
        output_int = self._bit_buffer & mask

        self._bit_buffer >>= bits
        self._bits_in_buffer -= bits

        return output_int

    def _get_next_move(self) -> str:
        """
        The calculation function for which move should be used while data is still left to be encoded.
        Uses the encoder's compression type to determine how to encode the next move.

        Returns:
            The move to use in UCI format.
        """
        legal_moves = self._get_legal_moves()

        if self._compression_type == CompressionType.BIT_PACKING:
            usable_bits = self._count_legal_moves().bit_length() - 1
            if usable_bits == 0:
                return legal_moves[0]
        
            eaten_bits = self._get_next_bits(usable_bits)
            return legal_moves[eaten_bits]
        
        elif self._compression_type == CompressionType.MIXED_RADIX:
            options = self._count_legal_moves()
            move_index = self._remaining_quotient % options
            self._remaining_quotient //= options

            return legal_moves[move_index]

        elif self._compression_type == CompressionType.WEIGHTED_ARITHMETIC:

            if self._remaining_quotient < self._count_legal_moves():
                move = legal_moves[self._remaining_quotient]
                self._remaining_quotient = 0
                self._finished = True
                return move

            weighted_table, total_weight = self._build_weighted_table(legal_moves)

            new_quotient, mod = divmod(self._remaining_quotient, total_weight)
            tuple_index = bisect.bisect_right(weighted_table, mod,
                    key= lambda move_tuple: move_tuple[1] + move_tuple[3])
            move, start, _, weight = weighted_table[tuple_index]

            self._remaining_quotient = new_quotient * weight + (mod - start)
            return move

    def _add_metadata_to_board(self, game_number: int, table: EncodingTable) -> None:
        """
        calculates and adds the metadata to the table for when a new game is created.

        Args:
            game_number: The current game number.
            table: The encoding table to add the moves to. 
        """
        compression_move = header_info.COMPRESSION_TO_HEADER_MOVE[self._compression_type]
        self._board.push_uci(compression_move)
        table.push_move(compression_move)

        #game number
        seq = game_number - 1
        for _ in range(header_info.GAME_NUMBER_SEQUENCE_PLIES):
            legal_moves = self._get_legal_moves() 
            seq, move_index = divmod(seq, len(legal_moves))
            move = legal_moves[move_index]
            self._board.push_uci(move)
            table.push_move(move)

    def _has_more_data(self) -> bool:
        """Uses the compression type to determine if there is more data that needs to be encoded"""
        if self._compression_type == CompressionType.BIT_PACKING:
            return self._bytes_in_array > 0 or self._bits_in_buffer > 0
        elif self._compression_type == CompressionType.MIXED_RADIX:
            return self._remaining_quotient > 0
        elif self._compression_type == CompressionType.WEIGHTED_ARITHMETIC:
            return not self._finished
        return False

    def calculate_encoding(self) -> EncodingTable:
        """
        Uses the specified data and compression type to encode the data into chess moves.

        Returns:
            The EncodingTable corresponding to the data inputted at initialization.
        """
        table = EncodingTable(self._compression_type)
        game_number = 1
        move_count = 1 + header_info.GAME_NUMBER_SEQUENCE_PLIES
        self._add_metadata_to_board(1, table)

        while self._has_more_data():
            uci_move = self._get_next_move()
            self._board.push_uci(uci_move)
            table.push_move(uci_move)
            move_count += 1 

            if (self._board.is_game_over(claim_draw = True) == True or move_count == 600):
                table.push_game_end()
                self._board.reset()
                game_number += 1
                move_count = 0
                if self._has_more_data():
                    self._add_metadata_to_board(game_number, table)
                    move_count += 1 + header_info.GAME_NUMBER_SEQUENCE_PLIES

        return table


class ChessDecoder(BaseChessCodec):
    def __init__(self, table: EncodingTable, fen: str = DEFAULT_FEN_NOTATION):
        self._encoded_table = table
        self._move_queue = []

        self._bit_buffer = 0
        self._bits_in_buffer = 0

        self._compression_type = table.compression_type
        self._running_total = 0
        self._radix_base = 1

        self._weighted_history = []

        super().__init__(fen)

    def _decode_next_move(self) -> None:
        """similar to ChessEncoder's _get_next_move(), decodes the move based on current state and compression type"""
        table_move = self._get_next_move()

        if table_move == self._encoded_table.game_end_sentinel:
            self._board.reset()
            self._skip_game_header()
            return

        legal_moves = self._get_legal_moves()
        move_index = legal_moves.index(table_move)

        if self._compression_type == CompressionType.BIT_PACKING:
            bit_count = self._count_legal_moves().bit_length() - 1

            if bit_count > 0:
                self._bit_buffer |= (move_index & ((1 << bit_count) - 1)) << self._bits_in_buffer
                self._bits_in_buffer += bit_count
            #this is then calculated in the main method to pull out bytes

        elif self._compression_type == CompressionType.MIXED_RADIX:
            legal_options = self._count_legal_moves()
            self._running_total += move_index * self._radix_base
            self._radix_base *= legal_options

        elif self._compression_type == CompressionType.WEIGHTED_ARITHMETIC:
            
            if len(self._move_queue) == 1:
                self._running_total = move_index
            else:
                weighted_table, total_weight = self._build_weighted_table(legal_moves)
                _, start, _, weight = weighted_table[move_index]
                self._weighted_history.append((start, weight, total_weight))

        self._board.push_uci(table_move)

    def _pull_byte_from_buffer(self) -> int:
        """Pulls a byte from the buffer and shifts the bit buffer accordingly"""
        byte_out = self._bit_buffer & 0xFF
        self._bit_buffer >>= 8
        self._bits_in_buffer -= 8
        return byte_out

    def _decode_metadata(self) -> None:
        """
        Validates and organizes the encoded games before decoding.

        Extracts the sequence number from each game's metadata and uses it
        to reorder the games into their original sequence. Raises a ValueError
        if duplicate or missing sequence numbers are found.

        Builds the move queue by appending the moves from each game in order,
        followed by the game-end sentinel. Games containing only header
        information are skipped.

        Raises:
            ValueError: If duplicate or missing game sequence numbers are found.
        """
        games = self._encoded_table.split_games()
        ordered_games = {}

        for game in games:
            game_moves = list(game)
            game_number = self._decode_game_meta(game)
            if game_number in ordered_games:
                raise ValueError(f"Duplicate game sequence number found: {game_number}")

            ordered_games[game_number] = game_moves

        expected_numbers = set(range(1, len(games) + 1))
        if set(ordered_games.keys()) != expected_numbers:
            missing = sorted(expected_numbers - set(ordered_games.keys()))
            raise ValueError(f"Missing game(s) in sequence: {missing}")

        sentinel = self._encoded_table.game_end_sentinel
        self._move_queue = []

        header_len = 1 + header_info.GAME_NUMBER_SEQUENCE_PLIES

        for game_num in sorted(ordered_games.keys()):
            moves = ordered_games[game_num]
            if len(moves) <= header_len:
                continue
            self._move_queue.extend(moves)
            self._move_queue.append(sentinel)

    def _skip_game_header(self) -> None:
        """Removes the next X moves from the move queue where X is 1 + GAME_NUMBER_SEQUENCE_PLIES"""
        if len(self._move_queue) == 0: return
        for _ in range(1 + header_info.GAME_NUMBER_SEQUENCE_PLIES):
            header_move = self._move_queue.pop(0)
            self._board.push_uci(header_move)

    def _decode_game_meta(self, game: list[str]) -> int:
        """
        Takes a list of moves in UCI (a game) and decodes the metadata: 
        ensuring encoding type match and calculating the game number. 

        Args:
            game: a list of UCI moves creating a valid chess game.

        Raises:
            ValueError: Raised if the compression move is not found.
            Also raised if the compression type does not match the 
            previously established compression type.

        Returns:
            the game number
        """
        
        self._board.reset()
        game_number = 0

        #first ply
        w1_move = game.pop(0)
        if w1_move not in header_info.HEADER_MOVE_TO_COMPRESSION:
            raise ValueError(f"Unrecognized compression header move: {w1_move}")

        compression_type = header_info.HEADER_MOVE_TO_COMPRESSION[w1_move]
        if self._compression_type == CompressionType.UNDETERMINED:
            self._compression_type = compression_type
        elif compression_type != self._compression_type:
            raise ValueError(
                f"Compression type mismatch: got {compression_type.name}, "
                f"expected {self._compression_type.name}"
            )

        self._board.push_uci(w1_move)
        radix = 1

        for _ in range(header_info.GAME_NUMBER_SEQUENCE_PLIES):
            move = game.pop(0)
            legal_moves = self._get_legal_moves()
            move_index = legal_moves.index(move)
            self._board.push_uci(move)
            
            game_number += move_index * radix
            radix *= len(legal_moves)

        self._board.reset()
        return game_number+1

    def decode_data(self) -> bytes:
        """
        Decodes the inputted table at initialization.

        Goes through the move table and re-orders it into game number order.
        Then decodes the data move by move checking if more data is available.

        Returns:
            the bytes object representing *hopefully* the initial input from the encoded data.
        """
        self._running_total = 0
        self._radix_base = 1
        self._weighted_history = []
        self._decode_metadata()
        self._skip_game_header()
        ba = bytearray()

        while len(self._move_queue) > 0:
            self._decode_next_move()

            if self._compression_type == CompressionType.BIT_PACKING:
                while self._bits_in_buffer >= 8:
                    ba.append(self._pull_byte_from_buffer())

        if self._compression_type == CompressionType.WEIGHTED_ARITHMETIC:
            for start, weight, total_weight in reversed(self._weighted_history):
                new_q, offset = divmod(self._running_total, weight)
                self._running_total = new_q * total_weight + start + offset

        if self._compression_type == CompressionType.MIXED_RADIX or self._compression_type == CompressionType.WEIGHTED_ARITHMETIC:
            byte_len = (self._running_total.bit_length() + 7) // 8
            ba = bytearray(self._running_total.to_bytes(byte_len, byteorder="big"))

        restored = bytearray(ba[1:])

        return bytes(restored)