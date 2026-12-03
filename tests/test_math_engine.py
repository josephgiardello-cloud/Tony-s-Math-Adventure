from dataclasses import replace
from fractions import Fraction
import itertools
import unittest
from unittest.mock import patch

from curriculum.equation_engine import derive_equation
from curriculum.expressions import (
    BinaryExpression, Equation, FunctionExpression, PowerExpression, RationalTerm, Variable,
    format_expression,
)
from curriculum.math_engine import (
    ChallengeForm, MathematicalEngine, SkillBlueprint, parse_equation, parse_expression,
)
from curriculum.linear_systems import Matrix, ROW_RULES, RowOperation
from curriculum.skill_engine import SkillEngine
from curriculum.symbolic import (
    DomainCondition, RationalForm, RULE_REGISTRY, UnsupportedMathematics,
)


class GeneralMathematicalEngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = MathematicalEngine()

    def test_exact_decimal_arithmetic_and_registered_functions(self):
        for source, value in (
            ("0.1+0.2", Fraction(3, 10)), ("1e-3 + 0.002", Fraction(3, 1000)),
            ("abs(-3/2)", Fraction(3, 2)), ("sqrt(4/9)", Fraction(2, 3)),
            ("min(2/3, 3/4)", Fraction(2, 3)), ("max(-2, -3)", Fraction(-2)),
            ("(2/3)**-3", Fraction(27, 8)),
            ("sqrt(2)**2", Fraction(2)), ("sqrt(2)*sqrt(2)", Fraction(2)),
            ("2**+3", Fraction(8)),
        ):
            with self.subTest(source=source):
                result = self.engine.evaluate(source)
                self.assertEqual(result.value, value)
                self.assertTrue(self.engine.verify(result.certificate))
        irrational = self.engine.evaluate("sqrt(2)")
        self.assertEqual(irrational.expression, FunctionExpression("sqrt", (RationalTerm(2, 1),)))
        with self.assertRaises(UnsupportedMathematics):
            _ = irrational.value
        self.assertEqual(self.engine.evaluate("1/sqrt(2)").conditions, ())
        with self.assertRaisesRegex(UnsupportedMathematics, "domain conditions"):
            self.engine.evaluate("1/(sqrt(8)-2*sqrt(2))")

    def test_multivariable_distribution_and_exact_rational_identities(self):
        for left, right in (
            ("(x+y)**3", "x**3+3*x**2*y+3*x*y**2+y**3"),
            ("(a+b)*(a-b)", "a**2-b**2"),
            ("x/y + y/x", "(x**2+y**2)/(x*y)"),
            ("(x**2-1)/(x-1)", "x+1"),
            ("sqrt(x+y)", "sqrt(y+x)"),
            ("abs(x)+abs(x)", "2*abs(x)"),
        ):
            with self.subTest(left=left):
                result = self.engine.equivalent(left, right)
                self.assertEqual(result.status, "equal")
                self.assertTrue(self.engine.verify(result.difference.certificate))
        self.assertEqual(self.engine.equivalent("x+y", "x-y").status, "different")
        self.assertEqual(self.engine.equivalent("abs(x)**2", "x**2").status, "undetermined")
        self.assertEqual(self.engine.equivalent("x/sqrt(-x**2)", "0").status, "undetermined")

    def test_domains_survive_cancellation_and_zero_multiplication(self):
        for source in ("x/x", "0*(1/x)", "x**0", "x**-1"):
            result = self.engine.simplify(source)
            self.assertIn(DomainCondition("nonzero", Variable()), result.conditions)
            with self.assertRaises((ValueError, UnsupportedMathematics)):
                _ = result.value
            with self.subTest(source=source), self.assertRaises(ValueError):
                self.engine.evaluate(source, {"x": 0})
        result = self.engine.simplify("(x**2-1)/(x-1)")
        self.assertEqual(self.engine.evaluate(result.expression, {"x": 1}).value, 2)
        self.assertEqual(len(result.conditions), 1)
        with self.assertRaises(ValueError):
            self.engine.evaluate("(x**2-1)/(x-1)", {"x": 1})
        for source in ("1/(x-x)", "sqrt(-1)", "0**0", "0**-1"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                self.engine.simplify(source)

    def test_simultaneous_substitution_and_named_variable_solving(self):
        result = self.engine.substitute("x+y", {"x": Variable("y"), "y": 2})
        self.assertEqual(self.engine.evaluate(result.expression, {"y": 3}).value, 5)
        self.assertEqual(self.engine.evaluate("(a+b)*(a-b)", {"a": Fraction(3, 2), "b": Fraction(1, 3)}).value,
                         Fraction(77, 36))
        solution = self.engine.solve("a*distance+b=c", "distance", bindings={"a": 2, "b": 1, "c": 7})
        self.assertEqual(solution.values, (RationalTerm(3, 1),))
        with self.assertRaisesRegex(ValueError, "Legacy affine"):
            derive_equation("example", Equation(Variable("y"), RationalTerm(3, 1)))
        with self.assertRaises(ValueError):
            self.engine.solve("x=1", bindings={"x": 2})
        with self.assertRaises(UnsupportedMathematics):
            self.engine.solve("a*x=1")
        with self.assertRaises(ValueError):
            self.engine.evaluate("x+1")
        self.assertRaises(ValueError, self.engine.evaluate, "x", {"x": 0.5})

    def test_complete_real_solution_sets_and_original_domain_exclusions(self):
        for equation, kind, expected in (
            ("2*x+1=7", "finite", (RationalTerm(3, 1),)),
            ("x**2-3*x+2=0", "finite", (RationalTerm(1, 1), RationalTerm(2, 1))),
            ("x**2=0", "finite", (RationalTerm(0, 1),)),
            ("x**2+1=0", "none", ()),
            ("x=x", "all", ()),
            ("x=x+1", "none", ()),
            ("(x**2-1)/(x-1)=0", "finite", (RationalTerm(-1, 1),)),
            ("x/(1/x)=0", "none", ()),
            ("(x**2-2)**2/(x**2-2)=0", "none", ()),
            ("x/x=1", "all", ()),
        ):
            with self.subTest(equation=equation):
                result = self.engine.solve(equation)
                self.assertEqual(result.kind, kind)
                self.assertEqual(set(result.values), set(expected))
                self.assertTrue(self.engine.verify(result.certificate))
        irrational = self.engine.solve("x**2-2=0")
        self.assertEqual(irrational.kind, "finite")
        self.assertEqual(len(irrational.values), 2)
        self.assertTrue(self.engine.verify(irrational.certificate))
        with self.assertRaises(UnsupportedMathematics):
            self.engine.solve("x**3=1")

    def test_linear_systems_have_verified_unique_parametric_or_empty_solution_sets(self):
        unique = self.engine.solve_system(("2*x+y=7", "x-y=2"))
        self.assertEqual(unique.kind, "unique")
        self.assertEqual(dict(unique.values), {"x": RationalTerm(3, 1), "y": RationalTerm(1, 1)})
        infinite = self.engine.solve_system(("x+2*y=3", "2*x+4*y=6"))
        self.assertEqual(infinite.kind, "infinite")
        for value in range(-3, 4):
            bindings = {name: self.engine.evaluate(expr, {"y": value}).value for name, expr in infinite.values}
            self.assertEqual(bindings["x"] + 2 * bindings["y"], 3)
        none = self.engine.solve_system(("x+y=1", "x+y=2"))
        self.assertEqual(none.kind, "none")
        self.assertEqual(none.values, ())
        swap = self.engine.solve_system(("y=1", "x=2"))
        self.assertTrue(any(step.operation.rule == "matrix.swap" for step in swap.certificate.steps))
        for result in (unique, infinite, none, swap):
            self.assertTrue(self.engine.verify(result.certificate))
            self.assertTrue(self.engine.explain(result))
        for source in (("x*y=1",), ("1/x+y=1",)):
            with self.assertRaises(UnsupportedMathematics):
                self.engine.solve_system(source)

    def test_linear_system_checker_rejects_bad_row_operations_and_missing_solution_parameters(self):
        certificate = self.engine.solve_system(("2*x+y=7", "x-y=2")).certificate
        step = certificate.steps[0]
        for damaged in (
            replace(certificate, reduced=((Fraction(0),),)),
            replace(certificate, solutions=certificate.solutions[:1]),
            replace(certificate, kind="infinite"),
            replace(certificate, variables=("x", "z")),
            replace(certificate, equations=(parse_equation("x=99"), *certificate.equations[1:])),
            replace(certificate, steps=(replace(step, operation=replace(step.operation, factor=Fraction(0))),
                                        *certificate.steps[1:])),
        ):
            self.assertFalse(self.engine.verify(damaged))

    def test_linear_systems_preserve_known_fractional_solutions_for_small_invertible_matrices(self):
        x, y = Fraction(3, 2), Fraction(-2, 3)
        for a, b, c, d in itertools.product(range(-1, 2), repeat=4):
            if a * d == b * c:
                continue
            result = self.engine.solve_system((f"({a})*x+({b})*y={a*x+b*y}",
                                               f"({c})*x+({d})*y={c*x+d*y}"), variables=("y", "x"))
            self.assertEqual(dict(result.values), {"x": RationalTerm(3, 2), "y": RationalTerm(-2, 3)})
        valid = self.engine.solve_system(("2*x+y=7", "x-y=2"))

        def incorrect(matrix: Matrix, _: RowOperation) -> Matrix:
            return matrix

        broken = replace(ROW_RULES["matrix.scale"], transform=incorrect)
        with patch("curriculum.linear_systems.ROW_RULES", dict(ROW_RULES, **{"matrix.scale": broken})):
            self.assertTrue(self.engine.verify(valid.certificate))
            with self.assertRaisesRegex(ArithmeticError, "Independent linear-system"):
                self.engine.solve_system(("2*x+y=7", "x-y=2"))

    def test_small_quadratics_against_independently_constructed_rational_roots(self):
        for first, second, factor in itertools.product(range(-3, 4), range(-3, 4), (-2, 1, 3)):
            equation = f"{factor}*(x-({first}/2))*(x-({second}/3))=0"
            result = self.engine.solve(equation)
            expected = {RationalTerm(value.numerator, value.denominator)
                        for value in (Fraction(first, 2), Fraction(second, 3))}
            self.assertEqual(set(result.values), expected, equation)
            self.assertTrue(self.engine.verify(result.certificate))

    def test_expanded_polynomials_preserve_evaluation_on_small_exact_grid(self):
        for power in range(1, 6):
            expanded = self.engine.expand(f"(x+y)**{power}")
            for x, y in itertools.product(range(-2, 3), repeat=2):
                value = self.engine.evaluate(expanded.expression, {"x": Fraction(x, 2), "y": Fraction(y, 3)}).value
                self.assertEqual(value, (Fraction(x, 2) + Fraction(y, 3)) ** power)

    def test_proof_verification_does_not_trust_registry_or_generator(self):
        valid = self.engine.simplify("(x+1)**2")
        with patch("curriculum.symbolic.rewrite", side_effect=AssertionError("generator called")):
            self.assertTrue(self.engine.verify(valid.certificate))
        def incorrect(_: object) -> RationalForm:
            return RationalForm({(): Fraction(999)}, {(): Fraction(1)})

        broken = replace(RULE_REGISTRY["arithmetic.add"], transform=incorrect)
        with patch("curriculum.symbolic.RULE_REGISTRY", dict(RULE_REGISTRY, **{"arithmetic.add": broken})):
            self.assertTrue(self.engine.verify(valid.certificate))
            with self.assertRaisesRegex(ArithmeticError, "Independent symbolic"):
                self.engine.evaluate("1+2")

    def test_every_proof_field_and_solution_completeness_are_checked(self):
        result = self.engine.simplify("(x+1)/x")
        certificate = result.certificate
        last = certificate.steps[-1]
        for damaged in (
            replace(certificate, conditions=()),
            replace(certificate, conclusion=RationalTerm(99, 1)),
            replace(certificate, source=Variable("y")),
            replace(certificate, steps=certificate.steps[:-1]),
            replace(certificate, steps=(*certificate.steps[:-1], replace(last, rule="unknown"))),
            replace(certificate, steps=(*certificate.steps[:-1], replace(last, premises=(0, 999)))),
            replace(certificate, steps=(*certificate.steps[:-1], replace(last, conditions=()))),
            replace(certificate, bindings=(("x", RationalTerm(0, 1)),)),
        ):
            with self.subTest(certificate=damaged):
                self.assertFalse(self.engine.verify(damaged))
        solution = self.engine.solve("x**2-2=0").certificate
        for damaged in (
            replace(solution, candidates=solution.candidates[:1], values=solution.values[:1]),
            replace(solution, values=solution.values[:1]),
            replace(solution, values=(RationalTerm(0, 1),)),
            replace(solution, candidates=(solution.candidates[0], solution.candidates[0])),
            replace(solution, kind="all"),
            replace(solution, root_derivations=()),
            replace(solution, equation=parse_equation("x**2=3")),
            replace(solution, variable="y"),
        ):
            self.assertFalse(self.engine.verify(damaged))

    def test_rewrites_cannot_introduce_hidden_undefined_subexpressions(self):
        certificate = self.engine.simplify("1").certificate
        for after in (
            parse_expression("x/x"),
            parse_expression("sqrt(x)-sqrt(x)+1"),
            parse_expression("x**0"),
            parse_expression("(x+1)/(x+1)"),
        ):
            step = replace(certificate.steps[0], after=after)
            self.assertFalse(self.engine.verify(replace(certificate, steps=(step,), conclusion=after)))

    def test_geometry_formulas_and_skill_blueprints_use_the_common_engine(self):
        self.assertEqual(self.engine.formula("rectangle.area", {"length": 3, "width": Fraction(5, 2)}).value,
                         Fraction(15, 2))
        self.assertEqual(self.engine.formula("triangle.area", {"base": 3, "height": 5}).value, Fraction(15, 2))
        self.assertEqual(self.engine.formula("right_triangle.hypotenuse", {"a": 3, "b": 4}).value, 5)
        with self.assertRaises(ValueError):
            self.engine.formula("rectangle.area", {"length": -1, "width": 2})
        with self.assertRaises(ValueError):
            self.engine.formula("rectangle.area", {"length": 2})
        blueprint = SkillBlueprint("authored.example", (
            ChallengeForm("evaluate", "evaluate", parse_expression("a*(b+1)")),
            ChallengeForm("equation", "solve", parse_equation("a*x=b")),
        ), (("a", (Fraction(1), Fraction(2), Fraction(3))), ("b", (Fraction(2), Fraction(4)))))
        for seed in range(10):
            first = self.engine.challenge(blueprint, seed=seed)
            second = self.engine.challenge(blueprint, seed=seed)
            self.assertEqual(first, second)
            self.assertTrue(self.engine.verify(first.solution.certificate))
        self.assertEqual(self.engine.challenge(blueprint, seed=3, form_id="equation").form_id, "equation")
        with self.assertRaises(ValueError):
            self.engine.challenge(blueprint, seed=1, form_id="unknown")
        self.assertEqual(SkillEngine(()).math.evaluate("1/2+1/3").value, Fraction(5, 6))

    def test_parser_and_complexity_limits_reject_unsupported_or_executable_input(self):
        for source in (
            "__import__('os')", "x.real", "[x for x in y]", "lambda: 1", "True", "sqrt(x, y)",
            "sin(x)", "x**y", "x^2", "x**1000000000", "1e999999999", "max(x, y, z)",
            "x" * 65, "1" * 4097, "(" * 1000 + "1" + ")" * 1000,
        ):
            with self.subTest(source=source[:60]), self.assertRaises(ValueError):
                self.engine.simplify(source)
        for source in ("(a+b+c+d+e+f)**8", "(x**64)**64"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                self.engine.expand(source)
        cycle = BinaryExpression("add", RationalTerm(1, 1), RationalTerm(1, 1))
        object.__setattr__(cycle, "left", cycle)
        with self.assertRaises(ValueError):
            self.engine.simplify(cycle)
        self.assertIn("arithmetic.multiply", self.engine.rules)
        self.assertIn("power.integer", self.engine.rules)
        self.assertIn("sqrt", format_expression(PowerExpression(FunctionExpression("sqrt", (Variable(),)), 2)))


if __name__ == "__main__":
    unittest.main()
