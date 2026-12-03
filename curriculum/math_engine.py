"""General-purpose exact symbolic mathematics on the shared expression model."""
from __future__ import annotations

import ast
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
import random
import re
from types import MappingProxyType
from typing import Literal

from . import domain_models
from .domain_models import DomainCertificate
from .derivations import SolutionStep, render_certificate
from .expressions import (
    BinaryExpression, Equation, Expression, FunctionExpression, PowerExpression, RationalTerm, Variable,
    expression_children, format_expression, validate_expression,
)
from .linear_systems import ROW_RULES, SystemCertificate, SystemResult, solve_linear_system
from .symbolic import (
    DomainCondition, RewriteCertificate, RULE_REGISTRY as RULE_REGISTRY, UnsupportedMathematics,
    free_variables, polynomial_coefficients, rewrite, substitute_tree,
)


ExactInput = int | Fraction | Expression


def _is_text(value: object) -> bool:
    return isinstance(value, str)


def _is_equation(value: object) -> bool:
    return isinstance(value, Equation)


def _term(value: Fraction | int) -> RationalTerm:
    if type(value) is not int and not isinstance(value, Fraction):
        raise ValueError("Mathematical values must be exact integers or fractions, not floats or booleans")
    fraction = Fraction(value)
    return RationalTerm(fraction.numerator, fraction.denominator)


def _bindings(values: Mapping[str, ExactInput] | None) -> tuple[tuple[str, Expression], ...]:
    result: list[tuple[str, Expression]] = []
    for name, value in (() if values is None else values.items()):
        Variable(name)
        expression = _term(value) if type(value) is int or isinstance(value, Fraction) else value
        if not isinstance(expression, (RationalTerm, Variable, BinaryExpression, PowerExpression, FunctionExpression)):
            raise ValueError("Substitution values must be exact mathematical objects")
        validate_expression(expression)
        result.append((name, expression))
    return tuple(sorted(result))


def parse_expression(source: str) -> Expression:
    """Parse a small mathematical language without eval, imports, attributes or executable code."""
    if not _is_text(source) or not source.strip() or len(source) > 4096:
        raise ValueError("A mathematical expression must contain 1 through 4096 characters")
    try:
        tree = ast.parse(source.strip(), mode="eval")
    except (SyntaxError, RecursionError) as error:
        raise ValueError("Invalid mathematical expression") from error
    if sum(1 for _ in ast.walk(tree)) > 1024:
        raise ValueError("Expression exceeds the supported complexity")

    def convert(node: ast.AST) -> Expression:
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return _term(node.value)
        if isinstance(node, ast.Constant) and type(node.value) is float:
            segment = ast.get_source_segment(source.strip(), node)
            if segment is None or len(segment) > 128:
                raise ValueError("Invalid exact decimal")
            exponent = re.search(r"[eE]([+-]?[0-9_]+)$", segment)
            if exponent is not None and abs(int(exponent.group(1).replace("_", ""))) > 1000:
                raise ValueError("Decimal exponent exceeds the supported complexity")
            try:
                value = Fraction(segment)
            except (ValueError, ZeroDivisionError, OverflowError) as error:
                raise ValueError("Invalid exact decimal") from error
            return _term(value)
        if isinstance(node, ast.Name):
            return Variable(node.id)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            value = convert(node.operand)
            return BinaryExpression("multiply", RationalTerm(-1, 1), value) if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Pow):
                exponent = node.right
                sign = 1
                if isinstance(exponent, ast.UnaryOp) and isinstance(exponent.op, (ast.USub, ast.UAdd)):
                    exponent, sign = exponent.operand, -1 if isinstance(exponent.op, ast.USub) else 1
                if not isinstance(exponent, ast.Constant) or type(exponent.value) is not int:
                    raise UnsupportedMathematics("Powers require a literal integer exponent")
                return PowerExpression(convert(node.left), sign * exponent.value)
            operations: dict[type[ast.operator], Literal["add", "subtract", "multiply", "divide"]] = {
                ast.Add: "add", ast.Sub: "subtract", ast.Mult: "multiply", ast.Div: "divide"}
            operation = operations.get(type(node.op))
            if operation is not None:
                return BinaryExpression(operation, convert(node.left), convert(node.right))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            return FunctionExpression(node.func.id, tuple(convert(arg) for arg in node.args))
        raise UnsupportedMathematics("Only numbers, variables, arithmetic, integer powers and registered functions are allowed")

    try:
        expression = convert(tree.body)
    except RecursionError as error:
        raise ValueError("Expression exceeds the supported complexity") from error
    validate_expression(expression)
    return expression


def parse_equation(source: str) -> Equation:
    if not _is_text(source) or source.count("=") != 1:
        raise ValueError("An equation requires exactly one equals sign")
    left, right = source.split("=")
    return Equation(parse_expression(left), parse_expression(right))


@dataclass(frozen=True)
class MathResult:
    certificate: RewriteCertificate

    @property
    def expression(self) -> Expression:
        return self.certificate.conclusion

    @property
    def conditions(self) -> tuple[DomainCondition, ...]:
        return self.certificate.conditions

    @property
    def value(self) -> Fraction:
        if self.conditions:
            raise ValueError("The result has unresolved domain conditions; evaluate with bindings first")
        if not isinstance(self.expression, RationalTerm):
            raise UnsupportedMathematics("The exact result is symbolic; use expression rather than a rational value")
        return Fraction(self.expression.numerator, self.expression.denominator)


@dataclass(frozen=True)
class SolveCertificate:
    equation: Equation
    variable: str
    normalization: RewriteCertificate
    candidates: tuple[Expression, ...]
    root_derivations: tuple[RewriteCertificate, ...]
    values: tuple[Expression, ...]
    kind: Literal["finite", "all", "none"]


@dataclass(frozen=True)
class SolveResult:
    certificate: SolveCertificate

    @property
    def values(self) -> tuple[Expression, ...]:
        return self.certificate.values

    @property
    def kind(self) -> Literal["finite", "all", "none"]:
        return self.certificate.kind

    @property
    def conditions(self) -> tuple[DomainCondition, ...]:
        return self.certificate.normalization.conditions


@dataclass(frozen=True)
class EquivalenceResult:
    status: Literal["equal", "different", "undetermined"]
    difference: MathResult


@dataclass(frozen=True)
class FormulaDefinition:
    title: str
    inputs: tuple[str, ...]
    relationship: Equation


_length, _width = Variable("length"), Variable("width")
_base, _height = Variable("base"), Variable("height")
_a, _b = Variable("a"), Variable("b")
FORMULAS: Mapping[str, FormulaDefinition] = MappingProxyType({
    "rectangle.area": FormulaDefinition("Rectangle area", ("length", "width"),
        Equation(Variable("area"), BinaryExpression("multiply", _length, _width))),
    "rectangle.perimeter": FormulaDefinition("Rectangle perimeter", ("length", "width"),
        Equation(Variable("perimeter"), BinaryExpression("multiply", RationalTerm(2, 1),
                                                     BinaryExpression("add", _length, _width)))),
    "triangle.area": FormulaDefinition("Triangle area", ("base", "height"),
        Equation(Variable("area"), BinaryExpression("divide", BinaryExpression("multiply", _base, _height),
                                                    RationalTerm(2, 1)))),
    "right_triangle.hypotenuse": FormulaDefinition("Pythagorean length", ("a", "b"),
        Equation(Variable("hypotenuse"), FunctionExpression("sqrt", (
            BinaryExpression("add", PowerExpression(_a, 2), PowerExpression(_b, 2)),)))),
})


@dataclass(frozen=True)
class ChallengeForm:
    id: str
    goal: Literal["evaluate", "simplify", "solve"]
    source: Expression | Equation
    variable: str = "x"


@dataclass(frozen=True)
class SkillBlueprint:
    id: str
    forms: tuple[ChallengeForm, ...]
    parameters: tuple[tuple[str, tuple[Fraction | int, ...]], ...]


@dataclass(frozen=True)
class GeneratedMathChallenge:
    skill_id: str
    form_id: str
    seed: int
    bindings: tuple[tuple[str, Expression], ...]
    source: Expression | Equation
    solution: MathResult | SolveResult


class MathematicalEngine:
    rules = MappingProxyType({**RULE_REGISTRY, **ROW_RULES})
    formulas = FORMULAS
    summarize = staticmethod(domain_models.summarize)
    frequency_model = staticmethod(domain_models.frequency_model)
    sample_space = staticmethod(domain_models.sample_space)
    affine_image = staticmethod(domain_models.affine_image)
    plane_measurements = staticmethod(domain_models.plane_measurements)
    prism = staticmethod(domain_models.prism)
    circular_measurements = staticmethod(domain_models.circular_measurements)
    exact_distance = staticmethod(domain_models.exact_distance)
    units = domain_models.UNITS
    convert_units = staticmethod(domain_models.convert_units)
    ratio_model = staticmethod(domain_models.ratio_model)
    proportional_model = staticmethod(domain_models.proportional_model)
    test_proportion = staticmethod(domain_models.test_proportion)
    percent_model = staticmethod(domain_models.percent_model)
    solve_inequality = staticmethod(domain_models.solve_inequality)
    root_bounds = staticmethod(domain_models.root_bounds)
    power_roots = staticmethod(domain_models.power_roots)

    def _calculate(self, source: Expression | str, bindings: Mapping[str, ExactInput] | None,
                   operation: Literal["simplify", "substitute", "evaluate"]) -> MathResult:
        expression = parse_expression(source) if isinstance(source, str) else source
        certificate = rewrite(expression, _bindings(bindings), operation=operation)
        if not self.verify(certificate):
            raise ArithmeticError("Independent symbolic verification rejected the derivation")
        return MathResult(certificate)

    def simplify(self, expression: Expression | str) -> MathResult:
        return self._calculate(expression, None, "simplify")

    def expand(self, expression: Expression | str) -> MathResult:
        return self.simplify(expression)

    def substitute(self, expression: Expression | str, bindings: Mapping[str, ExactInput]) -> MathResult:
        return self._calculate(expression, bindings, "substitute")

    def evaluate(self, expression: Expression | str,
                 bindings: Mapping[str, ExactInput] | None = None) -> MathResult:
        return self._calculate(expression, bindings, "evaluate")

    def equivalent(self, left: Expression | str, right: Expression | str) -> EquivalenceResult:
        first = parse_expression(left) if isinstance(left, str) else left
        second = parse_expression(right) if isinstance(right, str) else right
        difference = self.simplify(BinaryExpression("subtract", first, second))
        opaque = any(condition.relation == "nonnegative" for condition in difference.conditions)
        pending = [difference.expression, *(condition.expression for condition in difference.conditions)]
        while pending:
            node = pending.pop()
            opaque = opaque or isinstance(node, FunctionExpression)
            pending.extend(expression_children(node))
        if difference.expression == RationalTerm(0, 1):
            status = "equal"
        elif opaque:
            status = "undetermined"
        else:
            status = "different"
        return EquivalenceResult(status, difference)

    def solve(self, equation: Equation | str, variable: str = "x", *,
              bindings: Mapping[str, ExactInput] | None = None) -> SolveResult:
        Variable(variable)
        source = parse_equation(equation) if isinstance(equation, str) else equation
        if not _is_equation(source):
            raise ValueError("Solving requires an equation")
        if bindings is not None and variable in bindings:
            raise ValueError("The variable being solved cannot also be substituted")
        difference = BinaryExpression("subtract", source.left, source.right)
        normalized = self._calculate(difference, bindings, "substitute")
        expressions = (normalized.expression, *(c.expression for c in normalized.conditions))
        if any(free_variables(expr) - {variable} for expr in expressions):
            raise UnsupportedMathematics("Bind other parameters before solving a univariate equation")
        coefficients = polynomial_coefficients(normalized.expression, variable)
        degree = max(coefficients, default=0)
        if degree > 2:
            raise UnsupportedMathematics("Exact complete solving currently supports degree zero, one and two")
        candidates: tuple[Expression, ...] = ()
        root_derivations: tuple[RewriteCertificate, ...] = ()
        a, b, c = (coefficients.get(i, Fraction(0)) for i in (2, 1, 0))
        if degree == 1:
            root_derivations = (self.simplify(BinaryExpression("divide", _term(-c), _term(b))).certificate,)
        elif degree == 2:
            discriminant = b * b - 4 * a * c
            if discriminant >= 0:
                discriminant_expression = BinaryExpression(
                    "subtract", PowerExpression(_term(b), 2),
                    BinaryExpression("multiply", _term(4), BinaryExpression("multiply", _term(a), _term(c))))
                root = FunctionExpression("sqrt", (discriminant_expression,))
                root_derivations = tuple(self.simplify(BinaryExpression(
                    "divide", BinaryExpression("add", _term(-b),
                                                BinaryExpression("multiply", _term(sign), root)),
                    _term(2 * a))).certificate for sign in ((1,) if discriminant == 0 else (-1, 1)))
        candidates = tuple(proof.conclusion for proof in root_derivations)

        def excluded(candidate: Expression) -> bool:
            for condition in normalized.conditions:
                if condition.relation != "nonzero":
                    raise UnsupportedMathematics("Equation solving currently requires rational-function domains")
                polynomial = polynomial_coefficients(condition.expression, variable)
                if isinstance(candidate, RationalTerm):
                    value = Fraction(candidate.numerator, candidate.denominator)
                    vanishes = sum((coefficient * value ** power for power, coefficient in polynomial.items()),
                                   Fraction(0)) == 0
                else:
                    r0, r1, p0, p1 = Fraction(0), Fraction(0), Fraction(1), Fraction(0)
                    for power in range(max(polynomial, default=0) + 1):
                        coefficient = polynomial.get(power, Fraction(0))
                        r0, r1 = r0 + coefficient * p0, r1 + coefficient * p1
                        p0, p1 = -c * p1 / a, p0 - b * p1 / a
                    vanishes = r0 == 0 and r1 == 0
                if vanishes:
                    return True
            return False

        values = tuple(candidate for candidate in candidates if not excluded(candidate))
        kind = "all" if not coefficients else "finite" if values else "none"
        certificate = SolveCertificate(source, variable, normalized.certificate, candidates, root_derivations, values, kind)
        if not self.verify(certificate):
            raise ArithmeticError("Independent solution verification rejected the result")
        return SolveResult(certificate)

    def formula(self, formula_id: str, values: Mapping[str, Fraction | int]) -> MathResult:
        definition = FORMULAS.get(formula_id)
        if definition is None:
            raise ValueError(f"Unknown mathematical formula: {formula_id}")
        if set(values) != set(definition.inputs):
            raise ValueError("Supply exactly the formula's declared inputs")
        for value in values.values():
            term = _term(value)
            if term.numerator < 0:
                raise ValueError("Geometric lengths must be nonnegative and use consistent units")
        return self.evaluate(definition.relationship.right, values)

    def solve_system(self, equations: tuple[Equation | str, ...], *,
                     variables: tuple[str, ...] | None = None) -> SystemResult:
        sources = tuple(parse_equation(eq) if isinstance(eq, str) else eq for eq in equations)

        def normalize(expression: Expression) -> RewriteCertificate:
            return self.simplify(expression).certificate

        certificate = solve_linear_system(sources, variables, normalize)
        if not self.verify(certificate):
            raise ArithmeticError("Independent linear-system verification rejected the result")
        return SystemResult(certificate)

    def challenge(self, blueprint: SkillBlueprint, *, seed: int,
                  form_id: str | None = None) -> GeneratedMathChallenge:
        if type(seed) is not int:
            raise ValueError("A challenge seed must be an integer")
        if not blueprint.id or not blueprint.forms or len({form.id for form in blueprint.forms}) != len(blueprint.forms):
            raise ValueError("A skill blueprint requires an identifier and uniquely named forms")
        if len(dict(blueprint.parameters)) != len(blueprint.parameters):
            raise ValueError("Blueprint parameter names must be unique")
        rng = random.Random(seed)
        forms = tuple(form for form in blueprint.forms if form_id is None or form.id == form_id)
        if not forms:
            raise ValueError("Unknown challenge form")
        form = rng.choice(forms)
        parameters: dict[str, ExactInput] = {}
        for name, domain in blueprint.parameters:
            Variable(name)
            if not domain or any(type(value) is not int and not isinstance(value, Fraction) for value in domain):
                raise ValueError("Blueprint parameter domains require exact nonempty values")
            parameters[name] = rng.choice(domain)
        if form.goal == "solve":
            if not isinstance(form.source, Equation):
                raise ValueError("A solve form requires an equation")
            solution = self.solve(form.source, form.variable, bindings=parameters)
            source: Expression | Equation = Equation(
                substitute_tree(form.source.left, dict(_bindings(parameters))),
                substitute_tree(form.source.right, dict(_bindings(parameters))))
        else:
            if isinstance(form.source, Equation) or form.goal not in ("evaluate", "simplify"):
                raise ValueError("An expression form requires an evaluate or simplify goal")
            solution = self._calculate(form.source, parameters, "evaluate" if form.goal == "evaluate" else "substitute")
            source = substitute_tree(form.source, dict(_bindings(parameters)))
        return GeneratedMathChallenge(blueprint.id, form.id, seed, _bindings(parameters), source, solution)

    @staticmethod
    def verify(certificate: RewriteCertificate | SolveCertificate | SystemCertificate | DomainCertificate) -> bool:
        from .symbolic_validation import verify_rewrite, verify_solution, verify_system
        if isinstance(certificate, DomainCertificate):
            from .domain_validation import verify_domain_certificate
            return verify_domain_certificate(certificate)
        if isinstance(certificate, RewriteCertificate):
            return verify_rewrite(certificate)
        if isinstance(certificate, SolveCertificate):
            return verify_solution(certificate)
        return verify_system(certificate)

    def explain(self, result: MathResult | SolveResult | SystemResult | DomainCertificate) -> tuple[SolutionStep, ...]:
        if isinstance(result, DomainCertificate):
            if not self.verify(result):
                raise ValueError("Cannot explain an unverified mathematical result")
            return render_certificate(result)
        if not self.verify(result.certificate):
            raise ValueError("Cannot explain an unverified mathematical result")
        certificate = result.certificate
        if isinstance(certificate, SystemCertificate):
            lines = [SolutionStep(step.operation.rule,
                                  f"Row {step.operation.target + 1}, source row {step.operation.source + 1}, "
                                  f"factor {step.operation.factor}: {step.after}")
                     for step in certificate.steps]
            lines.append(SolutionStep("system.classify", f"The system has {certificate.kind} solutions."))
            lines.extend(SolutionStep("system.parameterize", f"{name} = {format_expression(proof.conclusion)}")
                         for name, proof in zip(certificate.variables, certificate.solutions))
            return tuple(lines)
        normalization = certificate if isinstance(certificate, RewriteCertificate) else certificate.normalization
        steps = [SolutionStep(step.rule, f"{format_expression(step.before)} = {format_expression(step.after)}")
                 for step in normalization.steps]
        steps.extend(SolutionStep("domain.condition",
                                 f"Requires {format_expression(c.expression)} {'!= 0' if c.relation == 'nonzero' else '>= 0'}.")
                     for c in normalization.conditions)
        if isinstance(certificate, SolveCertificate):
            for proof in certificate.root_derivations:
                steps.extend(SolutionStep(step.rule,
                                          f"{format_expression(step.before)} = {format_expression(step.after)}")
                             for step in proof.steps)
            statement = ("Every real value satisfying the domain conditions." if certificate.kind == "all" else
                         "No real solutions." if certificate.kind == "none" else
                         f"{certificate.variable} = " + " or ".join(format_expression(v) for v in certificate.values))
            steps.append(SolutionStep("equation.solve", statement))
        return tuple(steps)
