"""Exact derivations for selected Academy fraction assessments."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from fractions import Fraction
import math
from types import MappingProxyType
from typing import Literal

from .expressions import (
    BinaryExpression as FractionExpression, ComparisonExpression as ComparisonExpression,
    EquivalenceExpression as EquivalenceExpression, Expression, MAX_EXPRESSION_DEPTH, MAX_EXPRESSION_NODES,
    RationalTerm as RationalTerm,
)


@dataclass(frozen=True)
class ArithmeticRule:
    preconditions: tuple[str, ...]
    applies: Callable[[RationalTerm, RationalTerm], bool]
    transform: Callable[[RationalTerm, RationalTerm], RationalTerm]


def _add_terms(left: RationalTerm, right: RationalTerm) -> RationalTerm:
    if left.denominator == right.denominator:
        return RationalTerm(left.numerator + right.numerator, left.denominator)
    return RationalTerm(left.numerator * right.denominator + right.numerator * left.denominator,
                        left.denominator * right.denominator)


def _subtract_terms(left: RationalTerm, right: RationalTerm) -> RationalTerm:
    if left.denominator == right.denominator:
        return RationalTerm(left.numerator - right.numerator, left.denominator)
    return RationalTerm(left.numerator * right.denominator - right.numerator * left.denominator,
                        left.denominator * right.denominator)


def _multiply_terms(left: RationalTerm, right: RationalTerm) -> RationalTerm:
    return RationalTerm(left.numerator * right.numerator, left.denominator * right.denominator)


def _reciprocal(term: RationalTerm) -> RationalTerm:
    if term.numerator == 0:
        raise ValueError("A fraction divisor must be nonzero")
    return RationalTerm(term.denominator if term.numerator > 0 else -term.denominator, abs(term.numerator))


def _divide_terms(left: RationalTerm, right: RationalTerm) -> RationalTerm:
    return _multiply_terms(left, _reciprocal(right))


def _valid_term(value: object) -> bool:
    return (isinstance(value, RationalTerm) and type(value.numerator) is int
            and type(value.denominator) is int and value.denominator > 0)


def _rational_terms(left: RationalTerm, right: RationalTerm) -> bool:
    return _valid_term(left) and _valid_term(right)


def _nonzero_divisor(left: RationalTerm, right: RationalTerm) -> bool:
    return _rational_terms(left, right) and right.numerator != 0


ARITHMETIC_RULES: Mapping[str, ArithmeticRule] = MappingProxyType({
    "add": ArithmeticRule(("rational_terms",), _rational_terms, _add_terms),
    "subtract": ArithmeticRule(("rational_terms",), _rational_terms, _subtract_terms),
    "multiply": ArithmeticRule(("rational_terms",), _rational_terms, _multiply_terms),
    "divide": ArithmeticRule(("rational_terms", "nonzero_divisor"), _nonzero_divisor, _divide_terms),
})


def _valid_rule_id(value: object) -> bool:
    return isinstance(value, str) and bool(value)


def apply_arithmetic_rule(rule_id: str, left: RationalTerm, right: RationalTerm) -> RationalTerm:
    """Apply a registered exact operation, retaining the resulting fraction's written form."""
    if not _valid_term(left) or not _valid_term(right):
        raise ValueError("An arithmetic rule requires rational terms with positive denominators")
    if not _valid_rule_id(rule_id) or rule_id not in ARITHMETIC_RULES:
        raise ValueError("Unsupported arithmetic operation")
    rule = ARITHMETIC_RULES[rule_id]
    if not rule.applies(left, right):
        raise ValueError("Arithmetic rule precondition not met: nonzero divisor required")
    return rule.transform(left, right)


@dataclass(frozen=True)
class ArithmeticProof:
    expression: Expression
    rule: str
    value: Fraction
    children: tuple[ArithmeticProof, ...] = ()


def derive_expression(expression: Expression) -> ArithmeticProof:
    """Derive a closed rational expression, rejecting variables and undefined division."""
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
        result = apply_arithmetic_rule(
            node.operation, RationalTerm(left.value.numerator, left.value.denominator),
            RationalTerm(right.value.numerator, right.value.denominator))
        value = Fraction(result.numerator, result.denominator)
        return ArithmeticProof(node, node.operation, value, (left, right))

    return derive(expression, 0)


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
    reciprocal = _reciprocal(right)
    result = apply_arithmetic_rule("multiply", left, reciprocal)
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
    result = apply_arithmetic_rule("multiply", left, right)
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
    result = apply_arithmetic_rule(expression.operation, left_common, right_common)
    proof = derive_expression(expression)
    return FractionCertificate(
        skill_id, expression, ("positive_denominators",),
        (DerivationStep("equivalent_left", left_common),
         DerivationStep("equivalent_right", right_common),
         DerivationStep("combine_like_units", result)),
        proof.value, proof,
    )
