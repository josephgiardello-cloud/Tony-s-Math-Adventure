"""Bounded exact linear equations and derivations for Academy assessments."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from .fraction_engine import MAX_EXPRESSION_DEPTH, MAX_EXPRESSION_NODES, RationalTerm


@dataclass(frozen=True)
class Variable:
    pass


@dataclass(frozen=True)
class AlgebraicExpression:
    operation: Literal["add", "subtract", "multiply", "divide"]
    left: RationalTerm | Variable | AlgebraicExpression
    right: RationalTerm | Variable | AlgebraicExpression


LinearTerm = RationalTerm | Variable | AlgebraicExpression


@dataclass(frozen=True)
class Equation:
    left: LinearTerm
    right: LinearTerm


@dataclass(frozen=True)
class AffineProof:
    rule: str
    coefficient: Fraction
    constant: Fraction
    children: tuple[AffineProof, ...] = ()


@dataclass(frozen=True)
class EquationCertificate:
    skill_id: str
    equation: Equation
    preconditions: tuple[str, ...]
    left: AffineProof
    right: AffineProof
    answer: Fraction


def _valid_identifier(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_equation(value: object) -> bool:
    return isinstance(value, Equation)


def derive_equation(skill_id: str, equation: Equation) -> EquationCertificate:
    """Solve an equation with one rational variable and exactly one solution."""
    if not _valid_identifier(skill_id):
        raise ValueError("An equation derivation requires a skill identifier")
    if not _is_equation(equation):
        raise ValueError("An equation derivation requires an equation")
    nodes = 0

    def derive(node: object, depth: int) -> AffineProof:
        nonlocal nodes
        nodes += 1
        if depth > MAX_EXPRESSION_DEPTH or nodes > MAX_EXPRESSION_NODES:
            raise ValueError("Equation exceeds the supported complexity")
        if isinstance(node, RationalTerm):
            return AffineProof("rational", Fraction(0), Fraction(node.numerator, node.denominator))
        if isinstance(node, Variable):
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

    left, right = derive(equation.left, 0), derive(equation.right, 0)
    coefficient = left.coefficient - right.coefficient
    if not coefficient:
        raise ValueError("Equation does not have a unique solution")
    answer = (right.constant - left.constant) / coefficient
    return EquationCertificate(skill_id, equation,
                               ("rational_coefficients", "constant_nonzero_divisors", "unique_solution"),
                               left, right, answer)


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
