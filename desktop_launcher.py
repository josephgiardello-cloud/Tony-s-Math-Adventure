"""Installed desktop alpha entry point and isolated frozen-build smoke check."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import traceback

ALPHA_VERSION = "0.5.0-alpha.1"
DATA_FOLDER = "TonysMathAdventureAlpha"


def _run(directory: Path, report: Path | None = None) -> None:
    import pygame
    import game_ui
    import math_adventure as ma

    directory.mkdir(parents=True, exist_ok=True)
    game_ui.SAVE_PATH = str(directory / "progress.json")
    game_ui.Speaker.CACHE_DIR = str(directory / "voice-cache")
    if report is not None:
        for world in ma.WORLDS:
            for key in ("background", "character"):
                pygame.image.load(world[key])
        pygame.font.init()
        pygame.font.Font(game_ui.FONT_PATH, 24)
    game = game_ui.Game()
    pygame.display.set_caption(f"{ma.GAME_TITLE} - {ALPHA_VERSION}")
    try:
        if report is None:
            game.loop()
            return
        from curriculum.assessments import binding_for, build, parameter_pool
        from curriculum.quality import witness, witness_is_constructible
        from course_ui import CourseTool
        from storage import SaveStore

        game.draw()
        game.present()
        spoken = []
        original_say = game.speaker.say
        game.speaker.say = spoken.append
        for grade in range(9):
            spoken.clear()
            game.open_world(grade)
            if game.state != "intro" or game.session is None or game.session.grade != grade:
                raise RuntimeError(f"Could not open the story world for grade {grade}")
            if bool(spoken) != (grade <= 4):
                raise RuntimeError(f"Unexpected intro narration for grade {grade}")
            spoken.clear()
            game.go("play")
            if bool(spoken) != (grade <= 4):
                raise RuntimeError(f"Unexpected question narration for grade {grade}")
            game.go("select")
            session = ma.MathSession(grade=grade, seed=41)
            session.submit(session.question.answer)
            if session.story_progress != 1:
                raise RuntimeError(f"Story did not advance for grade {grade}")
        game.speaker.say = original_say
        checked = 0
        for lesson in game.course_lessons:
            if binding_for(lesson) is not None:
                problem = build(lesson, "independent", parameter_pool(lesson.id)[0])
                if not witness_is_constructible(problem.task, witness(problem.task)):
                    raise RuntimeError(f"Unconstructible packaged challenge: {lesson.id}")
                checked += 1
        game.handle_key(pygame.K_c)
        tool = game.interaction
        if not isinstance(tool, CourseTool):
            raise RuntimeError("The installed Academy did not open")
        for key in ("8.EE.A.2", "8.NS.A.2", "7.EE.B.4b"):
            lesson = next(item for item in tool.lessons if item.id == key)
            tool.open(lesson, 4)
            game.draw()
            if tool.task is None:
                raise RuntimeError(f"Packaged Academy task is missing: {key}")
            tool.response = witness(tool.task)
            tool.submit()
            if not tool.solved:
                raise RuntimeError(f"Packaged Academy grading failed: {key}")
        game.persist()
        if game.persistence_failed or not Path(game_ui.SAVE_PATH).is_file():
            raise RuntimeError("The installed game could not save progress")
        SaveStore(game_ui.SAVE_PATH).load()
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(json.dumps({
            "version": ALPHA_VERSION, "status": "passed",
            "worlds": len(ma.WORLDS), "lessons": len(game.course_lessons),
            "story_worlds_opened": 9,
            "narration_grades_checked": 9,
            "fresh_generators_checked": checked,
            "assets_loaded": 19, "save_round_trip": True,
        }, indent=2) + "\n", encoding="utf-8")
    finally:
        game.speaker.stop()
        pygame.quit()


def main() -> None:
    parser = argparse.ArgumentParser(description="Tony's Math Adventure desktop alpha")
    parser.add_argument("--smoke-test", type=Path, metavar="REPORT",
                        help="exercise the packaged game using disposable learner data")
    args = parser.parse_args()
    if args.smoke_test is not None:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        os.environ["SDL_AUDIODRIVER"] = "dummy"
        with tempfile.TemporaryDirectory(prefix="tony-alpha-check-") as directory:
            _run(Path(directory), args.smoke_test.resolve())
    else:
        _run(Path(os.environ["LOCALAPPDATA"]) / DATA_FOLDER)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import ctypes

        details = traceback.format_exc()
        directory = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / DATA_FOLDER
        directory.mkdir(parents=True, exist_ok=True)
        log = directory / "startup-error.log"
        log.write_text(details, encoding="utf-8")
        if sys.stderr is not None:
            sys.stderr.write(details)
        if "--smoke-test" not in sys.argv:
            ctypes.windll.user32.MessageBoxW(
                None, f"The alpha could not continue. Error details:\n{log}",
                "Tony's Math Adventure - Alpha error", 0x10)
        raise SystemExit(1)
