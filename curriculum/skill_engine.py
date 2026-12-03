"""Skill-based access to reviewed Academy generators and content-pinned replay."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict, dataclass
from fractions import Fraction
import hashlib
import json
import math
import random
from types import MappingProxyType
from typing import Literal

from .assessments import (
    BINDINGS, PARAMETER_STAGES, SCOPES, Assessment, Parameters,
    binding_for, build, choose, definition, parameter_pool,
)
from .course import CourseLesson, load_course
from .derivations import SolutionStep, render_certificate
from .math_engine import MathematicalEngine


DenominatorRelation = Literal["same", "multiple", "shared_factor", "coprime"]
FractionOperation = Literal["add", "subtract"]


@dataclass(frozen=True)
class FractionStructure:
    operation: FractionOperation
    denominator_relation: DenominatorRelation
    conversions: int
    common_denominator: int


def _fraction_structure(parameters: Parameters) -> FractionStructure:
    operation, _, left_denominator, _, right_denominator = parameters
    common = math.lcm(left_denominator, right_denominator)
    if left_denominator == right_denominator:
        relation: DenominatorRelation = "same"
    elif common == max(left_denominator, right_denominator):
        relation = "multiple"
    elif math.gcd(left_denominator, right_denominator) > 1:
        relation = "shared_factor"
    else:
        relation = "coprime"
    return FractionStructure(
        "add" if operation == 0 else "subtract", relation,
        int(left_denominator != common) + int(right_denominator != common), common)


@dataclass(frozen=True)
class FractionConstraints:
    operation: FractionOperation | None = None
    denominator_relation: DenominatorRelation | None = None
    conversions: int | None = None
    max_common_denominator: int | None = None

    def __post_init__(self) -> None:
        if self.operation not in (None, "add", "subtract"):
            raise ValueError("Unsupported fraction operation constraint")
        if self.denominator_relation not in (None, "same", "multiple", "shared_factor", "coprime"):
            raise ValueError("Unsupported denominator relation constraint")
        if self.conversions is not None and (type(self.conversions) is not int or not 0 <= self.conversions <= 2):
            raise ValueError("Fraction conversions must be an integer from zero through two")
        if self.max_common_denominator is not None and (
                type(self.max_common_denominator) is not int or self.max_common_denominator < 1):
            raise ValueError("A common-denominator limit must be a positive integer")

    def matches(self, structure: FractionStructure) -> bool:
        return (
            (self.operation is None or self.operation == structure.operation)
            and (self.denominator_relation is None or self.denominator_relation == structure.denominator_relation)
            and (self.conversions is None or self.conversions == structure.conversions)
            and (self.max_common_denominator is None or structure.common_denominator <= self.max_common_denominator)
        )


@dataclass(frozen=True)
class SkillDefinition:
    id: str
    title: str
    grade: int
    family: str
    scope: str
    stages: tuple[str, ...]
    generation_controls: tuple[str, ...] = ()


@dataclass(frozen=True)
class ChallengeReference:
    skill_id: str
    stage: str
    definition: str
    parameters: Parameters
    content_digest: str


class ChallengeChanged(ValueError):
    """The referenced challenge cannot be reproduced without changing its content."""


def _encode_fraction(value: object) -> dict[str, int]:
    if isinstance(value, Fraction):
        return {"numerator": value.numerator, "denominator": value.denominator}
    raise TypeError(f"Unsupported challenge content: {type(value).__name__}")


def _content_digest(challenge: Assessment) -> str:
    # asdict includes proof fields omitted by the dataclasses' display representations.
    content = json.dumps(asdict(challenge), default=_encode_fraction, sort_keys=True,
                         separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(content.encode("ascii")).hexdigest()


class SkillEngine:
    def __init__(self, lessons: Iterable[CourseLesson] | None = None) -> None:
        self.math = MathematicalEngine()
        reviewed: dict[str, CourseLesson] = {}
        skills: dict[str, SkillDefinition] = {}
        identifiers: set[str] = set()
        for lesson in load_course() if lessons is None else lessons:
            if lesson.id in identifiers:
                raise ValueError(f"Duplicate skill identifier: {lesson.id}")
            identifiers.add(lesson.id)
            if lesson.id not in BINDINGS:
                continue
            binding = binding_for(lesson)
            if binding is None:
                raise ValueError(f"Skill source requires re-review: {lesson.id}")
            reviewed[lesson.id] = lesson
            skills[lesson.id] = SkillDefinition(
                lesson.id, lesson.title, lesson.grade, binding.family,
                SCOPES[binding.family], PARAMETER_STAGES,
                ("fraction_structure",) if binding.family == "fraction_add" else ())
        self._lessons: Mapping[str, CourseLesson] = MappingProxyType(reviewed)
        self.skills: Mapping[str, SkillDefinition] = MappingProxyType(skills)

    def _lesson(self, skill_id: str, stage: str) -> CourseLesson:
        if skill_id not in self.skills:
            raise ValueError(f"No reviewed skill generator: {skill_id}")
        if stage not in self.skills[skill_id].stages:
            raise ValueError(f"No reviewed skill stage: {stage}")
        return self._lessons[skill_id]

    def _fraction_parameters(self, skill_id: str) -> tuple[Parameters, ...]:
        skill = self.skills.get(skill_id)
        if skill is None or "fraction_structure" not in skill.generation_controls:
            raise ValueError(f"This skill has no reviewed fraction-structure control: {skill_id}")
        return parameter_pool(skill_id)

    def fraction_structures(self, skill_id: str) -> tuple[FractionStructure, ...]:
        """List the structures actually present in this skill's reviewed parameter pool."""
        return tuple(dict.fromkeys(_fraction_structure(p) for p in self._fraction_parameters(skill_id)))

    def fraction_structure(self, skill_id: str, parameters: Parameters) -> FractionStructure:
        """Describe written denominator demand, not measured instructional difficulty."""
        pool = self._fraction_parameters(skill_id)
        if any(type(value) is not int for value in parameters) or parameters not in pool:
            raise ValueError("Fraction structure requires parameters from the reviewed skill domain")
        return _fraction_structure(parameters)

    def generate(self, skill_id: str, stage: str, *, seed: int,
                 seen: set[str] | None = None,
                 fraction: FractionConstraints | None = None) -> Assessment | None:
        """Return a checked fresh challenge, or None when its reviewed pool is exhausted."""
        if type(seed) is not int:
            raise ValueError("A challenge seed must be an integer")
        return self.select(skill_id, stage, rng=random.Random(seed), seen=seen, fraction=fraction)

    def select(self, skill_id: str, stage: str, *, rng: random.Random | None = None,
               seen: set[str] | None = None, fraction: FractionConstraints | None = None,
               parameter_filter: Callable[[Parameters], bool] | None = None) -> Assessment | None:
        """Select with the caller's random stream and optional diagnostic eligibility."""
        lesson = self._lesson(skill_id, stage)
        if fraction is None:
            return choose(lesson, stage, set() if seen is None else seen, rng, parameter_filter=parameter_filter)
        pool = self._fraction_parameters(skill_id)

        def matches(parameters: Parameters) -> bool:
            return fraction.matches(_fraction_structure(parameters))

        if not any(matches(parameters) for parameters in pool):
            raise ValueError("No reviewed parameters match the fraction constraints")

        def eligible(parameters: Parameters) -> bool:
            return matches(parameters) and (parameter_filter is None or parameter_filter(parameters))

        return choose(lesson, stage, set() if seen is None else seen, rng, parameter_filter=eligible)

    def rebuild(self, skill_id: str, stage: str, parameters: Parameters) -> Assessment:
        """Reconstruct reviewed parameters, including forms in existing learner saves."""
        return build(self._lesson(skill_id, stage), stage, parameters)

    def reference(self, challenge: Assessment) -> ChallengeReference:
        """Pin the complete task and certificate, without changing the learner-save format."""
        expected = self.rebuild(challenge.lesson_id, challenge.stage, challenge.parameters)
        digest = _content_digest(challenge)
        if digest != _content_digest(expected):
            raise ValueError("Challenge does not match the reviewed skill generator")
        return ChallengeReference(challenge.lesson_id, challenge.stage, challenge.definition,
                                  challenge.parameters, digest)

    def explain(self, challenge: Assessment) -> tuple[SolutionStep, ...]:
        """Check the complete challenge before presenting any certificate as a solution."""
        self.reference(challenge)
        if challenge.certificate is None:
            raise ValueError("This challenge has no verified solution-step renderer")
        return render_certificate(challenge.certificate)

    def replay(self, reference: ChallengeReference) -> Assessment:
        """Rebuild exact parameters; never silently reroll or substitute changed content."""
        lesson = self._lesson(reference.skill_id, reference.stage)
        if reference.definition != definition(lesson, reference.stage):
            raise ChallengeChanged("The challenge definition has changed")
        challenge = self.rebuild(reference.skill_id, reference.stage, reference.parameters)
        if _content_digest(challenge) != reference.content_digest:
            raise ChallengeChanged("The challenge content has changed")
        return challenge


def select_challenge(lesson: CourseLesson, stage: str, seen: set[str],
                     rng: random.Random | None = None, *,
                     parameter_filter: Callable[[Parameters], bool] | None = None) -> Assessment | None:
    """Use the shared engine for one live lesson without loading the complete catalog."""
    return SkillEngine((lesson,)).select(lesson.id, stage, seen=seen, rng=rng, parameter_filter=parameter_filter)


def rebuild_challenge(lesson: CourseLesson, stage: str, parameters: Parameters) -> Assessment:
    return SkillEngine((lesson,)).rebuild(lesson.id, stage, parameters)


def explain_challenge(lesson: CourseLesson, challenge: Assessment) -> tuple[SolutionStep, ...]:
    return SkillEngine((lesson,)).explain(challenge)
