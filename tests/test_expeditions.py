import unittest
from unittest.mock import patch

import math_adventure as ma
from expeditions import LOCATIONS, LOCATION_BY_KEY, ExpeditionProgress
from learning import CATALOG, LearnerProfile, Selection, skill_key
from test_learning import observe


def demonstrate(learner, key):
    for i in range(16 if CATALOG[key].max_difficulty == 3 else 8):
        observe(learner, key, now=1000 + i)


class ExpeditionProgressTests(unittest.TestCase):
    def test_distinct_earned_skills_unlock_exact_thresholds_and_cannot_be_farmed(self):
        learner, progress = LearnerProfile(), ExpeditionProgress()
        keys = [skill_key(3, name) for name in ma.GRADE_SKILLS[3][:3]]
        for tier, key in enumerate(keys, 1):
            demonstrate(learner, key)
            self.assertEqual(progress.refresh(learner), (LOCATION_BY_KEY[f"3:{tier}"],))
            self.assertEqual(progress.count(3), tier)
            self.assertEqual(sum(progress.unlocked(loc) for loc in LOCATIONS), tier)
            for _ in range(3):
                observe(learner, key)
            self.assertEqual(progress.refresh(learner), ())
        self.assertEqual(ExpeditionProgress.from_data(progress.to_data()).skills, set(keys))
        self.assertEqual(progress.count(2), 0)

    def test_marks_are_cumulative_and_survive_later_support_needs(self):
        learner, progress = LearnerProfile(), ExpeditionProgress()
        first, second = (skill_key(3, name) for name in ma.GRADE_SKILLS[3][:2])
        demonstrate(learner, first)
        progress.refresh(learner)
        for _ in range(2):
            observe(learner, first, correct=False)
        self.assertFalse(learner.progress(first).demonstrated(CATALOG[first]))
        demonstrate(learner, second)
        self.assertEqual(progress.refresh(learner), (LOCATION_BY_KEY["3:2"],))
        self.assertEqual(progress.count(3), 2)
        self.assertTrue(progress.unlocked(LOCATION_BY_KEY["3:1"]))

    def test_assistance_retries_and_chapter_completion_do_not_create_skill_marks(self):
        learner, progress = LearnerProfile(), ExpeditionProgress()
        key = skill_key(3, ma.GRADE_SKILLS[3][0])
        for _ in range(12):
            observe(learner, key, assisted=True)
        self.assertEqual(progress.refresh(learner), ())
        learner = LearnerProfile()
        with patch.object(LearnerProfile, "select", return_value=Selection(CATALOG[key], "Practice")):
            session = ma.MathSession(grade=3, seed=2, learner=learner)
            for _ in range(8):
                q = session.question
                wrong = next(choice for choice in q.choices if not ma.answers_match(choice, q.answer))
                session.submit(wrong)
                session.submit(q.answer)
                if session.chapter_complete:
                    session.start_next_chapter()
                else:
                    session.next_question()
        self.assertEqual(session.total_stars, 8)
        self.assertEqual(progress.refresh(learner), ())
        session = ma.MathSession(grade=3, seed=5)
        for _ in range(ma.QUESTIONS_PER_CHAPTER):
            session.submit(session.question.answer)
            if not session.chapter_complete:
                session.next_question()
        self.assertTrue(session.chapter_complete)
        self.assertEqual(progress.refresh(session.learner), ())

    def test_multi_level_skills_need_evidence_at_the_highest_authored_level(self):
        learner, progress = LearnerProfile(), ExpeditionProgress()
        key = skill_key(0, "Add Within 10")
        for i in range(12):
            observe(learner, key, now=1000 + i)
        self.assertEqual(learner.progress(key).level, 3)
        self.assertEqual(progress.refresh(learner), ())
        for i in range(4):
            observe(learner, key, now=1020 + i)
        self.assertEqual(progress.refresh(learner), (LOCATION_BY_KEY["0:1"],))
        self.assertEqual(progress.count(1), 0)

    def test_empty_refresh_does_not_invent_profile_entries_and_invalid_marks_are_rejected(self):
        learner, progress = LearnerProfile(), ExpeditionProgress()
        self.assertEqual(progress.refresh(learner), ())
        self.assertEqual(learner.skills, {})
        key = next(iter(CATALOG))
        for data in (None, {}, {"skills": "all"}, {"skills": [1]}, {"skills": ["unknown"]},
                     {"skills": [key, key]}, {"skills": [], "extra": True}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                ExpeditionProgress.from_data(data)


class ExpeditionStoryTests(unittest.TestCase):
    def test_every_location_has_a_distinct_six_step_story_without_changing_the_base_world(self):
        self.assertEqual(len(LOCATIONS), 27)
        self.assertEqual(len({loc.collectible for loc in LOCATIONS}), 27)
        for location in LOCATIONS:
            with self.subTest(location=location.key):
                base = dict(ma.WORLDS[location.grade])
                self.assertEqual(len(location.beats), ma.QUESTIONS_PER_CHAPTER)
                self.assertLessEqual(len(location.intro), 160)
                self.assertLessEqual(len(location.finale), 160)
                self.assertTrue(all(0 < len(beat) <= 120 for beat in location.beats))
                session = ma.MathSession(grade=location.grade, seed=5, location_id=location.key)
                self.assertEqual(session.title, location.name)
                self.assertEqual(session.story_line, location.intro)
                self.assertEqual(session.world["id"], base["id"])
                for beat in location.beats:
                    self.assertEqual(session.submit(session.question.answer), "correct")
                    self.assertEqual(session.story_line, beat)
                    if not session.chapter_complete:
                        session.next_question()
                self.assertEqual(session.world["finale"], location.finale)
                self.assertEqual(ma.WORLDS[location.grade], base)
                session.set_grade((location.grade + 1) % 9)
                self.assertIsNone(session.location)
                self.assertEqual(session.title, ma.WORLDS[session.grade]["name"])
        for grade in range(9):
            self.assertEqual([loc.required for loc in LOCATIONS if loc.grade == grade], [1, 2, 3])

    def test_unknown_or_wrong_grade_location_is_rejected(self):
        for key in ("missing", "1:1"):
            with self.assertRaises(ValueError):
                ma.MathSession(grade=0, seed=2, location_id=key)


if __name__ == "__main__":
    unittest.main()
