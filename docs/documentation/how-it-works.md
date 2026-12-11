# How It Works

ChessDB stores data (`bytes`) as chess moves by either packing bits into the chess moves or adding to a running counter until the counter is equal to the input `bytes` object

## Encoding

When a `bytes` object is encoded, chessDB:

1) Preprends a `0x01` byte to the object to avoid losing any starting 0 bits
2) Uses the set encoding type (`MIXED_RADIX`, `BIT_PACKING`, or `WEIGHTED_ARITHMETIC`) to determine board state and needed variables
3) Prepares a board and calculates the header ply according to `header_info.py -> GAME_NUMBER_SEQUENCE_PLIES`
4) Loops through the possible moves taking as many bits as it can (`BIT_PACKING`) or multiplying up to the input data without going over (`MIXED_RADIX` and `WEIGHTED_ARITHMETIC`)
5) Once a game is determined to have ended either by checking the chess baord or exceeding the maximum lichess move count (300), it starts a new game, jumping back to step 3.
6) Once the entire `bytes` object is represented, it stops encoding and returns the data as an `EncodingTable` which provides a list of moves and game end markers as to be easily parsable by extrenal utilities

## Decoding

Decoding is very similar to the reverse of encoding:

1) Decoding loops over the moves inside of the `EncodingTable` and uses the `CompressionType` either specified or verified by the game header moves.
2) For each move, the decoder checks if its the end of the game; if so, it takes the read data and adds it to either the running total, decoded bytes object, or a `weighted_history` variable.
3) It reads the header moves of each game to determine its position in the move queue and how it should be added to the total amount of data before finally reading the data within the game.
4) Once all games are read and the final `bytes` object is decided, it removes the starting `0x01` byte and returns the `bytes` object

## Example

For the text `b"HI"` using the encoding `BIT_PACKING` and with `GAME_NUMBER_SEQUENCE_PLIES` set to 3:

`b"HI"` as a list of bytes is (in utf-8): `0b01001000 0b01001001` or `0x48 0x49`


### Encoding

First, we check `header_info.py` for the compression table map. In the `COMPRESSION_TO_HEADER_MOVE` dictionary, we see the line `CompressionType.BIT_PACKING: "c2c4"`

thus our first move is `c2c4`