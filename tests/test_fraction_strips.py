from fractions import Fraction
import random
import re
import unittest

import math_adventure as ma
from manipulatives import FractionStrip, FractionStripBoard, FractionStripSpec, ManipulationError


class FractionStripTests(unittest.TestCase):
    def test_repartitioning_is_exact_and_failed_trades_leave_the_amount_unchanged(self):
        allowed = tuple(range(1, 33))
        for denominator in range(1, 33):
            for numerator in range(denominator + 1):
                initial = FractionStrip(numerator, denominator)
                board = FractionStripBoard(FractionStripSpec(initial, FractionStrip(0, 1), allowed))
                for target in allowed:
                    before = board.strip(0)
                    expected = initial.value * target
                    if expected.denominator == 1:
                        board.repartition(0, target)
                        self.assertEqual(board.strip(0).numerator, expected.numerator)
                        self.assertEqual(board.strip(0).value, initial.value)
                    else:
                        with self.assertRaises(ManipulationError):
                            board.repartition(0, target)
                        self.assertEqual(board.strip(0), before)

    def test_comparison_and_matching_use_value_not_numerator_or_denominator_size(self):
        cases = ((1, 3, 2, 6, "="), (1, 3, 1, 4, ">"), (2, 3, 3, 4, "<"),
                 (0, 2, 0, 3, "="), (2, 2, 4, 4, "="), (1, 31, 1, 32, ">"))
        for n1, d1, n2, d2, relation in cases:
            board = FractionStripBoard(FractionStripSpec(
                FractionStrip(n1, d1), FractionStrip(n2, d2), tuple(sorted({d1, d2}))))
            self.assertEqual(board.relation, relation)
            if relation == "=":
                board.check_match()
            else:
                with self.assertRaises(ManipulationError):
                    board.check_match()
        board = FractionStripBoard(FractionStripSpec(FractionStrip(1, 2), FractionStrip(1, 2), (2, 4)))
        with self.assertRaisesRegex(ManipulationError, "different partitions"):
            board.check_match()

    def test_build_clear_and_reset_keep_rows_separate_and_reject_out_of_range_input(self):
        spec = FractionStripSpec(FractionStrip(1, 2), FractionStrip(3, 4), (1, 2, 3, 4, 6, 8))
        board = FractionStripBoard(spec)
        board.set_numerator(0, 2)
        self.assertEqual(board.strip(0).value, 1)
        self.assertEqual(board.strip(1), spec.right)
        for value in (-1, 3, True, 0.5):
            with self.assertRaises(ManipulationError):
                board.set_numerator(0, value)
            self.assertEqual(board.strip(0).value, 1)
        with self.assertRaises(ManipulationError):
            board.repartition(0, 5)
        with self.assertRaises(ManipulationError):
            board.clear(2)
        board.clear(1)
        self.assertEqual(board.strip(1), FractionStrip(0, 4))
        board.reset()
        self.assertEqual((board.strip(0), board.strip(1)), (spec.left, spec.right))

    def test_invalid_specs_are_rejected_instead_of_truncated_or_rounded(self):
        for numerator, denominator in ((-1, 2), (3, 2), (1, 0), (1, 33), (True, 2), (1, True)):
            with self.assertRaises(ValueError):
                FractionStrip(numerator, denominator)
        for denominators in ((), (2, 2), (4, 2), (2, True), (2, 33), (1, 3)):
            with self.assertRaises(ValueError):
                FractionStripSpec(FractionStrip(1, 2), FractionStrip(0, 2), denominators)

    def test_authored_metadata_represents_question_operands_and_equivalence_targets(self):
        for grade, skill in ((3, "Unit Fractions"), (3, "Equivalent Fractions"), (3, "Compare Fractions"),
                            (4, "Equivalent Fractions"), (4, "Compare Fractions")):
            for seed in range(60):
                question = ma.generate_question(grade, random.Random(seed), skill)
                spec = question.fraction_interaction
                assert spec is not None
                pairs = [(int(n), int(d)) for n, d in re.findall(r"(\d+)/(\d+)", question.prompt)]
                if skill == "Unit Fractions":
                    denominator = re.search(r"cut into (\d+) equal", question.prompt)
                    assert denominator is not None
                    self.assertEqual(spec.left, FractionStrip(1, int(denominator[1])))
                    self.assertEqual(spec.left.value, Fraction(question.answer))
                elif skill == "Equivalent Fractions":
                    self.assertEqual(spec.left, FractionStrip(*pairs[0]))
                    self.assertEqual(spec.left.value, Fraction(question.answer))
                    target = re.search(r"denominator (\d+)", question.prompt)
                    if target:
                        self.assertEqual(spec.right.denominator, int(target[1]))
                    self.assertEqual((spec.left.value * spec.right.denominator).denominator, 1)
                else:
                    self.assertEqual((spec.left, spec.right), (FractionStrip(*pairs[0]), FractionStrip(*pairs[1])))
                    self.assertEqual(FractionStripBoard(spec).relation, question.answer)
                if skill != "Compare Fractions":
                    self.assertEqual(spec.right.numerator, 0)
                self.assertIsNone(question.interaction)
        for grade, skill in ((2, "Place Value to 1000"), (3, "Whole Numbers Fractions"),
                            (4, "Add Subtract Like Fractions"), (5, "Add Unlike Fractions")):
            self.assertIsNone(ma.generate_question(grade, random.Random(1), skill).fraction_interaction)


if __name__ == "__main__":
    unittest.main()
