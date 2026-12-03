"""Source-aware instructional decisions, never a blended mastery percentage.

Audit links identify related practice, not fulfillment of a leaf standard.
Academy form evidence and fresh story questions retain separate denominators.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache
import math
import random

from course_progress import CourseProgress, StageEvidence, current_unaided, instruction_fingerprint
from curriculum.course import CourseLesson, TASK_STAGES
from curriculum.core import multiplication_identity
from curriculum.extension_scope import ALGEBRA_I
from diagnostics import ARRAY_LESSON, ARRAY_SKILL, OPERATION_UNRESOLVED, diagnostic_text
from learner_evidence import LearnerEvidence, evidence_for_objective
from learning import CATALOG, LearnerProfile, Selection, SkillProgress, SkillSpec
from learning_graph import FOUNDATIONAL_PATHWAY_OBJECTIVES, learning_graph


@lru_cache(maxsize=1)
def _links() -> dict[str, tuple[str, ...]]:
    return {objective.id: objective.practice_skills for objective in learning_graph().objectives.values()
            if objective.track == "core"}


@dataclass(frozen=True)
class DecisionFactor:
    source: str
    rule: str
    subject: str
    stage: str = ""
    evidence_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class LearningAction:
    source: str
    grade: int
    reason: str
    lesson_id: str = ""
    stage: str = ""
    skill_key: str = ""
    factors: tuple[DecisionFactor, ...] = ()


class LearnerIntelligence:
    def __init__(self, story: LearnerProfile, academy: CourseProgress, lessons: tuple[CourseLesson, ...]):
        self.story, self.academy = story, academy
        self.lessons = {lesson.id: lesson for lesson in lessons}
        self.core = tuple(lesson for lesson in lessons if lesson.track == "core")

    @staticmethod
    def _time(now: float) -> None:
        if isinstance(now, bool) or not math.isfinite(now) or now <= 0:
            raise ValueError("Instructional decisions require a positive finite timestamp")

    def linked(self, key: str) -> tuple[CourseLesson, ...]:
        if key not in CATALOG:
            raise ValueError(f"Unknown story skill: {key}")
        return tuple(lesson for lesson in self.core if key in _links()[lesson.id])

    def evidence_for_objective(self, objective_id: str) -> LearnerEvidence:
        if objective_id not in self.lessons:
            raise ValueError(f"Unknown learning objective: {objective_id}")
        return evidence_for_objective(learning_graph(), self.lessons[objective_id], self.story, self.academy)

    def _sync_array_followup(self) -> None:
        progress = self.story.skills.get(ARRAY_SKILL)
        if progress is None or not progress.diagnostics:
            return
        episode = progress.diagnostics[-1]
        if episode.status != "instruction" or ARRAY_LESSON not in self.lessons:
            return
        lesson = self.lessons[ARRAY_LESSON]
        guided = self.academy.evidence(lesson, "guided")
        study = self.academy.study.get(lesson.id, 0)
        if (guided is not None and guided.last_correct and guided.attempts
                and study > episode.probe_at and guided.last_at >= study):
            episode.instruction_at = guided.last_at
            episode.status = "retest"

    def _story_ready(self, lesson: CourseLesson) -> bool:
        return self._ready_story_skill(lesson) is not None

    def _ready_story_skill(self, lesson: CourseLesson) -> str | None:
        return next((key for key in _links().get(lesson.id, ())
                     if (progress := self.story.skills.get(key)) is not None
                     and progress.demonstrated(CATALOG[key])), None)

    def _support(self, lesson: CourseLesson) -> bool:
        return any(record.pending_help or (record.attempts and (not record.last_correct or record.last_assisted))
                   for stage in TASK_STAGES if stage != "guided"
                   and (record := self.academy.evidence(lesson, stage)) is not None)

    def _needs_fresh_confirmation(self, lesson: CourseLesson, stage: str) -> bool:
        record = self.academy.evidence(lesson, stage)
        state = self.academy.forms.get(record.instance_id) if record is not None else None
        return bool(current_unaided(record) and record is not None and state is not None
                    and state.family != "fixed" and not record.last_first_unaided
                    and record.delayed_at != record.last_at)

    def _lesson_action(self, lesson: CourseLesson, now: float) -> LearningAction:
        def action(stage: str, reason: str, factors: tuple[DecisionFactor, ...] = ()) -> LearningAction:
            return LearningAction("academy", lesson.grade, reason, lesson.id, stage, factors=factors)

        def guided_followup(guided: StageEvidence | None) -> LearningAction | None:
            if (lesson.id not in FOUNDATIONAL_PATHWAY_OBJECTIVES or guided is None
                    or not guided.attempts or guided.last_correct):
                return None
            taught_after = any(item.lesson_id == lesson.id and item.kind == "stage_opened"
                               and item.stage == "teaching" and item.timestamp > guided.last_at
                               and item.content_id == instruction_fingerprint(lesson, "teaching")
                               for item in self.academy.activities)
            if not taught_after:
                factor = DecisionFactor("academy", "guided_incorrect", lesson.id, "guided",
                                        (guided.instance_id,) if guided.instance_id else ())
                return action("teaching", "The guided answer needs support; revisit the explanation before retrying.",
                              (factor,))
            return action("guided", "The explanation was opened after the guided attempt; try guided practice again.")

        diagnostic = self._operation_action(lesson)
        if diagnostic is not None:
            return diagnostic
        if (lesson.id in FOUNDATIONAL_PATHWAY_OBJECTIVES
                and not (current_unaided(self.academy.evidence(lesson, "independent"))
                         and current_unaided(self.academy.evidence(lesson, "application")))):
            for key in learning_graph().objective_prerequisites.get(lesson.id, ()):
                prerequisite = self.lessons[key]
                if not (current_unaided(self.academy.evidence(prerequisite, "independent"))
                        and current_unaided(self.academy.evidence(prerequisite, "application"))):
                    foundation = self._lesson_action(prerequisite, now)
                    rationale = learning_graph().objective_prerequisite_reasons[lesson.id][key]
                    return replace(foundation, reason=f"Foundation for {lesson.id}: {rationale} {foundation.reason}")
        if self._support(lesson):
            for key in learning_graph().objective_prerequisites.get(lesson.id, ()):
                prerequisite = self.lessons.get(key)
                if prerequisite is not None and self._support(prerequisite):
                    foundation = self._lesson_action(prerequisite, now)
                    rationale = learning_graph().objective_prerequisite_reasons[lesson.id][key]
                    return replace(foundation, reason=f"Foundation for {lesson.id}: {rationale} {foundation.reason}")
            guided = self.academy.evidence(lesson, "guided")
            failures = [(stage, record) for stage in TASK_STAGES if stage != "guided"
                        and (record := self.academy.evidence(lesson, stage)) is not None
                        and (record.pending_help or (record.attempts and (not record.last_correct or record.last_assisted)))]
            stage, record = max(failures, key=lambda item: item[1].last_at)
            if guided is not None and guided.last_at > record.last_at:
                followup = guided_followup(guided)
                if followup is not None:
                    return followup
            if (guided is not None and guided.last_correct and not record.pending_help
                    and guided.last_at > record.last_at):
                return action(stage, "Guided support is complete. Retry the indicated check; new forms and repeats stay distinct.")
            return action("guided", "An Academy check needs support. Rebuild the idea before another independent check.")
        if self.academy.retention_due(lesson, now):
            return action("retention", "Academy independent and application checks are due for delayed review.")
        for stage in ("independent", "application"):
            if self._needs_fresh_confirmation(lesson, stage):
                return action(stage, "That success repeated a seen form. Try new numbers if available; "
                              "otherwise keep practicing and return for delayed review.")
        independent = self.academy.evidence(lesson, "independent")
        application = self.academy.evidence(lesson, "application")
        if current_unaided(independent) and not current_unaided(application):
            return action("application", "An unaided Academy check is recorded; apply the idea in its different context.")
        if not current_unaided(independent):
            guided = self.academy.evidence(lesson, "guided")
            followup = guided_followup(guided)
            if followup is not None:
                return followup
            ready_skill = self._ready_story_skill(lesson)
            if ready_skill is not None:
                progress = self.story.skills[ready_skill]
                factor = DecisionFactor("story", "demonstrated_story_skill", ready_skill,
                                        evidence_ids=tuple(item.question_id for item in progress.recent))
                return action("independent", "Related story readiness suggests trying the Academy construction unaided.",
                              (factor,))
            if guided is not None and guided.last_correct:
                factor = DecisionFactor("academy", "guided_correct", lesson.id, "guided",
                                        (guided.instance_id,) if guided.instance_id else ())
                return action("independent", "Guided work suggests trying the Academy construction unaided.", (factor,))
            openings = [item for item in self.academy.activities
                        if item.lesson_id == lesson.id and item.kind == "stage_opened"]
            if (lesson.id in FOUNDATIONAL_PATHWAY_OBJECTIVES and guided is None
                    and (lesson.id not in self.academy.study or openings)):
                viewed = {item.stage: item for item in openings
                          if item.content_id == instruction_fingerprint(lesson, item.stage)}
                descriptions = {
                    "discover": "Explore the concept before instruction.",
                    "teaching": "Open the explanation before the worked example.",
                    "worked": "Open the worked example before guided practice.",
                }
                for stage, reason in descriptions.items():
                    if stage not in viewed:
                        factor = DecisionFactor("academy", "instruction_opening_not_recorded", lesson.id, stage)
                        return action(stage, reason, (factor,))
                factors = tuple(DecisionFactor("academy", "instruction_opened", lesson.id, stage,
                                               (viewed[stage].event_id,))
                                for stage in descriptions)
                return action("guided", "The discovery, explanation, and worked example were opened; "
                              "try guided practice. Opening a page does not prove understanding.", factors)
            if lesson.id in self.academy.study:
                return action("guided", "Earlier study is recorded; use guided practice before checking independently.")
            return action("teaching", "Introduce this concept with instruction and a worked example.")
        mapped = _links().get(lesson.id, ())
        if mapped:
            key = min(mapped, key=lambda item: self.story.skills.get(item, SkillProgress()).questions)
            return LearningAction("story", CATALOG[key].grade,
                                  "Both Academy checks are recorded. Try varied story examples without recycling those results.",
                                  skill_key=key)
        return action("retention", "Both checks are recorded. Optional practice is available; only a due review counts as delayed.")

    def _operation_action(self, lesson: CourseLesson) -> LearningAction | None:
        episode = self.academy.operation_episode(lesson)
        if episode is None or episode.status not in OPERATION_UNRESOLVED:
            return None
        if episode.status == "instruction":
            stage = "guided" if episode.teaching_at else "teaching"
        elif episode.status in ("transfer_support", "transfer_unavailable"):
            stage = "guided"
        else:
            stage = episode.transfer_stage if episode.status == "transfer" else episode.stage
        return LearningAction("academy", lesson.grade, diagnostic_text(episode), lesson.id, stage)

    def for_skill(self, key: str, now: float) -> LearningAction:
        self._time(now)
        self._sync_array_followup()
        if key == ARRAY_SKILL:
            progress = self.story.skills.get(key)
            episode = progress.diagnostics[-1] if progress is not None and progress.diagnostics else None
            if episode is not None and episode.status == "instruction" and ARRAY_LESSON in self.lessons:
                stage = "guided" if self.academy.study.get(ARRAY_LESSON, 0) > episode.probe_at else "teaching"
                return LearningAction("academy", 2, "Two different array responses suggest revisiting equal rows; "
                                      "this is not a diagnosis.", ARRAY_LESSON, stage, key)
            if episode is not None and episode.status == "retest":
                return LearningAction("story", 2, "Try a fresh array after guided practice.", skill_key=key)
        lessons = self.linked(key)
        for lesson in lessons:
            action = self._operation_action(lesson)
            if action is not None:
                return action
        spec = CATALOG[key]
        progress = self.story.skills.get(key)
        if progress is not None and progress.needs_support:
            foundation = self.story.prerequisite_for(spec)
            if foundation is not None:
                lessons = self.linked(foundation.key)
                if lessons:
                    action = self._lesson_action(lessons[0], now)
                    return replace(action, reason=f"Foundation for {spec.label}: {action.reason}", skill_key=foundation.key)
                return LearningAction("story", foundation.grade, f"Revisit the foundation for {spec.label}.",
                                      skill_key=foundation.key)
        for lesson in lessons:
            if (self._support(lesson) or self.academy.retention_due(lesson, now)
                    or any(self._needs_fresh_confirmation(lesson, stage) for stage in ("independent", "application"))):
                return self._lesson_action(lesson, now)
        for lesson in lessons:
            if not (current_unaided(self.academy.evidence(lesson, "independent"))
                    and current_unaided(self.academy.evidence(lesson, "application"))):
                if progress is not None and progress.needs_support:
                    guided = self.academy.evidence(lesson, "guided")
                    if guided is None or not guided.last_correct or guided.last_at <= progress.recent[-1].timestamp:
                        return LearningAction("academy", lesson.grade, "Recent story attempts need instruction in a different representation.",
                                              lesson.id, "guided", key)
                return self._lesson_action(lesson, now)
        return LearningAction("story", spec.grade, "Use fresh story examples; source evidence stays separate.", skill_key=key)

    def next_action(self, grade: int, now: float, track: str | None = None) -> LearningAction:
        self._time(now)
        self._sync_array_followup()
        if track is None:
            track = "algebra" if grade == 9 else "core"
        progress = self.story.skills.get(ARRAY_SKILL)
        if (grade == 2 and track == "core" and progress is not None and progress.diagnostics
                and progress.diagnostics[-1].status in ("instruction", "retest")):
            return self.for_skill(ARRAY_SKILL, now)
        lessons = [lesson for lesson in self.lessons.values()
                   if lesson.grade == grade and lesson.track == track]
        if not lessons:
            raise ValueError("Unknown instructional grade or route")
        for lesson in lessons:
            diagnostic = self._operation_action(lesson)
            if diagnostic is not None:
                return diagnostic
        if track == "algebra":
            order = {key: i for i, key in enumerate(dict.fromkeys(
                standard for unit in ALGEBRA_I for standard in unit.standards))}
            lessons.sort(key=lambda lesson: order[lesson.id[4:]])
        weak = [spec for spec in CATALOG.values() if track == "core" and spec.grade == grade
                and (progress := self.story.skills.get(spec.key)) is not None and progress.needs_support]
        if weak:
            spec = max(weak, key=lambda item: self.story.skills[item.key].recent[-1].timestamp)
            return self.for_skill(spec.key, now)
        for lesson in lessons:
            if self._support(lesson):
                return self._lesson_action(lesson, now)
        due = [lesson for lesson in lessons if self.academy.retention_due(lesson, now)]
        if due:
            return self._lesson_action(min(due, key=lambda lesson: max(
                record.last_at for stage in TASK_STAGES
                if (record := self.academy.evidence(lesson, stage)) is not None)), now)
        for lesson in lessons:
            if any(self._needs_fresh_confirmation(lesson, stage) for stage in ("independent", "application")):
                return self._lesson_action(lesson, now)
        for lesson in lessons:
            if (current_unaided(self.academy.evidence(lesson, "independent"))
                    and not current_unaided(self.academy.evidence(lesson, "application"))):
                return self._lesson_action(lesson, now)
        active = [lesson for lesson in lessons
                  if (lesson.id in self.academy.study or any(
                      self.academy.evidence(lesson, stage) is not None for stage in TASK_STAGES))
                  and not (current_unaided(self.academy.evidence(lesson, "independent"))
                           and current_unaided(self.academy.evidence(lesson, "application")))]
        if active:
            lesson = max(active, key=lambda item: max(
                (self.academy.study.get(item.id, 0), *(record.last_at for stage in TASK_STAGES
                    if (record := self.academy.evidence(item, stage)) is not None))))
            return self._lesson_action(lesson, now)
        ready = [lesson for lesson in lessons if self._story_ready(lesson)
                 and not current_unaided(self.academy.evidence(lesson, "independent"))]
        if ready:
            return self._lesson_action(ready[0], now)
        for lesson in lessons:
            if not current_unaided(self.academy.evidence(lesson, "application")):
                return self._lesson_action(lesson, now)
        return self._lesson_action(lessons[0], now)

    def select_story(self, grade: int, rng: random.Random, now: float, recent: list[str]) -> Selection:
        self._time(now)
        self._sync_array_followup()
        base = self.story.select(grade, rng, now, recent)
        progress = self.story.skills.get(ARRAY_SKILL)
        if (grade == 2 and progress is not None and progress.diagnostics
                and progress.diagnostics[-1].status in ("probe", "retest")):
            excluded = tuple(multiplication_identity(state.parameters[0], state.parameters[1])
                             for state in self.academy.forms.values()
                             if state.lesson_id == ARRAY_LESSON and state.family == "row_array"
                             and len(state.parameters) == 2)
            return replace(base, excluded_mathematical_keys=excluded)
        candidates: list[tuple[int, float, SkillSpec, CourseLesson]] = []
        for spec in CATALOG.values():
            if spec.grade != grade or spec.key in recent[-3:]:
                continue
            for lesson in self.linked(spec.key):
                if self._support(lesson) or self.academy.retention_due(lesson, now):
                    stamp = max((record.last_at for stage in TASK_STAGES
                                 if (record := self.academy.evidence(lesson, stage)) is not None), default=0)
                    candidates.append((2 if self._support(lesson) else 1, stamp, spec, lesson))
        if not candidates or base.spec.grade != grade:
            return base
        _, _, spec, lesson = max(candidates, key=lambda item: (item[0], item[1]))
        foundation = self.story.prerequisite_for(spec)
        if foundation is not None and foundation.key not in recent[-3:]:
            return Selection(foundation, f"Foundation after Academy work on {lesson.id}")
        representation = None
        if self._support(lesson) and spec.representations:
            preferred = "blocks" if lesson.independent.kind == "entry" else "words"
            if preferred in spec.representations:
                representation = preferred
        reason = "Fresh practice after Academy support" if self._support(lesson) else "Cross-source review after Academy"
        return Selection(spec, reason, representation)

    def reward_targets(self) -> tuple[str, ...]:
        result: list[str] = []
        for lesson in self.core:
            episode = self.academy.operation_episode(lesson)
            if episode is not None and episode.status in OPERATION_UNRESOLVED:
                continue
            if self._support(lesson):
                continue
            independent, application, retention = (
                self.academy.evidence(lesson, stage) for stage in ("independent", "application", "retention"))
            delayed = bool(current_unaided(retention) and retention is not None
                           and retention.delayed_at == retention.last_at and independent is not None
                           and application is not None
                           and retention.last_at >= max(independent.last_at, application.last_at))
            application_ready = (current_unaided(application) and application is not None
                                 and (application.last_first_unaided or delayed))
            independent_ready = (current_unaided(independent) and independent is not None
                                 and (independent.last_first_unaided or delayed))
            if application_ready and (independent_ready or self._story_ready(lesson)):
                result.append(lesson.id)
        return tuple(result)

    def course_summary(self, grade: int, key: str | None = None) -> tuple[int, int, int]:
        lessons = self.linked(key) if key is not None else tuple(
            lesson for lesson in self.lessons.values() if lesson.grade == grade)
        checks = sum(record.attempts for lesson in lessons for stage in TASK_STAGES
                     if (record := self.academy.evidence(lesson, stage)) is not None)
        independent = sum(current_unaided(self.academy.evidence(lesson, "independent")) for lesson in lessons)
        applications = sum(current_unaided(self.academy.evidence(lesson, "application")) for lesson in lessons)
        return checks, independent, applications

    def fresh_summary(self, grade: int, key: str | None = None) -> tuple[int, int, int]:
        lessons = self.linked(key) if key is not None else tuple(
            lesson for lesson in self.lessons.values() if lesson.grade == grade)
        records = [record for lesson in lessons for stage in TASK_STAGES
                   if (record := self.academy.evidence(lesson, stage)) is not None]
        return (sum(record.fresh_first_attempts for record in records),
                sum(record.fresh_first_correct for record in records),
                sum(record.fresh_unaided for record in records))
