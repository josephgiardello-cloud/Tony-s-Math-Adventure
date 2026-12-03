from dataclasses import replace
from fractions import Fraction
import itertools
import unittest

from curriculum.fraction_engine import (ArithmeticProof, FractionExpression, MAX_EXPRESSION_DEPTH,
                                        MAX_EXPRESSION_NODES, RationalTerm, derive_expression)
from curriculum.proof_validation import verify_arithmetic_proof


class ArithmeticProofTests(unittest.TestCase):
    def test_nested_expression_and_each_intermediate_are_checked(self):
        half, third, three_quarters = RationalTerm(1, 2), RationalTerm(1, 3), RationalTerm(3, 4)
        numerator = FractionExpression("add", half, third)
        denominator = FractionExpression("subtract", three_quarters, half)
        expression = FractionExpression("divide", numerator, denominator)
        proof = derive_expression(expression)
        self.assertEqual(proof.value, Fraction(10, 3))
        self.assertTrue(verify_arithmetic_proof(proof, expression))

        child = proof.children[0]
        incorrect_child = replace(child, value=child.value + 1)
        for modified in (
            replace(proof, value=proof.value + 1),
            replace(proof, rule="multiply"),
            replace(proof, children=(incorrect_child, proof.children[1])),
            replace(proof, children=proof.children[:1]),
            replace(proof, expression=FractionExpression("multiply", numerator, denominator)),
            replace(proof, children=(proof.children[1], proof.children[0])),
        ):
            with self.subTest(proof=modified):
                self.assertFalse(verify_arithmetic_proof(modified, expression))
        self.assertFalse(verify_arithmetic_proof(None, expression))

    def test_exhaustive_small_rational_operations(self):
        terms = [RationalTerm(n, d) for n, d in itertools.product(range(-2, 3), range(1, 4))]
        for left, right in itertools.product(terms, repeat=2):
            x, y = Fraction(left.numerator, left.denominator), Fraction(right.numerator, right.denominator)
            for operation in ("add", "subtract", "multiply", "divide"):
                expression = FractionExpression(operation, left, right)
                if operation == "divide" and not y:
                    with self.assertRaises(ValueError):
                        derive_expression(expression)
                    continue
                expected = (x + y if operation == "add" else x - y if operation == "subtract"
                            else x * y if operation == "multiply" else x / y)
                proof = derive_expression(expression)
                self.assertEqual(proof.value, expected)
                self.assertTrue(verify_arithmetic_proof(proof, expression))

    def test_verifier_rejects_division_by_zero_even_with_a_supplied_result(self):
        left, zero = RationalTerm(1, 2), RationalTerm(0, 3)
        expression = FractionExpression("divide", left, zero)
        fake = ArithmeticProof(expression, "divide", Fraction(1),
                               (derive_expression(left), derive_expression(zero)))
        self.assertFalse(verify_arithmetic_proof(fake, expression))
        with self.assertRaisesRegex(ValueError, "nonzero"):
            derive_expression(expression)

    def test_complexity_limits_are_enforced_by_both_paths(self):
        term = RationalTerm(1, 1)
        expression = term
        proof = derive_expression(term)
        for _ in range(MAX_EXPRESSION_DEPTH + 1):
            expression = FractionExpression("add", expression, term)
            proof = ArithmeticProof(expression, "add", proof.value + 1, (proof, derive_expression(term)))
        with self.assertRaisesRegex(ValueError, "complexity"):
            derive_expression(expression)
        self.assertFalse(verify_arithmetic_proof(proof, expression))

        expression = term
        proof = derive_expression(term)
        nodes = 1
        while nodes <= MAX_EXPRESSION_NODES:
            expression = FractionExpression("add", expression, expression)
            proof = ArithmeticProof(expression, "add", 2 * proof.value, (proof, proof))
            nodes = 2 * nodes + 1
        with self.assertRaisesRegex(ValueError, "complexity"):
            derive_expression(expression)
        self.assertFalse(verify_arithmetic_proof(proof, expression))


if __name__ == "__main__":
    unittest.main()
