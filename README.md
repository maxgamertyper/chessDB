# 📊 chessDB

**Chess-based steganography using Lichess.**

chessDB is a fun experiment in encoding binary data into chess moves. It converts a `bytes` object into a sequence of chess moves, allowing arbitrary data to be represented as a chess game and uploaded to Lichess.

## 📚 Quick Links

- [How it Works](#-how-it-works)
- [Getting Started](#-getting-started)
- [Usage](#-usage)
- [Compression Modes](#-compression-modes)
- [Other Documentation](#-docs)
- [Limitations](#-limitations)


## 🔓 How It Works

Each game starts with a few header moves (compression type and game number). After that, every move is chosen from the position's sorted list of legal moves, so the choice of move carries data. Decoding reverses the process. See [docs/documentation/how-it-works.md](docs/documentation/how-it-works.md) for details.

## 🛣️ Getting Started

### Requirements

- Python 3.10+ is the estimated minimum version. The project has only been tested with Python 3.15.2.

- Python libraries `berserk` and `chess`

- A Lichess account and API token for uploading games. (needs `study:read` and `study:write`)

> Note: named as `Read private studies and broadcasts` and `Create, update, delete studies and broadcasts` respectively in Lichess. You will also need to make a study and find its id (the last part of the url)


```bash
git clone https://github.com/maxgamertyper/chessDB
cd chessDB
pip install -r requirements.txt
```

## 📄 Usage

Here's a basic example:

```python
import os
# dotenv is not included in requirements.txt download it with "pip install python-dotenv"
from dotenv import load_dotenv
from chessDB import LichessBot, ChessEncoder, ChessDecoder, CompressionType

# Keep your token secret: store it in a .env file and load it with python-dotenv
load_dotenv()
bot = LichessBot(os.environ["LICHESS_TOKEN"], studyID="your_study_id")

# Encode (MIXED_RADIX is the default; pass compression_type=... to change it)
table = ChessEncoder(b"TEST DATA", compression_type=CompressionType.MIXED_RADIX).calculate_encoding()

# Upload encoded data to Lichess with chapter name "my-data"
bot.upload_table(table, chapter_name="my-data")

# Retrieve and decode the uploaded data
payloads = bot.get_estimated_payloads()
downloaded = bot.parse_chapters(payloads["my-data"])

decoded = ChessDecoder(downloaded).decode_data()
print(decoded)
```

- inside your root folder should be a `.env` file 

```.env
LICHESS_TOKEN=lip_yourTokenHere
```


For more detailed examples, see [docs/examples](docs/examples/)


### Recommendations

For better storage efficiency and data integrity, consider preprocessing your data before encoding:

- **Compression:** Use `zlib` to compress data before encoding. This can reduce the number of chess moves required to represent it.
- **Integrity:** Calculate a SHA-256 hash before encoding and verify it after decoding to detect accidental data corruption or modification.

Neither is required by chessDB, but both are useful when working with larger or important payloads.


## 🔒 Compression Modes

chessDB supports multiple compression modes, each with its own advantages and trade-offs.

| Mode | Description |
|:---:|---|
| `BIT_PACKING` | Encodes a fixed number of bits per move. Fast computation, but produces larger games. |
| `MIXED_RADIX` | Uses the number of legal moves as the radix for each position. Fast computation and compact games. Default mode. |
| `WEIGHTED_ARITHMETIC` | Weights moves based on the resulting position's mobility. Produces the smallest games, but takes longer to compute. |

More in [docs/documentation/compression-modes.md](docs/documentation/compression-modes.md).


## 📖 Docs

- [How it works](docs/documentation/how-it-works.md)
- [Format specification](docs/documentation/format-spec.md)
- [Compression modes](docs/documentation/compression-modes.md)
- [Lichess notes](docs/documentation/lichess.md)

## 🏁 Limitations

- A Lichess study holds at most 64 chapters, limiting the amount of data that can be stored in a single study.
- This is not encryption. The generated games are not intended to conceal their unusual move patterns.
- Encoding is deterministic: identical inputs and settings produce identical move sequences.

## License

MIT; see [LICENSE](LICENSE)