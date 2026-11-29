import random
import unittest

from math_adventure import (
    GAME_ID, UNIVERSE_ID, WORLDS, MathSession, answers_match, generate_question,
)


class QuestionGenerationTests(unittest.TestCase):
    def test_every_grade_generates_tagged_question(self):
        for grade in range(9):
            question = generate_question(grade, random.Random(grade))
            self.assertEqual(question.grade, grade)
            self.assertTrue(question.prompt)
            self.assertTrue(question.answer)
            self.assertTrue(question.skill)
            self.assertTrue(question.world_id)

    def test_invalid_grade_rejected(self):
        for grade in (-1, 9):
            with self.assertRaises(ValueError):
                generate_question(grade)

    def test_deterministic_seed(self):
        self.assertEqual(
            generate_question(6, random.Random(42)),
            generate_question(6, random.Random(42)),
        )

    def test_worlds_cover_k_through_grade_eight(self):
        grades = [grade for world in WORLDS for grade in world["grades"]]
        self.assertEqual(sorted(grades), list(range(9)))


class AnswerTests(unittest.TestCase):
    def test_integer_and_fraction_equivalence(self):
        self.assertTrue(answers_match(" 2 ", "2"))
        self.assertTrue(answers_match("2/4", "1/2"))
        self.assertFalse(answers_match("0.5", "1/2"))  # exact rational parser currently accepts fractions only

    def test_symbolic_circle_answer(self):
        self.assertTrue(answers_match("6pi", "6pi"))
        self.assertTrue(answers_match("6π", "6pi"))


class SessionTests(unittest.TestCase):
    def test_score_streak_accuracy_and_duplicate_submission_guard(self):
        session = MathSession(grade=1, seed=4)
        expected = session.question.answer
        self.assertTrue(session.submit(expected))
        self.assertEqual(session.correct, 1)
        self.assertEqual(session.attempts, 1)
        self.assertEqual(session.accuracy, 100.0)
        score = session.score
        self.assertFalse(session.submit(expected))
        self.assertEqual(session.score, score)
        self.assertEqual(session.attempts, 1)
        session.next_question()
        self.assertFalse(session.solved)

    def test_wrong_answer_resets_streak(self):
        session = MathSession(grade=1, seed=8)
        session.streak = 3
        self.assertFalse(session.submit("not the answer"))
        self.assertEqual(session.streak, 0)
        self.assertEqual(session.attempts, 1)


class UniverseContractTests(unittest.TestCase):
    def test_identifiers_are_stable_nonempty_strings(self):
        self.assertEqual(GAME_ID, "math-adventure")
        self.assertEqual(UNIVERSE_ID, "tony-adventure-universe")


if __name__ == "__main__":
    unittest.main()
