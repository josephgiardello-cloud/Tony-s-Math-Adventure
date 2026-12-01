"""Local browser access credentials, separate from unencrypted learner saves."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import secrets
from typing import TypedDict

from learning import JSONValue
from storage import SaveError, SaveStore

ITERATIONS = 600_000
_ID = re.compile(r"(?:default|[0-9a-f]{32})")
_HEX = re.compile(r"[0-9a-f]+")


class Credential(TypedDict):
    salt: str
    digest: str


class SecurityData(TypedDict):
    version: int
    teacher: Credential
    recovery: str
    pins: dict[str, Credential]


def _password(password: str) -> None:
    if not 10 <= len(password) <= 128 or not password.strip():
        raise ValueError("The teacher password must be 10 to 128 characters and cannot be all spaces.")


def validate_pin(pin: str) -> None:
    if not re.fullmatch(r"[0-9]{6}", pin):
        raise ValueError("A learner PIN must be exactly six digits.")


def _hash(secret: str) -> Credential:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"), salt, ITERATIONS)
    return {"salt": salt.hex(), "digest": digest.hex()}


def _check(secret: str, record: Credential) -> bool:
    digest = hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"),
                                 bytes.fromhex(record["salt"]), ITERATIONS).hex()
    return secrets.compare_digest(digest, record["digest"])


def _record(value: JSONValue) -> Credential:
    if (not isinstance(value, dict) or set(value) != {"salt", "digest"}
            or not isinstance(value["salt"], str) or len(value["salt"]) != 32
            or not isinstance(value["digest"], str) or len(value["digest"]) != 64
            or not _HEX.fullmatch(value["salt"]) or not _HEX.fullmatch(value["digest"])):
        raise SaveError("Classroom security data is invalid; access is locked.")
    return {"salt": value["salt"], "digest": value["digest"]}


class ClassroomSecurity:
    def __init__(self, save_path: Path):
        self.path = save_path.with_name(save_path.name + ".security")
        self._file = SaveStore(self.path)

    def _read(self) -> SecurityData:
        try:
            if self.path.stat().st_size > 1_000_000:
                raise SaveError("Classroom security data is too large; access is locked.")
            data: JSONValue = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise SaveError(f"Cannot read classroom security data; access is locked: {error}") from error
        if (not isinstance(data, dict) or set(data) != {"version", "teacher", "recovery", "pins"}
                or type(data["version"]) is not int or data["version"] != 1
                or not isinstance(data["recovery"], str) or len(data["recovery"]) != 64
                or not _HEX.fullmatch(data["recovery"]) or not isinstance(data["pins"], dict)
                or any(not _ID.fullmatch(key) for key in data["pins"])):
            raise SaveError("Classroom security data is invalid or from a newer version; access is locked.")
        teacher = _record(data["teacher"])
        pins = {key: _record(record) for key, record in data["pins"].items()}
        return {"version": data["version"], "teacher": teacher, "recovery": data["recovery"], "pins": pins}

    def _write(self, data: SecurityData) -> None:
        try:
            self._file.atomic_replace(json.dumps(data, indent=2))
        except OSError as error:
            raise SaveError(f"Could not save classroom security data: {error}") from error

    def configured(self) -> bool:
        with self._file.exclusive():
            if not self.path.exists():
                return False
            self._read()
            return True

    def initialize(self, password: str, pin: str) -> str:
        _password(password)
        validate_pin(pin)
        with self._file.exclusive():
            if self.path.exists():
                raise ValueError("Classroom security is already configured.")
            recovery = secrets.token_urlsafe(24)
            self._write({"version": 1, "teacher": _hash(password),
                         "recovery": hashlib.sha256(recovery.encode()).hexdigest(),
                         "pins": {"default": _hash(pin)}})
            return recovery

    def verify_teacher(self, password: str) -> bool:
        if len(password) > 128:
            return False
        with self._file.exclusive():
            return _check(password, self._read()["teacher"])

    def verify_pin(self, identifier: str, pin: str) -> bool:
        if not _ID.fullmatch(identifier):
            raise ValueError("Invalid learner profile.")
        validate_pin(pin)
        with self._file.exclusive():
            record = self._read()["pins"].get(identifier)
            return record is not None and _check(pin, record)

    def set_pin(self, identifier: str, pin: str) -> None:
        if not _ID.fullmatch(identifier):
            raise ValueError("Invalid learner profile.")
        validate_pin(pin)
        with self._file.exclusive():
            data = self._read()
            data["pins"][identifier] = _hash(pin)
            self._write(data)

    def recover(self, code: str, password: str) -> str:
        _password(password)
        if len(code) > 128:
            raise ValueError("Invalid recovery code.")
        with self._file.exclusive():
            data = self._read()
            digest = hashlib.sha256(code.encode("utf-8")).hexdigest()
            if not secrets.compare_digest(digest, data["recovery"]):
                raise ValueError("Invalid recovery code.")
            replacement = secrets.token_urlsafe(24)
            data["teacher"] = _hash(password)
            data["recovery"] = hashlib.sha256(replacement.encode()).hexdigest()
            self._write(data)
            return replacement

    def rotate_recovery(self) -> str:
        with self._file.exclusive():
            data = self._read()
            replacement = secrets.token_urlsafe(24)
            data["recovery"] = hashlib.sha256(replacement.encode()).hexdigest()
            self._write(data)
            return replacement

    def fingerprint(self) -> bytes:
        try:
            return hashlib.sha256(self.path.read_bytes()).digest()
        except OSError as error:
            raise SaveError(f"Cannot read classroom security data; access is locked: {error}") from error
