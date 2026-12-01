import random
import unittest

import math_adventure as ma
from manipulatives import BaseTenBoard, BaseTenSpec, ManipulationError


class BaseTenBoardTests(unittest.TestCase):
    def test_regrouping_and_splitting_are_inverse_and_preserve_value(self):
        board = BaseTenBoard(BaseTenSpec(2, 3, 4))
        board.split(100)
        self.assertEqual((board.count(100), board.count(10), board.count(1)), (1, 13, 4))
        board.split(10)
        self.assertEqual((board.count(100), board.count(10), board.count(1)), (1, 12, 14))
        board.group(1)
        board.group(10)
        self.assertEqual((board.count(100), board.count(10), board.count(1)), (2, 3, 4))
        self.assertEqual(board.total, 234)

    def test_long_sequences_preserve_value_including_fully_ungrouped_numbers(self):
        rng = random.Random(12)
        for value in (0, 9, 10, 19, 99, 100, 109, 999):
            board = BaseTenBoard(BaseTenSpec(ones=value))
            for _ in range(250):
                counts = tuple(board.count(unit) for unit in board.units)
                action = rng.choice((board.group, board.split))
                try:
                    action(rng.choice(board.units))
                except ManipulationError:
                    self.assertEqual(tuple(board.count(unit) for unit in board.units), counts)
                self.assertEqual(board.total, value)
                self.assertTrue(all(board.count(unit) >= 0 for unit in board.units))

    def test_unavailable_actions_and_grade_limits_leave_the_mat_unchanged(self):
        board = BaseTenBoard(BaseTenSpec(tens=1, ones=9, maximum=19))
        for action, unit in ((board.add, 1), (board.group, 1), (board.group, 10),
                             (board.split, 1), (board.add, 100), (board.remove, 100)):
            with self.subTest(action=action, unit=unit):
                with self.assertRaises(ManipulationError):
                    action(unit)
                self.assertEqual((board.count(10), board.count(1), board.total), (1, 9, 19))
        board.split(10)
        self.assertEqual(board.count(1), 19)
        board.group(1)
        self.assertEqual((board.count(10), board.count(1)), (1, 9))
        empty = BaseTenBoard(BaseTenSpec())
        with self.assertRaises(ManipulationError):
            empty.remove(1)
        with self.assertRaises(ManipulationError):
            empty.split(100)

    def test_clear_and_reset_do_not_mutate_the_authored_start(self):
        spec = BaseTenSpec(2, 3, 4)
        board = BaseTenBoard(spec)
        board.remove(100)
        board.add(10)
        self.assertEqual(board.total, 144)
        board.clear()
        self.assertEqual(board.total, 0)
        board.reset()
        self.assertEqual((board.count(100), board.count(10), board.count(1)), (2, 3, 4))
        self.assertEqual(spec, BaseTenSpec(2, 3, 4))

    def test_invalid_starts_are_rejected(self):
        for args in ({"ones": -1}, {"tens": True}, {"ones": 20, "maximum": 19},
                     {"hundreds": 1, "maximum": 99}, {"maximum": 1000}):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    BaseTenSpec(**args)

    def test_authored_words_and_visuals_share_the_same_mat_without_using_the_answer(self):
        for grade, skill in ((0, "Tens and Ones"), (1, "Tens and Ones"), (2, "Place Value to 1000")):
            for level in (1, 2, 3):
                for seed in range(30):
                    blocks = ma.generate_question(grade, random.Random(seed), skill,
                                                  difficulty=level, representation="blocks")
                    words = ma.generate_question(grade, random.Random(seed), skill,
                                                 difficulty=level, representation="words")
                    self.assertEqual(blocks.interaction, words.interaction)
                    assert blocks.interaction is not None
                    self.assertEqual((blocks.interaction.tens, blocks.interaction.ones,
                                      blocks.interaction.hundreds), blocks.visual[1:])
                    self.assertEqual(blocks.interaction.maximum, (19, 99, 999)[grade])
        digit_value = ma.generate_question(2, random.Random(3), "Place Value to 1000", difficulty=3)
        assert digit_value.interaction is not None
        self.assertNotEqual(BaseTenBoard(digit_value.interaction).total, int(digit_value.answer))


if __name__ == "__main__":
    unittest.main()
