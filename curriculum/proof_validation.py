"""Independent checks for bounded exact arithmetic derivation trees."""
from __future__ import annotations

from fractions import Fraction

from .fraction_engine import (ArithmeticProof, FractionExpression, MAX_EXPRESSION_DEPTH,
                              MAX_EXPRESSION_NODES, RationalTerm)


def _is_fraction(value: object) -> bool:
    return isinstance(value, Fraction)


def verify_arithmetic_proof(proof: ArithmeticProof | None,
                            expression: RationalTerm | FractionExpression) -> bool:
    """Check every rule using integer identities, without evaluating the expression."""
    nodes = 0

    def same_expression(first: object, second: object) -> bool:
        pending: list[tuple[object, object, int]] = [(first, second, 0)]
        checked = 0
        while pending:
            left, right, depth = pending.pop()
            checked += 1
            if depth > MAX_EXPRESSION_DEPTH or checked > MAX_EXPRESSION_NODES:
                return False
            if isinstance(left, RationalTerm) and isinstance(right, RationalTerm):
                if (type(left.numerator) is not int or type(left.denominator) is not int
                        or left.denominator <= 0 or left.numerator != right.numerator
                        or left.denominator != right.denominator):
                    return False
            elif isinstance(left, FractionExpression) and isinstance(right, FractionExpression):
                if left.operation != right.operation or left.operation not in ("add", "subtract", "multiply", "divide"):
                    return False
                pending.extend(((left.left, right.left, depth + 1), (left.right, right.right, depth + 1)))
            else:
                return False
        return True

    def verify(node: object, expected: object, depth: int) -> bool:
        nonlocal nodes
        nodes += 1
        if depth > MAX_EXPRESSION_DEPTH or nodes > MAX_EXPRESSION_NODES:
            return False
        if not isinstance(node, ArithmeticProof) or not _is_fraction(node.value):
            return False
        if not same_expression(node.expression, expected):
            return False
        if isinstance(expected, RationalTerm):
            return (node.rule == "rational" and not node.children
                    and node.value.numerator * expected.denominator == expected.numerator * node.value.denominator)
        if not isinstance(expected, FractionExpression) or len(node.children) != 2 or node.rule != expected.operation:
            return False
        left, right = node.children
        if not verify(left, expected.left, depth + 1) or not verify(right, expected.right, depth + 1):
            return False
        x, y = left.value.numerator, left.value.denominator
        u, v = right.value.numerator, right.value.denominator
        p, q = node.value.numerator, node.value.denominator
        if expected.operation == "add":
            return p * y * v == (x * v + u * y) * q
        if expected.operation == "subtract":
            return p * y * v == (x * v - u * y) * q
        if expected.operation == "multiply":
            return p * y * v == x * u * q
        if expected.operation == "divide":
            return u != 0 and p * y * u == x * v * q
        return False

    return proof is not None and verify(proof, expression, 0)
