"""Independent exact certificate checking; never calls generators or registered transforms."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
from typing import Literal

from .expressions import (
    BinaryExpression, Expression, FunctionExpression, PowerExpression, RationalTerm, Variable,
    expression_children, validate_expression,
)
from .symbolic import DomainCondition, RewriteCertificate, RewriteStep


_Polynomial = dict[tuple[str, ...], Fraction]
_Value = tuple[_Polynomial, _Polynomial]
LiteralRelation = Literal["nonzero", "nonnegative"]


def _tuple(value: object) -> bool:
    return isinstance(value, tuple)


def _step(value: object) -> bool:
    return isinstance(value, RewriteStep)


def _fraction(value: object) -> bool:
    return isinstance(value, Fraction)


@dataclass
class _Checker:
    remaining: int = 200_000

    def clean(self, polynomial: _Polynomial) -> _Polynomial:
        self.remaining -= len(polynomial) + 1
        result = {key: value for key, value in polynomial.items() if value}
        if (self.remaining < 0 or len(result) > 1024
                or any(len(key) > 128 for key in result)
                or any(max(abs(c.numerator).bit_length(), c.denominator.bit_length()) > 8192
                       for c in result.values())):
            raise ValueError("Proof exceeds the checking complexity limit")
        return result

    def plus(self, first: _Polynomial, second: _Polynomial, sign: int = 1) -> _Polynomial:
        result = dict(first)
        for key, value in second.items():
            result[key] = result.get(key, Fraction(0)) + sign * value
        return self.clean(result)

    def times(self, first: _Polynomial, second: _Polynomial) -> _Polynomial:
        self.remaining -= len(first) * len(second)
        if self.remaining < 0:
            raise ValueError("Proof exceeds the checking complexity limit")
        result: _Polynomial = {}
        for x, a in first.items():
            for y, b in second.items():
                powers: list[str] = []
                coefficient = a * b
                for atom in sorted(x + y):
                    if atom.startswith("r:") and atom in powers:
                        powers.remove(atom)
                        coefficient *= Fraction(atom[2:])
                    else:
                        powers.append(atom)
                key = tuple(powers)
                result[key] = result.get(key, Fraction(0)) + coefficient
        return self.clean(result)

    @staticmethod
    def number(value: Fraction) -> _Value:
        return ({(): value} if value else {}, {(): Fraction(1)})

    @staticmethod
    def scalar(value: _Value) -> Fraction | None:
        numerator, denominator = value
        if not denominator:
            raise ValueError("Undefined mathematical value")
        if not numerator:
            return Fraction(0)
        key = next(iter(denominator))
        coefficient = numerator.get(key, Fraction(0)) / denominator[key]
        if numerator == {m: c * coefficient for m, c in denominator.items()}:
            return coefficient
        return None

    def sign(self, value: _Value) -> int | None:
        scalar = self.scalar(value)
        if scalar is not None:
            return (scalar > 0) - (scalar < 0)
        if len(value[0]) == len(value[1]) == 1:
            numerator, a = next(iter(value[0].items()))
            denominator, b = next(iter(value[1].items()))
            if all(atom.startswith("r:") and Fraction(atom[2:]) > 0 for atom in numerator + denominator):
                return 1 if a * b > 0 else -1
        return None

    def operation(self, operation: str, left: _Value, right: _Value) -> _Value:
        a, b = left
        c, d = right
        if operation in ("add", "subtract"):
            result = (self.plus(self.times(a, d), self.times(c, b), -1 if operation == "subtract" else 1),
                      self.times(b, d))
        elif operation == "multiply":
            result = self.times(a, c), self.times(b, d)
        elif operation == "divide":
            if not c:
                raise ValueError("Division by zero in proof")
            result = self.times(a, d), self.times(b, c)
        else:
            raise ValueError("Unknown proof operation")
        return result

    def value(self, node: Expression) -> _Value:
        if isinstance(node, RationalTerm):
            return self.number(Fraction(node.numerator, node.denominator))
        if isinstance(node, Variable):
            return {("v:" + node.name,): Fraction(1)}, {(): Fraction(1)}
        if isinstance(node, BinaryExpression):
            return self.operation(node.operation, self.value(node.left), self.value(node.right))
        if isinstance(node, PowerExpression):
            base = self.value(node.base)
            if node.exponent <= 0 and not base[0]:
                raise ValueError("Undefined nonpositive power")
            result = self.number(Fraction(1))
            for _ in range(abs(node.exponent)):
                result = self.operation("multiply", result, base)
            return (result[1], result[0]) if node.exponent < 0 else result
        arguments = tuple(self.scalar(self.value(arg)) for arg in node.arguments)
        if all(value is not None for value in arguments):
            values = tuple(value for value in arguments if value is not None)
            if node.name == "abs":
                return self.number(abs(values[0]))
            if node.name in ("min", "max"):
                return self.number(min(values) if node.name == "min" else max(values))
            value = values[0]
            if value < 0:
                raise ValueError("Nonreal square root")
            p, q = math.isqrt(value.numerator), math.isqrt(value.denominator)
            if p * p == value.numerator and q * q == value.denominator:
                return self.number(Fraction(p, q))
            if node.name == "sqrt":
                return {("r:" + str(value),): Fraction(1)}, {(): Fraction(1)}
        return {("f:" + repr(node),): Fraction(1)}, {(): Fraction(1)}

    def equal(self, left: _Value, right: _Value) -> bool:
        return self.times(left[0], right[1]) == self.times(right[0], left[1])

    def divisible(self, whole: _Polynomial, part: _Polynomial) -> bool:
        atoms = sorted({atom for monomial in (*whole, *part) for atom in monomial})

        def order(monomial: tuple[str, ...]) -> tuple[int, tuple[int, ...]]:
            return len(monomial), tuple(monomial.count(atom) for atom in atoms)

        if not part:
            return False
        lead = max(part, key=order)
        remaining = dict(whole)
        while remaining:
            first = max(remaining, key=order)
            powers: list[str] = list(first)
            for atom in lead:
                if atom not in powers:
                    return False
                powers.remove(atom)
            quotient = {tuple(powers): remaining[first] / part[lead]}
            remaining = self.plus(remaining, self.times(quotient, part), -1)
        return True


def _function_atoms(node: Expression) -> set[FunctionExpression]:
    result: set[FunctionExpression] = set()
    if isinstance(node, FunctionExpression):
        result.add(node)
    for child in expression_children(node):
        result.update(_function_atoms(child))
    return result


def _normal_shape(node: Expression, allowed_functions: set[FunctionExpression]) -> bool:
    if isinstance(node, (RationalTerm, Variable)):
        return True
    if isinstance(node, FunctionExpression):
        return node in allowed_functions
    if isinstance(node, PowerExpression):
        return (node.exponent > 0 and isinstance(node.base, (Variable, FunctionExpression))
                and _normal_shape(node.base, allowed_functions))
    return (node.operation in ("add", "multiply")
            and _normal_shape(node.left, allowed_functions) and _normal_shape(node.right, allowed_functions))


def _replace_variables(node: Expression, values: dict[str, Expression]) -> Expression:
    if isinstance(node, RationalTerm):
        return node
    if isinstance(node, Variable):
        return values.get(node.name, node)
    if isinstance(node, BinaryExpression):
        return BinaryExpression(node.operation, _replace_variables(node.left, values),
                                _replace_variables(node.right, values))
    if isinstance(node, PowerExpression):
        return PowerExpression(_replace_variables(node.base, values), node.exponent)
    return FunctionExpression(node.name, tuple(_replace_variables(arg, values) for arg in node.arguments))


def verify_rewrite(certificate: object) -> bool:
    """Check the entire ordered proof, source bindings, domain obligations and conclusion."""
    if not isinstance(certificate, RewriteCertificate):
        return False
    try:
        if (certificate.operation not in ("simplify", "substitute", "evaluate")
                or not _tuple(certificate.bindings) or not _tuple(certificate.steps)
                or not _tuple(certificate.conditions) or not 1 <= len(certificate.steps) <= 8191):
            return False
        validate_expression(certificate.source, max_nodes=8191)
        bindings: dict[str, Expression] = {}
        for name, value in certificate.bindings:
            Variable(name)
            validate_expression(value, max_nodes=8191)
            if name in bindings:
                return False
            bindings[name] = value
        if certificate.operation == "simplify" and bindings:
            return False
        root = _replace_variables(certificate.source, bindings)
        validate_expression(root, max_nodes=8191)
        checker = _Checker()
        all_conditions: list[DomainCondition] = []
        results: list[_Value] = []
        for index, step in enumerate(certificate.steps):
            if (not _step(step) or not _tuple(step.premises) or not _tuple(step.conditions)):
                return False
            validate_expression(step.before, max_nodes=8191)
            validate_expression(step.after, max_nodes=8191)
            children = expression_children(step.before)
            if (len(children) != len(step.premises)
                    or any(type(i) is not int or not 0 <= i < index for i in step.premises)
                    or any(certificate.steps[i].before != child for i, child in zip(step.premises, children))):
                return False
            after_children = tuple(certificate.steps[i].after for i in step.premises)
            local: list[DomainCondition] = []

            def condition(relation: LiteralRelation, raw: Expression, value: _Value) -> bool:
                sign = checker.sign(value)
                if sign is None:
                    local.append(DomainCondition(relation, raw))
                    return True
                return sign != 0 if relation == "nonzero" else sign >= 0

            node = step.before
            if isinstance(node, RationalTerm):
                expected_rule, rebuilt = "rational.reduce", node
            elif isinstance(node, Variable):
                expected_rule, rebuilt = "variable.identity", node
            elif isinstance(node, BinaryExpression):
                expected_rule = f"arithmetic.{node.operation}"
                rebuilt = BinaryExpression(node.operation, after_children[0], after_children[1])
                if node.operation == "divide" and not condition("nonzero", node.right, results[step.premises[1]]):
                    return False
            elif isinstance(node, PowerExpression):
                expected_rule = "power.integer"
                rebuilt = PowerExpression(after_children[0], node.exponent)
                if node.exponent <= 0 and not condition("nonzero", node.base, results[step.premises[0]]):
                    return False
            else:
                expected_rule = f"function.{node.name}"
                rebuilt = FunctionExpression(node.name, after_children)
                if node.name == "sqrt" and not condition("nonnegative", node.arguments[0],
                                                        results[step.premises[0]]):
                    return False
            if step.rule != expected_rule or step.conditions != tuple(local):
                return False
            expected, actual = checker.value(rebuilt), checker.value(step.after)
            allowed_functions = _function_atoms(rebuilt)
            shape = (_normal_shape(step.after.left, allowed_functions)
                     and _normal_shape(step.after.right, allowed_functions)
                     if isinstance(step.after, BinaryExpression) and step.after.operation == "divide"
                     else _normal_shape(step.after, allowed_functions))
            if (not shape or not checker.equal(expected, actual)
                    or not checker.divisible(expected[1], actual[1])):
                return False
            results.append(actual)
            for item in local:
                if item not in all_conditions:
                    all_conditions.append(item)
        validate_expression(certificate.conclusion, max_nodes=8191)
        if (certificate.steps[-1].before != root or certificate.steps[-1].after != certificate.conclusion
                or tuple(all_conditions) != certificate.conditions):
            return False
        reachable: set[int] = set()
        pending = [len(certificate.steps) - 1]
        while pending:
            index = pending.pop()
            if index not in reachable:
                reachable.add(index)
                pending.extend(certificate.steps[index].premises)
        if len(reachable) != len(certificate.steps):
            return False
        if certificate.operation == "evaluate":
            if certificate.conditions:
                return False
            pending_nodes = [certificate.conclusion, *(c.expression for c in certificate.conditions)]
            while pending_nodes:
                node = pending_nodes.pop()
                if isinstance(node, Variable):
                    return False
                pending_nodes.extend(expression_children(node))
        return True
    except (ValueError, TypeError, AttributeError, RecursionError, ZeroDivisionError, OverflowError):
        return False


_FieldValue = tuple[Fraction, Fraction]


def _field_operation(operation: str, x: _FieldValue, y: _FieldValue, radicand: Fraction) -> _FieldValue:
    p, q = x
    r, s = y
    if operation == "add":
        return p + r, q + s
    if operation == "subtract":
        return p - r, q - s
    if operation == "multiply":
        return p * r + q * s * radicand, p * s + q * r
    if operation != "divide":
        raise ValueError("Unsupported algebraic-number operation")
    norm = r * r - s * s * radicand
    if not norm:
        raise ValueError("Undefined algebraic-number quotient")
    return (p * r - q * s * radicand) / norm, (q * r - p * s) / norm


def _field(node: Expression, radicand: Fraction, variable: str = "", value: _FieldValue | None = None) -> _FieldValue:
    if isinstance(node, RationalTerm):
        return Fraction(node.numerator, node.denominator), Fraction(0)
    if isinstance(node, Variable):
        if node.name != variable or value is None:
            raise ValueError("Unbound variable in algebraic-number evaluation")
        return value
    if isinstance(node, BinaryExpression):
        return _field_operation(node.operation, _field(node.left, radicand, variable, value),
                                _field(node.right, radicand, variable, value), radicand)
    if isinstance(node, PowerExpression):
        base = _field(node.base, radicand, variable, value)
        if node.exponent <= 0 and base == (0, 0):
            raise ValueError("Undefined algebraic-number power")
        result = Fraction(1), Fraction(0)
        for _ in range(abs(node.exponent)):
            result = _field_operation("multiply", result, base, radicand)
        return _field_operation("divide", (Fraction(1), Fraction(0)), result, radicand) if node.exponent < 0 else result
    if node.name == "sqrt":
        argument = _field(node.arguments[0], radicand, variable, value)
        if argument[1] == 0 and argument[0] >= 0:
            p, q = math.isqrt(argument[0].numerator), math.isqrt(argument[0].denominator)
            if p * p == argument[0].numerator and q * q == argument[0].denominator:
                return Fraction(p, q), Fraction(0)
            if argument[0] == radicand:
                return Fraction(0), Fraction(1)
    raise ValueError("Expression is outside this exact quadratic number field")


def verify_solution(certificate: object) -> bool:
    from .math_engine import SolveCertificate
    if not isinstance(certificate, SolveCertificate):
        return False
    try:
        Variable(certificate.variable)
        if not verify_rewrite(certificate.normalization):
            return False
        if (certificate.normalization.source != BinaryExpression(
                "subtract", certificate.equation.left, certificate.equation.right)
                or certificate.variable in dict(certificate.normalization.bindings)
                or not _tuple(certificate.candidates) or not _tuple(certificate.values)
                or not _tuple(certificate.root_derivations)):
            return False
        pending = [certificate.normalization.conclusion,
                   *(condition.expression for condition in certificate.normalization.conditions)]
        while pending:
            node = pending.pop()
            if isinstance(node, Variable) and node.name != certificate.variable:
                return False
            pending.extend(expression_children(node))
        checker = _Checker()
        numerator, _ = checker.value(certificate.normalization.conclusion)
        coefficients: dict[int, Fraction] = {}
        for monomial, coefficient in numerator.items():
            if any(atom != "v:" + certificate.variable for atom in monomial):
                return False
            coefficients[len(monomial)] = coefficient
        degree = max(coefficients, default=0)
        if degree > 2:
            return False
        a, b, c = (coefficients.get(i, Fraction(0)) for i in (2, 1, 0))
        discriminant = b * b - 4 * a * c if degree == 2 else Fraction(0)
        count = (2 if discriminant > 0 else 1 if discriminant == 0 else 0) if degree == 2 else int(degree == 1)
        if len(certificate.candidates) != count or len(certificate.root_derivations) != count:
            return False
        expected_sources: list[Expression] = []

        def term(number: Fraction | int) -> RationalTerm:
            value = Fraction(number)
            return RationalTerm(value.numerator, value.denominator)

        if degree == 1:
            expected_sources.append(BinaryExpression("divide", term(-c), term(b)))
        elif degree == 2 and count:
            discriminant_expression = BinaryExpression(
                "subtract", PowerExpression(term(b), 2),
                BinaryExpression("multiply", term(4), BinaryExpression("multiply", term(a), term(c))))
            root = FunctionExpression("sqrt", (discriminant_expression,))
            for sign in ((1,) if discriminant == 0 else (-1, 1)):
                expected_sources.append(BinaryExpression(
                    "divide", BinaryExpression("add", term(-b), BinaryExpression("multiply", term(sign), root)),
                    term(2 * a)))
        for proof, source, candidate in zip(certificate.root_derivations, expected_sources, certificate.candidates):
            if (not verify_rewrite(proof) or proof.source != source or proof.conclusion != candidate
                    or proof.bindings or proof.conditions or proof.operation != "simplify"):
                return False
        radicand = max(Fraction(0), discriminant)
        checked: list[_FieldValue] = []
        allowed: list[Expression] = []
        for candidate in certificate.candidates:
            validate_expression(candidate, max_nodes=8191)
            value = _field(candidate, radicand)
            if value in checked:
                return False
            checked.append(value)
            square = _field_operation("multiply", value, value, radicand)
            if (a * square[0] + b * value[0] + c, a * square[1] + b * value[1]) != (0, 0):
                return False
            excluded = False
            for condition in certificate.normalization.conditions:
                if condition.relation != "nonzero":
                    return False
                try:
                    evaluated = _field(condition.expression, radicand, certificate.variable, value)
                    excluded = excluded or evaluated == (0, 0)
                except ZeroDivisionError:
                    excluded = True
                if excluded:
                    break
            if not excluded:
                allowed.append(candidate)
        kind = "all" if not coefficients else "finite" if allowed else "none"
        return certificate.kind == kind and certificate.values == tuple(allowed)
    except (ValueError, TypeError, AttributeError, RecursionError, ZeroDivisionError, OverflowError):
        return False


def verify_system(certificate: object) -> bool:
    from .linear_systems import RowStep, SystemCertificate
    if not isinstance(certificate, SystemCertificate):
        return False
    try:
        if (not _tuple(certificate.equations) or not _tuple(certificate.variables)
                or not _tuple(certificate.normalizations) or not _tuple(certificate.steps)
                or not _tuple(certificate.solutions) or not _tuple(certificate.reduced)
                or not 1 <= len(certificate.equations) <= 8 or not 1 <= len(certificate.variables) <= 8
                or len(certificate.normalizations) != len(certificate.equations)
                or len(set(certificate.variables)) != len(certificate.variables) or len(certificate.steps) > 128):
            return False
        for name in certificate.variables:
            Variable(name)
        checker = _Checker()
        matrix: list[list[Fraction]] = []
        width = len(certificate.variables)
        for eq, proof in zip(certificate.equations, certificate.normalizations):
            if (not verify_rewrite(proof) or proof.source != BinaryExpression("subtract", eq.left, eq.right)
                    or proof.bindings or proof.conditions):
                return False
            pending = [eq.left, eq.right]
            while pending:
                node = pending.pop()
                if isinstance(node, Variable) and node.name not in certificate.variables:
                    return False
                pending.extend(expression_children(node))
            numerator, denominator = checker.value(proof.conclusion)
            if set(denominator) != {()}:
                return False
            divisor = denominator[()]
            row = [Fraction(0)] * (width + 1)
            for monomial, coefficient in numerator.items():
                if not monomial:
                    row[-1] -= coefficient / divisor
                elif len(monomial) == 1 and monomial[0].startswith("v:"):
                    row[certificate.variables.index(monomial[0][2:])] += coefficient / divisor
                else:
                    return False
            matrix.append(row)
        for step in certificate.steps:
            if type(step) is not RowStep:
                return False
            operation = step.operation
            target, source, factor = operation.target, operation.source, operation.factor
            if (type(target) is not int or type(source) is not int or not _fraction(factor)
                    or not 0 <= target < len(matrix) or not 0 <= source < len(matrix)
                    or max(abs(factor.numerator).bit_length(), factor.denominator.bit_length()) > 4096):
                return False
            if operation.rule == "matrix.swap" and factor == 1:
                matrix[source], matrix[target] = matrix[target], matrix[source]
            elif operation.rule == "matrix.scale" and factor and source == target:
                matrix[target] = [factor * value for value in matrix[target]]
            elif operation.rule == "matrix.add" and target != source:
                matrix[target] = [matrix[target][j] + factor * matrix[source][j] for j in range(width + 1)]
            else:
                return False
            if (any(max(abs(v.numerator).bit_length(), v.denominator.bit_length()) > 4096
                    for row in matrix for v in row) or tuple(tuple(row) for row in matrix) != step.after):
                return False
        if tuple(tuple(row) for row in matrix) != certificate.reduced:
            return False
        pivots: dict[int, int] = {}
        previous, zero_seen = -1, False
        inconsistent = False
        for index, row in enumerate(matrix):
            first = next((j for j in range(width) if row[j]), None)
            if first is None:
                zero_seen = True
                inconsistent = inconsistent or row[-1] != 0
                continue
            if (zero_seen or first <= previous or row[first] != 1
                    or any(matrix[r][first] != 0 for r in range(len(matrix)) if r != index)):
                return False
            pivots[first], previous = index, first
        expected_kind = "none" if inconsistent else "unique" if len(pivots) == width else "infinite"
        if certificate.kind != expected_kind or len(certificate.solutions) != (0 if inconsistent else width):
            return False
        for column, proof in enumerate(certificate.solutions):
            expression: Expression
            if column not in pivots:
                expression = Variable(certificate.variables[column])
            else:
                row = matrix[pivots[column]]
                expression = RationalTerm(row[-1].numerator, row[-1].denominator)
                for free, name in enumerate(certificate.variables):
                    if free not in pivots and row[free]:
                        value = -row[free]
                        expression = BinaryExpression("add", expression, BinaryExpression(
                            "multiply", RationalTerm(value.numerator, value.denominator), Variable(name)))
            if (proof.source != expression or proof.bindings or proof.conditions
                    or not verify_rewrite(proof)):
                return False
        return True
    except (ValueError, TypeError, AttributeError, RecursionError, ZeroDivisionError, OverflowError):
        return False
