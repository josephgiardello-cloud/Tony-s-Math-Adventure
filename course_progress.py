"""Local Academy evidence, with separate fixed-form and novel-form provenance."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import math
import time
import random

from curriculum.course import CourseLesson, Response, TASK_STAGES, check
from curriculum.assessments import Assessment, PARAMETER_STAGES, binding_for, build, choose, definition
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
    task = lesson.task(stage)
    signature = repr(task)
    if task.answer_denominators:
        signature += repr(task.answer_denominators)
    if task.answer_formats:
        signature += repr(("answer_formats", task.answer_formats))
    if task.answer_multiples:
        signature += repr(("answer_multiples", task.answer_multiples))
    if task.decomposition_total is not None:
        signature += repr(("decomposition_total", task.decomposition_total))
    if task.one_to_one:
        signature += repr(("one_to_one", True))
    if task.collection:
        signature += repr(("collection", task.collection))
    if task.collection_groups:
        signature += repr(("collection_groups", True))
    if task.clock:
        signature += repr(("clock", task.clock))
    if task.ruler:
        signature += repr(("ruler", task.ruler))
    if task.row_equation:
        signature += repr(("row_equation", task.row_equation, task.show_array))
    if task.order_dependencies:
        signature += repr(("order_dependencies", task.order_dependencies))
    if task.vertical_split:
        signature += repr(("vertical_split", task.vertical_split))
    if task.blue_tens_rows:
        signature += repr(("blue_tens_rows", task.blue_tens_rows))
    return hashlib.sha256(signature.encode("utf-8")).hexdigest()


def _digest(value: JSONValue) -> str:
    if not isinstance(value, str) or len(value) != 64 or any(ch not in "0123456789abcdef" for ch in value):
        raise ValueError("Invalid assessment identity")
    return value


@dataclass
class FormState:
    lesson_id: str
    stage: str
    definition: str
    family: str
    mathematical_key: str
    parameters: tuple[int, ...]
    issued_at: float
    attempts: int = 0
    pending_help: bool = False
    completed: bool = False
    delayed_eligible: bool = False

    @property
    def id(self) -> str:
        return hashlib.sha256(repr((self.lesson_id, self.stage, self.definition, self.mathematical_key)).encode()).hexdigest()

    def to_data(self) -> dict[str, JSONValue]:
        data: dict[str, JSONValue] = dict(asdict(self))
        data["parameters"] = list(self.parameters)
        return data

    @classmethod
    def from_data(cls, data: JSONValue) -> FormState:
        if not isinstance(data, dict) or set(data) != set(cls.__dataclass_fields__):
            raise ValueError("Invalid assessment form fields")
        key, stage, family, parameters = data["lesson_id"], data["stage"], data["family"], data["parameters"]
        if (not isinstance(key, str) or key not in COURSE_IDS or stage not in TASK_STAGES
                or not isinstance(family, str) or not family or len(family) > 80
                or not isinstance(parameters, list) or len(parameters) > 6
                or any(type(value) is not int or abs(value) > 10**9 for value in parameters)):
            raise ValueError("Invalid assessment form")
        pending, completed, delayed = data["pending_help"], data["completed"], data["delayed_eligible"]
        if type(pending) is not bool or type(completed) is not bool or type(delayed) is not bool:
            raise ValueError("Invalid assessment form flags")
        if (family == "fixed") != (not parameters):
            raise ValueError("Fixed and generated assessment provenance disagree")
        return cls(key, stage, _digest(data["definition"]), family, _digest(data["mathematical_key"]),
                   tuple(value for value in parameters if type(value) is int), _time(data["issued_at"]),
                   _count(data["attempts"]), pending, completed, delayed)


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
    instance_id: str = ""
    last_first_unaided: bool = False
    fresh_first_attempts: int = 0
    fresh_first_correct: int = 0
    fresh_unaided: int = 0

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
        instance = data["instance_id"]
        if not isinstance(instance, str) or (instance and _digest(instance) != instance) or type(data["last_first_unaided"]) is not bool:
            raise ValueError("Invalid latest form evidence")
        fresh_attempts, fresh_correct, fresh_unaided = (_count(data[key]) for key in
                                                       ("fresh_first_attempts", "fresh_first_correct", "fresh_unaided"))
        if not fresh_unaided <= fresh_correct <= fresh_attempts <= attempts or fresh_correct > successes:
            raise ValueError("Inconsistent fresh assessment counts")
        if data["last_first_unaided"] and (not attempts or not data["last_correct"] or data["last_assisted"]):
            raise ValueError("Inconsistent first-form result")
        return cls(fingerprint, attempts, successes, assisted, data["first_unaided"], data["last_correct"], data["pending_help"],
                   last_at, unaided_at, delayed_at, last_response, last_mistake, data["last_assisted"],
                   instance, data["last_first_unaided"], fresh_attempts, fresh_correct, fresh_unaided)


class CourseProgress:
    def __init__(self) -> None:
        self.records: dict[str, dict[str, StageEvidence]] = {}
        self.study: dict[str, float] = {}
        self.forms: dict[str, FormState] = {}
        self.active: dict[str, dict[str, str]] = {}

    @classmethod
    def from_data(cls, data: JSONValue) -> CourseProgress:
        if not isinstance(data, dict):
            raise ValueError("Course evidence must be an object")
        profile = cls()
        if not data:
            return profile
        if (set(data) != {"lessons", "study", "forms", "active"} or not isinstance(data["lessons"], dict)
                or not isinstance(data["study"], dict) or not isinstance(data["forms"], dict)
                or not isinstance(data["active"], dict)):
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
        for identifier, raw in data["forms"].items():
            state = FormState.from_data(raw)
            if identifier != state.id:
                raise ValueError("Assessment form identity mismatch")
            profile.forms[identifier] = state
        for key, stages in data["active"].items():
            if key not in COURSE_IDS or not isinstance(stages, dict):
                raise ValueError("Invalid active assessment")
            profile.active[key] = {}
            for stage, identifier in stages.items():
                if (stage not in PARAMETER_STAGES or not isinstance(identifier, str) or identifier not in profile.forms
                        or profile.forms[identifier].lesson_id != key or profile.forms[identifier].stage != stage
                        or profile.forms[identifier].family == "fixed"):
                    raise ValueError("Invalid active assessment reference")
                profile.active[key][stage] = identifier
        for key, stages in profile.records.items():
            for stage, record in stages.items():
                if record.instance_id:
                    state = profile.forms.get(record.instance_id)
                    if state is None or state.lesson_id != key or state.stage != stage or state.attempts > record.attempts:
                        raise ValueError("Latest evidence references an inconsistent form")
        return profile

    def to_data(self) -> dict[str, JSONValue]:
        lessons: dict[str, JSONValue] = {
            key: {stage: dict(asdict(record)) for stage, record in stages.items()}
            for key, stages in self.records.items()}
        active: dict[str, JSONValue] = {key: dict(stages) for key, stages in self.active.items()}
        return {"lessons": lessons, "study": dict(self.study),
                "forms": {key: state.to_data() for key, state in self.forms.items()}, "active": active}

    def studied(self, lesson: CourseLesson, now: float | None = None) -> None:
        now = _time(time.time() if now is None else now)
        if now <= 0 or now < max((self.study.get(lesson.id, 0),
                                 *(record.last_at for record in self.records.get(lesson.id, {}).values()))):
            raise ValueError("Invalid study timestamp")
        self.study[lesson.id] = now

    def evidence(self, lesson: CourseLesson, stage: str) -> StageEvidence | None:
        record = self.records.get(lesson.id, {}).get(stage)
        if record is None or record.fingerprint != task_fingerprint(lesson, stage):
            return None
        state = self.forms.get(record.instance_id)
        if state is not None and state.family != "fixed" and (
            binding_for(lesson) is None or state.definition != definition(lesson, stage)
        ):
            return None
        return record

    def _fixed(self, lesson: CourseLesson, stage: str) -> FormState:
        fingerprint = task_fingerprint(lesson, stage)
        state = FormState(lesson.id, stage, fingerprint, "fixed", fingerprint, (), 0)
        if state.id not in self.forms:
            old = self.records.get(lesson.id, {}).get(stage)
            if old is not None and old.fingerprint == fingerprint and not old.instance_id:
                state.attempts, state.pending_help, state.completed = old.attempts, old.pending_help, bool(old.successes)
            self.forms[state.id] = state
        return self.forms[state.id]

    def _aggregate(self, lesson: CourseLesson, stage: str) -> StageEvidence:
        fingerprint = task_fingerprint(lesson, stage)
        record = self.records.get(lesson.id, {}).get(stage)
        if record is not None and record.fingerprint == fingerprint:
            if binding_for(lesson) is None or self.evidence(lesson, stage) is not None:
                return record
        return StageEvidence(fingerprint)

    def _instance(self, lesson: CourseLesson, stage: str, instance: Assessment | None) -> FormState:
        if instance is None:
            return self._fixed(lesson, stage)
        if (instance.lesson_id != lesson.id or instance.stage != stage
                or self.active.get(lesson.id, {}).get(stage) != instance.id
                or instance != build(lesson, stage, instance.parameters)):
            raise ValueError("This assessment is not the active validated form; reopen the lesson")
        return self.forms[instance.id]

    def offer(self, lesson: CourseLesson, stage: str, *, new: bool = False,
              now: float | None = None, rng: random.Random | None = None) -> Assessment | None:
        if stage not in PARAMETER_STAGES or binding_for(lesson) is None:
            return None
        now = _time(time.time() if now is None else now)
        if now <= 0 or now < max((self.study.get(lesson.id, 0),
                                 *(record.last_at for record in self.records.get(lesson.id, {}).values()))):
            raise ValueError("Invalid assessment issue time")
        current = self.forms.get(self.active.get(lesson.id, {}).get(stage, ""))
        valid = current is not None and current.definition == definition(lesson, stage)
        if valid and current is not None and not new and not current.completed:
            return self._resume(lesson, current)
        related_group = lesson.id in ("3.OA.A.3", "3.OA.A.4")
        seen = {state.mathematical_key for state in self.forms.values()
                if state.family != "fixed" and (state.lesson_id == lesson.id or
                   (related_group and state.lesson_id in ("3.OA.A.3", "3.OA.A.4")))}
        instance = choose(lesson, stage, seen, rng)
        if instance is None:
            if valid and current is not None:
                return self._resume(lesson, current)
            raise ValueError("All reviewed fresh forms for this lesson have been seen. Use its clearly labeled authored practice.")
        self._fixed(lesson, stage)
        delayed = stage == "retention" and self.retention_due(lesson, now)
        self.forms[instance.id] = FormState(lesson.id, stage, instance.definition, instance.family,
            instance.mathematical_key, instance.parameters, now, delayed_eligible=delayed)
        self.active.setdefault(lesson.id, {})[stage] = instance.id
        if not delayed:
            self.studied(lesson, now)
        return instance

    @staticmethod
    def _resume(lesson: CourseLesson, state: FormState) -> Assessment:
        instance = build(lesson, state.stage, state.parameters)
        if instance.id != state.id or instance.family != state.family:
            raise ValueError("Saved assessment provenance does not match the reviewed generator")
        return instance

    def help_used(self, lesson: CourseLesson, stage: str, instance: Assessment | None = None) -> None:
        self._instance(lesson, stage, instance).pending_help = True
        record = self._aggregate(lesson, stage)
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
               assisted: bool = False, now: float | None = None, *, instance: Assessment | None = None) -> StageEvidence:
        if stage not in TASK_STAGES or type(correct) is not bool or type(assisted) is not bool:
            raise ValueError("Invalid course attempt")
        now = _time(time.time() if now is None else now)
        if now <= 0:
            raise ValueError("Invalid attempt time")
        state = self._instance(lesson, stage, instance)
        if instance is not None and correct != check(instance.task, response):
            raise ValueError("The submitted result does not match this assessment's response")
        record = self._aggregate(lesson, stage)
        assisted = assisted or state.pending_help
        if now < max(record.last_at, state.issued_at):
            raise ValueError("The clock moved backwards; this attempt cannot be saved as timed evidence")
        first = state.attempts == 0
        delayed = (stage == "retention" and self.retention_due(lesson, now)
                   and (instance is None or (state.delayed_eligible and first)))
        state.attempts += 1
        state.pending_help = False
        state.completed = state.completed or correct
        record.attempts += 1
        record.successes += int(correct)
        record.assisted_attempts += int(assisted)
        record.pending_help = False
        record.last_at = now
        record.last_correct = correct
        record.last_assisted = assisted
        record.instance_id = state.id
        record.last_first_unaided = first and correct and not assisted and stage != "guided"
        if instance is not None and first:
            record.fresh_first_attempts += 1
            record.fresh_first_correct += int(correct)
            record.fresh_unaided += int(correct and not assisted)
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
