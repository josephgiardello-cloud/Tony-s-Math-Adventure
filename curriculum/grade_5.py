from .core import Skill, q, pick, near, fmt_fraction, fmt_mixed, fmt_decimal, fmt_money, fmt_int, fmt_signed, superscript, term, const, ordinal
from .core import FixedQuestionData, QuestionData
import random
from fractions import Fraction


def _g5_expression(rng: random.Random) -> QuestionData:
    a, b, c = rng.randint(2, 9), rng.randint(2, 9), rng.randint(2, 9)
    if rng.random() < 0.5:
        expr = f"{a} × ({b} + {c})"
        answer = a * (b + c)
        return q(f"Ember writes {expr}. What is its value?", answer,
                 f"Do {b} + {c} = {b+c}, then {a} × {b+c} = {answer}.", "Parentheses are done first.",
                 [a*b+c, a*b+a*c+1, (a+b)*c, a+b+c])
    expr = f"({a} + {b}) × {c}"
    answer = (a+b)*c
    return q(f"Ember writes {expr}. What is its value?", answer,
             f"Do {a} + {b} = {a+b}, then × {c} = {answer}.", "Parentheses are done first.",
             [a+b*c, a*b+c, a+b+c, a*(b+c)])


def _g5_write_expression(rng: random.Random) -> FixedQuestionData:
    a, b, c = rng.randint(2, 9), rng.randint(2, 9), rng.randint(2, 9)
    answer = f"({a} + {b}) × {c}"
    return pick(f"Ember adds {a} and {b}, then multiplies the sum by {c}. Which expression shows this?", answer,
                [f"{a} + {b} × {c}", f"({a} + {b}) × {c+1}", f"({a} + {b}) × {c+2}"],
                f"The parentheses show that {a} and {b} are added first.", "Put the sum inside parentheses.")


def _g5_patterns(rng: random.Random) -> QuestionData:
    rule1, rule2 = rng.randint(1, 3), rng.randint(2, 5)
    a, b = rng.randint(1, 3), rng.randint(1, 4)
    rows = []
    for i in range(4):
        x = a + i*rule1
        y = b + i*rule2
        rows.append((str(x), str(y)))
    answer = f"{a+4*rule1}, {b+4*rule2}"
    return q(f"Patterns: x adds {rule1}; y adds {rule2}. What are the next pair?", answer,
             f"Next x is {a+4*rule1}; next y is {b+4*rule2}.", "Apply each rule to its own pattern.",
             [f"{a+3*rule1}, {b+3*rule2}", f"{a+4*rule1}, {b+5*rule2}", f"{a+5*rule1}, {b+4*rule2}", f"{a+4*rule1+1}, {b+4*rule2}"],
             ("table", (("x", *(r[0] for r in rows)), ("y", *(r[1] for r in rows)))))


def _g5_coordinate(rng: random.Random) -> QuestionData:
    x, y = rng.randint(1, 9), rng.randint(1, 9)
    answer = f"({x}, {y})"
    return q(f"Ember marks {x} across and {y} up. What ordered pair is it?", answer,
             f"The first coordinate is across: {x}; the second is up: {y}.", "Write (x, y).",
             [f"({y}, {x})", f"({x-1 if x>1 else x+1}, {y})", f"({x}, {y-1 if y>1 else y+1})", f"({x+1}, {y+1})"],
             ("coord", (("P",x,y),), (), 1))


def _g5_coordinate_context(rng: random.Random) -> QuestionData:
    hours, miles = rng.sample(range(1, 10), 2)
    ask = rng.choice(("hours", "miles"))
    answer = hours if ask == "hours" else miles
    data = q(f"Point P tracks Ember's trip: x is hours, y is miles. How many {ask} does P show?",
             answer, f"P is ({hours}, {miles}): {hours} hours and {miles} miles.",
             "Read the horizontal coordinate for hours and the vertical coordinate for miles.",
             [miles if ask == "hours" else hours, answer + 1, answer - 1, answer + 2],
             ("coord", (("P", hours, miles),), (), 1))
    data["structure"] = ask
    return data


def _g5_place_decimals(rng: random.Random) -> QuestionData:
    thousandths = rng.randint(0, 9_999_999)
    text = f"{thousandths // 1000}.{thousandths % 1000:03d}"
    place, divisor = rng.choice((
        ("thousands", 1_000_000), ("hundreds", 100_000), ("tens", 10_000),
        ("ones", 1000), ("tenths", 100), ("hundredths", 10), ("thousandths", 1),
    ))
    digit = thousandths // divisor % 10
    unit = Fraction(divisor, 1000)
    answer = digit * unit
    return q(f"What is the value of the {place} digit in {text}?", fmt_decimal(answer),
             f"The {place} digit is {digit}; {digit} × {fmt_decimal(unit)} = {fmt_decimal(answer)}.",
             "Find the named place, then multiply its unit value by the digit.",
             [fmt_decimal(value) for value in (answer * 10, digit, (digit + 1) * unit, (digit + 2) * unit)])


def _g5_decimal_expanded(rng: random.Random) -> FixedQuestionData:
    whole, tenths, hundredths, thousandths = (rng.randint(1, 9) for _ in range(4))
    answer = f"{whole} + {tenths}/10 + {hundredths}/100 + {thousandths}/1000"
    return pick(f"Which expanded form equals {whole}.{tenths}{hundredths}{thousandths}?", answer,
                [f"{whole + 1} + {tenths}/10 + {hundredths}/100 + {thousandths}/1000",
                 f"{whole} + {tenths + 1}/10 + {hundredths}/100 + {thousandths}/1000",
                 f"{whole} + {tenths}/10 + {hundredths + 1}/100 + {thousandths}/1000"],
                "The digits represent ones, tenths, hundredths, and thousandths.",
                "Match each digit to its place value.")


def _g5_decimal_shifts(rng: random.Random) -> QuestionData:
    digit = rng.randint(1, 9)
    unit = rng.choice((Fraction(1, 100), Fraction(1, 10), Fraction(1), Fraction(10), Fraction(100)))
    value = digit * unit
    direction = rng.choice(("left", "right"))
    answer = value * 10 if direction == "left" else value / 10
    data = q(f"A digit has value {fmt_decimal(value)}. What is its value one place to the {direction}?",
             fmt_decimal(answer),
             f"One place {direction} makes the value {'10 times' if direction == 'left' else 'one tenth of'} {fmt_decimal(value)}: {fmt_decimal(answer)}.",
             "Each place left is ten times the place to its right.",
             [fmt_decimal(value), fmt_decimal(value * 10 if direction == "right" else value / 10),
              fmt_decimal(answer * 2), fmt_decimal(answer + unit)])
    data["structure"] = direction
    return data


def _g5_powers(rng: random.Random) -> QuestionData:
    e = rng.randint(2, 4)
    power = 10 ** e
    value = rng.choice((3,7,12,25))
    if rng.random() < 0.5:
        answer = value * power
        return q(f"Ember multiplies {value} by 10{superscript(e)}. What is the result?", fmt_int(answer),
                 f"10{superscript(e)} = {fmt_int(power)}; {value} × {fmt_int(power)} = {fmt_int(answer)}.",
                 "Multiplying by a power of 10 adds zeros.", [fmt_int(value*10), fmt_int(value*100), fmt_int(answer//10), fmt_int(answer+power)])
    divisor = power
    dividend = value * divisor
    return q(f"Ember divides {fmt_int(dividend)} by 10{superscript(e)}. What is the result?", fmt_int(value),
             f"Move the decimal {e} places left: {fmt_int(dividend)} ÷ {fmt_int(divisor)} = {value}.",
             "Count the exponent zeros.", [fmt_int(value*10), fmt_int(value//10 if value>=10 else value+1), fmt_int(value+e), fmt_int(dividend//100)])


def _g5_read_round_decimals(rng: random.Random) -> QuestionData:
    thousandths = rng.randint(1001, 9999)
    text = f"{thousandths // 1000}.{thousandths % 1000:03d}"
    hundredths = (thousandths + 5) // 10
    def as_hundredths(n: int) -> str:
        return f"{n // 100}.{n % 100:02d}"
    answer = as_hundredths(hundredths)
    return q(f"Round {text} to the nearest hundredth.", answer,
             f"The thousandths digit tells us to round {text} to {answer}.", "A thousandths digit of 5 or more rounds up.",
             [as_hundredths(hundredths+1), as_hundredths(hundredths-1),
              as_hundredths((thousandths//100)*10), as_hundredths(hundredths+10)])


def _g5_compare_decimals(rng: random.Random) -> FixedQuestionData:
    a = rng.randint(101,999)
    b = rng.randint(101,999)
    if a==b:
        b += 1
    af,bf = Fraction(a,1000), Fraction(b,1000)
    symbol = "<" if af<bf else ">"
    return pick(f"Compare {fmt_decimal(af)} and {fmt_decimal(bf)}.", symbol,
                [n for n in ("<", "=", ">", "cannot compare") if n != symbol][:3], f"{fmt_decimal(af)} {symbol} {fmt_decimal(bf)}.", "Compare digits place by place.")


def _g5_multiply_multi(rng: random.Random) -> QuestionData:
    a,b = rng.randint(100,999), rng.randint(10,99)
    answer=a*b
    return q(f"A scroll room has {fmt_int(a)} rows of {fmt_int(b)} runes. How many runes?", fmt_int(answer),
             f"{fmt_int(a)} × {fmt_int(b)} = {fmt_int(answer)}.", "Use partial products, then add.",
             [fmt_int(answer+a),fmt_int(answer-b),fmt_int(answer+100),fmt_int(a*(b+1))])


def _g5_divide_multi(rng: random.Random) -> QuestionData:
    divisor=rng.randint(11,99)
    quotient=rng.randint(20, 9999 // divisor - 1)
    dividend=divisor*quotient+rng.randint(0,divisor-1)
    remainder=dividend-divisor*quotient
    answer=f"{fmt_int(quotient)} R{remainder}" if remainder else fmt_int(quotient)
    return q(f"Divide {fmt_int(dividend)} scrolls among {divisor} knights.", answer,
             f"{fmt_int(dividend)} ÷ {divisor} = {answer}.", "Divide, then check whether anything remains.",
             [fmt_int(quotient+1),fmt_int(quotient-1),f"{fmt_int(quotient)} R{divisor}",fmt_int(quotient*divisor)])


def _g5_decimal_ops(rng: random.Random) -> QuestionData:
    a, b = Fraction(rng.randint(101,999),100), Fraction(rng.randint(101,999),100)
    operation = rng.choice(("add", "subtract", "multiply", "divide"))
    operand_type = "decimal"
    if operation == "add":
        left, right, symbol, result = a, b, "+", a+b
    elif operation == "subtract":
        left, right = max(a,b), min(a,b)
        symbol, result = "−", left-right
    elif operation == "multiply":
        operand_type = rng.choice(("whole", "decimal"))
        left, right, symbol = (a, Fraction(rng.randint(2, 9)), "×") if operand_type == "whole" else (
            Fraction(rng.randint(11, 99), 10), Fraction(rng.randint(1, 9), 10), "×")
        result = left*right
    else:
        operand_type = rng.choice(("whole", "decimal"))
        right = Fraction(rng.randint(2, 9)) if operand_type == "whole" else Fraction(rng.randint(1, 9), 10)
        result = a if operand_type == "whole" else Fraction(rng.randint(11, 99), 10)
        left, symbol = result * right, "÷"
    answer = fmt_decimal(result)
    data = q(f"Ember calculates {fmt_decimal(left)} {symbol} {fmt_decimal(right)}. What is the result?", answer,
             f"{fmt_decimal(left)} {symbol} {fmt_decimal(right)} = {answer}.", "Use place value to calculate.",
             [fmt_decimal(result+Fraction(1,100)), fmt_decimal(result+Fraction(1,10)),
              fmt_decimal(result+1), fmt_decimal(result+Fraction(1,1000))])
    data["structure"] = f"{operation}_{operand_type}"
    return data


def _g5_add_unlike(rng: random.Random) -> QuestionData:
    fractions = sorted({Fraction(n, d) for d in (2, 3, 4, 5, 6, 8) for n in range(1, d)})
    a = rng.choice(fractions)
    b = rng.choice([value for value in fractions if value.denominator != a.denominator])
    d1, d2 = a.denominator, b.denominator
    mixed = rng.choice((True, False))
    if mixed:
        a += rng.randint(1, 3)
        b += rng.randint(1, 3)
    if rng.random() < 0.5:
        result, symbol = a+b, "+"
    else:
        a, b = max(a,b), min(a,b)
        result, symbol = a-b, "−"
    answer = fmt_mixed(result)
    data = q(f"Ember calculates {fmt_mixed(a)} {symbol} {fmt_mixed(b)}. What is the result?", answer,
             f"Use a common denominator: {fmt_mixed(a)} {symbol} {fmt_mixed(b)} = {answer}.",
             "Find a common denominator before calculating.",
             [fmt_mixed(result+Fraction(i, d1*d2)) for i in range(1, 5)])
    data["structure"] = f"{'add' if symbol == '+' else 'subtract'}_{'mixed' if mixed else 'proper'}"
    return data


def _g5_fraction_word(rng: random.Random) -> QuestionData | FixedQuestionData:
    kind = rng.choice(("add", "subtract", "benchmark"))
    if kind == "benchmark":
        n, d = rng.choice(((2, 3), (3, 5), (3, 4), (4, 5)))
        other_d = rng.choice([e for e in range(2, 9) if 2 * (n + 1) < d + e])
        claim = f"{n + 1}/{d + other_d}"
        data = pick(f"Ember says {n}/{d} + 1/{other_d} = {claim} liter. Why is that unreasonable?",
                    "The sum is over 1/2, but the claim is under 1/2.",
                    ["Both fractions are less than zero.", "The sum must be less than each addend.",
                     "Adding fractions always makes a whole number."],
                    f"{n}/{d} is over 1/2, so adding a positive amount must give more than 1/2.",
                    "Compare the first addend and the claimed answer with 1/2.")
    else:
        d1, d2 = rng.choice(((2, 3), (3, 4), (3, 5), (4, 5), (5, 8)))
        a = Fraction(rng.randint(1, d1 - 1), d1)
        b = Fraction(rng.randint(1, d2 - 1), d2)
        if kind == "subtract":
            a, b = max(a, b), min(a, b)
        result = a + b if kind == "add" else a - b
        prompt = (f"Ember mixes {fmt_fraction(a)} L and {fmt_fraction(b)} L of potion. How many liters in all?"
                  if kind == "add" else
                  f"Ember has {fmt_fraction(a)} L of potion and uses {fmt_fraction(b)} L. How many liters remain?")
        symbol = "+" if kind == "add" else "−"
        data = q(prompt, fmt_mixed(result),
                 f"{fmt_fraction(a)} {symbol} {fmt_fraction(b)} = {fmt_mixed(result)} liters.",
                 "Use equivalent fractions with a common denominator.",
                 [fmt_mixed(result + Fraction(i, 24)) for i in range(1, 5)])
    data["structure"] = kind
    return data


def _g5_fraction_multiply_word(rng: random.Random) -> QuestionData:
    kind = rng.choice(("fraction_of_mixed", "mixed_batches"))
    d1, d2 = rng.choice(((2, 3), (3, 4), (4, 5), (5, 8)))
    factor = Fraction(rng.randint(1, d1 - 1), d1)
    amount = rng.randint(1, 3) + Fraction(rng.randint(1, d2 - 1), d2)
    if kind == "fraction_of_mixed":
        prompt = f"Ember uses {fmt_fraction(factor)} of a {fmt_mixed(amount)} m ribbon. How many meters are used?"
    else:
        factor += rng.randint(1, 2)
        prompt = f"One batch needs {fmt_mixed(amount)} cups. How many cups for {fmt_mixed(factor)} batches?"
    result = factor * amount
    data = q(prompt, fmt_mixed(result),
             f"{fmt_mixed(factor)} × {fmt_mixed(amount)} = {fmt_mixed(result)}.",
             "Multiply the number of groups by the amount in each group.",
             [fmt_mixed(result + Fraction(i, 24)) for i in range(1, 5)])
    data["structure"] = kind
    return data


def _g5_fraction_as_division(rng: random.Random) -> QuestionData:
    people = rng.choice((2, 3, 4, 5, 6, 8))
    pies = rng.choice([p for p in range(1, 13) if p % people])
    answer = fmt_mixed(Fraction(pies, people))
    lo = pies // people
    return q(f"{people} knights share {pies} {'pie' if pies == 1 else 'pies'} equally. How much pie does each knight get?", answer,
             f"{pies} ÷ {people} = {pies}/{people}" + ("" if answer == f"{pies}/{people}" else f" = {answer}") + ".",
             "A fraction is a division: top ÷ bottom.",
             [fmt_mixed(Fraction(people, pies)), f"1/{people}", f"{lo + 1}", f"1/{pies}", fmt_mixed(Fraction(pies, people + 1))])


def _g5_fraction_division(rng: random.Random) -> QuestionData:
    d=rng.choice((2,3,4,5,6,8))
    n=1
    whole=rng.randint(2,6)
    value=Fraction(n,d)
    if rng.random()<0.5:
        answer=fmt_fraction(value/whole)
        return q(f"Share {n}/{d} potion equally among {whole} dragons. How much each?",answer,
                 f"{n}/{d} ÷ {whole} = {answer}.", "Multiply by 1 divided by the whole number.",
                 [fmt_fraction(Fraction(n*whole,d)),fmt_fraction(Fraction(n,d+whole)),fmt_fraction(Fraction(n+1,d*whole)),fmt_fraction(Fraction(n*whole+1,d*whole))])
    answer=whole*d
    return q(f"Ember has {whole} vials of potion. Each spell uses 1/{d} of a vial. How many spells?",answer,
             f"{whole} ÷ 1/{d} = {whole} × {d} = {answer}.", "Divide by a unit fraction by multiplying by its denominator.",
             [whole+d,whole*d+d,whole*d-d,whole*d//d if whole*d>d else whole+d])


def _g5_multiply_fraction(rng: random.Random) -> QuestionData:
    d1,d2=rng.choice((2,3,4,5,6,8)),rng.choice((2,3,4,5,6,8))
    n1,n2=rng.randint(1,d1-1),rng.randint(1,d2-1)
    total=Fraction(n1*n2,d1*d2)
    answer=fmt_mixed(total)
    return q(f"Ember multiplies {n1}/{d1} × {n2}/{d2}. What is the product?",answer,
             f"Multiply numerators and denominators: {n1*n2}/{d1*d2} = {answer}.", "Multiply across, then simplify.",
             [fmt_fraction(Fraction(1,2)),fmt_fraction(Fraction(1,3)),fmt_fraction(Fraction(1,5)),fmt_fraction(Fraction(3,4))])


def _g5_scaling(rng: random.Random) -> FixedQuestionData:
    if rng.random() < 0.5:
        d = rng.randint(2, 6)
        n = rng.randint(1, d-1)
        return pick(f"A tower's height is scaled by {n}/{d}. What happens to its height?", "smaller",
                    ["larger", "same size", "cannot tell"], "A scale factor less than 1 makes a positive length smaller.",
                    "Compare the factor with 1.")
    n = rng.randint(2, 5)
    return pick(f"A tower's height is scaled by {n}. What happens to its height?", "larger",
                ["smaller", "same size", "cannot tell"], "A scale factor greater than 1 makes a positive length larger.",
                "Compare the factor with 1.")


def _g5_line_plot(rng: random.Random) -> QuestionData:
    fractions = (Fraction(1, 8), Fraction(1, 4), Fraction(1, 2), Fraction(3, 4), Fraction(1))
    values = [rng.choice(fractions) for _ in range(rng.randint(5, 9))]
    total = sum(values, Fraction())
    answer = fmt_mixed(total)
    return q("The plot shows scroll lengths in inches. What is their total length?", answer,
             f"Adding all {len(values)} lengths gives {answer} inches.", "Add the lengths shown by all the dots.",
             [fmt_mixed(total + Fraction(1, 8)), fmt_mixed(total - Fraction(1, 8)),
              fmt_mixed(total + Fraction(1, 4)), fmt_mixed(total - Fraction(1, 4))],
             ("dotplot", 0, 1, Fraction(1, 8), values))


def _g5_convert(rng: random.Random) -> QuestionData:
    km=rng.randint(2,9)
    answer=km*1000
    return q(f"Ember travels {km} km to the tower. How many meters?",fmt_int(answer),
             f"1 km = 1000 m, so {km} km = {fmt_int(answer)} m.", "Multiply kilometers by 1000.",
             [fmt_int(km*100),fmt_int(km*10),fmt_int(answer+1000),fmt_int(answer-1000)])


def _g5_volume(rng: random.Random) -> QuestionData:
    l,w,h=rng.randint(2,8),rng.randint(2,8),rng.randint(2,8)
    volume, base = l*w*h, l*w
    kind = rng.choice(("dimensions", "base_area", "missing_height"))
    if kind == "dimensions":
        data = q(f"A potion chest is {l} × {w} × {h} cubes. What is its volume?", volume,
                 f"Volume = {l} × {w} × {h} = {volume} cubic units.", "Multiply length, width, and height.",
                 [l+w+h, base, volume+base, 2*(base+w*h+l*h)], ("box",l,w,h))
    elif kind == "base_area":
        data = q(f"A prism's base area is {base} square units and its height is {h} units. What is its volume?",
                 volume, f"Base area × height = {base} × {h} = {volume} cubic units.",
                 "Multiply the base area by the height.", [base+h, base, volume+base, volume-h])
    else:
        data = q(f"A prism has volume {volume} cubic units and base area {base} square units. What is its height?",
                 h, f"Height = volume ÷ base area = {volume} ÷ {base} = {h} units.",
                 "Divide volume by base area.", [h+1, h-1, h+2, base])
    data["structure"] = kind
    return data


def _g5_unit_cube(rng: random.Random) -> QuestionData:
    unit = rng.choice(("cm", "in", "ft", "unit"))
    data = q(f"Each edge of this cube is 1 {unit} long. What is its volume in cubic {unit}?", 1,
             f"A cube with edges 1 {unit} long has volume 1 cubic {unit}.",
             "One unit cube measures one cubic unit.", [2, 3, 4],
             ("solid", "cube", f"each edge: 1 {unit}"))
    data["count_quantity"] = 1
    return data


def _g5_count_cubes(rng: random.Random) -> QuestionData:
    rows, columns, layers = rng.randint(1, 3), rng.randint(2, 4), rng.randint(1, 3)
    unit = rng.choice(("cubic cm", "cubic in", "cubic ft", "toy-block units"))
    answer = rows * columns * layers
    data = q(f"Each square shows one unit cube in a layer. No gaps or overlaps. What is the volume in {unit}?",
             answer, f"Count all the cubes in the layers: {answer} {unit}.",
             "Count the squares in every layer; each represents one cube.",
             [answer + 1, max(0, answer - 1), answer + 2, rows * columns],
             ("cube_layers", rows, columns, layers))
    data["count_quantity"] = answer
    return data


def _g5_additive_volume(rng: random.Random) -> QuestionData:
    l1,w1,h1=rng.randint(2,5),rng.randint(2,5),rng.randint(2,5)
    l2,w2,h2=rng.randint(2,5),rng.randint(2,5),rng.randint(2,5)
    answer=l1*w1*h1+l2*w2*h2
    return q(f"Two prism boxes measure {l1} × {w1} × {h1} and {l2} × {w2} × {h2} units. What is their combined volume?",fmt_int(answer),
             f"({l1}×{w1}×{h1}) + ({l2}×{w2}×{h2}) = {fmt_int(answer)}.", "Find each volume, then add.",
             [fmt_int(l1*w1*h1),fmt_int(l2*w2*h2),fmt_int(answer+l1),fmt_int(answer-l1)],
             ())


def _g5_shape_hierarchy(rng: random.Random) -> FixedQuestionData:
    return pick("All squares are also which shape?", "rectangles",
                ["triangles", "pentagons", "circles"],
                "Every square has four right angles, so it is a rectangle.", "Think about the square's angles.")


def _g5_classify_hierarchy(rng: random.Random) -> FixedQuestionData:
    prompt, answer, others, explanation = rng.choice((
        ("A square belongs to which two groups?", "rectangles and rhombuses",
         ("triangles and rectangles", "rhombuses and circles", "triangles and circles"),
         "A square has four right angles and four equal sides."),
        ("Which group includes every rectangle?", "parallelograms",
         ("triangles", "pentagons", "circles"), "Rectangles have two pairs of parallel sides."),
        ("Which group includes every rhombus?", "parallelograms",
         ("triangles", "pentagons", "circles"), "Rhombuses have two pairs of parallel sides."),
        ("A four-sided figure with four right angles belongs to which group?", "rectangles",
         ("triangles", "pentagons", "circles"), "A rectangle has four right angles."),
        ("A parallelogram with four equal sides belongs to which group?", "rhombuses",
         ("triangles", "pentagons", "circles"), "A rhombus is a parallelogram with four equal sides."),
    ))
    return pick(prompt, answer, others, explanation, "Use the properties shared by each group.")


SKILLS = (
    Skill("Evaluate Expressions", "5.OA.A.1", _g5_expression),
    Skill("Interpret Expressions", "5.OA.A.2", _g5_write_expression),
    Skill("Number Patterns", "5.OA.B.3", _g5_patterns),
    Skill("Decimal Place Shifts", "5.NBT.A.1", _g5_decimal_shifts),
    Skill("Place Value Decimals", "5.NBT.A.3", _g5_place_decimals),
    Skill("Decimal Expanded Form", "5.NBT.A.3a", _g5_decimal_expanded),
    Skill("Powers and Exponents", "5.NBT.A.2", _g5_powers),
    Skill("Round Decimal Numbers", "5.NBT.A.4", _g5_read_round_decimals),
    Skill("Compare Decimal Numbers", "5.NBT.A.3", _g5_compare_decimals),
    Skill("Multiply Multi-Digit", "5.NBT.B.5", _g5_multiply_multi),
    Skill("Divide Multi-Digit", "5.NBT.B.6", _g5_divide_multi),
    Skill("Decimal Operations", "5.NBT.B.7", _g5_decimal_ops),
    Skill("Add Unlike Fractions", "5.NF.A.1", _g5_add_unlike),
    Skill("Fraction Word Problems", "5.NF.A.2", _g5_fraction_word),
    Skill("Fractions as Division", "5.NF.B.3", _g5_fraction_as_division),
    Skill("Multiply Fractions", "5.NF.B.4", _g5_multiply_fraction),
    Skill("Fraction Scaling", "5.NF.B.5", _g5_scaling),
    Skill("Fraction Multiply Stories", "5.NF.B.6", _g5_fraction_multiply_word),
    Skill("Divide Fractions and Wholes", "5.NF.B.7", _g5_fraction_division),
    Skill("Fraction Line Plot", "5.MD.B.2", _g5_line_plot),
    Skill("Convert Measurement Units", "5.MD.A.1", _g5_convert),
    Skill("Unit Cubes", "5.MD.C.3a", _g5_unit_cube),
    Skill("Count Unit Cubes", "5.MD.C.4", _g5_count_cubes),
    Skill("Volume Prism Formula", "5.MD.C.5", _g5_volume),
    Skill("Additive Volume", "5.MD.C.5c", _g5_additive_volume),
    Skill("Plot Ordered Pairs", "5.G.A.1", _g5_coordinate),
    Skill("Coordinate Stories", "5.G.A.2", _g5_coordinate_context),
    Skill("Shape Hierarchy", "5.G.B.3", _g5_shape_hierarchy),
    Skill("Classify Shape Groups", "5.G.B.4", _g5_classify_hierarchy),
)



