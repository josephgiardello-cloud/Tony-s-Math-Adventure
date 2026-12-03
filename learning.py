"""Local learning evidence and transparent, rule-based practice scheduling.

Readiness is a smoothed estimate from recent unaided first responses, not a
validated assessment or a diagnosis. Reading speed never affects selection.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import math
import random
import re
import uuid
from typing import TypeAlias, TypedDict, Union

from curriculum import CURRICULUM
from curriculum.arithmetic import PREREQUISITES, representations as arithmetic_representations
from diagnostics import ARRAY_SIGNAL, ARRAY_SKILL, DIAGNOSTIC_LIMIT, DiagnosticEpisode

DAY = 86400
RECENT_LIMIT = 24
HISTORY_LIMIT = 128
EVALUATION_RECENT = 8
REVIEW_DAYS = (1, 3, 7, 14, 30)
JSONValue: TypeAlias = Union[dict[str, "JSONValue"], list["JSONValue"], str, int, float, bool, None]
MISCONCEPTIONS = {
    "reversed_tens_ones": "Tens and ones reversed",
    "omitted_tens": "Tens omitted",
    "place_value_confusion": "Digit value confused with its place",
    "opposite_operation": "Possible addition/subtraction mix-up",
    "ignored_change": "Possible unchanged starting amount",
    "part_whole_confusion": "Possible known-part/whole confusion",
    "regrouping": "Possible regrouping difficulty",
    "comparison_direction": "Possible comparison or counting mix-up",
    "comparison_symbol_direction": "Possible comparison-symbol direction mix-up",
    "division_subtraction": "Possible division or subtraction mix-up",
    "array_add_dimensions": "Possible rows-and-columns addition mix-up",
    "unclassified": "Unclassified error (not diagnosed)",
}
MISCONCEPTION_HINTS = {
    "opposite_operation": "Check the action: joining adds; taking away subtracts.",
    "ignored_change": "The starting amount changes. Count on or take away the second group.",
    "part_whole_confusion": "Find the missing part, not the whole or the part already named.",
    "regrouping": "Ten ones have the same value as one ten. Trade before finishing the calculation.",
    "comparison_direction": "Count both groups again. More means the larger group; fewer means the smaller group.",
    "comparison_symbol_direction": "Compare the places. The open side of the symbol faces the greater amount.",
    "division_subtraction": "Division here makes equal groups; subtracting once does not make all the groups.",
    "array_add_dimensions": "Count the apples in one row, then add that count once for each row.",
}


def skill_key(grade: int, name: str) -> str:
    return f"{grade}:{name}"


def skill_label(grade: int, name: str) -> str:
    return {
        (3, "Time Volume Mass"): "Time to the Minute",
        (3, "Graphs and Line Plots"): "Scaled Bar Graphs",
        (4, "Lines Angles Symmetry"): "Symmetry Lines",
    }.get((grade, name), name)


@dataclass(frozen=True)
class SkillSpec:
    key: str
    grade: int
    name: str
    standard: str
    max_difficulty: int = 1
    prerequisites: tuple[str, ...] = ()
    representations: tuple[str, ...] = ()

    @property
    def label(self) -> str:
        return skill_label(self.grade, self.name)


def _catalog() -> dict[str, SkillSpec]:
    result: dict[str, SkillSpec] = {}
    for grade, skills in enumerate(CURRICULUM):
        for skill in skills:
            key = skill_key(grade, skill.name)
            prerequisites = ()
            levels, representations = 1, ()
            if (grade in (0, 1) and skill.name == "Tens and Ones") or (
                    grade == 2 and skill.name == "Place Value to 1000"):
                levels, representations = 3, ("blocks", "words")
                prerequisites = ((skill_key(0, "Make a Ten"),) if grade == 0 else
                                 (skill_key(grade - 1, "Tens and Ones"),))
            elif grade == 0 and skill.name == "Count Objects":
                levels, representations = 3, ("objects", "tenframes")
            elif grade == 0 and skill.name == "Compare Groups":
                levels, representations = 3, ("pictures", "numbers")
                prerequisites = (skill_key(0, "Count Objects"),)
            elif grade == 0 and skill.name == "Decompose Numbers":
                levels, representations = 3, ("pictures", "equations")
                prerequisites = (skill_key(0, "Count Objects"),)
            elif grade == 0 and skill.name == "Unknown Addend":
                representations = ("text",)
            elif grade == 2 and skill.name == "Compare Three-Digit":
                levels, representations = 3, ("numbers", "bundles")
                prerequisites = (skill_key(2, "Place Value to 1000"), skill_key(1, "Compare Two-Digit"))
            elif grade == 1 and skill.name == "Add Within 100":
                representations = ("blocks",)
            elif grade == 2 and skill.name == "Add and Subtract to 1000":
                representations = ("text",)
            elif grade == 2 and skill.name == "Compare Unit Sizes":
                representations = ("ruler",)
            elif grade == 3 and skill.name == "Time Volume Mass":
                representations = ("clock",)
            elif grade == 3 and skill.name == "Graphs and Line Plots":
                representations = ("bars",)
            elif grade == 3 and skill.name == "Perimeter and Area":
                representations = ("rect", "text")
            elif grade == 4 and skill.name in ("Lines Angles Symmetry", "Tenths and Hundredths",
                                                "Measurement Word Problems"):
                representations = ("text",)
            elif grade == 5 and skill.name in ("Decimal Place Shifts", "Fraction Word Problems",
                                                "Fraction Multiply Stories", "Decimal Operations",
                                                "Add Unlike Fractions"):
                representations = ("text",)
            elif grade == 5 and skill.name == "Coordinate Stories":
                representations = ("coord",)
            elif grade == 5 and skill.name == "Volume Prism Formula":
                representations = ("box", "text")
            elif grade == 6 and skill.name in ("Temperature Order", "Expression Parts", "Test Equivalence",
                                                "Test Solution Sets", "Write Variable Expressions"):
                representations = ("text",)
            elif grade == 6 and skill.name == "Reflect Coordinates":
                representations = ("coord",)
            elif grade == 6 and skill.name == "Distribution Shape":
                representations = ("dotplot",)
            elif grade == 6 and skill.name == "Read Box Plot":
                representations = ("boxplot",)
            elif grade == 7 and skill.name == "Test Proportional Table":
                representations = ("text",)
            elif grade == 8 and skill.name in ("Reflect Triangle", "Rotate Triangle", "Function Graph"):
                representations = ("coord",)
            elif grade == 8 and skill.name in ("AA Triangle Similarity", "Classify Square Roots"):
                representations = ("text",)
            elif grade == 1 and skill.name == "True or False Equations":
                levels, representations = 3, ("equations", "stories")
                prerequisites = (skill_key(0, "Decompose Numbers"),)
            elif grade == 2 and skill.name == "Arrays as Addition":
                levels, representations = 3, ("arrays", "stories")
                prerequisites = (skill_key(1, "Add and Subtract 20"),)
            elif grade == 2 and skill.name == "One-Step Word Problems":
                levels, representations = 3, ("stories", "equations")
                prerequisites = (skill_key(1, "Word Problems Add"), skill_key(1, "Word Problems Subtract"))
            elif grade == 2 and skill.name == "Two-Step Word Problems":
                levels, representations = 3, ("stories", "equations")
                prerequisites = (skill_key(2, "One-Step Word Problems"),)
            elif grade == 3 and skill.name == "Divide Pearls":
                levels, representations = 3, ("arrays", "stories")
                prerequisites = (skill_key(2, "Arrays as Addition"),)
            elif (grade, skill.name) in PREREQUISITES:
                levels = 3
                representations = arithmetic_representations(grade, skill.name)
                prerequisites = tuple(skill_key(g, name) for g, name in PREREQUISITES[grade, skill.name])
            result[key] = SkillSpec(key, grade, skill.name, skill.standard, levels,
                                    prerequisites, representations)
    for spec in result.values():
        if any(key not in result for key in spec.prerequisites):
            raise ValueError(f"unknown prerequisite for {spec.key}")
    return result


CATALOG = _catalog()


@dataclass(frozen=True)
class AdaptivePolicy:
    promotion_structures: tuple[str, ...]
    readiness_structure_groups: tuple[tuple[str, ...], ...] = ()
    readiness_structure_representation: str = ""
    readiness_solution_groups: tuple[tuple[str, ...], ...] = ()
    repeat_for_representation: bool = False
    restrict_readiness_to_structures: bool = False


ADAPTIVE_POLICIES = {
    skill_key(0, "Unknown Addend"): AdaptivePolicy(
        ("ten_complement",), restrict_readiness_to_structures=True),
    skill_key(1, "Add Within 100"): AdaptivePolicy(
        ("add_one_digit", "add_tens"), (("add_one_digit",), ("add_tens",)),
        restrict_readiness_to_structures=True),
    skill_key(2, "Add and Subtract to 1000"): AdaptivePolicy(
        ("add_regroup", "add_no_regroup", "subtract_regroup", "subtract_no_regroup"),
        (("add_regroup",), ("add_no_regroup",), ("subtract_regroup",), ("subtract_no_regroup",))),
    skill_key(2, "Compare Unit Sizes"): AdaptivePolicy(
        ("unit_count", "compare_unit_counts"), (("unit_count",), ("compare_unit_counts",))),
    skill_key(3, "Time Volume Mass"): AdaptivePolicy(
        ("time_read", "time_elapsed"), (("time_read",), ("time_elapsed",)),
        restrict_readiness_to_structures=True),
    skill_key(3, "Graphs and Line Plots"): AdaptivePolicy(
        ("scaled_bars",), restrict_readiness_to_structures=True),
    skill_key(3, "Perimeter and Area"): AdaptivePolicy(
        ("perimeter", "missing_side", "same_perimeter", "same_area"),
        (("perimeter",), ("missing_side",), ("same_perimeter",), ("same_area",)),
        restrict_readiness_to_structures=True),
    skill_key(4, "Lines Angles Symmetry"): AdaptivePolicy(
        ("symmetry_count",), restrict_readiness_to_structures=True),
    skill_key(4, "Tenths and Hundredths"): AdaptivePolicy(
        ("equivalent_hundredths", "add_hundredths"),
        (("equivalent_hundredths",), ("add_hundredths",)), restrict_readiness_to_structures=True),
    skill_key(4, "Measurement Word Problems"): AdaptivePolicy(
        ("length", "time", "money", "mass", "volume"),
        (("length",), ("time",), ("money",), ("mass",), ("volume",)), restrict_readiness_to_structures=True),
    skill_key(5, "Decimal Place Shifts"): AdaptivePolicy(
        ("left", "right"), (("left",), ("right",)), restrict_readiness_to_structures=True),
    skill_key(5, "Fraction Word Problems"): AdaptivePolicy(
        ("add", "subtract", "benchmark"), (("add",), ("subtract",), ("benchmark",)),
        restrict_readiness_to_structures=True),
    skill_key(5, "Fraction Multiply Stories"): AdaptivePolicy(
        ("fraction_of_mixed", "mixed_batches"), (("fraction_of_mixed",), ("mixed_batches",)),
        restrict_readiness_to_structures=True),
    skill_key(5, "Coordinate Stories"): AdaptivePolicy(
        ("hours", "miles"), (("hours",), ("miles",)), restrict_readiness_to_structures=True),
    skill_key(5, "Decimal Operations"): AdaptivePolicy(
        ("add_decimal", "subtract_decimal", "multiply_whole", "multiply_decimal", "divide_whole", "divide_decimal"),
        (("add_decimal",), ("subtract_decimal",), ("multiply_whole",), ("multiply_decimal",),
         ("divide_whole",), ("divide_decimal",)), restrict_readiness_to_structures=True),
    skill_key(5, "Add Unlike Fractions"): AdaptivePolicy(
        ("add_proper", "subtract_proper", "add_mixed", "subtract_mixed"),
        (("add_proper",), ("subtract_proper",), ("add_mixed",), ("subtract_mixed",)),
        restrict_readiness_to_structures=True),
    skill_key(5, "Volume Prism Formula"): AdaptivePolicy(
        ("dimensions", "base_area", "missing_height"),
        (("dimensions",), ("base_area",), ("missing_height",)), restrict_readiness_to_structures=True),
    skill_key(6, "Reflect Coordinates"): AdaptivePolicy(
        ("x", "y"), (("x",), ("y",)), restrict_readiness_to_structures=True),
    skill_key(6, "Temperature Order"): AdaptivePolicy(
        ("warmer", "magnitude"), (("warmer",), ("magnitude",)), restrict_readiness_to_structures=True),
    skill_key(6, "Expression Parts"): AdaptivePolicy(
        ("coefficient", "operation"), (("coefficient",), ("operation",)), restrict_readiness_to_structures=True),
    skill_key(6, "Test Equivalence"): AdaptivePolicy(
        ("equivalent", "not_equivalent"), (("equivalent",), ("not_equivalent",)),
        restrict_readiness_to_structures=True),
    skill_key(6, "Test Solution Sets"): AdaptivePolicy(
        ("equation_solution", "equation_none", "less", "greater"),
        (("equation_solution",), ("equation_none",), ("less",), ("greater",)),
        restrict_readiness_to_structures=True),
    skill_key(6, "Write Variable Expressions"): AdaptivePolicy(
        ("add", "subtract", "multiply", "divide"), (("add",), ("subtract",), ("multiply",), ("divide",)),
        restrict_readiness_to_structures=True),
    skill_key(6, "Distribution Shape"): AdaptivePolicy(
        ("symmetric", "skewed_left", "skewed_right"),
        (("symmetric",), ("skewed_left",), ("skewed_right",)), restrict_readiness_to_structures=True),
    skill_key(6, "Read Box Plot"): AdaptivePolicy(
        ("median", "iqr", "range"), (("median",), ("iqr",), ("range",)), restrict_readiness_to_structures=True),
    skill_key(7, "Test Proportional Table"): AdaptivePolicy(
        ("proportional", "not_proportional"), (("proportional",), ("not_proportional",)),
        restrict_readiness_to_structures=True),
    skill_key(8, "Reflect Triangle"): AdaptivePolicy(
        ("x", "y"), (("x",), ("y",)), restrict_readiness_to_structures=True),
    skill_key(8, "Rotate Triangle"): AdaptivePolicy(
        ("clockwise", "counterclockwise"), (("clockwise",), ("counterclockwise",)),
        restrict_readiness_to_structures=True),
    skill_key(8, "Function Graph"): AdaptivePolicy(
        ("function", "not_function"), (("function",), ("not_function",)), restrict_readiness_to_structures=True),
    skill_key(8, "AA Triangle Similarity"): AdaptivePolicy(
        ("similar", "not_similar"), (("similar",), ("not_similar",)), restrict_readiness_to_structures=True),
    skill_key(8, "Classify Square Roots"): AdaptivePolicy(
        ("rational", "irrational"), (("rational",), ("irrational",)), restrict_readiness_to_structures=True),
    skill_key(0, "Count Objects"): AdaptivePolicy(("count_set",), repeat_for_representation=True),
    skill_key(0, "Compare Groups"): AdaptivePolicy(
        ("more_unequal", "fewer_unequal", "more_equal", "fewer_equal"),
        (("more_unequal", "fewer_unequal"), ("more_equal", "fewer_equal"),
         ("more_unequal", "more_equal"), ("fewer_unequal", "fewer_equal"))),
    skill_key(0, "Decompose Numbers"): AdaptivePolicy(
        ("missing_part", "missing_first", "missing_second"),
        (("missing_first",), ("missing_second",)), "equations"),
    skill_key(1, "True or False Equations"): AdaptivePolicy(
        ("result_right", "result_left", "two_expressions"),
        readiness_solution_groups=(("same value on both sides",), ("left side is greater", "right side is greater"))),
    skill_key(2, "Arrays as Addition"): AdaptivePolicy(
        ("total", "missing_row_size"), (("total",), ("missing_row_size",))),
    skill_key(2, "One-Step Word Problems"): AdaptivePolicy(
        ("join_result", "take_result", "join_start", "join_change", "take_start", "take_change",
         "compare_difference", "compare_larger", "compare_smaller"),
        (("join_start", "take_start"), ("join_change", "take_change"),
         ("compare_difference",), ("compare_larger",), ("compare_smaller",))),
    skill_key(2, "Two-Step Word Problems"): AdaptivePolicy(
        tuple(f"{unknown}-{first}-{second}" for unknown in ("start", "end")
              for first in ("join", "take") for second in ("join", "take")),
        (("start-join-join", "start-join-take", "start-take-join", "start-take-take"),
         ("end-join-join", "end-join-take", "end-take-join", "end-take-take"))),
    skill_key(2, "Compare Three-Digit"): AdaptivePolicy(
        ("hundreds", "tens", "ones", "equal"), (("ones",), ("equal",))),
}

_ARITHMETIC_STRUCTURES = tuple(
    f"{operation}-{kind}-{suffix}"
    for operation in ("join", "take")
    for kind, suffixes in (
        ("result", ("pack", "delivery", "blocks-pack", "blocks-delivery", "equation", "reversed")),
        ("missing-change", ("picture", "equation", "reversed")),
    )
    for suffix in suffixes
)
ADAPTIVE_POLICIES.update({
    skill_key(grade, name): AdaptivePolicy(
        _ARITHMETIC_STRUCTURES,
        (tuple(item for item in _ARITHMETIC_STRUCTURES if item.startswith("join-")),
         tuple(item for item in _ARITHMETIC_STRUCTURES if item.startswith("take-")))
        if name in ("Fluency Within 5", "Add and Subtract 20") else ())
    for grade, name in PREREQUISITES
})


def structure_for(prompt: str) -> str:
    """Best-effort repetition fingerprint for legacy, untagged templates."""
    return re.sub(r"\d+(?:[.,/]\d+)*", "#", prompt.lower())


@dataclass
class Response:
    answer: str
    correct: bool
    seconds: float
    misconception: str = ""


@dataclass
class Evidence:
    question_id: str
    timestamp: float
    prompt: str
    solution: str
    explanation: str
    difficulty: int
    representation: str
    structure: str
    assisted: bool
    retention: bool
    fingerprint: str
    mathematical_key: str = ""
    responses: list[Response] = field(default_factory=lambda: list[Response]())

    @property
    def independent(self) -> bool:
        return bool(self.responses and self.responses[0].correct and not self.assisted)


@dataclass(frozen=True)
class StoryAttempt:
    version: int
    event_id: str
    source: str
    kind: str
    question_id: str
    attempt: int
    timestamp: float
    correct: bool
    assisted: bool
    answer: str
    misconception: str
    seconds: float
    representation: str
    structure: str
    mathematical_key: str
    retention: bool
    diagnostic_phase: str
    diagnostic_result: str

    @staticmethod
    def identity(skill: str, question_id: str, attempt: int) -> str:
        return hashlib.sha256(repr(("story", skill, question_id, attempt)).encode("utf-8")).hexdigest()

    @classmethod
    def from_data(cls, skill: str, data: JSONValue) -> StoryAttempt:
        if not isinstance(data, dict) or set(data) != set(cls.__dataclass_fields__):
            raise ValueError("Invalid story event fields")
        version, attempt, question_id = data["version"], data["attempt"], data["question_id"]
        event_id, phase, result = data["event_id"], data["diagnostic_phase"], data["diagnostic_result"]
        misconception = data["misconception"]
        if (type(version) is not int or version != 1 or data["source"] != "story"
                or data["kind"] != "answer_submitted" or type(attempt) is not int or attempt not in (1, 2)
                or not isinstance(question_id, str) or not question_id
                or not isinstance(event_id, str) or event_id != cls.identity(skill, question_id, attempt)
                or type(data["correct"]) is not bool or type(data["assisted"]) is not bool
                or type(data["retention"]) is not bool
                or not isinstance(misconception, str) or (misconception and misconception not in MISCONCEPTIONS)
                or not isinstance(phase, str) or phase not in ("", "trigger", "probe", "retest")
                or not isinstance(result, str)
                or (phase == "" and result != "")
                or (phase == "trigger" and result != "needs_probe")
                or (phase == "probe" and result not in ("instruction", "not_supported", "inconclusive"))
                or (phase == "retest" and result not in ("retest_correct", "retest_incorrect", "inconclusive"))
                or (phase and (attempt != 1 or skill != ARRAY_SKILL))):
            raise ValueError("Invalid story event")
        timestamp, seconds = _number(data["timestamp"]), _number(data["seconds"])
        if timestamp > 253402300799:
            raise ValueError("Story event date is out of range")
        correct, assisted, retention = data["correct"], data["assisted"], data["retention"]
        assert isinstance(correct, bool) and isinstance(assisted, bool) and isinstance(retention, bool)
        if ((phase == "trigger" and (assisted or correct or misconception != ARRAY_SIGNAL))
                or (phase in ("probe", "retest") and assisted and result != "inconclusive")
                or (result in ("instruction", "retest_incorrect") and correct)
                or (result == "retest_correct" and not correct)):
            raise ValueError("Inconsistent story diagnostic event")
        return cls(version, event_id, "story", "answer_submitted", question_id, attempt, timestamp,
                   correct, assisted, _text(data["answer"]), misconception, seconds, _text(data["representation"]),
                   _text(data["structure"]), _mathematical_key(data["mathematical_key"]),
                   retention, phase, result)


@dataclass(frozen=True)
class StoryActivity:
    version: int
    event_id: str
    source: str
    kind: str
    question_id: str
    timestamp: float
    representation: str
    mathematical_key: str

    @classmethod
    def from_data(cls, data: JSONValue) -> StoryActivity:
        if not isinstance(data, dict) or set(data) != set(cls.__dataclass_fields__):
            raise ValueError("Invalid story activity fields")
        version, event_id, kind = data["version"], data["event_id"], data["kind"]
        question_id, representation = data["question_id"], data["representation"]
        if (type(version) is not int or version != 1 or data["source"] != "story"
                or not isinstance(event_id, str) or len(event_id) != 32
                or any(ch not in "0123456789abcdef" for ch in event_id)
                or not isinstance(kind, str)
                or kind not in ("hint_requested", "tool_opened", "lesson_opened", "feedback_shown", "support_used")
                or not isinstance(question_id, str) or not question_id or not isinstance(representation, str)):
            raise ValueError("Invalid story activity")
        timestamp = _number(data["timestamp"])
        if timestamp > 253402300799:
            raise ValueError("Story activity date is out of range")
        return cls(version, event_id, "story", kind, question_id, timestamp, representation,
                   _mathematical_key(data["mathematical_key"]))


@dataclass(frozen=True)
class StoryActivitySummary:
    requested_hints: int = 0
    opened_tools: int = 0
    opened_lessons: int = 0
    feedback: int = 0
    other_support: int = 0


def replay_story_activities(activities: list[StoryActivity]) -> StoryActivitySummary:
    summary = StoryActivitySummary()
    seen: set[str] = set()
    for raw in activities:
        activity = StoryActivity.from_data(asdict(raw))
        if activity.event_id in seen:
            raise ValueError("Duplicate story activity")
        seen.add(activity.event_id)
        summary = StoryActivitySummary(
            requested_hints=summary.requested_hints + int(activity.kind == "hint_requested"),
            opened_tools=summary.opened_tools + int(activity.kind == "tool_opened"),
            opened_lessons=summary.opened_lessons + int(activity.kind == "lesson_opened"),
            feedback=summary.feedback + int(activity.kind == "feedback_shown"),
            other_support=summary.other_support + int(activity.kind == "support_used"))
    return summary


@dataclass(frozen=True)
class EvidenceEvaluation:
    earlier_distinct: int
    earlier_independent: int
    recent_distinct: int
    recent_independent: int
    unretained_questions: int
    representations: tuple[str, ...]
    structures: tuple[str, ...]
    delayed_successes: int
    confidence: float
    estimate: float | None


@dataclass
class SkillProgress:
    questions: int = 0
    first_correct: int = 0
    independent_correct: int = 0
    attempts: int = 0
    seconds: float = 0.0
    level: int = 1
    level_started: int = 0
    next_review: float = 0.0
    retention_checks: int = 0
    retention_passes: int = 0
    review_stage: int = 0
    errors: dict[str, int] = field(default_factory=lambda: dict[str, int]())
    recent: list[Evidence] = field(default_factory=lambda: list[Evidence]())
    history: list[Evidence] = field(default_factory=lambda: list[Evidence]())
    diagnostics: list[DiagnosticEpisode] = field(default_factory=lambda: list[DiagnosticEpisode]())
    events: list[StoryAttempt] = field(default_factory=lambda: list[StoryAttempt]())
    activities: list[StoryActivity] = field(default_factory=lambda: list[StoryActivity]())

    @classmethod
    def _distinct(cls, observations: list[Evidence], *, latest_order: bool = False,
                  recent_ids: set[str] | None = None) -> list[Evidence]:
        groups: list[list[Evidence]] = []
        for evidence in observations:
            matches = [i for i, group in enumerate(groups) if any(
                cls._same_question(item, evidence.fingerprint, evidence.mathematical_key) for item in group)]
            if not matches:
                groups.append([evidence])
                continue
            group = groups[matches[0]]
            for index in reversed(matches[1:]):
                group.extend(groups.pop(index))
            group.append(evidence)
            if latest_order:
                groups.append(groups.pop(matches[0]))
        result: list[Evidence] = []
        for group in groups:
            recent_group = [item for item in group if recent_ids is not None and item.question_id in recent_ids]
            eligible = recent_group or group
            result.append(next((item for item in eligible if not item.independent), eligible[0]))
        return result

    @property
    def distinct_recent(self) -> list[Evidence]:
        return self._distinct(self.recent)

    def evaluate_evidence(self) -> EvidenceEvaluation:
        retained = self.history + self.recent
        distinct = self._distinct(retained, latest_order=True,
                                  recent_ids={item.question_id for item in self.recent})
        earlier, recent = distinct[:-EVALUATION_RECENT], distinct[-EVALUATION_RECENT:]
        earlier_success = sum(item.independent for item in earlier)
        recent_success = sum(item.independent for item in recent)
        count = len(distinct)
        confidence = count / (count + 5)
        estimate = None
        if count:
            earlier_rate = (earlier_success + 1) / (len(earlier) + 2)
            recent_rate = (recent_success + 1) / (len(recent) + 2)
            earlier_weight = len(earlier) / (len(earlier) + 5)
            recent_weight = 2 * len(recent) / (len(recent) + 5)
            weighted = (earlier_weight * earlier_rate + recent_weight * recent_rate) / (
                earlier_weight + recent_weight)
            estimate = .5 + confidence * (weighted - .5)
        return EvidenceEvaluation(
            len(earlier), earlier_success, len(recent), recent_success,
            self.questions - len(retained),
            tuple(sorted({item.representation for item in retained if item.independent and item.representation})),
            tuple(sorted({item.structure for item in retained if item.independent and item.structure})),
            sum(item.retention and item.independent for item in retained), confidence, estimate)

    @staticmethod
    def _same_question(evidence: Evidence, fingerprint: str, mathematical_key: str) -> bool:
        return (evidence.fingerprint == fingerprint or bool(
            mathematical_key and evidence.mathematical_key == mathematical_key))

    def has_seen(self, fingerprint: str, mathematical_key: str = "") -> bool:
        return any(self._same_question(evidence, fingerprint, mathematical_key) for evidence in self.recent)

    @property
    def readiness(self) -> float | None:
        distinct = self.distinct_recent
        if not distinct:
            return None
        return (1 + sum(e.independent for e in distinct)) / (2 + len(distinct))

    def readiness_for(self, spec: SkillSpec) -> float | None:
        policy = ADAPTIVE_POLICIES.get(spec.key)
        if policy is None or not policy.restrict_readiness_to_structures:
            return self.readiness
        distinct = [item for item in self.distinct_recent if item.structure in policy.promotion_structures
                    and item.representation in spec.representations]
        return (1 + sum(item.independent for item in distinct)) / (2 + len(distinct)) if distinct else None

    @property
    def needs_support(self) -> bool:
        return len(self.recent) >= 2 and not any(e.independent for e in self.recent[-2:])

    @property
    def current_level_evidence(self) -> list[Evidence]:
        count = self.questions - self.level_started
        recent = self.recent[-count:] if count else []
        current_ids = {e.question_id for e in recent}
        return [e for e in self.distinct_recent if e.question_id in current_ids and e.difficulty == self.level]

    def demonstrated(self, spec: SkillSpec) -> bool:
        readiness = self.readiness_for(spec)
        policy = ADAPTIVE_POLICIES.get(spec.key)
        distinct_recent = self.distinct_recent
        current_level = self.current_level_evidence
        recent = self.recent
        if policy is not None and policy.restrict_readiness_to_structures:
            def eligible(item: Evidence) -> bool:
                return item.structure in policy.promotion_structures and item.representation in spec.representations
            distinct_recent = [item for item in distinct_recent if eligible(item)]
            current_level = [item for item in current_level if eligible(item)]
            recent = [item for item in recent if eligible(item)]
        if policy is not None:
            successes = [item for item in current_level if item.independent]
            representation_successes = successes
            if policy.repeat_for_representation:
                count = self.questions - self.level_started
                representation_successes = [item for item in self.recent[-count:] if item.independent
                                            and item.difficulty == self.level
                                            and item.structure in policy.promotion_structures] if count else []
            if {item.representation for item in representation_successes} != set(spec.representations):
                return False
            structures = {item.structure for item in successes
                          if not policy.readiness_structure_representation
                          or item.representation == policy.readiness_structure_representation}
            solutions = {item.solution for item in successes}
            if (any(not structures.intersection(group) for group in policy.readiness_structure_groups)
                    or any(not solutions.intersection(group) for group in policy.readiness_solution_groups)):
                return False
        return (self.level == spec.max_difficulty and len(distinct_recent) >= 8
                and readiness is not None and readiness >= .8 and
                sum(e.independent for e in current_level) >= 4
                and all(e.independent for e in recent[-3:]))

    def is_retention(self, spec: SkillSpec, now: float) -> bool:
        return bool(self.demonstrated(spec) and self.next_review and now >= self.next_review
                    and now - self.recent[-1].timestamp >= DAY)

    def status(self, spec: SkillSpec, now: float) -> str:
        if not self.questions:
            return "Not practised"
        if self.needs_support:
            return "Needs support"
        if self.demonstrated(spec):
            if now >= self.next_review:
                return "Review due"
            if self.review_stage:
                return "Retention demonstrated"
            return "Ready for delayed review"
        return "Building evidence"


@dataclass(frozen=True)
class Selection:
    spec: SkillSpec
    reason: str
    representation: str | None = None
    excluded_mathematical_keys: tuple[str, ...] = ()
    evidence: EvidenceEvaluation | None = None


class SkillReport(TypedDict):
    spec: SkillSpec
    progress: SkillProgress
    status: str
    readiness: float | None
    trend: int | None
    recommendation: str


@dataclass
class LearnerProfile:
    skills: dict[str, SkillProgress] = field(default_factory=lambda: dict[str, SkillProgress]())

    def record_activity(self, key: str, question_id: str, *, timestamp: float, kind: str,
                        representation: str, mathematical_key: str) -> None:
        _text(question_id)
        if key not in CATALOG or not question_id or kind not in (
                "hint_requested", "tool_opened", "lesson_opened", "feedback_shown", "support_used"):
            raise ValueError("Invalid story support activity")
        timestamp = _number(timestamp)
        if timestamp > 253402300799:
            raise ValueError("Story activity date is out of range")
        _text(representation)
        _mathematical_key(mathematical_key)
        self.progress(key).activities.append(StoryActivity(
            1, uuid.uuid4().hex, "story", kind, question_id, timestamp, representation, mathematical_key))

    def progress(self, key: str) -> SkillProgress:
        if key not in CATALOG:
            raise ValueError(f"unknown learning skill {key!r}")
        return self.skills.setdefault(key, SkillProgress())

    def select(self, grade: int, rng: random.Random, now: float, recent: list[str]) -> Selection:
        candidates = [s for s in CATALOG.values() if s.grade == grade]
        if not candidates:
            raise ValueError("unknown grade")
        available = [s for s in candidates if s.key not in recent[-3:]] or candidates
        due: list[SkillSpec] = []
        weak: list[SkillSpec] = []
        unseen: list[SkillSpec] = []
        total = sum(self.progress(s.key).questions for s in candidates)
        for spec in available:
            progress = self.progress(spec.key)
            if not progress.questions:
                unseen.append(spec)
            elif progress.next_review and now >= progress.next_review:
                due.append(spec)
            if progress.needs_support:
                weak.append(spec)
        if due and (total % 4 != 3 or not unseen):
            chosen = min(due, key=lambda s: self.progress(s.key).next_review)
            reason = "Delayed review" if self.progress(chosen.key).is_retention(chosen, now) else "Revisit"
        elif weak and (total % 3 != 2 or not unseen):
            chosen = min(weak, key=lambda s: self.progress(s.key).evaluate_evidence().estimate or 0.0)
            reason = "Supported practice, using retained distinct examples"
        elif unseen:
            chosen, reason = rng.choice(unseen), "Explore a new skill"
        else:
            chosen = min(available, key=lambda s: (
                self.progress(s.key).evaluate_evidence().estimate or 0.0,
                self.progress(s.key).recent[-1].timestamp))
            reason = "Build confidence, using retained distinct examples"
        foundation = self.prerequisite_for(chosen)
        if foundation is not None and foundation.key not in recent[-3:]:
            return Selection(foundation, f"Foundation for {chosen.label}",
                             evidence=self.progress(foundation.key).evaluate_evidence())
        return Selection(chosen, reason, evidence=self.progress(chosen.key).evaluate_evidence())

    def prerequisite_for(self, spec: SkillSpec) -> SkillSpec | None:
        foundation = spec
        visited = {spec.key}
        while self.progress(foundation.key).needs_support:
            missing = [CATALOG[key] for key in foundation.prerequisites
                       if not self.progress(key).demonstrated(CATALOG[key])]
            if not missing:
                break
            foundation = missing[0]
            if foundation.key in visited:
                raise ValueError("cycle in authored prerequisites")
            visited.add(foundation.key)
        return foundation if foundation != spec else None

    def record(self, key: str, question_id: str, *, timestamp: float, prompt: str, solution: str, explanation: str,
               difficulty: int, representation: str, structure: str, fingerprint: str, assisted: bool, retention: bool,
               answer: str, correct: bool, seconds: float, finished: bool, misconception: str = "",
               mathematical_key: str = "", diagnostic_phase: str = "") -> None:
        spec = CATALOG[key]
        progress = self.progress(key)
        if (type(question_id) is not str or not question_id or type(correct) is not bool
                or type(assisted) is not bool or type(retention) is not bool):
            raise ValueError("Invalid story attempt")
        if _number(timestamp) > 253402300799:
            raise ValueError("Story event date is out of range")
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("response time must be finite and nonnegative")
        if not 1 <= difficulty <= spec.max_difficulty:
            raise ValueError("difficulty is out of range")
        if misconception and misconception not in MISCONCEPTIONS:
            raise ValueError("unknown misconception category")
        if diagnostic_phase not in ("", "probe", "retest"):
            raise ValueError("unknown diagnostic phase")
        _mathematical_key(mathematical_key)
        evidence = next((e for e in progress.recent if e.question_id == question_id), None)
        first = evidence is None
        attempt = 1 if first else len(evidence.responses) + 1
        event_id = StoryAttempt.identity(key, question_id, attempt)
        if any(event.event_id == event_id for event in progress.events):
            raise ValueError("story attempt has already been recorded")
        if first and any(item.question_id == question_id for item in progress.history):
            raise ValueError("question has already been recorded in history")
        repeated = first and progress.has_seen(fingerprint, mathematical_key)
        episode = progress.diagnostics[-1] if progress.diagnostics else None
        if diagnostic_phase and (not first or key != ARRAY_SKILL or episode is None
                or episode.status != diagnostic_phase or not mathematical_key or repeated
                or mathematical_key != episode.active_key
                or mathematical_key in (episode.trigger_key, episode.probe_key)
                or not math.isfinite(timestamp)
                or timestamp <= (episode.trigger_at if diagnostic_phase == "probe" else episode.instruction_at)):
            raise ValueError("Invalid diagnostic follow-up")
        if first:
            retention = retention and not repeated and progress.is_retention(spec, timestamp)
            evidence = Evidence(question_id, timestamp, prompt, solution, explanation, difficulty,
                                representation, structure, assisted, retention, fingerprint, mathematical_key)
            progress.recent.append(evidence)
            if len(progress.recent) > RECENT_LIMIT:
                progress.history.append(progress.recent.pop(0))
                del progress.history[:-HISTORY_LIMIT]
            progress.questions += 1
            progress.first_correct += int(correct)
            progress.independent_correct += int(correct and not assisted)
        if evidence.responses and evidence.responses[-1].correct:
            raise ValueError("cannot add attempts after a correct response")
        if len(evidence.responses) >= 2:
            raise ValueError("a question allows at most two responses")
        progress.attempts += 1
        progress.seconds += seconds
        evidence.responses.append(Response(answer, correct, seconds, misconception))
        event_phase = diagnostic_phase
        if first and key == ARRAY_SKILL:
            active = episode is not None and episode.status in ("probe", "instruction", "retest")
            if diagnostic_phase:
                assert episode is not None
                if diagnostic_phase == "probe":
                    episode.probe_key, episode.probe_at = mathematical_key, timestamp
                    episode.status = ("inconclusive" if assisted else
                                      "instruction" if not correct and misconception == ARRAY_SIGNAL else "not_supported")
                else:
                    episode.retest_key, episode.retest_at = mathematical_key, timestamp
                    episode.status = "inconclusive" if assisted else "retest_correct" if correct else "retest_incorrect"
                episode.active_key = ""
            elif (not active and not repeated and not assisted and not correct and misconception == ARRAY_SIGNAL
                  and mathematical_key and math.isfinite(timestamp) and 0 < timestamp <= 253402300799):
                progress.diagnostics.append(DiagnosticEpisode("probe", mathematical_key, timestamp))
                del progress.diagnostics[:-DIAGNOSTIC_LIMIT]
                event_phase = "trigger"
        if not correct:
            category = misconception or "unclassified"
            progress.errors[category] = progress.errors.get(category, 0) + 1
        if first and retention:
            progress.retention_checks += 1
            progress.retention_passes += int(evidence.independent)
            progress.review_stage = min(len(REVIEW_DAYS) - 1, progress.review_stage + 1) if evidence.independent else 0
        if finished:
            level_evidence = progress.current_level_evidence[-6:]
            representations_ready = True
            policy = ADAPTIVE_POLICIES.get(key)
            if policy is not None:
                level_evidence = [item for item in progress.current_level_evidence
                                  if item.representation in spec.representations
                                  and item.structure in policy.promotion_structures][-6:]
                representation_evidence = level_evidence
                if policy.repeat_for_representation:
                    count = progress.questions - progress.level_started
                    representation_evidence = [
                        item for item in progress.recent[-count:]
                        if item.difficulty == progress.level and item.representation in spec.representations
                        and item.structure in policy.promotion_structures
                    ] if count else []
                representations_ready = ({item.representation for item in representation_evidence if item.independent}
                                         == set(spec.representations))
            next_level = progress.level
            if (representations_ready and len(level_evidence) == 6 and all(e.independent for e in level_evidence[-3:])
                    and all(e.independent for e in progress.recent[-3:])
                    and sum(e.independent for e in level_evidence) >= 5):
                next_level = min(spec.max_difficulty, progress.level + 1)
            elif progress.needs_support:
                next_level = max(1, progress.level - 1)
            if next_level != progress.level:
                progress.level = next_level
                progress.level_started = progress.questions
        # A first miss is evidence even if the player leaves before retrying.
        delay = REVIEW_DAYS[progress.review_stage] * DAY if progress.demonstrated(spec) else (
            DAY if evidence.independent else 600)
        if repeated and correct and not assisted and progress.next_review and timestamp >= progress.next_review:
            delay = DAY
        progress.next_review = timestamp + delay
        diagnostic_result = ("needs_probe" if event_phase == "trigger" else
                             episode.status if diagnostic_phase and episode is not None else "")
        progress.events.append(StoryAttempt(
            1, event_id, "story", "answer_submitted", question_id, attempt, timestamp, correct, assisted,
            answer, misconception, seconds, evidence.representation, evidence.structure, evidence.mathematical_key,
            evidence.retention, event_phase, diagnostic_result))

    def report(self, grade: int, now: float) -> list[SkillReport]:
        rows: list[SkillReport] = []
        for spec in CATALOG.values():
            if spec.grade != grade:
                continue
            progress = self.progress(spec.key)
            recent = progress.recent
            trend = None
            if len(recent) >= 8:
                trend = 25 * (sum(e.independent for e in recent[-4:]) -
                              sum(e.independent for e in recent[-8:-4]))
            recommendation = "Try this skill to collect evidence."
            if progress.needs_support:
                prerequisite = self.prerequisite_for(spec)
                if prerequisite is not None:
                    label = "K" if prerequisite.grade == 0 else str(prerequisite.grade)
                    recommendation = f"Practise Grade {label}: {prerequisite.label}."
                else:
                    recommendation = "Use the hint together, then try a fresh problem unaided."
            elif progress.demonstrated(spec):
                recommendation = "Return after a break to check retention."
            elif progress.questions:
                recommendation = "Keep practising with fresh examples."
            rows.append({
                "spec": spec, "progress": progress, "status": progress.status(spec, now),
                "readiness": progress.readiness_for(spec), "trend": trend, "recommendation": recommendation,
            })
        return rows

    def to_data(self) -> dict[str, JSONValue]:
        return {key: asdict(value) for key, value in self.skills.items()}

    @classmethod
    def from_data(cls, data: JSONValue) -> LearnerProfile:
        """Validate saved evidence before it can affect scheduling."""
        if not isinstance(data, dict):
            raise ValueError("learner skills must be an object")
        skills: dict[str, SkillProgress] = {}
        for key, raw in data.items():
            if key not in CATALOG or not isinstance(raw, dict):
                raise ValueError(f"unknown or invalid saved skill: {key!r}")
            progress = SkillProgress()
            for name in ("questions", "first_correct", "independent_correct", "attempts", "level",
                         "level_started", "retention_checks", "retention_passes", "review_stage"):
                value = raw.get(name)
                if type(value) is not int or value < 0:
                    raise ValueError(f"invalid {key} {name}")
                setattr(progress, name, value)
            for name in ("seconds", "next_review"):
                numeric = _number(raw.get(name))
                if name == "next_review" and numeric > 253402300799:
                    raise ValueError("review date is out of range")
                setattr(progress, name, numeric)
            if not 1 <= progress.level <= CATALOG[key].max_difficulty:
                raise ValueError("saved difficulty is out of range")
            if not (progress.independent_correct <= progress.first_correct <= progress.questions <= progress.attempts
                    and progress.retention_passes <= progress.retention_checks <= progress.questions
                    and progress.level_started <= progress.questions
                    and progress.review_stage < len(REVIEW_DAYS)):
                raise ValueError("inconsistent learning totals")
            errors = raw.get("errors")
            if not isinstance(errors, dict) or any(
                    category not in MISCONCEPTIONS or type(count) is not int or count < 0
                    for category, count in errors.items()):
                raise ValueError("invalid error counts")
            progress.errors = {category: _integer(count) for category, count in errors.items()}
            diagnostics = raw.get("diagnostics", [])
            if not isinstance(diagnostics, list) or len(diagnostics) > DIAGNOSTIC_LIMIT:
                raise ValueError("Invalid diagnostic history")
            if diagnostics and key != ARRAY_SKILL:
                raise ValueError("Diagnostic history belongs to another skill")
            progress.diagnostics = [DiagnosticEpisode.from_data(item) for item in diagnostics]
            if any(item.status in ("probe", "instruction", "retest") for item in progress.diagnostics[:-1]):
                raise ValueError("Only the latest diagnostic may be active")
            for name, limit in (("history", HISTORY_LIMIT), ("recent", RECENT_LIMIT)):
                items = raw.get(name, [] if name == "history" else None)
                if not isinstance(items, list) or len(items) > limit:
                    raise ValueError(f"invalid {name} evidence")
                destination = progress.history if name == "history" else progress.recent
                for item in items:
                    if not isinstance(item, dict):
                        raise ValueError("invalid question evidence")
                    difficulty = item.get("difficulty")
                    if type(difficulty) is not int or not 1 <= difficulty <= CATALOG[key].max_difficulty:
                        raise ValueError("invalid question difficulty")
                    assisted, retention = item.get("assisted"), item.get("retention")
                    if type(assisted) is not bool or type(retention) is not bool:
                        raise ValueError("invalid evidence flags")
                    timestamp = _number(item.get("timestamp"))
                    if timestamp > 253402300799:
                        raise ValueError("evidence date is out of range")
                    evidence = Evidence(question_id=_text(item.get("question_id")), timestamp=timestamp,
                                        prompt=_text(item.get("prompt")), solution=_text(item.get("solution")),
                                        explanation=_text(item.get("explanation")),
                                        representation=_text(item.get("representation")),
                                        structure=_text(item.get("structure")),
                                        fingerprint=_text(item.get("fingerprint")),
                                        mathematical_key=_mathematical_key(item.get("mathematical_key", "")),
                                        difficulty=difficulty, assisted=assisted, retention=retention)
                    responses = item.get("responses")
                    if not isinstance(responses, list) or not 1 <= len(responses) <= 2:
                        raise ValueError("invalid response list")
                    for response in responses:
                        if not isinstance(response, dict) or type(response.get("correct")) is not bool:
                            raise ValueError("invalid response")
                        category = _text(response.get("misconception"))
                        if category and category not in MISCONCEPTIONS:
                            raise ValueError("invalid misconception")
                        correct = response.get("correct")
                        if not isinstance(correct, bool):
                            raise ValueError("invalid response result")
                        evidence.responses.append(Response(_text(response.get("answer")), correct,
                                                           _number(response.get("seconds")), category))
                    if len(evidence.responses) == 2 and evidence.responses[0].correct:
                        raise ValueError("attempt after a correct response")
                    destination.append(evidence)
            retained = progress.history + progress.recent
            if len({e.question_id for e in retained}) != len(retained):
                raise ValueError("duplicate question evidence")
            raw_events = raw.get("events", [])
            if not isinstance(raw_events, list) or len(raw_events) > progress.attempts:
                raise ValueError("Invalid story event history")
            retained_by_id = {item.question_id: item for item in retained}
            last_attempt: dict[str, int] = {}
            for item in raw_events:
                event = StoryAttempt.from_data(key, item)
                if event.attempt <= last_attempt.get(event.question_id, 0):
                    raise ValueError("Duplicate or out-of-order story event")
                last_attempt[event.question_id] = event.attempt
                observation = retained_by_id.get(event.question_id)
                if observation is not None:
                    if (event.attempt > len(observation.responses)
                            or event.representation != observation.representation
                            or event.structure != observation.structure
                            or event.mathematical_key != observation.mathematical_key
                            or event.retention != observation.retention
                            or (event.attempt == 1 and (event.timestamp != observation.timestamp
                                                       or event.assisted != observation.assisted))):
                        raise ValueError("Story event does not match question evidence")
                    response = observation.responses[event.attempt - 1]
                    if (event.correct != response.correct or event.answer != response.answer
                            or event.misconception != response.misconception
                            or event.seconds != response.seconds):
                        raise ValueError("Story event does not match response evidence")
                progress.events.append(event)
            first_events = [event for event in progress.events if event.attempt == 1]
            if (len(set(retained_by_id) | set(last_attempt)) > progress.questions
                    or sum(event.correct for event in first_events) > progress.first_correct
                    or sum(event.correct and not event.assisted for event in first_events) > progress.independent_correct
                    or sum(event.retention for event in first_events) > progress.retention_checks
                    or sum(event.seconds for event in progress.events) > progress.seconds + .001):
                raise ValueError("Story event history exceeds saved totals")
            raw_activities = raw.get("activities", [])
            if not isinstance(raw_activities, list):
                raise ValueError("Invalid story activity history")
            activity_ids: set[str] = set()
            for item in raw_activities:
                activity = StoryActivity.from_data(item)
                if activity.event_id in activity_ids:
                    raise ValueError("Duplicate story activity")
                observation = retained_by_id.get(activity.question_id)
                if observation is not None and (activity.representation != observation.representation
                                                or activity.mathematical_key != observation.mathematical_key):
                    raise ValueError("Story activity does not match question evidence")
                progress.activities.append(activity)
                activity_ids.add(activity.event_id)
            if (len(progress.recent) != min(RECENT_LIMIT, progress.questions) or
                    len(retained) > progress.questions or
                    sum(len(e.responses) for e in retained) > progress.attempts or
                    sum(e.responses[0].correct for e in retained) > progress.first_correct or
                    sum(e.independent for e in retained) > progress.independent_correct or
                    sum(r.seconds for e in retained for r in e.responses) > progress.seconds + .001):
                raise ValueError("evidence exceeds saved totals")
            skills[key] = progress
        return cls(skills)


def _number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("expected a number")
    try:
        number = float(value)
    except OverflowError as error:
        raise ValueError("number is too large") from error
    if not math.isfinite(number) or number < 0:
        raise ValueError("expected a finite nonnegative number")
    return number


def _integer(value: object) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError("expected a nonnegative integer")
    return value


def _text(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("expected text")
    return value


def _mathematical_key(value: object) -> str:
    if not isinstance(value, str) or (value and (
            len(value) != 64 or any(ch not in "0123456789abcdef" for ch in value))):
        raise ValueError("invalid mathematical question identity")
    return value
