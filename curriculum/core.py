"""Shared building blocks for the grade-level question generators.

Every grade module (grade_k.py ... grade_8.py) exposes ``SKILLS``: a tuple of
:class:`Skill`. Each skill is tagged with the Common Core State Standard
(CCSS-M) it practices, e.g. ``"3.NF.A.3"``, and has a generator that takes a
``random.Random`` and returns the dict produced by :func:`q` or :func:`pick`.

Visual vocabulary (the optional ``visual`` tuple, drawn by game_ui.py in a
1110 x 220 panel above the answers). Item names for icons are listed in ITEMS.

  ("count", item, n)                      n icons (n <= 20)
  ("add", item, a, b)                     a icons + b icons (a + b <= 20)
  ("take", item, a, b)                    a icons, the last b crossed out
  ("compare", item, a, b)                 two groups side by side (each <= 10)
  ("tenframe", n)                         ten frame(s), n <= 20 dots
  ("blocks", tens, ones[, hundreds])      base-ten blocks (hundreds <= 9, tens <= 9, ones <= 9)
  ("coins", quarters, dimes, nickels[, pennies])
  ("array", rows, cols, item)             rows x cols grid of icons (<= 6 x 10)
  ("fraction", n, d)                      bar split into d parts, n shaded (d <= 12)
  ("pie", n, d)                           circle split into d parts, n shaded (d <= 12)
  ("numberline", lo, hi, ticks, marked, label_ticks)
                                          lo..hi split into `ticks` equal steps; `marked`
                                          (number / Fraction / None) gets a red dot; when
                                          label_ticks is True every tick is labeled,
                                          otherwise only the ends. A marked point is
                                          labeled "?" so it never gives away the answer.
  ("clock", hour, minute)                 analog clock face
  ("ruler", length, unit)                 a bar from 0 to `length` on a ruler (length <= 12), unit "in"/"cm"
  ("lengths", ((label, length), ...))     2-4 labeled horizontal ribbons for comparing lengths
  ("balance", heavy_item, light_item)     a tipped balance scale, heavy side down
  ("shape", name)                         one 2-D shape, see SHAPES
  ("solid", name, *labels)                one 3-D shape (see SOLIDS) with optional labels such as "r = 3"
  ("parts", shape, d, shaded)             "circle" or "rectangle" cut into d equal parts, `shaded` filled
  ("rect", length, width[, unit])         rectangle on a unit grid (length <= 12, width <= 10)
  ("lshape", w1, h1, w2, h2[, unit])      rectilinear L-shape: a w1 x h1 rectangle with a w2 x h2 one on top
  ("box", l, w, h)                        rectangular prism made of unit cubes (each <= 8)
  ("cube_layers", rows, cols, layers)     separate top views of one-cube-high layers
  ("triangle", base, height)              triangle with base and dashed height
  ("right_triangle", a, b, c)             right triangle; any side may be "?" (string)
  ("circle", r)                           circle showing the radius
  ("angle", degrees, label)               an angle drawn to size with `label` (e.g. "?" or "50°")
  ("protractor", degrees)                 a marked 0–180 degree protractor with an aligned ray
  ("angle_pair", kind, known)             kind: "supplementary", "complementary", "vertical" or
                                          "transversal"; shows `known`° and "x"
  ("tri_angles", a, b)                    triangle with angles a°, b° and "x"
  ("bars", labels, values)                bar graph, up to 5 bars, values <= 20
  ("pictograph", labels, values, item)    picture graph, each icon = 1, values <= 10
  ("dotplot", lo, hi, step, values)       line plot; ticks lo..hi by `step` (int or Fraction)
  ("histogram", start, width, counts)     adjacent half-open intervals with integer counts
  ("boxplot", min, q1, median, q3, max)  five-number box plot on an integer number line
  ("triangular_prism_net", a, b, c, l)   right-triangular prism net with labeled face areas
  ("table", rows)                         small table; rows = ((label, v1, v2, ...), ...) as
                                          strings, <= 4 rows and <= 7 values per row
  ("coord", points, polygons, quadrants)  coordinate grid; points = ((label, x, y), ...);
                                          polygons = (((x, y), ...), ...) filled shapes;
                                          quadrants is 1 (first quadrant only) or 4. |x|, |y| <= 10
  ("line", x1, y1, x2, y2)                coordinate grid with a segment between two points
  ("scatter", points, trend)              scatter plot of (x, y) points (0..10); trend is
                                          (m, b) for a drawn line or None
  ("gems", red, blue, green)              colored gems in a bag (total <= 14)
  ("spinner", colors)                     spinner with equal sections, e.g. ("red", "blue", "blue")
"""
from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Iterable
from decimal import Decimal
from fractions import Fraction
import hashlib
import random
import re
from typing import TYPE_CHECKING, Callable, SupportsIndex, SupportsInt, TypedDict

if TYPE_CHECKING:
    from manipulatives import ArithmeticSpec, BaseTenSpec, FractionStripSpec

CHOICE_COUNT = 4

VISUAL_KINDS = (
    "count", "add", "take", "compare", "tenframe", "blocks", "coins", "array", "fraction", "pie", "numberline",
    "clock", "ruler", "lengths", "balance", "shape", "solid", "parts", "rect", "lshape", "box", "triangle",
    "right_triangle", "circle", "angle", "protractor", "angle_pair", "tri_angles", "bars", "pictograph", "dotplot", "table",
    "cube_layers", "histogram", "boxplot", "triangular_prism_net",
    "coord", "line", "scatter", "gems", "spinner",
)

ITEMS = ("egg", "berry", "leaf", "star", "apple", "ball", "fish", "flower", "rock", "feather", "shell", "gear")
SHAPES = ("circle", "triangle", "square", "rectangle", "rhombus", "trapezoid", "parallelogram", "pentagon",
          "hexagon", "octagon", "right triangle", "equilateral triangle", "isosceles triangle", "obtuse triangle",
          "acute triangle", "kite")
SOLIDS = ("cube", "sphere", "cylinder", "cone", "rectangular prism", "square pyramid", "triangular prism")
COLORS = ("red", "blue", "green", "yellow", "purple", "orange")


def multiplication_identity(rows: int, columns: int) -> str:
    identity = ("multiplication-v1", *sorted((rows, columns)))
    return hashlib.sha256(repr(identity).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Skill:
    name: str
    standard: str
    generate: Callable[[random.Random], QuestionData | FixedQuestionData]


# ---------------------------------------------------------------------------
# Answer helpers
# ---------------------------------------------------------------------------
_SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


def normalize_answer(value: object) -> str:
    text = str(value).strip().lower()
    for old, new in (("π", "pi"), ("−", "-"), (" ", ""), ("$", ""), ("¢", "")):
        text = text.replace(old, new)
    return text


def _numeric_value(value: object) -> Fraction | None:
    raw = str(value).strip().lower()
    for old, new in (("−", "-"), ("$", ""), ("¢", "")):
        raw = raw.replace(old, new)
    mixed = re.fullmatch(r"(-?)(\d+)\s+(\d+)/(\d+)", raw)
    if mixed:
        sign, whole, num, den = mixed.groups()
        if int(den) == 0:
            return None
        value = int(whole) + Fraction(int(num), int(den))
        return -value if sign else value
    text = normalize_answer(value)
    if "," in text and text.replace(",", "").lstrip("-").replace(".", "", 1).isdigit():
        text = text.replace(",", "")
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError):
        return None


def answers_match(given: object, expected: object) -> bool:
    given_value, expected_value = _numeric_value(given), _numeric_value(expected)
    if given_value is not None and expected_value is not None:
        return given_value == expected_value
    return normalize_answer(given) == normalize_answer(expected)


def choice_key(value: object) -> tuple[str, Fraction | str]:
    number = _numeric_value(value)
    return ("n", number) if number is not None else ("s", normalize_answer(value))


def numeric_value(value: object) -> Fraction | None:
    """Exact Fraction for numeric answer text (handles $, ¢, −, commas), else None."""
    return _numeric_value(value)


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------
def fmt_int(n: int) -> str:
    """Integers with thousands separators from 10,000 up (4-digit numbers stay plain)."""
    text = f"{abs(n):,}" if abs(n) >= 10000 else str(abs(n))
    return ("−" if n < 0 else "") + text


def fmt_signed(n: SupportsInt | SupportsIndex | str | bytes | bytearray) -> str:
    """Number with a true minus sign (−) for negatives; Fractions as a/b."""
    if isinstance(n, Fraction):
        return fmt_fraction(n)
    return fmt_int(int(n))


def fmt_fraction(value: Fraction) -> str:
    value = Fraction(value)
    sign = "−" if value < 0 else ""
    value = abs(value)
    return sign + (str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}")


def fmt_mixed(value: Fraction) -> str:
    """Mixed number such as 2 1/3 (proper fractions and whole numbers unchanged)."""
    value = Fraction(value)
    whole, rest = divmod(abs(value.numerator), value.denominator)
    sign = "−" if value < 0 else ""
    if whole == 0 or rest == 0:
        return fmt_fraction(value)
    return f"{sign}{whole} {rest}/{value.denominator}"


def fmt_decimal(value: Fraction | int | float | str | Decimal) -> str:
    """Exact decimal text for values whose denominator divides a power of 10."""
    value = Fraction(value)
    places = 0
    while (value * 10 ** places).denominator != 1:
        places += 1
        if places > 12:
            raise ValueError(f"{value} is not a terminating decimal")
    scaled = abs(int(value * 10 ** places))
    sign = "−" if value < 0 else ""
    if places == 0:
        return f"{sign}{scaled}"
    digits = str(scaled).rjust(places + 1, "0")
    return f"{sign}{digits[:-places]}.{digits[-places:]}"


def fmt_money(cents: int) -> str:
    sign = "−" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}${cents // 100:,}.{cents % 100:02d}"


def superscript(n: int) -> str:
    return str(n).translate(str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻"))


def term(coef: int, var: str = "x", first: bool = True) -> str:
    """Pretty linear term: term(1)='x', term(-1)='−x', term(3, first=False)=' + 3x'."""
    body = var if abs(coef) == 1 else f"{abs(coef)}{var}"
    if first:
        return ("−" if coef < 0 else "") + body
    return (" − " if coef < 0 else " + ") + body


def const(n: int, first: bool = False) -> str:
    """Pretty constant: const(5)=' + 5', const(-5)=' − 5', const(0)=''."""
    if first:
        return fmt_signed(n)
    if n == 0:
        return ""
    return f" − {abs(n)}" if n < 0 else f" + {n}"


def ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


# ---------------------------------------------------------------------------
# Building questions
# ---------------------------------------------------------------------------
def near(value: int, rng: random.Random, spread: Iterable[int] = (1, 2, 10),
         allow_negative: bool = False) -> list[int]:
    offsets = [s * sign for s in spread for sign in (1, -1)]
    rng.shuffle(offsets)
    return [value + offset for offset in offsets if allow_negative or value + offset >= 0]


class QuestionFields(TypedDict):
    prompt: str
    answer: str
    explanation: str
    hint: str
    visual: tuple[object, ...]


class QuestionMetadata(QuestionFields, total=False):
    representation: str
    structure: str
    misconceptions: dict[str, str]
    interaction: BaseTenSpec
    fraction_interaction: FractionStripSpec
    arithmetic: ArithmeticSpec
    comparison: tuple[int, int]
    multiplicative_fact: tuple[int, int]
    balance_fact: tuple[int, int, int, int]
    part_whole: tuple[int, int]
    two_step_fact: tuple[int, int, int]
    count_quantity: int


class QuestionData(QuestionMetadata):
    distractors: list[str]


class FixedQuestionData(QuestionMetadata):
    fixed_choices: list[str]


def q(prompt: str, answer: object, explanation: str, hint: str,
      distractors: Iterable[object], visual: tuple[object, ...] = ()) -> QuestionData:
    """A question whose wrong choices are drawn (in order) from `distractors`.

    Duplicates and anything equivalent to the answer are skipped. For whole-number
    answers, missing choices are filled with nearby numbers automatically; for any
    other answer type supply at least 3 distinct distractors.
    """
    return {"prompt": prompt, "answer": str(answer), "explanation": explanation,
            "hint": hint, "distractors": [str(d) for d in distractors], "visual": tuple(visual)}


def pick(prompt: str, answer: object, others: Iterable[object], explanation: str,
         hint: str, visual: tuple[object, ...] = ()) -> FixedQuestionData:
    """A question with exactly these choices: the answer plus 3 others (shuffled later)."""
    return {"prompt": prompt, "answer": str(answer), "explanation": explanation, "hint": hint,
            "fixed_choices": [str(answer)] + [str(o) for o in others], "visual": tuple(visual)}


def build_choices(answer: str, distractors: Iterable[object], rng: random.Random) -> tuple[str, ...]:
    choices, seen = [answer], {choice_key(answer)}
    for candidate in distractors:
        candidate = str(candidate)
        key = choice_key(candidate)
        if key not in seen and candidate.strip() and not answers_match(candidate, answer):
            choices.append(candidate)
            seen.add(key)
        if len(choices) == CHOICE_COUNT:
            break
    number = _numeric_value(answer)
    plain_int = normalize_answer(answer).lstrip("-").isdigit()
    if number is not None and number.denominator == 1 and plain_int:
        step = 1
        while len(choices) < CHOICE_COUNT:
            for candidate in (int(number) + step, int(number) - step):
                text = fmt_signed(candidate) if "−" in answer or candidate < 0 else str(candidate)
                key = choice_key(text)
                if key not in seen and len(choices) < CHOICE_COUNT and (candidate >= 0 or number < 0):
                    choices.append(text)
                    seen.add(key)
            step += 1
    if len(choices) < CHOICE_COUNT:
        raise ValueError(f"not enough distinct choices for answer {answer!r}: {choices}")
    rng.shuffle(choices)
    return tuple(choices)


def finalize(data: QuestionData | FixedQuestionData, rng: random.Random) -> tuple[str, ...]:
    """Turn a generator's dict into the final shuffled choices tuple."""
    if "fixed_choices" in data:
        choices = list(data["fixed_choices"])
        if len(choices) != CHOICE_COUNT or len({choice_key(c) for c in choices}) != CHOICE_COUNT:
            raise ValueError(f"fixed choices must be {CHOICE_COUNT} distinct values: {choices}")
        rng.shuffle(choices)
        return tuple(choices)
    return build_choices(data["answer"], data["distractors"], rng)
