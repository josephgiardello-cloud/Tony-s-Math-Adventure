from .core import Skill, q, pick, near, fmt_money
from .core import FixedQuestionData, QuestionData
import random


def _one_step_word(rng: random.Random) -> QuestionData:
    a = rng.randint(20, 70); b = rng.randint(10, min(30, a-10, 100-a))
    if rng.choice((True, False)):
        answer = a+b
        return q(f"Rosie delivers {a} letters, then {b} more. How many in all?", answer,
                 f"{a} + {b} = {answer}.", "Add tens first.", [answer-10, answer+10, answer-1])
    answer = a-b
    return q(f"Rosie has {a} packages. She delivers {b}. How many remain?", answer,
             f"{a} − {b} = {answer}.", "Subtract tens and ones.", [answer+10, answer-10, answer+1])


def one_step_question(rng: random.Random, difficulty: int, representation: str) -> QuestionData:
    if type(difficulty) is not int or difficulty not in (1, 2, 3):
        raise ValueError("word problem difficulty must be 1-3")
    if representation not in ("stories", "equations"):
        raise ValueError("unsupported word problem representation")
    a = rng.randint(2, 10) if difficulty == 1 else rng.randint(10, 70)
    b = rng.randint(1, min(10 if difficulty == 1 else 30, (20 if difficulty == 1 else 100) - a))
    total = a + b
    if difficulty == 3:
        variant = rng.randrange(7)
        structures = ("join_start", "join_change", "take_start", "take_change",
                      "compare_difference", "compare_larger", "compare_smaller")
        equations = (f"? + {b} = {total}", f"{a} + ? = {total}",
                     f"? - {b} = {a}", f"{total} - ? = {a}",
                     f"{a} + ? = {total}", f"{a} + {b} = ?", f"? + {b} = {total}")
        stories = (f"Rosie had some letters. She got {b} more and now has {total}. How many did she start with?",
                   f"Rosie had {a} letters. She got more and now has {total}. How many did she get?",
                   f"Rosie had some letters. She delivered {b} and has {a} left. How many did she start with?",
                   f"Rosie had {total} letters. She delivered some and has {a} left. How many did she deliver?",
                   f"Rosie delivered {total} letters. Sam delivered {a}. How many more did Rosie deliver?",
                   f"Sam delivered {a} letters. Rosie delivered {b} more than Sam. How many did Rosie deliver?",
                   f"Rosie delivered {total} letters, {b} more than Sam. How many did Sam deliver?")
        answers = (a, b, total, b, b, total, a)
    else:
        variant = rng.randrange(2)
        structures = ("join_result", "take_result")
        equations = (f"{a} + {b} = ?", f"{total} - {b} = ?")
        stories = (f"Rosie had {a} letters and got {b} more. How many letters does she have now?",
                   f"Rosie had {total} letters and delivered {b}. How many letters are left?")
        answers = (total, a)
    answer = answers[variant]
    prompt = stories[variant] if representation == "stories" else f"Find the missing amount: {equations[variant]}"
    hint = ("The smaller amount plus the difference equals the larger amount."
            if structures[variant].startswith("compare_") else
            "Identify the start, the change and the result. Use addition or subtraction to check.")
    data = q(prompt, answer, f"{a} and {b} make {total}. The missing amount is {answer}.",
             hint,
             [a, b, total, abs(a - b), (answer + 1) % 101, (answer + 2) % 101, (answer + 3) % 101])
    data["representation"] = representation
    data["structure"] = structures[variant]
    data["part_whole"] = (a, b)
    return data


def _two_step_word(rng: random.Random) -> QuestionData:
    a, b, c = rng.randint(15, 40), rng.randint(10, 30), rng.randint(5, 20)
    answer = a + b - c
    return q(f"Rosie has {a} bags, gets {b}, then uses {c}. How many left?", answer,
             f"{a} + {b} = {a+b}; then {a+b} − {c} = {answer}.", "Do one step at a time.", [a+b+c, answer+10, abs(answer-10)])


def two_step_question(rng: random.Random, difficulty: int, representation: str) -> QuestionData:
    if type(difficulty) is not int or difficulty not in (1, 2, 3):
        raise ValueError("two-step problem difficulty must be 1-3")
    if representation not in ("stories", "equations"):
        raise ValueError("unsupported two-step problem representation")
    limit, maximum_change = (20, 5) if difficulty == 1 else (100, 20)
    start = rng.randint(5, 10) if difficulty == 1 else rng.randint(20, 60)
    changes: list[int] = []
    current = start
    for _ in range(2):
        directions = ([1] if current < limit else []) + ([-1] if current > 0 else [])
        direction = rng.choice(directions)
        room = limit - current if direction == 1 else current
        change = direction * rng.randint(1, min(maximum_change, room))
        changes.append(change)
        current += change
    first, second = changes
    middle, end = start + first, current
    unknown_start = difficulty == 3 and bool(rng.randrange(2))
    answer = start if unknown_start else end
    def signs(value: int) -> str:
        return f"{'+' if value > 0 else '-'} {abs(value)}"

    equation = f"{'?' if unknown_start else start} {signs(first)} {signs(second)} = {end if unknown_start else '?'}"
    def action(value: int) -> str:
        amount = abs(value)
        return f"{amount} {'package is' if amount == 1 else 'packages are'} {'loaded' if value > 0 else 'delivered'}"

    opening = "some packages" if unknown_start else f"{start} packages"
    ending = f" There are now {end} packages. How many were aboard at first?" if unknown_start else " How many packages are aboard now?"
    story = f"Rosie's train starts with {opening}. Then {action(first)}, and {action(second)}.{ending}"
    prompt = story if representation == "stories" else f"Find the missing amount: {equation}"
    hint = ("Undo the last change, then undo the first change." if unknown_start
            else "Find the amount after the first change, then apply the second change.")
    explanation = (f"{start} {signs(first)} = {middle}; {middle} {signs(second)} = {end}. "
                   + (f"The starting amount was {start}." if unknown_start else f"The final amount is {end}."))
    distractors = [middle, end if unknown_start else start]
    distractors.extend(candidate for delta in (1, -1, 2, -2, 3, -3)
                       if 0 <= (candidate := answer + delta) <= limit)
    data = q(prompt, answer, explanation, hint, distractors)
    data["representation"] = representation
    data["structure"] = f"{'start' if unknown_start else 'end'}-{'join' if first > 0 else 'take'}-{'join' if second > 0 else 'take'}"
    data["two_step_fact"] = (start, first, second)
    return data


def _fluency_twenty(rng: random.Random) -> QuestionData:
    a = rng.randint(7, 12); b = rng.randint(2, 20-a)
    if rng.choice((True, False)):
        answer = a+b
        return q(f"Rosie's fast stop: {a} + {b} = ?", answer,
                 f"{a} + {b} = {answer}.", "Make a ten.", near(answer, rng))
    total = rng.randint(11, 20); part = rng.randint(2, 9); answer = total-part
    return q(f"Rosie's fast stop: {total} − {part} = ?", answer,
             f"{total} − {part} = {answer}.", "Think of a missing addend.", near(answer, rng))


def _odd_even(rng: random.Random) -> FixedQuestionData:
    n = rng.randint(1, 20)
    answer = "even" if n % 2 == 0 else "odd"
    others = ["odd" if answer == "even" else "even", "both", "neither"]
    pairs = n // 2
    reason = "none is left over" if answer == "even" else "one is left without a partner"
    return pick(f"Rosie has {n} {'apple' if n == 1 else 'apples'}. Is {n} odd or even?", answer, others,
                f"{n} makes {pairs} {'pair' if pairs == 1 else 'pairs'}; {reason}, so it is {answer}.",
                "Imagine putting the apples into pairs. Is one left over?", ("count", "apple", n))


def _arrays(rng: random.Random) -> QuestionData:
    rows = rng.randint(2, 5); cols = rng.randint(2, 5); answer = rows*cols
    addition = " + ".join([str(cols)]*rows)
    return q(f"Rosie sees {rows} rows of apples, with {cols} in each row. How many apples?", answer,
             f"{addition} = {answer}.", "Add one row at a time.",
             [rows+cols, answer+cols, answer-cols], ("array", rows, cols, "apple"))


def array_question(rng: random.Random, difficulty: int, representation: str) -> QuestionData:
    if type(difficulty) is not int or difficulty not in (1, 2, 3):
        raise ValueError("array difficulty must be 1-3")
    if representation not in ("arrays", "stories"):
        raise ValueError("unsupported array representation")
    rows = rng.randint(1 if difficulty == 1 else 2, 3 if difficulty == 1 else 5)
    columns = rng.randint(1 if difficulty == 1 else 2, 4 if difficulty == 1 else 5)
    missing = difficulty == 3 and bool(rng.randrange(2))
    return array_question_for_dimensions(rows, columns, representation, missing)


def array_question_for_dimensions(rows: int, columns: int, representation: str, missing: bool = False) -> QuestionData:
    if type(rows) is not int or type(columns) is not int or not (1 <= rows <= 5 and 1 <= columns <= 5):
        raise ValueError("array dimensions must be whole numbers from 1 to 5")
    if representation not in ("arrays", "stories") or type(missing) is not bool:
        raise ValueError("unsupported array question")
    total = rows * columns
    if missing:
        prompt = f"Rosie has {total} apples in {rows} equal rows. How many apples are in each row?"
        answer = columns
        structure = "missing_row_size"
    else:
        prompt = f"Rosie has {rows} rows of {columns} apples. How many apples are there in all?"
        answer = total
        structure = "total"
    visual = ("array", rows, columns, "apple") if representation == "arrays" else ()
    if visual:
        prompt += " The picture shows the rows."
    addition = " + ".join([str(columns)] * rows)
    data = q(prompt, answer, f"{addition} = {total}. Each row has {columns} apples.",
             "Count the rows and the apples in one row. Add the same number for every row.",
             [rows + columns, answer + 1, max(0, answer - 1), answer + 2], visual)
    data["representation"] = representation
    data["structure"] = structure
    data["multiplicative_fact"] = (rows, columns)
    if not missing and rows + columns != answer:
        data["misconceptions"] = {str(rows + columns): "array_add_dimensions"}
    return data


def _place_three(rng: random.Random) -> QuestionData:
    h, t, o = rng.randint(1, 9), rng.randint(0, 9), rng.randint(0, 9)
    n = 100*h + 10*t + o
    place = rng.choice(("hundreds", "tens", "ones"))
    digit = h if place == "hundreds" else t if place == "tens" else o
    value = h*100 if place == "hundreds" else t*10 if place == "tens" else o
    return q(f"In {n}, what is the value of the digit in the {place} place?", value,
             f"The digit {digit} in {place} means {value}.", "Name the place, then multiply.", [digit, digit*10, digit*100 if place != "hundreds" else digit*10])


def _skip_count(rng: random.Random) -> QuestionData:
    step = rng.choice((5, 10, 100)); start = rng.randint(1, 5 if step == 100 else 9) * step
    seq = [start, start+step, start+2*step, start+3*step]
    answer = seq[-1] + step
    return q(f"Count: {seq[0]}, {seq[1]}, {seq[2]}, {seq[3]}, ... What comes next?", answer,
             f"Count by {step}s: {seq[-1]} + {step} = {answer}.", f"Each number grows by {step}.", [seq[-1]+1, seq[-1]+step-1, seq[-1]+step+1])


def _expanded_form(rng: random.Random) -> QuestionData:
    h, t, o = rng.randint(1, 9), rng.randint(0, 9), rng.randint(0, 9)
    n = h*100 + t*10 + o
    answer = str(n)
    return q(f"What number is {h*100} + {t*10} + {o}?", int(answer),
             f"{h*100} + {t*10} + {o} = {n}.", "Add the hundreds, tens, and ones.", [h*100+t+o, h+t*10+o, h*100+t*10])


def _compare_three(rng: random.Random) -> FixedQuestionData:
    a, b = rng.randint(100, 999), rng.randint(100, 999)
    symbol = ">" if a > b else "<" if a < b else "="
    answer = f"{a} {symbol} {b}"
    others = [f"{a} {s} {b}" for s in ("<", ">", "=") if s != symbol]
    others.append(f"{a} < 0")
    return pick("Which comparison is true for Rosie's numbers?", answer, others,
                f"{a} {symbol} {b}.", "Compare hundreds, then tens, then ones.")


def compare_three_question(rng: random.Random, difficulty: int, representation: str) -> FixedQuestionData:
    if type(difficulty) is not int or difficulty not in (1, 2, 3):
        raise ValueError("three-digit comparison difficulty must be 1-3")
    if representation not in ("numbers", "bundles"):
        raise ValueError("unsupported three-digit comparison representation")
    first_hundred = rng.randint(1, 9)
    if difficulty == 1:
        second_hundred = rng.choice([n for n in range(1, 10) if n != first_hundred])
        a = 100 * first_hundred + rng.randrange(100)
        b = 100 * second_hundred + rng.randrange(100)
        structure = "hundreds"
    elif difficulty == 2:
        first_ten, second_ten = rng.sample(range(10), 2)
        a = 100 * first_hundred + 10 * first_ten + rng.randrange(10)
        b = 100 * first_hundred + 10 * second_ten + rng.randrange(10)
        structure = "tens"
    else:
        tens = rng.randrange(10)
        first_one = rng.randrange(10)
        second_one = first_one if rng.randrange(3) == 0 else rng.choice(
            [n for n in range(10) if n != first_one])
        a = 100 * first_hundred + 10 * tens + first_one
        b = 100 * first_hundred + 10 * tens + second_one
        structure = "equal" if a == b else "ones"
    symbol = ">" if a > b else "<" if a < b else "="
    def units(number: int) -> str:
        hundreds, tens, ones = number // 100, number // 10 % 10, number % 10
        return (f"{hundreds} {'hundred' if hundreds == 1 else 'hundreds'}, "
                f"{tens} {'ten' if tens == 1 else 'tens'}, "
                f"{ones} {'one' if ones == 1 else 'ones'}")

    prompt = (f"Rosie compares {a} and {b}. Which symbol fits {a} __ {b}?"
              if representation == "numbers" else
              f"First: {units(a)}. Second: {units(b)}. Which symbol fits first __ second?")
    hint = "Compare hundreds, then tens and ones when earlier places match."
    explanation = (f"{a} {symbol} {b}. " +
                   ("All three places match." if a == b else
                    f"The {structure} place is the first that differs."))
    data = pick(prompt, symbol, [choice for choice in ("<", ">", "=", "cannot tell") if choice != symbol],
                explanation, hint)
    data["representation"] = representation
    data["structure"] = structure
    data["comparison"] = (a, b)
    if a != b:
        data["misconceptions"] = {"<" if symbol == ">" else ">": "comparison_symbol_direction"}
    return data


def _add_hundred(rng: random.Random) -> QuestionData:
    a = rng.randint(100, 800); b = rng.randint(10, 80)
    answer = a+b
    return q(f"A bakery made {a} buns, then {b} more. How many?", answer,
             f"{a} + {b} = {answer}.", "Add tens and ones.", [answer-10, answer+10, answer-1])


def _add_subtract_thousand(rng: random.Random) -> QuestionData:
    subtract = rng.choice((True, False))
    a = rng.randint(200, 999) if subtract else rng.randint(100, 900)
    b = rng.randint(100, a if subtract else 1000 - a)
    answer = a - b if subtract else a + b
    regroup = (a % 10 < b % 10 or a % 100 < b % 100) if subtract else (
        a % 10 + b % 10 >= 10 or a % 100 + b % 100 >= 100)
    operation = "subtract" if subtract else "add"
    sign = "-" if subtract else "+"
    candidates = [answer + offset for offset in (-100, -10, -1, 1, 10, 100)
                  if 0 <= answer + offset <= 1000]
    data = q(f"Rosie checks the bakery's supplies: {a} {sign} {b} = ?", answer,
             f"{a} {sign} {b} = {answer}.",
             "Use hundreds, tens, and ones; trade between places when needed.", candidates)
    data["structure"] = f"{operation}_{'regroup' if regroup else 'no_regroup'}"
    return data


def _add_within_100(rng: random.Random) -> QuestionData:
    a = rng.randint(35, 75); b = rng.randint(15, 40)
    while a+b > 100: b -= 1
    answer = a+b
    return q(f"Rosie carries {a} boxes and {b} more. How many in all?", answer,
             f"{a} + {b} = {answer}.", "Use place value.", [answer-10, answer+10, answer-1])


def _subtract_within_100(rng: random.Random) -> QuestionData:
    a = rng.randint(55, 99); b = rng.randint(12, 45)
    answer = a-b
    wrong = abs((a//10-b//10)*10)+abs(a%10-b%10)
    return q(f"The bus has {a} seats. {b} riders are aboard. How many empty?", answer,
             f"{a} − {b} = {answer}.", "Trade a ten if needed.", [wrong, answer+10, answer-1])


def _add_four(rng: random.Random) -> QuestionData:
    nums = [rng.randint(10, 30) for _ in range(4)]
    while sum(nums) > 100: nums = [rng.randint(10, 30) for _ in range(4)]
    answer = sum(nums)
    return q(f"Four shops get {nums[0]}, {nums[1]}, {nums[2]}, and {nums[3]} letters. How many letters in all?", answer,
             f"The total is {answer}. Add tens, then ones.", "Group two pairs first.", [answer-10, answer+10, answer-1])


def _ten_hundred_more(rng: random.Random) -> QuestionData:
    n = rng.randint(100, 900)
    kind = rng.choice((10, 100)); direction = rng.choice(("more", "less"))
    answer = n+kind if direction=="more" else n-kind
    sign = "+" if direction == "more" else "−"
    explanation = f"{n} {sign} {kind} = {answer}."
    if kind == 10 and n // 100 != answer // 100:
        explanation += (" Ten tens make one hundred." if direction == "more"
                        else " Trade one hundred for ten tens.")
    hint = ("Think of one ten. Trade between one hundred and ten tens when needed."
            if kind == 10 else "Think of one hundred. The tens and ones stay the same.")
    return q(f"The town bus number is {n}. What is {kind} {direction}?", answer,
             explanation, hint, [n-1, n+1, n+(kind if direction=="less" else -kind)])


def _measure_length(rng: random.Random) -> QuestionData:
    unit = rng.choice(("in", "cm")); length = rng.randint(3, 12)
    unit_name = "inches" if unit == "in" else "centimeters"
    return q(f"Rosie measures a ribbon. How long is it in {unit_name}?", length,
             f"The ribbon ends at {length} {unit}.", "Read where the ribbon ends on the ruler.",
             [length-1, length+1, length+2], ("ruler", length, unit))


def _compare_unit_sizes(rng: random.Random) -> QuestionData | FixedQuestionData:
    unit = rng.choice((2, 3))
    count = rng.randint(2, 12 // unit)
    length = unit * count
    visual = ("ruler", length, "cm")
    if rng.choice((True, False)):
        data = q(f"A ribbon is {length} cm long. Blocks are each {unit} cm long. "
                 "How many blocks fit end to end?", count,
                 f"{count} blocks of {unit} cm cover {length} cm.",
                 f"Count by {unit}s along the ruler, without gaps or overlaps.",
                 [count + 1, count - 1, count + 2], visual)
        data["structure"] = "unit_count"
    else:
        data = pick(f"A ribbon spans {length} one-cm units or {count} {unit}-cm units. "
                    "Which unit gives more units for the same length?",
                    "one-cm units", [f"{unit}-cm units", "same number", "cannot tell"],
                    f"The smaller one-cm units give {length} units; the larger units give {count}.",
                    "Smaller units cover less length, so more are needed.", visual)
        data["structure"] = "compare_unit_counts"
    return data


def _estimate_length(rng: random.Random) -> FixedQuestionData:
    return pick("Rosie measures a town bus. Which unit is best for its length?", "meters",
                ["centimeters", "kilometers", "seconds"],
                "A bus is several meters long, so meters are a sensible unit.",
                "A bus is much longer than a ruler, but much shorter than a road.")


def _compare_lengths(rng: random.Random) -> QuestionData:
    a, b = rng.sample(range(20, 81), 2)
    answer = abs(a-b)
    return q(f"Two paths are {a} cm and {b} cm. How much longer is the longer path?", answer,
             f"{max(a,b)} − {min(a,b)} = {answer} cm.", "Subtract the shorter length from the longer one.",
             [a+b, answer+10, answer+1])


def _length_word(rng: random.Random) -> QuestionData:
    start = rng.randint(10, 40); change = rng.randint(5, 25)
    kind = rng.choice(("grows", "shrinks"));
    if kind == "shrinks": change = min(change, start - 1)
    answer = start+change if kind=="grows" else start-change
    while answer < 0: change -= 1
    return q(f"A plant is {start} cm, then {kind} by {change} cm. What length now?", answer,
             f"{start} {'+' if kind == 'grows' else '−'} {change} = {answer} cm.", "Add for growth; subtract for shrinking.", [answer+10, abs(answer-10), answer-1])


def _number_line(rng: random.Random) -> QuestionData:
    start = rng.randint(10, 40); move = rng.randint(5, 20)
    direction = rng.choice(("right", "left"));
    if direction == "left": move = min(move, start - 1)
    answer = start+move if direction=="right" else start-move
    while answer < 0: move -= 1; answer=start-move
    wrong_way = start-move if direction=="right" else start+move
    distractors = [d for d in (wrong_way, answer+10, answer-1) if d >= 0]
    return q(f"On the number line, start at {start}. Move {move} steps {direction}. Where?", answer,
             f"Moving {direction} takes you to {answer}.", "Right means add; left means subtract.", distractors, ("numberline", min(start, answer), max(start, answer), move, answer, True))


def _clock(rng: random.Random) -> FixedQuestionData:
    hour = rng.randint(1, 12); minute = rng.choice((0,5,10,15,20,25,30,35,40,45,50,55))
    time = f"{hour}:{minute:02d}"
    candidates = [f"{hour}:00", f"{hour}:{(minute+5)%60:02d}", f"{hour}:{(minute+10)%60:02d}", f"{hour+1 if hour<12 else 1}:00"]
    others = []
    for candidate in candidates:
        if candidate != time and candidate not in others:
            others.append(candidate)
        if len(others) == 3:
            break
    return pick("What time does Rosie's town clock show?", time, others,
                f"The clock shows {time}.", "Read the hour and count 5-minute marks.", ("clock", hour, minute))


def _money(rng: random.Random) -> FixedQuestionData:
    quarters, dimes = rng.randint(0, 3), rng.randint(0, 4)
    nickels, pennies = rng.randint(0, 3), rng.randint(0, 9)
    if quarters+dimes+nickels+pennies == 0:
        pennies = 1
    cents = quarters*25+dimes*10+nickels*5+pennies
    format_choice = fmt_money if cents >= 90 else lambda n: f"{n}¢"
    answer = format_choice(cents)
    wrong = [format_choice(n) for n in (cents+5, cents+10, cents+1)]
    return pick("How much money is in Rosie's coin collection?", answer, wrong,
                f"The coins add up to {answer}.", "Count quarters, dimes, nickels, then pennies.",
                ("coins", quarters, dimes, nickels, pennies))


def _money_word(rng: random.Random) -> FixedQuestionData:
    a = rng.randint(25, 95); b = rng.randint(10, 60); total = a+b
    format_choice = fmt_money if total >= 90 else lambda n: f"{n}¢"
    answer = format_choice(total)
    wrong = [format_choice(n) for n in (total-10, total+10, total+1)]
    return pick(f"A bus ride costs {a}¢. A snack costs {b}¢. How much in all?", answer, wrong,
                f"{a}¢ + {b}¢ = {answer}.", "Add the cents.")


def _line_plot(rng: random.Random) -> QuestionData:
    values = [rng.randint(2, 5) for _ in range(6)]
    longest = max(values); count = values.count(longest)
    return q("How many ribbons have the longest length on the line plot?", count,
             f"The longest mark, {longest} cm, has {count} X {'mark' if count == 1 else 'marks'}.", "Count marks above the longest number.",
             near(count, rng, (1, 2, 3)), ("dotplot", 1, 6, 1, values))


def _bar_graph(rng: random.Random) -> FixedQuestionData:
    labels = ("buses", "bikes", "cars", "walk")
    values = tuple(rng.sample(range(1, 10), 4))
    answer = labels[values.index(max(values))]
    return pick("Which way has the most town riders?", answer,
                [label for label in labels if label != answer],
                f"The {answer} bar reaches {max(values)}, the most.", "Find the tallest bar.",
                ("bars", labels, values))


def _shape_attributes(rng: random.Random) -> QuestionData:
    name=rng.choice(("cube","cylinder","cone","rectangular prism")); faces={"cube":6,"cylinder":2,"cone":1,"rectangular prism":6}[name]
    return q(f"How many flat faces does this {name} have?", faces,
             f"A {name} has {faces} flat faces.", "Count each flat side.", [faces-1,faces+1,faces+2], ("solid", name))


def _partition_rectangle(rng: random.Random) -> QuestionData:
    rows = rng.randint(2, 5); cols = rng.randint(2, 5); answer = rows*cols
    addition = " + ".join([str(cols)]*rows)
    return q(f"A package label has {rows} rows and {cols} columns of squares. How many squares?", answer,
             f"{addition} = {answer} squares.", "Count one row at a time.",
             [rows+cols, answer+cols, answer-cols], ("rect", cols, rows))


def _partition_words(rng: random.Random) -> FixedQuestionData:
    parts = rng.choice((2, 3, 4))
    names = {2: "one half", 3: "one third", 4: "one fourth"}
    answer = names[parts]
    return pick(f"A town poster has {parts} equal parts. What is one part called?", answer,
                [name for n, name in names.items() if n != parts] + ["one whole"],
                f"One of {parts} equal parts is {answer}.", "Equal pieces are the same size.",
                ("parts", "rectangle", parts, 1))


SKILLS = (
    Skill("One-Step Word Problems", "2.OA.A.1", _one_step_word),
    Skill("Two-Step Word Problems", "2.OA.A.1", _two_step_word),
    Skill("Add and Subtract 20", "2.OA.B.2", _fluency_twenty),
    Skill("Odd and Even", "2.OA.C.3", _odd_even),
    Skill("Arrays as Addition", "2.OA.C.4", _arrays),
    Skill("Place Value to 1000", "2.NBT.A.1", _place_three),
    Skill("Skip Count and 100", "2.NBT.A.2", _skip_count),
    Skill("Expanded Form", "2.NBT.A.3", _expanded_form),
    Skill("Compare Three-Digit", "2.NBT.A.4", _compare_three),
    Skill("Add Hundreds", "2.NBT.B.7", _add_hundred),
    Skill("Add and Subtract to 1000", "2.NBT.B.7", _add_subtract_thousand),
    Skill("Add Within 100", "2.NBT.B.5", _add_within_100),
    Skill("Subtract Within 100", "2.NBT.B.5", _subtract_within_100),
    Skill("Add Four Two-Digit", "2.NBT.B.6", _add_four),
    Skill("Ten or Hundred Change", "2.NBT.B.8", _ten_hundred_more),
    Skill("Measure in Units", "2.MD.A.1", _measure_length),
    Skill("Compare Unit Sizes", "2.MD.A.2", _compare_unit_sizes),
    Skill("Estimate Length", "2.MD.A.3", _estimate_length),
    Skill("Compare Lengths", "2.MD.A.4", _compare_lengths),
    Skill("Length Word Problems", "2.MD.B.5", _length_word),
    Skill("Number Line Problems", "2.MD.B.6", _number_line),
    Skill("Time to Five Minutes", "2.MD.C.7", _clock),
    Skill("Money Word Problems", "2.MD.C.8", _money_word),
    Skill("Count Coins", "2.MD.C.8", _money),
    Skill("Read a Line Plot", "2.MD.D.9", _line_plot),
    Skill("Read Bar Graph", "2.MD.D.10", _bar_graph),
    Skill("Shape Attributes", "2.G.A.1", _shape_attributes),
    Skill("Partition a Rectangle", "2.G.A.2", _partition_rectangle),
    Skill("Partition in Words", "2.G.A.3", _partition_words),
)








