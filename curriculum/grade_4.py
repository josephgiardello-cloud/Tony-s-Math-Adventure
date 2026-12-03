from .core import Skill, q, pick, near, fmt_fraction, fmt_mixed, fmt_decimal, fmt_money, fmt_int, fmt_signed, superscript, term, const, ordinal
from .core import FixedQuestionData, QuestionData
import random
from fractions import Fraction
from manipulatives import FractionStrip, FractionStripSpec

FRACTION_PARTS = (1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 15, 16, 18, 20, 24, 32)


def _g4_multiplicative(rng: random.Random) -> QuestionData:
    a, b = rng.randint(3, 9), rng.randint(2, 6)
    if rng.random() < 0.5:
        answer = a * b
        return q(f"Bolt has {a} gears. A machine has {b} times as many. How many gears?", answer,
                 f"{b} × {a} = {answer}; this is {b} times as many.", "Use multiplication for times as many.",
                 [a + b, a * b + a, a * b - b, b * (a - 1)])
    answer = a * b
    return q(f"Bolt has {answer} circuits and Maya has {a}. How many times as many?", b,
             f"{a} × {b} = {answer}, so Bolt has {b} times as many.", "Find what times Maya's amount makes Bolt's amount.",
             [a, b + 1, b - 1 if b > 1 else 2, a + b])


def _g4_comparison_equation(rng: random.Random) -> FixedQuestionData:
    base = rng.randint(2, 9)
    factor = rng.randint(2, 9)
    total = base * factor
    answer = f"{factor} × {base} = {total}"
    return pick(f"A machine makes {factor} times as many parts as {base} parts. Which multiplication equation matches?",
                answer, [f"{factor} + {base} = {total}", f"{factor} × {base} = {total + 1}",
                         f"{total} × {factor} = {base}"],
                f"{factor} groups of {base} make {total}.", "Times as many means multiply.")


def _g4_multistep(rng: random.Random) -> QuestionData:
    cases, bots, extra = rng.randint(2, 6), rng.randint(3, 12), rng.randint(2, 20)
    answer = cases * bots - extra
    if answer < 0:
        extra = rng.randint(1, cases)
        answer = cases * bots - extra
    return q(f"{cases} cases hold {bots} bots each. {extra} bots leave. How many remain?", answer,
             f"{cases} × {bots} = {cases * bots}; minus {extra} = {answer}.",
             "First multiply, then subtract.", [cases * bots, answer + extra, answer + 1, max(0, answer - 1)])


def _g4_remainders(rng: random.Random) -> QuestionData:
    divisor, quotient = rng.randint(3, 9), rng.randint(4, 12)
    remainder = rng.randint(1, divisor - 1)
    dividend = divisor * quotient + remainder
    return q(f"Bolt packs {dividend} gears into boxes of {divisor}. How many full boxes?", quotient,
             f"{dividend} ÷ {divisor} = {quotient} remainder {remainder}; full boxes are {quotient}.",
             "Find the quotient and ignore the leftover for full boxes.", [quotient + 1, quotient - 1, remainder, quotient + remainder])


def _g4_factors(rng: random.Random) -> FixedQuestionData:
    number = rng.choice((12, 18, 24, 28, 36, 40, 42, 48, 54, 60))
    factors = [n for n in range(1, number + 1) if number % n == 0]
    answer = rng.choice(factors)
    return pick(f"Which number is a factor of {number}?", str(answer),
                [str(n) for n in rng.sample([n for n in range(2, 16) if n not in factors], 3)],
                f"{number} ÷ {answer} has no remainder.", "A factor divides evenly.")


def _g4_multiples(rng: random.Random) -> FixedQuestionData:
    n = rng.choice((4, 6, 8, 9, 10, 12))
    k = rng.randint(3, 8)
    answer = n * k
    return pick(f"Which number is a multiple of {n}?", str(answer),
                [str(answer + 1), str(answer - 1), str(answer + 2)],
                f"{answer} = {n} × {k}, so it is a multiple of {n}.", "Count by the number.")


def _g4_prime(rng: random.Random) -> FixedQuestionData:
    primes = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43)
    composites = (4, 6, 8, 9, 10, 12, 14, 15, 16, 18, 20, 21, 22, 24, 25)
    n = rng.choice(primes + composites)
    kind = "prime" if n in primes else "composite"
    return pick(f"Is {n} prime or composite?", kind,
                (["composite", "neither", "both"] if kind == "prime" else ["prime", "neither", "both"]),
                f"{n} is {kind}." if n in primes else f"{n} has factors besides 1 and itself, so it is composite.",
                "Prime numbers have exactly two factors.")


def _g4_patterns(rng: random.Random) -> QuestionData:
    start = rng.randint(2, 9)
    terms = [start * 2**i for i in range(4)]
    answer = terms[-1] * 2
    return q(f"Bolt's rule doubles each number: {terms[0]}, {terms[1]}, {terms[2]}, {terms[3]}, ... What is next?",
             answer, f"Double {terms[-1]}: {terms[-1]} × 2 = {answer}.", "Apply the doubling rule once more.",
             [terms[-1] + 2, answer + 2, answer - 2, terms[-1]])


def _g4_place_value(rng: random.Random) -> QuestionData:
    digit = rng.randint(1, 9)
    place = rng.choice((10, 100, 1000, 10000, 100000))
    answer = digit * place
    names = {10:"tens",100:"hundreds",1000:"thousands",10000:"ten-thousands",100000:"hundred-thousands"}
    number = rng.randint(2, 9) * place + rng.randint(0, place - 1)
    value = (number // place) % 10 * place
    if value == 0:
        number = digit * place
        value = digit * place
    return q(f"In {fmt_int(number)}, what is the value of the digit in the {names[place]} place?", fmt_int(value),
             f"A digit in the {names[place]} place has value {fmt_int(value)}.", "Multiply the digit by the place value.",
             [fmt_int(value // 10), fmt_int(1000000), fmt_int((number // place) % 10), fmt_int(min(1000000, value + place))])


def _g4_place_tenfold(rng: random.Random) -> QuestionData:
    digit = rng.randint(1, 9)
    place = rng.choice((1, 10, 100, 1000, 10000))
    right = digit * place
    left = right * 10
    return q(f"A digit has value {fmt_int(right)}. What is its value one place to the left?",
             fmt_int(left), f"Moving one place left makes the value 10 times as large: {fmt_int(left)}.",
             "Multiply the value by ten.", [fmt_int(right), fmt_int(right * 2), fmt_int(min(1000000, right * 100))])


def _g4_read_compare(rng: random.Random) -> FixedQuestionData:
    a = rng.randint(1000, 999999)
    b = rng.randint(1000, 999999)
    while b == a:
        b = rng.randint(1000, 999999)
    symbol = "<" if a < b else ">"
    return pick(f"Which symbol compares {fmt_int(a)} and {fmt_int(b)}?", symbol,
                [n for n in ("<", "=", ">", "cannot compare") if n != symbol][:3],
                f"The digits show {fmt_int(a)} {symbol} {fmt_int(b)}.", "Compare from the greatest place to the least.")


def _g4_round(rng: random.Random) -> QuestionData:
    place = rng.choice((10, 100, 1000, 10000))
    n = rng.randint(place + 1, 999999)
    answer = ((n + place // 2) // place) * place
    return q(f"Round {fmt_int(n)} to the nearest {fmt_int(place)}.", fmt_int(answer),
             f"Look at the next digit, then round {fmt_int(n)} to {fmt_int(answer)}.", "A 5 or greater makes the place go up.",
             [fmt_int(max(0, answer - place)), fmt_int(n), fmt_int(max(0, answer - 2 * place)), fmt_int(min(1000000, answer + place))])


def _g4_add_sub(rng: random.Random) -> QuestionData:
    a = rng.randint(12000, 900000)
    b = rng.randint(10000, 300000)
    if rng.random() < 0.5:
        b = min(b, 1000000 - a)
        answer = a + b
        return q(f"Bolt makes {fmt_int(a)} gears, then {fmt_int(b)} more. How many?", fmt_int(answer),
                 f"{fmt_int(a)} + {fmt_int(b)} = {fmt_int(answer)}.", "Line up place values and add.",
                 [fmt_int(max(0, answer - 100)), fmt_int(max(0, answer - 1000)), fmt_int(max(0, answer - 10000)), fmt_int(900000)])
    if b > a:
        a, b = b, a
    answer = a - b
    return q(f"The workshop has {fmt_int(a)} circuits. {fmt_int(b)} are used. How many remain?", fmt_int(answer),
             f"{fmt_int(a)} − {fmt_int(b)} = {fmt_int(answer)}.", "Line up place values and regroup as needed.",
             [fmt_int(answer + 100), fmt_int(max(0, answer - 100)), fmt_int(answer + 1000), fmt_int(max(0, answer - 1000))])


def _g4_multiply(rng: random.Random) -> QuestionData:
    a = rng.randint(100, 999) if rng.random() < 0.5 else rng.randint(1000, 9999)
    b = rng.randint(2, 9)
    answer = a * b
    return q(f"Bolt assembles {fmt_int(a)} bots {b} times. How many bots?", fmt_int(answer),
             f"{fmt_int(a)} × {b} = {fmt_int(answer)}.", "Break apart the larger number by place value.",
             [fmt_int(answer + a), fmt_int(answer - b), fmt_int(answer + 10), fmt_int(a * (b + 1))])


def _g4_multiply2(rng: random.Random) -> QuestionData:
    a, b = rng.randint(10, 99), rng.randint(10, 99)
    answer = a * b
    return q(f"An assembly grid has {a} rows of {b} circuits. How many circuits?", fmt_int(answer),
             f"{a} × {b} = {fmt_int(answer)}.", "Multiply tens and ones in partial products.",
             [fmt_int(answer + a), fmt_int(answer - b), fmt_int(answer + 10), fmt_int(a * (b + 1))])


def _g4_divide(rng: random.Random) -> QuestionData:
    divisor = rng.randint(3, 9)
    remainder = rng.randint(0, divisor - 1)
    quotient = rng.randint(100, 999)
    dividend = divisor * quotient + remainder
    answer = fmt_int(quotient) if remainder == 0 else f"{fmt_int(quotient)} R{remainder}"
    return q(f"Divide {fmt_int(dividend)} gears equally among {divisor} robots.", answer,
             f"{fmt_int(dividend)} ÷ {divisor} = {answer}.", "Divide by place value and record the remainder.",
             [fmt_int(quotient + 1), fmt_int(quotient - 1), f"{fmt_int(quotient)} R{divisor}", fmt_int(quotient * divisor)])


def _g4_equivalent_fraction(rng: random.Random) -> QuestionData:
    d = rng.choice((2, 3, 4, 5, 6, 8))
    n = rng.randint(1, d - 1)
    k = rng.randint(2, 4)
    answer = f"{n*k}/{d*k}"
    data = q(f"Bolt needs a fraction equivalent to {n}/{d} with denominator {d*k}. Which one is it?",
             answer, f"Multiply top and bottom by {k}: {n}/{d} = {answer}.",
             "Multiply numerator and denominator by the same number.",
             [f"{n*k+1}/{d*k}", f"{n*k-1}/{d*k}", f"{n*k+2}/{d*k}", f"{n*k+3}/{d*k}"])
    data["fraction_interaction"] = FractionStripSpec(FractionStrip(n, d), FractionStrip(0, d*k), FRACTION_PARTS)
    return data

def _g4_compare_fraction(rng: random.Random) -> FixedQuestionData:
    d1, d2 = rng.choice((2, 3, 4, 5, 6, 8)), rng.choice((2, 3, 4, 5, 6, 8))
    n1, n2 = rng.randint(1, d1 - 1), rng.randint(1, d2 - 1)
    a, b = Fraction(n1, d1), Fraction(n2, d2)
    if a == b:
        n2 = n1
        d2 = d1
        a = b = Fraction(n1, d1)
    symbol = "<" if a < b else "=" if a == b else ">"
    data = pick(f"Compare {n1}/{d1} and {n2}/{d2}.", symbol,
                [n for n in ("<", "=", ">", "cannot compare") if n != symbol][:3],
                f"{n1}/{d1} {symbol} {n2}/{d2}.", "Use common denominators or benchmark fractions.")
    data["fraction_interaction"] = FractionStripSpec(FractionStrip(n1, d1), FractionStrip(n2, d2), FRACTION_PARTS)
    return data


def _g4_add_fraction(rng: random.Random) -> QuestionData:
    d = rng.choice((2, 3, 4, 5, 6, 8, 10))
    n1, n2 = rng.randint(1, d-1), rng.randint(1, d-1)
    if rng.random() < 0.5:
        total = Fraction(n1+n2, d)
        op = "+"
    else:
        n1, n2 = max(n1,n2), min(n1,n2)
        total = Fraction(n1-n2, d)
        op = "−"
    answer = fmt_mixed(total)
    return q(f"Bolt calculates {n1}/{d} {op} {n2}/{d}. What is the result?", answer,
             f"{n1}/{d} {op} {n2}/{d} = {answer}.", "Keep the denominator and work with the numerators.",
             [fmt_mixed(Fraction(n1+n2,d)), fmt_mixed(Fraction(abs(n1-n2),d)),
              fmt_mixed(total+Fraction(1,d)), fmt_mixed(total+Fraction(2,d)), fmt_mixed(total+Fraction(3,d))])


def _g4_multiply_fraction(rng: random.Random) -> QuestionData:
    d = rng.choice((2, 3, 4, 5, 6, 8))
    n = rng.randint(1, d - 1)
    whole = rng.randint(2, 5)
    total = Fraction(n * whole, d)
    answer = fmt_mixed(total)
    return q(f"Bolt repeats {n}/{d} of a circuit {whole} times. How much is that?", answer,
             f"{whole} × {n}/{d} = {n*whole}/{d} = {answer}.", "Multiply the whole number by the numerator.",
             [fmt_mixed(Fraction(n*whole,d*whole)), fmt_mixed(Fraction(n*whole,d+1)), fmt_mixed(Fraction(n+whole,d)), fmt_mixed(Fraction(n*whole+1,d))])


def _g4_decimal(rng: random.Random) -> QuestionData:
    n = rng.randint(1, 99)
    answer = f"0.{n:02d}"
    return q(f"Bolt's battery is {n}/100 full. Write this fraction as a decimal.", answer,
             f"{n}/100 = {answer}; the second decimal place shows hundredths.",
             "Write the number of hundredths with two decimal places.",
             [f"{n}.0", f"{n/10:.1f}", f"0.{n//10:02d}", f"0.{(n+1)%100:02d}", f"0.{(n+2)%100:02d}"])


def _g4_tenths_hundredths(rng: random.Random) -> QuestionData:
    tenths = rng.randint(1, 9)
    extra = rng.randint(1, 9) if rng.choice((True, False)) else 0
    numerator = tenths * 10 + extra
    prompt = (f"Complete {tenths}/10 + {extra}/100 = ?/100. What is the missing numerator?"
              if extra else f"Complete {tenths}/10 = ?/100. What is the missing numerator?")
    data = q(prompt, numerator, f"{tenths}/10 is {tenths * 10}/100; the numerator is {numerator}.",
             "Rename tenths as hundredths before adding.",
             [tenths + extra, numerator + 1, max(0, numerator - 1), numerator + 2])
    data["structure"] = "add_hundredths" if extra else "equivalent_hundredths"
    return data


def _g4_compare_decimal(rng: random.Random) -> FixedQuestionData:
    a = rng.randint(1, 99)
    b = rng.randint(1, 99)
    if a == b:
        b += 1
    af, bf = Fraction(a,100), Fraction(b,100)
    symbol = "<" if af < bf else ">"
    return pick(f"Compare {fmt_decimal(af)} and {fmt_decimal(bf)}.", symbol,
                [n for n in ("<", "=", ">", "cannot compare") if n != symbol][:3], f"{fmt_decimal(af)} {symbol} {fmt_decimal(bf)}.", "Compare tenths, then hundredths.")


def _g4_measure(rng: random.Random) -> QuestionData:
    kind = rng.choice(("length", "mass", "time", "liquid"))
    if kind == "length":
        m = rng.randint(2, 9); answer = m * 100
        return q(f"Bolt has {m} meters of wire. How many centimeters?", fmt_int(answer),
                 f"1 m = 100 cm, so {m} × 100 = {fmt_int(answer)} cm.", "Use 1 m = 100 cm.",
                 [fmt_int(m*10), fmt_int(m*1000), fmt_int(answer+100), fmt_int(answer-100)])
    if kind == "mass":
        kg = rng.randint(2, 12); answer = kg * 1000
        return q(f"A battery weighs {kg} kg. How many grams?", fmt_int(answer),
                 f"1 kg = 1000 g, so {kg} kg = {fmt_int(answer)} g.", "Use 1 kg = 1000 g.",
                 [fmt_int(kg*100), fmt_int(kg*10), fmt_int(answer+1000), fmt_int(answer-1000)])
    if kind == "time":
        hours = rng.randint(2, 5); answer = hours * 60
        return q(f"The line runs for {hours} hours. How many minutes?", fmt_int(answer),
                 f"1 hour = 60 minutes, so {hours} × 60 = {fmt_int(answer)} minutes.", "Use 1 hour = 60 minutes.",
                 [fmt_int(hours*6), fmt_int(hours*360), fmt_int(answer+60), fmt_int(answer-60)])
    liters = rng.randint(2, 9); answer = liters * 1000
    return q(f"A coolant tank holds {liters} L. How many milliliters?", fmt_int(answer),
             f"1 L = 1000 mL, so {liters} L = {fmt_int(answer)} mL.", "Use 1 L = 1000 mL.",
             [fmt_int(liters*100), fmt_int(liters*10), fmt_int(answer+1000), fmt_int(answer-1000)])


def _g4_measure_word(rng: random.Random) -> QuestionData:
    kind = rng.choice(("length", "time", "money", "mass", "volume"))
    whole = rng.randint(2, 6)
    if kind == "length":
        extra = rng.choice((10, 20, 30, 40))
        length = Fraction(2 * whole + 1, 2)
        converted = int(length * 100)
        answer = converted + extra
        prompt = f"Bolt joins {fmt_decimal(length)} m of wire and {extra} cm. What is the total in cm?"
        explanation = f"{fmt_decimal(length)} m = {converted} cm; {converted} + {extra} = {answer} cm."
    elif kind == "time":
        extra = rng.choice((10, 20, 30, 40))
        converted = whole * 60
        answer = converted - extra
        prompt = f"A trip lasts {whole} hours. After {extra} minutes, how many minutes remain?"
        explanation = f"{whole} hours = {converted} minutes; {converted} − {extra} = {answer} minutes."
    elif kind == "money":
        converted = 150
        answer = converted * whole
        prompt = f"Each tool costs $1.50. How many cents do {whole} tools cost?"
        explanation = f"$1.50 = 150 cents; 150 × {whole} = {answer} cents."
    elif kind == "mass":
        groups = rng.choice((2, 4, 5, 10))
        converted = whole * 1000
        answer = converted // groups
        prompt = f"Share {whole} kg of grain equally among {groups} bags. How many grams per bag?"
        explanation = f"{whole} kg = {converted} g; {converted} ÷ {groups} = {answer} g."
    else:
        extra = rng.choice((100, 200, 300, 400))
        converted = whole * 1000
        answer = converted - extra
        prompt = f"A tank has {whole} L of water. It uses {extra} mL. How many mL remain?"
        explanation = f"{whole} L = {converted} mL; {converted} − {extra} = {answer} mL."
    data = q(prompt, answer, explanation, "Convert to the smaller unit before calculating.",
             [converted, max(0, answer - 10), answer + 10, answer + 100])
    data["structure"] = kind
    return data


def _g4_area_perimeter(rng: random.Random) -> QuestionData:
    l, w = rng.randint(5, 30), rng.randint(3, 20)
    if rng.random() < 0.5:
        answer = l * w
        return q(f"A circuit board is {l} cm by {w} cm. What is its area?", fmt_int(answer),
                 f"Area = {l} × {w} = {fmt_int(answer)} cm².", "Use area = length × width.",
                 [fmt_int(2*(l+w)), fmt_int(l+w), fmt_int(answer+l), fmt_int(answer-w)], ("rect", l, w, "cm") if l <= 12 and w <= 10 else ())
    answer = 2*(l+w)
    return q(f"A robot pad is {l} cm by {w} cm. What is its perimeter?", fmt_int(answer),
             f"Perimeter = 2 × ({l} + {w}) = {fmt_int(answer)} cm.", "Add all four sides.",
             [fmt_int(l*w), fmt_int(l+w), fmt_int(answer+2), fmt_int(answer-2)], ("rect", l, w, "cm") if l <= 12 and w <= 10 else ())


def _g4_line_plot(rng: random.Random) -> QuestionData:
    fractions = (Fraction(1,8), Fraction(1,4), Fraction(1,2), Fraction(3,4), Fraction(1))
    values = [rng.choice(fractions) for _ in range(rng.randint(5, 9))]
    target = rng.choice(values)
    count = values.count(target)
    total = target * count
    answer = fmt_mixed(total)
    return q(f"What is the total length, in inches, of all gears measuring {fmt_fraction(target)} inch?", answer,
             f"{count} × {fmt_fraction(target)} inch = {answer} inches.", "Count matching marks, then add their lengths.",
             [fmt_mixed(target * (count + 1)), fmt_mixed(target * (count - 1)),
              fmt_mixed(total + Fraction(1,8)), fmt_mixed(total + Fraction(1,4))],
             ("dotplot", 0, 1, Fraction(1,8), values))


def _g4_angles(rng: random.Random) -> QuestionData:
    whole = rng.choice((90, 120, 150, 180))
    first = rng.randrange(10, whole - 10, 5)
    answer = whole - first
    return q(f"Bolt splits a {whole}° angle into two angles. One is {first}°. How many degrees is the other?",
             answer, f"{whole} − {first} = {answer}°.", "Subtract the known part from the whole angle.",
             [answer+10, answer-10, first, whole])


def _g4_tri_angles(rng: random.Random) -> QuestionData:
    fraction, degrees = rng.choice((("1/4", 90), ("1/2", 180), ("3/4", 270), ("1/8", 45)))
    return q(f"Bolt turns a gear {fraction} of a full turn. How many degrees does it turn?", degrees,
             f"A full turn is 360°; {fraction} of 360° is {degrees}°.", "A full turn is 360 degrees.",
             [45, 90, 180, 270, 360])


def _g4_protractor(rng: random.Random) -> QuestionData:
    degrees = rng.randrange(20, 165, 5)
    return q("Read the angle using the marked protractor. How many degrees?", degrees,
             f"The ray reaches the {degrees} degree mark.", "Start at zero on the right and read the ray.",
             [degrees - 10, degrees + 10, 180 - degrees, degrees + 20], ("protractor", degrees))


def _g4_lines_rays(rng: random.Random) -> FixedQuestionData:
    prompt, answer, explanation = rng.choice((
        ("A straight path extends forever in both directions. What is it?", "line", "A line has no endpoints."),
        ("A straight path has two endpoints. What is it?", "line segment", "A segment has two endpoints."),
        ("A straight path has one endpoint and extends forever in one direction. What is it?", "ray",
         "A ray starts at one endpoint and extends in one direction."),
        ("Which pair of straight lines never meets, even when extended?", "parallel lines",
         "Parallel lines do not meet."),
        ("Which lines meet to form right angles?", "perpendicular lines",
         "Perpendicular lines form right angles."),
    ))
    alternatives = ("parallel lines", "perpendicular lines", "curved lines", "rays") if "lines" in answer else (
        "line", "line segment", "ray", "point")
    return pick(prompt, answer, [name for name in alternatives if name != answer],
                explanation, "Count the endpoints and consider whether the path continues.")


def _g4_classify_shapes(rng: random.Random) -> FixedQuestionData:
    shape = rng.choice(("right triangle", "acute triangle", "obtuse triangle"))
    kind = shape.split()[0]
    return pick("Classify this triangle by its angles.", kind,
                [option for option in ("right", "acute", "obtuse", "not a triangle") if option != kind],
                f"This is a {shape}.", "Compare each angle with a right angle.", ("shape", shape))


def _g4_geometry(rng: random.Random) -> QuestionData | FixedQuestionData:
    shape = rng.choice(("square", "non-square rectangle", "non-equilateral isosceles triangle"))
    data = q(f"How many lines of symmetry does a {shape} have?", 4 if shape=="square" else 2 if shape=="non-square rectangle" else 1,
             f"A {shape} can be folded evenly along that many lines.", "Fold mentally to match both halves.",
             [1,2,3,4])
    data["structure"] = "symmetry_count"
    return data


SKILLS = (
    Skill("Comparison Equations", "4.OA.A.1", _g4_comparison_equation),
    Skill("Multiplicative Comparison", "4.OA.A.2", _g4_multiplicative),
    Skill("Multistep Word Problems", "4.OA.A.3", _g4_multistep),
    Skill("Remainders in Division", "4.OA.A.3", _g4_remainders),
    Skill("Factors and Multiples", "4.OA.B.4", _g4_factors),
    Skill("Multiples Check", "4.OA.B.4", _g4_multiples),
    Skill("Prime Composite", "4.OA.B.4", _g4_prime),
    Skill("Number Patterns", "4.OA.C.5", _g4_patterns),
    Skill("Tenfold Place Value", "4.NBT.A.1", _g4_place_tenfold),
    Skill("Place Value 1000000", "4.NBT.A.2", _g4_place_value),
    Skill("Read Compare Whole Numbers", "4.NBT.A.2", _g4_read_compare),
    Skill("Round to Any Place", "4.NBT.A.3", _g4_round),
    Skill("Add Subtract Big Numbers", "4.NBT.B.4", _g4_add_sub),
    Skill("Multiply One-Digit", "4.NBT.B.5", _g4_multiply),
    Skill("Multiply Two-Digit", "4.NBT.B.5", _g4_multiply2),
    Skill("Divide with Remainders", "4.NBT.B.6", _g4_divide),
    Skill("Equivalent Fractions", "4.NF.A.1", _g4_equivalent_fraction),
    Skill("Compare Fractions", "4.NF.A.2", _g4_compare_fraction),
    Skill("Add Subtract Like Fractions", "4.NF.B.3", _g4_add_fraction),
    Skill("Fraction Times Whole", "4.NF.B.4", _g4_multiply_fraction),
    Skill("Tenths and Hundredths", "4.NF.C.5", _g4_tenths_hundredths),
    Skill("Decimal Notation", "4.NF.C.6", _g4_decimal),
    Skill("Compare Decimals", "4.NF.C.7", _g4_compare_decimal),
    Skill("Measure Unit Conversions", "4.MD.A.1", _g4_measure),
    Skill("Measurement Word Problems", "4.MD.A.2", _g4_measure_word),
    Skill("Area Perimeter Formulas", "4.MD.A.3", _g4_area_perimeter),
    Skill("Fraction Line Plot", "4.MD.B.4", _g4_line_plot),
    Skill("Additive Angles", "4.MD.C.7", _g4_angles),
    Skill("Angles and Turns", "4.MD.C.5", _g4_tri_angles),
    Skill("Read a Protractor", "4.MD.C.6", _g4_protractor),
    Skill("Lines and Rays", "4.G.A.1", _g4_lines_rays),
    Skill("Classify Triangles", "4.G.A.2", _g4_classify_shapes),
    Skill("Lines Angles Symmetry", "4.G.A.3", _g4_geometry),
)












