from .core import Skill, q, pick, near, ordinal
from .core import FixedQuestionData, QuestionData
from itertools import permutations
import random


def _word_add(rng: random.Random) -> QuestionData:
    a = rng.randint(3, 10); b = rng.randint(2, 20-a)
    return q(f"Leo sees {a} flowers, then finds {b} more. How many in all?", a+b,
             f"{a} + {b} = {a+b}.", "Count on from the first group.", near(a+b, rng), ("add", "flower", a, b))


def _word_sub(rng: random.Random) -> QuestionData:
    a = rng.randint(11, 20); b = rng.randint(2, a - 1)
    left = a - b
    return q(f"{a} flamingos are dancing. {b} fly away. How many stay?", left,
             f"{a} − {b} = {left}.", "Count back or think of an add fact.", near(left, rng))


def _three_addends(rng: random.Random) -> QuestionData:
    a, b, c = rng.randint(2, 6), rng.randint(2, 6), rng.randint(2, 6)
    total = a+b+c
    return q(f"Leo counts {a} zebras, {b} giraffes, and {c} lions. How many?", total,
             f"{a} + {b} = {a+b}; then {a+b} + {c} = {total}.", "Add two groups first.", near(total, rng))


def _equation_prop(rng: random.Random) -> QuestionData:
    a, b = rng.randint(2, 9), rng.randint(2, 9)
    kind = rng.choice(("turn", "group", "associative"))
    if kind == "turn":
        answer = a + b
        return q(f"Leo knows {b} + {a}. What is it?", answer,
                 f"Addition can switch order: {b} + {a} = {answer}.", "The same parts make the same total.", near(answer, rng))
    if kind == "group":
        c = rng.randint(1, min(5, 20-a-b))
        total = a + b + c
        return q(f"Leo adds ({a} + {b}) + {c}. What is the total?", total,
                 f"{a} + {b} = {a+b}, then + {c} = {total}.", "Add in a friendly pair.", near(total, rng))
    c = rng.randint(1, min(5, 20-a-b))
    return q(f"Leo adds {a} + ({b} + {c}). What is the total?", a + b + c,
             f"Add {b} + {c} first, then add {a}: {a+b+c}.", "Make a ten if you can.", near(a+b+c, rng))


def _unknown_addend(rng: random.Random) -> QuestionData:
    total = rng.randint(10, 20); a = rng.randint(1, total - 1)
    b = total - a
    return q(f"Leo has {a} {'animal' if a == 1 else 'animals'}. How many more make {total}?", b,
             f"{a} + {b} = {total}.", "Count up from a.", near(b, rng))


def _sub_as_add(rng: random.Random) -> QuestionData:
    a = rng.randint(11, 20); b = rng.randint(2, 9)
    answer = a - b
    return q(f"Leo solves {a} − {b}. What missing number works: {b} + ? = {a}?", answer,
             f"{b} + {answer} = {a}, so {a} − {b} = {answer}.", "Count up from the smaller number.", near(answer, rng))


def _count_on(rng: random.Random) -> QuestionData:
    a = rng.randint(8, 15); b = rng.randint(2, 5)
    answer = a + b
    return q(f"Leo starts at {a} and counts on {b}. What number?", answer,
             f"Count {b} on from {a}: {answer}.", "Use a number line.", [a, answer - 1, answer + 10])


def _fluency_twenty(rng: random.Random) -> QuestionData:
    a = rng.randint(6, 12); b = rng.randint(2, 8)
    if rng.random() < 0.5:
        answer = a + b
        if answer > 20: answer = 20
        return q(f"Leo's speed check: {a} + {b} = ?", answer,
                 f"{a} + {b} = {answer}.", "Make a ten first.", near(answer, rng))
    total = rng.randint(11, 20); c = rng.randint(2, 9)
    answer = total - c
    return q(f"Leo's speed check: {total} − {c} = ?", answer,
             f"{total} − {c} = {answer}.", "Think of the missing addend.", near(answer, rng))


def _equal_sign(rng: random.Random) -> FixedQuestionData:
    a, b = rng.randint(2, 9), rng.randint(2, 9)
    total = a+b
    answer = f"{a} + {b} = {total}"
    others = [f"{a} + {b} = {total+d}" for d in (-1, 1, 2)]
    return pick("Leo checks equations. Which one is true?", answer, others,
                f"{a} + {b} = {total}; both sides have the same value.",
                "Add the left side, then compare it with the right side.")


def equal_sign_question(rng: random.Random, difficulty: int, representation: str) -> FixedQuestionData:
    if type(difficulty) is not int or difficulty not in (1, 2, 3):
        raise ValueError("equality difficulty must be 1-3")
    if representation not in ("equations", "stories"):
        raise ValueError("unsupported equality representation")
    a, b = rng.randint(1, 8), rng.randint(1, 8)
    total = a + b
    if difficulty < 3:
        c, d = total + rng.choice((-1, 0, 1)), 0
    else:
        c = rng.randint(1, total - 1)
        d = total - c + rng.choice((-1, 0, 1))
    left, right = total, c + d
    correct = ("same value on both sides" if left == right else
               "left side is greater" if left > right else "right side is greater")
    choices = ("same value on both sides", "left side is greater", "right side is greater", "cannot tell")
    if representation == "equations":
        equation = (f"{a} + {b} = {c}" if difficulty == 1 else
                    f"{c} = {a} + {b}" if difficulty == 2 else f"{a} + {b} = {c} + {d}")
        if difficulty == 2:
            left, right = right, left
            correct = ("same value on both sides" if left == right else
                       "left side is greater" if left > right else "right side is greater")
        prompt = f"Check {equation}. How do the two sides compare?"
    else:
        if difficulty == 2:
            left, right = right, left
            correct = ("same value on both sides" if left == right else
                       "left side is greater" if left > right else "right side is greater")
            prompt = f"Left basket: {c} shells. Right basket: {a} shells and {b} shells. Compare."
        elif difficulty == 1:
            prompt = f"Left basket: {a} shells and {b} shells. Right basket: {c} shells. Compare."
        else:
            prompt = f"Left basket: {a} and {b} shells. Right basket: {c} and {d} shells. Compare."
    data = pick(prompt, correct, [choice for choice in choices if choice != correct],
                f"The left side is {left}; the right side is {right}. {correct.capitalize()}.",
                "Find the value of each side. Equal means the same value.")
    data["representation"] = representation
    data["structure"] = ("result_right", "result_left", "two_expressions")[difficulty - 1]
    data["balance_fact"] = (a, b, c, d)
    return data


def _unknown_position(rng: random.Random) -> QuestionData:
    a, b = rng.randint(3, 12), rng.randint(2, 8)
    total = a+b
    patterns = (
        (f"{a} + ? = {total}", b),
        (f"? + {b} = {total}", a),
        (f"{a} + {b} = ?", total),
        (f"{a} = ? − {b}", total),
        (f"? − {b} = {a}", total),
        (f"{total} − ? = {a}", b),
        (f"{total} − {b} = ?", a),
    )
    equation, answer = rng.choice(patterns)
    return q(f"Leo checks {equation}. What number is missing?", answer,
             f"{a} + {b} = {total} and {total} − {b} = {a}.",
             "Use the related addition and subtraction facts.", near(answer, rng))


def _to_one_twenty(rng: random.Random) -> QuestionData:
    n = rng.randint(10, 118)
    answer = n + 1
    return q(f"Leo counts to {n}. What is next?", answer,
             f"After {n} comes {answer}.", "Count one more.", [n - 1, 120, n - 10])


def _tens_ones(rng: random.Random) -> QuestionData:
    tens = rng.randint(1, 9); ones = rng.randint(0, 9)
    value = tens*10 + ones
    t_word = "ten" if tens == 1 else "tens"
    o_word = "one" if ones == 1 else "ones"
    return q(f"Leo stacks {tens} {t_word} and {ones} {o_word}. What number?", value,
             f"{tens} {t_word} and {ones} {o_word} make {value}.", "Count tens first.",
             [ones*10+tens, value+10, value-1], ("blocks", tens, ones))


def _compare_two_digit(rng: random.Random) -> FixedQuestionData:
    a, b = rng.randint(10, 99), rng.randint(10, 99)
    symbol = ">" if a > b else "<" if a < b else "="
    answer = f"{a} {symbol} {b}"
    others = [f"{a} {s} {b}" for s in ("<", ">", "=") if s != symbol]
    others.append(f"{a} < 0")
    return pick("Which comparison is true for Leo's numbers?", answer, others,
                f"{a} {symbol} {b}.", "Compare tens first, then ones.")


def _add_within_hundred(rng: random.Random) -> QuestionData:
    if rng.choice((True, False)):
        a = rng.randint(10, 99)
        b = rng.randint(0, min(9, 100 - a))
    else:
        a = rng.randint(10, 90)
        b = 10 * rng.randint(1, (100 - a) // 10)
    answer = a + b
    data = q(f"Leo has {a} blocks and adds {b}. How many in all? The picture shows the starting number.", answer,
             f"{a} + {b} = {answer}.",
             "Combine the ones. If they make ten, trade ten ones for one ten.",
             [answer - 1, answer - 10, answer + 1 if answer < 100 else answer - 2],
             ("blocks", a // 10, a % 10))
    data["structure"] = "add_one_digit" if b < 10 else "add_tens"
    return data


def _ten_more_less(rng: random.Random) -> QuestionData:
    n = rng.randint(20, 99)
    kind = rng.choice(("more", "less"))
    answer = n + 10 if kind == "more" else n - 10
    return q(f"Leo has {n}. What is 10 {kind}?", answer,
             f"10 {kind} than {n} is {answer}.", "Only the tens digit changes.", [n - 1, n + 1, n + (10 if kind == "less" else -10)])


def _subtract_tens(rng: random.Random) -> QuestionData:
    a = rng.randint(1, 9) * 10; b = rng.randint(1, a // 10) * 10
    answer = a - b
    return q(f"Leo has {a} safari sticks. He takes away {b}. How many left?", answer,
             f"{a} − {b} = {answer}.", "Subtract the tens digits.", [answer + 10, max(0, answer - 10), 90])


def _length_units(rng: random.Random) -> QuestionData:
    length = rng.randint(2, 8)
    return q("Leo measures a stick. How many centimeters long is it?", length,
             f"The stick reaches {length} on the ruler.", "Count the equal spaces from zero.",
             [length-1, length+1, length+2], ("ruler", length, "cm"))


def _order_lengths(rng: random.Random) -> FixedQuestionData:
    labels = ("A", "B", "C")
    if rng.choice((True, False)):
        lengths = rng.sample(range(2, 10), 3)
        order = tuple(sorted(labels, key=lambda label: lengths[labels.index(label)]))
        answer = ", ".join(order)
        others = [", ".join(candidate) for candidate in permutations(labels) if candidate != order]
        rng.shuffle(others)
        return pick("Put the three tracks in order from shortest to longest.", answer, others[:3],
                    f"Shortest to longest: {answer}.", "Compare all three track lengths.",
                    ("lengths", tuple(zip(labels, lengths))))
    shorter, middle, longer = rng.sample(labels, 3)
    return pick(f"Track {shorter} is shorter than {middle}. {middle} is shorter than {longer}. "
                f"Without comparing {shorter} and {longer} directly, which is shorter?",
                shorter, [longer, "same length", "cannot tell"],
                f"{shorter} is shorter than {middle}, which is shorter than {longer}.",
                "Use the middle track to compare the other two.")


def _clock(rng: random.Random) -> QuestionData:
    hour = rng.randint(1, 12); minute = rng.choice((0, 30))
    time = f"{hour}:{minute:02d}"
    position = "12" if minute == 0 else "6"
    return q("Leo looks at the safari clock. What time is shown?", time,
             f"The hour hand is near {hour}; the minute hand points to {position}: {time}.",
             "Read the hour, then the minute hand.",
             [f"{hour}:15", f"{hour+1 if hour < 12 else 1}:00", f"{hour}:45"], ("clock", hour, minute))


def _data(rng: random.Random) -> QuestionData:
    values = (rng.randint(0, 8), rng.randint(0, 8), rng.randint(0, 8))
    labels = ("zebras", "giraffes", "lions")
    kind = rng.randrange(3)
    if kind == 0:
        index = rng.randrange(3)
        answer = values[index]
        prompt = f"How many {labels[index]} are at the watering hole?"
        explanation = f"The {labels[index]} bar has {answer}."
        hint = "Match the label to its bar."
    elif kind == 1:
        answer = sum(values)
        prompt = "How many animals are at the watering hole in all?"
        explanation = f"{values[0]} + {values[1]} + {values[2]} = {answer} animals."
        hint = "Add the counts in all three categories."
    else:
        first, second = rng.sample(range(3), 2)
        if values[first] < values[second]:
            first, second = second, first
        answer = values[first] - values[second]
        prompt = f"How many more {labels[first]} than {labels[second]} are at the watering hole?"
        explanation = f"{values[first]} - {values[second]} = {answer}."
        hint = "Subtract the smaller category count from the larger count."
    return q(prompt, answer, explanation, hint,
             [answer + 1, answer + 2, max(0, answer - 1), answer + 3], ("bars", labels, values))


def _defining_shape(rng: random.Random) -> FixedQuestionData:
    shape = rng.choice(("triangle", "square", "rectangle", "circle"))
    side_count = {"triangle": 3, "square": 4, "rectangle": 4, "circle": 0}[shape]
    answer = "corners and sides" if shape != "circle" else "round edge"
    return pick(f"Which defining attribute describes a {shape}?", answer,
                ["pink color", "size only", "being above"], f"A {shape} is described by its shape attributes.",
                "Look at sides or a round edge.", ("shape", shape))


def _halves_fourths(rng: random.Random) -> FixedQuestionData:
    kind = rng.randrange(3)
    if kind == 2:
        return pick("Two same-size melons are cut into equal shares: one into halves, one into fourths. "
                    "Which shares are smaller?", "fourths",
                    ["halves", "the same size", "cannot tell"],
                    "Four equal shares of the same whole are smaller than two equal shares.",
                    "Compare equal shares of wholes that are the same size.")
    parts = rng.choice((2, 4))
    shape = rng.choice(("circle", "rectangle"))
    name = "half" if parts == 2 else rng.choice(("fourth", "quarter"))
    if kind == 0:
        answer = "halves" if parts == 2 else f"{name}s"
        prompt = f"A {shape} is split into {parts} equal shares. What are the shares called?"
        others = ["thirds", "wholes", "fourths"] if parts == 2 else ["halves", "thirds", "wholes"]
        explanation = f"{parts} equal shares are called {answer}."
    else:
        answer = f"one {name}"
        prompt = f"A {shape} is split into {parts} equal shares. What is one share called?"
        others = ["one third", "one whole", "one fourth"] if parts == 2 else ["one half", "one third", "one whole"]
        explanation = f"One of {parts} equal shares is {answer} of the whole."
    return pick(prompt, answer, others, explanation, "Equal shares have the same size.",
                ("parts", shape, parts, 1))


def _compose_shapes(rng: random.Random) -> FixedQuestionData:
    return pick("Leo joins two rectangles side by side. What shape can it make?", "larger rectangle",
                ["circle", "triangle", "cube"], "Two rectangles can make a larger rectangle.",
                "Put the straight sides together.")


SKILLS = (
    Skill("Word Problems Add", "1.OA.A.1", _word_add),
    Skill("Word Problems Subtract", "1.OA.A.1", _word_sub),
    Skill("Three Addends", "1.OA.A.2", _three_addends),
    Skill("Properties of Addition", "1.OA.B.3", _equation_prop),
    Skill("Unknown Addend", "1.OA.B.4", _unknown_addend),
    Skill("Subtract with Addition", "1.OA.B.4", _sub_as_add),
    Skill("Count On", "1.OA.C.5", _count_on),
    Skill("Add and Subtract 20", "1.OA.C.6", _fluency_twenty),
    Skill("True or False Equations", "1.OA.D.7", _equal_sign),
    Skill("Unknown in Equations", "1.OA.D.8", _unknown_position),
    Skill("Count to 120", "1.NBT.A.1", _to_one_twenty),
    Skill("Tens and Ones", "1.NBT.B.2", _tens_ones),
    Skill("Compare Two-Digit", "1.NBT.B.3", _compare_two_digit),
    Skill("Add Within 100", "1.NBT.C.4", _add_within_hundred),
    Skill("Ten More or Less", "1.NBT.C.5", _ten_more_less),
    Skill("Subtract Tens", "1.NBT.C.6", _subtract_tens),
    Skill("Measure with Units", "1.MD.A.2", _length_units),
    Skill("Order by Length", "1.MD.A.1", _order_lengths),
    Skill("Time to Half Hour", "1.MD.B.3", _clock),
    Skill("Read Picture Data", "1.MD.C.4", _data),
    Skill("Shape Attributes", "1.G.A.1", _defining_shape),
    Skill("Halves and Fourths", "1.G.A.3", _halves_fourths),
    Skill("Compose Shapes", "1.G.A.2", _compose_shapes),
)






