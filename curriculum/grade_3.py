from .core import Skill, q, pick, near, fmt_fraction, fmt_mixed, fmt_decimal, fmt_money, fmt_int, fmt_signed, superscript, term, const, ordinal
from .core import FixedQuestionData, QuestionData
import random
from fractions import Fraction
from manipulatives import FractionStrip, FractionStripSpec

FRACTION_PARTS = (1, 2, 3, 4, 6, 8)


def _g3_multiply(rng: random.Random) -> QuestionData:
    a, b = rng.randint(2, 10), rng.randint(2, 10)
    total = a * b
    return q(f"Captain Polly packs {a} chests with {b} shells each. How many shells?", total,
             f"{a} × {b} = {total}; equal groups total {total}.", "Multiply the number of groups by each group's size.",
             [total + a, total - b, a + b, (a + 1) * b], ("array", a, b, "shell") if a <= 6 else ())


def _g3_division(rng: random.Random) -> QuestionData:
    groups, answer = rng.randint(2, 9), rng.randint(2, 10)
    total = groups * answer
    return q(f"Polly shares {total} pearls among {groups} pirates. How many each?", answer,
             f"{total} ÷ {groups} = {answer} because {groups} × {answer} = {total}.",
             "What number times the pirate count gives the pearl count?", [answer + 1, answer - 1, answer + 2, total - groups])


def divide_pearls_question(rng: random.Random, difficulty: int, representation: str) -> QuestionData:
    if type(difficulty) is not int or difficulty not in (1, 2, 3):
        raise ValueError("division difficulty must be 1-3")
    if representation not in ("arrays", "stories"):
        raise ValueError("unsupported division representation")
    groups = rng.randint(2, 6)
    each = rng.randint(2, 5) if difficulty == 1 else rng.randint(6, 10) if difficulty == 2 else rng.randint(2, 10)
    total = groups * each
    if difficulty == 3:
        answer = groups
        prompt = f"Polly packs {total} shells with {each} in each chest. How many chests?"
        hint = "Count equal groups of that size, or find the missing factor."
        structure = "grouping"
    else:
        answer = each
        prompt = f"Polly shares {total} shells equally among {groups} pirates. How many shells does each get?"
        hint = "Find the number in each equal group, or use the related multiplication fact."
        structure = "sharing"
    visual = ("array", groups, each, "shell") if representation == "arrays" else ()
    if visual:
        prompt += " The array shows the equal groups."
    difference = total - (each if difficulty == 3 else groups)
    distractors = [difference, answer + 1, answer - 1, answer + 2]
    data = q(prompt, answer,
             f"{groups} groups of {each} make {total}. The answer is {answer}.",
             hint, distractors, visual)
    data["representation"] = representation
    data["structure"] = structure
    data["multiplicative_fact"] = (groups, each)
    if difference != answer and difference not in (answer + 1, answer - 1, answer + 2):
        data["misconceptions"] = {str(difference): "division_subtraction"}
    return data


def _g3_unknown_factor(rng: random.Random) -> QuestionData:
    factor, product = rng.randint(2, 9), rng.randint(2, 10)
    return q(f"{factor} × ? = {factor * product}. What is the missing factor?", product,
             f"{factor} × {product} = {factor * product}, so ? = {product}.",
             "Divide the product by the known factor.", [product + 1, product - 1, product + 2, product * 2])


def _g3_group_word(rng: random.Random) -> QuestionData:
    groups, each = rng.randint(2, 9), rng.randint(2, 10)
    total = groups * each
    kind = rng.randrange(3)
    if kind == 0:
        prompt = f"Polly packs {groups} chests with {each} shells each. How many shells?"
        answer = total
    elif kind == 1:
        prompt = f"Polly shares {total} shells equally among {groups} pirates. How many shells each?"
        answer = each
    else:
        prompt = f"A {total}-meter rope is cut into pieces {each} meters long. How many pieces?"
        answer = groups
    data = q(prompt, answer, f"{groups} groups of {each} make {total}; the answer is {answer}.",
             "Use equal groups and a related multiplication or division fact.",
             [answer + 1, answer - 1, answer + 2, total])
    data["structure"] = ("multiply_groups", "share_groups", "measure_groups")[kind]
    data["multiplicative_fact"] = (groups, each)
    return data


def _g3_division_factor(rng: random.Random) -> FixedQuestionData:
    divisor, quotient = rng.randint(2, 9), rng.randint(2, 10)
    total = divisor * quotient
    answer = f"{divisor} × ? = {total}"
    return pick(f"Which missing-factor equation helps solve {total} ÷ {divisor}?", answer,
                [f"{total} × ? = {divisor}", f"{divisor} + ? = {total}",
                 f"{quotient} × ? = {divisor}"],
                f"{divisor} × {quotient} = {total}, so {total} ÷ {divisor} = {quotient}.",
                "The divisor times the missing factor equals the dividend.")


def _g3_properties(rng: random.Random) -> QuestionData:
    a, b, c = rng.randint(2, 9), rng.randint(2, 9), rng.randint(2, 9)
    answer = a * (b + c)
    return q(f"A map has {a} × ({b} + {c}) treasure tiles. How many tiles?", answer,
             f"{a} × ({b} + {c}) = {a * b} + {a * c} = {answer}.",
             "Multiply by each addend, then add.", [a * b + c, a * b * c, (a + b) * c, answer + a])


def _g3_fluency(rng: random.Random) -> QuestionData:
    a, b = rng.randint(2, 10), rng.randint(2, 10)
    if rng.random() < 0.5:
        return q(f"Polly checks the flag code: {a} × {b} = ?", a * b,
                 f"{a} × {b} = {a * b}.", "Use a fact you know to solve.", [a * b + a, a * b - b, a + b, a * b + 1])
    dividend = rng.randint(2, 10)
    divisor = rng.randint(2, 10)
    return q(f"Ship log: {dividend * divisor} ÷ {divisor} = ?", dividend,
             f"{dividend * divisor} ÷ {divisor} = {dividend} because {divisor} × {dividend} = {dividend * divisor}.",
             "Think multiplication backward.", [dividend + 1, dividend - 1, dividend + divisor, dividend * 2])


def _g3_two_step(rng: random.Random) -> QuestionData:
    ships, chests, extra = rng.randint(2, 5), rng.randint(3, 8), rng.randint(2, 12)
    total = ships * chests + extra
    return q(f"{ships} ships carry {chests} chests each, plus {extra} loose chests. How many?", total,
             f"{ships} × {chests} = {ships * chests}; + {extra} = {total}.",
             "First find the chests in the ships, then add the loose ones.", [ships * chests, total - extra, total + ships, ships + chests + extra])


def _g3_patterns(rng: random.Random) -> QuestionData:
    start = rng.randint(1, 5)
    step = rng.randint(2, 6)
    seq = [start + i * step for i in range(4)]
    answer = seq[-1] + step
    return q(f"Map steps follow {seq[0]}, {seq[1]}, {seq[2]}, {seq[3]}, ... What comes next?", answer,
             f"The rule adds {step}: {seq[-1]} + {step} = {answer}.", "Look for the number added each time.",
             [answer + 1, answer - 1, answer + step, seq[-1] * 2])


def _g3_round(rng: random.Random) -> QuestionData:
    place = rng.choice((10, 100))
    n = rng.randint(place + 11, 890)
    rounded = ((n + place // 2) // place) * place
    name = "TEN" if place == 10 else "HUNDRED"
    return q(f"Polly sailed {n} miles. Round to the nearest {name}.", rounded,
             f"{n} rounds to {rounded} to the nearest {name.lower()}.", "Check the digit after the place you are rounding to.",
             [min(1000, rounded + place), rounded - place, n, min(1000, rounded + 2 * place)])


def _g3_add_sub(rng: random.Random) -> QuestionData:
    a = rng.randint(120, 650)
    b = rng.randint(110, 440)
    if b >= a:
        b = rng.randint(50, min(109, a - 1))
    if rng.random() < 0.5:
        answer = a + b
        if answer > 1000:
            b = min(b, 1000 - a)
            answer = a + b
        return q(f"The crew has {a} maps and finds {b} more. How many maps?", answer,
                 f"{a} + {b} = {answer}.", "Add hundreds, tens, then ones.", [max(0, answer - 10), max(0, answer - 100), max(0, answer - 200), min(1000, answer + 10)])
    answer = a - b
    return q(f"The chest has {a} coins. {b} are taken out. How many remain?", answer,
             f"{a} − {b} = {answer}.", "Subtract hundreds, tens, then ones.", [max(0, answer + 10), max(0, answer - 10), min(1000, answer + 100), min(1000, a)])


def _g3_multiply_tens(rng: random.Random) -> QuestionData:
    digit, tens = rng.randint(2, 9), rng.randint(2, 9)
    answer = digit * tens * 10
    return q(f"A treasure grid has {digit} rows of {tens} groups of 10 coins. How many coins?", answer,
             f"{digit} × {tens} × 10 = {answer}.", "First multiply 10 by the tens number, then use it in the product.",
             [digit * tens, answer + 10, answer - 10, answer + digit * 10])


def _g3_unit_fraction(rng: random.Random) -> QuestionData:
    d = rng.choice((2, 3, 4, 6, 8))
    data = q(f"A treasure map is cut into {d} equal parts. What fraction is 1 part?", f"1/{d}",
             f"One of {d} equal parts is 1/{d}.", "A unit fraction has 1 for the top number.",
             [f"1/{other}" for other in (2, 3, 4, 6, 8) if other != d], ("fraction", 1, d))
    data["fraction_interaction"] = FractionStripSpec(FractionStrip(1, d), FractionStrip(0, d), FRACTION_PARTS)
    return data


def _g3_fraction_line(rng: random.Random) -> QuestionData:
    d = rng.choice((2, 3, 4, 6, 8))
    n = rng.randint(1, d - 1)
    marked = Fraction(n, d)
    return q(f"Which fraction marks the red dot on the 0 to 1 map?", fmt_fraction(marked),
             f"The dot is {n} of {d} equal steps, or {n}/{d}.", "Count the steps from 0 to the dot.",
             [fmt_fraction(Fraction(i, den)) for den in (2, 3, 4, 6, 8) for i in range(1, den) if Fraction(i, den) != marked],
             ("numberline", 0, 1, d, marked, True))


def _g3_equivalent(rng: random.Random) -> QuestionData:
    n, d, k = rng.choice(((1, 2, 2), (1, 2, 3), (1, 2, 4), (1, 3, 2), (2, 3, 2), (1, 4, 2), (3, 4, 2)))
    answer = f"{n*k}/{d*k}"
    data = q(f"Polly shades {n}/{d} of a map. Which DIFFERENT fraction equals it?", answer,
             f"Multiply top and bottom by {k}: {n}/{d} = {answer}.", "Multiply the numerator and denominator by the same number.",
             [f"{i}/{den}" for den in (2, 3, 4, 6, 8) for i in range(1, den) if Fraction(i, den) != Fraction(n, d)], ("fraction", n, d))
    data["fraction_interaction"] = FractionStripSpec(FractionStrip(n, d), FractionStrip(0, d*k), FRACTION_PARTS)
    return data


def _g3_equivalent_numerator(rng: random.Random) -> QuestionData:
    n, d, k = rng.choice(((1, 2, 2), (1, 2, 3), (1, 2, 4), (1, 3, 2),
                          (2, 3, 2), (1, 4, 2), (3, 4, 2)))
    numerator, denominator = n * k, d * k
    return q(f"Complete the equivalent fraction: {n}/{d} = ?/{denominator}. What is the missing numerator?",
             numerator, f"{n}/{d} = {numerator}/{denominator}.",
             f"The denominator is {k} times as large; multiply the numerator by {k} too.",
             [numerator - 1, numerator + 1, numerator + 2, denominator], ("fraction", n, d))


def _g3_compare(rng: random.Random) -> FixedQuestionData:
    if rng.random() < 0.5:
        d1 = d2 = rng.choice((2, 3, 4, 6, 8))
        n1, n2 = rng.randint(1, d1-1), rng.randint(1, d2-1)
    else:
        d1, d2 = rng.sample((2, 3, 4, 6, 8), 2)
        n1 = n2 = rng.randint(1, min(d1, d2)-1)
    a, b = Fraction(n1, d1), Fraction(n2, d2)
    symbol = "<" if a < b else ">" if a > b else "="
    data = pick(f"Which symbol compares {n1}/{d1} and {n2}/{d2}?", symbol,
                [v for v in ("<", "=", ">", "cannot compare") if v != symbol],
                f"{n1}/{d1} {symbol} {n2}/{d2}.", "Compare equal-sized parts or equal numerators.")
    data["fraction_interaction"] = FractionStripSpec(FractionStrip(n1, d1), FractionStrip(n2, d2), FRACTION_PARTS)
    return data


def _g3_whole_fraction(rng: random.Random) -> QuestionData:
    d = rng.choice((2, 3, 4, 6, 8))
    whole = rng.randint(2, 4)
    return q(f"How many { {2: 'halves', 3: 'thirds', 4: 'fourths', 6: 'sixths', 8: 'eighths'}[d]} make {whole} whole pirate maps?", whole * d,
             f"{whole} × {d} = {whole * d}, so {whole * d}/{d} = {whole}.",
             "Each whole is one group of the bottom number.", [whole, d, whole * d + d, whole * d - d])


def _g3_time_volume(rng: random.Random) -> QuestionData:
    kind = rng.choice(("read", "elapsed"))
    h, m = rng.randint(1, 12), rng.randint(0, 59)
    elapsed = rng.randint(5, 50) if kind == "elapsed" else 0
    total = (h % 12) * 60 + m + elapsed
    def clock_text(t: int) -> str:
        return f"{(t // 60) % 12 or 12}:{t % 60:02d}"
    answer = clock_text(total)
    prompt = (f"Polly's clock shows departure time. What time is it {elapsed} minutes later?"
              if elapsed else "What time does Polly's ship clock show?")
    explanation = (f"{h}:{m:02d} + {elapsed} minutes = {answer}." if elapsed
                   else f"The hands show {h}:{m:02d}.")
    data = q(prompt, answer, explanation, "Read the hands and count the minutes.",
             [clock_text(total + 5), clock_text(total - 5), clock_text(total + 60)], ("clock", h, m))
    data["structure"] = f"time_{kind}"
    return data


def _g3_volume_mass(rng: random.Random) -> QuestionData:
    unit, item = rng.choice((("L", "water"), ("g", "sand"), ("kg", "supplies")))
    a = rng.randint(4, 30)
    b = rng.randint(1, a)
    subtract = rng.choice((True, False))
    answer = a - b if subtract else a + b
    change = "uses" if subtract else "adds"
    sign = "-" if subtract else "+"
    return q(f"Polly has {a} {unit} of {item} and {change} {b} {unit}. How many {unit} now?",
             answer, f"{a} {sign} {b} = {answer} {unit}.",
             "Use the same unit for both amounts; add or subtract the change.",
             [answer + 1, max(0, answer - 1), answer + 2, a + b if subtract else a - b])


def _g3_graph_line(rng: random.Random) -> QuestionData:
    labels = ("Ships", "Maps", "Coins")
    values = list(rng.randint(2, 8) for _ in labels)
    if values[0] < values[1]:
        values[0], values[1] = values[1], values[0]
    if values[0] == values[1]:
        values[0] += 1
    scale = rng.choice((2, 5))
    counts = tuple(value * scale for value in values)
    data = q("How many more ships are there than maps?", counts[0] - counts[1],
             f"{counts[0]} − {counts[1]} = {counts[0] - counts[1]}.", "Subtract the map bar from the ship bar.",
             [counts[0] + counts[1], counts[0], counts[1], abs(counts[0] - counts[2])], ("bars", labels, counts))
    data["structure"] = "scaled_bars"
    return data


def _g3_fraction_plot(rng: random.Random) -> QuestionData:
    lo, hi = 0, 2
    step = rng.choice((Fraction(1, 2), Fraction(1, 4)))
    values = [step * rng.randint(1, int(hi / step)) for _ in range(rng.randint(3, 6))]
    target = rng.choice(values)
    count = values.count(target)
    return q(f"How many maps have a length of {fmt_fraction(target)} on the inch plot?", count,
             f"There are {count} marks at {fmt_fraction(target)} on the inch plot.", "Count marks above that number.",
             [count + 1, count - 1 if count > 1 else count + 2, len(values) - count, len(values)],
             ("dotplot", lo, hi, step, values))


def _g3_unit_square(rng: random.Random) -> FixedQuestionData:
    return pick("Each small square has sides 1 unit long. What is the area of one small square?",
                "1 square unit", ["1 unit", "2 square units", "4 square units"],
                "A square with sides 1 unit long has area 1 square unit.",
                "Area counts square units, not side lengths.", ("rect", 3, 2, "units"))


def _g3_count_area(rng: random.Random) -> QuestionData:
    width, height = rng.randint(2, 6), rng.randint(2, 5)
    unit = rng.choice(("cm", "in", "ft", "m"))
    area = width * height
    return q(f"Count the unit squares covering the rectangle. What is its area in square {unit}?",
             area, f"There are {area} square {unit} covering the rectangle.",
             "Count the squares in each row.", [area + 1, area - 1, width + height, area + width],
             ("rect", width, height, unit))


def _g3_area(rng: random.Random) -> QuestionData:
    l, w = rng.randint(3, 9), rng.randint(2, 7)
    area = l * w
    kind = rng.choice(("area", "distributive", "rectilinear"))
    if kind == "area":
        return q(f"A {l} by {w} island grid has square units. What is its area?", area,
                 f"{l} × {w} = {area} square units.", "Rows times columns gives area.", [l + w, l * w + l, l * w - w, 2 * (l + w)], ("rect", l, w, "units"))
    split = rng.randint(1, l - 1)
    return q(f"Split a {l} by {w} sail into {split} and {l - split} columns. What is its area?", area,
             f"({split} × {w}) + ({l - split} × {w}) = {area}.", "Use the distributive area method.",
             [split * w + (l - split), split * w, (l - split) * w, 2 * (l + w)], ("rect", l, w, "units"))


def _g3_lshape(rng: random.Random) -> QuestionData:
    w1, h1 = rng.randint(3, 7), rng.randint(2, 5)
    w2, h2 = rng.randint(1, w1 - 1), rng.randint(1, 3)
    area = w1 * h1 + w2 * h2
    return q(f"Polly finds an L-shaped dock. Find its area in square units.", area,
             f"Split it: ({w1} × {h1}) + ({w2} × {h2}) = {area}.", "Find two rectangle areas, then add.",
             [w1 + h1 + w2 + h2, w1 * h1, w2 * h2, area + w1], ("lshape", w1, h1, w2, h2, "units"))


def _g3_perimeter(rng: random.Random) -> QuestionData | FixedQuestionData:
    kind = rng.randrange(4)
    if kind == 0:
        l, w = rng.randint(3, 9), rng.randint(2, 7)
        perimeter = 2 * (l + w)
        data = q(f"A sail is {l} by {w} units. What is its perimeter?", perimeter,
                 f"2 × ({l} + {w}) = {perimeter} units.", "Add all four sides.",
                 [l*w, l+w, perimeter+2, perimeter-2], ("rect", l, w, "units"))
        data["structure"] = "perimeter"
        return data
    if kind == 1:
        l, w = rng.randint(3, 9), rng.randint(2, 7)
        perimeter = 2 * (l + w)
        data = q(f"A rectangular deck has perimeter {perimeter} units and length {l} units. What is its width?",
                 w, f"Two lengths and two widths make {perimeter}; the width is {w}.",
                 "Subtract both lengths, then split the rest between the two widths.",
                 [w + 1, w - 1, w + 2, l])
        data["structure"] = "missing_side"
        return data
    if kind == 2:
        data = pick("A 4 by 6 deck has perimeter 20. Which OTHER rectangle has perimeter 20 but a different area?",
                    "3 by 7", ["4 by 6", "3 by 6", "2 by 6"],
                    "2 × (3 + 7) = 20; its area is 21, not 24.", "Add all four sides and compare the areas.")
        data["structure"] = "same_perimeter"
        return data
    data = pick("A 3 by 4 deck has area 12. Which OTHER rectangle has area 12 but a different perimeter?",
                "2 by 6", ["3 by 4", "2 by 5", "3 by 5"],
                "2 × 6 = 12; its perimeter is 16, not 14.", "Compare both the areas and perimeters.")
    data["structure"] = "same_area"
    return data


def _g3_quadrilaterals(rng: random.Random) -> FixedQuestionData:
    name = rng.choice(("square", "rectangle", "rhombus", "trapezoid", "parallelogram"))
    return pick("Polly seeks a quadrilateral. Which shape has exactly four sides?", name,
                ["triangle", "pentagon", "hexagon"], f"A {name} has four sides, so it is a quadrilateral.",
                "Count the sides.", ("shape", name))


def _g3_equal_areas(rng: random.Random) -> QuestionData:
    d = rng.choice((2, 3, 4, 6, 8))
    return q(f"A pirate flag is divided into {d} equal areas. What fraction is one area?", f"1/{d}",
             f"One of {d} equal areas is 1/{d}.", "Each equal area is one unit fraction.",
             [f"1/{other}" for other in (2, 3, 4, 6, 8) if other != d], ("parts", "rectangle", d, 1))


SKILLS = (
    Skill("Multiply in Groups", "3.OA.A.1", _g3_multiply),
    Skill("Divide Pearls", "3.OA.A.2", _g3_division),
    Skill("Equal Groups Problems", "3.OA.A.3", _g3_group_word),
    Skill("Find the Unknown Factor", "3.OA.A.4", _g3_unknown_factor),
    Skill("Properties of Operations", "3.OA.B.5", _g3_properties),
    Skill("Division and Factors", "3.OA.B.6", _g3_division_factor),
    Skill("Multiply Divide Fluently", "3.OA.C.7", _g3_fluency),
    Skill("Two-Step Pirate Problems", "3.OA.D.8", _g3_two_step),
    Skill("Patterns in Tables", "3.OA.D.9", _g3_patterns),
    Skill("Round Whole Numbers", "3.NBT.A.1", _g3_round),
    Skill("Add Subtract to 1000", "3.NBT.A.2", _g3_add_sub),
    Skill("Multiply by Tens", "3.NBT.A.3", _g3_multiply_tens),
    Skill("Unit Fractions", "3.NF.A.1", _g3_unit_fraction),
    Skill("Fractions on Number Lines", "3.NF.A.2", _g3_fraction_line),
    Skill("Equivalent Fractions", "3.NF.A.3a", _g3_equivalent),
    Skill("Complete Equivalent Fraction", "3.NF.A.3b", _g3_equivalent_numerator),
    Skill("Compare Fractions", "3.NF.A.3d", _g3_compare),
    Skill("Whole Numbers Fractions", "3.NF.A.3c", _g3_whole_fraction),
    Skill("Time Volume Mass", "3.MD.A.1", _g3_time_volume),
    Skill("Volume and Mass", "3.MD.A.2", _g3_volume_mass),
    Skill("Graphs and Line Plots", "3.MD.B.3", _g3_graph_line),
    Skill("Fractional Line Plots", "3.MD.B.4", _g3_fraction_plot),
    Skill("Unit Squares", "3.MD.C.5", _g3_unit_square),
    Skill("Count Square Units", "3.MD.C.6", _g3_count_area),
    Skill("Area of Rectangles", "3.MD.C.7", _g3_area),
    Skill("L-Shape Area", "3.MD.C.7d", _g3_lshape),
    Skill("Perimeter and Area", "3.MD.D.8", _g3_perimeter),
    Skill("Quadrilateral Categories", "3.G.A.1", _g3_quadrilaterals),
    Skill("Equal Areas Fractions", "3.G.A.2", _g3_equal_areas),
)




