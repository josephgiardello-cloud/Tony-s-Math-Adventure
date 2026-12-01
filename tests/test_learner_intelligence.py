from dataclasses import replace
import random
import unittest
from unittest.mock import patch

import math_adventure as ma
from course_progress import CourseProgress, DAY
from curriculum.audit import load_audit
from curriculum.course import Response, load_course
from curriculum.extension_scope import ALGEBRA_I
from learner_intelligence import LearnerIntelligence, current_unaided
from learning import CATALOG, LearnerProfile, Selection, skill_key
from test_learning import GENERIC, observe


class LearnerIntelligenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lessons = load_course()
        cls.mapping = {entry.id: entry.practice_skills for entry in load_audit()}

    def setUp(self):
        self.story, self.course = LearnerProfile(), CourseProgress()
        self.engine = LearnerIntelligence(self.story, self.course, self.lessons)
        self.lesson = self.engine.linked(GENERIC)[0]

    def record(self, stage, *, correct=True, assisted=False, now=1000, lesson=None):
        return self.course.record(lesson or self.lesson, stage, correct, Response(), assisted, now)

    def demonstrate(self, key=GENERIC):
        for i in range(16 if CATALOG[key].max_difficulty == 3 else 8):
            observe(self.story, key, now=100 + i)

    def test_new_recommendations_are_executable_targets_without_inventing_evidence(self):
        for grade in range(10):
            action = self.engine.next_action(grade, 1000)
            self.assertEqual((action.source, action.stage), ("academy", "teaching"))
            self.assertEqual(self.engine.lessons[action.lesson_id].grade, grade)
        self.assertEqual(self.story.skills, {})
        self.assertEqual(self.course.to_data(), {"lessons": {}, "study": {}, "forms": {}, "active": {}})
        self.assertEqual(self.engine.reward_targets(), ())

    def test_academy_failure_overrides_ready_story_and_guidance_then_recommends_the_failed_check(self):
        self.demonstrate()
        self.record("application", correct=False)
        action = self.engine.for_skill(GENERIC, 1001)
        self.assertEqual((action.lesson_id, action.stage), (self.lesson.id, "guided"))
        self.record("guided", now=1002)
        self.assertEqual(self.engine.for_skill(GENERIC, 1003).stage, "application")
        self.assertEqual(self.engine.reward_targets(), ())

    def test_story_readiness_requires_application_and_never_blends_fixed_checks_into_story_accuracy(self):
        self.demonstrate()
        before = self.story.to_data()
        self.assertEqual(self.engine.for_skill(GENERIC, 1000).stage, "independent")
        self.assertEqual(self.engine.reward_targets(), ())
        self.record("application")
        self.assertIn(self.lesson.id, self.engine.reward_targets())
        self.assertEqual(self.story.to_data(), before)
        self.assertEqual(self.engine.course_summary(3, GENERIC), (1, 0, 1))

    def test_story_assistance_and_lower_difficulty_do_not_substitute_for_demonstrated_readiness(self):
        self.record("application")
        for i in range(12):
            observe(self.story, GENERIC, assisted=True, now=100 + i)
        self.assertNotIn(self.lesson.id, self.engine.reward_targets())
        key = skill_key(0, "Add Within 10")
        lesson = self.engine.linked(key)[0]
        self.record("application", lesson=lesson)
        for i in range(12):
            observe(self.story, key, now=100 + i)
        self.assertNotIn(lesson.id, self.engine.reward_targets())
        for i in range(4):
            observe(self.story, key, now=120 + i)
        self.assertIn(lesson.id, self.engine.reward_targets())

    def test_academy_only_unmapped_targets_can_earn_rewards_and_get_instructional_support(self):
        lesson = next(item for item in self.engine.core if not self.mapping[item.id])
        self.record("independent", lesson=lesson)
        self.record("application", lesson=lesson, correct=False, now=1001)
        action = self.engine.next_action(lesson.grade, 1002)
        self.assertEqual((action.lesson_id, action.stage), (lesson.id, "guided"))
        self.record("application", lesson=lesson, now=1003)
        # A retry is not a new independent example; a genuine delayed check can recover.
        self.assertNotIn(lesson.id, self.engine.reward_targets())
        self.record("retention", lesson=lesson, now=1004 + DAY)
        self.assertIn(lesson.id, self.engine.reward_targets())
        self.assertEqual(self.story.skills, {})

    def test_two_first_unaided_academy_checks_are_sufficient_without_story_play(self):
        self.record("independent")
        self.assertNotIn(self.lesson.id, self.engine.reward_targets())
        action = self.engine.next_action(self.lesson.grade, 1001)
        self.assertEqual((action.lesson_id, action.stage), (self.lesson.id, "application"))
        self.record("application", now=1002)
        self.assertIn(self.lesson.id, self.engine.reward_targets())
        self.assertEqual(self.story.skills, {})

    def test_recommendation_continues_studied_or_guided_work_before_an_unseen_earlier_lesson(self):
        lesson = [item for item in self.engine.core if item.grade == 3][-1]
        self.course.studied(lesson, now=1000)
        action = self.engine.next_action(3, 1001)
        self.assertEqual((action.lesson_id, action.stage), (lesson.id, "guided"))
        self.record("guided", lesson=lesson, now=1002)
        action = self.engine.next_action(3, 1003)
        self.assertEqual((action.lesson_id, action.stage), (lesson.id, "independent"))

    def test_help_retries_and_early_review_cannot_farm_rewards_but_delayed_recovery_is_available(self):
        self.record("independent")
        self.course.help_used(self.lesson, "application")
        self.record("application", now=1001)
        self.record("application", now=1002)
        self.assertNotIn(self.lesson.id, self.engine.reward_targets())
        self.record("retention", now=1003)
        self.assertNotIn(self.lesson.id, self.engine.reward_targets())
        action = self.engine.next_action(3, 1004 + DAY)
        self.assertEqual((action.lesson_id, action.stage), (self.lesson.id, "retention"))
        self.record("retention", now=1004 + DAY)
        self.assertIn(self.lesson.id, self.engine.reward_targets())
        self.record("application", correct=False, now=1005 + DAY)
        self.assertNotIn(self.lesson.id, self.engine.reward_targets())

    def test_latest_assistance_is_explicit_even_if_the_timestamp_is_identical(self):
        self.record("independent")
        self.record("application")
        self.record("application", assisted=True)
        record = self.course.evidence(self.lesson, "application")
        self.assertFalse(current_unaided(record))
        restored = CourseProgress.from_data(self.course.to_data())
        self.assertTrue(restored.evidence(self.lesson, "application").last_assisted)
        self.assertNotIn(self.lesson.id, self.engine.reward_targets())

    def test_changed_task_content_invalidates_decisions_and_reward_evidence(self):
        self.record("independent")
        self.record("application")
        changed = replace(self.lesson, application=replace(
            self.lesson.application, prompt=self.lesson.application.prompt + " Revised."))
        lessons = tuple(changed if item.id == changed.id else item for item in self.lessons)
        engine = LearnerIntelligence(self.story, self.course, lessons)
        self.assertNotIn(self.lesson.id, engine.reward_targets())
        self.assertEqual(engine.course_summary(3, GENERIC), (1, 1, 0))
        self.assertEqual(engine.for_skill(GENERIC, 1001).stage, "application")

    def test_academy_failure_changes_ordinary_story_selection_without_immediate_skill_repetition(self):
        self.record("independent", correct=False)
        base = next(spec for spec in CATALOG.values() if spec.grade == 3 and spec.key not in self.mapping[self.lesson.id])
        with patch.object(LearnerProfile, "select", return_value=Selection(base, "Base")):
            selected = self.engine.select_story(3, random.Random(1), 1001, [])
            self.assertIn(selected.spec.key, self.mapping[self.lesson.id])
            self.assertIn("Academy", selected.reason)
            other = self.engine.select_story(3, random.Random(1), 1001, [selected.spec.key])
            self.assertNotEqual(other.spec.key, selected.spec.key)
            session = ma.MathSession(grade=3, seed=1, learner=self.story, selector=self.engine.select_story)
            self.assertIn(skill_key(session.question.grade, session.question.skill), self.mapping[self.lesson.id])

    def test_story_support_uses_authored_prerequisites_instead_of_skipping_ahead(self):
        key = skill_key(2, "Subtract Within 100")
        observe(self.story, key, correct=False)
        observe(self.story, key, correct=False, now=1001)
        foundation = self.story.prerequisite_for(CATALOG[key])
        self.assertIsNotNone(foundation)
        action = self.engine.for_skill(key, 1002)
        self.assertEqual(action.skill_key, foundation.key)
        self.assertIn("foundation", action.reason.lower())

    def test_story_guidance_advances_to_independent_then_application_instead_of_repeating_guidance(self):
        observe(self.story, GENERIC, correct=False, now=1000)
        observe(self.story, GENERIC, correct=False, now=1001)
        self.assertEqual(self.engine.for_skill(GENERIC, 1002).stage, "guided")
        self.record("guided", now=1003)
        self.assertEqual(self.engine.for_skill(GENERIC, 1004).stage, "independent")
        self.record("independent", now=1005)
        self.assertEqual(self.engine.for_skill(GENERIC, 1006).stage, "application")

    def test_advanced_recommendations_respect_the_selected_route_and_start_algebra_in_its_first_unit(self):
        algebra = self.engine.next_action(9, 1000)
        self.assertIn(algebra.lesson_id[4:], ALGEBRA_I[0].standards)
        action = self.engine.next_action(3, 1000, "enrichment")
        self.assertEqual(action.lesson_id, "ENRICH.3")
        self.record("independent", lesson=self.engine.lessons[action.lesson_id])
        self.assertEqual(self.engine.next_action(3, 1001, "enrichment").stage, "application")
        self.assertEqual(self.engine.course_summary(3), (1, 1, 0))


if __name__ == "__main__":
    unittest.main()
