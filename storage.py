"""Versioned local saves with atomic replacement and a last-good backup."""
from __future__ import annotations

import json
from contextlib import AbstractContextManager, contextmanager
import hashlib
import os
from pathlib import Path
import tempfile
from typing import Generator

from learning import JSONValue, LearnerProfile
from expeditions import ExpeditionProgress
from course_progress import CourseProgress
from accessibility import AccessibilitySettings
from station_mission import validate_checkpoint

SCHEMA_VERSION = 20


class SaveError(Exception):
    pass


class SaveVersionError(SaveError):
    pass


def new_save() -> dict[str, JSONValue]:
    return {"schema_version": SCHEMA_VERSION, "worlds": {}, "stars": 0, "learning": {},
            "expeditions": ExpeditionProgress().to_data(), "course": {},
            "accessibility": AccessibilitySettings().to_data(), "station_missions": {}}


def validate_save(data: JSONValue) -> dict[str, JSONValue]:
    if not isinstance(data, dict):
        raise ValueError("save must be a JSON object")
    version = data.get("schema_version", 1)
    if type(version) is not int or version < 1:
        raise ValueError("invalid save version")
    if version > SCHEMA_VERSION:
        raise SaveVersionError("This save needs a newer game. Saving is disabled to protect it.")
    stars, worlds = data.get("stars", 0), data.get("worlds", {})
    if type(stars) is not int or stars < 0 or not isinstance(worlds, dict):
        raise ValueError("invalid world progress")
    for record in worlds.values():
        if not isinstance(record, dict):
            raise ValueError("invalid world record")
        best, chapters = record.get("best", 0), record.get("chapters", 0)
        if type(best) is not int or not 0 <= best <= 3 or type(chapters) is not int or chapters < 0:
            raise ValueError("invalid world rating or chapter count")
    learning = data.get("learning", {})
    LearnerProfile.from_data(learning)
    expeditions = data.get("expeditions", {"skills": []}) if version < 3 else data.get("expeditions")
    if version < 5 and isinstance(expeditions, dict):
        expeditions = dict(expeditions, applications=[])
    course = data.get("course", {}) if version < 4 else data.get("course")
    legacy_lessons = course.get("lessons") if isinstance(course, dict) else None
    if version < 6 and isinstance(course, dict) and isinstance(legacy_lessons, dict):
        course = dict(course)
        migrated_lessons: dict[str, JSONValue] = {}
        for key, stages in legacy_lessons.items():
            if not isinstance(stages, dict):
                raise ValueError("Invalid legacy course stages")
            migrated: dict[str, JSONValue] = {}
            for stage, record in stages.items():
                if not isinstance(record, dict):
                    raise ValueError("Invalid legacy course record")
                last_assisted = bool(record.get("assisted_attempts")) if version < 5 else record.get("last_assisted")
                migrated[stage] = dict(record, last_assisted=last_assisted, instance_id="",
                    last_first_unaided=(record.get("attempts") == 1 and record.get("first_unaided") is True
                                       and record.get("last_correct") is True and last_assisted is False),
                    fresh_first_attempts=0, fresh_first_correct=0, fresh_unaided=0)
            migrated_lessons[key] = migrated
        course["lessons"] = migrated_lessons
        course["forms"], course["active"] = {}, {}
    ExpeditionProgress.from_data(expeditions)
    CourseProgress.from_data(course)
    preferences = data.get("accessibility", AccessibilitySettings().to_data()) if version < 7 else data.get("accessibility")
    if version < 19 and isinstance(preferences, dict):
        preferences = dict(preferences, desktop_online_voice=False)
    settings = AccessibilitySettings.from_data(preferences)
    missions = data.get("station_missions", {}) if version < 18 else data.get("station_missions")
    if not isinstance(missions, dict) or set(missions) - {"bakery", "library"}:
        raise ValueError("Invalid Station Delivery checkpoints")
    for route, checkpoint in missions.items():
        validate_checkpoint(checkpoint, route)
    return dict(data, schema_version=SCHEMA_VERSION, stars=stars, worlds=worlds, learning=learning,
                expeditions=expeditions, course=course, accessibility=settings.to_data(), station_missions=missions)


class SaveStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.backup = self.path.with_name(self.path.name + ".bak")
        self.notice = ""
        self.blocked = False
        self.recovered = False
        self._revision: bytes | None = None

    def _signature(self) -> bytes | None:
        try:
            return hashlib.sha256(self.path.read_bytes()).digest()
        except FileNotFoundError:
            return None

    @contextmanager
    def _exclusive(self) -> Generator[None, None, None]:
        try:
            with self.path.with_name(self.path.name + ".lock").open("a+b") as handle:
                if not handle.seek(0, os.SEEK_END):
                    handle.write(b"\0")
                    handle.flush()
                handle.seek(0)
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                try:
                    yield
                finally:
                    if os.name == "nt":
                        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                    else:
                        fcntl.flock(handle, fcntl.LOCK_UN)
        except OSError as error:
            raise SaveError(f"Cannot access progress exclusively (another window may be saving): {error}") from error

    @staticmethod
    def _read(path: Path) -> dict[str, JSONValue]:
        try:
            with path.open(encoding="utf-8") as handle:
                return validate_save(json.load(handle))
        except (OSError, ValueError) as error:
            raise SaveError(f"Cannot read {path.name}: {error}") from error

    def load(self) -> dict[str, JSONValue]:
        with self._exclusive():
            data = self._load_unlocked()
            self._revision = self._signature()
            return data

    def exclusive(self) -> AbstractContextManager[None]:
        return self._exclusive()

    def atomic_replace(self, text: str) -> None:
        self._atomic_write(self.path, text)

    def _load_unlocked(self) -> dict[str, JSONValue]:
        try:
            if not self.path.exists() and not self.backup.exists():
                return new_save()
            try:
                return self._read(self.path)
            except SaveVersionError:
                raise
            except SaveError as primary_error:
                try:
                    data = self._read(self.backup)
                except SaveError as backup_error:
                    raise SaveError(f"{primary_error}. Backup unavailable: {backup_error}") from backup_error
                self.notice = "Save recovered from backup. The most recent changes may be missing."
                self.recovered = True
                return data
        except SaveError:
            self.blocked = True
            raise

    @staticmethod
    def _atomic_write(path: Path, text: str) -> None:
        temp = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                             prefix=path.name + ".", suffix=".tmp", delete=False) as handle:
                temp = Path(handle.name)
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp, path)
        finally:
            if temp is not None and temp.exists():
                temp.unlink()

    def write(self, data: dict[str, JSONValue]) -> None:
        if self.blocked:
            raise SaveError("Saving is disabled because the existing save could not be safely loaded.")
        with self._exclusive():
            if self._signature() != self._revision:
                raise SaveError("Another instance changed this save. Close other game windows and restart "
                                "before saving; progress was not overwritten.")
            self._write_unlocked(data)
            self._revision = self._signature()

    def _write_unlocked(self, data: dict[str, JSONValue]) -> None:
        try:
            current = validate_save(data)
            text = json.dumps(current, indent=2, allow_nan=False)
            if self.path.exists() and not self.recovered:
                previous = self._read(self.path)
                self._atomic_write(self.backup, json.dumps(previous, indent=2, allow_nan=False))
            self._atomic_write(self.path, text)
            self.recovered = False
        except SaveVersionError:
            self.blocked = True
            raise
        except (OSError, ValueError) as error:
            raise SaveError(f"Could not save progress: {error}") from error
