"""Shared mathematical objects, independent of generators and proof procedures."""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Literal


MAX_EXPRESSION_DEPTH = 32
MAX_EXPRESSION_NODES = 255


def _valid_name(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", value) is not None


def _is_function(value: object) -> bool:
    return isinstance(value, FunctionExpression)


def _is_tuple(value: object) -> bool:
    return isinstance(value, tuple)


@dataclass(frozen=True)
class RationalTerm:
    numerator: int
    denominator: int

    def __post_init__(self) -> None:
        if type(self.numerator) is not int or type(self.denominator) is not int or self.denominator <= 0:
            raise ValueError("A rational term requires an integer numerator and a positive integer denominator")


@dataclass(frozen=True)
class Variable:
    name: str = "x"

    def __post_init__(self) -> None:
        if not _valid_name(self.name):
            raise ValueError("A variable requires an ASCII mathematical identifier")


@dataclass(frozen=True)
class BinaryExpression:
    operation: Literal["add", "subtract", "multiply", "divide"]
    left: Expression
    right: Expression


@dataclass(frozen=True)
class PowerExpression:
    base: Expression
    exponent: int


@dataclass(frozen=True)
class FunctionExpression:
    name: str
    arguments: tuple[Expression, ...]


Expression = RationalTerm | Variable | BinaryExpression | PowerExpression | FunctionExpression


@dataclass(frozen=True)
class Equation:
    left: Expression
    right: Expression


@dataclass(frozen=True)
class EquivalenceExpression:
    source: RationalTerm
    target_denominator: int


@dataclass(frozen=True)
class ComparisonExpression:
    left: RationalTerm
    right: RationalTerm


def expression_children(expression: Expression) -> tuple[Expression, ...]:
    if isinstance(expression, (RationalTerm, Variable)):
        return ()
    if isinstance(expression, BinaryExpression):
        return expression.left, expression.right
    if isinstance(expression, PowerExpression):
        return (expression.base,)
    if _is_function(expression):
        return expression.arguments
    raise ValueError("Unsupported mathematical object")


def validate_expression(expression: Expression, *, max_nodes: int = MAX_EXPRESSION_NODES) -> None:
    """Check syntax and resource limits, not mathematical identities or domains."""
    pending = [(expression, 0)]
    count = 0
    while pending:
        node, depth = pending.pop()
        count += 1
        if depth > MAX_EXPRESSION_DEPTH or count > max_nodes:
            raise ValueError("Expression exceeds the supported complexity")
        if isinstance(node, RationalTerm):
            if (type(node.numerator) is not int or type(node.denominator) is not int
                    or node.denominator <= 0 or max(abs(node.numerator).bit_length(),
                                                   node.denominator.bit_length()) > 4096):
                raise ValueError("Invalid or oversized rational term")
        elif isinstance(node, Variable):
            if not _valid_name(node.name):
                raise ValueError("Invalid mathematical variable")
        elif isinstance(node, BinaryExpression):
            if node.operation not in ("add", "subtract", "multiply", "divide"):
                raise ValueError("Unsupported binary operation")
        elif isinstance(node, PowerExpression):
            if type(node.exponent) is not int or abs(node.exponent) > 64:
                raise ValueError("An integer power must be between -64 and 64")
        elif _is_function(node):
            if (node.name not in ("sqrt", "abs", "min", "max")
                    or not _is_tuple(node.arguments)
                    or len(node.arguments) not in ((1,) if node.name in ("sqrt", "abs") else (2,))):
                raise ValueError("Unsupported function or function arity")
        else:
            raise ValueError("Unsupported mathematical object")
        pending.extend((child, depth + 1) for child in expression_children(node))


def format_expression(expression: Expression) -> str:
    validate_expression(expression, max_nodes=8191)

    def render(node: Expression) -> str:
        if isinstance(node, RationalTerm):
            return str(node.numerator) if node.denominator == 1 else f"{node.numerator}/{node.denominator}"
        if isinstance(node, Variable):
            return node.name
        if isinstance(node, BinaryExpression):
            symbol = {"add": "+", "subtract": "-", "multiply": "*", "divide": "/"}[node.operation]
            return f"({render(node.left)} {symbol} {render(node.right)})"
        if isinstance(node, PowerExpression):
            return f"({render(node.base)} ** {node.exponent})"
        return f"{node.name}({', '.join(render(arg) for arg in node.arguments)})"

    return render(expression)
