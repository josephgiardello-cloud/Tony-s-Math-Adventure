import unittest

import math_adventure as ma
from expeditions import LOCATIONS, LOCATION_BY_KEY, ExpeditionProgress
from curriculum.standards import LEAF_STANDARDS
from learning import CATALOG, skill_key


class ExpeditionProgressTests(unittest.TestCase):
    def test_distinct_qualified_targets_unlock_exact_thresholds_and_cannot_be_farmed(self):
        progress = ExpeditionProgress()
        keys = [leaf.id for leaf in LEAF_STANDARDS if leaf.grade == 3][:3]
        for tier, key in enumerate(keys, 1):
            self.assertEqual(progress.refresh([key]), (LOCATION_BY_KEY[f"3:{tier}"],))
            self.assertEqual(progress.count(3), tier)
            self.assertEqual(sum(progress.unlocked(loc) for loc in LOCATIONS), tier)
            self.assertEqual(progress.refresh([key, key]), ())
        self.assertEqual(ExpeditionProgress.from_data(progress.to_data()).applications, set(keys))
        self.assertEqual(progress.count(2), 0)

    def test_grandfathered_rewards_survive_and_their_standard_cannot_be_counted_twice(self):
        key = skill_key(3, ma.GRADE_SKILLS[3][0])
        progress = ExpeditionProgress({key})
        matching = [leaf.id for leaf in LEAF_STANDARDS
                    if leaf.id == CATALOG[key].standard or leaf.parent == CATALOG[key].standard]
        self.assertTrue(matching)
        self.assertEqual(progress.refresh(matching), ())
        self.assertEqual(progress.count(3), 1)
        other = next(leaf.id for leaf in LEAF_STANDARDS if leaf.grade == 3 and leaf.id not in matching)
        self.assertEqual(progress.refresh([other]), (LOCATION_BY_KEY["3:2"],))
        self.assertEqual(progress.refresh([]), ())
        self.assertEqual(progress.count(3), 2)
        self.assertTrue(progress.unlocked(LOCATION_BY_KEY["3:1"]))

    def test_empty_refresh_does_not_invent_profile_entries_and_invalid_marks_are_rejected(self):
        progress = ExpeditionProgress()
        self.assertEqual(progress.refresh([]), ())
        with self.assertRaises(ValueError):
            progress.refresh(["3.OA.A.1", "unknown"])
        self.assertEqual(progress.applications, set())
        key = next(iter(CATALOG))
        for data in (None, {}, {"skills": "all"}, {"skills": [1]}, {"skills": ["unknown"]},
                     {"skills": [key, key]}, {"skills": [], "extra": True},
                     {"skills": [], "applications": ["unknown"]},
                     {"skills": [], "applications": ["3.OA.A.1", "3.OA.A.1"]}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                ExpeditionProgress.from_data(data)


class ExpeditionStoryTests(unittest.TestCase):
    def test_every_location_has_a_distinct_ten_step_story_without_changing_the_base_world(self):
        self.assertEqual(len(LOCATIONS), 27)
        self.assertEqual(len({loc.collectible for loc in LOCATIONS}), 27)
        for location in LOCATIONS:
            with self.subTest(location=location.key):
                base = dict(ma.WORLDS[location.grade])
                self.assertEqual(len(location.beats), ma.QUESTIONS_PER_EXPEDITION)
                self.assertLessEqual(len(location.intro), 160)
                self.assertLessEqual(len(location.finale), 160)
                self.assertTrue(all(0 < len(beat) <= 120 for beat in location.beats))
                session = ma.MathSession(grade=location.grade, seed=5, location_id=location.key)
                self.assertEqual(session.title, location.name)
                self.assertEqual(session.story_line, location.intro)
                self.assertEqual(session.world["id"], base["id"])
                for index, beat in enumerate(location.beats):
                    self.assertEqual(session.submit(session.question.answer), "correct")
                    self.assertEqual(session.story_line, beat)
                    self.assertEqual(session.chapter_complete, index == 9)
                    if not session.chapter_complete:
                        session.next_question()
                self.assertEqual(session.world["finale"], location.finale)
                self.assertEqual(session.chapter_rating, 3)
                self.assertEqual(ma.WORLDS[location.grade], base)
                session.set_grade((location.grade + 1) % 9)
                self.assertIsNone(session.location)
                self.assertEqual(session.chapter_length, ma.QUESTIONS_PER_CHAPTER)
                self.assertEqual(session.title, ma.WORLDS[session.grade]["name"])
        for grade in range(9):
            self.assertEqual([loc.required for loc in LOCATIONS if loc.grade == grade], [1, 2, 3])

    def test_unknown_or_wrong_grade_location_is_rejected(self):
        for key in ("missing", "1:1"):
            with self.assertRaises(ValueError):
                ma.MathSession(grade=0, seed=2, location_id=key)

    def test_rating_scales_with_the_selected_story_length(self):
        for location, three_star, two_star in ((None, 15, 9), ("0:1", 25, 15)):
            session = ma.MathSession(grade=0, seed=2, location_id=location)
            for stars, rating in ((three_star, 3), (three_star - 1, 2),
                                  (two_star, 2), (two_star - 1, 1)):
                with self.subTest(location=location, stars=stars):
                    session.chapter_stars = stars
                    self.assertEqual(session.chapter_rating, rating)


if __name__ == "__main__":
    unittest.main()
