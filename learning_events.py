"""Versioned, source-specific evidence for Academy answer submissions."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import math

from learning import JSONValue

EVENT_VERSION = 2
LEGACY_FIELDS = frozenset({
    "version", "event_id", "source", "kind", "lesson_id", "stage", "form_id",
    "form_attempt", "timestamp", "correct", "assisted", "delayed", "fresh", "response",
})


def academy_event_id(form_id: str, attempt: int) -> str:
    return hashlib.sha256(f"academy:{form_id}:{attempt}".encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class AcademyAttempt:
    version: int
    event_id: str
    source: str
    kind: str
    lesson_id: str
    stage: str
    form_id: str
    form_definition: str
    mathematical_key: str
    family: str
    response_mode: str
    form_attempt: int
    timestamp: float
    correct: bool
    assisted: bool
    delayed: bool
    fresh: bool
    purpose: str
    diagnostic_result: str
    response: str

    @classmethod
    def from_data(cls, data: JSONValue) -> AcademyAttempt:
        if not isinstance(data, dict):
            raise ValueError("Invalid Academy event fields")
        if data.get("version") == 1 and frozenset(data) == LEGACY_FIELDS:
            data = dict(data, form_definition="", mathematical_key="", family="", response_mode="",
                        purpose="unknown", diagnostic_result="")
        if set(data) != set(cls.__dataclass_fields__):
            raise ValueError("Invalid Academy event fields")
        version, attempt, timestamp = data["version"], data["form_attempt"], data["timestamp"]
        event_id, form_id = data["event_id"], data["form_id"]
        definition, math_key = data["form_definition"], data["mathematical_key"]
        family, response_mode = data["family"], data["response_mode"]
        lesson, stage, purpose, response = data["lesson_id"], data["stage"], data["purpose"], data["response"]
        diagnostic_result = data["diagnostic_result"]
        correct, assisted, delayed, fresh = (data["correct"], data["assisted"], data["delayed"], data["fresh"])
        if (type(version) is not int or version not in (1, EVENT_VERSION)
                or data["source"] != "academy" or data["kind"] != "answer_submitted"
                or type(attempt) is not int or attempt < 1
                or not isinstance(timestamp, (int, float)) or isinstance(timestamp, bool)
                or not math.isfinite(timestamp) or timestamp <= 0
                or not isinstance(form_id, str) or len(form_id) != 64
                or any(ch not in "0123456789abcdef" for ch in form_id)
                or not isinstance(definition, str) or not isinstance(math_key, str)
                or not isinstance(family, str) or not isinstance(response_mode, str)
                or not isinstance(event_id, str) or event_id != academy_event_id(form_id, attempt)
                or not isinstance(lesson, str) or not lesson
                or not isinstance(stage, str) or not stage
                or not isinstance(purpose, str) or purpose not in ("unknown", "practice", "probe", "retest", "transfer")
                or not isinstance(response, str) or len(response) > 1500):
            raise ValueError("Invalid Academy event")
        if version == 1:
            if (definition, math_key, family, response_mode, purpose) != ("", "", "", "", "unknown"):
                raise ValueError("Invalid legacy Academy event provenance")
        elif (len(definition) != 64 or any(ch not in "0123456789abcdef" for ch in definition)
              or len(math_key) != 64 or any(ch not in "0123456789abcdef" for ch in math_key)
              or not family or len(family) > 80 or not response_mode or len(response_mode) > 80
              or purpose == "unknown"):
            raise ValueError("Invalid Academy event provenance")
        if (not isinstance(correct, bool) or not isinstance(assisted, bool)
                or not isinstance(delayed, bool) or not isinstance(fresh, bool)):
            raise ValueError("Invalid Academy event flags")
        if (delayed and stage != "retention") or (fresh and attempt != 1):
            raise ValueError("Inconsistent Academy event")
        allowed_results: dict[str, tuple[str, ...]] = {
            "unknown": ("",),
            "practice": ("",),
            "probe": ("pattern_supported", "pattern_not_supported", "inconclusive"),
            "retest": ("correct", "incorrect", "inconclusive"),
            "transfer": ("correct", "incorrect", "inconclusive"),
        }
        if (not isinstance(diagnostic_result, str) or diagnostic_result not in allowed_results[purpose]
                or (purpose not in ("unknown", "practice") and not fresh)
                or (assisted and purpose not in ("unknown", "practice") and diagnostic_result != "inconclusive")
                or (diagnostic_result == "pattern_supported" and correct)
                or (purpose in ("retest", "transfer") and diagnostic_result in ("correct", "incorrect")
                    and (diagnostic_result == "correct") != correct)):
            raise ValueError("Inconsistent Academy diagnostic result")
        return cls(version, event_id, "academy", "answer_submitted", lesson, stage, form_id,
                   definition, math_key, family, response_mode, attempt, float(timestamp),
                   correct, assisted, delayed, fresh, purpose, diagnostic_result, response)


@dataclass(frozen=True)
class AcademyEventSummary:
    attempts: int = 0
    correct: int = 0
    unaided: int = 0
    fresh_first: int = 0
    fresh_unaided: int = 0
    delayed_unaided: int = 0
    diagnostic_probes: int = 0
    supported_patterns: int = 0
    diagnostic_retests: int = 0
    retest_successes: int = 0
    transfer_checks: int = 0
    transfer_successes: int = 0
    inconclusive_checks: int = 0


def replay_academy_events(events: list[AcademyAttempt]) -> dict[tuple[str, str], AcademyEventSummary]:
    totals: dict[tuple[str, str], AcademyEventSummary] = {}
    seen: set[str] = set()
    last_attempt: dict[str, int] = {}
    for raw in events:
        event = AcademyAttempt.from_data(asdict(raw))
        if event.event_id in seen:
            raise ValueError("Duplicate Academy event")
        if event.form_attempt <= last_attempt.get(event.form_id, 0):
            raise ValueError("Academy events are out of order")
        seen.add(event.event_id)
        last_attempt[event.form_id] = event.form_attempt
        key = (event.lesson_id, event.stage)
        old = totals.get(key, AcademyEventSummary())
        totals[key] = AcademyEventSummary(
            attempts=old.attempts + 1,
            correct=old.correct + int(event.correct),
            unaided=old.unaided + int(event.correct and not event.assisted),
            fresh_first=old.fresh_first + int(event.fresh),
            fresh_unaided=old.fresh_unaided + int(event.fresh and event.correct and not event.assisted),
            delayed_unaided=old.delayed_unaided + int(event.delayed and event.correct and not event.assisted),
            diagnostic_probes=old.diagnostic_probes + int(event.purpose == "probe"),
            supported_patterns=old.supported_patterns + int(event.diagnostic_result == "pattern_supported"),
            diagnostic_retests=old.diagnostic_retests + int(event.purpose == "retest"),
            retest_successes=old.retest_successes + int(event.purpose == "retest" and event.diagnostic_result == "correct"),
            transfer_checks=old.transfer_checks + int(event.purpose == "transfer"),
            transfer_successes=old.transfer_successes + int(event.purpose == "transfer" and event.diagnostic_result == "correct"),
            inconclusive_checks=old.inconclusive_checks + int(event.diagnostic_result == "inconclusive"))
    return totals
