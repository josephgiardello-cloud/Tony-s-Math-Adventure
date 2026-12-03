"""Reusable lesson-expansion contracts for the Academy.

This module describes the instructional, assessment, prerequisite and evidence
requirements around existing CourseLesson data. It does not replace course JSON
or introduce a separate curriculum model.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .course import CourseLesson, TASK_STAGES


ASSESSMENT_STAGES = ("independent", "application", "retention")
DIFFICULTY_LEVELS = (1, 2, 3)


@dataclass(frozen=True)
class LessonExpansion:
    lesson_id: str
    prerequisite_ids: tuple[str, ...]
    difficulty_levels: tuple[int, ...]
    misconceptions: tuple[str, ...]
    representation_modes: tuple[str, ...]
    diagnostic_tags: tuple[str, ...]

    def validate(self, lesson: CourseLesson) -> None:
        if lesson.id != self.lesson_id:
            raise ValueError("Expansion contract identifies a different lesson")
        if set(self.difficulty_levels) != set(DIFFICULTY_LEVELS):
            raise ValueError(f"{lesson.id}: all three difficulty levels are required")
        if not self.prerequisite_ids or not self.misconceptions or not self.representation_modes:
            raise ValueError(f"{lesson.id}: prerequisites, misconceptions and representations are required")
        if not lesson.misconception.strip():
            raise ValueError(f"{lesson.id}: lesson misconception is missing")
        for stage in ASSESSMENT_STAGES:
            task = lesson.task(stage)
            if not task.prompt or not task.hint or not task.explanation:
                raise ValueError(f"{lesson.id}/{stage}: prompt, hint and explanation are required")
        if lesson.guided.prompt == "" or lesson.guided.explanation == "":
            raise ValueError(f"{lesson.id}: guided practice is incomplete")


GRADE_3_FRACTION_EXPANSIONS: tuple[LessonExpansion, ...] = (
    LessonExpansion("3.NF.A.1", ("2.G.A.3",),
                    DIFFICULTY_LEVELS,
                    ("The shaded count does not name the fraction if the parts are unequal.",
                     "A numerator may not count unit parts from the wrong denominator."),
                    ("equal-part strips", "dot pictures"),
                    ("unequal_parts", "wrong_unit_count")),
    LessonExpansion("3.NF.A.2a", ("3.NF.A.1",),
                    DIFFICULTY_LEVELS,
                    ("A unit fraction is not located by its denominator alone.",
                     "The interval from zero to one must be partitioned into equal lengths."),
                    ("number line", "unit fraction strips"),
                    ("unit_fraction_location", "unequal_intervals")),
    LessonExpansion("3.NF.A.2b", ("3.NF.A.2a",),
                    DIFFICULTY_LEVELS,
                    ("A non-unit fraction is not the denominator count.",
                     "A point beyond one must use another whole interval."),
                    ("number line", "step counting"),
                    ("wrong_fraction_count", "whole_boundary")),
    LessonExpansion("3.NF.A.3a", ("3.NF.A.2b",),
                    DIFFICULTY_LEVELS,
                    ("Denominator size alone does not determine fraction size.",
                     "Equivalent fractions must refer to equal-sized wholes."),
                    ("paired strips", "number line"),
                    ("denominator_only", "different_whole")),
    LessonExpansion("3.NF.A.3b", ("3.NF.A.3a",),
                    DIFFICULTY_LEVELS,
                    ("Multiplying only the numerator or denominator changes the amount.",
                     "A finer partition must split every original part the same way."),
                    ("paired strips", "number line", "written fraction"),
                    ("unbalanced_multiplication", "unequal_repartition")),
    LessonExpansion("3.NF.A.3c", ("3.NF.A.2b",),
                    DIFFICULTY_LEVELS,
                    ("A fraction equal to a whole is not always the numerator itself.",
                     "Do not count every whole as only one fractional unit."),
                    ("number line", "part groups"),
                    ("whole_not_grouped", "wrong_whole_count")),
    LessonExpansion("3.NF.A.3d", ("3.NF.A.1", "3.NF.A.3a"),
                    DIFFICULTY_LEVELS,
                    ("Denominators cannot be compared alone when numerators differ.",
                     "Fractions can only be compared when they refer to the same whole."),
                    ("paired strips", "number line", "comparison"),
                    ("denominator_only", "different_whole")),
)

GRADE_4_5_6_FRACTION_STANDARDS = (
    "4.NF.A.1", "4.NF.A.2",
    "4.NF.B.3a", "4.NF.B.3b", "4.NF.B.3c", "4.NF.B.3d",
    "4.NF.B.4a", "4.NF.B.4b", "4.NF.B.4c",
    "5.NF.A.1", "5.NF.A.2",
    "5.NF.B.3", "5.NF.B.4a", "5.NF.B.4b",
    "5.NF.B.5a", "5.NF.B.5b", "5.NF.B.6",
    "5.NF.B.7a", "5.NF.B.7b", "5.NF.B.7c",
    "6.NS.A.1",
)

EXPANSION_BY_LESSON = {item.lesson_id: item for item in GRADE_3_FRACTION_EXPANSIONS}


def validate_lesson_expansions(lessons: Iterable[CourseLesson]) -> tuple[str, ...]:
    by_id = {lesson.id: lesson for lesson in lessons}
    errors: list[str] = []
    for lesson_id, spec in EXPANSION_BY_LESSON.items():
        lesson = by_id.get(lesson_id)
        if lesson is None:
            errors.append(f"{lesson_id}: missing Grade 3 fraction lesson")
            continue
        try:
            spec.validate(lesson)
        except ValueError as error:
            errors.append(str(error))
        for prerequisite in spec.prerequisite_ids:
            if prerequisite not in by_id:
                errors.append(f"{lesson_id}: missing prerequisite lesson {prerequisite}")
    for lesson_id in GRADE_4_5_6_FRACTION_STANDARDS:
        lesson = by_id.get(lesson_id)
        if lesson is None:
            errors.append(f"{lesson_id}: missing required fraction lesson")
            continue
        if not lesson.misconception.strip():
            errors.append(f"{lesson_id}: misconception remediation text is missing")
        if not lesson.guided.hint or not lesson.guided.explanation:
            errors.append(f"{lesson_id}: guided practice must include hint and explanation")
        for stage in ASSESSMENT_STAGES:
            task = lesson.task(stage)
            if not task.prompt or not task.hint or not task.explanation:
                errors.append(f"{lesson_id}/{stage}: prompt, hint and explanation are required")
    return tuple(errors)
