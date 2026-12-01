# Tony's Math Adventure

A story-driven K–8 math game and the math counterpart to Tony's Typing Tutor. This repository is intentionally independent: it does not import from or write to the typing tutor project.

## What's in the game

- **Nine illustrated worlds, one per grade**, each with its own full-HD background and character companion:

  | Grade | World | Companion | Common Core domains practised |
  |---|---|---|---|
  | K | Dino Valley | Dot the triceratops | Counting & Cardinality, Operations & Algebraic Thinking, Number & Operations in Base Ten, Measurement & Data, Geometry |
  | 1 | Safari Sunrise | Leo the lion cub | OA (within 20, the equal sign), NBT (to 120, tens & ones), MD (length, time, data), Geometry |
  | 2 | Busy Town | Rosie the raccoon | OA (word problems, odd/even, arrays), NBT (to 1000), MD (length, time, money, graphs), Geometry |
  | 3 | Pirate Cove | Captain Polly the macaw | OA (multiply/divide), NBT, Fractions (NF), MD (time, graphs, area, perimeter), Geometry |
  | 4 | Robot Workshop | Bolt the robot | OA (factors, patterns), NBT (to 1,000,000), NF (equivalence, decimals), MD (conversions, angles), Geometry |
  | 5 | Dragon Castle | Ember the dragon | OA (expressions), NBT (decimals), NF (all operations), MD (volume), Geometry (coordinate plane) |
  | 6 | Deep Sea Lab | Dr. Inkwell the octopus | Ratios & Proportions, Number System, Expressions & Equations, Geometry, Statistics |
  | 7 | Volcano Temple | Juniper the fox | Ratios & Proportions, rational numbers, equations & inequalities, Geometry, Statistics & Probability |
  | 8 | Star Voyage | Captain Nova | Irrationals, exponents & scientific notation, linear equations & systems, Functions, Geometry, Statistics |

- **Standards-aligned questions.** Each grade has its own module in `curriculum/` with roughly 20–27 skills. Every skill is tagged with its Common Core State Standards for Mathematics (CCSS-M) code, and the code appears on the question card. Every cluster in each grade has at least one skill, and the tests enforce this along with grade-level rules: no negative numbers before grade 6, no fraction notation before grade 3, and number sizes that fit each grade. A chapter deals skills from a shuffled deck so the whole grade gets practice before anything repeats.

- **Story chapters.** Every correct answer moves the story forward one beat. Six beats finish a chapter, which ends with a finale and a 1–3 star rating.
- **Kid-friendly play.** Big multiple-choice buttons and two tries per question, with no timers or lives. Picture visuals cover counting, ten frames, base-ten blocks, coins, clocks, rulers, fractions, number lines, graphs, angles, shapes and coordinate grids. You earn 3 stars on the first try and 1 on the second. A friendly explanation appears when an answer is revealed.
- **Hints and read-aloud.** The hint button asks the companion for a clue. Kindergarten and Grade 1 questions are read aloud automatically, and the speaker button reads any question on demand. The narrator is a natural-sounding neural female voice (Microsoft "Ava", via [edge-tts](https://github.com/rany2/edge-tts)), and math is spoken in words, so "3/4" is read as "3 fourths" and "x²" as "x squared".
  - The neural voice needs an internet connection the first time each line is spoken. The question text is sent to Microsoft's online speech service, and the audio is then cached in `~/.cache/tonys_math_adventure/tts/` so repeats play offline.
  - Without a connection, the game falls back to the computer's built-in female voice (Windows Zira, macOS Samantha).
  - To choose a different neural voice, set the `TONY_TTS_VOICE` environment variable, for example `en-US-JennyNeural` or `en-GB-SoniaNeural`.
- Best ratings per world are saved to `~/.tonys_math_adventure.json`.
- The game renders at 1920×1080 and scales to any window size; **F11** toggles fullscreen.

## Run

Python 3.10 or newer is recommended.

```bash
python -m pip install -r requirements.txt
python math_adventure.py
```

On Windows, use `py` if `python` is not on your PATH.

## Controls

Everything can be played with the mouse or a touchscreen. Keyboard shortcuts:

- **Arrow keys + Enter**: pick a world
- **1–4**: choose an answer
- **Enter / Space**: next question or continue
- **H**: hint · **R**: read the question aloud · **M**: mute
- **F11**: fullscreen · **Esc**: go back or quit

## Project layout

- `math_adventure.py`: game content and rules (worlds, story, `MathSession`). It has no display side effects, so it can be tested headlessly.
- `curriculum/`: the standards-aligned question generators, one module per grade (`grade_k.py` … `grade_8.py`). `core.py` holds the shared helpers and documents the visual vocabulary.
- `game_ui.py`: the Pygame front end (screens, animations, sound, speech).
- `visuals.py`: draws the math diagrams (number lines, clocks, graphs, angles, and so on).
- `assets/`: backgrounds, character cutouts and the Fredoka font.
- `tools/prepare_assets.py`: a developer-only script that crops source art to 1920×1080 backgrounds and cuts out the characters. It needs Pillow and NumPy, which the game itself does not.

The stable identifiers (`UNIVERSE_ID`, `GAME_ID`), the `MathQuestion` data model and the `MathSession` state object are seams for a future shared game-universe layer. No cross-game save format is claimed yet.

## Credits

- Background and character art is original and AI-generated for this project.
- The [Fredoka](https://fonts.google.com/specimen/Fredoka) font (SemiBold instance) is licensed under the SIL Open Font License; see `assets/fonts/OFL.txt`.

## Known limitations

Questions are generated to match the CCSS-M clusters for each grade, but the game is practice, not a complete or certified curriculum. It doesn't teach new concepts, and a few standards that need constructions, explanations or open responses are reduced to multiple-choice checks. Adaptive difficulty and accessibility options such as a dyslexia-friendly font are future work.

## Tests

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```
