"""Local fixed-task evidence, kept distinct from fresh story-question accuracy."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import math
import time

from curriculum.course import CourseLesson, Response, TASK_STAGES
from curriculum.extension_scope import ALGEBRA_I
from curriculum.standards import LEAF_STANDARDS
from learning import JSONValue


DAY = 86400
COURSE_IDS = ({s.id for s in LEAF_STANDARDS}
              | {f"ENRICH.{grade}" for grade in ("K", *range(1, 9))}
              | {"ALG." + s for unit in ALGEBRA_I for s in unit.standards})


def _count(value: JSONValue) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("Invalid course attempt count")
    return value


def _time(value: JSONValue) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or value < 0:
        raise ValueError("Invalid course timestamp")
    return float(value)


def task_fingerprint(lesson: CourseLesson, stage: str) -> str:
    return hashlib.sha256(repr(lesson.task(stage)).encode("utf-8")).hexdigest()


@dataclass
class StageEvidence:
    fingerprint: str
    attempts: int = 0
    successes: int = 0
    assisted_attempts: int = 0
    first_unaided: bool = False
    last_correct: bool = False
    pending_help: bool = False
    last_at: float = 0.0
    unaided_at: float = 0.0
    delayed_at: float = 0.0
    last_response: str = ""
    last_mistake: str = ""
    last_assisted: bool = False

    @classmethod
    def from_data(cls, data: JSONValue) -> StageEvidence:
        expected = set(cls.__dataclass_fields__)
        if not isinstance(data, dict) or set(data) != expected:
            raise ValueError("Invalid course stage fields")
        fingerprint = data["fingerprint"]
        if not isinstance(fingerprint, str) or len(fingerprint) != 64 or any(
            ch not in "0123456789abcdef" for ch in fingerprint
        ):
            raise ValueError("Invalid course task fingerprint")
        attempts, successes, assisted = (_count(data[key]) for key in ("attempts", "successes", "assisted_attempts"))
        if (successes > attempts or assisted > attempts or type(data["first_unaided"]) is not bool
                or type(data["last_correct"]) is not bool or type(data["pending_help"]) is not bool
                or type(data["last_assisted"]) is not bool):
            raise ValueError("Inconsistent course evidence")
        last_at, unaided_at, delayed_at = (_time(data[key]) for key in ("last_at", "unaided_at", "delayed_at"))
        if unaided_at > last_at or delayed_at > last_at or (
            (unaided_at or delayed_at or data["first_unaided"]) and not successes
        ) or (data["last_assisted"] and not assisted):
            raise ValueError("Inconsistent course timestamps")
        last_response, last_mistake = data["last_response"], data["last_mistake"]
        if not isinstance(last_response, str) or not isinstance(last_mistake, str) or any(
            len(value) > 1500 for value in (last_response, last_mistake)
        ):
            raise ValueError("Invalid course response summary")
        return cls(fingerprint, attempts, successes, assisted, data["first_unaided"], data["last_correct"], data["pending_help"],
                   last_at, unaided_at, delayed_at, last_response, last_mistake, data["last_assisted"])


class CourseProgress:
    def __init__(self) -> None:
        self.records: dict[str, dict[str, StageEvidence]] = {}
        self.study: dict[str, float] = {}

    @classmethod
    def from_data(cls, data: JSONValue) -> CourseProgress:
        if not isinstance(data, dict):
            raise ValueError("Course evidence must be an object")
        profile = cls()
        if not data:
            return profile
        if set(data) != {"lessons", "study"} or not isinstance(data["lessons"], dict) or not isinstance(data["study"], dict):
            raise ValueError("Invalid course evidence fields")
        for key, value in data["study"].items():
            if key not in COURSE_IDS:
                raise ValueError("Unknown studied lesson")
            profile.study[key] = _time(value)
        for key, stages in data["lessons"].items():
            if key not in COURSE_IDS or not isinstance(stages, dict) or not stages:
                raise ValueError("Invalid course lesson evidence")
            profile.records[key] = {}
            for stage, record in stages.items():
                if stage not in TASK_STAGES:
                    raise ValueError("Invalid course stage")
                profile.records[key][stage] = StageEvidence.from_data(record)
        return profile

    def to_data(self) -> dict[str, JSONValue]:
        lessons: dict[str, JSONValue] = {
            key: {stage: dict(asdict(record)) for stage, record in stages.items()}
            for key, stages in self.records.items()}
        return {"lessons": lessons, "study": dict(self.study)}

    def studied(self, lesson: CourseLesson, now: float | None = None) -> None:
        now = _time(time.time() if now is None else now)
        if now <= 0 or now < self.study.get(lesson.id, 0):
            raise ValueError("Invalid study timestamp")
        self.study[lesson.id] = now

    def evidence(self, lesson: CourseLesson, stage: str) -> StageEvidence | None:
        record = self.records.get(lesson.id, {}).get(stage)
        return record if record is not None and record.fingerprint == task_fingerprint(lesson, stage) else None

    def help_used(self, lesson: CourseLesson, stage: str) -> None:
        record = self.evidence(lesson, stage) or StageEvidence(task_fingerprint(lesson, stage))
        record.pending_help = True
        self.records.setdefault(lesson.id, {})[stage] = record

    def retention_due(self, lesson: CourseLesson, now: float | None = None) -> bool:
        now = _time(time.time() if now is None else now)
        independent, application = (self.evidence(lesson, stage) for stage in ("independent", "application"))
        if not independent or not application or not independent.unaided_at or not application.unaided_at:
            return False
        baseline = max(self.study.get(lesson.id, 0), independent.unaided_at, application.unaided_at,
                       *(record.last_at for stage in TASK_STAGES
                         if (record := self.evidence(lesson, stage)) is not None))
        return now >= baseline + DAY

    def record(self, lesson: CourseLesson, stage: str, correct: bool, response: Response,
               assisted: bool = False, now: float | None = None) -> StageEvidence:
        if stage not in TASK_STAGES or type(correct) is not bool or type(assisted) is not bool:
            raise ValueError("Invalid course attempt")
        now = _time(time.time() if now is None else now)
        if now <= 0:
            raise ValueError("Invalid attempt time")
        record = self.evidence(lesson, stage) or StageEvidence(task_fingerprint(lesson, stage))
        assisted = assisted or record.pending_help
        if now < record.last_at:
            raise ValueError("The clock moved backwards; this attempt cannot be saved as timed evidence")
        delayed = stage == "retention" and self.retention_due(lesson, now)
        record.attempts += 1
        record.successes += int(correct)
        record.assisted_attempts += int(assisted)
        record.pending_help = False
        record.last_at = now
        record.last_correct = correct
        record.last_assisted = assisted
        record.last_response = response.summary()
        if not correct:
            record.last_mistake = record.last_response
        if correct and not assisted and stage != "guided":
            record.unaided_at = now
            if record.attempts == 1:
                record.first_unaided = True
            if delayed:
                record.delayed_at = now
        self.records.setdefault(lesson.id, {})[stage] = record
        return record

    def status(self, lesson: CourseLesson, now: float | None = None) -> str:
        checks = [record for stage in TASK_STAGES if stage != "guided"
                  and (record := self.evidence(lesson, stage)) is not None and record.attempts]
        if checks and not max(checks, key=lambda record: record.last_at).last_correct:
            return "More practice needed"
        retention = self.evidence(lesson, "retention")
        if retention is not None and retention.delayed_at:
            return "Delayed check passed" if not self.retention_due(lesson, now) else "Review due"
        if self.retention_due(lesson, now):
            return "Review due"
        application = self.evidence(lesson, "application")
        if application is not None and application.unaided_at:
            return "Application checked"
        independent = self.evidence(lesson, "independent")
        if independent is not None and independent.unaided_at:
            return "Independent first try" if independent.first_unaided else "Unaided after practice"
        return "Practicing" if lesson.id in self.records else "Ready to explore"
