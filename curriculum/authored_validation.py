"""Bounded independent oracles for explicit authored assessment prompts.

Only complete, recognized prompt forms are checked. These checks do not use
the course grader or derive expected answers from the authored answer fields.
"""
from __future__ import annotations

import ast
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from itertools import permutations
import math
import re

from .course import Task


@dataclass(frozen=True)
class Check:
    family: str
    valid: bool
    detail: str


_NUMBER = r"-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+|/\d+)?"
_LIST = rf"{_NUMBER}(?:,\s*(?:and\s+)?{_NUMBER})*"
_EXPRESSION = re.compile(r"[0-9.\s+*/()\-]+")
_EXPRESSION_PROMPTS = frozenset({
    "Represent joining and taking away within ten.", "Complete differences from ten.",
    "Solve facts within five.", "Solve a new pair of small facts.", "Recall these facts.",
    "Combine three amounts.", "Find each three-part total.", "Solve a new three-addend pair.",
    "Use make-ten for each different sum.", "Use inverse facts to subtract.", "Solve these expressions.",
    "Solve a new pair of facts.", "Solve these different facts within twenty.",
    "Add a two-digit number and ones.", "Add a multiple of ten to a two-digit number.",
    "Add with a composed ten.", "Find ten more or ten less.", "Shift each number by one ten.",
    "Subtract whole tens.", "Find each difference in tens.", "Solve a new pair of tens differences.",
    "Solve single-digit sums.", "Solve a different pair of facts.", "Recall these one-digit sums.",
    "Record equal-row totals.", "Add equal row amounts.", "Write expanded forms as numerals.",
    "Compute with place-value or inverse strategies.", "Add four two-digit amounts.",
    "Group a different four addends.", "Add the four supply counts.", "Add across hundreds, tens, and ones.",
    "Add and subtract across hundreds, tens, and ones.",
    "Subtract with place-value regrouping.", "Solve a new three-digit addition.",
    "Find each three-digit difference.", "Mentally add or subtract one ten or hundred.",
    "Shift another number by ten or one hundred.", "Apply the mental shifts.",
    "Record an array total as repeated addition.", "Group counts to add efficiently.",
})
_MISSING_PROMPTS = frozenset({
    "Find each missing amount within ten.", "Find each missing part.", "Find each missing part to ten.",
    "Find each missing number.", "Find the missing start or result.", "Find the unknown in a take-away story.",
    "Find the missing part or total.", "Find the unknown in each equation.", "Find each missing addend.",
    "Find a value that balances each equation.", "Find the missing whole number in each position.",
    "Find the missing start or change.", "Find the missing shifted number.",
})
_CONVERSIONS = {
    ("ft", "inches"): Fraction(12),
    ("kg", "grams"): Fraction(1000),
    ("L", "milliliters"): Fraction(1000),
    ("hours", "minutes"): Fraction(60),
    ("m", "centimeters"): Fraction(100),
    ("cm", "meters"): Fraction(1, 100),
}
_COIN_VALUES = {"penny": 1, "pennies": 1, "nickel": 5, "nickels": 5,
                "dime": 10, "dimes": 10, "quarter": 25, "quarters": 25}


def _money_total(text: str, allow_dollars: bool = False) -> int:
    total = 0
    for part in text.split(" and "):
        coin = re.fullmatch(r"(\d+) (penny|pennies|nickels?|dimes?|quarters?|dollars?)", part)
        if not coin:
            raise ValueError("unsupported money description")
        name = coin[2]
        if name in ("dollar", "dollars"):
            if not allow_dollars:
                raise ValueError("dollars are not coins")
            value = 100
        else:
            value = _COIN_VALUES[name]
        total += int(coin[1]) * value
    return total


def _fraction(text: str) -> Fraction:
    if len(text) > 80 or not re.fullmatch(_NUMBER, text):
        raise ValueError("unsupported exact number")
    return Fraction(text.replace(",", ""))


def _mixed_fraction(text: str) -> Fraction:
    mixed = re.fullmatch(r"(\d+) (\d+)/(\d+)", text)
    if not mixed:
        return _fraction(text)
    whole, numerator, denominator = map(int, mixed.groups())
    if not denominator or numerator >= denominator:
        raise ValueError("invalid mixed fraction")
    return whole + Fraction(numerator, denominator)


def _affine(expression: str) -> tuple[Fraction, Fraction]:
    """Return coefficient and constant for a bounded linear expression."""
    expression = expression.strip().translate(str.maketrans({"−": "-", "×": "*", "÷": "/"}))
    expression = re.sub(r"(?<=[0-9)])(?=x|\()", "*", expression)
    if len(expression) > 120 or not re.fullmatch(r"[0-9.x\s+*/()\-]+", expression):
        raise ValueError("unsupported expression")
    tree = ast.parse(expression, mode="eval")

    def visit(node: ast.AST) -> tuple[Fraction, Fraction]:
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Name) and node.id == "x":
            return Fraction(1), Fraction(0)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            literal = ast.get_source_segment(expression, node)
            if literal is None or len(literal) > 40:
                raise ValueError("unsupported number")
            return Fraction(0), Fraction(literal)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            a, b = visit(node.operand)
            return (-a, -b) if isinstance(node.op, ast.USub) else (a, b)
        if isinstance(node, ast.BinOp):
            a, b = visit(node.left)
            c, d = visit(node.right)
            if isinstance(node.op, ast.Add):
                return a + c, b + d
            if isinstance(node.op, ast.Sub):
                return a - c, b - d
            if isinstance(node.op, ast.Mult) and not (a and c):
                return a * d + b * c, b * d
            if isinstance(node.op, ast.Div) and not c and d:
                return a / d, b / d
        raise ValueError("unsupported or nonlinear expression")

    return visit(tree)


def _perfect_root(value: int, degree: int) -> int:
    if value < 0:
        if degree % 2 == 0:
            raise ValueError("even root of a negative number")
        return -_perfect_root(-value, degree)
    if value < 2:
        return value
    low, high = 0, 1 << ((value.bit_length() + degree - 1) // degree)
    while low <= high:
        middle = (low + high) // 2
        power = middle ** degree
        if power == value:
            return middle
        if power < value:
            low = middle + 1
        else:
            high = middle - 1
    raise ValueError("irrational root")


def _exact_expression(expression: str, variable: str = "", value: Fraction = Fraction()) -> Fraction:
    if len(expression) > 120:
        raise ValueError("expression too long")
    superscripts = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")

    def replace_superscript(match: re.Match[str]) -> str:
        exponent = match[0].translate(superscripts)
        if not re.fullmatch(r"-?\d+", exponent):
            raise ValueError("invalid exponent")
        return f"**({exponent})"

    def replace_integer(match: re.Match[str]) -> str:
        number = match[0]
        if "," in number and not re.fullmatch(r"\d{1,3}(?:,\d{3})+", number):
            raise ValueError("invalid digit grouping")
        return number.replace(",", "")

    expression = re.sub(r"\d[\d,]*", replace_integer, expression)
    expression = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+", replace_superscript, expression)
    expression = expression.replace("^", "**").translate(str.maketrans({"−": "-", "×": "*", "÷": "/"}))
    expression = re.sub(r"(?<=[0-9)])(?=[a-z(])", "*", expression)
    if not re.fullmatch(r"[0-9.a-z\s+*/()\-]+", expression):
        raise ValueError("unsupported expression")
    tree = ast.parse(expression, mode="eval")

    def power(base: Fraction, exponent: Fraction) -> Fraction:
        numerator, denominator = exponent.numerator, exponent.denominator
        if abs(numerator) > 100 or denominator > 20 or (base == 0 and numerator <= 0):
            raise ValueError("unsupported exponent")
        root = Fraction(_perfect_root(base.numerator, denominator),
                        _perfect_root(base.denominator, denominator))
        if max(root.numerator.bit_length(), root.denominator.bit_length()) * abs(numerator) > 2048:
            raise ValueError("result too large")
        return root ** numerator

    def visit(node: ast.AST) -> Fraction:
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Name) and variable and node.id == variable:
            return value
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            literal = ast.get_source_segment(expression, node)
            if literal is None or len(literal) > 80:
                raise ValueError("unsupported literal")
            return Fraction(literal)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            operand = visit(node.operand)
            return -operand if isinstance(node.op, ast.USub) else operand
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("sqrt", "cuberoot"):
            if len(node.args) != 1 or node.keywords:
                raise ValueError("unsupported root")
            return power(visit(node.args[0]), Fraction(1, 2 if node.func.id == "sqrt" else 3))
        if isinstance(node, ast.BinOp):
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add):
                result = left + right
            elif isinstance(node.op, ast.Sub):
                result = left - right
            elif isinstance(node.op, ast.Mult):
                result = left * right
            elif isinstance(node.op, ast.Div):
                result = left / right
            elif isinstance(node.op, ast.Pow):
                result = power(left, right)
            else:
                raise ValueError("unsupported operator")
            if max(result.numerator.bit_length(), result.denominator.bit_length()) > 2048:
                raise ValueError("result too large")
            return result
        raise ValueError("unsupported expression")

    return visit(tree)


def _numeric_answers(task: Task, expected: tuple[Fraction, ...], family: str) -> Check:
    try:
        actual = tuple(_fraction(answer.strip()) for answer in task.answers)
    except (ValueError, ZeroDivisionError):
        return Check(family, False, "Authored response is not a supported exact numeric answer.")
    return Check(family, actual == expected, f"Independently derived {expected}; authored {actual}.")


def _quadratic(expression: str) -> tuple[Fraction, Fraction, Fraction]:
    term = r"(?:\d*x(?:\^2)?|\d+)"
    if len(expression) > 120 or not re.fullmatch(rf"[+-]?{term}(?:[+-]{term})*", expression):
        raise ValueError("unsupported polynomial")
    constant = _exact_expression(expression, "x", Fraction(0))
    plus = _exact_expression(expression, "x", Fraction(1))
    minus = _exact_expression(expression, "x", Fraction(-1))
    quadratic = (plus + minus) / 2 - constant
    linear = (plus - minus) / 2
    if not quadratic:
        raise ValueError("not a quadratic")
    return quadratic, linear, constant


def _polynomial_coefficients(expression: str) -> tuple[Fraction, Fraction, Fraction]:
    if len(expression) > 120 or not re.fullmatch(r"[0-9x.\s+*/()^\-]+", expression):
        raise ValueError("unsupported polynomial")
    expression = expression.replace("^", "**")
    expression = re.sub(r"(?<=[0-9x)])(?=x|\()", "*", expression)
    tree = ast.parse(expression, mode="eval")

    def degree(node: ast.AST) -> int:
        if isinstance(node, ast.Expression):
            return degree(node.body)
        if isinstance(node, ast.Name) and node.id == "x":
            return 1
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return 0
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            return degree(node.operand)
        if isinstance(node, ast.BinOp):
            left = degree(node.left)
            if isinstance(node.op, ast.Pow):
                if not isinstance(node.right, ast.Constant) or type(node.right.value) is not int or node.right.value not in (0, 1, 2):
                    raise ValueError("unsupported exponent")
                result = left * node.right.value
            else:
                right = degree(node.right)
                if isinstance(node.op, (ast.Add, ast.Sub)):
                    result = max(left, right)
                elif isinstance(node.op, ast.Mult):
                    result = left + right
                elif isinstance(node.op, ast.Div) and not right:
                    result = left
                else:
                    raise ValueError("unsupported polynomial operation")
            if result <= 2:
                return result
        raise ValueError("unsupported polynomial degree")

    degree(tree)
    constant = _exact_expression(expression, "x", Fraction(0))
    plus = _exact_expression(expression, "x", Fraction(1))
    minus = _exact_expression(expression, "x", Fraction(-1))
    return (plus + minus) / 2 - constant, (plus - minus) / 2, constant


def _quadratic_roots(a: Fraction, b: Fraction, c: Fraction) -> tuple[Fraction, ...]:
    delta = b*b - 4*a*c
    if not a or delta < 0:
        return ()
    square_root = Fraction(_perfect_root(delta.numerator, 2), _perfect_root(delta.denominator, 2))
    return tuple(sorted({(-b - square_root) / (2*a), (-b + square_root) / (2*a)}))


def _validate_factored_polynomials(task: Task) -> Check | None:
    prompt = task.prompt
    polynomial = r"[0-9x^+\-]+"
    positive = re.fullmatch(rf"For ({polynomial}), after factoring out (\d+), give the positive root of the remaining equation\.", prompt)
    repeat = re.fullmatch(r"For \(([0-9x+\-]+)\)\^(\d+), give the repeated real zero and multiplicity\.", prompt)
    constants = re.fullmatch(rf"For ({polynomial}), give the two positive integer constants in its linear factors in increasing order\.", prompt)
    power = re.fullmatch(r"For (\d+)\^(\d+)=\((\d+)\^(\d+)\)\^(\d+), give the exponent on \3\.", prompt)
    try:
        if positive:
            a, b, c = _quadratic(positive[1])
            divisor = int(positive[2])
            if not divisor or a != divisor:
                return None
            roots = [root for root in _quadratic_roots(a / divisor, b / divisor, c / divisor) if root > 0]
            if len(roots) != 1:
                return None
            labels, values = ("positive_root",), (roots[0],)
        elif repeat:
            a, b = _affine(repeat[1])
            multiplicity = int(repeat[2])
            if not a or multiplicity < 2:
                return None
            labels, values = ("zero", "multiplicity"), (-b / a, Fraction(multiplicity))
        elif constants:
            a, b, c = _quadratic(constants[1])
            if a != 1:
                return None
            roots = _quadratic_roots(a, b, c)
            if not roots:
                return None
            values = tuple(sorted(-root for root in (roots if len(roots) == 2 else roots * 2)))
            if any(value <= 0 or value.denominator != 1 for value in values):
                return None
            labels = ("first_constant", "second_constant")
        elif power:
            big, outer, base, inner, repeated_outer = map(int, power.groups())
            if base < 2 or outer != repeated_outer or _exact_expression(f"{base}^{inner}") != big:
                return None
            labels, values = ("exponent",), (Fraction(inner * outer),)
        else:
            return None
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None
    if task.labels != labels:
        return Check("factored_polynomial", False, "The fields must identify the requested values.")
    return _numeric_answers(task, values, "factored_polynomial")


def _validate_quadratic(task: Task) -> Check | None:
    prompt = task.prompt
    polynomial = r"[0-9x^+\-]+"
    roots = (re.fullmatch(rf"For ({polynomial})=0, give (?:the two|both) real roots\.", prompt)
             or re.fullmatch(rf"For ({polynomial}), enter (?:its real zeros in increasing order|the two real zeros)\.", prompt)
             or re.fullmatch(rf"Find both zeros of ({polynomial})\.", prompt))
    equation = re.fullmatch(rf"Solve ({polynomial})=(-?\d+); give both real roots\.", prompt)
    repeat = re.fullmatch(rf"Find the repeated zero of ({polynomial})\.", prompt)
    discriminant = re.fullmatch(rf"For ({polynomial})=0, give discriminant and real-root count\.", prompt)
    vertex = re.fullmatch(rf"For ({polynomial}), give (vertex x-coordinate and minimum value|"
                          r"vertex x-coordinate and maximum|vertex coordinates|"
                          r"vertex x-coordinate, maximum, and symmetry axis)\.", prompt)
    match = roots or equation or repeat or discriminant or vertex
    if match is None:
        return None
    try:
        a, b, c = _quadratic(match[1])
        if equation:
            c -= int(equation[2])
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None
    delta = b*b - 4*a*c
    if discriminant:
        if task.labels != ("discriminant", "real_roots"):
            return Check("quadratic_discriminant", False, "The fields must request discriminant and real-root count.")
        return _numeric_answers(task, (delta, Fraction(2 if delta > 0 else 1 if delta == 0 else 0)),
                                "quadratic_discriminant")
    axis = -b / (2*a)
    if vertex:
        requested = vertex[2]
        if ("minimum" in requested and a < 0) or ("maximum" in requested and a > 0):
            return None
        labels = (("vertex_x", "minimum") if "minimum" in requested else
                  ("vertex_x", "maximum", "axis_x") if "symmetry axis" in requested else
                  ("vertex_x", "maximum") if "maximum" in requested else ("vertex_x", "vertex_y"))
        if task.labels != labels:
            return Check("quadratic_vertex", False, "The fields do not match the requested vertex information.")
        y = a*axis*axis + b*axis + c
        return _numeric_answers(task, (axis, y, axis) if len(labels) == 3 else (axis, y), "quadratic_vertex")
    if repeat:
        if delta != 0:
            return None
        if task.labels != ("zero",):
            return Check("quadratic_repeated_root", False, "The field must request the repeated zero.")
        return _numeric_answers(task, (axis,), "quadratic_repeated_root")
    if delta <= 0:
        return None
    try:
        ordered = _quadratic_roots(a, b, c)
    except ValueError:
        return None
    if task.labels not in (("smaller_root", "larger_root"), ("smaller_zero", "larger_zero")):
        return Check("quadratic_roots", False, "The fields must request the roots in ascending order.")
    return _numeric_answers(task, ordered, "quadratic_roots")


def _linear_pair(expression: str) -> tuple[Fraction, Fraction, Fraction]:
    if len(expression) > 120 or not re.fullmatch(r"[+-]?(?:\d*[xy]|\d+)(?:[+-](?:\d*[xy]|\d+))*", expression):
        raise ValueError("unsupported two-variable expression")
    x = y = constant = Fraction(0)
    for token in re.findall(r"[+-]?[^+-]+", expression):
        sign = -1 if token.startswith("-") else 1
        term = token.lstrip("+-")
        if term.endswith("x"):
            x += sign * int(term[:-1] or "1")
        elif term.endswith("y"):
            y += sign * int(term[:-1] or "1")
        else:
            constant += sign * int(term)
    return x, y, constant


def _validate_system(task: Task) -> Check | None:
    prompt = task.prompt
    expression = r"[0-9xy+\-]+"
    solve = re.fullmatch(rf"(?:Solve |For )({expression})=({expression}) and ({expression})=({expression})"
                         r"(?:\.|, solve for x and y\.)", prompt)
    classify = re.fullmatch(rf"For ({expression})=({expression}) and ({expression})=({expression}), "
                            r"classify solution count as 0, 1, or infinite\.", prompt)
    match = solve or classify
    if match is None:
        return None
    try:
        left1, right1, left2, right2 = (_linear_pair(item) for item in match.groups())
    except ValueError:
        return None
    a, b, c = left1[0] - right1[0], left1[1] - right1[1], right1[2] - left1[2]
    d, e, f = left2[0] - right2[0], left2[1] - right2[1], right2[2] - left2[2]
    if not (a or b) or not (d or e):
        return None
    determinant = a*e - b*d
    if classify:
        if task.labels != ("solution_count",):
            return Check("linear_system_count", False, "The field must request the solution count.")
        expected = "1" if determinant else "infinite" if a*f == d*c and b*f == e*c else "0"
        return Check("linear_system_count", task.answers == (expected,),
                     f"Elimination independently gives {expected} solutions.")
    if not determinant:
        return None
    if task.labels != ("x", "y"):
        return Check("linear_system", False, "The fields must request x and y.")
    return _numeric_answers(task, ((c*e - b*f)/determinant, (a*f - c*d)/determinant), "linear_system")


def _validate_intersection(task: Task) -> Check | None:
    polynomial = r"[0-9x^+\-]+"
    prompt = task.prompt
    match = (re.fullmatch(rf"Find intersection of y=({polynomial}) and y=({polynomial}) with positive x; give x and y\.", prompt)
             or re.fullmatch(rf"For y=({polynomial}) and y=({polynomial}), give (?:the nonzero intersection point|"
                             r"both intersection x-coordinates|positive intersection x and its y)\.", prompt)
             or re.fullmatch(rf"For f\(x\)=({polynomial}) and g\(x\)=({polynomial}), give "
                             r"(?:both intersection x-values|the nonzero intersection point)\.", prompt))
    if match is None:
        return None
    try:
        try:
            a, b, c = _quadratic(match[1])
            slope, intercept = _affine(match[2])
            linear_expression = match[2]
        except ValueError:
            a, b, c = _quadratic(match[2])
            slope, intercept = _affine(match[1])
            linear_expression = match[1]
        roots = _quadratic_roots(a, b - slope, c - intercept)
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None
    if "both intersection x-" in prompt:
        if len(roots) != 2:
            return None
        if task.labels != ("smaller_x", "larger_x"):
            return Check("quadratic_intersection", False, "The fields must request the ordered x-coordinates.")
        return _numeric_answers(task, roots, "quadratic_intersection")
    candidates = tuple(root for root in roots if root > 0) if "positive" in prompt else tuple(
        root for root in roots if root != 0)
    if len(candidates) != 1:
        return None
    if task.labels != ("x", "y"):
        return Check("quadratic_intersection", False, "The fields must request x and y.")
    x = candidates[0]
    try:
        y = _exact_expression(linear_expression, "x", x)
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None
    return _numeric_answers(task, (x, y), "quadratic_intersection")


def _median(values: list[Fraction]) -> Fraction:
    n = len(values)
    return (values[(n - 1) // 2] + values[n // 2]) / 2


def _numbers(text: str) -> list[Fraction]:
    return [_fraction(token.strip()) for token in re.split(r",\s*(?:and\s+)?", text)]


def _validate_scaling_classification(task: Task) -> Check | None:
    prompt = task.prompt
    change = re.fullmatch(r"Does (\d+)×\((\d+)/(\d+)\) enlarge or shrink (\d+)\?", prompt)
    preserve = re.fullmatch(r"Does multiplying (\d+) by (\d+)/(\d+) preserve its size\? Enter yes or no\.", prompt)
    compare = re.fullmatch(r"Without calculating, is (\d+)×(\d+)/(\d+) greater than, less than, or equal to (\d+)\?", prompt)
    positive = re.fullmatch(r"Does multiplying a positive quantity by (\d+)/(\d+) preserve its size\? Enter yes or no\.", prompt)
    match = change or preserve or compare or positive
    if not match:
        return None
    try:
        if positive:
            numerator, denominator = map(int, positive.groups())
            base = 1
        else:
            base, numerator, denominator = map(int, match.groups()[:3])
            if (change or compare) and int(match[4]) != base:
                return None
        if base <= 0 or denominator == 0:
            return None
        factor = Fraction(numerator, denominator)
        if change:
            if factor == 1:
                return None
            expected, label = ("enlarge" if factor > 1 else "shrink"), "effect"
        elif compare:
            expected = "greater than" if factor > 1 else "less than" if factor < 1 else "equal to"
            label = "comparison"
        else:
            expected, label = ("yes" if factor == 1 else "no"), "answer"
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    if task.labels != (label,):
        return Check("scaling_classification", False, "The field must identify the requested comparison.")
    actual = task.answers[0].strip().lower()
    return Check("scaling_classification", actual == expected,
                 f"The scale factor {factor} gives {expected}; authored {actual}.")


def _validate_fraction_and_comparison(task: Task) -> Check | None:
    prompt = task.prompt
    counterexample = re.fullmatch(r"A learner claims every multiple of (\d+) is odd\. Give one counterexample\.", prompt)
    if counterexample:
        divisor = int(counterexample[1])
        if not divisor:
            return None
        required_multiple = math.lcm(divisor, 2)
        if (task.answer_multiples != (required_multiple,)
                or (task.answer_denominators and task.answer_denominators != (0,))
                or (task.answer_formats and task.answer_formats != ("any",))):
            return Check("multiple_counterexample", False, "The grader must accept all integer counterexamples.")
        try:
            value = _fraction(task.answers[0].strip())
        except (ValueError, ZeroDivisionError):
            return Check("multiple_counterexample", False, "The exemplar is not an exact number.")
        valid = value.denominator == 1 and value.numerator % required_multiple == 0
        return Check("multiple_counterexample", valid,
                     f"Counterexamples are exactly integer multiples of {required_multiple}.")
    term_pattern = rf"(?:\d+ \d+/\d+|{_NUMBER})"
    calculation = re.fullmatch(rf"Calculate ({term_pattern}) ([+−-]) ({term_pattern})\.", prompt)
    product = re.fullmatch(rf"Multiply ({_NUMBER}) by ({_NUMBER})\.", prompt)
    if calculation or product:
        match = calculation or product
        assert match is not None
        try:
            left = _mixed_fraction(match[1])
            right = _mixed_fraction(match[3] if calculation else match[2])
        except (ValueError, ZeroDivisionError):
            return None
        value = (left * right if product else left + right if match[2] == "+" else left - right)
        return _numeric_answers(task, (value,), "fraction_calculation")
    scaling = re.fullmatch(r"Is (\d+)×\((\d+)/(\d+)\) "
                           r"(greater or less than|equal to, greater, or less than) (\d+)\?", prompt)
    if scaling:
        base, numerator, denominator, choices, compared = scaling.groups()
        if not int(denominator) or base != compared:
            return None
        value = Fraction(int(base) * int(numerator), int(denominator))
        expected = "greater" if value > int(base) else "less" if value < int(base) else "equal"
        if expected == "equal" and choices == "greater or less than":
            return None
        return Check("fraction_scaling", task.answers[0].strip().lower() == expected,
                     f"The product is {expected} than or equal to {base} as appropriate.")
    numeric_comparisons = (
        (rf"Which is (greater|smaller): ({_NUMBER}) or ({_NUMBER})\?(?: Enter the number\.)?", "direction"),
        (rf"On a temperature line, which is farther right: ({_NUMBER}) or ({_NUMBER})\?", "greater"),
        (rf"Which temperature is (warmer|colder), ({_NUMBER})°C or ({_NUMBER})°C\?(?: Enter its value\.)?", "direction"),
        (rf"Which elevation is lower, ({_NUMBER}) m or ({_NUMBER}) m\?", "less"),
        (rf"Which balance is smaller, ({_NUMBER}) or ({_NUMBER}) dollars\?", "less"),
        (rf"Which absolute value is greater: absolute value of \(({_NUMBER})\) or absolute value of \(({_NUMBER})\)\?", "magnitude"),
    )
    for pattern, mode in numeric_comparisons:
        comparison = re.fullmatch(pattern, prompt)
        if not comparison:
            continue
        groups = comparison.groups()
        direction = groups[0] if mode == "direction" else mode
        left_text, right_text = groups[-2:]
        try:
            left, right = _fraction(left_text), _fraction(right_text)
        except (ValueError, ZeroDivisionError):
            return None
        if mode == "magnitude":
            left, right = abs(left), abs(right)
        if left == right:
            return None
        result = min(left, right) if direction in ("smaller", "colder", "less") else max(left, right)
        return _numeric_answers(task, (result,), "rational_comparison")
    diagonal = re.fullmatch(r"A rectangular screen has perpendicular sides (\d+) inches and (\d+) inches\. "
                            r"Find its diagonal in inches\.", prompt)
    if diagonal:
        a, b = map(int, diagonal.groups())
        if not a or not b:
            return None
        squared = a*a + b*b
        length = math.isqrt(squared)
        if length*length != squared:
            return None
        return _numeric_answers(task, (Fraction(length),), "pythagorean_distance")
    return None


def _validate_functions_and_context(task: Task) -> Check | None:
    prompt = task.prompt
    formula = r"[0-9x+\-*/().^]+"
    combined = re.fullmatch(rf"f\(x\)=({formula}) and g\(x\)=({formula})\. "
                            r"Find f\((-?\d+)\)([+*])g\((-?\d+)\)\.", prompt)
    if combined:
        try:
            left = _exact_expression(combined[1], "x", Fraction(combined[3]))
            right = _exact_expression(combined[2], "x", Fraction(combined[5]))
        except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
            return None
        result = left + right if combined[4] == "+" else left * right
        return _numeric_answers(task, (result,), "combined_functions")
    supply = re.fullmatch(r"A pack needs (\d+) red and (\d+) blue pieces\. "
                          r"If the supply has (\d+) red and (\d+) blue pieces, "
                          r"what is the greatest number of complete packs that can be made\?", prompt)
    if supply:
        red_needed, blue_needed, red, blue = map(int, supply.groups())
        if not red_needed or not blue_needed:
            return None
        return _numeric_answers(task, (Fraction(min(red // red_needed, blue // blue_needed)),), "supply_packs")
    forward = (re.fullmatch(r"For (?:line )?y=([0-9x+\-]+), (?:find y (?:when|at)|give y at) x=(-?\d+)\.", prompt)
               or re.fullmatch(r"For y=([0-9x+\-]+), what is (?:y|the y-coordinate) (?:when|at) x=(-?\d+)\?", prompt))
    inverse = re.fullmatch(r"For y=([0-9x+\-]+), find x when y=(-?\d+)\.", prompt)
    if forward or inverse:
        match = forward or inverse
        assert match is not None
        try:
            slope, intercept = _affine(match[1])
        except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
            return None
        if inverse and not slope:
            return None
        labels = (("x",),) if inverse else (("y",), ("y-coordinate",), ("output",))
        if task.labels not in labels:
            return Check("linear_substitution", False, "The response label must identify the requested coordinate.")
        value = ((int(match[2]) - intercept) / slope if inverse
                 else slope * int(match[2]) + intercept)
        return _numeric_answers(task, (value,), "linear_substitution")
    paired = re.fullmatch(r"For paired rules x starts (-?\d+) and adds (\d+); "
                          r"y starts (-?\d+) and adds (\d+)\. "
                          r"What is (y when x|x when y) is (-?\d+)\?", prompt)
    if paired:
        x_start, x_step, y_start, y_step = (int(paired[i]) for i in range(1, 5))
        direction, target = paired[5], int(paired[6])
        known_start, known_step = (x_start, x_step) if direction == "y when x" else (y_start, y_step)
        other_start, other_step = (y_start, y_step) if direction == "y when x" else (x_start, x_step)
        if not known_step or target < known_start or (target - known_start) % known_step:
            return None
        expected_label = ("y-value",) if direction == "y when x" else ("x-value",)
        if task.labels != expected_label:
            return Check("paired_sequences", False, "The response label must identify the requested variable.")
        return _numeric_answers(task, (Fraction(other_start + (target - known_start) // known_step * other_step),),
                                "paired_sequences")
    return None


def _validate_rates_and_counts(task: Task) -> Check | None:
    prompt = task.prompt
    rate_patterns = (
        (rf"A snail travels ({_NUMBER}) meter in ({_NUMBER}) hour at a constant rate\. Enter meters per hour\.", "meters per hour"),
        (rf"A ribbon uses ({_NUMBER}) meter for ({_NUMBER}) of a decoration\. At that rate, how many meters are used per whole decoration\?", "meters per decoration"),
        (rf"A printer covers ({_NUMBER}) square meter in ({_NUMBER}) minute at a steady rate\. How many square meters does it cover per minute\?", "square meters per minute"),
        (rf"A recipe uses ({_NUMBER}) cup of oil for ({_NUMBER}) batch\. How many cups per batch\?", "cups per batch"),
        (rf"({_NUMBER}) meters in ({_NUMBER}) seconds: how many meters per second\?", "meters per second"),
        (rf"({_NUMBER}) dollars for ({_NUMBER}) books: dollars per book\?", "dollars per book"),
        (rf"A printer uses ({_NUMBER}) sheets for ({_NUMBER}) posters\. Find sheets per poster\.", "sheets per poster"),
        (rf"({_NUMBER}) liters in ({_NUMBER}) minutes: liters per minute\?", "liters per minute"),
    )
    for pattern, unit in rate_patterns:
        match = re.fullmatch(pattern, prompt)
        if not match:
            continue
        try:
            amount, divisor = _fraction(match[1]), _fraction(match[2])
            if amount < 0 or divisor <= 0:
                return None
            result = amount / divisor
        except (ValueError, ZeroDivisionError):
            return None
        if task.labels != (unit,):
            return Check("unit_rate", False, f"The response must request {unit}.")
        return _numeric_answers(task, (result,), "unit_rate")
    number = r"-?\d+(?:\.\d+|/\d+)?"
    values = rf"{number}(?:, (?:and )?{number})+"
    count = re.fullmatch(rf"How many observations are in ({values})\?", prompt)
    frequency = re.fullmatch(rf"A frequency table has counts ({values})\. How many observations\?", prompt)
    median = re.fullmatch(rf"For ({values}), enter the median\.", prompt)
    span = re.fullmatch(rf"Travel times are ({values}) minutes\. What is their range\?", prompt)
    match = count or frequency or median or span
    if match:
        try:
            observations = _numbers(match[1])
        except (ValueError, ZeroDivisionError):
            return None
        if frequency:
            if any(value < 0 or value.denominator != 1 for value in observations):
                return None
            result = sum(observations, Fraction())
        elif count:
            result = Fraction(len(observations))
        else:
            observations.sort()
            result = _median(observations) if median else observations[-1] - observations[0]
        return _numeric_answers(task, (result,), "observation_summary")
    return None


def _validate_percentages(task: Task) -> Check | None:
    prompt = task.prompt
    number = r"\d+(?:\.\d+)?"

    def result(labels: tuple[str, ...], values: tuple[Fraction, ...]) -> Check:
        if task.labels != labels:
            return Check("percentages", False, "The fields must match the requested quantities.")
        return _numeric_answers(task, values, "percentages")

    def percent(text: str) -> Fraction:
        value = _fraction(text)
        if not 0 <= value <= 100:
            raise ValueError("unsupported percentage")
        return value / 100

    try:
        board = re.fullmatch(rf"A game board has ({number}) spaces; ({number})% are blue\. How many spaces are blue\?", prompt)
        library = re.fullmatch(rf"A library has ({number}) books in a display\. If ({number})% are mysteries, "
                               r"how many mysteries are displayed\?", prompt)
        if board or library:
            match = board or library
            assert match is not None
            total = _fraction(match[1])
            value = total * percent(match[2])
            if total.denominator != 1 or value.denominator != 1:
                return None
            return result(("blue spaces",) if board else ("mystery books",), (value,))
        survey = re.fullmatch(rf"In a class survey, ({number}) students are ({number})% of the class\. "
                              r"How many students are in the class\?", prompt)
        tank = re.fullmatch(rf"Seven liters make up ({number})% of a tank's capacity\. What is the full capacity\?", prompt)
        if survey or tank:
            if survey:
                part, rate = _fraction(survey[1]), percent(survey[2])
            else:
                assert tank is not None
                part, rate = Fraction(7), percent(tank[1])
            if not rate or (survey and (part.denominator != 1 or (part / rate).denominator != 1)):
                return None
            return result(("students in class",) if survey else ("capacity (liters)",), (part / rate,))
        price = re.fullmatch(rf"A \$({number}) jacket is discounted ({number})%, then taxed ({number})% on the "
                             r"discounted price\. Enter the discounted price and final price\.", prompt)
        if price:
            initial, discount, tax = _fraction(price[1]), percent(price[2]), percent(price[3])
            discounted = initial * (1 - discount)
            return result(("discounted price (dollars)", "final price (dollars)"),
                          (discounted, discounted * (1 + tax)))
        error = re.fullmatch(rf"An estimate is ({number}) meters and the accepted measurement is ({number}) meters\. "
                             r"Find the percent error; enter the number before the percent sign\.", prompt)
        if error:
            estimate, accepted = _fraction(error[1]), _fraction(error[2])
            if not accepted:
                return None
            return result(("percent error",), (100 * abs(estimate - accepted) / accepted,))
        commission = re.fullmatch(rf"A salesperson receives a ({number})% commission on \$({number}) in sales "
                                  rf"plus a fixed \$({number}) fee\. How much is the total payment\?", prompt)
        if commission:
            return result(("payment (dollars)",), (percent(commission[1]) * _fraction(commission[2])
                                                   + _fraction(commission[3]),))
        interest = re.fullmatch(rf"An account earns simple interest of ({number})% per year on \$({number}) "
                                rf"for ({number}) years\. What is the interest, not the final balance\?", prompt)
        if interest:
            return result(("interest (dollars)",), (percent(interest[1]) * _fraction(interest[2])
                                                    * _fraction(interest[3]),))
        multiplier = re.fullmatch(rf"A ({number})% (increase|discount) has multiplier 1[+-]r\. Find the multiplier\.", prompt)
        if multiplier:
            if ("1+r" in prompt) != (multiplier[2] == "increase"):
                return None
            rate = percent(multiplier[1])
            return result(("multiplier",), (1 + rate if multiplier[2] == "increase" else 1 - rate,))
        coefficient = re.fullmatch(rf"A ({number})% increase on n is n\+kn\. Find k\.", prompt)
        if coefficient:
            return result(("coefficient",), (percent(coefficient[1]),))
        difference = re.fullmatch(rf"Two estimates are ({number})% and ({number})%\. "
                                  r"What is their difference in percentage points\?", prompt)
        if difference:
            return result(("percentage points",), (100 * abs(percent(difference[1]) - percent(difference[2])),))
        growth = re.fullmatch(rf"A population of ({number}) grows ({number})% in a year\. Find new population\.", prompt)
        increase = re.fullmatch(rf"A \$({number}) price increases ({number})%\. Find the new price\.", prompt)
        discount = re.fullmatch(rf"An \$({number}) item is discounted ({number})%\. Find sale price\.", prompt)
        decay = re.fullmatch(rf"A value of ({number}) decays by ({number})%\. Find new value\.", prompt)
        match = growth or increase or discount or decay
        if match:
            initial, rate = _fraction(match[1]), percent(match[2])
            value = initial * (1 - rate if discount or decay else 1 + rate)
            if growth and (initial.denominator != 1 or value.denominator != 1):
                return None
            labels = ("population",) if growth else ("dollars",) if increase else ("price_dollars",) if discount else ("value",)
            return result(labels, (value,))
        balance = re.fullmatch(rf"A balance multiplies by ({number}) each year\. Give percent increase\.", prompt)
        if balance:
            factor = _fraction(balance[1])
            if factor <= 1:
                return None
            return result(("percent",), ((factor - 1) * 100,))
        model = re.fullmatch(rf"For [A-Z]\(t\)=({number})\(({number})\)\^t, give "
                             r"(initial amount and percent growth|percent decay|percent decrease)\.", prompt)
        if model:
            initial, factor = _fraction(model[1]), _fraction(model[2])
            if model[3] == "initial amount and percent growth":
                if factor <= 1:
                    return None
                return result(("initial_units", "growth_percent"), (initial, (factor - 1) * 100))
            if not 0 < factor < 1:
                return None
            labels = ("decay_percent",) if model[3] == "percent decay" else ("decrease_percent",)
            return result(labels, ((1 - factor) * 100,))
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    return None


def _validate_common_sequence(task: Task) -> Check | None:
    number = r"-?\d+"
    sequence = rf"{number}(?:,\s*{number}){{2,}}"
    match = (re.fullmatch(rf"For ({sequence}), give common (difference|factor)\.", task.prompt)
             or re.fullmatch(rf"Sequence ({sequence}),\.\.\. has what common (difference|factor)\?", task.prompt))
    if not match:
        return None
    values = tuple(Fraction(int(value)) for value in re.split(r",\s*", match[1]))
    if match[2] == "difference":
        steps = {right - left for left, right in zip(values, values[1:])}
    else:
        if any(value == 0 for value in values[:-1]):
            return None
        steps = {right / left for left, right in zip(values, values[1:])}
    if len(steps) != 1:
        return None
    if task.labels != (match[2],):
        return Check("common_sequence", False, "The field must request the common difference or factor.")
    return _numeric_answers(task, (steps.pop(),), "common_sequence")


def _validate_proportional_classification(task: Task) -> Check | None:
    prompt = task.prompt
    pair = r"\(-?\d+,-?\d+\)"
    points = re.fullmatch(rf"Can the points ({pair}(?:, {pair})+) fit a relationship of the form y=kx\? Enter yes or no\.", prompt)
    taxi = re.fullmatch(r"A taxi costs \$(\d+(?:\.\d+)?) plus \$(\d+(?:\.\d+)?) per mile\. Is cost proportional to miles\? Enter yes or no\.", prompt)
    equation = re.fullmatch(r"Does y=([0-9x.\s+*/()\-]+) describe a proportional relationship\? Enter yes or no\.", prompt)
    if not (points or taxi or equation):
        return None
    try:
        if points:
            coordinates = [(int(x), int(y)) for x, y in re.findall(r"\((-?\d+),(-?\d+)\)", points[1])]
            if len(coordinates) > 20:
                return None
            anchor = next(((x, y) for x, y in coordinates if x), None)
            if anchor is None:
                is_proportional = all(y == 0 for _, y in coordinates)
            else:
                a, b = anchor
                is_proportional = all(a * y == b * x for x, y in coordinates)
        elif taxi:
            is_proportional = _fraction(taxi[1]) == 0
        else:
            assert equation is not None
            _, intercept = _affine(equation[1])
            is_proportional = intercept == 0
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None
    if task.labels != ("yes or no",):
        return Check("proportional_classification", False, "The field must request a yes-or-no classification.")
    expected = "yes" if is_proportional else "no"
    actual = task.answers[0].strip().lower()
    return Check("proportional_classification", actual == expected,
                 f"The independent proportionality check gives {expected}; authored {actual}.")


def _validate_proportional_tasks(task: Task) -> Check | None:
    prompt = task.prompt
    number = r"\d+(?:\.\d+)?"

    def numeric(labels: tuple[str, ...], values: tuple[Fraction, ...],
                family: str = "proportional_reasoning") -> Check:
        if task.labels != labels:
            return Check(family, False, "The fields must match the requested quantities.")
        return _numeric_answers(task, values, family)

    try:
        fish = re.fullmatch(r"A tank has (\d+) green fish and (\d+) orange fish\. Enter the actual counts of green and orange fish, then the actual counts of green and all fish\.", prompt)
        mix = re.fullmatch(r"A trail mix has (\d+) raisins and (\d+) nuts\. For every 1 nut, how many raisins are there\? Of all pieces, how many are nuts and how many pieces are there\?", prompt)
        tokens = re.fullmatch(r"There are (\d+) gold tokens and (\d+) silver tokens\. Enter the actual counts of silver and gold tokens, in that order, to express the silver-to-gold ratio\.", prompt)
        if fish or mix or tokens:
            match = fish or mix or tokens
            assert match is not None
            first, second = map(int, match.groups())
            if not first or not second:
                return None
            if fish:
                labels = ("green in green:orange", "orange in green:orange", "green in green:all", "all")
                values = (Fraction(first), Fraction(second), Fraction(first), Fraction(first + second))
            elif mix:
                labels = ("raisins per nut", "nuts", "all pieces")
                values = (Fraction(first, second), Fraction(second), Fraction(first + second))
            else:
                labels, values = ("silver", "gold"), (Fraction(second), Fraction(first))
            return numeric(labels, values)
        beads_total = re.fullmatch(r"Green:yellow = (\d+):(\d+) and there are (\d+) whole beads\. Find each count\.", prompt)
        drink_total = re.fullmatch(r"A drink has juice:water = (\d+):(\d+) and a total volume of (\d+) cups\. Find each volume\.", prompt)
        larger_total = re.fullmatch(r"At a ratio of (\d+):(\d+), a bag has (\d+) whole counters\. How many are in the larger part\?", prompt)
        if beads_total or drink_total or larger_total:
            parts = beads_total or drink_total or larger_total
            assert parts is not None
            first, second, total = map(int, parts.groups())
            if not first or not second or not total or (larger_total and first == second):
                return None
            amounts = (Fraction(first * total, first + second), Fraction(second * total, first + second))
            if not drink_total and any(amount.denominator != 1 for amount in amounts):
                return None
            if beads_total:
                return numeric(("green", "yellow"), amounts)
            if drink_total:
                return numeric(("juice (cups)", "water (cups)"), amounts)
            return numeric(("larger part",), (max(amounts),))
        simplest = re.fullmatch(r"A pattern has (\d+) triangles and (\d+) squares\. "
                                r"Enter the simplest triangle-to-square ratio as two numbers\.", prompt)
        if simplest:
            triangles, squares = map(int, simplest.groups())
            if not triangles or not squares:
                return None
            divisor = math.gcd(triangles, squares)
            return numeric(("triangles", "squares"), (Fraction(triangles // divisor), Fraction(squares // divisor)))
        table = re.fullmatch(r"A table follows red:blue = (\d+):(\d+)\. "
                             r"Fill in the blue counts for red counts (\d+), (\d+) and (\d+)\.", prompt)
        if table:
            red, blue, *inputs = map(int, table.groups())
            if not red or not blue:
                return None
            values = tuple(Fraction(value * blue, red) for value in inputs)
            if any(value.denominator != 1 for value in values):
                return None
            return numeric(tuple(f"blue at red {value}" for value in inputs), values)
        paint = re.fullmatch(r"Paint A uses (\d+) cups white per (\d+) cups blue\. "
                             r"Paint B uses (\d+) cups white per (\d+) cups blue\. "
                             r"At (\d+) cups blue, how many cups white does each use\?", prompt)
        if paint:
            white_a, blue_a, white_b, blue_b, amount = map(int, paint.groups())
            if not blue_a or not blue_b:
                return None
            return numeric(("white in A", "white in B"),
                           (Fraction(white_a * amount, blue_a), Fraction(white_b * amount, blue_b)))
        beads = re.fullmatch(r"Complete a table for beads:charms = (\d+):(\d+)\. "
                             r"When beads = (\d+), how many charms are needed\?", prompt)
        if beads:
            bead_ratio, charm_ratio, amount = map(int, beads.groups())
            if not bead_ratio or not charm_ratio:
                return None
            charms = Fraction(charm_ratio * amount, bead_ratio)
            return None if charms.denominator != 1 else numeric(("charms",), (charms,))
        car = re.fullmatch(rf"A car goes ({number}) km in ({number}) hours at constant speed\. Find its speed\.", prompt)
        printer = re.fullmatch(rf"A printer makes ({number}) pages in ({number}) minutes at a constant rate\. "
                               r"Find pages per minute\.", prompt)
        rope = re.fullmatch(rf"A rope costs \$({number}) for ({number}) meters\. "
                            r"What coefficient of m represents total cost\?", prompt)
        car_algebra = re.fullmatch(rf"A car travels ({number}) km in ({number}) h at constant speed\. Find speed\.", prompt)
        match = car or printer or rope or car_algebra
        if match:
            amount, duration = _fraction(match[1]), _fraction(match[2])
            if not duration:
                return None
            label = ("km per hour",) if car else ("pages per minute",) if printer else (
                "dollars per meter",) if rope else ("speed_km_per_h",)
            return numeric(label, (amount / duration,))
        pens = re.fullmatch(rf"Four pens cost \$({number})\. Find the cost per pen in dollars\.", prompt)
        if pens:
            return numeric(("dollars per pen",), (_fraction(pens[1]) / 4,))
        notebook = re.fullmatch(rf"At \$({number}) per notebook, what do ({number}) notebooks cost\?", prompt)
        if notebook:
            return numeric(("dollars",), (_fraction(notebook[1]) * _fraction(notebook[2]),))
        boat = re.fullmatch(rf"A boat goes ({number}) miles in ({number}) hours\. "
                            rf"At the same speed how far in ({number}) hours\?", prompt)
        if boat:
            distance, elapsed, target = map(_fraction, boat.groups())
            if not elapsed:
                return None
            return numeric(("miles",), (distance * target / elapsed,))
        pair = (re.fullmatch(rf"A table has x=({number}), y=({number}) on a proportional relationship\. Find k\.", prompt)
                or re.fullmatch(rf"A proportional graph contains \(({number}),({number})\)\. Find y/x\.", prompt)
                or re.fullmatch(rf"For a proportional pair \(({number}),({number})\), find k in y=kx\.", prompt))
        inverse_pair = re.fullmatch(rf"If y=({number}) when x=({number}), find k in y=kx\.", prompt)
        if pair or inverse_pair:
            if pair:
                x, y = map(_fraction, pair.groups())
            else:
                assert inverse_pair is not None
                y, x = map(_fraction, inverse_pair.groups())
            if not x:
                return None
            return numeric(("coefficient",) if "y=kx" in prompt
                           else ("constant",), (y / x,))
        rate = re.fullmatch(rf"A proportional rule gives ({number}) units of y per x\. "
                            r"Find the coefficient k in y=kx\.", prompt)
        if rate:
            return numeric(("coefficient",), (_fraction(rate[1]),))
        conversion = re.fullmatch(rf"Convert ({number}) (inches|hours) to (feet|yards|minutes) using "
                                  rf"({number}) (inches|minutes) per (foot|yard|hour)\.", prompt)
        ribbon = re.fullmatch(rf"A ({number})-meter ribbon is how many centimeters when "
                              rf"1 meter is ({number}) centimeters\?", prompt)
        if conversion:
            known = {("inches", "feet", "inches", "foot"): (12, False),
                     ("inches", "yards", "inches", "yard"): (36, False),
                     ("hours", "minutes", "minutes", "hour"): (60, True)}
            units = (conversion[2], conversion[3], conversion[5], conversion[6])
            if units not in known:
                return None
            expected_rate, multiply = known[units]
            supplied = _fraction(conversion[4])
            if supplied != expected_rate:
                return Check("unit_conversion", False, "The stated conversion factor is incorrect.")
            value = _fraction(conversion[1])
            return numeric((conversion[3],), (value * supplied if multiply else value / supplied,), "unit_conversion")
        if ribbon:
            if _fraction(ribbon[2]) != 100:
                return Check("unit_conversion", False, "The stated conversion factor is incorrect.")
            return numeric(("centimeters",), (_fraction(ribbon[1]) * 100,), "unit_conversion")
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    return None


def _validate_ratio_table_plot(task: Task) -> Check | None:
    ratio_table = re.fullmatch(r"Plot the three nonzero pairs in a table for x:y = (\d+):(\d+) "
                               r"with x = (\d+), (\d+) and (\d+)\.", task.prompt)
    if not ratio_table:
        return None
    x_ratio, y_ratio, *xs = map(int, ratio_table.groups())
    if not x_ratio or not y_ratio or not all(xs) or len(set(xs)) != 3:
        return None
    ys = tuple(Fraction(x * y_ratio, x_ratio) for x in xs)
    if any(y.denominator != 1 for y in ys):
        return None
    expected = tuple((x, int(y)) for x, y in zip(xs, ys))
    valid = (task.geometry is None and not task.curve and not task.closed and not task.ordered
             and len(task.points) == len(expected) and set(task.points) == set(expected)
             and len(task.bounds) == 4 and all(
                 task.bounds[0] <= x <= task.bounds[1] and task.bounds[2] <= y <= task.bounds[3]
                 for x, y in expected))
    return Check("ratio_table_plot", valid, f"The plot must contain the ratio-table points {expected}.")


def _validate_distribution(task: Task) -> Check | None:
    number = r"-?\d+(?:\.\d+)?"
    series = rf"{number}(?:,\s*{number})+"
    summary = re.fullmatch(rf"For ({series}), (give mean, median, IQR \(median-of-halves\), and population SD|"
                           r"give mean, median, and population standard deviation|give median and range|"
                           r"find mean and median|identify mode and range|find range and median)\.", task.prompt)
    added = re.fullmatch(rf"For data ({series}) with an added observation ({number}), "
                         r"give the new mean and median\.", task.prompt)
    if not summary and not added:
        return None
    try:
        selected = summary or added
        assert selected is not None
        values = sorted(_numbers(selected[1]))
        if added:
            values.append(_fraction(added[2]))
            values.sort()
        if len(values) > 40:
            return None
        average = sum(values, Fraction()) / len(values)
        median = _median(values)
        span = values[-1] - values[0]
        if added:
            labels, expected = ("new_mean", "new_median"), (average, median)
        else:
            assert summary is not None
            request = summary[2]
            if request == "give mean, median, IQR (median-of-halves), and population SD":
                if len(values) < 4 or len(values) % 2:
                    return None
                middle = len(values) // 2
                iqr = _median(values[middle:]) - _median(values[:middle])
                variance = sum(((value - average) ** 2 for value in values), Fraction()) / len(values)
                sd = Fraction(_perfect_root(variance.numerator, 2), _perfect_root(variance.denominator, 2))
                labels, expected = ("mean", "median", "IQR", "population_SD"), (average, median, iqr, sd)
            elif request == "give mean, median, and population standard deviation":
                variance = sum(((value - average) ** 2 for value in values), Fraction()) / len(values)
                sd = Fraction(_perfect_root(variance.numerator, 2), _perfect_root(variance.denominator, 2))
                labels, expected = ("mean", "median", "population_SD"), (average, median, sd)
            elif request == "give median and range":
                labels, expected = ("median", "range"), (median, span)
            elif request == "find mean and median":
                labels, expected = ("mean", "median"), (average, median)
            elif request == "find range and median":
                labels, expected = ("range", "median"), (span, median)
            else:
                counts = Counter(values)
                highest = max(counts.values())
                modes = [value for value, count in counts.items() if count == highest]
                if highest == 1 or len(modes) != 1:
                    return None
                labels, expected = ("mode", "range"), (modes[0], span)
        if task.labels != labels:
            return Check("distribution_measures", False, "The fields must match the requested statistics.")
        return _numeric_answers(task, expected, "distribution_measures")
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _validate_box_plot(task: Task) -> Check | None:
    prompt = task.prompt
    match = (re.fullmatch(
        rf"A class records reading times of ({_LIST}) minutes\. Construct a box plot\. "
        r"For odd-sized data sets, exclude the overall median when finding the medians of the lower and upper halves\.",
        prompt) or re.fullmatch(
        rf"Construct a box plot for sorted data ({_LIST})\. Exclude the overall median when finding the medians of the lower and upper halves\.",
        prompt))
    if not match:
        return None
    try:
        original = _numbers(match[1])
        if prompt.startswith("Construct a box plot for sorted data") and original != sorted(original):
            return None
        values = sorted(original)
        if len(values) < 3 or len(values) % 2 != 1:
            return None
        mid = len(values) // 2
        expected = (values[0], _median(values[:mid]), values[mid], _median(values[mid+1:]), values[-1])
    except (ValueError, ZeroDivisionError):
        return None
    valid = (task.values == expected and task.denominator > 0
             and all(task.minimum <= v <= task.maximum and (v * task.denominator).denominator == 1
                     for v in expected))
    return Check("box_plot", valid, f"Independently derived five-number summary {expected}; authored {task.values}.")


def _validate_two_distributions(task: Task) -> Check | None:
    series = r"-?\d+(?:\.\d+)?(?:,\s*-?\d+(?:\.\d+)?)+"
    match = re.fullmatch(rf"Two data sets are ({series}) and ({series})\. Enter their medians and ranges in that order\.", task.prompt)
    if match is None:
        return None
    try:
        first, second = sorted(_numbers(match[1])), sorted(_numbers(match[2]))
        if max(len(first), len(second)) > 40:
            return None
        expected = (_median(first), first[-1] - first[0], _median(second), second[-1] - second[0])
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    if task.labels != ("first median", "first range", "second median", "second range"):
        return Check("distribution_measures", False, "The fields must match the requested statistics.")
    return _numeric_answers(task, expected, "distribution_measures")


def _validate_statistical_comparisons(task: Task) -> Check | None:
    number = r"-?\d+(?:\.\d+)?"
    nonnegative = r"\d+(?:\.\d+)?"
    prompt = task.prompt
    mean_mad = (
        re.fullmatch(rf"Means ({number}) and ({number}) have common MAD ({nonnegative})\. "
                     r"(?:Express their difference in MADs|Find the difference in MADs)\.", prompt)
        or re.fullmatch(rf"Two classes have mean times ({nonnegative}) and ({nonnegative}) minutes "
                        rf"and MAD ({nonnegative}) minutes each\. Find the center difference in MADs\.", prompt)
        or re.fullmatch(rf"Two samples have means ({number}) and ({number}) and common MAD ({nonnegative})\. "
                        r"Find the difference in MADs\.", prompt)
        or re.fullmatch(rf"Samples with means ({number}) and ({number}) have MAD ({nonnegative}) each\. "
                        r"Find the difference in MADs\.", prompt))
    center = re.fullmatch(rf"Samples have means ({number}) and ({number})\. Find the center difference\.", prompt)
    if mean_mad or center:
        match = mean_mad or center
        assert match is not None
        try:
            difference = abs(_fraction(match[2]) - _fraction(match[1]))
            if mean_mad:
                mad = _fraction(mean_mad[3])
                if not mad:
                    return None
                difference /= mad
        except (ValueError, ZeroDivisionError):
            return None
        if task.labels != (("MADs",) if mean_mad else ("difference",)):
            return Check("statistical_comparison", False, "The field must identify the requested comparison.")
        return _numeric_answers(task, (difference,), "statistical_comparison")
    return None


def _validate_frequencies(task: Task) -> Check | None:
    prompt = task.prompt
    comparison = re.fullmatch(rf"Which probability is larger, ({_NUMBER}) or ({_NUMBER})\?", prompt)
    if comparison:
        try:
            first, second = map(_fraction, comparison.groups())
        except (ValueError, ZeroDivisionError, OverflowError):
            return None
        if not (0 <= first <= 1 and 0 <= second <= 1) or first == second:
            return None
        if task.labels != ("probability",):
            return Check("probability_comparison", False, "The field must request the larger probability.")
        return _numeric_answers(task, (max(first, second),), "probability_comparison")
    if prompt in ("A fair coin lands heads with what probability?", "An impossible event has what probability?"):
        if task.labels != ("probability",):
            return Check("probability", False, "The field must request the probability.")
        value = Fraction(1, 2) if prompt.startswith("A fair coin") else Fraction(0)
        return _numeric_answers(task, (value,), "probability")
    digit = re.fullmatch(rf"Map digits 0 through 9 equally likely to an event of probability ({_NUMBER})\. How many digits should represent success\?", prompt)
    if digit:
        try:
            probability = _fraction(digit[1])
        except (ValueError, ZeroDivisionError, OverflowError):
            return None
        successes = probability * 10
        if not 0 <= probability <= 1 or successes.denominator != 1:
            return None
        if task.labels != ("digits",):
            return Check("simulation_mapping", False, "The field must request the number of success digits.")
        return _numeric_answers(task, (successes,), "simulation_mapping")
    devices = re.fullmatch(r"A fair coin and a spinner with (\w+) distinct sections are used independently\. How many ordered pairs exist\?", prompt)
    coins = re.fullmatch(r"Two fair coins are tossed independently\. How many ordered pairs have exactly one head\?", prompt)
    spinners = re.fullmatch(r"Two independent spinners each have three sections numbered 1 to 3\. How many ordered pairs sum to (\d+)\?", prompt)
    if devices or coins or spinners:
        if devices:
            sizes = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
            if devices[1] not in sizes:
                return None
            outcomes = 2 * sizes[devices[1]]
            label = "outcomes"
        elif coins:
            outcomes = sum(first + second == 1 for first in (0, 1) for second in (0, 1))
            label = "outcomes"
        else:
            assert spinners is not None
            outcomes = sum(first + second == int(spinners[1]) for first in range(1, 4) for second in range(1, 4))
            label = "outcome"
        if task.labels != (label,):
            return Check("compound_outcome_count", False, "The field must request the number of ordered outcomes.")
        return _numeric_answers(task, (Fraction(outcomes),), "compound_outcome_count")
    two_coins = re.fullmatch(r"Flip two independent fair coins\. How many ordered outcomes are possible, how many have two heads, and what is the probability of two heads\?", prompt)
    if two_coins:
        if task.labels != ("outcomes", "favorable", "probability"):
            return Check("compound_probability", False, "The fields must request the outcome counts and probability.")
        return _numeric_answers(task, (Fraction(4), Fraction(1), Fraction(1, 4)), "compound_probability")
    spinner_sum = re.fullmatch(r"A spinner with equally likely outcomes 1, 2, 3 is spun independently twice\. How many ordered outcomes have sum (\d+), and what is their probability\?", prompt)
    if spinner_sum:
        target = int(spinner_sum[1])
        favorable = sum(first + second == target for first in range(1, 4) for second in range(1, 4))
        if task.labels != ("favorable", "probability"):
            return Check("compound_probability", False, "The fields must request the favorable count and probability.")
        return _numeric_answers(task, (Fraction(favorable), Fraction(favorable, 9)), "compound_probability")
    die = re.fullmatch(r"A fair six-sided die numbered 1 to 6 is rolled\. Find the probability of a (\d+)\.", prompt)
    if die:
        if task.labels != ("probability",):
            return Check("probability", False, "The field must request the probability.")
        return _numeric_answers(task, (Fraction(1, 6) if 1 <= int(die[1]) <= 6 else Fraction(0),), "probability")
    sections = re.fullmatch(r"A spinner has (\d+) equal sections, (\d+) red\. Find the probability of red\.", prompt)
    if sections:
        total, red = map(int, sections.groups())
        if total <= 0 or red > total:
            return None
        if task.labels != ("probability",):
            return Check("probability", False, "The field must request the probability.")
        return _numeric_answers(task, (Fraction(red, total),), "probability")
    even = re.fullmatch(r"A fair six-sided die numbered 1 to 6 is rolled (\d+) times\. Predict the number of even results\.", prompt)
    if even:
        if task.labels != ("predicted even results",):
            return Check("expected_frequency", False, "The field must request the predicted even count.")
        return _numeric_answers(task, (Fraction(int(even[1]), 2),), "expected_frequency")
    spinner = re.fullmatch(r"A spinner lands red (\d+) and blue (\d+) times\. Estimate red probability\.", prompt)
    if spinner:
        red, blue = map(int, spinner.groups())
        if not red + blue:
            return None
        if task.labels != ("probability",):
            return Check("statistical_frequency", False, "The field must identify the requested frequency.")
        return _numeric_answers(task, (Fraction(red, red + blue),), "statistical_frequency")
    complement = re.fullmatch(rf"If the modeled probability of A is ({_NUMBER}) and A and B are the only outcomes, find the probability of B\.", prompt)
    if complement:
        try:
            probability = _fraction(complement[1])
        except (ValueError, ZeroDivisionError, OverflowError):
            return None
        if not 0 <= probability <= 1:
            return None
        if task.labels != ("probability",):
            return Check("probability_complement", False, "The field must request the probability of B.")
        return _numeric_answers(task, (1 - probability,), "probability_complement")
    coin = re.fullmatch(r"A fair coin is tossed (\d+) times\. Predict the number of heads\.", prompt)
    if coin:
        trials = int(coin[1])
        if not trials or trials % 2:
            return None
        if task.labels != ("predicted heads",):
            return Check("expected_frequency", False, "The field must request the predicted heads.")
        return _numeric_answers(task, (Fraction(trials, 2),), "expected_frequency")
    spinner_pairs = re.fullmatch(r"For two independent fair spinners numbered 1, 2, 3, how many ordered pairs make sum (\d+), and what is its probability\?", prompt)
    if spinner_pairs:
        target = int(spinner_pairs[1])
        favorable = sum(1 for first in range(1, 4) for second in range(1, 4) if first + second == target)
        if task.labels != ("favorable pairs", "probability"):
            return Check("compound_probability", False, "The fields must request the pair count and probability.")
        return _numeric_answers(task, (Fraction(favorable), Fraction(favorable, 9)), "compound_probability")
    die_coin = re.fullmatch(r"Roll a fair six-sided die and flip a fair coin independently\. What is the probability of rolling (\d+) and getting (?:heads|tails)\?", prompt)
    if die_coin:
        result = int(die_coin[1])
        if not 1 <= result <= 6:
            return None
        if task.labels != ("probability",):
            return Check("compound_probability", False, "The field must request the compound probability.")
        return _numeric_answers(task, (Fraction(1, 12),), "compound_probability")
    game = re.fullmatch(r"A game pays for rolling a (\d+) on a fair six-sided die and getting heads on an independent fair coin\. Estimate the number of wins in (\d+) plays under the model\.", prompt)
    if game:
        roll, trials = map(int, game.groups())
        if not 1 <= roll <= 6 or not trials or trials % 12:
            return None
        if task.labels != ("predicted wins",):
            return Check("expected_frequency", False, "The field must request the predicted wins.")
        return _numeric_answers(task, (Fraction(trials, 12),), "expected_frequency")
    ratio_forms = (
        (r"In a random sample, (\d+) of (\d+) support a choice\. Estimate the population proportion\.", "proportion"),
        (r"A player wins (\d+) of (\d+) games\. Estimate the probability of a win\.", "probability"),
        (r"A token lands up (\d+) of (\d+) times\. Estimate the probability of up\.", "probability"),
        (r"A simulation yields (\d+) successes in (\d+) trials\. Estimate the probability\.", "probability"),
        (r"A simulation of two events succeeds (\d+) times in (\d+) trials\. Estimate the compound-event probability\.", "probability"),
        (r"Table: (\d+) of (\d+) students are group A and sport\. Give joint relative frequency\.", "relative_frequency"),
    )
    ratio_reversed = (
        (r"Among (\d+) students who walk, (\d+) bring lunch\. What fraction of walkers bring lunch\?", "fraction"),
        (r"In a group of (\d+), (\d+) choose sport\. Give conditional relative frequency\.", "relative_frequency"),
        (r"Of (\d+) students, (\d+) choose sport\. Give marginal relative frequency\.", "relative_frequency"),
        (r"Among (\d+) students who bike, (\d+) wear helmets\. Give conditional relative frequency\.", "relative_frequency"),
    )
    for pattern, label in ratio_forms + ratio_reversed:
        match = re.fullmatch(pattern, prompt)
        if not match:
            continue
        first, second = map(int, match.groups())
        successes, total = (second, first) if (pattern, label) in ratio_reversed else (first, second)
        if not total or successes > total:
            return None
        if task.labels != (label,):
            return Check("statistical_frequency", False, "The field must identify the requested frequency.")
        return _numeric_answers(task, (Fraction(successes, total),), "statistical_frequency")
    row = re.fullmatch(r"In a row with counts (\d+) and (\d+), find the relative frequency "
                       r"of the (first|second) category\.", prompt)
    if row:
        first, second = int(row[1]), int(row[2])
        if not first + second:
            return None
        if task.labels != ("relative frequency",):
            return Check("statistical_frequency", False, "The field must request relative frequency.")
        return _numeric_answers(task, (Fraction(first if row[3] == "first" else second, first + second),),
                                "statistical_frequency")
    expected = (re.fullmatch(rf"If probability is ({_NUMBER}), predict the count in (\d+) trials\.", prompt)
                or re.fullmatch(rf"A model predicts ({_NUMBER}) success\. In (\d+) simulations, "
                                r"how many successes are expected\?", prompt)
                or re.fullmatch(rf"A model assigns ({_NUMBER}) probability to rain\. In (\d+) similar days, "
                                r"predict rainy days\.", prompt))
    if expected:
        try:
            probability, trials = _fraction(expected[1]), int(expected[2])
            if not 0 <= probability <= 1:
                return None
            result = probability * trials
        except (ValueError, ZeroDivisionError):
            return None
        if result.denominator != 1:
            return None
        label = ("predicted count",) if prompt.startswith("If probability") else (
            "predicted successes",) if prompt.startswith("A model predicts") else ("predicted days",)
        if task.labels != label:
            return Check("expected_frequency", False, "The field must identify the predicted count.")
        return _numeric_answers(task, (result,), "expected_frequency")
    return None


def _validate_fitted_models(task: Task) -> Check | None:
    formula = r"[0-9xt.\s+*×/()^\-]+"
    prompt = task.prompt
    exponential = re.fullmatch(rf"A supplied exponential model is P\(t\)=({formula})\. "
                               r"Find P\((-?\d+)\)\.", prompt)
    linear = re.fullmatch(rf"A supplied linear fit is y=({formula})\. Predict y at x=(-?\d+)\.", prompt)
    residual = (re.fullmatch(rf"For y=({formula}) and point \((-?\d+),(-?\d+)\), "
                             r"find (?:observed minus predicted y|the residual)\.", prompt))
    direct = (re.fullmatch(r"Observed (-?\d+), predicted (-?\d+)\. Give residual\.", prompt)
              or re.fullmatch(r"A line predicts (-?\d+) units at x=-?\d+\. "
                              r"If actual is (-?\d+), give actual-predicted\.", prompt))
    try:
        if exponential:
            value = _exact_expression(exponential[1], "t", Fraction(exponential[2]))
            labels = ("predicted_population",)
        elif linear:
            slope, intercept = _affine(linear[1])
            value = slope * int(linear[2]) + intercept
            labels = ("predicted_y",)
        elif residual:
            slope, intercept = _affine(residual[1])
            value = int(residual[3]) - (slope * int(residual[2]) + intercept)
            labels = ("residual",)
        elif direct:
            if prompt.startswith("Observed"):
                value = Fraction(int(direct[1]) - int(direct[2]))
            else:
                value = Fraction(int(direct[2]) - int(direct[1]))
            labels = ("residual",)
        else:
            return None
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None
    if task.labels != labels:
        return Check("fitted_model", False, "The field must identify the requested prediction or residual.")
    return _numeric_answers(task, (value,), "fitted_model")


def _validate_geometry_definitions(task: Task) -> Check | None:
    prompt = task.prompt
    symmetry = re.fullmatch(r"A (square|non-square rectangle) has how many lines of symmetry\?", prompt)
    triangle_symmetry = re.fullmatch(r"An equilateral triangle has how many symmetry lines\?", prompt)
    parallelogram = re.fullmatch(
        r"A parallelogram is neither a rectangle nor a rhombus\. Does it have a reflection line\? Enter yes or no\.", prompt)
    right_triangle = re.fullmatch(r"A triangle with one (\d+)° angle belongs to which category\?", prompt)
    acute_triangle = re.fullmatch(
        r"A triangle has only angles smaller than (\d+)°\. Is it a right triangle\? Enter yes or no\.", prompt)
    lines = re.fullmatch(r"Two lines (that meet at a right angle|in a plane that never meet) are (?:called )?what\?", prompt)
    segment = re.fullmatch(r"A part of a line with two endpoints is what\?", prompt)
    if symmetry or triangle_symmetry:
        # A regular n-gon has n reflection axes; a non-square rectangle has two.
        count = 3 if triangle_symmetry else 4 if symmetry and symmetry[1] == "square" else 2
        label = "lines"
        if task.labels != (label,):
            return Check("geometry_definitions", False, "The field must request the number of symmetry lines.")
        return _numeric_answers(task, (Fraction(count),), "geometry_definitions")
    if parallelogram:
        label, expected = "answer", "no"
    elif right_triangle:
        if int(right_triangle[1]) != 90:
            return None
        label, expected = "category", "right triangle"
    elif acute_triangle:
        if int(acute_triangle[1]) != 90:
            return None
        label, expected = "answer", "no"
    elif lines:
        label = "relationship"
        expected = "perpendicular" if lines[1] == "that meet at a right angle" else "parallel"
    elif segment:
        label, expected = "figure", "line segment"
    else:
        return None
    if task.labels != (label,):
        return Check("geometry_definitions", False, "The field must identify the requested geometric property.")
    actual = task.answers[0].strip().lower()
    return Check("geometry_definitions", actual == expected,
                 f"The geometric definition gives {expected}; authored {actual}.")


def _validate_quadrilateral_definitions(task: Task) -> Check | None:
    prompt = task.prompt
    square = re.fullmatch(r"A square has ([a-z -]+) sides\. Is it a quadrilateral\? Enter yes or no\.", prompt)
    generic = re.fullmatch(
        r"A ([a-z-]+)-sided figure with no equal sides and no right angles is still what broad category\?", prompt)
    rhombus = re.fullmatch(
        r"A four-sided figure with equal sides and no right angles is a rhombus or a rectangle\? Enter one\.", prompt)
    square_sides = re.fullmatch(r"Every rectangle is a quadrilateral\. How many sides does a square have\?", prompt)
    broad = re.fullmatch(r"Place in the broadest category: (square|rectangle|quadrilateral), "
                         r"(square|rectangle|quadrilateral), (square|rectangle|quadrilateral)\.", prompt)
    choice = re.fullmatch(r"A square belongs to which broader category: rectangle or triangle\?", prompt)
    parallel = re.fullmatch(
        r"A quadrilateral has two pairs of parallel sides\. Does it have parallel sides\? Enter yes or no\.", prompt)
    rectangle_angles = re.fullmatch(
        r"All squares are rectangles\. Do all squares have four right angles\? Enter yes or no\.", prompt)
    not_all = re.fullmatch(r"Is every rhombus necessarily a square\? Enter yes or no\.", prompt)
    specific = re.fullmatch(
        r"A shape has two pairs of parallel sides and four right angles, but unequal adjacent sides\. Most specific category\?", prompt)
    if square_sides:
        if task.labels != ("sides",):
            return Check("quadrilateral_definitions", False, "The field must request the number of sides.")
        return _numeric_answers(task, (Fraction(4),), "quadrilateral_definitions")
    try:
        if square:
            if _number_words(square[1]) != 4:
                return None
            label, expected = "answer", "yes"
        elif generic:
            if _number_words(generic[1]) != 4:
                return None
            label, expected = "category", "quadrilateral"
        elif rhombus:
            label, expected = "category", "rhombus"
        elif broad:
            choices = broad.groups()
            if set(choices) != {"square", "rectangle", "quadrilateral"}:
                return None
            label, expected = "category", max(choices, key={"square": 0, "rectangle": 1, "quadrilateral": 2}.__getitem__)
        elif choice or specific:
            label, expected = "category", "rectangle"
        elif parallel or rectangle_angles:
            label, expected = "answer", "yes"
        elif not_all:
            label, expected = "answer", "no"
        else:
            return None
    except ValueError:
        return None
    if task.labels != (label,):
        return Check("quadrilateral_definitions", False, "The field must identify the requested geometric property.")
    actual = task.answers[0].strip().lower()
    return Check("quadrilateral_definitions", actual == expected,
                 f"The quadrilateral properties give {expected}; authored {actual}.")


def _validate_geometry_classification(task: Task) -> Check | None:
    prompt = task.prompt
    cube = re.fullmatch(r"A plane parallel to a cube face cuts the cube\. Name the section\.", prompt)
    prism = re.fullmatch(r"A plane parallel to the non-square rectangular base cuts the interior of a right rectangular prism\. Name the section\.", prompt)
    pyramid = re.fullmatch(r"A plane through the apex of a square pyramid cuts across its base\. Name the section\.", prompt)
    cylinder = re.fullmatch(r"A horizontal plane cuts a right circular cylinder parallel to its bases\. Name the section\.", prompt)
    preserve = re.fullmatch(r"Do (parallel) lines remain (parallel) after a common (rotation|reflection|translation)\? Enter yes or no\.", prompt)
    transform = re.fullmatch(r"Do (intersecting) lines become (parallel) under a common (rotation|reflection|translation)\? Enter yes or no\.", prompt)
    rails = re.fullmatch(r"Two (parallel) rails are translated as one rigid figure\. Are their images (parallel)\? Enter yes or no\.", prompt)
    if cube or prism or pyramid or cylinder:
        expected = "square" if cube else "rectangle" if prism else "triangle" if pyramid else "circle"
        label = "shape"
    elif preserve or transform or rails:
        match = preserve or transform or rails
        assert match is not None
        expected = "yes" if match[1] == match[2] else "no"
        label = "yes or no"
    else:
        return None
    if task.labels != (label,):
        return Check("geometry_classification", False, "The field must identify the requested geometric classification.")
    actual = task.answers[0].strip().lower()
    return Check("geometry_classification", actual == expected,
                 f"The geometric relationship gives {expected}; authored {actual}.")


def _validate_geometry_measurements(task: Task) -> Check | None:
    prompt = task.prompt
    number = r"\d+(?:\.\d+|/\d+)?"

    def numeric(label: str, value: Fraction, family: str = "geometry_measurement") -> Check:
        if task.labels != (label,):
            return Check(family, False, "The field must identify the requested measurement.")
        return _numeric_answers(task, (value,), family)

    try:
        split_angle = re.fullmatch(rf"An angle is ({number})°\. One adjacent part is ({number})°\. Find the other part\.", prompt)
        straight = re.fullmatch(rf"Two adjacent angles form a straight line\. One is ({number}) degrees\. Find the other\.", prompt)
        complementary = re.fullmatch(r"Two complementary angles are x and (\d+)x\. Find x\.", prompt)
        vertical = re.fullmatch(rf"Vertical angles are (\d+)x and ({number}) degrees\. Find x\.", prompt)
        supplementary = re.fullmatch(r"Angles (x[+-]\d+) and (x[+-]\d+) are supplementary\. Find x\.", prompt)
        if split_angle or straight or complementary or vertical or supplementary:
            if split_angle:
                total, part = map(_fraction, split_angle.groups())
                if total > 360 or part <= 0 or part >= total:
                    return None
                result = total - part
            elif straight:
                angle = _fraction(straight[1])
                if not 0 < angle < 180:
                    return None
                result = 180 - angle
            elif complementary:
                factor = int(complementary[1])
                if not factor:
                    return None
                result = Fraction(90, 1 + factor)
            elif vertical:
                factor, angle = int(vertical[1]), _fraction(vertical[2])
                if not factor or not 0 < angle < 180:
                    return None
                result = angle / factor
            else:
                assert supplementary is not None
                a, b = _affine(supplementary[1])
                c, d = _affine(supplementary[2])
                if not a + c:
                    return None
                result = (180 - b - d) / (a + c)
                if not 0 < a * result + b < 180 or not 0 < c * result + d < 180:
                    return None
            return numeric("degrees", result, "angle_relationship")
        square_power = re.fullmatch(rf"A square has side ({number}) cm\. Evaluate ({number})² for its area\.", prompt)
        cube_formula = re.fullmatch(rf"A cube has side ({number}) meter\. Find its volume using V=s³\.", prompt)
        if square_power:
            side, base = map(_fraction, square_power.groups())
            if side <= 0 or side != base:
                return None
            return numeric("square centimeters", side * side)
        if cube_formula:
            side = _fraction(cube_formula[1])
            return None if side <= 0 else numeric("cubic meters", side ** 3)
        circle = (re.fullmatch(rf"For radius ({number}), find the coefficient of π in the (circumference|area)\.", prompt)
                  or re.fullmatch(rf"A round pond has radius ({number}) m\. Find the coefficient of π in its (area)\.", prompt))
        diameter = re.fullmatch(rf"A circle has diameter ({number}) units\. Find the coefficient of π in its circumference\.", prompt)
        if circle or diameter:
            match = circle or diameter
            assert match is not None
            size = _fraction(match[1])
            if size <= 0:
                return None
            value = size if diameter else size ** 2 if match[2] == "area" else 2 * size
            return numeric("square meters per π" if prompt.startswith("A round pond") else "coefficient",
                           value, "circle_measurement")
        solid = (re.fullmatch(rf"A (cylinder|cone) has radius ({number}) and height ({number})\. "
                              r"Enter the coefficient of π in its volume\.", prompt)
                 or re.fullmatch(rf"A (cylinder) has radius ({number}) and height ({number})\. "
                                 r"Enter its volume's coefficient of π\.", prompt))
        sphere = re.fullmatch(rf"A spherical tank has radius ({number}) meters\. "
                              r"Enter the coefficient of π in its volume\.", prompt)
        if solid or sphere:
            if solid:
                radius, height = _fraction(solid[2]), _fraction(solid[3])
                if radius <= 0 or height <= 0:
                    return None
                value = radius * radius * height / (3 if solid[1] == "cone" else 1)
            else:
                assert sphere is not None
                radius = _fraction(sphere[1])
                if radius <= 0:
                    return None
                value = Fraction(4, 3) * radius ** 3
            return numeric("cubic meters per π" if sphere else "coefficient", value, "solid_volume_pi")
        hypotenuse = re.fullmatch(rf"Find the hypotenuse for legs ({number}) and ({number})\.", prompt)
        missing_leg = re.fullmatch(rf"A right triangle has hypotenuse ({number}) and leg ({number})\. Find the other leg\.", prompt)
        diagonal = re.fullmatch(rf"A rectangular box has base diagonal ({number}) cm and height ({number}) cm\. "
                                r"Find its space diagonal\.", prompt)
        match = hypotenuse or missing_leg or diagonal
        if match:
            first, second = _fraction(match[1]), _fraction(match[2])
            if first <= 0 or second <= 0:
                return None
            squared = first * first - second * second if missing_leg else first * first + second * second
            if squared <= 0:
                return None
            length = Fraction(_perfect_root(squared.numerator, 2), _perfect_root(squared.denominator, 2))
            return numeric("centimeters" if diagonal else "units", length, "pythagorean_length")
        drone = re.fullmatch(r"A drone flies straight from \((-?\d+),(-?\d+)\) to \((-?\d+),(-?\d+)\) "
                             r"on a map where each unit is one kilometer\. How far does it fly\?", prompt)
        side = re.fullmatch(r"A side runs from \((-?\d+),(-?\d+)\) to \((-?\d+),(-?\d+)\)\. Find its length\.", prompt)
        if drone or side:
            match = drone or side
            assert match is not None
            x1, y1, x2, y2 = map(int, match.groups())
            squared = (x2-x1)**2 + (y2-y1)**2
            if not squared:
                return None
            return numeric("distance (km)" if drone else "units", Fraction(_perfect_root(squared, 2)),
                           "coordinate_distance")
        parallelogram = re.fullmatch(rf"Find a parallelogram's area with base ({number}) and height ({number}) units\.", prompt)
        if parallelogram:
            base, height = map(_fraction, parallelogram.groups())
            if base <= 0 or height <= 0:
                return None
            return numeric("square units", base * height)
        box = re.fullmatch(rf"A box is ({number}) m long, ({number}) m wide and ({number}) m high\. Find its volume\.", prompt)
        if box:
            dimensions = tuple(map(_fraction, box.groups()))
            if any(dimension <= 0 for dimension in dimensions):
                return None
            return numeric("cubic meters", math.prod(dimensions, start=Fraction(1)))
        cube = re.fullmatch(rf"A cube has edge ({number}) units\. Find its volume\.", prompt)
        if cube:
            edge = _fraction(cube[1])
            return None if edge <= 0 else numeric("cubic units", edge ** 3)
        faces = re.fullmatch(rf"A prism has three pairs of faces of areas ({number}), ({number}) and ({number}) square units\. "
                             r"Find total surface area\.", prompt)
        if faces:
            areas = tuple(map(_fraction, faces.groups()))
            if any(area <= 0 for area in areas):
                return None
            return numeric("square units", 2 * sum(areas, Fraction()))
        wrapping = re.fullmatch(rf"A closed ({number}) by ({number}) by ({number}) cm box needs wrapping\. "
                                r"Find its surface area\.", prompt)
        if wrapping:
            a, b, c = map(_fraction, wrapping.groups())
            if min(a, b, c) <= 0:
                return None
            return numeric("square centimeters", 2 * (a*b + b*c + a*c))
        triangles = re.fullmatch(rf"Two triangular faces have base ({number}) and height ({number}) units\. "
                                 r"Find their combined area\.", prompt)
        if triangles:
            base, height = map(_fraction, triangles.groups())
            if base <= 0 or height <= 0:
                return None
            return numeric("square units", base * height)
        composite = re.fullmatch(rf"Two nonoverlapping (rectangles|prisms) have (areas|volumes) "
                                 rf"({number}) and ({number}) (square|cubic) units\. Find (?:their )?total (area|volume)\.", prompt)
        if composite:
            kind, measure, left, right, unit, total = composite.groups()
            if (kind, measure, unit, total) not in (("rectangles", "areas", "square", "area"),
                                                    ("prisms", "volumes", "cubic", "volume")):
                return None
            a, b = _fraction(left), _fraction(right)
            if min(a, b) <= 0:
                return None
            return numeric(f"{unit} units", a+b)
        floor = re.fullmatch(rf"A floor consists of nonoverlapping rectangles of areas ({number}) and ({number}) square meters\. "
                             r"Find its area\.", prompt)
        if floor:
            a, b = map(_fraction, floor.groups())
            return None if min(a, b) <= 0 else numeric("square meters", a+b)
        tiled = re.fullmatch(rf"A floor combines a ({number}) by ({number}) m rectangle and a nonoverlapping "
                             rf"({number}) by ({number}) m square\. Find area\.", prompt)
        if tiled:
            a, b, c, d = map(_fraction, tiled.groups())
            if min(a, b, c, d) <= 0 or c != d:
                return None
            return numeric("square meters", a*b+c*d)
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None
    return None


def _validate_transformations(task: Task) -> Check | None:
    prompt = task.prompt
    number = r"\d+(?:\.\d+|/\d+)?"
    point = r"\((-?\d+),(-?\d+)\)"

    def numeric(label: str, value: Fraction) -> Check:
        if task.labels != (label,):
            return Check("geometry_transformation", False, "The field must identify the requested quantity.")
        return _numeric_answers(task, (value,), "geometry_transformation")

    try:
        translation = (re.fullmatch(rf"Translate {point} (right|left|up|down) ({number})\. "
                                    r"Enter the new (x|y)-coordinate\.", prompt)
                       or re.fullmatch(rf"A map marker {point} moves (right|left|up|down) ({number}) units\. "
                                       r"Enter its new (x|y)-coordinate\.", prompt))
        if translation:
            x, y = Fraction(translation[1]), Fraction(translation[2])
            direction, amount, axis = translation[3], _fraction(translation[4]), translation[5]
            if direction == "right":
                x += amount
            elif direction == "left":
                x -= amount
            elif direction == "up":
                y += amount
            else:
                y -= amount
            return numeric(f"{axis}-coordinate", x if axis == "x" else y)
        reflection = re.fullmatch(rf"Reflect {point} across the (x|y)-axis\. Enter the new (x|y)-coordinate\.", prompt)
        if reflection:
            x, y = int(reflection[1]), int(reflection[2])
            if reflection[3] == "x":
                y = -y
            else:
                x = -x
            return numeric(f"{reflection[4]}-coordinate", Fraction(x if reflection[4] == "x" else y))
        dilation = re.fullmatch(rf"Dilate {point} by factor ({number}) about the origin\. "
                                r"Enter the new (x|y)-coordinate\.", prompt)
        if dilation:
            factor = _fraction(dilation[3])
            if factor <= 0:
                return None
            return numeric(f"{dilation[4]}-coordinate", factor * int(dilation[1 if dilation[4] == "x" else 2]))
        rotation = re.fullmatch(rf"Rotate {point} 90° counterclockwise about the origin\. "
                                r"Enter the new (x|y)-coordinate\.", prompt)
        if rotation:
            return numeric(f"{rotation[3]}-coordinate",
                           Fraction(-int(rotation[2]) if rotation[3] == "x" else int(rotation[1])))
        length = re.fullmatch(rf"A segment of length ({number}) is (?:reflected|rotated)\. Find the image length\.", prompt)
        length_translation = re.fullmatch(rf"A segment of length ({number}) is translated ({number}) units\. "
                                          r"Find its length afterward\.", prompt)
        sign = re.fullmatch(rf"A ({number})-meter sign is translated without resizing\. Find its image length\.", prompt)
        edge = re.fullmatch(rf"A ({number})-cm edge is rotated with its figure\. Find its image length\.", prompt)
        match = length or length_translation or sign or edge
        if match:
            value = _fraction(match[1])
            if value <= 0:
                return None
            if length_translation:
                _fraction(length_translation[2])
            return numeric("units" if length or length_translation else "meters" if sign else "centimeters", value)
        angle = (re.fullmatch(rf"A ({number})° angle is (?:rotated|translated|reflected)\. Find its image measure\.", prompt)
                 or re.fullmatch(rf"A ({number})° corner on a sign is reflected\. Find the image angle\.", prompt))
        angle_dilation = re.fullmatch(rf"A ({number})° angle is dilated by factor ({number})\. "
                                      r"Find its image measure\.", prompt)
        if angle or angle_dilation:
            match = angle or angle_dilation
            assert match is not None
            value = _fraction(match[1])
            if not 0 < value < 180:
                return None
            if angle_dilation and _fraction(angle_dilation[2]) <= 0:
                return None
            return numeric("degrees", value)
        scale = re.fullmatch(rf"A side of length ({number}) is dilated by factor ({number})\. Find the image length\.", prompt)
        model = re.fullmatch(rf"A ({number})-meter model side is enlarged by factor ({number})\. "
                             r"Find the actual side length\.", prompt)
        if scale or model:
            match = scale or model
            assert match is not None
            value, factor = map(_fraction, match.groups())
            if value <= 0 or factor <= 0:
                return None
            return numeric("units" if scale else "meters", value*factor)
        growth = re.fullmatch(rf"A side grows from ({number}) to ({number})\. Find the scale factor\.", prompt)
        if growth:
            before, after = map(_fraction, growth.groups())
            if before <= 0 or after <= before:
                return None
            return numeric("scale factor", after / before)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    return None


def _validate_area_construction(task: Task) -> Check | None:
    triangle = re.fullmatch(r"Construct a triangle with area (\d+) square grid units\. "
                            r"Plot three vertices and close the shape; any in-bounds triangle with that area works\.",
                            task.prompt)
    rectangle = re.fullmatch(r"Design a rectangular garden of area (\d+) square grid units\. "
                             r"Plot its vertices in order and close it; any in-bounds rectangle of that area works\.",
                             task.prompt)
    match = triangle or rectangle
    if not match:
        return None
    area = int(match[1])
    if not area:
        return None
    n = 3 if triangle else 4
    shape = "triangle" if triangle else "rectangle"
    goal = task.geometry
    metadata = (goal is not None and goal.vertices == n and goal.shape == shape
                and goal.area == area and goal.perimeter is None and task.closed and not task.curve)
    points = task.points
    valid = len(points) == n and len(set(points)) == n and len(task.bounds) == 4
    if valid:
        valid = all(task.bounds[0] <= x <= task.bounds[1] and task.bounds[2] <= y <= task.bounds[3]
                    for x, y in points)
        twice_area = abs(sum(points[i][0] * points[(i+1) % n][1] - points[(i+1) % n][0] * points[i][1]
                             for i in range(n)))
        valid = valid and twice_area == 2 * area
        if rectangle:
            vectors = [(points[(i+1) % n][0] - points[i][0], points[(i+1) % n][1] - points[i][1])
                       for i in range(n)]
            valid = (valid and all(vectors[i][0] * vectors[(i+1) % n][0]
                                   + vectors[i][1] * vectors[(i+1) % n][1] == 0 for i in range(n))
                     and vectors[0] == (-vectors[2][0], -vectors[2][1])
                     and vectors[1] == (-vectors[3][0], -vectors[3][1]))
    return Check("area_construction", bool(metadata and valid),
                 f"The accepted {shape} constraints and exemplar must specify area {area}.")


def _validate_quadrilateral_construction(task: Task) -> Check | None:
    prompts = {
        "Draw a rectangular window. Join four straight sides to close the shape.": ("rectangle", None),
        "Draw a closed rectangle with four straight sides and four square corners.": ("rectangle", None),
        "Draw a square with four equal straight sides and four square corners.": ("square", None),
        "Construct any simple quadrilateral on the grid.": ("quadrilateral", None),
        "Construct a trapezoid; here trapezoid means a quadrilateral with at least one pair of parallel sides.": ("trapezoid", None),
    }
    square = re.fullmatch(r"Construct a square with area (\d+) square units\.", task.prompt)
    if square:
        shape, area = "square", int(square[1])
        if area == 0:
            return None
    elif task.prompt in prompts:
        shape, area = prompts[task.prompt]
    else:
        return None
    goal = task.geometry
    metadata = (goal is not None and goal.vertices == 4 and goal.shape == shape
                and goal.area == area and goal.perimeter is None and task.closed and not task.curve)
    points = task.points
    valid = len(points) == 4 and len(set(points)) == 4 and len(task.bounds) == 4
    if valid:
        valid = all(task.bounds[0] <= x <= task.bounds[1] and task.bounds[2] <= y <= task.bounds[3]
                    for x, y in points)
        edges = [(points[(i+1) % 4][0] - points[i][0], points[(i+1) % 4][1] - points[i][1])
                 for i in range(4)]
        def cross(a: tuple[int, int], b: tuple[int, int]) -> int:
            return a[0] * b[1] - a[1] * b[0]
        def orientation(a: int, b: int, c: int) -> int:
            return cross((points[b][0]-points[a][0], points[b][1]-points[a][1]),
                         (points[c][0]-points[a][0], points[c][1]-points[a][1]))
        valid = valid and all(cross(edges[i], edges[(i+1) % 4]) != 0 for i in range(4))
        for a, b, c, d in ((0, 1, 2, 3), (1, 2, 3, 0)):
            if orientation(a, b, c) * orientation(a, b, d) < 0 and orientation(c, d, a) * orientation(c, d, b) < 0:
                valid = False
        twice_area = abs(sum(points[i][0] * points[(i+1) % 4][1] - points[(i+1) % 4][0] * points[i][1]
                             for i in range(4)))
        valid = valid and twice_area > 0 and (area is None or twice_area == 2 * area)
        if shape in ("rectangle", "square"):
            valid = valid and all(edges[i][0] * edges[(i+1) % 4][0] + edges[i][1] * edges[(i+1) % 4][1] == 0
                                  for i in range(4))
        if shape == "square":
            valid = valid and len({x*x + y*y for x, y in edges}) == 1
        if shape == "trapezoid":
            valid = valid and any(cross(edges[i], edges[i+2]) == 0 for i in range(2))
    return Check("quadrilateral_construction", bool(metadata and valid),
                 f"The accepted constraints and exemplar must form the requested {shape}.")


def _validate_function_contexts(task: Task) -> Check | None:
    prompt = task.prompt
    number = r"-?\d+(?:\.\d+|/\d+)?"
    formula = r"[0-9x.\s+*/()^\-]+"
    vertical = re.fullmatch(r"For f\(x\)=x\^2, vertex y-coordinate of f\(x\)([+-])(\d+(?:\.\d+|/\d+)?)\?", prompt)
    horizontal = re.fullmatch(r"For f\(x\)=x\^2, f\(x([+-])(\d+(?:\.\d+|/\d+)?)\) shifts vertex to what x\?", prompt)
    scale = re.fullmatch(rf"If f\(({number})\)=({number}), find ({number})f\(({number})\)\.", prompt)
    symmetry = re.fullmatch(rf"For f\(x\)=x\^2, are f\(({number})\) and f\(({number})\) equal\?", prompt)
    piecewise = re.fullmatch(rf"A piecewise rule is ({formula}) for x<({number}) and ({formula}) for x>=({number})\. Find its value at x=({number})\.", prompt)
    initial = re.fullmatch(rf"A table for model A gives \(0,({number})\); formula B is y=({formula})\. By how much does A's initial value exceed B's\?", prompt)
    exponential = re.fullmatch(rf"A model has form f\(x\)=b\^x\+k, with f\(0\)=({number}) and f\(1\)=({number})\. Find base b and shift k\.", prompt)
    temperature = re.fullmatch(rf"Room ({number}) degrees C plus excess ({number})\(({number})\)\^t\. Find total at t=({number})\.", prompt)
    monthly = re.fullmatch(r"For A\(t\)=(\d+(?:\.\d+)?)\((\d+(?:\.\d+)?)\)\^\(12t\), with t in years, give monthly factor and percent growth\.", prompt)
    try:
        if vertical or horizontal:
            match = vertical or horizontal
            assert match is not None
            shift = _fraction(match[2]) * (-1 if match[1] == "-" else 1)
            labels = ("vertex_y",) if vertical else ("vertex_x",)
            values = (shift if vertical else -shift,)
        elif scale:
            first, output, multiplier, second = map(_fraction, scale.groups())
            if first != second:
                return None
            labels, values = ("value",), (multiplier * output,)
        elif symmetry:
            first, second = map(_fraction, symmetry.groups())
            if task.labels != ("equal",):
                return Check("function_context", False, "The field must identify whether the function values are equal.")
            expected = "yes" if first * first == second * second else "no"
            actual = task.answers[0].strip().lower()
            return Check("function_context", actual == expected,
                         f"Substitution gives {expected}; authored {actual}.")
        elif piecewise:
            left, left_cut, right, right_cut, index = piecewise.groups()
            boundary, other, x = map(_fraction, (left_cut, right_cut, index))
            if boundary != other:
                return None
            labels, values = (f"f_of_{index}",), (_exact_expression(left if x < boundary else right, "x", x),)
        elif initial:
            labels = ("difference",)
            difference = _fraction(initial[1]) - _exact_expression(initial[2], "x", Fraction(0))
            if difference < 0:
                return None
            values = (difference,)
        elif exponential:
            at_zero, at_one = map(_fraction, exponential.groups())
            shift = at_zero - 1
            base = at_one - shift
            if base <= 0:
                return None
            labels, values = ("base", "shift"), (base, shift)
        elif temperature:
            room, excess, factor, time = map(_fraction, temperature.groups())
            if excess < 0 or factor <= 0 or time.denominator != 1:
                return None
            values = (room + excess * _exact_expression(f"({temperature[3]})^({temperature[4]})"),)
            labels = ("temperature_C",)
        elif monthly:
            initial, factor = map(_fraction, monthly.groups())
            if initial <= 0 or factor <= 1:
                return None
            labels, values = ("monthly_factor", "monthly_percent"), (factor, 100 * (factor - 1))
        else:
            return None
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None
    if task.labels != labels:
        return Check("function_context", False, "The fields must identify the requested function values.")
    return _numeric_answers(task, values, "function_context")


def _validate_function_questions(task: Task) -> Check | None:
    prompt = task.prompt
    formula = r"[0-9xnt.\s+*/()^\-]+"
    evaluation = re.fullmatch(rf"For ([fh])\(([xt])\)=({formula}), find \1\((-?\d+)\)\.", prompt)
    cost = re.fullmatch(rf"For C\(n\)=({formula}) dollars, find C\((-?\d+)\)\.", prompt)
    sequence = re.fullmatch(rf"For a\(n\)=({formula}), find a\((-?\d+)\)\.", prompt)
    enumerated = re.fullmatch(rf"For a\(n\)=({formula}) with n=(-?\d+(?:,-?\d+)+), "
                              r"give a\((-?\d+)\)\.", prompt)
    output = re.fullmatch(rf"For p\(x\)=({formula}), find the output at input (-?\d+)\.", prompt)
    value_y = re.fullmatch(rf"For y=({formula}), find y at x=(-?\d+)\.", prompt)
    height = re.fullmatch(rf"h\(t\)=({formula})\. Find height at t=(-?\d+)\.", prompt)
    contextual_height = re.fullmatch(rf"For h\(t\)=({formula}), find h\((-?\d+)\)\.", prompt)
    comparison = re.fullmatch(rf"For y=({formula}), compare outputs at inputs (-?\d+) and (-?\d+)\.", prompt)
    prediction = re.fullmatch(rf"For y=({formula}), find the predicted y at x=(-?\d+)\.", prompt)
    coordinates = re.fullmatch(rf"For y=({formula}), find y when x=(-?\d+) and give coordinates\.", prompt)
    pair_values = re.fullmatch(rf"For y=({formula}), give y at x=(-?\d+) and x=(-?\d+)\.", prompt)
    two_functions = re.fullmatch(rf"For f\(x\)=({formula}) and g\(x\)=({formula}), give both values at x=(-?\d+)\.", prompt)
    q_value = re.fullmatch(rf"For q\(x\)=({formula}), find value at x=(-?\d+)\.", prompt)
    model_cost = re.fullmatch(rf"A model C\(n\)=({formula}) describes cost in dollars\. Find C\((-?\d+)\)\.", prompt)
    model_amount = re.fullmatch(rf"For g\(t\)=({formula}), find g\((-?\d+)\)\.", prompt)
    plant = re.fullmatch(rf"A plant model predicts height h=({formula}) cm after t weeks\. Find predicted height at (\d+) weeks\.", prompt)
    intercept = re.fullmatch(rf"For y=({formula}), find y-intercept\.", prompt)
    rate = re.fullmatch(rf"For ([fh])\(([xt])\)=({formula}), find average rate from "
                        r"([xt])=(-?\d+) to ([xt])=(-?\d+)\.", prompt)
    table = re.fullmatch(r"Table: \((-?\d+),(-?\d+)\) and \((-?\d+),(-?\d+)\)\. Find average rate\.", prompt)
    if value_y and re.fullmatch(r"[0-9x+\-]+", value_y[1]):
        return None
    try:
        if evaluation:
            name, variable, expression, index = evaluation.groups()
            if (name, variable) not in (("f", "x"), ("h", "t")):
                return None
            labels = (("output",), (f"f_of_{index}",)) if name == "f" else (("height_m",),)
            values = (_exact_expression(expression, variable, Fraction(index)),)
        elif cost or sequence or output or value_y or height or contextual_height:
            match = cost or sequence or output or value_y or height or contextual_height
            assert match is not None
            expression, index = match.groups()
            variable = "n" if cost or sequence else "t" if height or contextual_height else "x"
            label = (("cost_dollars",) if cost else (f"a_of_{index}",) if sequence else
                     (f"p_of_{index}",) if output else ("y",) if value_y else ("height_m",))
            labels = (("y",), ("output",), ("y-coordinate",)) if value_y else (label,)
            values = (_exact_expression(expression, variable, Fraction(index)),)
        elif enumerated:
            allowed = tuple(int(value) for value in enumerated[2].split(","))
            index = int(enumerated[3])
            if index not in allowed:
                return None
            labels = ((f"a_of_{index}",),)
            values = (_exact_expression(enumerated[1], "n", Fraction(index)),)
        elif prediction or q_value or model_cost or model_amount or plant or intercept:
            match = prediction or q_value or model_cost or model_amount or plant or intercept
            assert match is not None
            index = "0" if intercept else match[2]
            variable = "n" if model_cost else "t" if model_amount or plant else "x"
            value = _exact_expression(match[1], variable, Fraction(index))
            if (model_cost or model_amount or plant) and (int(index) < 0 or value < 0):
                return None
            label = (("prediction",) if prediction else ("q_value",) if q_value else
                     ("cost_dollars",) if model_cost else ("amount_units",) if model_amount else
                     ("centimeters",) if plant else ("intercept",))
            labels, values = (label,), (value,)
        elif coordinates:
            x = Fraction(coordinates[2])
            y = _exact_expression(coordinates[1], "x", x)
            labels, values = (("y", "x_coordinate", "y_coordinate"),), (y, x, y)
        elif pair_values:
            first, second = map(int, pair_values.groups()[1:])
            if first >= second:
                return None
            labels = (("left_y", "right_y"),)
            values = (_exact_expression(pair_values[1], "x", Fraction(first)),
                      _exact_expression(pair_values[1], "x", Fraction(second)))
        elif two_functions:
            x = Fraction(two_functions[3])
            labels = (("f_value", "g_value"),)
            values = (_exact_expression(two_functions[1], "x", x),
                      _exact_expression(two_functions[2], "x", x))
        elif comparison:
            first, second = int(comparison[2]), int(comparison[3])
            if first >= 0 or second <= 0:
                return None
            labels = (("output_at_negative", "output_at_positive"),)
            values = (_exact_expression(comparison[1], "x", Fraction(first)),
                      _exact_expression(comparison[1], "x", Fraction(second)))
        elif rate:
            name, variable, expression, from_variable, first, to_variable, second = rate.groups()
            if ((name, variable) not in (("f", "x"), ("h", "t"))
                    or from_variable != variable or to_variable != variable or first == second):
                return None
            first_value = _exact_expression(expression, variable, Fraction(first))
            second_value = _exact_expression(expression, variable, Fraction(second))
            labels = (("rate",),)
            values = ((second_value-first_value) / (int(second)-int(first)),)
        elif table:
            x1, y1, x2, y2 = map(int, table.groups())
            if x1 == x2:
                return None
            labels, values = (("rate",),), (Fraction(y2-y1, x2-x1),)
        else:
            return None
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None
    if task.labels not in labels:
        return Check("function_evaluation", False, "The fields must identify the requested function values.")
    return _numeric_answers(task, values, "function_evaluation")


def _validate_context_domain(task: Task) -> Check | None:
    prompt = task.prompt
    boxes = re.fullmatch(r"A count of boxes can be (\d+) through (\d+) whole boxes\. How many allowed integer inputs\?", prompt)
    days = re.fullmatch(r"A rental model applies from day (\d+) through day (\d+) inclusive\. How many integer day inputs are in its domain\?", prompt)
    students = re.fullmatch(r"A student count ranges from (\d+) to (\d+)\. Maximum allowed input\?", prompt)
    time = re.fullmatch(r"A distance model starts at time (\d+) and runs for (\d+) seconds; can t=(-?\d+) be in its context domain\? Answer yes or no\.", prompt)
    match = boxes or days or students or time
    if match is None:
        return None
    start, stop_or_duration = map(int, match.groups()[:2])
    if time:
        if stop_or_duration <= 0:
            return None
        target = int(time[3])
        expected = "yes" if start <= target <= start + stop_or_duration else "no"
        if task.labels != ("allowed",):
            return Check("context_domain", False, "The field must identify whether the input is allowed.")
        actual = task.answers[0].strip().lower()
        return Check("context_domain", actual == expected,
                     f"The independently examined domain gives {expected}; authored {actual}.")
    if start > stop_or_duration:
        return None
    label = ("maximum_students",) if students else ("input_count",)
    value = Fraction(stop_or_duration if students else stop_or_duration - start + 1)
    if task.labels != label:
        return Check("context_domain", False, "The field must identify the requested domain quantity.")
    return _numeric_answers(task, (value,), "context_domain")


def _validate_linear_intersections(task: Task) -> Check | None:
    expression = r"[0-9x+\-*/().]+"
    prompt = task.prompt
    pair = (re.fullmatch(rf"For y=({expression}) and y=({expression}), find the intersection (x|y)-coordinate\.", prompt)
            or re.fullmatch(rf"For y=({expression}) and y=({expression}), find (x)\.", prompt)
            or re.fullmatch(rf"Two lines y=({expression}) and y=({expression}) intersect; find (x and y)\.", prompt)
            or re.fullmatch(rf"For f\(x\)=({expression}) and g\(x\)=({expression}), find intersection (x and y)\.", prompt))
    system = re.fullmatch(r"If ([0-9xy+\-]+)=([0-9xy+\-]+) and ([0-9xy+\-]+)=([0-9xy+\-]+), "
                          r"find (x|y)\.", prompt)
    try:
        if pair:
            a, b = _affine(pair[1])
            c, d = _affine(pair[2])
            if a == c:
                return None
            x = (d-b)/(a-c)
            y = a*x+b
            requested = pair[3]
            labels = (("x", "y"),) if requested == "x and y" else (
                ((f"{requested}-coordinate",),) if "coordinate" in prompt else ((requested,),))
            values = (x, y) if requested == "x and y" else (x if requested == "x" else y,)
        elif system:
            lhs1, rhs1, lhs2, rhs2 = (_linear_pair(item) for item in system.groups()[:4])
            a, b, c = lhs1[0]-rhs1[0], lhs1[1]-rhs1[1], rhs1[2]-lhs1[2]
            d, e, f = lhs2[0]-rhs2[0], lhs2[1]-rhs2[1], rhs2[2]-lhs2[2]
            determinant = a*e-b*d
            if not determinant:
                return None
            x, y = (c*e-b*f)/determinant, (a*f-c*d)/determinant
            labels, values = ((system[5],),), (x if system[5] == "x" else y,)
        else:
            return None
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None
    if task.labels not in labels:
        return Check("linear_intersection", False, "The fields must identify the requested coordinates.")
    return _numeric_answers(task, values, "linear_intersection")


def _validate_sequence_and_inverse(task: Task) -> Check | None:
    prompt = task.prompt
    formula = r"[0-9x.\s+*/()\-]+"
    arithmetic = re.fullmatch(r"Arithmetic sequence starts (-?\d+) with difference (-?\d+)\. Find term (\d+)\.", prompt)
    geometric = re.fullmatch(r"Geometric sequence starts (-?\d+) with ratio (-?\d+)\. Find term (\d+)\.", prompt)
    explicit = re.fullmatch(r"A sequence starts at (-?\d+) and gains (\d+) per step\. "
                            r"Find term (\d+), counting first term as (-?\d+)\.", prompt)
    continued = re.fullmatch(r"A sequence begins (-?\d+), (-?\d+), (-?\d+) and continues with the same difference\. "
                             r"Find its fourth term\.", prompt)
    design = re.fullmatch(r"A design starts with (\d+) tiles at stage 1 and adds (\d+) per stage\. Count at stage (\d+)\.", prompt)
    next_term = re.fullmatch(r"The sequence continues with the same difference\. Find the next term: (-?\d+), (-?\d+), (-?\d+), (-?\d+), __\.", prompt)
    inverse = re.fullmatch(rf"For f\(x\)=({formula}), find (?:f )?inverse at (-?\d+)\.", prompt)
    square = re.fullmatch(r"For f\(x\)=x\^2 restricted to x>=0, find inverse at (\d+)\.", prompt)
    relation = (re.fullmatch(r"Relation \{((?:\(-?\d+,-?\d+\),)*\(-?\d+,-?\d+\))\}: "
                            r"is it a function\? Answer yes or no\.", prompt)
                or re.fullmatch(r"Is \{((?:\(-?\d+,-?\d+\),)*\(-?\d+,-?\d+\))\} a function\? Enter yes or no\.", prompt))
    try:
        if arithmetic or geometric or explicit:
            match = arithmetic or geometric or explicit
            assert match is not None
            start, step, term = map(int, match.groups()[:3])
            if not 1 <= term <= 100 or (explicit and start != int(explicit[4])):
                return None
            if geometric:
                value = _exact_expression(f"({start})*({step})^({term-1})")
            else:
                value = Fraction(start + step*(term-1))
            label, family = (f"term_{term}",), "sequence_term"
        elif continued:
            a, b, c = map(int, continued.groups())
            if b-a != c-b:
                return None
            label, family, value = ("fourth_term",), "sequence_term", Fraction(c + (c-b))
        elif design:
            start, step, stage = map(int, design.groups())
            if not 1 <= stage <= 100:
                return None
            label, family, value = ("tiles",), "sequence_term", Fraction(start + step*(stage-1))
        elif next_term:
            terms = tuple(map(int, next_term.groups()))
            difference = terms[1] - terms[0]
            if any(b-a != difference for a, b in zip(terms, terms[1:])):
                return None
            label, family, value = ("term",), "sequence_term", Fraction(terms[-1] + difference)
        elif inverse:
            coefficient, constant = _affine(inverse[1])
            if not coefficient:
                return None
            label, family, value = ("inverse_value",), "inverse_function", (Fraction(inverse[2])-constant)/coefficient
        elif square:
            value = Fraction(_perfect_root(int(square[1]), 2))
            label, family = ("inverse_value",), "inverse_function"
        elif relation:
            pairs = [(int(x), int(y)) for x, y in re.findall(r"\((-?\d+),(-?\d+)\)", relation[1])]
            outputs: dict[int, int] = {}
            for x, y in pairs:
                if x in outputs and outputs[x] != y:
                    expected = "no"
                    break
                outputs[x] = y
            else:
                expected = "yes"
            relation_label = ("is_function",) if prompt.startswith("Relation ") else ("yes or no",)
            if task.labels != relation_label:
                return Check("relation_function", False, "The field must identify whether the relation is a function.")
            actual = task.answers[0].strip().lower()
            return Check("relation_function", actual == expected,
                         f"The independently examined relation gives {expected}; authored {actual}.")
        else:
            return None
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None
    if task.labels != label:
        return Check(family, False, "The field must identify the requested term or inverse value.")
    return _numeric_answers(task, (value,), family)


def _validate_bar_counts(task: Task) -> Check | None:
    prompt = re.fullmatch(r"Build a bar graph from these counts: (.+)\.", task.prompt)
    if not prompt:
        return None
    labels: list[str] = []
    counts: list[int] = []
    for part in prompt[1].split(", "):
        pair = re.fullmatch(r"([A-Za-z0-9 ]+)=(\d+)", part)
        if not pair:
            return None
        labels.append(pair[1])
        counts.append(int(pair[2]))
    if not labels or len(set(labels)) != len(labels) or len(labels) > 8:
        return None
    valid = (not task.histogram and task.labels == tuple(labels) and task.heights == tuple(counts)
             and task.maximum >= max(counts))
    return Check("category_bars", valid, f"Prompt gives labels {labels} and counts {counts}.")


def _validate_category_questions(task: Task) -> Check | None:
    prompt = task.prompt
    entry = re.fullmatch(rf"Category counts are ({_LIST})\. Find the total and the category difference\.", prompt)
    selection = re.fullmatch(rf"(?:A garden club counts flowers in four colors\. )?Category counts are ({_LIST})\. Select true statements about category counts\.", prompt)
    match = entry or selection
    if not match:
        return None
    try:
        values = _numbers(match[1])
        if len(values) > 40 or any(value < 0 or value.denominator != 1 for value in values):
            return None
        if prompt.startswith("A garden club counts flowers in four colors.") and len(values) != 4:
            return None
        if entry:
            if task.labels != ("sum of category counts", "largest minus smallest count"):
                return Check("category_summary", False, "The fields must request the total and range.")
            return _numeric_answers(task, (sum(values, Fraction()), max(values) - min(values)), "category_summary")
        expected: set[int] = set()
        for index, card in enumerate(task.cards):
            total = re.fullmatch(r"The total is (\d+)", card)
            largest = re.fullmatch(r"The largest category has (\d+)", card)
            more = re.fullmatch(r"(\d+) is two more than (\d+)", card)
            greater = re.fullmatch(r"(\d+) is greater than (\d+)", card)
            if total:
                truth = sum(values, Fraction()) == int(total[1])
            elif largest:
                truth = max(values) == int(largest[1])
            elif more:
                truth = int(more[1]) == int(more[2]) + 2
            elif greater:
                truth = int(greater[1]) > int(greater[2])
            else:
                return None
            if truth:
                expected.add(index)
        return Check("category_selection", len(task.answer) == len(expected) and set(task.answer) == expected,
                     f"Independent evaluation selects card indices {sorted(expected)}.")
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _validate_coin_selection(task: Task) -> Check | None:
    if task.prompt != "A fair coin is flipped twice independently. Which claims are true?":
        return None
    counts = Counter(first + second for first in (0, 1) for second in (0, 1))
    truths: list[bool] = []
    for card in task.cards:
        probability = re.fullmatch(rf"(Exactly one head|Two heads|At least one head) has probability ({_NUMBER})", card)
        if probability:
            try:
                stated = _fraction(probability[2])
            except (ValueError, ZeroDivisionError, OverflowError):
                return None
            favorable = counts[1] if probability[1] == "Exactly one head" else counts[2] if probability[1] == "Two heads" else counts[1] + counts[2]
            truths.append(stated == Fraction(favorable, 4))
        elif card == "Zero, one and two heads are equally likely":
            truths.append(counts[0] == counts[1] == counts[2])
        else:
            return None
    expected = {index for index, truth in enumerate(truths) if truth}
    return Check("compound_probability_selection", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"Independent evaluation selects card indices {sorted(expected)}.")


def _validate_place_value_strategy_selection(task: Task) -> Check | None:
    if task.prompt not in ("Select explanations that justify the strategy.",
                           "Choose true statements about regrouping."):
        return None
    expected: set[int] = set()
    for index, card in enumerate(task.cards):
        regroup = re.fullmatch(r"(\d+) ones equal (\d+) tens?", card)
        hundred = re.fullmatch(r"A hundred is (\d+) tens", card)
        change = re.fullmatch(r"(\d+)\+(\d+): change (\d+) to (\d+)", card)
        subtraction = re.fullmatch(r"(\d+)-(\d+): subtract (\d+), then (\d+)", card)
        addition = re.fullmatch(r"(\d+)\+(\d+): add tens, then ones", card)
        shift = re.fullmatch(r"(?:Adding|Subtracting) (\d+) changes (?:the ones place|ones)", card)
        if regroup:
            truth = int(regroup[1]) == 10 * int(regroup[2])
        elif hundred:
            truth = 100 == 10 * int(hundred[1])
        elif change:
            left, right, old, new = map(int, change.groups())
            if old not in (left, right):
                return None
            truth = old == new
        elif subtraction:
            _, subtrahend, first, second = map(int, subtraction.groups())
            truth = subtrahend == first + second
        elif addition or card == "Changing addend order keeps a sum":
            truth = True
        elif shift:
            truth = int(shift[1]) % 10 != 0
        else:
            return None
        if truth:
            expected.add(index)
    return Check("place_value_strategy_selection", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"Independent evaluation selects card indices {sorted(expected)}.")


def _validate_make_ten_story(task: Task) -> Check | None:
    match = re.fullmatch(
        r"A party needs 10 lanterns and has (\d+)\. How many more lanterns are needed\?", task.prompt)
    if not match:
        return None
    known = int(match[1])
    if not 1 <= known <= 9:
        return None
    if task.labels != ("lanterns",):
        return Check("make_ten_story", False, "The field must request the number of lanterns.")
    return _numeric_answers(task, (Fraction(10 - known),), "make_ten_story")


def _validate_two_step_scaffold(task: Task) -> Check | None:
    bus = re.fullmatch(
        r"There are (\d+) children on a bus\. (\d+) get off, then (\d+) get on\. How many children are on the bus now\?",
        task.prompt)
    if bus:
        start, leaving, joining = map(int, bus.groups())
        if not 0 <= leaving <= start <= 100 or start - leaving + joining > 100:
            return None
        if task.labels != ("children",) or task.answer_formats != ("numeral",):
            return Check("two_step_bus", False, "The field must request the number of children as a numeral.")
        return _numeric_answers(task, (Fraction(start - leaving + joining),), "two_step_bus")
    match = re.fullmatch(
        r"A museum has (\d+) shells, finds (\d+) more, then lends (\d+)\. Find the count after each change\.",
        task.prompt)
    if not match:
        return None
    start, found, lent = map(int, match.groups())
    after_finding = start + found
    if after_finding > 100 or lent > after_finding:
        return None
    if task.labels != ("after finding", "after lending"):
        return Check("two_step_scaffold", False, "The fields must request both intermediate and final counts.")
    return _numeric_answers(task, (Fraction(after_finding), Fraction(after_finding - lent)), "two_step_scaffold")


def _validate_subtraction_as_addition(task: Task) -> Check | None:
    prompts = {"Use addition to find each subtraction result.", "Find each difference using its related addition.",
               "Connect each subtraction to a missing addend."}
    if task.prompt in prompts:
        results: list[Fraction] = []
        for label in task.labels:
            match = re.fullmatch(r"(\d+) - (\d+): (\d+) \+ __ = (\d+)", label)
            if not match:
                return None
            whole, part, addend, total = map(int, match.groups())
            if part != addend or whole != total or not 0 <= part <= whole <= 20:
                return None
            results.append(Fraction(whole - part))
        return _numeric_answers(task, tuple(results), "subtraction_as_addition")
    story = re.fullmatch(
        r"A library had (\d+) books and (\d+) remain on the shelf\. How many books were borrowed\? "
        r"Use (\d+) \+ __ = (\d+)\.", task.prompt)
    if story:
        whole, remaining, addend, total = map(int, story.groups())
        if remaining != addend or whole != total or not 0 <= remaining <= whole <= 20:
            return None
        if task.labels != ("borrowed books",):
            return Check("subtraction_as_addition", False, "The field must request the borrowed books.")
        return _numeric_answers(task, (Fraction(whole - remaining),), "subtraction_as_addition")
    return None


def _validate_place_value_trades(task: Task) -> Check | None:
    prompts = {"Complete the ten-and-hundred trades.", "Complete the hundred-unit trades.",
               "Complete the place-value trades."}
    if task.prompt in prompts:
        results: list[Fraction] = []
        units = {"ones": 1, "ten": 10, "tens": 10, "hundred": 100, "hundreds": 100}
        for label in task.labels:
            match = re.fullmatch(r"(\d+|__) (ones|tens?|hundreds?) = (\d+|__) (ones|tens?|hundreds?)", label)
            if not match or (match[1] == "__") == (match[3] == "__"):
                return None
            known = int(match[3] if match[1] == "__" else match[1])
            known_unit = units[match[4] if match[1] == "__" else match[2]]
            target_unit = units[match[2] if match[1] == "__" else match[4]]
            result = Fraction(known * known_unit, target_unit)
            if known > 1000 or result.denominator != 1 or result > 1000:
                return None
            results.append(result)
        return _numeric_answers(task, tuple(results), "place_value_trades")
    gardener = re.fullmatch(
        r"A gardener packs (\d+) seeds into one full ten and extra ones\. How many extra ones are there\?",
        task.prompt)
    if gardener:
        total = int(gardener[1])
        if not 11 <= total <= 19:
            return None
        if task.labels != ("extra ones",):
            return Check("teen_extra_ones", False, "The field must request the extra ones.")
        return _numeric_answers(task, (Fraction(total - 10),), "teen_extra_ones")
    shop = re.fullmatch(
        r"A shop packs (\d+) bags of (\d+) seeds into one bundle\. How many seeds are in the bundle\?",
        task.prompt)
    if shop:
        bags, per_bag = map(int, shop.groups())
        if not 1 <= bags <= 10 or not 1 <= per_bag <= 10:
            return None
        if task.labels != ("seeds",):
            return Check("bundled_tens_story", False, "The field must request the number of seeds.")
        return _numeric_answers(task, (Fraction(bags * per_bag),), "bundled_tens_story")
    return None


def _validate_row_equation(task: Task) -> Check | None:
    prompt = task.prompt
    displayed = prompt == "Use the array to write an addition equation with one addend for each row."
    story = re.fullmatch(
        r"(?:Tony plants (\d+) rows with (\d+) seeds in each row|"
        r"A tray has (\d+) row with (\d+) shells in each row)\. "
        r"Write an addition equation with one addend for each row\.", prompt)
    if not displayed and not story:
        return None
    if task.kind != "entry" or len(task.row_equation) != 2 or task.labels != ("row equation",):
        return Check("row_equation", False, "The task must request one equation for a stated array.")
    rows, columns = task.row_equation
    if story:
        given = story.groups()
        given_rows, given_columns = ((int(given[0]), int(given[1])) if given[0] is not None
                                    else (int(given[2]), int(given[3])))
        if (given_rows, given_columns) != (rows, columns) or task.show_array:
            return Check("row_equation", False, "The story and its assessed rows must match.")
    elif not task.show_array:
        return Check("row_equation", False, "The array must be displayed.")
    if len(task.answers) != 1:
        return Check("row_equation", False, "One equation is required.")
    match = re.fullmatch(r"\s*(\d+(?:\s*\+\s*\d+)*)\s*=\s*(\d+)\s*", task.answers[0])
    if not match:
        return Check("row_equation", False, "The exemplar must be an addition equation.")
    addends = tuple(int(value) for value in re.findall(r"\d+", match[1]))
    valid = (1 <= rows <= 5 and 1 <= columns <= 5 and addends == (columns,) * rows
             and int(match[2]) == sum(addends))
    return Check("row_equation", valid, "Each row contributes one equal addend and the total matches their sum.")


def _validate_length_difference_story(task: Task) -> Check | None:
    if task.prompt == "Measure strips A and B on the ruler. Enter both lengths and the difference between them.":
        if not task.ruler:
            return Check("ruler_lengths", False, "The ruler model is required.")
        unit, a, b = task.ruler
        if (unit not in ("cm", "inches") or not 1 <= a <= 12 or not 1 <= b <= 12
                or task.labels != (f"A ({unit})", f"B ({unit})", f"difference ({unit})")
                or task.answer_formats != ("numeral",) * 3):
            return Check("ruler_lengths", False, "The ruler and response fields must use matching whole units.")
        return _numeric_answers(task, (Fraction(a), Fraction(b), Fraction(abs(a-b))), "ruler_lengths")
    match = re.fullmatch(
        r"A ([a-z ]+) is (\d+) (cm|inches|feet|meters) long\. "
        r"A ([a-z ]+) is (\d+) (cm|inches|feet|meters) long\. "
        r"How many (cm|inches|feet|meters) longer is the ([a-z ]+)\?", task.prompt)
    if not match:
        return None
    first, first_length, first_unit, second, second_length, second_unit, unit, named = match.groups()
    long_length, short_length = int(first_length), int(second_length)
    if (first == second or named != first or first_unit != second_unit or first_unit != unit
            or not 0 < short_length < long_length <= 100):
        return None
    if task.labels != (unit,):
        return Check("length_difference_story", False, "The response field must identify the stated length unit.")
    return _numeric_answers(task, (Fraction(long_length - short_length),), "length_difference_story")


def _validate_counting_collections(task: Task) -> Check | None:
    labels = {
        "Count the dots in the rows. Write the number as a numeral.": "objects",
        "Each dot is a firefly in the clearing. Count them and write the number as a numeral.": "fireflies",
        "Count this different collection of dots. Write the number as a numeral.": "objects",
    }
    if task.prompt not in labels:
        return None
    collection = task.collection
    if (not collection or len(collection) > 5 or not 1 <= len(collection[0]) <= 8
            or any(len(row) != len(collection[0]) or not re.fullmatch(r"[x.]+", row)
                   for row in collection)):
        return None
    count = sum(row.count("x") for row in collection)
    if not 1 <= count <= (10 if labels[task.prompt] == "fireflies" else 20):
        return None
    if task.labels != (labels[task.prompt],) or task.answer_formats != ("numeral",):
        return Check("counting_collection", False, "The field must request the named objects as a numeral.")
    return _numeric_answers(task, (Fraction(count),), "counting_collection")


def _validate_final_count(task: Task) -> Check | None:
    prompt = task.prompt
    if prompt == "Each set was counted once. Write how many objects are in each set.":
        counts = []
        for label in task.labels:
            match = re.fullmatch(r"last count: (\d+)", label)
            if not match or not 1 <= int(match[1]) <= 20:
                return None
            counts.append(Fraction(int(match[1])))
        return _numeric_answers(task, tuple(counts), "final_count")
    match = re.fullmatch(
        r"A child counts every (shell|button) once and ends at (\d+)\. "
        r"(?:How many (shells|buttons) are in the set\?|"
        r"The shells are rearranged without adding or removing any\. How many shells are there now\?)", prompt)
    if not match or not 1 <= int(match[2]) <= 20:
        return None
    plural = {"shell": "shells", "button": "buttons"}[match[1]]
    if (match[3] is not None and match[3] != plural) or (match[3] is None and match[1] != "shell"):
        return None
    if task.labels != (plural,):
        return Check("final_count", False, "The response field must name the objects counted.")
    return _numeric_answers(task, (Fraction(int(match[2])),), "final_count")


def _validate_collection_numerals(task: Task) -> Check | None:
    if task.prompt == "Count the objects in each tray. Write the numerals.":
        counts = []
        for label in task.labels:
            if label == "empty tray":
                counts.append(0)
                continue
            match = re.fullmatch(r"\[([a-z]+)\](?: \[\1\]){0,19}", label)
            if match is None:
                return None
            counts.append(len(label.split()))
    else:
        match = re.fullmatch(
            r"Count the (seeds|shells) in this (?:garden|beach) tray: "
            r"((?:\[(?:seed|shell)\](?: |(?=\.)))+)\. Write the number as a numeral\.", task.prompt)
        if match is None:
            return None
        token = {"seeds": "[seed]", "shells": "[shell]"}[match[1]]
        items = match[2].split()
        if not 1 <= len(items) <= 20 or any(item != token for item in items):
            return None
        if task.labels != ("numeral",):
            return Check("collection_numerals", False, "The field must request a numeral.")
        counts = [len(items)]
    if task.answer_formats != ("numeral",) * len(counts):
        return Check("collection_numerals", False, "Each field must require whole-number numeral notation.")
    return _numeric_answers(task, tuple(Fraction(count) for count in counts), "collection_numerals")


def _validate_shape_positions(task: Task) -> Check | None:
    prompt = re.fullmatch(
        r"Shapes (?:on a shelf|in a parade), from (top to bottom|left to right|front to back): "
        r"([a-z]+), ([a-z]+), ([a-z]+)\. Select all true descriptions\.", task.prompt)
    if not prompt:
        return None
    axis, *shapes = prompt.groups()
    if len(set(shapes)) != 3 or not set(shapes) <= {"triangle", "circle", "square", "cube", "sphere", "cone"}:
        return None
    relations = {
        "top to bottom": ("above", "below"),
        "left to right": ("left of", "right of"),
        "front to back": ("in front of", "behind"),
    }
    expected: set[int] = set()
    for index, card in enumerate(task.cards):
        match = re.fullmatch(r"([a-z]+) (above|below|left of|right of|in front of|behind) ([a-z]+)", card)
        if not match or match[1] not in shapes or match[3] not in shapes or match[1] == match[3]:
            return None
        if match[2] not in relations[axis]:
            return None
        earlier = shapes.index(match[1]) < shapes.index(match[3])
        if earlier == (match[2] == relations[axis][0]):
            expected.add(index)
    return Check("shape_positions", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"The relative positions select card indices {sorted(expected)}.")


def _validate_shape_dimensions(task: Task) -> Check | None:
    dimensions = {
        "circle": "flat", "triangle": "flat", "square": "flat", "rectangle": "flat", "hexagon": "flat",
        "cube": "solid", "sphere": "solid", "cone": "solid", "cylinder": "solid",
    }
    if task.kind == "select" and task.prompt == "Select the correct descriptions of flat and solid shapes.":
        expected: set[int] = set()
        for index, card in enumerate(task.cards):
            match = re.fullmatch(r"A ([a-z]+) is (flat|solid)", card)
            if not match or match[1] not in dimensions:
                return None
            if dimensions[match[1]] == match[2]:
                expected.add(index)
        return Check("shape_dimension_statements", len(task.answer) == len(expected) and set(task.answer) == expected,
                     f"The correct shape descriptions are at indices {sorted(expected)}.")
    if task.kind != "entry":
        return None
    if task.prompt in ("Classify each shape. Type flat or solid.",
                       "For each new shape, type flat or solid."):
        if any(label not in dimensions for label in task.labels):
            return None
        expected_answers = tuple(dimensions[label] for label in task.labels)
    elif task.prompt == ("A museum display has a triangle drawn on a poster and a sphere-shaped ball. "
                         "Classify each shape. Type flat or solid."):
        if task.labels != ("triangle on the poster", "sphere-shaped ball"):
            return Check("shape_dimensions", False, "The fields must match the two shapes in the display.")
        expected_answers = ("flat", "solid")
    else:
        return None
    actual = tuple(answer.strip().lower() for answer in task.answers)
    return Check("shape_dimensions", actual == expected_answers,
                 f"The described shapes are classified as {expected_answers}.")


def _validate_shape_parts(task: Task) -> Check | None:
    parts = {
        "triangle": {"sides": 3, "corners": 3},
        "square": {"sides": 4, "corners": 4},
        "rectangle": {"sides": 4, "corners": 4},
        "hexagon": {"sides": 6, "corners": 6},
        "cube": {"square faces": 6, "corners": 8},
    }
    if task.kind == "entry" and task.prompt in ("Write the number of each shape part.",
                                                "Recall the number of each shape part."):
        expected = []
        for label in task.labels:
            match = re.fullmatch(r"([a-z]+) (sides|corners|square faces)", label)
            if not match or match[1] not in parts or match[2] not in parts[match[1]]:
                return None
            expected.append(Fraction(parts[match[1]][match[2]]))
        return _numeric_answers(task, tuple(expected), "shape_parts")
    if task.kind != "select":
        return None
    descriptions = task.prompt == "Select the correct descriptions of shape parts."
    comparisons = task.prompt == ("A display uses a triangle and a hexagon cutout. "
                                  "Select the true comparisons of their shapes.")
    if not (descriptions or comparisons):
        return None
    expected_indices: set[int] = set()
    for index, card in enumerate(task.cards):
        description = re.fullmatch(r"A ([a-z]+) has (\d+) (sides|corners|square faces)", card)
        comparison = re.fullmatch(r"A (triangle|hexagon) has (fewer|more) (sides|corners) than a (triangle|hexagon)", card)
        same = re.fullmatch(r"A (triangle|hexagon) and a (triangle|hexagon) have the same number of (sides|corners)", card)
        if descriptions and description:
            shape, count, part = description.groups()
            if shape not in parts or part not in parts[shape]:
                return None
            truth = parts[shape][part] == int(count)
        elif comparisons and comparison and {comparison[1], comparison[4]} == {"triangle", "hexagon"}:
            left, right = parts[comparison[1]][comparison[3]], parts[comparison[4]][comparison[3]]
            truth = left < right if comparison[2] == "fewer" else left > right
        elif comparisons and same and {same[1], same[2]} == {"triangle", "hexagon"}:
            truth = parts[same[1]][same[3]] == parts[same[2]][same[3]]
        elif comparisons and card == "Both shapes have straight sides":
            truth = True
        else:
            return None
        if truth:
            expected_indices.add(index)
    return Check("shape_part_selection", len(task.answer) == len(expected_indices) and set(task.answer) == expected_indices,
                 f"The correct comparisons or descriptions are at indices {sorted(expected_indices)}.")


def _validate_elementary_selection(task: Task) -> Check | None:
    prompt = task.prompt
    teen = prompt == "Choose true descriptions of teen numbers."
    clock = prompt in ("Select the clock statements that match.", "Select correct clock facts.")
    strategy = prompt == "Select strategies that preserve the total."
    if not (teen or clock or strategy):
        return None
    expected: set[int] = set()
    for index, card in enumerate(task.cards):
        if teen:
            match = re.fullmatch(r"(\d+) is (\d+) and (\d+) more", card)
            if not match:
                return None
            number, first, more = map(int, match.groups())
            if not 11 <= number <= 19:
                return None
            truth = number == first + more
        elif clock:
            match = re.fullmatch(r"At (\d{1,2}):(\d{2}) (?:the )?minute hand points to (\d{1,2})", card)
            if not match:
                return None
            hour, minute, position = map(int, match.groups())
            if not 1 <= hour <= 12 or minute >= 60 or minute % 5 or not 1 <= position <= 12:
                return None
            truth = position == (minute // 5 or 12)
        else:
            swap = re.fullmatch(r"Swap (\d+)\+(\d+) to (\d+)\+(\d+)", card)
            group = re.fullmatch(r"Group (\d+)\+(\d+)\+(\d+) as (\d+)\+(\d+)", card)
            change = re.fullmatch(r"Change (\d+)\+(\d+) into (\d+)\+(\d+)", card)
            if swap:
                a, b, c, d = map(int, swap.groups())
                truth = (c, d) == (b, a)
            elif group:
                a, b, c, d, e = map(int, group.groups())
                truth = (d, e) in {(a, b + c), (b + c, a), (a + b, c),
                                    (c, a + b), (a + c, b), (b, a + c)}
            elif change:
                a, b, c, d = map(int, change.groups())
                truth = a + b == c + d
            else:
                return None
        if truth:
            expected.add(index)
    return Check("elementary_selection", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"Independent evaluation selects card indices {sorted(expected)}.")


def _validate_ratio_total_selection(task: Task) -> Check | None:
    prompt = re.fullmatch(r"Which totals can be split into whole red and blue counters in the ratio (\d{1,40}):(\d{1,40})\? Select all that work\.", task.prompt)
    if not prompt:
        return None
    red, blue = map(int, prompt.groups())
    if not red or not blue:
        return None
    divisor = math.gcd(red, blue)
    group = (red + blue) // divisor
    expected: set[int] = set()
    for index, card in enumerate(task.cards):
        if not re.fullmatch(r"\d{1,40}", card):
            return None
        total = int(card)
        if total > 0 and total % group == 0:
            expected.add(index)
    return Check("ratio_total_selection", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"Whole counters require positive multiples of {group}; selected indices {sorted(expected)}.")


def _validate_point_selection(task: Task) -> Check | None:
    prompt = task.prompt
    linear = re.fullmatch(r"Which listed points satisfy y(<=|>=|<|>)([0-9x.\s+*/()\-]+)\? Select every valid point\.", prompt)
    region = re.fullmatch(rf"For x(<=|>=|<|>)({_NUMBER}) and y(<=|>=|<|>)({_NUMBER}), select the listed points in the feasible region\.", prompt)
    if not linear and not region:
        return None

    def compare(left: Fraction, operator: str, right: Fraction) -> bool:
        return {"<": left < right, "<=": left <= right, ">": left > right, ">=": left >= right}[operator]

    try:
        linear_rule: tuple[Fraction, Fraction] | None = None
        limits: tuple[Fraction, Fraction] | None = None
        if linear:
            linear_rule = _affine(linear[2])
        elif region:
            limits = _fraction(region[2]), _fraction(region[4])
        expected: set[int] = set()
        for index, card in enumerate(task.cards):
            point = re.fullmatch(rf"\(({_NUMBER}),({_NUMBER})\)", card)
            if not point:
                return None
            x, y = _fraction(point[1]), _fraction(point[2])
            if linear:
                assert linear_rule is not None
                slope, intercept = linear_rule
                valid = compare(y, linear[1], slope * x + intercept)
            else:
                assert region is not None and limits is not None
                x_limit, y_limit = limits
                valid = compare(x, region[1], x_limit) and compare(y, region[3], y_limit)
            if valid:
                expected.add(index)
        if not expected:
            return None
        return Check("point_selection", len(task.answer) == len(expected) and set(task.answer) == expected,
                     f"Independent evaluation selects card indices {sorted(expected)}.")
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None


def _validate_point_pattern_selection(task: Task) -> Check | None:
    match = re.fullmatch(
        r"For (?:points|pairs) ((?:\(-?\d+,-?\d+\), )+\(-?\d+,-?\d+\)), select (?:all true statements|every supported description)\.",
        task.prompt)
    if not match:
        return None
    points = [(int(x), int(y)) for x, y in re.findall(r"\((-?\d+),(-?\d+)\)", match[1])]
    if len(points) < 3 or len(points) > 8 or any(points[i][0] >= points[i + 1][0] for i in range(len(points) - 1)):
        return None
    changes = [points[i + 1][1] - points[i][1] for i in range(len(points) - 1)]
    x0, y0 = points[0]
    dx, dy = points[1][0] - x0, points[1][1] - y0
    straight = all((y - y0) * dx == (x - x0) * dy for x, y in points)
    expected: set[int] = set()
    for index, card in enumerate(task.cards):
        stated_changes = re.fullmatch(r"Successive y-changes are (-?\d+(?:, -?\d+)+)", card)
        polynomial = re.fullmatch(r"The pattern can be described by y=([0-9x²+\-]+)", card)
        if stated_changes:
            truth = changes == [int(n) for n in stated_changes[1].split(", ")]
        elif polynomial:
            try:
                a, b, c = _quadratic(polynomial[1].replace("²", "^2"))
            except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
                return None
            truth = all(a * x * x + b * x + c == y for x, y in points)
        elif card == "The points all lie on one straight line":
            truth = straight
        elif card == "The output decreases throughout":
            truth = all(change < 0 for change in changes)
        elif card in ("Positive association", "Negative association"):
            if not (all(change > 0 for change in changes) or all(change < 0 for change in changes)):
                return None
            truth = all(change > 0 for change in changes) if card == "Positive association" else all(
                change < 0 for change in changes)
        elif card == "The increases in y are all equal":
            if not all(change > 0 for change in changes):
                return None
            truth = len(set(changes)) == 1
        elif card == "A curved rather than straight pattern":
            x_steps = [points[i + 1][0] - points[i][0] for i in range(len(points) - 1)]
            second = [changes[i + 1] - changes[i] for i in range(len(changes) - 1)]
            if len(set(x_steps)) != 1 or len(second) < 2:
                return None
            if not straight and len(set(second)) != 1:
                return None
            truth = not straight
        else:
            return None
        if truth:
            expected.add(index)
    return Check("point_pattern_selection", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"Independent evaluation selects card indices {sorted(expected)}.")


def _validate_scatter_interpretation(task: Task) -> Check | None:
    prompt = re.fullmatch(
        r"A study plots hours outdoors and plant height at ((?:\(\d+,\d+\), )+\(\d+,\d+\))\. Select every supported statement\.",
        task.prompt)
    if not prompt:
        return None
    points = [(int(x), int(y)) for x, y in re.findall(r"\((\d+),(\d+)\)", prompt[1])]
    if not 3 <= len(points) <= 8 or any(points[i][0] >= points[i + 1][0] for i in range(len(points) - 1)):
        return None
    expected: set[int] = set()
    for index, card in enumerate(task.cards):
        rising = re.fullmatch(r"The first (\d+) points rise as hours increase", card)
        residual = re.fullmatch(r"The point \((\d+),(\d+)\) lies (\d+) units below y=(\d+)x", card)
        if rising:
            count = int(rising[1])
            if not 2 <= count <= len(points):
                return None
            truth = all(points[i][1] < points[i + 1][1] for i in range(count - 1))
        elif residual:
            x, y, distance, slope = map(int, residual.groups())
            truth = (x, y) in points and distance > 0 and slope * x - y == distance
        elif card == "The plot alone proves outdoor hours caused the heights":
            truth = False
        elif card == "Every plant has the same height":
            truth = len({y for _, y in points}) == 1
        else:
            return None
        if truth:
            expected.add(index)
    return Check("scatter_interpretation", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"The given points and limits of observation support card indices {sorted(expected)}.")


def _validate_extrapolation_selection(task: Task) -> Check | None:
    prompt = re.fullmatch(
        r"A line fitted to plant heights over days (\d+)–(\d+) predicts a negative height at day (-?\d+)\. Which conclusions are reasonable\?",
        task.prompt)
    if not prompt:
        return None
    start, end, day = map(int, prompt.groups())
    if start >= end or min(abs(day - start), abs(day - end)) <= end - start or start <= day <= end:
        return None
    expected: set[int] = set()
    for index, card in enumerate(task.cards):
        universal = re.fullmatch(r"A good fit on days (\d+)–(\d+) proves the model works for every day", card)
        if card == "The model may be unsuitable far outside the observed range":
            truth = True
        elif card == "A negative predicted height is not physically meaningful here":
            truth = True
        elif universal:
            if tuple(map(int, universal.groups())) != (start, end):
                return None
            truth = False
        else:
            return None
        if truth:
            expected.add(index)
    return Check("extrapolation_selection", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"The outside-range negative prediction supports card indices {sorted(expected)}.")


def _validate_distribution_selection(task: Task) -> Check | None:
    prompt = re.fullmatch(rf"Select every accurate description of ({_LIST})\.", task.prompt)
    if not prompt:
        return None
    try:
        values = sorted(_numbers(prompt[1]))
        if not 2 <= len(values) <= 40:
            return None
        expected: set[int] = set()
        for index, card in enumerate(task.cards):
            median = re.fullmatch(rf"Median ({_NUMBER})", card)
            span = re.fullmatch(rf"Range ({_NUMBER})", card)
            symmetry = re.fullmatch(rf"Symmetric around ({_NUMBER})", card)
            distant = re.fullmatch(rf"A distant high value at ({_NUMBER})", card)
            if median:
                truth = _median(values) == _fraction(median[1])
            elif span:
                truth = values[-1] - values[0] == _fraction(span[1])
            elif symmetry:
                center = _fraction(symmetry[1])
                truth = Counter(values) == Counter(2 * center - value for value in values)
            elif distant:
                if _fraction(distant[1]) in values:
                    return None
                truth = False
            else:
                return None
            if truth:
                expected.add(index)
        return Check("distribution_selection", len(task.answer) == len(expected) and set(task.answer) == expected,
                     f"Independent evaluation selects card indices {sorted(expected)}.")
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _validate_travel_time_selection(task: Task) -> Check | None:
    prompt = re.fullmatch(rf"Travel times in minutes are ({_LIST})\. Select every supported statement\.", task.prompt)
    if not prompt:
        return None
    try:
        values = _numbers(prompt[1])
        if not 2 <= len(values) <= 40 or min(values) < 0:
            return None
        expected: set[int] = set()
        for index, card in enumerate(task.cards):
            cluster = re.fullmatch(rf"More than half of the times are between ({_NUMBER}) and ({_NUMBER}) minutes, inclusive", card)
            gap = re.fullmatch(rf"({_NUMBER}) minutes is at least ({_NUMBER}) minutes above every other time", card)
            all_equal = re.fullmatch(rf"All trips took exactly ({_NUMBER}) minutes", card)
            span = re.fullmatch(rf"The range is ({_NUMBER}) minutes", card)
            if cluster:
                low, high = map(_fraction, cluster.groups())
                if low > high:
                    return None
                truth = sum(low <= value <= high for value in values) * 2 > len(values)
            elif gap:
                value, threshold = map(_fraction, gap.groups())
                if threshold <= 0:
                    return None
                others = list(values)
                if value not in others:
                    truth = False
                else:
                    others.remove(value)
                    truth = all(value - other >= threshold for other in others)
            elif all_equal:
                truth = all(value == _fraction(all_equal[1]) for value in values)
            elif span:
                truth = max(values) - min(values) == _fraction(span[1])
            else:
                return None
            if truth:
                expected.add(index)
        return Check("travel_time_selection", len(task.answer) == len(expected) and set(task.answer) == expected,
                     f"The data support card indices {sorted(expected)}.")
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _validate_fair_coin_model_selection(task: Task) -> Check | None:
    prompt = re.fullmatch(
        r"A fair-coin model predicts (\d+) heads in (\d+) tosses, but (\d+) heads occur\. Which conclusions are justified\?",
        task.prompt)
    if not prompt:
        return None
    predicted, tosses, observed = map(int, prompt.groups())
    if not (1 <= tosses <= 10000 and predicted * 2 == tosses and 0 <= observed <= tosses):
        return None
    expected: set[int] = set()
    for index, card in enumerate(task.cards):
        proportion = re.fullmatch(rf"The model predicts a proportion of ({_NUMBER})", card)
        if card == "Random variation could produce this difference":
            truth = True
        elif card == "This single result proves the coin is biased":
            truth = False
        elif proportion:
            try:
                truth = _fraction(proportion[1]) == Fraction(predicted, tosses)
            except (ValueError, ZeroDivisionError, OverflowError):
                return None
        else:
            return None
        if truth:
            expected.add(index)
    return Check("fair_coin_model_selection", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"Independent evaluation selects card indices {sorted(expected)}.")


def _validate_separated_high_value(task: Task) -> Check | None:
    summary = re.fullmatch(
        rf"For ({_LIST}) centimeters, enter the median, range, and highest value that is at least ({_NUMBER}) centimeters above the next lower value\.",
        task.prompt)
    waiting = re.fullmatch(
        rf"Waiting times are ({_LIST}) minutes\. What is the highest time that is at least ({_NUMBER}) minutes above the next lower time\?",
        task.prompt)
    match = summary or waiting
    if not match:
        return None
    try:
        values = sorted(_numbers(match[1]))
        threshold = _fraction(match[2])
        distinct = sorted(set(values))
        if (len(values) > 40 or len(distinct) < 2 or threshold <= 0
                or distinct[-1] - distinct[-2] < threshold or values[0] < 0):
            return None
        if summary:
            labels = ("median (cm)", "range (cm)", "distant high value (cm)")
            expected = (_median(values), values[-1] - values[0], values[-1])
        else:
            labels, expected = ("minutes",), (values[-1],)
        if task.labels != labels:
            return Check("separated_high_value", False, "The fields must request the specified distribution measures.")
        return _numeric_answers(task, expected, "separated_high_value")
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _validate_measurement_description(task: Task) -> Check | None:
    unit = re.fullmatch(r"A ruler measures pencil length in (centimeters|millimeters|meters)\. Enter the unit as one word\.",
                        task.prompt)
    instrument = re.fullmatch(r"Which instrument measures elapsed time: a stopwatch or a ruler\? Enter one word\.",
                              task.prompt)
    mass = re.fullmatch(r"A scale records each backpack in (kilograms|grams)\. Which attribute is being measured\? Enter one word\.",
                        task.prompt)
    temperature = re.fullmatch(
        r"Thermometer readings in degrees (Celsius|Fahrenheit) are collected daily\. Which attribute is recorded\? Enter one word\.",
        task.prompt)
    if unit:
        label, expected = "unit", unit[1]
    elif instrument:
        label, expected = "instrument", "stopwatch"
    elif mass:
        label, expected = "attribute", "mass"
    elif temperature:
        label, expected = "attribute", "temperature"
    else:
        return None
    if task.labels != (label,):
        return Check("measurement_description", False, "The field must request the specified unit, instrument, or attribute.")
    actual = task.answers[0].strip().lower()
    return Check("measurement_description", actual == expected,
                 f"The measurement description gives {expected}; authored {actual}.")


def _validate_comparison_attributes(task: Task) -> Check | None:
    if task.prompt != "Name the measurable attribute in each comparison.":
        return None
    expected: list[str] = []
    for label in task.labels:
        match = re.fullmatch(r"which is (heavier|longer): ([a-z ]+) or ([a-z ]+)", label)
        if not match:
            return None
        expected.append("weight" if match[1] == "heavier" else "length")
    actual = [answer.strip().lower() for answer in task.answers]
    return Check("comparison_attributes", actual == expected,
                 f"The comparisons describe {expected}; authored {actual}.")


def _validate_product_properties(task: Task) -> Check | None:
    parity = re.fullmatch(
        r"Is the claim “the product of two (odd|even) numbers is always (odd|even)” true\? Enter yes or no\.",
        task.prompt)
    commute = re.fullmatch(r"Does switching the factor order change the product\? Enter yes or no\.", task.prompt)
    if parity:
        factor_parity = 1 if parity[1] == "odd" else 0
        claimed_parity = 1 if parity[2] == "odd" else 0
        expected = "yes" if (factor_parity * factor_parity) % 2 == claimed_parity else "no"
    elif commute:
        expected = "no"
    else:
        return None
    if task.labels != ("answer",):
        return Check("product_properties", False, "The field must request yes or no.")
    actual = task.answers[0].strip().lower()
    return Check("product_properties", actual == expected,
                 f"The product property gives {expected}; authored {actual}.")


def _validate_correlation_description(task: Task) -> Check | None:
    classified = re.fullmatch(
        rf"For this exercise, \|r\| >= 0\.8 is strong, 0 < \|r\| <= 0\.2 is weak, and other nonzero magnitudes are moderate\. Given r=({_NUMBER}), enter direction then strength\.",
        task.prompt)
    zero = re.fullmatch(rf"Given r=({_NUMBER}), describe the linear association\.", task.prompt)
    match = classified or zero
    if not match:
        return None
    try:
        coefficient = _fraction(match[1])
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    if not -1 <= coefficient <= 1:
        return None
    if zero:
        if coefficient != 0:
            return None
        label, expected = "linear_association", "no linear association"
    else:
        if coefficient == 0:
            return None
        magnitude = abs(coefficient)
        direction = "positive" if coefficient > 0 else "negative"
        strength = "strong" if magnitude >= Fraction(4, 5) else "weak" if magnitude <= Fraction(1, 5) else "moderate"
        label, expected = "description", f"{direction} {strength}"
    if task.labels != (label,):
        return Check("correlation_description", False, "The field must request the specified description.")
    actual = " ".join(task.answers[0].strip().lower().split())
    return Check("correlation_description", actual == expected,
                 f"The stated convention gives {expected}; authored {actual}.")


def _validate_residual_pattern(task: Task) -> Check | None:
    prompt = re.fullmatch(
        rf"Residuals at equally spaced x-values are ({_LIST})\. Do they decrease and then increase, forming a U-shape\? Enter yes or no\.",
        task.prompt)
    if not prompt:
        return None
    try:
        values = _numbers(prompt[1])
        if not 3 <= len(values) <= 40 or any(a == b for a, b in zip(values, values[1:])):
            return None
        valley = values.index(min(values))
        u_shape = (0 < valley < len(values) - 1
                   and all(values[i] > values[i + 1] for i in range(valley))
                   and all(values[i] < values[i + 1] for i in range(valley, len(values) - 1)))
        expected = "yes" if u_shape else "no"
        if task.labels != ("yes or no",):
            return Check("residual_pattern", False, "The field must request yes or no.")
        return Check("residual_pattern", task.answers[0].strip().lower() == expected,
                     f"Comparing successive residuals gives {expected}.")
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _validate_center_change(task: Task) -> Check | None:
    prompt = re.fullmatch(
        rf"The journey times ({_LIST}) change to ({_LIST})\. Which center changes less: mean or median\?",
        task.prompt)
    if not prompt:
        return None
    try:
        before, after = sorted(_numbers(prompt[1])), sorted(_numbers(prompt[2]))
        if not (2 <= len(before) <= 40 and len(before) == len(after) and min(before + after) >= 0):
            return None
        mean_change = abs(sum(after) / len(after) - sum(before) / len(before))
        median_change = abs(_median(after) - _median(before))
        if mean_change == median_change:
            return None
        expected = "mean" if mean_change < median_change else "median"
        if task.labels != ("center",):
            return Check("center_change", False, "The field must request the center.")
        return Check("center_change", task.answers[0].strip().lower() == expected,
                     f"Mean change {mean_change} and median change {median_change} identify {expected}.")
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _validate_sampling_example(task: Task) -> Check | None:
    school = re.fullmatch(
        r"A school has (\d+) chess club members and (\d+) other students\. Surveying only club members leaves how many students with no chance of selection\?",
        task.prompt)
    park = re.fullmatch(
        r"A park has (\d+) morning visitors and (\d+) evening visitors\. A survey selects only morning visitors\. How many evening visitors have no chance of selection\?",
        task.prompt)
    random_sample = re.fullmatch(
        rf"Population values are ({_LIST})\. One value is selected uniformly at random\. Can its sample mean differ from the population mean\? Enter yes or no\.",
        task.prompt)
    convenience = re.fullmatch(
        rf"Population values are ({_LIST})\. A convenience sample contains only ({_NUMBER})\. Does the sample mean equal the population mean\? Enter yes or no\.",
        task.prompt)
    if school or park:
        match = school or park
        assert match is not None
        included, excluded = map(int, match.groups())
        if included <= 0 or excluded <= 0:
            return None
        label = "excluded students" if school else "excluded visitors"
        if task.labels != (label,):
            return Check("sampling_example", False, "The field must request the excluded count.")
        return _numeric_answers(task, (Fraction(excluded),), "sampling_example")
    if not random_sample and not convenience:
        return None
    try:
        match = random_sample or convenience
        assert match is not None
        values = _numbers(match[1])
        if not 2 <= len(values) <= 40:
            return None
        population_mean = sum(values) / len(values)
        if random_sample:
            answer = any(value != population_mean for value in values)
        else:
            sample = _fraction(match[2])
            if sample not in values:
                return None
            answer = sample == population_mean
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    if task.labels != ("yes or no",):
        return Check("sampling_example", False, "The field must request yes or no.")
    expected = "yes" if answer else "no"
    return Check("sampling_example", task.answers[0].strip().lower() == expected,
                 f"The population mean is {population_mean}; the derived answer is {expected}.")


def _validate_statistical_question(task: Task) -> Check | None:
    varying = re.fullmatch(
        r"A question asks for the (heights of trees in a park|weekly practice minutes of players on a team)\. "
        r"Assume their (heights|times) can vary across the (trees|players)\. "
        r"Is this a statistical question\? Enter yes or no\.", task.prompt)
    fixed = re.fullmatch(
        r"A question asks for the (wheel count of one bicycle at one time|reading of one thermometer right now)\. "
        r"It asks for one fixed observation\. Is this a statistical question\? Enter yes or no\.", task.prompt)
    if varying:
        combinations = {("heights of trees in a park", "heights", "trees"),
                        ("weekly practice minutes of players on a team", "times", "players")}
        if varying.groups() not in combinations:
            return None
        expected = "yes"
    elif fixed:
        expected = "no"
    else:
        return None
    if task.labels != ("yes or no",):
        return Check("statistical_question", False, "The field must request yes or no.")
    return Check("statistical_question", task.answers[0].strip().lower() == expected,
                 "A question expecting variable observations across a group is statistical; one fixed observation is not.")


def _validate_causal_examples(task: Task) -> Check | None:
    association = re.fullmatch(
        r"([A-Z][a-z ]+) and ([a-z ]+) rise in summer\. Does this alone prove ([a-z ]+) cause ([a-z ]+)\? Answer yes or no\.",
        task.prompt)
    experiment = re.fullmatch(
        r"In a randomized experiment, (\d+) of (\d+) assigned to treatment and (\d+) of (\d+) assigned to control improve\. Is the observed treatment improvement rate higher\? Answer yes or no\.",
        task.prompt)
    model = re.fullmatch(
        r"The only causal links in a model are: ([a-z ]+) causes ([a-z ]+) and ([a-z ]+) causes ([a-z ]+)\. Is ([a-z ]+) a common cause of both outcomes\? Enter yes or no\.",
        task.prompt)
    if association:
        first, second, claimed_cause, claimed_effect = association.groups()
        if first.lower() != claimed_cause or second != claimed_effect or first.lower() == second:
            return None
        expected, label = "no", "proves_cause"
    elif experiment:
        treated, treatment_total, controls, control_total = map(int, experiment.groups())
        if not (0 <= treated <= treatment_total and 0 <= controls <= control_total
                and treatment_total > 0 and control_total > 0):
            return None
        expected = "yes" if Fraction(treated, treatment_total) > Fraction(controls, control_total) else "no"
        label = "higher_rate"
    elif model:
        cause1, outcome1, cause2, outcome2, candidate = model.groups()
        if outcome1 == outcome2 or cause1 in (outcome1, outcome2) or cause2 in (outcome1, outcome2):
            return None
        expected = "yes" if candidate == cause1 == cause2 else "no"
        label = "common_cause"
    else:
        return None
    if task.labels != (label,):
        return Check("causal_examples", False, "The field must request the specified causal or rate conclusion.")
    return Check("causal_examples", task.answers[0].strip().lower() == expected,
                 f"The observed association, group rates, or stated causal links imply {expected}.")


def _validate_model_reasoning(task: Task) -> Check | None:
    model = re.fullmatch(
        r"At least (\d+) successive nonzero values are multiplied by (\d+) at each equal step; choose linear or exponential model\.",
        task.prompt)
    causation = re.fullmatch(
        rf"Two variables have r=({_NUMBER}) from observational records\. Does r alone establish causation\? Answer yes or no\.",
        task.prompt)
    if model:
        count, ratio = map(int, model.groups())
        if count < 3 or not 1 < ratio <= 100:
            return None
        # A nonzero geometric sequence with ratio other than one has unequal successive differences.
        first, second, third = 1, ratio, ratio * ratio
        if second - first == third - second:
            return None
        label, expected = "model_type", "exponential"
    elif causation:
        try:
            if not -1 <= _fraction(causation[1]) <= 1:
                return None
        except (ValueError, ZeroDivisionError, OverflowError):
            return None
        label, expected = "establishes_causation", "no"
    else:
        return None
    if task.labels != (label,):
        return Check("model_reasoning", False, "The field must request the specified model or conclusion.")
    actual = task.answers[0].strip().lower()
    return Check("model_reasoning", actual == expected,
                 f"The model or inference gives {expected}; authored {actual}.")


def _validate_fraction_whole_comparison(task: Task) -> Check | None:
    match = re.fullmatch(
        r"Could one (half|third|quarter|fifth|tenth) of a small brownie be smaller than one (half|third|quarter|fifth|tenth) of a large brownie\? Enter yes or no\.",
        task.prompt)
    if not match or match[1] != match[2]:
        return None
    denominator = {"half": 2, "third": 3, "quarter": 4, "fifth": 5, "tenth": 10}[match[1]]
    smaller, larger = Fraction(1, denominator), Fraction(2, denominator)
    expected = "yes" if smaller < larger else "no"
    if task.labels != ("answer",):
        return Check("fraction_whole_comparison", False, "The field must request yes or no.")
    actual = task.answers[0].strip().lower()
    return Check("fraction_whole_comparison", actual == expected,
                 f"The same positive fraction preserves the ordering of whole sizes; authored {actual}.")


def _validate_shared_function_output(task: Task) -> Check | None:
    if task.prompt != ("Each student has one assigned locker; can two students share the same locker output "
                       "in a function? Enter yes or no."):
        return None
    relation = ((1, 1), (2, 1))
    inputs = {x for x, _ in relation}
    outputs = {y for _, y in relation}
    expected = "yes" if len(inputs) == len(relation) and len(outputs) < len(relation) else "no"
    if task.labels != ("yes or no",):
        return Check("shared_function_output", False, "The field must request yes or no.")
    actual = task.answers[0].strip().lower()
    return Check("shared_function_output", actual == expected,
                 f"Distinct inputs may share one output in a function; authored {actual}.")


def _validate_pythagorean_selection(task: Task) -> Check | None:
    prompt = re.fullmatch(r"A triangle has sides (\d+), (\d+) and (\d+)\. Select the correct conclusion\.", task.prompt)
    if not prompt:
        return None
    sides = sorted(map(int, prompt.groups()))
    a, b, c = sides
    if a <= 0 or a + b <= c:
        return None
    sum_squares, longest_square = a * a + b * b, c * c
    right = sum_squares == longest_square
    expected: set[int] = set()
    for index, card in enumerate(task.cards):
        difference = re.fullmatch(r"It is not right because (\d+) differs from (\d+)", card)
        inequality = re.fullmatch(r"It is right because (\d+)\+(\d+) exceeds (\d+)", card)
        if card == "The converse proves it is right":
            truth = right
        elif difference:
            truth = (sorted(map(int, difference.groups())) == sorted((sum_squares, longest_square))
                     and not right)
        elif inequality:
            if sorted(map(int, inequality.groups())) != sides:
                return None
            # The triangle inequality alone does not establish a right angle.
            truth = False
        else:
            return None
        if truth:
            expected.add(index)
    return Check("pythagorean_selection", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"Independent evaluation selects card indices {sorted(expected)}.")


def _validate_measurement_benchmarks(task: Task) -> Check | None:
    benchmarks = re.fullmatch(r"Use these benchmark ranges: (.+)\. Select estimates within their range\.", task.prompt)
    preferred = re.fullmatch(
        r"For this activity, use centimeters for lengths up to (\d+) cm and meters for longer lengths\. Select each matching unit\.",
        task.prompt)
    if not benchmarks and not preferred:
        return None
    expected: set[int] = set()
    if benchmarks:
        conversion = {"cm": Fraction(1), "m": Fraction(100)}
        ranges: dict[str, tuple[Fraction, Fraction]] = {}
        for item in benchmarks[1].split(", "):
            part = re.fullmatch(r"([a-z]+) (\d+)-(\d+) (cm|m)", item)
            if not part or part[1] in ranges:
                return None
            lower, upper = int(part[2]), int(part[3])
            if lower <= 0 or lower > upper:
                return None
            ranges[part[1]] = (lower * conversion[part[4]], upper * conversion[part[4]])
        for index, card in enumerate(task.cards):
            estimate = re.fullmatch(r"([A-Za-z]+) about (\d+) (cm|m)", card)
            if not estimate or estimate[1].lower() not in ranges:
                return None
            value = int(estimate[2]) * conversion[estimate[3]]
            low, high = ranges[estimate[1].lower()]
            if low <= value <= high:
                expected.add(index)
    else:
        assert preferred is not None
        threshold = int(preferred[1])
        if threshold <= 0:
            return None
        for index, card in enumerate(task.cards):
            unit = re.fullmatch(r"[A-Za-z ]+ (\d+) cm: (centimeters|meters)", card)
            if not unit or int(unit[1]) <= 0:
                return None
            correct = "centimeters" if int(unit[1]) <= threshold else "meters"
            if unit[2] == correct:
                expected.add(index)
    return Check("measurement_benchmarks", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"The stated benchmark rules select card indices {sorted(expected)}.")


def _validate_measurable_features(task: Task) -> Check | None:
    if task.prompt == "Select features that describe the lunchbox's length, weight, or capacity.":
        attributes = {"length", "weight", "capacity"}
    elif task.prompt == "Select features that describe the ball's length or weight.":
        attributes = {"length", "weight"}
    else:
        return None
    classes = {"length": "length", "diameter": "length", "circumference": "length",
               "weight": "weight", "capacity": "capacity", "color only": "color",
               "favorite color": "preference"}
    if not all(card in classes for card in task.cards):
        return None
    expected = {index for index, card in enumerate(task.cards) if classes[card] in attributes}
    return Check("measurable_features", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"The specified attributes select card indices {sorted(expected)}.")


def _validate_expression_interpretation(task: Task) -> Check | None:
    quantity = re.fullmatch(r"Interpret (\d+) \* \((\d+) \+ (\d+)\): select the quantity being multiplied\.", task.prompt)
    division = re.fullmatch(r"Interpret \((\d+)\+(\d+)\)÷(\d+) without evaluating\. Select the matching description\.", task.prompt)
    if not quantity and not division:
        return None
    expected: set[int] = set()
    if quantity:
        target = ("sum", *sorted((int(quantity[2]), int(quantity[3]))))
    else:
        assert division is not None
        target = ("sum", *sorted((int(division[1]), int(division[2]))), "divided", int(division[3]))
        if target[-1] == 0:
            return None
    for index, card in enumerate(task.cards):
        simple = re.fullmatch(r"the (sum|product) of (\d+) and (\d+)", card)
        compound = re.fullmatch(r"the (sum|product) of (\d+) and (\d+) (divided|multiplied) by (\d+)", card)
        plus_division = re.fullmatch(r"(\d+) plus (\d+) divided by (\d+)", card)
        if simple and quantity:
            description: tuple[str | int, ...] = (simple[1], *sorted((int(simple[2]), int(simple[3]))))
        elif quantity and re.fullmatch(r"\d+", card):
            description = ("number", int(card))
        elif compound and division:
            description = (compound[1], *sorted((int(compound[2]), int(compound[3]))), compound[4], int(compound[5]))
        elif plus_division and division and int(plus_division[3]) != 0:
            description = ("sum_of_number_and_quotient", *map(int, plus_division.groups()))
        else:
            return None
        if description == target:
            expected.add(index)
    return Check("expression_interpretation", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"Matching the unevaluated operation structure selects card indices {sorted(expected)}.")


def _validate_tool_span_selection(task: Task) -> Check | None:
    if task.prompt != "Select each tool long enough to span the stated length in one placement.":
        return None
    expected: set[int] = set()
    for index, card in enumerate(task.cards):
        match = re.fullmatch(r"(\d+) (cm|m|ft) (?:ruler|meter stick): (\d+) (cm|m|ft) [a-z ]+", card)
        if not match or match[2] != match[4]:
            return None
        tool, length = int(match[1]), int(match[3])
        if tool <= 0 or length <= 0:
            return None
        if tool >= length:
            expected.add(index)
    return Check("tool_span_selection", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"Direct length comparison selects card indices {sorted(expected)}.")


def _validate_multiplicative_comparison(task: Task) -> Check | None:
    prompt = re.fullmatch(r"For the equation (\d+) \* (\d+) = (\d+), select every matching comparison\.", task.prompt)
    if prompt is None:
        return None
    a, b, product = map(int, prompt.groups())
    if not a or not b or a * b != product:
        return None
    expected: set[int] = set()
    for index, card in enumerate(task.cards):
        match = re.fullmatch(r"(\d+) is (\d+) (times as much as|more than) (\d+)", card)
        if match is None:
            return None
        result, factor, base = int(match[1]), int(match[2]), int(match[4])
        if match[3] == "times as much as" and (result, factor, base) in (
                (product, a, b), (product, b, a)):
            expected.add(index)
    return Check("multiplicative_comparison", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"The product and factors select comparison cards {sorted(expected)}.")


def _validate_length_comparisons(task: Task) -> Check | None:
    if task.prompt != "Each object's length is given in units. Select every comparison that follows from those lengths.":
        return None
    expected: set[int] = set()
    for index, card in enumerate(task.cards):
        match = re.fullmatch(r"A (\d+)-unit [a-z]+ is (longer|shorter|heavier) than a (\d+)-unit [a-z]+", card)
        if not match:
            return None
        left, right = int(match[1]), int(match[3])
        if left <= 0 or right <= 0:
            return None
        if ((match[2] == "longer" and left > right)
                or (match[2] == "shorter" and left < right)):
            expected.add(index)
    return Check("length_comparisons", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"The supplied lengths support card indices {sorted(expected)}.")


def _validate_length_bridge_order(task: Task) -> Check | None:
    match = re.fullmatch(
        r"A ([a-z]+) is shorter than a ([a-z]+)\. A ([a-z]+) is longer than the \2\. "
        r"Order the objects from shortest to longest\.", task.prompt)
    if match is None:
        return None
    shortest, bridge, longest = match.groups()
    if len({shortest, bridge, longest}) != 3 or len(task.cards) != 3 or set(task.cards) != {shortest, bridge, longest}:
        return None
    expected = tuple(task.cards.index(name) for name in (shortest, bridge, longest))
    return Check("length_bridge_order", task.answer == expected,
                 f"The shared comparison implies shortest-to-longest indices {expected}.")


def _validate_ten_neighbor_order(task: Task) -> Check | None:
    if task.prompt != "Order a number with its ten-neighbors from least to greatest.":
        return None
    if not all(re.fullmatch(r"\d+", card) for card in task.cards):
        return None
    values = tuple(map(int, task.cards))
    ordered = sorted(values)
    if len(ordered) != 3 or ordered[1] - ordered[0] != 10 or ordered[2] - ordered[1] != 10:
        return Check("ten_neighbor_order", False, "The cards must contain a number and its two ten-neighbors.")
    expected = tuple(sorted(range(len(values)), key=values.__getitem__))
    return Check("ten_neighbor_order", task.answer == expected,
                 f"Ascending values {values} require indices {expected}.")


def _validate_counting_strategy_order(task: Task) -> Check | None:
    make_ten = re.fullmatch(r"Arrange the make-ten steps for (\d+)\+(\d+)\.", task.prompt)
    counting = re.fullmatch(r"Order the steps for counting on to add (\d+)\+(\d+)\.", task.prompt)
    match = make_ten or counting
    if not match:
        return None
    first, second = map(int, match.groups())
    if make_ten:
        part = 10 - first
        rest = second - part
        if not (1 <= first < 10 and 1 <= part < second <= 10):
            return None
        make_stages = ((first, second), (first, part, rest), (10, rest))
        parsed: list[tuple[int, ...]] = []
        for card in task.cards:
            if not re.fullmatch(r"\d+(?:\+\d+)+", card):
                return None
            parsed.append(tuple(map(int, card.split("+"))))
        valid = len(parsed) == len(make_stages) and set(parsed) == set(make_stages)
    else:
        if second < 1 or second > 20:
            return None
        counting_stages = (f"Start at {first}", "count", f"Say {first + second}")
        counting_cards: list[str] = []
        for card in task.cards:
            count = re.fullmatch(r"Count ([a-z -]+) more: (\d+(?:, \d+)*)", card)
            if count:
                try:
                    steps = _number_words(count[1])
                except ValueError:
                    return None
                landings = tuple(map(int, count[2].split(", ")))
                if steps != second or landings != tuple(range(first + 1, first + second + 1)):
                    return Check("counting_strategy_order", False, "The counting-on steps do not match the addends.")
                counting_cards.append("count")
            elif re.fullmatch(r"(?:Start at|Say) \d+", card):
                counting_cards.append(card)
            else:
                return None
        if len(counting_cards) != len(counting_stages) or set(counting_cards) != set(counting_stages):
            return Check("counting_strategy_order", False, "The cards do not express the required calculation steps.")
        expected = tuple(counting_cards.index(stage) for stage in counting_stages)
        return Check("counting_strategy_order", task.answer == expected,
                     f"The calculation steps require card order {expected}.")
    if not valid:
        return Check("counting_strategy_order", False, "The cards do not express the required calculation steps.")
    expected = tuple(parsed.index(stage) for stage in make_stages)
    return Check("counting_strategy_order", task.answer == expected,
                 f"The calculation steps require card order {expected}.")


def _validate_partial_order_argument(task: Task) -> Check | None:
    roof = re.fullmatch(
        r"A triangular roof frame has a (\d+)° left base angle and a (\d+)° right base angle\. Order a valid argument for its exterior angle at the apex\.",
        task.prompt)
    place_value = re.fullmatch(r"Arrange the reasoning for (\d+)\+(\d+)\.", task.prompt)
    if task.prompt == "Arrange the equation-checking steps.":
        steps = ("Work out the left side", "Work out the right side", "Compare the values")
        before = ((0, 2), (1, 2))
    elif task.prompt == "Order a proof that an exterior angle of a triangle equals the sum of its two remote interior angles.":
        steps = ("The exterior angle plus its adjacent interior angle is 180°.",
                 "The three interior angles sum to 180°.",
                 "Subtract the shared adjacent interior angle from both equal totals.",
                 "The exterior angle equals the sum of the two remote interior angles.")
        before = ((0, 2), (1, 2), (2, 3))
    elif task.prompt == "Order the area proof for a right triangle with legs a and b and hypotenuse c.":
        steps = ("The four triangles have total area 2ab and the middle square has area c².",
                 "A square of side a+b has area (a+b)².",
                 "Therefore (a+b)²=2ab+c².", "Subtract 2ab to obtain c²=a²+b².")
        before = ((0, 2), (1, 2), (2, 3))
    elif task.prompt == ("Order the argument that the angles of triangle ABC add to 180°. "
                         "Draw a line through A parallel to BC, in your imagination."):
        steps = ("Through A draw a line parallel to BC.",
                 "The three adjacent angles on that line total 180°.",
                 "Each outside angle at A equals the corresponding interior angle at B or C by alternate interior angles.",
                 "Therefore the three triangle interior angles total 180°.")
        before = ((0, 1), (0, 2), (1, 3), (2, 3))
    elif roof:
        left, right = map(int, roof.groups())
        apex = 180 - left - right
        if min(left, right, apex) <= 0:
            return None
        exterior = 180 - apex
        steps = ("The three interior angles of the triangular frame add to 180°.",
                 f"The apex interior angle is 180°-{left}°-{right}°={apex}°.",
                 "The exterior and interior angles at the apex are supplementary.",
                 f"The exterior angle is 180°-{apex}°={exterior}°.")
        before = ((0, 1), (1, 3), (2, 3))
    elif task.prompt == ("Two triangles have two pairs of corresponding equal angles. "
                         "Order an argument that their third angles are equal: first describe the first triangle, then the second."):
        steps = ("Each triangle’s three angles add to 180°.",
                 "The first triangle’s third angle is 180° minus its two given angles.",
                 "The second triangle’s third angle is 180° minus its two given angles.",
                 "The subtracted angles match, so the third angles are equal.")
        before = ((0, 1), (1, 2), (2, 3))
    elif task.prompt == ("Order the steps that justify constant slope for two right slope triangles on the same "
                         "line that is neither horizontal nor vertical."):
        steps = ("Their corresponding acute angles agree, so the triangles are similar.",
                 "Corresponding vertical and horizontal legs are proportional.",
                 "Their rise/run ratios are equal.",
                 "Horizontal legs are parallel and both triangles use the same slanted line.")
        before = ((3, 0), (0, 1), (1, 2))
    elif task.prompt == "Arrange the justification for replacing E1 by E1+2E2.":
        steps = ("Assume (x,y) satisfies E1 and E2",
                 "Then it satisfies E1+2E2 by addition",
                 "Keep E2 unchanged",
                 "Subtract 2E2 from the new equation to recover E1")
        before = ((0, 1), (1, 3), (2, 3))
    elif place_value:
        first, second = map(int, place_value.groups())
        first_tens, first_ones = divmod(first, 10)
        second_tens, second_ones = divmod(second, 10)
        ones_sum = first_ones + second_ones
        if not (10 <= first <= 99 and 10 <= second <= 99 and ones_sum >= 10):
            return None
        carry, remainder = divmod(ones_sum, 10)
        total_tens = first_tens + second_tens + carry
        steps = (f"Add {second_ones} ones to {first_ones} ones",
                 f"Regroup {ones_sum} ones as 1 ten and {remainder} ones",
                 f"Add {first_tens} tens, {second_tens} tens, and the regrouped ten to get {total_tens} tens")
        before = ((0, 1), (1, 2))
    elif task.prompt == "Order the steps for counting an object and moving it aside.":
        steps = ("Say the next count while pointing to it",
                 "Point to one new object",
                 "Move it aside after saying the count")
        before = ((1, 0), (0, 2))
    elif task.prompt == "Put the check for a subtraction strategy in order.":
        steps = ("Add the difference and the amount subtracted",
                 "Subtract by place-value parts",
                 "Compare the check with the starting number")
        before = ((1, 0), (0, 2))
    else:
        right_triangle = re.fullmatch(r"Order an argument that a triangle with sides (\d+), (\d+), (\d+) is right\.", task.prompt)
        if not right_triangle:
            return None
        a, b, c = map(int, right_triangle.groups())
        if not 0 < a <= b < c or a * a + b * b != c * c:
            return None
        steps = (f"A right triangle with legs {a} and {b} has hypotenuse {c}.",
                 "The given triangle is congruent to that right triangle by its three sides.",
                 f"The angle opposite side {c} is therefore a right angle.",
                 f"{a}²+{b}²={c * c}={c}².")
        before = ((3, 0), (0, 1), (1, 2))
    if len(task.cards) != len(steps) or set(task.cards) != set(steps):
        return Check("argument_order", False, "The cards must contain the required argument steps.")
    if len(task.answer) != len(steps) or set(task.answer) != set(range(len(steps))):
        return Check("argument_order", False, "The authored order must contain each step once.")
    dependencies = tuple((task.cards.index(steps[a]), task.cards.index(steps[b])) for a, b in before)

    def respects(order: tuple[int, ...], constraints: tuple[tuple[int, int], ...]) -> bool:
        positions = {card: index for index, card in enumerate(order)}
        return all(a in positions and b in positions and positions[a] < positions[b] for a, b in constraints)

    orders = tuple(permutations(range(len(steps))))
    expected = {order for order in orders if respects(order, dependencies)}
    accepted = ({order for order in orders if respects(order, task.order_dependencies)}
                if task.order_dependencies else {task.answer})
    valid = task.answer in expected and accepted == expected
    return Check("argument_order", valid, "Accepted orders must follow the independently derived argument prerequisites.")


def _validate_clock_face(task: Task) -> Check | None:
    prompts = {
        "Read the clock. Enter the hour and the minutes in the two boxes.",
        "The garden opens when this clock shows its opening time. Enter the hour and the minutes in the two boxes.",
    }
    if task.prompt not in prompts:
        return None
    if (len(task.clock) != 2 or not 1 <= task.clock[0] <= 12 or task.clock[1] not in (0, 30)
            or task.labels != ("hour", "minutes") or task.answer_formats != ("numeral", "numeral")
            or task.collection or task.one_to_one or task.decomposition_total is not None
            or task.answer_denominators or task.answer_multiples):
        return Check("clock_face", False, "The clock needs valid hand positions and separate numeral fields.")
    return _numeric_answers(task, tuple(map(Fraction, task.clock)), "clock_face")


def _validate_clock_labels(task: Task) -> Check | None:
    prompt = task.prompt
    written = prompt in ("Write each whole-hour or half-hour time.", "Write the half-hour times.",
                         "Write each time in digital form.")
    advance = prompt == "Advance each clock by the given minutes."
    if not written and not advance:
        return None
    expected: list[tuple[int, int]] = []
    for label in task.labels:
        word = re.fullmatch(r"(?:(\d+) o'clock|(half|quarter) past (\d+))", label)
        addition = re.fullmatch(r"(\d{1,2}):(\d{2}) plus (\d+) minutes", label)
        if written and word:
            hour = int(word[1] or word[3])
            if not 1 <= hour <= 12 or (word[2] == "quarter" and prompt != "Write each time in digital form."):
                return None
            if prompt == "Write the half-hour times." and word[2] != "half":
                return None
            minute = 30 if word[2] == "half" else 15 if word[2] == "quarter" else 0
        elif advance and addition:
            hour, minute, elapsed = map(int, addition.groups())
            if not 1 <= hour <= 12 or minute >= 60 or elapsed > 1440:
                return None
            total = (hour * 60 + minute + elapsed) % 720
            hour, minute = total // 60 or 12, total % 60
        else:
            return None
        expected.append((hour, minute))
    actual: list[tuple[int, int]] = []
    for answer in task.answers:
        clock = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", answer)
        if clock is None or not 1 <= int(clock[1]) <= 12 or int(clock[2]) >= 60:
            return Check("clock_labels", False, "Authored response is not a valid digital clock time.")
        actual.append((int(clock[1]), int(clock[2])))
    return Check("clock_labels", actual == expected, f"Independently derived clock times {expected}; authored {actual}.")


def _validate_elapsed_time(task: Task) -> Check | None:
    clock = r"(\d{1,2}):(\d{2})"
    end = re.fullmatch(rf"A lesson begins {clock} and lasts (\d+) minutes\. End time\?", task.prompt)
    start = re.fullmatch(rf"Practice ends {clock} after (\d+) minutes\. Start time\?", task.prompt)
    bus = re.fullmatch(rf"A bus leaves {clock} and arrives {clock}\. The trip lasts less than 12 hours\. Trip length\?", task.prompt)
    film = re.fullmatch(rf"A film runs {clock} to {clock} and lasts less than 12 hours\. Duration\?", task.prompt)
    match = end or start or bus or film
    if match is None:
        return None
    numbers = tuple(map(int, match.groups()))
    if not 1 <= numbers[0] <= 12 or numbers[1] >= 60:
        return None
    first = (numbers[0] % 12) * 60 + numbers[1]
    if end or start:
        duration = numbers[2]
        if duration >= 720:
            return None
        total = (first + (duration if end else -duration)) % 720
        expected = f"{total // 60 or 12}:{total % 60:02d}"
        if task.labels != ("time",):
            return Check("elapsed_time", False, "The field must request a time.")
        return Check("elapsed_time", task.answers == (expected,), f"The derived time is {expected}.")
    if not 1 <= numbers[2] <= 12 or numbers[3] >= 60:
        return None
    second = (numbers[2] % 12) * 60 + numbers[3]
    duration = (second-first) % 720
    if task.labels != ("minutes",):
        return Check("elapsed_time", False, "The field must request elapsed minutes.")
    return _numeric_answers(task, (Fraction(duration),), "elapsed_time")


def _validate_early_entries(task: Task) -> Check | None:
    prompt = task.prompt
    places = {
        "Read the number of tens.": ("tens", 10),
        "Name the hundreds in each numeral.": ("hundreds", 100),
        "Find the number of hundreds.": ("hundreds", 100),
        "Write the multiple of ten.": ("tens", 10),
        "Write the numeral for the stated hundreds.": ("hundreds", 100),
    }
    results: list[Fraction] = []
    if prompt in places:
        unit, multiplier = places[prompt]
        for label in task.labels:
            count = re.fullmatch(rf"(\d+) has __ {unit}", label)
            tens = re.fullmatch(rf"(\d+) {unit}", label)
            hundreds = re.fullmatch(r"(\d+) hundreds and no tens or ones", label)
            if count and prompt in ("Read the number of tens.", "Name the hundreds in each numeral.",
                                    "Find the number of hundreds."):
                value = int(count[1])
                if value % multiplier:
                    return None
                results.append(Fraction(value // multiplier))
            elif tens and prompt == "Write the multiple of ten.":
                results.append(Fraction(int(tens[1]) * multiplier))
            elif hundreds and prompt == "Write the numeral for the stated hundreds.":
                results.append(Fraction(int(hundreds[1]) * multiplier))
            else:
                return None
        return _numeric_answers(task, tuple(results), "place_value_labels")
    if prompt == "Write expanded-form totals.":
        for label in task.labels:
            match = re.fullmatch(r"(\d+) hundreds \+ (\d+) tens \+ (\d+) ones", label)
            if not match:
                return None
            hundreds, tens, ones = map(int, match.groups())
            results.append(Fraction(100*hundreds + 10*tens + ones))
        return _numeric_answers(task, tuple(results), "place_value_labels")
    if prompt == "Write the numeral for each collection.":
        for label in task.labels:
            counters = re.fullmatch(r"(\d+) counters", label)
            if label == "empty collection":
                results.append(Fraction(0))
            elif counters:
                results.append(Fraction(int(counters[1])))
            else:
                return None
        return _numeric_answers(task, tuple(results), "collection_labels")
    if prompt in ("Solve comparison and joining stories.", "Find the unknown in a comparison story."):
        for label in task.labels:
            missing_start = re.fullmatch(r"(\d+) is (\d+) more than __", label)
            missing_change = re.fullmatch(r"(\d+) is __ more than (\d+)", label)
            joining = re.fullmatch(r"(\d+) join (\d+) more", label)
            match = missing_start or missing_change or joining
            if not match:
                return None
            first, second = map(int, match.groups())
            if not joining and first < second:
                return None
            results.append(Fraction(first + second if joining else first - second))
        return _numeric_answers(task, tuple(results), "comparison_story_labels")
    if prompt == "Enter true or false for each equation.":
        expected: list[str] = []
        for label in task.labels:
            equation = re.fullmatch(r"([0-9\s+−\-]+)=([0-9\s+−\-]+)", label)
            if not equation:
                return None
            try:
                a, left = _affine(equation[1])
                b, right = _affine(equation[2])
            except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
                return None
            if a or b:
                return None
            expected.append("true" if left == right else "false")
        actual = tuple(answer.strip().lower() for answer in task.answers)
        return Check("equation_truth", actual == tuple(expected),
                     f"Independently evaluated {tuple(expected)}; authored {actual}.")
    return None


def _validate_elementary_stories(task: Task) -> Check | None:
    prompt = task.prompt
    change = re.fullmatch(r"Maya had (\d+) stickers\. She got some more and now has (\d+)\. "
                          r"How many stickers did she get\?", prompt)
    start = re.fullmatch(r"Some birds were on a wire\. (\d+) flew away and (\d+) remained\. "
                         r"How many birds were there at first\?", prompt)
    compare = re.fullmatch(r"Leo has (\d+) apples\. Sam has (\d+) apples\. "
                           r"How many more apples does Leo have than Sam\?", prompt)
    removed = re.fullmatch(r"There were (\d+) lanterns\. Some were packed away, leaving (\d+)\. "
                           r"How many lanterns were packed away\?", prompt)
    story = change or start or compare or removed
    if story:
        first, second = map(int, story.groups())
        if not (0 <= first <= 20 and 0 <= second <= 20):
            return None
        if start:
            result, label = first + second, "birds at first"
        else:
            result = second - first if change else first - second
            label = "stickers she got" if change else "more apples" if compare else "lanterns packed away"
        if not 0 <= result <= 20:
            return None
        if (task.labels != (label,) or task.answer_denominators or task.answer_formats
                or task.answer_multiples or task.collection or task.decomposition_total is not None
                or task.one_to_one):
            return Check("grade_one_word_problem", False, "The answer must represent the requested story quantity.")
        return _numeric_answers(task, (Fraction(result),), "grade_one_word_problem")
    if prompt == "Add three club supplies.":
        results = []
        for label in task.labels:
            match = re.fullmatch(r"(\d+) \+ (\d+) \+ (\d+) (?:pencils|cards)", label)
            if not match:
                return None
            results.append(Fraction(sum(map(int, match.groups()))))
        return _numeric_answers(task, tuple(results), "elementary_story_labels")
    stories: dict[str, tuple[tuple[str, str], ...]] = {
        "Solve the small animal stories.": (
            (r"(\d+) birds join (\d+) more", "add"),
            (r"(\d+) frogs, (\d+) hop away", "subtract")),
        "Solve each addition or subtraction story within ten.": (
            (r"(\d+) shells plus (\d+) shells", "add"),
            (r"(\d+) shells take away (\d+)", "subtract")),
        "Find the missing amount in each story.": (
            (r"(\d+) marbles plus __ makes (\d+)", "reverse_subtract"),
            (r"(\d+) apples, __ eaten, leaves (\d+)", "subtract")),
        "Solve the new within-ten stories.": (
            (r"(\d+) birds join (\d+) birds", "add"),
            (r"(\d+) blocks, (\d+) removed", "subtract")),
        "Compare the shared length attribute.": (
            (r"ribbon A (\d+) units, ribbon B (\d+) units: A is longer by", "subtract"),
            (r"stick (\d+) units, pencil (\d+) units: stick is longer by", "subtract")),
        "Describe how much longer each object is.": (
            (r"(\d+) cm compared with (\d+) cm", "subtract"),
            (r"(\d+) cubes compared with (\d+) cubes", "subtract")),
        "Connect a count to an addition or subtraction.": (
            (r"(\d+) plus (\d+) by counting on", "add"),
            (r"(\d+) back (\d+) counts", "subtract")),
        "Find the missing ten-shifted number.": (
            (r"(\d+) is ten more than __", "subtract_ten"),
            (r"(\d+) is ten less than __", "add_ten")),
        "Solve each one- or two-step story.": (
            (r"(\d+) (?:stickers|marbles), (\d+) more, total", "add"),
            (r"(\d+) (?:stickers|marbles), (\d+) given away, left", "subtract")),
        "Write even totals as equal addends.": ((r"(\d+) = (\d+) \+ __", "equal_addends"),),
    }
    if prompt in stories:
        results: list[Fraction] = []
        for label in task.labels:
            for pattern, operation in stories[prompt]:
                match = re.fullmatch(pattern, label)
                if match:
                    values = tuple(map(int, match.groups()))
                    a, b = values[0], values[1] if len(values) > 1 else 10
                    if operation == "equal_addends" and a != 2 * b:
                        return None
                    result = (a + b if operation in ("add", "add_ten")
                              else b - a if operation == "reverse_subtract" else a - b)
                    if result < 0:
                        return None
                    results.append(Fraction(result))
                    break
            else:
                return None
        return _numeric_answers(task, tuple(results), "elementary_story_labels")
    if prompt in ("Solve a two-step situation.", "Solve a new two-step situation."):
        results = []
        for label in task.labels:
            match = re.fullmatch(r"(\d+) (?:tickets|shells), (\d+) (sold|found), then (\d+) (added|used)", label)
            if not match:
                return None
            start, first, second = int(match[1]), int(match[2]), int(match[4])
            intermediate = start + (first if match[3] == "found" else -first)
            result = intermediate + (second if match[5] == "added" else -second)
            if intermediate < 0 or result < 0:
                return None
            results.append(Fraction(result))
        return _numeric_answers(task, tuple(results), "elementary_story_labels")
    if prompt in ("Find each total in cents.", "Write dollar amounts."):
        try:
            money_results = tuple(Fraction(_money_total(label, allow_dollars=prompt == "Write dollar amounts."),
                                           100 if prompt == "Write dollar amounts." else 1)
                                  for label in task.labels)
        except ValueError:
            return None
        return _numeric_answers(task, money_results, "money_labels")
    if prompt == "Find the amount left in cents.":
        results = []
        for label in task.labels:
            match = re.fullmatch(r"\$(\d+(?:\.\d{1,2})?) - (?:\$(\d+(?:\.\d{1,2})?)|(\d+) cents)", label)
            if not match:
                return None
            start = _fraction(match[1]) * 100
            spent = _fraction(match[2]) * 100 if match[2] is not None else _fraction(match[3])
            if start < spent:
                return None
            results.append(start - spent)
        return _numeric_answers(task, tuple(results), "money_labels")
    return None


def _validate_measurement_lists(task: Task) -> Check | None:
    observations = re.fullmatch(rf"The measured lengths are ({_LIST}) units\. Count the objects and find how much longer the longest is than the shortest\.", task.prompt)
    counts = re.fullmatch(rf"The measured lengths are ({_LIST}) units\. Count objects of the requested lengths\.", task.prompt)
    total = re.fullmatch(rf"Measurements are ({_LIST}) inch\. Find their total\.", task.prompt)
    match = observations or counts or total
    if not match:
        return None
    try:
        if re.search(r"(?<=\d),(?=\d)", match[1]):
            return None
        values = _numbers(match[1])
        if any(value < 0 for value in values):
            return None
        if observations:
            if task.labels != ("number of measurements", "longest minus shortest units"):
                return Check("measurement_list", False, "The fields must request the count and range.")
            results = (Fraction(len(values)), max(values) - min(values))
        elif counts:
            results_list: list[Fraction] = []
            for label in task.labels:
                item = re.fullmatch(rf"objects of length ({_NUMBER}) units", label)
                if not item:
                    return None
                length = _fraction(item[1])
                if length < 0:
                    return None
                results_list.append(Fraction(values.count(length)))
            results = tuple(results_list)
        else:
            if task.labels != ("inches",):
                return Check("measurement_list", False, "The field must request the total in inches.")
            results = (sum(values, Fraction()),)
        return _numeric_answers(task, results, "measurement_list")
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _validate_early_tiles(task: Task) -> Check | None:
    words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
             "nineteen": 19, "twenty": 20, "eighty": 80}
    word = "(" + "|".join(words) + ")"
    prompt = task.prompt
    complement = re.fullmatch(r"Fill a ten-cell tray\. Paint (\d+) cells BLUE and the remaining cells GOLD\.", prompt)
    if complement:
        blue = int(complement[1])
        if not 1 <= blue <= 9:
            return None
        valid = (task.layout == "rectangle" and not task.dynamic_grid and not task.vertical_split
                 and not task.blue_tens_rows and task.columns * task.rows == 10
                 and not task.row_counts and not task.column_counts and task.counts == (blue, 10 - blue))
        return Check("ten_complement_tiles", valid, f"Ten cells require {blue} blue and {10 - blue} gold.")
    single = re.fullmatch(rf"Build {word} objects with blue squares\. Use BLUE for color 1\.", prompt)
    colors = (re.fullmatch(rf"Show {word} blue counters and {word} gold extra ones\. "
                           r"Use BLUE for color 1, GOLD for color 2\.", prompt)
              or re.fullmatch(rf"Build object groups of {word} and {word} with blue and gold counters\. "
                              r"Use BLUE for color 1, GOLD for color 2\.", prompt)
              or re.fullmatch(rf"Show {word} objects joined by {word} more\. "
                              r"Use BLUE for color 1, GOLD for color 2\.", prompt)
              or re.fullmatch(rf"Represent {word} stickers joined by {word} new stickers\. "
                              r"Use BLUE for color 1 and GOLD for color 2\.", prompt))
    decomposed = (re.fullmatch(rf"Show {word} as {word} blue and {word} gold\. "
                               r"Use BLUE for color 1, GOLD for color 2\.", prompt)
                  or re.fullmatch(rf"Build {word} lanterns as {word} blue and {word} gold\. "
                                  r"Use BLUE for color 1, GOLD for color 2\.", prompt))
    filled = re.fullmatch(rf"Fill {word} cells with {word} blue and {word} gold\. "
                          r"Use BLUE for color 1, GOLD for color 2\.", prompt)
    teen = re.fullmatch(rf"Build {word}: paint {word} blue counters and {word} gold extra ones\.", prompt)
    if single or colors or decomposed or filled or teen:
        match = single or colors or decomposed or filled or teen
        assert match is not None
        numbers = tuple(words[item] for item in match.groups())
        if decomposed or filled or teen:
            if numbers[0] != numbers[1] + numbers[2]:
                return None
            expected = numbers[1:]
        else:
            expected = numbers
        valid = (task.layout == "rectangle" and not task.dynamic_grid and task.counts == expected
                 and not task.row_counts and not task.column_counts
                 and task.columns * task.rows >= sum(expected))
        return Check("word_counter_construction", valid, f"The task must accept the requested color counts {expected}.")
    organized = re.fullmatch(rf"Build a full organized set of {word} objects\. Use BLUE for color 1\.", prompt)
    full_tens = re.fullmatch(rf"Show {word} full tens as {word} ones\. Use BLUE for color 1\.", prompt)
    pairs = re.fullmatch(rf"Build {word} counters as {word} pairs\. Use BLUE for color 1\.", prompt)
    unpaired = re.fullmatch(rf"Make {word} counters and leave one unpaired\. Use BLUE for color 1\.", prompt)
    if organized or full_tens or pairs or unpaired:
        match = organized or full_tens or pairs or unpaired
        assert match is not None
        numbers = tuple(words[item] for item in match.groups())
        total = numbers[1] if full_tens else numbers[0]
        if ((full_tens and numbers[0]*10 != total) or (pairs and total != 2*numbers[1])
                or (unpaired and total % 2 != 1)):
            return None
        dimensions = (task.columns * task.rows == total if organized else
                      task.rows == numbers[0] and task.columns == 10 if full_tens else
                      task.rows == 2 and task.columns == (total+1)//2)
        valid = (task.layout == "rectangle" and not task.dynamic_grid and task.counts == (total,)
                 and dimensions and not task.row_counts and not task.column_counts)
        return Check("organized_counter_construction", valid,
                     f"The grid and color counts must represent the requested {total} objects.")
    full_grid = re.fullmatch(r"Fill the rectangle with BLUE unit-square tiles; each complete tile covers one cell\.", prompt)
    tens = (re.fullmatch(r"Show ten rows of ten as one hundred\. Use BLUE for color 1\.", prompt)
            or re.fullmatch(r"Show one hundred as ten rows of ten\. Use BLUE for color 1\.", prompt))
    if full_grid or tens:
        rows, columns = (10, 10) if tens else (task.rows, task.columns)
        valid = (rows > 0 and columns > 0 and task.rows == rows and task.columns == columns
                 and task.layout == "rectangle" and not task.dynamic_grid and task.counts == (rows * columns,)
                 and (not task.row_counts or task.row_counts == (columns,) * rows)
                 and (not task.column_counts or task.column_counts == (rows,) * columns))
        return Check("full_unit_grid", valid, f"The full {rows}-by-{columns} grid must contain {rows*columns} blue tiles.")
    partitions: dict[str, tuple[str, int, int, tuple[int, ...]]] = {
        "Partition one rectangle into two equal halves using one row and two columns. Use BLUE for color 1, GOLD for color 2.": ("rectangle", 1, 2, (1, 1)),
        "Partition a rectangle into two equal halves using one row and two columns. Use BLUE for color 1, GOLD for color 2.": ("rectangle", 1, 2, (1, 1)),
        "Partition one circle into two equal halves using two equal sectors. Use BLUE for color 1, GOLD for color 2.": ("circle", 1, 2, (1, 1)),
        "Partition one circle into three equal sectors. Use BLUE for color 1, GOLD for color 2, GREEN for color 3.": ("circle", 1, 3, (1, 1, 1)),
        "Partition a rectangle into four equal shares in two rows and two columns; leave one share unpainted. Use BLUE for color 1, GOLD for color 2, GREEN for color 3.": ("rectangle", 2, 2, (1, 1, 1)),
        "Partition a circle into four equal sectors; paint three and leave one sector unpainted. Use BLUE for color 1, GOLD for color 2, GREEN for color 3.": ("circle", 1, 4, (1, 1, 1)),
    }
    if prompt in partitions:
        layout, rows, columns, counts = partitions[prompt]
        valid = ((task.layout, task.rows, task.columns, task.counts) == (layout, rows, columns, counts)
                 and task.dynamic_grid and not task.row_counts and not task.column_counts)
        return Check("equal_share_construction", valid, "The partition, colors and unpainted shares must match the prompt.")
    return None


def _validate_paired_sequence_plot(task: Task) -> Check | None:
    prompt = re.fullmatch(r"Plot the first four corresponding pairs: x starts at (-?\d+) and increases by (\d+); "
                          r"y starts at (-?\d+) and increases by (\d+)\. "
                          r"Plot points in any order without connecting them\.", task.prompt)
    if not prompt:
        return None
    x, dx, y, dy = map(int, prompt.groups())
    points = {(x + dx*i, y + dy*i) for i in range(4)}
    if len(points) != 4:
        return None
    valid = (len(task.bounds) == 4 and len(task.points) == 4 and set(task.points) == points
             and all(task.bounds[0] <= px <= task.bounds[1] and task.bounds[2] <= py <= task.bounds[3]
                     for px, py in points)
             and not task.ordered and not task.closed and not task.geometry and not task.curve)
    return Check("paired_sequence_plot", valid, f"The four corresponding pairs are {sorted(points)}.")


def _validate_vertical_split(task: Task) -> Check | None:
    prompt = re.fullmatch(r"Represent a (\d+)-by-(\d+) array split into two equal-width rectangles side by side\. "
                          r"Paint one blue and the other gold\.", task.prompt)
    if not prompt:
        return None
    rows, columns = map(int, prompt.groups())
    if not rows or not columns or columns % 2:
        return None
    area = rows * columns
    valid = (task.layout == "rectangle" and not task.dynamic_grid and task.vertical_split and not task.blue_tens_rows
             and task.rows == rows and task.columns == columns and task.counts == (area // 2, area // 2)
             and (not task.row_counts or task.row_counts == (columns,) * rows)
             and (not task.column_counts or task.column_counts == (rows,) * columns))
    return Check("equal_width_regions", valid, f"Two rectangles each cover {rows} by {columns // 2} cells.")


def _validate_blue_tens_rows(task: Task) -> Check | None:
    addition = re.fullmatch(r"Show (\d+) plus (\d+) as tens and ones\. Paint each ten as a full BLUE row and each extra one GOLD\.", task.prompt)
    subtraction = re.fullmatch(r"Show (\d+) minus (\d+) as full tens\. Paint each ten as a full BLUE row\.", task.prompt)
    teen = re.fullmatch(r"Build (\d+) counters\. Paint one full BLUE row for ten and the extra ones GOLD\.", task.prompt)
    if teen:
        value = int(teen[1])
        if not 11 <= value <= 19:
            return None
        valid = (task.layout == "rectangle" and not task.dynamic_grid and not task.vertical_split
                 and task.blue_tens_rows and task.columns == 10 and task.rows == 2
                 and task.counts == (10, value - 10) and not task.row_counts and not task.column_counts)
        return Check("blue_tens_rows", valid, f"{value} requires one full ten and {value - 10} extra ones.")
    match = addition or subtraction
    if not match:
        return None
    first, second = map(int, match.groups())
    if subtraction and (first < second or first % 10 or second % 10):
        return None
    value = first + second if addition else first - second
    if value < 10 or (subtraction and value % 10):
        return None
    tens, ones = divmod(value, 10)
    counts = (10*tens, ones) if addition else (10*tens,)
    valid = (task.layout == "rectangle" and not task.dynamic_grid and not task.vertical_split
             and task.blue_tens_rows and task.columns == 10 and task.rows >= tens + bool(ones)
             and task.counts == counts and not task.row_counts and not task.column_counts)
    return Check("blue_tens_rows", valid, f"The result {value} requires {tens} full tens and {ones} ones.")


def _validate_equal_cell_groups(task: Task) -> Check | None:
    prompt = ("Divide twelve cells into four equal groups; leave one group blank. "
              "The cells in a group do not have to touch. Use BLUE for color 1, GOLD for color 2, GREEN for color 3.")
    if task.prompt != prompt:
        return None
    total, groups = 12, 4
    size = total // groups
    valid = (task.layout == "rectangle" and not task.dynamic_grid and not task.vertical_split
             and not task.blue_tens_rows and task.columns * task.rows == total
             and task.counts == (size,) * (groups - 1) and not task.row_counts and not task.column_counts)
    return Check("equal_cell_groups", valid, f"Four groups of {size} cells use three colors and one blank group.")


def _validate_shape_order(task: Task) -> Check | None:
    if task.prompt != "Order shapes by number of sides.":
        return None
    sides = {"triangle": 3, "quadrilateral": 4, "pentagon": 5, "hexagon": 6, "heptagon": 7, "octagon": 8}
    if not all(card in sides for card in task.cards):
        return None
    counts = [sides[card] for card in task.cards]
    if len(set(counts)) != len(counts):
        return None
    expected = tuple(sorted(range(len(counts)), key=counts.__getitem__))
    return Check("shape_side_order", task.answer == expected,
                 f"The side counts require the card order {expected}.")


def _validate_object_comparisons(task: Task) -> Check | None:
    if task.prompt != "Choose the true comparison.":
        return None
    truths: list[bool] = []
    for card in task.cards:
        match = re.fullmatch(r"(\d+) objects (is fewer than|is more than|equals) (\d+)", card)
        if not match:
            return None
        left, right = int(match[1]), int(match[3])
        truths.append({"is fewer than": left < right, "is more than": left > right, "equals": left == right}[match[2]])
    expected = {index for index, truth in enumerate(truths) if truth}
    return Check("object_comparison", len(task.answer) == len(expected) and set(task.answer) == expected,
                 f"The independently evaluated comparisons select {sorted(expected)}.")


def _validate_roots_and_triangles(task: Task) -> Check | None:
    prompt = task.prompt
    integer = r"(\d{1,80})"
    rational = re.fullmatch(rf"Is √{integer} rational\? Enter yes or no\.", prompt)
    comparison = re.fullmatch(rf"Is √{integer} (greater than|less than) ({_NUMBER})\? Enter yes or no\.", prompt)
    between = re.fullmatch(rf"Between which consecutive integers is √{integer}\? Enter the lower integer\.", prompt)
    area_bounds = re.fullmatch(rf"A square has area {integer} square meters\. Between which consecutive whole numbers is its side length\? Enter the lower bound\.", prompt)
    exact_square = re.fullmatch(rf"Find the nonnegative square root of {integer}\.", prompt)
    exact_cube = re.fullmatch(r"Find the cube root of (-?\d{1,80})\.", prompt)
    exact_area = re.fullmatch(rf"A square has area {integer} square meters\. Find its side length\.", prompt)
    negative_root = re.fullmatch(rf"For x²={integer}, enter the negative solution\.", prompt)
    triangle_sides = (re.fullmatch(rf"For sides {integer}, {integer} and {integer}, enter 0 if no triangle exists, 1 if exactly one exists up to congruence, or 2 if many exist\.", prompt)
                      or re.fullmatch(rf"For sides {integer}, {integer} and {integer}, enter 0 for none, 1 for one up to congruence, or 2 for many\.", prompt))
    triangle_angles = re.fullmatch(rf"A triangular sign must have angles {integer}°, {integer}° and {integer}°, with no side length fixed\. Enter 0 for none, 1 for one up to congruence, or 2 for many\.", prompt)
    try:
        if rational or comparison:
            match = rational or comparison
            assert match is not None
            radicand = int(match[1])
            if rational:
                root = math.isqrt(radicand)
                truth = root * root == radicand
            else:
                threshold = _fraction(match[3])
                if threshold < 0:
                    return None
                truth = radicand > threshold * threshold if match[2] == "greater than" else radicand < threshold * threshold
            if task.labels != ("yes or no",):
                return Check("root_comparison", False, "The field must request yes or no.")
            expected = "yes" if truth else "no"
            return Check("root_comparison", task.answers[0].strip().lower() == expected,
                         f"The independently evaluated answer is {expected}.")
        if between or area_bounds:
            match = between or area_bounds
            assert match is not None
            radicand = int(match[1])
            root = math.isqrt(radicand)
            if root * root == radicand:
                return None
            label = "lower integer" if between else "meters"
            value, family = Fraction(root), "root_bounds"
        elif exact_square or exact_cube or exact_area or negative_root:
            match = exact_square or exact_cube or exact_area or negative_root
            assert match is not None
            radicand = int(match[1])
            if (exact_area or negative_root) and radicand <= 0:
                return None
            root = _perfect_root(radicand, 3 if exact_cube else 2)
            label = "meters" if exact_area else "solution" if negative_root else "root"
            value, family = Fraction(-root if negative_root else root), "exact_root"
        elif triangle_sides:
            lengths = tuple(map(int, triangle_sides.groups()))
            value = Fraction(int(min(lengths) > 0 and max(lengths) < sum(lengths) - max(lengths)))
            label, family = "classification", "triangle_classification"
        elif triangle_angles:
            angles = tuple(map(int, triangle_angles.groups()))
            value = Fraction(2 if min(angles) > 0 and sum(angles) == 180 else 0)
            label, family = "classification", "triangle_classification"
        else:
            return None
        if task.labels != (label,):
            return Check(family, False, "The field must identify the requested quantity.")
        return _numeric_answers(task, (value,), family)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _validate_rate_and_division(task: Task) -> Check | None:
    prompt = task.prompt
    number = r"(\d+(?:\.\d+|/\d+)?)"
    quotient = re.fullmatch(r"For (\d+) ÷ (\d+), enter the (whole-number quotient|remainder)\.", prompt)
    sharing = re.fullmatch(r"A school packs (\d+) cards equally into (\d+) boxes\. How many per box\?", prompt)
    ribbon = re.fullmatch(rf"A {number}-meter ribbon costs \${number} per meter\. Find its cost\.", prompt)
    runner = re.fullmatch(rf"A runner travels {number} km per hour\. How far in {number} hours at that rate\?", prompt)
    cubes = re.fullmatch(rf"How many cubes of edge {number} unit fit along a {number}-unit edge\?", prompt)
    drawing = re.fullmatch(rf"At {number} cm to {number} m, a {number} cm drawing length represents how many meters\?", prompt)
    map_scale = re.fullmatch(rf"A map uses {number} cm for {number} km\. How many kilometers does {number} cm represent\?", prompt)
    area_scale = re.fullmatch(rf"A rectangle is enlarged by a length factor of {number}\. What is the area factor\?", prompt)
    reduced = re.fullmatch(rf"A {number} cm drawing length is reduced by {number}\. What is the new length\?", prompt)
    compare_speeds = re.fullmatch(rf"Runner A moves {number} km in {number} hours and runner B moves {number} km per hour\. How much faster is B\?", prompt)
    sample = re.fullmatch(rf"If {number} of a random sample prefers apples, estimate how many of (\d+) people prefer apples\.", prompt)
    fare = (re.fullmatch(rf"A taxi charges \${number} plus \${number} per mile, totaling \${number}\. How many miles\?", prompt)
            or re.fullmatch(rf"A service costs \${number} plus \${number} per mile and totals \${number}\. Find miles\.", prompt))
    ride = re.fullmatch(rf"A \${number} fee plus \${number} per ride must be less than \${number}\. Enter the boundary number of rides\.", prompt)
    try:
        if quotient:
            dividend, divisor = int(quotient[1]), int(quotient[2])
            if not divisor:
                return None
            value = Fraction(dividend // divisor if quotient[3] == "whole-number quotient" else dividend % divisor)
            label = "quotient" if quotient[3] == "whole-number quotient" else "remainder"
        elif sharing:
            total, groups = map(int, sharing.groups())
            if not groups or total % groups:
                return None
            label, value = "cards per box", Fraction(total, groups)
        elif ribbon or runner:
            match = ribbon or runner
            assert match is not None
            first, second = map(_fraction, match.groups())
            if first <= 0 or second <= 0:
                return None
            label, value = ("dollars" if ribbon else "kilometers"), first * second
        elif cubes:
            unit, edge = map(_fraction, cubes.groups())
            if unit <= 0 or edge <= 0:
                return None
            value = edge / unit
            if value.denominator != 1:
                return None
            label = "cubes"
        elif drawing or map_scale:
            match = drawing or map_scale
            assert match is not None
            original, actual, length = map(_fraction, match.groups())
            if original <= 0 or actual <= 0 or length <= 0:
                return None
            label, value = ("meters" if drawing else "kilometers"), actual * length / original
        elif area_scale:
            factor = _fraction(area_scale[1])
            if factor <= 1:
                return None
            label, value = "area factor", factor * factor
        elif reduced:
            length, reduction = map(_fraction, reduced.groups())
            if length <= 0 or not 0 < reduction < 1:
                return None
            label, value = "centimeters", length * (1 - reduction)
        elif compare_speeds:
            distance, duration, speed = map(_fraction, compare_speeds.groups())
            if min(distance, duration, speed) <= 0 or speed <= distance / duration:
                return None
            label, value = "km per hour", speed - distance / duration
        elif sample:
            proportion, population = _fraction(sample[1]), int(sample[2])
            if not 0 <= proportion <= 1 or not population:
                return None
            value = proportion * population
            if value.denominator != 1:
                return None
            label = "people"
        elif fare or ride:
            match = fare or ride
            assert match is not None
            fixed, rate, total = map(_fraction, match.groups())
            if rate <= 0 or total < fixed:
                return None
            label, value = ("miles" if fare else "rides"), (total - fixed) / rate
        else:
            return None
        if task.labels != (label,):
            return Check("rate_and_division", False, "The field must identify the requested quantity.")
        return _numeric_answers(task, (value,), "rate_and_division")
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _validate_simple_expression_structure(task: Task) -> Check | None:
    prompt = task.prompt
    coefficient = re.fullmatch(r"For (one|two|three|four|five|six|seven|eight|nine|ten) times ([a-z]) plus (\d+), enter the coefficient of \2\.", prompt)
    fee = re.fullmatch(r"A ticket costs p dollars plus a \$(\d+) fee\. Enter the constant fee in p\+(\d+)\.", prompt)
    terms = re.fullmatch(r"How many terms are in ((?:[a-z]|\d+)(?:[+-](?:[a-z]|\d+))+)\?", prompt)
    factors = re.fullmatch(r"A price is (\d+)\(([a-z])([+-]\d+)\)\. How many factors are multiplied at the outermost level\?", prompt)
    if coefficient:
        words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                 "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
        label, value = "coefficient", words[coefficient[1]]
    elif fee:
        if int(fee[1]) != int(fee[2]):
            return None
        label, value = "dollars", int(fee[1])
    elif terms:
        label = "terms"
        value = len(re.findall(r"[+-]?(?:[a-z]|\d+)", terms[1]))
    elif factors:
        label, value = "factors", 2
    else:
        return None
    if task.labels != (label,):
        return Check("simple_expression_structure", False, "The field must identify the requested quantity.")
    return _numeric_answers(task, (Fraction(value),), "simple_expression_structure")


def _validate_written_expression(task: Task) -> Check | None:
    summed = re.fullmatch(r"Write an expression: add (\d+) and (\d+), then multiply their sum by (\d+)\.", task.prompt)
    difference = re.fullmatch(r"Write: multiply (\d+) by (\d+), then subtract (\d+)\.", task.prompt)
    match = summed or difference
    if not match:
        return None
    if (task.labels != ("expression",) or task.answer_formats != ("expression",)
            or task.answer_denominators not in ((), (0,)) or task.answer_multiples not in ((), (0,))):
        return Check("written_expression", False, "The field must request and grade a structured expression.")
    text = task.answers[0].strip().lower().replace("times", "*").translate(str.maketrans({"×": "*", "−": "-"}))
    if len(text) > 120 or not re.fullmatch(r"[0-9+*() \t\-]+", text):
        return Check("written_expression", False, "The authored response is not a supported expression.")
    try:
        node = ast.parse(text, mode="eval").body
    except (SyntaxError, ValueError, RecursionError):
        return Check("written_expression", False, "The authored response is not a supported expression.")

    def integer(node: ast.AST, value: int) -> bool:
        return isinstance(node, ast.Constant) and type(node.value) is int and node.value == value

    def binary(node: ast.AST, operator: type[ast.operator], a: int, b: int) -> bool:
        return (isinstance(node, ast.BinOp) and isinstance(node.op, operator)
                and ((integer(node.left, a) and integer(node.right, b))
                     or (integer(node.left, b) and integer(node.right, a))))

    first, second, third = map(int, match.groups())
    if summed:
        valid = (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult)
                 and ((integer(node.left, third) and binary(node.right, ast.Add, first, second))
                      or (integer(node.right, third) and binary(node.left, ast.Add, first, second))))
    else:
        valid = (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub)
                 and binary(node.left, ast.Mult, first, second) and integer(node.right, third))
    return Check("written_expression", valid, "The authored expression must preserve the requested operations and grouping.")


def _number_words(text: str) -> int:
    small = {word: value for value, word in enumerate(
        ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
         "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
         "eighteen", "nineteen"))}
    tens = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
            "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
    tokens = text.lower().replace("-", " ").split()
    if not tokens or tokens.count("thousand") > 1:
        raise ValueError("unsupported number words")

    def group(parts: list[str]) -> int:
        if not parts:
            raise ValueError("missing number group")
        value = 0
        if len(parts) >= 2 and parts[1] == "hundred" and parts[0] in small and 1 <= small[parts[0]] <= 9:
            value = 100 * small[parts[0]]
            parts = parts[2:]
            if parts and parts[0] == "and":
                parts = parts[1:]
                if not parts:
                    raise ValueError("missing number after and")
        if not parts:
            return value
        if len(parts) == 1 and parts[0] in small:
            return value + small[parts[0]]
        if parts[0] in tens and (len(parts) == 1 or
                                 (len(parts) == 2 and parts[1] in small and 1 <= small[parts[1]] <= 9)):
            return value + tens[parts[0]] + (small[parts[1]] if len(parts) == 2 else 0)
        raise ValueError("unsupported number group")

    if "thousand" not in tokens:
        return group(tokens)
    index = tokens.index("thousand")
    thousands = group(tokens[:index])
    if not thousands:
        raise ValueError("zero thousand is unsupported")
    return 1000 * thousands + (group(tokens[index + 1:]) if index + 1 < len(tokens) else 0)


def _validate_place_value_notation(task: Task) -> Check | None:
    prompt = task.prompt
    expanded = re.fullmatch(rf"Write ({_NUMBER}) (?:in expanded form|as an expanded sum)\.", prompt)
    to_words = re.fullmatch(rf"Write ({_NUMBER}) in words\.", prompt)
    to_numerals = re.fullmatch(r"Write “([a-z -]+)” in numerals\.", prompt)
    decimal = (re.fullmatch(r"Write “([a-z -]+) and ([a-z -]+) (tenths|hundredths|thousandths)” as a decimal\.", prompt)
               or re.fullmatch(r"A trail sign lists the distance as “([a-z -]+) and ([a-z -]+) (tenths|hundredths|thousandths)” kilometers\. Write this distance as a decimal\.", prompt))
    selection = re.fullmatch(r"Choose the number name for (\d+)\.", prompt)
    try:
        if expanded:
            value = expanded[1].replace(",", "")
            if not re.fullmatch(r"\d+(?:\.\d+)?", value):
                return None
            whole, _, decimal_digits = value.partition(".")
            digits = whole + decimal_digits
            expected = sorted(Fraction(int(digit) * 10**(len(whole) - i - 1))
                              if i < len(whole) else Fraction(int(digit), 10**(i - len(whole) + 1))
                              for i, digit in enumerate(digits) if digit != "0")
            if not expected:
                expected = [Fraction(0)]
            if task.labels != ("expanded form",):
                return Check("place_value_notation", False, "The field must request the expanded form.")
            parts = task.answers[0].split("+")
            try:
                actual = sorted(_fraction(part.strip()) for part in parts)
            except (ValueError, ZeroDivisionError):
                return Check("place_value_notation", False, "The answer is not a supported expanded sum.")
            return Check("place_value_notation", actual == expected,
                         f"The nonzero place-value terms are {expected}; authored {actual}.")
        if to_words:
            value = _fraction(to_words[1])
            if value < 0 or value.denominator != 1 or value >= 1_000_000:
                return None
            if task.labels != ("number name",):
                return Check("place_value_notation", False, "The field must request the number name.")
            try:
                actual = _number_words(task.answers[0].strip())
            except ValueError:
                return Check("place_value_notation", False, "The authored number name is unsupported.")
            return Check("place_value_notation", actual == value, f"The name should represent {value}; authored {actual}.")
        if to_numerals:
            if task.labels != ("numeral",):
                return Check("place_value_notation", False, "The field must request a numeral.")
            return _numeric_answers(task, (Fraction(_number_words(to_numerals[1])),), "place_value_notation")
        if decimal:
            whole, numerator = _number_words(decimal[1]), _number_words(decimal[2])
            denominator = {"tenths": 10, "hundredths": 100, "thousandths": 1000}[decimal[3]]
            if numerator >= denominator:
                return None
            if task.labels != ("decimal",) or task.answer_formats != ("decimal",):
                return Check("place_value_notation", False, "The field and grader must require decimal notation.")
            if not re.fullmatch(r"[+-]?(?:\d+\.\d+|\.\d+)", task.answers[0].strip()):
                return Check("place_value_notation", False, "The authored answer must use decimal notation.")
            return _numeric_answers(task, (Fraction(whole) + Fraction(numerator, denominator),), "place_value_notation")
        if selection:
            value = int(selection[1])
            expected = {i for i, card in enumerate(task.cards) if _number_words(card) == value}
            return Check("place_value_notation", len(task.answer) == len(expected) and set(task.answer) == expected,
                         f"The number names matching {value} have indices {sorted(expected)}.")
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    return None


def _validate_expression_structure(task: Task) -> Check | None:
    prompt = task.prompt
    distribute = re.fullmatch(r"In (\d+)\(x([+-]\d+)\)=(\d+)x\+c, find c\.", prompt)
    combine = re.fullmatch(r"In ([0-9xy.\s+*/()\-]+)=k([xy]), find k\.", prompt)
    factor = re.fullmatch(r"In (\d+)a\+(\d+) = (\d+)\((\d+)a\+b\), find b\.", prompt)
    coefficient = re.fullmatch(r"In (\d+)([a-z]), what is the numerical coefficient\?", prompt)
    numerator = (re.fullmatch(r"For (\d+) divided by [a-z], what is the numerator\?", prompt)
                 or re.fullmatch(r"In (\d+) ÷ [a-z], what is the numerator\?", prompt))
    constant = re.fullmatch(r"In (\d+)-x, what is the constant being reduced\?", prompt)
    substitution = re.fullmatch(rf"For (\d+)k, what is the value when k=({_NUMBER})\?", prompt)
    equation = re.fullmatch(r"In (\d+)\+x=(\d+), what is the unknown x\?", prompt)
    package = re.fullmatch(r"A package has (\d+) bags each containing n beads and (\d+) clips\. In (\d+)n\+c, find the number of clips c\.", prompt)
    packs = re.fullmatch(r"Three identical packs each contain x beads and (\d+) clips\. Find the constant in (\d+)x\+c\.", prompt)
    fruits = re.fullmatch(r"For n bags of (\d+) apples and (\d+) oranges, how many fruits per bag appear as the coefficient in (\d+)n\?", prompt)
    try:
        if distribute:
            multiplier, offset, other = map(int, distribute.groups())
            if multiplier != other:
                return None
            label, value = "constant", Fraction(multiplier * offset)
        elif combine:
            coefficient_value, constant_value = _affine(combine[1].replace(combine[2], "x"))
            if constant_value:
                return None
            label, value = "coefficient", coefficient_value
        elif factor:
            left, constant_value, outer, inner = map(int, factor.groups())
            if not outer or left != outer * inner:
                return None
            label, value = "constant", Fraction(constant_value, outer)
        elif coefficient:
            label, value = "coefficient", Fraction(int(coefficient[1]))
        elif numerator:
            label, value = "numerator", Fraction(int(numerator[1]))
        elif constant:
            label, value = "constant", Fraction(int(constant[1]))
        elif substitution:
            label, value = "value", Fraction(int(substitution[1])) * _fraction(substitution[2])
        elif equation:
            label, value = "value", Fraction(int(equation[2]) - int(equation[1]))
        elif package:
            bags, clips, supplied = map(int, package.groups())
            if not bags or bags != supplied:
                return None
            label, value = "clips", Fraction(bags * clips)
        elif packs:
            clips, supplied = map(int, packs.groups())
            if supplied != 3:
                return None
            label, value = "clips", Fraction(3 * clips)
        elif fruits:
            apples, oranges, supplied = map(int, fruits.groups())
            if apples + oranges != supplied:
                return None
            label, value = "fruits per bag", Fraction(apples + oranges)
        else:
            return None
        if task.labels != (label,):
            return Check("expression_structure", False, "The field must identify the requested quantity.")
        return _numeric_answers(task, (value,), "expression_structure")
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None


def _validate_scientific_and_quadratic_contexts(task: Task) -> Check | None:
    prompt = task.prompt
    scientific = r"\d+(?:\.\d+)?×10[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+"
    compare = re.fullmatch(rf"Compare ({scientific}) with ({scientific})\. (?:How many times larger is the first\?|Find the multiplicative ratio\.)", prompt)
    device = re.fullmatch(rf"A device processes ({scientific}) items per minute for (\d+) minutes\. How many items\?", prompt)
    technology = re.fullmatch(r"Technology shows (-?\d+(?:\.\d+)?)E([+-]?\d{1,3})\. Enter the ordinary decimal value\.", prompt)
    halves = re.fullmatch(rf"A quantity starts at ({_NUMBER}) and halves twice\. Find its final amount\.", prompt)
    complete_square = re.fullmatch(r"For ([0-9x^+\-]+)=0, give p and q in \(x-p\)\^2=q\.", prompt)
    evaluate_powers = re.fullmatch(r"Evaluate ([0-9^]+) and ([0-9^]+) to confirm equality\.", prompt)
    try:
        if compare:
            first, second = (_exact_expression(part) for part in compare.groups())
            if first <= second or second <= 0:
                return None
            labels, values, family = ("times",), (first / second,), "scientific_notation"
        elif device:
            speed, duration = _exact_expression(device[1]), int(device[2])
            if speed <= 0 or speed.denominator != 1 or duration <= 0:
                return None
            labels, values, family = ("items",), (speed * duration,), "scientific_notation"
        elif technology:
            exponent = int(technology[2])
            value = _exact_expression(f"({technology[1]})*10^({exponent})")
            if (task.answer_formats != ("decimal",)
                    or task.answer_denominators not in ((), (0,))
                    or task.answer_multiples not in ((), (0,))):
                return Check("scientific_decimal", False, "The grader must require the requested decimal notation.")
            labels, values, family = ("value",), (value,), "scientific_decimal"
        elif halves:
            value = _fraction(halves[1])
            labels, values, family = ("amount",), (value / 4,), "scientific_notation"
        elif complete_square:
            a, b, c = _quadratic(complete_square[1])
            if a != 1:
                return None
            p = -b / 2
            labels, values, family = ("p", "q"), (p, p * p - c), "complete_square"
        elif evaluate_powers:
            first, second = (_exact_expression(part) for part in evaluate_powers.groups())
            if first != second:
                return None
            labels, values, family = ("first_value", "second_value"), (first, second), "equivalent_powers"
        else:
            return None
        if task.labels != labels:
            return Check(family, False, "The fields must identify the requested quantities.")
        return _numeric_answers(task, values, family)
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None


def _validate_quadratic_contexts(task: Task) -> Check | None:
    prompt = task.prompt
    expression = r"[0-9x.\s+*/()^\-]+"
    expanded_t = r"[0-9t.\s+*/()^\-]+"
    maximum = re.fullmatch(rf"For y=({expression}), give (x-coordinate and value of its maximum|the maximum)\.", prompt)
    maximum_x = re.fullmatch(rf"For q\(x\)=({expression}), give x-coordinate of its maximum\.", prompt)
    peak = re.fullmatch(rf"For h\(t\)=({expanded_t}), give (peak time and maximum height|time and height at the maximum)\.", prompt)
    minimum = re.fullmatch(rf"For ({expression}), give axis of symmetry x-value and minimum\.", prompt)
    roots_axis = re.fullmatch(rf"For ({expression}), give both zeros and axis of symmetry\.", prompt)
    intercepts = re.fullmatch(rf"For f\(x\)=({expression}), give both x-intercepts\.", prompt)
    repeated = re.fullmatch(rf"For ({expression}), give repeated zero and vertex y-value\.", prompt)
    positive = re.fullmatch(rf"For ({expression}), give the positive zero\.", prompt)
    match = maximum or maximum_x or peak or minimum or roots_axis or intercepts or repeated or positive
    if match is None:
        return None
    try:
        a, b, c = _polynomial_coefficients(match[1].replace("t", "x"))
        if not a:
            return None
        axis = -b / (2 * a)
        height = a * axis * axis + b * axis + c
        if maximum or maximum_x or peak:
            if a >= 0:
                return None
            if maximum and maximum[2] == "the maximum":
                labels, values = ("maximum",), (height,)
            elif maximum_x:
                labels, values = ("x",), (axis,)
            elif peak:
                labels, values = ("time_s", "height_m"), (axis, height)
                if axis < 0 or height < 0:
                    return None
            else:
                labels, values = ("vertex_x", "maximum"), (axis, height)
            family = "quadratic_vertex"
        elif minimum:
            if a <= 0:
                return None
            labels, values, family = ("axis_x", "minimum"), (axis, height), "quadratic_vertex"
        else:
            roots = _quadratic_roots(a, b, c)
            if roots_axis and len(roots) == 2:
                labels, values, family = ("smaller_zero", "larger_zero", "axis_x"), (*roots, axis), "quadratic_roots"
            elif intercepts and len(roots) == 2:
                labels, values, family = ("smaller_intercept", "larger_intercept"), roots, "quadratic_roots"
            elif repeated and len(roots) == 1 and a > 0:
                labels, values, family = ("zero", "minimum"), (roots[0], height), "quadratic_repeated_root"
            elif positive and len([root for root in roots if root > 0]) == 1:
                labels, values, family = ("positive_zero",), (next(root for root in roots if root > 0),), "quadratic_roots"
            else:
                return None
        if task.labels != labels:
            return Check(family, False, "The fields must identify the requested quadratic values.")
        return _numeric_answers(task, values, family)
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None


def _validate_exponential_comparison(task: Task) -> Check | None:
    prompt = task.prompt
    square = re.fullmatch(r"For integer n>=1, find the first n for which (\d+)\^n>n\^2\.", prompt)
    linear = re.fullmatch(r"Find the smallest integer n>=1 where (\d+)\^n>(\d+)n\.", prompt)
    evaluate = re.fullmatch(r"At n=(\d+), give (\d+)\^n and n\^2\.", prompt)
    match = square or linear or evaluate
    if match is None:
        return None
    try:
        base = int(match[2] if evaluate else match[1])
        if not 2 <= base <= 100:
            return None
        if evaluate:
            n = int(evaluate[1])
            if n > 100:
                return None
            labels, values = ("exponential", "quadratic"), (Fraction(base**n), Fraction(n*n))
        else:
            multiplier = int(linear[2]) if linear else None
            if multiplier is not None and not 1 <= multiplier <= 100:
                return None
            n = next((i for i in range(1, 101)
                      if base**i > (multiplier*i if multiplier is not None else i*i)), None)
            if n is None:
                return None
            labels, values = ("n",), (Fraction(n),)
        if task.labels != labels:
            return Check("exponential_comparison", False, "The fields must identify the requested values.")
        return _numeric_answers(task, values, "exponential_comparison")
    except (ValueError, OverflowError):
        return None


def _validate_numeric_classifications(task: Task) -> Check | None:
    prompt = task.prompt
    linear = (re.fullmatch(r"Is y=([0-9x²^+\-]+) linear(?: on all real x)?\? Enter yes or no\.", prompt)
              or re.fullmatch(r"Is the function y=([0-9x²^+\-]+) linear over all real x\? Enter yes or no\.", prompt))
    multiple = re.fullmatch(r"Is (\d+) a multiple of (\d+)\? Enter yes or no\.", prompt)
    boundary = re.fullmatch(r"For y(<=|>=|<|>)([0-9x+\-]+), is boundary point \((-?\d+),(-?\d+)\) included\? Answer yes or no\.", prompt)
    radical_sum = re.fullmatch(r"Classify (-?\d+)\+sqrt\((\d+)\) as rational or irrational\.", prompt)
    radical_product = re.fullmatch(r"Classify (?:\((\d+/\d+)\)|(\d+))\*sqrt\((\d+)\) as rational or irrational\.", prompt)
    rational = re.fullmatch(r"Classify (\d+/\d+\+\d+/\d+) as rational or irrational\.", prompt)
    try:
        if linear:
            a, _, _ = _polynomial_coefficients(linear[1].replace("²", "^2"))
            labels, expected = ("yes or no",), "yes" if not a else "no"
        elif multiple:
            number, divisor = map(int, multiple.groups())
            if not divisor:
                return None
            labels, expected = ("answer",), "yes" if number % divisor == 0 else "no"
        elif boundary:
            slope, offset = _affine(boundary[2])
            if Fraction(boundary[4]) != slope * int(boundary[3]) + offset:
                return None
            labels, expected = ("included",), "yes" if boundary[1] in ("<=", ">=") else "no"
        elif radical_sum or radical_product or rational:
            if rational:
                _exact_expression(rational[1])
                is_rational = True
            else:
                if radical_sum:
                    coefficient, radicand = Fraction(1), int(radical_sum[2])
                else:
                    assert radical_product is not None
                    coefficient = _fraction(radical_product[1] or radical_product[2])
                    radicand = int(radical_product[3])
                root = math.isqrt(radicand)
                is_rational = not coefficient or root * root == radicand
            labels, expected = ("classification",), "rational" if is_rational else "irrational"
        else:
            return None
        if task.labels != labels:
            return Check("numeric_classification", False, "The field must identify the requested classification.")
        actual = task.answers[0].strip().lower()
        return Check("numeric_classification", actual == expected,
                     f"The independent classification is {expected}; authored {actual}.")
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None


def _validate_prompt_numeric_details(task: Task) -> Check | None:
    prompt = task.prompt
    natural = r"(\d+(?:\.\d+)?)"
    signed = r"(-?\d+(?:\.\d+)?)"
    sum_factor = re.fullmatch(r"In ([\d +]+) = g\(([\d +]+)\), find g\.", prompt)
    sum_table = re.fullmatch(rf"A table has cells ({_LIST})\. How many total observations\?", prompt)
    observations = re.fullmatch(rf"Data ({_LIST}): how many observations equal ({_NUMBER})\?", prompt)
    samples = re.fullmatch(rf"Samples give estimates ({_LIST})\. What is their range\?", prompt)
    temperatures = re.fullmatch(rf"Temperatures are {signed}°C and {signed}°C\. Find their difference in degrees\.", prompt)
    balance = re.fullmatch(rf"A balance of -\${natural} gains \${natural} then loses \${natural}\. Find the final balance\.", prompt)
    values = re.fullmatch(r"For n in \{(-?\d+(?:,-?\d+)+)\}, how many distinct values can n take\?", prompt)
    factor = re.fullmatch(r"In (\d+)\(([0-9a+\-]+)\), find the inner factor value when a=(-?\d+)\.", prompt)
    inner = re.fullmatch(r"In (\d+)\(([0-9x+\-]+)\), find the inner expression value when x=(-?\d+)\.", prompt)
    equation_sum = re.fullmatch(r"In E1: ([0-9xy+\-]+)=(-?\d+) and E2: ([0-9xy+\-]+)=(-?\d+), what is E1\+E2\? Give x coefficient, y coefficient, RHS\.", prompt)
    try:
        if sum_factor:
            left = _exact_expression(sum_factor[1])
            divisor = _exact_expression(sum_factor[2])
            if not divisor:
                return None
            labels, result = ("factor",), (left / divisor,)
        elif sum_table or observations or samples:
            match = sum_table or observations or samples
            assert match is not None
            numbers = _numbers(match[1])
            if len(numbers) > 40 or (sum_table and any(n < 0 or n.denominator != 1 for n in numbers)):
                return None
            if sum_table:
                labels, result = ("observations",), (sum(numbers, Fraction()),)
            elif observations:
                labels, result = ("count",), (Fraction(numbers.count(_fraction(observations[2]))),)
            else:
                labels, result = ("range",), (max(numbers) - min(numbers),)
        elif temperatures:
            first, second = map(_fraction, temperatures.groups())
            labels, result = ("degrees Celsius",), (abs(second - first),)
        elif balance:
            start, gain, loss = map(_fraction, balance.groups())
            labels, result = ("dollars",), (-start + gain - loss,)
        elif values:
            labels, result = ("values",), (Fraction(len({int(value) for value in values[1].split(",")})),)
        elif factor or inner:
            match = factor or inner
            assert match is not None
            expression, argument = match[2], int(match[3])
            labels = ("factor_value",) if factor else ("inner_value",)
            result = (_exact_expression(expression, "a" if factor else "x", Fraction(argument)),)
        elif equation_sum:
            a, b, constant1 = _linear_pair(equation_sum[1])
            c, d, constant2 = _linear_pair(equation_sum[3])
            labels, result = ("x_coefficient", "y_coefficient", "right_side"), (
                a + c, b + d, Fraction(int(equation_sum[2]) + int(equation_sum[4])) - constant1 - constant2)
        else:
            return None
        if task.labels != labels:
            return Check("prompt_numeric_details", False, "The fields must match the requested quantities.")
        return _numeric_answers(task, result, "prompt_numeric_details")
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None


def _validate_rate_models(task: Task) -> Check | None:
    prompt = task.prompt
    number = r"(\d+(?:\.\d+)?)"
    signed = r"(-?\d+(?:\.\d+)?)"
    point = rf"\({signed},{signed}\)"
    table = re.fullmatch(rf"A table has {point} and {point}\. Find the average rate of change between these points\.", prompt)
    graph = re.fullmatch(rf"A graph moves from {point} to {point}\. Find the average rate of change between these points\.", prompt)
    scatter = re.fullmatch(rf"A perfect scatter follows points {point},{point}\. Give slope\.", prompt)
    slope_pair = re.fullmatch(rf"Find the slopes of line A through {point},{point} and line B with rule y=([0-9x.\s+*/()\-]+)\.", prompt)
    tank = re.fullmatch(rf"A tank starts at {number} L and gains {number} L/min\. Amount after {number} min\?", prompt)
    culture = re.fullmatch(r"A culture starts at (\d+) and doubles each hour\. Find amount after (\d+) h\.", prompt)
    cyclist = re.fullmatch(rf"A cyclist travels {number} km in {number} h\. Give speed and distance after {number} h at that speed\.", prompt)
    recipe = re.fullmatch(rf"A recipe uses {number} g flour per batch\. For {number} batches, how many grams\?", prompt)
    grid = re.fullmatch(rf"A plot uses 1 grid square={number} m\. A point is {number} squares above zero; state its value\.", prompt)
    car = re.fullmatch(rf"A car uses {number} L per {number} km\. How many liters for {number} km at that rate\?", prompt)
    iqr = re.fullmatch(rf"Data A has IQR {number} and data B has IQR {number}\. Find how many units wider B's IQR is\.", prompt)
    distance = re.fullmatch(rf"A graph of distance in kilometers against hours starts at zero and has constant rate {number} km/h\. What y-value corresponds to one hour\?", prompt)
    linear = (re.fullmatch(r"For C\(n\)=([0-9n.\s+*/()\-]+) dollars, give rate and fixed fee\.", prompt)
              or re.fullmatch(r"C\(n\)=([0-9n.\s+*/()\-]+) dollars\. Give rate per item and fixed cost\.", prompt))
    line = re.fullmatch(r"For y=([0-9x.\s+*/()\-]+), give slope and intercept\.", prompt)
    constant = re.fullmatch(r"For y=([0-9x.\s+*/()\-]+), find k in y=kx\.", prompt)
    speed = re.fullmatch(r"A model d\(t\)=([0-9t.\s+*/()\-]+) gives distance rate in km/h\. Give rate\.", prompt)
    exponential = (re.fullmatch(rf"An exponential rule has value {number} at x=0 and {number} at x=2 with equal positive factors\. Give initial value and base\.", prompt)
                   or re.fullmatch(rf"Exponential values are {number} at n=0 and {number} at n=2, with the same positive factor at each step\. Give initial value and factor\.", prompt))
    try:
        if table or graph or scatter or slope_pair:
            match = table or graph or scatter or slope_pair
            assert match is not None
            x1, y1, x2, y2 = map(_fraction, match.groups()[:4])
            if x1 == x2:
                return None
            slope = (y2-y1) / (x2-x1)
            if slope_pair:
                other, _ = _affine(slope_pair[5])
                labels, values = ("slope_A", "slope_B"), (slope, other)
            else:
                labels, values = (("slope",) if scatter else ("rate",)), (slope,)
        elif tank:
            initial, rate, elapsed = map(_fraction, tank.groups())
            labels, values = ("volume_L",), (initial + rate * elapsed,)
        elif culture:
            initial, elapsed = map(int, culture.groups())
            if elapsed > 100:
                return None
            labels, values = ("amount",), (Fraction(initial * 2**elapsed),)
        elif cyclist:
            distance_km, hours, target = map(_fraction, cyclist.groups())
            if not hours:
                return None
            rate = distance_km / hours
            labels, values = ("speed_km_per_h", "distance_km"), (rate, rate * target)
        elif recipe or grid or car or iqr or distance:
            match = recipe or grid or car or iqr or distance
            assert match is not None
            numbers = tuple(map(_fraction, match.groups()))
            if recipe:
                labels, values = ("flour_g",), (numbers[0] * numbers[1],)
            elif grid:
                labels, values = ("height_m",), (numbers[0] * numbers[1],)
            elif car:
                if not numbers[1]:
                    return None
                labels, values = ("fuel_L",), (numbers[0] * numbers[2] / numbers[1],)
            elif iqr:
                if numbers[1] < numbers[0]:
                    return None
                labels, values = ("IQR_difference",), (numbers[1] - numbers[0],)
            else:
                labels, values = ("kilometers",), (numbers[0],)
        elif linear or line or constant or speed:
            match = linear or line or constant or speed
            assert match is not None
            variable = "n" if linear else "t" if speed else "x"
            coefficient, offset = _affine(match[1].replace(variable, "x"))
            if (constant or speed) and offset:
                return None
            labels = (("dollars_per_item", "fixed_dollars") if linear else ("slope", "intercept") if line
                      else ("constant",) if constant else ("speed_km_per_h",))
            values = (coefficient, offset) if linear or line else (coefficient,)
        elif exponential:
            initial, later = map(_fraction, exponential.groups())
            if initial <= 0 or later <= 0:
                return None
            ratio = later / initial
            base = Fraction(_perfect_root(ratio.numerator, 2), _perfect_root(ratio.denominator, 2))
            labels = ("initial_value", "base") if prompt.startswith("An exponential") else ("initial_value", "factor")
            values = (initial, base)
        else:
            return None
        if task.labels != labels:
            return Check("rate_model", False, "The fields must match the requested model quantities.")
        return _numeric_answers(task, values, "rate_model")
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None


def _validate_formula_models(task: Task) -> Check | None:
    prompt = task.prompt
    natural = r"(\d+(?:\.\d+)?)"
    integer = r"(\d+)"
    ball = re.fullmatch(r"A ball height is h\(t\)=([0-9t^+\-]+); when does it return to ground\? Give positive time\.", prompt)
    rectangle = re.fullmatch(rf"A rectangle has sides x and x\+{integer} and area {integer}\. Give positive x\.", prompt)
    population = re.fullmatch(rf"A population doubles each year from {integer}\. At which integer year is it {integer}\?", prompt)
    resistance = re.fullmatch(rf"From V=IR, calculate R when V={natural} and I={natural}\.", prompt)
    width = re.fullmatch(rf"From A=lw solve for w when A={natural} and l={natural}\.", prompt)
    travel = re.fullmatch(rf"If d=rt, find t for d={natural} km and r={natural} km/h\.", prompt)
    square_root = re.fullmatch(rf"Square area A=s\^2 with side s>=0; find side for A={integer}\.", prompt)
    square_area = (re.fullmatch(rf"A square has side {natural} m\. Find its area\.", prompt)
                   or re.fullmatch(rf"A square's area is A=s²\. Find the area when s={natural} meters\.", prompt))
    linear_coeff = re.fullmatch(r"In C=([0-9x.\s+*/()\-]+), identify the coefficient of x and the constant\.", prompt)
    quad_coeff = re.fullmatch(r"For h\(t\)=([0-9t^+\-]+), identify the coefficient of t\^2 and the constant\.", prompt)
    intercepts = re.fullmatch(r"For y=([0-9x.\s+*/()\-]+), give both intercepts\.", prompt)
    shared = re.fullmatch(rf"For x\+y={integer} and x=y, find y\.", prompt)
    compounded = re.fullmatch(rf"For {natural}\({natural}\)\^(\d+), give the compounded factor \(\2\)\^\3 and the final amount\.", prompt)
    rounded_account = re.fullmatch(rf"An account has \${natural} multiplied by \({natural}\)\^(\d+)\. Give multiplier to 3 decimals and amount to cents\.", prompt)
    yearly = re.fullmatch(rf"A two-year growth factor is {natural}, with the same positive factor each year\. Give the per-year factor\.", prompt)
    try:
        if compounded or rounded_account:
            match = compounded or rounded_account
            assert match is not None
            initial, factor = _fraction(match[1]), _fraction(match[2])
            exponent = int(match[3])
            if initial <= 0 or factor <= 0 or exponent > 100:
                return None
            multiplier = _exact_expression(f"({match[2]})^({exponent})")
            amount = initial * multiplier
            if rounded_account:
                multiplier = Fraction((multiplier * 1000 + Fraction(1, 2)) // 1, 1000)
                amount = Fraction((amount * 100 + Fraction(1, 2)) // 1, 100)
            labels, values = (("multiplier" if rounded_account else "factor"), "amount_dollars"), (multiplier, amount)
        elif yearly:
            total = _fraction(yearly[1])
            if total <= 1:
                return None
            root = Fraction(_perfect_root(total.numerator, 2), _perfect_root(total.denominator, 2))
            labels, values = ("factor",), (root,)
        elif ball:
            a, b, c = _quadratic(ball[1].replace("t", "x"))
            if a >= 0 or b <= 0 or c != 0:
                return None
            roots = _quadratic_roots(a, b, c)
            positive = [root for root in roots if root > 0]
            if len(positive) != 1:
                return None
            labels, values = ("time_s",), (positive[0],)
        elif rectangle:
            offset, area = map(int, rectangle.groups())
            if area <= 0:
                return None
            roots = _quadratic_roots(Fraction(1), Fraction(offset), Fraction(-area))
            positive = [root for root in roots if root > 0 and root + offset > 0]
            if len(positive) != 1:
                return None
            labels, values = ("x_m",), (positive[0],)
        elif population:
            start, target = map(int, population.groups())
            if start <= 0 or target < start:
                return None
            year = next((i for i in range(101) if start * 2**i == target), None)
            if year is None:
                return None
            labels, values = ("years",), (Fraction(year),)
        elif resistance or width or travel:
            match = resistance or width or travel
            assert match is not None
            amount, divisor = map(_fraction, match.groups())
            if divisor <= 0:
                return None
            labels = ("resistance_ohms",) if resistance else ("width_m",) if width else ("time_h",)
            values = (amount / divisor,)
        elif square_root:
            labels, values = ("side_m",), (Fraction(_perfect_root(int(square_root[1]), 2)),)
        elif square_area:
            side = _fraction(square_area[1])
            if side <= 0:
                return None
            labels = ("square meters",) if prompt.startswith("A square's") else ("area_m2",)
            values = (side * side,)
        elif linear_coeff:
            a, b = _affine(linear_coeff[1])
            labels, values = ("coefficient", "constant"), (a, b)
        elif quad_coeff:
            a, _, c = _quadratic(quad_coeff[1].replace("t", "x"))
            labels, values = ("quadratic_coefficient", "constant"), (a, c)
        elif intercepts:
            slope, offset = _affine(intercepts[1])
            if not slope:
                return None
            labels, values = ("x_intercept", "y_intercept"), (-offset / slope, offset)
        elif shared:
            labels, values = ("y",), (Fraction(int(shared[1]), 2),)
        else:
            return None
        if task.labels != labels:
            return Check("formula_model", False, "The fields must identify the requested quantities.")
        return _numeric_answers(task, values, "formula_model")
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None


def _validate_equation_reasoning(task: Task) -> Check | None:
    prompt = task.prompt
    linear = r"[0-9x.\s+*/()\-]+"
    pair = r"[0-9xy+\-]+"
    substitution = re.fullmatch(rf"For ({pair})=({pair}) and x=(-?\d+), find y\.", prompt)
    validity = re.fullmatch(rf"A student changes ({linear})=({linear}) to x=(-?\d+(?:/\d+)?)\. Is the operation valid\? Answer yes or no\.", prompt)
    inequality = re.fullmatch(rf"Solve ({linear})(<=|>=|<|>)({linear}); give boundary and direction symbol\.", prompt)
    identity = re.fullmatch(r"A fee equation ([0-9n.\s+*/()\-]+)=([0-9n.\s+*/()\-]+) describes the same amount on both sides\. Enter 0, 1, or 2 for infinitely many real solutions\.", prompt)
    try:
        if substitution:
            a, b, c = _linear_pair(substitution[1])
            d, e, f = _linear_pair(substitution[2])
            if b == e:
                return None
            x = Fraction(int(substitution[3]))
            label, value = ("y",), (f - c - (a - d) * x) / (b - e)
        elif validity:
            a, b = _affine(validity[1])
            c, d = _affine(validity[2])
            if a == c:
                return None
            expected = "yes" if _fraction(validity[3]) == (d - b) / (a - c) else "no"
            if task.labels != ("valid",):
                return Check("equation_reasoning", False, "The field must request the validity of the operation.")
            actual = task.answers[0].strip().lower()
            return Check("equation_reasoning", actual == expected,
                         f"The independently solved equation gives {expected}; authored {actual}.")
        elif inequality:
            a, b = _affine(inequality[1])
            c, d = _affine(inequality[3])
            if a == c:
                return None
            boundary = (d - b) / (a - c)
            operator = inequality[2]
            direction = operator if a > c else {"<": ">", "<=": ">=", ">": "<", ">=": "<="}[operator]
            if task.labels != ("boundary", "direction") or len(task.answers) != 2:
                return Check("equation_reasoning", False, "The fields must request the boundary and direction.")
            try:
                valid = _fraction(task.answers[0].strip()) == boundary and task.answers[1].strip() == direction
            except (ValueError, ZeroDivisionError):
                valid = False
            return Check("equation_reasoning", valid, f"The independently solved inequality is x{direction}{boundary}.")
        elif identity:
            a, b = _affine(identity[1].replace("n", "x"))
            c, d = _affine(identity[2].replace("n", "x"))
            if (a, b) != (c, d):
                return None
            label, value = ("classification",), Fraction(2)
        else:
            return None
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None
    if task.labels != label:
        return Check("equation_reasoning", False, "The field must identify the requested quantity.")
    return _numeric_answers(task, (value,), "equation_reasoning")


def _validate_linear_word_problems(task: Task) -> Check | None:
    prompt = task.prompt
    number = r"(\d+(?:\.\d+)?)"
    integer = r"(\d+)"
    expression = r"([0-9x.\s+*/()\-]+)"
    plans = (re.fullmatch(rf"A plan costs {expression} dollars and another costs {expression} dollars\. At equal cost, find x\.", prompt)
             or re.fullmatch(rf"Two plans cost {expression} and {expression} dollars\. At equal cost, find x\.", prompt))
    tickets = re.fullmatch(rf"Two ticket types total {integer} tickets; adult tickets are {integer} more than child tickets\. How many adult tickets\?", prompt)
    rate_difference = re.fullmatch(rf"Plan A costs \${number} per mile; plan B costs \${number} per mile\. How much greater is B's rate\?", prompt)
    residual = re.fullmatch(rf"A model predicts {number} cm but a plant measures {number} cm\. Find observed minus predicted\.", prompt)
    visits = re.fullmatch(rf"A \${number} fee plus \${number} per visit totals \${number}\. Find visits\.", prompt)
    budget = re.fullmatch(rf"A budget allows at most \${number}; tickets cost \${number} each\. Maximum whole tickets\?", prompt)
    seats = re.fullmatch(rf"At most {integer} seats; {integer} are occupied\. Maximum additional people\?", prompt)
    class_size = re.fullmatch(rf"A class needs at least {integer} students; {integer} enrolled\. Minimum additions\?", prompt)
    taxi = re.fullmatch(rf"A taxi charges a \${number} start fee and \${number} per mile\. Find cost for {number} miles\.", prompt)
    club = re.fullmatch(rf"A club has {integer} members and gains {integer} each week\. How many after {integer} weeks\?", prompt)
    tank = re.fullmatch(rf"A tank starts with {number} L and loses {number} L/min\. How much after {number} min\?", prompt)
    printer = re.fullmatch(rf"A print shop charges \${number} setup plus \${number} per page\. Cost for {integer} pages\?", prompt)
    subscription = re.fullmatch(rf"A plan costs {number} dollars per month plus {number} dollars setup\. Cost after {integer} months\?", prompt)
    fixed = re.fullmatch(rf"Fixed cost \${number} plus \${number}n variable cost\. Find total at n={integer}\.", prompt)
    candle = re.fullmatch(rf"A candle loses {number} cm/h from {number} cm\. How many hours until {number} cm\?", prompt)
    worker = re.fullmatch(rf"A worker earns \${number}/h\. Pay for {number} h\?", prompt)
    try:
        if plans:
            a, b = _affine(plans[1])
            c, d = _affine(plans[2])
            if a == c:
                return None
            value = (d - b) / (a - c)
            if value < 0 or a * value + b < 0:
                return None
            label = "input value"
        elif tickets:
            total, difference = map(int, tickets.groups())
            if difference <= 0 or total < difference or (total + difference) % 2:
                return None
            label, value = "tickets", Fraction((total + difference) // 2)
        elif rate_difference or residual:
            match = rate_difference or residual
            assert match is not None
            first, second = map(_fraction, match.groups())
            if rate_difference and (first <= 0 or second <= first):
                return None
            label = "dollar per mile" if rate_difference else "centimeters"
            value = second - first
        elif visits:
            fee, rate, total = map(_fraction, visits.groups())
            if rate <= 0 or total < fee:
                return None
            value = (total - fee) / rate
            if value.denominator != 1:
                return None
            label = "visits"
        elif budget:
            total, cost = map(_fraction, budget.groups())
            if cost <= 0:
                return None
            label, value = "tickets", Fraction(total // cost)
        elif seats or class_size:
            match = seats or class_size
            assert match is not None
            limit, present = map(int, match.groups())
            if seats and present > limit:
                return None
            label, value = ("people" if seats else "students"), Fraction(max(0, limit - present))
        elif taxi or club or tank or printer or subscription or fixed:
            match = taxi or club or tank or printer or subscription or fixed
            assert match is not None
            first, second, count = map(_fraction, match.groups())
            if subscription:
                first, second = second, first
            value = first + (-second if tank else second) * count
            if value < 0:
                return None
            label = ("members" if club else "liters" if tank else "cost_dollars")
        elif candle:
            rate, start, target = map(_fraction, candle.groups())
            if rate <= 0 or target > start:
                return None
            label, value = "hours", (start - target) / rate
        elif worker:
            rate, time = map(_fraction, worker.groups())
            label, value = "pay_dollars", rate * time
        else:
            return None
        if task.labels != (label,):
            return Check("linear_word_problem", False, "The field must identify the requested quantity.")
        return _numeric_answers(task, (value,), "linear_word_problem")
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None


def _validate_linear_contexts(task: Task) -> Check | None:
    prompt = task.prompt
    number = r"(-?\d+(?:\.\d+|/\d+)?)"
    positive = r"(\d+(?:\.\d+|/\d+)?)"
    point = rf"\({number},{number}\)"
    expression = r"([0-9x.\s+*/()\-]+)"
    tank_multi = re.fullmatch(rf"A water tank starts with {positive} liters and gains {positive} liters per minute at a constant rate\. Enter the slope, intercept, and amount after {positive} minutes\.", prompt)
    tank = (re.fullmatch(rf"A tank starts at {positive} liters and gains {positive} liters per minute\. Find the amount after {positive} minutes\.", prompt)
            or re.fullmatch(rf"A tank starts at {positive} L and adds {positive} L/min\. Volume after {positive} min\?", prompt)
            or re.fullmatch(rf"A tank starts at {positive} L and gains {positive} L/min\. Find volume at {positive} min\.", prompt))
    origin = re.fullmatch(rf"A line through the origin contains {point}\. Find the slope and the y-value when x={number}\.", prompt)
    output_change = re.fullmatch(rf"A graph's output falls from {number} to {number}\. Find the change in output\.", prompt)
    data_change = re.fullmatch(rf"Plot data include {point}, {point}, {point}, {point}\. Enter the change in y from the first to the last point\.", prompt)
    observed = re.fullmatch(rf"A model y={expression} predicts a value at x={number}\. An observed value there is {number}\. Enter the prediction and observed minus predicted\.", prompt)
    taxi = re.fullmatch(rf"A taxi model charges \${positive} plus \${positive} per mile\. Enter its predicted price for {positive} miles and the difference observed minus predicted if the actual price is \${positive}\.", prompt)
    evaluate = re.fullmatch(rf"For y={expression}, find the output when x={number}\.", prompt)
    initial = re.fullmatch(rf"For y={expression}, find the initial value\.", prompt)
    rate = (re.fullmatch(rf"For y={expression}, find the constant rate\.", prompt)
            or re.fullmatch(rf"For y={expression}, find the slope\.", prompt))
    try:
        if tank_multi or tank:
            match = tank_multi or tank
            assert match is not None
            start, gain, time = map(_fraction, match.groups())
            if start < 0 or gain <= 0 or time < 0:
                return None
            value = start + gain * time
            if tank_multi:
                labels = ("liters per minute", "starting liters", f"liters after {match[3]} minutes")
                values = (gain, start, value)
            else:
                labels = ("liters",) if "liters and gains" in prompt else ("volume_L",)
                values = (value,)
        elif origin:
            x, y, target = map(_fraction, origin.groups())
            if not x:
                return None
            gradient = y / x
            labels, values = ("slope", f"y at {origin[3]}"), (gradient, gradient * target)
        elif output_change:
            before, after = map(_fraction, output_change.groups())
            if before <= after:
                return None
            labels, values = ("change",), (after - before,)
        elif data_change:
            points = tuple(map(_fraction, data_change.groups()))
            labels, values = ("change in y",), (points[7] - points[1],)
        elif observed:
            coefficient, constant = _affine(observed[1])
            x, actual = _fraction(observed[2]), _fraction(observed[3])
            predicted = coefficient * x + constant
            labels, values = ("prediction", "observed minus predicted"), (predicted, actual - predicted)
        elif taxi:
            fixed, per_mile, miles, actual = map(_fraction, taxi.groups())
            if fixed < 0 or per_mile <= 0 or miles < 0 or actual < 0:
                return None
            predicted = fixed + per_mile * miles
            labels, values = ("predicted dollars", "observed minus predicted dollars"), (predicted, actual - predicted)
        elif evaluate:
            coefficient, constant = _affine(evaluate[1])
            labels, values = ("output",), (coefficient * _fraction(evaluate[2]) + constant,)
        elif initial:
            _, constant = _affine(initial[1])
            labels = ("intercept",) if task.labels == ("intercept",) else ("initial value",)
            values = (constant,)
        elif rate:
            coefficient, _ = _affine(rate[1])
            labels = ("slope",) if "the slope" in prompt else ("rate",)
            values = (coefficient,)
        else:
            return None
        if task.labels != labels:
            return Check("linear_context", False, "The fields must identify the requested quantities.")
        return _numeric_answers(task, values, "linear_context")
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None


def _validate_polynomial_prompt(task: Task) -> Check | None:
    prompt = task.prompt
    linear = re.fullmatch(r"([0-9x.\s+*/()^\-]+): give x coefficient and constant\.", prompt)
    quadratic = (re.fullmatch(r"([0-9x.\s+*/()^\-]+): give x\^2 coefficient, x coefficient, constant\.", prompt)
                 or re.fullmatch(r"([0-9x.\s+*/()^\-]+): give x\^2, x, and constant coefficients\.", prompt))
    match = linear or quadratic
    if not match:
        return None
    try:
        a, b, c = _polynomial_coefficients(match[1])
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None
    if linear:
        if a:
            return None
        labels, values = ("x_coefficient", "constant"), (b, c)
    else:
        labels, values = ("x2_coefficient", "x_coefficient", "constant"), (a, b, c)
    if task.labels != labels:
        return Check("polynomial_coefficients", False, "The fields must request the specified coefficients.")
    return _numeric_answers(task, values, "polynomial_coefficients")


def _validate_linear_choices(task: Task) -> Check | None:
    expression = r"[0-9x.\s+*/()\-]+"
    choices = rf"{_NUMBER}, {_NUMBER}, {_NUMBER}"
    prompt = task.prompt
    classification = re.fullmatch(rf"How many solutions does ({expression})=({expression}) have\? Enter 0, 1, or 2 for infinitely many\.", prompt)
    equation = re.fullmatch(rf"From ({choices}), which value solves ({expression})=({expression})\?", prompt)
    box = re.fullmatch(rf"A box holds x tokens; ({expression})=({expression})\. From ({choices}), which value works\?", prompt)
    inequality = re.fullmatch(rf"From ({choices}), which single value makes ({expression})([<>])({expression}) true\?", prompt)
    numeric = re.fullmatch(rf"From ({choices}), which single number is (greater than|less than) ({_NUMBER})\?", prompt)
    height = re.fullmatch(rf"A ride requires height greater than ({_NUMBER}) cm\. From ({choices}), which height qualifies\?", prompt)
    reversed_inequality = re.fullmatch(rf"For ({expression})([<>])({expression}), which single value from ({choices}) works\?", prompt)
    try:
        if classification:
            a, b = _affine(classification[1])
            c, d = _affine(classification[2])
            value = Fraction(1 if a != c else 2 if b == d else 0)
            label, family = "classification", "linear_solution_count"
        else:
            if equation:
                options_text, left, operator, right = equation[1], equation[2], "=", equation[3]
                label = "solution"
            elif box:
                options_text, left, operator, right = box[3], box[1], "=", box[2]
                label = "tokens"
            elif inequality:
                options_text, left, operator, right = inequality[1], inequality[2], inequality[3], inequality[4]
                label = "solution"
            elif numeric:
                options_text, left, operator, right = numeric[1], "x", ">" if numeric[2] == "greater than" else "<", numeric[3]
                label = "number"
            elif height:
                options_text, left, operator, right = height[2], "x", ">", height[1]
                label = "centimeters"
            elif reversed_inequality:
                options_text, left, operator, right = reversed_inequality[4], reversed_inequality[1], reversed_inequality[2], reversed_inequality[3]
                label = "number"
            else:
                return None
            options = tuple(_fraction(option) for option in options_text.split(", "))
            if len(set(options)) != len(options) or (label in ("tokens", "centimeters") and min(options) < 0):
                return None
            if box and any(option.denominator != 1 for option in options):
                return None
            a, b = _affine(left)
            c, d = _affine(right)
            if height and (c or d <= 0):
                return None
            selected: list[Fraction] = []
            for option in options:
                lhs, rhs = a * option + b, c * option + d
                if (operator == "=" and lhs == rhs) or (operator == "<" and lhs < rhs) or (operator == ">" and lhs > rhs):
                    selected.append(option)
            if len(selected) != 1:
                return None
            value, family = selected[0], "linear_choice"
        if task.labels != (label,):
            return Check(family, False, "The field must identify the requested quantity.")
        return _numeric_answers(task, (value,), family)
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None


def _validate_linear_prompt(task: Task) -> Check | None:
    expression = r"([0-9x.\s+*/()\-]+)"
    number = r"(-?\d+(?:\.\d+|/\d+)?)"
    evaluation = re.fullmatch(rf"At x={number}, find the (?:value of|difference) {expression}\.", task.prompt)
    boundary = re.fullmatch(rf"For {expression}[<>]{expression}, enter the boundary value(?: of x)?\.", task.prompt)
    try:
        if evaluation:
            x = _fraction(evaluation[1])
            coefficient, constant = _affine(evaluation[2])
            result = coefficient * x + constant
            label = "difference" if "find the difference" in task.prompt else "value"
            family = "linear_prompt_evaluation"
        elif boundary:
            a, b = _affine(boundary[1])
            c, d = _affine(boundary[2])
            if a == c:
                return None
            result = (d - b) / (a - c)
            label, family = "boundary", "linear_inequality_boundary"
        else:
            return None
        if task.labels != (label,):
            return Check(family, False, "The field must identify the requested quantity.")
        return _numeric_answers(task, (result,), family)
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None


def _validate_signed_contexts(task: Task) -> Check | None:
    prompt = task.prompt
    positive = r"(\d+(?:\.\d+|/\d+)?)"
    signed = r"(-?\d+(?:\.\d+|/\d+)?)"

    def magnitude(text: str) -> Fraction:
        value = _fraction(text)
        if value <= 0:
            raise ValueError("expected a positive magnitude")
        return value

    try:
        below = re.fullmatch(rf"A temperature is {positive} degrees below zero\. Enter its signed value\.", prompt)
        withdrawal = re.fullmatch(rf"A deposit of \${positive} is positive\. Enter a \${positive} withdrawal as a signed change\.", prompt)
        elevator = re.fullmatch(rf"An elevator labels ground level zero and upward positive\. Enter the level {positive} floors above ground\.", prompt)
        opposite = re.fullmatch(rf"A position is {positive} meters left of zero\. Give the opposite signed position\. It is to the right\.", prompt)
        quadrant = re.fullmatch(rf"Enter the quadrant number for \({signed},{signed}\)\.", prompt)
        reflection = re.fullmatch(rf"A marker at \({signed},{signed}\) is reflected across the y-axis\. Enter its new x-coordinate\.", prompt)
        midpoint = re.fullmatch(rf"What number is halfway between {signed} and {signed}\?", prompt)
        diver = (re.fullmatch(rf"A diver is at {signed} meters\. How many meters below zero is that\?", prompt)
                 or re.fullmatch(rf"A diver is at {signed} meters relative to the surface\. How far below the surface\?", prompt))
        coordinates = re.fullmatch(rf"A point is {positive} units left and {positive} units up from the origin\. Enter its x-coordinate\.", prompt)
        balances = re.fullmatch(rf"A debt is represented by {signed} dollars and a credit by {signed} dollars\. Which signed balance is greater\?", prompt)
        debts = re.fullmatch(rf"Which debt is larger in magnitude, a balance of {signed} or {signed} dollars\? Enter its magnitude\.", prompt)
        depths = re.fullmatch(rf"A diver is at {signed} meters and another at {signed} meters\. What is the deeper diver's depth below the surface\?", prompt)
        cancel_gain = re.fullmatch(rf"What change cancels a gain of {positive}\?", prompt)
        account = re.fullmatch(rf"An account loses \${positive} and then gains \${positive}\. Find the net change\.", prompt)
        additive_inverse = re.fullmatch(rf"What number added to {signed} gives zero\?", prompt)
        submarine = re.fullmatch(rf"A submarine at {signed} m rises {positive} m\. Find its new position\.", prompt)
        temperature_change = re.fullmatch(rf"A temperature decreases {positive}°C each hour for {positive} hours\. Find its signed change\.", prompt)
        loss = re.fullmatch(rf"A \${positive} loss is shared equally by {positive} people\. Find each person's signed share\.", prompt)
        rate = re.fullmatch(rf"A change of {signed} meter per minute lasts {positive} minutes\. Find total change\.", prompt)
        descent = re.fullmatch(rf"A diver at {signed} meters descends {positive} meters\. Find the new position\.", prompt)
        if prompt == "With sea level as zero, what signed elevation means at sea level?":
            label, value = "meters", Fraction(0)
        elif below:
            label, value = "degrees", -magnitude(below[1])
        elif withdrawal:
            magnitude(withdrawal[1])
            label, value = "dollars", -magnitude(withdrawal[2])
        elif elevator:
            floors = magnitude(elevator[1])
            if floors.denominator != 1:
                return None
            label, value = "floors", floors
        elif opposite:
            label, value = "meters", magnitude(opposite[1])
        elif quadrant:
            x, y = map(_fraction, quadrant.groups())
            if not x or not y:
                return None
            label, value = "quadrant number", Fraction(1 if x > 0 and y > 0 else
                                                        2 if x < 0 and y > 0 else
                                                        3 if x < 0 else 4)
        elif reflection:
            x, _ = map(_fraction, reflection.groups())
            label, value = "x-coordinate", -x
        elif midpoint:
            a, b = map(_fraction, midpoint.groups())
            label, value = "number", (a + b) / 2
        elif diver:
            position = _fraction(diver[1])
            if position >= 0:
                return None
            label, value = "meters", -position
        elif coordinates:
            magnitude(coordinates[2])
            label, value = "x-coordinate", -magnitude(coordinates[1])
        elif balances:
            debt, credit = map(_fraction, balances.groups())
            if debt >= 0 or credit <= 0:
                return None
            label, value = "dollars", max(debt, credit)
        elif debts:
            a, b = map(_fraction, debts.groups())
            if a >= 0 or b >= 0 or a == b:
                return None
            label, value = "dollars", max(-a, -b)
        elif depths:
            a, b = map(_fraction, depths.groups())
            if a >= 0 or b >= 0:
                return None
            label, value = "meters", -min(a, b)
        elif cancel_gain:
            label, value = "change", -magnitude(cancel_gain[1])
        elif account:
            label, value = "dollars", magnitude(account[2]) - magnitude(account[1])
        elif additive_inverse:
            label, value = "number", -_fraction(additive_inverse[1])
        elif submarine:
            label, value = "meters", _fraction(submarine[1]) + magnitude(submarine[2])
        elif temperature_change:
            label, value = "degrees Celsius", -magnitude(temperature_change[1]) * magnitude(temperature_change[2])
        elif loss:
            people = magnitude(loss[2])
            if people.denominator != 1:
                return None
            label, value = "dollars", -magnitude(loss[1]) / people
        elif rate:
            label, value = "meters", _fraction(rate[1]) * magnitude(rate[2])
        elif descent:
            label, value = "meters", _fraction(descent[1]) - magnitude(descent[2])
        else:
            return None
        if task.labels != (label,):
            return Check("signed_context", False, "The field must identify the requested quantity.")
        return _numeric_answers(task, (value,), "signed_context")
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _validate_numeric_contexts(task: Task) -> Check | None:
    prompt = task.prompt
    if prompt == "Convert unit estimates.":
        values: list[Fraction] = []
        for label in task.labels:
            conversion = re.fullmatch(r"(\d+) (ft|kg|L|hours|m|cm) in (inches|grams|milliliters|minutes|centimeters|cm|meters)", label)
            if not conversion:
                return None
            destination = "centimeters" if conversion[3] == "cm" else conversion[3]
            rate = _CONVERSIONS.get((conversion[2], destination))
            if rate is None:
                return None
            values.append(Fraction(int(conversion[1])) * rate)
        return _numeric_answers(task, tuple(values), "unit_conversion")
    number = r"-?\d+(?:\.\d+|/\d+)?"
    positive = r"\d+(?:\.\d+|/\d+)?"
    signed = r"[+-]?\d+(?:\.\d+|/\d+)?"
    measurements = re.fullmatch(rf"Add ({positive}), ({positive}), and ({positive}) from the plot\.", prompt)
    buoys = re.fullmatch(r"Two buoys at \((-?\d+),(-?\d+)\) and \((-?\d+),(-?\d+)\) are one kilometer apart per grid unit\. How far apart are they\?", prompt)
    tickets = re.fullmatch(rf"Tickets cost \$({positive}) each\. What does ({positive})n equal when n=({positive})\?", prompt)
    ribbon = re.fullmatch(rf"A ribbon has x meters; after adding ({positive}) meter it measures ({positive}) meters\. Find x\.", prompt)
    changes = re.fullmatch(rf"A balance changes by ({signed}), ({signed}) and ({signed}) dollars\. Find the net change\.", prompt)
    lights = re.fullmatch(r"Two lights flash together now, then every (\d+) and (\d+) seconds respectively\. How many seconds until they next flash together\?", prompt)
    tank = re.fullmatch(rf"A tank stays at ({positive}) liters from minute ({positive}) to minute ({positive})\. Find its rate of change\.", prompt)
    division = re.fullmatch(rf"For ({number})\(x([+-]\d+)\)=({number}), after dividing both sides by ({number}), what right side remains\?", prompt)
    routes = re.fullmatch(r"Random samples of two routes average (\d+) and (\d+) minutes\. Which sample is slower on average\? Enter 1 for the first, 2 for the second\.", prompt)
    bicycles = re.fullmatch(r"How many wheels are on (\d+) bicycles\?", prompt)
    scores = re.fullmatch(r"(One|Two|Three|Four|Five|Six|Seven|Eight|Nine|Ten) players each report one score\. How many scores are recorded\?", prompt)
    ticks = re.fullmatch(r"On a line marked in (halves|thirds|fourths|fifths|sixths|sevenths|eighths|ninths|tenths), what number is (one|two|three|four|five|six|seven|eight|nine|ten) ticks (right|left) of 0\?", prompt)
    try:
        if measurements:
            label, value = "units", sum(map(_fraction, measurements.groups()), Fraction())
        elif buoys:
            x1, y1, x2, y2 = map(int, buoys.groups())
            if x1 != x2 and y1 != y2:
                return None
            label, value = "kilometers", Fraction(abs(x2 - x1) + abs(y2 - y1))
        elif tickets:
            cost, coefficient, count = map(_fraction, tickets.groups())
            if cost != coefficient:
                return None
            label, value = "dollars", cost * count
        elif ribbon:
            added, total = map(_fraction, ribbon.groups())
            if added > total:
                return None
            label, value = "meters", total - added
        elif changes:
            label, value = "dollars", sum((_fraction(item.lstrip("+")) for item in changes.groups()), Fraction())
        elif lights:
            first, second = map(int, lights.groups())
            if not first or not second:
                return None
            label, value = "seconds", Fraction(first * second // math.gcd(first, second))
        elif tank:
            volume, first, last = map(_fraction, tank.groups())
            if volume < 0 or first >= last:
                return None
            label, value = "liters per minute", Fraction(0)
        elif division:
            coefficient, _, right, divisor = division.groups()
            if not _fraction(divisor) or _fraction(coefficient) != _fraction(divisor):
                return None
            label, value = "right_side", _fraction(right) / _fraction(divisor)
        elif routes:
            first, second = map(int, routes.groups())
            if first == second:
                return None
            label, value = "sample number", Fraction(1 if first > second else 2)
        elif bicycles:
            label, value = "wheels", Fraction(2 * int(bicycles[1]))
        elif scores:
            words = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5,
                     "Six": 6, "Seven": 7, "Eight": 8, "Nine": 9, "Ten": 10}
            label, value = "scores", Fraction(words[scores[1]])
        elif ticks:
            denominators = {"halves": 2, "thirds": 3, "fourths": 4, "fifths": 5, "sixths": 6,
                            "sevenths": 7, "eighths": 8, "ninths": 9, "tenths": 10}
            numerators = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                          "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
            label = "number"
            value = Fraction(numerators[ticks[2]] * (1 if ticks[3] == "right" else -1), denominators[ticks[1]])
        else:
            return None
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    if task.labels != (label,):
        return Check("numeric_context", False, "The field must identify the requested quantity.")
    return _numeric_answers(task, (value,), "numeric_context")


def _validate_repeated_unit_count(task: Task) -> Check | None:
    match = re.fullmatch(
        r"A [a-z]+ is covered end-to-end by equal tiles with no gaps or overlaps: "
        r"((?:\[unit\])+)\. How many tiles long is it\?", task.prompt)
    if match is None:
        return None
    if task.labels != ("tiles",):
        return Check("repeated_unit_count", False, "The field must request the number of tiles.")
    return _numeric_answers(task, (Fraction(match[1].count("[unit]")),), "repeated_unit_count")


def _validate_arithmetic_stories(task: Task) -> Check | None:
    number = r"(\d+(?:\.\d+|/\d+)?)"
    integer = r"(\d+)"
    patterns = (
        (rf"{integer} carts hold {integer} boxes each\. How many boxes\?", "boxes", "multiply"),
        (rf"{integer} teams have {integer} flags per team\. Total flags\?", "flags", "multiply"),
        (rf"A rack has {integer} rows of {integer} books\. Total\?", "books", "multiply"),
        (rf"A tray has {integer} rows of {integer} cups\. How many cups\?", "cups", "multiply"),
        (rf"How many groups of {integer} fit in {integer}\?", "groups", "whole_groups"),
        (rf"{integer} objects are arranged in rows of {integer}\. How many rows\?", "rows", "divide_whole"),
        (rf"How many rows of {integer} are in {integer} objects\?", "rows", "whole_groups"),
        (rf"A {number} cm ribbon is cut into {integer} equal pieces\. Length each\?", "centimeters", "divide"),
        (rf"A {integer} cm ribbon is joined to a {integer} cm ribbon\. What is the combined length in cm\?", "centimeters", "add"),
        (rf"A {integer} cm ribbon has {integer} cm cut off\. How much ribbon remains in cm\?", "centimeters", "subtract"),
        (rf"A path is {integer} m long and an extra {integer} m is added\. How long is the path in m\?", "meters", "add"),
        (rf"A {integer} cm rope is shortened by {integer} cm\. How long is the rope now in cm\?", "centimeters", "subtract"),
        (rf"A {number} cm strip is repeated {integer} times\. Total length\?", "centimeters", "multiply"),
        (rf"A class has {integer} pencils and buys {integer} packs of {integer}\. New total\?", "pencils", "add_product"),
        (rf"Estimate then calculate: {integer} tickets plus {integer} tickets, split equally into {integer} prizes\. Tickets each\?", "tickets", "divide_sum_whole"),
        (rf"A ribbon is {number} cm long; a second is {number} cm longer\. Second length\?", "centimeters", "add"),
        (rf"A plant is {number} cm tall\. Another is {number} times as tall\. Height\?", "centimeters", "multiply"),
        (rf"A {number} cm rope is {number} times a short rope\. Find short length\.", "centimeters", "divide"),
        (rf"A banner is {integer} times as long as a {integer} cm strip\. How long is the banner\?", "centimeters", "multiply"),
        (rf"A {integer} cm ribbon is {integer} times as long as a shorter ribbon\. How long is the shorter ribbon\?", "centimeters", "divide_whole"),
        (rf"A sapling is {integer} meters tall and a tree is {integer} meters tall\. How many times as tall is the tree as the sapling\?", "factor", "whole_groups"),
        (rf"A rope is {integer} m long\. Another rope is {integer} times as long\. How long is the other rope\?", "meters", "multiply"),
        (rf"A club buys {integer} packs of {integer} markers and gives away {integer}\. How many remain\?", "markers", "subtract_product"),
        (rf"A library has {integer} shelves of {integer} books, then receives {integer}\. Total\?", "books", "add_to_product"),
        (rf"Pack {integer} boxes of {integer} oranges and sell {integer}\. Remaining oranges\?", "oranges", "subtract_product"),
        (rf"A shop packs {integer} boxes of {integer} oranges and sells {integer}\. Remaining\?", "oranges", "subtract_product"),
        (rf"A {integer}-page book is read {integer} pages daily for {integer} days\. Pages left\?", "pages", "subtract_from"),
        (rf"A bar has {integer} marks, each worth {integer} tickets\. Find the total\.", "tickets", "multiply"),
        (rf"Red shows {integer} votes and green shows {integer}\. How many more red votes\?", "votes", "subtract"),
        (rf"A chart shows {integer} books Monday and {integer} Tuesday\. How many total\?", "books", "add"),
        (rf"A bird has {integer} eggs\. {integer} more egg joins the nest\. How many eggs are there now\?", "eggs", "add"),
        (rf"A jug holds {number} L and another {number} L\. Total\?", "liters", "add"),
        (rf"A {number} g bag loses {number} g\. Remaining mass\?", "grams", "subtract"),
        (rf"Four bottles each hold {number} L\. Total capacity\?", "liters", "quadruple"),
        (rf"Share {number} kg equally among {integer} bins\. Amount per bin\?", "kilograms", "divide"),
        (rf"A walk is {number} km and a ride is {number} km\. Total distance\?", "kilometers", "add"),
        (rf"A {number} kg bag loses {number} g\. How many grams remain\?", "grams", "kg_subtract_grams"),
        (rf"Three tickets cost \${number} each\. Find the total cost\.", "dollars", "triple"),
        (rf"A {number} L jug is poured equally into {integer} cups\. Liters per cup\?", "liters", "divide"),
        (rf"Find the sum of {number} inch and {number} inch\.", "inches", "add"),
        (rf"Find the difference between {number}(?: inch)? and {number} inch\.", "inches", "subtract"),
        (rf"Find the difference between {number} and {number}\.", "units", "subtract"),
        (rf"A set has three marks at {number} inch\. What is their combined length\?", "inches", "triple"),
        (rf"Two marks show {number} inch each\. Find their total length\.", "inches", "double"),
        (rf"Four measurements are each {number} unit\. Find their total\.", "units", "quadruple"),
        (rf"Share {integer} beads equally among {integer} bags\. How many per bag\?", "beads", "divide_whole"),
        (rf"Share {integer} counters equally among {integer} teams\. Counters per team\?", "counters", "divide_whole"),
        (rf"{integer} bags hold {integer} shells each; {integer} shells are given away\. How many remain\?", "shells", "subtract_product"),
        (rf"A coach shares {integer} cones equally among {integer} teams, then each team gets {integer} more\. Cones per team\?", "cones", "share_plus"),
        (rf"Leo has {integer} times Mia’s {integer} marbles\. How many does Leo have\?", "marbles", "multiply"),
        (rf"A bottle contains {number} L and a cup contains {number} mL\. How many mL are in both amounts\?", "milliliters", "liters_plus_milliliters"),
        (rf"How many unit squares are in a rectangle with side lengths {integer} and {integer} units\?", "square units", "multiply"),
    )
    for pattern, label, operation in patterns:
        match = re.fullmatch(pattern, task.prompt)
        if not match:
            continue
        try:
            numbers = tuple(_fraction(value) for value in match.groups())
            if any(value <= 0 for value in numbers):
                return None
            a = numbers[0]
            b = numbers[1] if len(numbers) > 1 else Fraction()
            c = numbers[2] if len(numbers) > 2 else Fraction()
            if operation == "multiply":
                result = a * b
            elif operation == "add":
                result = a + b
            elif operation == "subtract":
                result = a - b
            elif operation in ("divide", "divide_whole"):
                result = a / b
            elif operation == "whole_groups":
                result = b / a
            elif operation == "add_product":
                result = a + b * c
            elif operation == "add_to_product":
                result = a * b + c
            elif operation == "subtract_product":
                result = a * b - c
            elif operation == "subtract_from":
                result = a - b * c
            elif operation == "kg_subtract_grams":
                result = a * 1000 - b
            elif operation == "divide_sum_whole":
                result = (a + b) / c
            elif operation == "share_plus":
                if (a / b).denominator != 1:
                    return None
                result = a / b + c
            elif operation == "liters_plus_milliliters":
                result = 1000 * a + b
            else:
                result = a * {"double": 2, "triple": 3, "quadruple": 4}[operation]
            if result < 0 or (operation in ("divide_whole", "whole_groups", "divide_sum_whole")
                              and result.denominator != 1):
                return None
        except (ValueError, ZeroDivisionError, OverflowError):
            return None
        if task.labels != (label,):
            return Check("arithmetic_story", False, "The field must identify the requested quantity.")
        return _numeric_answers(task, (result,), "arithmetic_story")
    return None


def _validate_remainder_stories(task: Task) -> Check | None:
    stickers = re.fullmatch(r"Share (\d+) stickers equally among (\d+) players, giving each as many whole stickers as possible\. How many stickers are left over\?", task.prompt)
    seats = re.fullmatch(r"A (\d+)-seat hall is split into (\d+) equal sections, assigning as many whole seats as possible\. How many seats remain unassigned\?", task.prompt)
    rope = re.fullmatch(r"Cut (\d+) m of rope into (\d+) m lengths\. Enter full lengths and remainder as “q r R”\.", task.prompt)
    match = stickers or seats or rope
    if not match:
        return None
    total, group_size = map(int, match.groups())
    if group_size == 0:
        return None
    quotient, remainder = divmod(total, group_size)
    label = "stickers" if stickers else "seats" if seats else "lengths and remainder"
    if task.labels != (label,):
        return Check("remainder_story", False, "The field must identify the requested quantity.")
    if rope:
        answer = re.fullmatch(r"\s*(\d+)\s+r\s+(\d+)\s*", task.answers[0])
        return Check("remainder_story", bool(answer and (int(answer[1]), int(answer[2])) == (quotient, remainder)),
                     f"The whole lengths and remainder are {quotient} and {remainder}.")
    return _numeric_answers(task, (Fraction(remainder),), "remainder_story")


def _validate_prompt_arithmetic(task: Task) -> Check | None:
    prompt = task.prompt
    expressions = (
        re.fullmatch(r"Use ([0-9\s+*/().\-]+) to find ([0-9\s+*/().\-]+)\.", prompt)
        or re.fullmatch(r"Find ([0-9\s+*/().\-]+) by (?:regrouping as|using) ([0-9\s+*/().\-]+)\.", prompt))
    ratio = re.fullmatch(rf"How many times as much is ({_NUMBER}) as ({_NUMBER})\?", prompt)
    division = re.fullmatch(rf"Divide ({_NUMBER}) by ({_NUMBER})\.", prompt)
    sides = re.fullmatch(r"A polygon has sides (\d+), (\d+), (\d+), and (\d+) cm\. Perimeter\?", prompt)
    areas = re.fullmatch(r"Compare areas of a (\d+)-by-(\d+) square and a (\d+)-by-(\d+) rectangle\. Find the difference\.", prompt)
    try:
        if expressions:
            for part in expressions.groups():
                tree = ast.parse(part.strip(), mode="eval").body
                if not isinstance(tree, ast.BinOp) or not isinstance(tree.op, ast.Mult):
                    return None
            left, right = (_exact_expression(part) for part in expressions.groups())
            if left != right:
                return None
            label, value, family = "product", left, "equivalent_arithmetic"
        elif ratio or division:
            match = ratio or division
            assert match is not None
            a, b = map(_fraction, match.groups())
            if a <= 0 or b <= 0:
                return None
            label, value, family = ("factor" if ratio else "quotient"), a / b, "prompt_arithmetic"
        elif sides:
            lengths = tuple(map(int, sides.groups()))
            if min(lengths) <= 0 or max(lengths) >= sum(lengths) - max(lengths):
                return None
            label, value, family = "centimeters", Fraction(sum(lengths)), "polygon_perimeter"
        elif areas:
            a, b, c, d = map(int, areas.groups())
            if min(a, b, c, d) <= 0 or a != b:
                return None
            label, value, family = "square units", Fraction(abs(a * b - c * d)), "area_difference"
        else:
            return None
        if task.labels != (label,):
            return Check(family, False, "The field must identify the requested quantity.")
        return _numeric_answers(task, (value,), family)
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return None


def _validate_fraction_contexts(task: Task) -> Check | None:
    prompt = task.prompt
    fraction = r"\d+/\d+"
    amount = rf"(?:\d+ \d+/\d+|{fraction})"

    def numeric(label: str, value: Fraction, family: str) -> Check:
        if task.labels != (label,):
            return Check(family, False, "The field must identify the requested quantity.")
        if label == "fraction" and "fraction" in prompt.lower() and task.answer_formats != ("fraction",):
            return Check(family, False, "The grader must require the requested fraction notation.")
        return _numeric_answers(task, (value,), family)

    try:
        missing = re.fullmatch(r"What numerator completes (\d+)/(\d+) = (\d+)/(\d+) \+ \?/(\d+)\?", prompt)
        if missing:
            total, denominator, given, other_denominator, unknown_denominator = map(int, missing.groups())
            if not denominator or denominator != other_denominator or denominator != unknown_denominator or given > total:
                return None
            return numeric("numerator", Fraction(total-given), "fraction_missing_numerator")
        split = re.fullmatch(r"Complete a split of (\d+)/10 into (\d+)/10 and an unknown number of tenths\.", prompt)
        if split:
            total, given = map(int, split.groups())
            if given > total:
                return None
            return numeric("numerator", Fraction(total-given), "fraction_missing_numerator")
        form = re.fullmatch(r"Multiply (\d+)/(\d+) by (\d+)/(\d+)\. "
                            r"Enter the resulting fraction without simplifying\.", prompt)
        if form:
            numerator, denominator, factor, factor_denominator = map(int, form.groups())
            if not denominator or not factor or factor != factor_denominator or denominator * factor > 10000:
                return None
            expected_numerator, expected_denominator = numerator * factor, denominator * factor
            if (task.labels != ("fraction",) or task.answer_denominators != (expected_denominator,)
                    or task.answer_formats not in ((), ("any",), ("fraction",))
                    or task.answer_multiples not in ((), (0,))):
                return Check("fraction_product_form", False, "The grader must enforce the unsimplified denominator.")
            authored = re.fullmatch(r"\s*[+]?(\d+)\s*/\s*(\d+)\s*", task.answers[0])
            valid = bool(authored and int(authored[1]) == expected_numerator and int(authored[2]) == expected_denominator)
            return Check("fraction_product_form", valid,
                         f"The unsimplified product is {expected_numerator}/{expected_denominator}.")
        same = (re.fullmatch(rf"Do ({fraction}) and ({fraction}) name the same amount\? Enter yes or no\.", prompt)
                or re.fullmatch(rf"Do ({fraction}) and ({fraction}) locate at the same point on the same whole\? "
                                r"Enter yes or no\.", prompt))
        if same:
            expected = "yes" if _fraction(same[1]) == _fraction(same[2]) else "no"
            if task.labels != ("answer",):
                return Check("fraction_context_comparison", False, "The field must request the comparison.")
            return Check("fraction_context_comparison", task.answers[0].strip().lower() == expected,
                         f"The independently compared fractions give {expected}.")
        shaded = re.fullmatch(r"A strip has (\d+) of (\d+) equal parts shaded\. Name the amount\.", prompt)
        if shaded:
            count, total = map(int, shaded.groups())
            if not total or count > total:
                return None
            return numeric("fraction", Fraction(count, total), "fraction_context")
        unit_count = (
            re.fullmatch(rf"How many unit fractions of size ({fraction}) make ({fraction})\?", prompt)
            or re.fullmatch(rf"How many ({fraction}) units make ({fraction})\?", prompt))
        copies = re.fullmatch(rf"Write ({fraction}) as repeated copies of ({fraction})\. How many copies\?", prompt)
        factor = re.fullmatch(rf"Express ({fraction}) as a whole-number multiple of ({fraction})\.", prompt)
        thirds = re.fullmatch(rf"How many unit thirds make ({fraction})\?", prompt)
        if unit_count or copies or factor or thirds:
            if unit_count:
                unit, total = _fraction(unit_count[1]), _fraction(unit_count[2])
            elif thirds:
                unit, total = Fraction(1, 3), _fraction(thirds[1])
            else:
                match = copies or factor
                assert match is not None
                total, unit = _fraction(match[1]), _fraction(match[2])
            if unit <= 0 or unit.numerator != 1 or total < 0:
                return None
            count = total / unit
            if count.denominator != 1:
                return None
            label = "copies" if copies else "factor" if factor else "parts" if "unit fractions" in prompt else "units"
            return numeric(label, count, "fraction_unit_count")
        wholes = re.fullmatch(rf"How many wholes is ({fraction})\?", prompt)
        if wholes:
            value = _fraction(wholes[1])
            if value.denominator != 1:
                return None
            return numeric("wholes", value, "fraction_context")

        sums = (
            (rf"A bowl has ({fraction}) cup of oats and receives ({fraction}) cup more\. Total\?", "cups", False),
            (rf"A ribbon of length ({fraction}) m has ({fraction}) m used\. Remaining\?", "meters", True),
            (rf"Combine ({fraction}) and ({fraction}) of the same strip\.", "fraction", False),
            (rf"Separate ({fraction}) from a ({fraction}) length\.", "fraction", "reversed"),
            (rf"Nora walks ({fraction}) km and then ({fraction}) km of the same trail\. Distance total\?", "kilometers", False),
            (rf"A ({fraction}) L bottle has ({fraction}) L poured out\. How much remains\?", "liters", True),
            (rf"A gardener used ({fraction}) of a plot and then ({fraction}) more\. Fraction used\?", "fraction", False),
            (rf"A ({fraction}) m wire is shortened by ({fraction}) m\. Remaining length\?", "meters", True),
            (rf"A trail is ({fraction}) km long in the morning and ({fraction}) km in the afternoon\. Total\?", "kilometers", False),
            (rf"A jug has ({fraction}) L and pours out ({fraction}) L\. Amount left\?", "liters", True),
            (rf"A board of ({fraction}) m is joined to ({fraction}) m\. Total\?", "meters", False),
            (rf"A ({fraction}) m ribbon loses ({fraction}) m\. How much remains\?", "meters", True),
        )
        for pattern, label, subtract in sums:
            match = re.fullmatch(pattern, prompt)
            if not match:
                continue
            a, b = map(_fraction, match.groups())
            if a < 0 or b < 0:
                return None
            value = b-a if subtract == "reversed" else a-b if subtract else a+b
            if value < 0 or (("of a plot" in prompt or "of the same strip" in prompt) and value > 1):
                return None
            return numeric(label, value, "fraction_story")
        multiples = (
            (rf"Each ribbon needs ({amount}) m\. How much for (\d+) ribbons\?", "meters"),
            (rf"Each serving uses ({amount}) cup\. Amount for (\d+) servings\?", "cups"),
            (rf"A walk is ({amount}) km per lap\. Distance for (\d+) laps\?", "kilometers"),
            (rf"A recipe uses ({amount}) cup per batch\. For (\d+) batches\?", "cups"),
            (rf"A hiker walks ({amount}) km each day for (\d+) days\. Total distance\?", "kilometers"),
            (rf"A batch needs ({amount}) cup oats\. How many cups for (\d+) batches\?", "cups"),
            (rf"A ({amount}) m strip is used for each of (\d+) crafts\. Total length\?", "meters"),
            (rf"A ({amount}) kg portion is packed into each of (\d+) boxes\. Total mass\?", "kilograms"),
        )
        for pattern, label in multiples:
            match = re.fullmatch(pattern, prompt)
            if not match:
                continue
            quantity, count = _mixed_fraction(match[1]), int(match[2])
            if quantity <= 0 or not count:
                return None
            return numeric(label, quantity * count, "fraction_story")
        shares = (
            (r"Share (\d+) pies equally among (\d+) friends\. How much per friend\?", "pie"),
            (r"Split (\d+) meters into (\d+) equal lengths\. Length each\?", "meters"),
            (r"Share (\d+) cups equally among (\d+) bowls\.", "cups"),
        )
        for pattern, label in shares:
            match = re.fullmatch(pattern, prompt)
            if not match:
                continue
            total, groups = map(int, match.groups())
            if not groups:
                return None
            return numeric(label, Fraction(total, groups), "fraction_sharing")
        shared_fraction = (re.fullmatch(rf"(Three|Four) (?:people|children) share ({fraction}) "
                                        r"(?:kg equally\. Kilograms each\?|of a cake\. What fraction each\?)", prompt))
        if shared_fraction:
            groups = {"Three": 3, "Four": 4}[shared_fraction[1]]
            quantity = _fraction(shared_fraction[2])
            if quantity <= 0:
                return None
            return numeric("kilograms" if "kg equally" in prompt else "fraction",
                           quantity / groups, "fraction_sharing")
        cutting = (
            (rf"How many ({fraction}) m lengths fit in (\d+) m\?", "lengths", True),
            (rf"How many ({fraction})-cup servings are in (\d+) cups\?", "servings", True),
            (rf"How many ({fraction}) m strips can be cut from (\d+) m\?", "strips", True),
            (rf"How many ({fraction})-cup servings fit in ({fraction}) cups\?", "servings", True),
            (rf"A ({fraction})-meter ribbon is cut into ({fraction})-meter pieces\. "
             r"How many piece-lengths are available\?", "piece-lengths", False),
        )
        for pattern, label, whole_pieces in cutting:
            match = re.fullmatch(pattern, prompt)
            if not match:
                continue
            if label == "piece-lengths":
                total, unit = _fraction(match[1]), _fraction(match[2])
            else:
                unit, total = _fraction(match[1]), _fraction(match[2])
            if unit <= 0 or total < 0:
                return None
            result = total / unit
            if whole_pieces and result.denominator != 1:
                return None
            return numeric(label, result, "fraction_division_context")
        half = re.fullmatch(rf"Half of ({fraction}) is what fraction\?", prompt)
        if half:
            return numeric("fraction", _fraction(half[1]) / 2, "fraction_division_context")
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    return None


def _validate_simple_unit_models(task: Task) -> Check | None:
    prompt = task.prompt
    cube_unit = (prompt == "A cube with one-unit edges is called a unit cube. What is its volume in cubic units?"
                 or prompt == "A solid is one unit cube. How many cubic units?")
    cube_solid = re.fullmatch(r"(One|Two|Three|Four|Five|Six|Seven|Eight|Nine|Ten) unit cubes form a solid\. State its volume\.", prompt)
    word_parts = re.fullmatch(r"(Two|Three|Four|Five|Six|Seven|Eight|Nine|Ten) equal-area pieces make a whole\. What fraction is one piece\?", prompt)
    if not (cube_unit or cube_solid or word_parts):
        return None
    words = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5,
             "Six": 6, "Seven": 7, "Eight": 8, "Nine": 9, "Ten": 10}
    if word_parts:
        family, label, value = "fraction_parts", "fraction", Fraction(1, words[word_parts[1]])
    else:
        family, label = "unit_cube_volume", "cubic units"
        value = Fraction(words[cube_solid[1]] if cube_solid else 1)
    if task.labels != (label,):
        return Check(family, False, "The field must identify the requested quantity.")
    return _numeric_answers(task, (value,), family)


def _validate_measurement_precision(task: Task) -> Check | None:
    prompt = task.prompt
    mass = re.fullmatch(rf"A scale reads whole kilograms\. Round ({_NUMBER}) kg to the nearest kilogram\.", prompt)
    length = re.fullmatch(rf"A ruler measures to the nearest centimeter\. Report ({_NUMBER}) cm to its supported precision\.", prompt)
    temperature = re.fullmatch(rf"A thermometer reads to the nearest degree\. Round ({_NUMBER}) degrees C\.", prompt)
    places = re.fullmatch(rf"A distance is ({_NUMBER}) km, measured to the nearest (0\.0*1) km\. How many decimal places are supported\?", prompt)
    match = mass or length or temperature or places
    if not match:
        return None
    try:
        value = _fraction(match[1])
        if places:
            if value < 0:
                return None
            result = Fraction(len(places[2].split(".")[1]))
            label = "decimal_places"
        else:
            # Do not impose a tie-breaking convention the prompt does not specify.
            if value.denominator == 2:
                return None
            shifted = value + Fraction(1, 2)
            result = Fraction(shifted.numerator // shifted.denominator)
            label = "mass_kg" if mass else "length_cm" if length else "temperature_C"
            if not temperature and value < 0:
                return None
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    if task.labels != (label,):
        return Check("measurement_precision", False, "The field must identify the requested measurement or precision.")
    return _numeric_answers(task, (result,), "measurement_precision")


def _validate_power_estimate(task: Task) -> Check | None:
    prompt = task.prompt
    exponent = r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+"
    ordinary = re.fullmatch(rf"Round ({_NUMBER}) to the nearest 10({exponent}) and write the result as d×10\2\. Find the digit d\.", prompt)
    population = re.fullmatch(rf"A population of ({_NUMBER}) is rounded to the nearest 10({exponent}) and written as d×10\2\. Find the digit d\.", prompt)
    match = ordinary or population
    if not match:
        return None
    try:
        value = _fraction(match[1])
        power = int(match[2].translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")))
        if value <= 0 or value.denominator != 1 or power > 12:
            return None
        scaled = value / 10**power
        if scaled.denominator == 2:
            return None
        shifted = scaled + Fraction(1, 2)
        digit = shifted.numerator // shifted.denominator
        if not 1 <= digit <= 9:
            return None
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    if task.labels != ("digit",):
        return Check("power_estimate", False, "The field must request the rounded digit.")
    return _numeric_answers(task, (Fraction(digit),), "power_estimate")


def _validate_one_to_one_counting(task: Task) -> Check | None:
    prompt = re.fullmatch(r"(?:At the bird rescue, match|Match) each of the ([2-4]) (lanterns|shells|eggs) "
                          r"to a different count from 1 to ([2-4])\. "
                          r"Enter one count for each (lantern|shell|egg)\.", task.prompt)
    if not prompt or prompt[1] != prompt[3] or prompt[2] != prompt[4] + "s":
        return None
    size = int(prompt[1])
    labels = tuple(f"{prompt[4]} {chr(65 + index)}" for index in range(size))
    valid = (task.kind == "entry" and task.one_to_one and task.labels == labels
             and task.answer_formats == ("numeral",) * size and not task.answer_denominators
             and not task.answer_multiples and not task.collection and task.decomposition_total is None
             and len(task.answers) == size
             and all(re.fullmatch(r"\d{1,2}", answer) is not None for answer in task.answers))
    if valid:
        valid = {int(answer) for answer in task.answers} == set(range(1, size + 1))
    return Check("one_to_one_counting", valid, "Each displayed object needs a different consecutive count.")


def _validate_skipped_count(task: Task) -> Check | None:
    prompt = re.fullmatch(r"There are (\d+) shells\. A child wrote ([\d, ]+) while counting and skipped one numeral\. "
                          r"Which numeral is missing\?", task.prompt)
    if not prompt:
        return None
    size = int(prompt[1])
    pieces = prompt[2].split(", ")
    if not 2 <= size <= 10 or len(pieces) != size - 1 or any(not re.fullmatch(r"\d+", item) for item in pieces):
        return None
    values = tuple(map(int, pieces))
    missing = set(range(1, size + 1)) - set(values)
    if len(missing) != 1 or tuple(sorted(set(values))) != values or not set(values) <= set(range(1, size + 1)):
        return None
    if (task.kind != "entry" or task.labels != ("missing numeral",) or task.answer_formats != ("numeral",)
            or task.one_to_one or task.decomposition_total is not None or task.collection
            or task.answer_denominators or task.answer_multiples):
        return Check("skipped_count", False, "Enter the one missing counting numeral.")
    return _numeric_answers(task, (Fraction(missing.pop()),), "skipped_count")


def _validate_kindergarten_sorting(task: Task) -> Check | None:
    count = re.fullmatch(r"Sort these tokens by color: ([a-z, ]+)\. "
                         r"Write the number of tokens in each color group\.", task.prompt)
    order = re.fullmatch(r"The shelter has animals in this order: ([a-z, ]+)\. "
                         r"Order the animal groups from fewest to most animals\.", task.prompt)
    largest = re.fullmatch(r"Trail tokens: ([a-z, ]+)\. "
                           r"Which color group has the most tokens, and how many\?", task.prompt)
    match = count or order or largest
    if not match:
        return None
    items = match[1].split(", ")
    allowed = {"dog", "cat", "rabbit"} if order else {"red", "blue", "green", "gold"}
    if not 2 <= len(items) <= 30 or any(item not in allowed for item in items):
        return None
    counts = {item: items.count(item) for item in set(items)}
    if len(counts) < 2 or any(value > 10 for value in counts.values()):
        return None
    if count:
        if task.kind != "entry" or len(task.labels) != len(counts):
            return Check("sorting_counts", False, "Each color needs its own count field.")
        colors = tuple(label.removesuffix(" tokens") for label in task.labels)
        if (set(colors) != set(counts) or len(set(colors)) != len(colors)
                or any(label != f"{color} tokens" for label, color in zip(task.labels, colors))
                or task.answer_formats != ("numeral",) * len(colors)
                or task.answer_denominators or task.answer_multiples or task.collection
                or task.decomposition_total is not None):
            return Check("sorting_counts", False, "Fields must count each displayed color using numerals.")
        return _numeric_answers(task, tuple(Fraction(counts[color]) for color in colors), "sorting_counts")
    if len(set(counts.values())) != len(counts):
        return None
    if order:
        expected = tuple(sorted(range(len(task.cards)), key=lambda index: counts.get(task.cards[index], -1)))
        valid = (task.kind == "order" and len(task.cards) == len(counts)
                 and set(task.cards) == set(counts) and not task.order_dependencies and task.answer == expected)
        return Check("sorting_order", valid, "Order the displayed categories by their independently counted sizes.")
    if (task.kind != "entry" or task.labels != ("color with the most", "number of tokens in that group")
            or task.answer_formats != ("any", "numeral") or len(task.answers) != 2
            or task.answer_denominators or task.answer_multiples or task.collection
            or task.decomposition_total is not None):
        return Check("sorting_largest", False, "Identify the largest color and its numeral count.")
    color = max(counts, key=lambda item: counts[item])
    valid = (task.answers[0].strip().lower() == color
             and re.fullmatch(r"\d+", task.answers[1]) is not None
             and int(task.answers[1]) == counts[color])
    return Check("sorting_largest", valid, f"The largest group is {color}, with {counts[color]} tokens.")


def _validate_two_decompositions(task: Task) -> Check | None:
    prompt = (re.fullmatch(r"Split (\d+) counters into two parts in two different ways\. "
                           r"Use two pairs of counts that are not just reversed\.", task.prompt)
              or re.fullmatch(r"A nest has (\d+) eggs\. Split the eggs into two baskets in two different ways\. "
                              r"Use two pairs of counts that are not just reversed\.", task.prompt))
    if not prompt:
        return None
    total = int(prompt[1])
    if not 2 <= total <= 10:
        return None
    labels = ("first way: part 1", "first way: part 2", "second way: part 1", "second way: part 2")
    valid = (task.decomposition_total == total and task.labels == labels
             and task.answer_formats == ("numeral",) * 4
             and not task.answer_denominators and not task.answer_multiples and not task.collection
             and len(task.answers) == 4
             and all(len(value) <= 120 and re.fullmatch(r"\d+", value) for value in task.answers))
    if valid:
        a, b, c, d = (int(value) for value in task.answers)
        valid = a + b == total and c + d == total and {a, b} != {c, d}
    return Check("two_decompositions", valid,
                 f"Both pairs must make {total} and use different unordered parts.")


def _validate_fractional_square_tiling(task: Task) -> Check | None:
    prompt = task.prompt
    tiled_rectangle = re.fullmatch(
        rf"A rectangle is ({_NUMBER}) unit by ({_NUMBER}) unit\. "
        r"It is tiled with squares of side 1/(\d{1,3}) unit\. "
        r"How many squares cover it, and what is its area in square units\?", prompt)
    tiled_garden = re.fullmatch(
        rf"A rectangular garden is ({_NUMBER}) meter by ({_NUMBER}) meter\. "
        r"It is tiled with squares of side 1/(\d{1,3}) meter\. "
        r"How many squares cover it, and what is its area in square meters\?", prompt)
    tiled_rows = re.fullmatch(
        r"A rectangle is covered by (\d{1,3}) rows of (\d{1,3}) squares, each with side 1/(\d{1,3}) unit\. "
        r"How many squares cover it, and what is its area in square units\?", prompt)
    if not (tiled_rectangle or tiled_garden or tiled_rows):
        return None
    expected_labels = ("squares", "square meters" if tiled_garden else "square units")
    if task.labels != expected_labels:
        return None
    match = tiled_rectangle or tiled_garden
    try:
        if match:
            width, height = _fraction(match[1]), _fraction(match[2])
            tile_denominator = int(match[3])
            if tile_denominator == 0 or width <= 0 or height <= 0:
                return None
            columns, rows = width * tile_denominator, height * tile_denominator
            if columns.denominator != 1 or rows.denominator != 1:
                return None
            count = columns * rows
        else:
            assert tiled_rows is not None
            rows, columns, tile_denominator = map(int, tiled_rows.groups())
            if not rows or not columns or not tile_denominator:
                return None
            count = Fraction(rows * columns)
        return _numeric_answers(task, (count, count / tile_denominator**2), "fractional_square_tiling")
    except (ValueError, ZeroDivisionError):
        return None


def validate_authored(task: Task) -> Check | None:
    """Return a check for supported complete tasks, otherwise None (unverified)."""
    prompt = task.prompt
    if len(prompt) > 1000:
        return None
    clock_face = _validate_clock_face(task)
    if clock_face is not None:
        return clock_face
    if task.clock:
        return None
    one_to_one = _validate_one_to_one_counting(task)
    if one_to_one is not None:
        return one_to_one
    if task.one_to_one:
        return None
    skipped_count = _validate_skipped_count(task)
    if skipped_count is not None:
        return skipped_count
    sorting = _validate_kindergarten_sorting(task)
    if sorting is not None:
        return sorting
    if task.kind == "entry" and len(task.answers) == len(task.labels) and task.labels:
        movement_distance = re.fullmatch(
            r"A robot moved from marker (\d+) to marker (\d+)\. How many units did it move\?", prompt)
        if movement_distance:
            start, end = map(int, movement_distance.groups())
            if task.labels != ("units",) or not (0 <= start <= 100 and 0 <= end <= 100) or start == end:
                return None
            return _numeric_answers(task, (Fraction(abs(end - start)),), "number_line_distance")
        for validator in (_validate_two_decompositions, _validate_fractional_square_tiling, _validate_final_count, _validate_counting_collections, _validate_shape_parts, _validate_shape_dimensions, _validate_make_ten_story, _validate_two_step_scaffold, _validate_subtraction_as_addition, _validate_place_value_trades, _validate_row_equation, _validate_length_difference_story, _validate_collection_numerals, _validate_simple_unit_models, _validate_measurement_precision, _validate_power_estimate, _validate_measurement_lists,
                           _validate_elementary_stories, _validate_prompt_arithmetic,
                           _validate_roots_and_triangles, _validate_rate_and_division, _validate_simple_expression_structure,
                           _validate_written_expression,
                           _validate_place_value_notation,
                           _validate_expression_structure,
                           _validate_scientific_and_quadratic_contexts, _validate_quadratic_contexts,
                           _validate_exponential_comparison, _validate_numeric_classifications, _validate_prompt_numeric_details,
                           _validate_formula_models, _validate_rate_models, _validate_equation_reasoning, _validate_linear_word_problems,
                           _validate_linear_contexts,
                           _validate_polynomial_prompt,
                           _validate_linear_choices,
                           _validate_linear_prompt,
                           _validate_signed_contexts, _validate_numeric_contexts, _validate_repeated_unit_count,
                           _validate_arithmetic_stories, _validate_remainder_stories,
                           _validate_fraction_contexts, _validate_scaling_classification, _validate_early_entries,
                          _validate_function_contexts, _validate_function_questions, _validate_context_domain, _validate_linear_intersections, _validate_sequence_and_inverse,
                          _validate_clock_labels, _validate_elapsed_time, _validate_two_distributions, _validate_category_questions,
                          _validate_geometry_definitions, _validate_quadrilateral_definitions, _validate_geometry_classification,
                          _validate_separated_high_value, _validate_measurement_description, _validate_comparison_attributes,
                          _validate_product_properties, _validate_correlation_description, _validate_model_reasoning,
                          _validate_statistical_question, _validate_sampling_example, _validate_center_change, _validate_causal_examples,
                          _validate_residual_pattern,
                          _validate_fraction_whole_comparison, _validate_shared_function_output,
                          _validate_geometry_measurements, _validate_transformations,
                          _validate_distribution, _validate_statistical_comparisons, _validate_frequencies,
                          _validate_fitted_models,
                          _validate_proportional_classification, _validate_proportional_tasks,
                          _validate_percentages, _validate_common_sequence,
                          _validate_system, _validate_intersection, _validate_factored_polynomials, _validate_quadratic):
            result = validator(task)
            if result is not None:
                return result
        banner = re.fullmatch(r"A banner is (\d+) cm long\. Find how many units span the same banner\.", prompt)
        if banner or prompt in ("Measure the same length with two unit sizes.",
                      "Compare unit sizes for one fixed length.",
                      "Find how many units span each strip.",
                      "Find unit counts for a different length."):
            results: list[Fraction] = []
            lengths: set[int] = set()
            for label in task.labels:
                measure = re.fullmatch(r"(\d+) cm (?:strip )?in (\d+) cm units", label)
                if measure is None or int(measure[2]) == 0:
                    return None
                lengths.add(int(measure[1]))
                results.append(Fraction(int(measure[1]), int(measure[2])))
            if banner and lengths != {int(banner[1])}:
                return Check("length_unit_counts", False, "Both measurements must use the banner's length.")
            return _numeric_answers(task, tuple(results), "length_unit_counts")
        if prompt in ("Find each landing point or distance.", "Find each distance.",
                      "Count equal square rows.", "Combine a different booth set and compare two counts."):
            results = []
            for label in task.labels:
                expression = re.fullmatch(r"([\d\s+−\-]+) (?:units|visitors)", label)
                rows = re.fullmatch(r"(\d+) rows of (\d+) squares", label)
                if expression and prompt != "Count equal square rows.":
                    try:
                        coefficient, value = _affine(expression[1])
                    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
                        return None
                    if coefficient:
                        return None
                    results.append(value)
                elif rows and prompt == "Count equal square rows.":
                    results.append(Fraction(int(rows[1]) * int(rows[2])))
                else:
                    return None
            return _numeric_answers(task, tuple(results), "measurement_labels")
        if prompt in ("Write the next numeral.", "Find each next count."):
            steps = {"ones": 1, "fives": 5, "tens": 10, "hundreds": 100}
            results = []
            for label in task.labels:
                next_count = re.fullmatch(r"after (\d+)(?: by (ones|fives|tens|hundreds))?", label)
                if next_count is None or (prompt == "Find each next count." and not next_count[2]):
                    return None
                results.append(Fraction(int(next_count[1]) + steps[next_count[2] or "ones"]))
            return _numeric_answers(task, tuple(results), "next_count")
        division = re.fullmatch(r"Divide (\d{1,3}(?:,\d{3})*|\d+) by (\d+)\. Give the quotient and remainder\.", prompt)
        if division:
            divisor = int(division[2])
            if not divisor:
                return None
            if task.labels != ("whole-number quotient", "remainder (units)"):
                return Check("quotient_remainder", False, "The labels must request the quotient and remainder.")
            quotient, remainder = divmod(int(division[1].replace(",", "")), divisor)
            return _numeric_answers(task, (Fraction(quotient), Fraction(remainder)), "quotient_remainder")
        if prompt in ("Record each collection size.", "Write the successor numerals.", "Write a place-value total."):
            results: list[Fraction] = []
            for label in task.labels:
                more = re.fullmatch(r"(\d+) objects with (\d+) more", label)
                rearranged = re.fullmatch(r"(\d+) objects after rearranging", label)
                successor = re.fullmatch(r"after (\d+)", label)
                missing = re.fullmatch(r"(\d+) = (\d+) \+ __", label)
                tens = re.fullmatch(r"(\d+) tens", label)
                ones = re.fullmatch(r"(\d+) ones and (\d+) extra ones", label)
                if prompt == "Record each collection size." and more:
                    value = int(more[1]) + int(more[2])
                elif prompt == "Record each collection size." and rearranged:
                    value = int(rearranged[1])
                elif prompt == "Write the successor numerals." and successor:
                    value = int(successor[1]) + 1
                elif prompt == "Write a place-value total." and missing and int(missing[1]) >= int(missing[2]):
                    value = int(missing[1]) - int(missing[2])
                elif prompt == "Write a place-value total." and tens:
                    value = 10 * int(tens[1])
                elif prompt == "Write a place-value total." and ones:
                    value = int(ones[1]) + int(ones[2])
                else:
                    return None
                results.append(Fraction(value))
            return _numeric_answers(task, tuple(results), "elementary_labels")
        # A bare expression label supplies the whole question, including every
        # operand; prose labels and prompts asking for a different property are
        # deliberately outside this family.
        if prompt in _EXPRESSION_PROMPTS and all(_EXPRESSION.fullmatch(label.translate(str.maketrans({"−": "-", "×": "*", "÷": "/"})))
               and re.search(r"[+*/×÷−-]", label) for label in task.labels):
            try:
                expressions = [_affine(label) for label in task.labels]
                if all(a == 0 for a, _ in expressions):
                    return _numeric_answers(task, tuple(b for _, b in expressions), "expression_labels")
            except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
                return None
        if prompt in _MISSING_PROMPTS:
            results: list[Fraction] = []
            try:
                for label in task.labels:
                    if not re.fullmatch(r"[0-9\s+−\-=_]+", label):
                        return None
                    if label.count("__") == 0:
                        if prompt != "Find the missing part or total.":
                            return None
                        coefficient, constant = _affine(label)
                        if coefficient:
                            return None
                        results.append(constant)
                        continue
                    if label.count("__") != 1 or label.count("=") != 1:
                        return None
                    left, right = label.replace("__", "x").split("=")
                    a, b = _affine(left)
                    c, d = _affine(right)
                    if a == c:
                        return None
                    results.append((d-b)/(a-c))
            except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
                return None
            if any(value.denominator != 1 or value < 0 for value in results):
                return None
            if prompt == "Find each missing amount within ten." and (
                any(int(number) > 10 for label in task.labels for number in re.findall(r"\d+", label))
                or any(value > 10 for value in results)
            ):
                return None
            return _numeric_answers(task, tuple(results), "missing_equation")
        if prompt in ("Solve using matching length units.", "Find combined or compared lengths."):
            matches = [re.fullmatch(r"(\d+) (units|cm|inches) ([+-]) (\d+) \2", label) for label in task.labels]
            if all(match is not None for match in matches):
                measurements: list[Fraction] = []
                for match in matches:
                    if match is None:
                        return None
                    a, b = int(match[1]), int(match[4])
                    measurements.append(Fraction(a+b if match[3] == "+" else a-b))
                return _numeric_answers(task, tuple(measurements), "measurement")
        if prompt in ("Enter the comparison symbol.", "Enter the comparison symbol for each numeral pair.",
                      "Write the symbol that makes each statement true.",
                      "Compare two-digit numbers by tens and ones.", "Enter the symbol for each pair."):
            comparisons = [re.fullmatch(r"(\d+)(?: objects)? __ (\d+)(?: objects)?", label)
                           for label in task.labels]
            if all(match is not None for match in comparisons):
                expected = tuple("<" if int(match[1]) < int(match[2]) else
                                 ">" if int(match[1]) > int(match[2]) else "="
                                 for match in comparisons if match is not None)
                return Check("comparison_labels", task.answers == expected,
                             f"Independently compared labels {expected}; authored {task.answers}.")

        point = r"\((-?\d+),(-?\d+)\)"
        distance = re.fullmatch(
            rf"(?:Find the distance|Find the length|What is the distance) from {point} to {point}"
            r"(?:\. Enter the horizontal and vertical leg lengths and the distance\.|[.?])", prompt)
        if distance:
            x1, y1, x2, y2 = map(int, distance.groups())
            dx, dy = abs(x2-x1), abs(y2-y1)
            squared = dx*dx + dy*dy
            length = math.isqrt(squared)
            if length * length != squared:
                return None
            if "horizontal and vertical leg lengths" in prompt:
                if task.labels != ("horizontal length (units)", "vertical length (units)", "distance (units)"):
                    return Check("coordinate_distance", False, "The response labels do not match the requested lengths.")
                expected_distance = (Fraction(dx), Fraction(dy), Fraction(length))
            else:
                expected_distance = (Fraction(length),)
            return _numeric_answers(task, expected_distance, "coordinate_distance")

        line_patterns = (
            (rf"Find the slope through {point} and {point}\.", "slope"),
            (rf"For points {point} and {point}, find the rate\.", "slope"),
            (rf"A line passes through {point} and {point}\. Find its slope\.", "slope"),
            (rf"A line passes through {point} and {point}\. Find its y-intercept\.", "intercept"),
            (rf"A line passes through {point} and {point}\. Enter its slope and vertical intercept\.", "both"),
            (rf"A line passes through {point},{point}\. Give slope and (?:y-)?intercept\.", "both"),
            (rf"Find slope and intercept through {point} and {point}\.", "both"),
        )
        for pattern, requested in line_patterns:
            line_match = re.fullmatch(pattern, prompt)
            if line_match:
                x1, y1, x2, y2 = map(int, line_match.groups())
                if x1 == x2:
                    return None
                slope = Fraction(y2-y1, x2-x1)
                intercept = y1 - slope*x1
                if requested == "both" and task.labels != ("slope", "intercept"):
                    return Check("coordinate_line", False, "The response labels do not match slope and intercept.")
                expected_line = ((slope, intercept) if requested == "both"
                                 else (slope,) if requested == "slope" else (intercept,))
                return _numeric_answers(task, expected_line, "coordinate_line")

    if task.kind == "entry" and len(task.answers) == 1:
        additional = _validate_rates_and_counts(task)
        if additional is not None:
            return additional
        additional = _validate_functions_and_context(task)
        if additional is not None:
            return additional
        additional = _validate_fraction_and_comparison(task)
        if additional is not None:
            return additional
        term = re.fullmatch(r"Start at (\d+) and add (\d+)\. What is the fourth term\?", prompt)
        if term:
            return _numeric_answers(task, (Fraction(int(term[1]) + 3 * int(term[2])),), "arithmetic_term")
        groups = re.fullmatch(r"Find the product of (\d+) groups of (\d+)\.", prompt)
        if groups:
            return _numeric_answers(task, (Fraction(int(groups[1]) * int(groups[2])),), "equal_groups")
        fraction_split = re.fullmatch(r"Complete(?: a decomposition| a second split)?: "
                                      r"(\d+)/(\d+) = (\d+)/(\d+) \+ \?/(\d+)\.", prompt)
        if fraction_split:
            whole_num, whole_den, known_num, known_den, unknown_den = map(int, fraction_split.groups())
            if not whole_den or whole_den != known_den or whole_den != unknown_den or known_num > whole_num:
                return None
            if task.labels != ("numerator",):
                return Check("fraction_decomposition", False, "The response must request the missing numerator.")
            return _numeric_answers(task, (Fraction(whole_num - known_num),), "fraction_decomposition")
        cube_count = re.fullmatch(r"How many unit cubes fill a (\d+)×(\d+)×(\d+) prism\?", prompt)
        cube_edge = re.fullmatch(r"A cube has edge length (\d+) units\. How many unit cubes fill it\?", prompt)
        if cube_count or cube_edge:
            match = cube_count or cube_edge
            assert match is not None
            dimensions = tuple(map(int, match.groups()))
            if not all(dimensions):
                return None
            return _numeric_answers(task, (Fraction(math.prod(dimensions) if cube_count else dimensions[0] ** 3),),
                                    "unit_cube_volume")
        place = (re.fullmatch(r"In ([\d,]+), what is the value of (\d)\?", prompt)
                 or re.fullmatch(r"What is the value of (\d) in ([\d,]+)\?", prompt))
        if place:
            number, digit = (place[1], place[2]) if prompt.startswith("In ") else (place[2], place[1])
            if not re.fullmatch(r"\d{1,3}(?:,\d{3})+", number):
                return None
            digits = number.replace(",", "")
            if digits.count(digit) != 1:
                return None
            return _numeric_answers(task, (Fraction(int(digit) * 10 ** (len(digits) - digits.index(digit) - 1)),),
                                    "place_value")
        evaluate = re.fullmatch(r"Evaluate ([0-9.\s+*/(){}\[\]×÷−\-]+)\.", prompt)
        if evaluate:
            expression = evaluate[1].translate(str.maketrans({"[": "(", "]": ")", "{": "(", "}": ")"}))
            try:
                coefficient, value = _affine(expression)
                if coefficient == 0:
                    return _numeric_answers(task, (value,), "evaluate_expression")
            except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
                return None

        rounding = re.fullmatch(rf"Round ({_NUMBER}) to the nearest "
                                r"(whole number|ten|hundred|thousand|ten thousand|tenth|hundredth)\.", prompt)
        if rounding:
            place = {"whole number": Fraction(1), "ten": Fraction(10), "hundred": Fraction(100),
                     "thousand": Fraction(1000), "ten thousand": Fraction(10000),
                     "tenth": Fraction(1, 10), "hundredth": Fraction(1, 100)}[rounding[2]]
            try:
                value = _fraction(rounding[1])
            except (ValueError, ZeroDivisionError):
                return None
            if value < 0:
                return None
            shifted = value / place + Fraction(1, 2)
            rounded = shifted.numerator // shifted.denominator
            return _numeric_answers(task, (rounded * place,), "rounding")

        complete = re.fullmatch(r"Complete (\d+|\?) ([*×/÷]) (\d+|\?) = (\d+|\?)\.", prompt)
        if complete and complete.groups().count("?") == 1:
            left, op, right, result = complete.groups()
            try:
                if left == "?":
                    b, c = Fraction(right), Fraction(result)
                    if op in "*×" and b:
                        value = c / b
                    elif op in "/÷" and b:
                        value = c * b
                    else:
                        return None
                elif right == "?":
                    a, c = Fraction(left), Fraction(result)
                    if op in "*×" and a:
                        value = c / a
                    elif op in "/÷" and c and a:
                        value = a / c
                    else:
                        return None
                else:
                    a, b = Fraction(left), Fraction(right)
                    if op in "/÷" and not b:
                        return None
                    value = a * b if op in "*×" else a / b
            except (ValueError, ZeroDivisionError):
                return None
            return _numeric_answers(task, (value,), "missing_product_or_quotient")

        equivalent_numerator = re.fullmatch(r"Complete (\d+)/(\d+) = \?/(\d+)\.", prompt)
        if equivalent_numerator:
            numerator, denominator, target = map(int, equivalent_numerator.groups())
            if not denominator or not target:
                return None
            value = Fraction(numerator * target, denominator)
            if value.denominator != 1:
                return None
            return _numeric_answers(task, (value,), "equivalent_numerator")

        factors = re.fullmatch(r"How many factor pairs does (\d{1,8}) have\?", prompt)
        prime = re.fullmatch(r"Classify (\d{1,8}) as prime or composite\.", prompt)
        if factors or prime:
            match = factors or prime
            assert match is not None
            number = int(match[1])
            if number < 2:
                return None
            pairs = sum(number % divisor == 0 for divisor in range(1, math.isqrt(number) + 1))
            if factors:
                return _numeric_answers(task, (Fraction(pairs),), "factor_pairs")
            expected = "prime" if pairs == 1 else "composite"
            return Check("prime_classification", task.answers[0].strip().lower() == expected,
                         f"Independent factor search classifies {number} as {expected}.")

        find = re.fullmatch(r"Find ([0-9.\s+*/()\-]+)\.", prompt)
        if find:
            try:
                coefficient, constant = _affine(find[1])
                if coefficient == 0:
                    return _numeric_answers(task, (constant,), "find_expression")
            except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
                return None
        evaluate_exact = re.fullmatch(r"Evaluate (.+?)(?: for ([a-z])=(-?\d+(?:/\d+|\.\d+)?))?"
                                      r"(?: as an ordinary number| as a rational number)?\.", prompt)
        find_exact = re.fullmatch(r"Find ([0-9.,\s+*/()×÷−⁰¹²³⁴⁵⁶⁷⁸⁹⁻^\-]+)\.", prompt)
        if evaluate_exact or find_exact:
            expression_match = evaluate_exact or find_exact
            assert expression_match is not None
            try:
                variable = evaluate_exact[2] if evaluate_exact and evaluate_exact[2] else ""
                value = _fraction(evaluate_exact[3]) if evaluate_exact and evaluate_exact[3] else Fraction()
                result = _exact_expression(expression_match[1], variable, value)
                return _numeric_answers(task, (result,), "exact_expression")
            except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
                return None

        common_factor = re.fullmatch(r"Find the (GCF|LCM) of (\d+) and (\d+)\.", prompt)
        if common_factor:
            left, right = int(common_factor[2]), int(common_factor[3])
            if not left or not right:
                return None
            gcd = math.gcd(left, right)
            result = gcd if common_factor[1] == "GCF" else left // gcd * right
            return _numeric_answers(task, (Fraction(result),), "number_factors")

        summary = re.fullmatch(
            r"Find the (median|range) of (-?\d+(?:\.\d+|/\d+)?(?:, (?:and )?-?\d+(?:\.\d+|/\d+)?)+)\.",
            prompt)
        if summary:
            try:
                observations = sorted(_numbers(summary[2]))
            except (ValueError, ZeroDivisionError):
                return None
            result = _median(observations) if summary[1] == "median" else observations[-1] - observations[0]
            return _numeric_answers(task, (result,), "distribution_summary")

        signed = re.fullmatch(rf"Find the (opposite|absolute value) of ({_NUMBER})\.", prompt)
        distance_between = re.fullmatch(rf"Find the distance between ({_NUMBER}) and ({_NUMBER})\.", prompt)
        if signed or distance_between:
            try:
                if signed:
                    number = _fraction(signed[2])
                    result = -number if signed[1] == "opposite" else abs(number)
                else:
                    assert distance_between is not None
                    result = abs(_fraction(distance_between[1]) - _fraction(distance_between[2]))
            except (ValueError, ZeroDivisionError):
                return None
            return _numeric_answers(task, (result,), "rational_number")

        rectangle_sides = (
            re.fullmatch(rf"Find the area of a rectangle with sides ({_NUMBER}) and ({_NUMBER}) unit\.", prompt)
            or re.fullmatch(rf"Find area with side lengths ({_NUMBER}) and ({_NUMBER})\.", prompt)
        )
        fractional_prism = re.fullmatch(
            rf"Find the volume of a prism ({_NUMBER}) by ({_NUMBER}) by ({_NUMBER}) units\.", prompt)
        prism_height = re.fullmatch(
            rf"Find the volume of a prism with base area ({_NUMBER}) square units and height ({_NUMBER}) units\.",
            prompt)
        cube = re.fullmatch(rf"Find the surface area of a cube with edge ({_NUMBER}) units\.", prompt)
        geometric = rectangle_sides or fractional_prism or prism_height or cube
        if geometric:
            try:
                dimensions = [_fraction(part) for part in geometric.groups()]
            except (ValueError, ZeroDivisionError):
                return None
            if any(dimension <= 0 for dimension in dimensions):
                return None
            result = 6 * dimensions[0] ** 2 if cube else math.prod(dimensions, start=Fraction(1))
            return _numeric_answers(task, (result,), "rational_geometry")

        comparison = re.fullmatch(
            rf"(?:For the same whole, compare |Compare )({_NUMBER}) and ({_NUMBER}) using <, >, or =\.", prompt
        ) or re.fullmatch(
            rf"A blue ribbon is ({_NUMBER}) meter long and a red ribbon is ({_NUMBER}) meter long\. "
            r"Compare the blue length to the red length using <, >, or =\.", prompt)
        equivalent = re.fullmatch(
            rf"Are ({_NUMBER}) and ({_NUMBER}) (?:equivalent|the same amount)\? Enter yes or no\.", prompt)
        match = comparison or equivalent
        if match:
            try:
                left, right = (_fraction(match.group(i)) for i in (1, 2))
            except (ValueError, ZeroDivisionError):
                return None
            expected = ("<" if left < right else ">" if left > right else "=") if comparison else (
                "yes" if left == right else "no")
            actual = task.answers[0].strip().lower()
            return Check("comparison" if comparison else "fraction_equivalence", actual == expected,
                         f"Independently derived {expected!r}; authored {actual!r}.")

        equation = re.fullmatch(r"Solve (.+)=(.+?)(?:; enter x)?\.", prompt)
        if equation:
            try:
                a, b = _affine(equation.group(1))
                c, d = _affine(equation.group(2))
                if a == c:
                    return None
                return _numeric_answers(task, ((d - b) / (a - c),), "linear_equation")
            except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
                return None

        rectangle = re.fullmatch(r"Find area of a (\d+) cm by (\d+) cm rectangle\.", prompt)
        perimeter = re.fullmatch(r"Find perimeter of a (\d+)-by-(\d+) rectangle\.", prompt)
        triangle = re.fullmatch(
            r"Find the area of a triangle with base (\d+) (?:cm|and) (?:and )?height (\d+) (?:cm|units)\.", prompt)
        if rectangle:
            return _numeric_answers(task, (Fraction(int(rectangle[1]) * int(rectangle[2])),), "rectangle_area")
        if perimeter:
            return _numeric_answers(task, (Fraction(2 * (int(perimeter[1]) + int(perimeter[2]))),), "rectangle_perimeter")
        if triangle:
            return _numeric_answers(task, (Fraction(int(triangle[1]) * int(triangle[2]), 2),), "triangle_area")

        floor = re.fullmatch(r"An L-floor has nonoverlapping (\d+)×(\d+) and (\d+)×(\d+) rectangles\. Total area\?", prompt)
        split = re.fullmatch(r"A (\d+)×(\d+) rectangle is split into widths (\d+) and (\d+)\. Sum partial areas\?", prompt)
        if floor or split:
            match = floor or split
            assert match is not None
            dimensions = tuple(map(int, match.groups()))
            if not all(dimensions):
                return None
            a, b, c, d = dimensions
            if split and c + d not in (a, b):
                return None
            if task.labels != ("square units",):
                return Check("composite_area", False, "The response must be in square units.")
            result = a*b + c*d if floor else a*b
            return _numeric_answers(task, (Fraction(result),), "composite_area")

        adjacent = re.fullmatch(r"Two adjoining angles are (\d+)° and (\d+)°\. Find their total\.", prompt)
        straight = re.fullmatch(r"A straight turn is 180° and one part is (\d+)°\. Find the other\.", prompt)
        turn = re.fullmatch(r"A full turn is split into (\d+) equal angles\. Measure each\.", prompt)
        if adjacent or straight or turn:
            match = adjacent or straight or turn
            assert match is not None
            values = tuple(map(int, match.groups()))
            if not all(values) or (adjacent and sum(values) > 360) or (straight and values[0] >= 180):
                return None
            if task.labels != ("degrees",):
                return Check("angle_measure", False, "The response must be in degrees.")
            result = Fraction(sum(values)) if adjacent else (
                Fraction(180 - values[0]) if straight else Fraction(360, values[0]))
            return _numeric_answers(task, (result,), "angle_measure")
        angle_type = re.fullmatch(r"Classify (\d+)° as acute, right, or obtuse\.", prompt)
        if angle_type:
            degrees = int(angle_type[1])
            if not 0 < degrees < 180:
                return None
            expected = "acute" if degrees < 90 else "right" if degrees == 90 else "obtuse"
            return Check("angle_classification", task.answers[0].strip().lower() == expected,
                         f"An angle of {degrees} degrees is {expected}.")

        fraction_parts = re.fullmatch(
            r"A whole is split into (\d+) equal parts and (\d+) parts are shaded\. Name the shaded fraction\.", prompt)
        unit_fraction = re.fullmatch(r"What unit fraction names one of (\d+) equal pieces\?", prompt)
        fraction_denominator = re.fullmatch(r"Write (\d+) as a fraction with denominator (\d+)\.", prompt)
        decimal_denominator = re.fullmatch(r"What fraction with denominator (\d+) is (\d+\.\d+)\?", prompt)
        wholes_sixths = re.fullmatch(r"Write (\d+) wholes in sixths\.", prompt)
        hundredths = re.fullmatch(r"Rename (\d+)/(\d+) as hundredths\.", prompt)
        if fraction_denominator or decimal_denominator or wholes_sixths or hundredths:
            match = fraction_denominator or decimal_denominator or wholes_sixths or hundredths
            assert match is not None
            denominator = (int(match[2]) if fraction_denominator else
                           6 if wholes_sixths else 100 if hundredths else int(match[1]))
            if not denominator:
                return None
            try:
                value = (Fraction(int(match[1]), int(match[2])) if hundredths else
                         Fraction(match[1] if fraction_denominator or wholes_sixths else match[2]))
            except ZeroDivisionError:
                return None
            if (value * denominator).denominator != 1:
                return None
            if task.answer_denominators != (denominator,):
                return Check("fraction_form", False, "The grader does not enforce the requested denominator.")
            if not re.fullmatch(rf"\s*[+-]?\d+\s*/\s*{denominator}\s*", task.answers[0]):
                return Check("fraction_form", False, "The authored answer does not use the requested denominator.")
            return _numeric_answers(task, (value,), "fraction_form")
        decimal_form = (re.fullmatch(r"Write (\d+)/(\d+) as a (?:terminating )?decimal\.", prompt)
                        or re.fullmatch(r"A (\d+)/(\d+)-meter ribbon is measured in decimal meters\. Enter its length\.", prompt))
        fraction_form = (re.fullmatch(r"Write (\d+) ÷ (\d+) as a fraction\.", prompt)
                         or re.fullmatch(r"A measurement is (\d+\.\d+) meter\. Express it as a fraction of a meter\.", prompt)
                         or re.fullmatch(r"Write 0\.(\d)\1{2}\.\.\. as a fraction\.", prompt))
        if decimal_form or fraction_form:
            match = decimal_form or fraction_form
            assert match is not None
            try:
                if decimal_form or " ÷ " in prompt:
                    value = Fraction(int(match[1]), int(match[2]))
                elif "measurement" in prompt:
                    value = Fraction(match[1])
                else:
                    value = Fraction(int(match[1]), 9)
            except ZeroDivisionError:
                return None
            if decimal_form:
                remaining = value.denominator
                for factor in (2, 5):
                    while remaining % factor == 0:
                        remaining //= factor
                if remaining != 1:
                    return None
            required_format = "decimal" if decimal_form else "fraction"
            if task.answer_formats != (required_format,):
                return Check("numeric_notation", False, f"The grader must require {required_format} notation.")
            pattern = (r"[+-]?(?:\d+\.\d+|\.\d+)" if decimal_form else r"[+-]?\d+/\d+")
            if not re.fullmatch(pattern, task.answers[0].strip()):
                return Check("numeric_notation", False, f"The authored answer must use {required_format} notation.")
            return _numeric_answers(task, (value,), "numeric_notation")
        fraction_shape = re.fullmatch(
            r"A (?:whole shape is split into|region is split into|shape is divided into) (\d+) equal-area (?:pieces|parts)\. "
            r"(?:What fraction names one piece\?|Fraction for one\?|Fraction for (\d+) pieces\?)", prompt)
        if fraction_parts or unit_fraction or fraction_shape:
            fraction_match = fraction_parts or unit_fraction or fraction_shape
            if fraction_match is None:
                return None
            denominator = int(fraction_match[1])
            numerator = (int(fraction_match[2]) if fraction_parts else
                         int(fraction_match[2]) if fraction_shape and fraction_match[2] else 1)
            if not denominator or numerator > denominator:
                return None
            if unit_fraction and (task.answer_denominators != (denominator,)
                                  or task.answers[0].strip() != f"1/{denominator}"):
                return Check("fraction_parts", False, "The answer and grader must require the requested unit fraction.")
            return _numeric_answers(task, (Fraction(numerator, denominator),), "fraction_parts")

        conversion = re.fullmatch(rf"Convert ({_NUMBER}) (ft|kg|L|hours|m|cm) to "
                                  r"(inches|grams|milliliters|minutes|centimeters|meters)\.", prompt)
        if conversion:
            rate = _CONVERSIONS.get((conversion[2], conversion[3]))
            if rate is None:
                return None
            if task.labels != (conversion[3],):
                return Check("unit_conversion", False, "The answer label does not match the requested unit.")
            try:
                return _numeric_answers(task, (_fraction(conversion[1])*rate,), "unit_conversion")
            except (ValueError, ZeroDivisionError):
                return None

        prism = re.fullmatch(r"Find volume of a (\d+) cm by (\d+) cm by (\d+) cm prism\.", prompt)
        prism_base = re.fullmatch(r"A prism base is (\d+) square units and height is (\d+)\. Find volume\.", prompt)
        prism_pair = re.fullmatch(
            r"Combine nonoverlapping prisms (\d+)×(\d+)×(\d+) and (\d+)×(\d+)×(\d+)\. Total volume\?", prompt)
        if prism:
            a, b, c = (int(prism[i]) for i in range(1, 4))
            return _numeric_answers(task, (Fraction(a*b*c),), "prism_volume")
        if prism_base:
            return _numeric_answers(task, (Fraction(int(prism_base[1])*int(prism_base[2])),), "prism_volume")
        if prism_pair:
            a, b, c, d, e, f = (int(prism_pair[i]) for i in range(1, 7))
            return _numeric_answers(task, (Fraction(a*b*c+d*e*f),), "prism_volume")

        mean = re.fullmatch(rf"Find the mean of ({_LIST})\.", prompt)
        mean_for = re.fullmatch(rf"For ({_LIST})(?: minutes)?, find the mean\.", prompt)
        mad = re.fullmatch(rf"For ({_LIST}), find the mean absolute deviation\.", prompt)
        statistics = mean or mean_for or mad
        if statistics:
            if not re.fullmatch(r"-?\d+(?:\.\d+|/\d+)?(?:,\s+-?\d+(?:\.\d+|/\d+)?)+", statistics[1]):
                return None
            try:
                observations = _numbers(statistics[1])
                average = sum(observations, Fraction())/len(observations)
                result = sum((abs(x-average) for x in observations), Fraction())/len(observations) if mad else average
            except (ValueError, ZeroDivisionError):
                return None
            return _numeric_answers(task, (result,), "mean_absolute_deviation" if mad else "mean")

        inequality = re.fullmatch(
            rf"For y(>=|<=|>|<)([0-9x+\-]+), does \(({_NUMBER}),({_NUMBER})\) satisfy the inequality\? Answer yes or no\.",
            prompt)
        if inequality:
            try:
                slope, intercept = _affine(inequality[2])
                x, y = _fraction(inequality[3]), _fraction(inequality[4])
            except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
                return None
            boundary = slope*x+intercept
            truth = {">=": y >= boundary, "<=": y <= boundary, ">": y > boundary, "<": y < boundary}
            expected = "yes" if truth[inequality[1]] else "no"
            actual = task.answers[0].strip().lower()
            return Check("inequality", actual == expected,
                         f"Point substitution gives {expected!r}; authored {actual!r}.")

        bag = re.fullmatch(r"A bag has (\d+) red and (\d+) blue equally likely tokens\. Find the probability of red\.", prompt)
        if bag:
            red, blue = int(bag[1]), int(bag[2])
            if red + blue == 0:
                return None
            return _numeric_answers(task, (Fraction(red, red+blue),), "probability")
        observed = re.fullmatch(r"A result occurs (\d+) times in (\d+) trials\. Estimate its probability\.", prompt)
        if observed:
            successes, trials = int(observed[1]), int(observed[2])
            if not 0 <= successes <= trials or not trials:
                return None
            return _numeric_answers(task, (Fraction(successes, trials),), "probability")
        doors = re.fullmatch(
            r"A game independently picks one of (\d+) equally likely doors and one of (\d+) equally likely keys\. "
            r"Exactly one door and one key win together\. What is the probability of winning\?", prompt)
        if doors:
            combinations = int(doors[1])*int(doors[2])
            if not combinations:
                return None
            return _numeric_answers(task, (Fraction(1, combinations),), "probability")

    if task.kind == "sequence":
        counted = re.fullmatch(r"Count from (-?\d+) (up|down) by (\d+) to (-?\d+), including both endpoints\.", prompt)
        if counted:
            start, magnitude, stop = int(counted[1]), int(counted[3]), int(counted[4])
            step = magnitude if counted[2] == "up" else -magnitude
            if not step or (stop-start)*step <= 0 or (stop-start) % step:
                return None
            return Check("arithmetic_sequence", (task.start, task.step, task.stop) == (start, step, stop),
                         f"Prompt requires start {start}, step {step}, endpoint {stop}.")
        patterns = (
            r"Start at (-?\d+) and add (\d+) through (-?\d+)\.",
            r"Generate x from (-?\d+) by adding (\d+), through (-?\d+)\.",
            r"(?:Display arithmetic terms|Show the arithmetic sequence) beginning at (-?\d+) and increasing by (\d+) through (-?\d+)\.",
        )
        for pattern in patterns:
            match = re.fullmatch(pattern, prompt)
            if match:
                start, step, stop = map(int, match.groups())
                if step <= 0 or stop < start or (stop - start) % step:
                    return None
                valid = (task.start, task.step, task.stop) == (start, step, stop)
                return Check("arithmetic_sequence", valid,
                             f"Prompt requires start {start}, step {step}, endpoint {stop}.")

    if task.kind == "number_line":
        movement = (re.fullmatch(r"Start at (\d+) and move (\d+) units (right|left)\. "
                                 r"Mark the start and landing point\.", prompt)
                    or re.fullmatch(r"A robot starts at (\d+) and moves (\d+) units (right|left)\. "
                                    r"Mark the start and landing point\.", prompt))
        if movement:
            start, distance = int(movement[1]), int(movement[2])
            landing = start + distance if movement[3] == "right" else start - distance
            if not distance or not 0 <= start <= 100 or not 0 <= landing <= 100:
                return None
            expected = (Fraction(start), Fraction(landing))
            valid = (not task.partition and task.minimum == 0 and task.maximum == 100
                     and task.denominator == 1 and len(task.values) == 2
                     and set(task.values) == set(expected))
            return Check("number_line_movement", valid,
                         f"Prompt requires start {start} and landing point {landing}.")
        wholes = re.fullmatch(r"Represent (\d+) wholes in (thirds|fourths|fifths|sixths|eighths|tenths)\.", prompt)
        if wholes:
            denominator = {"thirds": 3, "fourths": 4, "fifths": 5, "sixths": 6, "eighths": 8, "tenths": 10}[wholes[2]]
            value = Fraction(int(wholes[1]))
            valid = (not task.partition and task.denominator == denominator and task.values == (value,)
                     and task.minimum <= 0 <= task.maximum and task.minimum <= value <= task.maximum)
            return Check("whole_number_fraction_line", valid, f"The line must locate {value} in {denominator}ths.")
        explicit = re.fullmatch(r"Mark (?:the whole-number locations )?(\d+), (\d+), and (\d+) "
                                r"(?:from zero|on an equally spaced line)\.", prompt)
        if explicit:
            expected = tuple(Fraction(value) for value in explicit.groups())
            valid = (len(set(expected)) == len(expected) and not task.partition
                     and set(task.values) == set(expected)
                     and all(task.minimum <= value <= task.maximum for value in expected)
                     and task.denominator == 1)
            return Check("number_line", valid, f"Prompt requires the locations {expected}.")
        part = (re.fullmatch(r"Partition 0 to 1 into (\d+) equal parts, then place the unit-fraction point\.", prompt)
                or re.fullmatch(r"Make (\d+) equal parts between 0 and 1, then mark the endpoint of one part\.", prompt)
                or re.fullmatch(r"Divide 0 to 1 into (\d+) equal parts and place the first fraction point\.", prompt))
        if prompt == "Construct thirds on the unit interval and mark the first part endpoint.":
            denominator = 3
            valid = (task.minimum == 0 and task.maximum == 1 and task.partition
                     and task.denominator == denominator and task.values == (Fraction(1, denominator),))
            return Check("unit_interval_partition", valid, "The partition and point must match the specified equal parts.")
        if part:
            denominator = int(part[1])
            if not denominator:
                return None
            valid = (task.minimum == 0 and task.maximum == 1 and task.partition
                     and task.denominator == denominator and task.values == (Fraction(1, denominator),))
            return Check("unit_interval_partition", valid, "The partition and point must match the specified equal parts.")
        fraction = (re.fullmatch(r"Locate (\d+)/(\d+) by counting fourth-length steps from zero\.", prompt)
                    or re.fullmatch(r"Mark (\d+)/(\d+) by counting thirds from zero\.", prompt)
                    or re.fullmatch(r"Show (\d+)/(\d+) using eighth-size steps\.", prompt))
        if fraction:
            numerator, denominator = map(int, fraction.groups())
            named = 4 if "fourth-length" in prompt else 3 if "thirds" in prompt else 8
            if denominator != named:
                return None
            expected = Fraction(numerator, denominator)
            valid = (not task.partition and task.denominator == denominator and task.values == (expected,)
                     and task.minimum <= 0 <= task.maximum and task.minimum <= expected <= task.maximum)
            return Check("fraction_number_line", valid, f"Prompt requires {expected} in {denominator}ths.")
        tenths = re.fullmatch(r"Locate (\d+\.\d+) on a tenths number line\.", prompt)
        if tenths:
            value = Fraction(tenths[1])
            if (value * 10).denominator != 1:
                return None
            valid = (not task.partition and task.denominator == 10 and task.values == (value,)
                     and task.minimum <= 0 <= task.maximum and task.minimum <= value <= task.maximum)
            return Check("fraction_number_line", valid, f"Prompt requires {value} on a tenths number line.")

    if task.kind == "tiles":
        for validator in (_validate_equal_cell_groups, _validate_blue_tens_rows, _validate_vertical_split):
            result = validator(task)
            if result is not None:
                return result
        if task.vertical_split or task.blue_tens_rows:
            return None
        early_tiles = _validate_early_tiles(task)
        if early_tiles is not None:
            return early_tiles
        counter = (re.fullmatch(r"Paint exactly (\d+) counters in the grid\. Use BLUE for color 1\.", prompt)
                   or re.fullmatch(r"Represent (\d+) objects with one tile per object\. Use BLUE for color 1\.", prompt))
        if counter:
            count = int(counter[1])
            valid = (task.layout == "rectangle" and not task.dynamic_grid and task.counts == (count,)
                     and not task.row_counts and not task.column_counts and task.columns * task.rows >= count)
            return Check("counter_construction", valid, f"The task must accept any {count} blue counters in the grid.")

        words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                 "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
        word = "(" + "|".join(words) + ")"
        rectangle_patterns = (
            rf"Build a rectangle with {word} rows and {word} columns\. Use BLUE for color 1\.",
            rf"Build {word} equal rows of {word} cells\. Use BLUE for color 1\.",
            rf"Build {word} rows of {word} cells\. Use BLUE for color 1\.",
            rf"Build a rectangle with {word} equal rows of {word}\. Use BLUE for color 1\.",
            rf"Choose {word} rows and {word} columns to (?:partition a rectangle into equal squares|make a rectangle of equal squares)\. Use BLUE for color 1\.",
        )
        for pattern in rectangle_patterns:
            match = re.fullmatch(pattern, prompt)
            if match:
                rows, columns = words[match[1]], words[match[2]]
                valid = (task.layout == "rectangle" and task.rows == rows and task.columns == columns
                         and task.counts == (rows * columns,)
                         and (not task.row_counts or task.row_counts == (columns,) * rows)
                         and (not task.column_counts or task.column_counts == (rows,) * columns))
                return Check("filled_rectangle", valid, f"The grid must be a filled {rows}-by-{columns} rectangle.")

    if task.kind == "select":
        for validator in (_validate_shape_parts, _validate_shape_dimensions, _validate_shape_positions, _validate_place_value_notation, _validate_elementary_selection,
                          _validate_place_value_strategy_selection,
                          _validate_ratio_total_selection, _validate_category_questions, _validate_coin_selection,
                          _validate_point_selection, _validate_point_pattern_selection, _validate_scatter_interpretation,
                          _validate_extrapolation_selection,
                          _validate_distribution_selection,
                          _validate_travel_time_selection,
                          _validate_fair_coin_model_selection,
                          _validate_pythagorean_selection, _validate_object_comparisons, _validate_length_comparisons,
                          _validate_tool_span_selection, _validate_multiplicative_comparison,
                          _validate_expression_interpretation, _validate_measurable_features,
                          _validate_measurement_benchmarks):
            result = validator(task)
            if result is not None:
                return result
        truths: list[bool] = []
        pairs = re.fullmatch(r"Select pairs that (?:split (\d+)|make ten)\.", prompt)
        coin_target = re.fullmatch(r"Select groups worth (\d+) cents\.", prompt)
        if pairs:
            total = int(pairs[1]) if pairs[1] else 10
            for card in task.cards:
                match = re.fullmatch(r"(\d+) and (\d+)", card)
                if match is None:
                    return None
                truths.append(int(match[1]) + int(match[2]) == total)
        elif prompt in ("Select the true numeral comparison.", "Select true two-digit place-value comparisons.",
                        "Select true place-value comparisons."):
            for card in task.cards:
                match = re.fullmatch(r"(\d+) ([<>=]) (\d+)", card)
                if match is None:
                    return None
                left, right = int(match[1]), int(match[3])
                truths.append({"<": left < right, ">": left > right, "=": left == right}[match[2]])
        elif prompt in ("Select even totals.", "Select numbers that have zero ones.",
                        "Select numerals with only hundreds."):
            for card in task.cards:
                if not re.fullmatch(r"\d+", card):
                    return None
                number = int(card)
                if prompt == "Select even totals.":
                    truths.append(number % 2 == 0)
                elif prompt == "Select numbers that have zero ones.":
                    truths.append(number % 10 == 0)
                else:
                    truths.append(100 <= number <= 900 and number % 100 == 0)
        elif prompt in ("Select accurate shape statements.", "Select valid flat or solid examples."):
            facts = {"A triangle has three sides": True, "A triangle has four sides": False,
                     "A cube is solid": True, "A sphere is solid": True, "A rectangle is flat": True,
                     "A circle has three straight sides": False, "Color changes side count": False}
            if not all(card in facts for card in task.cards):
                return None
            truths = [facts[card] for card in task.cards]
        elif prompt == "Select accurate counting statements.":
            facts = {"One count word for each object": True, "The final count names the total": True,
                     "Rearranging changes the total": False, "One extra gives the next count": True}
            if not all(card in facts for card in task.cards):
                return None
            truths = [facts[card] for card in task.cards]
        elif prompt == "Choose equivalent place-value descriptions.":
            unit_values = {"ones": 1, "ten": 10, "tens": 10, "hundred": 100, "hundreds": 100}
            for card in task.cards:
                match = re.fullmatch(r"(\d+) (ones|tens?) = (\d+) (ones|tens?|hundreds?)", card)
                if not match:
                    return None
                truths.append(int(match[1]) * unit_values[match[2]] == int(match[3]) * unit_values[match[4]])
        elif prompt == "Select equations with equal values on both sides.":
            for card in task.cards:
                match = re.fullmatch(r"([0-9\s+−\-]+)=([0-9\s+−\-]+)", card)
                if not match:
                    return None
                try:
                    left_coefficient, left = _affine(match[1])
                    right_coefficient, right = _affine(match[2])
                except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
                    return None
                if left_coefficient or right_coefficient:
                    return None
                truths.append(left == right)
        elif coin_target:
            target = int(coin_target[1])
            for card in task.cards:
                try:
                    total = _money_total(card)
                except ValueError:
                    return None
                truths.append(total == target)
        elif prompt == "Select fair equal-share plans.":
            for card in task.cards:
                groups = re.fullmatch(r"(\d+) into (\d+) groups of (\d+)", card)
                split = re.fullmatch(r"(\d+) visitors split (\d+(?:, \d+)+)", card)
                if groups:
                    whole, count, size = map(int, groups.groups())
                    truths.append(count > 0 and whole == count * size)
                elif split:
                    whole = int(split[1])
                    portions = [int(value) for value in split[2].split(", ")]
                    truths.append(sum(portions) == whole and len(set(portions)) == 1)
                else:
                    return None
        if truths:
            expected = {index for index, truth in enumerate(truths) if truth}
            return Check("selection", len(task.answer) == len(expected) and set(task.answer) == expected,
                         f"Independent evaluation selects card indices {sorted(expected)}.")

    if task.kind == "order":
        bridge_order = _validate_length_bridge_order(task)
        if bridge_order is not None:
            return bridge_order
        neighbor_order = _validate_ten_neighbor_order(task)
        if neighbor_order is not None:
            return neighbor_order
        argument_order = _validate_partial_order_argument(task)
        if argument_order is not None:
            return argument_order
        strategy_order = _validate_counting_strategy_order(task)
        if strategy_order is not None:
            return strategy_order
        shape_order = _validate_shape_order(task)
        if shape_order is not None:
            return shape_order
        numeric_prompts = {
            "Order the group sizes least to greatest.", "Order the numerals least to greatest.",
            "Order the two-digit numbers least to greatest.",
            "Order numerals least to greatest.", "Order three-digit numbers least to greatest.",
            "Order the exhibit counts least to greatest.",
        }
        order_values: list[int] = []
        if prompt in numeric_prompts:
            for card in task.cards:
                match = re.fullmatch(r"(\d+)(?: objects)?", card)
                if not match:
                    return None
                order_values.append(int(match[1]))
        elif prompt in ("Order lengths from shortest to longest.",
                        "Order these objects by the supplied lengths, shortest first.",
                        "Order shared-unit lengths shortest to longest."):
            for card in task.cards:
                match = re.fullmatch(r"(\d+) (cm|m|units)(?: [a-z]+)?", card)
                if not match:
                    return None
                order_values.append(int(match[1]) * (100 if match[2] == "m" else 1))
            if any(card.split()[1] == "units" for card in task.cards) and not all(
                card.split()[1] == "units" for card in task.cards
            ):
                return None
        elif prompt == "Order these morning times.":
            for card in task.cards:
                match = re.fullmatch(r"(\d{1,2}):(\d{2})(?: a\.m\.)?", card)
                if not match or not 1 <= int(match[1]) <= 12 or int(match[2]) >= 60:
                    return None
                order_values.append((int(match[1]) % 12) * 60 + int(match[2]))
        elif prompt == "Order these sums from least to greatest.":
            for card in task.cards:
                match = re.fullmatch(r"(\d+) \+ (\d+)", card)
                if not match:
                    return None
                order_values.append(int(match[1]) + int(match[2]))
        elif prompt == "Order splits by increasing first part.":
            for card in task.cards:
                match = re.fullmatch(r"(\d+)\s*\+\s*(\d+)", card)
                if not match:
                    return None
                order_values.append(int(match[1]))
        if order_values and len(set(order_values)) == len(order_values):
            expected = tuple(sorted(range(len(order_values)), key=order_values.__getitem__))
            return Check("ordering", task.answer == expected,
                         f"Ascending values {order_values} require indices {expected}.")

    if task.kind == "plot":
        point_pattern = r"\((-?\d+),\s*(-?\d+)\)"
        sequence_plot = _validate_paired_sequence_plot(task)
        if sequence_plot is not None:
            return sequence_plot
        quadrilateral = _validate_quadrilateral_construction(task)
        if quadrilateral is not None:
            return quadrilateral
        construction = _validate_area_construction(task)
        if construction is not None:
            return construction
        ratio_plot = _validate_ratio_table_plot(task)
        if ratio_plot is not None:
            return ratio_plot
        samples = re.fullmatch(
            r"Plot y=(sqrt\(x\)|cuberoot\(x\)|\|x[+-]\d+\||\d+\^x) (?:at|for) x="
            r"(-?\d+(?:,-?\d+)+)\. Bounds x:\[(-?\d+),(-?\d+)\], y:\[(-?\d+),(-?\d+)\]\.",
            prompt)
        if samples:
            inputs = tuple(int(value) for value in samples[2].split(","))
            bounds = tuple(int(samples[i]) for i in range(3, 7))
            if len(inputs) != len(set(inputs)):
                return None
            expected_samples: list[tuple[int, int]] = []
            try:
                for x in inputs:
                    expression = samples[1]
                    result = (_exact_expression(expression[1:-1], "x", Fraction(x)) if expression.startswith("|")
                              else _exact_expression(expression, "x", Fraction(x)))
                    if expression.startswith("|"):
                        result = abs(result)
                    if result.denominator != 1:
                        return None
                    expected_samples.append((x, int(result)))
            except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
                return None
            valid = (task.geometry is None and not task.curve and not task.closed and not task.ordered
                     and task.bounds == bounds and len(task.points) == len(expected_samples)
                     and set(task.points) == set(expected_samples)
                     and all(bounds[0] <= x <= bounds[1] and bounds[2] <= y <= bounds[3]
                             for x, y in expected_samples))
            return Check("sampled_function_plot", valid,
                         f"The plot must contain the independently evaluated points {expected_samples}.")

        residual = re.fullmatch(
            r"Plot residuals (\(-?\d+,-?\d+\)(?:,\(-?\d+,-?\d+\))+)\. "
            r"Bounds x:\[(-?\d+),(-?\d+)\], y:\[(-?\d+),(-?\d+)\]\.", prompt)
        if residual:
            expected_residuals = tuple((int(x), int(y)) for x, y in re.findall(point_pattern, residual[1]))
            bounds = tuple(int(residual[i]) for i in range(2, 6))
            if len(expected_residuals) != len(set(expected_residuals)):
                return None
            valid = (task.geometry is None and not task.curve and not task.closed and not task.ordered
                     and task.bounds == bounds and len(task.points) == len(expected_residuals)
                     and set(task.points) == set(expected_residuals)
                     and all(bounds[0] <= x <= bounds[1] and bounds[2] <= y <= bounds[3]
                             for x, y in expected_residuals))
            return Check("residual_plot", valid, f"The plot must contain the residuals {expected_residuals}.")

        single = (re.fullmatch(rf"Plot the (?:first route stop|next route stop|next first-quadrant location|final destination) at {point_pattern}\.", prompt)
                  or re.fullmatch(r"The (?:park|library|fountain|entrance) is (\d+) units? east and (\d+) units? north of the origin\. Plot (?:its location|it)\.", prompt))
        point_list = rf"{point_pattern}(?:, {point_pattern}){{1,7}}"
        scatter = re.fullmatch(rf"Plot the paired measurements ({point_list})\.", prompt)
        polygon = re.fullmatch(
            rf"Plot and connect the given vertices in order: ({point_list})\. Close the polygon\.", prompt)
        if single or scatter or polygon:
            if single:
                expected_points = ((int(single[1]), int(single[2])),)
            else:
                selected = scatter or polygon
                assert selected is not None
                expected_points = tuple((int(x), int(y)) for x, y in re.findall(point_pattern, selected[1]))
            if len(set(expected_points)) != len(expected_points):
                return None
            ordered = polygon is not None
            valid = (task.geometry is None and not task.curve and task.closed == ordered
                     and (len(expected_points) == 1 or task.ordered == ordered)
                     and (task.points == expected_points if ordered else
                          len(task.points) == len(expected_points) and set(task.points) == set(expected_points))
                     and len(task.bounds) == 4 and all(
                         task.bounds[0] <= x <= task.bounds[1] and task.bounds[2] <= y <= task.bounds[3]
                         for x, y in expected_points))
            return Check("explicit_plot", valid, f"The plot must represent {expected_points} with the requested ordering.")

        line_prompt = (re.fullmatch(
            r"Graph the proportional relationship y=([0-9x+\-]+)\. Plot at least two points with different integer x-coordinates; the game draws the continuous line\.", prompt)
            or re.fullmatch(
                r"The observations are (?:\(-?\d+,-?\d+\), ){2}\(-?\d+,-?\d+\), and \(-?\d+,-?\d+\)\. Graph the candidate model y=([0-9x+\-]+) with at least two points having different integer x-coordinates; the game draws the continuous line\.", prompt))
        table = re.fullmatch(
            r"A linear relationship has table pairs \((-?\d+),(-?\d+)\), \((-?\d+),(-?\d+)\), and \((-?\d+),(-?\d+)\)\. Construct its continuous graph using at least two points with different integer x-coordinates\.",
            prompt)
        if line_prompt or table:
            if line_prompt:
                try:
                    slope, intercept = _affine(line_prompt[1])
                except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
                    return None
            else:
                assert table is not None
                x1, y1, x2, y2, x3, y3 = map(int, table.groups())
                if x1 == x2:
                    return None
                slope = Fraction(y2-y1, x2-x1)
                intercept = y1 - slope*x1
                if y3 != slope*x3 + intercept:
                    return None
            valid = (task.curve == "linear" and not task.closed and task.geometry is None
                     and len({x for x, _ in task.points}) >= 2 and len(task.bounds) == 4
                     and all(y == slope*x + intercept and task.bounds[0] <= x <= task.bounds[1]
                             and task.bounds[2] <= y <= task.bounds[3] for x, y in task.points))
            return Check("prompt_line", valid, f"The accepted continuous line must be y={slope}x+{intercept}.")

        quadratic = re.fullmatch(
            r"Graph y=(x\^2[+-]\d+) with at least three different integer x-values\. The game draws the continuous curve\. Bounds x:\[(-?\d+),(-?\d+)\], y:\[(-?\d+),(-?\d+)\]\.",
            prompt)
        if quadratic:
            bounds = tuple(int(quadratic[i]) for i in range(2, 6))
            try:
                valid = (task.curve == "quadratic" and not task.closed and task.geometry is None
                         and task.bounds == bounds and len({x for x, _ in task.points}) >= 3
                         and all(y == _exact_expression(quadratic[1], "x", Fraction(x))
                                 and bounds[0] <= x <= bounds[1] and bounds[2] <= y <= bounds[3]
                                 for x, y in task.points))
            except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
                return None
            return Check("prompt_quadratic", valid, "The accepted curve and bounds must match the specified quadratic.")

        rectangle = re.fullmatch(
            r"Construct a rectangle with area (\d+) square units and perimeter (\d+) units\.", prompt)
        if rectangle:
            area, perimeter = Fraction(rectangle[1]), Fraction(rectangle[2])
            goal = task.geometry
            metadata = (goal is not None and goal.shape == "rectangle" and goal.vertices == 4
                        and goal.area == area and goal.perimeter == perimeter and task.closed and not task.curve)
            points = task.points
            valid = False
            if len(points) == 4 and len(set(points)) == 4:
                vectors = [(points[(i+1) % 4][0]-points[i][0], points[(i+1) % 4][1]-points[i][1])
                           for i in range(4)]
                lengths = [x*x+y*y for x,y in vectors]
                roots = [math.isqrt(length) for length in lengths]
                valid = (all(length > 0 and root*root == length for length, root in zip(lengths, roots))
                         and all(vectors[i][0]*vectors[(i+1)%4][0] + vectors[i][1]*vectors[(i+1)%4][1] == 0
                                 for i in range(4))
                         and vectors[0] == (-vectors[2][0], -vectors[2][1])
                         and vectors[1] == (-vectors[3][0], -vectors[3][1])
                         and roots[0]*roots[1] == area and sum(roots) == perimeter)
            return Check("rectangle_construction", bool(metadata and valid),
                         "The rectangle exemplar or accepted shape/area/perimeter constraints differ from the prompt.")

        line = re.fullmatch(
            r"Graph y=([0-9x+\-]+) with at least two different integer x-values\. "
            r"(?:The game draws the continuous line\. )?Bounds x:\[(-?\d+),(-?\d+)\], y:\[(-?\d+),(-?\d+)\]\.",
            prompt)
        if line:
            try:
                slope, intercept = _affine(line[1])
            except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
                return None
            bounds = tuple(int(line[i]) for i in range(2, 6))
            valid = (task.curve == "linear" and not task.closed and task.geometry is None
                     and task.bounds == bounds and len({x for x, _ in task.points}) >= 2
                     and all(y == slope*x+intercept for x, y in task.points))
            return Check("linear_graph", valid,
                         "The accepted linear graph, exemplar points or bounds differ from the prompt.")

    if task.kind == "dot_plot":
        patterns = (
            rf"Make a line plot for (?:ribbon )?lengths ({_LIST}) (?:units|inch)\.(?: Add one mark for each object\.)?",
            rf"Plot (?:the )?measurements(?: of)? ({_LIST}) (?:inch|unit), including the repeat\.",
            rf"Construct a dot plot for ({_LIST})\. Place one dot for each observation\.",
            rf"Construct a dot plot of these lengths in meters: ({_LIST})\.",
            rf"Build a dot plot of observations ({_LIST})\.",
        )
        for pattern in patterns:
            match = re.fullmatch(pattern, prompt)
            if match:
                try:
                    expected = Counter(_numbers(match.group(1)))
                except (ValueError, ZeroDivisionError):
                    return None
                actual = Counter(task.values)
                return Check("dot_plot", actual == expected,
                             f"Independently counted observations {expected}; authored {actual}.")

    if task.kind == "box_plot":
        return _validate_box_plot(task)

    if task.kind == "bars":
        bar_counts = _validate_bar_counts(task)
        if bar_counts is not None:
            return bar_counts
    if task.kind == "bars" and task.histogram:
        match = re.fullmatch(rf"Build a histogram for observations ({_LIST}) using bins (.+)\.", prompt)
        if match:
            bins = re.findall(r"\[(-?\d+),(-?\d+)\)", match.group(2))
            if not bins or ", ".join(f"[{a},{b})" for a, b in bins) != match.group(2):
                return None
            if tuple(f"[{a},{b})" for a, b in bins) != task.labels:
                return Check("histogram", False, "The displayed histogram bins differ from the prompt.")
            try:
                values = _numbers(match.group(1))
            except (ValueError, ZeroDivisionError):
                return None
            intervals = [(int(a), int(b)) for a, b in bins]
            if any(a >= b for a, b in intervals) or any(
                sum(a <= v < b for a, b in intervals) != 1 for v in values
            ):
                return Check("histogram", False, "Bins do not assign each observation to exactly one interval.")
            expected = tuple(sum(a <= v < b for v in values) for a, b in intervals)
            return Check("histogram", task.heights == expected,
                         f"Independently counted frequencies {expected}; authored {task.heights}.")
        match = re.fullmatch(
            rf"Construct a histogram of these travel times in minutes: ({_LIST})\. "
            r"Each interval includes its left endpoint but not its right endpoint; set each bar to its frequency\.",
            prompt)
        if match:
            bins = [re.fullmatch(r"(\d+)–<(\d+)", label) for label in task.labels]
            if not bins or any(bin_ is None for bin_ in bins):
                return None
            intervals = [(int(bin_[1]), int(bin_[2])) for bin_ in bins if bin_ is not None]
            try:
                values = _numbers(match[1])
            except (ValueError, ZeroDivisionError):
                return None
            if (any(a >= b for a, b in intervals)
                    or any(intervals[i][1] != intervals[i+1][0] for i in range(len(intervals)-1))
                    or any(sum(a <= value < b for a, b in intervals) != 1 for value in values)):
                return Check("histogram", False, "Displayed intervals must be contiguous and assign each observation exactly once.")
            expected = tuple(sum(a <= value < b for value in values) for a, b in intervals)
            return Check("histogram", task.heights == expected,
                         f"Independently counted frequencies {expected}; authored {task.heights}.")
    return None
