"""Original exact rational-function algebra and registered derivation generation."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from fractions import Fraction
import math
from types import MappingProxyType
from typing import Literal

from .expressions import (
    BinaryExpression, Expression, FunctionExpression, PowerExpression, RationalTerm, Variable,
    expression_children, format_expression, validate_expression,
)
from .fraction_engine import apply_arithmetic_rule


class UnsupportedMathematics(ValueError):
    """A requested operation lies outside the engine's declared exact domain."""


@dataclass(frozen=True)
class DomainCondition:
    relation: Literal["nonzero", "nonnegative"]
    expression: Expression


@dataclass(frozen=True)
class RewriteStep:
    rule: str
    before: Expression
    after: Expression
    premises: tuple[int, ...]
    conditions: tuple[DomainCondition, ...] = ()


@dataclass(frozen=True)
class RewriteCertificate:
    operation: Literal["simplify", "substitute", "evaluate"]
    source: Expression
    bindings: tuple[tuple[str, Expression], ...]
    steps: tuple[RewriteStep, ...]
    conditions: tuple[DomainCondition, ...]
    conclusion: Expression


Atom = Variable | FunctionExpression
Monomial = tuple[tuple[Atom, int], ...]
Polynomial = dict[Monomial, Fraction]


@dataclass
class _Work:
    remaining: int = 100_000

    def spend(self, count: int) -> None:
        self.remaining -= count
        if self.remaining < 0:
            raise ValueError("Symbolic calculation exceeds the supported complexity")


@dataclass(frozen=True)
class RationalForm:
    numerator: Polynomial
    denominator: Polynomial


def _clean(polynomial: Polynomial) -> Polynomial:
    result: Polynomial = {}
    for monomial, coefficient in polynomial.items():
        powers: list[tuple[Atom, int]] = []
        for atom, exponent in monomial:
            if (isinstance(atom, FunctionExpression) and atom.name == "sqrt"
                    and isinstance(atom.arguments[0], RationalTerm) and exponent >= 2):
                argument = atom.arguments[0]
                coefficient *= Fraction(argument.numerator, argument.denominator) ** (exponent // 2)
                exponent %= 2
            if exponent:
                powers.append((atom, exponent))
        key = tuple(powers)
        result[key] = result.get(key, Fraction(0)) + coefficient
    result = {powers: coefficient for powers, coefficient in result.items() if coefficient}
    if len(result) > 128:
        raise ValueError("Polynomial expansion exceeds 128 terms")
    if any(sum(exponent for _, exponent in monomial) > 64 for monomial in result):
        raise ValueError("Polynomial degree exceeds the supported complexity")
    if any(max(abs(c.numerator).bit_length(), c.denominator.bit_length()) > 4096 for c in result.values()):
        raise ValueError("A symbolic coefficient exceeds the supported complexity")
    return result


def _add(left: Polynomial, right: Polynomial, work: _Work, sign: int = 1) -> Polynomial:
    work.spend(len(left) + len(right))
    result = dict(left)
    for powers, coefficient in right.items():
        result[powers] = result.get(powers, Fraction(0)) + sign * coefficient
    return _clean(result)


def _multiply(left: Polynomial, right: Polynomial, work: _Work) -> Polynomial:
    work.spend(len(left) * len(right))
    result: Polynomial = {}
    for first, a in left.items():
        for second, b in right.items():
            powers = dict(first)
            for atom, exponent in second:
                powers[atom] = powers.get(atom, 0) + exponent
            monomial = tuple(sorted(powers.items(), key=lambda item: format_expression(item[0])))
            result[monomial] = result.get(monomial, Fraction(0)) + a * b
    return _clean(result)


def _divide_monomial(left: Monomial, right: Monomial) -> Monomial | None:
    powers = dict(left)
    for atom, exponent in right:
        if powers.get(atom, 0) < exponent:
            return None
        powers[atom] -= exponent
    return tuple((atom, exponent) for atom, exponent in powers.items() if exponent)


def _quotient(numerator: Polynomial, denominator: Polynomial, work: _Work) -> Polynomial | None:
    atoms = sorted({atom for m in (*numerator, *denominator) for atom, _ in m}, key=format_expression)

    def leading(polynomial: Polynomial) -> Monomial:
        return max(polynomial, key=lambda m: (sum(e for _, e in m),
                                               tuple(dict(m).get(atom, 0) for atom in atoms)))

    divisor = leading(denominator)
    remaining = dict(numerator)
    quotient: Polynomial = {}
    while remaining:
        work.spend(1)
        first = leading(remaining)
        powers = _divide_monomial(first, divisor)
        if powers is None:
            return None
        coefficient = remaining[first] / denominator[divisor]
        quotient[powers] = quotient.get(powers, Fraction(0)) + coefficient
        remaining = _add(remaining, _multiply({powers: coefficient}, denominator, work), work, -1)
    return _clean(quotient)


def _form(numerator: Polynomial, denominator: Polynomial, work: _Work) -> RationalForm:
    numerator, denominator = _clean(numerator), _clean(denominator)
    if not denominator:
        raise ValueError("A symbolic divisor must be nonzero")
    if not numerator:
        return RationalForm({}, {(): Fraction(1)})
    quotient = _quotient(numerator, denominator, work)
    if quotient is not None:
        return RationalForm(quotient, {(): Fraction(1)})
    coefficient = next(iter(denominator.values()))
    return RationalForm(_clean({m: c / coefficient for m, c in numerator.items()}),
                        _clean({m: c / coefficient for m, c in denominator.items()}))


def constant(form: RationalForm) -> Fraction | None:
    if not form.numerator:
        return Fraction(0)
    if set(form.numerator) == {()} and set(form.denominator) == {()}:
        return form.numerator[()] / form.denominator[()]
    return None


def _known_sign(form: RationalForm) -> int | None:
    value = constant(form)
    if value is not None:
        return (value > 0) - (value < 0)
    if len(form.numerator) == len(form.denominator) == 1:
        numerator, a = next(iter(form.numerator.items()))
        denominator, b = next(iter(form.denominator.items()))
        if all(isinstance(atom, FunctionExpression) and atom.name == "sqrt"
               and isinstance(atom.arguments[0], RationalTerm) and atom.arguments[0].numerator > 0
               for atom, _ in (*numerator, *denominator)):
            return 1 if a * b > 0 else -1
    return None


def _number(value: Fraction) -> RationalForm:
    return RationalForm({(): value} if value else {}, {(): Fraction(1)})


def _balanced(operation: Literal["add", "multiply"], parts: list[Expression]) -> Expression:
    if not parts:
        return RationalTerm(0 if operation == "add" else 1, 1)
    while len(parts) > 1:
        parts = [BinaryExpression(operation, parts[i], parts[i + 1]) if i + 1 < len(parts) else parts[i]
                 for i in range(0, len(parts), 2)]
    return parts[0]


def _polynomial_expression(polynomial: Polynomial) -> Expression:
    terms: list[Expression] = []
    for powers, coefficient in sorted(polynomial.items(), key=lambda item: repr(item[0])):
        factors: list[Expression] = []
        if coefficient != 1 or not powers:
            factors.append(RationalTerm(coefficient.numerator, coefficient.denominator))
        factors.extend(atom if exponent == 1 else PowerExpression(atom, exponent) for atom, exponent in powers)
        terms.append(_balanced("multiply", factors))
    return _balanced("add", terms)


def form_expression(form: RationalForm) -> Expression:
    numerator = _polynomial_expression(form.numerator)
    if form.denominator == {(): Fraction(1)}:
        return numerator
    return BinaryExpression("divide", numerator, _polynomial_expression(form.denominator))


@dataclass(frozen=True)
class _RuleInput:
    expression: Expression
    children: tuple[RationalForm, ...]
    work: _Work


@dataclass(frozen=True)
class MathematicalRule:
    domain: str
    preconditions: tuple[str, ...]
    transform: Callable[[_RuleInput], RationalForm]


def _literal(context: _RuleInput) -> RationalForm:
    node = context.expression
    if isinstance(node, RationalTerm):
        return _number(Fraction(node.numerator, node.denominator))
    if isinstance(node, Variable):
        return RationalForm({((node, 1),): Fraction(1)}, {(): Fraction(1)})
    raise ValueError("A literal rule requires a number or variable")


def _binary(context: _RuleInput) -> RationalForm:
    node, work = context.expression, context.work
    if not isinstance(node, BinaryExpression):
        raise ValueError("An arithmetic rule requires a binary expression")
    left, right = context.children
    a, b = constant(left), constant(right)
    if a is not None and b is not None:
        value = apply_arithmetic_rule(node.operation, RationalTerm(a.numerator, a.denominator),
                                      RationalTerm(b.numerator, b.denominator))
        return _number(Fraction(value.numerator, value.denominator))
    if node.operation in ("add", "subtract"):
        numerator = _add(_multiply(left.numerator, right.denominator, work),
                         _multiply(right.numerator, left.denominator, work), work,
                         -1 if node.operation == "subtract" else 1)
        denominator = _multiply(left.denominator, right.denominator, work)
    elif node.operation == "multiply":
        numerator = _multiply(left.numerator, right.numerator, work)
        denominator = _multiply(left.denominator, right.denominator, work)
    else:
        numerator = _multiply(left.numerator, right.denominator, work)
        denominator = _multiply(left.denominator, right.numerator, work)
    return _form(numerator, denominator, work)


def _power(context: _RuleInput) -> RationalForm:
    node, work = context.expression, context.work
    if not isinstance(node, PowerExpression):
        raise ValueError("An integer-power rule requires a power expression")
    base = context.children[0]
    numerator, denominator = {(): Fraction(1)}, {(): Fraction(1)}
    for _ in range(abs(node.exponent)):
        numerator = _multiply(numerator, base.numerator, work)
        denominator = _multiply(denominator, base.denominator, work)
    return _form(denominator, numerator, work) if node.exponent < 0 else _form(numerator, denominator, work)


def _function(context: _RuleInput) -> RationalForm:
    node = context.expression
    if not isinstance(node, FunctionExpression):
        raise ValueError("A function rule requires a function expression")
    values = tuple(constant(child) for child in context.children)
    if all(value is not None for value in values):
        numbers = tuple(value for value in values if value is not None)
        value = numbers[0]
        if node.name == "abs":
            return _number(abs(value))
        if node.name == "min":
            return _number(min(numbers))
        if node.name == "max":
            return _number(max(numbers))
        if value < 0:
            raise ValueError("A real square root requires a nonnegative argument")
        n, d = math.isqrt(value.numerator), math.isqrt(value.denominator)
        if n * n == value.numerator and d * d == value.denominator:
            return _number(Fraction(n, d))
    atom = FunctionExpression(node.name, tuple(form_expression(child) for child in context.children))
    return RationalForm({((atom, 1),): Fraction(1)}, {(): Fraction(1)})


RULE_REGISTRY: Mapping[str, MathematicalRule] = MappingProxyType({
    "rational.reduce": MathematicalRule("rational", ("positive_denominator",), _literal),
    "variable.identity": MathematicalRule("real", ("named_variable",), _literal),
    **{f"arithmetic.{operation}": MathematicalRule(
        "rational_functions", ("nonzero_divisor",) if operation == "divide" else (), _binary)
       for operation in ("add", "subtract", "multiply", "divide")},
    "power.integer": MathematicalRule("rational_functions", ("integer_exponent", "nonzero_base_if_nonpositive"), _power),
    **{f"function.{name}": MathematicalRule(
        "real", ("nonnegative_argument",) if name == "sqrt" else (), _function)
       for name in ("sqrt", "abs", "min", "max")},
})


def substitute_tree(expression: Expression, bindings: Mapping[str, Expression]) -> Expression:
    if isinstance(expression, Variable):
        return bindings.get(expression.name, expression)
    if isinstance(expression, BinaryExpression):
        return BinaryExpression(expression.operation, substitute_tree(expression.left, bindings),
                                substitute_tree(expression.right, bindings))
    if isinstance(expression, PowerExpression):
        return PowerExpression(substitute_tree(expression.base, bindings), expression.exponent)
    if isinstance(expression, FunctionExpression):
        return FunctionExpression(expression.name, tuple(substitute_tree(arg, bindings) for arg in expression.arguments))
    return expression


def free_variables(expression: Expression) -> frozenset[str]:
    validate_expression(expression, max_nodes=8191)
    if isinstance(expression, Variable):
        return frozenset((expression.name,))
    return frozenset(name for child in expression_children(expression) for name in free_variables(child))


def rewrite(expression: Expression, bindings: tuple[tuple[str, Expression], ...] = (), *,
            operation: Literal["simplify", "substitute", "evaluate"] = "simplify") -> RewriteCertificate:
    validate_expression(expression, max_nodes=8191)
    for name, value in bindings:
        Variable(name)
        validate_expression(value, max_nodes=8191)
    if len(dict(bindings)) != len(bindings):
        raise ValueError("Substitution names must be unique")
    root = substitute_tree(expression, dict(bindings))
    validate_expression(root, max_nodes=8191)
    steps: list[RewriteStep] = []
    conditions: list[DomainCondition] = []
    work = _Work()

    def derive(node: Expression) -> tuple[RationalForm, int]:
        children = tuple(derive(child) for child in expression_children(node))
        forms = tuple(form for form, _ in children)
        local: list[DomainCondition] = []

        def require(relation: Literal["nonzero", "nonnegative"], source: Expression, form: RationalForm) -> None:
            sign = _known_sign(form)
            if sign is not None:
                if (relation == "nonzero" and sign == 0) or (relation == "nonnegative" and sign < 0):
                    raise ValueError(f"Mathematical domain requires {relation}")
            else:
                condition = DomainCondition(relation, source)
                local.append(condition)
                if condition not in conditions:
                    conditions.append(condition)

        if isinstance(node, RationalTerm):
            rule = "rational.reduce"
        elif isinstance(node, Variable):
            rule = "variable.identity"
        elif isinstance(node, BinaryExpression):
            rule = f"arithmetic.{node.operation}"
            if node.operation == "divide":
                require("nonzero", node.right, forms[1])
        elif isinstance(node, PowerExpression):
            rule = "power.integer"
            if node.exponent <= 0:
                require("nonzero", node.base, forms[0])
        else:
            rule = f"function.{node.name}"
            if node.name == "sqrt":
                require("nonnegative", node.arguments[0], forms[0])
        result = RULE_REGISTRY[rule].transform(_RuleInput(node, forms, work))
        after = form_expression(result)
        validate_expression(after, max_nodes=8191)
        steps.append(RewriteStep(rule, node, after, tuple(index for _, index in children), tuple(local)))
        return result, len(steps) - 1

    _, index = derive(root)
    conclusion = steps[index].after
    if operation == "evaluate" and (free_variables(conclusion)
                                   or any(free_variables(c.expression) for c in conditions)):
        raise ValueError("Evaluation requires bindings for the remaining variables and domain conditions")
    if operation == "evaluate" and conditions:
        raise UnsupportedMathematics("Cannot certify the remaining closed real domain conditions exactly")
    return RewriteCertificate(operation, expression, bindings, tuple(steps), tuple(conditions), conclusion)


def rational_form(expression: Expression) -> RationalForm:
    certificate = rewrite(expression)
    work = _Work()

    def derive(node: Expression) -> RationalForm:
        children = tuple(derive(child) for child in expression_children(node))
        if isinstance(node, RationalTerm):
            rule = "rational.reduce"
        elif isinstance(node, Variable):
            rule = "variable.identity"
        elif isinstance(node, BinaryExpression):
            rule = f"arithmetic.{node.operation}"
        elif isinstance(node, PowerExpression):
            rule = "power.integer"
        else:
            rule = f"function.{node.name}"
        return RULE_REGISTRY[rule].transform(_RuleInput(node, children, work))

    return derive(certificate.conclusion)


def polynomial_coefficients(expression: Expression, variable: str) -> dict[int, Fraction]:
    form = rational_form(expression)
    coefficients: dict[int, Fraction] = {}
    for monomial, coefficient in form.numerator.items():
        if any(not isinstance(atom, Variable) or atom.name != variable for atom, _ in monomial):
            raise UnsupportedMathematics("Solving requires a univariate rational-function equation")
        degree = sum(exponent for _, exponent in monomial)
        coefficients[degree] = coefficient
    return coefficients
