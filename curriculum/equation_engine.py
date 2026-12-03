"""Bounded exact linear equations and derivations for Academy assessments."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from fractions import Fraction
from types import MappingProxyType

from .expressions import (
    BinaryExpression as AlgebraicExpression, Equation as Equation, Expression,
    MAX_EXPRESSION_DEPTH, MAX_EXPRESSION_NODES, RationalTerm, Variable as Variable,
)

LinearTerm = Expression


@dataclass(frozen=True)
class AffineProof:
    rule: str
    coefficient: Fraction
    constant: Fraction
    children: tuple[AffineProof, ...] = ()


@dataclass(frozen=True)
class AffineEquation:
    left_coefficient: Fraction
    left_constant: Fraction
    right_coefficient: Fraction
    right_constant: Fraction


@dataclass(frozen=True)
class EquationTransformation:
    rule: str
    equation: AffineEquation


@dataclass(frozen=True)
class EquationRule:
    preconditions: tuple[str, ...]
    applies: Callable[[AffineEquation], bool]
    transform: Callable[[AffineEquation], AffineEquation]


def _subtract_right_variable(state: AffineEquation) -> AffineEquation:
    return AffineEquation(state.left_coefficient - state.right_coefficient, state.left_constant,
                          Fraction(0), state.right_constant)


def _subtract_left_constant(state: AffineEquation) -> AffineEquation:
    return AffineEquation(state.left_coefficient, Fraction(0), state.right_coefficient,
                          state.right_constant - state.left_constant)


def _divide_left_coefficient(state: AffineEquation) -> AffineEquation:
    coefficient = state.left_coefficient
    return AffineEquation(Fraction(1), state.left_constant / coefficient,
                          state.right_coefficient / coefficient, state.right_constant / coefficient)


EQUATION_RULES: Mapping[str, EquationRule] = MappingProxyType({
    "subtract_right_variable": EquationRule(
        ("rational_affine_equation",), lambda _: True, _subtract_right_variable),
    "subtract_left_constant": EquationRule(
        ("rational_affine_equation",), lambda _: True, _subtract_left_constant),
    "divide_nonzero_coefficient": EquationRule(
        ("rational_affine_equation", "nonzero_left_coefficient"),
        lambda state: state.left_coefficient != 0, _divide_left_coefficient),
})


def _is_fraction(value: object) -> bool:
    return isinstance(value, Fraction)


def _valid_affine_state(value: object) -> bool:
    return (isinstance(value, AffineEquation)
            and all(_is_fraction(item) for item in (value.left_coefficient, value.left_constant,
                                                    value.right_coefficient, value.right_constant)))


def apply_equation_rule(rule_id: str, state: AffineEquation) -> EquationTransformation:
    """Apply one registered, solution-preserving rational affine transformation."""
    if not _valid_affine_state(state):
        raise ValueError("An equation rule requires rational affine coefficients")
    if not _valid_identifier(rule_id):
        raise ValueError("Unsupported equation transformation")
    rule = EQUATION_RULES.get(rule_id)
    if rule is None:
        raise ValueError("Unsupported equation transformation")
    if not rule.applies(state):
        raise ValueError("Equation transformation precondition not met")
    return EquationTransformation(rule_id, rule.transform(state))


@dataclass(frozen=True)
class EquationCertificate:
    skill_id: str
    equation: Equation
    preconditions: tuple[str, ...]
    left: AffineProof
    right: AffineProof
    answer: Fraction
    transformations: tuple[EquationTransformation, ...]


@dataclass(frozen=True)
class EquivalenceCertificate:
    skill_id: str
    expressions: Equation
    preconditions: tuple[str, ...]
    left: AffineProof
    right: AffineProof
    answer: bool
    counterexample: Fraction | None


def _valid_identifier(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_equation(value: object) -> bool:
    return isinstance(value, Equation)


def _derive_affine_pair(equation: Equation) -> tuple[AffineProof, AffineProof]:
    if not _is_equation(equation):
        raise ValueError("An affine derivation requires a pair of expressions")
    nodes = 0

    def derive(node: object, depth: int) -> AffineProof:
        nonlocal nodes
        nodes += 1
        if depth > MAX_EXPRESSION_DEPTH or nodes > MAX_EXPRESSION_NODES:
            raise ValueError("Equation exceeds the supported complexity")
        if isinstance(node, RationalTerm):
            return AffineProof("rational", Fraction(0), Fraction(node.numerator, node.denominator))
        if isinstance(node, Variable):
            if node.name != "x":
                raise ValueError("Legacy affine certificates require x; use MathematicalEngine for named variables")
            return AffineProof("variable", Fraction(1), Fraction(0))
        if not isinstance(node, AlgebraicExpression):
            raise ValueError("Unsupported algebraic expression")
        left, right = derive(node.left, depth + 1), derive(node.right, depth + 1)
        a, b, c, d = left.coefficient, left.constant, right.coefficient, right.constant
        if node.operation == "add":
            coefficient, constant = a + c, b + d
        elif node.operation == "subtract":
            coefficient, constant = a - c, b - d
        elif node.operation == "multiply":
            if a and c:
                raise ValueError("Nonlinear products are not supported")
            coefficient, constant = a * d + b * c, b * d
        elif node.operation == "divide":
            if c:
                raise ValueError("Variable divisors are not supported")
            if not d:
                raise ValueError("An equation divisor must be nonzero")
            coefficient, constant = a / d, b / d
        else:
            raise ValueError("Unsupported algebraic operation")
        return AffineProof(node.operation, coefficient, constant, (left, right))

    return derive(equation.left, 0), derive(equation.right, 0)


def derive_equivalence(skill_id: str, expressions: Equation) -> EquivalenceCertificate:
    """Compare affine expressions for every rational value, or provide a counterexample."""
    if not _valid_identifier(skill_id):
        raise ValueError("An equivalence derivation requires a skill identifier")
    left, right = _derive_affine_pair(expressions)
    equivalent = left.coefficient == right.coefficient and left.constant == right.constant
    counterexample = None if equivalent else Fraction(0 if left.constant != right.constant else 1)
    return EquivalenceCertificate(skill_id, expressions,
                                  ("rational_coefficients", "constant_nonzero_divisors"),
                                  left, right, equivalent, counterexample)


def derive_equation(skill_id: str, equation: Equation) -> EquationCertificate:
    """Solve an equation with one rational variable and exactly one solution."""
    if not _valid_identifier(skill_id):
        raise ValueError("An equation derivation requires a skill identifier")
    left, right = _derive_affine_pair(equation)
    coefficient = left.coefficient - right.coefficient
    if not coefficient:
        raise ValueError("Equation does not have a unique solution")
    answer = (right.constant - left.constant) / coefficient
    state = AffineEquation(left.coefficient, left.constant, right.coefficient, right.constant)
    steps: list[EquationTransformation] = []
    for rule in ("subtract_right_variable", "subtract_left_constant", "divide_nonzero_coefficient"):
        step = apply_equation_rule(rule, state)
        steps.append(step)
        state = step.equation
    return EquationCertificate(skill_id, equation,
                               ("rational_coefficients", "constant_nonzero_divisors", "unique_solution"),
                               left, right, answer, tuple(steps))


def one_step_equation(parameters: tuple[int, ...]) -> Equation:
    if len(parameters) != 5 or any(type(value) is not int for value in parameters):
        raise ValueError("A one-step equation requires five integer parameters")
    op, a, b, c, d = parameters
    if op not in (0, 1):
        raise ValueError("Unsupported one-step equation")
    coefficient, total = RationalTerm(a, b), RationalTerm(c, d)
    expression = (AlgebraicExpression("add", Variable(), coefficient) if op == 0 else
                  AlgebraicExpression("multiply", coefficient, Variable()))
    return Equation(expression, total)


def linear_equation(parameters: tuple[int, ...]) -> Equation:
    if len(parameters) not in (3, 4) or any(type(value) is not int for value in parameters):
        raise ValueError("A linear equation requires three or four integer parameters")

    def affine(coefficient: int, constant: int) -> AlgebraicExpression:
        return AlgebraicExpression(
            "add", AlgebraicExpression("multiply", RationalTerm(coefficient, 1), Variable()),
            RationalTerm(constant, 1))

    a, b = parameters[:2]
    left = affine(a, b)
    if len(parameters) == 3:
        return Equation(left, RationalTerm(parameters[2], 1))
    return Equation(left, affine(parameters[2], parameters[3]))
