from dataclasses import replace
import random
import unittest
from unittest.mock import patch

import math_adventure as ma
from course_progress import CourseProgress, DAY
from curriculum.audit import load_audit
from curriculum.course import Response, load_course
from curriculum.core import multiplication_identity
from curriculum.extension_scope import ALGEBRA_I
from curriculum.quality import witness
from diagnostics import ARRAY_LESSON, ARRAY_SIGNAL, ARRAY_SKILL
from learner_intelligence import LearnerIntelligence, current_unaided
from learning import CATALOG, LearnerProfile, Selection, skill_key
from learning_graph import build_learning_graph, learning_graph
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

    def test_objective_evidence_preserves_source_and_latest_form_provenance(self):
        lesson = self.engine.lessons["1.OA.B.3"]
        key = skill_key(1, "Properties of Addition")
        observe(self.story, key, correct=False, assisted=True, now=1000)
        self.course.record(lesson, "independent", True, Response(), now=1001)
        fixed = self.engine.evidence_for_objective(lesson.id).academy[0]
        self.assertEqual(fixed.latest_form.family, "fixed")
        self.assertEqual(fixed.evidence.fresh_first_attempts, 0)
        instance = self.course.offer(lesson, "independent", new=True, now=1002, rng=random.Random(3))
        self.assertIsNotNone(instance)
        self.course.record(lesson, "independent", True, witness(instance.task), now=1003, instance=instance)
        before_story, before_course = self.story.to_data(), self.course.to_data()
        evidence = self.engine.evidence_for_objective(lesson.id)
        self.assertEqual(evidence.objective_id, lesson.id)
        self.assertEqual(len(evidence.story), 1)
        self.assertEqual(evidence.story[0].skill_key, key)
        self.assertTrue(evidence.story[0].evidence.assisted)
        self.assertFalse(evidence.story[0].evidence.responses[0].correct)
        self.assertEqual(len(evidence.academy), 1)
        aggregate = evidence.academy[0]
        self.assertEqual((aggregate.stage, aggregate.evidence.attempts, aggregate.evidence.fresh_first_attempts),
                         ("independent", 2, 1))
        self.assertEqual(aggregate.latest_form.id, instance.id)
        self.assertNotEqual(aggregate.latest_form.family, "fixed")
        aggregate.evidence.attempts = 0
        evidence.story[0].evidence.responses.clear()
        self.assertEqual(self.story.to_data(), before_story)
        self.assertEqual(self.course.to_data(), before_course)
        changed = replace(lesson, independent=replace(
            lesson.independent, prompt=lesson.independent.prompt + " Revised."))
        changed_lessons = tuple(changed if item.id == lesson.id else item for item in self.lessons)
        changed_engine = LearnerIntelligence(self.story, self.course, changed_lessons)
        self.assertEqual(changed_engine.evidence_for_objective(lesson.id).academy, ())
        with self.assertRaisesRegex(ValueError, "Unknown learning objective"):
            self.engine.evidence_for_objective("not-a-lesson")

    def test_graph_rejects_bad_links_and_cycles_before_they_affect_scheduling(self):
        entries = load_audit()
        self.assertEqual(learning_graph().objectives[self.lesson.id].practice_skills,
                         self.mapping[self.lesson.id])
        target = next(entry for entry in entries if entry.practice_skills)
        wrong_grade = next(spec.key for spec in CATALOG.values()
                           if spec.grade != self.engine.lessons[target.id].grade)
        for invalid in ("not-a-skill", wrong_grade):
            broken = tuple(replace(entry, practice_skills=(invalid,)) if entry == target else entry
                           for entry in entries)
            with self.assertRaisesRegex(ValueError, "Unknown or wrong-grade"):
                build_learning_graph(self.lessons, broken, CATALOG)
        with self.assertRaisesRegex(ValueError, "do not match"):
            build_learning_graph(self.lessons, entries[:-1], CATALOG)
        a = skill_key(0, "Count Objects")
        b = skill_key(0, "Decompose Numbers")
        skills = dict(CATALOG)
        skills[a] = replace(skills[a], prerequisites=(b,))
        with self.assertRaisesRegex(ValueError, "Cycle"):
            build_learning_graph(self.lessons, entries, skills)
        skills[a] = replace(skills[a], prerequisites=("missing",))
        with self.assertRaisesRegex(ValueError, "Unknown prerequisite"):
            build_learning_graph(self.lessons, entries, skills)
        with self.assertRaisesRegex(ValueError, "Unknown objective prerequisite"):
            build_learning_graph(self.lessons, entries, CATALOG, {"2.OA.C.4": ("missing",)})
        with self.assertRaisesRegex(ValueError, "Cycle in objective prerequisites"):
            build_learning_graph(self.lessons, entries, CATALOG,
                                 {"K.CC.B.4a": ("K.CC.B.4b",), "K.CC.B.4b": ("K.CC.B.4a",)})

    def test_struggling_objectives_revisit_an_observed_struggling_concept_foundation(self):
        lesson = self.engine.lessons["2.OA.A.1"]
        foundation = self.engine.lessons["1.OA.A.1"]
        self.record("independent", lesson=lesson, correct=False, now=1000)
        without_foundation_evidence = self.engine.next_action(2, 1001)
        self.assertEqual((without_foundation_evidence.lesson_id, without_foundation_evidence.stage),
                         (lesson.id, "guided"))
        self.record("independent", lesson=foundation, correct=False, now=1001)
        action = self.engine.next_action(2, 1002)
        self.assertEqual((action.lesson_id, action.stage), (foundation.id, "guided"))
        self.assertIn("Foundation", action.reason)

    def array_session(self, clock):
        spec = CATALOG[ARRAY_SKILL]
        for seed in range(100):
            session = ma.MathSession(grade=2, seed=seed, learner=self.story,
                                     wall_clock=lambda: clock[0],
                                     selector=lambda grade, rng, now, recent: Selection(spec, "Array practice"))
            if any(category == ARRAY_SIGNAL for _, category in session.question.misconceptions):
                return session
        self.fail("No authored array signal was generated")

    def test_array_followup_teaches_then_checks_unseen_mathematics_and_survives_reload(self):
        clock = [1000.0]
        session = self.array_session(clock)
        first = session.question
        wrong = next(choice for choice, category in first.misconceptions if category == ARRAY_SIGNAL)
        self.assertEqual(session.submit(wrong), "retry")
        episode = self.story.progress(ARRAY_SKILL).diagnostics[-1]
        self.assertEqual(episode.status, "probe")
        clock[0] += 1
        session.next_question()
        probe = session.question
        self.assertEqual(session.diagnostic_phase, "probe")
        self.assertNotEqual(probe.mathematical_key, first.mathematical_key)
        self.assertNotIn(tuple(sorted(probe.multiplicative_fact)), ma._array_instruction_facts())
        wrong = next(choice for choice, category in probe.misconceptions if category == ARRAY_SIGNAL)
        session.submit(wrong)
        self.assertEqual(episode.status, "instruction")
        action = self.engine.next_action(2, 1002)
        self.assertEqual((action.lesson_id, action.stage), (ARRAY_LESSON, "teaching"))
        lesson = self.engine.lessons[ARRAY_LESSON]
        # A previous guided success cannot be treated as this intervention.
        self.course.studied(lesson, now=1002)
        self.assertEqual(self.engine.for_skill(ARRAY_SKILL, 1003).stage, "guided")
        self.course.record(lesson, "guided", True, witness(lesson.guided), now=1003)
        exposed = self.course.offer(lesson, "independent", now=1003, rng=random.Random(3))
        action = self.engine.for_skill(ARRAY_SKILL, 1004)
        self.assertEqual((action.source, action.skill_key, episode.status), ("story", ARRAY_SKILL, "retest"))
        clock[0] = 1004
        session.selector = self.engine.select_story
        session.next_question()
        retest = session.question
        self.assertEqual(session.diagnostic_phase, "retest")
        self.assertNotIn(retest.mathematical_key, (first.mathematical_key, probe.mathematical_key))
        self.assertNotEqual(retest.mathematical_key, multiplication_identity(*exposed.parameters))
        self.assertNotIn(tuple(sorted(retest.multiplicative_fact)), ma._array_instruction_facts())
        session.submit(retest.answer)
        self.assertEqual(episode.status, "retest_correct")
        self.assertIn("fresh check", session.diagnostic_notice.lower())
        restored = LearnerProfile.from_data(self.story.to_data())
        restored_episode = restored.progress(ARRAY_SKILL).diagnostics[-1]
        self.assertEqual(restored_episode, episode)
        self.assertEqual(self.course.evidence(lesson, "guided").attempts, 1)

    def test_array_followup_does_not_confirm_a_correct_or_assisted_probe(self):
        for assisted, answer_correct, expected in ((False, True, "not_supported"),
                                                   (True, False, "inconclusive")):
            with self.subTest(assisted=assisted):
                self.story = LearnerProfile()
                clock = [2000.0]
                session = self.array_session(clock)
                wrong = next(choice for choice, tag in session.question.misconceptions if tag == ARRAY_SIGNAL)
                session.submit(wrong)
                clock[0] += 1
                session.next_question()
                if assisted:
                    session.use_hint()
                answer = session.question.answer if answer_correct else next(
                    choice for choice, tag in session.question.misconceptions if tag == ARRAY_SIGNAL)
                session.submit(answer)
                episode = self.story.progress(ARRAY_SKILL).diagnostics[-1]
                self.assertEqual(episode.status, expected)
                self.assertEqual(LearnerProfile.from_data(self.story.to_data()).to_data(), self.story.to_data())

    def test_incorrect_and_assisted_post_instruction_checks_are_not_reported_as_success(self):
        for assisted, correct, expected in ((False, False, "retest_incorrect"),
                                             (True, True, "inconclusive")):
            with self.subTest(assisted=assisted):
                self.story, self.course = LearnerProfile(), CourseProgress()
                self.engine = LearnerIntelligence(self.story, self.course, self.lessons)
                clock = [2500.0]
                session = self.array_session(clock)
                wrong = next(choice for choice, tag in session.question.misconceptions if tag == ARRAY_SIGNAL)
                session.submit(wrong)
                clock[0] += 1
                session.next_question()
                wrong = next(choice for choice, tag in session.question.misconceptions if tag == ARRAY_SIGNAL)
                session.submit(wrong)
                lesson = self.engine.lessons[ARRAY_LESSON]
                self.course.studied(lesson, now=2502)
                self.course.record(lesson, "guided", True, witness(lesson.guided), now=2503)
                self.engine.for_skill(ARRAY_SKILL, 2504)
                clock[0] = 2504
                session.selector = self.engine.select_story
                session.next_question()
                self.assertEqual(session.diagnostic_phase, "retest")
                if assisted:
                    session.use_hint()
                answer = session.question.answer if correct else next(
                    choice for choice in session.question.choices if choice != session.question.answer)
                session.submit(answer)
                episode = self.story.progress(ARRAY_SKILL).diagnostics[-1]
                self.assertEqual(episode.status, expected)
                self.assertEqual(LearnerProfile.from_data(self.story.to_data()).progress(ARRAY_SKILL).diagnostics[-1],
                                 episode)

    def test_followup_survives_restart_and_unavailable_fresh_forms_do_not_create_results(self):
        clock = [3000.0]
        session = self.array_session(clock)
        wrong = next(choice for choice, tag in session.question.misconceptions if tag == ARRAY_SIGNAL)
        session.submit(wrong)
        self.story = LearnerProfile.from_data(self.story.to_data())
        clock[0] += 1
        with patch.object(ma, "_array_instruction_facts", return_value=None):
            session = self.array_session(clock)
            self.assertEqual(session.diagnostic_phase, "")
            self.assertIn("No fresh", session.selection_reason)
            self.assertEqual(self.story.progress(ARRAY_SKILL).diagnostics[-1].status, "probe")
        clock[0] += 1
        session = self.array_session(clock)
        self.assertEqual(session.diagnostic_phase, "probe")
        self.assertNotEqual(session.question.mathematical_key,
                            self.story.progress(ARRAY_SKILL).diagnostics[-1].trigger_key)

    def test_abandoned_diagnostic_form_is_not_reissued_after_restart(self):
        clock = [3500.0]
        session = self.array_session(clock)
        wrong = next(choice for choice, tag in session.question.misconceptions if tag == ARRAY_SIGNAL)
        session.submit(wrong)
        clock[0] += 1
        session.next_question()
        abandoned = session.question.mathematical_key
        self.assertEqual(self.story.progress(ARRAY_SKILL).diagnostics[-1].active_key, abandoned)
        self.story = LearnerProfile.from_data(self.story.to_data())
        clock[0] += 1
        session = self.array_session(clock)
        self.assertEqual(session.diagnostic_phase, "probe")
        self.assertNotEqual(session.question.mathematical_key, abandoned)
        self.assertIn(abandoned, self.story.progress(ARRAY_SKILL).diagnostics[-1].issued_keys)

    def test_array_followup_finds_a_fresh_fact_when_random_samples_repeat(self):
        clock = [3600.0]
        session = self.array_session(clock)
        first = session.question
        wrong = next(choice for choice, tag in first.misconceptions if tag == ARRAY_SIGNAL)
        session.submit(wrong)
        episode = self.story.progress(ARRAY_SKILL).diagnostics[-1]
        excluded = ma._array_instruction_facts()
        assert excluded is not None
        available = {multiplication_identity(row, column)
                     for row in range(1, 4) for column in range(1, 5)
                     if row + column != row * column and tuple(sorted((row, column))) not in excluded
                     and multiplication_identity(row, column) != episode.trigger_key}
        self.assertTrue(available)
        target = sorted(available)[0]
        episode.issued_keys = sorted({multiplication_identity(row, column)
                                      for row in range(1, 4) for column in range(1, 5)}
                                     - {target, episode.trigger_key})
        clock[0] += 1
        with patch.object(ma, "generate_question", return_value=first):
            session.next_question()
        self.assertEqual(session.diagnostic_phase, "probe")
        self.assertEqual(session.question.mathematical_key, target)
        self.assertNotIn(tuple(sorted(session.question.multiplicative_fact)), ma._array_instruction_facts())
        self.assertEqual(session.question.structure, "total")
        self.assertIn(ARRAY_SIGNAL, [tag for _, tag in session.question.misconceptions])

    def test_exhausted_array_forms_are_not_labeled_as_a_fresh_followup(self):
        clock = [3750.0]
        session = self.array_session(clock)
        wrong = next(choice for choice, tag in session.question.misconceptions if tag == ARRAY_SIGNAL)
        session.submit(wrong)
        episode = self.story.progress(ARRAY_SKILL).diagnostics[-1]
        episode.issued_keys = sorted({multiplication_identity(row, column)
                                      for row in range(1, 6) for column in range(1, 6)}
                                     - {episode.trigger_key})
        before_questions = self.story.progress(ARRAY_SKILL).questions
        clock[0] += 1
        session.next_question()
        self.assertEqual(session.diagnostic_phase, "")
        self.assertIn("No fresh array follow-up found", session.selection_reason)
        self.assertEqual((episode.status, episode.active_key), ("probe", ""))
        self.assertEqual(self.story.progress(ARRAY_SKILL).questions, before_questions)
        self.assertEqual(LearnerProfile.from_data(self.story.to_data()).progress(ARRAY_SKILL).diagnostics[-1],
                         episode)

    def test_invalid_followup_is_rejected_without_recording_an_attempt(self):
        clock = [4000.0]
        session = self.array_session(clock)
        wrong = next(choice for choice, tag in session.question.misconceptions if tag == ARRAY_SIGNAL)
        session.submit(wrong)
        old = self.story.to_data()
        q = session.question
        with self.assertRaisesRegex(ValueError, "Invalid diagnostic follow-up"):
            self.story.record(ARRAY_SKILL, "repeat-as-probe", timestamp=4001, prompt=q.prompt,
                              solution=q.answer, explanation=q.explanation, difficulty=q.difficulty,
                              representation=q.representation, structure=q.structure,
                              fingerprint=q.fingerprint, mathematical_key=q.mathematical_key, assisted=False,
                              retention=False, answer=q.answer, correct=True, seconds=1, finished=True,
                              diagnostic_phase="probe")
        self.assertEqual(self.story.to_data(), old)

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
        spec = CATALOG[key]
        lesson = self.engine.linked(key)[0]
        self.record("application", lesson=lesson)
        for i in range(12):
            observe(self.story, key, now=100 + i, representation=spec.representations[i % 2])
        self.assertNotIn(lesson.id, self.engine.reward_targets())
        for i in range(4):
            observe(self.story, key, now=120 + i, representation=spec.representations[i % 2])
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
