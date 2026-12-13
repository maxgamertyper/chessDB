# How It Works

ChessDB stores binary data (`bytes`) as chess moves. It does this by using the available legal moves on a chessboard to represent information.

There are three encoding modes:

- `BIT_PACKING` extracts groups of bits from the input and uses them to select legal moves.
- `MIXED_RADIX` uses a running numerical representation of the input data to determine move selections.
- `WEIGHTED_ARITHMETIC` uses a similar numerical approach, but weights move selections based on the resulting board's mobility.

[To README](../../README.md)

## Encoding

When a `bytes` object is encoded, chessDB performs the following steps:

1. **Prepare the input:** A `0x01` byte is prepended to the input. This preserves leading zero bits when the data is interpreted numerically and allows the original data to be reconstructed.
2. **Initialize the encoder:** The selected compression mode (`BIT_PACKING`, `MIXED_RADIX`, or `WEIGHTED_ARITHMETIC`) determines which encoding algorithm and associated variables are initialized.
3. **Prepare the game header:** A new chessboard is initialized, and the header moves are calculated using the configuration in `header_info.py`.
4. **Encode the data:** The encoder repeatedly selects legal moves to represent the input data. `BIT_PACKING` extracts as many bits as can safely fit into the available legal moves, while `MIXED_RADIX` and `WEIGHTED_ARITHMETIC` use their respective numerical encoding algorithms.
5. **Start additional games when necessary:** If the current game ends or reaches the maximum supported move count of 300 (600 plies), a new game is initialized and encoding continues from step 3.
6. **Finish encoding:** Once the entire input has been represented, the encoder returns an `EncodingTable` containing the generated moves and game-end markers. This structure allows the encoded data to be parsed by external utilities.

## Decoding

Decoding reverses the encoding process:

1. **Read the game header:** The decoder reads the header moves to determine the compression mode and the game's position in the overall encoding sequence.
2. **Initialize the decoder:** The appropriate decoding algorithm and required variables are initialized using the header information and the selected `CompressionType`.
3. **Decode the moves:** The decoder iterates through the remaining moves, determining their positions in the sorted legal-move lists and interpreting those positions according to the selected compression mode.
4. **Handle game boundaries:** When a game ends, the decoder finalizes the data recovered from that game. Depending on the compression mode, this data is added to a running total, the decoded byte sequence, or `weighted_history`.
5. **Reconstruct the payload:** The recovered data from each game is combined in the correct order to reconstruct the original byte sequence.
6. **Return the original data:** The leading `0x01` byte is removed, and the resulting `bytes` object is returned.

## Example

The following example demonstrates encoding and decoding the text `b"HI"` using `BIT_PACKING`, with `GAME_NUMBER_SEQUENCE_PLIES` set to `3`.

### Preparing the input

The UTF-8 representation of `b"HI"` consists of two bytes:

`0x48 0x49`

In binary:

`01001000 01001001`

ChessDB prepends `0x01`, giving us:

`0x01 0x48 0x49`

Or, in binary:

`00000001 01001000 01001001`

### Encoding

**1. Determine the compression mode**

First, we check `header_info.py` for the compression-to-header mapping.

In the `COMPRESSION_TO_HEADER_MOVE` dictionary, we find:

`CompressionType.BIT_PACKING: "c2c4"`

Therefore, the first move is `c2c4`.

**2. Encode the game number**

Next, we check `GAME_NUMBER_SEQUENCE_PLIES`, which is set to `3`.

Since this is the first game, its game number is `1`. The encoder represents this using the first legal move three times, following the game's header encoding rules.
The encoder subtracts one from the game count to make the encoding zero-based.

In this example, the resulting header moves are:

```python
['c2c4', 'b8a6', 'b1a3', 'a6b4']
```

The first move identifies the compression mode, while the following three moves encode the game number.

> **Note:** The game number is encoded least-significant ply first. For example, game number `2` would be represented as `100` under the simple decimal interpretation, before accounting for the mixed-radix behavior of the header.

**3. Encode the payload**

After the header, the remaining moves represent the actual input data.

At each position, the encoder counts the available legal moves and determines how many bits can safely be consumed.

For example, suppose the current position has 21 legal moves.

Since 21 is less than 32, five bits could represent values that exceed the available move indices. However, four bits can represent values from 0 through 15, all of which are valid indices.

Therefore, the encoder consumes four bits.

The first four-bit value extracted from the input is `0b0001` (using LSB-first bit order).

This represents the value `1`, so the encoder selects the legal move at index `1`.

The same process repeats for the remaining data. As the board changes, the number of available legal moves changes as well, which can affect how many bits are consumed per move.

The resulting sequence for this example is:

```py
[
    'c2c4', 'b8a6', 'b1a3', 'a6b4',
    'a3b5', 'b4a6', 'd1a4',
    'g8h6', 'a4a3', 'h6g4'
]
```

These moves are stored in `EncodingTable.moves`.

### Decoding

Decoding reverses the process using the generated moves.

**1. Read the header**

The decoder reads the first four moves:

```python
['c2c4', 'b8a6', 'b1a3', 'a6b4']
```

Using the header mappings and game-number encoding rules, it identifies:

- Compression mode: `BIT_PACKING`
- Game number: `1`

**2. Decode the payload moves**

The remaining moves contain the encoded data:

```python
['a3b5', 'b4a6', 'd1a4', 'g8h6', 'a4a3', 'h6g4']
```

For each move, the decoder reconstructs the corresponding board position and calculates the sorted list of legal moves.

It then finds the move's index in that list. This index represents the value that was originally encoded.

For example, if `a3b5` is at index `1`, its corresponding value is:

`0x1`

The decoder repeats this process for every payload move, recovering the original sequence of bits.

**3. Reconstruct the original bytes**

Once all moves have been decoded, the resulting data is:

`0x01 0x48 0x49`

Finally, the decoder removes the leading `0x01` byte and returns:

```python
b"HI"
```

This matches the original input.