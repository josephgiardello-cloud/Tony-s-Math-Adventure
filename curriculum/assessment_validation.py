"""Independent arithmetic/property checks, separate from answer generation."""
from __future__ import annotations

from fractions import Fraction
import math
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .assessments import Assessment


def validate(problem: Assessment) -> None:
    task, p, family = problem.task, problem.parameters, problem.family
    if family in ("group_story", "group_unknown"):
        a, b, variant = p
        valid = (problem.lesson_id == ("3.OA.A.3" if family == "group_story" else "3.OA.A.4")
                 and problem.stage in ("independent", "application", "retention")
                 and 1 <= a <= 10 and 1 <= b <= 10 and 0 <= variant < 6)
        if task.kind == "entry":
            valid = (valid and not task.one_to_one and task.decomposition_total is None
                     and not task.row_equation and not task.answer_denominators
                     and not task.answer_formats and not task.answer_multiples)
        if family == "group_story" and problem.stage == "independent":
            match = re.fullmatch(r"Build an array with (\d+) rows and (\d+) counters in each row\.", task.prompt)
            valid = (valid and match is not None and tuple(map(int, match.groups())) == (a, b)
                     and task.kind == "tiles" and task.rows == a and task.columns == b
                     and task.counts == (a * b,) and task.layout == "rectangle"
                     and not task.dynamic_grid and not task.row_counts and not task.column_counts
                     and not task.vertical_split and not task.blue_tens_rows)
        elif problem.stage == "application" or family == "group_story":
            kind = (variant + (1 if problem.stage == "retention" else 0)) % 3
            patterns = (
                r"Tony packs (\d+) bags with (\d+) shells in each bag\. How many shells altogether\?",
                r"A (\d+) cm ribbon is cut into (\d+) equal pieces\. How many centimeters in each piece\?",
                r"Tony plants (\d+) seeds with (\d+) seeds in each row\. How many equal rows\?",
            )
            match = re.fullmatch(patterns[kind], task.prompt)
            expected_givens = ((a, b), (a * b, a), (a * b, b))[kind]
            expected_label = ("shells", "centimeters", "rows")[kind]
            expected_answer = (a * b, b, a)[kind]
            valid = (valid and match is not None and tuple(map(int, match.groups())) == expected_givens
                     and task.kind == "entry" and task.labels == (expected_label,)
                     and len(task.answers) == 1 and Fraction(task.answers[0]) == expected_answer)
        else:
            match = re.fullmatch(r"Complete (\?|\d+) ([*/]) (\?|\d+) = (\?|\d+)\.", task.prompt)
            kind = (variant + (3 if problem.stage == "retention" else 0)) % 6
            if match and task.kind == "entry" and task.labels == ("missing number",) and len(task.answers) == 1:
                left, operation, right, result = match.groups()
                parts = (left, right, result)
                expected_slot = (0, 1, 2, 0, 1, 2)[kind]
                valid = (valid and parts.count("?") == 1 and parts[expected_slot] == "?"
                         and operation == ("*" if kind < 3 else "/"))
                if valid:
                    values = tuple(Fraction(task.answers[0]) if item == "?" else Fraction(item) for item in parts)
                    expected = (Fraction(a), Fraction(b), Fraction(a*b)) if operation == "*" else (
                        Fraction(a*b), Fraction(a), Fraction(b))
                    valid = values == expected and (values[0] * values[1] == values[2] if operation == "*"
                                                    else values[1] != 0 and values[0] / values[1] == values[2])
            else:
                valid = False
        if not valid:
            raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
        return
    if family == "fraction_compare":
        a, b, c, d = p
        expected = "<" if a*d < c*b else ">" if a*d > c*b else "="
        if task.kind != "entry" or task.answers != (expected,):
            raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
        return
    if family == "row_array":
        rows, columns = p
        row_word = "row" if rows == 1 else "rows"
        if problem.stage == "independent":
            valid = (task.prompt == "Use the array to write an addition equation with one addend for each row."
                     and task.show_array)
        elif problem.stage == "application":
            match = re.fullmatch(r"Tony plants (\d+) (row|rows) with (\d+) seeds in each row\. Write an addition equation with one addend for each row\.", task.prompt)
            valid = (match is not None and (int(match[1]), match[2], int(match[3])) == (rows, row_word, columns)
                     and not task.show_array)
        else:
            match = re.fullmatch(r"A shelf has (\d+) books arranged in (\d+) equal (row|rows)\. Write an addition equation with one addend for each row\.", task.prompt)
            valid = (problem.stage == "retention" and match is not None
                     and (int(match[1]), int(match[2]), match[3]) == (rows*columns, rows, row_word)
                     and not task.show_array)
        equation = re.fullmatch(r"\s*(\d+(?:\s*\+\s*\d+)*)\s*=\s*(\d+)\s*", task.answers[0]) if len(task.answers) == 1 else None
        addends = tuple(map(int, re.findall(r"\d+", equation[1]))) if equation else ()
        valid = (valid and task.kind == "entry" and 1 <= rows <= 5 and 1 <= columns <= 5
                 and task.row_equation == p and task.labels == ("row equation",)
                 and not task.answer_formats and equation is not None
                 and addends == (columns,) * rows and int(equation[2]) == sum(addends))
        if not valid:
            raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
        return
    answers = tuple(Fraction(value) for value in task.answers)
    valid = False
    if family == "count":
        valid = task.kind == "sequence" and task.sequence == tuple(p[0]+i for i in range(6))
    elif family == "number_line_move":
        start, distance, direction = p
        end = start + distance if direction == 0 else start - distance
        if problem.stage == "retention":
            valid = task.kind == "entry" and answers == (Fraction(abs(end - start)),)
        else:
            valid = (task.kind == "number_line" and task.minimum == 0 and task.maximum == 100
                     and task.denominator == 1 and len(task.values) == 2
                     and set(task.values) == {Fraction(start), Fraction(end)})
    elif family == "teen":
        n, = p
        if problem.stage == "independent":
            match = re.fullmatch(r"Build (\d+) counters\. Paint one full BLUE row for ten and the extra ones GOLD\.", task.prompt)
            valid = (11 <= n <= 19 and match is not None and int(match[1]) == n and task.kind == "tiles"
                     and task.columns == 10 and task.rows == 2 and task.counts == (10, n-10)
                     and task.blue_tens_rows and task.layout == "rectangle" and not task.dynamic_grid
                     and not task.vertical_split and not task.row_counts and not task.column_counts)
        elif problem.stage == "application":
            match = re.fullmatch(r"Tony has (\d+) shells\. He packs 10 in a box\. How many shells are outside the box\?", task.prompt)
            valid = (11 <= n <= 19 and match is not None and int(match[1]) == n and task.kind == "entry"
                     and task.labels == ("shells outside",) and answers == (Fraction(n-10),))
        elif problem.stage == "retention":
            match = re.fullmatch(r"Complete the teen number: (\d+) = 10 \+ __\.", task.prompt)
            valid = (11 <= n <= 19 and match is not None and int(match[1]) == n and task.kind == "entry"
                     and task.labels == ("extra ones",) and answers == (Fraction(n-10),))
    elif family == "half_hour_clock":
        hour, minute = p
        if problem.stage == "retention":
            match = re.fullmatch(r"Write (?:(\d+) o'clock|half past (\d+)) as an hour and minutes in the two boxes\.", task.prompt)
            valid = (match is not None and
                     ((int(match[1]), 0) if match[1] else (int(match[2]), 30)) == (hour, minute)
                     and not task.clock)
        else:
            prompt = ("The garden opens when this clock shows its opening time. Enter the hour and the minutes in the two boxes."
                      if problem.stage == "application" else "Read the clock. Enter the hour and the minutes in the two boxes.")
            valid = task.prompt == prompt and task.clock == (hour, minute)
        valid = (valid and task.kind == "entry" and 1 <= hour <= 12 and minute in (0, 30)
                 and task.labels == ("hour", "minutes") and task.answer_formats == ("numeral", "numeral")
                 and answers == (Fraction(hour), Fraction(minute)))
    elif family == "ruler_difference":
        unit_code, a, b = p
        unit = ("cm", "inches")[unit_code] if unit_code in (0, 1) else ""
        longer, shorter = max(a, b), min(a, b)
        if problem.stage == "retention":
            match = re.fullmatch(r"A rope is (\d+) (cm|inches) long and is (\d+) (cm|inches) longer than a cord\. How long is the cord\?", task.prompt)
            valid = (match is not None and (int(match[1]), match[2], int(match[3]), match[4])
                     == (longer, unit, longer-shorter, unit) and task.ruler is None
                     and task.labels == (unit,) and answers == (Fraction(shorter),))
        else:
            prompt = ("Tony needs to compare two strips for a trail marker. Measure A and B on the ruler and enter both lengths and their difference."
                      if problem.stage == "application" else
                      "Measure strips A and B on the ruler. Enter both lengths and the difference between them.")
            valid = (task.prompt == prompt and task.ruler == (unit, a, b)
                     and task.labels == (f"A ({unit})", f"B ({unit})", f"difference ({unit})")
                     and task.answer_formats == ("numeral",) * 3
                     and answers == (Fraction(a), Fraction(b), Fraction(longer-shorter)))
        valid = valid and task.kind == "entry" and unit_code in (0, 1) and 1 <= shorter < longer <= 12
    elif family == "coin_money":
        patterns = {
            "independent": r"Count (.+)\. How many cents is that\?",
            "application": r"Tony has (.+)\. He spends (\d+) cents at the market\. How many cents remain\?",
            "retention": r"Write the value of (.+) in dollars\.",
        }
        pattern = patterns.get(problem.stage)
        match = re.fullmatch(pattern, task.prompt) if pattern else None
        counts = {"quarter": 0, "dime": 0, "nickel": 0, "penny": 0}
        names = {"quarter": "quarter", "quarters": "quarter", "dime": "dime", "dimes": "dime",
                 "nickel": "nickel", "nickels": "nickel", "penny": "penny", "pennies": "penny"}
        parsed = match is not None
        if match:
            for item in match[1].split(", "):
                coin = re.fullmatch(r"(\d+) (quarter|quarters|dime|dimes|nickel|nickels|penny|pennies)", item)
                if not coin:
                    parsed = False
                    break
                amount, name = int(coin[1]), names[coin[2]]
                if not amount or counts[name] or (amount == 1) != (coin[2] == name):
                    parsed = False
                    break
                counts[name] = amount
        total = 25*counts["quarter"] + 10*counts["dime"] + 5*counts["nickel"] + counts["penny"]
        valid = (parsed and tuple(counts.values()) == p and task.kind == "entry"
                 and 10 <= total <= 119 and sum(count > 0 for count in p) >= 2)
        if problem.stage == "application" and match:
            price = int(match[2])
            valid = (valid and price == (total if sum(p) % 4 == 0 else total // 2)
                     and task.labels == ("cents remaining",) and task.answer_formats == ("numeral",)
                     and answers == (Fraction(total-price),))
        elif problem.stage == "independent":
            valid = valid and task.labels == ("cents",) and task.answer_formats == ("numeral",) and answers == (Fraction(total),)
        elif problem.stage == "retention":
            valid = (valid and task.labels == ("dollars ($)",) and task.answer_formats == ("dollars",)
                     and answers == (Fraction(total, 100),))
    elif family == "two_step_story":
        start, first, second = p
        noun = {"independent": "stickers", "application": "seeds", "retention": "buttons"}.get(problem.stage)
        action1 = "added" if first > 0 else "taken away"
        action2 = "added" if second > 0 else "taken away"
        changes = rf"(\d+) are {action1}, then (\d+) are {action2}\."
        if noun and problem.stage == "retention":
            pattern = (rf"Tony starts with some {noun}\. {changes} At the end there are (\d+) {noun}\. "
                       rf"How many {noun} did Tony start with\?")
            match = re.fullmatch(pattern, task.prompt)
            valid = (match is not None and tuple(map(int, match.groups())) == (abs(first), abs(second), start+first+second)
                     and task.labels == ("at first",) and answers == (Fraction(start),))
        elif noun:
            opening = r"At the garden there are (\d+) seeds\." if problem.stage == "application" else r"Tony starts with (\d+) stickers\."
            match = re.fullmatch(rf"{opening} {changes} How many {noun} are there now\?", task.prompt)
            valid = (match is not None and tuple(map(int, match.groups())) == (start, abs(first), abs(second))
                     and task.labels == ("at the end",) and answers == (Fraction(start+first+second),))
        valid = (valid and task.kind == "entry" and first != 0 and second != 0
                 and 0 <= start <= 100 and 0 <= start+first <= 100 and 0 <= start+first+second <= 100)
    elif family == "word_problem":
        kind, a, b = p
        noun = {"independent": "sticker", "application": "shell", "retention": "button"}.get(problem.stage)
        plural = noun + "s" if noun is not None else ""
        item = noun if a == 1 else plural
        verb = "was" if a == 1 else "were"
        patterns = (
            (rf"There {verb} (\d+) {item}\. Some more were added, making (\d+)\. How many were added\?",
             (a, a+b), "added"),
            (rf"Some {plural} were on a table\. (\d+) {verb} taken away and (\d+) remained\. How many were there at first\?",
             (a, b), "at first"),
            (rf"One box has (\d+) {plural}\. Another has (\d+)\. How many more are in the first box\?",
             (a+b, a), "more"),
            (rf"There were (\d+) {plural}\. Some were taken away, leaving (\d+)\. How many were taken away\?",
             (a+b, a), "taken away"),
        )
        if noun is not None and 0 <= kind < len(patterns):
            pattern, expected_givens, label = patterns[kind]
            match = re.fullmatch(pattern, task.prompt)
            valid = (task.kind == "entry" and task.labels == (label,) and match is not None
                     and tuple(map(int, match.groups())) == expected_givens and len(answers) == 1
                     and (answers[0] - a == b if kind == 1 else answers[0] + a == a + b))
    elif family in ("binary", "decimal"):
        op, a, b = p
        if task.kind == "tiles":
            valid = len(task.counts) == 1 and (task.counts[0]-a == b if op == 0 else task.counts[0]+b == a)
        elif len(answers) == 1:
            value = answers[0] * (100 if family == "decimal" else 1)
            valid = value-a == b if op == 0 else value+b == a
    elif family in ("multiply", "divide", "area", "rectangle"):
        a, b = p
        if family == "divide":
            valid = len(answers) == 1 and answers[0]*b == a
        else:
            area = sum(a for _ in range(b))
            valid = answers == ((Fraction(area), Fraction(sum((a,b,a,b)))) if family == "rectangle" else (Fraction(area),))
    elif family == "fraction_model":
        n, d = p
        valid = task.kind == "tiles" and task.columns == d and task.rows == 1 and task.counts == (n,)
    elif family == "fraction_area":
        a, b, c, d = p
        side_product = Fraction(a, b) * Fraction(c, d)
        tile_denominator = math.lcm(b, d)
        valid = (task.kind == "entry" and len(answers) == 2
                 and answers[0] == side_product * tile_denominator**2
                 and answers[1] == side_product)
    elif family == "equivalent":
        n, d, target = p
        valid = len(answers) == 1 and answers[0]*d == n*target
    elif family in ("fraction_add", "signed_product", "fraction_divide"):
        if family == "fraction_divide":
            a, b, c, d = p
            op = 1
        else:
            op, a, b, c, d = p
        if len(answers) == 1:
            value = answers[0]
            if family == "fraction_add":
                valid = value*b*d == (a*d+c*b if op == 0 else a*d-c*b)
            elif op == 0:
                valid = value*b*d == a*c
            else:
                valid = value*c*b == a*d
    elif family == "fraction_times":
        n, d, whole = p
        valid = len(answers) == 1 and answers[0]*d == sum(n for _ in range(whole))
    elif family == "volume":
        a, b, c = p
        layer = sum(a for _ in range(b))
        valid = answers == (Fraction(sum(layer for _ in range(c))),)
    elif family == "rate":
        n, total = p
        valid = len(answers) == (2 if problem.stage == "application" else 1) and answers[0]*n == total
        if valid and len(answers) == 2:
            valid = answers[1]*n == total*(n+1)
    elif family == "one_step":
        op, a, b, c, d = p
        if len(answers) == 1:
            valid = answers[0]*b*d+a*d == c*b if op == 0 else answers[0]*a*d == c*b
    elif family == "signed_sum":
        a, b, c, d = p
        valid = len(answers) == 1 and answers[0]*d-a-b == c
    elif family == "linear":
        a, b, c = p
        valid = a != 0 and len(answers) == 1 and a*answers[0]+b == c
    elif family == "two_sides":
        a, b, c, d = p
        valid = a != c and len(answers) == 1 and a*answers[0]+b == c*answers[0]+d
    elif family == "powers":
        op, base, m, n = p
        if len(answers) == 1 and answers[0].denominator == 1:
            value = Fraction(base)**int(answers[0])
            left, right = Fraction(base)**m, Fraction(base)**n
            valid = value == left*right if op == 0 else value*right == left
    elif family == "slope":
        x1, y1, x2, y2 = p
        valid = x1 != x2 and len(answers) == 2 and all(
            answers[0]*x+answers[1] == y for x, y in ((x1,y1),(x2,y2)))
    elif family == "arithmetic":
        first, difference, n = p
        term = first
        for _ in range(n-1):
            term += difference
        valid = answers == (Fraction(term),)
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
