"""Independent domain checks; never call a model, renderer, or registered transform."""
from __future__ import annotations

from fractions import Fraction
from statistics import median
from math import gcd
from .domain_models import DomainCertificate, DomainStep
from .units import UNITS


def verify_domain_certificate(proof: DomainCertificate) -> bool:
    if type(proof) is not DomainCertificate or type(proof.steps) is not tuple or len(proof.steps) > 121:
        return False
    if any(type(step) is not DomainStep or type(step.rule) is not str
           or type(step.values) is not tuple or len(step.values) > 40
           or any(type(v) is not Fraction or v.numerator.bit_length() > 4096
                  or v.denominator.bit_length() > 4096 for v in step.values) for step in proof.steps):
        return False
    source, result = proof.givens, proof.results
    if (type(source) is not tuple or type(result) is not tuple or not 2 <= len(source) <= 120 or len(result) > 16
            or any(type(v) is not Fraction or abs(v) > 10**6 or v.denominator > 10000 for v in source)
            or any(type(v) is not Fraction or abs(v) > 10**30 or v.denominator.bit_length() > 4096
                   for v in (*source, *result))):
        return False
    expected: list[tuple[str, tuple[Fraction, ...]]] = []
    if proof.kind == "root_bounds":
        if len(source) != 3 or len(result) != 3:
            return False
        value, degree, places = source
        if degree not in (2, 3) or places.denominator != 1 or not 0 <= places <= 3 or (degree == 2 and value < 0):
            return False
        exponent, scale = int(degree), 10**int(places)
        lower, upper, rounded = result
        if (any((v*scale).denominator != 1 for v in result)
                or (degree == 2 and lower < 0)):
            return False
        if lower == upper:
            if lower**exponent != value:
                return False
        elif upper-lower != Fraction(1, scale) or not lower**exponent < value < upper**exponent:
            return False
        midpoint = (lower+upper)/2
        midpoint_power = midpoint**exponent
        nearest = lower if value < midpoint_power or (value == midpoint_power and value < 0) else upper
        if rounded != nearest:
            return False
        expected = [("root.bracket", (lower, lower**exponent, upper, upper**exponent)),
                    ("root.round", (midpoint, midpoint_power, rounded))]
    elif proof.kind == "power_roots":
        if len(source) != 2 or not result or len(result) > 2:
            return False
        value, degree = source
        if degree not in (2, 3) or (degree == 2 and value < 0):
            return False
        if any(root**int(degree) != value for root in result):
            return False
        if degree == 2 and value > 0:
            if len(result) != 2 or not result[0] < 0 < result[1] or result[0] != -result[1]:
                return False
            principal = result[1]
        else:
            if len(result) != 1:
                return False
            principal = result[0]
        expected = [("root.evaluate", (principal, value)), ("power.real_solutions", result)]
    elif proof.kind == "data":
        if not 4 <= len(source) <= 40:
            return False
        ordered = tuple(sorted(source))
        n = len(source)
        total = sum(source, Fraction())
        average = total/n
        center = Fraction(median(source))
        q1 = Fraction(median(ordered[:n//2]))
        q3 = Fraction(median(ordered[(n+1)//2:]))
        deviations = tuple(abs(v-average) for v in source)
        mad = sum(deviations, Fraction())/n
        if result != (Fraction(n), total, average, center, min(source), max(source), q1, q3, mad, q3-q1):
            return False
        expected = [("data.sort", ordered), ("data.mean", (total, Fraction(n), average)),
                    ("data.median", (center,)), ("data.quartiles", (q1, q3)),
                    ("data.absolute_deviations", deviations), ("data.mad", (mad,))]
    elif proof.kind == "frequency":
        total = sum(source, Fraction())
        if not 2 <= len(source) <= 8 or any(n.denominator != 1 or n < 0 for n in source) or total <= 0:
            return False
        probabilities = tuple(n/total for n in source)
        if result != (total, *probabilities):
            return False
        expected = [("frequency.total", (total,)), ("frequency.normalize", probabilities)]
    elif proof.kind == "event":
        if len(source) != 4 or any(n.denominator != 1 for n in source):
            return False
        m, n, target, relation = map(int, source)
        if not 1 <= m <= 12 or not 1 <= n <= 10 or not 0 <= target <= m+n+1 or relation not in (0, 1):
            return False
        count = 0
        for row in range(1, n+1):
            for column in range(1, m+1):
                included = (column+row == target) if relation == 0 else (column+row >= target)
                count += included
                expected.append(("event.classify_pair", tuple(map(Fraction, (column, row, int(included))))))
        if result != (Fraction(count), Fraction(m*n), Fraction(count, m*n)):
            return False
        expected.append(("event.probability", result))
    elif proof.kind == "image":
        if not 8 <= len(source) <= 22 or len(source) % 2:
            return False
        a, b, tx, c, d, ty = source[:6]
        if a*d == b*c:
            return False
        image_values: list[Fraction] = []
        for i in range(6, len(source), 2):
            x, y = source[i:i+2]
            expected.append(("coordinate.affine", (a*x, b*y, tx, c*x, d*y, ty)))
            image_values.extend((a*x+b*y+tx, c*x+d*y+ty))
        if result != tuple(image_values):
            return False
    elif proof.kind == "plane":
        if len(source) != 2 or min(source) <= 0:
            return False
        b, h = source
        if result != (b*h, b*h/2, b+b+h+h):
            return False
        expected = list(zip(("rectangle.area", "triangle.area", "rectangle.perimeter"),
                            ((value,) for value in result)))
    elif proof.kind == "prism":
        if len(source) != 4 or min(source) <= 0:
            return False
        l, w, h, u = source
        if any((v/u).denominator != 1 for v in (l, w, h)):
            return False
        faces = (l*w, l*h, w*h)
        volume, surface = l*w*h, 2*(l*w+l*h+w*h)
        cubes = (l/u)*(w/u)*(h/u)
        if result != (volume, surface, cubes, *faces):
            return False
        expected = [("prism.face_areas", faces), ("prism.volume", (volume,)),
                    ("prism.surface_area", (surface,)), ("prism.pack_cubes", (cubes,))]
    elif proof.kind == "circle":
        if len(source) != 2 or min(source) <= 0:
            return False
        r, h = source
        answers = (r+r, r**2, h*r**2, h*r**2/3, Fraction(4, 3)*r**3)
        if result != answers:
            return False
        expected = list(zip(("circle.circumference", "circle.area", "cylinder.volume",
                             "cone.volume", "sphere.volume"), ((v,) for v in answers)))
    elif proof.kind == "distance":
        if len(source) != 4 or len(result) != 4:
            return False
        x1, y1, x2, y2 = source
        dx, dy = x2-x1, y2-y1
        square, distance = result[2:]
        if result[:2] != (abs(dx), abs(dy)) or square != dx**2+dy**2 or distance < 0 or distance**2 != square:
            return False
        expected = [("distance.differences", (dx, dy)), ("distance.squared", (square,)),
                    ("distance.nonnegative_root", (distance,))]
    elif proof.kind == "units":
        if len(source) != 3 or len(result) != 2:
            return False
        amount, source_id, target_id = source
        if amount < 0 or source_id.denominator != 1 or target_id.denominator != 1:
            return False
        first, second = UNITS.get(int(source_id)), UNITS.get(int(target_id))
        if first is None or second is None or first.family != second.family:
            return False
        factor, converted = result
        if factor*second.base_units != first.base_units or converted*second.base_units != amount*first.base_units:
            return False
        expected = [("units.factor", (factor,)), ("units.convert", (converted,))]
    elif proof.kind == "ratio":
        if len(source) != 2 or len(result) != 5 or any(v.denominator != 1 or v <= 0 for v in source):
            return False
        a, b = source
        left, right, total, first_fraction, second_fraction = result
        divisor = Fraction(gcd(int(a), int(b)))
        if (left*divisor != a or right*divisor != b or total != a+b
                or first_fraction*total != a or second_fraction*total != b):
            return False
        expected = [("ratio.reduce", (divisor, left, right)), ("ratio.total", (total,)),
                    ("ratio.parts", (first_fraction, second_fraction))]
    elif proof.kind == "proportion":
        if not 3 <= len(source) <= 8 or not result or len(result) != len(source)-1 or source[0] == 0:
            return False
        x, y = source[:2]
        rate = result[0]
        if rate*x != y or any(output*x != y*value for value, output in zip(source[2:], result[1:])):
            return False
        expected = [("proportion.unit_rate", (rate,)),
                    *(("proportion.scale", (value, output)) for value, output in zip(source[2:], result[1:]))]
    elif proof.kind == "proportion_test":
        if not 4 <= len(source) <= 12 or len(source) % 2 or len(result) != 2:
            return False
        pairs = tuple(zip(source[::2], source[1::2]))
        index = next((i for i, pair in enumerate(pairs) if pair[0] != 0), None)
        if index is None:
            return False
        x0, y0 = pairs[index]
        rate, fits = result
        if rate*x0 != y0 or fits != int(all(y*x0 == y0*x for x, y in pairs)):
            return False
        expected = [("proportion.candidate", (x0, y0, rate)),
                    *(("proportion.check", (x, y, rate*x, Fraction(y*x0 == y0*x))) for x, y in pairs)]
    elif proof.kind == "percent":
        if len(source) != 3 or len(result) != 4:
            return False
        amount, percentage, mode = source
        base, change, final, multiplier = result
        if (amount < 0 or percentage < -100 or mode not in (0, 1, 2) or base < 0
                or (mode == 1 and percentage == -100) or (mode == 2 and percentage <= 0)
                or 100*multiplier != 100+percentage or 100*change != base*percentage
                or final != base+change or (base, final, change)[int(mode)] != amount):
            return False
        expected = [("percent.rate", (percentage/100,)), ("percent.multiplier", (multiplier,))]
        if mode:
            expected.append(("percent.recover_base", (base,)))
        expected.extend((("percent.change", (change,)), ("percent.final", (final,))))
    elif proof.kind == "inequality":
        if len(source) != 4 or len(result) != 4:
            return False
        a, b, c, relation = source
        boundary, solved, direction, included = result
        if a == 0 or relation not in (0, 1, 2, 3):
            return False
        expected_relation = relation if a > 0 else {0: 2, 1: 3, 2: 0, 3: 1}[int(relation)]
        if (a*boundary+b != c or solved != expected_relation
                or direction != (-1 if solved in (0, 1) else 1)
                or included != int(solved in (1, 3))):
            return False
        expected = [("inequality.subtract", (c-b,)),
                    ("inequality.divide_positive" if a > 0 else "inequality.divide_negative_reverse", (boundary, solved)),
                    ("inequality.ray", (boundary, direction, included))]
    else:
        return False
    return tuple((step.rule, step.values) for step in proof.steps) == tuple(expected)
