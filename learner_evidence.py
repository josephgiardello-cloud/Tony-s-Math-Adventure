"""Source-specific snapshots of existing learner evidence for one lesson target.

Story observations and Academy stage aggregates are deliberately not combined.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass

from course_progress import CourseProgress, FormState, StageEvidence
from curriculum.course import CourseLesson, TASK_STAGES
from learning import Evidence, LearnerProfile
from learning_events import AcademyAttempt
from learning_graph import LearningGraph


@dataclass(frozen=True)
class StoryObservation:
    skill_key: str
    evidence: Evidence


@dataclass(frozen=True)
class AcademyObservation:
    lesson_id: str
    stage: str
    evidence: StageEvidence
    latest_form: FormState | None


@dataclass(frozen=True)
class LearnerEvidence:
    objective_id: str
    story: tuple[StoryObservation, ...]
    academy: tuple[AcademyObservation, ...]
    academy_events: tuple[AcademyAttempt, ...]


def evidence_for_objective(graph: LearningGraph, lesson: CourseLesson,
                           story: LearnerProfile, academy: CourseProgress) -> LearnerEvidence:
    objective = graph.objectives.get(lesson.id)
    if objective is None or (objective.grade, objective.track) != (lesson.grade, lesson.track):
        raise ValueError(f"Unknown or mismatched learning objective: {lesson.id}")
    observations = tuple(
        StoryObservation(key, deepcopy(item))
        for key in objective.practice_skills
        if (progress := story.skills.get(key)) is not None
        for item in progress.recent
    )
    records = tuple(
        AcademyObservation(lesson.id, stage, deepcopy(record), deepcopy(academy.forms.get(record.instance_id)))
        for stage in TASK_STAGES
        if (record := academy.evidence(lesson, stage)) is not None
    )
    return LearnerEvidence(lesson.id, observations, records,
                           tuple(event for event in academy.events if event.lesson_id == lesson.id))
