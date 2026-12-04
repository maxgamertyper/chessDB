# yourpackage/__init__.py
from .enums import CompressionType
from .codec import ChessEncoder, ChessDecoder, EncodingTable

__all__ = [
    "CompressionType",
    "ChessEncoder",
    "ChessDecoder",
    "EncodingTable",
    "LichessBot",
]

def __getattr__(name):
    #this way it doesnt import berserk if they arent using it
    if name == "LichessBot":
        from .lichess import LichessBot
        return LichessBot
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")