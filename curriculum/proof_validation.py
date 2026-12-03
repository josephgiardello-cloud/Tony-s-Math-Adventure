"""Independent checks for bounded exact arithmetic and equation derivations."""
from __future__ import annotations

from fractions import Fraction

from .equation_engine import (AffineProof, AlgebraicExpression, Equation, EquationCertificate,
                              Variable)
from .fraction_engine import (ArithmeticProof, FractionExpression, MAX_EXPRESSION_DEPTH,
                              MAX_EXPRESSION_NODES, RationalTerm)


def _is_fraction(value: object) -> bool:
    return isinstance(value, Fraction)


def _is_equation(value: object) -> bool:
    return isinstance(value, Equation)


def _is_tuple(value: object) -> bool:
    return isinstance(value, tuple)


def _valid_identifier(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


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


def verify_equation_certificate(certificate: object) -> bool:
    """Check affine rule traces and unique-solution substitution independently."""
    if not isinstance(certificate, EquationCertificate):
        return False
    if (not _valid_identifier(certificate.skill_id)
            or not _is_equation(certificate.equation) or not _is_fraction(certificate.answer)
            or certificate.preconditions !=
               ("rational_coefficients", "constant_nonzero_divisors", "unique_solution")):
        return False
    nodes = 0

    def verify(node: object, expression: object, depth: int) -> bool:
        nonlocal nodes
        nodes += 1
        if depth > MAX_EXPRESSION_DEPTH or nodes > MAX_EXPRESSION_NODES:
            return False
        if (not isinstance(node, AffineProof) or not _is_fraction(node.coefficient)
                or not _is_fraction(node.constant) or not _is_tuple(node.children)):
            return False
        if isinstance(expression, RationalTerm):
            return (type(expression.numerator) is int and type(expression.denominator) is int
                    and expression.denominator > 0 and node.rule == "rational" and not node.children
                    and node.coefficient == 0
                    and node.constant.numerator * expression.denominator ==
                        expression.numerator * node.constant.denominator)
        if isinstance(expression, Variable):
            return (node.rule == "variable" and not node.children
                    and node.coefficient == 1 and node.constant == 0)
        if (not isinstance(expression, AlgebraicExpression) or len(node.children) != 2
                or node.rule != expression.operation):
            return False
        left, right = node.children
        if not verify(left, expression.left, depth + 1) or not verify(right, expression.right, depth + 1):
            return False
        left_zero, right_zero = left.constant, right.constant
        left_one = left.coefficient + left.constant
        right_one = right.coefficient + right.constant
        result_zero, result_one = node.constant, node.coefficient + node.constant
        if expression.operation == "add":
            return result_zero == left_zero + right_zero and result_one == left_one + right_one
        if expression.operation == "subtract":
            return result_zero == left_zero - right_zero and result_one == left_one - right_one
        if expression.operation == "multiply":
            return (not (left.coefficient and right.coefficient)
                    and result_zero == left_zero * right_zero and result_one == left_one * right_one)
        if expression.operation == "divide":
            return (right.coefficient == 0 and right_zero != 0
                    and result_zero * right_zero == left_zero and result_one * right_zero == left_one)
        return False

    equation = certificate.equation
    if not verify(certificate.left, equation.left, 0) or not verify(certificate.right, equation.right, 0):
        return False
    left, right = certificate.left, certificate.right
    return (left.coefficient != right.coefficient
            and left.coefficient * certificate.answer + left.constant ==
                right.coefficient * certificate.answer + right.constant)
