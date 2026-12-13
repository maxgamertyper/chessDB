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
    encoder = ChessEncoder(encodearray, compression_type = COMPRESSION_TO_USE)

    table = encoder.calculateEncoding()

    chapter_id = bot.upload_table(table, chapter_name)
    return chapter_id


def read_chapter(chapter_id):
    read_table = bot.parse_chapter(chapter_id)

    decoder = ChessDecoder(read_table)
    out_data = decoder.decodeData()
    return out_data

if __name__ == "__main__":
    chapter = upload_chapter(b"According to all known laws of aviation, there is no way a bee should be able to fly. Its wings are too small to get its fat little body off the ground. The bee, of course, flies anyway, because bees don't care what humans think is impossible.", "beeBIT")
    data = read_chapter(chapter, False)

    # chapter id can be saved and read later as well
    pass