"""Source-specific snapshots of existing learner evidence for one lesson target.

Story observations and Academy stage aggregates are deliberately not combined.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Literal

from course_progress import CourseProgress, FormState, StageEvidence, task_fingerprint
from curriculum.assessments import PARAMETER_STAGES, binding_for, definition
from curriculum.course import CourseLesson, TASK_STAGES
from learning import Evidence, LearnerProfile
from learning_events import AcademyAttempt
from learning_graph import LearningGraph


@dataclass(frozen=True)
class AttemptEvidence:
    source: Literal["story", "academy"]
    association: Literal["partial_practice", "objective_task"]
    source_key: str
    stage: str
    item_id: str
    event_id: str | None
    attempt: int
    timestamp: float | None
    correct: bool
    assisted: bool | None
    response: str
    misconception: str | None
    representation: str | None
    response_mode: str | None
    mathematical_key: str | None
    retention_context: bool
    diagnostic_phase: str | None
    diagnostic_result: str | None
    current_definition: bool | None


@dataclass(frozen=True)
class AttemptWindow:
    earlier: int
    earlier_unaided_first: int
    recent: int
    recent_unaided_first: int
    unknown_assistance: int
    excluded_stale: int


@dataclass(frozen=True)
class StoryCoverage:
    skill_key: str
    questions: int
    recorded_first_responses: int
    unavailable_first_responses: int


@dataclass(frozen=True)
class ActivityEvidence:
    source: Literal["story", "academy"]
    source_key: str
    event_id: str
    kind: str
    stage: str
    item_id: str | None
    content_id: str | None
    timestamp: float
    representation: str | None
    mathematical_key: str | None
    diagnostic_pattern: str | None
    diagnostic_status: str | None


def attempt_windows(attempts: tuple[AttemptEvidence, ...]) -> dict[tuple[str, str, str], AttemptWindow]:
    """Summarize the last eight recorded attempts per source, skill and stage, without blending sources."""
    groups: dict[tuple[str, str, str], list[AttemptEvidence]] = {}
    for item in attempts:
        groups.setdefault((item.source, item.source_key, item.stage), []).append(item)
    result: dict[tuple[str, str, str], AttemptWindow] = {}
    for key, items in groups.items():
        eligible = [item for item in items if item.source == "story" or item.current_definition is True]
        earlier, recent = eligible[:-8], eligible[-8:]

        def unaided_first(group: list[AttemptEvidence]) -> int:
            return sum(item.attempt == 1 and item.correct and item.assisted is False for item in group)

        result[key] = AttemptWindow(len(earlier), unaided_first(earlier), len(recent), unaided_first(recent),
                                    sum(item.assisted is None for item in eligible), len(items) - len(eligible))
    return result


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
    attempts: tuple[AttemptEvidence, ...]
    story_coverage: tuple[StoryCoverage, ...]
    activities: tuple[ActivityEvidence, ...]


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
    attempts: list[AttemptEvidence] = []
    coverage: list[StoryCoverage] = []
    activities: list[ActivityEvidence] = []
    for key in objective.practice_skills:
        progress = story.skills.get(key)
        if progress is None:
            continue
        first_ids = ({item.question_id for item in progress.history + progress.recent}
                     | {event.question_id for event in progress.events if event.attempt == 1})
        coverage.append(StoryCoverage(key, progress.questions, len(first_ids), progress.questions - len(first_ids)))
        activities.extend(
            ActivityEvidence("story", key, activity.event_id, activity.kind, "", activity.question_id, None,
                             activity.timestamp, activity.representation or None, activity.mathematical_key or None,
                             None, None)
            for activity in progress.activities)
        covered = {(event.question_id, event.attempt) for event in progress.events}
        for item in progress.history + progress.recent:
            for index, response in enumerate(item.responses, 1):
                if (item.question_id, index) not in covered:
                    attempts.append(AttemptEvidence(
                        "story", "partial_practice", key, "", item.question_id, None, index,
                        item.timestamp if index == 1 else None, response.correct,
                        item.assisted if index == 1 else None, response.answer, response.misconception or None,
                        item.representation or None, None,
                        item.mathematical_key or None, item.retention, None, None, None))
        attempts.extend(
            AttemptEvidence("story", "partial_practice", key, "", event.question_id, event.event_id,
                            event.attempt, event.timestamp, event.correct, event.assisted, event.answer,
                            event.misconception or None,
                            event.representation or None, None, event.mathematical_key or None,
                            event.retention, event.diagnostic_phase or None,
                            {"instruction": "pattern_supported", "not_supported": "pattern_not_supported",
                             "retest_correct": "correct", "retest_incorrect": "incorrect"}.get(
                                 event.diagnostic_result, event.diagnostic_result or None), None)
            for event in progress.events)
    events = tuple(event for event in academy.events if event.lesson_id == lesson.id)

    def current_definition(event: AcademyAttempt) -> bool:
        state = academy.forms.get(event.form_id)
        if state is None:
            return False
        if state.family == "fixed":
            return state.definition == task_fingerprint(lesson, event.stage)
        return (event.stage in PARAMETER_STAGES and binding_for(lesson) is not None
                and state.definition == definition(lesson, event.stage))

    attempts.extend(
        AttemptEvidence("academy", "objective_task", event.lesson_id, event.stage, event.form_id,
                        event.event_id, event.form_attempt, event.timestamp, event.correct, event.assisted, event.response,
                        None, None, event.response_mode or None, event.mathematical_key or None, event.delayed,
                        event.purpose if event.purpose not in ("unknown", "practice") else None,
                        event.diagnostic_result or None, current_definition(event))
        for event in events)
    activities.extend(
        ActivityEvidence("academy", activity.lesson_id, activity.event_id, activity.kind, activity.stage,
                         activity.form_id or None, activity.content_id, activity.timestamp,
                         None, None,
                         activity.diagnostic_pattern or None,
                         activity.diagnostic_status if activity.diagnostic_status != "none" else None)
        for activity in academy.activities if activity.lesson_id == lesson.id)
    return LearnerEvidence(lesson.id, observations, records, events, tuple(attempts), tuple(coverage), tuple(activities))
