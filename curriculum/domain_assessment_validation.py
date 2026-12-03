"""Check domain tasks against givens and independently verified mathematical claims."""
from __future__ import annotations

from dataclasses import fields
from fractions import Fraction
from typing import TYPE_CHECKING

from .course import Task
from .domain_assessments import DATA_FAMILIES, EVENT_FAMILIES, IMAGE_FAMILIES, RATE_FAMILIES, SPECS
from .domain_models import DomainCertificate
from .domain_validation import verify_domain_certificate
from .units import UNITS

if TYPE_CHECKING:
    from .assessments import Assessment


def validate_domain_assessment(problem: Assessment) -> None:
    if not _valid(problem):
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")


def _valid(problem: Assessment) -> bool:
    t, p, family, proof = problem.task, problem.parameters, problem.family, problem.certificate
    spec = SPECS.get(problem.lesson_id)
    if (spec is None or spec[0] != family or problem.stage not in ("independent", "application", "retention")
            or not isinstance(proof, DomainCertificate) or not verify_domain_certificate(proof)):
        return False
    r = proof.results
    app = problem.stage == "application"
    allowed = {"kind", "prompt", "hint", "explanation"}
    prompt = ""
    expected_answers: tuple[Fraction | str, ...] | None = None
    expected_labels: tuple[str, ...] = ()
    if family == "power_roots":
        n, d, degree = p
        value = Fraction(n, d)**degree
        if (not 1 <= n <= 10 or d not in (1, 2, 4, 5) or degree not in (2, 3)
                or proof.kind != "power_roots" or proof.givens != (value, degree)):
            return False
        if degree == 2:
            prompt = (f"A square survey plot has area {value} square meters. Give its positive side length, then both real solutions of x^2={value}, smaller solution first."
                      if app else f"Give the nonnegative square root of {value}, then both real solutions of x^2={value}, smaller solution first.")
            expected_labels = ("side length (meters)" if app else "nonnegative square root", "smaller real solution", "larger real solution")
            expected_answers = (r[1], r[0], r[1])
        else:
            prompt = (f"A cube-shaped crate has volume {value} cubic meters. Find its positive edge length."
                      if app else f"Find the real cube root of {value}, which is the unique real solution of x^3={value}.")
            expected_labels = ("edge length (meters)" if app else "real solution",)
            expected_answers = (r[0],)
    elif family == "root_approximation":
        n, places = p
        if (not 2 <= n <= 120 or places not in (1, 2) or proof.kind != "root_bounds"
                or proof.givens != (n, 2, places) or r[0] == r[1]):
            return False
        lower, upper, rounded = r
        if app and places == 1:
            start = int(lower)
            prompt = f"A square plot has area {n} square meters. Place its side length sqrt({n}), rounded to the nearest tenth. The marker is an estimate, not the exact irrational length."
            if (t.kind != "number_line" or t.minimum != start or t.maximum != start+1
                    or t.denominator != 10 or t.values != (rounded,)
                    or t.explanation != f"The nearest-tenth side-length estimate is {rounded} meters, not the exact irrational length."):
                return False
            allowed |= {"minimum", "maximum", "denominator", "values"}
        elif app:
            prompt = f"A square plot has area {n} square meters. Bound its side sqrt({n}) by consecutive hundredths. Multiply those bounds by 4 to give lower and upper perimeter bounds, then give the side length rounded to the nearest hundredth."
            expected_labels = ("lower perimeter bound (meters)", "upper perimeter bound (meters)", "nearest-hundredth side (meters)")
            expected_answers = (4*lower, 4*upper, rounded)
        else:
            prompt = f"Bound sqrt({n}) strictly between consecutive multiples of 1/{10**places}, then give its nearest value on that same decimal grid."
            expected_labels = ("lower bound", "upper bound", "nearest estimate")
            expected_answers = (lower, upper, rounded)
    elif family in ("strict_ray", "affine_ray"):
        if family == "strict_ray":
            n, d, relation = p
            a, b, c = Fraction(1), Fraction(0), Fraction(n, d)
            if relation not in (0, 2):
                return False
        else:
            numerator, denominator, constant, n, d, relation = p
            a, b = Fraction(numerator, denominator), Fraction(constant)
            c = a*Fraction(n, d)+b
        if proof.kind != "inequality" or proof.givens != (a, b, c, relation):
            return False
        sign = ("<", "<=", ">", ">=")[relation]
        solved = ("<", "<=", ">", ">=")[int(r[1])]
        if family == "strict_ray":
            prompt = (f"A model permits all real temperatures x {sign} {c} degrees Celsius."
                      if app else f"Represent all real solutions of x {sign} {c}.")
        else:
            prompt = (f"A sensor reports ({a})*x + ({b}) for a signed elevation change x meters. Its allowed reports satisfy ({a})*x + ({b}) {sign} {c}. Represent all real x allowed by this model."
                      if app else f"Solve ({a})*x + ({b}) {sign} {c} over the real numbers.")
        prompt += " Place the boundary, choose left or right, and choose an open or closed endpoint."
        if (t.kind != "number_line" or t.minimum != -8 or t.maximum != 8 or t.denominator != 2
                or t.values != (r[0],) or t.solution_relation != solved
                or t.explanation != f"The full solution is x {solved} {r[0]}; its ray continues beyond this display."):
            return False
        allowed |= {"minimum", "maximum", "denominator", "values", "solution_relation"}
    elif family in ("unit_conversion", "unit_conversion_whole"):
        n, d, source, target = p
        if proof.kind != "units" or proof.givens != (Fraction(n, d), source, target):
            return False
        amount = Fraction(n, d)
        first, second = UNITS[source], UNITS[target]
        if family == "unit_conversion_whole" and (amount.denominator != 1 or first.base_units <= second.base_units):
            return False
        prompt = (f"Tony measures a supply amount of {amount} {first.symbol}. Express that same amount in {second.symbol}."
                  if app else f"Convert {amount} {first.symbol} to {second.symbol}. Stay within the same measurement system.")
        expected_labels, expected_answers = (second.symbol,), (r[1],)
    elif family == "ratio_language":
        if proof.kind != "ratio" or proof.givens != p:
            return False
        a, b = p
        if app:
            prompt = f"A trail mix contains {a} raisins and {b} nuts. Enter nuts then raisins to describe nuts:raisins, followed by nuts then all pieces for nuts:all. Use actual counts."
            expected_labels = ("nuts", "raisins", "nuts in whole", "all pieces")
            expected_answers = (Fraction(b), Fraction(a), Fraction(b), r[2])
        else:
            prompt = f"A collection contains {a} red and {b} blue counters. Give red:blue in simplest whole-number terms."
            expected_labels, expected_answers = ("red ratio term", "blue ratio term"), (r[0], r[1])
    elif family in RATE_FAMILIES or family == "unit_rate_fraction":
        if family == "unit_rate_fraction":
            a, b, c, d = p
            x, y = Fraction(c, d), Fraction(a, b)
        else:
            y0, x0 = p
            x, y = Fraction(x0), Fraction(y0)
        if proof.kind != "proportion" or proof.givens != (x, y, 1, 3) or min(x, y) <= 0:
            return False
        if family == "unit_rate_fraction":
            prompt = f"A printer covers {y} square meter in {x} minute at a steady rate. "
            if app:
                prompt += "Find square meters per minute and minutes per square meter, in that order."
                expected_labels, expected_answers = ("square meters per minute", "minutes per square meter"), (r[0], x/y)
            else:
                prompt += "Find square meters per minute."
                expected_labels, expected_answers = ("square meters per minute",), (r[0],)
        elif app:
            prompt = f"A machine makes {y} meters of ribbon in {x} minutes at a constant rate from zero. Find meters per minute and meters made in 3 minutes."
            expected_labels, expected_answers = ("meters per minute", "meters in 3 minutes"), (r[0], r[2])
        elif family == "unit_rate_whole":
            prompt = f"A pump moves {y} liters in {x} minutes at a steady rate. Find liters per minute."
            expected_labels, expected_answers = ("liters per minute",), (r[0],)
        else:
            prompt = f"A proportional relationship has x={x}, y={y}. Find k in y=k*x."
            expected_labels, expected_answers = ("k",), (r[0],)
    elif family in ("ratio_table", "proportional_graph"):
        if family == "ratio_table":
            x, y = p
            givens = (x, y, x, 2*x, 3*x)
        else:
            k, last = p
            givens = (1, k, 0, 1, last)
        if proof.kind != "proportion" or proof.givens != givens:
            return False
        inputs, outputs = proof.givens[2:], r[1:]
        if family == "ratio_table" and app:
            prompt = f"A recipe uses {p[0]} cups of fruit for {p[1]} cups of yogurt. Find yogurt amounts for fruit amounts {', '.join(map(str, inputs))} cups, in that order."
            expected_labels = ("first yogurt amount", "second yogurt amount", "third yogurt amount")
            expected_answers = tuple(outputs)
        elif family == "proportional_graph" and app:
            k, _ = p
            prompt = f"Distance y in kilometers is proportional to time x in hours: y={k}*x. What does point (1,{k}) mean?"
            cards = (f"At zero hours, the distance is {k} kilometers.",
                     f"In one hour, the distance is {k} kilometers.",
                     f"In {k} hours, the distance is one kilometer.")
            if (k <= 1 or t.kind != "select" or t.cards != cards or t.answer != (1,)
                    or t.explanation != f"(1,{k}) means {k} kilometers in one hour, the unit rate."):
                return False
            allowed |= {"cards", "answer"}
        else:
            prompt = (f"Plot all three equivalent-ratio pairs for x:y={p[0]}:{p[1]}, using x={', '.join(map(str, inputs))}."
                      if family == "ratio_table" else f"For y={p[0]}*x, plot the origin, the unit-rate point, and the point with x={p[1]}.")
            if any(value.denominator != 1 for value in (*inputs, *outputs)):
                return False
            points = tuple((int(x), int(y)) for x, y in zip(inputs, outputs))
            if (t.kind != "plot" or t.points != points or t.bounds != (0, 12, 0, 12) or t.ordered or t.closed
                    or t.explanation != "Required points: " + "; ".join(f"({x}, {y})" for x, y in points) + "."):
                return False
            allowed |= {"points", "bounds", "ordered", "closed"}
    elif family == "proportion_test":
        k, b, start = p
        pairs = tuple((Fraction(x), Fraction(k*x+b)) for x in range(start, start+3))
        if proof.kind != "proportion_test" or proof.givens != tuple(v for pair in pairs for v in pair):
            return False
        prefix = f"A machine charges a starting fee of {b} dollars plus {k} dollars per meter. " if app else ""
        prompt = prefix + "Pairs (x,y): " + ", ".join(f"({x},{y})" for x, y in pairs) + ". Find candidate k from the first nonzero input, decide whether all pairs fit y=k*x (yes/no), and predict y at the last input using that candidate."
        expected_labels = ("candidate k", "all pairs fit: yes/no", "candidate's last y")
        expected_answers = (r[0], "yes" if r[1] else "no", r[0]*pairs[-1][0])
    elif family in ("percent_part", "percent_change"):
        base, percentage, mode = p
        given = Fraction(base) if mode == 0 else Fraction(base)*(Fraction(100+percentage, 100) if mode == 1 else Fraction(percentage, 100))
        if proof.kind != "percent" or proof.givens != (given, percentage, mode) or r[0] != base:
            return False
        if family == "percent_part":
            if mode not in (0, 2):
                return False
            prompt = (f"A tank's full capacity is {given} liters. Find {percentage}% of that capacity."
                      if mode == 0 else f"A measured {given} liters is {percentage}% of a tank's full capacity. Find the full capacity.")
            expected_labels, expected_answers = ("liters",), (r[1] if mode == 0 else r[0],)
        else:
            if mode not in (0, 1):
                return False
            direction = "increase" if percentage > 0 else "decrease"
            prompt = (f"A price of {given} dollars has a {abs(percentage)}% {direction}. Find the final price."
                      if mode == 0 else f"After a {abs(percentage)}% {direction}, a price is {given} dollars. Find the original price.")
            expected_labels, expected_answers = ("dollars",), (r[2] if mode == 0 else r[0],)
    elif family in DATA_FAMILIES:
        if proof.kind != "data" or proof.givens != p:
            return False
        context = "Tony records travel times" if app else "The team records reading times" if problem.stage == "retention" else "Data"
        display = p[1::2] + p[::2][::-1] if app else p[::2] + p[1::2]
        prompt = f"{context} in minutes: {', '.join(map(str, display))}. "
        convention = "Exclude the overall median when splitting an odd-sized data set into lower and upper halves."
        if family == "data_summary":
            prompt += "Find the mean, median, and range."
            expected_labels = ("mean minutes", "median minutes", "range minutes")
            expected_answers = (r[2], r[3], r[5]-r[4])
        elif family == "data_context":
            prompt += "Find the mean, mean absolute deviation (MAD), and interquartile range (IQR). " + convention
            expected_labels = ("mean minutes", "MAD minutes", "IQR minutes")
            expected_answers = (r[2], r[8], r[9])
        else:
            if app:
                prompt += "Construct a histogram using the labeled, left-inclusive and right-exclusive bins."
                bins = tuple(sum(5*i <= value < 5*(i+1) for value in p) for i in range(4))
                if (t.kind != "bars" or t.labels != ("0 <= t < 5", "5 <= t < 10", "10 <= t < 15", "15 <= t < 20")
                        or t.heights != bins or t.maximum != 10 or not t.histogram
                        or t.explanation != "Bin frequencies: " + ", ".join(map(str, bins)) + "."):
                    return False
                allowed |= {"labels", "heights", "maximum", "histogram"}
            else:
                values = tuple(map(Fraction, p)) if problem.stage == "independent" else (r[4], r[6], r[3], r[7], r[5])
                kind = "dot_plot" if problem.stage == "independent" else "box_plot"
                denominator = 1 if kind == "dot_plot" else 2
                explanation = (f"There are {len(p)} dots, one for each observation." if kind == "dot_plot"
                               else "Five-number summary: " + ", ".join(map(str, values)) + ".")
                if (t.kind != kind or t.values != values or t.minimum != 0 or t.maximum != 20
                        or t.denominator != denominator or t.explanation != explanation):
                    return False
                if kind == "box_plot":
                    prompt += "Construct a box plot. " + convention
                else:
                    prompt += "Construct a dot plot, keeping repeated observations."
                allowed |= {"values", "minimum", "maximum", "denominator"}
    elif family in ("frequency_count", "event_probability", "empirical_probability"):
        if proof.kind != "frequency" or proof.givens != p:
            return False
        if family == "frequency_count":
            frequencies = ", ".join(f"group {'ABCD'[i]}: {n}" for i, n in enumerate(p))
            prompt = f"Tony's survey records these frequencies: {frequencies}. How many observations are recorded?"
            expected_labels, expected_answers = ("observations",), (r[0],)
        else:
            a, b, c = p
            if family == "empirical_probability":
                prompt = f"Observed spinner results: red {a}, blue {b}, green {c}. Use relative frequencies to estimate each color's probability."
                expected_labels, expected_answers = ("P(red)", "P(blue)", "P(green)"), tuple(r[1:])
            else:
                expected_labels = ("P(red or blue)", "P(green)") if app else ("P(red)", "P(not red)")
                expected_answers = (r[1]+r[2], r[3]) if app else (r[1], 1-r[1])
                prompt = (f"A bag has {a} red, {b} blue, and {c} green tickets. Each individual ticket is equally likely. "
                          + "Find " + " and ".join(expected_labels) + ".")
    elif family in EVENT_FAMILIES:
        if proof.kind != "event" or proof.givens != p:
            return False
        m, n, target, relation = p
        condition = f"sum {'equals' if relation == 0 else 'is at least'} {target}"
        prompt = f"Draw independently and uniformly from 1 through {m}, then 1 through {n}. The event is: {condition}. "
        if app:
            prompt += "Count all ordered pairs, count event pairs, and give the event probability."
            expected_labels, expected_answers = ("all pairs", "event pairs", "probability"), (r[1], r[0], r[2])
        else:
            prompt += "Mark every event pair. Columns are first draws; rows are second draws."
            cells = tuple(int(x+y == target if relation == 0 else x+y >= target)
                          for y in range(1, n+1) for x in range(1, m+1))
            if (t.kind != "tiles" or t.columns != m or t.rows != n or t.counts != (int(r[0]),)
                    or t.column_labels != tuple(map(str, range(1, m+1)))
                    or t.row_labels != tuple(map(str, range(1, n+1))) or t.cell_targets != cells
                    or t.explanation != f"{r[0]} of {r[1]} equally likely ordered pairs satisfy the event; P = {r[2]}."):
                return False
            allowed |= {"columns", "rows", "counts", "column_labels", "row_labels", "cell_targets"}
    elif family in ("triangle_construction", "rectangle_construction"):
        if proof.kind != "plane" or proof.givens != p:
            return False
        w, h = p
        triangle = family == "triangle_construction"
        area = r[1] if triangle else r[0]
        if triangle and app:
            prompt = f"A triangular garden has base {w} meters and perpendicular height {h} meters. Find its area."
            expected_labels, expected_answers = ("square meters",), (area,)
        else:
            shape = "triangle" if triangle else "rectangle"
            points = ((0, 0), (w, 0), (0, h)) if triangle else ((0, 0), (w, 0), (w, h), (0, h))
            prompt = f"Design a {shape} of area {area} square grid units. Plot vertices in order. Any valid in-bounds {shape} with that area works."
            g = t.geometry
            if (t.kind != "plot" or t.bounds != (-8, 8, -8, 8) or not t.ordered or not t.closed
                    or t.points != points or g is None or g.shape != shape or g.vertices != len(points)
                    or g.area != area or g.perimeter is not None
                    or t.explanation != "One checked example: " + "; ".join(f"({x}, {y})" for x, y in points)
                    + ". Other valid constructions can work."):
                return False
            allowed |= {"bounds", "points", "ordered", "closed", "geometry"}
    elif family in ("prism_volume", "prism_surface"):
        l, w, h, denominator = p
        givens = tuple(Fraction(v, denominator) for v in (l, w, h, 1))
        if proof.kind != "prism" or proof.givens != givens:
            return False
        length, width, height, unit = givens
        prompt = f"A rectangular prism has length {length}, width {width}, and height {height} meters. "
        if family == "prism_volume":
            prompt += f"Find its volume and how many cubes of edge {unit} meter pack it exactly."
            expected_labels, expected_answers = ("cubic meters", "packing cubes"), (r[0], r[2])
        else:
            prompt += "Find the areas of length-by-width, length-by-height, and width-by-height faces, then the total surface area."
            expected_labels = ("length x width", "length x height", "width x height", "square meters")
            expected_answers = (r[3], r[4], r[5], r[1])
    elif family in ("circle_measure", "round_volume"):
        if proof.kind != "circle" or proof.givens != p:
            return False
        radius, height = p
        if family == "circle_measure":
            prompt = f"A circle has radius {radius} meters. Write circumference as C*pi meters and area as A*pi square meters. Enter C and A, not pi."
            expected_labels, expected_answers = ("C", "A"), (r[0], r[1])
        else:
            prompt = f"A cylinder and a cone each have radius {radius} meters and height {height} meters. A sphere has radius {radius} meters. Write each volume as V*pi cubic meters. Enter the three V coefficients."
            expected_labels, expected_answers = ("cylinder V", "cone V", "sphere V"), (r[2], r[3], r[4])
    elif family in IMAGE_FAMILIES:
        variant, x, y, w, h = p
        half = Fraction(1, 2)
        matrices = ((1, 0, 2, 0, 1, -2), (-1, 0, 0, 0, 1, 0), (1, 0, 0, 0, -1, 0),
                    (0, -1, 0, 1, 0, 0), (0, -1, 2, 1, 0, -2), (2, 0, 0, 0, 2, 0),
                    (half, 0, 0, 0, half, 0), (0, -half, 2, half, 0, -2))
        instructions = (
            "Translate 2 units right and 2 units down.", "Reflect across the y-axis.", "Reflect across the x-axis.",
            "Rotate 90 degrees counterclockwise about the origin.",
            "Rotate 90 degrees counterclockwise about the origin, then translate 2 right and 2 down.",
            "Dilate by factor 2 about the origin.", "Dilate by factor 1/2 about the origin.",
            "Dilate by 1/2 about the origin, rotate 90 degrees counterclockwise about the origin, then translate 2 right and 2 down.",
        )
        variant_map: dict[str, tuple[int, ...]] = {
            "scale_image": (5, 6), "rigid_image": (0, 1, 2, 3, 4),
            "coordinate_image": (0, 1, 2, 3, 4, 5, 6), "similar_image": (5, 6, 7)}
        variants = variant_map[family]
        if variant not in variants:
            return False
        source = ((x, y), (x+w, y), (x, y+h))
        givens = (*matrices[variant], *tuple(value for point in source for value in point))
        if proof.kind != "image" or proof.givens != givens or any(value.denominator != 1 for value in r):
            return False
        target = tuple((int(a), int(b)) for a, b in zip(r[::2], r[1::2]))
        coordinates = "; ".join(f"{name}=({a},{b})" for name, (a, b) in zip("ABC", source))
        prompt = f"Triangle {coordinates}. {instructions[variant]} Draw image vertices A, B, C in that order."
        if (t.kind != "plot" or t.bounds != (-8, 8, -8, 8) or t.reference_points != source or t.points != target
                or not t.ordered or not t.closed
                or t.explanation != "Image A, B, C: " + "; ".join(f"({a}, {b})" for a, b in target) + "."):
            return False
        allowed |= {"bounds", "points", "reference_points", "ordered", "closed"}
    elif family in ("pythagorean_length", "coordinate_distance"):
        if family == "pythagorean_length":
            a, b, d = p
            givens = (Fraction(0), Fraction(0), Fraction(a, d), Fraction(b, d))
            if proof.kind != "distance" or proof.givens != givens:
                return False
            left, right, _, distance = r
            prompt = (f"A right triangle has one leg {left} meters and hypotenuse {distance} meters. Find the other positive leg."
                      if app else f"A right triangle has perpendicular legs {left} and {right} meters. Find the hypotenuse.")
            expected_answers = (right if app else distance,)
        else:
            x, y, dx, dy = p
            if proof.kind != "distance" or proof.givens != (x, y, x+dx, y+dy):
                return False
            prompt = f"Find the straight-line distance from ({x}, {y}) to ({x+dx}, {y+dy}) on a meter grid."
            expected_answers = (r[3],)
        expected_labels = ("meters",)
    else:
        return False
    if expected_answers is not None:
        answers = tuple(map(str, expected_answers))
        explanation = "Check: " + "; ".join(f"{label} = {value}" for label, value in zip(expected_labels, answers)) + "."
        if t.kind != "entry" or t.labels != expected_labels or t.answers != answers or t.explanation != explanation:
            return False
        allowed |= {"labels", "answers"}
    baseline = Task(t.kind, t.prompt, t.hint, t.explanation)
    return t.prompt == prompt and all(
        field.name in allowed or getattr(t, field.name) == getattr(baseline, field.name) for field in fields(Task))
