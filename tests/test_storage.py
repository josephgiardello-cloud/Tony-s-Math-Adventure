import json
import os
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from learning import LearnerProfile, replay_story_activities, skill_key
from expeditions import ExpeditionProgress
from course_progress import CourseProgress
from curriculum.course import Response, load_course
from curriculum.assessments import build, parameter_pool
from curriculum.quality import witness
from diagnostics import ARRAY_SKILL, DiagnosticEpisode
from learner_intelligence import LearnerIntelligence
from learning_events import replay_academy_activities, replay_academy_events
import math_adventure as ma
from storage import SCHEMA_VERSION, SaveError, SaveStore, SaveVersionError, new_save
from test_learning import GENERIC, observe


class SaveStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "progress.json"
        self.store = SaveStore(self.path)

    def test_migrates_legacy_stars_and_worlds_without_inventing_learning(self):
        legacy = {"worlds": {"dino-valley": {"best": 3, "chapters": 4}}, "stars": 72}
        self.path.write_text(json.dumps(legacy), encoding="utf-8")
        data = self.store.load()
        self.assertEqual(data["schema_version"], SCHEMA_VERSION)
        self.assertEqual(data["worlds"], legacy["worlds"])
        self.assertEqual(data["stars"], 72)
        self.assertEqual(data["learning"], {})
        self.store.write(data)
        self.assertEqual(json.loads(self.store.backup.read_text(encoding="utf-8"))["stars"], 72)

    def test_station_checkpoints_migrate_and_reject_invalid_state(self):
        legacy = dict(new_save(), schema_version=17)
        del legacy["station_missions"]
        self.path.write_text(json.dumps(legacy), encoding="utf-8")
        self.assertEqual(self.store.load()["station_missions"], {})
        session = ma.MathSession(grade=2, seed=4, mission_route="library")
        session.submit(session.question.answer)
        checkpoint = session.station_checkpoint()
        data = new_save()
        data["station_missions"] = {"library": checkpoint}
        self.store.write(data)
        self.assertEqual(SaveStore(self.path).load()["station_missions"]["library"], checkpoint)
        for field, value in (("question_step", 6), ("route", "bakery"), ("question_id", ""),
                             ("wrong_choices", ["not an answer"]), ("chapter_stars", 999),
                             ("elapsed", float("nan")), ("initial_load", True), ("initial_load", 13),
                             ("initial_load", "12")):
            with self.subTest(field=field):
                bad = deepcopy(data)
                bad["station_missions"]["library"][field] = value
                with self.assertRaises(SaveError):
                    self.store.write(bad)

    def test_schema_nineteen_preserves_legacy_mission_and_preferences(self):
        session = ma.MathSession(grade=2, mission_route="library")
        session.submit(session.question.answer)
        checkpoint = session.station_checkpoint()
        checkpoint["version"] = 1
        del checkpoint["initial_load"]
        old = dict(new_save(), schema_version=19, stars=3, station_missions={"library": checkpoint})
        old["accessibility"]["desktop_online_voice"] = True
        self.path.write_text(json.dumps(old), encoding="utf-8")
        loaded = self.store.load()
        self.assertEqual(loaded["schema_version"], SCHEMA_VERSION)
        self.assertEqual(loaded["stars"], 3)
        self.assertTrue(loaded["accessibility"]["desktop_online_voice"])
        restored = ma.MathSession.resume_station(loaded["station_missions"]["library"], session.learner)
        self.assertEqual((restored.mission.initial_load, restored.mission.cargo), (16, 44))

    def test_old_saves_default_desktop_voice_to_local(self):
        legacy = dict(new_save(), schema_version=18, stars=12)
        del legacy["accessibility"]["desktop_online_voice"]
        self.path.write_text(json.dumps(legacy), encoding="utf-8")
        restored = self.store.load()
        self.assertEqual(restored["stars"], 12)
        self.assertFalse(restored["accessibility"]["desktop_online_voice"])
        restored["accessibility"]["desktop_online_voice"] = True
        self.store.write(restored)
        self.assertTrue(SaveStore(self.path).load()["accessibility"]["desktop_online_voice"])
        restored["accessibility"]["desktop_online_voice"] = "yes"
        with self.assertRaises(SaveError):
            self.store.write(restored)

    def test_learning_survives_restart_and_remains_local(self):
        profile = LearnerProfile()
        for i in range(9):
            observe(profile, correct=i != 0, now=1000 + i)
        data = new_save()
        data["learning"] = profile.to_data()
        self.store.write(data)
        loaded = SaveStore(self.path).load()
        restored = LearnerProfile.from_data(loaded["learning"])
        self.assertEqual(restored.to_data(), profile.to_data())
        self.assertEqual(restored.progress(GENERIC).questions, 9)

    def test_story_history_survives_save_and_legacy_history_is_not_invented(self):
        profile = LearnerProfile()
        for i in range(30):
            observe(profile, now=1000 + i)
        data = new_save()
        data["learning"] = profile.to_data()
        self.store.write(data)
        restored = LearnerProfile.from_data(SaveStore(self.path).load()["learning"])
        self.assertEqual(restored.progress(GENERIC).evaluate_evidence(),
                         profile.progress(GENERIC).evaluate_evidence())
        self.assertEqual(len(restored.progress(GENERIC).history), 6)

        old = deepcopy(data)
        old["schema_version"] = 12
        del old["learning"][GENERIC]["history"], old["learning"][GENERIC]["events"]
        self.path.write_text(json.dumps(old), encoding="utf-8")
        migrated = SaveStore(self.path).load()
        legacy = LearnerProfile.from_data(migrated["learning"]).progress(GENERIC)
        self.assertEqual(legacy.history, [])
        self.assertEqual(legacy.evaluate_evidence().unretained_questions, 6)

    def test_story_attempt_events_preserve_retry_assistance_and_migrate_legacy(self):
        profile = LearnerProfile()
        observe(profile, correct=False, now=1000)
        progress = profile.progress(GENERIC)
        evidence = progress.recent[-1]
        profile.record(GENERIC, evidence.question_id, timestamp=1005, prompt=evidence.prompt,
                       solution=evidence.solution, explanation=evidence.explanation,
                       difficulty=evidence.difficulty, representation=evidence.representation,
                       structure=evidence.structure, fingerprint=evidence.fingerprint,
                       mathematical_key=evidence.mathematical_key, assisted=True, retention=False,
                       answer=evidence.solution, correct=True, seconds=3, finished=True)
        self.assertEqual([(event.attempt, event.timestamp, event.assisted) for event in progress.events],
                         [(1, 1000, False), (2, 1005, True)])
        data = new_save()
        data["learning"] = profile.to_data()
        self.store.write(data)
        restored = LearnerProfile.from_data(SaveStore(self.path).load()["learning"])
        self.assertEqual(restored.progress(GENERIC).events, progress.events)

        old = deepcopy(data)
        old["schema_version"] = 15
        del old["learning"][GENERIC]["events"]
        self.path.write_text(json.dumps(old), encoding="utf-8")
        legacy = LearnerProfile.from_data(SaveStore(self.path).load()["learning"])
        self.assertEqual(legacy.progress(GENERIC).events, [])
        self.assertEqual(len(legacy.progress(GENERIC).recent[-1].responses), 2)

    def test_invalid_or_duplicate_story_events_block_save_loading(self):
        profile = LearnerProfile()
        observe(profile, now=1000)
        original = dict(new_save(), learning=profile.to_data())
        for field, value in (("version", 2), ("event_id", "0" * 64), ("attempt", 2),
                             ("source", "academy"), ("correct", False),
                             ("timestamp", float("nan")), ("representation", "altered")):
            with self.subTest(field=field):
                data = deepcopy(original)
                data["learning"][GENERIC]["events"][0][field] = value
                self.path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(SaveError):
                    SaveStore(self.path).load()
        data = deepcopy(original)
        data["learning"][GENERIC]["events"].append(deepcopy(data["learning"][GENERIC]["events"][0]))
        data["learning"][GENERIC]["attempts"] += 1
        self.path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(SaveError):
            SaveStore(self.path).load()

    def test_story_events_and_aggregates_remain_atomic_on_failed_save(self):
        initial = self.store.load()
        self.store.write(initial)
        profile = LearnerProfile()
        observe(profile, now=1000)
        updated = dict(initial, learning=profile.to_data())
        real_replace = os.replace

        def fail_primary(source, target):
            if Path(target) == self.path:
                raise PermissionError("test: primary file is locked")
            real_replace(source, target)

        with patch("storage.os.replace", side_effect=fail_primary):
            with self.assertRaises(SaveError):
                self.store.write(updated)
        self.assertEqual(SaveStore(self.path).load()["learning"], {})
        self.store.write(updated)
        restored = LearnerProfile.from_data(SaveStore(self.path).load()["learning"])
        self.assertEqual((restored.progress(GENERIC).questions, len(restored.progress(GENERIC).events)), (1, 1))

    def test_story_help_before_answer_survives_restart_without_inventing_an_attempt(self):
        profile = LearnerProfile()
        profile.record_activity(GENERIC, "pending-question", timestamp=1000, kind="hint_requested",
                                representation="pictures", mathematical_key="")
        data = dict(new_save(), learning=profile.to_data())
        self.store.write(data)
        restored = LearnerProfile.from_data(SaveStore(self.path).load()["learning"])
        progress = restored.progress(GENERIC)
        self.assertEqual((progress.questions, progress.attempts, len(progress.events)), (0, 0, 0))
        self.assertEqual((progress.activities[0].kind, progress.activities[0].question_id),
                         ("hint_requested", "pending-question"))
        self.assertEqual(replay_story_activities(progress.activities).requested_hints, 1)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            replay_story_activities(progress.activities + progress.activities)
        old = deepcopy(data)
        old["schema_version"] = 16
        del old["learning"][GENERIC]["activities"]
        self.path.write_text(json.dumps(old), encoding="utf-8")
        self.assertEqual(LearnerProfile.from_data(SaveStore(self.path).load()["learning"])
                         .progress(GENERIC).activities, [])

    def test_invalid_or_duplicate_story_activities_block_loading(self):
        profile = LearnerProfile()
        profile.record_activity(GENERIC, "pending-question", timestamp=1000, kind="tool_opened",
                                representation="pictures", mathematical_key="")
        original = dict(new_save(), learning=profile.to_data())
        for field, value in (("version", 2), ("event_id", "x" * 32), ("source", "academy"),
                             ("kind", "other"), ("timestamp", float("nan")), ("question_id", "")):
            with self.subTest(field=field):
                data = deepcopy(original)
                data["learning"][GENERIC]["activities"][0][field] = value
                self.path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(SaveError):
                    SaveStore(self.path).load()
        data = deepcopy(original)
        data["learning"][GENERIC]["activities"].append(deepcopy(data["learning"][GENERIC]["activities"][0]))
        self.path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(SaveError):
            SaveStore(self.path).load()

    def test_academy_events_replay_and_duplicate_attempt_is_rejected(self):
        lesson = next(item for item in load_course() if item.id == "3.OA.A.1")
        course = CourseProgress()
        form = course.offer(lesson, "independent", now=1000)
        attempt = course.next_attempt_id(lesson, "independent", form)
        course.record(lesson, "independent", False, Response(), now=1001, instance=form, attempt_id=attempt)
        before = course.to_data()
        with self.assertRaisesRegex(ValueError, "already been recorded"):
            course.record(lesson, "independent", False, Response(), now=1001, instance=form, attempt_id=attempt)
        self.assertEqual(course.to_data(), before)
        course.help_used(lesson, "independent", form)
        course.record(lesson, "independent", True, witness(form.task), now=1002, instance=form,
                      attempt_id=course.next_attempt_id(lesson, "independent", form))
        data = new_save()
        data["course"] = course.to_data()
        self.store.write(data)
        restored = CourseProgress.from_data(SaveStore(self.path).load()["course"])
        restored_before = restored.to_data()
        with self.assertRaisesRegex(ValueError, "already been recorded"):
            restored.record(lesson, "independent", False, Response(), now=1002, instance=form, attempt_id=attempt)
        self.assertEqual(restored.to_data(), restored_before)
        summary = replay_academy_events(restored.events)
        self.assertEqual(summary, replay_academy_events(restored.events))
        counts = summary[(lesson.id, "independent")]
        self.assertEqual((counts.attempts, counts.correct, counts.unaided, counts.fresh_first,
                          counts.fresh_unaided), (2, 1, 0, 1, 0))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            replay_academy_events(restored.events + restored.events[:1])

    def test_academy_activities_survive_restart_and_legacy_help_is_not_invented(self):
        lesson = next(item for item in load_course() if item.id == "3.OA.A.1")
        course = CourseProgress()
        course.viewed(lesson, "teaching", now=1000)
        form = course.offer(lesson, "independent", now=1001)
        course.help_used(lesson, "independent", form, kind="hint_requested", now=1002)
        data = dict(new_save(), course=course.to_data())
        self.store.write(data)
        restored = CourseProgress.from_data(SaveStore(self.path).load()["course"])
        self.assertEqual(restored.activities, course.activities)
        summaries = replay_academy_activities(restored.activities)
        self.assertEqual(summaries[(lesson.id, "teaching")].stage_openings, 1)
        self.assertEqual(summaries[(lesson.id, "independent")].requested_hints, 1)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            replay_academy_activities(restored.activities + restored.activities[:1])
        self.assertTrue(restored.evidence(lesson, "independent").pending_help)
        self.assertEqual(restored.evidence(lesson, "independent").attempts, 0)
        self.assertEqual(restored.events, [])

        old = deepcopy(data)
        old["schema_version"] = 16
        del old["course"]["activities"]
        self.path.write_text(json.dumps(old), encoding="utf-8")
        legacy = CourseProgress.from_data(SaveStore(self.path).load()["course"])
        self.assertEqual(legacy.activities, [])
        self.assertTrue(legacy.evidence(lesson, "independent").pending_help)

    def test_corrupt_or_duplicate_academy_activities_block_loading(self):
        lesson = next(item for item in load_course() if item.id == "3.OA.A.1")
        course = CourseProgress()
        form = course.offer(lesson, "independent", now=1000)
        course.help_used(lesson, "independent", form, kind="hint_requested", now=1001)
        original = dict(new_save(), course=course.to_data())
        for field, value in (("version", 2), ("event_id", "x" * 32), ("kind", "other"),
                             ("source", "story"), ("timestamp", float("nan")),
                             ("stage", "teaching"), ("content_id", "0" * 64), ("form_id", "0" * 64)):
            with self.subTest(field=field):
                data = deepcopy(original)
                data["course"]["activities"][0][field] = value
                self.path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(SaveError):
                    SaveStore(self.path).load()
        data = deepcopy(original)
        data["course"]["activities"].append(deepcopy(data["course"]["activities"][0]))
        self.path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(SaveError):
            SaveStore(self.path).load()

    def test_legacy_academy_aggregate_has_no_invented_events(self):
        lesson = next(item for item in load_course() if item.id == "3.OA.A.1")
        course = CourseProgress()
        form = course.offer(lesson, "independent", now=1000)
        course.record(lesson, "independent", False, Response(), now=1001, instance=form)
        old_course = course.to_data()
        del old_course["events"]
        old = dict(new_save(), schema_version=13, course=old_course)
        self.path.write_text(json.dumps(old), encoding="utf-8")
        restored = CourseProgress.from_data(self.store.load()["course"])
        self.assertEqual(restored.events, [])
        self.assertEqual(restored.evidence(lesson, "independent").attempts, 1)
        restored.record(lesson, "independent", True, witness(form.task), now=1002, instance=form)
        self.assertEqual(restored.events[0].form_attempt, 2)
        summary = replay_academy_events(restored.events)[(lesson.id, "independent")]
        self.assertEqual((summary.attempts, summary.correct, summary.fresh_first), (1, 1, 0))
        CourseProgress.from_data(restored.to_data())

    def test_version_fourteen_event_migrates_without_inventing_diagnostic_details(self):
        lesson = next(item for item in load_course() if item.id == "3.OA.A.1")
        course = CourseProgress()
        form = course.offer(lesson, "independent", now=1000)
        course.record(lesson, "independent", False, Response(), now=1001, instance=form)
        old_course = course.to_data()
        event = old_course["events"][0]
        event["version"] = 1
        for field in ("form_definition", "mathematical_key", "family", "response_mode", "purpose",
                      "diagnostic_result"):
            del event[field]
        self.path.write_text(json.dumps(dict(new_save(), schema_version=14, course=old_course)), encoding="utf-8")
        migrated = self.store.load()
        restored = CourseProgress.from_data(migrated["course"])
        self.assertEqual((restored.events[0].version, restored.events[0].purpose,
                          restored.events[0].diagnostic_result), (1, "unknown", ""))
        restored.record(lesson, "independent", True, witness(form.task), now=1002, instance=form)
        self.assertEqual(restored.events[1].version, 2)
        migrated["course"] = restored.to_data()
        self.store.write(migrated)
        reloaded = CourseProgress.from_data(SaveStore(self.path).load()["course"])
        self.assertEqual(reloaded.events, restored.events)
        self.assertEqual(replay_academy_events(reloaded.events)[(lesson.id, "independent")].attempts, 2)

    def test_event_and_aggregate_are_atomic_on_failed_save(self):
        initial = self.store.load()
        self.store.write(initial)
        lesson = next(item for item in load_course() if item.id == "3.OA.A.1")
        course = CourseProgress()
        form = course.offer(lesson, "independent", now=1000)
        course.record(lesson, "independent", True, witness(form.task), now=1001, instance=form)
        updated = dict(initial, course=course.to_data())
        real_replace = os.replace

        def fail_primary(source, target):
            if Path(target) == self.path:
                raise PermissionError("test: primary file is locked")
            real_replace(source, target)

        with patch("storage.os.replace", side_effect=fail_primary):
            with self.assertRaises(SaveError):
                self.store.write(updated)
        self.assertEqual(SaveStore(self.path).load()["course"], {})
        self.store.write(updated)
        loaded = CourseProgress.from_data(SaveStore(self.path).load()["course"])
        self.assertEqual(len(loaded.events), 1)
        self.assertEqual(loaded.evidence(lesson, "independent").attempts, 1)

    def test_backup_recovery_restores_matching_events_and_progress(self):
        lesson = next(item for item in load_course() if item.id == "3.OA.A.1")
        course = CourseProgress()
        form = course.offer(lesson, "independent", now=1000)
        course.record(lesson, "independent", False, Response(), now=1001, instance=form)
        data = new_save()
        data["course"] = course.to_data()
        self.store.write(data)
        course.record(lesson, "independent", True, witness(form.task), now=1002, instance=form)
        data["course"] = course.to_data()
        self.store.write(data)

        self.path.write_text("{broken", encoding="utf-8")
        recovery_store = SaveStore(self.path)
        recovered = recovery_store.load()
        restored = CourseProgress.from_data(recovered["course"])
        self.assertIn("backup", recovery_store.notice)
        self.assertEqual(restored.evidence(lesson, "independent").attempts, 1)
        self.assertEqual(replay_academy_events(restored.events)[(lesson.id, "independent")].attempts, 1)

        restored.record(lesson, "independent", True, witness(form.task), now=1003, instance=form)
        recovered["course"] = restored.to_data()
        recovery_store.write(recovered)
        reloaded = CourseProgress.from_data(SaveStore(self.path).load()["course"])
        self.assertEqual(reloaded.evidence(lesson, "independent").attempts, 2)
        self.assertEqual(replay_academy_events(reloaded.events)[(lesson.id, "independent")].attempts, 2)

    def test_invalid_or_duplicate_academy_events_block_save_loading(self):
        lesson = next(item for item in load_course() if item.id == "3.OA.A.1")
        course = CourseProgress()
        form = course.offer(lesson, "independent", now=1000)
        course.record(lesson, "independent", True, witness(form.task), now=1001, instance=form)
        original = dict(new_save(), course=course.to_data())
        for field, value in (("version", 999), ("event_id", "0" * 64), ("form_attempt", 2),
                             ("source", "story"), ("timestamp", float("nan")), ("timestamp", 1002),
                             ("correct", False), ("response", "altered"), ("family", "other")):
            with self.subTest(field=field):
                data = deepcopy(original)
                data["course"]["events"][0][field] = value
                self.path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(SaveError):
                    SaveStore(self.path).load()
        data = deepcopy(original)
        data["course"]["events"].append(deepcopy(data["course"]["events"][0]))
        self.path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(SaveError):
            SaveStore(self.path).load()

    def test_version_seven_evidence_migrates_without_inventing_fact_identity(self):
        key = skill_key(0, "Add Within 10")
        profile = LearnerProfile()
        observe(profile, key)
        old_learning = profile.to_data()
        del old_learning[key]["recent"][0]["mathematical_key"], old_learning[key]["events"]
        legacy = dict(new_save(), schema_version=7, learning=old_learning)
        self.path.write_text(json.dumps(legacy), encoding="utf-8")
        migrated = self.store.load()
        self.assertEqual(migrated["schema_version"], SCHEMA_VERSION)
        restored = LearnerProfile.from_data(migrated["learning"])
        self.assertEqual(restored.progress(key).recent[0].mathematical_key, "")
        self.store.write(migrated)
        self.assertEqual(LearnerProfile.from_data(SaveStore(self.path).load()["learning"]).progress(key).questions, 1)

    def test_version_eight_migrates_without_inventing_diagnostics(self):
        profile = LearnerProfile()
        observe(profile)
        old = profile.to_data()
        del old[GENERIC]["diagnostics"], old[GENERIC]["events"]
        self.path.write_text(json.dumps(dict(new_save(), schema_version=8, learning=old)), encoding="utf-8")
        migrated = self.store.load()
        self.assertEqual(migrated["schema_version"], SCHEMA_VERSION)
        restored = LearnerProfile.from_data(migrated["learning"])
        self.assertEqual(restored.progress(GENERIC).diagnostics, [])
        self.assertEqual(restored.progress(GENERIC).questions, 1)
        self.store.write(migrated)
        self.assertEqual(SaveStore(self.path).load()["learning"], old)

    def test_version_nine_preserves_story_and_academy_without_inventing_operation_diagnostics(self):
        lesson = next(item for item in load_course() if item.id == "1.NBT.C.4")
        story = LearnerProfile()
        observe(story)
        course = CourseProgress()
        course.record(lesson, "guided", True, Response(), now=1000)
        old = dict(new_save(), schema_version=9, learning=story.to_data(), course=course.to_data())
        self.path.write_text(json.dumps(old), encoding="utf-8")
        migrated = self.store.load()
        self.assertEqual(migrated["schema_version"], SCHEMA_VERSION)
        self.assertEqual(migrated["learning"], old["learning"])
        self.assertEqual(migrated["course"], old["course"])
        self.assertEqual(CourseProgress.from_data(migrated["course"]).diagnostics, {})
        self.store.write(migrated)
        self.assertEqual(SaveStore(self.path).load()["course"], old["course"])

    def test_version_ten_operation_episode_migrates_with_its_existing_evidence(self):
        lesson = next(item for item in load_course() if item.id == "1.NBT.C.4")
        story = LearnerProfile()
        observe(story)
        course = CourseProgress()
        params = next(p for p in parameter_pool(lesson.id) if p[0] == 0 and p[1] >= p[2] > 0)
        instance = build(lesson, "independent", params)
        with patch("course_progress.choose", return_value=instance):
            course.offer(lesson, "independent", now=1000)
        course.record(lesson, "independent", False, Response(entries=[str(params[1] - params[2])]),
                      now=1001, instance=instance)
        old_course = course.to_data()
        del old_course["diagnostics"][lesson.id][0]["pattern"]
        del old_course["diagnostics"][lesson.id][0]["transfers"]
        del old_course["diagnostics"][lesson.id][0]["transfer_guided_at"]
        old = dict(new_save(), schema_version=10, learning=story.to_data(), course=old_course)
        self.path.write_text(json.dumps(old), encoding="utf-8")
        migrated = self.store.load()
        self.assertEqual(migrated["schema_version"], SCHEMA_VERSION)
        self.assertEqual(migrated["learning"], old["learning"])
        restored = CourseProgress.from_data(migrated["course"])
        self.assertEqual(restored.operation_episode(lesson).pattern, "opposite_operation")
        self.assertEqual(restored.to_data(), course.to_data())
        migrated["course"] = restored.to_data()
        self.store.write(migrated)
        self.assertEqual(CourseProgress.from_data(SaveStore(self.path).load()["course"]).to_data(), course.to_data())

    def test_version_eleven_completed_retest_does_not_invent_transfer_evidence(self):
        lesson = next(item for item in load_course() if item.id == "1.NBT.C.4")
        course = CourseProgress()
        params = next(p for p in parameter_pool(lesson.id) if p[0] == 0 and p[1] >= p[2] > 0)
        initial = build(lesson, "independent", params)
        with patch("course_progress.choose", return_value=initial):
            course.offer(lesson, "independent", now=1000)
        course.record(lesson, "independent", False, Response(entries=[str(params[1] - params[2])]),
                      now=1001, instance=initial)
        probe = course.offer(lesson, "independent", now=1002)
        _, a, b = probe.parameters
        course.record(lesson, "independent", False, Response(entries=[str(a - b)]), now=1003, instance=probe)
        course.operation_instruction_viewed(lesson, 1004)
        course.record(lesson, "guided", True, witness(lesson.guided), now=1005)
        retest = course.offer(lesson, "independent", now=1006)
        course.record(lesson, "independent", True, witness(retest.task), now=1007, instance=retest)
        old_course = course.to_data()
        episode = old_course["diagnostics"][lesson.id][0]
        episode["status"] = "retest_correct"
        del episode["transfers"]
        del episode["transfer_guided_at"]
        story = LearnerProfile()
        observe(story)
        old = dict(new_save(), schema_version=11, learning=story.to_data(), course=old_course)
        self.path.write_text(json.dumps(old), encoding="utf-8")
        migrated = self.store.load()
        restored = CourseProgress.from_data(migrated["course"])
        self.assertEqual(migrated["schema_version"], SCHEMA_VERSION)
        self.assertEqual(migrated["learning"], old["learning"])
        self.assertEqual(restored.operation_episode(lesson).status, "retest_correct")
        self.assertEqual(restored.operation_episode(lesson).transfers, [])
        self.assertEqual(restored.to_data()["forms"], old_course["forms"])
        self.assertEqual(restored.to_data()["lessons"], old_course["lessons"])

    def test_corrupted_diagnostic_exposure_history_blocks_save_loading(self):
        profile = LearnerProfile()
        episode = DiagnosticEpisode("probe", "a" * 64, 1000, issued_keys=["b" * 64], active_key="b" * 64)
        profile.progress(ARRAY_SKILL).diagnostics.append(episode)
        valid = dict(new_save(), learning=profile.to_data())
        for field, value in (("active_key", "c" * 64), ("issued_keys", ["b" * 64, "b" * 64]),
                             ("issued_keys", ["a" * 64]), ("trigger_at", float("nan")),
                             ("status", "retest_correct")):
            with self.subTest(field=field, value=value):
                corrupt = deepcopy(valid)
                corrupt["learning"][ARRAY_SKILL]["diagnostics"][0][field] = value
                self.path.write_text(json.dumps(corrupt), encoding="utf-8")
                store = SaveStore(self.path)
                with self.assertRaises(SaveError):
                    store.load()
                self.assertTrue(store.blocked)

    def test_two_loaded_interfaces_cannot_overwrite_each_others_new_evidence(self):
        first = self.store.load()
        other = SaveStore(self.path)
        second = other.load()
        first["stars"] = 5
        self.store.write(first)
        second["stars"] = 9
        with self.assertRaisesRegex(SaveError, "Another instance"):
            other.write(second)
        self.assertEqual(SaveStore(self.path).load()["stars"], 5)
        with self.store._exclusive(), self.assertRaises(SaveError):
            SaveStore(self.path).load()

    def test_version_two_migrates_without_fabricating_marks_and_new_marks_survive_restart(self):
        profile = LearnerProfile()
        for i in range(8):
            observe(profile, now=1000 + i)
        legacy = {"schema_version": 2, "worlds": {"old": {"best": 3, "chapters": 2}},
                  "stars": 36, "learning": profile.to_data()}
        self.path.write_text(json.dumps(legacy), encoding="utf-8")
        migrated = self.store.load()
        self.assertEqual(migrated["schema_version"], SCHEMA_VERSION)
        self.assertEqual(migrated["expeditions"], {"skills": [], "applications": []})
        marks = ExpeditionProgress.from_data(migrated["expeditions"])
        marks.refresh(["3.OA.A.1"])
        migrated["expeditions"] = marks.to_data()
        self.store.write(migrated)
        loaded = SaveStore(self.path).load()
        self.assertEqual(ExpeditionProgress.from_data(loaded["expeditions"]).applications, {"3.OA.A.1"})
        self.assertEqual(loaded["learning"], legacy["learning"])
        self.assertEqual(loaded["worlds"], legacy["worlds"])
        self.assertEqual(loaded["stars"], 36)

    def test_version_four_preserves_rewards_and_evidence_with_conservative_assistance_migration(self):
        lesson = next(item for item in load_course() if item.id == "3.OA.A.1")
        course = CourseProgress()
        course.record(lesson, "independent", True, Response(), now=1000)
        course.record(lesson, "application", True, Response(), assisted=True, now=1001)
        old_course = course.to_data()
        del old_course["events"]
        for record in old_course["lessons"][lesson.id].values():
            del record["last_assisted"]
        old = dict(new_save(), schema_version=4, expeditions={"skills": [GENERIC]}, course=old_course)
        self.path.write_text(json.dumps(old), encoding="utf-8")
        migrated = self.store.load()
        marks = ExpeditionProgress.from_data(migrated["expeditions"])
        restored = CourseProgress.from_data(migrated["course"])
        self.assertEqual(marks.skills, {GENERIC})
        self.assertEqual(marks.count(3), 1)
        self.assertEqual(marks.applications, set())
        self.assertFalse(restored.evidence(lesson, "independent").last_assisted)
        self.assertTrue(restored.evidence(lesson, "application").last_assisted)
        self.assertEqual(restored.evidence(lesson, "application").attempts, 1)
        self.store.write(migrated)
        self.assertEqual(SaveStore(self.path).load(), migrated)

    def test_legacy_migration_keeps_source_evidence_separate_in_objective_view(self):
        lessons = load_course()
        lesson = next(item for item in lessons if item.id == "3.OA.A.1")
        story = LearnerProfile()
        observe(story, GENERIC, correct=False, now=1000)
        learning = story.to_data()
        del learning[GENERIC]["recent"][0]["mathematical_key"]
        course = CourseProgress()
        course.record(lesson, "independent", True, Response(), assisted=True, now=1001)
        legacy_course = course.to_data()
        del legacy_course["events"]
        for record in legacy_course["lessons"][lesson.id].values():
            del record["last_assisted"]
        legacy = dict(new_save(), schema_version=4, learning=learning, course=legacy_course,
                      expeditions={"skills": []})
        self.path.write_text(json.dumps(legacy), encoding="utf-8")
        migrated = self.store.load()
        engine = LearnerIntelligence(LearnerProfile.from_data(migrated["learning"]),
                                     CourseProgress.from_data(migrated["course"]), lessons)
        evidence = engine.evidence_for_objective(lesson.id)
        self.assertEqual(len(evidence.story), 1)
        self.assertEqual(evidence.story[0].evidence.mathematical_key, "")
        self.assertFalse(evidence.story[0].evidence.responses[0].correct)
        self.assertEqual(len(evidence.academy), 1)
        self.assertTrue(evidence.academy[0].evidence.last_assisted)
        self.assertIsNone(evidence.academy[0].latest_form)
        self.assertEqual(evidence.academy[0].evidence.fresh_first_attempts, 0)
        self.store.write(migrated)
        reloaded = SaveStore(self.path).load()
        self.assertEqual(reloaded["learning"], migrated["learning"])
        self.assertEqual(reloaded["course"], migrated["course"])

    def test_invalid_or_missing_current_expedition_progress_blocks_overwrite(self):
        key = GENERIC
        for expeditions in (None, {"skills": ["unknown"]}, {"skills": [key, key]}):
            with self.subTest(expeditions=expeditions):
                data = new_save()
                data["expeditions"] = expeditions
                self.path.write_text(json.dumps(data), encoding="utf-8")
                store = SaveStore(self.path)
                with self.assertRaises(SaveError):
                    store.load()
                with self.assertRaises(SaveError):
                    store.write(new_save())
        data = new_save()
        del data["expeditions"]
        self.path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(SaveError):
            SaveStore(self.path).load()

    def test_failed_atomic_replace_preserves_primary_backup_and_cleans_temp_files(self):
        data = new_save()
        self.store.write(data)
        before = self.path.read_bytes()
        real_replace = os.replace

        def fail_primary(source, target):
            if Path(target) == self.path:
                raise PermissionError("test: primary file is locked")
            real_replace(source, target)

        data["stars"] = 10
        with patch("storage.os.replace", side_effect=fail_primary):
            with self.assertRaisesRegex(SaveError, "locked"):
                self.store.write(data)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.store.backup.read_bytes(), before)
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])
        self.store.write(data)
        self.assertEqual(SaveStore(self.path).load()["stars"], 10)

    def test_corrupt_primary_recovers_last_good_backup_without_overwriting_it_with_corruption(self):
        data = new_save()
        self.store.write(data)
        data["stars"] = 10
        self.store.write(data)
        self.path.write_text("{broken", encoding="utf-8")
        recovered = SaveStore(self.path)
        restored = recovered.load()
        self.assertEqual(restored["stars"], 0)
        self.assertIn("backup", recovered.notice)
        recovered.write(restored)
        self.assertEqual(SaveStore(self.path).load()["stars"], 0)
        self.assertEqual(json.loads(recovered.backup.read_text(encoding="utf-8"))["stars"], 0)

    def test_unrecoverable_or_future_saves_are_not_overwritten(self):
        for raw in ('[]', '{"stars": -1}', '{"schema_version": 999}'):
            with self.subTest(raw=raw):
                self.path.write_text(raw, encoding="utf-8")
                store = SaveStore(self.path)
                with self.assertRaises(SaveError):
                    store.load()
                with self.assertRaises(SaveError):
                    store.write(new_save())
                self.assertEqual(self.path.read_text(encoding="utf-8"), raw)

    def test_future_save_is_not_downgraded_to_older_backup(self):
        self.store.backup.write_text(json.dumps(new_save()), encoding="utf-8")
        self.path.write_text('{"schema_version": 999}', encoding="utf-8")
        with self.assertRaises(SaveVersionError):
            self.store.load()
        self.assertTrue(self.store.blocked)


if __name__ == "__main__":
    unittest.main()
