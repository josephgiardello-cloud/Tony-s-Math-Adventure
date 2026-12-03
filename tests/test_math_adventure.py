import os
import random
import re
import sys
import unittest
from fractions import Fraction
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import math_adventure as ma
from curriculum import CURRICULUM
from curriculum.core import VISUAL_KINDS, choice_key, numeric_value

GRADE_PREFIXES = ("K.", "1.", "2.", "3.", "4.", "5.", "6.", "7.", "8.")
REQUIRED_CLUSTERS = (
    "CC.A CC.B CC.C OA.A NBT.A MD.A MD.B G.A G.B",
    "OA.A OA.B OA.C OA.D NBT.A NBT.B NBT.C MD.A MD.B MD.C G.A",
    "OA.A OA.B OA.C NBT.A NBT.B MD.A MD.B MD.C MD.D G.A",
    "OA.A OA.B OA.C OA.D NBT.A NF.A MD.A MD.B MD.C MD.D G.A",
    "OA.A OA.B OA.C NBT.A NBT.B NF.A NF.B NF.C MD.A MD.B MD.C G.A",
    "OA.A OA.B NBT.A NBT.B NF.A NF.B MD.A MD.B MD.C G.A G.B",
    "RP.A NS.A NS.B NS.C EE.A EE.B EE.C G.A SP.A SP.B",
    "RP.A NS.A EE.A EE.B G.A G.B SP.A SP.B SP.C",
    "NS.A EE.A EE.B EE.C F.A F.B G.A G.B G.C SP.A",
)
MAX_CHOICE = (100, 120, 1000, 1000, 1_000_000)
SEEDS = 40


def wrong_choice(session):
    return next(c for c in session.question.choices if not ma.answers_match(c, session.question.answer))


class IdentityTests(unittest.TestCase):
    def test_shared_universe_ids_are_stable(self):
        self.assertEqual(ma.UNIVERSE_ID, "tony-adventure-universe")
        self.assertEqual(ma.GAME_ID, "math-adventure")


class WorldContentTests(unittest.TestCase):
    def test_one_world_per_grade_with_full_story(self):
        self.assertEqual(len(ma.WORLDS), 9)
        self.assertEqual(len({w["id"] for w in ma.WORLDS}), 9)
        for grade, world in enumerate(ma.WORLDS):
            self.assertEqual(world["grade"], grade)
            self.assertIs(ma.world_for_grade(grade), world)
            self.assertEqual(len(world["beats"]), ma.QUESTIONS_PER_CHAPTER)
            for key in ("name", "companion", "intro", "finale"):
                self.assertTrue(world[key], f"{world['id']} missing {key}")
            self.assertTrue(world["cheers"] and world["encourages"])

    def test_world_for_grade_rejects_out_of_range(self):
        for grade in (-1, 9):
            with self.assertRaises(ValueError):
                ma.world_for_grade(grade)

    def test_each_grade_has_its_own_skill_track(self):
        self.assertEqual(len(ma.GRADE_SKILLS), 9)
        self.assertEqual(len(set(ma.GRADE_SKILLS)), 9)


class CurriculumStandardsTests(unittest.TestCase):
    def test_every_grade_covers_all_common_core_clusters(self):
        for grade, skills in enumerate(CURRICULUM):
            covered = {".".join(s.standard.split(".")[1:3]) for s in skills}
            for cluster in REQUIRED_CLUSTERS[grade].split():
                self.assertIn(cluster, covered, f"{GRADE_PREFIXES[grade]}{cluster} has no skill")

    def test_skills_are_tagged_with_their_own_grade(self):
        for grade, skills in enumerate(CURRICULUM):
            names = [s.name for s in skills]
            self.assertEqual(len(names), len(set(names)), f"duplicate skill names in grade {grade}")
            for s in skills:
                self.assertTrue(s.standard.startswith(GRADE_PREFIXES[grade]), s)
                self.assertLessEqual(len(s.name), 28, s.name)
            self.assertEqual(ma.GRADE_STANDARDS[grade][names[0]], skills[0].standard)

    def test_kindergarten_classifies_both_plane_and_solid_shapes(self):
        examples = {}
        solids = {"cube", "sphere", "cone", "cylinder"}
        for seed in range(100):
            question = ma.generate_question(0, random.Random(seed), skill="Flat or Solid")
            kind, shape = question.visual
            expected = "solid" if shape in solids else "flat"
            self.assertEqual(question.answer, expected)
            self.assertEqual(kind, "solid" if shape in solids else "shape")
            examples[shape] = question.answer
        self.assertEqual(set(examples.values()), {"flat", "solid"})
        self.assertEqual(set(examples), solids | {"circle", "triangle", "square", "rectangle", "hexagon"})

    def test_grade_two_parity_practice_uses_groups_within_twenty(self):
        seen = set()
        for seed in range(300):
            question = ma.generate_question(2, random.Random(seed), skill="Odd and Even")
            kind, item, count = question.visual
            self.assertEqual((kind, item), ("count", "apple"))
            self.assertIn(count, range(1, 21))
            self.assertEqual(question.answer, "odd" if count % 2 else "even")
            self.assertIn(f"{count // 2} pair", question.explanation)
            self.assertIn("one is left" if count % 2 else "none is left", question.explanation)
            seen.add(count)
        self.assertEqual(seen, set(range(1, 21)))

    def test_grade_two_ten_hundred_changes_cover_boundary_and_regrouping(self):
        for start in (100, 101, 109, 190, 199, 200, 899, 900):
            for change in (10, 100):
                for direction in ("more", "less"):
                    with self.subTest(start=start, change=change, direction=direction):
                        rng = random.Random(3)
                        with patch.object(rng, "randint", return_value=start) as randint, \
                             patch.object(rng, "choice", side_effect=[change, direction]):
                            question = ma.generate_question(2, rng, "Ten or Hundred Change")
                        randint.assert_called_once_with(100, 900)
                        answer = start + (change if direction == "more" else -change)
                        self.assertEqual(question.answer, str(answer))
                        self.assertEqual(sum(ma.answers_match(c, question.answer) for c in question.choices), 1)
                        self.assertEqual(len(set(question.choices)), 4)
                        self.assertNotIn("Change only the chosen place", question.hint)
                        if change == 10 and start // 100 != answer // 100:
                            self.assertIn("ten tens", question.explanation.lower())
                            self.assertIn("hundred", question.hint)
                        if change == 100:
                            self.assertIn("tens and ones stay the same", question.hint)

    def test_grade_five_place_values_vary_and_are_mathematically_correct(self):
        units = {"thousands": 1000, "hundreds": 100, "tens": 10, "ones": 1,
                 "tenths": Fraction(1, 10), "hundredths": Fraction(1, 100),
                 "thousandths": Fraction(1, 1000)}
        seen_places, seen_digits, answers = set(), set(), set()
        for seed in range(300):
            question = ma.generate_question(5, random.Random(seed), skill="Place Value Decimals")
            match = re.fullmatch(r"What is the value of the (\w+) digit in (\d+\.\d{3})\?", question.prompt)
            if match is None:
                self.fail(question.prompt)
            place, text = match.groups()
            unit = units[place]
            digit = int(Fraction(text) / unit) % 10
            self.assertEqual(Fraction(question.answer), digit * unit)
            seen_places.add(place)
            seen_digits.add(digit)
            answers.add(question.answer)
        self.assertEqual(seen_places, set(units))
        self.assertEqual(seen_digits, set(range(10)))
        self.assertGreater(len(answers), 30)


class QuestionGenerationTests(unittest.TestCase):
    def test_every_skill_gives_four_unique_choices_with_one_correct(self):
        for grade, skills in enumerate(ma.GRADE_SKILLS):
            for skill in skills:
                for seed in range(SEEDS):
                    q = ma.generate_question(grade, random.Random(seed), skill=skill)
                    label = f"grade {grade} {skill} seed {seed}"
                    self.assertEqual(q.skill, skill, label)
                    self.assertEqual(q.world_id, ma.WORLDS[grade]["id"], label)
                    self.assertEqual(len(q.choices), ma.CHOICE_COUNT, label)
                    self.assertEqual(len({choice_key(c) for c in q.choices}), ma.CHOICE_COUNT, label)
                    matches = [c for c in q.choices if ma.answers_match(c, q.answer)]
                    self.assertEqual(len(matches), 1, label)
                    self.assertTrue(q.prompt and q.explanation and q.hint and q.standard, label)

    def test_question_text_limits_and_known_visuals(self):
        for grade, skills in enumerate(ma.GRADE_SKILLS):
            for skill in skills:
                for seed in range(SEEDS):
                    q = ma.generate_question(grade, random.Random(seed), skill=skill)
                    label = f"grade {grade} {skill} seed {seed}"
                    self.assertLessEqual(len(q.prompt), 150, label)
                    self.assertLessEqual(len(q.explanation), 110, label)
                    self.assertLessEqual(len(q.hint), 90, label)
                    if q.visual:
                        self.assertIn(q.visual[0], VISUAL_KINDS, label)

    def test_choices_follow_grade_level_rules(self):
        for grade, skills in enumerate(ma.GRADE_SKILLS):
            for skill in skills:
                for seed in range(SEEDS):
                    q = ma.generate_question(grade, random.Random(seed), skill=skill)
                    label = f"grade {grade} {skill} seed {seed}"
                    if grade < 3:
                        self.assertNotIn("/", q.prompt, label)
                    for choice in q.choices:
                        value = numeric_value(choice)
                        if grade < 6:
                            self.assertFalse(choice.lstrip().startswith(("-", "−")), f"{label}: {choice}")
                        if grade < 3:
                            self.assertNotIn("/", choice, f"{label}: {choice}")
                        if grade < 4 and "$" not in choice:
                            self.assertNotIn(".", choice, f"{label}: {choice}")
                        if grade < len(MAX_CHOICE) and value is not None:
                            self.assertLessEqual(abs(value), MAX_CHOICE[grade], f"{label}: {choice}")

    def test_successful_new_learner_explores_unpractised_skills(self):
        s = ma.MathSession(grade=3, seed=9)
        skills = ma.GRADE_SKILLS[3]
        seen = []
        for _ in range(len(skills)):
            seen.append(s.question.skill)
            s.submit(s.question.answer)
            if s.chapter_complete:
                s.start_next_chapter()
            else:
                s.next_question()
        self.assertEqual(sorted(seen), sorted(skills))

    def test_same_seed_gives_same_question(self):
        a = ma.generate_question(5, random.Random(42))
        b = ma.generate_question(5, random.Random(42))
        self.assertEqual(a, b)

    def test_nonlinear_question_keeps_distinct_linear_distractors_when_random_one_matches_a_fixed_one(self):
        question = ma.generate_question(8, random.Random(477), "Linear Vs Nonlinear")
        self.assertIn(question.answer, ("y = x²", "y = 1/x", "y = √x"))
        self.assertEqual(len(set(question.choices)), 4)
        self.assertEqual(sum(ma.answers_match(c, question.answer) for c in question.choices), 1)

    def test_invalid_grade_or_skill_raises(self):
        with self.assertRaises(ValueError):
            ma.generate_question(9)
        with self.assertRaises(ValueError):
            ma.generate_question(0, skill="Calculus")


class AnswerMatchingTests(unittest.TestCase):
    def test_equivalent_forms_match(self):
        self.assertTrue(ma.answers_match("2/4", "1/2"))
        self.assertTrue(ma.answers_match("0.50", "1/2"))
        self.assertTrue(ma.answers_match("−3", "-3"))
        self.assertTrue(ma.answers_match("$1.25", "1.25"))
        self.assertTrue(ma.answers_match("75¢", "75"))
        self.assertTrue(ma.answers_match("16π", "16pi"))
        self.assertTrue(ma.answers_match(" Circle ", "circle"))

    def test_different_answers_do_not_match(self):
        self.assertFalse(ma.answers_match("1/3", "1/2"))
        self.assertFalse(ma.answers_match("16π", "8π"))
        self.assertFalse(ma.answers_match("(1, 23)", "(12, 3)"))
        self.assertFalse(ma.answers_match("2 1/3", "21/3"))

    def test_mixed_numbers_and_thousands_separators(self):
        self.assertTrue(ma.answers_match("2 1/3", "7/3"))
        self.assertTrue(ma.answers_match("12,500", "12500"))


class SessionTests(unittest.TestCase):
    def test_station_route_changes_cargo_only_after_correct_answers(self):
        route_keys = {}
        for route, first, second, cargoes, deliveries in (
                ("bakery", "bakery", "library", (44, 25, 38, 20, 30, 0), (19, 18)),
                ("library", "library", "bakery", (44, 26, 39, 20, 30, 0), (18, 19))):
            with self.subTest(route=route):
                s = ma.MathSession(grade=2, seed=3, mission_route=route)
                self.assertIn(f"{first} first", s.story_line)
                self.assertFalse(s.retention_question)
                wrong = [c for c in s.question.choices if not ma.answers_match(c, s.question.answer)]
                self.assertEqual(s.submit(wrong[0]), "retry")
                self.assertEqual(s.submit(wrong[1]), "reveal")
                self.assertEqual((s.mission.cargo, s.story_progress), (28, 0))
                original_key = s.question.mathematical_key
                s.next_question()
                self.assertEqual(s.question.mathematical_key, original_key)
                self.assertTrue(s.assisted)
                route_keys[route] = []
                for index, cargo in enumerate(cargoes):
                    route_keys[route].append(s.question.mathematical_key)
                    if index in (1, 3):
                        stop, amount = (first, deliveries[0]) if index == 1 else (second, deliveries[1])
                        self.assertIn(f"Deliver {amount} to the {stop}", s.question.prompt)
                        self.assertEqual(int(s.question.answer), cargo)
                    self.assertEqual(s.submit(s.question.answer), "correct")
                    self.assertEqual((s.mission.cargo, s.story_progress), (cargo, index + 1))
                    if index == 0:
                        self.assertEqual((s.last_stars, s.chapter_first_try), (ma.STARS_SECOND_TRY, 0))
                    if index == 1:
                        self.assertIn(f"{first} receives {deliveries[0]}", s.story_line)
                    if index == 3:
                        self.assertIn(f"{second} receives {deliveries[1]}", s.story_line)
                    if index < 5:
                        s.next_question()
                self.assertTrue(s.chapter_complete)
                self.assertEqual((s.chapter_first_try, s.chapter_stars), (5, 5 * ma.STARS_FIRST_TRY + ma.STARS_SECOND_TRY))
                progress = s.learner.progress("2:One-Step Word Problems")
                self.assertEqual((progress.questions, progress.first_correct, progress.independent_correct), (7, 6, 5))
                self.assertTrue(progress.recent[1].assisted)
                self.assertFalse(any(item.retention for item in progress.recent))
                s.start_next_chapter()
                self.assertEqual((s.mission.cargo, s.story_progress), (28, 0))
        for index in (0, 4, 5):
            self.assertEqual(route_keys["bakery"][index], route_keys["library"][index])
        for index in (1, 2, 3):
            self.assertNotEqual(route_keys["bakery"][index], route_keys["library"][index])

    def test_station_mission_rejects_invalid_routes_and_other_grades(self):
        for kwargs in ({"grade": 2, "mission_route": "unknown"},
                       {"grade": 1, "mission_route": "bakery"},
                       {"grade": 2, "mission_route": "bakery", "location_id": "2:1"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                ma.MathSession(**kwargs)

    def test_station_load_choices_change_cargo_and_survive_checkpoints(self):
        for route, load, cargoes in (
                ("bakery", 12, (40, 21, 34, 16, 30, 0)),
                ("library", 12, (40, 22, 35, 16, 30, 0)),
                ("bakery", 16, (44, 25, 38, 20, 30, 0)),
                ("library", 16, (44, 26, 39, 20, 30, 0))):
            with self.subTest(route=route, load=load):
                s = ma.MathSession(grade=2, seed=3, mission_route=route, mission_load=load)
                self.assertEqual(s.question.answer, str(28 + load))
                for index, cargo in enumerate(cargoes):
                    wrong = wrong_choice(s)
                    self.assertEqual(s.submit(wrong), "retry")
                    checkpoint = s.station_checkpoint()
                    s = ma.MathSession.resume_station(checkpoint, s.learner)
                    self.assertEqual(s.mission.initial_load, load)
                    if index == 4:
                        self.assertEqual(int(s.question.answer), 14 if load == 12 else 10)
                    self.assertEqual(s.submit(s.question.answer), "correct")
                    self.assertEqual(s.mission.cargo, cargo)
                    s = ma.MathSession.resume_station(s.station_checkpoint(), s.learner) if index < 5 else s
                    if index < 5:
                        s.next_question()
                self.assertTrue(s.chapter_complete)
                s.start_next_chapter()
                self.assertEqual(s.mission.initial_load, load)

    def test_station_load_rejects_invalid_values_and_legacy_checkpoint_defaults(self):
        for load in (True, False, 13, 0, "12", 12.0, None):
            with self.subTest(load=load), self.assertRaises(ValueError):
                ma.MathSession(grade=2, mission_route="bakery", mission_load=load)
        s = ma.MathSession(grade=2, seed=3, mission_route="bakery")
        for solved in (False, True):
            if solved:
                s.submit(s.question.answer)
            old = s.station_checkpoint()
            old["version"] = 1
            del old["initial_load"]
            restored = ma.MathSession.resume_station(old, s.learner)
            self.assertEqual(restored.mission.initial_load, 16)
            self.assertEqual(restored.mission.cargo, 44 if solved else 28)
            self.assertEqual(restored.solved, solved)

    def test_station_hint_without_reveal_keeps_first_try_star_rules(self):
        s = ma.MathSession(grade=2, seed=3, mission_route="bakery")
        s.use_hint(kind="hint_requested")
        self.assertEqual(s.submit(s.question.answer), "correct")
        self.assertEqual((s.last_stars, s.chapter_first_try), (ma.STARS_FIRST_TRY, 1))
        self.assertTrue(s.learner.progress("2:One-Step Word Problems").recent[-1].assisted)

    def test_station_checkpoint_preserves_partial_attempt_and_solved_step(self):
        s = ma.MathSession(grade=2, seed=3, mission_route="library")
        s.use_hint(kind="hint_requested")
        wrong = next(choice for choice in s.question.choices if not ma.answers_match(choice, s.question.answer))
        self.assertEqual(s.submit(wrong), "retry")
        original_id = s.question_id
        activities = len(s.learner.progress("2:One-Step Word Problems").activities)
        restored = ma.MathSession.resume_station(s.station_checkpoint(), s.learner)
        self.assertEqual((restored.question_id, restored.mission.cargo, restored.tries_left),
                         (original_id, 28, 1))
        self.assertTrue(restored.assisted)
        self.assertIn(wrong, restored.wrong_choices)
        self.assertEqual(len(restored.learner.progress("2:One-Step Word Problems").activities), activities)
        self.assertEqual(restored.submit(restored.question.answer), "correct")
        self.assertEqual((restored.mission.cargo, restored.last_stars), (44, ma.STARS_SECOND_TRY))
        solved = ma.MathSession.resume_station(restored.station_checkpoint(), restored.learner)
        self.assertTrue(solved.solved)
        self.assertEqual(solved.submit(solved.question.answer), "ignored")
        solved.next_question()
        self.assertIn("Deliver 18 to the library", solved.question.prompt)
        self.assertEqual(solved.mission.cargo, 44)

    def test_station_checkpoint_restores_revealed_step_as_assisted(self):
        s = ma.MathSession(grade=2, seed=3, mission_route="bakery", mission_load=12)
        wrong = [choice for choice in s.question.choices if not ma.answers_match(choice, s.question.answer)]
        for choice in wrong[:2]:
            s.submit(choice)
        restored = ma.MathSession.resume_station(s.station_checkpoint(), s.learner)
        self.assertTrue(restored.revealed)
        self.assertEqual(restored.mission.cargo, 28)
        restored.next_question()
        self.assertTrue(restored.assisted and restored.mission_answer_exposed)
        self.assertEqual(restored.submit(restored.question.answer), "correct")
        self.assertEqual((restored.last_stars, restored.chapter_first_try), (ma.STARS_SECOND_TRY, 0))

    def test_station_old_retry_does_not_invent_first_attempt_evidence(self):
        from learning import HISTORY_LIMIT, RECENT_LIMIT

        for intervening in (RECENT_LIMIT, RECENT_LIMIT + HISTORY_LIMIT):
            for reveal in (False, True):
                with self.subTest(intervening=intervening, reveal=reveal):
                    session = ma.MathSession(grade=2, seed=3, mission_route="bakery")
                    question = session.question
                    wrong = [c for c in question.choices if not ma.answers_match(c, question.answer)]
                    session.submit(wrong[0])
                    checkpoint = session.station_checkpoint()
                    key = ma.skill_key(2, question.skill)
                    for index in range(intervening):
                        session.learner.record(
                            key, f"intervening-{index}", timestamp=1000 + index,
                            prompt=question.prompt, solution=question.answer, explanation=question.explanation,
                            difficulty=question.difficulty, representation=question.representation,
                            structure=question.structure, fingerprint=question.fingerprint,
                            mathematical_key=question.mathematical_key, assisted=True, retention=False,
                            answer=question.answer, correct=True, seconds=1, finished=True)
                    progress = session.learner.progress(key)
                    self.assertEqual(any(e.question_id == session.question_id for e in progress.history),
                                     intervening == RECENT_LIMIT)
                    counts = (progress.attempts, progress.first_correct, progress.independent_correct)
                    restored = ma.MathSession.resume_station(checkpoint, session.learner)
                    self.assertTrue(restored.mission_evidence_unavailable)
                    self.assertEqual(restored.question_id, session.question_id)
                    self.assertEqual(restored.submit(wrong[1] if reveal else question.answer),
                                     "reveal" if reveal else "correct")
                    self.assertEqual((progress.attempts, progress.first_correct, progress.independent_correct), counts)
                    if reveal:
                        restored = ma.MathSession.resume_station(restored.station_checkpoint(), session.learner)
                        restored.next_question()
                        self.assertTrue(restored.mission_answer_exposed)
                        self.assertEqual(restored.submit(restored.question.answer), "correct")
                    self.assertEqual((restored.last_stars, restored.chapter_first_try), (ma.STARS_SECOND_TRY, 0))

    def test_first_try_earns_three_stars_and_advances_story(self):
        s = ma.MathSession(grade=2, seed=1)
        self.assertEqual(s.submit(s.question.answer), "correct")
        self.assertEqual((s.last_stars, s.total_stars, s.story_progress), (ma.STARS_FIRST_TRY, 3, 1))
        self.assertEqual(s.story_line, s.world["beats"][0])

    def test_second_try_earns_one_star(self):
        s = ma.MathSession(grade=4, seed=2)
        self.assertEqual(s.submit(wrong_choice(s)), "retry")
        self.assertEqual(s.submit(s.question.answer), "correct")
        self.assertEqual(s.last_stars, ma.STARS_SECOND_TRY)
        self.assertEqual(s.streak, 1)

    def test_two_misses_reveal_without_advancing_story(self):
        s = ma.MathSession(grade=6, seed=3)
        wrong = [c for c in s.question.choices if not ma.answers_match(c, s.question.answer)]
        self.assertEqual(s.submit(wrong[0]), "retry")
        self.assertEqual(s.submit(wrong[1]), "reveal")
        self.assertTrue(s.revealed and s.solved)
        self.assertEqual((s.story_progress, s.total_stars, s.streak), (0, 0, 0))

    def test_repeat_or_late_submissions_are_ignored(self):
        s = ma.MathSession(grade=1, seed=4)
        wrong = wrong_choice(s)
        s.submit(wrong)
        self.assertEqual(s.submit(wrong), "ignored")
        self.assertEqual(s.attempts, 1)
        s.submit(s.question.answer)
        self.assertEqual(s.submit(s.question.answer), "ignored")

    def test_chapter_completes_after_six_answers_then_resets(self):
        s = ma.MathSession(grade=8, seed=5)
        for _ in range(ma.QUESTIONS_PER_CHAPTER):
            self.assertEqual(s.submit(s.question.answer), "correct")
            s.next_question()
        self.assertTrue(s.chapter_complete)
        self.assertEqual(s.chapter_rating, 3)
        self.assertEqual(s.submit(s.question.answer), "ignored")
        s.start_next_chapter()
        self.assertEqual((s.chapter, s.story_progress, s.chapter_stars), (2, 0, 0))
        self.assertEqual(s.total_stars, ma.QUESTIONS_PER_CHAPTER * ma.STARS_FIRST_TRY)

    def test_set_grade_resets_progress(self):
        s = ma.MathSession(grade=3, seed=6)
        s.submit(s.question.answer)
        s.set_grade(7)
        self.assertEqual((s.grade, s.total_stars, s.story_progress, s.chapter), (7, 0, 0, 1))
        self.assertEqual(s.question.grade, 7)
        with self.assertRaises(ValueError):
            s.set_grade(12)


if __name__ == "__main__":
    unittest.main()
