import json
import os
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from learning import LearnerProfile, skill_key
from expeditions import ExpeditionProgress
from course_progress import CourseProgress
from curriculum.course import Response, load_course
from diagnostics import ARRAY_SKILL, DiagnosticEpisode
from learner_intelligence import LearnerIntelligence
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

    def test_version_seven_evidence_migrates_without_inventing_fact_identity(self):
        key = skill_key(0, "Add Within 10")
        profile = LearnerProfile()
        observe(profile, key)
        old_learning = profile.to_data()
        del old_learning[key]["recent"][0]["mathematical_key"]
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
        del old[GENERIC]["diagnostics"]
        self.path.write_text(json.dumps(dict(new_save(), schema_version=8, learning=old)), encoding="utf-8")
        migrated = self.store.load()
        self.assertEqual(migrated["schema_version"], SCHEMA_VERSION)
        restored = LearnerProfile.from_data(migrated["learning"])
        self.assertEqual(restored.progress(GENERIC).diagnostics, [])
        self.assertEqual(restored.progress(GENERIC).questions, 1)
        self.store.write(migrated)
        self.assertEqual(SaveStore(self.path).load()["learning"], old)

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
