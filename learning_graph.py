"""Validated lesson targets and explicitly partial story-practice links."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from types import MappingProxyType
from typing import Mapping

from curriculum.audit import AuditEntry, load_audit
from curriculum.course import CourseLesson, load_course
from curriculum.standards import STANDARD_BY_ID
from learning import CATALOG, SkillSpec


FOUNDATIONAL_PATHWAY_OBJECTIVES = (
    "K.CC.B.4b", "K.CC.B.5", "K.OA.A.2",
    "1.OA.B.3", "1.NBT.C.4", "1.NBT.C.5",
    "2.NBT.A.4", "2.NBT.B.5", "2.NBT.B.7",
    "3.NBT.A.2", "4.NBT.B.4", "5.NBT.A.3a", "5.NBT.B.7",
)

OBJECTIVE_PREREQUISITE_REASONS: Mapping[str, Mapping[str, str]] = MappingProxyType({
    target: MappingProxyType(reasons) for target, reasons in {
        "K.CC.B.4b": {"K.CC.B.4a": "Counting each object once supports using the last count as the set size."},
        "K.CC.B.5": {"K.CC.B.4b": "The last count tells how many objects are in the collection."},
        "K.OA.A.2": {"K.CC.B.5": "Counting collections can model the result of joining or separating."},
        "K.OA.A.3": {"K.CC.B.5": "Counting the whole and its parts helps check a decomposition."},
        "K.NBT.A.1": {"K.OA.A.3": "Thinking of a number as parts supports composing a teen number from ten and extra ones."},
        "1.OA.A.1": {"K.OA.A.2": "Joining and separating stories provide a basis for unknowns in different positions."},
        "1.OA.B.3": {"K.OA.A.2": "Joining groups provides a concrete basis for rearranging or regrouping addends."},
        "1.NBT.B.2a": {"K.NBT.A.1": "A ten and extra ones introduce the bundled unit used in two-digit numbers."},
        "1.NBT.B.3": {"1.NBT.B.2a": "Comparing tens relies on interpreting ten ones as one ten."},
        "1.NBT.C.4": {
            "K.NBT.A.1": "Composing a ten and extra ones supports combining tens and ones.",
            "1.OA.B.3": "Reordering and regrouping addends supports place-value addition.",
        },
        "1.NBT.C.5": {"1.NBT.C.4": "Adding a ten using place value supports reasoning about a ten more."},
        "2.OA.A.1": {"1.OA.A.1": "One-step unknowns provide a basis for tracking changes in two-step stories."},
        "2.OA.C.4": {
            "K.OA.A.1": "Representing joining supports adding equal rows.",
            "K.CC.B.5": "Counting objects supports checking the total in an array.",
        },
        "2.NBT.A.1a": {"1.NBT.B.2a": "The ten as a bundled unit can itself be grouped into a hundred."},
        "2.NBT.A.1b": {"2.NBT.A.1a": "Understanding ten tens as one hundred supports reading whole hundreds."},
        "2.NBT.A.3": {"2.NBT.A.1a": "The hundred as a bundled unit supports naming and expanding three-digit numbers."},
        "2.NBT.A.4": {"1.NBT.B.3": "Comparing tens and ones prepares learners to compare hundreds first."},
        "2.NBT.B.5": {"1.NBT.C.4": "Combining tens and ones supports addition and subtraction within one hundred."},
        "2.NBT.B.6": {
            "2.NBT.B.5": "Adding two-digit numbers supports combining several two-digit addends.",
            "1.OA.B.3": "Reordering and regrouping addends helps make convenient pairs.",
        },
        "2.NBT.B.7": {
            "2.NBT.B.5": "Two-digit place-value computation supports extending the same ideas to hundreds.",
            "2.NBT.A.1a": "Trading ten tens for a hundred supports regrouping across the hundreds place.",
        },
        "2.G.A.3": {"1.G.A.3": "Equal halves and fourths introduce partitioning a whole into equal shares."},
        "3.OA.A.1": {"2.OA.C.4": "Equal rows and repeated addition provide a model for multiplication as equal groups."},
        "3.OA.A.2": {"3.OA.A.1": "Equal-group multiplication helps relate a quotient to a missing factor."},
        "3.OA.A.3": {
            "3.OA.A.1": "Interpreting products as equal groups helps model multiplication stories.",
            "3.OA.A.2": "Interpreting equal shares and groups helps model division stories.",
        },
        "3.OA.A.4": {"3.OA.A.2": "A quotient can identify a missing factor in an equal-group equation."},
        "3.NBT.A.2": {"2.NBT.B.7": "Three-digit place-value strategies support fluency within one thousand."},
        "3.NF.A.1": {"2.G.A.3": "Equal shares of one whole provide the parts that unit fractions name and count."},
        "3.NF.A.2a": {"3.NF.A.1": "A unit fraction names one equal-length part of the interval from zero to one."},
        "3.NF.A.2b": {"3.NF.A.2a": "Locating one unit fraction prepares learners to count several equal steps from zero."},
        "3.NF.A.3a": {"3.NF.A.2b": "Locating fractions on the same number line helps identify equal amounts at the same point."},
        "3.NF.A.3b": {"3.NF.A.3a": "Understanding equal amounts helps learners create another fraction name for the same amount."},
        "3.NF.A.3c": {"3.NF.A.2b": "Counting fractional steps beyond one supports recognizing fractions equal to whole numbers."},
        "3.NF.A.3d": {"3.NF.A.1": "Understanding the size and number of equal parts supports comparing fractions of the same whole."},
        "4.NBT.B.4": {"3.NBT.A.2": "Regrouping within one thousand supports extending a written method to more places."},
        "4.NF.A.1": {"3.NF.A.3b": "Creating equivalent fractions by repartitioning supports explaining the general equivalence rule."},
        "4.NF.A.2": {
            "3.NF.A.3d": "Comparing equal fractional units supports comparing fractions with unlike units.",
            "4.NF.A.1": "Equivalent fractions can rename amounts in a common unit for comparison.",
        },
        "4.NF.B.3a": {"3.NF.A.1": "Counting equal unit fractions supports joining or separating like fractional units."},
        "5.NBT.A.3a": {"4.NBT.A.1": "Relationships between adjacent whole-number places prepare for extending place value to decimals."},
        "5.NBT.B.7": {
            "4.NBT.B.4": "Aligning and regrouping whole-number places supports place-value computation with decimals.",
            "5.NBT.A.3a": "Reading decimal places helps align tenths and hundredths by value.",
        },
        "5.NF.A.1": {
            "4.NF.B.3a": "Joining and separating like fractional units supports calculation after finding a common unit.",
            "4.NF.A.1": "Equivalent fractions rename unlike units as a shared unit before addition or subtraction.",
        },
        "5.NF.A.2": {"5.NF.A.1": "Adding and subtracting fractions with unlike units supports solving same-whole story problems."},
        "5.NF.B.4a": {
            "3.NF.A.1": "Unit fractions provide the fractional-unit language for multiplying a fraction by a whole.",
            "4.NF.B.4a": "Multiplying a fraction by a whole extends repeated equal fractional units.",
        },
        "5.NF.B.4b": {
            "5.NF.B.4a": "Multiplying a fraction by a whole prepares the area interpretation of a product of two fractions.",
            "4.MD.A.3": "Area reasoning for rectangles connects fractional side lengths to tiled area.",
        },
    }.items()
})
OBJECTIVE_PREREQUISITES: Mapping[str, tuple[str, ...]] = MappingProxyType({
    target: tuple(reasons) for target, reasons in OBJECTIVE_PREREQUISITE_REASONS.items()
})


@dataclass(frozen=True)
class LearningObjective:
    id: str
    grade: int
    track: str
    practice_skills: tuple[str, ...]


@dataclass(frozen=True)
class LearningGraph:
    objectives: Mapping[str, LearningObjective]
    prerequisites: Mapping[str, tuple[str, ...]]
    objective_prerequisites: Mapping[str, tuple[str, ...]]
    objective_prerequisite_reasons: Mapping[str, Mapping[str, str]]


def _valid_reason(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def build_learning_graph(lessons: tuple[CourseLesson, ...], entries: tuple[AuditEntry, ...],
                         skills: Mapping[str, SkillSpec],
                         objective_prerequisites: Mapping[str, tuple[str, ...]] = OBJECTIVE_PREREQUISITES,
                         objective_prerequisite_reasons: Mapping[str, Mapping[str, str]] | None = None) -> LearningGraph:
    lesson_by_id = {lesson.id: lesson for lesson in lessons}
    entry_by_id = {entry.id: entry for entry in entries}
    if len(lesson_by_id) != len(lessons):
        raise ValueError("Duplicate lesson objective")
    if len(entry_by_id) != len(entries):
        raise ValueError("Duplicate audit objective")
    core = {lesson.id for lesson in lessons if lesson.track == "core"}
    if core != entry_by_id.keys():
        raise ValueError("Core objectives and audit entries do not match")
    for key, spec in skills.items():
        if key != spec.key:
            raise ValueError(f"Skill key mismatch: {key}")
        if len(set(spec.prerequisites)) != len(spec.prerequisites):
            raise ValueError(f"Duplicate prerequisite for {key}")
        for prerequisite in spec.prerequisites:
            if prerequisite not in skills:
                raise ValueError(f"Unknown prerequisite {prerequisite} for {key}")
            if skills[prerequisite].grade > spec.grade:
                raise ValueError(f"Later-grade prerequisite {prerequisite} for {key}")

    visited: set[str] = set()
    visiting: set[str] = set()

    def visit(key: str) -> None:
        if key in visiting:
            raise ValueError(f"Cycle in skill prerequisites at {key}")
        if key in visited:
            return
        visiting.add(key)
        for prerequisite in skills[key].prerequisites:
            visit(prerequisite)
        visiting.remove(key)
        visited.add(key)

    for key in skills:
        visit(key)

    objectives: dict[str, LearningObjective] = {}
    for lesson in lessons:
        mapped = entry_by_id[lesson.id].practice_skills if lesson.track == "core" else ()
        if lesson.track == "core":
            standard = STANDARD_BY_ID.get(lesson.id)
            if standard is None or standard.grade != lesson.grade or lesson.id not in lesson.standards:
                raise ValueError(f"Invalid core objective {lesson.id}")
        if len(set(mapped)) != len(mapped):
            raise ValueError(f"Duplicate practice link for {lesson.id}")
        for key in mapped:
            if key not in skills or skills[key].grade != lesson.grade:
                raise ValueError(f"Unknown or wrong-grade practice skill {key} for {lesson.id}")
        objectives[lesson.id] = LearningObjective(lesson.id, lesson.grade, lesson.track, mapped)
    for key, prerequisites in objective_prerequisites.items():
        if key not in core:
            raise ValueError(f"Unknown core prerequisite target {key}")
        if len(set(prerequisites)) != len(prerequisites):
            raise ValueError(f"Duplicate objective prerequisite for {key}")
        for prerequisite in prerequisites:
            if prerequisite not in core:
                raise ValueError(f"Unknown objective prerequisite {prerequisite} for {key}")
            if objectives[prerequisite].grade > objectives[key].grade:
                raise ValueError(f"Later-grade objective prerequisite {prerequisite} for {key}")
    visited.clear()
    visiting.clear()

    def visit_objective(key: str) -> None:
        if key in visiting:
            raise ValueError(f"Cycle in objective prerequisites at {key}")
        if key in visited:
            return
        visiting.add(key)
        for prerequisite in objective_prerequisites.get(key, ()):
            visit_objective(prerequisite)
        visiting.remove(key)
        visited.add(key)

    for key in objective_prerequisites:
        visit_objective(key)
    if objective_prerequisite_reasons is None:
        objective_prerequisite_reasons = (OBJECTIVE_PREREQUISITE_REASONS
                                          if objective_prerequisites is OBJECTIVE_PREREQUISITES else {})
    expected_edges = {(target, prerequisite) for target, prerequisites in objective_prerequisites.items()
                      for prerequisite in prerequisites}
    documented_edges = {(target, prerequisite) for target, reasons in objective_prerequisite_reasons.items()
                        for prerequisite in reasons}
    if (expected_edges != documented_edges or any(
            not _valid_reason(reason) for reasons in objective_prerequisite_reasons.values()
            for reason in reasons.values())):
        raise ValueError("Every objective prerequisite must have exactly one instructional reason")
    reasons = MappingProxyType({target: MappingProxyType(dict(items))
                                for target, items in objective_prerequisite_reasons.items()})
    return LearningGraph(MappingProxyType(objectives),
                         MappingProxyType({key: spec.prerequisites for key, spec in skills.items()}),
                         MappingProxyType(dict(objective_prerequisites)), reasons)


@lru_cache(maxsize=1)
def learning_graph() -> LearningGraph:
    graph = build_learning_graph(load_course(), load_audit(), CATALOG)
    if (len(set(FOUNDATIONAL_PATHWAY_OBJECTIVES)) != len(FOUNDATIONAL_PATHWAY_OBJECTIVES)
            or any(key not in graph.objectives or not graph.objective_prerequisites.get(key)
                   for key in FOUNDATIONAL_PATHWAY_OBJECTIVES)
            or {graph.objectives[key].grade for key in FOUNDATIONAL_PATHWAY_OBJECTIVES} != set(range(6))):
        raise ValueError("Invalid K–5 foundational pathway objectives")
    return graph
