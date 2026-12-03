"""Exact data, finite-chance, and coordinate models with checked derivations."""
from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Mapping
from fractions import Fraction
from itertools import product
from math import gcd, isqrt
from types import MappingProxyType
from typing import Literal
from .units import UNITS


@dataclass(frozen=True)
class DomainStep:
    rule: str
    values: tuple[Fraction, ...]


@dataclass(frozen=True)
class DomainCertificate:
    kind: Literal["data", "frequency", "event", "image", "plane", "prism", "circle", "distance",
                  "units", "ratio", "proportion", "proportion_test", "percent", "inequality",
                  "root_bounds", "power_roots"]
    givens: tuple[Fraction, ...]
    steps: tuple[DomainStep, ...]
    results: tuple[Fraction, ...]

    @property
    def claims(self) -> Mapping[str, Fraction]:
        fields: dict[str, tuple[str, ...]] = {
            "data": ("count", "total", "mean", "median", "minimum", "maximum", "q1", "q3", "mad", "iqr"),
            "event": ("event_count", "total_count", "probability"),
            "plane": ("rectangle_area", "triangle_area", "rectangle_perimeter"),
            "prism": ("volume", "surface_area", "packing_cubes",
                      "length_width_area", "length_height_area", "width_height_area"),
            "circle": ("circumference_pi_coefficient", "area_pi_coefficient",
                       "cylinder_volume_pi_coefficient", "cone_volume_pi_coefficient", "sphere_volume_pi_coefficient"),
            "distance": ("horizontal_length", "vertical_length", "squared_distance", "distance"),
            "units": ("conversion_factor", "converted"),
            "ratio": ("first_ratio_term", "second_ratio_term", "total", "first_fraction", "second_fraction"),
            "proportion_test": ("candidate_rate", "fits_proportion"),
            "percent": ("base", "change", "final", "multiplier"),
            "inequality": ("boundary", "relation_code", "direction", "endpoint_included"),
            "root_bounds": ("lower", "upper", "nearest"),
        }
        if self.kind == "power_roots":
            names = tuple(f"root_{i+1}" for i in range(len(self.results)))
        elif self.kind == "frequency":
            names = ("total", *(f"probability_{i+1}" for i in range(len(self.givens))))
        elif self.kind == "image":
            names = tuple(f"{axis}{i+1}" for i in range((len(self.givens)-6)//2) for axis in ("x", "y"))
        elif self.kind == "proportion":
            names = ("unit_rate", *(f"output_{i+1}" for i in range(len(self.givens)-2)))
        else:
            names = fields[self.kind]
        return MappingProxyType(dict(zip(names, self.results, strict=True)))


def _exact(values: tuple[int | Fraction, ...], minimum: int, maximum: int) -> tuple[Fraction, ...]:
    if not minimum <= len(values) <= maximum or any(
        type(value) not in (int, Fraction) or abs(value) > 10**6
        or Fraction(value).denominator > 10000 for value in values
    ):
        raise ValueError("Domain models require bounded exact rational inputs")
    return tuple(Fraction(value) for value in values)


def _checked(certificate: DomainCertificate) -> DomainCertificate:
    from .domain_validation import verify_domain_certificate
    if not verify_domain_certificate(certificate):
        raise ArithmeticError("Independent domain verification rejected the derivation")
    return certificate


def _floor_root(value: int, degree: int) -> int:
    low, high = (0, value+1) if value >= 0 else (value-1, 0)
    while high-low > 1:
        middle = (low+high)//2
        if middle**degree <= value:
            low = middle
        else:
            high = middle
    return low


def root_bounds(radicand: int | Fraction, degree: int = 2, places: int = 1) -> DomainCertificate:
    """Consecutive decimal-grid bounds and nearest root; midpoint ties round away from zero."""
    value, = _exact((radicand,), 1, 1)
    if (type(degree) is not int or degree not in (2, 3)
            or type(places) is not int or not 0 <= places <= 3 or (degree == 2 and value < 0)):
        raise ValueError("Root bounds require a real square/cube root and zero through three decimal places")
    scale = 10**places
    scaled = value*scale**degree
    lower = Fraction(_floor_root(scaled.numerator//scaled.denominator, degree), scale)
    upper = lower if lower**degree == value else lower+Fraction(1, scale)
    midpoint = (lower+upper)/2
    rounded = lower if value < midpoint**degree or (value == midpoint**degree and value < 0) else upper
    return _checked(DomainCertificate("root_bounds", (value, Fraction(degree), Fraction(places)), (
        DomainStep("root.bracket", (lower, lower**degree, upper, upper**degree)),
        DomainStep("root.round", (midpoint, midpoint**degree, rounded)),
    ), (lower, upper, rounded)))


def power_roots(radicand: int | Fraction, degree: int = 2) -> DomainCertificate:
    """All real solutions of x**degree=radicand when the roots are rational."""
    value, = _exact((radicand,), 1, 1)
    if type(degree) is not int or degree not in (2, 3) or (degree == 2 and value < 0):
        raise ValueError("Power roots require a real square/cube root")
    numerator = _floor_root(value.numerator, degree)
    denominator = _floor_root(value.denominator, degree)
    if numerator**degree != value.numerator or denominator**degree != value.denominator:
        raise ValueError("This rational-root operation cannot return an irrational root; use root_bounds for certified estimates")
    root = Fraction(numerator, denominator)
    roots = (-root, root) if degree == 2 and root else (root,)
    return _checked(DomainCertificate("power_roots", (value, Fraction(degree)), (
        DomainStep("root.evaluate", (root, root**degree)),
        DomainStep("power.real_solutions", roots),
    ), roots))


def summarize(values: tuple[int | Fraction, ...]) -> DomainCertificate:
    """Four through forty observations; median-of-halves quartiles exclude an odd overall median."""
    data = _exact(values, 4, 40)
    ordered = tuple(sorted(data))

    def middle(items: tuple[Fraction, ...]) -> Fraction:
        n = len(items)
        return (items[(n - 1) // 2] + items[n // 2]) / 2

    n = len(data)
    total = sum(data, Fraction())
    mean = total / n
    median = middle(ordered)
    lower, upper = ordered[:n // 2], ordered[(n + 1) // 2:]
    q1, q3 = middle(lower), middle(upper)
    deviations = tuple(abs(value - mean) for value in data)
    mad = sum(deviations, Fraction()) / n
    steps = (
        DomainStep("data.sort", ordered),
        DomainStep("data.mean", (total, Fraction(n), mean)),
        DomainStep("data.median", (median,)),
        DomainStep("data.quartiles", (q1, q3)),
        DomainStep("data.absolute_deviations", deviations),
        DomainStep("data.mad", (mad,)),
    )
    return _checked(DomainCertificate("data", data, steps,
        (Fraction(n), total, mean, median, ordered[0], ordered[-1], q1, q3, mad, q3 - q1)))


def frequency_model(counts: tuple[int, ...]) -> DomainCertificate:
    if not 2 <= len(counts) <= 8 or any(type(n) is not int or n < 0 for n in counts) or not any(counts):
        raise ValueError("A finite frequency model needs nonnegative counts and a positive total")
    data = _exact(counts, 2, 8)
    total = sum(data, Fraction())
    probabilities = tuple(count / total for count in data)
    return _checked(DomainCertificate("frequency", data, (
        DomainStep("frequency.total", (total,)),
        DomainStep("frequency.normalize", probabilities),
    ), (total, *probabilities)))


def sample_space(first: int, second: int, target: int, relation: int = 0) -> DomainCertificate:
    """Independent uniform draws from 1..first and 1..second; event sum = or >= target."""
    if (any(type(n) is not int for n in (first, second, target, relation))
            or not 1 <= first <= 12 or not 1 <= second <= 10
            or not 0 <= target <= first + second + 1 or relation not in (0, 1)):
        raise ValueError("Invalid bounded independent uniform sample space")
    steps = tuple(DomainStep("event.classify_pair", (
        Fraction(a), Fraction(b), Fraction(int(a + b == target if relation == 0 else a + b >= target))
    )) for b, a in product(range(1, second + 1), range(1, first + 1)))
    count = sum((step.values[2] for step in steps), Fraction())
    total = Fraction(first * second)
    return _checked(DomainCertificate("event", tuple(map(Fraction, (first, second, target, relation))),
        (*steps, DomainStep("event.probability", (count, total, count / total))),
        (count, total, count / total)))


def affine_image(points: tuple[tuple[int | Fraction, int | Fraction], ...],
                 coefficients: tuple[int | Fraction, ...]) -> DomainCertificate:
    """Apply (a*x+b*y+tx, c*x+d*y+ty); noninvertible maps are excluded."""
    matrix = _exact(coefficients, 6, 6)
    if not 1 <= len(points) <= 8 or any(len(point) != 2 for point in points):
        raise ValueError("An affine image needs one through eight coordinate pairs")
    source = _exact(tuple(value for point in points for value in point), 2, 16)
    a, b, tx, c, d, ty = matrix
    if a * d == b * c:
        raise ValueError("This coordinate model requires an invertible affine map")
    steps = tuple(DomainStep("coordinate.affine", (a*x, b*y, tx, c*x, d*y, ty))
                  for x, y in zip(source[::2], source[1::2]))
    image = tuple(value for step in steps for value in
                  (sum(step.values[:3], Fraction()), sum(step.values[3:], Fraction())))
    return _checked(DomainCertificate("image", (*matrix, *source), steps, image))


def prism(length: int | Fraction, width: int | Fraction, height: int | Fraction,
          cube_edge: int | Fraction) -> DomainCertificate:
    givens = _exact((length, width, height, cube_edge), 4, 4)
    l, w, h, unit = givens
    if min(givens) <= 0 or any((edge / unit).denominator != 1 for edge in (l, w, h)):
        raise ValueError("Positive prism edges must be whole multiples of the packing cube edge")
    faces = (l*w, l*h, w*h)
    volume = l*w*h
    surface = 2*sum(faces, Fraction())
    cubes = volume / unit**3
    return _checked(DomainCertificate("prism", givens, (
        DomainStep("prism.face_areas", faces),
        DomainStep("prism.volume", (volume,)),
        DomainStep("prism.surface_area", (surface,)),
        DomainStep("prism.pack_cubes", (cubes,)),
    ), (volume, surface, cubes, *faces)))


def plane_measurements(base: int | Fraction, height: int | Fraction) -> DomainCertificate:
    b, h = _exact((base, height), 2, 2)
    if min(b, h) <= 0:
        raise ValueError("Base and perpendicular height must be positive")
    values = (b*h, b*h/2, 2*(b+h))
    return _checked(DomainCertificate("plane", (b, h), (
        DomainStep("rectangle.area", (values[0],)),
        DomainStep("triangle.area", (values[1],)),
        DomainStep("rectangle.perimeter", (values[2],)),
    ), values))


def circular_measurements(radius: int | Fraction, height: int | Fraction) -> DomainCertificate:
    """Results are exact coefficients of pi, never decimal approximations to pi."""
    r, h = _exact((radius, height), 2, 2)
    if min(r, h) <= 0:
        raise ValueError("Radius and height must be positive")
    values = (2*r, r*r, r*r*h, r*r*h/3, 4*r**3/3)
    names = ("circle.circumference", "circle.area", "cylinder.volume", "cone.volume", "sphere.volume")
    return _checked(DomainCertificate("circle", (r, h),
        tuple(DomainStep(name, (value,)) for name, value in zip(names, values)), values))


def exact_distance(first: tuple[int | Fraction, int | Fraction],
                   second: tuple[int | Fraction, int | Fraction]) -> DomainCertificate:
    """Exact rational distances only; an irrational distance is explicitly unsupported."""
    if len(first) != 2 or len(second) != 2:
        raise ValueError("A distance needs two coordinate pairs")
    givens = _exact((*first, *second), 4, 4)
    x1, y1, x2, y2 = givens
    dx, dy = x2-x1, y2-y1
    square = dx*dx + dy*dy
    numerator, denominator = isqrt(square.numerator), isqrt(square.denominator)
    if numerator**2 != square.numerator or denominator**2 != square.denominator:
        raise ValueError("This distance model requires a rational square root")
    distance = Fraction(numerator, denominator)
    return _checked(DomainCertificate("distance", givens, (
        DomainStep("distance.differences", (dx, dy)),
        DomainStep("distance.squared", (square,)),
        DomainStep("distance.nonnegative_root", (distance,)),
    ), (abs(dx), abs(dy), square, distance)))


def convert_units(amount: int | Fraction, source: int, target: int) -> DomainCertificate:
    """Convert within one supported measurement system and dimension."""
    value, = _exact((amount,), 1, 1)
    if (type(source) is not int or type(target) is not int or source not in UNITS or target not in UNITS
            or UNITS[source].family != UNITS[target].family or value < 0):
        raise ValueError("Conversion requires known units in one system and dimension and a nonnegative amount")
    factor = UNITS[source].base_units / UNITS[target].base_units
    result = value * factor
    return _checked(DomainCertificate("units", (value, Fraction(source), Fraction(target)), (
        DomainStep("units.factor", (factor,)), DomainStep("units.convert", (result,)),
    ), (factor, result)))


def ratio_model(first: int, second: int) -> DomainCertificate:
    a, b = _exact((first, second), 2, 2)
    if type(first) is not int or type(second) is not int or min(a, b) <= 0:
        raise ValueError("A part-to-part ratio needs positive integer counts")
    divisor = gcd(first, second)
    reduced = (a/divisor, b/divisor)
    total = a+b
    fractions = (a/total, b/total)
    return _checked(DomainCertificate("ratio", (a, b), (
        DomainStep("ratio.reduce", (Fraction(divisor), *reduced)),
        DomainStep("ratio.total", (total,)), DomainStep("ratio.parts", fractions),
    ), (*reduced, total, *fractions)))


def proportional_model(first_input: int | Fraction, first_output: int | Fraction,
                       inputs: tuple[int | Fraction, ...]) -> DomainCertificate:
    x, y = _exact((first_input, first_output), 2, 2)
    targets = _exact(inputs, 1, 6)
    if x == 0:
        raise ValueError("A proportional rate needs a nonzero reference input")
    rate = y/x
    outputs = tuple(rate*value for value in targets)
    return _checked(DomainCertificate("proportion", (x, y, *targets), (
        DomainStep("proportion.unit_rate", (rate,)),
        *(DomainStep("proportion.scale", (value, result)) for value, result in zip(targets, outputs)),
    ), (rate, *outputs)))


def test_proportion(points: tuple[tuple[int | Fraction, int | Fraction], ...]) -> DomainCertificate:
    """Test whether all supplied pairs fit a single y=k*x; not a claim about unseen data."""
    if not 2 <= len(points) <= 6 or any(len(point) != 2 for point in points):
        raise ValueError("A proportionality test needs two through six coordinate pairs")
    source = _exact(tuple(v for point in points for v in point), 4, 12)
    pairs = tuple(zip(source[::2], source[1::2]))
    reference = next(((x, y) for x, y in pairs if x), None)
    if reference is None:
        raise ValueError("At least one input must be nonzero to determine a rate")
    x0, y0 = reference
    rate = y0/x0
    checks = tuple(DomainStep("proportion.check", (x, y, rate*x, Fraction(y == rate*x))) for x, y in pairs)
    fits = Fraction(all(step.values[3] for step in checks))
    return _checked(DomainCertificate("proportion_test", source, (
        DomainStep("proportion.candidate", (x0, y0, rate)), *checks,
    ), (rate, fits)))


def percent_model(amount: int | Fraction, percent: int | Fraction, mode: int = 0) -> DomainCertificate:
    """Mode 0 starts from the base, 1 from the final amount, 2 from the percentage part."""
    value, percentage = _exact((amount, percent), 2, 2)
    if (type(mode) is not int or mode not in (0, 1, 2) or value < 0 or percentage < -100
            or (mode == 1 and percentage == -100) or (mode == 2 and percentage <= 0)):
        raise ValueError("Invalid percentage inputs or noninvertible percentage relationship")
    rate = percentage/100
    multiplier = 1+rate
    base = value if mode == 0 else value/(multiplier if mode == 1 else rate)
    change, final = base*rate, base*multiplier
    steps = [DomainStep("percent.rate", (rate,)), DomainStep("percent.multiplier", (multiplier,))]
    if mode:
        steps.append(DomainStep("percent.recover_base", (base,)))
    steps.extend((DomainStep("percent.change", (change,)), DomainStep("percent.final", (final,))))
    return _checked(DomainCertificate("percent", (value, percentage, Fraction(mode)), tuple(steps),
                                      (base, change, final, multiplier)))


def solve_inequality(coefficient: int | Fraction, constant: int | Fraction,
                     bound: int | Fraction, relation: str) -> DomainCertificate:
    """Solve a*x+b relation c over the reals; zero coefficients are explicitly unsupported."""
    a, b, c = _exact((coefficient, constant, bound), 3, 3)
    relations = ("<", "<=", ">", ">=")
    if a == 0 or relation not in relations:
        raise ValueError("An affine inequality needs a nonzero coefficient and <, <=, > or >=")
    code = relations.index(relation)
    isolated = c-b
    boundary = isolated/a
    solved_code = code if a > 0 else (code+2) % 4
    direction = Fraction(-1 if solved_code < 2 else 1)
    included = Fraction(solved_code % 2)
    values = (boundary, Fraction(solved_code), direction, included)
    return _checked(DomainCertificate("inequality", (a, b, c, Fraction(code)), (
        DomainStep("inequality.subtract", (isolated,)),
        DomainStep("inequality.divide_positive" if a > 0 else "inequality.divide_negative_reverse",
                   values[:2]),
        DomainStep("inequality.ray", (boundary, direction, included)),
    ), values))
