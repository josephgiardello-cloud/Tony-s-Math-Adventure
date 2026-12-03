"""Reproducible, bounded checks of authored course content.

Run ``py -m curriculum.quality`` (or ``python -m curriculum.quality``);
``--json`` emits a machine-readable report. This is not a curriculum,
pedagogy, standards-completion, or Mathematical Practices certification.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter
from dataclasses import asdict, dataclass
from fractions import Fraction
import json
from pathlib import Path
import re
import sys
from typing import Iterable

from .audit import load_audit
from .core import normalize_answer, numeric_value  # pyright: ignore[reportUnknownVariableType]
from .course import CourseLesson, Response, TASK_STAGES, Task, check, load_course
from .extension_scope import ALGEBRA_I
from .standards import LEAF_STANDARDS
from .assessments import (BINDINGS, PARAMETER_STAGES, SCOPES, binding_for, build,
                          difficulty_level, parameter_pool)
from .authored_validation import validate_authored
from .expansion import validate_lesson_expansions


@dataclass(frozen=True)
class Finding:
    severity: str
    code: str
    message: str
    lesson: str = ""
    stage: str = ""


@dataclass(frozen=True)
class Report:
    counts: dict[str, int]
    findings: tuple[Finding, ...]
    limitations: tuple[str, ...]

    @property
    def has_errors(self) -> bool:
        return any(f.severity == "error" for f in self.findings)

    def to_dict(self) -> dict[str, object]:
        return {"counts": self.counts, "findings": [asdict(f) for f in self.findings],
                "limitations": list(self.limitations), "has_errors": self.has_errors}


def witness(task: Task) -> Response:
    """Construct an example response using the workspace's bounded controls."""
    entries: list[str] = []
    for index, answer in enumerate(task.answers):
        # Equivalent canonical numeric/text spellings can be entered on the keypad.
        number: Fraction | None = numeric_value(answer)
        candidate = (answer if (task.answer_denominators and task.answer_denominators[index]) or
                     (task.answer_formats and task.answer_formats[index] != "any")
                     else str(number) if number is not None else str(normalize_answer(answer)))
        entries.append(candidate)
    response = Response(entries=entries, indices=list(task.answer), points=list(task.points),
                        positions=list(task.values), heights=list(task.heights),
                        sequence=list(task.sequence), denominator=task.denominator,
                        columns=task.columns, rows=task.rows)
    if task.solution_relation:
        response.entries = ["left" if task.solution_relation.startswith("<") else "right",
                            "closed" if "=" in task.solution_relation else "open"]
    if task.kind == "tiles":
        if task.cell_targets:
            response.cells = {(x, y): value for y in range(task.rows) for x in range(task.columns)
                              if (value := task.cell_targets[y * task.columns + x])}
            return response
        if task.fraction_area_model:
            width, height = task.fraction_area_model
            response.cells = {(x, y): (3 if x < width and y < height else 1 if x < width else 2)
                              for y in range(task.rows) for x in range(task.columns)
                              if x < width or y < height}
            return response
        if task.vertical_split:
            response.cells = {(x, y): 1 if x < task.columns // 2 else 2
                              for y in range(task.rows) for x in range(task.columns)}
            return response
        cells: list[tuple[int, int]] = []
        if task.row_counts and task.column_counts:
            remaining = list(task.column_counts)
            for y in sorted(range(task.rows), key=lambda row: task.row_counts[row], reverse=True):
                selected = sorted(range(task.columns), key=lambda x: remaining[x], reverse=True)[:task.row_counts[y]]
                for x in selected:
                    remaining[x] -= 1
                    cells.append((x, y))
        elif task.row_counts:
            cells = [(x, y) for y, count in enumerate(task.row_counts) for x in range(count)]
        elif task.column_counts:
            cells = [(x, y) for x, count in enumerate(task.column_counts) for y in range(count)]
        else:
            cells = [(x, y) for y in range(task.rows) for x in range(task.columns)][:sum(task.counts)]
        colors = [color for color, count in enumerate(task.counts, 1) for _ in range(count)]
        response.cells = dict(zip(cells, colors))
    return response


_KEYPAD = set("abcdefghijklmnopqrstuvwxyz0123456789-/.+=<>:,()*^[] ")


def witness_is_constructible(task: Task, response: Response) -> bool:
    """Check the relevant UI limits, in addition to the actual assessment."""
    if task.kind == "entry":
        if any(len(entry) > 120 or not set(entry.lower()) <= _KEYPAD for entry in response.entries):
            return False
    elif task.kind in ("select", "order"):
        if not 1 <= len(task.cards) <= 8 or any(not 0 <= i < len(task.cards) for i in response.indices):
            return False
    elif task.kind == "tiles":
        if not (1 <= task.columns <= 12 and 1 <= task.rows <= 10
                and 1 <= len(task.counts) <= 3 and task.layout in ("rectangle", "circle")):
            return False
        if any(not (0 <= x < task.columns and 0 <= y < task.rows and 1 <= color <= len(task.counts))
               for (x, y), color in response.cells.items()):
            return False
    elif task.kind == "plot":
        if len(task.bounds) != 4 or len(response.points) > 8:
            return False
        x0, x1, y0, y1 = task.bounds
        if x0 >= x1 or y0 >= y1 or any(type(x) is not int or type(y) is not int
                or not (x0 <= x <= x1 and y0 <= y <= y1) for x, y in response.points):
            return False
        if len(set(response.points)) != len(response.points):
            return False
    elif task.kind in ("number_line", "box_plot", "dot_plot"):
        if not (1 <= task.denominator <= 12 and task.minimum < task.maximum):
            return False
        limit = 40 if task.kind == "dot_plot" else 8
        denominator = response.denominator if task.partition else task.denominator
        if (not 1 <= denominator <= 12 or len(response.positions) > limit or any(
                not task.minimum <= value <= task.maximum
                or (value * denominator).denominator != 1 for value in response.positions)):
            return False
        if task.kind == "dot_plot" and any(count > 8 for count in Counter(response.positions).values()):
            return False
        if task.kind == "number_line" and len(set(response.positions)) != len(response.positions):
            return False
    elif task.kind == "bars":
        if not (1 <= len(task.labels) <= 8 and 1 <= task.maximum <= 20
                and len(response.heights) == len(task.labels)
                and all(type(value) is int and 0 <= value <= task.maximum for value in response.heights)):
            return False
    elif task.kind == "sequence":
        if len(response.sequence) > 120 or any(len(str(term)) > 20 for term in response.sequence):
            return False
    else:
        return False
    return check(task, response)


def _expression(task: Task) -> str | None:
    if task.kind != "entry" or len(task.answers) != 1 or not task.prompt.startswith("Compute "):
        return None
    expr = task.prompt[8:].strip()
    if expr.endswith("."):
        expr = expr[:-1]
    expr = expr.translate(str.maketrans({"−": "-", "×": "*", "÷": "/"})).replace(",", "")
    expr = re.sub(r"\)\s*\(", ")*(", expr)
    expr = re.sub(r"(?<=\d)\s*\(", "*(", expr)
    return expr if len(expr) <= 200 and re.fullmatch(r"[0-9.\s*/()+-]+", expr) else None


def _calculate(expression: str) -> Fraction:
    tree = ast.parse(expression, mode="eval")

    def visit(node: ast.AST) -> Fraction:
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            literal = ast.get_source_segment(expression, node)
            if literal is None:
                raise ValueError("Missing number")
            return Fraction(literal)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp):
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right
        raise ValueError("Unsupported arithmetic syntax")

    return visit(tree)


def validate_lessons(lessons: Iterable[CourseLesson], *, full_inventory: bool = False) -> Report:
    """Validate parsed lessons. Set full_inventory only for a complete course."""
    lessons = tuple(lessons)
    findings: list[Finding] = []
    counts: Counter[str] = Counter(lessons=len(lessons), tasks=0, arithmetic_checked=0,
                                   arithmetic_unchecked=0, arithmetic_invalid=0,
                                   constructible_exemplars=0, authored_oracle_checked=0,
                                   authored_oracle_unchecked=0, authored_oracle_mismatches=0,
                                   authored_math_checked=0, authored_math_unchecked=0)

    def add(severity: str, code: str, message: str, lesson: str = "", stage: str = "") -> None:
        findings.append(Finding(severity, code, message, lesson, stage))

    if full_inventory:
        expected = ({s.id for s in LEAF_STANDARDS}
                    | {f"ENRICH.{grade}" for grade in ("K", *range(1, 9))}
                    | {"ALG." + key for unit in ALGEBRA_I for key in unit.standards})
        ids = Counter(lesson.id for lesson in lessons)
        for key in sorted(expected - ids.keys()):
            add("error", "missing_lesson", "Expected lesson is missing.", key)
        for key in sorted(ids.keys() - expected):
            add("error", "unexpected_lesson", "Unexpected lesson ID.", key)
        for key, count in sorted(ids.items()):
            if count > 1:
                add("error", "duplicate_lesson", f"Lesson ID occurs {count} times.", key)
        counts["expected_lessons"] = len(expected)
        counts["mapped_leaf_lessons"] = sum(s.id in ids for s in LEAF_STANDARDS)
        counts["expected_leaf_lessons"] = len(LEAF_STANDARDS)

    for lesson in lessons:
        if not lesson.misconception.strip():
            add("error", "missing_misconception", "Misconception text is absent.", lesson.id)
        if not lesson.support_note.strip():
            add("error", "missing_scope_note", "Scope limitation is absent.", lesson.id)
        signatures: dict[tuple[str, str], str] = {}
        constructions: dict[str, str] = {}
        for stage in TASK_STAGES:
            task = lesson.task(stage)
            counts["tasks"] += 1
            counts[f"kind_{task.kind}"] += 1
            if not task.hint.strip():
                add("error", "missing_hint", "Hint text is absent.", lesson.id, stage)
            signature = (task.kind, " ".join(task.prompt.casefold().split()))
            if signature in signatures:
                add("warning", "repeated_prompt", f"Same normalized prompt and kind as {signatures[signature]}; review task distinctness.", lesson.id, stage)
            else:
                signatures[signature] = stage
            if task.kind != "entry":
                construction = asdict(task)
                for key in ("prompt", "hint", "explanation"):
                    construction.pop(key)
                fingerprint = repr(construction)
                if fingerprint in constructions:
                    add("review", "repeated_construction", f"Same non-entry construction as {constructions[fingerprint]}; review whether contexts and assessment are genuinely distinct.", lesson.id, stage)
                else:
                    constructions[fingerprint] = stage
            try:
                response = witness(task)
                accepted = check(task, response)
                if not accepted:
                    add("error", "exemplar_rejected", "The constructed exemplar is rejected by the course grader.", lesson.id, stage)
                elif not witness_is_constructible(task, response):
                    add("review", "exemplar_ui_unverified", "The constructed exemplar is not representable by the bounded workspace controls; another accepted response may exist.", lesson.id, stage)
                else:
                    counts["constructible_exemplars"] += 1
            except (ValueError, ZeroDivisionError, IndexError) as error:
                add("error", "exemplar_error", f"Cannot construct or grade exemplar: {error}", lesson.id, stage)

            arithmetic_checked = False
            expr = _expression(task)
            if expr is not None:
                try:
                    result = _calculate(expr)
                except ZeroDivisionError:
                    add("error", "arithmetic_division_by_zero", "Compute expression divides by zero.", lesson.id, stage)
                    counts["arithmetic_invalid"] += 1
                    arithmetic_checked = True
                except (ValueError, SyntaxError, OverflowError):
                    counts["arithmetic_unchecked"] += 1
                    counts[f"arithmetic_unchecked_{task.kind}"] += 1
                    add("review", "arithmetic_unsupported", "Compute expression has unsupported or malformed syntax.", lesson.id, stage)
                else:
                    answer: Fraction | None = numeric_value(task.answers[0])
                    if answer is None:
                        counts["arithmetic_unchecked"] += 1
                        counts[f"arithmetic_unchecked_{task.kind}"] += 1
                        add("review", "arithmetic_unsupported", "The authored answer is not a supported numeric value.", lesson.id, stage)
                    elif answer != result:
                        arithmetic_checked = True
                        counts["arithmetic_checked"] += 1
                        add("error", "arithmetic_mismatch", f"Compute expression evaluates to {result}; authored answer is {task.answers[0]!r}.", lesson.id, stage)
                    else:
                        arithmetic_checked = True
                        counts["arithmetic_checked"] += 1
            else:
                counts["arithmetic_unchecked"] += 1
                counts[f"arithmetic_unchecked_{task.kind}"] += 1
                if task.prompt.startswith("Compute "):
                    add("review", "arithmetic_unsupported",
                        "Compute prompt is outside the supported single-answer numeric expression grammar.", lesson.id, stage)

            independent = validate_authored(task)
            if independent is None:
                counts["authored_oracle_unchecked"] += 1
                counts[f"authored_oracle_unchecked_{task.kind}"] += 1
            else:
                counts["authored_oracle_checked"] += 1
                counts[f"authored_oracle_{independent.family}"] += 1
                if not independent.valid:
                    counts["authored_oracle_mismatches"] += 1
                    add("error", "authored_answer_mismatch", independent.detail, lesson.id, stage)

            if arithmetic_checked or independent is not None:
                counts["authored_math_checked"] += 1
            else:
                counts["authored_math_unchecked"] += 1
                add("review", "authored_math_unchecked",
                    "No independent mathematical oracle covers this complete authored task.", lesson.id, stage)

            if task.kind == "entry" and task.answers and task.hint.strip():
                # Literal full-answer matches are only a review signal; hints can
                # legitimately mention a number or repeat a quantity from the prompt.
                if all(re.search(r"(?<!\w)" + re.escape(answer.strip()) + r"(?!\w)",
                                 task.hint, re.IGNORECASE) for answer in task.answers):
                    add("review", "possible_hint_solution", "Hint literally contains every authored entry answer; assess whether it gives away the solution.", lesson.id, stage)

        add("review", "instruction_unchecked", "HUMAN REVIEW: mathematical prose, examples, hint usefulness, misconceptions, scope, grade appropriateness and transfer/retention distinctness are not proved by these checks.", lesson.id)

    return Report(dict(sorted(counts.items())), tuple(findings), (
        "Coverage counts lesson IDs, not coverage of every standard clause or Mathematical Practice; no completion is awarded.",
        "Compute arithmetic counts cover only single-answer 'Compute ' prompts. The separate authored oracle checks tasks within a bounded grammar; unsupported or ambiguous wording remains unchecked.",
        "Oracle checks establish only agreement with recognized explicit prompt mathematics, not instructional prose, answer completeness, hidden assumptions or every alternative construction.",
        "An accepted constructible exemplar tests the grader and bounded response representation, not whether the exemplar answers the prompt correctly or whether UI events/rendering work.",
        "Distinct normalized prompts are not proof of distinct problems, independent transfer, delayed retention, or instructional quality. Equal answers alone are not duplicate tasks.",
        "Literal hint-answer matches are possible leaks, not proof; equivalent or indirect leaks may be missed.",
    ))


def validate_generated(lessons: Iterable[CourseLesson]) -> Report:
    counts: Counter[str] = Counter(fresh_lessons=0, fresh_distinct_mathematics=0,
                                   fresh_stage_forms_checked=0, fresh_constructible=0, authored_only_lessons=0)
    findings: list[Finding] = []
    for lesson in lessons:
        binding = binding_for(lesson)
        if binding is None:
            counts["authored_only_lessons"] += 1
            if lesson.id in BINDINGS:
                findings.append(Finding("error", "stale_generator_binding",
                    "Lesson content changed; fresh generation is disabled until explicit re-review.", lesson.id))
            continue
        pool = parameter_pool(lesson.id)
        counts["fresh_lessons"] += 1
        levels = Counter(difficulty_level(binding.family, parameters) for parameters in pool)
        for level in (1, 2, 3):
            counts[f"difficulty_{level}_forms"] += levels[level]
        amount_count = (len({Fraction(n, d) for n, d, _ in pool})
                        if binding.family in ("equivalent", "equivalent_grade3") else len(pool))
        counts["fresh_distinct_mathematics"] += amount_count
        scope_count = (f"{len(pool)} parameter forms, covering {amount_count} distinct source amounts"
                       if binding.family in ("equivalent", "equivalent_grade3")
                       else f"{len(pool)} mathematical forms")
        findings.append(Finding("review", "fresh_subset",
            f"Finite fresh scope: {SCOPES[binding.family]}; {scope_count} shared across three stages. "
            "This is not full-lesson or instructional validation.", lesson.id))
        for stage in PARAMETER_STAGES:
            for parameters in pool:
                try:
                    instance = build(lesson, stage, parameters)
                    counts["fresh_stage_forms_checked"] += 1
                    if witness_is_constructible(instance.task, witness(instance.task)):
                        counts["fresh_constructible"] += 1
                    else:
                        findings.append(Finding("error", "fresh_unconstructible",
                            f"Generated parameters {parameters} have no verified constructible exemplar.", lesson.id, stage))
                except (ValueError, ZeroDivisionError, IndexError) as error:
                    findings.append(Finding("error", "fresh_invalid", f"{parameters}: {error}", lesson.id, stage))
    return Report(dict(counts), tuple(findings), (
        "Fresh answers are checked by a separate exact-arithmetic/property oracle over their finite reviewed domains; "
        "this does not verify instructional prose, broad transfer or learning outcomes.",
        "Stage/context changes and equivalent commutative expressions are not new mathematics; domains are shared across stages and can exhaust.",
    ))


def run_quality(directory: Path | None = None) -> Report:
    """Load both independent inventories and report structural errors without a traceback."""
    try:
        lessons = load_course(directory)
    except (OSError, ValueError, UnicodeError) as error:
        return Report({}, (Finding("error", "course_load", str(error)),),
                      ("Course validation did not run because the course could not be loaded.",))
    report = validate_lessons(lessons, full_inventory=True)
    expansion_errors = validate_lesson_expansions(lessons)
    if expansion_errors:
        findings = list(report.findings)
        findings.extend(Finding("error", "lesson_expansion_contract", error)
                        for error in expansion_errors)
        report = Report(report.counts, tuple(findings), report.limitations)
    fresh = validate_generated(lessons)
    report = Report(dict(report.counts, **fresh.counts), report.findings + fresh.findings,
                    report.limitations + fresh.limitations)
    try:
        # The independent audit has its own files and source references.
        entries = load_audit(directory)
    except (OSError, ValueError, UnicodeError, SyntaxError) as error:
        return Report(report.counts, report.findings + (Finding("error", "audit_load", str(error)),),
                      report.limitations)
    from learning import CATALOG
    from learning_graph import build_learning_graph

    try:
        build_learning_graph(lessons, entries, CATALOG)
    except ValueError as error:
        return Report(report.counts, report.findings + (Finding("error", "learning_graph", str(error)),),
                      report.limitations)
    counts = dict(report.counts)
    counts["audit_leaf_entries"] = len(entries)
    counts["audit_entries_without_legacy_practice"] = sum(not entry.practice_skills for entry in entries)
    findings = report.findings + (
        Finding("warning", "legacy_practice_gaps",
                f"{counts['audit_entries_without_legacy_practice']} audited leaves have no mapped legacy practice; lesson presence does not close their scope gaps."),
        Finding("review", "standards_and_practices_unchecked",
                "HUMAN REVIEW: the independent audit identifies incomplete content scope and Mathematical Practice rubrics; mappings do not establish completion."),
    )
    return Report(counts, findings, report.limitations)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of human-readable text")
    parser.add_argument("--directory", type=Path, help="Directory containing course and audit JSON files")
    args = parser.parse_args(argv)
    report = run_quality(args.directory)
    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=True, indent=2))
    else:
        print("Curriculum quality: " + ("ERRORS" if report.has_errors else "no machine-detected errors"))
        print("Counts: " + ", ".join(f"{key}={value}" for key, value in report.counts.items()))
        for finding in report.findings:
            location = ":".join(part for part in (finding.lesson, finding.stage) if part)
            print(f"{finding.severity.upper()} {finding.code} {location}: {finding.message}")
        for limit in report.limitations:
            print("UNCHECKED: " + limit)
    return 1 if report.has_errors else 0


if __name__ == "__main__":
    sys.exit(main())
