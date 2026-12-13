# Format Specification

## Overview

ChessDB represents binary data (`bytes`) using sequences of chess moves. Each encoded game contains header information followed by moves representing the encoded payload.

A single payload may span multiple games. Each game is identified by its header, allowing the decoder to reconstruct the original data in the correct order.

[To README](../../README.md)

## Game Structure

An encoded game consists of two main components:

1) **Header**: Contains information about the compression algorithm used and the game's position in the overall encoding sequence.
2) **Payload**: Contains the chess moves representing actual data.

The general structure is:

```
[Compression Type Header Move]
[Game Number Header Moves]
[Payload Moves]
```


## Header Encoding

The first header move identifies the compression algorithm used to encode the payload.

The mapping is defined in `header_info.py`, under `COMPRESSION_TO_HEADER_MOVE`.

| Compression Type | Header Move |
| :---: | :---: |
| BIT_PACKING | c2c4 |
| MIXED_RADIX | e2e4 |
| WEIGHTED_ARITHMETIC | d2d3 |


## Game Number

The game number is encoded using a sequence of header plies.

The number of plies used is configured through `GAME_NUMBER_SEQUENCE_PLIES` in `header_info.py`.

Game numbers are encoded least-significant ply first. The available legal moves determine the possible values at each position.

For example, with a simple decimal representation:

| Game Number | Representation |
| :---: | :---: |
| 0 | 000 |
| 1 | 100 |
| 2 | 200 |
| 12 | 21 |
| 123 | 321 |

Note: This is a simplified illustration. The actual encoding must account for the legal-move counts and mixed-radix behavior used by the implementation.


## Payload Encoding

After the header, the remaining moves represent the encoded data.

At each position, the encoder generates a list of legal moves and sorts them according to the ordering rules used by the class `BaseChessCodec`. Currently:

```py
def _get_legal_moves(self):
    # sort all legal moves by their string counterpart in san (like `e4`)
    sorted_moves = sorted(self._board.legal_moves, key=self._board.san)
    #return the uci value of the move (like e2e4)
    return [move.uci() for move in sorted_moves]
    #this may seem counter-intuitive but i found that it compresses data better than just sorting by uci
```

It is **imparative** that the encoder and decoder use the same implementation of this function as the ordering of moves needs to be deterministic. If the ordering of moves is not deterministic, you can easily generate multiple different games representing the same data. Additionally, it would be impossible to decode because there is no set way to determine which indxe was meant for the move.

The selected move's index represents a value in the encoded data.

The exact interpretation depends on the selected compression mode:

* **BIT_PACKING**: Move indices represent groups of bits.

* **MIXED_RADIX**: Move selections represent digits using position-dependent radices.

* **WEIGHTED_ARITHMETIC**: Move selections use mobility-based weighting.

See [Compression Modes](compression-modes.md) for the algorithm-specific details.


## Input Preprocessing

Before encoding, chessDB prepends a 0x01 byte to the input.

This prevents leading zero bits from being lost when the data is interpreted numerically.

After decoding, this byte is removed to recover the original input.


## Game Boundaries

An encoded payload may span multiple games. A new game is started when the current game reaches a terminal chess position or the maximum supported move count.

When a game ends or reaches the maximum supported move count, encoding continues in a new game with a new header.

Each game contains its own compression and game-number header, allowing the decoder to identify and reorder games during reconstruction.

## Reconstruction

To reconstruct the original payload:

* Identify the compression type from the game header.

* Decode the game number.

* Decode the payload moves using the selected compression mode.

* Combine the decoded data from all games in the correct order (by game number).

* Remove the leading 0x01 byte.

The result is the original bytes object.