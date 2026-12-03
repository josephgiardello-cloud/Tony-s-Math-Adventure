"""Independent arithmetic/property checks, separate from answer generation."""
from __future__ import annotations

from fractions import Fraction
from collections import Counter
import math
import re
from typing import TYPE_CHECKING

from .course import Task, numeric_value
from .equation_engine import AlgebraicExpression, Equation, EquationCertificate, EquivalenceCertificate, Variable
from .fraction_engine import (ComparisonExpression, EquivalenceExpression, FractionCertificate,
                              FractionExpression, RationalTerm)
from .proof_validation import verify_arithmetic_proof, verify_equation_certificate, verify_equivalence_certificate

if TYPE_CHECKING:
    from .assessments import Assessment


def _validate_sort_groups(problem: Assessment) -> None:
    task, p = problem.task, problem.parameters
    names = ("dog", "cat", "bird") if problem.stage == "application" else ("red", "blue", "green")
    suffix = ("Order dog, cat and bird groups from fewest to most." if problem.stage == "application"
              else "Which of red, blue and green has the most, and how many?" if problem.stage == "retention"
              else "Count red, blue and green tokens, even if a color has none.")
    prefix = "Animals: " if problem.stage == "application" else "Tokens: "
    match = re.fullmatch(re.escape(prefix) + r"([a-z]+(?:, [a-z]+)*)\. " + re.escape(suffix), task.prompt)
    items = match[1].split(", ") if match else []
    counted = Counter(items)
    valid = (problem.lesson_id == "K.MD.B.3"
             and problem.stage in ("independent", "application", "retention")
             and len(p) == 3 and all(0 <= n <= 6 for n in p)
             and len(set(p)) == 3 and 3 <= sum(p) <= 10
             and match is not None and set(items) <= set(names)
             and tuple(counted[name] for name in names) == p)
    if problem.stage == "application":
        valid = (valid and task.kind == "order" and task.cards == names
                 and task.answer == tuple(sorted(range(3), key=lambda index: counted[names[index]]))
                 and not task.order_dependencies)
    elif problem.stage == "retention":
        largest = max(names, key=lambda name: counted[name])
        valid = (valid and task.kind == "entry" and task.labels == ("color with most", "number of tokens")
                 and task.answers == (largest, str(counted[largest]))
                 and task.answer_formats == ("any", "numeral"))
    else:
        valid = (valid and task.kind == "entry" and task.labels == tuple(f"{name} tokens" for name in names)
                 and task.answers == tuple(str(counted[name]) for name in names)
                 and task.answer_formats == ("numeral",) * 3)
    if task.kind == "entry":
        valid = (valid and not task.one_to_one and task.decomposition_total is None and not task.row_equation
                 and not task.answer_denominators and not task.answer_multiples
                 and not task.collection and not task.collection_groups)
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")


def _validate_decompose_whole(problem: Assessment) -> None:
    task = problem.task
    total, = problem.parameters
    valid = (problem.lesson_id == "K.OA.A.3" and 2 <= total <= 10
             and problem.stage in ("independent", "application", "retention"))
    if problem.stage == "independent":
        match = re.fullmatch(
            r"Split (\d+) counters into two parts in two different ways\. Use two pairs that are not just reversed\.",
            task.prompt)
        numbers = tuple(int(answer) for answer in task.answers if answer.isdigit())
        valid = (valid and match is not None and int(match[1]) == total
                 and task.kind == "entry" and task.decomposition_total == total
                 and task.labels == ("first way: part 1", "first way: part 2",
                                     "second way: part 1", "second way: part 2")
                 and task.answer_formats == ("numeral",) * 4 and len(numbers) == 4
                 and numbers[0] + numbers[1] == total and numbers[2] + numbers[3] == total
                 and sorted(numbers[:2]) != sorted(numbers[2:]))
    elif problem.stage == "application":
        match = re.fullmatch(r"Tony packs (\d+) eggs in two baskets\. Paint (\d+) BLUE and the rest GOLD\.",
                             task.prompt)
        valid = (valid and match is not None and int(match[1]) == total and int(match[2]) <= total
                 and task.kind == "tiles" and (task.columns, task.rows) == (5, 2)
                 and task.counts == (int(match[2]), total - int(match[2]))
                 and task.layout == "rectangle" and not task.dynamic_grid
                 and not task.row_counts and not task.column_counts
                 and not task.vertical_split and not task.blue_tens_rows)
    else:
        match = re.fullmatch(r"(\d+) = (\d+) \+ __", task.labels[0]) if len(task.labels) == 1 else None
        valid = (valid and task.kind == "entry" and task.prompt == "Find the missing part."
                 and match is not None and int(match[1]) == total
                 and int(match[2]) <= total
                 and task.answers == (str(total - int(match[2])),)
                 and task.answer_formats == ("numeral",) and task.decomposition_total is None)
    if task.kind == "entry":
        valid = (valid and not task.one_to_one and not task.row_equation
                 and not task.answer_denominators and not task.answer_multiples
                 and not task.collection and not task.collection_groups)
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")


def _validate_decimal_place(problem: Assessment) -> None:
    task = problem.task
    whole, numerator, denominator = problem.parameters
    answer = numeric_value(task.answers[0]) if len(task.answers) == 1 else None
    valid = (problem.lesson_id == "5.NBT.A.3a" and 0 <= whole <= 6 and 1 <= numerator < denominator
             and denominator in (100, 1000) and problem.stage in ("independent", "application", "retention")
             and task.kind == "entry" and len(task.answers) == 1
             and task.answer_formats == ("decimal",) and not task.answer_denominators
             and not task.answer_multiples and not task.one_to_one and task.decomposition_total is None
             and not task.row_equation and not task.collection and not task.collection_groups)
    if problem.stage == "retention":
        match = re.fullmatch(r"In (\d+\.\d{2,3}), what is the value of the digit in the hundredths place\? Write a decimal\.",
                             task.prompt)
        if match is None:
            valid = False
        else:
            given = match[1]
            digit = int(given.split(".")[1][1])
            valid = (valid and Fraction(given) == whole + Fraction(numerator, denominator)
                     and task.labels == ("digit value",) and answer == Fraction(digit, 100))
    else:
        pattern = (r"A trail sign lists (\d+) and (\d+) (hundredths|thousandths) kilometers\. Write this distance as a decimal\."
                   if problem.stage == "application"
                   else r"Write (\d+) and (\d+) (hundredths|thousandths) as a decimal\.")
        match = re.fullmatch(pattern, task.prompt)
        if match is None:
            valid = False
        else:
            named_denominator = 100 if match[3] == "hundredths" else 1000
            given = int(match[1]) + Fraction(int(match[2]), named_denominator)
            valid = (valid and (int(match[1]), int(match[2]), named_denominator) == problem.parameters
                     and task.labels == ("decimal",) and answer == given)
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")


def _validate_whole_fraction(problem: Assessment) -> None:
    task, p = problem.task, problem.parameters
    valid = (problem.lesson_id == "3.NF.A.3c" and len(p) == 2
             and problem.stage in ("independent", "application", "retention"))
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
    whole, denominator = p
    valid = 1 <= whole <= 3 and denominator in (2, 3, 4, 6, 8)
    if problem.stage == "independent":
        match = re.fullmatch(r"Write (\d+) whole(s?) as a fraction with denominator (\d+)\.", task.prompt)
        fraction = re.fullmatch(r"(\d+)/(\d+)", task.answers[0]) if len(task.answers) == 1 else None
        valid = (valid and task.kind == "entry" and match is not None and fraction is not None
                 and (int(match[1]), int(match[3])) == p and bool(match[2]) == (whole != 1)
                 and int(fraction[2]) == denominator and int(fraction[1]) == whole * denominator
                 and task.labels == ("fraction",) and task.answer_denominators == (denominator,))
    elif problem.stage == "application":
        match = re.fullmatch(r"A trail is (\d+)/(\d+) kilometers long\. Mark its length on the number line\.",
                             task.prompt)
        valid = (valid and task.kind == "number_line" and match is not None
                 and int(match[1]) == whole * denominator and int(match[2]) == denominator
                 and (task.minimum, task.maximum, task.denominator) == (0, whole + 1, denominator)
                 and task.values == (Fraction(whole),) and not task.partition)
    else:
        match = re.fullmatch(r"How many wholes are (\d+) parts of size 1/(\d+)\?", task.prompt)
        valid = (valid and task.kind == "entry" and match is not None
                 and int(match[1]) == whole * denominator and int(match[2]) == denominator
                 and task.labels == ("wholes",) and task.answers == (str(whole),)
                 and task.answer_formats == ("numeral",))
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")


def _validate_fraction_location(problem: Assessment) -> None:
    task, p = problem.task, problem.parameters
    valid = (problem.lesson_id == "3.NF.A.2b" and len(p) == 2
             and problem.stage in ("independent", "application", "retention"))
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
    numerator, denominator = p
    if problem.stage == "independent":
        pattern = (r"Choose 2, 3, 4, 6, or 8 equal parts per whole so a tick can show "
                   r"(\d+)/(\d+)\. Mark that point on the number line\.")
    elif problem.stage == "application":
        pattern = r"A trail is (\d+)/(\d+) kilometers long\. Mark its length on the number line\."
    else:
        pattern = r"Start at 0 and take (\d+) steps of size 1/(\d+)\. Mark where you land\."
    match = re.fullmatch(pattern, task.prompt)
    valid = (denominator in (2, 3, 4, 6, 8) and 1 <= numerator < 2 * denominator
             and match is not None and (int(match[1]), int(match[2])) == p
             and task.kind == "number_line" and task.minimum == 0
             and task.maximum == (1 if numerator < denominator else 2)
             and task.denominator == denominator and task.values == (Fraction(numerator, denominator),)
             and verify_fraction_product_certificate(problem.certificate, problem.lesson_id,
                                                     (numerator, 1, 1, denominator))
             and isinstance(problem.certificate, FractionCertificate) and task.values == (problem.certificate.answer,)
             and (task.partition and task.partition_choices == (2, 3, 4, 6, 8)
                  if problem.stage == "independent" else not task.partition and not task.partition_choices))
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")


def _validate_parity_pairs(problem: Assessment) -> None:
    task, p = problem.task, problem.parameters
    valid = (problem.lesson_id == "2.OA.C.3" and len(p) == 1
             and problem.stage in ("independent", "application", "retention"))
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
    n, = p
    valid = 1 <= n <= 20
    if problem.stage == "independent":
        match = re.fullmatch(r"Is a group of (\d+) counters odd or even\? Write odd or even\.", task.prompt)
        valid = (valid and match is not None and int(match[1]) == n and task.kind == "entry"
                 and task.labels == ("odd or even",)
                 and task.answers == ("odd" if n % 2 else "even",)
                 and not task.answer_formats)
    elif problem.stage == "application":
        match = re.fullmatch(r"Rosie packs (\d+) apples in pairs\. How many pairs can she make, and how many apples are left\?", task.prompt)
        valid = (valid and match is not None and int(match[1]) == n and task.kind == "entry"
                 and task.labels == ("pairs", "apples left")
                 and task.answers == (str(n // 2), str(n % 2))
                 and task.answer_formats == ("numeral", "numeral"))
    else:
        match = re.fullmatch(r"Paint (\d+) BLUE counters\. Put each pair in one column; if one is left, leave it by itself\.", task.prompt)
        valid = (valid and match is not None and int(match[1]) == n and task.kind == "tiles"
                 and (task.columns, task.rows) == ((n + 1) // 2, 2)
                 and task.counts == (n,) and task.layout == "rectangle" and not task.dynamic_grid
                 and not task.row_counts and not task.column_counts
                 and not task.vertical_split and not task.blue_tens_rows)
    if task.kind == "entry":
        valid = (valid and not task.one_to_one and task.decomposition_total is None and not task.row_equation
                 and not task.answer_denominators and not task.answer_multiples
                 and not task.collection and not task.collection_groups)
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")


def _validate_fraction_area_model(problem: Assessment) -> None:
    task, p = problem.task, problem.parameters
    valid = len(p) == 4 and problem.lesson_id == "5.NF.B.4b"
    if valid:
        a, b, c, d = p
        prompt = (f"Tony is building a signal on a square whole. Use the {b} columns and {d} rows "
                  f"to show {a}/{b} of the width from the left and {c}/{d} of the height from the top. "
                  "Paint the width-only region blue, the height-only region gold, and their overlap green. "
                  "Leave the rest empty.")
        explanation = (f"The overlap has {a*c} of the {b*d} equal parts of the whole, "
                       f"so {a}/{b} times {c}/{d} is {a*c}/{b*d}.")
        valid = (0 < a < b <= 6 and 0 < c < d <= 6 and math.lcm(b, d) <= 12
                 and task.kind == "tiles" and task.prompt == prompt and task.explanation == explanation
                 and (task.columns, task.rows) == (b, d) and task.fraction_area_model == (a, c)
                 and task.counts == (a*(d-c), c*(b-a), a*c)
                 and not task.dynamic_grid and task.layout == "rectangle"
                 and not task.strip_partitions and not task.vertical_split and not task.blue_tens_rows
                 and not task.row_counts and not task.column_counts
                 and Fraction(a*c, b*d) == Fraction(a, b) * Fraction(c, d)
                 and verify_fraction_product_certificate(problem.certificate, problem.lesson_id, p))
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")


def validate_fraction_arithmetic(family: str, parameters: tuple[int, ...],
                                 task: Task) -> bool:
    """Independently derive a fraction operation result from parameters, not stored answer fields."""
    answers = tuple(Fraction(value) for value in task.answers)
    if len(answers) != 1:
        return False
    value = answers[0]
    if family == "fraction_add":
        if len(parameters) != 5:
            return False
        op, a, b, c, d = parameters
        left, right = Fraction(a, b), Fraction(c, d)
        expected = left + right if op == 0 else left - right
        return value == expected
    if family == "fraction_times":
        if len(parameters) != 3:
            return False
        n, d, whole = parameters
        return value == Fraction(n, d) * whole
    if family == "fraction_divide":
        if len(parameters) != 4:
            return False
        a, b, c, d = parameters
        if c == 0:
            return False
        return value == Fraction(a, b) / Fraction(c, d)
    if family == "fraction_model":
        n, d = parameters
        return task.kind == "tiles" and task.columns == d and task.rows == 1 and task.counts == (n,)
    return False


def verify_fraction_sum_certificate(certificate: object, skill_id: str,
                                    parameters: tuple[int, ...]) -> bool:
    """Check each derivation step with integer identities, independently of the producer."""
    if not isinstance(certificate, FractionCertificate) or len(parameters) != 5 or any(type(value) is not int for value in parameters):
        return False
    op, a, b, c, d = parameters
    if op not in (0, 1) or b <= 0 or d <= 0:
        return False
    expression = certificate.expression
    if (not isinstance(expression, FractionExpression) or not isinstance(certificate.answer, Fraction)
            or not isinstance(expression.left, RationalTerm) or not isinstance(expression.right, RationalTerm)
            or certificate.skill_id != skill_id or not skill_id
            or certificate.preconditions != ("positive_denominators",)
            or expression.operation != ("add" if op == 0 else "subtract")
            or (expression.left.numerator, expression.left.denominator) != (a, b)
            or (expression.right.numerator, expression.right.denominator) != (c, d)
            or tuple(step.rule for step in certificate.steps) !=
               ("equivalent_left", "equivalent_right", "combine_like_units")):
        return False
    left, right, result = (step.value for step in certificate.steps)
    if (left.denominator != right.denominator or result.denominator != left.denominator
            or left.numerator * b != a * left.denominator
            or right.numerator * d != c * right.denominator):
        return False
    combined = left.numerator + right.numerator if op == 0 else left.numerator - right.numerator
    expected_numerator = a * d + c * b if op == 0 else a * d - c * b
    return (verify_arithmetic_proof(certificate.proof, expression)
            and certificate.proof is not None and certificate.proof.value == certificate.answer
            and result.numerator == combined
            and result.numerator * b * d == expected_numerator * result.denominator
            and certificate.answer.numerator * result.denominator ==
                result.numerator * certificate.answer.denominator)


def verify_fraction_equivalence_certificate(certificate: object, skill_id: str,
                                            parameters: tuple[int, ...]) -> bool:
    """Verify refinement and value preservation without repeating the derivation."""
    if not isinstance(certificate, FractionCertificate) or len(parameters) != 3 or any(type(value) is not int for value in parameters):
        return False
    numerator, denominator, target = parameters
    if not 0 < numerator <= denominator or target <= denominator or target % denominator:
        return False
    expression = certificate.expression
    if (not isinstance(expression, EquivalenceExpression)
            or certificate.skill_id != skill_id or not skill_id
            or certificate.preconditions != ("positive_denominators", "whole_number_refinement")
            or (expression.source.numerator, expression.source.denominator) != (numerator, denominator)
            or expression.target_denominator != target
            or len(certificate.steps) != 1 or certificate.steps[0].rule != "scale_equal_parts"):
        return False
    scaled = certificate.steps[0].value
    return (scaled.denominator == target and scaled.numerator * denominator == numerator * target
            and certificate.answer == Fraction(numerator, denominator))


def verify_fraction_comparison_certificate(certificate: object, skill_id: str,
                                           parameters: tuple[int, ...]) -> bool:
    """Verify common-unit steps and the comparison using cross-products."""
    if not isinstance(certificate, FractionCertificate) or len(parameters) != 4 or any(type(value) is not int for value in parameters):
        return False
    a, b, c, d = parameters
    if b <= 0 or d <= 0:
        return False
    expression = certificate.expression
    if (not isinstance(expression, ComparisonExpression)
            or certificate.skill_id != skill_id or not skill_id
            or certificate.preconditions != ("positive_denominators",)
            or (expression.left.numerator, expression.left.denominator) != (a, b)
            or (expression.right.numerator, expression.right.denominator) != (c, d)
            or tuple(step.rule for step in certificate.steps) != ("equivalent_left", "equivalent_right")):
        return False
    left, right = (step.value for step in certificate.steps)
    expected = "<" if a * d < c * b else ">" if a * d > c * b else "="
    return (left.denominator == right.denominator
            and left.numerator * b == a * left.denominator
            and right.numerator * d == c * right.denominator
            and certificate.answer == expected)


def verify_fraction_product_certificate(certificate: object, skill_id: str,
                                        parameters: tuple[int, ...]) -> bool:
    """Verify a product derivation separately using exact rational multiplication."""
    if not isinstance(certificate, FractionCertificate) or len(parameters) != 4 or any(type(value) is not int for value in parameters):
        return False
    a, b, c, d = parameters
    if b <= 0 or d <= 0:
        return False
    expression = certificate.expression
    if (not isinstance(expression, FractionExpression) or expression.operation != "multiply"
            or not isinstance(certificate.answer, Fraction)
            or not isinstance(expression.left, RationalTerm) or not isinstance(expression.right, RationalTerm)
            or certificate.skill_id != skill_id or not skill_id
            or certificate.preconditions != ("positive_denominators",)
            or (expression.left.numerator, expression.left.denominator) != (a, b)
            or (expression.right.numerator, expression.right.denominator) != (c, d)
            or len(certificate.steps) != 1
            or certificate.steps[0].rule != "multiply_numerators_and_denominators"):
        return False
    result = certificate.steps[0].value
    return (verify_arithmetic_proof(certificate.proof, expression)
            and certificate.proof is not None and certificate.proof.value == certificate.answer
            and result.numerator == a * c and result.denominator == b * d
            and certificate.answer == Fraction(a, b) * Fraction(c, d))


def verify_fraction_quotient_certificate(certificate: object, skill_id: str,
                                         parameters: tuple[int, ...]) -> bool:
    """Verify reciprocal steps and check the quotient by inverse multiplication."""
    if not isinstance(certificate, FractionCertificate) or len(parameters) != 4 or any(type(value) is not int for value in parameters):
        return False
    a, b, c, d = parameters
    if b <= 0 or d <= 0 or c == 0:
        return False
    expression = certificate.expression
    if (not isinstance(expression, FractionExpression) or expression.operation != "divide"
            or not isinstance(certificate.answer, Fraction)
            or not isinstance(expression.left, RationalTerm) or not isinstance(expression.right, RationalTerm)
            or certificate.skill_id != skill_id or not skill_id
            or certificate.preconditions != ("positive_denominators", "nonzero_divisor")
            or (expression.left.numerator, expression.left.denominator) != (a, b)
            or (expression.right.numerator, expression.right.denominator) != (c, d)
            or tuple(step.rule for step in certificate.steps) !=
               ("reciprocal_of_divisor", "multiply_by_reciprocal")):
        return False
    reciprocal, result = (step.value for step in certificate.steps)
    return (verify_arithmetic_proof(certificate.proof, expression)
            and certificate.proof is not None and certificate.proof.value == certificate.answer
            and reciprocal.numerator * c == reciprocal.denominator * d
            and result.numerator == a * reciprocal.numerator
            and result.denominator == b * reciprocal.denominator
            and certificate.answer * Fraction(c, d) == Fraction(a, b)
            and certificate.answer == Fraction(result.numerator, result.denominator))


def _equation_task_valid(problem: Assessment, equation: Equation, prompt: str) -> bool:
    task, certificate = problem.task, problem.certificate
    answer = numeric_value(task.answers[0]) if len(task.answers) == 1 else None
    return (task.kind == "entry" and task.prompt == prompt and task.labels == ("x",)
            and not task.answer_formats and not task.answer_denominators and not task.answer_fraction_denominators
            and not task.answer_multiples and not task.one_to_one and task.decomposition_total is None
            and not task.row_equation and not task.collection and not task.collection_groups
            and isinstance(certificate, EquationCertificate) and certificate.skill_id == problem.lesson_id
            and certificate.equation == equation and verify_equation_certificate(certificate)
            and answer is not None and answer == certificate.answer)


def _validate_one_step(problem: Assessment) -> None:
    p, task = problem.parameters, problem.task
    valid = (problem.lesson_id == "6.EE.B.7" and problem.stage in ("independent", "application", "retention")
             and len(p) == 5 and all(type(value) is int for value in p))
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
    op, a, b, c, d = p
    if op not in (0, 1) or a <= 0 or b <= 0 or c <= 0 or d <= 0:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
    coefficient, total = Fraction(a, b), Fraction(c, d)
    left = (AlgebraicExpression("add", Variable(), RationalTerm(a, b)) if op == 0 else
            AlgebraicExpression("multiply", RationalTerm(a, b), Variable()))
    prompt = (f"A machine adds {coefficient} to a number and gets {total}. Find its input." if op == 0 else
              f"A machine multiplies a number by {coefficient} and gets {total}. Find its input.") \
        if problem.stage == "application" else (
            f"Solve x + ({coefficient}) = {total}." if op == 0 else
            f"Solve ({coefficient}) * x = {total}.")
    answer = numeric_value(task.answers[0]) if len(task.answers) == 1 else None
    valid = (_equation_task_valid(problem, Equation(left, RationalTerm(c, d)), prompt)
             and answer is not None
             and (answer * b * d + a * d == c * b if op == 0 else answer * a * d == c * b))
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")


def _validate_linear_equation(problem: Assessment) -> None:
    p, task = problem.parameters, problem.task
    if (problem.stage not in ("independent", "application", "retention")
            or any(type(value) is not int for value in p)):
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")

    def affine(coefficient: int, constant: int) -> AlgebraicExpression:
        return AlgebraicExpression("add",
            AlgebraicExpression("multiply", RationalTerm(coefficient, 1), Variable()),
            RationalTerm(constant, 1))

    answer = numeric_value(task.answers[0]) if len(task.answers) == 1 else None
    if problem.family == "linear":
        if problem.lesson_id not in ("7.EE.B.4a", "ALG.A.REI.3") or len(p) != 3:
            raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
        a, b, total = p
        prompt = (f"A machine multiplies its input by {a}, then adds ({b}), giving {total}. Find the input."
                  if problem.stage == "application" else f"Solve {a} * x + ({b}) = {total}.")
        equation = Equation(affine(a, b), RationalTerm(total, 1))
        valid = (a in (-5, -3, -2, 2, 3, 5) and -9 <= b <= 9
                 and answer is not None and answer.denominator == 1 and -9 <= answer <= 9
                 and a * answer + b == total)
    else:
        if problem.family != "two_sides" or problem.lesson_id != "8.EE.C.7b" or len(p) != 4:
            raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
        a, b, c, d = p
        prompt = (f"Two machines give equal outputs: A gives {a} * x + ({b}); B gives {c} * x + ({d}). Find x."
                  if problem.stage == "application" else f"Solve {a} * x + ({b}) = {c} * x + ({d}).")
        equation = Equation(affine(a, b), affine(c, d))
        valid = (a in (-3, -2, 2, 3, 5) and c in (-1, 1, 4) and -6 <= b <= 6
                 and answer is not None and answer.denominator == 1 and -6 <= answer <= 6
                 and a * answer + b == c * answer + d)
    if not valid or not _equation_task_valid(problem, equation, prompt):
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")


def _validate_affine_equivalence(problem: Assessment) -> None:
    p, task, certificate = problem.parameters, problem.task, problem.certificate
    valid = (problem.lesson_id == "6.EE.A.4" and problem.stage in ("independent", "application", "retention")
             and len(p) == 3 and all(type(value) is int for value in p))
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
    a, b, variant = p
    valid = 2 <= a <= 8 and 1 <= b <= 8 and variant in (0, 1)
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
    constant = a * b + (0 if problem.stage == "retention" else variant)
    expressions = Equation(
        AlgebraicExpression("multiply", RationalTerm(a, 1),
                            AlgebraicExpression("add", Variable(), RationalTerm(b, 1))),
        AlgebraicExpression("add", AlgebraicExpression("multiply", RationalTerm(a, 1), Variable()),
                            RationalTerm(constant, 1)))
    if problem.stage == "independent":
        prompt = (f"Are {a} * (x + {b}) and {a} * x + {constant} equal for every rational x? "
                  "Answer yes or no.")
    elif problem.stage == "application":
        prompt = (f"Tony fills {a} bags, each with x green tokens and {b} gold tokens. "
                  f"Is {a} * x + {constant} the total for every nonnegative whole-number x? Answer yes or no.")
    else:
        prompt = f"Complete {a} * (x + {b}) = {a} * x + __ for every rational x."
    expected = str(a * b) if problem.stage == "retention" else "yes" if constant == a * b else "no"
    valid = (isinstance(certificate, EquivalenceCertificate) and certificate.skill_id == problem.lesson_id
             and certificate.expressions == expressions and verify_equivalence_certificate(certificate)
             and certificate.answer == (constant == a * b)
             and task.kind == "entry" and task.prompt == prompt and task.answers == (expected,)
             and task.explanation == f"Distributing gives {a} * x + {a * b}."
             and task.hint == "Distribute the number of groups to both parts inside the parentheses."
             and task.labels == ("constant" if problem.stage == "retention" else "yes or no",)
             and not task.answer_formats and not task.answer_denominators and not task.answer_fraction_denominators
             and not task.answer_multiples and not task.one_to_one and task.decomposition_total is None
             and not task.row_equation and not task.collection and not task.collection_groups)
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")


def _validate_fraction_story(problem: Assessment) -> None:
    p, task, certificate = problem.parameters, problem.task, problem.certificate
    valid = (problem.lesson_id == "5.NF.A.2" and problem.stage in ("independent", "application", "retention")
             and len(p) == 5 and all(type(value) is int for value in p))
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
    variant, a, b, c, d = p
    valid = (variant in (0, 1, 2) and b in (2, 3, 4, 5, 6, 8, 10, 12)
             and d in (2, 3, 4, 5, 6, 8, 10, 12) and b != d
             and 0 < a < b and 0 < c < d and math.gcd(a, b) == math.gcd(c, d) == 1
             and (a * d > c * b if variant == 1 else a * d < c * b))
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
    answer = numeric_value(task.answers[0]) if len(task.answers) == 1 else None
    vessel = ("jug" if problem.stage == "independent" else
              "tank" if problem.stage == "application" else "bottle")
    if variant == 0:
        prompt = (f"A {vessel} holds {a}/{b} liters of water. Tony adds {c}/{d} liters. "
                  f"How many liters are in the {vessel} now?")
        result = Fraction(a * d + c * b, b * d)
        explanation = f"Add the amounts using equal-sized units: {a}/{b} + {c}/{d} = {result} liters."
        valid = (verify_fraction_sum_certificate(certificate, problem.lesson_id, p)
                 and answer is not None and answer * b * d == a * d + c * b)
    elif variant == 1:
        prompt = (f"A {vessel} holds {a}/{b} liters of water. Tony pours out {c}/{d} liters. "
                  f"How many liters remain in the {vessel}?")
        result = Fraction(a * d - c * b, b * d)
        explanation = f"Subtract using equal-sized units: {a}/{b} - {c}/{d} = {result} liters."
        valid = (verify_fraction_sum_certificate(certificate, problem.lesson_id, p)
                 and answer is not None and answer * b * d == a * d - c * b)
    else:
        total = Fraction(a * d + c * b, b * d)
        prompt = (f"A {vessel} holds {total} liters after Tony added {c}/{d} liters of water. "
                  f"How many liters were in the {vessel} before he added water?")
        explanation = (f"The starting amount plus {c}/{d} equals {total}. "
                       f"Subtract: {total} - {c}/{d} = {Fraction(a, b)} liters.")
        expected = Equation(AlgebraicExpression("add", Variable(), RationalTerm(c, d)),
                            RationalTerm(a * d + c * b, b * d))
        valid = (isinstance(certificate, EquationCertificate) and certificate.skill_id == problem.lesson_id
                 and certificate.equation == expected and verify_equation_certificate(certificate)
                 and answer is not None and answer * b == a)
    valid = (valid and isinstance(certificate, (FractionCertificate, EquationCertificate)) and answer == certificate.answer
             and task.kind == "entry" and task.prompt == prompt and task.explanation == explanation
             and task.hint == "Identify the missing amount, then use equal-sized fraction units."
             and task.labels == ("liters",) and not task.answer_formats and not task.answer_denominators
             and not task.answer_fraction_denominators and not task.answer_multiples and not task.one_to_one
             and task.decomposition_total is None and not task.row_equation
             and not task.collection and not task.collection_groups)
    if not valid:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")


def validate(problem: Assessment) -> None:
    from .domain_assessments import SCOPES as DOMAIN_SCOPES
    if problem.family in DOMAIN_SCOPES:
        from .domain_assessment_validation import validate_domain_assessment
        validate_domain_assessment(problem)
        return
    task = problem.task
    if task.cell_targets or task.column_labels or task.row_labels or task.reference_points or task.solution_relation:
        raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
    _validate_legacy_assessment(problem)


def _validate_legacy_assessment(problem: Assessment) -> None:
    task, p, family = problem.task, problem.parameters, problem.family
    if family == "fraction_area" and problem.stage == "independent":
        _validate_fraction_area_model(problem)
        return
    if family == "parity_pairs":
        _validate_parity_pairs(problem)
        return
    if family == "whole_fraction":
        _validate_whole_fraction(problem)
        return
    if family == "fraction_location":
        _validate_fraction_location(problem)
        return
    if family == "one_step":
        _validate_one_step(problem)
        return
    if family == "affine_equivalence":
        _validate_affine_equivalence(problem)
        return
    if family == "fraction_story":
        _validate_fraction_story(problem)
        return
    if family in ("linear", "two_sides"):
        _validate_linear_equation(problem)
        return
    if family == "decimal_place":
        _validate_decimal_place(problem)
        return
    if family == "decompose_whole":
        _validate_decompose_whole(problem)
        return
    if family == "make_ten_strategy":
        if len(p) == 3:
            a, b, c = p
            strategy_valid = (problem.lesson_id == "1.OA.B.3"
                     and problem.stage in ("independent", "application", "retention")
                     and 1 <= a <= 5 and a + b == 10 and 1 <= c <= 9 and c not in (a, b))
            if problem.stage == "independent":
                correct = f"{a} + {b} + {c} = 10 + {c}"
                choices = {correct, f"{a} + {b} + {c} = 10 + {c + 1}",
                           f"{a} + {c} = 10", f"{a} + {b} = 11"}
                strategy_valid = (strategy_valid and task.kind == "select"
                         and task.prompt == f"Which way correctly groups {a} + {b} + {c} to make ten?"
                         and len(task.cards) == 4 and set(task.cards) == choices and len(task.answer) == 1
                         and 0 <= task.answer[0] < len(task.cards)
                         and task.cards[task.answer[0]] == correct and not task.order_dependencies)
            elif problem.stage == "application":
                strategy_valid = (strategy_valid and task.kind == "entry"
                         and task.prompt == f"Tony packs groups of {a}, {b} and {c} shells. Pair {a} with another group to make ten."
                         and task.labels == ("other group in the pair", "group left over", "total")
                         and task.answers == (str(b), str(c), str(a + b + c))
                         and task.answer_formats == ("numeral",) * 3 and not task.answer_denominators
                         and not task.answer_multiples and not task.collection and not task.collection_groups
                         and not task.one_to_one and task.decomposition_total is None and not task.row_equation)
            else:
                steps = (f"{a} + {b} + {c}", f"({a} + {b}) + {c}", f"10 + {c}")
                strategy_valid = (strategy_valid and task.kind == "order"
                         and task.prompt == "Put the regrouping steps in order, starting with the three groups."
                         and len(task.cards) == 3 and set(task.cards) == set(steps)
                         and len(task.answer) == 3 and all(0 <= index < 3 for index in task.answer)
                         and tuple(task.cards[index] for index in task.answer) == steps
                         and not task.order_dependencies)
            if not strategy_valid:
                raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
            return
        a, b = p
        strategy_valid = (problem.lesson_id == "1.OA.B.3" and problem.stage in ("independent", "application", "retention")
                 and 2 <= a <= 9 and 2 <= b <= 9 and 10 < a + b <= 18)
        if problem.stage == "independent":
            strategy_valid = (strategy_valid and task.kind == "entry"
                     and task.prompt == f"Make ten to solve {a} + {b}. Split {b} into two parts."
                     and task.labels == (f"part added to {a} to make ten", f"part of {b} left over", "total")
                     and len(task.answers) == 3 and all(re.fullmatch(r"\d+", value) for value in task.answers)
                     and task.answer_formats == ("numeral",) * 3)
            if strategy_valid:
                first, second, result = map(int, task.answers)
                strategy_valid = a + first == 10 and first + second == b and result == a + b
        elif problem.stage == "application":
            strategy_valid = (strategy_valid and task.kind == "select"
                     and task.prompt == f"Tony packs {a} shells, then {b} more. Which strategy makes ten without changing the total?"
                     and len(task.cards) == 4 and len(set(task.cards)) == 4 and len(task.answer) == 1
                     and 0 <= task.answer[0] < len(task.cards) and not task.order_dependencies)
            if strategy_valid:
                first, second = 10 - a, a + b - 10
                expected_cards = {f"{a} + {first} + {second} = 10 + {second}",
                                  f"{a} + {first} + {second + 1} = 10 + {second + 1}",
                                  f"{a} + {first} + {second - 1} = 10 + {second - 1}",
                                  f"{a} + {b} = {a} + {first}"}
                equations = [re.fullmatch(r"(\d+) \+ (\d+)(?: \+ (\d+))? = (\d+) \+ (\d+)", card)
                             for card in task.cards]
                strategy_valid = set(task.cards) == expected_cards and all(equations)
                correct_indices: list[int] = []
                if strategy_valid:
                    for index, equation in enumerate(equations):
                        if equation is None:
                            raise ValueError("Invalid strategy equation")
                        x, y, z, right, remainder = equation.groups()
                        parts = tuple(int(value) for value in (x, y, z) if value is not None)
                        if (len(parts) == 3 and parts[0] == a and parts[1] + parts[2] == b
                                and parts[0] + parts[1] == 10 and int(right) == 10
                                and int(remainder) == parts[2]):
                            correct_indices.append(index)
                    strategy_valid = correct_indices == list(task.answer)
        else:
            strategy_valid = (strategy_valid and task.kind == "entry"
                     and task.prompt == "Use the related addition fact to find the difference."
                     and task.labels == (f"{a + b} - {a} = __",) and task.answers == (str(b),)
                     and task.answer_formats == ("numeral",))
        if task.kind == "entry":
            strategy_valid = (strategy_valid and not task.answer_denominators and not task.answer_multiples
                     and not task.collection and not task.collection_groups and not task.one_to_one
                     and task.decomposition_total is None and not task.row_equation)
        if not strategy_valid:
            raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
        return
    if family == "balance_equations":
        a, b, c, d = p
        total = a + b
        valid = (problem.lesson_id == "1.OA.D.7" and problem.stage in ("independent", "application", "retention")
                 and 1 <= a <= b and 1 <= c <= d and a < c and total == c + d and total <= 19)
        if problem.stage == "independent":
            equations = (f"{a} + {b} = {c} + {d}", f"{a} + {b} = {c} + {d + 1}")
            answers = ("true", "false")
            if (a + c) % 2:
                equations, answers = equations[::-1], answers[::-1]
            valid = (valid and task.kind == "entry" and task.prompt == "Write true or false for each equation."
                     and task.labels == equations and task.answers == answers and not task.answer_formats)
        elif problem.stage == "application":
            choices = {"Both sides have the same total", "Both sides have the same numbers",
                       "Only the left side needs a total", "The equal sign means add one"}
            valid = (valid and task.kind == "select"
                     and task.prompt == f"Tony packs {a} and {b} shells. Mia packs {c} and {d} shells. Why are their totals equal?"
                     and len(task.cards) == len(choices) and set(task.cards) == choices
                     and len(task.answer) == 1 and 0 <= task.answer[0] < len(task.cards)
                     and task.cards[task.answer[0]] == "Both sides have the same total"
                     and not task.order_dependencies)
        else:
            valid = (valid and task.kind == "entry"
                     and task.prompt == "Complete the equation so both sides have the same value."
                     and task.labels == (f"{a} + {b} = {c} + __",) and task.answers == (str(d),)
                     and task.answer_formats == ("numeral",))
        if task.kind == "entry":
            valid = (valid and not task.answer_denominators and not task.answer_multiples
                     and not task.collection and not task.collection_groups and not task.one_to_one
                     and task.decomposition_total is None and not task.row_equation)
        if not valid:
            raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
        return
    if family == "compare_three_digit":
        a, b = p
        comparison_valid = (problem.lesson_id == "2.NBT.A.4" and 100 <= a <= 999 and 100 <= b <= 999
                            and problem.stage in ("independent", "application", "retention"))
        if problem.stage == "independent":
            symbol = "<" if a < b else ">" if a > b else "="
            comparison_valid = (comparison_valid and task.kind == "entry"
                                and task.prompt == "Write <, >, or = to compare the numbers."
                                and task.labels == (f"{a} __ {b}",) and task.answers == (symbol,)
                                and not task.answer_formats and not task.answer_denominators
                                and not task.answer_multiples and not task.collection and not task.collection_groups
                                and not task.one_to_one and task.decomposition_total is None and not task.row_equation)
        else:
            if problem.stage == "application":
                match = re.fullmatch(
                    r"Tony has (\d+) hundreds, (\d+) tens and (\d+) ones\. "
                    r"Mia has (\d+) hundreds, (\d+) tens and (\d+) ones\. Who has more\?", task.prompt)
                digits = tuple(map(int, match.groups())) if match else ()
                comparison_valid = (comparison_valid and len(digits) == 6
                                    and digits == (a // 100, a // 10 % 10, a % 10,
                                                   b // 100, b // 10 % 10, b % 10))
                choices = {"Tony has more", "Mia has more", "They have equal amounts"}
                correct = "Tony has more" if a > b else "Mia has more" if a < b else "They have equal amounts"
            else:
                match = re.fullmatch(
                    r"Compare (\d+) and (\d+)\. Which place decides\? If they are equal, select equal\.", task.prompt)
                comparison_valid = (comparison_valid and match is not None
                                    and tuple(map(int, match.groups())) == (a, b))
                choices = {"hundreds", "tens", "ones", "equal"}
                correct = ("hundreds" if a // 100 != b // 100 else
                           "tens" if a // 10 % 10 != b // 10 % 10 else
                           "ones" if a % 10 != b % 10 else "equal")
            comparison_valid = (comparison_valid and task.kind == "select"
                                and len(task.cards) == len(choices) and set(task.cards) == choices
                                and len(task.answer) == 1 and 0 <= task.answer[0] < len(task.cards)
                                and task.cards[task.answer[0]] == correct and not task.order_dependencies)
        if not comparison_valid:
            raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
        return
    if family == "kindergarten_story":
        a, b = p
        whole = a + b
        variant = (whole * 7 + min(a, b) * 11) % 6
        variant = (variant + (1 if problem.stage == "application" else
                              2 if problem.stage == "retention" else 0)) % 6
        story_valid = (problem.lesson_id == "K.OA.A.2" and a >= 0 and b >= 0 and whole <= 10
                 and problem.stage in ("independent", "application", "retention"))
        if problem.stage == "application":
            patterns = (
                r"Tony sees (\d+) birds\. (\d+) more birds join\. How many birds are there now\?",
                r"Tony sees (\d+) birds\. More birds join until there are (\d+)\. How many birds joined\?",
                r"Tony has (\d+) shells and gives away (\d+)\. How many shells remain\?",
                r"Tony has (\d+) shells and gives some away\. (\d+) remain\. How many shells did he give away\?",
                r"Some birds are here\. (\d+) more birds join until there are (\d+)\. How many birds were there at first\?",
                r"Tony gives away (\d+) shells and has (\d+) left\. How many shells did he have at first\?",
            )
            instruction = ("Paint BLUE for the starting birds and GOLD for the birds that joined."
                           if variant in (0, 1, 4) else
                           "Paint BLUE for the shells left and GOLD for the shells given away.")
            match = re.fullmatch(patterns[variant] + " " + re.escape(instruction), task.prompt)
            numbers = tuple(map(int, match.groups())) if match else ()
            expected_numbers = ((a, b), (a, whole), (whole, a), (whole, a), (a, whole), (a, b))[variant]
            if len(numbers) == 2:
                first, second = numbers
                expected_counts = ((first, second) if variant == 0 else
                                   (first, second - first) if variant == 1 else
                                   (first - second, second) if variant == 2 else
                                   (second, first - second) if variant == 3 else
                                   (second - first, first) if variant == 4 else (second, first))
            else:
                expected_counts = (-1, -1)
            story_valid = (story_valid and numbers == expected_numbers and task.kind == "tiles"
                           and task.counts == expected_counts and (task.columns, task.rows) == (5, 2)
                           and task.layout == "rectangle" and not task.dynamic_grid
                           and not task.row_counts and not task.column_counts
                           and not task.vertical_split and not task.blue_tens_rows)
        elif problem.stage == "independent" and variant == 0:
            story_valid = (story_valid and task.prompt == "Group A and Group B join. How many dots are there altogether?"
                     and task.labels == ("dots altogether",) and task.answers == (str(whole),)
                     and task.collection_groups and len(task.collection) == 4
                     and all(len(row) == 5 and re.fullmatch(r"[x.]+", row) for row in task.collection)
                     and sum(row.count("x") for row in task.collection[:2]) == a
                     and sum(row.count("x") for row in task.collection[2:]) == b)
        else:
            prompt = ("Solve the equation. Write the missing amount." if problem.stage == "independent"
                      else "Find the missing amount in the equation.")
            patterns = (r"(\d+) \+ (\d+) = \?", r"(\d+) \+ \? = (\d+)",
                        r"(\d+) - (\d+) = \?", r"(\d+) - \? = (\d+)",
                        r"\? \+ (\d+) = (\d+)", r"\? - (\d+) = (\d+)")
            match = re.fullmatch(patterns[variant], task.labels[0]) if len(task.labels) == 1 else None
            numbers = tuple(map(int, match.groups())) if match else ()
            expected_numbers = ((a, b), (a, whole), (whole, a), (whole, a), (a, whole), (a, b))[variant]
            result = sum(numbers) if variant in (0, 5) and len(numbers) == 2 else (
                numbers[1] - numbers[0] if variant in (1, 4) and len(numbers) == 2 else
                numbers[0] - numbers[1] if len(numbers) == 2 else -1)
            story_valid = (story_valid and task.prompt == prompt and numbers == expected_numbers
                     and task.answers == (str(result),) and not task.collection and not task.collection_groups)
        if problem.stage != "application":
            story_valid = (story_valid and task.kind == "entry" and task.answer_formats == ("numeral",)
                           and not task.one_to_one and task.decomposition_total is None and not task.row_equation
                           and not task.answer_denominators and not task.answer_multiples)
        if not story_valid:
            raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
        return
    if family == "compare_numerals":
        a, b = p
        symbol = "<" if a < b else ">" if a > b else "="
        comparison_valid = (problem.lesson_id == "K.CC.C.7" and 0 <= a <= 10 and 0 <= b <= 10
                            and problem.stage in ("independent", "application", "retention"))
        if problem.stage == "retention":
            symbols = ("<", "=", ">")
            comparison_valid = (comparison_valid and task.kind == "select"
                                and task.prompt == "Select the true comparison."
                                and task.cards == tuple(f"{a} {item} {b}" for item in symbols)
                                and task.answer == (symbols.index(symbol),) and not task.order_dependencies)
        else:
            expected = ("equal" if a == b else str(max(a, b))) if problem.stage == "application" else symbol
            comparison_valid = (comparison_valid and task.kind == "entry" and task.answers == (expected,)
                                and not task.one_to_one and task.decomposition_total is None and not task.row_equation
                                and not task.answer_formats and not task.answer_denominators and not task.answer_multiples
                                and not task.collection and not task.collection_groups)
            if problem.stage == "application":
                comparison_valid = (comparison_valid and task.prompt == f"Tony sees route markers {a} and {b}. Write the greater numeral, or type equal if they are the same."
                                    and task.labels == ("greater numeral or equal",))
            else:
                comparison_valid = (comparison_valid and task.prompt == "Write <, >, or = to compare the numerals."
                                    and task.labels == (f"{a} __ {b}",))
        if not comparison_valid:
            raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
        return
    if family == "one_more":
        n, = p
        valid = (problem.lesson_id == "K.CC.B.4c" and 0 <= n <= 16
                 and problem.stage in ("independent", "application", "retention"))
        if problem.stage == "application":
            match = re.fullmatch(r"Show (\d+) starting counters in BLUE and one more counter in GOLD\.", task.prompt)
            valid = (valid and match is not None and int(match[1]) == n and task.kind == "tiles"
                     and (task.columns, task.rows) == (5, 4) and task.counts == (n, 1)
                     and task.layout == "rectangle" and not task.dynamic_grid
                     and not task.row_counts and not task.column_counts
                     and not task.vertical_split and not task.blue_tens_rows)
        else:
            valid = (valid and task.kind == "entry" and task.answers == (str(n + 1),)
                     and task.answer_formats == ("numeral",) and not task.one_to_one
                     and task.decomposition_total is None and not task.row_equation
                     and not task.answer_denominators and not task.answer_multiples)
            if problem.stage == "independent":
                valid = (valid and task.prompt == "Group A shows the starting dots; Group B shows one more dot. How many dots are there altogether?"
                         and task.labels == ("dots altogether",) and task.collection_groups
                         and len(task.collection) == 4
                         and all(len(row) == 8 and re.fullmatch(r"[x.]+", row) for row in task.collection)
                         and sum(row.count("x") for row in task.collection[:2]) == n
                         and sum(row.count("x") for row in task.collection[2:]) == 1)
            else:
                match = re.fullmatch(r"There are (\d+) dots\. One more dot joins\. How many dots are there now\?", task.prompt)
                valid = (valid and match is not None and int(match[1]) == n
                         and task.labels == ("dots now",) and not task.collection and not task.collection_groups)
        if not valid:
            raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
        return
    if family == "sort_groups":
        _validate_sort_groups(problem)
        return
    if family == "cardinality":
        n, = p
        valid = (problem.lesson_id == "K.CC.B.4b" and 1 <= n <= 20
                 and problem.stage in ("independent", "application", "retention"))
        if problem.stage == "application":
            match = re.fullmatch(
                r"Tony counts each shell once and ends at (\d+)\. He moves the same shells without adding or removing any\. How many are there now\?",
                task.prompt)
            valid = (valid and match is not None and int(match[1]) == n and task.kind == "entry"
                     and task.labels == ("shells now",) and task.answers == (str(n),)
                     and task.answer_formats == ("numeral",) and not task.collection
                     and not task.collection_groups)
        elif problem.stage == "retention":
            match = re.fullmatch(r"A set was counted once\. The last count was (\d+)\. Paint that many BLUE tiles\.",
                                 task.prompt)
            valid = (valid and match is not None and int(match[1]) == n and task.kind == "tiles"
                     and (task.columns, task.rows) == (5, 4) and task.counts == (n,)
                     and task.layout == "rectangle" and not task.dynamic_grid
                     and not task.row_counts and not task.column_counts
                     and not task.vertical_split and not task.blue_tens_rows)
        else:
            valid = (valid and task.kind == "entry"
                     and task.prompt == "Count the dots once. What number tells how many are in the whole set?"
                     and task.labels == ("dots in the set",) and task.answers == (str(n),)
                     and task.answer_formats == ("numeral",) and not task.collection_groups
                     and len(task.collection) == 4
                     and all(len(row) == 5 and re.fullmatch(r"[x.]+", row) for row in task.collection)
                     and sum(row.count("x") for row in task.collection) == n)
        if task.kind == "entry":
            valid = (valid and not task.one_to_one and task.decomposition_total is None and not task.row_equation
                     and not task.answer_denominators and not task.answer_multiples)
        if not valid:
            raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
        return
    if family == "count_collection":
        n, = p
        valid = (problem.lesson_id == "K.CC.B.5" and 1 <= n <= 20
                 and problem.stage in ("independent", "application", "retention"))
        if problem.stage == "application":
            match = re.fullmatch(r"Help Tony prepare (\d+) counters\. Paint exactly (\d+) BLUE tiles\.", task.prompt)
            valid = (valid and match is not None and tuple(map(int, match.groups())) == (n, n)
                     and task.kind == "tiles" and (task.columns, task.rows) == (5, 4)
                     and task.counts == (n,) and task.layout == "rectangle" and not task.dynamic_grid
                     and not task.row_counts and not task.column_counts
                     and not task.vertical_split and not task.blue_tens_rows)
        else:
            prompt = ("Count the dots in the rows. Write how many as a numeral."
                      if problem.stage == "independent" else
                      "Count the dots in this collection. Write how many as a numeral.")
            rows, columns = (5, 6) if problem.stage == "retention" and n <= 10 else (4, 5)
            valid = (valid and task.kind == "entry" and task.prompt == prompt
                     and task.labels == ("objects",) and task.answers == (str(n),)
                     and task.answer_formats == ("numeral",) and not task.collection_groups
                     and not task.one_to_one and task.decomposition_total is None and not task.row_equation
                     and not task.answer_denominators and not task.answer_multiples
                     and len(task.collection) == rows
                     and all(len(row) == columns and re.fullmatch(r"[x.]+", row) for row in task.collection)
                     and sum(row.count("x") for row in task.collection) == n)
        if not valid:
            raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
        return
    if family == "compare_groups":
        a, b = p
        comparison = "more" if a > b else "fewer" if a < b else "equal"
        valid = (problem.lesson_id == "K.CC.C.6" and 0 <= a <= 10 and 0 <= b <= 10
                 and problem.stage in ("independent", "application", "retention")
                 and task.kind == "entry" and task.answers == (comparison,)
                 and not task.one_to_one and task.decomposition_total is None and not task.row_equation
                 and not task.answer_formats and not task.answer_denominators and not task.answer_multiples)
        if problem.stage == "application":
            match = re.fullmatch(r"Tony has (\d+) shells and Mia has (\d+) shells\. Does Tony have more, fewer, or an equal number\?", task.prompt)
            valid = (valid and match is not None and tuple(map(int, match.groups())) == (a, b)
                     and task.labels == ("Tony has: more, fewer, or equal",) and not task.collection
                     and not task.collection_groups)
        else:
            valid = (valid and task.prompt == "The top two rows show Group A; the bottom two rows show Group B. Does A have more, fewer, or an equal number?"
                     and task.labels == ("A has: more, fewer, or equal",)
                     and task.collection_groups and len(task.collection) == 4
                     and all(len(row) == 5 and re.fullmatch(r"[x.]+", row) for row in task.collection)
                     and sum(row.count("x") for row in task.collection[:2]) == a
                     and sum(row.count("x") for row in task.collection[2:]) == b)
        if not valid:
            raise ValueError(f"Independent mathematics check failed: {problem.lesson_id}/{problem.stage}")
        return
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
        prompt = (f"A blue ribbon is {a}/{b} meter long and a red ribbon is {c}/{d} meter long. "
                  "Compare the blue length to the red length using <, >, or =.") if problem.stage == "application" else (
                  f"For the same whole, compare {a}/{b} and {c}/{d} using <, >, or =.")
        if (task.kind != "entry" or task.prompt != prompt or task.answers != (expected,)
                or not verify_fraction_comparison_certificate(problem.certificate, problem.lesson_id, p)):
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
        columns, rows = a * (tile_denominator // b), c * (tile_denominator // d)
        if problem.stage == "application":
            prompt = (f"A rectangular garden is {a}/{b} meter by {c}/{d} meter. "
                      f"It is tiled with squares of side 1/{tile_denominator} meter. "
                      "How many squares cover it, and what is its area in square meters?")
            labels = ("squares", "square meters")
        else:
            prompt = (f"A rectangle is covered by {rows} rows of {columns} squares, each with side "
                      f"1/{tile_denominator} unit. How many squares cover it, and what is its area in square units?")
            labels = ("squares", "square units")
        valid = (task.kind == "entry" and len(answers) == 2
                 and problem.stage in ("application", "retention") and task.prompt == prompt and task.labels == labels
                 and answers[0] == side_product * tile_denominator**2
                 and answers[1] == side_product
                 and verify_fraction_product_certificate(problem.certificate, problem.lesson_id, p))
    elif family in ("equivalent", "equivalent_grade3"):
        n, d, target = p
        grade3 = family == "equivalent_grade3"
        domain_valid = (0 < n <= d and d in (2, 3, 4, 6, 8)
                        and target in (2, 3, 4, 6, 8) and target > d and target % d == 0
                        and problem.lesson_id == "3.NF.A.3b") if grade3 else (
                            0 < n < d < target <= 12 and target % d == 0)
        if problem.stage == "independent":
            match = re.fullmatch(
                r"Tony needs (\d+)/(\d+) of a ribbon\. Paint that amount on strip A, "
                r"then paint the same amount on strip B\. Both strips are the same-sized whole\. "
                r"Strip A has (\d+) equal parts; strip B has (\d+) equal parts\. Start at the left\.", task.prompt)
            valid = (match is not None and tuple(map(int, match.groups())) == (n, d, d, target)
                     and domain_valid
                     and task.kind == "tiles" and task.columns == target and task.rows == 2
                     and task.strip_partitions == (d, target) and len(task.row_counts) == 2
                     and task.row_counts[0] == task.row_counts[1]
                     and task.row_counts[0]*d == n*target
                     and task.counts == (sum(task.row_counts),)
                     and not task.dynamic_grid and not task.column_counts and task.layout == "rectangle")
        elif problem.stage == "application":
            prompt = re.fullmatch(
                r"Tony compares two same-sized ribbons\. Arrange an explanation of why "
                r"(\d+)/(\d+) of a ribbon equals (\d+)/(\d+) of a ribbon\.", task.prompt)
            patterns = (
                r"Start with (\d+) of (\d+) equal parts of the whole\.",
                r"Split every original part into (\d+) equal smaller parts\.",
                r"The whole has (\d+) parts and the selected amount has (\d+) parts\.",
                r"The amount and the whole did not change, so (\d+)/(\d+) = (\d+)/(\d+)\.",
            )
            matches = ([re.fullmatch(pattern, card) for pattern, card in zip(patterns, task.cards)]
                       if len(task.cards) == len(patterns) else [])
            valid = (domain_valid and task.kind == "order" and prompt is not None
                     and len(matches) == 4 and all(match is not None for match in matches)
                     and task.answer == (0, 1, 2, 3)
                     and task.order_dependencies == ((0, 2), (1, 2), (2, 3)))
            if valid and prompt is not None and all(match is not None for match in matches):
                start, split, result, conclusion = matches
                assert start is not None and split is not None and result is not None and conclusion is not None
                count, whole = map(int, start.groups())
                factor = int(split[1])
                parts, selected = map(int, result.groups())
                valid = (tuple(map(int, prompt.groups())) == (n, d, selected, target)
                         and (count, whole) == (n, d) and parts == target
                         and parts == whole * factor and selected == count * factor
                         and tuple(map(int, conclusion.groups())) == (n, d, selected, target))
        elif problem.stage == "retention":
            allowed = (2, 3, 4, 6, 8) if grade3 else (2, 3, 4, 5, 6, 8, 10, 12, 100)
            prompt = (f"Write a fraction equal to {n}/{d} using a different denominator. "
                      f"Choose a denominator from {', '.join(map(str, allowed))}.")
            exemplar = re.fullmatch(r"(\d+)/(\d+)", task.answers[0]) if len(task.answers) == 1 else None
            valid = (domain_valid and task.prompt == prompt and task.kind == "entry"
                     and task.labels == ("Equivalent fraction",) and task.answer_formats == ("fraction",)
                     and task.answer_fraction_denominators == tuple(value for value in allowed if value != d)
                     and not task.answer_denominators and not task.answer_multiples and exemplar is not None
                     and int(exemplar[2]) == target and int(exemplar[1])*d == n*target)
        else:
            valid = len(answers) == 1 and answers[0]*d == n*target
        valid = valid and verify_fraction_equivalence_certificate(problem.certificate, problem.lesson_id, p)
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
                valid = valid and validate_fraction_arithmetic("fraction_add", p, task)
                valid = valid and verify_fraction_sum_certificate(problem.certificate, problem.lesson_id, p)
                valid = valid and isinstance(problem.certificate, FractionCertificate) and value == problem.certificate.answer
            elif family == "fraction_divide":
                left, right = Fraction(a, b), Fraction(c, d)
                prompt = (f"A ribbon is {left} meters long. One piece-length is {right} meters. "
                          "How many piece-lengths?" if problem.stage == "application"
                          else f"Compute ({left}) / ({right}).")
                valid = (task.kind == "entry" and task.prompt == prompt and task.labels == ("Value",)
                         and validate_fraction_arithmetic("fraction_divide", p, task)
                         and verify_fraction_quotient_certificate(problem.certificate, problem.lesson_id, p)
                         and isinstance(problem.certificate, FractionCertificate) and value == problem.certificate.answer)
            elif op == 0:
                valid = value*b*d == a*c
            else:
                valid = value*c*b == a*d
    elif family == "fraction_times":
        n, d, whole = p
        prompt = (f"Each of {whole} projects needs {n}/{d} meter of ribbon. Total meters?"
                  if problem.stage == "application" else f"Find ({n}/{d}) * {whole}.")
        valid = (task.kind == "entry" and task.prompt == prompt and task.labels == ("Value",)
                 and len(answers) == 1 and answers[0]*d == sum(n for _ in range(whole))
                 and validate_fraction_arithmetic("fraction_times", p, task)
                 and verify_fraction_product_certificate(problem.certificate, problem.lesson_id, (n, d, whole, 1)))
    elif family == "volume":
        a, b, c = p
        layer = sum(a for _ in range(b))
        valid = answers == (Fraction(sum(layer for _ in range(c))),)
    elif family == "rate":
        n, total = p
        valid = len(answers) == (2 if problem.stage == "application" else 1) and answers[0]*n == total
        if valid and len(answers) == 2:
            valid = answers[1]*n == total*(n+1)
    elif family == "signed_sum":
        a, b, c, d = p
        valid = len(answers) == 1 and answers[0]*d-a-b == c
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
