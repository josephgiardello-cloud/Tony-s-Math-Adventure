# Tony's Math Adventure

A standalone K–8 math game prototype and the math counterpart to Tony's Typing Tutor. This repository is intentionally independent: it does not import from or write to the typing tutor project.

## Current vertical slice

- Kindergarten through Grade 8 selection (K is grade 0 internally).
- Five themed worlds, each covering a grade band.
- Randomized practice in arithmetic, fractions, decimals, ratios, percentages, integers, geometry, exponents, slope, and introductory algebra.
- Immediate feedback with a short explanation.
- Session score and streak tracking.
- Resizable retro-styled Pygame window.

## Run

Python 3.10 or newer is recommended.

```bash
python -m pip install -r requirements.txt
python math_adventure.py
```

## Controls

- **Enter** — check the typed answer
- **N** — generate another question
- **Left / Right arrows** — change grade
- **Backspace** — edit the answer
- **Escape** — quit

## Project direction

The game exposes stable identifiers (`UNIVERSE_ID`, `GAME_ID`), a `MathQuestion` data model, and a `MathSession` state object. These are initial seams for a future shared game-universe layer (profiles, saves, achievements, unlocks, and a world map). No cross-game save format or integration is claimed yet.

## Known limitations

This is a playable prototype, not a complete or standards-validated K–8 curriculum. Question coverage is intentionally narrow in several grades; adaptive placement, durable progress, accessibility options, audio, content review, and automated release packaging remain future work. Some answer types (for example, symbolic radicals) currently require exact-format entry.

## Tests

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```
