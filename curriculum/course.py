"""Authored course lessons and display-independent constructed-response checks.

Course tasks are finite in-game assessments, not unrestricted proof or speech
recognition. A lesson's support note must retain those distinctions.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field, replace
from collections import Counter
from fractions import Fraction
import json
import math
from pathlib import Path
import re
from typing import TypeAlias, TypeGuard

from .core import answers_match, numeric_value
from .extension_scope import ALGEBRA_I
from .standards import LEAF_STANDARDS, STANDARD_BY_ID


JSON: TypeAlias = dict[str, "JSON"] | list["JSON"] | str | int | float | bool | None
COURSE_FILES = ("course_0_2.json", "course_3_5.json", "course_6_8.json", "course_algebra.json")
TASK_STAGES = ("guided", "independent", "application", "retention")
STAGES = ("discover", "teaching", "worked", *TASK_STAGES)


def _list(value: object) -> TypeGuard[list[object]]:
    return isinstance(value, list)


def _object_dict(value: object) -> TypeGuard[dict[object, object]]:
    return isinstance(value, dict)


def _dict(value: object) -> TypeGuard[dict[str, object]]:
    return _object_dict(value) and all(isinstance(key, str) for key in value)


def text(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 6000:
        raise ValueError("Expected nonempty text of at most 6000 characters")
    return value


def integer(value: object, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"Expected an integer between {minimum} and {maximum}")
    return value


def strings(value: object, minimum: int = 1, maximum: int = 8) -> tuple[str, ...]:
    if not _list(value) or not minimum <= len(value) <= maximum:
        raise ValueError(f"Expected {minimum} through {maximum} text entries")
    return tuple(text(item) for item in value)


def integers(value: object, minimum: int, maximum: int, size: int | None = None) -> tuple[int, ...]:
    if not _list(value) or (size is not None and len(value) != size):
        raise ValueError("Invalid integer list length")
    return tuple(integer(item, minimum, maximum) for item in value)


def rational(value: str) -> Fraction:
    try:
        return Fraction(value)
    except (ValueError, ZeroDivisionError) as error:
        raise ValueError(f"Invalid rational value: {value!r}") from error


def _decomposition_pairs(entries: tuple[str, ...] | list[str], total: int) -> bool:
    if len(entries) != 4 or any(len(value) > 120 or re.fullmatch(r"\s*\d+\s*", value) is None
                                for value in entries):
        return False
    a, b, c, d = (int(value) for value in entries)
    return (a + b == total and c + d == total
            and sorted((a, b)) != sorted((c, d)))


def _one_to_one_counts(entries: tuple[str, ...] | list[str], count: int) -> bool:
    if len(entries) != count or any(len(value) > 120 or re.fullmatch(r"\s*\d+\s*", value) is None
                                    for value in entries):
        return False
    return {int(value) for value in entries} == set(range(1, count + 1))


def _expression_form(value: str) -> str | None:
    if len(value) > 120:
        return None
    expression = value.strip().lower().replace("times", "*").translate(
        str.maketrans({"×": "*", "−": "-"}))
    expression = re.sub(r"(?<=\d)\s*(?=\()", "*", expression)
    expression = re.sub(r"(?<=\))\s*(?=[\d(])", "*", expression)
    if not re.fullmatch(r"[0-9+*() \t\-]+", expression):
        return None
    try:
        tree = ast.parse(expression, mode="eval")

        def form(node: ast.AST) -> str:
            if isinstance(node, ast.Constant) and type(node.value) is int and node.value >= 0:
                return f"n:{node.value}"
            if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult)):
                left, right = form(node.left), form(node.right)
                operator = "+" if isinstance(node.op, ast.Add) else "-" if isinstance(node.op, ast.Sub) else "*"
                if operator in ("+", "*") and left > right:
                    left, right = right, left
                return f"{operator}({left},{right})"
            raise ValueError("Unsupported expression")

        return form(tree.body) if isinstance(tree.body, ast.BinOp) else None
    except (SyntaxError, ValueError, RecursionError):
        return None


def _row_equation_matches(value: str, rows: int, columns: int) -> bool:
    if len(value) > 120 or value.count("=") != 1:
        return False
    left, right = value.split("=")
    if not all(re.fullmatch(r"[0-9+()\s]+", side) for side in (left, right)):
        return False
    try:
        def addends(node: ast.AST) -> list[int]:
            if isinstance(node, ast.Constant) and type(node.value) is int and node.value >= 0:
                return [node.value]
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
                return addends(node.left) + addends(node.right)
            raise ValueError("Expected only addition of whole numbers")

        left_values = addends(ast.parse(left.strip(), mode="eval").body)
        right_values = addends(ast.parse(right.strip(), mode="eval").body)
        groups, total = [columns] * rows, [rows * columns]
        return (left_values == groups and right_values == total
                or right_values == groups and left_values == total)
    except (SyntaxError, ValueError, RecursionError):
        return False


@dataclass(frozen=True)
class GeometryGoal:
    vertices: int
    shape: str
    area: Fraction | None = None
    perimeter: Fraction | None = None

    @classmethod
    def from_data(cls, data: object) -> GeometryGoal:
        if not _dict(data) or not {"vertices", "shape"} <= data.keys() or not data.keys() <= {
            "vertices", "shape", "area", "perimeter"
        }:
            raise ValueError("Invalid geometric constraints")
        vertices, shape = integer(data["vertices"], 3, 8), text(data["shape"])
        if shape not in ("polygon", "triangle", "quadrilateral", "rectangle", "square",
                         "parallelogram", "rhombus", "trapezoid"):
            raise ValueError("Unknown geometric shape constraint")
        area = rational(text(data["area"])) if "area" in data else None
        perimeter = rational(text(data["perimeter"])) if "perimeter" in data else None
        if (area is not None and area <= 0) or (perimeter is not None and perimeter <= 0):
            raise ValueError("Geometric measures must be positive")
        return cls(vertices, shape, area, perimeter)

    def matches(self, points: list[tuple[int, int]] | tuple[tuple[int, int], ...]) -> bool:
        if len(points) != self.vertices or len(set(points)) != len(points):
            return False
        def cross(a: tuple[int, int], b: tuple[int, int], c: tuple[int, int]) -> int:
            return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        def intersects(a: tuple[int, int], b: tuple[int, int],
                       c: tuple[int, int], d: tuple[int, int]) -> bool:
            return (max(min(a[0], b[0]), min(c[0], d[0])) <= min(max(a[0], b[0]), max(c[0], d[0]))
                    and max(min(a[1], b[1]), min(c[1], d[1])) <= min(max(a[1], b[1]), max(c[1], d[1]))
                    and cross(a, b, c) * cross(a, b, d) <= 0
                    and cross(c, d, a) * cross(c, d, b) <= 0)
        n = len(points)
        if any(cross(points[i - 1], points[i], points[(i + 1) % n]) == 0 for i in range(n)):
            return False
        for i in range(n):
            for j in range(i + 1, n):
                if j == i + 1 or (i == 0 and j == n - 1):
                    continue
                if intersects(points[i], points[(i + 1) % n], points[j], points[(j + 1) % n]):
                    return False
        area = abs(Fraction(sum(
            points[i][0] * points[(i + 1) % n][1] - points[(i + 1) % n][0] * points[i][1]
            for i in range(n)), 2))
        if not area or (self.area is not None and self.area != area):
            return False
        vectors = [(points[(i + 1) % n][0] - points[i][0],
                    points[(i + 1) % n][1] - points[i][1]) for i in range(n)]
        lengths = [x * x + y * y for x, y in vectors]
        if self.perimeter is not None:
            roots = [math.isqrt(length) for length in lengths]
            if any(root * root != length for root, length in zip(roots, lengths)) or sum(roots) != self.perimeter:
                return False
        if self.shape == "triangle":
            return n == 3
        if self.shape == "polygon":
            return True
        if n != 4:
            return False
        if self.shape == "quadrilateral":
            return True
        right_angles = all(vectors[i][0] * vectors[(i + 1) % n][0]
                           + vectors[i][1] * vectors[(i + 1) % n][1] == 0 for i in range(n))
        equal_sides = len(set(lengths)) == 1
        if self.shape == "rectangle":
            return right_angles
        if self.shape == "square":
            return right_angles and equal_sides
        if self.shape == "rhombus":
            return equal_sides
        parallel = [vectors[i][0] * vectors[i + 2][1] - vectors[i][1] * vectors[i + 2][0] == 0
                    for i in range(2)]
        return any(parallel) if self.shape == "trapezoid" else all(parallel)


def curve_coefficients(points: list[tuple[int, int]] | tuple[tuple[int, int], ...],
                       degree: int) -> tuple[Fraction, ...]:
    """Interpolate y(x) exactly; coefficients are ordered from constant upward."""
    if len(points) < degree + 1 or len({x for x, _ in points}) != len(points):
        raise ValueError("A function needs enough distinct input coordinates")
    selected = points[:degree + 1]
    coefficients = [Fraction(0)] * (degree + 1)
    for i, (x, y) in enumerate(selected):
        polynomial = [Fraction(y)]
        for j, (other, _) in enumerate(selected):
            if i == j:
                continue
            expanded = [Fraction(0)] * (len(polynomial) + 1)
            for power, coefficient in enumerate(polynomial):
                expanded[power] -= coefficient * other / (x - other)
                expanded[power + 1] += coefficient / (x - other)
            polynomial = expanded
        coefficients = [a + b for a, b in zip(coefficients, polynomial)]
    if any(sum(coefficient * x ** power for power, coefficient in enumerate(coefficients)) != y
           for x, y in points):
        raise ValueError("The points do not lie on one function of the requested degree")
    return tuple(coefficients)


def _coordinate_points(data: object, bounds: tuple[int, ...]) -> tuple[tuple[int, int], ...]:
    if not _list(data) or not 1 <= len(data) <= 8:
        raise ValueError("A coordinate figure requires one through eight points")
    points: list[tuple[int, int]] = []
    for value in data:
        x, y = integers(value, -12, 12, 2)
        if not bounds[0] <= x <= bounds[1] or not bounds[2] <= y <= bounds[3]:
            raise ValueError("Point is outside the graph")
        points.append((x, y))
    if len(set(points)) != len(points):
        raise ValueError("Figure points must be distinct")
    return tuple(points)


@dataclass(frozen=True)
class Task:
    kind: str
    prompt: str
    hint: str
    explanation: str
    labels: tuple[str, ...] = ()
    answers: tuple[str, ...] = ()
    answer_denominators: tuple[int, ...] = field(default=(), repr=False)
    answer_fraction_denominators: tuple[int, ...] = field(default=(), repr=False)
    answer_formats: tuple[str, ...] = field(default=(), repr=False)
    answer_multiples: tuple[int, ...] = field(default=(), repr=False)
    decomposition_total: int | None = field(default=None, repr=False)
    one_to_one: bool = field(default=False, repr=False)
    collection: tuple[str, ...] = field(default=(), repr=False)
    collection_groups: bool = field(default=False, repr=False)
    clock: tuple[int, ...] = field(default=(), repr=False)
    ruler: tuple[str, int, int] | None = field(default=None, repr=False)
    row_equation: tuple[int, ...] = field(default=(), repr=False)
    show_array: bool = field(default=False, repr=False)
    cards: tuple[str, ...] = ()
    answer: tuple[int, ...] = ()
    order_dependencies: tuple[tuple[int, int], ...] = field(default=(), repr=False)
    columns: int = 0
    rows: int = 0
    counts: tuple[int, ...] = ()
    row_counts: tuple[int, ...] = ()
    column_counts: tuple[int, ...] = ()
    strip_partitions: tuple[int, ...] = field(default=(), repr=False)
    fraction_area_model: tuple[int, ...] = field(default=(), repr=False)
    cell_targets: tuple[int, ...] = field(default=(), repr=False)
    column_labels: tuple[str, ...] = field(default=(), repr=False)
    row_labels: tuple[str, ...] = field(default=(), repr=False)
    vertical_split: bool = field(default=False, repr=False)
    blue_tens_rows: bool = field(default=False, repr=False)
    dynamic_grid: bool = False
    layout: str = "rectangle"
    bounds: tuple[int, ...] = ()
    points: tuple[tuple[int, int], ...] = ()
    reference_points: tuple[tuple[int, int], ...] = field(default=(), repr=False)
    ordered: bool = False
    closed: bool = False
    geometry: GeometryGoal | None = None
    curve: str = ""
    minimum: int = 0
    maximum: int = 0
    denominator: int = 1
    partition: bool = False
    partition_choices: tuple[int, ...] = field(default=(), repr=False)
    solution_relation: str = field(default="", repr=False)
    values: tuple[Fraction, ...] = ()
    heights: tuple[int, ...] = ()
    histogram: bool = False
    start: int = 0
    stop: int = 0
    step: int = 1

    @classmethod
    def from_data(cls, data: object) -> Task:
        if not _dict(data):
            raise ValueError("Task must be an object")
        kind = text(data.get("kind"))
        common = ("kind", "prompt", "hint", "explanation")
        base = (kind, text(data.get("prompt")), text(data.get("hint")), text(data.get("explanation")))
        required = {
            "entry": {"labels", "answers"},
            "select": {"cards", "answer"},
            "order": {"cards", "answer"},
            "tiles": {"columns", "rows", "counts"},
            "plot": {"bounds", "points", "ordered", "closed"},
            "number_line": {"minimum", "maximum", "denominator", "values"},
            "box_plot": {"minimum", "maximum", "denominator", "values"},
            "dot_plot": {"minimum", "maximum", "denominator", "values"},
            "bars": {"labels", "values", "maximum"},
            "sequence": {"start", "stop", "step"},
        }
        optional: set[str] = ({"answer_denominators", "answer_fraction_denominators", "answer_formats", "answer_multiples", "collection", "collection_groups", "clock", "ruler",
                               "row_equation", "show_array",
                               "decomposition_total", "one_to_one"} if kind == "entry"
                              else {"order_dependencies"} if kind == "order"
                              else {"row_counts", "column_counts", "dynamic_grid", "layout", "vertical_split", "blue_tens_rows", "strip_partitions", "fraction_area_model", "cell_targets", "column_labels", "row_labels"} if kind == "tiles"
                              else {"constraints", "curve", "reference_points"} if kind == "plot"
                              else {"partition", "partition_choices", "solution_relation"} if kind == "number_line"
                              else {"histogram"} if kind == "bars" else set())
        if (kind not in required or not set(common) | required[kind] <= data.keys()
                or not data.keys() <= set(common) | required[kind] | optional):
            raise ValueError(f"Unknown kind or invalid task fields: {kind}")
        if kind == "entry":
            labels, answers = strings(data["labels"], maximum=6), strings(data["answers"], maximum=6)
            if len(labels) != len(answers):
                raise ValueError("Every answer needs one label")
            denominators = (integers(data["answer_denominators"], 0, 10000, len(answers))
                            if "answer_denominators" in data else ())
            fraction_denominators = (integers(data["answer_fraction_denominators"], 1, 10000)
                                     if "answer_fraction_denominators" in data else ())
            formats = strings(data["answer_formats"], maximum=6) if "answer_formats" in data else ()
            multiples = (integers(data["answer_multiples"], 0, 10000, len(answers))
                         if "answer_multiples" in data else ())
            decomposition_total = (integer(data["decomposition_total"], 2, 10)
                                   if "decomposition_total" in data else None)
            one_to_one = data.get("one_to_one", False)
            if type(one_to_one) is not bool:
                raise ValueError("one_to_one must be a boolean")
            collection = strings(data["collection"], maximum=5) if "collection" in data else ()
            collection_groups = data.get("collection_groups", False)
            if type(collection_groups) is not bool or (collection_groups and len(collection) != 4):
                raise ValueError("A grouped collection needs exactly four rows")
            clock: tuple[int, ...] = ()
            if "clock" in data:
                clock_data = data["clock"]
                if not _list(clock_data) or len(clock_data) != 2:
                    raise ValueError("A clock needs an hour and minute")
                hour, minute = integer(clock_data[0], 1, 12), integer(clock_data[1], 0, 30)
                if minute not in (0, 30):
                    raise ValueError("This clock supports whole hours and half hours")
                clock = (hour, minute)
            ruler: tuple[str, int, int] | None = None
            if "ruler" in data:
                model = data["ruler"]
                if not _dict(model) or set(model) != {"unit", "lengths"} or model["unit"] not in ("cm", "inches"):
                    raise ValueError("A ruler needs a supported unit and two lengths")
                lengths = integers(model["lengths"], 1, 12, 2)
                ruler = (text(model["unit"]), lengths[0], lengths[1])
            row_equation = integers(data["row_equation"], 1, 5, 2) if "row_equation" in data else ()
            show_array = data.get("show_array", False)
            if type(show_array) is not bool:
                raise ValueError("show_array must be a boolean")
            if collection and (len(answers) != 1 or len(collection[0]) > 8
                               or any(len(row) != len(collection[0]) or not re.fullmatch(r"[x.]+", row)
                                      for row in collection)
                               or not (0 if collection_groups else 1) <= sum(row.count("x") for row in collection) <= 20):
                raise ValueError("A collection needs one response and a rectangular grid of up to 20 objects")
            if formats and (len(formats) != len(answers) or any(
                item not in ("any", "fraction", "decimal", "expression", "numeral", "dollars") for item in formats
            )):
                raise ValueError("Answer formats must match the fields and use supported notation")
            if "answer_fraction_denominators" in data:
                exemplar = re.fullmatch(r"\d+\s*/\s*(\d+)", answers[0]) if len(answers) == 1 else None
                if (not fraction_denominators or len(fraction_denominators) > 20
                        or len(set(fraction_denominators)) != len(fraction_denominators)
                        or formats != ("fraction",) or denominators or multiples or collection
                        or clock or ruler or row_equation or one_to_one or decomposition_total is not None
                        or exemplar is None or int(exemplar[1]) not in fraction_denominators):
                    raise ValueError("Fraction denominator choices require one valid fraction exemplar and no other constraints")
            if decomposition_total is not None and (
                len(answers) != 4 or formats != ("numeral",) * 4 or denominators or multiples or collection or one_to_one
                or not _decomposition_pairs(answers, decomposition_total)
            ):
                raise ValueError("Two different decompositions need four numeral fields and valid exemplar pairs")
            if one_to_one and (not 2 <= len(answers) <= 4 or len(set(labels)) != len(labels)
                               or formats != ("numeral",) * len(answers) or denominators or multiples or collection
                               or decomposition_total is not None or not _one_to_one_counts(answers, len(answers))):
                raise ValueError("One-to-one counting needs distinct objects and each numeral from one to the object count")
            if clock and (len(answers) != 2 or formats != ("numeral", "numeral") or denominators or multiples
                          or collection or one_to_one or decomposition_total is not None or ruler):
                raise ValueError("A clock needs hour and minute numeral fields without other models")
            if ruler and (len(answers) != 3 or formats != ("numeral",) * 3 or denominators or multiples
                          or collection or one_to_one or decomposition_total is not None or clock):
                raise ValueError("A ruler needs three numeral fields without other models")
            if show_array and not row_equation:
                raise ValueError("An array requires a row equation")
            if row_equation and (len(answers) != 1 or formats or denominators or multiples or collection
                                 or clock or ruler or one_to_one or decomposition_total is not None
                                 or not _row_equation_matches(answers[0], row_equation[0], row_equation[1])):
                raise ValueError("A row equation needs one valid addition equation and no other constraints")
            for index, answer_format in enumerate(formats):
                if answer_format == "expression" and (
                    (denominators and denominators[index]) or (multiples and multiples[index])
                    or _expression_form(answers[index]) is None
                ):
                    raise ValueError("Expression answers require a valid expression without numeric constraints")
                if answer_format == "numeral" and (
                    (denominators and denominators[index]) or re.fullmatch(r"\d+", answers[index]) is None
                ):
                    raise ValueError("Numeral answers require nonnegative whole-number digits without a denominator constraint")
                if answer_format == "dollars" and (
                    (denominators and denominators[index]) or (multiples and multiples[index])
                    or re.fullmatch(r"\$?\d+\.\d{2}", answers[index]) is None
                ):
                    raise ValueError("Dollar answers require two decimal places without numeric constraints")
            return cls(*base, labels=labels, answers=answers, answer_denominators=denominators,
                       answer_fraction_denominators=fraction_denominators,
                       answer_formats=formats, answer_multiples=multiples, collection=collection,
                       collection_groups=collection_groups,
                       decomposition_total=decomposition_total, one_to_one=one_to_one, clock=clock, ruler=ruler,
                       row_equation=row_equation, show_array=show_array)
        if kind in ("select", "order"):
            cards = strings(data["cards"])
            answer = integers(data["answer"], 0, len(cards) - 1)
            if not answer or len(set(answer)) != len(answer) or len(set(cards)) != len(cards):
                raise ValueError("Cards and answer indices must be distinct and nonempty")
            if kind == "order" and set(answer) != set(range(len(cards))):
                raise ValueError("Ordered answer must use every card exactly once")
            dependencies: list[tuple[int, int]] = []
            if "order_dependencies" in data:
                raw_dependencies = data["order_dependencies"]
                if not _list(raw_dependencies) or not raw_dependencies:
                    raise ValueError("Order dependencies must be a nonempty list")
                for raw_pair in raw_dependencies:
                    pair = integers(raw_pair, 0, len(cards) - 1, 2)
                    if pair[0] == pair[1] or answer.index(pair[0]) >= answer.index(pair[1]):
                        raise ValueError("Order dependencies must agree with the authored order")
                    dependencies.append((pair[0], pair[1]))
                if len(set(dependencies)) != len(dependencies):
                    raise ValueError("Order dependencies must be distinct")
            return cls(*base, cards=cards, answer=answer, order_dependencies=tuple(dependencies))
        if kind == "tiles":
            columns, rows = integer(data["columns"], 1, 12), integer(data["rows"], 1, 10)
            counts = integers(data["counts"], 0, columns * rows)
            row_counts = integers(data.get("row_counts", []), 0, columns)
            column_counts = integers(data.get("column_counts", []), 0, rows)
            strip_partitions = (integers(data["strip_partitions"], 2, 12, 2)
                                if "strip_partitions" in data else ())
            fraction_area_model = (integers(data["fraction_area_model"], 1, 11, 2)
                                   if "fraction_area_model" in data else ())
            if not counts or len(counts) > 3 or sum(counts) > columns * rows:
                raise ValueError("Tile counts exceed the board or available colors")
            if row_counts and (len(row_counts) != rows or sum(row_counts) != sum(counts)):
                raise ValueError("Inconsistent row counts")
            if column_counts and (len(column_counts) != columns or sum(column_counts) != sum(counts)):
                raise ValueError("Inconsistent column counts")
            if row_counts and column_counts:
                remaining = list(column_counts)
                for required in sorted(row_counts, reverse=True):
                    selected = sorted(range(columns), key=lambda index: remaining[index], reverse=True)[:required]
                    if any(remaining[index] <= 0 for index in selected):
                        raise ValueError("Row and column counts cannot share a tile layout")
                    for index in selected:
                        remaining[index] -= 1
            dynamic, layout = data.get("dynamic_grid", False), data.get("layout", "rectangle")
            vertical_split = data.get("vertical_split", False)
            blue_tens_rows = data.get("blue_tens_rows", False)
            if (type(dynamic) is not bool or type(vertical_split) is not bool
                    or type(blue_tens_rows) is not bool or layout not in ("rectangle", "circle")):
                raise ValueError("Invalid partition construction settings")
            if vertical_split and (layout != "rectangle" or dynamic or columns % 2
                                   or counts != (columns * rows // 2, columns * rows // 2)):
                raise ValueError("Vertical split requires a full rectangle in two equal colored regions")
            blue_count = next(iter(counts))
            if blue_tens_rows and (layout != "rectangle" or dynamic or vertical_split or columns != 10
                                   or len(counts) > 2 or not blue_count or blue_count % 10
                                   or (len(counts) == 2 and counts[1] >= 10)
                                   or row_counts or column_counts):
                raise ValueError("Tens rows require blue full tens and fewer than ten gold ones")
            if strip_partitions and (
                rows != 2 or layout != "rectangle" or dynamic or vertical_split or blue_tens_rows
                or column_counts or len(counts) != 1 or len(row_counts) != 2
                or strip_partitions[0] == strip_partitions[1]
                or any(columns % parts for parts in strip_partitions)
                or row_counts[0] != row_counts[1] or row_counts[0] == 0
                or any(row_counts[y] % (columns // parts) for y, parts in enumerate(strip_partitions))
            ):
                raise ValueError("Fraction strips need two equal, nonempty same-whole rows with compatible partitions")
            if fraction_area_model:
                width, height = fraction_area_model
                if (width >= columns or height >= rows or layout != "rectangle" or dynamic
                        or vertical_split or blue_tens_rows or strip_partitions or row_counts or column_counts
                        or counts != (width * (rows - height), height * (columns - width), width * height)):
                    raise ValueError("Fraction area model requires two proper overlapping bands on one whole")
            targets = integers(data["cell_targets"], 0, 1, columns * rows) if "cell_targets" in data else ()
            column_labels = strings(data["column_labels"], maximum=12) if "column_labels" in data else ()
            row_labels = strings(data["row_labels"], maximum=10) if "row_labels" in data else ()
            if targets and (
                counts != (sum(targets),) or dynamic or layout != "rectangle"
                or row_counts or column_counts or strip_partitions or fraction_area_model
                or vertical_split or blue_tens_rows
                or len(column_labels) != columns or len(row_labels) != rows
                or len(set(column_labels)) != columns or len(set(row_labels)) != rows
            ):
                raise ValueError("A labeled event grid needs one binary target per cell and matching labels")
            if not targets and (column_labels or row_labels):
                raise ValueError("Grid labels require explicit cell targets")
            return cls(*base, columns=columns, rows=rows, counts=counts,
                       row_counts=row_counts, column_counts=column_counts, strip_partitions=strip_partitions,
                       fraction_area_model=fraction_area_model,
                       cell_targets=targets, column_labels=column_labels, row_labels=row_labels,
                       vertical_split=vertical_split,
                       blue_tens_rows=blue_tens_rows, dynamic_grid=dynamic, layout=layout)
        if kind == "plot":
            bounds = integers(data["bounds"], -12, 12, 4)
            x0, x1, y0, y1 = bounds
            if x0 >= x1 or y0 >= y1 or type(data["ordered"]) is not bool or type(data["closed"]) is not bool:
                raise ValueError("Invalid plotting bounds or flags")
            points = _coordinate_points(data["points"], bounds)
            reference = _coordinate_points(data["reference_points"], bounds) if "reference_points" in data else ()
            geometry = GeometryGoal.from_data(data["constraints"]) if "constraints" in data else None
            if geometry is not None and (not data["closed"] or not geometry.matches(points)):
                raise ValueError("Authored example must satisfy its own geometric constraints")
            curve = data.get("curve", "")
            if not isinstance(curve, str) or curve not in ("", "linear", "quadratic") or (curve and geometry):
                raise ValueError("Invalid curve construction setting")
            if curve:
                coefficients = curve_coefficients(points, 1 if curve == "linear" else 2)
                if curve == "quadratic" and not coefficients[2]:
                    raise ValueError("A quadratic graph needs a nonzero squared coefficient")
            return cls(*base, bounds=bounds, points=tuple(points),
                       ordered=data["ordered"], closed=data["closed"], geometry=geometry, curve=curve,
                       reference_points=reference)
        if kind in ("number_line", "box_plot", "dot_plot"):
            minimum, maximum = integer(data["minimum"], -100, 100), integer(data["maximum"], -100, 100)
            denominator = integer(data["denominator"], 1, 12)
            values = tuple(rational(value) for value in strings(data["values"], maximum=40 if kind == "dot_plot" else 8))
            partition = data.get("partition", False)
            if type(partition) is not bool:
                raise ValueError("Partition flag must be boolean")
            choices = (integers(data["partition_choices"], 1, 12)
                       if "partition_choices" in data else ())
            if "partition_choices" in data and (
                not partition or not choices or len(set(choices)) != len(choices)
                or denominator not in choices
            ):
                raise ValueError("Partition choices require a partition task and include its exemplar denominator")
            if (minimum >= maximum or (kind == "number_line" and len(set(values)) != len(values)) or any(
                not minimum <= value <= maximum or (value * denominator).denominator != 1
                for value in values
            )):
                raise ValueError("Number-line targets must be distinct and on its tick lattice")
            if kind == "box_plot" and (len(values) != 5 or tuple(sorted(values)) != values):
                raise ValueError("Box plot needs an ordered five-number summary")
            if kind == "dot_plot" and max(Counter(values).values()) > 8:
                raise ValueError("Dot plot supports up to eight stacked observations at a value")
            relation = data.get("solution_relation", "")
            if (not isinstance(relation, str) or relation not in ("", "<", "<=", ">", ">=")
                    or (relation and (kind != "number_line" or len(values) != 1 or partition or choices
                                      or not minimum < values[0] < maximum))):
                raise ValueError("A solution ray needs one interior endpoint, a relation and fixed tick spacing")
            return cls(*base, minimum=minimum, maximum=maximum,
                       denominator=denominator, values=values, partition=partition,
                       partition_choices=choices, solution_relation=relation)
        if kind == "bars":
            labels = strings(data["labels"])
            maximum = integer(data["maximum"], 1, 20)
            heights = integers(data["values"], 0, maximum, len(labels))
            histogram = data.get("histogram", False)
            if type(histogram) is not bool:
                raise ValueError("Histogram flag must be boolean")
            return cls(*base, labels=labels, heights=heights, maximum=maximum, histogram=histogram)
        start, stop, step = (integer(data[key], -10000, 10000) for key in ("start", "stop", "step"))
        if not step or (stop - start) * step < 0 or (stop - start) % step or abs((stop - start) // step) > 119:
            raise ValueError("Sequence must reach its endpoint in one through 120 terms")
        return cls(*base, start=start, stop=stop, step=step)

    @property
    def sequence(self) -> tuple[int, ...]:
        return tuple(range(self.start, self.stop + (1 if self.step > 0 else -1), self.step))


@dataclass
class Response:
    entries: list[str] = field(default_factory=list[str])
    indices: list[int] = field(default_factory=list[int])
    cells: dict[tuple[int, int], int] = field(default_factory=dict[tuple[int, int], int])
    points: list[tuple[int, int]] = field(default_factory=list[tuple[int, int]])
    positions: list[Fraction] = field(default_factory=list[Fraction])
    heights: list[int] = field(default_factory=list[int])
    sequence: list[int] = field(default_factory=list[int])
    attempted_term: int | None = None
    denominator: int = 1
    columns: int = 1
    rows: int = 1

    def summary(self) -> str:
        if self.entries and self.positions:
            return f"Ray controls: {self.entries}; endpoint positions: {self.positions}"[:1500]
        if self.attempted_term is not None:
            return f"Counting prefix: {self.sequence}; attempted next term: {self.attempted_term}"[:1500]
        if self.entries:
            return "; ".join(self.entries)[:1000]
        if self.cells:
            return f"Grid {self.columns}x{self.rows}: {sorted(self.cells.items())}"[:1500]
        if self.positions:
            return f"Partitions per unit: {self.denominator}; positions: {self.positions}"[:1500]
        return str(self.indices or self.points or self.positions or self.heights or self.sequence)[:1500]


def check(task: Task, response: Response) -> bool:
    """Assess exactly the authored construction, not a proxy such as mouse clicks."""
    if task.kind == "entry":
        if len(response.entries) != len(task.answers):
            return False
        if task.answer_fraction_denominators:
            if len(response.entries) != 1 or len(response.entries[0]) > 120:
                return False
            fraction = re.fullmatch(r"\s*\d+\s*/\s*(\d+)\s*", response.entries[0])
            if fraction is None or int(fraction[1]) not in task.answer_fraction_denominators:
                return False
        if task.row_equation:
            return _row_equation_matches(response.entries[0], task.row_equation[0], task.row_equation[1])
        if task.one_to_one:
            return _one_to_one_counts(response.entries, len(task.answers))
        if task.decomposition_total is not None:
            return _decomposition_pairs(response.entries, task.decomposition_total)
        denominators = task.answer_denominators or (0,) * len(task.answers)
        formats = task.answer_formats or ("any",) * len(task.answers)
        multiples = task.answer_multiples or (0,) * len(task.answers)
        if (len(denominators) != len(task.answers) or len(formats) != len(task.answers)
                or len(multiples) != len(task.answers)):
            return False
        for actual, expected, denominator, answer_format, multiple in zip(
            response.entries, task.answers, denominators, formats, multiples
        ):
            if denominator or answer_format != "any" or multiple:
                if len(actual) > 120:
                    return False
            if denominator:
                fraction = re.fullmatch(r"\s*[+-]?\d+\s*/\s*(\d+)\s*", actual)
                if fraction is None or int(fraction[1]) != denominator:
                    return False
            if answer_format == "fraction":
                fraction = re.fullmatch(r"\s*[+−-]?(?:\d+\s+)?\d+\s*/\s*(\d+)\s*", actual)
                if fraction is None or int(fraction[1]) == 0:
                    return False
            elif answer_format == "decimal":
                if re.fullmatch(r"\s*[+−-]?(?:\d+\.\d+|\.\d+)\s*", actual) is None:
                    return False
            elif answer_format == "numeral":
                if re.fullmatch(r"\s*\d+\s*", actual) is None:
                    return False
            elif answer_format == "dollars":
                if re.fullmatch(r"\s*\$?\d+\.\d{2}\s*", actual) is None:
                    return False
            elif answer_format == "expression":
                actual_form = _expression_form(actual)
                if denominator or multiple or actual_form is None or actual_form != _expression_form(expected):
                    return False
                continue
            elif answer_format != "any":
                return False
            if multiple:
                literal = actual.strip()
                if not (re.fullmatch(r"[+−-]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+|\d+\s*/\s*\d+)", literal)
                        or re.fullmatch(r"[+−-]?\d+\s+\d+/\d+", literal)):
                    return False
                number = numeric_value(literal[1:] if literal.startswith("+") else literal)
                if number is None or number.denominator != 1 or number.numerator % multiple:
                    return False
            elif not answers_match(actual, expected):
                return False
        return True
    if task.kind in ("order", "select"):
        if any(type(index) is not int or not 0 <= index < len(task.cards) for index in response.indices):
            return False
        if len(set(response.indices)) != len(response.indices):
            return False
        if task.kind == "select":
            return set(response.indices) == set(task.answer)
        if not task.order_dependencies:
            return tuple(response.indices) == task.answer
        if len(response.indices) != len(task.cards):
            return False
        positions = {index: position for position, index in enumerate(response.indices)}
        return all(before in positions and after in positions and positions[before] < positions[after]
                   for before, after in task.order_dependencies)
    if task.kind == "tiles":
        if task.dynamic_grid and (response.columns != task.columns or response.rows != task.rows):
            return False
        if any(not (0 <= x < task.columns and 0 <= y < task.rows and 1 <= color <= len(task.counts))
               for (x, y), color in response.cells.items()):
            return False
        if task.cell_targets and any(
            response.cells.get((x, y), 0) != task.cell_targets[y * task.columns + x]
            for y in range(task.rows) for x in range(task.columns)
        ):
            return False
        counts = tuple(sum(value == color for value in response.cells.values())
                       for color in range(1, len(task.counts) + 1))
        rows = tuple(sum((x, y) in response.cells for x in range(task.columns)) for y in range(task.rows))
        columns = tuple(sum((x, y) in response.cells for y in range(task.rows)) for x in range(task.columns))
        if task.vertical_split:
            left = response.cells.get((0, 0))
            right = response.cells.get((task.columns // 2, 0))
            if (left not in (1, 2) or right not in (1, 2) or left == right
                    or any(response.cells.get((x, y)) != (left if x < task.columns // 2 else right)
                           for y in range(task.rows) for x in range(task.columns))):
                return False
        if task.blue_tens_rows and any(
                sum(response.cells.get((x, y)) == 1 for x in range(task.columns)) not in (0, 10)
                for y in range(task.rows)):
            return False
        if task.strip_partitions and any(
                ((x, y) in response.cells) != (x < task.row_counts[y])
                for y in range(2) for x in range(task.columns)):
            return False
        if task.fraction_area_model:
            width, height = task.fraction_area_model
            if any(response.cells.get((x, y), 0) !=
                   (3 if x < width and y < height else 1 if x < width else 2 if y < height else 0)
                   for y in range(task.rows) for x in range(task.columns)):
                return False
        return (counts == task.counts and (not task.row_counts or rows == task.row_counts)
                and (not task.column_counts or columns == task.column_counts))
    if task.kind == "plot":
        if any(not task.bounds[0] <= x <= task.bounds[1] or not task.bounds[2] <= y <= task.bounds[3]
               for x, y in response.points):
            return False
        if task.geometry is not None:
            return task.geometry.matches(response.points)
        if task.curve:
            degree = 1 if task.curve == "linear" else 2
            try:
                return curve_coefficients(response.points, degree) == curve_coefficients(task.points, degree)
            except ValueError:
                return False
        if len(response.points) != len(task.points) or len(set(response.points)) != len(response.points):
            return False
        return (tuple(response.points) == task.points if task.ordered else set(response.points) == set(task.points))
    if task.kind == "number_line":
        if task.solution_relation:
            expected = ["left" if task.solution_relation.startswith("<") else "right",
                        "closed" if "=" in task.solution_relation else "open"]
            return (response.entries == expected and len(response.positions) == 1
                    and response.positions[0] == task.values[0])
        partition_ok = (type(response.denominator) is int and response.denominator in task.partition_choices
                       and all((position * response.denominator).denominator == 1 for position in response.positions)
                       if task.partition_choices else
                       not task.partition or response.denominator == task.denominator)
        return (partition_ok
                and len(response.positions) == len(task.values) and set(response.positions) == set(task.values))
    if task.kind == "box_plot":
        return tuple(response.positions) == task.values
    if task.kind == "dot_plot":
        return Counter(response.positions) == Counter(task.values)
    if task.kind == "bars":
        return tuple(response.heights) == task.heights
    if task.kind == "sequence":
        return tuple(response.sequence) == task.sequence
    raise ValueError(f"Unsupported task kind: {task.kind}")


def incorrect_feedback(task: Task, response: Response) -> str:
    """Offer response-specific checks without diagnosing the learner's reasoning."""
    focus = ""
    if task.solution_relation:
        if len(response.positions) != 1 or response.positions[0] != task.values[0]:
            focus = " Locate the boundary where the two sides are equal; a boundary alone is not the whole solution set."
        elif len(response.entries) != 2 or response.entries[0] != ("left" if task.solution_relation.startswith("<") else "right"):
            focus = " Check a value on each side of the boundary in the original inequality. Shade the side whose values satisfy it."
        else:
            focus = " Decide whether equality satisfies the original inequality. An open endpoint excludes equality; a closed endpoint includes it."
    elif task.kind == "entry" and task.one_to_one:
        focus = f" Give each object one different counting numeral from 1 to {len(task.answers)}; do not skip or reuse a numeral."
    elif task.kind == "entry" and task.decomposition_total is not None:
        entries = response.entries
        if len(entries) != 4 or any(len(value) > 120 or re.fullmatch(r"\s*\d+\s*", value) is None
                                    for value in entries):
            focus = " Enter a whole-number numeral in each box."
        else:
            a, b, c, d = (int(value) for value in entries)
            wrong_pairs = [name for name, pair_sum in (("First", a + b), ("Second", c + d))
                           if pair_sum != task.decomposition_total]
            if len(wrong_pairs) == 2:
                focus = f" Each pair must add to {task.decomposition_total}."
            elif wrong_pairs:
                focus = f" The {wrong_pairs[0].lower()} pair must add to {task.decomposition_total}."
            else:
                focus = " Both pairs have the same counts; reversing them does not make a different pair for this challenge."
    elif task.kind == "entry" and len(response.entries) == len(task.answers):
        wrong: list[str] = []
        for i, (actual, expected) in enumerate(zip(response.entries, task.answers)):
            single = replace(
                task, labels=(task.labels[i],), answers=(expected,),
                answer_denominators=(task.answer_denominators[i],) if task.answer_denominators else (),
                answer_formats=(task.answer_formats[i],) if task.answer_formats else (),
                answer_multiples=(task.answer_multiples[i],) if task.answer_multiples else (),
            )
            if not check(single, Response(entries=[actual])):
                wrong.append(task.labels[i])
        if wrong:
            focus = " Review: " + "; ".join(wrong) + "."
        if (task.clock and task.labels == ("hour", "minutes")
                and task.answers == tuple(map(str, task.clock))
                and task.answer_formats == ("numeral", "numeral")
                and all(re.fullmatch(r"\s*\d{1,3}\s*", value) for value in response.entries)):
            hour, minute = task.clock
            entered_hour, entered_minute = map(int, response.entries)
            if minute == 30 and entered_minute == 30 and entered_hour == hour % 12 + 1:
                focus += " Check the hour the short hand has already passed, not the next hour."
            elif entered_hour == hour and ((minute == 30 and entered_minute == 6)
                                            or (minute == 0 and entered_minute == 12)):
                focus += " Check what the long hand's clock-face number means in minutes."
        elif task.ruler:
            unit, a, b = task.ruler
            if (task.labels == (f"A ({unit})", f"B ({unit})", f"difference ({unit})")
                    and task.answers == (str(a), str(b), str(abs(a-b)))
                    and task.answer_formats == ("numeral",) * 3
                    and all(re.fullmatch(r"\s*\d{1,3}\s*", value) for value in response.entries)):
                entered_a, entered_b, difference = map(int, response.entries)
                if (entered_a, entered_b) == (a, b):
                    possible_checks: list[str] = []
                    if difference == abs(a-b) + 1:
                        possible_checks.append("Count the spaces between the end marks, not the marks themselves.")
                    if difference == max(a, b):
                        possible_checks.append("Compare the extra length past the shorter strip, not the whole longer strip.")
                    if difference == a + b:
                        possible_checks.append("Compare the lengths instead of joining them.")
                    if len(possible_checks) == 1:
                        focus += " " + possible_checks[0]
    elif task.kind == "sequence" and response.attempted_term is not None:
        focus = " The last number does not follow the counting rule."
    return f"Not yet.{focus} Hint: {task.hint} This hint counts as help on your next attempt."


@dataclass(frozen=True)
class CourseLesson:
    id: str
    grade: int
    track: str
    standards: tuple[str, ...]
    title: str
    discover: str
    teaching: tuple[str, ...]
    worked: str
    guided: Task
    independent: Task
    application: Task
    retention: Task
    misconception: str
    support_note: str

    def task(self, stage: str) -> Task:
        if stage not in TASK_STAGES:
            raise ValueError(f"Not an assessment stage: {stage}")
        return getattr(self, stage)

    @classmethod
    def from_data(cls, data: object) -> CourseLesson:
        fields = {"id", "grade", "track", "standards", "title", "discover", "teaching", "worked",
                  *TASK_STAGES, "misconception", "support_note"}
        if not _dict(data) or set(data) != fields:
            raise ValueError("Lesson has invalid fields")
        identifier, track, grade = text(data["id"]), text(data["track"]), integer(data["grade"], 0, 9)
        standards = strings(data["standards"], maximum=20)
        if len(set(standards)) != len(standards):
            raise ValueError(f"Duplicate standards in {identifier}")
        if track not in ("core", "enrichment", "algebra"):
            raise ValueError(f"Invalid track in {identifier}")
        algebra_ids = {standard for unit in ALGEBRA_I for standard in unit.standards}
        if track == "algebra":
            if grade != 9 or identifier not in {"ALG." + key for key in algebra_ids} or identifier[4:] not in standards or any(
                key not in algebra_ids for key in standards
            ):
                raise ValueError(f"Invalid Algebra I mapping: {identifier}")
        elif grade == 9 or any(
            key not in STANDARD_BY_ID or STANDARD_BY_ID[key].grade != grade for key in standards
        ):
            raise ValueError(f"Invalid same-grade standards mapping: {identifier}")
        if track == "core" and (identifier not in {s.id for s in LEAF_STANDARDS} or identifier not in standards):
            raise ValueError(f"Core lesson must identify its exact leaf: {identifier}")
        if track == "enrichment" and identifier != f"ENRICH.{'K' if grade == 0 else grade}":
            raise ValueError(f"Enrichment ID must identify its grade: {identifier}")
        tasks = {stage: Task.from_data(data[stage]) for stage in TASK_STAGES}
        signatures = {(task.kind, task.prompt) for task in tasks.values()}
        if len(signatures) != 4:
            raise ValueError(f"All assessment stages need fresh tasks: {identifier}")
        return cls(
            identifier, grade, track, standards, text(data["title"]), text(data["discover"]),
            strings(data["teaching"], 2, 20), text(data["worked"]),
            tasks["guided"], tasks["independent"], tasks["application"], tasks["retention"],
            text(data["misconception"]), text(data["support_note"]),
        )


def load_course(directory: Path | None = None) -> tuple[CourseLesson, ...]:
    directory = Path(__file__).parent if directory is None else directory
    lessons: list[CourseLesson] = []
    for filename in COURSE_FILES:
        raw: object = json.loads((directory / filename).read_text(encoding="utf-8"))
        if not _list(raw):
            raise ValueError(f"{filename}: expected a lesson array")
        for data in raw:
            try:
                lessons.append(CourseLesson.from_data(data))
            except ValueError as error:
                identifier = data.get("id", "?") if _dict(data) else "?"
                raise ValueError(f"{filename}, {identifier}: {error}") from error
    keys = [lesson.id for lesson in lessons]
    expected = ({s.id for s in LEAF_STANDARDS}
                | {f"ENRICH.{grade}" for grade in ("K", *range(1, 9))}
                | {"ALG." + s for unit in ALGEBRA_I for s in unit.standards})
    if len(set(keys)) != len(keys) or set(keys) != expected:
        raise ValueError(f"Course IDs mismatch. Missing: {sorted(expected - set(keys))}; "
                         f"extra: {sorted(set(keys) - expected)}; duplicates: {len(keys) - len(set(keys))}")
    return tuple(lessons)
