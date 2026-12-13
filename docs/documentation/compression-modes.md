# Compression Modes

ChessDB supports three different modes for encoding data into chess moves. Each mode uses a different approach to represent the input data using the available legal moves on the board.

[To README](../../README.md)

## BIT_PACKING

`CompressionType.BIT_PACKING` encodes data by extracting groups of bits and using them as indices into the sorted legal-move list.

The number of legal moves determines how many bits can be extracted at each position. This means that some moves are unreachable and most of the time 4 bits are extracted.

For example, if a position has 21 moves available:
* The largest power of 2 that does not exceed 21 is 16 (\(2^4\)). Therefore, four bits can be consumed, representing values from 0b0000 through `0b1111`.
* 16 possible indices means 4 bits can be encoded `0b0000 - 0b1111`
* The next 4 bits of data determine which move in the set of legal moves is selected.

This process repeats for each position until all input data has been encoded.

see [format-spec.md](format-spec.md) and [how-it-works.md](how-it-works.md) for more specific information


### Example

#### Quick Overview

**This information applies to all following examples**

All following examples will follow the constants set as such: `encoding_bytes = b"HI"` and `GAME_NUMBER_SEQUENCE_PLIES = 3`.

`b"HI"` represented in binary is 

```text
0b01001000 0b01001001
Or, in hex:
0x48 0x49
```

ChessDB prepends `0x01`, giving us:

```text
00000001 01001000 01001001
Or, in hex:
0x01 0x48 0x49
```

#### Encoding

**1. Determine the compression mode**

First, we check `header_info.py` for the compression-to-header mapping.

In the `COMPRESSION_TO_HEADER_MOVE` dictionary, we find:

```python
CompressionType.BIT_PACKING: "c2c4"
```

Therefore, the first move is `c2c4`.

**2. Encode the game number**

Since this is the first game, its game number is `1`. The encoder represents this using the first legal move three times, following the game's header encoding rules. 
The encoder subtracts one from the game count to make the encoding zero-based.

In this example, the resulting header moves are:

```python
['c2c4', 'b8a6', 'b1a3', 'a6b4']
```

The first move identifies the compression mode, while the following three moves encode the game number.


**3. Encode the payload**

After the header, the remaining moves represent the actual input data.

At each position, the encoder counts the available legal moves and determines how many bits can safely be consumed.

For example, the initial position *after header moves* has 21 legal moves.

Since 21 is less than 32, five bits could represent values that exceed the available move indices. However, four bits can represent values from 0 through 15, all of which are valid indices.

Therefore, the encoder consumes four bits.

Bits are consumed least-significant-bit first (LSB-first). For example, the first four bits consumed from the input are `0001`.

This represents the value `1`, so the encoder selects the legal move at index `1`.

The same process repeats for the remaining data. As the board changes, the number of available legal moves changes as well, which can affect how many bits are consumed per move.

The resulting sequence for this example is:

```python
[
    'c2c4', 'b8a6', 'b1a3', 'a6b4',
    'a3b5', 'b4a6', 'd1a4',
    'g8h6', 'a4a3', 'h6g4'
]
```

| Legal Moves | Bits Extracted | Value | Move Played |
| :---: | :---: | :---: | :---: |
| 21 | 4 | `0b0001` or `0x1` | a3b5 |
| 24 | 4 | `0b0000` or `0x0` | b4a6 |
| 27 | 4 | `0b1000` or `0x8` | d1a4 |
| 19 | 4 | `0b0100` or `0x4` | g8h6 |
| 31 | 4 | `0b1001` or `0x9` | a4a3 |
| 19 | 4 | `0b0100` or `0x4` | h6g4 |


These moves are stored in `EncodingTable.moves`.

## MIXED_RADIX

MIXED_RADIX represents the input data as a numerical value and encodes it using the available legal moves at each position.

Each position has a different number of possible moves, meaning each position can have a different radix.

The encoder selects moves to represent the input value without exceeding it. The decoder uses the selected moves and their corresponding radices to reconstruct the original value.

Unlike BIT_PACKING, this mode does not extract a fixed number of bits at each position.

> Note: MIXED_RADIX is used as the default encoding type if unspecified as it provides a good balance between speed and size.


### Example

For the base information, see [Quick Overview](#quick-overview)

**1. Determine the compression mode**

First, we check `header_info.py` for the compression-to-header mapping.

In the `COMPRESSION_TO_HEADER_MOVE` dictionary, we find:

```python
CompressionType.MIXED_RADIX: "e2e4"
```

Therefore, the first move is `e2e4`.

**2. Encode the game number**

Since this is the first game, its game number is `0`. The encoder represents this using the first legal move three times, following the game's header encoding rules.

In this example, the resulting header moves are:

```python
['e2e4', 'b8a6', 'f1b5', 'a6b4']
```

The first move identifies the compression mode, while the following three moves encode the game number.


**3. Encode the payload**

After the header, the remaining moves represent the actual input data.

At each position, the encoder counts the available legal moves to determine the current radix.

> In terms of decimal, the number representing `0x014849` is `84041`

For example, the initial position *after header moves* has 33 legal moves.

As a result, the radix for the current move is 33.

Therefore, the encoder does a modulo onto the remaining quotient to find the move index.

```py
move_index = remaining_quotient % 33
# giving 23
remaining_quotient //= 33
# giving 2546
```

This practically creates the digit for the current radix.

The same process repeats for the remaining data. As the board changes, the number of available legal moves changes as well, which changes the radix in each move.

The resulting sequence for this example is:

```python
[
    'e2e4', 'b8a6', 'f1b5', 'a6b4', 
    'c2c4', 'f7f5', 'a2a4', 'b4c2'
]
```

| Legal Moves | Move index (mod) | Remaining Quotient (division) | Move Played |
| :---: | :---: | :---: | :---: |
| 33 | `23` | `2546` | c2c4 |
| 22 | `16` | `115` | f7f5 |
| 32 | `19` | `3` | a2a4 |
| 23 | `3` | `0` | b4c2 |

These moves are stored in `EncodingTable.moves`.



## WEIGHTED_ARITHMETIC

WEIGHTED_ARITHMETIC represents input data as a numerical value, using weighted intervals to determine which chess moves encode that value.

Unlike MIXED_RADIX, where each legal move contributes to a position-dependent numerical representation, this mode assigns different weights to individual legal moves.

The encoding process works as follows:

1) Generate the sorted list of legal moves.

2) Calculate a weight for each move and build a cumulative weighted table.

3) Divide the remaining numerical value by the total weight to obtain a quotient and remainder.

4) Use the remainder to identify which move's weighted interval contains it.

5) Update the remaining value using the quotient and selected move's weight.

6) Repeat until the remaining value can be represented directly by a legal-move index.

The selected move therefore influences how the remaining data is represented at subsequent positions.

This approach allows the encoding process to account for differences in board mobility when assigning numerical values to moves.


### Example

For the base information, see [Quick Overview](#quick-overview)

**1. Determine the compression mode**

First, we check `header_info.py` for the compression-to-header mapping.

In the `COMPRESSION_TO_HEADER_MOVE` dictionary, we find:

```python
CompressionType.WEIGHTED_ARITHMETIC: "d2d3"
```

Therefore, the first move is `d2d3`.

**2. Encode the game number**

Since this is the first game, its game number is `0`. The encoder represents this using the first legal move three times, following the game's header encoding rules.

In this example, the resulting header moves are:

```python
['d2d3', 'b8a6', 'c1d2', 'a6b4']
```

The first move identifies the compression mode, while the following three moves encode the game number.


**3. Encode the payload**

After the header, the remaining moves represent the actual input data.

At each position, the encoder builds a weighted table using the available legal moves. Each move is assigned a weight based on the resulting board's mobility, allowing the encoder to account for future encoding possibilities.

> In terms of decimal, the number representing `0x014849` is `84041`

For example, the initial position *after header moves* has 26 legal moves.

When we iterate over each move and build the weighted table, we get:

```py
# tuples are represented as (move, start, end, weight)
[
    ('d2c1', 0, 25, 25), ('d2c3', 25, 50, 25), ('d2e3', 50, 75, 25), 
    ('d2f4', 75, 100, 25), ('d2g5', 100, 124, 24), ('d2h6', 124, 148, 24), 
    ('d2b4', 148, 167, 19), ('b1a3', 167, 192, 25), ('b1c3', 192, 217, 25), 
    ('g1f3', 217, 242, 25), ('g1h3', 242, 267, 25), ('d1c1', 267, 292, 25), 
    ('a2a3', 292, 317, 25), ('a2a4', 317, 342, 25), ('b2b3', 342, 367, 25), 
    ('c2c3', 367, 392, 25), ('c2c4', 392, 417, 25), ('d3d4', 417, 442, 25), 
    ('e2e3', 442, 467, 25), ('e2e4', 467, 492, 25), ('f2f3', 492, 517, 25), 
    ('f2f4', 517, 542, 25), ('g2g3', 542, 567, 25), ('g2g4', 567, 592, 25), 
    ('h2h3', 592, 617, 25), ('h2h4', 617, 642, 25)
]
# the total weight here is 642
```

The encoder then divides the remaining quotient by the total weight to get the interval where the move is.

```py
new_quotient, mod = divmod(84041, 642)
new_quotient = 130
mod = 581
```

It then finds the range the bucket the data falls into

```py
tuple_index = bisect.bisect_right(
    table_shown_before, 
    581,
    key= lambda move_tuple: move_tuple[1] + move_tuple[3]
)
# adds the start and weight to get the end
# this gives us the tuple ('g2g4', 567, 592, 25)
```

We then multiply `new_quotient` by the weight of the move *the bucket size* and add `(mod - start)` to retain the index it landed at inside the bucket

```py
remaining_quotient = new_quotient * weight + (mod - start)
```

The same process repeats for the remaining data. As the board changes, the number of available legal moves changes as well, which changed the radix in each move.

Once the remaining quotient is within the count of legal moves, the raw index is used similar to mixed_radix

The resulting sequence for this example is:

```python
[
    'd2d3', 'b8a6', 'c1d2', 'a6b4', 
    'g2g4', 'g8f6', 'd2g5', 'e7e6'
]
```

| Legal Moves | Total Weight | Quotient | Remainder (`mod`) | Move | Move Weight | Offset | New Quotient |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 26 | 642 | 130 | 581 | g2g4 | 25 | 14 | 3264 |
| 25 | 631 | 5 | 109 | g8f6 | 27 | 22 | 157 |
| 27 | 720 | 0 | 157 | d2g5 | 26 | 22 | 22 |
| 26 | N/A | N/A | N/A | e7e6 | N/A | N/A | 0 |

These moves are stored in `EncodingTable.moves`.


## Comparison

> Note: these are qualitative observations and have not been fully-tested or benchmarked.

| Mode | Approach | Speed | Moves Required |
| :---: | :--- | :---: | :---: |
| BIT_PACKING | Extract a set amount of bits based on the amount of legal moves. | Fast | More |
| MIXED_RADIX | Treats the input data as a number and uses the amount of legal moves as a radix until the input number is reached | Moderate | Moderate |
| WEIGHTED_ARITHMETIC | Adds onto mixed radix by taking into account the amount of legal moves in the following ply keeping the radix high | Slow | Fewer |