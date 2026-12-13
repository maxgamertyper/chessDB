from chessDB import CompressionType, ChessDecoder, ChessEncoder
from chessDB.lichess import LichessBot
import os
from dotenv import load_dotenv

load_dotenv()

bot_token = os.getenv("BOT_TOKEN")
study_key = os.getenv("STUDY_KEY") #idk if this is bad to show or not
bot = LichessBot(bot_token, study_key)

COMPRESSION_TO_USE = CompressionType.MIXED_RADIX

def upload_chapter(encodearray, chapter_name):
    encoder = ChessEncoder(encodearray, compression_type=COMPRESSION_TO_USE)

    table = encoder.calculate_encoding()

    chapter_ids = bot.upload_table(table, chapter_name)
    return chapter_ids


def read_chapter(chapter_id, delete: bool):
    read_table = bot.parse_chapter(chapter_id, delete)

    decoder = ChessDecoder(read_table)
    out_data = decoder.decode_data()
    return out_data

def read_chapters(chapter_ids, delete: bool):
    read_table = bot.parse_chapters(chapter_ids, delete)

    decoder = ChessDecoder(read_table)
    return decoder.decode_data()

def read_file(file_name):
    encode_data = None
    with open(file_name, "rb") as f:
        encode_data = f.read()
    return encode_data

def to_file(file_name, data):
    with open (file_name, "wb") as f:
        f.write(data)

if __name__ == "__main__":

    chapter_ids = upload_chapter(read_file("test.png"),"test input")

    to_file(
        "output.png",
        read_chapters(chapter_ids, False)
    )

    #chapter ids can be saved and then read later as well

    pass