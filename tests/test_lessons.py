import unittest
import random
from unittest.mock import patch

import math_adventure as ma
from learning import CATALOG, LearnerProfile, Selection, skill_key
from lessons import arithmetic_lesson, arithmetic_strategy, place_value_lesson
from manipulatives import ArithmeticSpec, BaseTenBoard


PILOT = ((0, "Tens and Ones"), (1, "Tens and Ones"), (2, "Place Value to 1000"))
ARITHMETIC = (
    (1, "Word Problems Add", 3), (1, "Word Problems Subtract", 3),
    (1, "Add and Subtract 20", 3), (2, "Add and Subtract 20", 2),
    (2, "Add Within 100", 3), (2, "Subtract Within 100", 3),
)


class ArithmeticLessonTests(unittest.TestCase):
    def test_authored_arithmetic_metadata_describes_the_actual_answer(self):
        from curriculum.arithmetic import PREREQUISITES

        for grade, skill in PREREQUISITES:
            for level in (1, 2, 3):
                for representation in CATALOG[skill_key(grade, skill)].representations:
                    for seed in range(8):
                        question = ma.generate_question(grade, random.Random(seed), skill,
                                                        difficulty=level, representation=representation)
                        problem = question.arithmetic
                        assert problem is not None
                        self.assertEqual(int(question.answer), problem.change if problem.missing_change else problem.result)
                        self.assertEqual(problem.result, problem.start - problem.change if problem.subtract
                                         else problem.start + problem.change)

    def test_demonstrations_and_guided_actions_solve_their_authored_examples(self):
        cases = (
            (1, "Word Problems Add", ArithmeticSpec(7, 4),
             ((("add", 1), ("group", 1)), (("add", 1),) * 5)),
            (1, "Word Problems Subtract", ArithmeticSpec(12, 4, True),
             ((("split", 10),), (("remove", 1),) * 4, (("remove", 1),) * 2)),
            (2, "Add Within 100", ArithmeticSpec(27, 35),
             ((("add", 10),) * 2, (("add", 1),) * 7, (("group", 1),))),
            (2, "Subtract Within 100", ArithmeticSpec(62, 37, True),
             ((("split", 10),), (("remove", 1),) * 8, (("remove", 10),) * 2)),
        )
        for grade, skill, problem, actions in cases:
            with self.subTest(skill=skill):
                lesson = arithmetic_lesson(grade, skill, problem)
                assert lesson is not None
                demo, guided = lesson.examples
                self.assertEqual(BaseTenBoard(lesson.discover.blocks).total, demo.start)
                self.assertEqual(BaseTenBoard(lesson.demonstration[-1].blocks).total, demo.result)
                self.assertEqual(BaseTenBoard(lesson.guided_steps[0].start).total, guided.start)
                self.assertEqual(BaseTenBoard(lesson.guided_steps[-1].goal).total, guided.result)
                previous = lesson.guided_steps[0].start
                for step, commands in zip(lesson.guided_steps, actions, strict=True):
                    self.assertEqual(previous, step.start)
                    board = BaseTenBoard(step.start)
                    self.assertFalse(step.matches(board))
                    for command, unit in commands:
                        getattr(board, command)(unit)
                    self.assertTrue(step.matches(board))
                    previous = step.goal
                self.assertEqual(arithmetic_strategy(demo), arithmetic_strategy(problem))
                self.assertEqual(arithmetic_strategy(guided), arithmetic_strategy(problem))

    def test_lessons_are_not_claimed_for_other_grades_strategies_or_missing_parts(self):
        for grade, skill, problem in (
            (0, "Add Within 10", ArithmeticSpec(4, 3)),
            (1, "Word Problems Add", ArithmeticSpec(4, 3)),
            (1, "Word Problems Add", ArithmeticSpec(8, 2)),
            (2, "Add Within 100", ArithmeticSpec(23, 14)),
            (2, "Subtract Within 100", ArithmeticSpec(43, 21, True)),
            (2, "Add and Subtract 20", ArithmeticSpec(8, 5, missing_change=True)),
            (3, "Word Problems Add", ArithmeticSpec(8, 5)),
            (1, "Geometry", ArithmeticSpec(8, 5)),
        ):
            self.assertIsNone(arithmetic_lesson(grade, skill, problem))

    def test_independent_arithmetic_keeps_strategy_but_not_taught_facts_or_displayed_results(self):
        for grade, skill, level in ARITHMETIC:
            for seed in range(20):
                learner = LearnerProfile()
                key = skill_key(grade, skill)
                learner.progress(key).level = level
                with patch.object(LearnerProfile, "select", return_value=Selection(CATALOG[key], "Practice")):
                    session = ma.MathSession(grade=grade, seed=seed, learner=learner)
                question = session.question
                lesson = arithmetic_lesson(grade, skill, question.arithmetic)
                assert lesson is not None and question.arithmetic is not None
                session.use_hint()
                before = learner.to_data()
                session.start_arithmetic_practice(lesson.examples, lesson.example_numbers)
                fresh = session.question
                assert fresh.arithmetic is not None
                self.assertEqual((fresh.grade, fresh.skill, fresh.difficulty), (grade, skill, level))
                self.assertEqual(arithmetic_strategy(fresh.arithmetic), arithmetic_strategy(question.arithmetic))
                self.assertNotIn(fresh.arithmetic.fact_key,
                                 {p.fact_key for p in (*lesson.examples, question.arithmetic)})
                self.assertNotIn(fresh.arithmetic.result, (*lesson.example_numbers, question.arithmetic.result))
                self.assertFalse(session.retention_question)
                self.assertFalse(session.assisted)
                self.assertEqual(learner.to_data(), before)
                self.assertEqual((session.attempts, session.total_stars, session.story_progress), (0, 0, 0))

    def test_failed_arithmetic_handoff_keeps_pending_question_and_recorded_mistake(self):
        key = skill_key(2, "Subtract Within 100")
        learner = LearnerProfile()
        learner.progress(key).level = 3
        with patch.object(LearnerProfile, "select", return_value=Selection(CATALOG[key], "Practice")):
            session = ma.MathSession(grade=2, seed=7, learner=learner)
        question = session.question
        lesson = arithmetic_lesson(2, question.skill, question.arithmetic)
        assert lesson is not None
        wrong = next(choice for choice in question.choices if choice != question.answer)
        session.submit(wrong)
        session.use_hint()
        before = learner.to_data()
        identifier = session.question_id
        with patch.object(ma, "generate_question", return_value=question):
            with self.assertRaises(ma.IndependentPracticeError):
                session.start_arithmetic_practice(lesson.examples, lesson.example_numbers)
        self.assertIs(session.question, question)
        self.assertEqual(session.question_id, identifier)
        self.assertTrue(session.assisted)
        self.assertEqual(learner.to_data(), before)
        session.start_arithmetic_practice(lesson.examples, lesson.example_numbers)
        session.submit(session.question.answer)
        progress = learner.progress(key)
        self.assertEqual((progress.questions, progress.first_correct, progress.independent_correct), (2, 1, 1))
        self.assertEqual(progress.recent[0].responses[0].answer, wrong)


class PlaceValueLessonTests(unittest.TestCase):
    def test_demonstrations_preserve_value_and_guided_goals_require_real_regrouping(self):
        for grade, skill in PILOT:
            with self.subTest(grade=grade):
                lesson = place_value_lesson(grade, skill)
                assert lesson is not None
                initial = BaseTenBoard(lesson.discover.blocks)
                for frame in lesson.demonstration:
                    self.assertEqual(BaseTenBoard(frame.blocks).total, initial.total)
                    self.assertEqual(frame.blocks.maximum, (19, 99, 999)[grade])
                board = BaseTenBoard(lesson.guided_start)
                self.assertEqual(board.total, BaseTenBoard(lesson.goal).total)
                self.assertFalse(lesson.matches(board))
                board.group(10 if grade == 2 else 1)
                self.assertTrue(lesson.matches(board))
                board.remove(1)
                self.assertFalse(lesson.matches(board))
                self.assertEqual(set(lesson.example_numbers), {initial.total, BaseTenBoard(lesson.goal).total})

    def test_other_skills_do_not_claim_to_have_authored_lessons(self):
        for grade, skill in ((0, "Make a Ten"), (2, "Addition"), (8, "Tens and Ones")):
            self.assertIsNone(place_value_lesson(grade, skill))

    def test_independent_problems_are_fresh_same_skill_and_not_retention_or_assisted(self):
        for grade, skill in PILOT:
            for level in (1, 2, 3):
                for seed in range(12):
                    learner = LearnerProfile()
                    key = skill_key(grade, skill)
                    learner.progress(key).level = level
                    with patch.object(LearnerProfile, "select", return_value=Selection(CATALOG[key], "Practice")):
                        session = ma.MathSession(grade=grade, seed=seed, learner=learner)
                    lesson = place_value_lesson(grade, skill)
                    old_question = session.question
                    assert lesson is not None and old_question.interaction is not None
                    old_number = BaseTenBoard(old_question.interaction).total
                    before = learner.to_data()
                    session.use_hint()
                    session.start_independent_practice(lesson.example_numbers)
                    question = session.question
                    assert question.interaction is not None
                    self.assertEqual((question.grade, question.skill, question.difficulty), (grade, skill, level))
                    self.assertNotIn(BaseTenBoard(question.interaction).total, (*lesson.example_numbers, old_number))
                    self.assertNotEqual(question.fingerprint, old_question.fingerprint)
                    self.assertFalse(session.retention_question)
                    self.assertFalse(session.assisted)
                    after = learner.to_data()
                    self.assertEqual([item["kind"] for item in after[key]["activities"]], ["support_used"])
                    after[key]["activities"] = before[key]["activities"]
                    self.assertEqual(after, before)
                    self.assertEqual((session.attempts, session.total_stars, session.story_progress), (0, 0, 0))

    def test_generation_failure_does_not_replace_the_pending_question(self):
        key = skill_key(0, "Tens and Ones")
        with patch.object(LearnerProfile, "select", return_value=Selection(CATALOG[key], "Practice")):
            session = ma.MathSession(seed=2)
        question = session.question
        identifier = session.question_id
        with patch.object(ma, "generate_question", return_value=question):
            with self.assertRaisesRegex(ValueError, "fresh independent"):
                session.start_independent_practice((12, 14))
        self.assertIs(session.question, question)
        self.assertEqual(session.question_id, identifier)

    def test_a_first_miss_is_not_erased_by_starting_a_fresh_post_lesson_question(self):
        key = skill_key(1, "Tens and Ones")
        with patch.object(LearnerProfile, "select", return_value=Selection(CATALOG[key], "Practice")):
            session = ma.MathSession(grade=1, seed=2)
        question = session.question
        wrong = next(choice for choice in question.choices if not ma.answers_match(choice, question.answer))
        session.submit(wrong)
        session.use_hint()
        session.start_independent_practice((23, 34))
        progress = session.learner.progress(key)
        self.assertEqual((progress.questions, progress.first_correct, progress.attempts), (1, 0, 1))
        self.assertEqual(progress.recent[0].responses[0].answer, wrong)
        session.submit(session.question.answer)
        self.assertEqual((progress.questions, progress.independent_correct, progress.attempts), (2, 1, 2))


if __name__ == "__main__":
    unittest.main()
