"""Local learner saves; the original save remains the default learner."""
from __future__ import annotations

from dataclasses import dataclass
import logging
from pathlib import Path
import re
import secrets

from learning import JSONValue
from storage import SaveError, SaveStore, new_save


@dataclass(frozen=True)
class LocalProfile:
    identifier: str
    name: str
    error: str = ""
    notice: str = ""


class LocalClassroom:
    def __init__(self, legacy_path: Path):
        self.legacy_path = legacy_path
        self.directory = legacy_path.with_name(legacy_path.name + ".profiles")

    def path(self, identifier: str) -> Path:
        if identifier == "default":
            return self.legacy_path
        if not re.fullmatch(r"[0-9a-f]{32}", identifier):
            raise ValueError("Invalid learner profile")
        return self.directory / f"{identifier}.json"

    @staticmethod
    def name(data: dict[str, JSONValue], identifier: str) -> str:
        if identifier == "default":
            return "Default learner"
        name = data.get("classroom_name")
        if (not isinstance(name, str) or not name.strip() or name != name.strip()
                or len(name) > 40 or any(ord(char) < 32 or ord(char) == 127 for char in name)):
            raise ValueError("Invalid learner profile name")
        return name

    def load(self, identifier: str) -> tuple[SaveStore, dict[str, JSONValue], str]:
        path = self.path(identifier)
        if identifier != "default" and not path.exists() and not path.with_name(path.name + ".bak").exists():
            raise ValueError("That learner profile no longer exists")
        store = SaveStore(path)
        data = store.load()
        return store, data, self.name(data, identifier)

    def profiles(self) -> list[LocalProfile]:
        result = [LocalProfile("default", "Default learner")]
        try:
            if self.directory.exists() and not self.directory.is_dir():
                raise SaveError("The learner profile location is not a directory")
            paths = list(self.directory.glob("*.json")) + list(self.directory.glob("*.json.bak"))
            identifiers = sorted({path.name.removesuffix(".bak").removesuffix(".json") for path in paths})
            for identifier in identifiers:
                try:
                    store, _, name = self.load(identifier)
                    result.append(LocalProfile(identifier, name, notice=store.notice))
                except (SaveError, ValueError) as error:
                    logging.error("Learner profile %s could not be read: %s", identifier, error)
                    result.append(LocalProfile(identifier, f"Unreadable profile {identifier}", str(error)))
        except OSError as error:
            raise SaveError(f"Cannot list learner profiles: {error}") from error
        return result

    def create(self, name: str) -> str:
        name = name.strip()
        data = new_save()
        data["classroom_name"] = name
        self.name(data, "new")
        if any(profile.name.casefold() == name.casefold() for profile in self.profiles()):
            raise ValueError("That learner name is already in use")
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            identifier = secrets.token_hex(16)
            path = self.path(identifier)
            if path.exists() or path.with_name(path.name + ".bak").exists():
                raise SaveError("Could not allocate a unique learner profile; try again")
            store = SaveStore(path)
            store.load()
            store.write(data)
            return identifier
        except OSError as error:
            raise SaveError(f"Could not create learner profile: {error}") from error

    @staticmethod
    def clear_results(store: SaveStore, data: dict[str, JSONValue]) -> dict[str, JSONValue]:
        fresh = new_save()
        fresh["accessibility"] = data["accessibility"]
        if "classroom_name" in data:
            fresh["classroom_name"] = data["classroom_name"]
        store.write(fresh)
        return fresh
