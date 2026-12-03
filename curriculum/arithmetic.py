"""Authored K-2 arithmetic progressions; prerequisite IDs remain stable."""
from __future__ import annotations

import random

from manipulatives import ArithmeticSpec

from .core import QuestionData, q


PREREQUISITES: dict[tuple[int, str], tuple[tuple[int, str], ...]] = {
    (0, "Add Within 10"): ((0, "Count Objects"),),
    (0, "Subtract Within 10"): ((0, "Count Objects"),),
    (0, "Fluency Within 5"): ((0, "Add Within 10"), (0, "Subtract Within 10")),
    (1, "Word Problems Add"): ((0, "Add Within 10"), (0, "Make a Ten")),
    (1, "Word Problems Subtract"): ((0, "Subtract Within 10"), (0, "Make a Ten")),
    (1, "Add and Subtract 20"): ((1, "Word Problems Add"), (1, "Word Problems Subtract")),
    (2, "Add and Subtract 20"): ((1, "Add and Subtract 20"),),
    (2, "Add Within 100"): ((1, "Add and Subtract 20"), (1, "Tens and Ones")),
    (2, "Subtract Within 100"): ((1, "Add and Subtract 20"), (1, "Tens and Ones")),
}


def representations(grade: int, skill: str) -> tuple[str, str]:
    if (grade, skill) not in PREREQUISITES:
        raise ValueError("unsupported adaptive arithmetic skill")
    return ("blocks", "equations") if "100" in skill else ("pictures", "equations")


def _packs(number: int) -> str:
    return f"{number} supply pack{'s' if number != 1 else ''}"


def _operands(rng: random.Random, grade: int, skill: str, level: int,
              subtract: bool) -> tuple[int, int]:
    if "100" in skill:
        if level == 1:
            tens = rng.randint(2, 10) if subtract else rng.randint(1, 8)
            other = rng.randint(1, tens - 1 if subtract else 10 - tens)
            return tens * 10, other * 10
        tens = rng.randint(2, 9) if subtract else rng.randint(1, 8 if level == 3 else 7)
        ones = rng.randint(0, 8) if subtract and level == 3 else rng.randint(
            1, 9 if subtract or level == 3 else 8)
        other_tens = rng.randint(1, tens - 1 if subtract else 9 - tens)
        if level == 2:
            other_ones = rng.randint(0, ones if subtract else 9 - ones)
        elif subtract:
            other_ones = rng.randint(ones + 1, 9)
        else:
            low = 10 - ones
            other_ones = low if tens + other_tens == 9 else rng.randint(low, 9)
        return tens * 10 + ones, other_tens * 10 + other_ones
    if grade == 0:
        limit = ((3, 5, 5) if skill == "Fluency Within 5" else (5, 10, 10))[level - 1]
        whole = rng.randint(0, limit)
        part = rng.randint(0, whole)
        return (whole, part) if subtract else (part, whole - part)
    if level == 1:
        if skill == "Add and Subtract 20":
            whole = rng.randint(0, 10)
            part = rng.randint(0, whole)
        else:
            whole = rng.randint(2, 10)
            part = rng.randint(1, whole - 1)
        return (whole, part) if subtract else (part, whole - part)
    if grade == 1 and level == 2:
        if subtract:
            whole = rng.randint(11, 19)
            return whole, rng.randint(1, whole % 10)
        first = rng.randint(10, 18)
        return first, rng.randint(1, 19 - first)
    if subtract:
        whole = rng.randint(11, 18)
        return whole, rng.randint(whole % 10 + 1, 9)
    first = rng.randint(2, 9)
    return first, rng.randint(11 - first, 9)


def question(rng: random.Random, grade: int, skill: str, difficulty: int,
             representation: str) -> QuestionData:
    allowed = representations(grade, skill)
    if type(difficulty) is not int or difficulty not in (1, 2, 3):
        raise ValueError("arithmetic difficulty must be 1-3")
    if representation not in allowed:
        raise ValueError("unsupported arithmetic representation")
    subtract = ("Subtract" in skill and "Add" not in skill) or (
        skill in ("Fluency Within 5", "Add and Subtract 20") and rng.choice((True, False)))
    a, b = _operands(rng, grade, skill, difficulty, subtract)
    missing = difficulty == 3 and (grade == 0 or (grade == 2 and skill == "Add and Subtract 20"))
    return _question_for_problem(rng, grade, skill, difficulty, representation,
                                 ArithmeticSpec(a, b, subtract, missing))


def repeat_fact(rng: random.Random, grade: int, difficulty: int, representation: str,
                problem: ArithmeticSpec) -> QuestionData:
    if type(grade) is not int or grade not in (1, 2) or type(difficulty) is not int or difficulty not in (1, 2, 3):
        raise ValueError("unsupported fact practice")
    if representation not in representations(grade, "Add and Subtract 20"):
        raise ValueError("unsupported arithmetic representation")
    if (problem.start > 20 or problem.change > 20
            or problem.result > 20 or problem.missing_change != (grade == 2 and difficulty == 3)):
        raise ValueError("unsupported arithmetic fact")
    return _question_for_problem(rng, grade, "Add and Subtract 20", difficulty, representation, problem)


def _question_for_problem(rng: random.Random, grade: int, skill: str, difficulty: int,
                          representation: str, problem: ArithmeticSpec) -> QuestionData:
    a, b, subtract, missing = problem.start, problem.change, problem.subtract, problem.missing_change
    result = problem.result
    answer = b if missing else result
    sign = "-" if subtract else "+"
    companion = ("Dot", "Leo", "Rosie")[grade]
    alternative = rng.choice((True, False))
    if missing:
        equation = f"{a} {sign} ? = {result}"
        if alternative:
            equation = f"{result} = {a} {sign} ?"
        if subtract:
            prompt = (f"{companion} had {_packs(a)}. {result} "
                      f"{'remains' if result == 1 else 'remain'} after a delivery. "
                      "How many were delivered?")
        else:
            prompt = (f"{companion} needs {_packs(result)}. {a} {'is' if a == 1 else 'are'} packed. "
                      "How many more are needed?")
        hint = "Find the missing part. Use the related addition and subtraction facts."
        explanation = f"{a} {sign} {b} = {result}, so the missing part is {b}."
        structure = "take-missing-change" if subtract else "join-missing-change"
    else:
        equation = f"{a} {sign} {b} = ?" if not alternative else f"? = {a} {sign} {b}"
        if subtract:
            prompt = (f"{companion} packs {_packs(a)} and delivers {b}. How many are left?"
                      if not alternative else
                      f"{companion} has {_packs(a)} and gives {b} away. How many stay?")
            hint = "Start with the whole group. Take away the delivered part."
        else:
            prompt = (f"{companion} packs {_packs(a)}, then {b} more. How many in all?"
                      if not alternative else
                      f"{companion} joins {_packs(a)} and {_packs(b)}. How many altogether?")
            hint = "Start with one group, then count on the other group."
        explanation = f"{a} {sign} {b} = {result}."
        structure = "take-result" if subtract else "join-result"
    if representation == "equations":
        prompt = f"Help {companion} finish: {equation}"
        visual = ()
        structure += "-reversed" if alternative else "-equation"
    elif representation == "blocks":
        visual = ("blocks", a // 10 % 10, a % 10, a // 100)
        prompt += f" The blocks show the starting {a}."
        structure += "-blocks-delivery" if alternative else "-blocks-pack"
    else:
        visual = (("count", "star", a if subtract else result) if missing else
                  ("take" if subtract else "add", "star", a, b))
        if (a if subtract else result) == 0:
            visual = ("tenframe", 0)
        structure += "-picture" if missing else "-delivery" if alternative else "-pack"
    regroup = not missing and "100" in skill and (
        a % 10 < b % 10 if subtract else a % 10 + b % 10 >= 10)
    if regroup:
        hint = ("Trade one ten for ten ones before subtracting the ones." if subtract else
                "Combine the ones. Trade ten ones for a new ten, then add the tens.")
        explanation = (f"Trade a ten: {a} becomes {a // 10 - 1} tens and {a % 10 + 10} ones. "
                       f"{a} - {b} = {result}." if subtract else
                       f"{a % 10} + {b % 10} = {a % 10 + b % 10} ones; trade 10 ones for a ten. "
                       f"{a} + {b} = {result}.")
    elif not missing and grade > 0 and "100" not in skill and difficulty >= 2:
        if subtract and a % 10 < b:
            explanation = f"{a} - {a - 10} = 10; then take {b - (a - 10)} more: {result}."
            hint = "Take away enough to reach ten, then take away the rest."
        elif not subtract and a < 10 and result > 10:
            explanation = f"{a} + {10 - a} = 10; then add {b - (10 - a)}: {result}."
            hint = "Split the second group to make ten first, then add what remains."
    candidates: list[tuple[int, str]] = (
        [(a, "part_whole_confusion"), (result, "part_whole_confusion")] if missing else
        [(a + b if subtract else abs(a - b), "opposite_operation"),
         (a, "ignored_change")])
    if regroup:
        candidates.extend(
            [(result + 10, "regrouping"),
             ((a // 10 - b // 10) * 10 + abs(a % 10 - b % 10), "regrouping")]
            if subtract else [(result - 10, "regrouping")])
    limit = 100 if "100" in skill else (5 if skill == "Fluency Within 5" else 10 if grade == 0 else 20)
    tags: dict[int, set[str]] = {}
    for value, category in candidates:
        if value != answer and 0 <= value <= limit:
            tags.setdefault(value, set()).add(category)
    wrong = list(tags)
    wrong.extend(value for value in sorted(range(limit + 1), key=lambda n: (abs(n - answer), n))
                 if value != answer and value not in tags)
    wrong = wrong[:3]
    data = q(prompt, answer, explanation, hint, wrong, visual)
    data["representation"] = representation
    data["structure"] = structure
    data["arithmetic"] = problem
    data["misconceptions"] = {str(value): next(iter(tags[value])) for value in wrong
                             if value in tags and len(tags[value]) == 1}
    return data
