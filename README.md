# Tony's Math Adventure

A math adventure for kids in Kindergarten through Grade 8. Pick a world, solve
problems, and follow the story. You can also explore lessons in Math Academy.

## Download for Windows

[**Download Tony's Math Adventure for Windows**](https://github.com/josephgiardello-cloud/Tony-s-Math-Adventure/raw/refs/heads/main/releases/0.5.0-alpha.1/TonysMathAdventure-0.5.0-alpha.1-windows-x64-setup.exe)

The alpha runs on 64-bit Windows 10 (version 1809 or later) and Windows 11.
Download the installer, run it as an administrator, and follow the prompts.
Then open **Tony's Math Adventure Alpha** from the Start menu. You don't need
to install Python.

The installer is unsigned, so Windows may show a warning. Check the
[SHA-256 checksum](releases/0.5.0-alpha.1/SHA256SUMS.txt) and download source
before running it. Don't turn off Windows security protections.

The installer has been replaced with a newer build, but its version and filename
are unchanged. If you downloaded it earlier, download it again and check the
checksum. Back up your game data before installing an update.

## Playing the game

- Choose a grade and explore its story world. Correct answers move the story along.
- Try Math Academy for lessons and practice, or explore expeditions and collectibles.
- Use hints, blocks, guided lessons, or fraction strips when they're available.
- Questions are read aloud automatically from Kindergarten through Grade 4.
  In any grade, use the speaker button or press **R** to read a question.
  Press **M** to mute.
- Use the arrow keys and **Enter** to choose a world, and **1–4** to answer.
  Press **H** for a hint, **F11** for full screen, or **Esc** to go back.

The game uses your computer's voice by default. You can choose an optional
online voice in **Voice privacy** on the world screen. That choice sends spoken
text to Microsoft and needs an internet connection for new clips. Switching back
to local speech stops queued speech, but a request already sent may finish and
cached audio remains on your computer. The browser has separate speech settings.

## Saves and privacy

The Windows installer keeps each Windows user's game data in
`%LOCALAPPDATA%\TonysMathAdventureAlpha`. This includes player profiles,
progress, settings and cached voice clips. It does not import or overwrite
source-code or browser saves. Uninstalling the game leaves this data in place.
There is no cloud sync, so back up this folder if you want to keep your progress.

Player and teacher controls are local, not encrypted student-records storage.
Use nicknames and keep the computer and its files private.

## Run from source

Python 3.10 or newer is recommended:

```powershell
python -m pip install -r requirements.txt
python math_adventure.py
```

On Windows, use `py` in place of `python` if needed. To use the local browser
interface instead, run `python web_game.py` and open the link it prints. Keep
the terminal open while playing. The browser interface offers keyboard and
screen-reader-friendly controls, but it has not yet been validated with
assistive-technology users.

The browser server normally runs only on your computer. If you enable network
access, its unencrypted HTTP connection exposes passwords, PINs and learner
data. Use only a trusted private network, never public Wi-Fi or the internet.
See the [technical reference](TECHNICAL_REFERENCE.md) before enabling it.

## About this alpha

This is a work in progress, not a complete or certified K–8 curriculum. Lessons,
accessibility and learning outcomes still need educator and learner testing.
For the detailed curriculum audit, see [CURRICULUM_AUDIT.md](CURRICULUM_AUDIT.md).

## For developers

The [technical reference](TECHNICAL_REFERENCE.md) has detailed controls,
curriculum notes, accessibility limits and implementation details.

Run the Python tests:

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

To build the Windows installer, use 64-bit Windows, Python 3.13 and Inno Setup:

```powershell
py -3.13 -m pip install -r requirements-build.txt
.\packaging\windows\build.ps1 -ISCCPath "C:\Program Files (x86)\Inno Setup 7\ISCC.exe"
```

Use `-OutputRoot` to choose another output folder. The build checks the frozen
game, including all nine story worlds, before creating the installer.
