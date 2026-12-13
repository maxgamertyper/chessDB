# Lichess Integration

ChessDB uses [Lichess](https://lichess.org/) to store and retrieve encoded data through chess games. By using Lichess's API, ChessDB can upload encoded games and retrieve them later for decoding.

[To README](../../README.md)

**THIS FILE USES SPECIFIC LICHESS VOCAB**

- **Study**: The Lichess container that groups chapters to create a coherent guide to "learn chess" (not in our case).
- **Chapter**: An individual section within a study that stores a chess game with comments, notes, times, and variations.
- **Game/Variation**: The chess move sequences stored within a chapter.
- **Node**: This is an aspect of a chess game representing a move. Moves in the variation and mainline are counted as a node.
- **Line**: This relates to a sequence of variations in a game. When you follow a specific variation all the way down a path, that is a line.


## API Integration

chessDB communicates with Lichess using the python [`berserk`](https://berserk.readthedocs.io/en/master/) library.

To use the Lichess integration, you need to have an account and an API token. The API token is used to authenticate requests on the user's behalf. The token is configured locally and should not be shared or committed to the repository.

For more information about the available API operations, see the [Lichess API documentation](https://lichess.org/api).


## API Token Setup

As mentioned previously, an API token is required to use the Lichess Integration. The following are the steps on how to setup an API Token.

> Note: if you cant follow step 2 or 3 for some reason like a UI change, try step 4.

1) Login to Lichess at [https://lichess.org/login](https://lichess.org/login) or create an account [https://lichess.org/signup](https://lichess.org/signup)

2) Click on your profile in the top-right of the page or go to the link https://lichess.org/@/{your_username}.

3) Click on the button labeled `Edit Profile` next to a gear cog right above the "Welcome to Lichess!" section.

4) On the left, find the sub-menu labeled `API Access Token` or go to [https://lichess.org/account/oauth/token](https://lichess.org/account/oauth/token).

5) In the top-right, click on the blue plus icon to create a new access token. 

6) The token needs permissions `study:read` and `study:write`. These are labeled as `Read private studies and broadcasts` and `Create, update, delete studies and broadcasts` respectively. These are in the section labeled `Studies & Broadcasts`. Or if you would like to autofill the boxes, click [here](https://lichess.org/account/oauth/token/create?scopes[]=study:read&scopes[]=study:write&description=chessDB+token+example).

7) Choose a description for the token. Something like "chessDB token" or something descriptive that describes its uses.

8) Press the create button in the bottom right of the screen and copy your given token. Be sure to copy the token immediately as it will not be shown again. It should start with `lip_`; do not share this with anyone.

9) Put your token in an environment file `.env` and add that file to your `.gitignore`.


## Creating a Study

The `berserk` library does not currently provide a convenient method for creating a Lichess study through its API. As a result, users must create a study manually before using ChessDB's Lichess integration.

Because of this, you need to either initialize the bot with a study id in mind, set it later with `bot.set_study`, or pass it as a parameter to each function that needs it.

1) Open Lichess and login.

2) Hover over "Learn" in the top menu and click "Study".

3) On the left, click the menu "My Studies".

4) In the top-right click the green button to create a new study.

5) Fill out the naming menu however you would like.

6) Look at the top link. It's formatted as either `https://lichess.org/study/{study_id}/{chapter_id}` or `https://lichess.org/study/{study_id}`. Extract the study ID and save it for later.


### Uploading Data

Once the input data has been encoded into a sequence of chess moves, ChessDB uploads the resulting game to Lichess.

The general process is:

* Encode the input data into chess moves.

* Submit the game through the Lichess API.

* Store the resulting game identifier so it can be retrieved later.

The uploaded game acts as the storage medium for the encoded data. Its move sequence contains the information needed to reconstruct the original input.

Example Code:
```py
data = b"HI"
bot = LichessBot(bot_token, "my study_id")
# if you're wondering how to find a study id, 
encoder = ChessEncoder(data, compression_type = COMPRESSION_TO_USE)
# encodes the data into chess moves
encoded_table = encoder.calculate_encoding()
# uploads the table information to Lichess
chapter_ids = bot.upload_table(encoded_table, "Test Chapter Upload")
print(chapter_ids)
```

ChessDB stores the encoded move sequences as variations within a Lichess study chapter. These variations are combined into a PGN using `EncodingTable.combined_pgn()`. Game splits are calculated through `EncodingTable.get_game_bounds()`. The built-in Lichess module of chessDB maxes node count at 2900 and 50kb of data to make sure moves aren't cut-off.


### Retrieving Data

To decode previously uploaded data, ChessDB retrieves the corresponding game from Lichess.

The general process is:

1) Provide the chapter id(s).

2) Retrieve the game through the Lichess module.

3) Extract the game's move sequence.

4) Pass the moves into the decoder.

The decoder then reconstructs the original input using the same encoding format.

See [How It Works](how-it-works.md) and [Format Spec](format-spec.md) for more information about the decoding process.

Example Code:

```py
bot = LichessBot(bot_token, "my study_id")

# for single chapters use parse_chapter
read_table = bot.parse_chapter(chapter_id)

# for multiple chapters use parse_chapters
read_table = bot.parse_chapters([chapter_id1, chapter_id2])

decoder = ChessDecoder(read_table)
out_data = decoder.decode_data()
```

## Additional Functions

### Deleting Chapter(s)

When reading chapters, there is an option to delete the chapter(s). This is set to false by default.

Example Code:

```py
bot = LichessBot(bot_token, "my study_id")

# for single chapters use parse_chapter *the True deletes the chapter*
read_table = bot.parse_chapter(chapter_id, True)

# for multiple chapters use parse_chapters *the True deletes the chapters*
read_table = bot.parse_chapters([chapter_id1, chapter_id2], True)

decoder = ChessDecoder(read_table)
out_data = decoder.decode_data()
return out_data
```

### Listing Personal Studies

The Lichess module includes a function to find your personal studies through python. It returns all study ids along with their names that are in your personal library.

```py
bot = LichessBot(bot_token, "my study_id")
studies = bot.list_personal_studies()
# this returns a list of dictionaries in the following format
# {'id': STUDY_ID, 'name': STUDY_NAME, 'createdAt': epoch timestamp, 'updatedAt': epoch timestamp}
```

### Getting Chapters in a Study

This is used if you have a study id but aren't sure about which chapters are in your study. This can be used to find a group of data, or just generally give you information.

```py
bot = LichessBot(bot_token, "my study_id")
# if included the study id, it finds the chapters in that study 
# #otherwise it uses the bot's study id
chapters_in_study = bot.get_chapters_from_study(OPTIONAL_STUDY_ID)
# returns a list of dictionaries in the following format
# {'id': CHAPTER_ID, 'name': CHAPTER_NAME}
```

### Estimating Payloads

This tries to guess which chapters belong to the same group of information.

> Note: this just uses an assumption based on the title which is set to add ` (split: X)` to each chapter name.

Use this if you know you aren't going to change chapter names and want to find grouped data automatically

```py
bot = LichessBot(bot_token, "my study_id")
# if included the study id, it finds the chapters in that study 
# #otherwise it uses the bot's study id
estimated_payloads = bot.get_estimated_payloads(OPTIONAL_STUDY_ID)
# Returns a dictionary in the following format
# {PAYLOAD_NAME: CHAPTER_IDS}
# an example would be {"bee movie": ['tGUN2uie','46t4aiLz',...]}
```

## Limitations and Considerations

Because ChessDB relies on the uploaded game's move sequence, the moves must remain unchanged for successful decoding.

Other considerations include:

**Lichess Limitations**:

* **Chapter Upload Limit**: Chapter uploads are limited to 3000 nodes and 100kb of data (from the PGN upload). Additionally, a line can only have a maximum of 600 ply

* **Study Chapter Limits**: A study can hold a maximum of 64 chapters.

* **API Access**: Requests to Lichess require appropriate API access and authentication.

* **Study Availability:** Ensure that you are using a token for the correct account if using a private study. 


**ChessDB Implementation Choices**:

* **Chapter Limits**: To ensure no moves are cut off, chapter upload limits are set to 50kb of pgn data and 2900 nodes.

* **Table Splitting**: If a table consists of too much data for 1 chapter, chessDB automatically splits it into multiple chapters. These are labeled with the name `{ORIGINAL_CHAPTER_NAME} (split: SPLIT_NUMBER)`. It will return all chapter ids as a list if this occurs.

* **Study Limits**: With the auto-splitting. If a game exceeds 64 chapters, the Lichess module will throw an error and splitting into multiple studies will need to be implemented manually.


## References

* [Lichess API](https://lichess.org/api)

* [Berserk Documentation](https://berserk.readthedocs.io/en/master/)