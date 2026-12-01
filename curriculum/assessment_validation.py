"""Independent arithmetic/property checks, separate from answer generation."""
from __future__ import annotations

from fractions import Fraction
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .assessments import Assessment


def validate(problem: Assessment) -> None:
    task, p, family = problem.task, problem.parameters, problem.family
    answers = tuple(Fraction(value) for value in task.answers)
    valid = False
    if family == "count":
        valid = task.kind == "sequence" and task.sequence == tuple(p[0]+i for i in range(6))
    elif family == "teen":
        valid = task.kind == "tiles" and task.columns == 10 and task.rows == 2 and task.counts == (10, p[0]-10)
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
