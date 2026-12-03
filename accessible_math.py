"""Semantic text for the diagram's givens, never the question's answer field."""
from __future__ import annotations

from html import escape
import re
from fractions import Fraction
from typing import TypeGuard

_SPEAK_WORDS = (
    ("×", " times "), ("÷", " divided by "), ("−", " minus "), ("π", " pi "), ("√", " the square root of "),
    ("≤", " less than or equal to "), ("≥", " greater than or equal to "), ("≠", " not equal to "),
    ("°", " degrees"), ("¢", " cents"), ("%", " percent"), ("^", " to the power of "), ("·", " times "),
    ("P(red)", "the chance of red"), ("½", " one half"), ("¼", " one quarter"), ("¾", " three quarters"),
    ("<", " less than "), (">", " greater than "), ("=", " equals "), ("…", "..."),
)
_SUPERSCRIPT_WORDS = {"²": " squared", "³": " cubed"}
_SUPERSCRIPT_DIGITS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")
_FRACTION_NAMES = {2: ("half", "halves"), 3: ("third", "thirds"), 4: ("fourth", "fourths"), 5: ("fifth", "fifths"),
                   6: ("sixth", "sixths"), 7: ("seventh", "sevenths"), 8: ("eighth", "eighths"), 9: ("ninth", "ninths"),
                   10: ("tenth", "tenths"), 12: ("twelfth", "twelfths"), 100: ("hundredth", "hundredths")}


def _say_fraction(match: re.Match[str]) -> str:
    whole, numerator, denominator = match.group(1), int(match.group(2)), int(match.group(3))
    names = _FRACTION_NAMES.get(denominator)
    if names:
        spoken = f"{numerator} {names[0] if numerator == 1 else names[1]}"
    else:
        spoken = f"{numerator} over {denominator}"
    return f"{whole} and {spoken}" if whole else spoken


def speakable(text: str) -> str:
    def power(match: re.Match[str]) -> str:
        digits = match.group(0)
        if digits in _SUPERSCRIPT_WORDS:
            return _SUPERSCRIPT_WORDS[digits]
        return " to the power of " + digits.translate(_SUPERSCRIPT_DIGITS).replace("-", "negative ")

    text = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+", power, text)
    text = re.sub(r"(?:\b(\d+) )?\b(\d+)/(\d+)\b", _say_fraction, text)
    text = re.sub(r"(?<![\w?])\?(?=\s*[=+×÷−<>)\-]|\s+\w)", "blank", text)
    for old, new in _SPEAK_WORDS:
        text = text.replace(old, new)
    text = re.sub(r"\s+([,.?!])", r"\1", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def _spoken_prose(text: str) -> str:
    def symbol(original: str) -> str:
        return f'<span aria-hidden="true">{escape(original)}</span><span class="sr-only"> {escape(speakable(original))} </span>'
    parts = re.split(r"([⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+|[×÷−π√≤≥≠°¢%^·½¼¾<>=])", text)
    return "".join(symbol(part) if i % 2 else escape(part) for i, part in enumerate(parts))


SHAPES = {
    "triangle": "A closed outline joins a top corner, lower-right corner, lower-left corner, then the top.",
    "square": "A closed outline joins (0,0), (2,0), (2,2), (0,2), then (0,0).",
    "rectangle": "A closed outline joins (0,0), (4,0), (4,2), (0,2), then (0,0).",
    "rhombus": "A closed outline joins (0,2), (1,0), (0,-2), (-1,0), then (0,2).",
    "kite": "A closed outline joins (0,3), (2,0), (0,-1), (-2,0), then (0,3).",
    "trapezoid": "A closed outline joins (1,2), (3,2), (4,0), (0,0), then (1,2).",
    "parallelogram": "A closed outline joins (0,0), (4,0), (5,2), (1,2), then (0,0).",
    "pentagon": "A regular closed outline has corners at top, upper right, lower right, lower left, upper left.",
    "hexagon": "A regular closed outline has corners at right, upper right, upper left, left, lower left, lower right.",
    "octagon": "A regular closed outline has corners at top left, top right, upper right, lower right, bottom right, bottom left, lower left, upper left.",
    "circle": "A closed curved outline; every point is the same distance from its center.",
    "oval": "A smooth closed curved outline, wider horizontally than vertically.",
    "equilateral triangle": "A closed outline joins a top corner, lower-right corner, lower-left corner, then the top. All edges have equal length.",
    "isosceles triangle": "A closed outline joins (0,4), (2,0), (-2,0), then (0,4).",
    "right triangle": "A closed outline joins (0,4), (0,0), (5,0), then (0,4). The lower-left corner has a right-angle mark.",
    "obtuse triangle": "A closed outline joins (0,0), (10,0), (2,3), then (0,0).",
    "acute triangle": "A closed outline joins (0,0), (6,0), (3,5), then (0,0).",
}
SOLIDS = {
    "cube": "A box with congruent square front, back, left, right, top and bottom faces.",
    "rectangular prism": "A box with rectangular front, back, left, right, top and bottom faces.",
    "rectangular_prism": "A box with rectangular front, back, left, right, top and bottom faces.",
    "sphere": "A round solid with a curved surface and no flat faces or corners.",
    "cylinder": "A solid with a circular top, circular bottom, and curved side.",
    "cone": "A solid with a circular base and curved side narrowing to one tip.",
    "pyramid": "A solid with a square base and triangular faces meeting at a tip.",
    "triangular prism": "A solid with triangular ends joined by rectangular faces.",
}


def _items(item: object, count: object) -> str:
    if type(count) is not int or not 0 <= count <= 200:
        raise ValueError("Invalid count in diagram description")
    return ", ".join([str(item)] * count) if count else "empty"


def _sequence(value: object) -> tuple[object, ...]:
    def is_sequence(item: object) -> TypeGuard[list[object] | tuple[object, ...]]:
        return isinstance(item, (list, tuple))
    if not is_sequence(value):
        raise ValueError("Invalid diagram sequence")
    return tuple(value)


def _rows(value: object) -> tuple[tuple[object, ...], ...]:
    return tuple(_sequence(row) for row in _sequence(value))


def _integer(value: object) -> int:
    if type(value) is not int:
        raise ValueError("Invalid diagram integer")
    return value


def _text(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Invalid diagram text")
    return value


def _rational(value: object) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Fraction)):
        raise ValueError("Invalid diagram rational")
    return Fraction(value)


def describe_visual(v: tuple[object, ...]) -> str:
    if not v:
        return ""
    kind = v[0]
    if kind == "count":
        return "Objects to count: " + _items(v[1], v[2]) + "."
    if kind in ("add", "take", "compare"):
        if kind == "add":
            return f"First group: {_items(v[1], v[2])}. Second group: {_items(v[1], v[3])}. A plus sign joins them."
        if kind == "take":
            return f"Starting objects: {_items(v[1], v[2])}. Objects crossed out: {_items(v[1], v[3])}."
        return f"Left group: {_items(v[1], v[2])}. Right group: {_items(v[1], v[3])}."
    if kind == "tenframe":
        return "Ten-frame cells, left to right across each row: " + ", ".join(
            "filled" if i < _integer(v[1]) else "empty" for i in range(20 if _integer(v[1]) > 10 else 10)) + "."
    if kind == "blocks":
        if len(v)<3:
            raise ValueError("Base-ten diagram needs tens and ones")
        return f"Base-ten model: {v[3] if len(v)>3 else 0} hundred flats; {v[1]} ten rods; {v[2]} single cubes."
    if kind == "coins":
        return f"Coins: {v[1]} quarters, {v[2]} dimes, {v[3]} nickels, {v[4] if len(v)>4 else 0} pennies."
    if kind == "array":
        return f"Array: {v[1]} rows with {v[2]} {v[3]} objects in each row."
    if kind == "cube_layers":
        rows, columns, layers = _integer(v[1]), _integer(v[2]), _integer(v[3])
        if rows not in range(1, 4) or columns not in range(2, 5) or layers not in range(1, 4):
            raise ValueError("Invalid unit-cube layers")
        return "Top views of separate one-cube-high layers; each square is one cube. " + "; ".join(
            f"Layer {layer}: " + ", ".join(f"row with {columns} cubes" for _ in range(rows))
            for layer in range(1, layers + 1)) + "."
    if kind in ("fraction", "pie", "parts"):
        n, d = (_integer(v[3]), _integer(v[2])) if kind == "parts" else (_integer(v[1]), _integer(v[2]))
        return f"One whole divided into {d} equal parts. Part states: " + ", ".join(
            "shaded" if i < n else "unshaded" for i in range(d)) + "."
    if kind == "numberline":
        lo,hi,ticks = _rational(v[1]), _rational(v[2]), _integer(v[3])
        marked = _rational(v[4]) if v[4] is not None else None
        labels: list[str] = []
        for i in range(ticks+1):
            point=lo+(hi-lo)*i/ticks
            if (i in (0,ticks) or (len(v)>5 and v[5] is True) or len(v)==5) and point!=marked:
                labels.append(f"tick {i}: {point}")
        location = f"The ? marker is {(marked-lo)*ticks/(hi-lo)} intervals right of the left endpoint." if marked is not None else "No marker."
        return f"Number line divided into {ticks} equal intervals. Printed labels, counting the left tick as 0: " + "; ".join(labels)+f". {location}"
    if kind == "clock":
        hour, minute = _integer(v[1]) % 12 or 12, _integer(v[2])
        hour_description = (str(hour) if not minute else f"halfway between {hour} and {hour % 12 + 1}"
                            if minute == 30 else f"between {hour} and {hour % 12 + 1}, {minute}/60 of the way from {hour}")
        minute_description = (str(minute // 5 or 12) if minute % 5 == 0
                              else f"the {minute}th minute tick clockwise from 12")
        return f"Clock: short hand points {hour_description}; long hand points to {minute_description}."
    if kind == "ruler":
        return f"Ruler unit: {v[2]}. Object begins at tick 0 and ends at tick {v[1]}."
    if kind == "lengths":
        return "Length labels: " + "; ".join(f"{name}: {length}" for name, length in _rows(v[1])) + "."
    if kind == "balance":
        return f"Balance: left pan containing {v[1]} is lower; right pan containing {v[2]} is higher."
    if kind == "shape":
        if _text(v[1]) not in SHAPES:
            raise ValueError("This shape needs an authored nonvisual description")
        return SHAPES[_text(v[1])] + " Coordinates describe the outline, not measurement units."
    if kind == "solid":
        if _text(v[1]) not in SOLIDS:
            raise ValueError("This solid needs an authored nonvisual description")
        return SOLIDS[_text(v[1])] + (" Labels: " + ", ".join(str(x) for x in v[2:]) if len(v)>2 else "")
    if kind == "rect":
        return f"Rectangle: length {v[1]}, width {v[2]}; units {v[3] if len(v)>3 else 'not specified'}."
    if kind == "lshape":
        return f"L-shaped figure: a bottom rectangle {v[1]} by {v[2]}, with a top rectangle {v[3]} by {v[4]} aligned at the left edge, without overlap. Units: {v[5] if len(v)>5 else 'not specified'}."
    if kind == "box":
        return f"Rectangular prism with length {v[1]}, width {v[2]}, height {v[3]}."
    if kind == "triangle":
        return f"Triangle with base {v[1]} and perpendicular height {v[2]}."
    if kind == "right_triangle":
        return f"Right triangle: leg labels {v[1]} and {v[2]}; hypotenuse label {v[3]}."
    if kind == "circle":
        return f"Circle; radius label: {v[1]}."
    if kind == "angle":
        direction = "up and right" if _integer(v[1])<90 else "straight up" if v[1]==90 else "up and left"
        return f"Angle with vertex at the bottom, one ray horizontally right and the other {direction}. Printed angle label: {v[2]}. Exact visual angle measurement still requires an adapted measuring tool."
    if kind == "protractor":
        degrees = _integer(v[1])
        if degrees not in range(20, 165, 5):
            raise ValueError("Invalid protractor angle")
        position = (f"the tick labeled {degrees} degrees" if degrees % 10 == 0 else
                    f"the small tick halfway between {degrees - 5} and {degrees + 5} degrees")
        return f"Protractor: the baseline points right at zero; the other ray aligns with {position}."
    if kind == "angle_pair":
        relations = {"supplementary": "Adjacent angles on a straight line", "complementary": "Adjacent angles filling a right angle",
                     "vertical": "Opposite angles at intersecting lines", "transversal": "Corresponding angles on parallel lines cut by a transversal",
                     "same_side": "Same-side interior angles on parallel lines cut by a transversal"}
        return f"{relations[_text(v[1])]}. One angle is labeled {v[2]} degrees; the other is labeled x."
    if kind == "tri_angles":
        return f"Triangle: base angles labeled {v[1]} and {v[2]} degrees; top angle labeled x."
    if kind in ("bars", "pictograph"):
        pairs = "; ".join(f"{name}: {value}" for name, value in zip(_sequence(v[1]), _sequence(v[2])))
        return ("Bar heights: " + pairs if kind == "bars" else
                f"Picture chart icon counts: {pairs}. Each {v[3]} icon represents {v[4] if len(v)>4 else 1}.") + "."
    if kind == "dotplot":
        return f"Dot plot axis {v[1]} to {v[2]}, tick step {v[3]}. Observations, including repeats: " + ", ".join(str(x) for x in _sequence(v[4])) + "."
    if kind == "histogram":
        start, width = _integer(v[1]), _integer(v[2])
        counts = [_integer(value) for value in _sequence(v[3])]
        if width <= 0 or not counts or any(count < 0 for count in counts):
            raise ValueError("Invalid histogram")
        return "Histogram counts: " + "; ".join(
            f"at least {start + i * width} and less than {start + (i + 1) * width}: {count}"
            for i, count in enumerate(counts)) + "."
    if kind == "boxplot":
        values = [_integer(value) for value in v[1:]]
        if len(values) != 5 or any(a >= b for a, b in zip(values, values[1:])):
            raise ValueError("Invalid box plot")
        return (f"Box plot: left whisker ends at {values[0]}, left edge of box at {values[1]}, "
                f"line inside box at {values[2]}, right edge at {values[3]}, right whisker ends at {values[4]}.")
    if kind == "triangular_prism_net":
        a, b, c, length = (_integer(value) for value in v[1:])
        if (a, b, c) not in ((3, 4, 5), (5, 12, 13)) or length not in range(2, 10):
            raise ValueError("Invalid triangular prism net")
        return (f"Net: three rectangles in a row labeled {a * length}, {b * length}, and {c * length} "
                f"square units. Two triangles attached to the middle rectangle are each labeled {a * b // 2} square units.")
    if kind == "table":
        return "Table rows: " + "; ".join(", ".join(str(x) for x in row) for row in _rows(v[1])) + "."
    if kind == "coord":
        points = "; ".join(f"{name or 'unlabeled point'} at ({x}, {y})" for name,x,y in _rows(v[1]))
        polygons = "; ".join("vertices " + ", ".join(str(p) for p in poly) for poly in (_rows(v[2]) if len(v)>2 else ()))
        return f"Coordinate grid. Points: {points or 'none'}. Polygons: {polygons or 'none'}."
    if kind == "line":
        return f"A line through ({v[1]}, {v[2]}) and ({v[3]}, {v[4]})."
    if kind == "scatter":
        text = "Scatter plot points: " + "; ".join(f"({x}, {y})" for x,y in _rows(v[1])) + "."
        trend = _sequence(v[2]) if len(v)>2 and v[2] else ()
        if trend:
            slope,intercept=_rational(trend[0]),_rational(trend[1])
            visible=[(Fraction(i,10),slope*Fraction(i,10)+intercept) for i in range(101) if 0<=slope*Fraction(i,10)+intercept<=10]
            if len(visible)>1:
                first,last=visible[0],visible[-1]
                text+=f" The drawn trend line passes through ({first[0]}, {first[1]}) and ({last[0]}, {last[1]})."
        return text
    if kind == "gems":
        return f"Gem collection: {v[1]} red, {v[2]} blue, {v[3]} green. Categories are identified by their names."
    if kind == "spinner":
        return "Spinner with equal-sized sectors clockwise from the top: " + ", ".join(_text(x) for x in _sequence(v[1])) + "."
    raise ValueError(f"No reviewed diagram description for {kind!r}")


def math_markup(text: str) -> str:
    """Keep prose readable and expose numeric fractions as actual MathML."""
    pieces: list[str] = []
    end = 0
    for match in re.finditer(r"(?<![\w/])(-?\d+)/(\d+)(?![\w/])", text):
        pieces.append(_spoken_prose(text[end:match.start()]))
        n, d = match.groups()
        if not int(d):
            pieces.append(escape(match.group()))
        else:
            pieces.append(f'<math xmlns="http://www.w3.org/1998/Math/MathML" aria-label="{n} over {d}">'
                          f'<mfrac><mn>{n}</mn><mn>{d}</mn></mfrac></math>')
        end = match.end()
    pieces.append(_spoken_prose(text[end:]))
    return "".join(pieces)


def checked_math_input(value: str) -> str:
    if len(value) > 120:
        raise ValueError("Number is too long")
    if any(abs(int(exponent))>99 for exponent in re.findall(r"[eE]([+-]?\d+)",value)):
        raise ValueError("Use scientific exponents between -99 and 99")
    return value


def fraction_input(value: str) -> Fraction:
    value = checked_math_input(value)
    try:
        result = Fraction(value.strip())
    except (ValueError, ZeroDivisionError) as error:
        raise ValueError("Enter a number or a fraction such as -3/4") from error
    if abs(result) > 10**9:
        raise ValueError("Number is outside the workspace range")
    return result
