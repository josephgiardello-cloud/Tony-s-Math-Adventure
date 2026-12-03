from dataclasses import replace
import random
import unittest
from unittest.mock import patch
from fractions import Fraction

import math_adventure as ma
from course_progress import CourseProgress, DAY
from curriculum.audit import load_audit
from curriculum.course import Response, check, load_course
from curriculum.assessments import BINDINGS, build, parameter_pool
from curriculum.core import multiplication_identity
from curriculum.extension_scope import ALGEBRA_I
from curriculum.quality import witness
from diagnostics import ARRAY_LESSON, ARRAY_SIGNAL, ARRAY_SKILL, DIAGNOSTIC_PATTERNS, OPERATION_OBJECTIVES, OperationEpisode
from learner_evidence import attempt_windows
from learner_intelligence import LearnerIntelligence, current_unaided
from learning import CATALOG, HISTORY_LIMIT, RECENT_LIMIT, LearnerProfile, Selection, skill_key
from learning_events import replay_academy_events
from learning_graph import FOUNDATIONAL_PATHWAY_OBJECTIVES, build_learning_graph, learning_graph
from test_learning import GENERIC, observe


def assert_delayed_path(test, profile, lesson, checked_stage, now, lessons):
    other = "application" if checked_stage == "independent" else "independent"
    episode = profile.operation_episode(lesson)
    test.assertEqual(episode.status, "transfer")
    test.assertFalse(profile.retention_due(lesson, now + 2 * DAY))
    engine = LearnerIntelligence(LearnerProfile(), profile, tuple(lessons.values()))
    test.assertEqual((engine.next_action(lesson.grade, now).lesson_id,
                      engine.next_action(lesson.grade, now).stage), (lesson.id, other))
    test.assertNotIn(lesson.id, engine.reward_targets())
    instance = profile.offer(lesson, other, now=now)
    test.assertIsNotNone(instance)
    test.assertNotIn(instance.mathematical_key,
                     {profile.forms[item].mathematical_key for item in
                      (episode.trigger_id, episode.probe_id, episode.retest_id)})
    profile = CourseProgress.from_data(profile.to_data())
    test.assertEqual(profile.offer(lesson, other, now=now), instance)
    profile.record(lesson, other, True, witness(instance.task), now=now + 1, instance=instance)
    test.assertEqual(profile.operation_episode(lesson).status, "transfer_complete")
    test.assertEqual(profile.operation_episode(lesson).transfers[-1].outcome, "correct")
    test.assertEqual([(event.purpose, event.diagnostic_result) for event in profile.events
                      if event.purpose != "practice"],
                     [("probe", "pattern_supported"), ("retest", "correct"), ("transfer", "correct")])
    summary = replay_academy_events(profile.events)
    diagnostic = summary[(lesson.id, checked_stage)]
    transfer = summary[(lesson.id, other)]
    test.assertEqual((diagnostic.diagnostic_probes, diagnostic.supported_patterns,
                      diagnostic.diagnostic_retests, diagnostic.retest_successes), (1, 1, 1, 1))
    test.assertEqual((transfer.transfer_checks, transfer.transfer_successes), (1, 1))
    profile = CourseProgress.from_data(profile.to_data())
    due = now + 1 + DAY
    test.assertFalse(profile.retention_due(lesson, due - 1))
    test.assertTrue(profile.retention_due(lesson, due))
    action = LearnerIntelligence(LearnerProfile(), profile, tuple(lessons.values())).next_action(lesson.grade, due)
    test.assertEqual((action.lesson_id, action.stage), (lesson.id, "retention"))
    retention = profile.offer(lesson, "retention", now=due)
    test.assertTrue(profile.forms[retention.id].delayed_eligible)
    result = profile.record(lesson, "retention", True, witness(retention.task), now=due + 1, instance=retention)
    test.assertEqual(result.delayed_at, due + 1)
    test.assertTrue(profile.events[-1].delayed)
    restored = CourseProgress.from_data(profile.to_data())
    test.assertEqual(restored.evidence(lesson, "retention").delayed_at, due + 1)


class OperationDiagnosticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lessons = {lesson.id: lesson for lesson in load_course()}

    @staticmethod
    def opposite(instance):
        op, a, b = instance.parameters
        result = a - b if op == 0 else a + b
        return Response(entries=[str(Fraction(result, 100 if instance.family == "decimal" else 1))])

    def trigger(self, profile, lesson):
        for index in range(50):
            instance = profile.offer(lesson, "independent", new=True, now=1000 + index)
            response = self.opposite(instance)
            if response.entries[0][0] != "-" and response.entries[0] != witness(instance.task).entries[0]:
                profile.record(lesson, "independent", False, response, now=1100, instance=instance)
                return instance
        self.fail("No suitable operation form")

    def test_all_seven_objectives_follow_fresh_persisted_sequence(self):
        for key in OPERATION_OBJECTIVES:
            with self.subTest(key=key):
                lesson, profile = self.lessons[key], CourseProgress()
                trigger = self.trigger(profile, lesson)
                engine = LearnerIntelligence(LearnerProfile(), profile, tuple(self.lessons.values()))
                self.assertEqual((engine.next_action(lesson.grade, 1101).lesson_id,
                                  engine.next_action(lesson.grade, 1101).stage), (key, "independent"))
                abandoned = profile.offer(lesson, "independent", now=1101)
                probe = profile.offer(lesson, "independent", new=True, now=1102)
                profile = CourseProgress.from_data(profile.to_data())
                self.assertEqual(profile.offer(lesson, "independent", now=1103), probe)
                self.assertEqual(len({trigger.mathematical_key, abandoned.mathematical_key, probe.mathematical_key}), 3)
                profile.record(lesson, "independent", False, self.opposite(probe), now=1104, instance=probe)
                episode = profile.operation_episode(lesson)
                self.assertEqual(episode.status, "instruction")
                profile.studied(lesson, 1105)
                profile.record(lesson, "guided", True, witness(lesson.guided), now=1106)
                self.assertEqual(episode.status, "instruction")
                profile.viewed(lesson, "teaching", 1107)
                self.assertEqual((profile.activities[-1].kind, profile.activities[-1].diagnostic_pattern,
                                  profile.activities[-1].diagnostic_status),
                                 ("stage_opened", episode.pattern, "started"))
                profile.viewed(lesson, "teaching", 1107.5)
                self.assertEqual(profile.activities[-1].diagnostic_status, "already_started")
                profile.record(lesson, "guided", True, witness(lesson.guided), now=1108)
                self.assertEqual(episode.status, "retest")
                retest = profile.offer(lesson, "independent", now=1109)
                self.assertNotIn(retest.mathematical_key, {trigger.mathematical_key, probe.mathematical_key,
                                                           abandoned.mathematical_key})
                profile.record(lesson, "independent", True, witness(retest.task), now=1110, instance=retest)
                self.assertEqual(episode.status, "transfer")
                restored = CourseProgress.from_data(profile.to_data())
                self.assertEqual(restored.to_data(), profile.to_data())
                self.assertEqual(restored.operation_episode(lesson).status, "transfer")
                assert_delayed_path(self, restored, lesson, "independent", 1111, self.lessons)

    def test_assisted_or_different_probe_does_not_confirm_pattern(self):
        lesson = self.lessons["2.NBT.B.5"]
        for assisted, response_kind, expected in ((True, "same", "inconclusive"),
                                                   (False, "different", "not_supported"),
                                                   (False, "empty", "inconclusive")):
            with self.subTest(assisted=assisted, response_kind=response_kind):
                profile = CourseProgress()
                self.trigger(profile, lesson)
                probe = profile.offer(lesson, "independent", now=1101)
                if assisted:
                    profile.help_used(lesson, "independent", probe)
                response = (self.opposite(probe) if response_kind == "same" else
                            Response(entries=["-999" if response_kind == "different" else ""]))
                profile.record(lesson, "independent", False, response, now=1102, instance=probe)
                self.assertEqual(profile.operation_episode(lesson).status, expected)
                CourseProgress.from_data(profile.to_data())

    def test_pending_diagnostic_blocks_new_reward_even_with_story_readiness(self):
        lesson = self.lessons["2.NBT.B.5"]
        profile = CourseProgress()
        application = profile.offer(lesson, "application", now=900, rng=random.Random(3))
        assert application is not None
        profile.record(lesson, "application", True, witness(application.task), now=901, instance=application)
        trigger = self.trigger(profile, lesson)
        profile.record(lesson, "independent", True, witness(trigger.task), now=1101, instance=trigger)
        engine = LearnerIntelligence(LearnerProfile(), profile, tuple(self.lessons.values()))
        with patch.object(engine, "_story_ready", return_value=True):
            self.assertNotIn(lesson.id, engine.reward_targets())
        probe = profile.offer(lesson, "independent", now=1102, rng=random.Random(3))
        assert probe is not None
        profile.record(lesson, "independent", True, witness(probe.task), now=1103, instance=probe)
        episode = profile.operation_episode(lesson)
        assert episode is not None
        self.assertEqual(episode.status, "not_supported")
        self.assertIn(lesson.id, engine.reward_targets())

    def test_assisted_trigger_and_retry_do_not_start_episode(self):
        lesson = self.lessons["1.NBT.C.4"]
        profile = CourseProgress()
        instance = profile.offer(lesson, "independent", now=1000)
        profile.help_used(lesson, "independent", instance)
        profile.record(lesson, "independent", False, self.opposite(instance), now=1001, instance=instance)
        profile.record(lesson, "independent", False, self.opposite(instance), now=1002, instance=instance)
        self.assertIsNone(profile.operation_episode(lesson))

    def test_exhaustion_does_not_relabel_a_seen_problem(self):
        lesson = self.lessons["3.NBT.A.2"]
        profile = CourseProgress()
        self.trigger(profile, lesson)
        with patch("curriculum.assessments.parameter_pool", return_value=()):
            with self.assertRaisesRegex(ValueError, "No unseen diagnostic"):
                profile.offer(lesson, "independent", now=1101)
        self.assertEqual(profile.operation_episode(lesson).status, "unavailable")
        CourseProgress.from_data(profile.to_data())

    def test_assisted_and_incorrect_retests_are_recorded_separately(self):
        lesson = self.lessons["5.NBT.B.7"]
        for assisted, correct, expected in ((True, True, "inconclusive"),
                                             (False, False, "retest_incorrect")):
            with self.subTest(assisted=assisted, correct=correct):
                profile = CourseProgress()
                self.trigger(profile, lesson)
                probe = profile.offer(lesson, "independent", now=1101)
                profile.record(lesson, "independent", False, self.opposite(probe), now=1102, instance=probe)
                profile.operation_instruction_viewed(lesson, 1103)
                profile.record(lesson, "guided", True, witness(lesson.guided), now=1104)
                retest = profile.offer(lesson, "independent", now=1105)
                if assisted:
                    profile.help_used(lesson, "independent", retest)
                response = witness(retest.task) if correct else Response(entries=["-999"])
                profile.record(lesson, "independent", correct, response, now=1106, instance=retest)
                self.assertEqual(profile.operation_episode(lesson).status, expected)
                CourseProgress.from_data(profile.to_data())

    def test_changed_generator_ends_pending_followup_without_reusing_old_math(self):
        lesson = self.lessons["3.NBT.A.2"]
        profile = CourseProgress()
        self.trigger(profile, lesson)
        with patch.dict("curriculum.assessments.FAMILY_STAGE_REVISIONS", {("binary", "independent"): 999}):
            with self.assertRaisesRegex(ValueError, "changed"):
                profile.offer(lesson, "independent", now=1101)
        self.assertEqual(profile.operation_episode(lesson).status, "unavailable")
        CourseProgress.from_data(profile.to_data())

    def test_unavailable_followup_records_only_the_instruction_actually_opened(self):
        lesson = self.lessons["3.NBT.A.2"]
        profile = CourseProgress()
        self.trigger(profile, lesson)
        probe = profile.offer(lesson, "independent", now=1101)
        profile.record(lesson, "independent", False, self.opposite(probe), now=1102, instance=probe)
        with patch.dict("curriculum.assessments.FAMILY_STAGE_REVISIONS", {("binary", "independent"): 999}):
            profile.viewed(lesson, "teaching", now=1103)
        activity = profile.activities[-1]
        self.assertEqual((activity.diagnostic_pattern, activity.diagnostic_status),
                         ("opposite_operation", "unavailable"))
        ordinary = CourseProgress()
        ordinary.viewed(lesson, "teaching", now=1103)
        self.assertEqual(activity.content_id, ordinary.activities[-1].content_id)
        self.assertEqual(CourseProgress.from_data(profile.to_data()).activities[-1], activity)

    def test_subtraction_and_decimal_application_use_exact_opposite_operation(self):
        for key in ("3.NBT.A.2", "5.NBT.B.7"):
            with self.subTest(key=key):
                lesson, profile = self.lessons[key], CourseProgress()
                parameters = next(p for p in parameter_pool(key) if p[0] == 1 and p[2] > 0)
                initial = build(lesson, "application", parameters)
                with patch("course_progress.choose", return_value=initial):
                    trigger = profile.offer(lesson, "application", now=1000)
                profile.record(lesson, "application", False, self.opposite(trigger), now=1001, instance=trigger)
                self.assertEqual(profile.operation_episode(lesson).status, "probe")
                probe = profile.offer(lesson, "application", now=1002)
                self.assertEqual(probe.parameters[0], 1)
                self.assertNotEqual(probe.mathematical_key, trigger.mathematical_key)
                profile.record(lesson, "application", False, self.opposite(probe), now=1003, instance=probe)
                self.assertEqual(profile.operation_episode(lesson).status, "instruction")


class FoundationalDiagnosticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lessons = {lesson.id: lesson for lesson in load_course()}

    @staticmethod
    def signal(instance, pattern, variant):
        p = instance.parameters
        if pattern == "count_off_one":
            return Response(entries=[str(p[0] + (-1 if variant == 0 else 1))])
        if pattern == "opposite_operation":
            a, b = p
            form = ((a + b) * 7 + min(a, b) * 11) % 6
            value = (a - b if form == 0 else b - a) if variant == 0 else a + b + a
            return Response(entries=[str(value)])
        if pattern == "omit_leftover":
            a, b = p
            return Response(entries=[str(10-a), str(a+b-10), "10"])
        if pattern == "decimal_shift":
            whole, numerator, _ = p
            return Response(entries=[f"{whole}.{numerator:0{2 if variant == 0 else 3}d}"])
        a, b = p
        if instance.stage == "independent":
            return Response(entries=[">" if a < b else "<"])
        wrong = "Tony has more" if a < b else "Mia has more"
        return Response(indices=[instance.task.cards.index(wrong)])

    def test_six_objectives_complete_distinct_persisted_followups(self):
        cases = (("K.CC.B.4b", 0, "independent"), ("K.CC.B.5", 1, "independent"),
                 ("K.OA.A.2", 0, "independent"), ("K.OA.A.2", 1, "independent"),
                 ("1.OA.B.3", 0, "independent"), ("2.NBT.A.4", 0, "independent"),
                 ("2.NBT.A.4", 0, "application"), ("5.NBT.A.3a", 0, "independent"),
                 ("5.NBT.A.3a", 1, "application"))
        from course_progress import _diagnostic_eligible
        for key, variant, stage in cases:
            with self.subTest(key=key, variant=variant, stage=stage):
                lesson, profile = self.lessons[key], CourseProgress()
                pattern = DIAGNOSTIC_PATTERNS[key]
                params = next(p for p in parameter_pool(key)
                              if _diagnostic_eligible(BINDINGS[key].family, stage, p, pattern, variant))
                initial = build(lesson, stage, params)
                with patch("course_progress.choose", return_value=initial):
                    trigger = profile.offer(lesson, stage, now=1000)
                response = self.signal(trigger, pattern, variant)
                self.assertFalse(check(trigger.task, response))
                profile.record(lesson, stage, False, response, now=1001, instance=trigger)
                episode = profile.operation_episode(lesson)
                self.assertEqual((episode.pattern, episode.operation, episode.status), (pattern, variant, "probe"))
                engine = LearnerIntelligence(LearnerProfile(), profile, tuple(self.lessons.values()))
                self.assertEqual((engine.next_action(lesson.grade, 1002).lesson_id,
                                  engine.next_action(lesson.grade, 1002).stage), (key, stage))
                probe = profile.offer(lesson, stage, now=1002, rng=random.Random(3))
                profile = CourseProgress.from_data(profile.to_data())
                self.assertEqual(profile.offer(lesson, stage, now=1003), probe)
                response = self.signal(probe, pattern, variant)
                self.assertFalse(check(probe.task, response))
                profile.record(lesson, stage, False, response, now=1004, instance=probe)
                episode = profile.operation_episode(lesson)
                self.assertEqual(episode.status, "instruction")
                profile.studied(lesson, 1005)
                profile.record(lesson, "guided", True, witness(lesson.guided), now=1006)
                self.assertEqual(episode.status, "instruction")
                profile.operation_instruction_viewed(lesson, 1007)
                profile.record(lesson, "guided", True, witness(lesson.guided), now=1008)
                self.assertEqual(episode.status, "retest")
                retest = profile.offer(lesson, stage, now=1009, rng=random.Random(4))
                self.assertEqual(len({trigger.mathematical_key, probe.mathematical_key, retest.mathematical_key}), 3)
                profile.record(lesson, stage, True, witness(retest.task), now=1010, instance=retest)
                self.assertEqual(episode.status, "transfer")
                self.assertEqual(CourseProgress.from_data(profile.to_data()).to_data(), profile.to_data())
                assert_delayed_path(self, profile, lesson, stage, 1011, self.lessons)

    def test_unrelated_or_unusable_answers_do_not_confirm_a_pattern(self):
        lesson = self.lessons["2.NBT.A.4"]
        profile = CourseProgress()
        from course_progress import _diagnostic_eligible
        params = next(p for p in parameter_pool(lesson.id)
                      if _diagnostic_eligible("compare_three_digit", "independent", p, "reverse_comparison", 0))
        initial = build(lesson, "independent", params)
        with patch("course_progress.choose", return_value=initial):
            profile.offer(lesson, "independent", now=1000)
        profile.record(lesson, "independent", False, self.signal(initial, "reverse_comparison", 0),
                       now=1001, instance=initial)
        probe = profile.offer(lesson, "independent", now=1002)
        profile.record(lesson, "independent", False, Response(entries=["?"]), now=1003, instance=probe)
        self.assertEqual(profile.operation_episode(lesson).status, "inconclusive")
        CourseProgress.from_data(profile.to_data())

    def test_expanded_diagnostic_signals_are_wrong_for_every_eligible_form(self):
        from course_progress import _diagnostic_eligible, _diagnostic_matches
        for key in ("K.CC.B.4b", "K.CC.B.5", "K.OA.A.2", "1.OA.B.3", "2.NBT.A.4", "5.NBT.A.3a"):
            lesson, pattern = self.lessons[key], DIAGNOSTIC_PATTERNS[key]
            for stage in ("independent", "application"):
                for variant in (0, 1):
                    for params in parameter_pool(key):
                        if not _diagnostic_eligible(BINDINGS[key].family, stage, params, pattern, variant):
                            continue
                        instance = build(lesson, stage, params)
                        response = self.signal(instance, pattern, variant)
                        self.assertFalse(check(instance.task, response), (key, stage, params, variant))
                        self.assertTrue(_diagnostic_matches(instance, response, pattern, variant))
                        self.assertFalse(_diagnostic_matches(instance, witness(instance.task), pattern, variant))

    def test_assisted_or_correct_probe_does_not_confirm_any_new_pattern(self):
        from course_progress import _diagnostic_eligible
        for key in ("K.CC.B.4b", "K.CC.B.5", "K.OA.A.2", "1.OA.B.3", "2.NBT.A.4", "5.NBT.A.3a"):
            for assisted in (False, True):
                with self.subTest(key=key, assisted=assisted):
                    lesson, profile = self.lessons[key], CourseProgress()
                    pattern, stage, variant = DIAGNOSTIC_PATTERNS[key], "independent", 0
                    params = next(p for p in parameter_pool(key)
                                  if _diagnostic_eligible(BINDINGS[key].family, stage, p, pattern, variant))
                    initial = build(lesson, stage, params)
                    with patch("course_progress.choose", return_value=initial):
                        profile.offer(lesson, stage, now=1000)
                    profile.record(lesson, stage, False, self.signal(initial, pattern, variant),
                                   now=1001, instance=initial)
                    probe = profile.offer(lesson, stage, now=1002, rng=random.Random(3))
                    if assisted:
                        profile.help_used(lesson, stage, probe)
                    response = self.signal(probe, pattern, variant) if assisted else witness(probe.task)
                    profile.record(lesson, stage, not assisted, response, now=1003, instance=probe)
                    self.assertEqual(profile.operation_episode(lesson).status,
                                     "inconclusive" if assisted else "not_supported")
                    CourseProgress.from_data(profile.to_data())

    def test_nonnumeric_or_wrong_format_probe_is_inconclusive(self):
        from course_progress import _diagnostic_eligible
        for key, invalid in (("5.NBT.A.3a", "1/2"), ("K.CC.B.5", "1/2"),
                             ("1.OA.B.3", "")):
            with self.subTest(key=key):
                lesson, profile = self.lessons[key], CourseProgress()
                pattern, stage = DIAGNOSTIC_PATTERNS[key], "independent"
                params = next(p for p in parameter_pool(key)
                              if _diagnostic_eligible(BINDINGS[key].family, stage, p, pattern, 0))
                initial = build(lesson, stage, params)
                with patch("course_progress.choose", return_value=initial):
                    profile.offer(lesson, stage, now=1000)
                profile.record(lesson, stage, False, self.signal(initial, pattern, 0), now=1001, instance=initial)
                probe = profile.offer(lesson, stage, now=1002)
                response = Response(entries=[invalid] * len(probe.task.answers))
                profile.record(lesson, stage, False, response, now=1003, instance=probe)
                self.assertEqual(profile.operation_episode(lesson).status, "inconclusive")

    def test_small_kindergarten_pool_does_not_repeat_an_abandoned_retest(self):
        from course_progress import _diagnostic_eligible
        lesson, profile = self.lessons["K.OA.A.2"], CourseProgress()
        pattern, stage, variant = "opposite_operation", "independent", 0
        params = next(p for p in parameter_pool(lesson.id)
                      if _diagnostic_eligible("kindergarten_story", stage, p, pattern, variant))
        initial = build(lesson, stage, params)
        with patch("course_progress.choose", return_value=initial):
            profile.offer(lesson, stage, now=1000)
        profile.record(lesson, stage, False, self.signal(initial, pattern, variant), now=1001, instance=initial)
        abandoned = profile.offer(lesson, stage, now=1002, rng=random.Random(2))
        probe = profile.offer(lesson, stage, now=1003, new=True, rng=random.Random(3))
        self.assertNotEqual(probe.mathematical_key, abandoned.mathematical_key)
        profile = CourseProgress.from_data(profile.to_data())
        profile.record(lesson, stage, False, self.signal(probe, pattern, variant), now=1004, instance=probe)
        profile.operation_instruction_viewed(lesson, 1005)
        profile.record(lesson, "guided", True, witness(lesson.guided), now=1006)
        with self.assertRaisesRegex(ValueError, "No unseen diagnostic"):
            profile.offer(lesson, stage, now=1007)
        self.assertEqual(profile.operation_episode(lesson).status, "unavailable")
        self.assertEqual(CourseProgress.from_data(profile.to_data()).operation_episode(lesson).status, "unavailable")


class CrossContextTransferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lessons = {lesson.id: lesson for lesson in load_course()}
        cls.lesson = cls.lessons["2.NBT.B.5"]

    def pending(self):
        profile, lesson = CourseProgress(), self.lesson
        profile.record(lesson, "application", True, witness(lesson.application), now=900)
        params = next(p for p in parameter_pool(lesson.id) if p[0] == 0 and p[1] >= p[2] > 0)
        trigger = build(lesson, "independent", params)
        with patch("course_progress.choose", return_value=trigger):
            profile.offer(lesson, "independent", now=1000)
        profile.record(lesson, "independent", False, OperationDiagnosticTests.opposite(trigger),
                       now=1001, instance=trigger)
        probe = profile.offer(lesson, "independent", now=1002, rng=random.Random(3))
        profile.record(lesson, "independent", False, OperationDiagnosticTests.opposite(probe),
                       now=1003, instance=probe)
        profile.operation_instruction_viewed(lesson, 1004)
        profile.record(lesson, "guided", True, witness(lesson.guided), now=1005)
        retest = profile.offer(lesson, "independent", now=1006, rng=random.Random(4))
        profile.record(lesson, "independent", True, witness(retest.task), now=1007, instance=retest)
        return profile

    def test_incorrect_assisted_and_blank_transfer_require_guided_success_and_fresh_retry(self):
        lesson = self.lesson
        for mode, expected in (("incorrect", "incorrect"), ("assisted", "inconclusive"),
                               ("blank", "inconclusive")):
            with self.subTest(mode=mode):
                profile = self.pending()
                engine = LearnerIntelligence(LearnerProfile(), profile, tuple(self.lessons.values()))
                self.assertFalse(profile.retention_due(lesson, 1007 + 2 * DAY))
                self.assertNotIn(lesson.id, engine.reward_targets())
                first = profile.offer(lesson, "application", now=1008, rng=random.Random(5))
                if mode == "assisted":
                    profile.help_used(lesson, "application", first)
                    response, correct = witness(first.task), True
                else:
                    response, correct = Response(entries=["" if mode == "blank" else "-999"]), False
                profile.record(lesson, "application", correct, response, now=1009, instance=first)
                self.assertEqual(profile.operation_episode(lesson).status, "transfer_support")
                self.assertEqual(profile.operation_episode(lesson).transfers[-1].outcome, expected)
                self.assertEqual((profile.events[-1].purpose, profile.events[-1].diagnostic_result),
                                 ("transfer", expected))
                summary = replay_academy_events(profile.events)[(lesson.id, "application")]
                self.assertEqual((summary.transfer_checks, summary.transfer_successes, summary.inconclusive_checks),
                                 (1, 0, int(expected == "inconclusive")))
                profile = CourseProgress.from_data(profile.to_data())
                engine = LearnerIntelligence(LearnerProfile(), profile, tuple(self.lessons.values()))
                self.assertEqual((engine.next_action(lesson.grade, 1010).lesson_id,
                                  engine.next_action(lesson.grade, 1010).stage), (lesson.id, "guided"))
                profile.record(lesson, "guided", False, Response(), now=1010)
                self.assertEqual(profile.operation_episode(lesson).status, "transfer_support")
                profile.record(lesson, "guided", True, witness(lesson.guided), now=1011)
                self.assertEqual(profile.operation_episode(lesson).status, "transfer")
                retry = profile.offer(lesson, "application", now=1012, rng=random.Random(6))
                self.assertNotEqual(first.mathematical_key, retry.mathematical_key)
                profile = CourseProgress.from_data(profile.to_data())
                self.assertEqual(profile.offer(lesson, "application", now=1013), retry)
                profile.record(lesson, "application", True, witness(retry.task), now=1014, instance=retry)
                episode = CourseProgress.from_data(profile.to_data()).operation_episode(lesson)
                self.assertEqual(episode.status, "transfer_complete")
                self.assertEqual([attempt.outcome for attempt in episode.transfers], [expected, "correct"])
                self.assertFalse(profile.retention_due(lesson, 1014 + DAY - 1))
                self.assertTrue(profile.retention_due(lesson, 1014 + DAY))

    def test_exhaustion_preserves_retest_and_blocks_unsupported_progress(self):
        profile, lesson = self.pending(), self.lesson
        with patch("curriculum.assessments.parameter_pool", return_value=()):
            with self.assertRaisesRegex(ValueError, "No unseen diagnostic"):
                profile.offer(lesson, "application", now=1008)
        profile = CourseProgress.from_data(profile.to_data())
        episode = profile.operation_episode(lesson)
        self.assertEqual(episode.status, "transfer_unavailable")
        self.assertEqual(profile.status(lesson), "Other-context check unavailable")
        self.assertTrue(episode.retest_id)
        self.assertEqual(episode.transfers, [])
        self.assertFalse(profile.retention_due(lesson, 1008 + 2 * DAY))
        self.assertNotIn(lesson.id, LearnerIntelligence(LearnerProfile(), profile, tuple(self.lessons.values())).reward_targets())
        seen = {state.mathematical_key for state in profile.forms.values()}
        later = next(candidate for p in parameter_pool(lesson.id)
                     if p[0] == 0 and p[1] >= p[2] > 0
                     and (candidate := build(lesson, "independent", p)).mathematical_key not in seen)
        with patch("course_progress.choose", return_value=later):
            profile.offer(lesson, "independent", new=True, now=1009)
        profile.record(lesson, "independent", False, OperationDiagnosticTests.opposite(later),
                       now=1010, instance=later)
        self.assertEqual(profile.operation_episode(lesson).status, "transfer_unavailable")
        self.assertEqual(LearnerIntelligence(LearnerProfile(), profile, tuple(self.lessons.values()))
                         .next_action(lesson.grade, 1011).stage, "guided")
        profile.record(lesson, "guided", True, witness(lesson.guided), now=1011)
        self.assertEqual(profile.operation_episode(lesson).status, "transfer")
        retry = profile.offer(lesson, "application", now=1012)
        profile.record(lesson, "application", True, witness(retry.task), now=1013, instance=retry)
        self.assertEqual(CourseProgress.from_data(profile.to_data()).operation_episode(lesson).status,
                         "transfer_complete")

    def test_every_eligible_transfer_form_has_a_usable_correct_construction(self):
        from course_progress import _transfer_eligible, _transfer_usable
        for key, pattern in DIAGNOSTIC_PATTERNS.items():
            lesson, family = self.lessons[key], BINDINGS[key].family
            stages = ("independent", "application") if key in OPERATION_OBJECTIVES | {
                "2.NBT.A.4", "5.NBT.A.3a", "5.NF.A.1"
            } else ("independent",)
            for stage in stages:
                target = "application" if stage == "independent" else "independent"
                for variant in (0, 1):
                    episode = OperationEpisode(stage, variant, "transfer", "a" * 64, 1, pattern=pattern)
                    for params in parameter_pool(key):
                        if not _transfer_eligible(family, params, episode):
                            continue
                        instance = build(lesson, target, params)
                        response = witness(instance.task)
                        self.assertTrue(check(instance.task, response), (key, target, params))
                        self.assertTrue(_transfer_usable(instance, response), (key, target, params))


class FractionAdditionDiagnosticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lessons = {lesson.id: lesson for lesson in load_course()}
        cls.lesson = cls.lessons["5.NF.A.1"]
        cls.pattern = "fraction_add_parts"

    @staticmethod
    def signal(instance):
        _, a, b, c, d = instance.parameters
        return Response(entries=[f"{a + c}/{b + d}"])

    def trigger(self, stage="independent"):
        from course_progress import _diagnostic_eligible
        profile = CourseProgress()
        parameters = next(p for p in parameter_pool(self.lesson.id)
                          if _diagnostic_eligible("fraction_add", stage, p, self.pattern, 0))
        form = build(self.lesson, stage, parameters)
        with patch("course_progress.choose", return_value=form):
            profile.offer(self.lesson, stage, now=1000)
        response = self.signal(form)
        self.assertFalse(check(form.task, response))
        profile.record(self.lesson, stage, False, response, now=1001, instance=form)
        return profile, form

    def test_signal_is_wrong_and_detectable_on_every_eligible_form(self):
        from course_progress import _diagnostic_eligible, _diagnostic_matches
        for stage in ("independent", "application"):
            for parameters in parameter_pool(self.lesson.id):
                eligible = _diagnostic_eligible("fraction_add", stage, parameters, self.pattern, 0)
                self.assertFalse(_diagnostic_eligible("fraction_add", stage, parameters, self.pattern, 1))
                if not eligible:
                    continue
                form = build(self.lesson, stage, parameters)
                response = self.signal(form)
                _, a, b, c, d = parameters
                self.assertNotEqual(Fraction(a + c, b + d), Fraction(a, b) + Fraction(c, d))
                self.assertFalse(check(form.task, response), parameters)
                self.assertTrue(_diagnostic_matches(form, response, self.pattern, 0))
                self.assertFalse(_diagnostic_matches(form, witness(form.task), self.pattern, 0))
                response.entries[0] = str(Fraction(response.entries[0]))
                self.assertTrue(_diagnostic_matches(form, response, self.pattern, 0))
                for invalid in ("0", "1/0", "", "-999"):
                    self.assertFalse(_diagnostic_matches(form, Response(entries=[invalid]), self.pattern, 0))

    def test_fraction_diagnostic_runs_fresh_guided_retest_and_other_context(self):
        for stage in ("independent", "application"):
            with self.subTest(stage=stage):
                profile, trigger = self.trigger(stage)
                self.assertEqual((profile.operation_episode(self.lesson).pattern,
                                  profile.operation_episode(self.lesson).status), (self.pattern, "probe"))
                probe = profile.offer(self.lesson, stage, now=1002, rng=random.Random(3))
                self.assertNotEqual(probe.mathematical_key, trigger.mathematical_key)
                profile = CourseProgress.from_data(profile.to_data())
                self.assertEqual(profile.offer(self.lesson, stage, now=1003), probe)
                profile.record(self.lesson, stage, False, self.signal(probe), now=1004, instance=probe)
                self.assertEqual(profile.operation_episode(self.lesson).status, "instruction")
                profile.record(self.lesson, "guided", True, witness(self.lesson.guided), now=1005)
                self.assertEqual(profile.operation_episode(self.lesson).status, "instruction")
                profile.viewed(self.lesson, "teaching", now=1006)
                self.assertEqual(profile.activities[-1].diagnostic_pattern, self.pattern)
                profile.record(self.lesson, "guided", True, witness(self.lesson.guided), now=1007)
                self.assertEqual(profile.operation_episode(self.lesson).status, "retest")
                retest = profile.offer(self.lesson, stage, now=1008, rng=random.Random(4))
                self.assertEqual(len({trigger.mathematical_key, probe.mathematical_key, retest.mathematical_key}), 3)
                profile.record(self.lesson, stage, True, witness(retest.task), now=1009, instance=retest)
                self.assertEqual(profile.operation_episode(self.lesson).status, "transfer")
                assert_delayed_path(self, profile, self.lesson, stage, 1010, self.lessons)

    def test_assisted_ambiguous_and_subtraction_responses_do_not_confirm(self):
        for mode, expected in (("assisted", "inconclusive"), ("blank", "inconclusive"),
                               ("other", "not_supported"), ("correct", "not_supported")):
            with self.subTest(mode=mode):
                profile, _ = self.trigger()
                probe = profile.offer(self.lesson, "independent", now=1002, rng=random.Random(3))
                if mode == "assisted":
                    profile.help_used(self.lesson, "independent", probe, now=1002)
                response = (self.signal(probe) if mode == "assisted" else
                            Response(entries=[""]) if mode == "blank" else
                            Response(entries=["999"]) if mode == "other" else witness(probe.task))
                profile.record(self.lesson, "independent", mode == "correct", response,
                               now=1003, instance=probe)
                self.assertEqual(profile.operation_episode(self.lesson).status, expected)
                CourseProgress.from_data(profile.to_data())
        profile = CourseProgress()
        parameters = next(p for p in parameter_pool(self.lesson.id) if p[0] == 1)
        form = build(self.lesson, "independent", parameters)
        with patch("course_progress.choose", return_value=form):
            profile.offer(self.lesson, "independent", now=1000)
        response = self.signal(form)
        self.assertFalse(check(form.task, response))
        profile.record(self.lesson, "independent", False, response, now=1001, instance=form)
        self.assertIsNone(profile.operation_episode(self.lesson))

    def test_assisted_trigger_and_exhaustion_do_not_create_fresh_success(self):
        profile, trigger = self.trigger()
        with patch("curriculum.assessments.parameter_pool", return_value=()):
            with self.assertRaisesRegex(ValueError, "No unseen diagnostic"):
                profile.offer(self.lesson, "independent", now=1002)
        self.assertEqual(CourseProgress.from_data(profile.to_data()).operation_episode(self.lesson).status,
                         "unavailable")
        assisted = CourseProgress()
        with patch("course_progress.choose", return_value=trigger):
            assisted.offer(self.lesson, "independent", now=1000)
        assisted.help_used(self.lesson, "independent", trigger, now=1001)
        assisted.record(self.lesson, "independent", False, self.signal(trigger), now=1002, instance=trigger)
        self.assertIsNone(assisted.operation_episode(self.lesson))
        self.assertEqual(assisted.evidence(self.lesson, "independent").fresh_unaided, 0)

    def test_assisted_retest_is_inconclusive_even_if_correct(self):
        profile, _ = self.trigger()
        probe = profile.offer(self.lesson, "independent", now=1002, rng=random.Random(3))
        profile.record(self.lesson, "independent", False, self.signal(probe), now=1003, instance=probe)
        profile.viewed(self.lesson, "teaching", now=1004)
        profile.record(self.lesson, "guided", True, witness(self.lesson.guided), now=1005)
        retest = profile.offer(self.lesson, "independent", now=1006, rng=random.Random(4))
        profile.help_used(self.lesson, "independent", retest, now=1007)
        profile.record(self.lesson, "independent", True, witness(retest.task), now=1008, instance=retest)
        self.assertEqual(profile.operation_episode(self.lesson).status, "inconclusive")
        self.assertEqual((profile.events[-1].purpose, profile.events[-1].diagnostic_result),
                         ("retest", "inconclusive"))
        CourseProgress.from_data(profile.to_data())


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

    def test_foundational_pathway_recommends_unmet_prerequisites_without_locking_lessons(self):
        graph = learning_graph()
        self.assertEqual(len(FOUNDATIONAL_PATHWAY_OBJECTIVES), 13)
        self.assertEqual({graph.objectives[key].grade for key in FOUNDATIONAL_PATHWAY_OBJECTIVES}, set(range(6)))
        self.assertTrue(all(graph.objective_prerequisites.get(key) for key in FOUNDATIONAL_PATHWAY_OBJECTIVES))
        target = self.engine.lessons["K.OA.A.2"]
        for index, key in enumerate(("K.CC.B.4a", "K.CC.B.4b", "K.CC.B.5")):
            action = self.engine._lesson_action(target, 1000 + index * 10)
            self.assertEqual((action.lesson_id, action.stage),
                             (key, "discover" if key in FOUNDATIONAL_PATHWAY_OBJECTIVES else "teaching"))
            self.assertIn("Foundation", action.reason)
            prerequisite = self.engine.lessons[key]
            for offset, stage in enumerate(("independent", "application")):
                self.course.record(prerequisite, stage, True, witness(prerequisite.task(stage)),
                                   now=1001 + index * 10 + offset)
            self.course = CourseProgress.from_data(self.course.to_data())
            self.engine = LearnerIntelligence(self.story, self.course, self.lessons)
        action = self.engine._lesson_action(target, 1031)
        self.assertEqual((action.lesson_id, action.stage), (target.id, "discover"))
        for offset, stage in enumerate(("independent", "application")):
            self.course.record(target, stage, True, witness(target.task(stage)), now=1040 + offset)
        review = self.engine._lesson_action(target, 1041 + DAY + 1)
        self.assertEqual((review.lesson_id, review.stage), (target.id, "retention"))

    def test_foundational_objectives_follow_opened_instruction_to_delayed_review(self):
        graph = learning_graph()
        for key in FOUNDATIONAL_PATHWAY_OBJECTIVES:
            with self.subTest(objective=key):
                profile = CourseProgress()
                lesson = self.engine.lessons[key]
                for prerequisite_id in graph.objective_prerequisites[key]:
                    prerequisite = self.engine.lessons[prerequisite_id]
                    for stage in ("independent", "application"):
                        profile.record(prerequisite, stage, True, witness(prerequisite.task(stage)), now=900)
                for offset, stage in enumerate(("discover", "teaching", "worked")):
                    engine = LearnerIntelligence(LearnerProfile(), profile, self.lessons)
                    action = engine._lesson_action(lesson, 1000 + offset)
                    self.assertEqual((action.lesson_id, action.stage), (key, stage))
                    profile.viewed(lesson, stage, 1000 + offset)
                    profile = CourseProgress.from_data(profile.to_data())
                engine = LearnerIntelligence(LearnerProfile(), profile, self.lessons)
                self.assertEqual(engine._lesson_action(lesson, 1003).stage, "guided")
                profile.record(lesson, "guided", True, witness(lesson.guided), now=1003)
                keys: set[str] = set()
                for offset, stage in enumerate(("independent", "application")):
                    self.assertEqual(engine._lesson_action(lesson, 1004 + offset * 2).stage, stage)
                    form = profile.offer(lesson, stage, now=1004 + offset * 2, rng=random.Random(3))
                    self.assertIsNotNone(form)
                    assert form is not None
                    self.assertNotIn(form.mathematical_key, keys)
                    keys.add(form.mathematical_key)
                    profile.record(lesson, stage, True, witness(form.task), now=1005 + offset * 2, instance=form)
                self.assertFalse(profile.retention_due(lesson, 1007 + DAY - 1))
                self.assertEqual(engine._lesson_action(lesson, 1007 + DAY).stage, "retention")
                form = profile.offer(lesson, "retention", now=1007 + DAY, rng=random.Random(3))
                assert form is not None
                self.assertNotIn(form.mathematical_key, keys)
                profile.record(lesson, "retention", True, witness(form.task),
                               now=1008 + DAY, instance=form)
                restored = CourseProgress.from_data(profile.to_data())
                retention = restored.evidence(lesson, "retention")
                assert retention is not None
                self.assertEqual(retention.delayed_at, 1008 + DAY)

    def test_instruction_openings_are_versioned_and_legacy_study_is_not_invented(self):
        lesson = self.engine.lessons["2.NBT.B.7"]
        for key in learning_graph().objective_prerequisites[lesson.id]:
            prerequisite = self.engine.lessons[key]
            for stage in ("independent", "application"):
                self.course.record(prerequisite, stage, True, witness(prerequisite.task(stage)), now=900)
        self.course.viewed(lesson, "worked", 1000)
        self.assertEqual(self.engine._lesson_action(lesson, 1001).stage, "discover")
        self.course.viewed(lesson, "discover", 1001)
        self.assertEqual(self.engine._lesson_action(lesson, 1002).stage, "teaching")
        self.course.viewed(lesson, "teaching", 1002)
        action = self.engine._lesson_action(lesson, 1003)
        self.assertEqual(action.stage, "guided")
        self.assertEqual([factor.stage for factor in action.factors], ["discover", "teaching", "worked"])
        self.assertEqual({factor.evidence_ids[0] for factor in action.factors},
                         {item.event_id for item in self.course.activities})
        revised = replace(lesson, teaching=lesson.teaching + ("A revised explanation.",))
        revised_lessons = tuple(revised if item.id == lesson.id else item for item in self.lessons)
        revised_engine = LearnerIntelligence(self.story, self.course, revised_lessons)
        action = revised_engine._lesson_action(revised, 1003)
        self.assertEqual(action.stage, "teaching")
        self.assertEqual(action.factors[0].rule, "instruction_opening_not_recorded")
        self.assertEqual(action.factors[0].evidence_ids, ())

        legacy = CourseProgress.from_data({"lessons": {}, "study": {lesson.id: 1000},
                                           "forms": {}, "active": {}})
        for key in learning_graph().objective_prerequisites[lesson.id]:
            prerequisite = self.engine.lessons[key]
            for stage in ("independent", "application"):
                legacy.record(prerequisite, stage, True, witness(prerequisite.task(stage)), now=1001)
        action = LearnerIntelligence(self.story, legacy, self.lessons)._lesson_action(lesson, 1002)
        self.assertEqual(action.stage, "guided")
        self.assertIn("Earlier study is recorded", action.reason)
        self.assertEqual(legacy.activities, [])

    def test_incorrect_guided_work_recommends_instruction_before_retry(self):
        lesson = self.engine.lessons["2.NBT.B.7"]
        for key in learning_graph().objective_prerequisites[lesson.id]:
            prerequisite = self.engine.lessons[key]
            for stage in ("independent", "application"):
                self.course.record(prerequisite, stage, True, witness(prerequisite.task(stage)), now=900)
        self.course.viewed(lesson, "teaching", 999)
        self.course.record(lesson, "guided", False, Response(entries=["825", "376"]), now=1000)
        action = self.engine._lesson_action(lesson, 1001)
        self.assertEqual(action.stage, "teaching")
        self.assertEqual(action.factors[0].rule, "guided_incorrect")
        self.course.viewed(lesson, "teaching", 1001)
        self.course = CourseProgress.from_data(self.course.to_data())
        self.engine = LearnerIntelligence(self.story, self.course, self.lessons)
        self.assertEqual(self.engine._lesson_action(lesson, 1002).stage, "guided")
        self.course.record(lesson, "guided", False, Response(entries=["825", "376"]), now=1002)
        self.assertEqual(self.engine._lesson_action(lesson, 1003).stage, "teaching")
        self.course.viewed(lesson, "teaching", 1003)
        self.course.record(lesson, "guided", True, witness(lesson.guided), now=1004)
        self.assertEqual(self.engine._lesson_action(lesson, 1005).stage, "independent")
        self.course.record(lesson, "independent", False, Response(entries=["0", "0"]), now=1006)
        self.course.record(lesson, "guided", False, Response(entries=["825", "376"]), now=1007)
        self.assertEqual(self.engine._lesson_action(lesson, 1008).stage, "teaching")
        self.course.viewed(lesson, "teaching", 1008)
        self.assertEqual(self.engine._lesson_action(lesson, 1009).stage, "guided")
        self.course.record(lesson, "guided", True, witness(lesson.guided), now=1009)
        self.assertEqual(self.engine._lesson_action(lesson, 1010).stage, "independent")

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
        self.assertEqual(len(evidence.academy_events), 2)
        self.assertEqual([event.source for event in evidence.academy_events], ["academy", "academy"])
        self.assertEqual(evidence.academy_events[-1].form_id, instance.id)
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
        self.assertEqual(len(changed_engine.evidence_for_objective(lesson.id).academy_events), 2)
        changed_attempts = changed_engine.evidence_for_objective(lesson.id).attempts
        stale = attempt_windows(changed_attempts)[("academy", lesson.id, "independent")]
        self.assertEqual((stale.recent, stale.excluded_stale), (0, 2))
        self.assertTrue(all(not item.current_definition for item in changed_attempts if item.source == "academy"))
        with self.assertRaisesRegex(ValueError, "Unknown learning objective"):
            self.engine.evidence_for_objective("not-a-lesson")

    def test_interpreted_attempt_windows_keep_sources_and_history_separate(self):
        lesson = self.engine.lessons["1.OA.B.3"]
        key = skill_key(1, "Properties of Addition")
        for i in range(10):
            observe(self.story, key, correct=i >= 6, now=1000 + i)
            self.course.record(lesson, "independent", i >= 6, Response(entries=[str(i)]), now=2000 + i)
        evidence = self.engine.evidence_for_objective(lesson.id)
        windows = attempt_windows(evidence.attempts)
        story = windows[("story", key, "")]
        academy = windows[("academy", lesson.id, "independent")]
        self.assertEqual((story.earlier, story.recent, story.recent_unaided_first), (2, 8, 4))
        self.assertEqual((academy.earlier, academy.recent, academy.recent_unaided_first), (2, 8, 0))
        self.assertTrue(all(item.association == "partial_practice" for item in evidence.attempts
                            if item.source == "story"))
        self.assertTrue(all(item.representation is None and item.response_mode
                            for item in evidence.attempts if item.source == "academy"))
        restored = LearnerIntelligence(LearnerProfile.from_data(self.story.to_data()),
                                       CourseProgress.from_data(self.course.to_data()), self.lessons)
        self.assertEqual(restored.evidence_for_objective(lesson.id).attempts, evidence.attempts)

    def test_guided_recommendation_identifies_its_academy_evidence(self):
        self.record("guided", now=1000)
        action = self.engine._lesson_action(self.lesson, 1001)
        self.assertEqual(action.stage, "independent")
        self.assertEqual((action.factors[0].source, action.factors[0].rule, action.factors[0].stage),
                         ("academy", "guided_correct", "guided"))
        self.assertEqual(action.factors[0].evidence_ids,
                         (self.course.evidence(self.lesson, "guided").instance_id,))

    def test_activity_evidence_preserves_objective_and_support_provenance(self):
        lesson = self.engine.lessons["1.OA.B.3"]
        key = skill_key(1, "Properties of Addition")
        self.story.record_activity(key, "story-question", timestamp=999, kind="tool_opened",
                                   representation="pictures", mathematical_key="")
        self.course.viewed(lesson, "teaching", now=1000)
        form = self.course.offer(lesson, "independent", now=1001)
        self.course.help_used(lesson, "independent", form, kind="hint_requested", now=1002)
        activities = self.engine.evidence_for_objective(lesson.id).activities
        self.assertEqual([(item.source, item.kind, item.stage) for item in activities],
                         [("story", "tool_opened", ""), ("academy", "stage_opened", "teaching"),
                          ("academy", "hint_requested", "independent")])
        self.assertEqual((activities[0].item_id, activities[0].representation), ("story-question", "pictures"))
        self.assertIsNone(activities[1].item_id)
        self.assertEqual(activities[2].item_id, form.id)
        self.assertEqual(activities[2].content_id, self.course.forms[form.id].definition)
        revised = replace(lesson, teaching=lesson.teaching + ("A revised explanation.",))
        self.course.viewed(revised, "teaching", now=1003)
        self.assertNotEqual(self.course.activities[-1].content_id, activities[1].content_id)
        restored = CourseProgress.from_data(self.course.to_data())
        self.assertEqual(restored.activities, self.course.activities)

    def test_legacy_story_attempts_remain_unknown_and_are_not_duplicated(self):
        lesson = self.engine.lessons["1.OA.B.3"]
        key = skill_key(1, "Properties of Addition")
        observe(self.story, key, correct=False, now=1000)
        old = self.story.to_data()
        del old[key]["events"]
        self.story = LearnerProfile.from_data(old)
        original = self.story.progress(key).recent[0]
        self.story.record(key, original.question_id, timestamp=1005, prompt=original.prompt,
                          solution=original.solution, explanation=original.explanation,
                          difficulty=original.difficulty, representation=original.representation,
                          structure=original.structure, fingerprint=original.fingerprint,
                          mathematical_key=original.mathematical_key, assisted=True, retention=False,
                          answer=original.solution, correct=True, seconds=2, finished=True)
        engine = LearnerIntelligence(self.story, self.course, self.lessons)
        attempts = engine.evidence_for_objective(lesson.id).attempts
        self.assertEqual([(item.attempt, item.timestamp, item.assisted, bool(item.event_id)) for item in attempts],
                         [(1, 1000, False, False), (2, 1005, True, True)])
        self.assertEqual(LearnerProfile.from_data(self.story.to_data()).to_data(), self.story.to_data())
        old_after_retry = self.story.to_data()
        del old_after_retry[key]["events"]
        legacy = LearnerIntelligence(LearnerProfile.from_data(old_after_retry), self.course, self.lessons)
        legacy_attempts = legacy.evidence_for_objective(lesson.id).attempts
        self.assertEqual((legacy_attempts[1].timestamp, legacy_attempts[1].assisted), (None, None))
        self.assertEqual(attempt_windows(legacy_attempts)[("story", key, "")].unknown_assistance, 1)

    def test_story_coverage_reports_unavailable_legacy_responses_without_inventing_them(self):
        lesson = self.engine.lessons["1.OA.B.3"]
        key = skill_key(1, "Properties of Addition")
        for i in range(HISTORY_LIMIT + RECENT_LIMIT + 2):
            self.story.record(key, str(i), timestamp=1000 + i, prompt=f"problem {i}",
                              solution="2", explanation="count", difficulty=1,
                              representation="pictures", structure="join", fingerprint=f"problem-{i}",
                              assisted=False, retention=False, answer="2", correct=True, seconds=1, finished=True)
        old = self.story.to_data()
        del old[key]["events"]
        self.story = LearnerProfile.from_data(old)
        legacy = LearnerIntelligence(self.story, self.course, self.lessons)
        before = legacy.evidence_for_objective(lesson.id).story_coverage[0]
        self.assertEqual((before.questions, before.recorded_first_responses,
                          before.unavailable_first_responses), (154, 152, 2))
        observe(self.story, key, now=2000)
        engine = LearnerIntelligence(self.story, self.course, self.lessons)
        coverage = engine.evidence_for_objective(lesson.id).story_coverage[0]
        self.assertEqual((coverage.questions, coverage.recorded_first_responses,
                          coverage.unavailable_first_responses), (155, 152, 3))
        restored = LearnerIntelligence(LearnerProfile.from_data(self.story.to_data()), self.course, self.lessons)
        self.assertEqual(restored.evidence_for_objective(lesson.id).story_coverage[0], coverage)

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

    def test_objective_prerequisite_reasons_are_complete_validated_and_immutable(self):
        graph = learning_graph()
        edges = {(target, prerequisite) for target, prerequisites in graph.objective_prerequisites.items()
                 for prerequisite in prerequisites}
        reasons = {(target, prerequisite) for target, items in graph.objective_prerequisite_reasons.items()
                   for prerequisite in items}
        self.assertEqual(edges, reasons)
        self.assertTrue(all(reason.strip() for items in graph.objective_prerequisite_reasons.values()
                            for reason in items.values()))
        links = {"3.OA.A.1": ("2.OA.C.4",)}
        for invalid in ({}, {"3.OA.A.1": {"2.OA.C.4": "  "}}, {"3.OA.A.1": {"2.OA.C.4": None}},
                        {"3.OA.A.1": {"2.OA.C.4": "Arrays model equal groups.", "K.CC.B.5": "Extra"}}):
            with self.subTest(reasons=invalid), self.assertRaisesRegex(ValueError, "instructional reason"):
                build_learning_graph(self.lessons, load_audit(), CATALOG, links, invalid)
        custom = build_learning_graph(self.lessons, load_audit(), CATALOG, links,
                                      {"3.OA.A.1": {"2.OA.C.4": "Arrays model equal groups."}})
        with self.assertRaises(TypeError):
            custom.objective_prerequisite_reasons["3.OA.A.1"]["2.OA.C.4"] = "changed"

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

    def test_equal_groups_foundation_is_suggested_only_with_evidence_of_difficulty(self):
        lesson = self.engine.lessons["3.OA.A.1"]
        foundation = self.engine.lessons["2.OA.C.4"]
        self.record("independent", lesson=lesson, correct=False, now=1000)
        action = self.engine._lesson_action(lesson, 1001)
        self.assertEqual((action.lesson_id, action.stage), (lesson.id, "guided"))
        self.record("independent", lesson=foundation, correct=False, now=1001)
        action = self.engine._lesson_action(lesson, 1002)
        self.assertEqual((action.lesson_id, action.stage), (foundation.id, "guided"))
        self.assertIn(learning_graph().objective_prerequisite_reasons[lesson.id][foundation.id], action.reason)
        self.assertIsNotNone(lesson.task("independent"))

    def test_fraction_foundations_follow_observed_support_without_blocking_targets(self):
        for target_id, foundation_id in (("3.NF.A.1", "2.G.A.3"),
                                         ("3.NF.A.3b", "3.NF.A.3a"),
                                         ("4.NF.A.2", "3.NF.A.3d"),
                                         ("5.NF.A.1", "4.NF.B.3a"),
                                         ("5.NF.A.2", "5.NF.A.1")):
            with self.subTest(target=target_id):
                course = CourseProgress()
                engine = LearnerIntelligence(LearnerProfile(), course, self.lessons)
                target, foundation = engine.lessons[target_id], engine.lessons[foundation_id]
                course.record(foundation, "independent", False, Response(), now=999)
                self.assertEqual(engine._lesson_action(target, 999).lesson_id, target_id)
                course.record(target, "independent", False, Response(), now=1000)
                course.record(foundation, "independent", True, witness(foundation.independent), now=1001)
                self.assertEqual(engine._lesson_action(target, 1001).lesson_id, target_id)
                course.record(foundation, "independent", False, Response(), now=1002)
                restored = CourseProgress.from_data(course.to_data())
                engine = LearnerIntelligence(LearnerProfile(), restored, self.lessons)
                action = engine._lesson_action(target, 1003)
                self.assertEqual((action.lesson_id, action.stage), (foundation_id, "guided"))
                self.assertIn(learning_graph().objective_prerequisite_reasons[target_id][foundation_id],
                              action.reason)
                restored.record(foundation, "independent", True, witness(foundation.independent), now=1004)
                self.assertEqual(engine._lesson_action(target, 1005).lesson_id, target_id)
                self.assertIsNotNone(target.task("application"))

    def test_fraction_foundation_chain_revisits_the_earliest_observed_difficulty(self):
        target = self.engine.lessons["3.NF.A.3b"]
        middle = self.engine.lessons["3.NF.A.3a"]
        foundation = self.engine.lessons["3.NF.A.2b"]
        for index, lesson in enumerate((target, middle, foundation)):
            self.course.record(lesson, "independent", False, Response(), now=1000 + index)
        action = self.engine._lesson_action(target, 1003)
        self.assertEqual((action.lesson_id, action.stage), (foundation.id, "guided"))
        self.assertIn("Foundation for 3.NF.A.3b", action.reason)
        self.assertIn("Foundation for 3.NF.A.3a", action.reason)
        self.course.record(foundation, "independent", True, witness(foundation.independent), now=1004)
        self.assertEqual(self.engine._lesson_action(target, 1005).lesson_id, middle.id)

    def test_hundred_bundling_uses_observed_tens_difficulty_as_a_suggested_foundation(self):
        lesson = self.engine.lessons["2.NBT.A.1a"]
        foundation = self.engine.lessons["1.NBT.B.2a"]
        self.record("independent", lesson=lesson, correct=False, now=1000)
        self.assertEqual(self.engine._lesson_action(lesson, 1001).lesson_id, lesson.id)
        self.record("independent", lesson=foundation, correct=False, now=1001)
        action = self.engine._lesson_action(lesson, 1002)
        self.assertEqual((action.lesson_id, action.stage), (foundation.id, "guided"))
        self.assertIn(learning_graph().objective_prerequisite_reasons[lesson.id][foundation.id], action.reason)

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
        self.assertEqual((self.story.progress(ARRAY_SKILL).events[-1].diagnostic_phase,
                          self.story.progress(ARRAY_SKILL).events[-1].diagnostic_result),
                         ("trigger", "needs_probe"))
        clock[0] += 1
        session.next_question()
        probe = session.question
        self.assertEqual(session.diagnostic_phase, "probe")
        self.assertNotEqual(probe.mathematical_key, first.mathematical_key)
        self.assertNotIn(tuple(sorted(probe.multiplicative_fact)), ma._array_instruction_facts())
        wrong = next(choice for choice, category in probe.misconceptions if category == ARRAY_SIGNAL)
        session.submit(wrong)
        self.assertEqual(episode.status, "instruction")
        self.assertEqual((self.story.progress(ARRAY_SKILL).events[-1].diagnostic_phase,
                          self.story.progress(ARRAY_SKILL).events[-1].diagnostic_result),
                         ("probe", "instruction"))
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
        self.assertEqual((self.story.progress(ARRAY_SKILL).events[-1].diagnostic_phase,
                          self.story.progress(ARRAY_SKILL).events[-1].diagnostic_result),
                         ("retest", "retest_correct"))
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
        action = self.engine.for_skill(GENERIC, 1000)
        self.assertEqual(action.stage, "independent")
        self.assertEqual((action.factors[0].source, action.factors[0].rule, action.factors[0].subject),
                         ("story", "demonstrated_story_skill", GENERIC))
        self.assertEqual(action.factors[0].evidence_ids,
                         tuple(item.question_id for item in self.story.progress(GENERIC).recent))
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
