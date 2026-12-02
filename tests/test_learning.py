import copy
from dataclasses import replace
import random
import re
import unittest
from unittest.mock import patch

import math_adventure as ma
from curriculum.arithmetic import PREREQUISITES
from learning import CATALOG, DAY, LearnerProfile, Selection, skill_key
from manipulatives import ArithmeticSpec


GENERIC = skill_key(3, "Multiply in Groups")
PLACE = skill_key(1, "Tens and Ones")


def observe(profile, key=GENERIC, *, correct=True, assisted=False, now=1000, retention=False,
            difficulty=None, seconds=4):
    progress = profile.progress(key)
    spec = CATALOG[key]
    for attempt in range(128):
        question = ma.generate_question(spec.grade, random.Random(progress.questions * 128 + attempt), spec.name,
                                       difficulty=difficulty or progress.level)
        if not progress.has_seen(question.fingerprint, question.mathematical_key):
            break
    answer = question.answer if correct else next(
        c for c in question.choices if not ma.answers_match(c, question.answer))
    profile.record(
        key, f"{key}:{progress.questions}", timestamp=now, prompt=question.prompt,
        solution=question.answer, explanation=question.explanation, difficulty=question.difficulty,
        representation=question.representation,
        structure=question.structure, fingerprint=question.fingerprint, mathematical_key=question.mathematical_key,
        assisted=assisted, retention=retention, answer=answer,
        correct=correct, seconds=seconds, finished=True,
    )


class EvidenceTests(unittest.TestCase):
    def test_equivalent_arithmetic_facts_do_not_inflate_evidence_across_representations(self):
        key = skill_key(0, "Add Within 10")
        spec = CATALOG[key]
        picture = ma.generate_question(0, random.Random(12), spec.name, difficulty=1, representation="pictures")
        equation = ma.generate_question(0, random.Random(12), spec.name, difficulty=1, representation="equations")
        self.assertNotEqual(picture.fingerprint, equation.fingerprint)
        self.assertEqual(picture.arithmetic.fact_key, equation.arithmetic.fact_key)
        learner = LearnerProfile()
        for i, question in enumerate((picture, equation)):
            with patch.object(ma, "generate_question", return_value=question):
                session = ma.MathSession(grade=0, learner=learner, wall_clock=lambda: 1000 + i,
                                         selector=lambda grade, rng, now, recent: Selection(spec, "Practice"))
                session.submit(question.answer)
        progress = LearnerProfile.from_data(learner.to_data()).progress(key)
        self.assertEqual(progress.questions, 2)
        self.assertEqual(len(progress.distinct_recent), 1)

    def test_arithmetic_identity_distinguishes_operation_and_unknown_position(self):
        base = ma.generate_question(0, random.Random(4), "Add Within 10", difficulty=1)
        def identity(start, change, subtract=False, missing=False):
            return replace(base, arithmetic=ArithmeticSpec(start, change, subtract, missing)).mathematical_key
        self.assertEqual(identity(2, 3), identity(3, 2))
        self.assertNotEqual(identity(2, 3), identity(2, 3, missing=True))
        self.assertNotEqual(identity(2, 3, missing=True), identity(3, 2, missing=True))
        self.assertNotEqual(identity(3, 2, subtract=True), identity(2, 3))

    def test_old_evidence_uses_exact_form_and_can_join_a_new_fact_identity(self):
        key = skill_key(0, "Add Within 10")
        spec = CATALOG[key]
        picture = ma.generate_question(0, random.Random(12), spec.name, difficulty=1, representation="pictures")
        equation = ma.generate_question(0, random.Random(12), spec.name, difficulty=1, representation="equations")
        learner = LearnerProfile()
        def record(question, question_id, mathematical_key):
            learner.record(key, question_id, timestamp=1000, prompt=question.prompt,
                           solution=question.answer, explanation=question.explanation, difficulty=question.difficulty,
                           representation=question.representation, structure=question.structure,
                           fingerprint=question.fingerprint, mathematical_key=mathematical_key,
                           assisted=False, retention=False, answer=question.answer, correct=True,
                           seconds=1, finished=True)
        record(picture, "old", "")
        saved = learner.to_data()
        del saved[key]["recent"][0]["mathematical_key"]
        learner = LearnerProfile.from_data(saved)
        record(picture, "same-form", picture.mathematical_key)
        record(equation, "same-fact", equation.mathematical_key)
        restored = LearnerProfile.from_data(learner.to_data())
        self.assertEqual(len(restored.progress(key).distinct_recent), 1)
        invalid = learner.to_data()
        invalid[key]["recent"][0]["mathematical_key"] = "invalid"
        with self.assertRaises(ValueError):
            LearnerProfile.from_data(invalid)

    def test_story_prefers_a_new_arithmetic_fact_to_a_new_representation_of_an_old_one(self):
        key = skill_key(0, "Add Within 10")
        spec = CATALOG[key]
        picture = ma.generate_question(0, random.Random(12), spec.name, difficulty=1, representation="pictures")
        equivalent = ma.generate_question(0, random.Random(12), spec.name, difficulty=1, representation="equations")
        fresh = next(q for seed in range(100) if (
            q := ma.generate_question(0, random.Random(seed), spec.name, difficulty=1,
                                     representation="equations")).mathematical_key != picture.mathematical_key)
        with patch.object(ma, "generate_question", return_value=picture):
            session = ma.MathSession(grade=0, wall_clock=lambda: 1000,
                                     selector=lambda grade, rng, now, recent: Selection(spec, "Practice"))
            session.submit(picture.answer)
        with patch.object(ma, "generate_question", side_effect=[equivalent] * 15 + [fresh]):
            session.practise_skill(key, "Practice")
        self.assertEqual(session.question.mathematical_key, fresh.mathematical_key)

    def test_equivalent_arithmetic_fact_cannot_pass_delayed_review(self):
        key = skill_key(0, "Add Within 10")
        spec = CATALOG[key]
        learner = LearnerProfile()
        for i in range(16):
            observe(learner, key, now=1000 + i)
        progress = learner.progress(key)
        due = progress.next_review
        self.assertTrue(progress.is_retention(spec, due))
        latest = progress.recent[-1]
        seed = next(seed for seed in range(15 * 128, 16 * 128)
                    if ma.generate_question(0, random.Random(seed), spec.name, difficulty=3).fingerprint
                    == latest.fingerprint)
        equation = ma.generate_question(0, random.Random(seed), spec.name, difficulty=3,
                                        representation="equations")
        self.assertNotEqual(equation.fingerprint, latest.fingerprint)
        self.assertEqual(equation.mathematical_key, latest.mathematical_key)
        with patch.object(ma, "generate_question", return_value=equation):
            session = ma.MathSession(grade=0, learner=learner, wall_clock=lambda: due,
                                     selector=lambda grade, rng, now, recent: Selection(spec, "Delayed review"))
            self.assertFalse(session.retention_question)
            session.submit(equation.answer)
        restored = LearnerProfile.from_data(learner.to_data()).progress(key)
        self.assertEqual(restored.retention_checks, 0)
        self.assertEqual(restored.next_review, due + DAY)

    def test_repeated_story_question_cannot_establish_readiness_or_advance_difficulty(self):
        learner = LearnerProfile()
        question = ma.generate_question(1, random.Random(1), CATALOG[PLACE].name, difficulty=1)
        with patch.object(ma, "generate_question", return_value=question):
            for i in range(12):
                observe(learner, PLACE, now=1000 + i)
        progress = learner.progress(PLACE)
        self.assertEqual(progress.questions, 12)
        self.assertEqual(progress.level, 1)
        self.assertFalse(progress.demonstrated(CATALOG[PLACE]))
        restored = LearnerProfile.from_data(learner.to_data())
        self.assertFalse(restored.progress(PLACE).demonstrated(CATALOG[PLACE]))

    def test_repeated_correct_form_does_not_count_as_delayed_review(self):
        learner = LearnerProfile()
        for i in range(8):
            observe(learner, now=1000 + i)
        progress = learner.progress(GENERIC)
        self.assertTrue(progress.demonstrated(CATALOG[GENERIC]))
        due = progress.next_review
        repeat = progress.recent[-1]
        learner.record(GENERIC, "repeat", timestamp=due, prompt=repeat.prompt, solution=repeat.solution,
                       explanation=repeat.explanation, difficulty=repeat.difficulty,
                       representation=repeat.representation, structure=repeat.structure,
                       fingerprint=repeat.fingerprint, assisted=False, retention=True,
                       answer=repeat.solution, correct=True, seconds=1, finished=True)
        self.assertEqual(progress.retention_checks, 0)
        self.assertEqual(progress.next_review, due + DAY)
        self.assertFalse(progress.is_retention(CATALOG[GENERIC], due))

    def test_repeating_a_missed_form_does_not_erase_the_miss(self):
        learner = LearnerProfile()
        observe(learner, correct=False)
        missed = learner.progress(GENERIC).recent[-1]
        for i in range(3):
            learner.record(GENERIC, f"repeat-{i}", timestamp=1001 + i, prompt=missed.prompt,
                           solution=missed.solution, explanation=missed.explanation,
                           difficulty=missed.difficulty, representation=missed.representation,
                           structure=missed.structure, fingerprint=missed.fingerprint,
                           assisted=False, retention=False, answer=missed.solution,
                           correct=True, seconds=1, finished=True)
        progress = learner.progress(GENERIC)
        self.assertEqual(len(progress.distinct_recent), 1)
        self.assertEqual(progress.readiness, 1 / 3)
        self.assertFalse(progress.demonstrated(CATALOG[GENERIC]))

    def test_story_fallback_exposes_repeat_and_reschedules_review(self):
        learner = LearnerProfile()
        for i in range(7):
            observe(learner, now=1000 + i)
        spec = CATALOG[GENERIC]
        question = next(
            q for seed in range(1000)
            if (q := ma.generate_question(3, random.Random(seed), spec.name)).fingerprint
            not in {e.fingerprint for e in learner.progress(GENERIC).recent})
        learner.record(GENERIC, "eighth", timestamp=1007, prompt=question.prompt,
                       solution=question.answer, explanation=question.explanation, difficulty=question.difficulty,
                       representation=question.representation, structure=question.structure,
                       fingerprint=question.fingerprint, assisted=False, retention=False,
                       answer=question.answer, correct=True, seconds=1, finished=True)
        progress = learner.progress(GENERIC)
        due = progress.next_review
        self.assertTrue(progress.is_retention(spec, due))
        with patch.object(ma, "generate_question", return_value=question):
            session = ma.MathSession(grade=3, learner=learner, wall_clock=lambda: due,
                                     selector=lambda grade, rng, now, recent: Selection(spec, "Delayed review"))
            self.assertFalse(session.retention_question)
            self.assertIn("after a break", session.selection_reason)
            self.assertEqual(session.submit(question.answer), "correct")
        restored = LearnerProfile.from_data(learner.to_data()).progress(GENERIC)
        self.assertEqual(restored.retention_checks, 0)
        self.assertEqual(restored.next_review, due + DAY)

    def test_retry_hint_and_ignored_submissions_do_not_inflate_mastery(self):
        clock = [0.0]
        learner = LearnerProfile()
        session = ma.MathSession(grade=3, seed=2, learner=learner, timer=lambda: clock[0])
        key = skill_key(3, session.question.skill)
        wrong = next(c for c in session.question.choices if not ma.answers_match(c, session.question.answer))
        clock[0] = 5
        self.assertEqual(session.submit(wrong), "retry")
        self.assertEqual(session.submit(wrong), "ignored")
        clock[0] = 9
        session.submit(session.question.answer)
        session.submit(session.question.answer)
        progress = learner.progress(key)
        self.assertEqual((progress.questions, progress.first_correct, progress.attempts), (1, 0, 2))
        self.assertEqual(progress.seconds, 9)
        self.assertEqual([r.seconds for r in progress.recent[0].responses], [5, 4])
        self.assertEqual(progress.independent_correct, 0)
        session.next_question()
        key = skill_key(session.question.grade, session.question.skill)
        session.use_hint()
        session.submit(session.question.answer)
        hinted = learner.progress(key)
        self.assertEqual((hinted.first_correct, hinted.independent_correct), (1, 0))
        self.assertTrue(hinted.recent[-1].assisted)

    def test_paused_and_feedback_time_are_excluded(self):
        clock = [0.0]
        session = ma.MathSession(seed=7, timer=lambda: clock[0])
        clock[0] = 3
        session.pause_timing()
        clock[0] = 300
        session.resume_timing()
        clock[0] = 302
        session.submit(session.question.answer)
        clock[0] = 900
        self.assertEqual(session.response_seconds, 5)
        key = skill_key(session.question.grade, session.question.skill)
        self.assertEqual(session.learner.progress(key).seconds, 5)

    def test_first_miss_survives_abandoning_question_and_switching_grade(self):
        session = ma.MathSession(grade=1, seed=2)
        key = skill_key(1, session.question.skill)
        wrong = next(c for c in session.question.choices if not ma.answers_match(c, session.question.answer))
        session.submit(wrong)
        session.set_grade(6)
        self.assertEqual(session.learner.progress(key).questions, 1)
        restored = LearnerProfile.from_data(session.learner.to_data())
        self.assertEqual(restored.progress(key).first_correct, 0)
        self.assertEqual(restored.progress(key).attempts, 1)

    def test_readiness_requires_evidence_and_delayed_check_for_retention(self):
        learner = LearnerProfile()
        progress = learner.progress(GENERIC)
        self.assertIsNone(progress.readiness)
        for i in range(8):
            observe(learner, now=1000 + i)
        spec = CATALOG[GENERIC]
        self.assertTrue(progress.demonstrated(spec))
        self.assertEqual(progress.status(spec, 2000), "Ready for delayed review")
        self.assertFalse(progress.is_retention(spec, 2000))
        due = progress.next_review
        self.assertTrue(progress.is_retention(spec, due))
        observe(learner, now=due, retention=True)
        self.assertEqual((progress.retention_checks, progress.retention_passes), (1, 1))
        self.assertEqual(progress.next_review, due + 3 * DAY)
        self.assertEqual(progress.status(spec, due), "Retention demonstrated")
        observe(learner, correct=False, now=progress.next_review, retention=True)
        self.assertEqual((progress.retention_checks, progress.retention_passes), (2, 1))
        self.assertEqual(progress.review_stage, 0)
        self.assertFalse(progress.demonstrated(spec))

    def test_speed_does_not_change_mastery_or_difficulty(self):
        fast, slow = LearnerProfile(), LearnerProfile()
        for i in range(10):
            observe(fast, PLACE, now=1000 + i, seconds=.5)
            observe(slow, PLACE, now=1000 + i, seconds=120)
        self.assertEqual(fast.progress(PLACE).level, slow.progress(PLACE).level)
        self.assertEqual(fast.progress(PLACE).readiness, slow.progress(PLACE).readiness)

    def test_invalid_saved_evidence_is_rejected(self):
        profile = LearnerProfile()
        observe(profile)
        original = profile.to_data()
        for field, value in (("seconds", float("nan")), ("attempts", -1), ("level", 99),
                             ("next_review", 1e100), ("first_correct", 4), ("recent", [])):
            with self.subTest(field=field):
                data = copy.deepcopy(original)
                data[GENERIC][field] = value
                with self.assertRaises(ValueError):
                    LearnerProfile.from_data(data)

    def test_recent_window_is_bounded_but_lifetime_totals_and_trends_survive(self):
        profile = LearnerProfile()
        for i in range(40):
            observe(profile, correct=i >= 35, now=1000 + i)
        progress = profile.progress(GENERIC)
        self.assertEqual((progress.questions, progress.first_correct, progress.attempts), (40, 5, 40))
        self.assertEqual(len(progress.recent), 24)
        restored = LearnerProfile.from_data(profile.to_data())
        self.assertEqual(restored.progress(GENERIC).questions, 40)
        row = next(row for row in restored.report(3, 2000) if row["spec"].key == GENERIC)
        self.assertEqual(row["trend"], 75)


class SchedulingTests(unittest.TestCase):
    def test_due_review_beats_unseen_skills_and_still_allows_exploration(self):
        learner = LearnerProfile()
        for i in range(8):
            observe(learner, now=1000 + i)
        due = learner.progress(GENERIC).next_review
        choice = learner.select(3, random.Random(1), due, [])
        self.assertEqual((choice.spec.key, choice.reason), (GENERIC, "Delayed review"))
        for i in range(3):
            observe(learner, now=2000 + i)
        # One of every four grade-level decisions reserves room for new skills.
        choice = learner.select(3, random.Random(1), learner.progress(GENERIC).next_review, [])
        self.assertNotEqual(choice.spec.key, GENERIC)
        self.assertEqual(choice.reason, "Explore a new skill")

    def test_struggle_returns_to_authored_prerequisite_without_immediate_repeat(self):
        learner = LearnerProfile()
        for i in range(3):
            observe(learner, PLACE, correct=False, now=1000 + i)
        choice = learner.select(1, random.Random(1), 1004, [])
        foundation = skill_key(0, "Tens and Ones")
        self.assertEqual(choice.spec.key, foundation)
        self.assertIn("Foundation", choice.reason)
        other = learner.select(1, random.Random(1), 1004, [PLACE, foundation])
        self.assertNotIn(other.spec.key, (PLACE, foundation))

    def test_promotion_uses_unaided_evidence_at_each_level_and_struggle_steps_down(self):
        learner = LearnerProfile()
        progress = learner.progress(PLACE)
        for i in range(5):
            observe(learner, PLACE, now=1000 + i)
        self.assertEqual(progress.level, 1)
        observe(learner, PLACE, now=1006)
        self.assertEqual(progress.level, 2)
        for i in range(6):
            observe(learner, PLACE, now=1010 + i)
        self.assertEqual(progress.level, 3)
        self.assertFalse(progress.demonstrated(CATALOG[PLACE]))
        for i in range(4):
            observe(learner, PLACE, now=1020 + i)
        self.assertTrue(progress.demonstrated(CATALOG[PLACE]))
        for i in range(2):
            observe(learner, PLACE, correct=False, now=1030 + i)
        self.assertEqual(progress.level, 2)
        self.assertTrue(progress.needs_support)
        for i in range(5):
            observe(learner, PLACE, now=1040 + i)
        self.assertEqual(progress.level, 2)
        self.assertFalse(progress.demonstrated(CATALOG[PLACE]))
        observe(learner, PLACE, now=1050)
        self.assertEqual(progress.level, 3)
        self.assertFalse(progress.demonstrated(CATALOG[PLACE]))
        hinted = LearnerProfile()
        for i in range(10):
            observe(hinted, PLACE, assisted=True, now=1000 + i)
        self.assertEqual(hinted.progress(PLACE).level, 1)

    def test_struggling_on_a_foundation_can_return_to_an_earlier_prerequisite(self):
        learner = LearnerProfile()
        grade_two = skill_key(2, "Place Value to 1000")
        for key in (grade_two, PLACE):
            for i in range(3):
                observe(learner, key, correct=False, now=1000 + i)
        choice = learner.select(2, random.Random(1), 1004, [])
        self.assertEqual(choice.spec.key, skill_key(0, "Tens and Ones"))
        self.assertEqual(choice.reason, "Foundation for Place Value to 1000")
        row = next(row for row in learner.report(2, 1004) if row["spec"].key == grade_two)
        self.assertIn("Grade K", row["recommendation"])

    def test_session_changes_representation_and_avoids_recent_exact_questions(self):
        learner = LearnerProfile()
        spec = CATALOG[PLACE]
        with patch.object(LearnerProfile, "select", return_value=Selection(spec, "Practice")):
            session = ma.MathSession(grade=1, seed=9, learner=learner)
            seen, previous = set(), None
            for _ in range(4):
                q = session.question
                self.assertNotIn(q.fingerprint, seen)
                self.assertNotEqual(q.representation, previous)
                previous = q.representation
                seen.add(q.fingerprint)
                session.submit(q.answer)
                session.next_question()

    def test_only_authored_wrong_choices_are_categorized_and_reported(self):
        spec = CATALOG[PLACE]
        with patch.object(LearnerProfile, "select", return_value=Selection(spec, "Practice")):
            session = ma.MathSession(grade=1, seed=5)
            for _ in range(2):
                q = session.question
                choice, category = next((choice, tag) for choice, tag in q.misconceptions
                                        if choice in q.choices)
                session.submit(choice)
                session.next_question()
            progress = session.learner.progress(PLACE)
            self.assertEqual(sum(progress.errors.values()), 2)
            self.assertNotIn("unclassified", progress.errors)
            report = next(row for row in session.learner.report(1, 1000) if row["spec"].key == PLACE)
            self.assertEqual(report["status"], "Needs support")
            self.assertIn("Grade K", report["recommendation"])


class AuthoredVariantsTests(unittest.TestCase):
    def test_all_place_value_levels_have_correct_grade_appropriate_solutions(self):
        for key in (skill_key(0, "Tens and Ones"), skill_key(1, "Tens and Ones"),
                    skill_key(2, "Place Value to 1000")):
            spec = CATALOG[key]
            for level in range(1, 4):
                for representation in spec.representations:
                    for seed in range(80):
                        q = ma.generate_question(spec.grade, random.Random(seed), spec.name,
                                                 difficulty=level, representation=representation)
                        if q.structure == "digit-value":
                            number = int(re.search(r"(?:In |show )(\d+)", q.prompt).group(1))
                            unit = next(value for place, value in (("hundreds", 100), ("tens", 10), ("ones", 1))
                                        if place + " place" in q.prompt)
                            expected = (number // unit % 10) * unit
                        elif q.visual:
                            expected = q.visual[1] * 10 + q.visual[2] + q.visual[3] * 100
                        else:
                            units = {"hundreds": 100, "tens": 10, "ones": 1}
                            expected = sum(int(count) * units[place] for count, place in
                                           re.findall(r"(\d+) (hundreds|tens|ones)", q.prompt))
                        self.assertTrue(ma.answers_match(q.answer, str(expected)), q)
                        self.assertEqual(sum(ma.answers_match(c, q.answer) for c in q.choices), 1)
                        self.assertEqual(len(set(q.choices)), 4)
                        self.assertLessEqual(len(q.prompt), 150)
                        for choice in q.choices:
                            self.assertLessEqual(int(choice), (100, 120, 1000)[spec.grade])
                            self.assertGreaterEqual(int(choice), 0)


class ArithmeticProgressionTests(unittest.TestCase):
    def test_equations_stories_and_visuals_agree_at_every_authored_level(self):
        boundaries = set()
        for grade, name in PREREQUISITES:
            spec = CATALOG[skill_key(grade, name)]
            for level in range(1, 4):
                for seed in range(100):
                    equation = ma.generate_question(grade, random.Random(seed), name,
                                                    difficulty=level, representation="equations")
                    left, right = equation.prompt.split(": ")[1].split(" = ")
                    expression, total = (left, right) if " + " in left or " - " in left else (right, left)
                    first, operation, second = expression.split()
                    missing = level == 3 and (grade == 0 or (grade == 2 and name == "Add and Subtract 20"))
                    self.assertEqual(second == "?", missing, equation)
                    self.assertEqual(total == "?", not missing, equation)
                    a, b, result = (int(equation.answer if token == "?" else token)
                                    for token in (first, second, total))
                    self.assertEqual(a - b if operation == "-" else a + b, result, equation)
                    whole = a if operation == "-" else result
                    if "100" in name:
                        self.assertTrue(10 <= a <= 100 and 10 <= b <= 100)
                        self.assertLessEqual(whole, 100)
                        if level == 1:
                            self.assertEqual((a % 10, b % 10), (0, 0))
                        else:
                            regroup = a % 10 < b % 10 if operation == "-" else a % 10 + b % 10 >= 10
                            self.assertEqual(regroup, level == 3, equation)
                    elif grade == 0:
                        limit = ((3, 5, 5) if name == "Fluency Within 5" else (5, 10, 10))[level - 1]
                        self.assertLessEqual(whole, limit)
                        if a == 0 or b == 0 or result == 0:
                            boundaries.add((name, level, operation))
                    elif level == 1:
                        self.assertLessEqual(whole, 10)
                    else:
                        self.assertTrue(10 < whole <= 20, equation)
                        crosses = a % 10 < b if operation == "-" else a < 10
                        self.assertEqual(crosses, grade == 2 or level == 3, equation)
                    picture = ma.generate_question(grade, random.Random(seed), name,
                                                   difficulty=level, representation=spec.representations[0])
                    self.assertEqual(picture.answer, equation.answer)
                    self.assertEqual(picture.standard, ma.GRADE_STANDARDS[grade][name])
                    if "100" in name:
                        self.assertEqual(picture.visual, ("blocks", a // 10 % 10, a % 10, a // 100))
                        self.assertEqual(list(map(int, re.findall(r"\d+", picture.prompt))), [a, b, a])
                    elif missing:
                        self.assertEqual(picture.visual, ("count", "star", whole) if whole else ("tenframe", 0))
                        self.assertEqual(list(map(int, re.findall(r"\d+", picture.prompt))),
                                         [a, result] if operation == "-" else [result, a])
                    else:
                        self.assertEqual(picture.visual, ("take" if operation == "-" else "add", "star", a, b)
                                         if whole else ("tenframe", 0))
                        self.assertEqual(list(map(int, re.findall(r"\d+", picture.prompt))), [a, b])
                    for question in (equation, picture):
                        limit = 100 if "100" in name else 5 if name == "Fluency Within 5" else 10 if grade == 0 else 20
                        self.assertEqual(len(set(question.choices)), 4)
                        self.assertEqual(sum(ma.answers_match(c, question.answer) for c in question.choices), 1)
                        self.assertTrue(all(0 <= int(c) <= limit for c in question.choices), question)
                        self.assertLessEqual(len(question.prompt), 150)
                        self.assertLessEqual(len(question.explanation), 110)
                        self.assertLessEqual(len(question.hint), 90)
        for name in ("Add Within 10", "Subtract Within 10", "Fluency Within 5"):
            for level in (1, 2, 3):
                self.assertTrue(any(n == name and d == level for n, d, _ in boundaries))

    def test_only_unambiguous_authored_wrong_values_receive_error_tags(self):
        seen = set()
        for grade, name in PREREQUISITES:
            for level in (1, 2, 3):
                for seed in range(60):
                    question = ma.generate_question(grade, random.Random(seed), name,
                                                    difficulty=level, representation="equations")
                    left, right = question.prompt.split(": ")[1].split(" = ")
                    expression, total = (left, right) if " + " in left or " - " in left else (right, left)
                    first, operation, second = expression.split()
                    a, b, result = (int(question.answer if token == "?" else token)
                                    for token in (first, second, total))
                    if second == "?":
                        candidates = [(a, "part_whole_confusion"), (result, "part_whole_confusion")]
                    else:
                        candidates = [(a + b if operation == "-" else abs(a - b), "opposite_operation"),
                                      (a, "ignored_change")]
                        if "100" in name and level == 3:
                            candidates.extend([(result + 10, "regrouping"),
                                               ((a // 10 - b // 10) * 10 + abs(a % 10 - b % 10), "regrouping")]
                                              if operation == "-" else [(result - 10, "regrouping")])
                    for choice in question.choices:
                        categories = {tag for value, tag in candidates if value == int(choice)}
                        tag = dict(question.misconceptions).get(choice)
                        if tag:
                            self.assertEqual(categories, {tag}, question)
                            self.assertNotEqual(choice, question.answer)
                            self.assertNotEqual(question.hint_for(choice), question.hint)
                            seen.add(tag)
                        elif len(categories) > 1:
                            self.assertEqual(question.hint_for(choice), question.hint)
                    self.assertEqual(question.hint_for(question.answer), question.hint)
        self.assertEqual(seen, {"part_whole_confusion", "opposite_operation", "ignored_change", "regrouping"})

    def test_each_arithmetic_skill_promotes_requires_top_level_evidence_and_reviews_later(self):
        for grade, name in PREREQUISITES:
            with self.subTest(grade=grade, skill=name):
                key = skill_key(grade, name)
                learner = LearnerProfile()
                progress = learner.progress(key)
                for i in range(12):
                    observe(learner, key, now=1000 + i)
                self.assertEqual(progress.level, 3)
                self.assertFalse(progress.demonstrated(CATALOG[key]))
                for i in range(4):
                    observe(learner, key, now=1020 + i)
                self.assertTrue(progress.demonstrated(CATALOG[key]))
                self.assertFalse(progress.is_retention(CATALOG[key], 1030))
                due = progress.next_review
                self.assertTrue(progress.is_retention(CATALOG[key], due))
                observe(learner, key, now=due, retention=True)
                self.assertEqual(progress.retention_passes, 1)
                for i in range(2):
                    observe(learner, key, assisted=True, now=due + i + 1)
                self.assertEqual(progress.level, 2)
                self.assertFalse(progress.demonstrated(CATALOG[key]))
                restored = LearnerProfile.from_data(learner.to_data())
                self.assertEqual(restored.to_data(), learner.to_data())

    def test_arithmetic_struggle_returns_to_a_foundation_in_the_same_story_world(self):
        learner = LearnerProfile()
        key = skill_key(2, "Subtract Within 100")
        for i in range(3):
            observe(learner, key, correct=False, now=1000 + i)
        session = ma.MathSession(grade=2, seed=3, learner=learner, wall_clock=lambda: 1004)
        foundation = skill_key(1, "Add and Subtract 20")
        self.assertEqual(skill_key(session.question.grade, session.question.skill), foundation)
        self.assertIn("Foundation", session.selection_reason)
        self.assertEqual(session.world["id"], ma.WORLDS[2]["id"])
        session.submit(session.question.answer)
        self.assertEqual(learner.progress(foundation).questions, 1)
        self.assertEqual(learner.progress(key).questions, 3)
        report = next(row for row in learner.report(2, 1004) if row["spec"].key == key)
        self.assertIn("Grade 1", report["recommendation"])
        selected = learner.select(2, random.Random(1), 1004, [key, foundation])
        self.assertNotIn(selected.spec.key, (key, foundation))

    def test_arithmetic_sessions_switch_representations_and_preserve_tagged_misses(self):
        key = skill_key(2, "Subtract Within 100")
        spec = CATALOG[key]
        learner = LearnerProfile()
        for i in range(12):
            observe(learner, key, now=1000 + i)
        with patch.object(LearnerProfile, "select", return_value=Selection(spec, "Supported practice")):
            session = ma.MathSession(grade=2, seed=8, learner=learner)
            representations, fingerprints = set(), set()
            for _ in range(2):
                question = session.question
                self.assertNotIn(question.fingerprint, fingerprints)
                fingerprints.add(question.fingerprint)
                representations.add(question.representation)
                choice, tag = next((c, t) for c, t in question.misconceptions if c in question.choices)
                self.assertEqual(session.submit(choice), "retry")
                self.assertEqual(session.submit(question.answer), "correct")
                self.assertEqual(learner.progress(key).recent[-1].responses[0].misconception, tag)
                session.next_question()
        self.assertEqual(representations, {"blocks", "equations"})
        self.assertEqual(learner.progress(key).level, 2)
        restored = LearnerProfile.from_data(learner.to_data())
        self.assertEqual(restored.progress(key).errors, learner.progress(key).errors)
        self.assertFalse(restored.progress(key).recent[-1].independent)


if __name__ == "__main__":
    unittest.main()
