"""Independent checks for bounded exact arithmetic and equation derivations."""
from __future__ import annotations

from fractions import Fraction

from .equation_engine import (AffineEquation, AffineProof, EquationCertificate,
                              EquationTransformation, EquivalenceCertificate)
from .expressions import (BinaryExpression, Equation, Expression, MAX_EXPRESSION_DEPTH,
                           MAX_EXPRESSION_NODES, RationalTerm, Variable)
from .fraction_engine import ArithmeticProof


def _is_fraction(value: object) -> bool:
    return isinstance(value, Fraction)


def _is_equation(value: object) -> bool:
    return isinstance(value, Equation)


def _is_tuple(value: object) -> bool:
    return isinstance(value, tuple)


def _valid_identifier(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _valid_affine_equation(value: object) -> bool:
    return (isinstance(value, AffineEquation)
            and all(_is_fraction(item) for item in (value.left_coefficient, value.left_constant,
                                                    value.right_coefficient, value.right_constant)))


def _valid_transformation(value: object, rule: str) -> bool:
    return (isinstance(value, EquationTransformation) and value.rule == rule
            and _valid_affine_equation(value.equation))


def verify_arithmetic_proof(proof: ArithmeticProof | None,
                            expression: Expression) -> bool:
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
                        or type(right.numerator) is not int or type(right.denominator) is not int
                        or left.denominator <= 0 or left.numerator != right.numerator
                        or left.denominator != right.denominator):
                    return False
            elif isinstance(left, BinaryExpression) and isinstance(right, BinaryExpression):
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
        if not isinstance(node, ArithmeticProof) or not _is_fraction(node.value) or not _is_tuple(node.children):
            return False
        if not same_expression(node.expression, expected):
            return False
        if isinstance(expected, RationalTerm):
            return (node.rule == "rational" and not node.children
                    and node.value.numerator * expected.denominator == expected.numerator * node.value.denominator)
        if not isinstance(expected, BinaryExpression) or len(node.children) != 2 or node.rule != expected.operation:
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


def _verify_affine_pair(expressions: Equation, first: AffineProof, second: AffineProof) -> bool:
    if not _is_equation(expressions):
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
            return (expression.name == "x" and node.rule == "variable" and not node.children
                    and node.coefficient == 1 and node.constant == 0)
        if (not isinstance(expression, BinaryExpression) or len(node.children) != 2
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

    return verify(first, expressions.left, 0) and verify(second, expressions.right, 0)


def verify_equivalence_certificate(certificate: object) -> bool:
    """Verify affine equality for all rational inputs, or an exact counterexample."""
    if not isinstance(certificate, EquivalenceCertificate):
        return False
    if (not _valid_identifier(certificate.skill_id) or not _is_equation(certificate.expressions)
            or certificate.preconditions != ("rational_coefficients", "constant_nonzero_divisors")
            or type(certificate.answer) is not bool
            or not _verify_affine_pair(certificate.expressions, certificate.left, certificate.right)):
        return False
    left, right = certificate.left, certificate.right
    if certificate.answer:
        return (certificate.counterexample is None and left.coefficient == right.coefficient
                and left.constant == right.constant)
    if not _is_fraction(certificate.counterexample):
        return False
    counterexample = certificate.counterexample
    if counterexample is None:
        return False
    return (left.coefficient * counterexample + left.constant !=
            right.coefficient * counterexample + right.constant)


def verify_equation_certificate(certificate: object) -> bool:
    """Check affine rule traces and unique-solution substitution independently."""
    if not isinstance(certificate, EquationCertificate):
        return False
    if (not _valid_identifier(certificate.skill_id)
            or not _is_equation(certificate.equation) or not _is_fraction(certificate.answer)
            or certificate.preconditions !=
               ("rational_coefficients", "constant_nonzero_divisors", "unique_solution")
            or not _verify_affine_pair(certificate.equation, certificate.left, certificate.right)):
        return False
    left, right = certificate.left, certificate.right
    steps = certificate.transformations
    if not _is_tuple(steps) or len(steps) != 3:
        return False
    for step, rule in zip(steps, ("subtract_right_variable", "subtract_left_constant",
                                  "divide_nonzero_coefficient")):
        if not _valid_transformation(step, rule):
            return False
    first, second, final = (step.equation for step in steps)
    coefficient = first.left_coefficient
    return (first.left_coefficient + right.coefficient == left.coefficient
            and first.left_constant == left.constant and first.right_coefficient == 0
            and first.right_constant == right.constant
            and second.left_coefficient == coefficient and second.right_coefficient == 0
            and second.left_constant == 0
            and second.right_constant + first.left_constant == first.right_constant
            and coefficient != 0 and final.left_coefficient == 1 and final.left_constant == 0
            and final.right_coefficient == 0
            and final.right_constant * coefficient == second.right_constant
            and final.right_constant == certificate.answer
            and left.coefficient * certificate.answer + left.constant ==
                right.coefficient * certificate.answer + right.constant)
