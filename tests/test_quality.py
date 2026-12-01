from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from curriculum.audit import AUDIT_FILES
from curriculum.assessments import BINDINGS
from curriculum.authored_validation import Check, validate_authored
from curriculum.course import COURSE_FILES, TASK_STAGES, CourseLesson, Response, Task, check, load_course
from curriculum.quality import Report, run_quality, validate_lessons, witness, witness_is_constructible
from course_progress import CourseProgress


ROOT = Path(__file__).resolve().parent.parent


class QualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lessons = load_course()
        cls.lesson = cls.lessons[0]

    def report_for(self, task: Task) -> Report:
        return validate_lessons((replace(self.lesson, independent=task),))

    def require_check(self, task: Task) -> Check:
        result = validate_authored(task)
        if result is None:
            self.fail(f"No independent check for {task.prompt!r}")
        return result

    def test_inventory_and_reachability_are_measured_without_completion_claims(self) -> None:
        report = run_quality()
        self.assertFalse(report.has_errors)
        self.assertEqual(report.counts["lessons"], 356)
        self.assertEqual(report.counts["tasks"], 1424)
        self.assertEqual(report.counts["constructible_exemplars"], 1424)
        self.assertEqual(report.counts["mapped_leaf_lessons"], 287)
        self.assertEqual(report.counts["audit_leaf_entries"], 287)
        self.assertEqual(report.counts["arithmetic_checked"] + report.counts["arithmetic_unchecked"]
                         + report.counts["arithmetic_invalid"], 1424)
        self.assertGreater(report.counts["arithmetic_unchecked"], 0)
        self.assertEqual(report.counts["authored_oracle_checked"] + report.counts["authored_oracle_unchecked"], 1424)
        self.assertEqual(report.counts["authored_math_checked"] + report.counts["authored_math_unchecked"], 1424)
        self.assertGreater(report.counts["authored_oracle_checked"], 61)
        self.assertEqual(report.counts["authored_oracle_mismatches"], 0)
        self.assertEqual(sum(f.code == "authored_math_unchecked" for f in report.findings),
                         report.counts["authored_math_unchecked"])
        self.assertTrue(any(f.code == "legacy_practice_gaps" for f in report.findings))
        self.assertTrue(any(f.code == "standards_and_practices_unchecked" for f in report.findings))

    def test_arithmetic_exact_and_detects_wrong_answer_and_zero_division(self) -> None:
        original = self.lesson.application
        valid = replace(original, prompt="Compute (1/3) ÷ 4.", labels=("result",),
                        answers=("1/12",))
        self.assertFalse(self.report_for(valid).has_errors)
        bad = replace(valid, answers=("1/4",))
        self.assertIn("arithmetic_mismatch", {f.code for f in self.report_for(bad).findings})
        zero = replace(valid, prompt="Compute 1 ÷ (2-2).")
        self.assertIn("arithmetic_division_by_zero", {f.code for f in self.report_for(zero).findings})
        decimal = replace(valid, prompt="Compute 0.1 + 0.2.", answers=("0.3",))
        self.assertFalse(self.report_for(decimal).has_errors)

    def test_unsupported_math_is_counted_not_claimed_as_correct(self) -> None:
        task = replace(self.lesson.application, prompt="Compute 2^3.", labels=("result",),
                       answers=("9",))
        report = self.report_for(task)
        self.assertEqual(report.counts["arithmetic_unchecked"], 4)
        self.assertFalse(report.has_errors)
        self.assertTrue(any("unchecked" in limit.lower() for limit in report.limitations))
        malformed = replace(task, prompt="Compute 1 + .")
        self.assertIn("arithmetic_unsupported", {f.code for f in self.report_for(malformed).findings})
        word_answer = replace(task, prompt="Compute 2+3.", answers=("five",))
        report = self.report_for(word_answer)
        self.assertIn("arithmetic_unsupported", {f.code for f in report.findings})
        self.assertFalse(report.has_errors)

    def test_independent_authored_oracles_reject_wrong_answers_accepted_by_grader(self) -> None:
        partition_mutation: dict[str, int | tuple[Fraction, ...]] = {
            "denominator": 2, "values": (Fraction(1, 2),)}
        cases = (
            ("1.OA.A.2", "guided", "expression_labels", {"answers": ("11", "15")}),
            ("K.OA.A.1", "independent", "missing_equation", {"answers": ("6", "5")}),
            ("3.NF.A.1", "guided", "fraction_parts", {"answers": ("2/4",)}),
            ("4.NF.B.4b", "guided", "find_expression", {"answers": ("3/5",)}),
            ("4.MD.A.1", "guided", "unit_conversion", {"answers": ("35",)}),
            ("5.MD.C.5c", "retention", "prism_volume", {"answers": ("35",)}),
            ("6.SP.B.5c", "guided", "mean", {"answers": ("5",)}),
            ("6.SP.B.5c", "independent", "mean_absolute_deviation", {"answers": ("1",)}),
            ("3.NF.A.3a", "guided", "fraction_equivalence", {"answers": ("no",)}),
            ("4.NF.A.2", "independent", "comparison", {"answers": (">",)}),
            ("6.EE.B.7", "guided", "linear_equation", {"answers": ("4",)}),
            ("ALG.A.REI.12", "independent", "inequality", {"answers": ("no",)}),
            ("7.SP.C.8a", "application", "probability", {"answers": ("1/5",)}),
            ("7.SP.C.5", "application", "probability", {"answers": ("1/10",)}),
            ("6.G.A.1", "guided", "triangle_area", {"answers": ("24",)}),
            ("1.MD.A.1", "guided", "measurement", {"answers": ("10", "7")}),
            ("3.MD.B.4", "guided", "dot_plot", {"values": (Fraction(1,2), Fraction(3,4), Fraction(1))}),
            ("6.SP.B.4", "application", "box_plot",
             {"values": (Fraction(2), Fraction(4), Fraction(9), Fraction(13), Fraction(16))}),
            ("ALG.S.ID.1", "application", "histogram", {"heights": (1, 2, 3, 1)}),
            ("6.SP.B.4", "independent", "histogram", {"heights": (2, 2, 1, 2, 2)}),
            ("ALG.A.REI.10", "guided", "linear_graph", {"points": ((0, 0), (1, 2))}),
            ("3.OA.D.9", "guided", "arithmetic_sequence", {"start": 8}),
            ("2.MD.B.6", "guided", "number_line", {"values": (Fraction(3), Fraction(7), Fraction(10))}),
            ("3.NF.A.2a", "guided", "unit_interval_partition", partition_mutation),
            ("3.NF.A.2b", "guided", "fraction_number_line", {"values": (Fraction(1, 4),)}),
            ("K.CC.C.7", "independent", "ordering", {"answer": (0, 1, 2)}),
            ("K.CC.C.7", "guided", "comparison_labels", {"answers": ("<", "=")}),
            ("3.OA.A.4", "application", "missing_product_or_quotient", {"answers": ("8",)}),
            ("3.NF.A.3b", "guided", "equivalent_numerator", {"answers": ("3",)}),
            ("4.OA.B.4", "guided", "factor_pairs", {"answers": ("4",)}),
            ("4.OA.B.4", "independent", "prime_classification", {"answers": ("composite",)}),
            ("5.OA.A.1", "independent", "evaluate_expression", {"answers": ("5",)}),
            ("5.NBT.A.4", "retention", "rounding", {"answers": ("4.37",)}),
            ("K.OA.A.3", "guided", "selection", {"answer": (0, 1, 2)}),
            ("K.G.A.1", "retention", "selection", {"answer": (0, 1, 2)}),
            ("1.NBT.B.3", "application", "selection", {"answer": (0, 2)}),
        )
        lessons = {lesson.id: lesson for lesson in self.lessons}
        for key, stage, family, mutation in cases:
            with self.subTest(key=key, stage=stage):
                original = lessons[key].task(stage)
                result = self.require_check(original)
                self.assertEqual(result.family, family)
                self.assertTrue(result.valid, result.detail)
                corrupted = replace(original, **mutation)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
                report = validate_lessons((replace(lessons[key], **{stage: corrupted}),))
                self.assertIn("authored_answer_mismatch", {f.code for f in report.findings})

    def test_independent_geometry_checks_constraints_and_alternative_constructions(self) -> None:
        lesson = next(item for item in self.lessons if item.id == "4.MD.A.3")
        task = lesson.application
        self.assertTrue(self.require_check(task).valid)
        # A translated, rotated valid rectangle need not match the stored exemplar.
        alternate = Response(points=[(5, 1), (5, 5), (2, 5), (2, 1)])
        self.assertTrue(check(task, alternate))
        invalid = Response(points=[(1, 1), (4, 1), (4, 6), (1, 6)])
        self.assertFalse(check(task, invalid))
        self.assertIsNotNone(task.geometry)
        assert task.geometry is not None
        widened = replace(task, geometry=replace(task.geometry, area=Fraction(15), perimeter=Fraction(16)),
                          points=tuple(invalid.points))
        self.assertTrue(check(widened, witness(widened)))
        self.assertFalse(self.require_check(widened).valid)

    def test_oracle_uses_prompt_givens_and_leaves_ambiguous_tasks_unverified(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        comparison = lessons["4.NF.A.2"].guided
        self.assertFalse(self.require_check(replace(comparison, prompt=comparison.prompt.replace("3/4", "1/4"))).valid)
        equation = lessons["6.EE.B.7"].independent
        self.assertFalse(self.require_check(replace(equation, prompt="Solve 3x=18.")).valid)
        self.assertIsNone(validate_authored(replace(equation, prompt="Solve x²=4.")))
        self.assertIsNone(validate_authored(replace(equation, prompt="Solve 0x=0.")))
        ambiguous = lessons["ALG.S.ID.1"].retention
        self.assertIsNone(validate_authored(replace(ambiguous, prompt=ambiguous.prompt.split(" Exclude")[0])))
        spinner = lessons["7.SP.C.8a"].independent
        self.assertIsNone(validate_authored(replace(spinner, prompt=spinner.prompt.replace(" independently", ""))))
        line = lessons["ALG.A.REI.10"].guided
        self.assertTrue(check(line, Response(points=[(0, 1), (2, 5)])))
        self.assertFalse(check(line, Response(points=[(0, 1), (2, 4)])))

    def test_expanded_oracles_use_givens_and_refuse_ambiguous_inputs(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        expression = lessons["1.OA.A.2"].guided
        self.assertIsNone(validate_authored(replace(expression, prompt="Enter twice each expression.")))
        missing = lessons["K.OA.A.1"].independent
        self.assertFalse(self.require_check(replace(missing, labels=("__ + 3 = 9", missing.labels[1]))).valid)
        self.assertIsNone(validate_authored(replace(missing, labels=("__ + __ = 8", missing.labels[1]))))
        self.assertIsNone(validate_authored(replace(missing, labels=("__ + 3 = 11", missing.labels[1]))))
        self.assertIsNone(validate_authored(replace(missing, labels=("x + 3 = 8", missing.labels[1]))))
        parts = lessons["3.NF.A.1"].guided
        self.assertFalse(self.require_check(replace(parts, prompt=parts.prompt.replace("3 parts", "2 parts"))).valid)
        self.assertIsNone(validate_authored(replace(parts, prompt=parts.prompt.replace("4 equal", "0 equal"))))
        calculation = lessons["4.NF.B.4b"].guided
        self.assertFalse(self.require_check(replace(calculation, prompt="Find 3 * (1/5).")).valid)
        self.assertIsNone(validate_authored(replace(calculation, prompt="Find 3 * (1/0).")))
        conversion = lessons["4.MD.A.1"].guided
        self.assertFalse(self.require_check(replace(conversion, prompt="Convert 4 ft to inches.")).valid)
        self.assertFalse(self.require_check(replace(conversion, labels=("feet",))).valid)
        self.assertIsNone(validate_authored(replace(conversion, prompt="Convert 3 ft to meters.")))
        prism = lessons["5.MD.C.5c"].retention
        self.assertFalse(self.require_check(replace(prism, prompt=prism.prompt.replace("1×3×4", "2×3×4"))).valid)
        mad = lessons["6.SP.B.5c"].independent
        self.assertFalse(self.require_check(replace(mad, prompt="For 1, 3, 8, find the mean absolute deviation.")).valid)
        self.assertIsNone(validate_authored(replace(mad, prompt="For 1,000, 3, 5, find the mean absolute deviation.")))

    def test_fraction_form_oracles_verify_grader_constraints(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        unit = lessons["3.NF.A.1"].independent
        self.assertTrue(self.require_check(unit).valid)
        self.assertFalse(check(replace(unit, answers=("2/12",)), Response(entries=["2/12"])))
        self.assertFalse(self.require_check(replace(unit, answer_denominators=())).valid)
        self.assertFalse(self.require_check(replace(unit, answers=("2/12",))).valid)
        for key, stage in (("3.NF.A.3c", "guided"), ("4.NF.C.6", "application")):
            question = lessons[key].task(stage)
            self.assertTrue(self.require_check(question).valid)
            self.assertFalse(self.require_check(replace(question, answer_denominators=())).valid)
            self.assertFalse(self.require_check(replace(question, answers=("0",))).valid)

    def test_composite_area_angle_and_notation_oracles(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("3.MD.C.7a", "application", "composite_area"),
            ("3.MD.C.7a", "retention", "composite_area"),
            ("4.MD.C.5a", "guided", "angle_measure"),
            ("4.MD.C.5a", "independent", "angle_measure"),
            ("4.MD.C.5a", "application", "angle_measure"),
            ("4.MD.C.5a", "retention", "angle_classification"),
            ("3.NF.A.3c", "retention", "fraction_form"),
            ("4.NF.C.5", "guided", "fraction_form"),
            ("4.NF.C.6", "guided", "numeric_notation"),
            ("5.NF.B.3", "independent", "numeric_notation"),
            ("8.NS.A.1", "application", "numeric_notation"),
            ("8.NS.A.1", "retention", "numeric_notation"),
            ("5.MD.C.5a", "guided", "unit_cube_volume"),
            ("4.NBT.A.1", "guided", "place_value"),
        )
        for key, stage, family in cases:
            with self.subTest(key=key, stage=stage):
                question = lessons[key].task(stage)
                result = self.require_check(question)
                self.assertEqual(result.family, family)
                self.assertTrue(result.valid, result.detail)
                self.assertFalse(self.require_check(replace(question, answers=("wrong",))).valid)
        floor = lessons["3.MD.C.7a"].application
        self.assertFalse(self.require_check(replace(floor, prompt=floor.prompt.replace("5×3", "6×3"))).valid)
        split = lessons["3.MD.C.7a"].retention
        self.assertIsNone(validate_authored(replace(split, prompt=split.prompt.replace("3 and 5", "3 and 4"))))
        angle = lessons["4.MD.C.5a"].retention
        self.assertIsNone(validate_authored(replace(angle, prompt="Classify 180° as acute, right, or obtuse.")))
        decimal = lessons["4.NF.C.6"].guided
        self.assertFalse(self.require_check(replace(decimal, answer_formats=())).valid)
        fraction = lessons["4.NF.C.5"].guided
        self.assertFalse(self.require_check(replace(fraction, answer_denominators=())).valid)
        count = lessons["K.CC.B.4a"].independent
        self.assertTrue(self.require_check(count).valid)
        self.assertFalse(self.require_check(replace(count, answers=("12", "8"))).valid)
        self.assertIsNone(validate_authored(replace(count, labels=("10 objects with some more", count.labels[1]))))
        place = lessons["4.NBT.A.1"].guided
        self.assertIsNone(validate_authored(replace(place, prompt="In 4,482, what is the value of 4?")))

    def test_expanded_entry_and_number_line_oracles(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("2.MD.A.2", "guided", "length_unit_counts", ("12", "5")),
            ("2.MD.B.6", "retention", "measurement_labels", ("4", "7")),
            ("2.G.A.2", "independent", "measurement_labels", ("10", "11")),
            ("1.NBT.A.1", "application", "next_count", ("121", "100")),
            ("4.NBT.B.6", "independent", "quotient_remainder", ("297", "7")),
            ("4.OA.C.5", "retention", "arithmetic_term", ("26",)),
            ("3.NBT.A.3", "guided", "equal_groups", ("200",)),
            ("4.NF.B.3b", "guided", "fraction_decomposition", ("3",)),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                self.assertFalse(self.require_check(replace(task, answers=wrong)).valid)
        lengths = lessons["2.MD.A.2"].guided
        self.assertIsNone(validate_authored(replace(lengths, labels=("12 cm strip in 0 cm units", lengths.labels[1]))))
        division = lessons["4.NBT.B.6"].independent
        self.assertIsNone(validate_authored(replace(division, prompt="Divide 2,375 by 0. Give the quotient and remainder.")))
        split = lessons["4.NF.B.3b"].guided
        self.assertIsNone(validate_authored(replace(split, prompt="Complete: 3/8 = 1/4 + ?/8.")))
        for key, stage in (("3.NF.A.2a", "independent"), ("3.NF.A.2a", "retention"),
                           ("4.NF.C.6", "retention")):
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertTrue(self.require_check(task).valid)
                self.assertFalse(self.require_check(replace(task, values=(Fraction(0),))).valid)
                self.assertFalse(self.require_check(replace(task, denominator=1)).valid)

    def test_money_and_equal_sharing_select_the_mathematically_correct_cards(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        money = lessons["2.MD.C.8"].application
        self.assertTrue(check(money, Response(indices=[0])))
        self.assertFalse(check(money, Response(indices=[0, 1])))
        self.assertTrue(self.require_check(money).valid)
        self.assertFalse(self.require_check(replace(money, answer=(0, 1))).valid)
        shared = lessons["ENRICH.1"].retention
        self.assertTrue(check(shared, Response(indices=[0, 1])))
        self.assertFalse(check(shared, Response(indices=[0, 1, 3])))
        self.assertTrue(self.require_check(shared).valid)
        self.assertFalse(self.require_check(replace(shared, answer=(0, 1, 3))).valid)
        self.assertIsNone(validate_authored(replace(money, cards=("4 mystery coins", *money.cards[1:]))))
        self.assertIsNone(validate_authored(replace(shared, cards=("12 shared somehow", *shared.cards[1:]))))
        for key, stage, old_answer in (("2.MD.C.8", "application", (0, 1)),
                                       ("ENRICH.1", "retention", (0, 1, 3))):
            current = lessons[key]
            old_task = replace(current.task(stage), answer=old_answer)
            old_lesson = replace(current, **{stage: old_task})
            progress = CourseProgress()
            progress.record(old_lesson, stage, True, Response(indices=list(old_answer)), now=1000)
            self.assertIsNone(progress.evidence(current, stage))

    def test_explicit_ordering_checks_units_times_and_sums(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        for key, stage in (("2.MD.A.3", "retention"), ("1.MD.B.3", "retention"),
                           ("2.NBT.B.6", "retention"), ("ENRICH.K", "retention")):
            with self.subTest(key=key):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, "ordering")
                self.assertTrue(self.require_check(task).valid)
                self.assertFalse(self.require_check(replace(task, answer=tuple(reversed(task.answer)))).valid)
        lengths = lessons["2.MD.A.3"].retention
        self.assertIsNone(validate_authored(replace(lengths, cards=("2 units", "15 cm", "1 m"))))
        self.assertIsNone(validate_authored(replace(lengths, cards=("100 cm", "1 m", "2 m"))))
        time = lessons["1.MD.B.3"].retention
        self.assertIsNone(validate_authored(replace(time, cards=("8:70", *time.cards[1:]))))

    def test_select_counting_place_value_and_equations_independently(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        for key, stage in (("K.CC.B.4a", "application"), ("1.NBT.B.2a", "application"),
                           ("1.OA.D.7", "guided")):
            with self.subTest(key=key):
                task = lessons[key].task(stage)
                self.assertTrue(self.require_check(task).valid)
                self.assertFalse(self.require_check(replace(task, answer=(0,))).valid)
        task = lessons["1.NBT.B.2a"].application
        self.assertIsNone(validate_authored(replace(task, cards=("10 ones = a bundle", *task.cards[1:]))))

    def test_fraction_operations_scaling_and_counterexample_oracles(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        for key, stage, family in (("4.NF.B.3c", "guided", "fraction_calculation"),
                                   ("5.NF.A.1", "application", "fraction_calculation"),
                                   ("5.NF.B.4b", "independent", "fraction_calculation"),
                                   ("5.NF.B.5a", "independent", "fraction_scaling")):
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                self.assertFalse(self.require_check(replace(task, answers=("wrong",))).valid)
        task = lessons["5.NF.A.1"].application
        self.assertIsNone(validate_authored(replace(task, prompt="Calculate 1 1/0 + 2/3.")))
        self.assertIsNone(validate_authored(replace(task, prompt="Calculate 1 4/3 + 2/3.")))
        task = lessons["5.NF.B.5a"].guided
        self.assertIsNone(validate_authored(replace(task, prompt="Is 9×(3/3) greater or less than 9?")))
        example = lessons["ENRICH.3"].independent
        self.assertTrue(self.require_check(example).valid)
        self.assertFalse(self.require_check(replace(example, answer_multiples=())).valid)
        self.assertFalse(self.require_check(replace(example, answer_multiples=(8,))).valid)
        self.assertFalse(self.require_check(replace(example, answers=("3",))).valid)
        self.assertTrue(self.require_check(replace(example, prompt=example.prompt.replace("4", "3"),
                                                   answer_multiples=(6,), answers=("6",))).valid)

    def test_rational_comparisons_and_diagonal_are_independent(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (("6.NS.C.7a", "guided", "rational_comparison"),
                 ("6.NS.C.7a", "independent", "rational_comparison"),
                 ("6.NS.C.7b", "guided", "rational_comparison"),
                 ("6.NS.C.7b", "retention", "rational_comparison"),
                 ("6.NS.C.7d", "retention", "rational_comparison"),
                 ("8.G.B.6", "application", "pythagorean_distance"))
        for key, stage, family in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                self.assertFalse(self.require_check(replace(task, answers=("wrong",))).valid)
        compare = lessons["6.NS.C.7a"].guided
        self.assertIsNone(validate_authored(replace(compare, prompt="Which is greater: 2 or 2? Enter the number.")))
        diagonal = lessons["8.G.B.6"].application
        self.assertIsNone(validate_authored(replace(diagonal, prompt=diagonal.prompt.replace("8 inches and 15", "1 inches and 1"))))

    def test_interpretation_prompt_uses_division_symbol(self) -> None:
        lesson = next(item for item in self.lessons if item.id == "5.OA.A.2")
        self.assertEqual(lesson.retention.prompt, "Interpret (12+4)÷2 without evaluating.")
        old_task = replace(lesson.retention, prompt="Interpret (12+4)?2 without evaluating.")
        progress = CourseProgress()
        progress.record(replace(lesson, retention=old_task), "retention", True, witness(old_task), now=1000)
        self.assertIsNone(progress.evidence(lesson, "retention"))

    def test_function_composition_and_supply_questions_have_correct_answers(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        question = lessons["ALG.F.BF.1b"].retention
        self.assertTrue(check(question, Response(entries=["48"])))
        self.assertFalse(check(question, Response(entries=["66"])))
        self.assertTrue(self.require_check(question).valid)
        self.assertFalse(self.require_check(replace(question, answers=("66",))).valid)
        self.assertFalse(self.require_check(replace(question, prompt=question.prompt.replace("2x", "3x"))).valid)
        self.assertIsNone(validate_authored(replace(question, prompt=question.prompt.replace("2x", "x/0"))))
        supply = lessons["ALG.A.CED.3"].application
        self.assertTrue(self.require_check(supply).valid)
        self.assertFalse(self.require_check(replace(supply, answers=("5",))).valid)
        self.assertFalse(self.require_check(replace(supply, prompt=supply.prompt.replace("8 red", "6 red"))).valid)
        ambiguous = replace(supply, prompt=supply.prompt.replace("supply has 8", "supply has at least 8"))
        self.assertIsNone(validate_authored(ambiguous))
        for key, stage, old_task in (("ALG.F.BF.1b", "retention", replace(question, answers=("66",))),
                                     ("ALG.A.CED.3", "application", ambiguous)):
            progress = CourseProgress()
            progress.record(replace(lessons[key], **{stage: old_task}), stage, True, witness(old_task), now=1000)
            self.assertIsNone(progress.evidence(lessons[key], stage))

    def test_linear_and_paired_sequence_oracles(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (("6.EE.C.9", "guided", "linear_substitution"),
                 ("6.EE.C.9", "retention", "linear_substitution"),
                 ("8.F.A.2", "independent", "linear_substitution"),
                 ("5.OA.B.3", "application", "paired_sequences"),
                 ("5.OA.B.3", "retention", "paired_sequences"))
        for key, stage, family in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                self.assertFalse(self.require_check(replace(task, answers=("wrong",))).valid)
        task = lessons["5.OA.B.3"].retention
        old_prompt = "For those same rules, what is x when y is 24?"
        self.assertIsNone(validate_authored(replace(task, prompt=old_prompt)))
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("y is 24", "y is 25"))))
        progress = CourseProgress()
        old_lesson = replace(lessons["5.OA.B.3"], retention=replace(task, prompt=old_prompt))
        progress.record(old_lesson, "retention", True, witness(old_lesson.retention), now=1000)
        self.assertIsNone(progress.evidence(lessons["5.OA.B.3"], "retention"))

    def test_exact_unit_rates_and_observation_summaries(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (("7.RP.A.1", "guided", "unit_rate"),
                 ("7.RP.A.1", "retention", "unit_rate"),
                 ("6.RP.A.2", "independent", "unit_rate"),
                 ("6.SP.B.5a", "guided", "observation_summary"),
                 ("6.SP.B.5a", "independent", "observation_summary"),
                 ("6.SP.B.5d", "guided", "observation_summary"))
        for key, stage, family in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                self.assertFalse(self.require_check(replace(task, answers=("wrong",))).valid)
        rate = lessons["7.RP.A.1"].guided
        self.assertIsNone(validate_authored(replace(rate, prompt=rate.prompt.replace("1/2 hour", "0 hour"))))
        self.assertFalse(self.require_check(replace(rate, labels=("hours per meter",))).valid)
        frequency = lessons["6.SP.B.5a"].independent
        self.assertIsNone(validate_authored(replace(frequency, prompt=frequency.prompt.replace("3, 2", "-3, 2"))))

    def test_terminating_decimal_oracles_enforce_notation(self) -> None:
        lesson = next(item for item in self.lessons if item.id == "7.NS.A.2d")
        for stage in TASK_STAGES:
            question = lesson.task(stage)
            with self.subTest(stage=stage):
                self.assertEqual(self.require_check(question).family, "numeric_notation")
                self.assertTrue(self.require_check(question).valid)
                self.assertFalse(self.require_check(replace(question, answer_formats=())).valid)
                self.assertFalse(self.require_check(replace(question, answers=("0.99",))).valid)
        guided = lesson.guided
        self.assertIsNone(validate_authored(replace(guided, prompt="Write 1/3 as a terminating decimal.")))

    def test_quadratic_roots_discriminants_and_vertices_are_independently_derived(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("ALG.A.REI.4a", "application", "quadratic_roots", ("-4", "3")),
            ("ALG.A.REI.4b", "guided", "quadratic_roots", ("-6", "5")),
            ("ALG.A.REI.4b", "application", "quadratic_discriminant", ("-16", "2")),
            ("ALG.A.SSE.3a", "independent", "quadratic_repeated_root", ("3",)),
            ("ALG.A.SSE.3b", "guided", "quadratic_vertex", ("2", "3")),
            ("ALG.A.SSE.3b", "independent", "quadratic_vertex", ("5", "-8")),
            ("ALG.F.IF.8a", "independent", "quadratic_vertex", ("2", "9", "3")),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        roots = lessons["ALG.A.REI.4a"].application
        self.assertFalse(self.require_check(replace(roots, prompt=roots.prompt.replace("-8", "-15"))).valid)
        self.assertIsNone(validate_authored(replace(roots, prompt="For x^3+2x-8=0, give the two real roots.")))
        self.assertIsNone(validate_authored(replace(roots, prompt="For x^2-2=0, give the two real roots.")))
        self.assertIsNone(validate_authored(replace(roots, prompt="For x^2=0, give the two real roots.")))
        vertex = lessons["ALG.A.SSE.3b"].guided
        self.assertIsNone(validate_authored(replace(vertex, prompt=vertex.prompt.replace("x^2", "-x^2"))))

    def test_linear_systems_and_quadratic_intersections(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("ALG.A.REI.5", "independent", "linear_system", ("5", "2")),
            ("ALG.A.REI.6", "independent", "linear_system", ("2", "3")),
            ("ALG.A.REI.6", "application", "linear_system_count", ("0",)),
            ("ALG.A.REI.6", "retention", "linear_system_count", ("infinite",)),
            ("ALG.A.REI.7", "guided", "quadratic_intersection", ("2", "4")),
            ("ALG.A.REI.7", "application", "quadratic_intersection", ("2", "-1")),
            ("ALG.A.REI.11", "retention", "quadratic_intersection", ("2", "3")),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        system = lessons["ALG.A.REI.6"].independent
        self.assertFalse(self.require_check(replace(system, prompt=system.prompt.replace("=7", "=10"))).valid)
        self.assertIsNone(validate_authored(replace(system, prompt="Solve x+y=4 and 2x+2y=8.")))
        count = lessons["ALG.A.REI.6"].application
        unique = replace(count, prompt="For x+y=4 and x-y=0, classify solution count as 0, 1, or infinite.",
                         answers=("1",))
        self.assertTrue(self.require_check(unique).valid)
        self.assertIsNone(validate_authored(replace(count, prompt=count.prompt.replace("x+y=4", "0=0"))))
        intersection = lessons["ALG.A.REI.7"].guided
        self.assertFalse(self.require_check(replace(intersection, prompt=intersection.prompt.replace("x+1", "x+5"))).valid)
        self.assertIsNone(validate_authored(replace(intersection, prompt=(
            "Find intersection of y=0 and y=x^2-2 with positive x; give x and y."))))
        self.assertIsNone(validate_authored(replace(intersection, prompt=(
            "Find intersection of y=0 and y=x^2-3x+2 with positive x; give x and y."))))

    def test_percentages_and_sequences_are_independently_derived(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("6.RP.A.3c", "guided", "percentages", ("20",)),
            ("6.RP.A.3c", "independent", "percentages", ("24",)),
            ("6.RP.A.3c", "retention", "percentages", ("7",)),
            ("7.RP.A.3", "guided", "percentages", ("60", "65")),
            ("7.RP.A.3", "independent", "percentages", ("2",)),
            ("7.RP.A.3", "application", "percentages", ("15",)),
            ("7.RP.A.3", "retention", "percentages", ("324",)),
            ("7.EE.A.2", "guided", "percentages", ("1/10",)),
            ("7.EE.A.2", "independent", "percentages", ("5/4",)),
            ("7.SP.A.2", "independent", "percentages", ("25",)),
            ("ALG.F.LE.1c", "independent", "percentages", ("20",)),
            ("ALG.F.IF.8b", "guided", "percentages", ("200", "105")),
            ("ALG.F.IF.8b", "independent", "percentages", ("96",)),
            ("ALG.F.BF.2", "retention", "common_sequence", ("3",)),
            ("ALG.F.LE.1a", "independent", "common_sequence", ("3",)),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        survey = lessons["6.RP.A.3c"].independent
        self.assertIsNone(validate_authored(replace(survey, prompt=survey.prompt.replace("40%", "0%"))))
        self.assertIsNone(validate_authored(replace(survey, prompt=survey.prompt.replace("40%", "35%"))))
        price = lessons["7.RP.A.3"].guided
        self.assertFalse(self.require_check(replace(price, prompt=price.prompt.replace("taxed 5%", "taxed 10%"))).valid)
        self.assertFalse(self.require_check(replace(price, labels=("final price (dollars)", "discounted price (dollars)"))).valid)
        multiplier = lessons["7.EE.A.2"].guided
        self.assertIsNone(validate_authored(replace(multiplier, prompt=multiplier.prompt.replace("1+r", "1-r"))))
        sequence = lessons["ALG.F.LE.1a"].independent
        self.assertIsNone(validate_authored(replace(sequence, prompt=sequence.prompt.replace("12,24", "12,25"))))
        self.assertIsNone(validate_authored(replace(sequence, prompt=sequence.prompt.replace("3,6,12,24", "0,0,0,0"))))
        growth = lessons["ALG.F.IF.8b"].guided
        self.assertIsNone(validate_authored(replace(growth, prompt=growth.prompt.replace("1.05", "0.95"))))
        self.assertIsNone(validate_authored(lessons["ALG.F.IF.8b"].application))

    def test_proportional_reasoning_and_unit_conversions(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("6.RP.A.1", "independent", "proportional_reasoning", ("6", "9")),
            ("6.RP.A.3a", "guided", "proportional_reasoning", ("1", "2", "4")),
            ("6.RP.A.3a", "application", "proportional_reasoning", ("6", "5")),
            ("6.RP.A.3a", "retention", "proportional_reasoning", ("9",)),
            ("6.RP.A.3b", "guided", "proportional_reasoning", ("2/3",)),
            ("6.RP.A.3b", "independent", "proportional_reasoning", ("450",)),
            ("6.RP.A.3b", "application", "proportional_reasoning", ("9",)),
            ("6.RP.A.3b", "retention", "proportional_reasoning", ("8",)),
            ("6.RP.A.3d", "guided", "unit_conversion", ("576",)),
            ("6.RP.A.3d", "independent", "unit_conversion", ("1/12",)),
            ("6.RP.A.3d", "application", "unit_conversion", ("2",)),
            ("6.RP.A.3d", "retention", "unit_conversion", ("3",)),
            ("7.RP.A.2b", "independent", "proportional_reasoning", ("2/7",)),
            ("7.RP.A.2b", "retention", "proportional_reasoning", ("2",)),
            ("7.RP.A.2c", "guided", "proportional_reasoning", ("1/3",)),
            ("7.RP.A.2c", "independent", "proportional_reasoning", ("2/5",)),
            ("7.RP.A.2c", "application", "proportional_reasoning", ("1/3",)),
            ("7.RP.A.2c", "retention", "proportional_reasoning", ("1/4",)),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        ratio = lessons["6.RP.A.3a"].guided
        self.assertIsNone(validate_authored(replace(ratio, prompt=ratio.prompt.replace("2:1", "0:1"))))
        self.assertIsNone(validate_authored(replace(ratio, prompt=ratio.prompt.replace("2:1", "3:1"))))
        self.assertFalse(self.require_check(replace(ratio, labels=("blue at red 2", "blue at red 6", "blue at red 4"))).valid)
        speed = lessons["6.RP.A.3b"].independent
        self.assertIsNone(validate_authored(replace(speed, prompt=speed.prompt.replace("3 hours", "0 hours"))))
        pair = lessons["7.RP.A.2b"].independent
        self.assertIsNone(validate_authored(replace(pair, prompt=pair.prompt.replace("x=2", "x=0"))))
        self.assertFalse(self.require_check(replace(pair, labels=("coefficient",))).valid)
        conversion = lessons["6.RP.A.3d"].guided
        self.assertFalse(self.require_check(replace(conversion, prompt=conversion.prompt.replace("12 inches", "10 inches"))).valid)
        self.assertIsNone(validate_authored(replace(conversion, prompt=conversion.prompt.replace("per foot", "per yard"))))

    def test_proportional_table_plot_preserves_point_order_alternatives(self) -> None:
        task = next(lesson for lesson in self.lessons if lesson.id == "6.RP.A.3a").independent
        self.assertEqual(self.require_check(task).family, "ratio_table_plot")
        self.assertTrue(self.require_check(task).valid)
        self.assertTrue(check(task, Response(points=list(reversed(task.points)))))
        corrupted = replace(task, points=((1, 2), (2, 4), (3, 5)))
        self.assertTrue(check(corrupted, witness(corrupted)))
        self.assertFalse(self.require_check(corrupted).valid)
        self.assertFalse(self.require_check(replace(task, ordered=True)).valid)
        self.assertFalse(self.require_check(replace(task, prompt=task.prompt.replace("1:2", "1:1"))).valid)
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("1:2", "0:2"))))
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("1:2", "2:1"))))
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("1, 2 and 3", "1, 1 and 3"))))

    def test_distribution_and_statistical_comparison_oracles(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("ALG.S.ID.2", "guided", "distribution_measures", ("4", "4", "2", "2")),
            ("ALG.S.ID.2", "independent", "distribution_measures", ("4", "4", "2")),
            ("ALG.S.ID.2", "retention", "distribution_measures", ("5", "9")),
            ("ALG.S.ID.3", "guided", "distribution_measures", ("7", "3.5")),
            ("ALG.S.ID.3", "independent", "distribution_measures", ("2", "3")),
            ("ALG.S.ID.3", "application", "distribution_measures", ("7.25", "4")),
            ("ALG.S.ID.3", "retention", "distribution_measures", ("3", "6")),
            ("7.SP.B.3", "guided", "statistical_comparison", ("4",)),
            ("7.SP.B.3", "independent", "statistical_comparison", ("2",)),
            ("7.SP.B.3", "application", "statistical_comparison", ("6",)),
            ("7.SP.B.4", "guided", "statistical_comparison", ("-3",)),
            ("7.SP.B.4", "independent", "statistical_comparison", ("1/3",)),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        iqr = lessons["ALG.S.ID.2"].guided
        self.assertIsNone(validate_authored(replace(iqr, prompt=iqr.prompt.replace("3,3,5,5", "3,3,5"))))
        sd = lessons["ALG.S.ID.2"].independent
        self.assertIsNone(validate_authored(replace(sd, prompt=sd.prompt.replace("1,1,7,7", "1,2,3,4"))))
        mode = lessons["ALG.S.ID.3"].independent
        self.assertIsNone(validate_authored(replace(mode, prompt=mode.prompt.replace("1,2,2,3", "1,1,2,2"))))
        comparison = lessons["7.SP.B.3"].guided
        self.assertIsNone(validate_authored(replace(comparison, prompt=comparison.prompt.replace("MAD 2", "MAD 0"))))
        self.assertFalse(self.require_check(replace(comparison, labels=("minutes",))).valid)

    def test_fitted_model_checks_and_corrected_population_formula(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("8.SP.A.2", "guided", ("-1",)),
            ("8.SP.A.2", "retention", ("6",)),
            ("ALG.S.ID.6a", "guided", ("8",)),
            ("ALG.S.ID.6a", "independent", ("16",)),
            ("ALG.S.ID.6a", "application", ("-3",)),
            ("ALG.S.ID.6b", "guided", ("-3",)),
            ("ALG.S.ID.6b", "independent", ("3",)),
        )
        for key, stage, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, "fitted_model")
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        lesson = lessons["ALG.S.ID.6a"]
        current = lesson.independent
        previous = replace(current, prompt="A supplied exponential model is P(t)=3-2^t. Find P(4).")
        self.assertFalse(self.require_check(previous).valid)
        self.assertTrue(self.require_check(replace(previous, answers=("-13",))).valid)
        self.assertIsNone(validate_authored(replace(current, prompt=current.prompt.replace("2^t", "2^1000"))))
        progress = CourseProgress()
        progress.record(replace(lesson, independent=previous), "independent", True, witness(previous), now=1000)
        self.assertIsNone(progress.evidence(lesson, "independent"))
        self.assertNotIn(lesson.id, BINDINGS)

    def test_observed_and_expected_frequencies(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("7.SP.A.2", "guided", "statistical_frequency", ("10/3",)),
            ("7.SP.C.6", "independent", "expected_frequency", ("4",)),
            ("7.SP.C.6", "application", "statistical_frequency", ("7/10",)),
            ("7.SP.C.7b", "guided", "statistical_frequency", ("5/2",)),
            ("7.SP.C.7b", "application", "expected_frequency", ("5",)),
            ("7.SP.C.8c", "guided", "statistical_frequency", ("7/10",)),
            ("7.SP.C.8c", "retention", "expected_frequency", ("4",)),
            ("8.SP.A.4", "guided", "statistical_frequency", ("3/5",)),
            ("8.SP.A.4", "independent", "statistical_frequency", ("1/4",)),
            ("8.SP.A.4", "application", "statistical_frequency", ("1/4",)),
            ("ALG.S.ID.5", "guided", "statistical_frequency", ("10/3",)),
            ("ALG.S.ID.5", "independent", "statistical_frequency", ("2/5",)),
            ("ALG.S.ID.5", "application", "statistical_frequency", ("19/40",)),
            ("ALG.S.ID.5", "retention", "statistical_frequency", ("3/5",)),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        observation = lessons["7.SP.C.6"].application
        self.assertIsNone(validate_authored(replace(observation, prompt=observation.prompt.replace("50 games", "0 games"))))
        self.assertIsNone(validate_authored(replace(observation, prompt=observation.prompt.replace("15 of 50", "51 of 50"))))
        self.assertFalse(self.require_check(replace(observation, labels=("predicted count",))).valid)
        row = lessons["8.SP.A.4"].guided
        self.assertIsNone(validate_authored(replace(row, prompt=row.prompt.replace("8 and 12", "0 and 0"))))
        prediction = lessons["7.SP.C.6"].independent
        self.assertIsNone(validate_authored(replace(prediction, prompt=prediction.prompt.replace("1/4", "5/4"))))
        self.assertIsNone(validate_authored(replace(prediction, prompt=prediction.prompt.replace("80 trials", "3 trials"))))

    def test_geometry_measurement_oracles(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("7.G.B.4", "guided", "circle_measurement", ("16",)),
            ("7.G.B.4", "independent", "circle_measurement", ("10",)),
            ("7.G.B.4", "application", "circle_measurement", ("8",)),
            ("7.G.B.4", "retention", "circle_measurement", ("20",)),
            ("8.G.C.9", "guided", "solid_volume_pi", ("6",)),
            ("8.G.C.9", "independent", "solid_volume_pi", ("36",)),
            ("8.G.C.9", "application", "solid_volume_pi", ("27",)),
            ("8.G.C.9", "retention", "solid_volume_pi", ("14",)),
            ("8.G.B.7", "guided", "pythagorean_length", ("14",)),
            ("8.G.B.7", "independent", "pythagorean_length", ("16",)),
            ("8.G.B.7", "application", "pythagorean_length", ("17",)),
            ("8.G.B.8", "application", "coordinate_distance", ("14",)),
            ("6.G.A.2", "application", "geometry_measurement", ("3",)),
            ("6.G.A.4", "application", "geometry_measurement", ("10",)),
            ("6.G.A.4", "retention", "geometry_measurement", ("6",)),
            ("7.G.B.6", "independent", "geometry_measurement", ("60",)),
            ("7.G.B.6", "application", "geometry_measurement", ("14",)),
            ("7.G.B.6", "retention", "geometry_measurement", ("9",)),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        circle = lessons["7.G.B.4"].guided
        self.assertIsNone(validate_authored(replace(circle, prompt=circle.prompt.replace("radius 4", "radius 0"))))
        cone = lessons["8.G.C.9"].independent
        self.assertFalse(self.require_check(replace(cone, labels=("cubic meters",))).valid)
        leg = lessons["8.G.B.7"].independent
        self.assertIsNone(validate_authored(replace(leg, prompt=leg.prompt.replace("hypotenuse 10", "hypotenuse 5"))))
        hypotenuse = lessons["8.G.B.7"].guided
        self.assertIsNone(validate_authored(replace(hypotenuse, prompt=hypotenuse.prompt.replace("6 and 8", "1 and 1"))))
        floor = lessons["7.G.B.6"].application
        self.assertIsNone(validate_authored(replace(floor, prompt=floor.prompt.replace("2 by 2", "2 by 3"))))

    def test_rigid_and_scale_transformations_are_independently_derived(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("8.G.A.1a", "guided", ("10",)),
            ("8.G.A.1a", "retention", ("5",)),
            ("8.G.A.1b", "guided", ("115",)),
            ("8.G.A.2", "guided", ("2",)),
            ("8.G.A.2", "independent", ("3",)),
            ("8.G.A.2", "retention", ("-3",)),
            ("8.G.A.3", "guided", ("-2",)),
            ("8.G.A.3", "independent", ("3",)),
            ("8.G.A.3", "application", ("5",)),
            ("8.G.A.3", "retention", ("-3",)),
            ("8.G.A.4", "guided", ("7",)),
            ("8.G.A.4", "independent", ("2/3",)),
            ("8.G.A.4", "application", ("7",)),
            ("8.G.A.4", "retention", ("120",)),
        )
        for key, stage, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, "geometry_transformation")
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        point = lessons["8.G.A.3"].retention
        self.assertIsNone(validate_authored(replace(point, prompt=point.prompt.replace("counterclockwise", "clockwise"))))
        dilation = lessons["8.G.A.4"].retention
        self.assertIsNone(validate_authored(replace(dilation, prompt=dilation.prompt.replace("factor 2", "factor 0"))))
        self.assertFalse(self.require_check(replace(dilation, labels=("units",))).valid)

    def test_area_constructions_check_constraints_and_accept_alternatives(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        for key, stage, alternate in (
            ("7.G.A.2", "retention", [(0, 0), (3, 1), (0, 4)]),
            ("6.G.A.3", "application", [(0, 0), (0, 3), (-4, 3), (-4, 0)]),
        ):
            with self.subTest(key=key):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, "area_construction")
                self.assertTrue(self.require_check(task).valid)
                self.assertTrue(check(task, Response(points=alternate)))
                self.assertFalse(self.require_check(replace(task, closed=False)).valid)
                assert task.geometry is not None
                restricted = replace(task, geometry=replace(task.geometry, perimeter=Fraction(14)))
                self.assertFalse(self.require_check(restricted).valid)
                corrupted = replace(task, points=tuple((0, 0) for _ in task.points))
                self.assertFalse(self.require_check(corrupted).valid)

    def test_function_values_rates_and_intersections_are_independently_derived(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("ALG.F.IF.1", "application", "function_evaluation", ("12",)),
            ("ALG.F.IF.1", "retention", "function_evaluation", ("-9", "9")),
            ("ALG.F.IF.2", "independent", "function_evaluation", ("48",)),
            ("ALG.F.IF.2", "application", "function_evaluation", ("12",)),
            ("ALG.F.IF.3", "independent", "function_evaluation", ("8",)),
            ("ALG.F.IF.3", "retention", "function_evaluation", ("18",)),
            ("ALG.F.IF.6", "independent", "function_evaluation", ("2",)),
            ("ALG.F.IF.6", "application", "function_evaluation", ("4",)),
            ("ALG.F.IF.6", "retention", "function_evaluation", ("-4",)),
            ("8.EE.C.8a", "guided", "linear_intersection", ("7",)),
            ("8.EE.C.8a", "retention", "linear_intersection", ("0",)),
            ("8.EE.C.8b", "guided", "linear_intersection", ("6",)),
            ("8.EE.C.8c", "guided", "linear_intersection", ("4",)),
            ("8.EE.C.8c", "retention", "linear_intersection", ("4",)),
            ("ALG.A.REI.11", "guided", "linear_intersection", ("3", "6")),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        rate = lessons["ALG.F.IF.6"].independent
        self.assertIsNone(validate_authored(replace(rate, prompt=rate.prompt.replace("to x=3", "to t=3"))))
        self.assertIsNone(validate_authored(replace(rate, prompt=rate.prompt.replace("to x=3", "to x=1"))))
        system = lessons["8.EE.C.8c"].guided
        self.assertIsNone(validate_authored(replace(system, prompt="If x+y=4 and 2x+2y=8, find x.")))
        line = lessons["8.EE.C.8a"].guided
        self.assertIsNone(validate_authored(replace(line, prompt="For y=2x+1 and y=2x+3, find the intersection x-coordinate.")))
        self.assertFalse(self.require_check(replace(line, labels=("y-coordinate",))).valid)

    def test_inverse_relations_sequences_and_corrected_ambiguous_tasks(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("ALG.F.BF.2", "independent", "sequence_term", ("29",)),
            ("ALG.F.BF.2", "application", "sequence_term", ("1620",)),
            ("ALG.F.IF.3", "application", "sequence_term", ("13",)),
            ("ALG.F.BF.4a", "guided", "inverse_function", ("44",)),
            ("ALG.F.BF.4a", "independent", "inverse_function", ("-1",)),
            ("ALG.F.BF.4a", "application", "inverse_function", ("-7",)),
            ("ALG.F.BF.4a", "retention", "inverse_function", ("2",)),
            ("ALG.F.IF.1", "guided", "relation_function", ("no",)),
            ("ALG.F.IF.1", "independent", "relation_function", ("yes",)),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        inverse = lessons["ALG.F.BF.4a"].guided
        self.assertIsNone(validate_authored(replace(inverse, prompt="For f(x)=4, find f inverse at 14.")))
        square = lessons["ALG.F.BF.4a"].application
        self.assertIsNone(validate_authored(replace(square, prompt=square.prompt.replace("49", "2"))))
        lesson = lessons["ALG.F.IF.3"]
        previous_answer = replace(lesson.retention, answers=("18",))
        self.assertFalse(self.require_check(previous_answer).valid)
        self.assertTrue(check(lesson.retention, Response(entries=["-7"])))
        previous_prompt = replace(lesson.application, prompt="A sequence begins 5, 8, 11. Find its fourth term.")
        self.assertIsNone(validate_authored(previous_prompt))
        for stage, old_task in (("application", previous_prompt), ("retention", previous_answer)):
            progress = CourseProgress()
            progress.record(replace(lesson, **{stage: old_task}), stage, True, witness(old_task), now=1000)
            self.assertIsNone(progress.evidence(lesson, stage))
        self.assertNotIn(lesson.id, BINDINGS)

    def test_scientific_notation_completing_square_and_relations(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("8.EE.A.1", "application", "scientific_notation", ("4",)),
            ("8.EE.A.3", "independent", "scientific_notation", ("3",)),
            ("8.EE.A.3", "retention", "scientific_notation", ("2",)),
            ("8.EE.A.4", "application", "scientific_notation", ("600",)),
            ("8.EE.A.4", "retention", "scientific_decimal", ("0.5",)),
            ("8.F.A.1", "guided", "relation_function", ("no",)),
            ("8.F.A.1", "independent", "relation_function", ("yes",)),
            ("ALG.A.REI.4a", "guided", "complete_square", ("2", "9")),
            ("ALG.A.REI.4a", "independent", "complete_square", ("3", "8")),
            ("ALG.A.SSE.3c", "guided", "equivalent_powers", ("64", "32")),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)

        technology = lessons["8.EE.A.4"].retention
        self.assertNotIn("8.EE.A.4", BINDINGS)
        self.assertFalse(self.require_check(replace(technology, answer_formats=())).valid)
        self.assertFalse(self.require_check(replace(technology, answer_multiples=(2,))).valid)
        changed = replace(technology, prompt=technology.prompt.replace("5E-2", "5E-3"))
        self.assertFalse(self.require_check(changed).valid)
        self.assertIsNone(validate_authored(replace(technology, prompt=technology.prompt.replace("5E-2", "5E-101"))))

        compare = lessons["8.EE.A.3"].independent
        changed = replace(compare, prompt=compare.prompt.replace("6×10⁶", "8×10⁶"))
        self.assertFalse(self.require_check(changed).valid)
        self.assertIsNone(validate_authored(replace(compare, prompt=compare.prompt.replace("6×10⁶", "1×10⁴"))))
        device = lessons["8.EE.A.4"].application
        self.assertIsNone(validate_authored(replace(device, prompt=device.prompt.replace("3 minutes", "0 minutes"))))
        square = lessons["ALG.A.REI.4a"].guided
        self.assertFalse(self.require_check(replace(square, prompt=square.prompt.replace("-5=0", "-6=0"))).valid)
        self.assertIsNone(validate_authored(replace(square, prompt=square.prompt.replace("x^2", "2x^2"))))
        powers = lessons["ALG.A.SSE.3c"].guided
        self.assertIsNone(validate_authored(replace(powers, prompt=powers.prompt.replace("2^6", "2^5"))))
        relation = lessons["8.F.A.1"].independent
        self.assertFalse(self.require_check(replace(relation, prompt=relation.prompt.replace("(1,3)", "(2,3)"))).valid)
        self.assertTrue(self.require_check(replace(relation, prompt=relation.prompt.replace("(1,3)", "(1,2)"),
                                                   answers=("yes",))).valid)

    def test_quadratic_contexts_and_exponential_comparisons(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("ALG.A.SSE.3a", "application", "quadratic_roots", ("-4",)),
            ("ALG.A.SSE.3b", "retention", "quadratic_vertex", ("3", "-1")),
            ("ALG.F.IF.4", "guided", "quadratic_vertex", ("3", "11")),
            ("ALG.F.IF.4", "independent", "quadratic_roots", ("-2", "3")),
            ("ALG.F.IF.4", "retention", "quadratic_vertex", ("1",)),
            ("ALG.F.IF.7a", "application", "quadratic_vertex", ("2", "4")),
            ("ALG.F.IF.8a", "guided", "quadratic_roots", ("2", "4", "2")),
            ("ALG.F.IF.8a", "application", "quadratic_vertex", ("4", "24")),
            ("ALG.F.IF.8a", "retention", "quadratic_repeated_root", ("2", "0")),
            ("ALG.F.IF.9", "independent", "quadratic_vertex", ("12",)),
            ("ALG.F.LE.3", "guided", "exponential_comparison", ("5",)),
            ("ALG.F.LE.3", "independent", "exponential_comparison", ("5",)),
            ("ALG.F.LE.3", "application", "exponential_comparison", ("32", "36")),
            ("ALG.F.LE.3", "retention", "exponential_comparison", ("243", "5")),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)

        vertex = lessons["ALG.F.IF.7a"].application
        self.assertFalse(self.require_check(replace(vertex, prompt=vertex.prompt.replace("+1", "+2"))).valid)
        self.assertIsNone(validate_authored(replace(vertex, prompt=vertex.prompt.replace("-x^2", "x^2"))))
        self.assertIsNone(validate_authored(replace(vertex, prompt=vertex.prompt.replace("x^2", "x^3"))))
        peak = lessons["ALG.F.IF.8a"].application
        self.assertIsNone(validate_authored(replace(peak, prompt=peak.prompt.replace("+8t", "-8t"))))
        roots = lessons["ALG.F.IF.8a"].guided
        self.assertIsNone(validate_authored(replace(roots, prompt=roots.prompt.replace("+8", "+9"))))
        positive = lessons["ALG.A.SSE.3a"].application
        self.assertIsNone(validate_authored(replace(positive, prompt=positive.prompt.replace("x^2-16", "x^2-3x+2"))))
        self.assertIsNone(validate_authored(replace(positive, prompt=positive.prompt.replace("x^2-16", "x^2-2"))))

        comparison = lessons["ALG.F.LE.3"]
        self.assertTrue(check(comparison.guided, Response(entries=["1"])))
        self.assertFalse(check(comparison.guided, Response(entries=["5"])))
        self.assertFalse(self.require_check(replace(comparison.independent,
                                                    prompt=comparison.independent.prompt.replace(">3n", ">4n"))).valid)
        self.assertIsNone(validate_authored(replace(comparison.guided,
                                                    prompt=comparison.guided.prompt.replace("2^n", "1^n"))))
        old_task = replace(comparison.guided, answers=("5",),
                           hint="Build an integer table around where the order switches.",
                           explanation="A model can be larger early and smaller later; eventually concerns sufficiently large inputs.")
        progress = CourseProgress()
        progress.record(replace(comparison, guided=old_task), "guided", True, Response(entries=["5"]), now=1000)
        self.assertIsNone(progress.evidence(comparison, "guided"))
        self.assertNotIn(comparison.id, BINDINGS)

    def test_linear_word_problems_use_given_quantities(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("8.EE.C.8a", "application", "5"),
            ("8.EE.C.8b", "application", "6"),
            ("8.EE.C.8c", "application", "4"),
            ("8.F.A.2", "application", "3"),
            ("8.SP.A.2", "application", "-2"),
            ("ALG.A.CED.1", "guided", "12"),
            ("ALG.A.CED.3", "guided", "13"),
            ("ALG.A.CED.3", "independent", "14"),
            ("ALG.A.CED.3", "retention", "18"),
            ("ALG.A.SSE.1a", "independent", "84"),
            ("ALG.F.BF.1b", "independent", "28"),
            ("ALG.F.LE.1b", "application", "4"),
            ("ALG.F.LE.1b", "retention", "125"),
            ("ALG.N.Q.2", "guided", "14"),
            ("ALG.N.Q.2", "independent", "15"),
            ("ALG.N.Q.2", "application", "110"),
            ("ALG.N.Q.2", "retention", "6"),
        )
        for key, stage, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, "linear_word_problem")
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=(wrong,))
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)

        plans = lessons["8.EE.C.8b"].application
        self.assertFalse(self.require_check(replace(plans, prompt=plans.prompt.replace("x+5", "x+6"))).valid)
        self.assertIsNone(validate_authored(replace(plans, prompt=plans.prompt.replace("x+5", "2x"))))
        tickets = lessons["8.EE.C.8c"].application
        self.assertIsNone(validate_authored(replace(tickets, prompt=tickets.prompt.replace("total 10", "total 9"))))
        self.assertIsNone(validate_authored(replace(tickets, prompt=tickets.prompt.replace("are 2 more", "are 12 more"))))
        visits = lessons["ALG.A.CED.1"].guided
        self.assertIsNone(validate_authored(replace(visits, prompt=visits.prompt.replace("$36", "$37"))))
        self.assertIsNone(validate_authored(replace(visits, prompt=visits.prompt.replace("$3 per", "$0 per"))))
        budget = lessons["ALG.A.CED.3"].guided
        self.assertTrue(self.require_check(replace(budget, prompt=budget.prompt.replace("$60", "$64"))).valid)
        self.assertFalse(self.require_check(replace(budget, prompt=budget.prompt.replace("$60", "$65"))).valid)
        seats = lessons["ALG.A.CED.3"].independent
        self.assertIsNone(validate_authored(replace(seats, prompt=seats.prompt.replace("14 are", "31 are"))))
        class_size = lessons["ALG.A.CED.3"].retention
        self.assertTrue(self.require_check(replace(class_size, prompt=class_size.prompt.replace("11 enrolled", "20 enrolled"),
                                                   answers=("0",))).valid)
        tank = lessons["ALG.N.Q.2"].application
        self.assertIsNone(validate_authored(replace(tank, prompt=tank.prompt.replace("6 min", "20 min"))))
        self.assertFalse(self.require_check(replace(tank, labels=("minutes",))).valid)

    def test_function_evaluations_and_context_domains(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("8.SP.A.3", "guided", "function_evaluation", ("12",)),
            ("8.SP.A.3", "application", "function_evaluation", ("6",)),
            ("ALG.A.CED.2", "guided", "function_evaluation", ("14", "4", "13")),
            ("ALG.A.REI.10", "application", "function_evaluation", ("-4", "4")),
            ("ALG.A.SSE.1b", "retention", "function_evaluation", ("14",)),
            ("ALG.F.IF.4", "application", "function_evaluation", ("30",)),
            ("ALG.F.IF.5", "guided", "context_domain", ("12",)),
            ("ALG.F.IF.5", "independent", "context_domain", ("7",)),
            ("ALG.F.IF.5", "application", "context_domain", ("yes",)),
            ("ALG.F.IF.5", "retention", "context_domain", ("31",)),
            ("ALG.F.IF.7e", "application", "function_evaluation", ("1",)),
            ("ALG.F.IF.9", "retention", "function_evaluation", ("8", "8")),
            ("ALG.F.LE.5", "application", "function_evaluation", ("81",)),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)

        model = lessons["ALG.F.LE.5"].application
        self.assertFalse(self.require_check(replace(model, prompt=model.prompt.replace("g(3)", "g(2)"))).valid)
        self.assertIsNone(validate_authored(replace(model, prompt=model.prompt.replace("g(3)", "g(-1)"))))
        q_value = lessons["ALG.A.SSE.1b"].retention
        nested = replace(q_value, prompt="For q(x)=2(x+1)^2, find value at x=2.", answers=("18",))
        self.assertTrue(self.require_check(nested).valid)
        self.assertIsNone(validate_authored(replace(nested, prompt=nested.prompt.replace("(x+1)", "(x/0)"))))
        pair = lessons["ALG.A.REI.10"].application
        self.assertIsNone(validate_authored(replace(pair, prompt=pair.prompt.replace("x=-2 and x=2", "x=2 and x=-2"))))
        self.assertFalse(self.require_check(replace(pair, labels=("right_y", "left_y"))).valid)
        domain = lessons["ALG.F.IF.5"]
        self.assertTrue(self.require_check(replace(domain.independent,
                                                   prompt=domain.independent.prompt.replace("day 9", "day 2"),
                                                   answers=("1",))).valid)
        self.assertIsNone(validate_authored(replace(domain.independent,
                                                    prompt=domain.independent.prompt.replace("day 9", "day 1"))))
        for index in ("0", "5"):
            self.assertTrue(self.require_check(replace(domain.application,
                                                       prompt=domain.application.prompt.replace("t=-1", f"t={index}"),
                                                       answers=("yes",))).valid)
        self.assertIsNone(validate_authored(replace(domain.application,
                                                    prompt=domain.application.prompt.replace("5 seconds", "0 seconds"))))

    def test_clocks_ratios_distributions_and_inequality_selections(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("1.MD.B.3", "guided", "clock_labels", {"answers": ("3:00", "7:00")}),
            ("1.MD.B.3", "application", "clock_labels", {"answers": ("2:30", "11:30")}),
            ("2.MD.C.7", "guided", "clock_labels", {"answers": ("7:30", "3:45")}),
            ("2.MD.C.7", "application", "clock_labels", {"answers": ("5:35", "11:60")}),
            ("6.RP.A.1", "guided", "proportional_reasoning", {"answers": ("5", "3", "5", "3")}),
            ("6.RP.A.1", "application", "proportional_reasoning", {"answers": ("2", "4", "8")}),
            ("6.RP.A.1", "retention", "proportional_reasoning", {"answers": ("7", "2")}),
            ("6.SP.A.2", "retention", "distribution_measures", {"answers": ("3", "2", "3", "5")}),
            ("ALG.A.REI.12", "guided", "point_selection", {"answer": (0, 1, 3)}),
            ("ALG.A.REI.12", "application", "point_selection", {"answer": (1, 2, 3)}),
        )
        for key, stage, family, mutation in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, **mutation)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)

        clock = lessons["2.MD.C.7"].application
        rollover = replace(clock, labels=("12:50 plus 20 minutes", clock.labels[1]),
                           answers=("1:10", clock.answers[1]))
        self.assertTrue(self.require_check(rollover).valid)
        self.assertIsNone(validate_authored(replace(clock, labels=("13:25 plus 10 minutes", clock.labels[1]))))
        written = lessons["1.MD.B.3"].application
        self.assertFalse(self.require_check(replace(written, labels=("half past 3", written.labels[1]))).valid)
        self.assertIsNone(validate_authored(replace(written, labels=("quarter past 2", written.labels[1]))))

        ratio = lessons["6.RP.A.1"]
        old_prompts = {
            "guided": "A tank has 5 green fish and 3 orange fish. Enter the two numbers in the ratio green to orange, then the two numbers in green to all fish.",
            "retention": "There are 7 gold tokens and 2 silver tokens. Give the silver-to-gold ratio as two numbers.",
        }
        for stage, old_prompt in old_prompts.items():
            question = ratio.task(stage)
            self.assertIn("actual counts", question.prompt)
            self.assertIsNone(validate_authored(replace(question, prompt=old_prompt)))
            old_task = replace(question, prompt=old_prompt)
            progress = CourseProgress()
            progress.record(replace(ratio, **{stage: old_task}), stage, True, witness(old_task), now=1000)
            self.assertIsNone(progress.evidence(ratio, stage))
        self.assertNotIn(ratio.id, BINDINGS)
        self.assertFalse(self.require_check(replace(ratio.guided,
                                                    prompt=ratio.guided.prompt.replace("5 green", "6 green"))).valid)
        self.assertIsNone(validate_authored(replace(ratio.application,
                                                    prompt=ratio.application.prompt.replace("4 nuts", "0 nuts"))))

        data = lessons["6.SP.A.2"].retention
        self.assertFalse(self.require_check(replace(data, prompt=data.prompt.replace("0, 3, 6", "0, 3, 8"))).valid)
        inequality = lessons["ALG.A.REI.12"].guided
        boundary = replace(inequality, cards=("(0,1)", *inequality.cards[1:]))
        self.assertTrue(self.require_check(boundary).valid)
        self.assertFalse(self.require_check(replace(boundary, prompt=boundary.prompt.replace("y>", "y>="))).valid)
        self.assertIsNone(validate_authored(replace(inequality, cards=("not a point", *inequality.cards[1:]))))
        region = lessons["ALG.A.REI.12"].application
        self.assertFalse(self.require_check(replace(region, prompt=region.prompt.replace("x>=0", "x>0"))).valid)

    def test_explicit_probability_models_and_quartile_convention(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        old_prompts = {
            ("7.SP.C.8a", "guided"): "Flip two fair coins. How many ordered outcomes are possible, how many have two heads, and what is the probability of two heads?",
            ("7.SP.C.8a", "independent"): "A fair spinner numbered 1, 2, 3 is spun twice. How many ordered outcomes have sum 4, and what is their probability?",
            ("7.SP.C.7a", "guided"): "A fair die is rolled. Find the probability of a 5.",
            ("7.SP.C.7a", "independent"): "A fair four-color spinner has one red section. Find the probability of red.",
            ("7.SP.C.7a", "retention"): "A fair die is rolled 30 times. Predict the number of even results.",
            ("7.SP.C.8b", "application"): "A fair die and fair coin are used. Find the probability of 1 and heads.",
            ("ENRICH.7", "independent"): "A fair coin is flipped twice. Which claims are true?",
            ("ALG.S.ID.1", "retention"): "Construct a box plot for sorted data 1, 1, 3, 4, 4, 7, 7, 9, 9 using the median of each half for quartiles.",
        }
        cases = (
            ("7.SP.C.8a", "guided", "compound_probability", {"answers": ("4", "1", "1/2")}),
            ("7.SP.C.8a", "independent", "compound_probability", {"answers": ("3", "1/9")}),
            ("7.SP.C.7a", "guided", "probability", {"answers": ("1/5",)}),
            ("7.SP.C.7a", "independent", "probability", {"answers": ("1/2",)}),
            ("7.SP.C.7a", "retention", "expected_frequency", {"answers": ("30",)}),
            ("7.SP.C.8b", "application", "compound_probability", {"answers": ("1/6",)}),
            ("ENRICH.7", "independent", "compound_probability_selection", {"answer": (0, 1, 2, 3)}),
            ("ALG.S.ID.1", "retention", "box_plot",
             {"values": (Fraction(1), Fraction(2), Fraction(4), Fraction(7), Fraction(9))}),
        )
        for key, stage, family, mutation in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, **mutation)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
                progress = CourseProgress()
                old_task = replace(task, prompt=old_prompts[(key, stage)])
                progress.record(replace(lessons[key], **{stage: old_task}), stage, True, witness(old_task), now=1000)
                self.assertIsNone(progress.evidence(lessons[key], stage))
            self.assertNotIn(key, BINDINGS)

        spinner = lessons["7.SP.C.8a"].independent
        self.assertFalse(self.require_check(replace(spinner, prompt=spinner.prompt.replace("sum 4", "sum 3"))).valid)
        self.assertIsNone(validate_authored(replace(spinner, prompt=spinner.prompt.replace(" independently", ""))))
        sections = lessons["7.SP.C.7a"].independent
        self.assertIsNone(validate_authored(replace(sections, prompt=sections.prompt.replace("1 red", "5 red"))))
        coin = lessons["ENRICH.7"].independent
        self.assertFalse(self.require_check(replace(coin, cards=("Exactly one head has probability 1/4", *coin.cards[1:]))).valid)
        self.assertIsNone(validate_authored(replace(coin, prompt=coin.prompt.replace(" independently", ""))))
        box = lessons["ALG.S.ID.1"].retention
        ambiguous = box.prompt.replace("Exclude the overall median when finding the medians of the lower and upper halves.",
                                       "Use the median of each half for quartiles.")
        self.assertIsNone(validate_authored(replace(box, prompt=ambiguous)))
        self.assertIsNone(validate_authored(replace(box, prompt=box.prompt.replace("1, 1, 3", "3, 1, 1"))))
        self.assertFalse(self.require_check(replace(box, maximum=8)).valid)

    def test_formula_models_derive_answers_and_reject_invalid_contexts(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("8.EE.C.8b", "retention", ("10",)),
            ("8.F.A.3", "application", ("8",)),
            ("ALG.A.CED.1", "independent", ("0",)),
            ("ALG.A.CED.1", "application", ("8",)),
            ("ALG.A.CED.1", "retention", ("2",)),
            ("ALG.A.CED.4", "guided", ("3",)),
            ("ALG.A.CED.4", "independent", ("6",)),
            ("ALG.A.CED.4", "application", ("-9",)),
            ("ALG.A.CED.4", "retention", ("4",)),
            ("ALG.A.SSE.1a", "guided", ("7", "21")),
            ("ALG.A.SSE.1a", "retention", ("5", "1")),
            ("ALG.A.SSE.1b", "guided", ("1.2", "72")),
            ("ALG.A.SSE.3c", "application", ("1.21",)),
            ("ALG.F.BF.1a", "independent", ("10",)),
            ("ALG.F.IF.7a", "retention", ("-3", "-6")),
        )
        for key, stage, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, "formula_model")
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)

        ball = lessons["ALG.A.CED.1"].independent
        self.assertFalse(self.require_check(replace(ball, prompt=ball.prompt.replace("+20t", "+15t"))).valid)
        self.assertIsNone(validate_authored(replace(ball, prompt=ball.prompt.replace("+20t", "+20t+1"))))
        rectangle = lessons["ALG.A.CED.1"].application
        self.assertIsNone(validate_authored(replace(rectangle, prompt=rectangle.prompt.replace("area 48", "area 0"))))
        self.assertIsNone(validate_authored(replace(rectangle, prompt=rectangle.prompt.replace("area 48", "area 5"))))
        population = lessons["ALG.A.CED.1"].retention
        self.assertFalse(self.require_check(replace(population, prompt=population.prompt.replace("it 40", "it 80"))).valid)
        self.assertIsNone(validate_authored(replace(population, prompt=population.prompt.replace("it 40", "it 35"))))
        resistance = lessons["ALG.A.CED.4"].guided
        self.assertIsNone(validate_authored(replace(resistance, prompt=resistance.prompt.replace("I=3", "I=0"))))
        root = lessons["ALG.A.CED.4"].application
        self.assertIsNone(validate_authored(replace(root, prompt=root.prompt.replace("A=81", "A=2"))))
        line = lessons["ALG.F.IF.7a"].retention
        self.assertIsNone(validate_authored(replace(line, prompt=line.prompt.replace("2x-6", "6"))))
        compounded = lessons["ALG.A.SSE.1b"].guided
        self.assertIsNone(validate_authored(replace(compounded, prompt=compounded.prompt.replace("(1.2)^2 and", "(1.3)^2 and"))))
        yearly = lessons["ALG.A.SSE.3c"].application
        self.assertIsNone(validate_authored(replace(yearly, prompt=yearly.prompt.replace("1.21", "1.2"))))
        previous = (
            ("ALG.A.SSE.1b", "guided", replace(compounded, prompt="For 50(1.2)^2, give repeated factor value and final amount.")),
            ("ALG.A.SSE.3c", "application", replace(yearly,
                prompt="An annual growth factor is 1.21. Give its positive per-year factor.",
                hint="Express one base as a power of another, then multiply exponents.",
                explanation="Exponent laws preserve values when applied to the entire power; rounding a base can make a model approximate.")),
        )
        for key, stage, old_task in previous:
            lesson = lessons[key]
            self.assertIsNone(validate_authored(old_task))
            progress = CourseProgress()
            progress.record(replace(lesson, **{stage: old_task}), stage, True, witness(old_task), now=1000)
            self.assertIsNone(progress.evidence(lesson, stage))
            self.assertNotIn(key, BINDINGS)

    def test_numeric_details_derive_from_prompt_and_detect_mutations(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("6.NS.B.4", "retention", ("7",)),
            ("6.EE.B.6", "retention", ("2",)),
            ("7.NS.A.1c", "application", ("-7",)),
            ("7.EE.B.3", "application", ("7/2",)),
            ("7.SP.A.2", "retention", ("7",)),
            ("8.SP.A.4", "retention", ("12",)),
            ("ALG.A.REI.5", "application", ("2", "1", "8")),
            ("ALG.A.SSE.1a", "application", ("20",)),
            ("ALG.A.SSE.1b", "independent", ("10",)),
            ("ALG.S.ID.1", "independent", ("1",)),
        )
        for key, stage, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, "prompt_numeric_details")
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        factor = lessons["6.NS.B.4"].retention
        self.assertIsNone(validate_authored(replace(factor, prompt=factor.prompt.replace("2+3", "0+0"))))
        elements = lessons["6.EE.B.6"].retention
        self.assertTrue(self.require_check(replace(elements, prompt=elements.prompt.replace("0,1,2", "0,1,1"),
                                                   answers=("2",))).valid)
        self.assertTrue(self.require_check(replace(elements, prompt=elements.prompt.replace("0,1,2", "0,-0,1"),
                                                   answers=("2",))).valid)
        data = lessons["ALG.S.ID.1"].independent
        self.assertFalse(self.require_check(replace(data, prompt=data.prompt.replace("equal 3", "equal 5"))).valid)
        sums = lessons["ALG.A.REI.5"].application
        self.assertFalse(self.require_check(replace(sums, prompt=sums.prompt.replace("x-y=2", "x-y=3"))).valid)
        self.assertIsNone(validate_authored(replace(sums, prompt=sums.prompt.replace("x-y", "xy"))))

    def test_numeric_classifications_use_exact_rules(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("4.OA.B.4", "application", "no"),
            ("8.F.A.3", "guided", "no"),
            ("8.F.A.3", "independent", "yes"),
            ("8.F.B.5", "retention", "yes"),
            ("ALG.A.REI.12", "retention", "yes"),
            ("ALG.N.RN.3", "guided", "rational"),
            ("ALG.N.RN.3", "independent", "rational"),
            ("ALG.N.RN.3", "application", "irrational"),
            ("ALG.N.RN.3", "retention", "irrational"),
        )
        for key, stage, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, "numeric_classification")
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=(wrong,))
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        linear = lessons["8.F.A.3"].guided
        self.assertFalse(self.require_check(replace(linear, prompt=linear.prompt.replace("3x+1", "x²"))).valid)
        self.assertIsNone(validate_authored(replace(linear, prompt=linear.prompt.replace("3x+1", "x^3"))))
        multiple = lessons["4.OA.B.4"].application
        self.assertIsNone(validate_authored(replace(multiple, prompt=multiple.prompt.replace("of 7", "of 0"))))
        point = lessons["ALG.A.REI.12"].retention
        self.assertFalse(self.require_check(replace(point, prompt=point.prompt.replace("y<", "y<="))).valid)
        self.assertIsNone(validate_authored(replace(point, prompt=point.prompt.replace("(1,-1)", "(1,0)"))))
        radical = lessons["ALG.N.RN.3"].guided
        self.assertFalse(self.require_check(replace(radical, prompt=radical.prompt.replace("sqrt(3)", "sqrt(9)"))).valid)
        zero = lessons["ALG.N.RN.3"].application
        self.assertFalse(self.require_check(replace(zero, prompt=zero.prompt.replace("0*sqrt", "1*sqrt"))).valid)
        fraction = lessons["ALG.N.RN.3"].independent
        self.assertIsNone(validate_authored(replace(fraction, prompt=fraction.prompt.replace("1/2", "1/0"))))

    def test_category_questions_include_data_and_all_true_claims(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        for key in ("K.MD.B.3", "1.MD.C.4", "2.MD.D.10"):
            lesson = lessons[key]
            with self.subTest(key=key):
                summary, selection = lesson.independent, lesson.application
                self.assertEqual(self.require_check(summary).family, "category_summary")
                self.assertTrue(self.require_check(summary).valid)
                self.assertEqual(self.require_check(selection).family, "category_selection")
                self.assertTrue(self.require_check(selection).valid)
                self.assertEqual(set(selection.answer), {0, 1, 2})
                previous_summary = replace(summary, prompt="Find the total and the category difference.")
                previous_selection = replace(selection, prompt="Select true statements about category counts.",
                                             explanation="Six is largest; four exceeds two by two.", answer=(1, 2))
                for stage, old_task in (("independent", previous_summary), ("application", previous_selection)):
                    self.assertIsNone(validate_authored(old_task))
                    progress = CourseProgress()
                    progress.record(replace(lesson, **{stage: old_task}), stage, True, witness(old_task), now=1000)
                    self.assertIsNone(progress.evidence(lesson, stage))
                self.assertNotIn(key, BINDINGS)
                self.assertFalse(self.require_check(replace(selection, answer=(1, 2))).valid)
                self.assertTrue(check(selection, Response(indices=[0, 1, 2])))
                self.assertFalse(check(selection, Response(indices=[1, 2])))
        changed = lessons["K.MD.B.3"].application
        self.assertFalse(self.require_check(replace(changed, prompt=changed.prompt.replace("4, 2, 6, 3", "4, 2, 7, 3"))).valid)
        self.assertIsNone(validate_authored(replace(changed, cards=("An unsupported statement", *changed.cards[1:]))))

    def test_bar_sources_are_independent_of_stored_heights(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("K.MD.B.3", "guided", "Build a single-unit graph for the supplied categories."),
            ("K.MD.B.3", "retention", "Build a second category graph."),
            ("1.MD.C.4", "guided", "Build a single-unit graph for the supplied categories."),
            ("1.MD.C.4", "retention", "Build a second category graph."),
            ("2.MD.D.9", "application", "Graph counts of the listed lengths."),
            ("2.MD.D.10", "guided", "Build a single-unit graph for the supplied categories."),
            ("2.MD.D.10", "retention", "Build a second category graph."),
            ("ENRICH.1", "guided", "Build bars for booth totals."),
            ("ENRICH.2", "guided", "Build four exhibit bars."),
            ("3.MD.B.3", "guided", "Build a scaled bar display for category totals."),
        )
        for key, stage, old_prompt in cases:
            with self.subTest(key=key, stage=stage):
                lesson = lessons[key]
                task = lesson.task(stage)
                self.assertEqual(self.require_check(task).family, "category_bars")
                self.assertTrue(self.require_check(task).valid)
                altered = replace(task, heights=(0, *task.heights[1:]))
                self.assertTrue(check(altered, witness(altered)))
                self.assertFalse(self.require_check(altered).valid)
                old_task = replace(task, prompt=old_prompt)
                self.assertIsNone(validate_authored(old_task))
                progress = CourseProgress()
                progress.record(replace(lesson, **{stage: old_task}), stage, True, witness(old_task), now=1000)
                self.assertIsNone(progress.evidence(lesson, stage))
                self.assertNotIn(key, BINDINGS)
        task = lessons["K.MD.B.3"].guided
        self.assertFalse(self.require_check(replace(task, prompt=task.prompt.replace("blue=2", "blue=3"))).valid)
        self.assertFalse(self.require_check(replace(task, labels=("gold", "blue", "green"))).valid)
        self.assertFalse(self.require_check(replace(task, maximum=3)).valid)
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("gold=4", "gold=many"))))

    def test_counting_sequences_match_explicit_start_step_and_end(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("K.CC.A.1", "guided", "Count by ones, including the endpoint."),
            ("K.CC.A.1", "independent", "Count by tens to one hundred."),
            ("K.CC.A.2", "guided", "Continue counting from the displayed start."),
            ("K.CC.A.2", "independent", "Continue by ones from a different start."),
            ("1.OA.C.5", "guided", "Count on from the starting number by ones."),
            ("1.OA.C.5", "independent", "Count backward from the given number."),
            ("1.NBT.A.1", "guided", "Continue by ones across the next decade."),
            ("1.NBT.A.1", "independent", "Continue by ones from a different start."),
            ("2.NBT.A.2", "guided", "Skip-count by fives, including the endpoint."),
            ("2.NBT.A.2", "independent", "Skip-count by hundreds."),
            ("2.NBT.A.2", "application", "Skip-count by tens."),
        )
        for key, stage, old_prompt in cases:
            with self.subTest(key=key, stage=stage):
                lesson = lessons[key]
                task = lesson.task(stage)
                self.assertEqual(self.require_check(task).family, "arithmetic_sequence")
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, start=task.start + task.step)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
                old_task = replace(task, prompt=old_prompt)
                self.assertIsNone(validate_authored(old_task))
                progress = CourseProgress()
                progress.record(replace(lesson, **{stage: old_task}), stage, True, witness(old_task), now=1000)
                self.assertIsNone(progress.evidence(lesson, stage))
        sequence = lessons["1.OA.C.5"].independent
        self.assertIsNone(validate_authored(replace(sequence, prompt=sequence.prompt.replace("down by 1", "up by 1"))))
        self.assertIsNone(validate_authored(replace(sequence, prompt=sequence.prompt.replace("down by 1", "down by 0"))))
        self.assertFalse(self.require_check(replace(sequence, step=1)).valid)

    def test_quadrilateral_constructions_match_prompt_and_accept_alternatives(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("K.G.B.5", "guided", [(0, 0), (3, 0), (3, 2), (0, 2)]),
            ("1.G.A.1", "application", [(0, 0), (3, 0), (3, 2), (0, 2)]),
            ("2.G.A.1", "application", [(2, 0), (4, 2), (2, 4), (0, 2)]),
            ("3.G.A.1", "application", [(0, 0), (5, 0), (2, 1), (0, 4)]),
            ("4.G.A.2", "application", [(0, 0), (4, 0), (4, 2), (0, 2)]),
            ("5.G.B.3", "application", [(0, 0), (4, 0), (4, 4), (0, 4)]),
        )
        for key, stage, alternate in cases:
            with self.subTest(key=key):
                task = lessons[key].task(stage)
                self.assertTrue(self.require_check(task).valid)
                self.assertIsNotNone(task.geometry)
                assert task.geometry is not None
                altered = replace(task, geometry=replace(task.geometry, shape="polygon"))
                self.assertTrue(check(altered, witness(altered)))
                self.assertFalse(self.require_check(altered).valid)
                self.assertTrue(check(task, Response(points=alternate)))
                self.assertTrue(self.require_check(replace(task, points=tuple(alternate))).valid)
        task = lessons["3.G.A.1"].application
        crossed = replace(task, points=((0, 0), (4, 4), (4, 0), (0, 4)))
        self.assertFalse(self.require_check(crossed).valid)
        self.assertIsNone(validate_authored(replace(task, prompt="Draw any shape.")))

    def test_elapsed_time_uses_clock_arithmetic_and_requires_duration_bound(self) -> None:
        lesson = next(item for item in self.lessons if item.id == "3.MD.A.1")
        for stage in TASK_STAGES:
            with self.subTest(stage=stage):
                task = lesson.task(stage)
                self.assertTrue(self.require_check(task).valid)
                bad = replace(task, answers=("1" if task.labels == ("minutes",) else "1:00",))
                self.assertTrue(check(bad, witness(bad)))
                self.assertFalse(self.require_check(bad).valid)
        start = replace(lesson.application, prompt="Practice ends 12:00 after 45 minutes. Start time?",
                        answers=("11:15",))
        self.assertTrue(self.require_check(start).valid)
        duration = replace(lesson.independent,
                           prompt="A bus leaves 11:50 and arrives 12:10. The trip lasts less than 12 hours. Trip length?",
                           answers=("20",))
        self.assertTrue(self.require_check(duration).valid)
        self.assertIsNone(validate_authored(replace(duration, prompt=duration.prompt.replace(
            " The trip lasts less than 12 hours.", ""))))
        self.assertIsNone(validate_authored(replace(start, prompt=start.prompt.replace("12:00", "13:00"))))
        old_prompts = {
            "independent": "A bus leaves 4:48 and arrives 5:26. Trip length?",
            "retention": "A film runs 1:35 to 2:20. Duration?",
        }
        for stage, old_prompt in old_prompts.items():
            old_task = replace(lesson.task(stage), prompt=old_prompt)
            self.assertIsNone(validate_authored(old_task))
            progress = CourseProgress()
            progress.record(replace(lesson, **{stage: old_task}), stage, True, witness(old_task), now=1000)
            self.assertIsNone(progress.evidence(lesson, stage))

    def test_explicit_sequence_rules_are_checked_and_invalidate_old_evidence(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        old_prompts = {
            "independent": "A design starts with 4 tiles and adds 3 per stage. Count at stage 5.",
            "application": "Find the next term: 7, 12, 17, 22, __.",
        }
        for key in ("3.OA.D.9", "4.OA.C.5"):
            for stage, old_prompt in old_prompts.items():
                with self.subTest(key=key, stage=stage):
                    lesson = lessons[key]
                    task = lesson.task(stage)
                    self.assertTrue(self.require_check(task).valid)
                    bad = replace(task, answers=("99",))
                    self.assertTrue(check(bad, witness(bad)))
                    self.assertFalse(self.require_check(bad).valid)
                    old_task = replace(task, prompt=old_prompt)
                    self.assertIsNone(validate_authored(old_task))
                    progress = CourseProgress()
                    progress.record(replace(lesson, **{stage: old_task}), stage, True, witness(old_task), now=1000)
                    self.assertIsNone(progress.evidence(lesson, stage))
        task = lessons["3.OA.D.9"].application
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("17", "18"))))

    def test_group_and_fraction_stories_derive_answers_from_givens(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("1.OA.A.2", "application"),
            ("3.OA.A.3", "retention"),
            ("3.OA.B.6", "guided"),
            ("3.OA.D.8", "guided"),
            ("3.OA.D.8", "application"),
            ("4.OA.A.1", "guided"),
            ("4.OA.A.2", "application"),
            ("4.OA.A.3", "independent"),
            ("4.OA.A.3", "retention"),
            ("4.NF.B.3b", "application"),
            ("5.MD.A.1", "application"),
            ("ENRICH.3", "retention"),
            ("ENRICH.4", "application"),
        )
        for key, stage in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertTrue(self.require_check(task).valid)
                wrong = "1 r 1" if key == "4.OA.A.2" else "999"
                bad = replace(task, answers=(wrong, *task.answers[1:]))
                self.assertTrue(check(bad, witness(bad)))
                self.assertFalse(self.require_check(bad).valid)
        share = lessons["3.OA.B.6"].guided
        self.assertFalse(self.require_check(replace(share, prompt=share.prompt.replace("48", "42"))).valid)
        self.assertIsNone(validate_authored(replace(share, prompt=share.prompt.replace("6 bags", "0 bags"))))
        self.assertIsNone(validate_authored(replace(share, prompt=share.prompt.replace("48", "47"))))
        coach = lessons["3.OA.D.8"].application
        self.assertIsNone(validate_authored(replace(coach, prompt=coach.prompt.replace("48", "47"))))
        rope = lessons["4.OA.A.2"].application
        self.assertFalse(self.require_check(replace(rope, answers=("8 r 6",))).valid)
        self.assertIsNone(validate_authored(replace(rope, prompt=rope.prompt.replace("6 m lengths", "0 m lengths"))))
        fraction = lessons["4.NF.B.3b"].application
        self.assertIsNone(validate_authored(replace(fraction, prompt=fraction.prompt.replace("?/5", "?/6"))))
        self.assertIsNone(validate_authored(replace(fraction, prompt=fraction.prompt.replace("1/5", "5/5"))))
        supplies = lessons["1.OA.A.2"].application
        self.assertFalse(self.require_check(replace(supplies, labels=("7 + 7 + 5 pencils", *supplies.labels[1:]))).valid)
        self.assertIsNone(validate_authored(replace(supplies, labels=("three pencils", *supplies.labels[1:]))))

    def test_story_clarifications_invalidate_prior_stage_evidence(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("3.OA.A.3", "retention", "Share 72 counters among 8 teams. Counters per team?"),
            ("3.OA.B.6", "guided", "Share 48 beads among 6 bags. How many per bag?"),
            ("3.OA.D.8", "guided", "Four bags hold 8 shells each; 9 shells are given away. How many remain?"),
            ("3.OA.D.8", "application", "A coach shares 48 cones among 6 teams, then each team gets 2 more. Cones per team?"),
            ("4.OA.A.3", "independent", "Share 50 stickers among 6 players. How many stickers are left over?"),
            ("4.OA.A.3", "retention", "A 398-seat hall is split into 6 equal sections. How many seats remain unassigned?"),
            ("4.NF.B.3b", "application", "How many positive same-denominator parts are in 4/5 = 1/5 + ?/5?"),
            ("5.MD.A.1", "application", "A 1.5 L bottle and 250 mL cup are used. How many mL are in both amounts?"),
            ("ENRICH.3", "retention", "How many unit squares are in a 5-by-4 rectangle?"),
        )
        for key, stage, prompt in cases:
            with self.subTest(key=key, stage=stage):
                lesson = lessons[key]
                task = lesson.task(stage)
                old_task = replace(task, prompt=prompt, labels=("parts",) if key == "4.NF.B.3b" else task.labels)
                self.assertIsNone(validate_authored(old_task))
                progress = CourseProgress()
                progress.record(replace(lesson, **{stage: old_task}), stage, True, witness(old_task), now=1000)
                self.assertIsNone(progress.evidence(lesson, stage))

    def test_rates_and_models_are_derived_from_prompt_quantities(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("7.RP.A.2b", "guided"), ("7.RP.A.2d", "application"),
            ("8.F.A.2", "guided"), ("8.F.B.5", "guided"), ("ALG.F.IF.9", "guided"),
            ("ALG.F.LE.1b", "independent"), ("ALG.F.LE.1c", "application"),
            ("ALG.F.LE.2", "application"), ("ALG.F.LE.2", "retention"),
            ("ALG.F.LE.5", "guided"),
            ("ALG.N.Q.1", "guided"), ("ALG.N.Q.1", "independent"),
            ("ALG.N.Q.1", "application"), ("ALG.N.Q.1", "retention"),
            ("ALG.S.ID.2", "application"), ("ALG.S.ID.6c", "application"),
            ("ALG.S.ID.7", "guided"), ("ALG.S.ID.7", "independent"),
            ("ALG.S.ID.7", "application"),
        )
        for key, stage in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, "rate_model")
                self.assertTrue(self.require_check(task).valid)
                wrong = replace(task, answers=("999", *task.answers[1:]))
                self.assertTrue(check(wrong, witness(wrong)))
                self.assertFalse(self.require_check(wrong).valid)
        table = lessons["8.F.A.2"].guided
        self.assertIsNone(validate_authored(replace(table, prompt=table.prompt.replace("(2,8)", "(0,8)"))))
        line = lessons["ALG.S.ID.7"].application
        self.assertFalse(self.require_check(replace(line, prompt=line.prompt.replace("-3x+8", "-4x+8"))).valid)
        self.assertIsNone(validate_authored(replace(line, prompt=line.prompt.replace("-3x+8", "x*x+8"))))
        car = lessons["ALG.N.Q.1"].retention
        self.assertIsNone(validate_authored(replace(car, prompt=car.prompt.replace("100 km", "0 km"))))
        exponential = lessons["ALG.F.LE.2"].application
        alternate = replace(exponential, prompt=exponential.prompt.replace("12 at x=2", "48 at x=2"),
                            answers=("3", "4"))
        self.assertTrue(self.require_check(alternate).valid)
        self.assertIsNone(validate_authored(replace(exponential, prompt=exponential.prompt.replace("12 at x=2", "6 at x=2"))))
        self.assertIsNone(validate_authored(replace(exponential, prompt=exponential.prompt.replace("equal positive factors", "equal factors"))))

    def test_model_prompt_clarifications_invalidate_old_evidence(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("7.RP.A.2b", "guided", "For y=4x find k."),
            ("7.RP.A.2d", "application", "A graph of distance in kilometers against hours has rate 6 km/h. What y-value corresponds to one hour?"),
            ("8.F.A.2", "guided", "A table has (0,2) and (2,8). Find its rate."),
            ("8.F.B.5", "guided", "A graph moves from (0,1) to (2,5). Find its rate of change."),
            ("ALG.F.LE.2", "application", "An exponential rule has value 3 at x=0 and 12 at x=2 with equal factors. Give initial value and base."),
            ("ALG.F.LE.2", "retention", "Exponential values are 5 at n=0 and 20 at n=2. Give initial value and factor."),
        )
        for key, stage, prompt in cases:
            with self.subTest(key=key, stage=stage):
                lesson = lessons[key]
                task = lesson.task(stage)
                old_task = replace(task, prompt=prompt)
                self.assertIsNone(validate_authored(old_task))
                progress = CourseProgress()
                progress.record(replace(lesson, **{stage: old_task}), stage, True, witness(old_task), now=1000)
                self.assertIsNone(progress.evidence(lesson, stage))

    def test_probability_outcomes_and_simulation_mapping(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("7.SP.C.5", "guided"), ("7.SP.C.5", "independent"), ("7.SP.C.5", "retention"),
            ("7.SP.C.8b", "guided"), ("7.SP.C.8b", "independent"), ("7.SP.C.8b", "retention"),
            ("7.SP.C.8c", "independent"),
        )
        for key, stage in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertTrue(self.require_check(task).valid)
                wrong = replace(task, answers=("999",))
                self.assertTrue(check(wrong, witness(wrong)))
                self.assertFalse(self.require_check(wrong).valid)
        comparison = lessons["7.SP.C.5"].guided
        self.assertIsNone(validate_authored(replace(comparison, prompt=comparison.prompt.replace("4/5", "1/5"))))
        self.assertIsNone(validate_authored(replace(comparison, prompt=comparison.prompt.replace("4/5", "5/4"))))
        spinners = lessons["7.SP.C.8b"].retention
        changed = replace(spinners, prompt=spinners.prompt.replace("sum to 6", "sum to 4"), answers=("3",))
        self.assertTrue(self.require_check(changed).valid)
        digit = lessons["7.SP.C.8c"].independent
        self.assertIsNone(validate_authored(replace(digit, prompt=digit.prompt.replace("3/10", "1/3"))))
        self.assertIsNone(validate_authored(replace(digit, prompt=digit.prompt.replace("3/10", "11/10"))))

    def test_ratio_total_selection_checks_simplified_ratio_and_whole_counts(self) -> None:
        task = next(item for item in self.lessons if item.id == "ENRICH.6").independent
        self.assertTrue(self.require_check(task).valid)
        altered = replace(task, answer=(0, 1, 2, 3))
        self.assertTrue(check(altered, witness(altered)))
        self.assertFalse(self.require_check(altered).valid)
        self.assertTrue(self.require_check(replace(task, prompt=task.prompt.replace("3:4", "6:8"))).valid)
        self.assertFalse(self.require_check(replace(task, cards=("0", *task.cards[1:]))).valid)
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("3:4", "0:4"))))
        self.assertIsNone(validate_authored(replace(task, cards=("not a number", *task.cards[1:]))))
        self.assertIsNone(validate_authored(replace(task, cards=("9" * 100, *task.cards[1:]))))

    def test_outcome_prompt_clarifications_invalidate_old_evidence(self) -> None:
        lesson = next(item for item in self.lessons if item.id == "7.SP.C.8b")
        old_prompts = {
            "guided": "A fair coin and a fair three-section spinner are used. How many ordered pairs exist?",
            "independent": "Two fair coins are tossed. How many ordered pairs have exactly one head?",
            "retention": "Two fair three-section spinners numbered 1 to 3 are spun. How many pairs sum to 6?",
        }
        for stage, prompt in old_prompts.items():
            with self.subTest(stage=stage):
                old_task = replace(lesson.task(stage), prompt=prompt)
                self.assertIsNone(validate_authored(old_task))
                progress = CourseProgress()
                progress.record(replace(lesson, **{stage: old_task}), stage, True, witness(old_task), now=1000)
                self.assertIsNone(progress.evidence(lesson, stage))

    def test_counter_and_partition_constructions_match_their_givens(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("K.CC.B.5", "guided"), ("1.NBT.B.2c", "independent"),
            ("2.OA.C.3", "guided"), ("2.OA.C.3", "retention"),
            ("2.G.A.3", "guided"), ("2.G.A.3", "independent"), ("ENRICH.K", "guided"),
        )
        for key, stage in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertTrue(self.require_check(task).valid)
                bad = replace(task, counts=(task.counts[0]-1, *task.counts[1:]))
                self.assertTrue(check(bad, witness(bad)))
                self.assertFalse(self.require_check(bad).valid)
        pairs = lessons["2.OA.C.3"].retention
        self.assertFalse(self.require_check(replace(pairs, columns=6)).valid)
        self.assertIsNone(validate_authored(replace(pairs, prompt=pairs.prompt.replace("nine", "ten"))))
        lanterns = lessons["ENRICH.K"].guided
        self.assertIsNone(validate_authored(replace(lanterns, prompt=lanterns.prompt.replace("six blue", "five blue"))))
        tens = lessons["1.NBT.B.2c"].independent
        self.assertFalse(self.require_check(replace(tens, rows=9)).valid)

    def test_paired_sequence_plots_accept_any_order_and_invalidate_old_evidence(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("5.OA.B.3", "independent", "Graph corresponding terms for x: start 1, add 2; y: start 2, add 2."),
            ("ENRICH.5", "application", "Graph corresponding terms for x: start at 1, add 2; y: start at 2, add 2."),
        )
        for key, stage, prompt in cases:
            with self.subTest(key=key):
                lesson = lessons[key]
                task = lesson.task(stage)
                self.assertTrue(self.require_check(task).valid)
                self.assertTrue(check(task, Response(points=list(reversed(task.points)))))
                wrong = replace(task, points=((1, 2), (3, 4), (5, 6), (7, 9)))
                self.assertTrue(check(wrong, witness(wrong)))
                self.assertFalse(self.require_check(wrong).valid)
                self.assertFalse(self.require_check(replace(task, ordered=True)).valid)
                self.assertFalse(self.require_check(replace(task, bounds=(0, 6, 0, 10))).valid)
                old_task = replace(task, prompt=prompt, ordered=True)
                self.assertIsNone(validate_authored(old_task))
                progress = CourseProgress()
                progress.record(replace(lesson, **{stage: old_task}), stage, True, witness(old_task), now=1000)
                self.assertIsNone(progress.evidence(lesson, stage))
        task = lessons["5.OA.B.3"].independent
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace(
            "increases by 2", "increases by 0"))))

    def test_equal_width_regions_require_geometry_not_just_color_counts(self) -> None:
        task = next(item for item in self.lessons if item.id == "ENRICH.3").guided
        self.assertEqual(self.require_check(task).family, "equal_width_regions")
        self.assertTrue(self.require_check(task).valid)
        unconstrained = replace(task, vertical_split=False)
        self.assertTrue(check(unconstrained, witness(unconstrained)))
        self.assertFalse(self.require_check(unconstrained).valid)
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("3-by-8", "3-by-7"))))
        self.assertIsNone(validate_authored(replace(task, prompt="Split the array.")))

    def test_tens_row_oracle_derives_values_and_requires_construction_constraint(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        for key in ("1.NBT.C.4", "1.NBT.C.6"):
            with self.subTest(key=key):
                task = lessons[key].application
                self.assertEqual(self.require_check(task).family, "blue_tens_rows")
                self.assertTrue(self.require_check(task).valid)
                self.assertFalse(self.require_check(replace(task, blue_tens_rows=False)).valid)
                self.assertFalse(self.require_check(replace(task, counts=(10, *task.counts[1:]))).valid)
                self.assertFalse(self.require_check(replace(task, columns=9)).valid)
                self.assertFalse(self.require_check(replace(task, rows=1)).valid)
                self.assertIsNone(validate_authored(replace(task, prompt="Show the answer.")))
        addition = lessons["1.NBT.C.4"].application
        self.assertFalse(self.require_check(replace(addition, prompt=addition.prompt.replace("23 plus 4", "23 plus 5"))).valid)
        subtraction = lessons["1.NBT.C.6"].application
        self.assertIsNone(validate_authored(replace(subtraction, prompt=subtraction.prompt.replace("50 minus 20", "51 minus 20"))))

    def test_measurement_precision_uses_given_values_and_resolution(self) -> None:
        lesson = next(item for item in self.lessons if item.id == "ALG.N.Q.3")
        for stage in TASK_STAGES:
            with self.subTest(stage=stage):
                task = lesson.task(stage)
                self.assertEqual(self.require_check(task).family, "measurement_precision")
                self.assertTrue(self.require_check(task).valid)
                bad = replace(task, answers=(str(Fraction(task.answers[0]) + 1),))
                self.assertFalse(self.require_check(bad).valid)
                self.assertFalse(self.require_check(replace(task, labels=("wrong unit",))).valid)
        task = lesson.guided
        self.assertTrue(self.require_check(replace(task, prompt=task.prompt.replace("17.6", "18.4"))).valid)
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("17.6", "17.5"))))
        task = lesson.application
        finer = replace(task, prompt=task.prompt.replace("0.1 km", "0.001 km"), answers=("3",))
        self.assertTrue(self.require_check(finer).valid)
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("0.1 km", "0.25 km"))))
        temperature = lesson.retention
        negative = replace(temperature, prompt=temperature.prompt.replace("21.7", "-1.7"), answers=("-2",))
        self.assertTrue(self.require_check(negative).valid)

    def test_equal_parts_and_unit_cubes_derive_answers_from_prompt(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (("3.G.A.2", "retention", "fraction_parts"),
                 ("5.MD.C.3a", "guided", "unit_cube_volume"),
                 ("5.MD.C.3a", "application", "unit_cube_volume"),
                 ("5.MD.C.3a", "retention", "unit_cube_volume"))
        for key, stage, family in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                self.assertFalse(self.require_check(replace(task, answers=("42",))).valid)
                self.assertFalse(self.require_check(replace(task, labels=("wrong",))).valid)
        parts = lessons["3.G.A.2"].retention
        self.assertTrue(self.require_check(replace(parts, prompt=parts.prompt.replace("Six", "Four"),
                                                  answers=("1/4",))).valid)
        self.assertIsNone(validate_authored(replace(parts, prompt=parts.prompt.replace("equal-area", "unequal"))))
        cubes = lessons["5.MD.C.3a"].retention
        self.assertTrue(self.require_check(replace(cubes, prompt=cubes.prompt.replace("Three", "Five"),
                                                  answers=("5",))).valid)
        self.assertIsNone(validate_authored(replace(cubes, prompt=cubes.prompt.replace("unit cubes", "cubes"))))

    def test_function_contexts_derive_each_result_from_the_prompt(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("ALG.F.BF.1b", "application"), ("ALG.F.BF.3", "guided"),
            ("ALG.F.BF.3", "independent"), ("ALG.F.BF.3", "application"),
            ("ALG.F.BF.3", "retention"), ("ALG.F.IF.7b", "retention"),
            ("ALG.F.IF.9", "application"), ("ALG.F.LE.5", "independent"),
            ("ALG.S.ID.6c", "retention"),
        )
        for key, stage in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertTrue(self.require_check(task).valid)
                self.assertFalse(self.require_check(replace(task, answers=("wrong", *task.answers[1:]))).valid)
                self.assertFalse(self.require_check(replace(task, labels=("wrong", *task.labels[1:]))).valid)
        task = lessons["ALG.F.BF.3"].independent
        self.assertTrue(self.require_check(replace(task, prompt=task.prompt.replace("x-4", "x+4"),
                                                  answers=("-4",))).valid)
        task = lessons["ALG.F.BF.3"].retention
        self.assertTrue(self.require_check(replace(task, prompt=task.prompt.replace("f(3)", "f(2)"),
                                                  answers=("no",))).valid)
        task = lessons["ALG.F.BF.3"].application
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("3f(2)", "3f(3)"))))
        task = lessons["ALG.F.IF.7b"].retention
        negative = replace(task, prompt=task.prompt.replace("x=4", "x=-2"),
                           labels=("f_of_-2",), answers=("-6",))
        self.assertTrue(self.require_check(negative).valid)
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("x>=0", "x>=1"))))
        task = lessons["ALG.F.LE.5"].independent
        self.assertTrue(self.require_check(replace(task, prompt=task.prompt.replace("f(1)=9", "f(1)=7"),
                                                  answers=("4", "3"))).valid)
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("f(1)=9", "f(1)=2"))))
        task = lessons["ALG.F.IF.9"].application
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("(0,4)", "(1,4)"))))

    def test_elementary_select_cards_are_independently_evaluated(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (("K.NBT.A.1", "application"), ("1.OA.B.3", "guided"),
                 ("1.MD.B.3", "independent"), ("2.MD.C.7", "independent"))
        for key, stage in cases:
            with self.subTest(key=key):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, "elementary_selection")
                self.assertTrue(self.require_check(task).valid)
                self.assertFalse(self.require_check(replace(task, answer=(0,))).valid)
                self.assertTrue(self.require_check(replace(task, answer=tuple(reversed(task.answer)))).valid)
                self.assertIsNone(validate_authored(replace(task, cards=(*task.cards[:-1], "Unknown statement"))))
        teen = lessons["K.NBT.A.1"].application
        corrected = replace(teen, cards=(teen.cards[0], "12 is 10 and 2 more", *teen.cards[2:]),
                            answer=(0, 1, 2, 3))
        self.assertTrue(self.require_check(corrected).valid)
        clock = lessons["1.MD.B.3"].independent
        self.assertTrue(self.require_check(replace(clock, cards=(*clock.cards[:2],
                                                               "At 9:05 the minute hand points to 1"),
                                                  answer=(0, 1, 2))).valid)
        self.assertIsNone(validate_authored(replace(clock, cards=(*clock.cards[:2],
                                                                  "At 9:02 the minute hand points to 1"))))
        strategy = lessons["1.OA.B.3"].guided
        regrouped = replace(strategy, cards=(strategy.cards[0], "Group 2+6+4 as 8+4", *strategy.cards[2:]))
        self.assertTrue(self.require_check(regrouped).valid)
        bad_swap = replace(strategy, cards=("Swap 8+3 to 5+6", *strategy.cards[1:]))
        self.assertFalse(self.require_check(bad_swap).valid)

    def test_split_order_prompt_specifies_direction_and_invalidates_old_evidence(self) -> None:
        lesson = next(item for item in self.lessons if item.id == "K.OA.A.3")
        task = lesson.retention
        self.assertEqual(self.require_check(task).family, "ordering")
        self.assertTrue(self.require_check(task).valid)
        self.assertFalse(self.require_check(replace(task, answer=tuple(reversed(task.answer)))).valid)
        legacy = replace(lesson, retention=replace(task, prompt="Order splits by first part."))
        self.assertIsNone(validate_authored(legacy.retention))
        progress = CourseProgress()
        progress.record(legacy, "retention", True, witness(legacy.retention), now=1000)
        self.assertIsNone(progress.evidence(lesson, "retention"))

    def test_early_grade_numeric_labels_and_comparisons(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("K.CC.A.3", "guided", "collection_labels", ("1", "20")),
            ("1.NBT.B.2c", "guided", "place_value_labels", ("40", "9")),
            ("1.NBT.B.2c", "application", "place_value_labels", ("6", "20")),
            ("2.NBT.A.1b", "guided", "place_value_labels", ("600", "9")),
            ("2.NBT.A.1b", "application", "place_value_labels", ("3", "800")),
            ("2.NBT.A.3", "application", "place_value_labels", ("629", "950")),
            ("1.OA.A.1", "application", "comparison_story_labels", ("15", "15")),
            ("2.OA.A.1", "retention", "comparison_story_labels", ("38", "61")),
            ("1.OA.D.7", "independent", "equation_truth", ("true", "true")),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        place = lessons["1.NBT.B.2c"].guided
        self.assertIsNone(validate_authored(replace(place, labels=("43 has __ tens", *place.labels[1:]))))
        equations = lessons["1.OA.D.7"].independent
        self.assertFalse(self.require_check(replace(equations, labels=("9 = 6 + 2", equations.labels[1]))).valid)
        self.assertIsNone(validate_authored(replace(equations, labels=("x = 6 + 2", equations.labels[1]))))
        comparisons = lessons["K.CC.C.6"].application
        self.assertTrue(self.require_check(comparisons).valid)
        corrupted = replace(comparisons, answer=(1,))
        self.assertTrue(check(corrupted, witness(corrupted)))
        self.assertFalse(self.require_check(corrupted).valid)
        self.assertIsNone(validate_authored(replace(comparisons, cards=("not a numeric comparison",))))
        order = lessons["K.G.A.1"].independent
        self.assertTrue(self.require_check(order).valid)
        self.assertFalse(self.require_check(replace(order, answer=(0, 1, 2))).valid)
        self.assertIsNone(validate_authored(replace(order, cards=("triangle", "quadrilateral", "rectangle"))))

    def test_early_grade_models_enforce_complete_prompt_constraints(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("K.CC.B.4a", "guided", "word_counter_construction"),
            ("K.CC.C.6", "guided", "word_counter_construction"),
            ("K.NBT.A.1", "guided", "word_counter_construction"),
            ("K.NBT.A.1", "retention", "word_counter_construction"),
            ("1.NBT.B.2a", "retention", "full_unit_grid"),
            ("3.MD.C.5a", "guided", "full_unit_grid"),
            ("1.G.A.3", "guided", "equal_share_construction"),
            ("1.G.A.3", "independent", "equal_share_construction"),
            ("1.G.A.3", "application", "equal_share_construction"),
            ("1.G.A.3", "retention", "equal_share_construction"),
            ("3.NF.A.3c", "application", "whole_number_fraction_line"),
        )
        for key, stage, family in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                if task.kind == "number_line":
                    corrupted = replace(task, values=(Fraction(1),))
                else:
                    corrupted = replace(task, counts=(1,), row_counts=(), column_counts=())
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        counters = lessons["K.NBT.A.1"].guided
        self.assertFalse(self.require_check(replace(counters, dynamic_grid=True)).valid)
        self.assertIsNone(validate_authored(replace(counters, prompt=counters.prompt.replace("six", "thirteen"))))
        shares = lessons["1.G.A.3"].retention
        self.assertFalse(self.require_check(replace(shares, layout="rectangle")).valid)
        self.assertFalse(self.require_check(replace(shares, dynamic_grid=False)).valid)
        line = lessons["3.NF.A.3c"].application
        self.assertFalse(self.require_check(replace(line, denominator=1)).valid)
        self.assertFalse(self.require_check(replace(line, minimum=1)).valid)
        full = lessons["3.MD.C.5a"].guided
        self.assertFalse(self.require_check(replace(full, row_counts=(3, 4, 4))).valid)

    def test_expression_structure_oracle_uses_the_stated_equations(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("6.EE.A.2a", "guided", "8"),
            ("6.EE.A.2a", "retention", "9"),
            ("6.EE.A.2b", "guided", "6"),
            ("6.EE.A.3", "guided", "7"),
            ("6.EE.A.3", "independent", "10"),
            ("6.EE.A.3", "application", "7"),
            ("6.EE.A.3", "retention", "18"),
            ("6.EE.A.4", "application", "6"),
            ("6.EE.B.6", "guided", "7"),
            ("6.EE.B.6", "independent", "19"),
            ("7.EE.A.1", "independent", "1"),
            ("7.EE.A.1", "application", "7"),
            ("7.EE.A.1", "retention", "6"),
        )
        for key, stage, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, "expression_structure")
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=(wrong,))
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        distributed = lessons["6.EE.A.3"].guided
        changed = replace(distributed, prompt="In 3(x-2)=3x+c, find c.", answers=("-6",))
        self.assertTrue(self.require_check(changed).valid)
        self.assertIsNone(validate_authored(replace(distributed, prompt="In 3(x+2)=4x+c, find c.")))
        combine = lessons["7.EE.A.1"].independent
        changed = replace(combine, prompt="In (1/3)x+(1/6)x=kx, find k.", answers=("1/2",))
        self.assertTrue(self.require_check(changed).valid)
        self.assertIsNone(validate_authored(replace(combine, prompt="In x+1=kx, find k.")))
        self.assertIsNone(validate_authored(replace(combine, prompt="In x+y=kx, find k.")))
        factor = lessons["6.EE.A.3"].retention
        self.assertIsNone(validate_authored(replace(factor, prompt=factor.prompt.replace("3(2a+b)", "3(3a+b)"))))
        package = lessons["6.EE.A.3"].application
        self.assertIsNone(validate_authored(replace(package, prompt=package.prompt.replace("5n+c", "6n+c"))))
        fruits = lessons["6.EE.A.4"].application
        self.assertIsNone(validate_authored(replace(fruits, prompt=fruits.prompt.replace("5n", "6n"))))
        self.assertFalse(self.require_check(replace(fruits, labels=("bags",))).valid)

    def test_rate_division_and_scale_oracle_checks_context(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("6.NS.B.2", "independent", "35"),
            ("6.NS.B.2", "application", "26"),
            ("6.NS.B.2", "retention", "4"),
            ("6.NS.B.3", "application", "3.7"),
            ("6.EE.C.9", "application", "8"),
            ("6.G.A.2", "retention", "1"),
            ("7.EE.B.4a", "application", "7"),
            ("7.EE.B.4b", "application", "4"),
            ("7.G.A.1", "guided", "9"),
            ("7.G.A.1", "independent", "6"),
            ("7.G.A.1", "application", "8"),
            ("7.G.A.1", "retention", "10"),
            ("7.SP.A.2", "application", "25"),
            ("8.EE.B.5", "application", "2"),
            ("8.EE.C.7b", "application", "10"),
        )
        for key, stage, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, "rate_and_division")
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=(wrong,))
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        quotient = lessons["6.NS.B.2"].independent
        changed = replace(quotient, prompt=quotient.prompt.replace("275", "280"), answers=("35",))
        self.assertTrue(self.require_check(changed).valid)
        self.assertIsNone(validate_authored(replace(quotient, prompt=quotient.prompt.replace("÷ 8", "÷ 0"))))
        sharing = lessons["6.NS.B.2"].application
        self.assertIsNone(validate_authored(replace(sharing, prompt=sharing.prompt.replace("432 cards", "433 cards"))))
        cube = lessons["6.G.A.2"].retention
        self.assertIsNone(validate_authored(replace(cube, prompt=cube.prompt.replace("1/2 unit", "3/4 unit"))))
        scale = lessons["7.G.A.1"].retention
        changed = replace(scale, prompt=scale.prompt.replace("1/2", "1/5"), answers=("8",))
        self.assertTrue(self.require_check(changed).valid)
        self.assertIsNone(validate_authored(replace(scale, prompt=scale.prompt.replace("1/2", "1/0"))))
        sample = lessons["7.SP.A.2"].application
        self.assertIsNone(validate_authored(replace(sample, prompt=sample.prompt.replace("1/4", "5/4"))))
        self.assertIsNone(validate_authored(replace(sample, prompt=sample.prompt.replace("200 people", "201 people"))))
        taxi = lessons["7.EE.B.4a"].application
        self.assertIsNone(validate_authored(replace(taxi, prompt=taxi.prompt.replace("$2 per mile", "$0 per mile"))))
        self.assertFalse(self.require_check(replace(taxi, labels=("dollars",))).valid)

    def test_polynomial_coefficients_are_independently_expanded(self) -> None:
        lesson = next(item for item in self.lessons if item.id == "ALG.A.APR.1")
        for stage, wrong in (
            ("guided", ("3", "2")),
            ("independent", ("3", "4", "5")),
            ("application", ("1", "5", "5")),
            ("retention", ("2", "7", "4")),
        ):
            with self.subTest(stage=stage):
                task = lesson.task(stage)
                self.assertEqual(self.require_check(task).family, "polynomial_coefficients")
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        task = lesson.application
        changed = replace(task, prompt="(x+2)(x+4): give x^2, x, and constant coefficients.",
                          answers=("1", "6", "8"))
        self.assertTrue(self.require_check(changed).valid)
        changed = replace(task, prompt="(x/2+1)(x+2): give x^2, x, and constant coefficients.",
                          answers=("1/2", "2", "2"))
        self.assertTrue(self.require_check(changed).valid)
        for expression in ("x^3-x", "x^4-x^2", "(x+1)(x+2)(x-1)", "1/x", "x/0", "x**-1"):
            with self.subTest(expression=expression):
                self.assertIsNone(validate_authored(replace(task, prompt=f"{expression}: give x^2, x, and constant coefficients.")))
        self.assertIsNone(validate_authored(replace(lesson.guided, prompt="x^2: give x coefficient and constant.")))
        self.assertFalse(self.require_check(replace(task, labels=("constant", "x_coefficient", "x2_coefficient"))).valid)

    def test_linear_contexts_and_angle_relationships_use_prompt_givens(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("ENRICH.4", "guided", "angle_relationship", ("74",)),
            ("7.G.B.5", "guided", "angle_relationship", ("45",)),
            ("7.G.B.5", "independent", "angle_relationship", ("225",)),
            ("7.G.B.5", "application", "angle_relationship", ("65",)),
            ("7.G.B.5", "retention", "angle_relationship", ("90",)),
            ("6.EE.A.1", "application", "geometry_measurement", ("10",)),
            ("6.EE.A.2c", "application", "geometry_measurement", ("1/4",)),
            ("8.EE.B.6", "application", "linear_context", ("2", "5", "16")),
            ("8.EE.B.6", "retention", "linear_context", ("-2", "10")),
            ("8.SP.A.1", "retention", "linear_context", ("3",)),
            ("ENRICH.8", "guided", "linear_context", ("14", "-1")),
            ("ENRICH.8", "application", "linear_context", ("16", "-2")),
            ("8.F.A.1", "retention", "linear_context", ("5",)),
            ("8.F.A.2", "retention", "linear_context", ("3",)),
            ("8.F.A.3", "retention", "linear_context", ("-5",)),
            ("8.F.B.5", "independent", "linear_context", ("5",)),
            ("ALG.A.CED.2", "application", "linear_context", ("24",)),
            ("ALG.F.BF.1a", "guided", "linear_context", ("13",)),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        tank = lessons["8.EE.B.6"].application
        changed = replace(tank, prompt=tank.prompt.replace("gains 2 liters", "gains 4 liters"),
                          answers=("4", "5", "17"))
        self.assertTrue(self.require_check(changed).valid)
        self.assertFalse(self.require_check(replace(changed, labels=("starting liters", "liters per minute", "liters after 3 minutes"))).valid)
        origin = lessons["8.EE.B.6"].retention
        self.assertIsNone(validate_authored(replace(origin, prompt=origin.prompt.replace("(3,-6)", "(0,-6)"))))
        observed = lessons["ENRICH.8"].guided
        changed = replace(observed, prompt=observed.prompt.replace("observed value there is 15", "observed value there is 12"),
                          answers=("14", "-2"))
        self.assertTrue(self.require_check(changed).valid)
        angle = lessons["7.G.B.5"].application
        self.assertIsNone(validate_authored(replace(angle, prompt=angle.prompt.replace("65 degrees", "180 degrees"))))
        complementary = lessons["7.G.B.5"].guided
        self.assertIsNone(validate_authored(replace(complementary, prompt=complementary.prompt.replace("2x", "0x"))))
        supplementary = lessons["7.G.B.5"].retention
        self.assertIsNone(validate_authored(replace(supplementary, prompt=supplementary.prompt.replace("x+10", "x+01"))))
        square = lessons["6.EE.A.1"].application
        self.assertIsNone(validate_authored(replace(square, prompt=square.prompt.replace("Evaluate 5", "Evaluate 6"))))
        cube = lessons["6.EE.A.2c"].application
        self.assertIsNone(validate_authored(replace(cube, prompt=cube.prompt.replace("1/2", "1/0"))))

    def test_linear_choices_and_solution_counts_require_unique_valid_results(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("6.EE.B.5", "guided", "linear_choice", "1"),
            ("6.EE.B.5", "independent", "linear_choice", "3"),
            ("6.EE.B.5", "application", "linear_choice", "7"),
            ("6.EE.B.5", "retention", "linear_choice", "2"),
            ("6.EE.B.8", "guided", "linear_choice", "5"),
            ("6.EE.B.8", "independent", "linear_choice", "4"),
            ("6.EE.B.8", "application", "linear_choice", "120"),
            ("6.EE.B.8", "retention", "linear_choice", "0"),
            ("8.EE.C.7a", "guided", "linear_solution_count", "2"),
            ("8.EE.C.7a", "independent", "linear_solution_count", "1"),
            ("8.EE.C.7a", "retention", "linear_solution_count", "0"),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=(wrong,))
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        task = lessons["6.EE.B.5"].guided
        changed = replace(task, prompt=task.prompt.replace("x+3=5", "x+3=7"), answers=("4",))
        self.assertTrue(self.require_check(changed).valid)
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("x+3=5", "x+3=x+3"))))
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("x+3=5", "x+3=x+4"))))
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("1, 2, 4", "1, 2, 2"))))
        self.assertIsNone(validate_authored(replace(task, prompt=task.prompt.replace("x+3=5", "x*x=4"))))
        self.assertFalse(self.require_check(replace(task, labels=("number",))).valid)
        height = lessons["6.EE.B.8"].application
        self.assertIsNone(validate_authored(replace(height, prompt=height.prompt.replace("115, 120, 125", "119, 125, 130"))))
        classification = lessons["8.EE.C.7a"].guided
        changed = replace(classification, prompt=classification.prompt.replace("x+2=5", "x+2=x+2"), answers=("2",))
        self.assertTrue(self.require_check(changed).valid)
        changed = replace(classification, prompt=classification.prompt.replace("x+2=5", "x+2=x+3"), answers=("0",))
        self.assertTrue(self.require_check(changed).valid)

    def test_ratio_totals_and_compound_probability_are_independently_derived(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("ENRICH.6", "guided", "proportional_reasoning", ("5", "25")),
            ("ENRICH.6", "application", "proportional_reasoning", ("7", "14")),
            ("ENRICH.6", "retention", "proportional_reasoning", ("7",)),
            ("ENRICH.7", "guided", "compound_probability", ("2", "1/9")),
            ("ENRICH.7", "application", "expected_frequency", ("20",)),
            ("7.SP.C.7a", "application", "expected_frequency", ("40",)),
            ("7.SP.C.7b", "independent", "statistical_frequency", ("3/7",)),
            ("7.SP.C.7b", "retention", "probability_complement", ("2/5",)),
            ("7.SP.C.8a", "retention", "compound_probability", ("1/6",)),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        beads = lessons["ENRICH.6"].guided
        self.assertIsNone(validate_authored(replace(beads, prompt=beads.prompt.replace("30 whole", "31 whole"))))
        drink = lessons["ENRICH.6"].application
        changed = replace(drink, prompt=drink.prompt.replace("21 cups", "7 cups"), answers=("2", "5"))
        self.assertTrue(self.require_check(changed).valid)
        self.assertIsNone(validate_authored(replace(drink, prompt=drink.prompt.replace("2:5", "0:5"))))
        larger = lessons["ENRICH.6"].retention
        self.assertIsNone(validate_authored(replace(larger, prompt=larger.prompt.replace("4:1", "1:1"))))
        spinner = lessons["ENRICH.7"].guided
        changed = replace(spinner, prompt=spinner.prompt.replace("sum 5", "sum 4"), answers=("3", "1/3"))
        self.assertTrue(self.require_check(changed).valid)
        self.assertIsNone(validate_authored(replace(spinner, prompt=spinner.prompt.replace("independent fair", "fair"))))
        self.assertFalse(self.require_check(replace(spinner, labels=("probability", "favorable pairs"))).valid)
        complement = lessons["7.SP.C.7b"].retention
        self.assertIsNone(validate_authored(replace(complement, prompt=complement.prompt.replace("2/5", "7/5"))))
        self.assertIsNone(validate_authored(replace(complement, prompt=complement.prompt.replace("2/5", "2/0"))))
        die = lessons["7.SP.C.8a"].retention
        self.assertIsNone(validate_authored(replace(die, prompt=die.prompt.replace("rolling 2", "rolling 7"))))
        game = lessons["ENRICH.7"].application
        self.assertIsNone(validate_authored(replace(game, prompt=game.prompt.replace("120 plays", "121 plays"))))
        frequencies = lessons["7.SP.C.7b"].independent
        self.assertIsNone(validate_authored(replace(frequencies, prompt=frequencies.prompt.replace("red 9 and blue 21", "red 0 and blue 0"))))

    def test_root_and_triangle_checks_handle_exact_and_irrational_cases(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("7.G.A.2", "guided", "triangle_classification", "0"),
            ("7.G.A.2", "independent", "triangle_classification", "1"),
            ("7.G.A.2", "application", "triangle_classification", "1"),
            ("8.NS.A.1", "independent", "root_comparison", "yes"),
            ("8.NS.A.2", "guided", "root_bounds", "4"),
            ("8.NS.A.2", "independent", "root_comparison", "no"),
            ("8.NS.A.2", "application", "root_bounds", "5"),
            ("8.NS.A.2", "retention", "root_comparison", "no"),
            ("8.EE.A.2", "guided", "exact_root", "-9"),
            ("8.EE.A.2", "independent", "exact_root", "9"),
            ("8.EE.A.2", "application", "exact_root", "49"),
            ("8.EE.A.2", "retention", "exact_root", "4"),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=(wrong,))
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        square = lessons["8.NS.A.1"].independent
        self.assertTrue(self.require_check(replace(square, prompt="Is √9 rational? Enter yes or no.", answers=("yes",))).valid)
        self.assertFalse(self.require_check(replace(square, labels=("value",))).valid)
        comparison = lessons["8.NS.A.2"].independent
        self.assertTrue(self.require_check(replace(comparison, prompt="Is √9 greater than 3? Enter yes or no.",
                                                   answers=("no",))).valid)
        self.assertIsNone(validate_authored(replace(comparison, prompt="Is √9 greater than -2? Enter yes or no.")))
        bounds = lessons["8.NS.A.2"].guided
        self.assertIsNone(validate_authored(replace(bounds, prompt="Between which consecutive integers is √9? Enter the lower integer.")))
        exact = lessons["8.EE.A.2"].guided
        self.assertIsNone(validate_authored(replace(exact, prompt="Find the nonnegative square root of 2.")))
        negative = lessons["8.EE.A.2"].retention
        self.assertIsNone(validate_authored(replace(negative, prompt="For x²=0, enter the negative solution.")))
        cube = lessons["8.EE.A.2"].independent
        self.assertTrue(self.require_check(replace(cube, prompt="Find the cube root of -27.", answers=("-3",))).valid)
        triangle = lessons["7.G.A.2"].application
        changed = replace(triangle, prompt=triangle.prompt.replace("40°, 60° and 80°", "40°, 60° and 70°"), answers=("0",))
        self.assertTrue(self.require_check(changed).valid)

    def test_elementary_story_and_money_labels_use_the_given_values(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("K.OA.A.1", "application", "elementary_story_labels", ("7", "5")),
            ("K.OA.A.2", "independent", "elementary_story_labels", ("2", "3")),
            ("K.MD.A.2", "guided", "elementary_story_labels", ("2", "5")),
            ("1.NBT.C.5", "retention", "elementary_story_labels", ("82", "64")),
            ("2.OA.A.1", "guided", "elementary_story_labels", ("46", "74")),
            ("2.OA.A.1", "application", "elementary_story_labels", ("33", "56")),
            ("2.OA.C.3", "application", "elementary_story_labels", ("6", "8")),
            ("2.MD.C.8", "guided", "money_labels", ("23", "30")),
            ("2.MD.C.8", "independent", "money_labels", ("1.5", "2.03")),
            ("2.MD.C.8", "retention", "money_labels", ("35", "1.25")),
            ("2.MD.D.9", "independent", "measurement_list", ("4", "7")),
            ("2.MD.D.9", "retention", "measurement_list", ("1", "1")),
            ("3.MD.B.4", "independent", "measurement_list", ("3/4",)),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        story = lessons["K.OA.A.2"].independent
        changed = replace(story, labels=("6 marbles plus __ makes 10", story.labels[1]))
        self.assertFalse(self.require_check(changed).valid)
        self.assertTrue(self.require_check(replace(changed, answers=("4", "3"))).valid)
        self.assertIsNone(validate_authored(replace(story, labels=("10 marbles plus __ makes 6", story.labels[1]))))
        lengths = lessons["K.MD.A.2"].application
        self.assertIsNone(validate_authored(replace(lengths, labels=("12 cm compared with 9 cubes", lengths.labels[1]))))
        equal = lessons["2.OA.C.3"].application
        self.assertIsNone(validate_authored(replace(equal, labels=("13 = 6 + __", equal.labels[1]))))
        two_step = lessons["2.OA.A.1"].application
        self.assertIsNone(validate_authored(replace(two_step, labels=("42 tickets, 50 sold, then 9 added", two_step.labels[1]))))
        coins = lessons["2.MD.C.8"].guided
        self.assertIsNone(validate_authored(replace(coins, labels=("2 dollars and 3 pennies", coins.labels[1]))))
        self.assertIsNone(validate_authored(replace(coins, labels=("2 mystery coins", coins.labels[1]))))
        spending = lessons["2.MD.C.8"].retention
        self.assertIsNone(validate_authored(replace(spending, labels=("$1.00 - 101 cents", spending.labels[1]))))
        self.assertIsNone(validate_authored(replace(spending, labels=("$1.001 - 1 cents", spending.labels[1]))))
        select = lessons["2.MD.C.8"].application
        self.assertTrue(self.require_check(select).valid)
        self.assertIsNone(validate_authored(replace(select, cards=("1 dollar", *select.cards[1:]))))
        measurements = lessons["2.MD.D.9"].retention
        changed = replace(measurements, prompt=measurements.prompt.replace("2, 4, 4, and 7", "2, 4, 4, 4, and 7"))
        self.assertFalse(self.require_check(changed).valid)
        self.assertTrue(self.require_check(replace(changed, answers=("3", "1"))).valid)
        self.assertIsNone(validate_authored(replace(measurements, prompt=measurements.prompt.replace("2, 4", "-2, 4", 1))))
        self.assertIsNone(validate_authored(replace(measurements, prompt=measurements.prompt.replace("2, 4", "1,000, 4", 1))))
        fraction = lessons["3.MD.B.4"].independent
        self.assertIsNone(validate_authored(replace(fraction, prompt=fraction.prompt.replace("1/4", "1/0"))))

    def test_measurement_and_equivalent_arithmetic_prompts(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("3.OA.B.5", "guided", "equivalent_arithmetic", "41"),
            ("3.OA.B.5", "independent", "equivalent_arithmetic", "99"),
            ("3.MD.A.2", "guided", "arithmetic_story", "11"),
            ("3.MD.A.2", "independent", "arithmetic_story", "1250"),
            ("3.MD.A.2", "application", "arithmetic_story", "7"),
            ("3.MD.A.2", "retention", "arithmetic_story", "5"),
            ("3.MD.D.8", "independent", "polygon_perimeter", "21"),
            ("3.MD.D.8", "retention", "area_difference", "46"),
            ("4.NBT.A.1", "independent", "prompt_arithmetic", "9"),
            ("4.MD.A.2", "guided", "arithmetic_story", "3.5"),
            ("4.MD.A.2", "independent", "arithmetic_story", "2.25"),
            ("4.MD.A.2", "application", "arithmetic_story", "5"),
            ("4.MD.A.2", "retention", "arithmetic_story", "0.5"),
            ("5.NBT.B.6", "application", "prompt_arithmetic", "181"),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=(wrong,))
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        strategy = lessons["3.OA.B.5"].guided
        self.assertIsNone(validate_authored(replace(strategy, prompt=strategy.prompt.replace("6 * 7", "6 * 8"))))
        self.assertIsNone(validate_authored(replace(strategy, prompt="Use 3 + 4 to find 4 + 3.")))
        self.assertIsNone(validate_authored(replace(strategy, prompt="Use 6 * (1/0) to find 6 * 7.")))
        perimeter = lessons["3.MD.D.8"].independent
        self.assertIsNone(validate_authored(replace(perimeter, prompt=perimeter.prompt.replace("7 cm", "20 cm"))))
        areas = lessons["3.MD.D.8"].retention
        self.assertIsNone(validate_authored(replace(areas, prompt=areas.prompt.replace("5-by-5", "5-by-6"))))
        self.assertTrue(self.require_check(replace(areas, prompt=areas.prompt.replace("3-by-7", "7-by-7"),
                                                   answers=("24",))).valid)
        mass = lessons["4.MD.A.2"].independent
        self.assertIsNone(validate_authored(replace(mass, prompt=mass.prompt.replace("750 g", "3750 g"))))
        ratio = lessons["4.NBT.A.1"].independent
        self.assertIsNone(validate_authored(replace(ratio, prompt=ratio.prompt.replace("as 300?", "as 0?"))))
        divide = lessons["5.NBT.B.6"].application
        changed = replace(divide, prompt=divide.prompt.replace("3,276", "3,600"), answers=("200",))
        self.assertTrue(self.require_check(changed).valid)

    def test_signed_contexts_derive_values_from_the_prompt(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("6.NS.C.5", "guided", "5"),
            ("6.NS.C.5", "independent", "3"),
            ("6.NS.C.5", "application", "-4"),
            ("6.NS.C.5", "retention", "1"),
            ("6.NS.C.6a", "application", "-3/2"),
            ("6.NS.C.6b", "guided", "4"),
            ("6.NS.C.6b", "application", "-3"),
            ("6.NS.C.6c", "guided", "1/2"),
            ("6.NS.C.6c", "application", "-5/2"),
            ("6.NS.C.7b", "application", "-8"),
            ("6.NS.C.7d", "independent", "3"),
            ("6.NS.C.7d", "application", "2"),
            ("7.NS.A.1a", "independent", "7"),
            ("7.NS.A.1a", "application", "10"),
            ("7.NS.A.1a", "retention", "-2/3"),
            ("7.NS.A.1b", "application", "-11"),
            ("7.NS.A.2a", "application", "10"),
            ("7.NS.A.2b", "application", "3"),
            ("7.NS.A.2c", "application", "6"),
            ("7.NS.A.3", "application", "-1/2"),
        )
        for key, stage, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, "signed_context")
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=(wrong,))
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        quadrant = lessons["6.NS.C.6b"].guided
        for point, expected in (("(2,3)", "1"), ("(-2,3)", "2"), ("(-2,-3)", "3"), ("(2,-3)", "4")):
            with self.subTest(point=point):
                changed = replace(quadrant, prompt=f"Enter the quadrant number for {point}.", answers=(expected,))
                self.assertTrue(self.require_check(changed).valid)
        self.assertIsNone(validate_authored(replace(quadrant, prompt="Enter the quadrant number for (0,3).")))
        temperature = lessons["6.NS.C.5"].guided
        self.assertIsNone(validate_authored(replace(temperature, prompt=temperature.prompt.replace("5 degrees", "0 degrees"))))
        loss = lessons["7.NS.A.2b"].application
        self.assertIsNone(validate_authored(replace(loss, prompt=loss.prompt.replace("3 people", "0 people"))))
        self.assertIsNone(validate_authored(replace(loss, prompt=loss.prompt.replace("3 people", "1/2 people"))))
        rate = lessons["7.NS.A.2c"].application
        changed = replace(rate, prompt=rate.prompt.replace("-3/4", "1/2"), answers=("4",))
        self.assertTrue(self.require_check(changed).valid)
        self.assertIsNone(validate_authored(replace(rate, prompt=rate.prompt.replace("-3/4", "-3/0"))))
        self.assertFalse(self.require_check(replace(rate, labels=("minutes",))).valid)

    def test_linear_prompt_oracles_evaluate_and_find_boundaries(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        for key, stage, family, wrong in (
            ("6.EE.A.4", "guided", "linear_prompt_evaluation", "6"),
            ("6.EE.A.4", "retention", "linear_prompt_evaluation", "0"),
            ("7.EE.B.4b", "guided", "linear_inequality_boundary", "4"),
            ("7.EE.B.4b", "independent", "linear_inequality_boundary", "4"),
            ("7.EE.B.4b", "retention", "linear_inequality_boundary", "8"),
        ):
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=(wrong,))
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        evaluation = lessons["6.EE.A.4"].guided
        changed = replace(evaluation, prompt=evaluation.prompt.replace("x=2", "x=4"))
        self.assertFalse(self.require_check(changed).valid)
        self.assertTrue(self.require_check(replace(changed, answers=("15",))).valid)
        boundary = lessons["7.EE.B.4b"].guided
        self.assertIsNone(validate_authored(replace(boundary, prompt="For x+1>x+2, enter the boundary value of x.")))
        self.assertIsNone(validate_authored(replace(boundary, prompt="For x*x>4, enter the boundary value of x.")))
        self.assertIsNone(validate_authored(replace(boundary, prompt="For x/0>4, enter the boundary value of x.")))
        self.assertFalse(self.require_check(replace(boundary, labels=("solution",))).valid)

    def test_arithmetic_story_oracle_derives_results_from_givens(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("3.OA.A.1", "guided", "13"),
            ("3.OA.A.2", "independent", "10"),
            ("3.OA.A.2", "retention", "8"),
            ("3.OA.A.3", "independent", "8"),
            ("3.OA.D.8", "independent", "48"),
            ("3.OA.D.8", "retention", "99"),
            ("3.MD.B.3", "application", "6"),
            ("4.OA.A.2", "guided", "32"),
            ("4.OA.A.2", "independent", "101"),
            ("4.OA.A.3", "application", "22"),
            ("4.MD.B.4", "independent", "3/4"),
            ("5.MD.B.2", "application", "3/4"),
        )
        for key, stage, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, "arithmetic_story")
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=(wrong,))
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        carts = lessons["3.OA.A.1"].guided
        changed = replace(carts, prompt=carts.prompt.replace("4 boxes", "6 boxes"))
        self.assertFalse(self.require_check(changed).valid)
        self.assertTrue(self.require_check(replace(changed, answers=("18",))).valid)
        self.assertFalse(self.require_check(replace(carts, labels=("carts",))).valid)
        groups = lessons["3.OA.A.2"].independent
        self.assertIsNone(validate_authored(replace(groups, prompt=groups.prompt.replace("7 fit", "0 fit"))))
        self.assertIsNone(validate_authored(replace(groups, prompt=groups.prompt.replace("77?", "78?"))))
        ribbon = lessons["3.OA.A.3"].independent
        self.assertIsNone(validate_authored(replace(ribbon, prompt=ribbon.prompt.replace("6 equal", "0 equal"))))
        fractional = replace(ribbon, prompt="A 1/2 cm ribbon is cut into 4 equal pieces. Length each?",
                             answers=("1/8",))
        self.assertTrue(self.require_check(fractional).valid)
        self.assertIsNone(validate_authored(replace(fractional, prompt=fractional.prompt.replace("1/2", "1/0"))))
        sales = lessons["4.OA.A.2"].guided
        self.assertIsNone(validate_authored(replace(sales, prompt=sales.prompt.replace("7.", "99."))))

    def test_fraction_contexts_are_independently_derived(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("3.NF.A.1", "application", "fraction_unit_count", ("8",)),
            ("3.NF.A.1", "retention", "fraction_context", ("3/2",)),
            ("3.NF.A.3a", "independent", "fraction_context_comparison", ("no",)),
            ("3.NF.A.3c", "independent", "fraction_context", ("9",)),
            ("4.NF.B.3a", "guided", "fraction_story", ("1/8",)),
            ("4.NF.B.3a", "independent", "fraction_story", ("9/10",)),
            ("4.NF.B.3a", "retention", "fraction_story", ("-1/2",)),
            ("4.NF.B.4a", "guided", "fraction_unit_count", ("4",)),
            ("4.NF.B.4a", "retention", "fraction_unit_count", ("3",)),
            ("4.NF.B.4c", "guided", "fraction_story", ("3/32",)),
            ("5.NF.A.2", "guided", "fraction_story", ("5/7",)),
            ("5.NF.A.2", "independent", "fraction_story", ("13/12",)),
            ("5.NF.B.3", "guided", "fraction_sharing", ("4/5",)),
            ("5.NF.B.6", "guided", "fraction_story", ("5/6",)),
            ("5.NF.B.6", "application", "fraction_story", ("4/9",)),
            ("5.NF.B.6", "retention", "fraction_story", ("2/5",)),
            ("5.NF.B.7c", "guided", "fraction_sharing", ("3/2",)),
            ("5.NF.B.7c", "independent", "fraction_division_context", ("3/4",)),
            ("6.NS.A.1", "application", "fraction_division_context", ("2",)),
        )
        for key, stage, family, wrong in cases:
            with self.subTest(key=key, stage=stage):
                task = lessons[key].task(stage)
                self.assertEqual(self.require_check(task).family, family)
                self.assertTrue(self.require_check(task).valid)
                corrupted = replace(task, answers=wrong)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
        unit = lessons["3.NF.A.1"].application
        self.assertIsNone(validate_authored(replace(unit, prompt=unit.prompt.replace("1/8", "1/0"))))
        self.assertIsNone(validate_authored(replace(unit, prompt=unit.prompt.replace("5/8", "5/9"))))
        ribbon = lessons["4.NF.B.3a"].independent
        self.assertIsNone(validate_authored(replace(ribbon, prompt=ribbon.prompt.replace("7/10", "1/10"))))
        plot = lessons["4.NF.B.3d"].application
        self.assertIsNone(validate_authored(replace(plot, prompt=plot.prompt.replace("3/6", "5/6"))))
        cutting = lessons["5.NF.B.7c"].independent
        self.assertIsNone(validate_authored(replace(cutting, prompt=cutting.prompt.replace("3 cups", "1/3 cups"))))
        self.assertFalse(self.require_check(replace(cutting, labels=("cups",))).valid)
        for key, stage in (("4.NF.B.3d", "application"), ("5.NF.B.7a", "retention"),
                           ("5.NF.B.7c", "application")):
            with self.subTest(key=key, stage=stage):
                lesson = lessons[key]
                task = lesson.task(stage)
                self.assertTrue(self.require_check(task).valid)
                unconstrained = replace(task, answer_formats=())
                self.assertFalse(self.require_check(unconstrained).valid)
                progress = CourseProgress()
                progress.record(replace(lesson, **{stage: unconstrained}), stage, True, witness(unconstrained), now=1000)
                self.assertIsNone(progress.evidence(lesson, stage))
                self.assertNotIn(key, BINDINGS)
        fraction = lessons["5.NF.B.7a"].retention
        fraction = replace(fraction, prompt="Half of 1/4 is what fraction?", answers=("1/8",))
        self.assertTrue(self.require_check(fraction).valid)
        self.assertTrue(check(fraction, Response(entries=["2/16"])))
        self.assertFalse(check(fraction, Response(entries=["0.125"])))

    def test_unsimplified_fraction_and_clarified_group_evidence(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        lesson = lessons["5.NF.B.5b"]
        question = lesson.application
        self.assertTrue(self.require_check(question).valid)
        self.assertTrue(check(question, Response(entries=["8/12"])))
        self.assertFalse(check(question, Response(entries=["2/3"])))
        self.assertFalse(check(question, Response(entries=["16/24"])))
        self.assertFalse(self.require_check(replace(question, answer_denominators=())).valid)
        self.assertFalse(self.require_check(replace(question, answers=("2/3",))).valid)
        self.assertFalse(self.require_check(replace(question, answer_multiples=(4,))).valid)
        self.assertIsNone(validate_authored(replace(question, prompt=question.prompt.replace("4/4", "4/5"))))
        old_prompt = "Which fraction equals 2/3 after multiplying by 1 as 4/4?"
        legacy = replace(question, prompt=old_prompt, answer_denominators=())
        self.assertTrue(check(legacy, Response(entries=["2/3"])))
        progress = CourseProgress()
        progress.record(replace(lesson, application=legacy), "application", True, Response(entries=["2/3"]), now=1000)
        self.assertIsNone(progress.evidence(lesson, "application"))
        groups = lessons["5.NF.B.6"]
        for stage, old_prompt in (
            ("application", "A 1 1/3 m strip is used for 3 crafts. Total length?"),
            ("retention", "A 2/5 kg portion is packed into 4 boxes. Total mass?"),
        ):
            with self.subTest(stage=stage):
                previous = replace(groups.task(stage), prompt=old_prompt)
                self.assertIsNone(validate_authored(previous))
                progress = CourseProgress()
                progress.record(replace(groups, **{stage: previous}), stage, True, witness(previous), now=1000)
                self.assertIsNone(progress.evidence(groups, stage))
        self.assertNotIn(lesson.id, BINDINGS)
        self.assertNotIn(groups.id, BINDINGS)

    def test_exact_powers_coordinates_and_statistics_reject_wrong_answers(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        cases = (
            ("6.EE.A.1", "guided", "exact_expression"),
            ("6.EE.A.2c", "independent", "exact_expression"),
            ("8.EE.A.1", "guided", "exact_expression"),
            ("ALG.N.RN.1", "application", "exact_expression"),
            ("ALG.N.RN.2", "retention", "exact_expression"),
            ("5.NBT.A.2", "independent", "exact_expression"),
            ("8.G.B.8", "guided", "coordinate_distance"),
            ("6.NS.C.8", "independent", "coordinate_distance"),
            ("8.EE.B.5", "guided", "coordinate_line"),
            ("ALG.F.LE.2", "independent", "coordinate_line"),
            ("6.NS.B.4", "guided", "number_factors"),
            ("6.NS.B.4", "independent", "number_factors"),
            ("6.SP.A.3", "retention", "distribution_summary"),
            ("6.SP.A.3", "independent", "distribution_summary"),
            ("6.NS.C.6a", "guided", "rational_number"),
            ("6.NS.C.7c", "guided", "rational_number"),
            ("7.NS.A.1c", "retention", "rational_number"),
            ("5.NF.B.4b", "guided", "rational_geometry"),
            ("6.G.A.2", "guided", "rational_geometry"),
            ("6.G.A.4", "guided", "rational_geometry"),
        )
        for key, stage, family in cases:
            question = lessons[key].task(stage)
            with self.subTest(key=key, stage=stage):
                result = self.require_check(question)
                self.assertEqual(result.family, family)
                self.assertTrue(result.valid, result.detail)
                bad = replace(question, answers=("999", *question.answers[1:]))
                self.assertTrue(check(bad, witness(bad)))
                self.assertFalse(self.require_check(bad).valid)
                self.assertIn("authored_answer_mismatch", {f.code for f in self.report_for(bad).findings})

    def test_exact_powers_and_coordinates_refuse_ambiguous_inputs(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        power = lessons["ALG.N.RN.1"].guided
        self.assertIsNone(validate_authored(replace(power, prompt="Evaluate 2^(1/2).")))
        self.assertIsNone(validate_authored(replace(power, prompt="Evaluate 0^(-1).")))
        self.assertIsNone(validate_authored(replace(power, prompt="Evaluate 0^0.")))
        self.assertIsNone(validate_authored(replace(power, prompt="Evaluate (-4)^(1/2).")))
        self.assertIsNone(validate_authored(replace(power, prompt="Evaluate 2^99999.")))
        self.assertFalse(self.require_check(replace(power, prompt="Evaluate 64^(1/3).")).valid)
        for expression, answer in (("(-8)^(1/3)", "-2"), ("16^(-1/2)", "1/4"),
                                   ("cuberoot(-64)", "-4"), ("sqrt(9/16)", "3/4")):
            question = replace(power, prompt=f"Evaluate {expression}.", answers=(answer,))
            self.assertTrue(self.require_check(question).valid)
        line = lessons["8.EE.B.5"].guided
        self.assertIsNone(validate_authored(replace(line, prompt="Find the slope through (2,1) and (2,9).")))
        both = lessons["ALG.F.LE.2"].independent
        self.assertFalse(self.require_check(replace(both, labels=("intercept", "slope"))).valid)
        distance = lessons["8.G.B.8"].guided
        self.assertIsNone(validate_authored(replace(distance, prompt="Find the distance from (0,0) to (1,1). Enter the horizontal and vertical leg lengths and the distance.")))
        self.assertFalse(self.require_check(replace(distance, labels=("distance (units)", "vertical length (units)", "horizontal length (units)"))).valid)
        stats = lessons["6.SP.A.3"].retention
        self.assertFalse(self.require_check(replace(stats, prompt="Find the median of 3, 6, 9, 10.")).valid)
        self.assertIsNone(validate_authored(replace(stats, prompt="Find the median of 1,000, 2,000, 3,000.")))
        absolute = lessons["6.NS.C.7c"].guided
        self.assertIsNone(validate_authored(replace(absolute, prompt="Find the absolute value of 1/0.")))
        geometry = lessons["6.G.A.2"].guided
        self.assertIsNone(validate_authored(replace(geometry, prompt="Find the volume of a prism 2 by 0 by 1/2 units.")))

    def test_visual_oracles_reject_wrong_grader_targets(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        rectangle_mutation: dict[str, int | tuple[int, ...]] = {
            "columns": 2, "rows": 2, "counts": (4,), "row_counts": (2, 2), "column_counts": (2, 2)}
        cases = (
            ("K.CC.A.1", "retention", "counter_construction", {"counts": (12,)}),
            ("K.G.A.1", "application", "filled_rectangle", rectangle_mutation),
            ("5.G.A.1", "guided", "explicit_plot", {"points": ((3, 4),)}),
            ("5.G.A.2", "independent", "explicit_plot", {"points": ((3, 7),)}),
            ("5.G.A.2", "retention", "explicit_plot", {"points": ((9, 2),)}),
            ("8.SP.A.1", "guided", "explicit_plot", {"points": ((1, 5), (2, 4), (3, 3), (4, 3))}),
            ("6.G.A.3", "guided", "explicit_plot", {"points": ((-2, -1), (2, -1), (2, 3), (-2, 2))}),
            ("8.EE.B.5", "independent", "prompt_line",
             {"points": ((0, 0), (1, 4))}),
            ("8.F.B.4", "independent", "prompt_line",
             {"points": ((0, 1), (2, 4))}),
            ("ALG.F.IF.7a", "independent", "prompt_quadratic",
             {"points": ((-2, 4), (-1, 1), (0, 0), (1, 1), (2, 4))}),
            ("ALG.F.IF.7b", "guided", "sampled_function_plot", {"points": ((0, 0), (1, 1), (4, 3), (9, 3))}),
            ("ALG.F.IF.7e", "guided", "sampled_function_plot", {"points": ((0, 1), (1, 2), (2, 5), (3, 8))}),
            ("ALG.S.ID.6b", "application", "residual_plot", {"points": ((1, 2), (2, -2), (3, 1))}),
        )
        for key, stage, family, mutation in cases:
            question = lessons[key].task(stage)
            with self.subTest(key=key, stage=stage):
                result = self.require_check(question)
                self.assertEqual(result.family, family)
                self.assertTrue(result.valid, result.detail)
                corrupted = replace(question, **mutation)
                self.assertTrue(check(corrupted, witness(corrupted)))
                self.assertFalse(self.require_check(corrupted).valid)
                self.assertIn("authored_answer_mismatch", {f.code for f in self.report_for(corrupted).findings})

    def test_visual_oracles_preserve_alternatives_and_refuse_incomplete_prompts(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        scatter = lessons["8.SP.A.1"].guided
        self.assertTrue(check(scatter, Response(points=list(reversed(scatter.points)))))
        self.assertFalse(self.require_check(replace(scatter, ordered=True)).valid)
        line = lessons["8.EE.B.5"].independent
        self.assertTrue(check(line, Response(points=[(-1, -5), (2, 10)])))
        self.assertFalse(self.require_check(replace(line, curve="", ordered=True)).valid)
        quadratic = lessons["ALG.F.IF.7a"].independent
        self.assertTrue(check(quadratic, Response(points=[(-2, 3), (0, -1), (2, 3)])))
        counter = lessons["K.CC.A.1"].retention
        self.assertIsNone(validate_authored(replace(counter, prompt="Paint the supplied number of counters.")))
        self.assertFalse(self.require_check(replace(counter, counts=(12,))).valid)
        bars = lessons["K.MD.B.3"].guided
        self.assertIsNone(validate_authored(replace(bars, prompt="Build a bar graph from the displayed counts.")))
        samples = lessons["ALG.F.IF.7b"].guided
        self.assertTrue(self.require_check(samples).valid)
        self.assertFalse(self.require_check(replace(samples, ordered=True)).valid)
        self.assertIsNone(validate_authored(replace(samples, prompt="Plot y=sqrt(x) at x=0,1,2,9. Bounds x:[-1,10], y:[-1,4].")))

    def test_new_construction_oracles_refuse_ambiguous_prompts(self) -> None:
        lessons = {lesson.id: lesson for lesson in self.lessons}
        sequence = lessons["3.OA.D.9"].guided
        self.assertFalse(self.require_check(replace(sequence, prompt="Start at 3 and add 5 through 33.")).valid)
        self.assertIsNone(validate_authored(replace(sequence, prompt="Start at 3 and add 5 through 29.")))
        line = lessons["3.NF.A.2b"].guided
        self.assertIsNone(validate_authored(replace(line, prompt="Locate 3/8 by counting fourth-length steps from zero.")))
        ambiguous_partition = replace(lessons["3.NF.A.2a"].independent,
                                      prompt="Divide the whole interval into 6 equal parts and place the first fraction point.")
        self.assertIsNone(validate_authored(ambiguous_partition))
        progress = CourseProgress()
        old_lesson = replace(lessons["3.NF.A.2a"], independent=ambiguous_partition)
        progress.record(old_lesson, "independent", True, witness(ambiguous_partition), now=1000)
        self.assertIsNone(progress.evidence(lessons["3.NF.A.2a"], "independent"))
        order = lessons["K.CC.C.7"].independent
        self.assertIsNone(validate_authored(replace(order, cards=("2", "2", "9"))))
        complete = lessons["3.OA.A.4"].application
        self.assertIsNone(validate_authored(replace(complete, prompt="Complete 0 / ? = 0.")))
        self.assertIsNone(validate_authored(replace(complete, prompt="Complete 9 / 0 = ?.")))
        fraction = lessons["3.NF.A.3b"].guided
        self.assertIsNone(validate_authored(replace(fraction, prompt="Complete 1/0 = ?/4.")))
        self.assertIsNone(validate_authored(replace(fraction, prompt="Complete 1/3 = ?/4.")))
        rounding = lessons["5.NBT.A.4"].retention
        self.assertFalse(self.require_check(replace(rounding, prompt="Round 4.374 to the nearest hundredth.")).valid)
        selection = lessons["K.OA.A.3"].guided
        self.assertFalse(self.require_check(replace(selection, prompt="Select pairs that split 7.")).valid)
        self.assertIsNone(validate_authored(replace(selection, cards=("some counters", *selection.cards[1:]))))
        shapes = lessons["K.G.A.1"].retention
        self.assertIsNone(validate_authored(replace(shapes, cards=("A shape is beautiful", *shapes.cards[1:]))))

    def test_actual_grader_rejects_bad_exemplar_and_reports_ui_limit_as_review(self) -> None:
        invalid = replace(self.lesson.retention, counts=(100,))
        self.assertIn("exemplar_rejected", {f.code for f in self.report_for(invalid).findings})
        long_text = replace(self.lesson.application, labels=("result",), answers=("z" * 121,))
        report = self.report_for(long_text)
        self.assertFalse(witness_is_constructible(long_text, witness(long_text)))
        self.assertIn("exemplar_ui_unverified", {f.code for f in report.findings})
        self.assertFalse(report.has_errors)
        line = Task.from_data({"kind": "number_line", "prompt": "Mark a value", "hint": "Use ticks",
                               "explanation": "A point.", "minimum": 0, "maximum": 1,
                               "denominator": 2, "values": ["1/2"]})
        line = replace(line, values=(Fraction(1, 3),))
        self.assertIn("exemplar_ui_unverified", {f.code for f in self.report_for(line).findings})

    def test_hint_and_distinctness_findings_do_not_confuse_equal_answers(self) -> None:
        question = replace(self.lesson.application, prompt="A different task.",
                           labels=("value",), answers=("49",), hint="The answer is 49.")
        changed = replace(self.lesson, independent=question,
                          application=replace(question, prompt="Another different task.",
                                              hint="Count forward."))
        report = validate_lessons((changed,))
        codes = [f.code for f in report.findings]
        self.assertIn("possible_hint_solution", codes)
        self.assertNotIn("repeated_prompt", codes)
        same = replace(changed, application=replace(question, prompt="  a DIFFERENT  task. "))
        self.assertIn("repeated_prompt", {f.code for f in validate_lessons((same,)).findings})
        repeated = replace(changed, independent=self.lesson.retention,
                           application=replace(self.lesson.retention, prompt="Different context."))
        self.assertIn("repeated_construction", {f.code for f in validate_lessons((repeated,)).findings})
        self.assertIn("missing_hint", {f.code for f in self.report_for(replace(question, hint="")).findings})
        self.assertIn("missing_misconception", {f.code for f in
                      validate_lessons((replace(changed, misconception=" "),)).findings})

    def test_inventory_detects_missing_and_duplicate_lessons(self) -> None:
        report = validate_lessons((self.lesson, self.lesson), full_inventory=True)
        self.assertTrue(report.has_errors)
        self.assertTrue({"missing_lesson", "duplicate_lesson"} <= {f.code for f in report.findings})

    def test_cli_json_reports_mutated_content_and_exit_code(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            directory = Path(folder)
            for name in (*COURSE_FILES, *AUDIT_FILES):
                shutil.copyfile(ROOT / "curriculum" / name, directory / name)
            path = directory / "course_0_2.json"
            rows = json.loads(path.read_text(encoding="utf-8"))
            rows[0]["application"]["hint"] = ""
            path.write_text(json.dumps(rows), encoding="utf-8")
            result = subprocess.run([sys.executable, "-m", "curriculum.quality", "--json",
                                     "--directory", str(directory)],
                                    cwd=ROOT, capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 1, result.stderr)
            report = json.loads(result.stdout)
            self.assertTrue(report["has_errors"])
            self.assertEqual(report["findings"][0]["code"], "course_load")
            path = directory / "course_3_5.json"
            shutil.copyfile(ROOT / "curriculum" / COURSE_FILES[0], directory / COURSE_FILES[0])
            rows = json.loads(path.read_text(encoding="utf-8"))
            question = next(row[stage] for row in rows
                            for stage in ("guided", "independent", "application", "retention")
                            if row[stage]["prompt"] == "Compute 348+276.")
            question["answers"] = ["0"]
            path.write_text(json.dumps(rows), encoding="utf-8")
            result = subprocess.run([sys.executable, "-m", "curriculum.quality", "--json",
                                     "--directory", str(directory)],
                                    cwd=ROOT, capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 1, result.stderr)
            report = json.loads(result.stdout)
            self.assertIn("arithmetic_mismatch", {f["code"] for f in report["findings"]})
            shutil.copyfile(ROOT / "curriculum" / "course_3_5.json", path)
            rows = json.loads(path.read_text(encoding="utf-8"))
            row = next(item for item in rows if item["id"] == "4.NF.A.2")
            row["guided"]["answers"] = ["<"]
            path.write_text(json.dumps(rows), encoding="utf-8")
            result = subprocess.run([sys.executable, "-m", "curriculum.quality", "--json",
                                     "--directory", str(directory)],
                                    cwd=ROOT, capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 1, result.stderr)
            report = json.loads(result.stdout)
            self.assertTrue(any(f["code"] == "authored_answer_mismatch" and f["lesson"] == "4.NF.A.2"
                                and f["stage"] == "guided" for f in report["findings"]))

    def test_course_parser_rejects_structurally_invalid_fixture(self) -> None:
        path = ROOT / "curriculum" / COURSE_FILES[0]
        rows = json.loads(path.read_text(encoding="utf-8"))
        rows[0]["standards"] = ["8.F.A.1"]
        with self.assertRaises(ValueError):
            CourseLesson.from_data(rows[0])


if __name__ == "__main__":
    unittest.main()
