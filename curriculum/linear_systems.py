"""Registered exact row operations and complete rational linear-system derivations."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from fractions import Fraction
from types import MappingProxyType
from typing import Literal

from .expressions import BinaryExpression, Equation, Expression, RationalTerm, Variable
from .symbolic import RewriteCertificate, UnsupportedMathematics, free_variables, rational_form


Matrix = tuple[tuple[Fraction, ...], ...]


def _is_fraction(value: object) -> bool:
    return isinstance(value, Fraction)


@dataclass(frozen=True)
class RowOperation:
    rule: Literal["matrix.swap", "matrix.scale", "matrix.add"]
    target: int
    source: int
    factor: Fraction


@dataclass(frozen=True)
class RowStep:
    operation: RowOperation
    after: Matrix


@dataclass(frozen=True)
class RowRule:
    domain: str
    preconditions: tuple[str, ...]
    transform: Callable[[Matrix, RowOperation], Matrix]


def _transform(matrix: Matrix, operation: RowOperation) -> Matrix:
    target, source, factor = operation.target, operation.source, operation.factor
    if (type(target) is not int or type(source) is not int
            or not 0 <= target < len(matrix) or not 0 <= source < len(matrix)
            or not _is_fraction(factor)):
        raise ValueError("Invalid exact row operation")
    rows = list(matrix)
    if operation.rule == "matrix.swap":
        if factor != 1:
            raise ValueError("A row swap has unit factor")
        rows[target], rows[source] = rows[source], rows[target]
    elif operation.rule == "matrix.scale":
        if not factor or source != target:
            raise ValueError("Row scaling requires a nonzero factor")
        rows[target] = tuple(value * factor for value in rows[target])
    elif operation.rule == "matrix.add":
        if source == target:
            raise ValueError("Row addition requires distinct source and target rows")
        rows[target] = tuple(x + factor * y for x, y in zip(rows[target], rows[source]))
    else:
        raise ValueError("Unknown row operation")
    if any(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 4096
           for row in rows for value in row):
        raise ValueError("Row reduction exceeds the supported coefficient complexity")
    return tuple(rows)


ROW_RULES: Mapping[str, RowRule] = MappingProxyType({
    "matrix.swap": RowRule("rational_linear_systems", ("valid_rows",), _transform),
    "matrix.scale": RowRule("rational_linear_systems", ("nonzero_factor",), _transform),
    "matrix.add": RowRule("rational_linear_systems", ("distinct_rows",), _transform),
})


@dataclass(frozen=True)
class SystemCertificate:
    equations: tuple[Equation, ...]
    variables: tuple[str, ...]
    normalizations: tuple[RewriteCertificate, ...]
    steps: tuple[RowStep, ...]
    reduced: Matrix
    kind: Literal["unique", "infinite", "none"]
    solutions: tuple[RewriteCertificate, ...]


@dataclass(frozen=True)
class SystemResult:
    certificate: SystemCertificate

    @property
    def kind(self) -> Literal["unique", "infinite", "none"]:
        return self.certificate.kind

    @property
    def values(self) -> tuple[tuple[str, Expression], ...]:
        return tuple((name, proof.conclusion)
                     for name, proof in zip(self.certificate.variables, self.certificate.solutions))


def solve_linear_system(equations: tuple[Equation, ...], variables: tuple[str, ...] | None,
                        normalize: Callable[[Expression], RewriteCertificate]) -> SystemCertificate:
    if not 1 <= len(equations) <= 8:
        raise ValueError("A linear system requires one through eight equations")
    names = frozenset(name for eq in equations for expr in (eq.left, eq.right) for name in free_variables(expr))
    variables = tuple(sorted(names)) if variables is None else variables
    if not 1 <= len(variables) <= 8 or len(set(variables)) != len(variables) or names - set(variables):
        raise ValueError("Declare one through eight unique variables covering the system")
    for name in variables:
        Variable(name)
    normalizations = tuple(normalize(BinaryExpression("subtract", eq.left, eq.right)) for eq in equations)
    rows: list[tuple[Fraction, ...]] = []
    for proof in normalizations:
        if proof.conditions:
            raise UnsupportedMathematics("Linear systems require polynomial affine equations without variable domains")
        form = rational_form(proof.conclusion)
        if form.denominator != {(): Fraction(1)}:
            raise UnsupportedMathematics("Linear systems require rational affine coefficients")
        row = [Fraction(0)] * (len(variables) + 1)
        for powers, coefficient in form.numerator.items():
            if not powers:
                row[-1] -= coefficient
            elif len(powers) == 1 and powers[0][1] == 1 and isinstance(powers[0][0], Variable):
                row[variables.index(powers[0][0].name)] += coefficient
            else:
                raise UnsupportedMathematics("Linear systems require rational affine coefficients")
        rows.append(tuple(row))
    matrix = tuple(rows)
    steps: list[RowStep] = []

    def apply(operation: RowOperation) -> None:
        nonlocal matrix
        matrix = ROW_RULES[operation.rule].transform(matrix, operation)
        steps.append(RowStep(operation, matrix))

    pivot_row = 0
    pivots: dict[int, int] = {}
    for column in range(len(variables)):
        pivot = next((r for r in range(pivot_row, len(matrix)) if matrix[r][column]), None)
        if pivot is None:
            continue
        if pivot != pivot_row:
            apply(RowOperation("matrix.swap", pivot_row, pivot, Fraction(1)))
        if matrix[pivot_row][column] != 1:
            apply(RowOperation("matrix.scale", pivot_row, pivot_row, 1 / matrix[pivot_row][column]))
        for r in range(len(matrix)):
            if r != pivot_row and matrix[r][column]:
                apply(RowOperation("matrix.add", r, pivot_row, -matrix[r][column]))
        pivots[column] = pivot_row
        pivot_row += 1
        if pivot_row == len(matrix):
            break
    inconsistent = any(not any(row[:-1]) and row[-1] for row in matrix)
    kind = "none" if inconsistent else "unique" if len(pivots) == len(variables) else "infinite"
    solutions: list[RewriteCertificate] = []
    if not inconsistent:
        for column, name in enumerate(variables):
            expression: Expression
            if column not in pivots:
                expression = Variable(name)
            else:
                row = matrix[pivots[column]]
                expression = RationalTerm(row[-1].numerator, row[-1].denominator)
                for free, free_name in enumerate(variables):
                    if free not in pivots and row[free]:
                        coefficient = -row[free]
                        expression = BinaryExpression("add", expression, BinaryExpression(
                            "multiply", RationalTerm(coefficient.numerator, coefficient.denominator),
                            Variable(free_name)))
            solutions.append(normalize(expression))
    return SystemCertificate(equations, variables, normalizations, tuple(steps), matrix, kind, tuple(solutions))
