"""Exact derivations for selected Academy fraction assessments."""
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
import math
from typing import Literal


@dataclass(frozen=True)
class RationalTerm:
    numerator: int
    denominator: int

    def __post_init__(self) -> None:
        if type(self.numerator) is not int or type(self.denominator) is not int or self.denominator <= 0:
            raise ValueError("A rational term requires an integer numerator and a positive integer denominator")


@dataclass(frozen=True)
class FractionExpression:
    operation: Literal["add", "subtract", "multiply", "divide"]
    left: RationalTerm | FractionExpression
    right: RationalTerm | FractionExpression


MAX_EXPRESSION_DEPTH = 32
MAX_EXPRESSION_NODES = 255


@dataclass(frozen=True)
class ArithmeticProof:
    expression: RationalTerm | FractionExpression
    rule: str
    value: Fraction
    children: tuple[ArithmeticProof, ...] = ()


def derive_expression(expression: RationalTerm | FractionExpression) -> ArithmeticProof:
    """Derive a bounded exact expression tree, rejecting undefined division."""
    nodes = 0

    def derive(node: object, depth: int) -> ArithmeticProof:
        nonlocal nodes
        nodes += 1
        if depth > MAX_EXPRESSION_DEPTH or nodes > MAX_EXPRESSION_NODES:
            raise ValueError("Arithmetic expression exceeds the supported complexity")
        if isinstance(node, RationalTerm):
            return ArithmeticProof(node, "rational", Fraction(node.numerator, node.denominator))
        if not isinstance(node, FractionExpression):
            raise ValueError("Unsupported arithmetic expression")
        left, right = derive(node.left, depth + 1), derive(node.right, depth + 1)
        if node.operation == "add":
            value = left.value + right.value
        elif node.operation == "subtract":
            value = left.value - right.value
        elif node.operation == "multiply":
            value = left.value * right.value
        elif node.operation == "divide":
            if right.value == 0:
                raise ValueError("An expression divisor must be nonzero")
            value = left.value / right.value
        else:
            raise ValueError("Unsupported arithmetic operation")
        return ArithmeticProof(node, node.operation, value, (left, right))

    return derive(expression, 0)


@dataclass(frozen=True)
class EquivalenceExpression:
    source: RationalTerm
    target_denominator: int


@dataclass(frozen=True)
class ComparisonExpression:
    left: RationalTerm
    right: RationalTerm


@dataclass(frozen=True)
class DerivationStep:
    rule: str
    value: RationalTerm


@dataclass(frozen=True)
class FractionCertificate:
    skill_id: str
    expression: FractionExpression | EquivalenceExpression | ComparisonExpression
    preconditions: tuple[str, ...]
    steps: tuple[DerivationStep, ...]
    answer: Fraction | Literal["<", "=", ">"]
    proof: ArithmeticProof | None = field(default=None, repr=False)


def derive_quotient(skill_id: str, parameters: tuple[int, ...]) -> FractionCertificate:
    if not skill_id.strip():
        raise ValueError("A fraction derivation requires a skill identifier")
    if len(parameters) != 4 or any(type(value) is not int for value in parameters):
        raise ValueError("A fraction quotient requires four integer parameters")
    a, b, c, d = parameters
    left, right = RationalTerm(a, b), RationalTerm(c, d)
    if c == 0:
        raise ValueError("A fraction divisor must be nonzero")
    reciprocal = RationalTerm(d if c > 0 else -d, abs(c))
    result = RationalTerm(a * reciprocal.numerator, b * reciprocal.denominator)
    expression = FractionExpression("divide", left, right)
    proof = derive_expression(expression)
    return FractionCertificate(
        skill_id, expression,
        ("positive_denominators", "nonzero_divisor"),
        (DerivationStep("reciprocal_of_divisor", reciprocal),
         DerivationStep("multiply_by_reciprocal", result)),
        proof.value, proof,
    )


def derive_product(skill_id: str, parameters: tuple[int, ...]) -> FractionCertificate:
    if not skill_id.strip():
        raise ValueError("A fraction derivation requires a skill identifier")
    if len(parameters) != 4 or any(type(value) is not int for value in parameters):
        raise ValueError("A fraction product requires four integer parameters")
    a, b, c, d = parameters
    left, right = RationalTerm(a, b), RationalTerm(c, d)
    result = RationalTerm(a * c, b * d)
    expression = FractionExpression("multiply", left, right)
    proof = derive_expression(expression)
    return FractionCertificate(
        skill_id, expression, ("positive_denominators",),
        (DerivationStep("multiply_numerators_and_denominators", result),),
        proof.value, proof,
    )


def derive_comparison(skill_id: str, parameters: tuple[int, ...]) -> FractionCertificate:
    if not skill_id.strip():
        raise ValueError("A fraction derivation requires a skill identifier")
    if len(parameters) != 4 or any(type(value) is not int for value in parameters):
        raise ValueError("A fraction comparison requires four integer parameters")
    a, b, c, d = parameters
    left, right = RationalTerm(a, b), RationalTerm(c, d)
    denominator = math.lcm(b, d)
    left_common = RationalTerm(a * (denominator // b), denominator)
    right_common = RationalTerm(c * (denominator // d), denominator)
    answer: Literal["<", "=", ">"] = (
        "<" if left_common.numerator < right_common.numerator else
        ">" if left_common.numerator > right_common.numerator else "="
    )
    return FractionCertificate(
        skill_id, ComparisonExpression(left, right), ("positive_denominators",),
        (DerivationStep("equivalent_left", left_common),
         DerivationStep("equivalent_right", right_common)),
        answer,
    )


def derive_equivalence(skill_id: str, parameters: tuple[int, ...]) -> FractionCertificate:
    if not skill_id.strip():
        raise ValueError("A fraction derivation requires a skill identifier")
    if len(parameters) != 3 or any(type(value) is not int for value in parameters):
        raise ValueError("An equivalence derivation requires three integer parameters")
    numerator, denominator, target = parameters
    source = RationalTerm(numerator, denominator)
    if not 0 < numerator <= denominator or target <= denominator or target % denominator:
        raise ValueError("The target must refine the positive source amount into equal parts")
    scaled = RationalTerm(numerator * (target // denominator), target)
    return FractionCertificate(
        skill_id, EquivalenceExpression(source, target),
        ("positive_denominators", "whole_number_refinement"),
        (DerivationStep("scale_equal_parts", scaled),),
        Fraction(scaled.numerator, scaled.denominator),
    )


def derive_sum(skill_id: str, parameters: tuple[int, ...]) -> FractionCertificate:
    if not skill_id.strip():
        raise ValueError("A fraction derivation requires a skill identifier")
    if len(parameters) != 5 or any(type(value) is not int for value in parameters):
        raise ValueError("A fraction sum requires five integer parameters")
    operation, a, b, c, d = parameters
    if operation not in (0, 1):
        raise ValueError("Unsupported fraction operation")
    left, right = RationalTerm(a, b), RationalTerm(c, d)
    expression = FractionExpression("add" if operation == 0 else "subtract", left, right)
    denominator = math.lcm(b, d)
    left_common = RationalTerm(a * (denominator // b), denominator)
    right_common = RationalTerm(c * (denominator // d), denominator)
    numerator = (left_common.numerator + right_common.numerator if operation == 0
                 else left_common.numerator - right_common.numerator)
    result = RationalTerm(numerator, denominator)
    proof = derive_expression(expression)
    return FractionCertificate(
        skill_id, expression, ("positive_denominators",),
        (DerivationStep("equivalent_left", left_common),
         DerivationStep("equivalent_right", right_common),
         DerivationStep("combine_like_units", result)),
        proof.value, proof,
    )
