"""Authored adaptive variants for the K-2 place-value progression."""
from __future__ import annotations

import random

from .core import QuestionData, q
from manipulatives import BaseTenSpec


def question(rng: random.Random, grade: int, difficulty: int, representation: str) -> QuestionData:
    if grade not in (0, 1, 2) or difficulty not in (1, 2, 3):
        raise ValueError("place-value variants require grade K-2 and difficulty 1-3")
    if representation not in ("blocks", "words"):
        raise ValueError("unknown place-value representation")
    if grade == 0:
        hundreds, tens = 0, 1
        ones = rng.randint(1, (4, 7, 9)[difficulty - 1])
    else:
        hundreds = rng.randint(1, 4 if difficulty == 1 else 9) if grade == 2 else 0
        tens = rng.randint(1, 4) if difficulty == 1 else rng.randint(0 if grade == 2 else 1, 9)
        ones = rng.randint(1, 5) if difficulty == 1 else rng.randint(0, 9)
    number = hundreds * 100 + tens * 10 + ones
    counts = f"{tens} tens and {ones} ones"
    if hundreds:
        counts = f"{hundreds} hundreds, " + counts
    visual = ("blocks", tens, ones, hundreds) if representation == "blocks" else ()
    errors: dict[str, str] = {}
    if difficulty == 3 and grade > 0:
        place, digit, unit = rng.choice(
            [("tens", tens, 10), ("ones", ones, 1)] +
            ([("hundreds", hundreds, 100)] if grade == 2 else []))
        prompt = (f"The blocks show {number}. " if visual else f"In {number}, ")
        prompt += f"what is the value of the digit in the {place} place?"
        answer = digit * unit
        units = (1, 10, 100) if grade == 2 else (1, 10)
        wrong = [digit * other for other in units if other != unit]
        errors.update({str(value): "place_value_confusion" for value in wrong if value != answer})
        explanation = f"The {place} digit is {digit}; its value is {answer}."
        hint = "A digit's value depends on its place, not just its name."
        structure = "digit-value"
    else:
        prompt = "What number do these blocks show?" if visual else f"What number is {counts}?"
        answer = number
        wrong = [hundreds * 100 + ones * 10 + tens, number - tens * 10, number + 10]
        errors[str(wrong[0])] = "reversed_tens_ones"
        errors[str(wrong[1])] = "omitted_tens"
        explanation = f"{hundreds * 100} + {tens * 10} + {ones} = {number}."
        hint = "Count hundreds, then tens, then ones. Each long rod is ten."
        structure = "compose-number"
    data = q(prompt, answer, explanation, hint, wrong, visual)
    data["misconceptions"] = {key: value for key, value in errors.items() if key != str(answer)}
    data["structure"] = structure
    data["representation"] = representation
    data["interaction"] = BaseTenSpec(hundreds, tens, ones, (19, 99, 999)[grade])
    return data
