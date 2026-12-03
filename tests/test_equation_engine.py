from dataclasses import replace
from fractions import Fraction
import itertools
import unittest

from curriculum.equation_engine import (AffineProof, AlgebraicExpression, Equation, Variable,
                                        derive_equation, linear_equation, one_step_equation)
from curriculum.fraction_engine import MAX_EXPRESSION_DEPTH, MAX_EXPRESSION_NODES, RationalTerm
from curriculum.proof_validation import verify_equation_certificate


class EquationEngineTests(unittest.TestCase):
    def test_nested_rational_equation_and_proof_tampering(self):
        x = Variable()
        left = AlgebraicExpression(
            "divide", AlgebraicExpression("add", x, RationalTerm(1, 3)), RationalTerm(3, 2))
        right = AlgebraicExpression(
            "add", AlgebraicExpression("divide", x, RationalTerm(4, 1)), RationalTerm(5, 6))
        equation = Equation(left, right)
        certificate = derive_equation("example", equation)
        self.assertEqual(certificate.answer, Fraction(22, 15))
        self.assertTrue(verify_equation_certificate(certificate))
        child = certificate.left.children[0]
        for damaged in (
            replace(certificate, answer=certificate.answer + 1),
            replace(certificate, preconditions=()),
            replace(certificate, equation=replace(equation, right=RationalTerm(1, 1))),
            replace(certificate, left=replace(certificate.left, rule="multiply")),
            replace(certificate, left=replace(certificate.left, coefficient=certificate.left.coefficient + 1)),
            replace(certificate, left=replace(certificate.left, children=certificate.left.children[:1])),
            replace(certificate, left=replace(certificate.left, children=(
                replace(child, constant=child.constant + 1), certificate.left.children[1]))),
        ):
            with self.subTest(damaged=damaged):
                self.assertFalse(verify_equation_certificate(damaged))

    def test_exhaustive_small_two_sided_equations(self):
        x = Variable()
        for a, b, c, d in itertools.product(range(-2, 3), repeat=4):
            left = AlgebraicExpression(
                "add", AlgebraicExpression("multiply", RationalTerm(a, 2), x), RationalTerm(b, 3))
            right = AlgebraicExpression(
                "subtract", AlgebraicExpression("multiply", RationalTerm(c, 2), x), RationalTerm(d, 3))
            equation = Equation(left, right)
            if a == c:
                with self.assertRaisesRegex(ValueError, "unique"):
                    derive_equation("example", equation)
                continue
            certificate = derive_equation("example", equation)
            expected = Fraction(-d - b, 3) / Fraction(a - c, 2)
            self.assertEqual(certificate.answer, expected)
            self.assertTrue(verify_equation_certificate(certificate))

    def test_rejects_nonunique_nonlinear_and_undefined_equations(self):
        x, zero, one = Variable(), RationalTerm(0, 1), RationalTerm(1, 1)
        for equation, message in (
            (Equation(x, x), "unique"),
            (Equation(AlgebraicExpression("add", x, one), x), "unique"),
            (Equation(AlgebraicExpression("multiply", x, x), one), "Nonlinear"),
            (Equation(AlgebraicExpression("divide", one, x), one), "Variable divisors"),
            (Equation(AlgebraicExpression("divide", x, zero), one), "nonzero"),
        ):
            with self.subTest(equation=equation), self.assertRaisesRegex(ValueError, message):
                derive_equation("example", equation)

        leaf = AffineProof("variable", Fraction(1), Fraction(0))
        fake_nonlinear = AffineProof("multiply", Fraction(1), Fraction(0), (leaf, leaf))
        valid = derive_equation("example", Equation(x, one))
        forged = replace(valid, equation=Equation(AlgebraicExpression("multiply", x, x), one),
                         left=fake_nonlinear)
        self.assertFalse(verify_equation_certificate(forged))

        zero_leaf = AffineProof("rational", Fraction(0), Fraction(0))
        for divisor, divisor_proof in ((zero, zero_leaf), (x, leaf)):
            expression = AlgebraicExpression("divide", x, divisor)
            fake = AffineProof("divide", Fraction(1), Fraction(0), (leaf, divisor_proof))
            self.assertFalse(verify_equation_certificate(
                replace(valid, equation=Equation(expression, one), left=fake)))

    def test_constant_divisor_can_be_a_simplified_expression(self):
        x, one = Variable(), RationalTerm(1, 1)
        divisor = AlgebraicExpression("add", AlgebraicExpression("subtract", x, x), one)
        equation = Equation(AlgebraicExpression("divide", x, divisor), RationalTerm(-3, 2))
        certificate = derive_equation("example", equation)
        self.assertEqual(certificate.answer, Fraction(-3, 2))
        self.assertTrue(verify_equation_certificate(certificate))

    def test_bounds_apply_to_both_sides_and_cyclic_expressions(self):
        x, zero = Variable(), RationalTerm(0, 1)
        expression = x
        proof = AffineProof("variable", Fraction(1), Fraction(0))
        zero_proof = AffineProof("rational", Fraction(0), Fraction(0))
        for _ in range(MAX_EXPRESSION_DEPTH + 1):
            expression = AlgebraicExpression("add", expression, zero)
            proof = AffineProof("add", Fraction(1), Fraction(0), (proof, zero_proof))
        certificate = derive_equation("example", Equation(x, zero))
        with self.assertRaisesRegex(ValueError, "complexity"):
            derive_equation("example", Equation(expression, zero))
        self.assertFalse(verify_equation_certificate(
            replace(certificate, equation=Equation(expression, zero), left=proof)))

        expression = x
        proof = AffineProof("variable", Fraction(1), Fraction(0))
        nodes = 1
        while nodes < MAX_EXPRESSION_NODES:
            expression = AlgebraicExpression("add", expression, expression)
            proof = AffineProof("add", 2 * proof.coefficient, Fraction(0), (proof, proof))
            nodes = 2 * nodes + 1
        with self.assertRaisesRegex(ValueError, "complexity"):
            derive_equation("example", Equation(expression, zero))
        self.assertFalse(verify_equation_certificate(
            replace(certificate, equation=Equation(expression, zero), left=proof)))

        cycle = AlgebraicExpression("add", x, zero)
        object.__setattr__(cycle, "left", cycle)
        with self.assertRaisesRegex(ValueError, "complexity"):
            derive_equation("example", Equation(cycle, zero))
        self.assertFalse(verify_equation_certificate(
            replace(certificate, equation=Equation(cycle, zero), left=proof)))

    def test_one_step_input_validation(self):
        for parameters in ((0, 1, 0, 1, 1), (1, 1, 2, 3, 0), (2, 1, 2, 3, 4),
                           (False, 1, 2, 3, 4), (0, 1, 2)):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                one_step_equation(parameters)

    def test_linear_equation_factory_and_invalid_domains(self):
        for parameters, answer in (((-2, 5, 11), Fraction(-3)),
                                   ((3, -2, 1, 4), Fraction(3)),
                                   ((0, 3, 2, 7), Fraction(-2))):
            certificate = derive_equation("example", linear_equation(parameters))
            self.assertEqual(certificate.answer, answer)
            self.assertTrue(verify_equation_certificate(certificate))
        for parameters in ((1, 2), (1, 2, 3, 4, 5), (True, 2, 3)):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                linear_equation(parameters)
        for parameters in ((0, 2, 2), (1, 2, 1, 4)):
            with self.subTest(parameters=parameters), self.assertRaisesRegex(ValueError, "unique"):
                derive_equation("example", linear_equation(parameters))


if __name__ == "__main__":
    unittest.main()
