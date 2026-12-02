"""Conservative, source-separated follow-up for the equal-row array pilot."""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Literal, TypeGuard


ARRAY_SKILL = "2:Arrays as Addition"
ARRAY_LESSON = "2.OA.C.4"
ARRAY_SIGNAL = "array_add_dimensions"
DIAGNOSTIC_LIMIT = 20
DIAGNOSTIC_EXPOSURE_LIMIT = 100
DiagnosticStatus = Literal["probe", "instruction", "retest", "not_supported", "inconclusive",
                           "retest_correct", "retest_incorrect"]
STATUSES = ("probe", "instruction", "retest", "not_supported", "inconclusive",
            "retest_correct", "retest_incorrect")

STATUS_TEXT: dict[DiagnosticStatus, str] = {
    "probe": "A fresh follow-up is pending after one possible array error.",
    "instruction": "Two distinct first responses showed the same possible array error; guided equal-row practice is recommended.",
    "retest": "Guided equal-row practice was completed; a fresh check is pending.",
    "not_supported": "The follow-up did not repeat the same error pattern.",
    "inconclusive": "The follow-up was assisted, so its result is inconclusive.",
    "retest_correct": "The first response on the fresh post-practice check was correct.",
    "retest_incorrect": "The first response on the fresh post-practice check was incorrect.",
}


def _mapping(value: object) -> TypeGuard[dict[object, object]]:
    return isinstance(value, dict)


def _list(value: object) -> TypeGuard[list[object]]:
    return isinstance(value, list)


def _object_dict(value: object) -> TypeGuard[dict[str, object]]:
    return _mapping(value) and all(isinstance(key, str) for key in value)


def _status(value: object) -> TypeGuard[DiagnosticStatus]:
    return isinstance(value, str) and value in STATUSES


def _identity(value: object) -> str:
    if not isinstance(value, str) or (value and (
            len(value) != 64 or any(character not in "0123456789abcdef" for character in value))):
        raise ValueError("Invalid diagnostic mathematical identity")
    return value


def _timestamp(value: object) -> float:
    if (not isinstance(value, (int, float)) or isinstance(value, bool)
            or not math.isfinite(value) or not 0 <= value <= 253402300799):
        raise ValueError("Invalid diagnostic timestamp")
    return float(value)


@dataclass
class DiagnosticEpisode:
    status: DiagnosticStatus
    trigger_key: str
    trigger_at: float
    probe_key: str = ""
    probe_at: float = 0.0
    instruction_at: float = 0.0
    retest_key: str = ""
    retest_at: float = 0.0
    issued_keys: list[str] = field(default_factory=lambda: list[str]())
    active_key: str = ""

    @classmethod
    def from_data(cls, data: object) -> DiagnosticEpisode:
        if not _object_dict(data) or set(data) != set(cls.__dataclass_fields__):
            raise ValueError("Invalid diagnostic episode fields")
        status = data["status"]
        if not _status(status):
            raise ValueError("Invalid diagnostic episode status")
        trigger_key, probe_key, retest_key = (
            _identity(data[field]) for field in ("trigger_key", "probe_key", "retest_key"))
        active_key = _identity(data["active_key"])
        raw_issued = data["issued_keys"]
        if not _list(raw_issued) or len(raw_issued) > DIAGNOSTIC_EXPOSURE_LIMIT:
            raise ValueError("Invalid diagnostic exposure history")
        issued = [_identity(value) for value in raw_issued]
        if (any(not value for value in issued) or len(set(issued)) != len(issued)
                or trigger_key in issued or active_key and active_key not in issued
                or probe_key and probe_key not in issued or retest_key and retest_key not in issued
                or active_key and status not in ("probe", "retest")
                or active_key and active_key in (probe_key, retest_key)):
            raise ValueError("Inconsistent diagnostic exposure history")
        trigger_at, probe_at, instruction_at, retest_at = (
            _timestamp(data[field]) for field in ("trigger_at", "probe_at", "instruction_at", "retest_at"))
        if not trigger_key or not trigger_at or bool(probe_key) != bool(probe_at) or bool(retest_key) != bool(retest_at):
            raise ValueError("Incomplete diagnostic episode")
        if (probe_key and (probe_key == trigger_key or probe_at < trigger_at)
                or instruction_at and (not probe_at or instruction_at <= probe_at)
                or retest_key and (not instruction_at or retest_at <= instruction_at
                                   or retest_key in (trigger_key, probe_key))):
            raise ValueError("Inconsistent diagnostic sequence")
        if ((status == "probe" and (probe_key or instruction_at or retest_key))
                or (status == "instruction" and (not probe_key or instruction_at or retest_key))
                or (status == "retest" and (not probe_key or not instruction_at or retest_key))
                or (status == "not_supported" and (not probe_key or instruction_at or retest_key))
                or (status in ("retest_correct", "retest_incorrect") and not retest_key)
                or (status == "inconclusive" and (not probe_key or bool(instruction_at) != bool(retest_key)))):
            raise ValueError("Diagnostic status does not match its evidence")
        return cls(status, trigger_key, trigger_at, probe_key, probe_at, instruction_at, retest_key, retest_at,
                   issued, active_key)
