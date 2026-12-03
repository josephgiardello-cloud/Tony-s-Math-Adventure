"""Readable steps for certificates already checked against a reviewed assessment."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from .equation_engine import (
    EquationCertificate, EquivalenceCertificate,
)
from .expressions import format_expression as _expression
from .fraction_engine import (
    ComparisonExpression, EquivalenceExpression, FractionCertificate, RationalTerm,
)


@dataclass(frozen=True)
class SolutionStep:
    rule: str
    statement: str


def _term(value: RationalTerm) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _affine(coefficient: Fraction, constant: Fraction) -> str:
    if not coefficient:
        return str(constant)
    variable = "x" if coefficient == 1 else "-x" if coefficient == -1 else f"({coefficient}) * x"
    return variable if not constant else f"{variable} {'+' if constant > 0 else '-'} {abs(constant)}"


def _fraction_steps(certificate: FractionCertificate) -> tuple[SolutionStep, ...]:
    expression, steps = certificate.expression, certificate.steps
    if isinstance(expression, EquivalenceExpression):
        source, scaled = expression.source, steps[0].value
        factor = scaled.denominator // source.denominator
        return (SolutionStep(steps[0].rule,
                             f"Multiply numerator and denominator by {factor}: {_term(source)} = {_term(scaled)}."),)
    if isinstance(expression, ComparisonExpression):
        left, right = steps[0].value, steps[1].value
        return (
            SolutionStep(steps[0].rule, f"Use equal-sized units: {_term(expression.left)} = {_term(left)}."),
            SolutionStep(steps[1].rule, f"Use the same units: {_term(expression.right)} = {_term(right)}."),
            SolutionStep("compare_like_units",
                         f"The denominators match, so compare {left.numerator} and {right.numerator}: "
                         f"{_term(expression.left)} {certificate.answer} {_term(expression.right)}."),
        )
    if not isinstance(expression.left, RationalTerm) or not isinstance(expression.right, RationalTerm):
        raise ValueError("This fraction certificate has no supported readable derivation")
    left, right = expression.left, expression.right
    lines: list[SolutionStep] = []
    if expression.operation in ("add", "subtract"):
        first, second, result = (step.value for step in steps)
        symbol = "+" if expression.operation == "add" else "-"
        lines.extend((
            SolutionStep(steps[0].rule, f"Use equal-sized units: {_term(left)} = {_term(first)}."),
            SolutionStep(steps[1].rule, f"Use the same units: {_term(right)} = {_term(second)}."),
            SolutionStep(steps[2].rule,
                         f"Combine the numerators and keep the common denominator: "
                         f"{_term(first)} {symbol} {_term(second)} = {_term(result)}."),
        ))
    elif expression.operation == "multiply":
        result = steps[0].value
        lines.append(SolutionStep(
            steps[0].rule, f"Multiply the numerators and multiply the denominators: "
            f"({_term(left)}) * ({_term(right)}) = {_term(result)}."))
    elif expression.operation == "divide":
        reciprocal, result = (step.value for step in steps)
        lines.extend((
            SolutionStep(steps[0].rule,
                         f"The divisor {_term(right)} is nonzero. Its reciprocal is {_term(reciprocal)}."),
            SolutionStep(steps[1].rule,
                         f"Multiply by that reciprocal: ({_term(left)}) / ({_term(right)}) = "
                         f"({_term(left)}) * ({_term(reciprocal)}) = {_term(result)}."),
        ))
    else:
        raise ValueError("This fraction operation has no supported readable derivation")
    lines.append(SolutionStep(
        "simplify_fraction",
        f"Write the result in simplest form: {_term(result)} = {certificate.answer}."))
    return tuple(lines)


def render_certificate(certificate: FractionCertificate | EquationCertificate | EquivalenceCertificate
                       ) -> tuple[SolutionStep, ...]:
    """Format checked mathematical steps; this formatter is not a proof verifier."""
    if isinstance(certificate, FractionCertificate):
        return _fraction_steps(certificate)
    if isinstance(certificate, EquivalenceCertificate):
        left, right = certificate.left, certificate.right
        lines = [
            SolutionStep("normalize_left",
                         f"The left expression {_expression(certificate.expressions.left)} becomes "
                         f"{_affine(left.coefficient, left.constant)}."),
            SolutionStep("normalize_right",
                         f"The right expression {_expression(certificate.expressions.right)} becomes "
                         f"{_affine(right.coefficient, right.constant)}."),
        ]
        if certificate.answer:
            lines.append(SolutionStep(
                "compare_coefficients", "Both the x coefficients and constants match. "
                "The expressions are equal for every rational x."))
        elif certificate.counterexample is not None:
            value = certificate.counterexample
            lines.append(SolutionStep(
                "counterexample", f"At x = {value}, the left expression gives "
                f"{left.coefficient * value + left.constant} and the right gives "
                f"{right.coefficient * value + right.constant}. "
                "These are different, so the expressions are not equivalent."))
        return tuple(lines)
    equation = certificate.equation
    left, right = certificate.left, certificate.right
    lines = [
        SolutionStep("given_equation",
                     f"Start with {_expression(equation.left)} = {_expression(equation.right)}."),
        SolutionStep("normalize_equation",
                     f"Collect variable and constant terms: {_affine(left.coefficient, left.constant)} = "
                     f"{_affine(right.coefficient, right.constant)}."),
    ]
    coefficient, constant, right_coefficient = left.coefficient, left.constant, right.coefficient
    for step in certificate.transformations:
        if step.rule == "subtract_right_variable":
            instruction = f"Subtract ({right_coefficient}) * x from both sides"
        elif step.rule == "subtract_left_constant":
            instruction = f"Subtract ({constant}) from both sides"
        elif step.rule == "divide_nonzero_coefficient":
            instruction = f"Divide both sides by the nonzero coefficient ({coefficient})"
        else:
            raise ValueError("This equation rule has no supported readable derivation")
        state = step.equation
        lines.append(SolutionStep(
            step.rule, f"{instruction}: {_affine(state.left_coefficient, state.left_constant)} = "
            f"{_affine(state.right_coefficient, state.right_constant)}."))
        coefficient, constant, right_coefficient = state.left_coefficient, state.left_constant, state.right_coefficient
    answer = certificate.answer
    lines.append(SolutionStep(
        "substitute_solution", f"Check x = {answer} in the original equation: the left side gives "
        f"{left.coefficient * answer + left.constant} and the right side gives "
        f"{right.coefficient * answer + right.constant}."))
    return tuple(lines)
