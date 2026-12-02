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

OBJECTIVE_PREREQUISITES: Mapping[str, tuple[str, ...]] = MappingProxyType({
    "K.CC.B.4b": ("K.CC.B.4a",),
    "K.CC.B.5": ("K.CC.B.4b",),
    "K.OA.A.2": ("K.CC.B.5",),
    "K.OA.A.3": ("K.CC.B.5",),
    "1.OA.A.1": ("K.OA.A.2",),
    "1.OA.B.3": ("K.OA.A.2",),
    "1.NBT.C.4": ("K.NBT.A.1", "1.OA.B.3"),
    "1.NBT.C.5": ("1.NBT.C.4",),
    "2.OA.A.1": ("1.OA.A.1",),
    "2.OA.C.4": ("K.OA.A.1", "K.CC.B.5"),
    "2.NBT.A.4": ("1.NBT.B.3",),
    "2.NBT.B.5": ("1.NBT.C.4",),
    "2.NBT.B.7": ("2.NBT.B.5", "2.NBT.A.1a"),
    "3.NBT.A.2": ("2.NBT.B.7",),
    "4.NBT.B.4": ("3.NBT.A.2",),
    "5.NBT.A.3a": ("4.NBT.A.1",),
    "5.NBT.B.7": ("4.NBT.B.4", "5.NBT.A.3a"),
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


def build_learning_graph(lessons: tuple[CourseLesson, ...], entries: tuple[AuditEntry, ...],
                         skills: Mapping[str, SkillSpec],
                         objective_prerequisites: Mapping[str, tuple[str, ...]] = OBJECTIVE_PREREQUISITES) -> LearningGraph:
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
    return LearningGraph(MappingProxyType(objectives),
                         MappingProxyType({key: spec.prerequisites for key, spec in skills.items()}),
                         MappingProxyType(dict(objective_prerequisites)))


@lru_cache(maxsize=1)
def learning_graph() -> LearningGraph:
    graph = build_learning_graph(load_course(), load_audit(), CATALOG)
    if (len(set(FOUNDATIONAL_PATHWAY_OBJECTIVES)) != len(FOUNDATIONAL_PATHWAY_OBJECTIVES)
            or any(key not in graph.objectives or not graph.objective_prerequisites.get(key)
                   for key in FOUNDATIONAL_PATHWAY_OBJECTIVES)
            or {graph.objectives[key].grade for key in FOUNDATIONAL_PATHWAY_OBJECTIVES} != set(range(6))):
        raise ValueError("Invalid K–5 foundational pathway objectives")
    return graph
