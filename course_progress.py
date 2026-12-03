"""Local Academy evidence, with separate fixed-form and novel-form provenance."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import math
import re
import time
import random
import uuid
from fractions import Fraction

from curriculum.course import CourseLesson, Response, TASK_STAGES, check
from curriculum.core import numeric_value
from curriculum.assessments import Assessment, PARAMETER_STAGES, binding_for, definition
from curriculum.skill_engine import rebuild_challenge as build, select_challenge as choose
from curriculum.extension_scope import ALGEBRA_I
from curriculum.standards import LEAF_STANDARDS
from diagnostics import (DIAGNOSTIC_LIMIT, DIAGNOSTIC_PATTERNS, OPERATION_UNRESOLVED, PATTERN_INSTRUCTION,
                         OperationEpisode, TransferAttempt, diagnostic_text)
from learning import JSONValue
from learning_events import AcademyActivity, AcademyAttempt, EVENT_VERSION, academy_event_id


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
    if task.answer_fraction_denominators:
        signature += repr(("answer_fraction_denominators", task.answer_fraction_denominators))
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
    if task.strip_partitions:
        signature += repr(("strip_partitions", task.strip_partitions))
    if task.fraction_area_model:
        signature += repr(("fraction_area_model", task.fraction_area_model))
    if task.partition_choices:
        signature += repr(("partition_choices", task.partition_choices))
    if task.solution_relation:
        signature += repr(("solution_relation", task.solution_relation))
    return hashlib.sha256(signature.encode("utf-8")).hexdigest()


def instruction_fingerprint(lesson: CourseLesson, stage: str,
                            diagnostic_content: tuple[str, ...] = ()) -> str:
    if stage not in ("discover", "teaching", "worked"):
        raise ValueError("Invalid instructional stage")
    content = (lesson.discover if stage == "discover" else
               (lesson.teaching, lesson.misconception, diagnostic_content)
               if stage == "teaching" else lesson.worked)
    return hashlib.sha256(repr((lesson.id, stage, content)).encode("utf-8")).hexdigest()


def _digest(value: JSONValue) -> str:
    if not isinstance(value, str) or len(value) != 64 or any(ch not in "0123456789abcdef" for ch in value):
        raise ValueError("Invalid assessment identity")
    return value


def _diagnostic_eligible(family: str, stage: str, parameters: tuple[int, ...],
                         pattern: str, variant: int) -> bool:
    if pattern == "opposite_operation" and family in ("binary", "decimal") and len(parameters) == 3:
        op, a, b = parameters
        return op == variant and b != 0 and (op != 0 or a >= b)
    if pattern == "opposite_operation" and family == "kindergarten_story" and stage == "independent" and len(parameters) == 2:
        a, b = parameters
        form = ((a + b) * 7 + min(a, b) * 11) % 6
        return (variant == 0 and ((form == 0 and b > 0 and a >= b)
                                  or (form == 5 and a > 0 and b >= a))
                or variant == 1 and form in (1, 2, 3, 4) and a > 0)
    if pattern == "count_off_one":
        return family in ("cardinality", "count_collection") and stage == "independent" and len(parameters) == 1
    if pattern == "omit_leftover":
        return (family == "make_ten_strategy" and stage == "independent" and len(parameters) == 2
                and variant == 0 and parameters[0] + parameters[1] > 10)
    if pattern == "reverse_comparison":
        return (family == "compare_three_digit" and stage in ("independent", "application")
                and len(parameters) == 2 and variant == 0 and parameters[0] != parameters[1])
    if pattern == "decimal_shift":
        return (family == "decimal_place" and stage in ("independent", "application") and len(parameters) == 3
                and parameters[2] == (1000 if variant == 0 else 100))
    if pattern == "fraction_add_parts":
        if family != "fraction_add" or stage not in ("independent", "application") or len(parameters) != 5:
            return False
        op, a, b, c, d = parameters
        return (variant == 0 and op == 0 and 0 < a < b and 0 < c < d and b != d
                and Fraction(a + c, b + d) != Fraction(a, b) + Fraction(c, d))
    return False


def _diagnostic_usable(instance: Assessment, response: Response, pattern: str) -> bool:
    if pattern == "reverse_comparison":
        if instance.stage == "independent":
            return len(response.entries) == 1 and response.entries[0].strip() in ("<", ">", "=")
        return len(response.indices) == 1 and 0 <= response.indices[0] < len(instance.task.cards)
    count = 3 if pattern == "omit_leftover" else 1
    if len(response.entries) != count or any(numeric_value(value) is None for value in response.entries):
        return False
    for value, answer_format in zip(response.entries, instance.task.answer_formats):
        if answer_format == "numeral" and re.fullmatch(r"\s*\d+\s*", value) is None:
            return False
        if answer_format == "decimal" and re.fullmatch(r"\s*[+−-]?(?:\d+\.\d+|\.\d+)\s*", value) is None:
            return False
    return True


def _diagnostic_matches(instance: Assessment, response: Response, pattern: str, variant: int) -> bool:
    p = instance.parameters
    if not _diagnostic_eligible(instance.family, instance.stage, p, pattern, variant):
        return False
    if not _diagnostic_usable(instance, response, pattern):
        return False
    if pattern == "reverse_comparison":
        a, b = p
        if instance.stage == "independent":
            return response.entries[0].strip() == (">" if a < b else "<")
        return instance.task.cards[response.indices[0]] == ("Tony has more" if a < b else "Mia has more")
    values = [numeric_value(value) for value in response.entries]
    if pattern == "count_off_one":
        return values[0] == p[0] + (-1 if variant == 0 else 1)
    if pattern == "decimal_shift":
        whole, numerator, _ = p
        return values[0] == whole + Fraction(numerator, 100 if variant == 0 else 1000)
    if pattern == "fraction_add_parts":
        _, a, b, c, d = p
        return values[0] == Fraction(a + c, b + d)
    if pattern == "omit_leftover":
        a, b = p
        return values == [10 - a, a + b - 10, 10]
    if instance.family == "kindergarten_story":
        a, b = p
        form = ((a + b) * 7 + min(a, b) * 11) % 6
        opposite = (a - b if form == 0 else b - a) if variant == 0 else a + b + a
        return values[0] == opposite
    op, a, b = p
    opposite = a - b if op == 0 else a + b
    return values[0] == Fraction(opposite, 100 if instance.family == "decimal" else 1)


def _transfer_eligible(family: str, parameters: tuple[int, ...], episode: OperationEpisode) -> bool:
    if family == "kindergarten_story" and len(parameters) == 2:
        a, b = parameters
        form = (((a + b) * 7 + min(a, b) * 11) % 6 + 1) % 6
        return a > 0 and b > 0 and ((form in (0, 5)) == (episode.operation == 0))
    return _diagnostic_eligible(family, episode.stage, parameters, episode.pattern, episode.operation)


def _transfer_usable(instance: Assessment, response: Response) -> bool:
    task = instance.task
    if task.kind == "select":
        return len(response.indices) == 1 and 0 <= response.indices[0] < len(task.cards)
    if task.kind == "tiles":
        return bool(response.cells) and all(0 <= x < task.columns and 0 <= y < task.rows
                                            and 1 <= color <= len(task.counts)
                                            for (x, y), color in response.cells.items())
    if task.kind != "entry" or len(response.entries) != len(task.answers):
        return False
    if instance.family == "compare_three_digit":
        return len(response.entries) == 1 and response.entries[0].strip() in ("<", ">", "=")
    for index, value in enumerate(response.entries):
        if numeric_value(value) is None:
            return False
        answer_format = task.answer_formats[index] if task.answer_formats else "any"
        if answer_format == "numeral" and re.fullmatch(r"\s*\d+\s*", value) is None:
            return False
        if answer_format == "decimal" and re.fullmatch(r"\s*[+−-]?(?:\d+\.\d+|\.\d+)\s*", value) is None:
            return False
    return True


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
                or not isinstance(parameters, list) or len(parameters) > 9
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


def current_unaided(record: StageEvidence | None) -> bool:
    return bool(record and record.attempts and record.last_correct and not record.pending_help
                and not record.last_assisted
                and record.unaided_at and record.unaided_at == record.last_at)


class CourseProgress:
    def __init__(self) -> None:
        self.records: dict[str, dict[str, StageEvidence]] = {}
        self.study: dict[str, float] = {}
        self.forms: dict[str, FormState] = {}
        self.active: dict[str, dict[str, str]] = {}
        self.diagnostics: dict[str, list[OperationEpisode]] = {}
        self.events: list[AcademyAttempt] = []
        self.activities: list[AcademyActivity] = []
        self._event_ids: set[str] = set()

    @classmethod
    def from_data(cls, data: JSONValue) -> CourseProgress:
        if not isinstance(data, dict):
            raise ValueError("Course evidence must be an object")
        profile = cls()
        if not data:
            return profile
        if (not {"lessons", "study", "forms", "active"} <= set(data)
                or set(data) - {"lessons", "study", "forms", "active", "diagnostics", "events", "activities"}
                or not isinstance(data["lessons"], dict)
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
        raw_events = data.get("events", [])
        if not isinstance(raw_events, list):
            raise ValueError("Invalid Academy event history")
        last_attempt: dict[str, int] = {}
        for raw in raw_events:
            event = AcademyAttempt.from_data(raw)
            state = profile.forms.get(event.form_id)
            if (state is None or state.lesson_id != event.lesson_id or state.stage != event.stage
                    or (event.version >= 2 and (state.definition != event.form_definition
                        or state.mathematical_key != event.mathematical_key or state.family != event.family))
                    or event.timestamp < state.issued_at or event.form_attempt > state.attempts
                    or event.form_attempt <= last_attempt.get(event.form_id, 0)
                    or event.fresh != (state.family != "fixed" and event.form_attempt == 1)
                    or (event.delayed and state.family != "fixed"
                        and (not state.delayed_eligible or event.form_attempt != 1))
                    or (event.correct and not state.completed)
                    or event.event_id in profile._event_ids):
                raise ValueError("Academy event does not match its form history")
            record = profile.records.get(event.lesson_id, {}).get(event.stage)
            if (record is not None and record.instance_id == event.form_id
                    and event.form_attempt == state.attempts
                    and (event.timestamp != record.last_at
                         or event.correct != record.last_correct or event.assisted != record.last_assisted
                         or event.response != record.last_response
                         or (event.form_attempt == 1 and event.correct and not event.assisted
                             and event.stage != "guided") != record.last_first_unaided)):
                raise ValueError("Academy event disagrees with latest stage evidence")
            profile.events.append(event)
            profile._event_ids.add(event.event_id)
            last_attempt[event.form_id] = event.form_attempt
        raw_activities = data.get("activities", [])
        if not isinstance(raw_activities, list):
            raise ValueError("Invalid Academy activity history")
        activity_ids: set[str] = set()
        for raw in raw_activities:
            activity = AcademyActivity.from_data(raw)
            if activity.lesson_id not in COURSE_IDS or activity.event_id in activity_ids:
                raise ValueError("Invalid or duplicate Academy activity")
            if activity.form_id:
                state = profile.forms.get(activity.form_id)
                if (state is None or state.lesson_id != activity.lesson_id or state.stage != activity.stage
                        or state.definition != activity.content_id):
                    raise ValueError("Academy activity does not match its form")
            if activity.diagnostic_pattern and activity.diagnostic_pattern != DIAGNOSTIC_PATTERNS.get(activity.lesson_id):
                raise ValueError("Academy activity diagnostic does not match its objective")
            profile.activities.append(activity)
            activity_ids.add(activity.event_id)
        raw_diagnostics = data.get("diagnostics", {})
        if not isinstance(raw_diagnostics, dict):
            raise ValueError("Invalid Academy diagnostics")
        for key, raw_episodes in raw_diagnostics.items():
            if (key not in DIAGNOSTIC_PATTERNS or not isinstance(raw_episodes, list)
                    or not 1 <= len(raw_episodes) <= DIAGNOSTIC_LIMIT):
                raise ValueError("Invalid Academy diagnostic history")
            episodes = [OperationEpisode.from_data(raw) for raw in raw_episodes]
            for index, episode in enumerate(episodes):
                if episode.pattern != DIAGNOSTIC_PATTERNS[key]:
                    raise ValueError("Operation diagnostic pattern does not match the objective")
                if index < len(episodes) - 1 and episode.status in ("probe", "instruction", "retest",
                                                                    "transfer", "transfer_support"):
                    raise ValueError("An earlier operation diagnostic is still pending")
                identities: set[str] = set()
                trigger = profile.forms.get(episode.trigger_id)
                if trigger is None:
                    raise ValueError("Operation diagnostic trigger is missing")
                references = [(episode.trigger_id, episode.stage, episode.trigger_at),
                              (episode.probe_id, episode.stage, episode.probe_at),
                              (episode.retest_id, episode.stage, episode.retest_at)]
                references.extend((item.form_id, episode.transfer_stage, item.at) for item in episode.transfers)
                active_stage = episode.transfer_stage if episode.status == "transfer" else episode.stage
                references.append((episode.active_id, active_stage, 0.0))
                transfer_definition = ""
                for identifier, expected_stage, recorded_at in references:
                    if not identifier:
                        continue
                    state = profile.forms.get(identifier)
                    is_transfer = expected_stage == episode.transfer_stage
                    if (state is None or state.lesson_id != key or state.stage != expected_stage
                            or state.family != trigger.family
                            or (identifier == episode.active_id and state.attempts != 0)
                            or (identifier != episode.active_id and state.attempts == 0)):
                        raise ValueError("Operation diagnostic references an inconsistent form")
                    if is_transfer:
                        if not _transfer_eligible(state.family, state.parameters, episode):
                            raise ValueError("Transfer form does not match the diagnostic context")
                        if transfer_definition and state.definition != transfer_definition:
                            raise ValueError("Transfer assessment definitions do not match")
                        transfer_definition = state.definition
                    elif (state.definition != trigger.definition
                          or not _diagnostic_eligible(state.family, state.stage, state.parameters,
                                                      episode.pattern, episode.operation)):
                        raise ValueError("Operation diagnostic form does not match its trigger")
                    if (recorded_at and recorded_at < state.issued_at
                            or is_transfer and state.issued_at < episode.retest_at):
                        raise ValueError("Operation diagnostic response precedes form issue")
                    if state.mathematical_key in identities:
                        raise ValueError("Operation diagnostic repeats mathematics")
                    identities.add(state.mathematical_key)
                if episode.active_id and profile.active.get(key, {}).get(active_stage) != episode.active_id:
                    raise ValueError("Operation diagnostic is not the active assessment")
            profile.diagnostics[key] = episodes
        return profile

    def to_data(self) -> dict[str, JSONValue]:
        lessons: dict[str, JSONValue] = {
            key: {stage: dict(asdict(record)) for stage, record in stages.items()}
            for key, stages in self.records.items()}
        active: dict[str, JSONValue] = {key: dict(stages) for key, stages in self.active.items()}
        result: dict[str, JSONValue] = {"lessons": lessons, "study": dict(self.study),
                "forms": {key: state.to_data() for key, state in self.forms.items()}, "active": active}
        if self.diagnostics:
            result["diagnostics"] = {key: [dict(asdict(episode)) for episode in episodes]
                                     for key, episodes in self.diagnostics.items()}
        if self.events:
            result["events"] = [dict(asdict(event)) for event in self.events]
        if self.activities:
            result["activities"] = [dict(asdict(activity)) for activity in self.activities]
        return result

    def studied(self, lesson: CourseLesson, now: float | None = None) -> None:
        now = _time(time.time() if now is None else now)
        if now <= 0 or now < max((self.study.get(lesson.id, 0),
                                 *(record.last_at for record in self.records.get(lesson.id, {}).values()))):
            raise ValueError("Invalid study timestamp")
        self.study[lesson.id] = now

    def viewed(self, lesson: CourseLesson, stage: str, now: float | None = None) -> None:
        if stage not in ("discover", "teaching", "worked"):
            raise ValueError("Invalid instructional stage")
        now = _time(time.time() if now is None else now)
        episode = self.operation_episode(lesson)
        pending = stage == "teaching" and episode is not None and episode.status == "instruction"
        pattern = episode.pattern if pending and episode is not None else ""
        previous = episode.teaching_at if pending and episode is not None else 0
        self.studied(lesson, now)
        if stage == "teaching":
            self.operation_instruction_viewed(lesson, now)
        status = ("unavailable" if pending and episode is not None and episode.status == "unavailable" else
                  "already_started" if pending and previous else "started" if pending else "none")
        diagnostic_content = ((diagnostic_text(episode), PATTERN_INSTRUCTION[episode.pattern])
                              if stage == "teaching" and episode is not None and episode.status == "instruction"
                              else ())
        content_id = instruction_fingerprint(lesson, stage, diagnostic_content)
        self.activities.append(AcademyActivity(1, uuid.uuid4().hex, "academy", "stage_opened",
                                              lesson.id, stage, "", content_id, now, pattern, status))

    def operation_episode(self, lesson: CourseLesson) -> OperationEpisode | None:
        episodes = self.diagnostics.get(lesson.id, [])
        return episodes[-1] if episodes else None

    def operation_instruction_viewed(self, lesson: CourseLesson, now: float | None = None) -> None:
        episode = self.operation_episode(lesson)
        if episode is None or episode.status != "instruction" or episode.teaching_at:
            return
        if not self._operation_current(lesson, episode):
            episode.status = "unavailable"
            return
        now = _time(time.time() if now is None else now)
        if now < episode.probe_at:
            raise ValueError("The clock moved backwards; instruction cannot be recorded")
        episode.teaching_at = now

    def _operation_current(self, lesson: CourseLesson, episode: OperationEpisode) -> bool:
        binding = binding_for(lesson)
        if binding is None:
            return False
        identifiers = (episode.trigger_id, episode.probe_id, episode.retest_id, episode.active_id,
                       *(item.form_id for item in episode.transfers))
        return all(self.forms[identifier].definition == definition(lesson, self.forms[identifier].stage)
                   and self.forms[identifier].family == binding.family for identifier in identifiers if identifier)

    def _operation_offer(self, lesson: CourseLesson, stage: str, episode: OperationEpisode,
                         now: float, new: bool, rng: random.Random | None) -> Assessment:
        binding = binding_for(lesson)
        if binding is None or not self._operation_current(lesson, episode):
            episode.active_id = ""
            episode.status = "transfer_unavailable" if episode.status == "transfer" else "unavailable"
            raise ValueError("The reviewed diagnostic assessment has changed; this follow-up is unavailable.")
        if episode.active_id and not new:
            state = self.forms[episode.active_id]
            if state.definition == definition(lesson, stage):
                return self._resume(lesson, state)
        episode.active_id = ""
        seen = {state.mathematical_key for state in self.forms.values()
                if state.family != "fixed" and state.lesson_id == lesson.id}
        def eligible(parameters: tuple[int, ...]) -> bool:
            return (_transfer_eligible(binding.family, parameters, episode) if episode.status == "transfer"
                    else _diagnostic_eligible(binding.family, stage, parameters, episode.pattern, episode.operation))

        instance = choose(lesson, stage, seen, rng, parameter_filter=eligible)
        if instance is None:
            episode.status = "transfer_unavailable" if episode.status == "transfer" else "unavailable"
            raise ValueError("No unseen diagnostic mathematics remains. Use authored practice; this follow-up is unavailable.")
        self._fixed(lesson, stage)
        self.forms[instance.id] = FormState(lesson.id, stage, instance.definition, instance.family,
                                           instance.mathematical_key, instance.parameters, now)
        self.active.setdefault(lesson.id, {})[stage] = instance.id
        episode.active_id = instance.id
        self.studied(lesson, now)
        return instance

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
        if stage not in PARAMETER_STAGES:
            return None
        episode = self.operation_episode(lesson)
        pending = episode is not None and (
            episode.stage == stage and episode.status in ("probe", "retest")
            or episode.transfer_stage == stage and episode.status == "transfer")
        if not pending and binding_for(lesson) is None:
            return None
        now = _time(time.time() if now is None else now)
        if now <= 0 or now < max((self.study.get(lesson.id, 0),
                                 *(record.last_at for record in self.records.get(lesson.id, {}).values()))):
            raise ValueError("Invalid assessment issue time")
        if pending and episode is not None:
            return self._operation_offer(lesson, stage, episode, now, new, rng)
        current = self.forms.get(self.active.get(lesson.id, {}).get(stage, ""))
        valid = current is not None and current.definition == definition(lesson, stage)
        if valid and current is not None and not new and not current.completed:
            return self._resume(lesson, current)
        related_group = lesson.id in ("3.OA.A.3", "3.OA.A.4")
        seen = {state.mathematical_key for state in self.forms.values()
                if state.family != "fixed" and (state.lesson_id == lesson.id or
                   (related_group and state.lesson_id in ("3.OA.A.3", "3.OA.A.4")))}
        independent = self.evidence(lesson, "independent") if stage == "application" else None
        independent_form = self.forms.get(independent.instance_id) if independent is not None else None
        if (lesson.id in ("2.NBT.B.5", "2.NBT.B.7") and independent is not None
                and current_unaided(independent) and independent.last_first_unaided
                and independent_form is not None and independent_form.family == "binary"
                and len(independent_form.parameters) == 3 and independent_form.parameters[0] in (0, 1)):
            operation = 1 - independent_form.parameters[0]
            def other_operation(parameters: tuple[int, ...]) -> bool:
                return parameters[0] == operation

            instance = choose(lesson, stage, seen, rng, parameter_filter=other_operation)
            if instance is None:
                name = "addition" if operation == 0 else "subtraction"
                raise ValueError(f"No unseen {name} operation remains for this application. Use authored practice.")
        else:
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

    def help_used(self, lesson: CourseLesson, stage: str, instance: Assessment | None = None, *,
                  kind: str = "support_used", now: float | None = None) -> None:
        if stage not in TASK_STAGES or kind not in ("hint_requested", "feedback_shown", "support_used"):
            raise ValueError("Invalid Academy support activity")
        now = _time(time.time() if now is None else now)
        if now <= 0:
            raise ValueError("Invalid Academy support time")
        state = self._instance(lesson, stage, instance)
        state.pending_help = True
        record = self._aggregate(lesson, stage)
        record.pending_help = True
        self.records.setdefault(lesson.id, {})[stage] = record
        self.activities.append(AcademyActivity(1, uuid.uuid4().hex, "academy", kind,
                                              lesson.id, stage, state.id, state.definition, now, "", "none"))

    def retention_due(self, lesson: CourseLesson, now: float | None = None) -> bool:
        now = _time(time.time() if now is None else now)
        episode = self.operation_episode(lesson)
        if episode is not None and episode.status in OPERATION_UNRESOLVED:
            return False
        independent, application = (self.evidence(lesson, stage) for stage in ("independent", "application"))
        if (independent is None or application is None
                or not current_unaided(independent) or not current_unaided(application)):
            return False
        baseline = max(self.study.get(lesson.id, 0), independent.unaided_at, application.unaided_at,
                       *(record.last_at for stage in TASK_STAGES
                         if (record := self.evidence(lesson, stage)) is not None))
        return now >= baseline + DAY

    def next_attempt_id(self, lesson: CourseLesson, stage: str, instance: Assessment | None = None) -> str:
        if stage not in TASK_STAGES:
            raise ValueError("Invalid course stage")
        state = self._instance(lesson, stage, instance)
        return academy_event_id(state.id, state.attempts + 1)

    def record(self, lesson: CourseLesson, stage: str, correct: bool, response: Response,
               assisted: bool = False, now: float | None = None, *, instance: Assessment | None = None,
               attempt_id: str | None = None) -> StageEvidence:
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
        event_id = academy_event_id(state.id, state.attempts + 1)
        if attempt_id is not None and attempt_id != event_id:
            if attempt_id in self._event_ids:
                raise ValueError("This Academy attempt has already been recorded")
            raise ValueError("This Academy attempt identifier is stale or invalid")
        if event_id in self._event_ids:
            raise ValueError("This Academy attempt has already been recorded")
        summary = response.summary()
        if len(summary) > 1500:
            raise ValueError("Academy response summary is too long")
        episode = self.operation_episode(lesson)
        purpose = (episode.status if episode is not None and instance is not None and first
                   and episode.active_id == instance.id and episode.status in ("probe", "retest", "transfer")
                   else "practice")
        diagnostic_result = ""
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
        record.last_response = summary
        if not correct:
            record.last_mistake = record.last_response
        if correct and not assisted and stage != "guided":
            record.unaided_at = now
            if record.attempts == 1:
                record.first_unaided = True
            if delayed:
                record.delayed_at = now
        self.records.setdefault(lesson.id, {})[stage] = record
        if (episode is not None and episode.status == "instruction" and stage == "guided"
                and episode.teaching_at and correct and now >= episode.teaching_at):
            if self._operation_current(lesson, episode):
                episode.guided_at, episode.status = now, "retest"
            else:
                episode.status = "unavailable"
        elif (episode is not None and episode.status in ("transfer_support", "transfer_unavailable")
              and stage == "guided" and correct
              and (not episode.transfers or now >= episode.transfers[-1].at)):
            if self._operation_current(lesson, episode):
                if episode.transfers:
                    episode.transfer_guided_at = now
                episode.status = "transfer"
            else:
                episode.status = "transfer_unavailable"
        elif (episode is not None and instance is not None and first
              and episode.active_id == instance.id and episode.status in ("probe", "retest", "transfer")):
            diagnostic_stage = episode.status
            episode.active_id = ""
            inconclusive = assisted or not (_transfer_usable(instance, response) if diagnostic_stage == "transfer"
                                            else _diagnostic_usable(instance, response, episode.pattern))
            if diagnostic_stage == "probe":
                episode.probe_id, episode.probe_at = instance.id, now
                episode.status = ("inconclusive" if inconclusive else
                                  "instruction" if not correct and _diagnostic_matches(
                                      instance, response, episode.pattern, episode.operation)
                                  else "not_supported")
                diagnostic_result = {"inconclusive": "inconclusive", "instruction": "pattern_supported",
                                     "not_supported": "pattern_not_supported"}[episode.status]
            elif diagnostic_stage == "retest":
                episode.retest_id, episode.retest_at = instance.id, now
                episode.status = "inconclusive" if inconclusive else "transfer" if correct else "retest_incorrect"
                diagnostic_result = "inconclusive" if inconclusive else "correct" if correct else "incorrect"
            else:
                outcome = "inconclusive" if inconclusive else "correct" if correct else "incorrect"
                diagnostic_result = outcome
                episode.transfers.append(TransferAttempt(instance.id, now, outcome))
                del episode.transfers[:-DIAGNOSTIC_LIMIT]
                episode.status = "transfer_complete" if outcome == "correct" else "transfer_support"
        elif (lesson.id in DIAGNOSTIC_PATTERNS and stage in ("independent", "application")
              and instance is not None and first and not correct and not assisted
              and (episode is None or episode.status not in ("probe", "instruction", "retest",
                                                              "transfer", "transfer_support", "transfer_unavailable"))):
            pattern = DIAGNOSTIC_PATTERNS[lesson.id]
            for variant in (0, 1):
                if _diagnostic_matches(instance, response, pattern, variant):
                    history = self.diagnostics.setdefault(lesson.id, [])
                    history.append(OperationEpisode(stage, variant, "probe", instance.id, now, pattern=pattern))
                    del history[:-DIAGNOSTIC_LIMIT]
                    break
        event = AcademyAttempt(EVENT_VERSION, event_id, "academy", "answer_submitted", lesson.id, stage,
                               state.id, state.definition, state.mathematical_key, state.family,
                               (instance.task if instance is not None else lesson.task(stage)).kind,
                               state.attempts, now, correct, assisted, delayed,
                               instance is not None and first, purpose, diagnostic_result, summary)
        self.events.append(event)
        self._event_ids.add(event.event_id)
        return record

    def status(self, lesson: CourseLesson, now: float | None = None) -> str:
        episode = self.operation_episode(lesson)
        if episode is not None:
            if episode.status == "transfer":
                return "Other-context check needed"
            if episode.status == "transfer_support":
                return "Other-context support needed"
            if episode.status == "transfer_unavailable":
                return "Other-context check unavailable"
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
