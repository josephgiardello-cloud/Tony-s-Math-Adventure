from dataclasses import replace
from fractions import Fraction
import itertools
import unittest
from unittest.mock import patch

from curriculum.equation_engine import (EQUATION_RULES, AffineEquation, AffineProof, AlgebraicExpression,
                                        Equation, EquationTransformation, Variable, apply_equation_rule,
                                        derive_equation, derive_equivalence, linear_equation, one_step_equation)
from curriculum.expressions import BinaryExpression
from curriculum.fraction_engine import (FractionExpression, MAX_EXPRESSION_DEPTH, MAX_EXPRESSION_NODES,
                                        RationalTerm, derive_expression)
from curriculum.proof_validation import verify_equation_certificate, verify_equivalence_certificate


class EquationEngineTests(unittest.TestCase):
    def test_fraction_subtrees_work_in_equations_and_equivalence_without_conversion(self):
        shared = FractionExpression("add", RationalTerm(1, 2), RationalTerm(1, 3))
        self.assertEqual(derive_expression(shared).value, Fraction(5, 6))
        x, three = Variable(), RationalTerm(3, 1)
        left = AlgebraicExpression("multiply", three, BinaryExpression("add", x, shared))
        equation = Equation(left, RationalTerm(5, 1))
        certificate = derive_equation("example", equation)
        self.assertEqual(certificate.answer, Fraction(5, 6))
        self.assertTrue(verify_equation_certificate(certificate))
        distributed = BinaryExpression(
            "add", FractionExpression("multiply", three, x),
            FractionExpression("multiply", three, shared))
        equivalence = derive_equivalence("example", Equation(left, distributed))
        self.assertTrue(equivalence.answer)
        self.assertTrue(verify_equivalence_certificate(equivalence))

        altered = replace(shared, operation="multiply")
        altered_left = replace(left, right=BinaryExpression("add", x, altered))
        self.assertFalse(verify_equation_certificate(
            replace(certificate, equation=replace(equation, left=altered_left))))
        self.assertFalse(verify_equivalence_certificate(
            replace(equivalence, expressions=replace(equivalence.expressions, left=altered_left))))

    def test_shared_fraction_nodes_do_not_bypass_affine_domain_restrictions(self):
        x, one = Variable(), RationalTerm(1, 1)
        valid = derive_equation("example", Equation(x, one))
        leaf = AffineProof("variable", Fraction(1), Fraction(0))
        for expression, message in (
            (FractionExpression("multiply", x, x), "Nonlinear"),
            (FractionExpression("divide", x, x), "Variable divisors"),
        ):
            fake = AffineProof(expression.operation, Fraction(1), Fraction(0), (leaf, leaf))
            with self.subTest(operation=expression.operation):
                with self.assertRaisesRegex(ValueError, message):
                    derive_equation("example", Equation(expression, one))
                self.assertFalse(verify_equation_certificate(
                    replace(valid, equation=Equation(expression, one), left=fake)))

    def test_affine_equivalence_and_counterexamples(self):
        x = Variable()
        distributed = AlgebraicExpression("multiply", RationalTerm(2, 1),
                                          AlgebraicExpression("add", x, RationalTerm(3, 1)))
        equivalent = AlgebraicExpression("add", AlgebraicExpression("multiply", RationalTerm(2, 1), x),
                                         RationalTerm(6, 1))
        certificate = derive_equivalence("6.EE.A.4", Equation(distributed, equivalent))
        self.assertTrue(certificate.answer)
        self.assertIsNone(certificate.counterexample)
        self.assertTrue(verify_equivalence_certificate(certificate))
        for right, witness in (
            (AlgebraicExpression("add", AlgebraicExpression("multiply", RationalTerm(2, 1), x),
                                 RationalTerm(3, 1)), Fraction(0)),
            (AlgebraicExpression("add", AlgebraicExpression("multiply", RationalTerm(3, 1), x),
                                 RationalTerm(6, 1)), Fraction(1)),
        ):
            comparison = derive_equivalence("6.EE.A.4", Equation(distributed, right))
            self.assertFalse(comparison.answer)
            self.assertEqual(comparison.counterexample, witness)
            self.assertTrue(verify_equivalence_certificate(comparison))
            self.assertFalse(verify_equivalence_certificate(replace(comparison, answer=True, counterexample=None)))
            self.assertFalse(verify_equivalence_certificate(replace(comparison, counterexample=None)))
        for damaged in (replace(certificate, answer=False, counterexample=Fraction(0)),
                        replace(certificate, preconditions=()),
                        replace(certificate, left=replace(certificate.left, constant=Fraction(99)))):
            self.assertFalse(verify_equivalence_certificate(damaged))
        with self.assertRaisesRegex(ValueError, "Nonlinear"):
            derive_equivalence("6.EE.A.4", Equation(AlgebraicExpression("multiply", x, x), x))
        with self.assertRaisesRegex(ValueError, "Variable divisors"):
            derive_equivalence("6.EE.A.4", Equation(AlgebraicExpression("divide", x, x), x))

    def test_exhaustive_affine_equivalence_and_witnesses(self):
        x = Variable()
        for a, b, c, d in itertools.product(range(-2, 3), repeat=4):
            left = AlgebraicExpression("add",
                                       AlgebraicExpression("multiply", RationalTerm(a, 2), x),
                                       RationalTerm(b, 3))
            right = AlgebraicExpression("add",
                                        AlgebraicExpression("multiply", RationalTerm(c, 2), x),
                                        RationalTerm(d, 3))
            certificate = derive_equivalence("example", Equation(left, right))
            self.assertEqual(certificate.answer, a == c and b == d)
            self.assertTrue(verify_equivalence_certificate(certificate))
            if not certificate.answer:
                witness = certificate.counterexample
                assert witness is not None
                self.assertNotEqual(Fraction(a, 2) * witness + Fraction(b, 3),
                                    Fraction(c, 2) * witness + Fraction(d, 3))

    def test_registered_rules_apply_to_general_affine_states(self):
        state = AffineEquation(Fraction(-2, 3), Fraction(5, 2), Fraction(1, 4), Fraction(-3))
        for rule in EQUATION_RULES:
            result = apply_equation_rule(rule, state)
            self.assertEqual(result.rule, rule)
            for value in (Fraction(-2), Fraction(0), Fraction(1, 3), Fraction(6)):
                original_difference = (state.left_coefficient * value + state.left_constant -
                                       state.right_coefficient * value - state.right_constant)
                transformed = result.equation
                new_difference = (transformed.left_coefficient * value + transformed.left_constant -
                                  transformed.right_coefficient * value - transformed.right_constant)
                expected = (original_difference / state.left_coefficient
                            if rule == "divide_nonzero_coefficient" else original_difference)
                self.assertEqual(new_difference, expected)
        zero = replace(state, left_coefficient=Fraction(0))
        with self.assertRaisesRegex(ValueError, "precondition"):
            apply_equation_rule("divide_nonzero_coefficient", zero)
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            apply_equation_rule("unknown", state)
        with self.assertRaisesRegex(ValueError, "rational affine"):
            apply_equation_rule("subtract_left_constant", replace(state, left_constant=0))

    def test_transformations_show_equivalent_equations_and_reject_tampering(self):
        x = Variable()
        equation = Equation(
            AlgebraicExpression("add",
                                AlgebraicExpression("multiply", RationalTerm(1, 2), x),
                                RationalTerm(2, 3)),
            AlgebraicExpression("add",
                                AlgebraicExpression("multiply", RationalTerm(3, 2), x),
                                RationalTerm(-1, 3)),
        )
        certificate = derive_equation("example", equation)
        expected = (
            EquationTransformation("subtract_right_variable",
                                   AffineEquation(Fraction(-1), Fraction(2, 3), Fraction(0), Fraction(-1, 3))),
            EquationTransformation("subtract_left_constant",
                                   AffineEquation(Fraction(-1), Fraction(0), Fraction(0), Fraction(-1))),
            EquationTransformation("divide_nonzero_coefficient",
                                   AffineEquation(Fraction(1), Fraction(0), Fraction(0), Fraction(1))),
        )
        self.assertEqual(certificate.transformations, expected)
        self.assertTrue(verify_equation_certificate(certificate))
        for index, step in enumerate(expected):
            for field in ("left_coefficient", "left_constant", "right_coefficient", "right_constant"):
                altered = replace(step.equation, **{field: getattr(step.equation, field) + 1})
                steps = list(expected)
                steps[index] = replace(step, equation=altered)
                with self.subTest(index=index, field=field):
                    self.assertFalse(verify_equation_certificate(
                        replace(certificate, transformations=tuple(steps))))
            steps = list(expected)
            steps[index] = replace(step, rule="invalid")
            self.assertFalse(verify_equation_certificate(replace(certificate, transformations=tuple(steps))))
        for steps in ((), expected[:-1], expected[::-1]):
            self.assertFalse(verify_equation_certificate(replace(certificate, transformations=steps)))

    def test_verifier_does_not_trust_registry_implementation(self):
        def incorrect_transform(state: AffineEquation) -> AffineEquation:
            return replace(state, right_constant=state.right_constant + 1)

        broken_rule = replace(EQUATION_RULES["subtract_right_variable"], transform=incorrect_transform)
        rules = dict(EQUATION_RULES, subtract_right_variable=broken_rule)
        with patch("curriculum.equation_engine.EQUATION_RULES", rules):
            certificate = derive_equation("example", linear_equation((2, 1, 7)))
        self.assertEqual(certificate.answer, Fraction(3))
        self.assertFalse(verify_equation_certificate(certificate))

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
            for value in (Fraction(0), Fraction(1, 3), expected, expected + 1):
                original = Fraction(a, 2) * value + Fraction(b, 3) == (
                    Fraction(c, 2) * value - Fraction(d, 3))
                for step in certificate.transformations:
                    state = step.equation
                    transformed = state.left_coefficient * value + state.left_constant == (
                        state.right_coefficient * value + state.right_constant)
                    self.assertEqual(transformed, original)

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
