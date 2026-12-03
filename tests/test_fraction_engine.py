from dataclasses import replace
from fractions import Fraction
import itertools
import unittest
from unittest.mock import patch

from curriculum.assessment_validation import verify_fraction_product_certificate
from curriculum.equation_engine import AlgebraicExpression
from curriculum.expressions import BinaryExpression, Variable
from curriculum.fraction_engine import (ARITHMETIC_RULES, ArithmeticProof, FractionExpression,
                                        MAX_EXPRESSION_DEPTH, MAX_EXPRESSION_NODES, RationalTerm,
                                        apply_arithmetic_rule, derive_expression, derive_product)
from curriculum.proof_validation import verify_arithmetic_proof


class ArithmeticProofTests(unittest.TestCase):
    def test_closed_trees_are_shared_with_the_algebraic_engine(self):
        half, third = RationalTerm(1, 2), RationalTerm(1, 3)
        expression = BinaryExpression(
            "divide", AlgebraicExpression("add", half, FractionExpression(
                "multiply", third, RationalTerm(3, 2))), RationalTerm(3, 4))
        proof = derive_expression(expression)
        self.assertEqual(proof.value, Fraction(4, 3))
        self.assertTrue(verify_arithmetic_proof(proof, expression))

    def test_shared_symbolic_trees_are_not_closed_arithmetic_proofs(self):
        variable, half = Variable(), RationalTerm(1, 2)
        expression = BinaryExpression("add", variable, half)
        fake_variable = ArithmeticProof(variable, "rational", Fraction(0))
        fake_sum = ArithmeticProof(expression, "add", Fraction(1, 2),
                                   (fake_variable, derive_expression(half)))
        for tree, fake in ((variable, fake_variable), (expression, fake_sum)):
            with self.subTest(expression=tree):
                with self.assertRaisesRegex(ValueError, "Unsupported arithmetic expression"):
                    derive_expression(tree)
                self.assertFalse(verify_arithmetic_proof(fake, tree))

    def test_registered_operations_preserve_exact_values_and_written_steps(self):
        terms = [RationalTerm(n, d) for n, d in itertools.product(range(-2, 3), range(1, 4))]
        for left, right in itertools.product(terms, repeat=2):
            x, y = Fraction(left.numerator, left.denominator), Fraction(right.numerator, right.denominator)
            for rule in ARITHMETIC_RULES:
                if rule == "divide" and not y:
                    with self.assertRaisesRegex(ValueError, "nonzero"):
                        apply_arithmetic_rule(rule, left, right)
                    continue
                result = apply_arithmetic_rule(rule, left, right)
                expected = (x + y if rule == "add" else x - y if rule == "subtract"
                            else x * y if rule == "multiply" else x / y)
                self.assertEqual(Fraction(result.numerator, result.denominator), expected)
        self.assertEqual(apply_arithmetic_rule("add", RationalTerm(1, 6), RationalTerm(2, 6)),
                         RationalTerm(3, 6))
        self.assertEqual(apply_arithmetic_rule("multiply", RationalTerm(2, 6), RationalTerm(3, 4)),
                         RationalTerm(6, 24))
        self.assertEqual(apply_arithmetic_rule("divide", RationalTerm(1, 2), RationalTerm(-3, 4)),
                         RationalTerm(-4, 6))
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            apply_arithmetic_rule("unknown", RationalTerm(1, 2), RationalTerm(1, 3))
        invalid = RationalTerm(1, 2)
        object.__setattr__(invalid, "denominator", 0)
        with self.assertRaisesRegex(ValueError, "positive denominators"):
            apply_arithmetic_rule("add", invalid, RationalTerm(1, 2))

    def test_independent_verifier_rejects_broken_registry_rule(self):
        def incorrect_product(left: RationalTerm, right: RationalTerm) -> RationalTerm:
            return RationalTerm(left.numerator * right.numerator + 1, left.denominator * right.denominator)

        broken = replace(ARITHMETIC_RULES["multiply"], transform=incorrect_product)
        rules = dict(ARITHMETIC_RULES, multiply=broken)
        with patch("curriculum.fraction_engine.ARITHMETIC_RULES", rules):
            certificate = derive_product("example", (1, 2, 2, 3))
        expression = FractionExpression("multiply", RationalTerm(1, 2), RationalTerm(2, 3))
        self.assertFalse(verify_arithmetic_proof(certificate.proof, expression))
        self.assertFalse(verify_fraction_product_certificate(certificate, "example", (1, 2, 2, 3)))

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

    def test_verifier_rejects_malformed_proof_and_input(self):
        term = RationalTerm(1, 2)
        leaf = derive_expression(term)
        malformed_leaf = replace(leaf)
        object.__setattr__(malformed_leaf, "children", None)
        self.assertFalse(verify_arithmetic_proof(malformed_leaf, term))
        expression = FractionExpression("add", term, term)
        malformed_tree = replace(derive_expression(expression))
        object.__setattr__(malformed_tree, "children", None)
        self.assertFalse(verify_arithmetic_proof(malformed_tree, expression))
        malformed_term = RationalTerm(1, 2)
        object.__setattr__(malformed_term, "numerator", True)
        self.assertFalse(verify_arithmetic_proof(leaf, malformed_term))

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
