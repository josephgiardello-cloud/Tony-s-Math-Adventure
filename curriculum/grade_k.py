from .core import Skill, q, pick, near
from .core import FixedQuestionData, QuestionData
import random


def _count_by_tens(rng: random.Random) -> QuestionData:
    n = rng.randrange(10, 100, 10)
    answer = n + 10
    return q(f"Dot counts by tens: {n-10}, {n}, ... What comes next?", answer,
             f"After {n} comes {answer}.", "Count ten more.", [n, n-10, n+1])


def _count_forward(rng: random.Random) -> QuestionData:
    n = rng.randint(3, 98)
    return q(f"Dot counts {n-2}, {n-1}, {n}, ... What comes next?", n+1,
             f"After {n} comes {n+1}.", "Count on one more.", [n, n-1, n+2])


def _count_objects(rng: random.Random) -> QuestionData:
    n = rng.randint(1, 10)
    item = rng.choice(("egg", "berry", "leaf"))
    label = {"egg": "eggs", "berry": "berries", "leaf": "leaves"}[item]
    return q(f"How many {label} does Dot have?", n,
             f"Count them: Dot has {n}.", "Point and count once for each.", near(n, rng), ("count", item, n))


def count_objects_question(rng: random.Random, difficulty: int, representation: str) -> QuestionData:
    if type(difficulty) is not int or difficulty not in (1, 2, 3):
        raise ValueError("counting difficulty must be 1-3")
    if representation not in ("objects", "tenframes"):
        raise ValueError("unsupported counting representation")
    lower, upper = ((0, 6), (7, 12), (13, 20))[difficulty - 1]
    total = rng.randint(lower, upper)
    if representation == "objects":
        visual = ("count", "egg", total)
        prompt = "How many eggs are in Dot's collection?"
    else:
        visual = ("tenframe", total)
        prompt = "How many dots are in Dot's ten frames?"
    choices = [value for value in (total - 1, total + 1, total - 2, total + 2, total - 3, total + 3)
               if 0 <= value <= 20]
    data = q(prompt, total, f"There are {total} in the collection.",
             "Point to each one once as you count. An empty collection has zero.", choices, visual)
    data["representation"] = representation
    data["structure"] = "count_set"
    data["count_quantity"] = total
    return data


def _count_out(rng: random.Random) -> QuestionData:
    n = rng.randint(1, 20)
    return q("Dot gathers eggs for a nest. How many eggs are there?", n,
             f"Counting each egg once gives {n}.", "Touch each egg as you count.", near(n, rng), ("count", "egg", n))


def _more_one(rng: random.Random) -> QuestionData:
    n = rng.randint(1, 9)
    return q(f"Dot has {n} volcano {'rock' if n == 1 else 'rocks'}. Which number is one more?", n + 1,
             f"One more than {n} is {n + 1}.", "Count forward once.", [n, n - 1, n + 2])


def _compare_groups(rng: random.Random) -> FixedQuestionData:
    a, b = rng.sample(range(1, 11), 2)
    answer = "left nest" if a > b else "right nest"
    other = "right nest" if a > b else "left nest"
    return pick("Which nest has more eggs?", answer, [other, "same number", "both empty"],
                f"The {answer} has {max(a,b)} eggs; the other has {min(a,b)}.",
                "Count the eggs in each nest.", ("compare", "egg", a, b))


def compare_groups_question(rng: random.Random, difficulty: int, representation: str) -> FixedQuestionData:
    if type(difficulty) is not int or difficulty not in (1, 2, 3):
        raise ValueError("group comparison difficulty must be 1-3")
    if representation not in ("pictures", "numbers"):
        raise ValueError("unsupported group comparison representation")
    limit = 5 if difficulty == 1 else 10
    if difficulty == 3 and rng.randrange(3) == 0:
        a = b = rng.randint(0, limit)
    else:
        a, b = rng.sample(range(0 if difficulty == 3 else 1, limit + 1), 2)
    direction = "more" if difficulty == 1 else rng.choice(("more", "fewer"))
    if a == b:
        answer = "same number"
    elif (a > b) == (direction == "more"):
        answer = "left group"
    else:
        answer = "right group"
    others = [choice for choice in ("left group", "right group", "same number", "cannot tell") if choice != answer]
    prompt = (f"Which group has {direction} eggs? Choose same number if the groups are equal."
              if representation == "pictures" else
              f"The left group has {a} eggs and the right group has {b} eggs. Which has {direction}? Choose same number if equal.")
    data = pick(prompt, answer, others,
                f"The left group has {a}; the right has {b}. The answer is {answer}.",
                "Count each group or pair one egg from each group. Compare the totals.",
                ("compare", "egg", a, b) if representation == "pictures" else ())
    data["representation"] = representation
    data["structure"] = f"{direction}_{'equal' if a == b else 'unequal'}"
    data["comparison"] = (a, b)
    if a != b:
        opposite = "right group" if answer == "left group" else "left group"
        data["misconceptions"] = {opposite: "comparison_direction"}
    return data


def _compare_numbers(rng: random.Random) -> FixedQuestionData:
    a, b = rng.sample(range(0, 11), 2)
    answer = str(max(a, b))
    return pick(f"Dot sees {a} and {b}. Which number is bigger?", answer,
                [str(min(a, b)), "same number", "neither"],
                f"{answer} is bigger than {min(a,b)}.", "Count to both numbers.")


def _add_within_ten(rng: random.Random) -> QuestionData:
    a = rng.randint(1, 6); b = rng.randint(1, 10 - a)
    total = a + b
    return q(f"Dot finds {a} {'berry' if a == 1 else 'berries'}, then {b} more. How many?", total,
             f"{a} + {b} = {total}.", "Count up from the first group.", near(total, rng), ("add", "berry", a, b))


def _subtract_within_ten(rng: random.Random) -> QuestionData:
    a = rng.randint(3, 10); b = rng.randint(1, a - 1)
    left = a - b
    return q(f"There are {a} leaves. Dot munches {b}. How many are left?", left,
             f"{a} − {b} = {left}.", "Cover up the eaten leaves.", near(left, rng), ("take", "leaf", a, b))


def _decompose(rng: random.Random) -> QuestionData:
    total = rng.randint(3, 10)
    a = rng.randint(1, total - 1)
    b = total - a
    return q(f"How many eggs make {total}: {a} plus what number?", b,
             f"{a} + {b} = {total}.", "Count up from a.", [a, total, abs(a - b)])


def decompose_question(rng: random.Random, difficulty: int, representation: str) -> QuestionData:
    if type(difficulty) is not int or difficulty not in (1, 2, 3):
        raise ValueError("decomposition difficulty must be 1-3")
    if representation not in ("pictures", "equations"):
        raise ValueError("unsupported decomposition representation")
    total = rng.randint(2, 6) if difficulty == 1 else rng.randint(6, 10) if difficulty == 2 else rng.randint(2, 10)
    known = rng.randint(1, total - 1) if difficulty == 1 else rng.randint(0, total)
    missing = total - known
    missing_first = difficulty == 3 and bool(rng.randrange(2))
    equation = f"? + {known} = {total}" if missing_first else f"{known} + ? = {total}"
    prompt = (f"Dot has {total} eggs. {known} are in one basket. How many are in the other?"
              if representation == "pictures" else f"Find the missing part: {equation}")
    visual = ("count", "egg", total) if representation == "pictures" else ()
    data = q(prompt, missing, f"{known} and {missing} make {total}.",
             "The two parts together must make the whole. Count on from the known part.",
             [known, total, (missing + 1) % 11, (missing + 2) % 11, (missing + 3) % 11], visual)
    data["representation"] = representation
    data["structure"] = ("missing_part" if representation == "pictures" else
                         "missing_first" if missing_first else "missing_second")
    data["part_whole"] = (known, missing)
    data["misconceptions"] = {str(value): "part_whole_confusion"
                              for value in (known, total) if value != missing}
    return data


def _unknown_addend(rng: random.Random) -> QuestionData:
    a = rng.randint(1, 9); b = 10 - a
    data = q(f"Dot has {a} {'egg' if a == 1 else 'eggs'} and wants 10 eggs for a nest. How many more?", b,
             f"{a} + {b} = 10.", "Count on until you reach ten.", [a, 10, abs(a-b)])
    data["structure"] = "ten_complement"
    return data


def _make_ten(rng: random.Random) -> QuestionData:
    a = rng.randint(1, 9); b = 10 - a
    return q(f"Dot has {a} {'berry' if a == 1 else 'berries'}. How many more make 10?", b,
             f"{a} + {b} = 10.", "Build a ten frame.", [10 - b, a, 10], ("tenframe", a))


def _fluency_five(rng: random.Random) -> QuestionData:
    total = rng.randint(0, 5); part = rng.randint(0, total)
    if rng.random() < 0.5:
        other = total-part
        return q(f"Dot's quick count: {part} + {other} = ?", total,
                 f"{part} + {other} = {total}.", "Count the two parts.", rng.sample([n for n in range(6) if n != total], 3))
    result = total-part
    return q(f"Dot's quick count: {total} − {part} = ?", result,
             f"{total} − {part} = {result}.", "Count back or think of adding.", rng.sample([n for n in range(6) if n != result], 3))


def _teen_ten(rng: random.Random) -> QuestionData:
    ones = rng.randint(1, 9); total = 10 + ones
    return q(f"Dot sees 1 ten and {ones} {'one' if ones == 1 else 'ones'}. What number?", total,
             f"10 + {ones} = {total}.", "Ten plus the ones.", [ones, 20 + ones, 10 - ones if ones else 1], ("blocks", 1, ones))


def _length(rng: random.Random) -> FixedQuestionData:
    l1, l2 = rng.sample(range(2, 9), 2)
    answer = "first" if l1 > l2 else "second" if l2 > l1 else "both"
    if answer == "both":
        others = ["first", "second", "neither"]
    elif answer == "first":
        others = ["second", "both", "neither"]
    else:
        others = ["first", "both", "neither"]
    return pick("Which leaf line is longer?", answer, others,
                f"The {answer} leaf line is longer." if answer != "both" else "The two leaf lines are the same length.",
                "Line up the left ends.", ("lengths", (("first", l1), ("second", l2))))


def _heavy(rng: random.Random) -> FixedQuestionData:
    heavy, light = rng.choice((("rock", "leaf"), ("egg", "berry"), ("rock", "egg")))
    return pick("Dot balances an object. Which side is heavier?", heavy,
                [light, "both", "neither"], f"The {heavy} is heavier than the {light}.",
                "The lower side is heavier.", ("balance", heavy, light))


def _sort(rng: random.Random) -> QuestionData:
    labels = ("berries", "leaves", "rocks")
    values = tuple(rng.randint(1, 8) for _ in labels)
    i = rng.randrange(3); answer = values[i]
    return q(f"Dot sorted her finds. How many {labels[i]}?", answer,
             f"The {labels[i]} row has {answer}.", "Count the pictures in that row.",
             near(answer, rng, (1, 2, 3)), ("pictograph", labels, values, "star"))


def _shape_name(rng: random.Random) -> FixedQuestionData:
    shape = rng.choice(("circle", "triangle", "square", "rectangle", "hexagon"))
    others = [s for s in ("circle", "triangle", "square", "rectangle", "hexagon")
              if s != shape and not (shape == "square" and s == "rectangle")][:3]
    return pick("Dot found a 2-D shape. What is its name?", shape, others,
                f"This shape is a {shape}.", "Count its sides and corners.", ("shape", shape))


def _position(rng: random.Random) -> FixedQuestionData:
    clue, answer, choices = rng.choice((
        ("higher than", "above", ["below", "beside", "inside"]),
        ("lower than", "below", ["above", "beside", "inside"]),
        ("next to", "beside", ["above", "below", "inside"]),
    ))
    return pick(f"Dot's nest is {clue} her. Where is it?", answer, choices,
                f"{clue.capitalize()} means {answer}.", "Picture the nest and Dot.")


def _flat_solid(rng: random.Random) -> FixedQuestionData:
    shape = rng.choice(("circle", "triangle", "square", "rectangle", "hexagon",
                        "cube", "sphere", "cone", "cylinder"))
    solid = shape in ("cube", "sphere", "cone", "cylinder")
    answer = "solid" if solid else "flat"
    other = "flat" if solid else "solid"
    description = "3-D solid" if solid else "2-D flat shape"
    return pick(f"Dot sees a {shape}. Is it flat or solid?", answer,
                [other, "both", "neither"], f"A {shape} is a {description}.",
                "A solid has depth; a flat shape has two dimensions.",
                ("solid" if solid else "shape", shape))


def _sides_corners(rng: random.Random) -> QuestionData:
    shape = rng.choice(("triangle", "square", "rectangle", "hexagon"))
    sides = {"triangle": 3, "square": 4, "rectangle": 4, "hexagon": 6}[shape]
    return q(f"How many sides does this {shape} have?", sides,
             f"A {shape} has {sides} sides.", "Trace and count each side.", [sides - 1, sides + 1, sides + 2], ("shape", shape))


def _compose_shapes(rng: random.Random) -> FixedQuestionData:
    return pick("Dot joins two matching right triangles with equal short sides along their longest sides. What can they make?",
                "square", ["circle", "cube", "hexagon"],
                "Two matching right triangles with equal short sides can make a square.",
                "Put the longest sides together.")


SKILLS = (
    Skill("Count by Tens", "K.CC.A.1", _count_by_tens),
    Skill("Count Forward", "K.CC.A.2", _count_forward),
    Skill("Count Objects", "K.CC.B.4", _count_objects),
    Skill("Count Out Objects", "K.CC.B.5", _count_out),
    Skill("One More", "K.CC.B.4", _more_one),
    Skill("Compare Groups", "K.CC.C.6", _compare_groups),
    Skill("Compare Numbers", "K.CC.C.7", _compare_numbers),
    Skill("Add Within 10", "K.OA.A.1", _add_within_ten),
    Skill("Subtract Within 10", "K.OA.A.2", _subtract_within_ten),
    Skill("Decompose Numbers", "K.OA.A.3", _decompose),
    Skill("Unknown Addend", "K.OA.A.4", _unknown_addend),
    Skill("Make a Ten", "K.OA.A.4", _make_ten),
    Skill("Fluency Within 5", "K.OA.A.5", _fluency_five),
    Skill("Tens and Ones", "K.NBT.A.1", _teen_ten),
    Skill("Compare Lengths", "K.MD.A.2", _length),
    Skill("Heavy or Light", "K.MD.A.2", _heavy),
    Skill("Sort and Count", "K.MD.B.3", _sort),
    Skill("Name Shapes", "K.G.A.2", _shape_name),
    Skill("Shape Positions", "K.G.A.1", _position),
    Skill("Flat or Solid", "K.G.A.3", _flat_solid),
    Skill("Sides and Corners", "K.G.B.4", _sides_corners),
    Skill("Compose Shapes", "K.G.B.6", _compose_shapes),
)








