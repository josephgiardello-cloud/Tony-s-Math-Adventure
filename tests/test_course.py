from dataclasses import replace
from fractions import Fraction
from itertools import product
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from course_progress import CourseProgress, DAY, task_fingerprint
from curriculum.assessments import source_fingerprint
from curriculum.course import CourseLesson, Response, TASK_STAGES, Task, check, curve_coefficients, incorrect_feedback, load_course
from curriculum.quality import validate_lessons, witness
from curriculum.extension_scope import ALGEBRA_I
from curriculum.standards import LEAF_STANDARDS
from storage import SaveError, SaveStore, new_save


def task(kind="entry", **fields):
    base = {"kind": kind, "prompt": "Build a response.", "hint": "Think about the quantities.",
            "explanation": "The quantities satisfy the relationship."}
    base.update(fields)
    if kind == "entry" and not fields:
        base.update(labels=["Value"], answers=["3/4"])
    return Task.from_data(base)


def lesson():
    example = task()
    return CourseLesson(
        "3.NF.A.1", 3, "core", ("3.NF.A.1",), "Build a fraction",
        "Share a whole fairly.", ("Divide the same whole into equal parts.", "Count the parts you use."),
        "Two of three equal pieces represent 2/3 of the same whole.",
        replace(example, prompt="Guided fraction"), replace(example, prompt="Independent fraction"),
        replace(example, prompt="Application fraction"), replace(example, prompt="Retention fraction"),
        "Count equal-sized parts.", "Finite examples do not establish full standards mastery.")


class CourseContentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lessons = load_course()

    def test_collection_schema_and_fingerprints_preserve_older_tasks(self):
        question = next(item for item in self.lessons if item.id == "K.CC.B.5").independent
        current = next(item for item in self.lessons if item.id == "K.CC.B.5")
        altered = replace(question, collection=("xxxxx", "xxxxx", "xxxxx", "x...."))
        changed = replace(current, independent=altered)
        self.assertNotEqual(task_fingerprint(current, "independent"), task_fingerprint(changed, "independent"))
        self.assertNotEqual(source_fingerprint(current), source_fingerprint(changed))
        invalid = (
            ["xx", "x"],
            ["..."],
            ["x?"],
            ["xxxxxxxx", "xxxxxxxx", "xxxxxxxx"],
        )
        for collection in invalid:
            with self.subTest(collection=collection), self.assertRaises(ValueError):
                task(labels=["objects"], answers=["2"], collection=collection)
        with self.assertRaises(ValueError):
            task(labels=["first", "second"], answers=["1", "1"], collection=["xx"])

    def test_inventory_contains_each_leaf_enrichment_grade_and_algebra_target_once(self):
        self.assertEqual({l.id for l in self.lessons if l.track == "core"}, {s.id for s in LEAF_STANDARDS})
        self.assertEqual({l.grade for l in self.lessons if l.track == "enrichment"}, set(range(9)))
        self.assertEqual({l.id for l in self.lessons if l.track == "algebra"},
                         {"ALG." + key for unit in ALGEBRA_I for key in unit.standards})
        for current in self.lessons:
            for stage in TASK_STAGES:
                with self.subTest(lesson=current.id, stage=stage):
                    question = current.task(stage)
                    self.assertTrue(check(question, witness(question)))
                    if question.kind != "tiles" or sum(question.counts):
                        self.assertFalse(check(question, Response()))
                    self.assertTrue(all(len(answer) <= 120 for answer in question.answers))

    def test_grade_specific_fractions_place_value_and_constructions(self):
        lessons = {current.id: current for current in self.lessons}
        for current in self.lessons:
            for stage in TASK_STAGES:
                question = current.task(stage)
                if current.grade < 6 and question.kind == "plot":
                    self.assertGreaterEqual(question.bounds[0], 0)
                    self.assertGreaterEqual(question.bounds[2], 0)
                if current.grade == 3 and current.id.startswith("3.NF."):
                    content = " ".join((question.prompt, question.hint, question.explanation,
                                        *question.labels, *question.answers, *question.cards))
                    self.assertTrue(all(int(denominator) in (1, 2, 3, 4, 6, 8)
                                        for denominator in re.findall(r"\b\d+/(\d+)\b", content)))
        kindergarten = lessons["K.NBT.A.1"]
        for stage in TASK_STAGES:
            question = kindergarten.task(stage)
            self.assertNotRegex(" ".join((question.prompt, *question.labels, *question.cards)), r"\b(?:60|100|hundred)\b")
            if question.kind == "tiles":
                self.assertIn(sum(question.counts), range(11, 20))
        for key, stage in (("K.G.B.5", "guided"), ("1.G.A.1", "application"), ("2.G.A.1", "application")):
            question = lessons[key].task(stage)
            self.assertNotRegex(question.prompt, r"area|perimeter")
            self.assertIsNone(question.geometry.area)
            self.assertIsNone(question.geometry.perimeter)
        self.assertTrue(all(lessons["3.NF.A.2a"].task(stage).partition for stage in TASK_STAGES))
        for stage in TASK_STAGES:
            question = lessons["1.G.A.3"].task(stage)
            self.assertNotRegex(" ".join((question.prompt, *question.cards)), r"thirds|three equal shares")

    def test_explicit_point_plots_accept_any_placement_order(self):
        lessons = {current.id: current for current in self.lessons}
        for key, stage in (("ALG.F.IF.7b", "guided"), ("ALG.F.IF.7b", "independent"),
                           ("ALG.F.IF.7b", "application"), ("ALG.F.IF.7e", "guided"),
                           ("ALG.F.IF.7e", "retention"), ("ALG.S.ID.6b", "application")):
            question = lessons[key].task(stage)
            with self.subTest(key=key, stage=stage):
                self.assertFalse(question.ordered)
                self.assertTrue(check(question, Response(points=list(reversed(question.points)))))
                self.assertFalse(check(question, Response(points=list(question.points[:-1]))))
                legacy = replace(lessons[key], **{stage: replace(question, ordered=True)})
                progress = CourseProgress()
                progress.record(legacy, stage, True, witness(legacy.task(stage)), now=1000)
                self.assertIsNone(progress.evidence(lessons[key], stage))

    def test_numeric_computations_have_mathematically_correct_authored_answers(self):
        report = validate_lessons(self.lessons)
        self.assertGreater(report.counts["arithmetic_checked"], 0)
        self.assertFalse([finding for finding in report.findings if finding.code.startswith("arithmetic_")
                          and finding.severity == "error"])
        for current in self.lessons:
            for stage in TASK_STAGES:
                question = current.task(stage)
                content = " ".join((question.prompt, question.hint, question.explanation,
                                    *question.labels, *question.cards))
                self.assertNotRegex(content, r"\d\?\d|\?\?|\d\?\(")

    def test_revised_fraction_tasks_accept_new_results_and_reject_worked_results(self):
        from curriculum.authored_validation import validate_authored
        lessons = {current.id: current for current in self.lessons}
        cases = (("3.NF.A.3a", "application", "no", "yes"),
                 ("3.NF.A.3a", "retention", "1", "2"),
                 ("3.NF.A.3b", "independent", "2", "4"),
                 ("4.NF.B.4c", "independent", "8/5", "6/5"))
        for key, stage, answer, wrong in cases:
            question = lessons[key].task(stage)
            with self.subTest(key=key, stage=stage):
                self.assertTrue(check(question, Response(entries=[answer])))
                self.assertFalse(check(question, Response(entries=[wrong])))
                result = validate_authored(question)
                self.assertIsNotNone(result)
                self.assertTrue(result.valid)

    def test_grade_one_category_tasks_use_at_most_three_categories_and_new_counts(self):
        lesson = next(item for item in self.lessons if item.id == "1.MD.C.4")
        for stage in TASK_STAGES:
            question = lesson.task(stage)
            with self.subTest(stage=stage):
                if question.kind == "bars":
                    self.assertLessEqual(len(question.labels), 3)
                else:
                    counts = re.search(r"Category counts are ([\d, ]+)\.", question.prompt)
                    self.assertIsNotNone(counts)
                    self.assertLessEqual(len(counts[1].split(",")), 3)
        self.assertNotEqual(lesson.guided.heights, lesson.retention.heights)
        self.assertNotIn("2, 4, 3", lesson.independent.prompt)

    def test_advanced_ids_cannot_be_mapped_to_a_different_grade_or_standard(self):
        directory = Path(__file__).resolve().parent.parent / "curriculum"
        enrichment = next(row for row in json.loads((directory / "course_0_2.json").read_text(encoding="utf-8"))
                          if row["id"] == "ENRICH.K")
        with self.assertRaises(ValueError):
            CourseLesson.from_data(dict(enrichment, grade=1, standards=["1.OA.A.1"]))
        algebra = json.loads((directory / "course_algebra.json").read_text(encoding="utf-8"))[0]
        other_standard = next(key for unit in ALGEBRA_I for key in unit.standards if key != algebra["id"][4:])
        with self.assertRaises(ValueError):
            CourseLesson.from_data(dict(algebra, standards=[other_standard]))


class TaskAssessmentTests(unittest.TestCase):
    def test_grade_two_ten_shift_guidance_updates_only_guided_evidence(self):
        lesson = next(item for item in load_course() if item.id == "2.NBT.B.8")
        self.assertIn("190 plus 10 is 200", lesson.worked)
        self.assertIn("200 minus 10", lesson.worked)
        self.assertTrue(check(lesson.guided, Response(entries=["448", "290"])))
        self.assertFalse(check(lesson.guided, Response(entries=["448", "300"])))
        previous = replace(lesson, guided=replace(
            lesson.guided, labels=("348 + 100", "348 - 10"), answers=("448", "338"),
            explanation="The hundreds digit changes in the first; tens in the second."))
        progress = CourseProgress()
        progress.record(previous, "guided", True, Response(entries=["448", "338"]), now=1000)
        progress.record(previous, "independent", True, witness(previous.independent), now=1001)
        self.assertIsNone(progress.evidence(lesson, "guided"))
        self.assertIsNotNone(progress.evidence(lesson, "independent"))

    def test_row_equations_accept_grouping_but_require_each_row_and_total(self):
        lesson = next(item for item in load_course() if item.id == "2.OA.C.4")
        question = lesson.independent
        for value in ("2+2+2=6", "(2+2)+2=6", "2+(2+2)=6", " 2 + 2 + 2 = 6 ", "6=(2+2)+2"):
            self.assertTrue(check(question, Response(entries=[value])), value)
        for value in ("6", "3+3=6", "2+2+2=7", "2*3=6", "2+2+2", "2+2+2=3+3",
                      "-2+2+2=2", "", "2+2+2=6=6"):
            self.assertFalse(check(question, Response(entries=[value])), value)
        one = lesson.retention
        self.assertTrue(check(one, Response(entries=["5=5"])))
        self.assertTrue(check(one, Response(entries=["(5)=5"])))
        self.assertFalse(check(one, Response(entries=["5+0=5"])))
        changed = replace(question, row_equation=(2, 3))
        self.assertNotEqual(task_fingerprint(lesson, "independent"),
                            task_fingerprint(replace(lesson, independent=changed), "independent"))
        self.assertNotEqual(source_fingerprint(lesson), source_fingerprint(replace(lesson, independent=changed)))
        hidden = replace(question, show_array=False)
        self.assertNotEqual(task_fingerprint(lesson, "independent"),
                            task_fingerprint(replace(lesson, independent=hidden), "independent"))
        fields = {"labels": ["row equation"], "answers": ["2+2+2=6"]}
        for value in (None, [], [0, 2], [6, 2], [3, True], [3], [3, 2, 1]):
            with self.subTest(row_equation=value), self.assertRaises(ValueError):
                task(row_equation=value, **fields)
        for invalid in ({"row_equation": [3, 2], "answers": ["3+3=6"]},
                        {"row_equation": [3, 2], "show_array": "yes"},
                        {"show_array": True},
                        {"row_equation": [3, 2], "answer_formats": ["expression"]}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                task(**dict(fields, **invalid))

    def test_clock_and_ruler_feedback_follows_observed_response_only(self):
        lessons = {item.id: item for item in load_course()}
        clock = lessons["1.MD.B.3"].independent
        self.assertIn("already passed", incorrect_feedback(clock, Response(entries=["9", "30"])))
        self.assertIn("clock-face number", incorrect_feedback(clock, Response(entries=["8", "6"])))
        whole_hour = replace(clock, clock=(12, 0), answers=("12", "0"))
        self.assertIn("clock-face number", incorrect_feedback(whole_hour, Response(entries=["12", "12"])))
        wraparound = replace(clock, clock=(12, 30), answers=("12", "30"))
        self.assertIn("already passed", incorrect_feedback(wraparound, Response(entries=["1", "30"])))
        generic = incorrect_feedback(clock, Response(entries=["9", "6"]))
        self.assertNotIn("already passed", generic)
        self.assertNotIn("clock-face number", generic)
        self.assertNotIn("already passed", incorrect_feedback(clock, Response(entries=["nine", "30"])))
        self.assertNotIn("already passed", incorrect_feedback(replace(clock, clock=()), Response(entries=["9", "30"])))
        ruler = lessons["2.MD.A.4"].independent
        for value, text in (("4", "spaces between"), ("7", "extra length"), ("11", "instead of joining")):
            with self.subTest(value=value):
                self.assertIn(text, incorrect_feedback(ruler, Response(entries=["7", "4", value])))
        self.assertNotIn("spaces between", incorrect_feedback(ruler, Response(entries=["8", "4", "4"])))
        ambiguous = replace(ruler, ruler=("cm", 7, 1), answers=("7", "1", "6"))
        message = incorrect_feedback(ambiguous, Response(entries=["7", "1", "7"]))
        self.assertNotIn("extra length", message)
        self.assertNotIn("spaces between", message)
        self.assertNotIn("spaces between", incorrect_feedback(ruler, Response(entries=["7", "4", "4.0"])))

    def test_ruler_model_schema_and_fingerprints(self):
        lesson = next(item for item in load_course() if item.id == "2.MD.A.4")
        question = lesson.independent
        self.assertTrue(check(question, Response(entries=["7", "4", "3"])))
        self.assertFalse(check(question, Response(entries=["7", "4", "4"])))
        altered = replace(question, ruler=("cm", 8, 4))
        self.assertNotEqual(task_fingerprint(lesson, "independent"),
                            task_fingerprint(replace(lesson, independent=altered), "independent"))
        self.assertNotEqual(source_fingerprint(lesson), source_fingerprint(replace(lesson, independent=altered)))
        old = replace(lesson, independent=replace(question, ruler=None))
        progress = CourseProgress()
        progress.record(old, "independent", True, witness(old.independent), now=1000)
        self.assertIsNone(progress.evidence(lesson, "independent"))
        fields = {"labels": ["A", "B", "difference"], "answers": ["7", "4", "3"],
                  "answer_formats": ["numeral"] * 3}
        for value in (None, {}, {"unit": "feet", "lengths": [7, 4]},
                      {"unit": "cm", "lengths": [0, 4]}, {"unit": "cm", "lengths": [13, 4]},
                      {"unit": "cm", "lengths": [True, 4]}, {"unit": "cm", "lengths": [7]},
                      {"unit": "cm", "lengths": [7, 4], "extra": 1}):
            with self.subTest(ruler=value), self.assertRaises(ValueError):
                task(ruler=value, **fields)
        with self.assertRaises(ValueError):
            task(ruler={"unit": "cm", "lengths": [7, 4]}, labels=["A"], answers=["7"], answer_formats=["numeral"])

    def test_clock_schema_and_fingerprints_track_hand_positions(self):
        lesson = next(item for item in load_course() if item.id == "1.MD.B.3")
        question = lesson.independent
        self.assertTrue(check(question, Response(entries=["8", "30"])))
        self.assertFalse(check(question, Response(entries=["9", "30"])))
        self.assertFalse(check(question, Response(entries=["8", "3+27"])))
        altered = replace(question, clock=(9, 30))
        self.assertNotEqual(task_fingerprint(lesson, "independent"),
                            task_fingerprint(replace(lesson, independent=altered), "independent"))
        self.assertNotEqual(source_fingerprint(lesson), source_fingerprint(replace(lesson, independent=altered)))
        fields = {"labels": ["hour", "minutes"], "answers": ["8", "30"],
                  "answer_formats": ["numeral", "numeral"]}
        for value in (None, [], [0, 30], [13, 30], [8, 15], [8, True], [8, 30, 1]):
            with self.subTest(clock=value), self.assertRaises(ValueError):
                task(clock=value, **fields)
        with self.assertRaises(ValueError):
            task(clock=[8, 30], labels=["hour"], answers=["8"], answer_formats=["numeral"])

    def test_one_to_one_accepts_any_order_and_rejects_repeated_or_skipped_counts(self):
        lesson = next(item for item in load_course() if item.id == "K.CC.B.4a")
        for stage in ("guided", "independent", "application"):
            question = lesson.task(stage)
            size = len(question.answers)
            for entries in product(range(size + 2), repeat=size):
                expected = set(entries) == set(range(1, size + 1))
                self.assertEqual(check(question, Response(entries=list(map(str, entries)))), expected)
            for entries in (["-1"] * size, ["1.0"] * size, ["1+1"] * size, [""] * size):
                self.assertFalse(check(question, Response(entries=entries)))
            self.assertIn("do not skip or reuse", incorrect_feedback(question, Response(entries=["1"] * size)))

    def test_one_to_one_schema_and_fingerprints(self):
        lesson = next(item for item in load_course() if item.id == "K.CC.B.4a")
        question = lesson.independent
        unconstrained = replace(lesson, independent=replace(question, one_to_one=False))
        self.assertNotEqual(task_fingerprint(lesson, "independent"), task_fingerprint(unconstrained, "independent"))
        self.assertNotEqual(source_fingerprint(lesson), source_fingerprint(unconstrained))
        fields = {"labels": ["A", "B", "C"], "answers": ["1", "2", "3"],
                  "answer_formats": ["numeral"] * 3, "one_to_one": True}
        self.assertTrue(check(task(**fields), Response(entries=["3", "1", "2"])))
        for overrides in ({"one_to_one": "true"}, {"labels": ["A", "A", "C"]},
                          {"answers": ["1", "1", "3"]}, {"answer_formats": ["any"] * 3},
                          {"answer_multiples": [0, 0, 0]}, {"collection": ["xxx"]}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                task(**dict(fields, **overrides))

    def test_two_decompositions_accept_all_distinct_pairs_and_reject_duplicates(self):
        question = next(item for item in load_course() if item.id == "K.OA.A.3").independent
        for a in range(7):
            for b in range(7):
                for c in range(7):
                    for d in range(7):
                        expected = a + b == 6 and c + d == 6 and {a, b} != {c, d}
                        self.assertEqual(check(question, Response(entries=list(map(str, (a, b, c, d))))), expected)
        for entries in (["-1", "7", "2", "4"], ["0.0", "6", "2", "4"],
                        ["1+1", "4", "0", "6"], ["", "6", "2", "4"]):
            self.assertFalse(check(question, Response(entries=entries)))
        self.assertIn("second pair", incorrect_feedback(question, Response(entries=["0", "6", "2", "3"])))
        self.assertIn("whole-number numeral", incorrect_feedback(question, Response(entries=["0.0", "6", "2", "4"])))

    def test_decomposition_schema_and_fingerprints_require_all_constraints(self):
        current = next(item for item in load_course() if item.id == "K.OA.A.3")
        question = current.independent
        changed = replace(current, independent=replace(question, decomposition_total=None))
        self.assertNotEqual(task_fingerprint(current, "independent"), task_fingerprint(changed, "independent"))
        self.assertNotEqual(source_fingerprint(current), source_fingerprint(changed))
        fields = {"labels": ["a", "b", "c", "d"], "answers": ["0", "6", "2", "4"],
                  "answer_formats": ["numeral"] * 4, "decomposition_total": 6}
        self.assertTrue(check(task(**fields), Response(entries=["6", "0", "4", "2"])))
        for total in range(2, 11):
            entries = ["0", str(total), "1", str(total - 1)]
            self.assertTrue(check(task(**dict(fields, answers=entries, decomposition_total=total)),
                                  Response(entries=entries)))
        for invalid in (0, 1, 11, True, "6"):
            with self.subTest(total=invalid), self.assertRaises(ValueError):
                task(**dict(fields, decomposition_total=invalid))
        for overrides in ({"answers": ["0", "6", "6", "0"]},
                          {"answers": ["0", "6", "2", "3"]},
                          {"answer_formats": ["any"] * 4},
                          {"answer_multiples": [0, 0, 0, 0]},
                          {"collection": ["x"]}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                task(**dict(fields, **overrides))

    def test_numeric_entry_requires_every_field_and_accepts_exact_equivalents(self):
        question = task("entry", labels=["Fraction", "Integer"], answers=["3/4", "1200"])
        self.assertTrue(check(question, Response(entries=["0.75", "1,200"])))
        self.assertFalse(check(question, Response(entries=["3/4"])))
        self.assertFalse(check(question, Response(entries=["0.74", "1200"])))
        self.assertFalse(check(question, Response(entries=["0.75", "1200", "extra"])))

    def test_explicit_fraction_denominators_are_enforced_without_changing_other_fields(self):
        question = task("entry", labels=["Fraction", "Other"], answers=["35/100", "3/4"],
                        answer_denominators=[100, 0])
        self.assertTrue(check(question, Response(entries=["35/100", "0.75"])))
        self.assertFalse(check(question, Response(entries=["7/20", "3/4"])))
        self.assertFalse(check(question, Response(entries=["0.35", "3/4"])))
        self.assertFalse(check(question, Response(entries=["35/0", "3/4"])))
        self.assertFalse(check(question, Response(entries=["35/" + "9" * 5000, "3/4"])))
        for invalid in ([100], [100, -1], [True, 0], [100, 0, 0]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                task("entry", labels=["Fraction", "Other"], answers=["35/100", "3/4"],
                     answer_denominators=invalid)

    def test_fraction_denominator_choices_require_a_valid_written_fraction(self):
        fields = {"labels": ["Fraction"], "answers": ["2/4"], "answer_formats": ["fraction"],
                  "answer_fraction_denominators": [4, 6, 8]}
        question = task("entry", **fields)
        for value in ("2/4", "3/6", "4/8"):
            self.assertTrue(check(question, Response(entries=[value])))
        for value in ("1/2", "0.5", "1 0/2", "2/0", "0/4", "3/4", "2/" + "9" * 5000):
            self.assertFalse(check(question, Response(entries=[value])))
        for overrides in ({"answer_fraction_denominators": []},
                          {"answer_fraction_denominators": [4, 4]},
                          {"answer_fraction_denominators": [True]},
                          {"answer_fraction_denominators": [2]},
                          {"answer_formats": ["any"]},
                          {"answers": ["0.5"]},
                          {"answer_denominators": [4]}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                task("entry", **dict(fields, **overrides))
        current = replace(lesson(), independent=question)
        unconstrained = replace(current, independent=replace(question, answer_fraction_denominators=()))
        self.assertNotEqual(task_fingerprint(current, "independent"), task_fingerprint(unconstrained, "independent"))
        self.assertNotEqual(source_fingerprint(current), source_fingerprint(unconstrained))

    def test_actual_fraction_form_and_evidence_fingerprint(self):
        lessons = {current.id: current for current in load_course()}
        for key, stage, correct, wrong in (
            ("3.NF.A.1", "independent", "1/6", "2/12"),
            ("3.NF.A.3c", "guided", "4/1", "4"),
            ("4.NF.C.6", "application", "35/100", "7/20"),
            ("5.NF.B.5b", "application", "8/12", "2/3"),
        ):
            current = lessons[key]
            question = current.task(stage)
            with self.subTest(key=key):
                self.assertTrue(check(question, Response(entries=[correct])))
                self.assertFalse(check(question, Response(entries=[wrong])))
                unconstrained = replace(current, **{stage: replace(question, answer_denominators=())})
                self.assertNotEqual(task_fingerprint(current, stage), task_fingerprint(unconstrained, stage))

    def test_authored_fraction_and_decimal_questions_require_requested_notation(self):
        lessons = {current.id: current for current in load_course()}
        for key, stage, correct, wrong in (
            ("3.NF.A.3c", "retention", "18/6", "3"),
            ("4.NF.C.5", "guided", "30/100", "3/10"),
            ("4.NF.C.6", "guided", "0.62", "62/100"),
            ("4.NF.C.6", "independent", ".7", "7/10"),
            ("5.NBT.A.3a", "independent", "6.025", "241/40"),
            ("5.NBT.A.3a", "application", "2.08", "2.8"),
            ("5.NBT.A.3a", "retention", "3.047", "3.47"),
            ("5.NF.B.3", "independent", "2 1/3", "2.333333333"),
            ("8.NS.A.1", "application", "1/2", "0.5"),
            ("8.EE.A.4", "retention", "0.05", "1/20"),
        ):
            question = lessons[key].task(stage)
            with self.subTest(key=key, stage=stage):
                self.assertTrue(check(question, Response(entries=[correct])))
                self.assertFalse(check(question, Response(entries=[wrong])))
                unconstrained = replace(question, answer_denominators=(), answer_formats=())
                original_lesson = lessons[key]
                changed_lesson = replace(original_lesson, **{stage: unconstrained})
                self.assertNotEqual(task_fingerprint(original_lesson, stage),
                                    task_fingerprint(changed_lesson, stage))

    def test_scientific_decimal_constraint_invalidates_old_evidence(self):
        lesson = next(item for item in load_course() if item.id == "8.EE.A.4")
        previous = replace(lesson, retention=replace(lesson.retention, answer_formats=()))
        progress = CourseProgress()
        progress.record(previous, "retention", True, Response(entries=["1/20"]), now=1000)
        self.assertIsNone(progress.evidence(lesson, "retention"))

    def test_answer_notation_schema_rejects_invalid_formats(self):
        for formats in (["decimal", "fraction"], ["percent"], [], [True]):
            with self.subTest(formats=formats), self.assertRaises(ValueError):
                task("entry", labels=["value"], answers=["1/2"], answer_formats=formats)
        fraction = task("entry", labels=["value"], answers=["3/2"], answer_formats=["fraction"])
        self.assertTrue(check(fraction, Response(entries=["6/4"])))
        self.assertTrue(check(fraction, Response(entries=["1 1/2"])))
        self.assertFalse(check(fraction, Response(entries=["1.5"])))
        decimal = task("entry", labels=["value"], answers=["0.75"], answer_formats=["decimal"])
        self.assertTrue(check(decimal, Response(entries=[".75"])))
        self.assertFalse(check(decimal, Response(entries=["3/4"])))
        numeral = task("entry", labels=["count"], answers=["5"], answer_formats=["numeral"])
        self.assertTrue(check(numeral, Response(entries=["5"])))
        for answer in ("2+3", "5.0", "5/1", "-5"):
            self.assertFalse(check(numeral, Response(entries=[answer])))
        with self.assertRaises(ValueError):
            task("entry", labels=["count"], answers=["5.0"], answer_formats=["numeral"])
        with self.assertRaises(ValueError):
            task("entry", labels=["count"], answers=["5"], answer_formats=["numeral"], answer_denominators=[1])

    def test_dollar_notation_requires_two_decimal_places_and_tracks_evidence(self):
        lesson = next(item for item in load_course() if item.id == "2.MD.C.8")
        question = lesson.independent
        self.assertTrue(check(question, Response(entries=["0.50", "1.50"])))
        self.assertTrue(check(question, Response(entries=["$0.50", "$1.50"])))
        for entries in (["0.5", "1.50"], ["0.50", "1.5"], ["50", "1.50"],
                        ["1/2", "1.50"], ["0.50", "1.05"]):
            self.assertFalse(check(question, Response(entries=entries)))
        for answer in ("0.00", "0.05", "1.00"):
            field = task("entry", labels=["dollars"], answers=[answer], answer_formats=["dollars"])
            self.assertTrue(check(field, Response(entries=[answer])))
            self.assertFalse(check(field, Response(entries=[answer[:-1]])))
        for answer in ("1", "1.5", "1.000", "-1.00", "1/2"):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                task("entry", labels=["dollars"], answers=[answer], answer_formats=["dollars"])
        for stage in ("guided", "independent", "retention"):
            current = lesson.task(stage)
            previous = replace(lesson, **{stage: replace(current, answer_formats=())})
            progress = CourseProgress()
            progress.record(previous, stage, True, witness(previous.task(stage)), now=1000)
            self.assertIsNone(progress.evidence(lesson, stage))
        self.assertFalse(check(lesson.guided, Response(entries=["$23", "35"])))
        self.assertFalse(check(lesson.retention, Response(entries=["35.0", "75"])))

    def test_expression_fields_preserve_grouping_and_accept_symbolic_answers(self):
        lesson = next(item for item in load_course() if item.id == "5.OA.A.2")
        for stage, accepted, rejected in (
            ("guided", ("2*(9+4)", "(4+9)*2", "2(9+4)", "2 times (9 + 4)", "2×(9+4)"),
             ("2*9+4", "26", "2*(9-4)", "2*(9+5)", "2**(9+4)", "2(9+4")),
            ("application", ("8*6-5", "6×8−5", "8 times 6 - 5"),
             ("8*(6-5)", "43", "8*6+5", "8*6-6", "8**6-5", "8*6-5;1")),
        ):
            question = lesson.task(stage)
            with self.subTest(stage=stage):
                for answer in accepted:
                    self.assertTrue(check(question, Response(entries=[answer])), answer)
                for answer in rejected:
                    self.assertFalse(check(question, Response(entries=[answer])), answer)
                old_question = replace(question, answer_formats=())
                old_lesson = replace(lesson, **{stage: old_question})
                progress = CourseProgress()
                progress.record(old_lesson, stage, True, witness(old_question), now=1000)
                self.assertIsNone(progress.evidence(lesson, stage))
        invalid = (
            {"answers": ["not an expression"]},
            {"answers": ["3"]},
            {"answers": ["2+3"], "answer_denominators": [2]},
            {"answers": ["2+3"], "answer_multiples": [2]},
        )
        for fields in invalid:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                task("entry", labels=["expression"], answer_formats=["expression"], **fields)

    def test_terminating_decimal_questions_require_decimal_notation(self):
        lesson = next(item for item in load_course() if item.id == "7.NS.A.2d")
        for stage, decimal, fraction in (("guided", ".75", "3/4"), ("independent", ".875", "7/8"),
                                         ("application", ".6", "3/5"), ("retention", ".45", "9/20")):
            question = lesson.task(stage)
            with self.subTest(stage=stage):
                self.assertTrue(check(question, Response(entries=[decimal])))
                self.assertFalse(check(question, Response(entries=[fraction])))
                old = replace(lesson, **{stage: replace(question, answer_formats=())})
                progress = CourseProgress()
                progress.record(old, stage, True, Response(entries=[fraction]), now=1000)
                self.assertIsNone(progress.evidence(lesson, stage))

    def test_symmetry_question_excludes_rectangles_and_rhombi(self):
        lesson = next(item for item in load_course() if item.id == "4.G.A.3")
        self.assertIn("neither a rectangle nor a rhombus", lesson.application.prompt)
        self.assertTrue(check(lesson.application, Response(entries=["no"])))
        self.assertFalse(check(lesson.application, Response(entries=["yes"])))

    def test_counterexample_accepts_any_integer_multiple_of_four(self):
        lesson = next(item for item in load_course() if item.id == "ENRICH.3")
        question = lesson.independent
        for value in ("0", "4", "8", "12", "-4", "8.0", "4/1", "4 0/1", "+4 0/1", "4,000", "+4,000"):
            with self.subTest(value=value):
                self.assertTrue(check(question, Response(entries=[value])))
        for value in ("2", "6", "5.5", "four", "", "+1 2/3", "1 2/3", "4,00", "4" * 121):
            with self.subTest(value=value):
                self.assertFalse(check(question, Response(entries=[value])))
        old = replace(lesson, independent=replace(question, answer_multiples=()))
        self.assertNotEqual(task_fingerprint(lesson, "independent"), task_fingerprint(old, "independent"))
        progress = CourseProgress()
        progress.record(old, "independent", True, Response(entries=["8"]), now=1000)
        self.assertIsNone(progress.evidence(lesson, "independent"))

    def test_integer_multiple_constraints_require_valid_field_metadata(self):
        for constraints in ([], [4, 2], [-1], [True], [10001]):
            with self.subTest(constraints=constraints), self.assertRaises(ValueError):
                task("entry", labels=["value"], answers=["8"], answer_multiples=constraints)
        question = task("entry", labels=["multiple", "other"], answers=["8", "1/2"], answer_multiples=[4, 0])
        self.assertTrue(check(question, Response(entries=["12", "0.5"])))
        self.assertFalse(check(question, Response(entries=["6", "0.5"])))
        self.assertFalse(check(question, Response(entries=["12", "1/3"])))

    def test_order_and_selection_check_the_complete_argument(self):
        ordered = task("order", cards=["Subtract 2", "Divide by 3", "Start with 3x+2=11"], answer=[2, 0, 1])
        selected = task("select", cards=["2 is even", "3 is even", "4 is even"], answer=[0, 2])
        self.assertTrue(check(ordered, Response(indices=[2, 0, 1])))
        self.assertFalse(check(ordered, Response(indices=[0, 1, 2])))
        self.assertTrue(check(selected, Response(indices=[2, 0])))
        self.assertFalse(check(selected, Response(indices=[0])))
        self.assertFalse(check(selected, Response(indices=[0, 2, 2])))

    def test_partial_order_accepts_independent_steps_in_either_order(self):
        cases = (("1.OA.D.7", "application", (2, 1, 0), (1, 0, 2)),
                 ("8.G.B.6", "guided", (1, 2, 3, 0), (1, 3, 2, 0)),
                 ("8.G.A.5", "guided", (1, 0, 2, 3), (0, 1, 2, 3)),
                 ("8.G.A.5", "independent", (0, 1, 2, 3), (0, 2, 1, 3)),
                 ("8.G.A.5", "application", (1, 3, 0, 2), (3, 1, 2, 0)))
        lessons = {item.id: item for item in load_course()}
        for key, stage, alternate, invalid in cases:
            lesson = lessons[key]
            question = lesson.task(stage)
            with self.subTest(key=key):
                self.assertTrue(check(question, Response(indices=list(question.answer))))
                self.assertTrue(check(question, Response(indices=list(alternate))))
                self.assertFalse(check(question, Response(indices=list(invalid))))
                self.assertFalse(check(question, Response(indices=list(alternate[:-1]))))
                self.assertFalse(check(question, Response(indices=[alternate[0]] * len(alternate))))
                old_question = replace(question, order_dependencies=())
                if key == "1.OA.D.7":
                    old_question = replace(old_question, explanation="Left, right, then compare.")
                if key == "8.G.A.5" and stage == "application":
                    old_question = replace(old_question, hint="First obtain the apex interior angle, then use a linear pair.")
                old_lesson = replace(lesson, **{stage: old_question})
                self.assertNotEqual(source_fingerprint(old_lesson), source_fingerprint(lesson))
                progress = CourseProgress()
                progress.record(old_lesson, stage, True, witness(old_question), now=1000)
                self.assertIsNone(progress.evidence(lesson, stage))

    def test_order_dependencies_reject_invalid_metadata(self):
        base = {"cards": ["a", "b", "c"], "answer": [0, 1, 2]}
        for dependencies in ([], [[0, 0]], [[0, 3]], [[0, 1], [1, 0]],
                             [[1, 0]], [[0, 1], [0, 1]], [[0]], [[True, 1]]):
            with self.subTest(dependencies=dependencies), self.assertRaises(ValueError):
                task("order", **base, order_dependencies=dependencies)
        with self.assertRaises(ValueError):
            task("select", **base, order_dependencies=[[0, 1]])
        ordered = task("order", **base, order_dependencies=[[0, 2], [1, 2]])
        self.assertTrue(check(ordered, Response(indices=[1, 0, 2])))
        self.assertFalse(check(ordered, Response(indices=[0, 2, 1])))

    def test_tiles_check_shape_constraints_and_each_color_not_just_total(self):
        question = task("tiles", columns=3, rows=2, counts=[2, 2],
                        row_counts=[2, 2], column_counts=[2, 2, 0])
        cells = {(0, 0): 1, (1, 0): 2, (0, 1): 1, (1, 1): 2}
        self.assertTrue(check(question, Response(cells=cells)))
        self.assertFalse(check(question, Response(cells={key: 1 for key in cells})))
        wrong_layout = {(0, 0): 1, (1, 0): 2, (2, 0): 1, (1, 1): 2}
        self.assertFalse(check(question, Response(cells=wrong_layout)))
        self.assertFalse(check(question, Response(cells=cells | {(8, 8): 1})))

    def test_fraction_strip_schema_and_exact_aligned_construction(self):
        fields = dict(columns=6, rows=2, counts=[6], row_counts=[3, 3], strip_partitions=[2, 6])
        question = task("tiles", **fields)
        correct = {(x, y): 1 for y in range(2) for x in range(3)}
        self.assertTrue(check(question, Response(cells=correct)))
        self.assertFalse(check(question, Response(cells={(x, y): 1 for y in range(2) for x in range(6)})))
        self.assertFalse(check(question, Response(cells={(x, y): 1 for y in range(2) for x in range(3, 6)})))
        self.assertFalse(check(question, Response(cells=correct | {(6, 0): 1})))
        current = lesson()
        altered = replace(current, independent=question)
        changed_partition = replace(altered, independent=replace(question, strip_partitions=(3, 6)))
        self.assertNotEqual(task_fingerprint(altered, "independent"), task_fingerprint(changed_partition, "independent"))
        self.assertNotEqual(source_fingerprint(altered), source_fingerprint(changed_partition))
        for change in ({"strip_partitions": [4, 6]}, {"strip_partitions": [6, 6]},
                       {"strip_partitions": [2]}, {"strip_partitions": []},
                       {"counts": [0], "row_counts": [0, 0]},
                       {"counts": [4], "row_counts": [2, 2]},
                       {"counts": [5], "row_counts": [3, 2]},
                       {"layout": "circle"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                task("tiles", **(fields | change))

    def test_fraction_area_model_requires_correct_regions_and_schema(self):
        fields = dict(columns=3, rows=2, counts=[1, 2, 1], fraction_area_model=[1, 1])
        question = task("tiles", **fields)
        correct = {(0, 0): 3, (0, 1): 1, (1, 0): 2, (2, 0): 2}
        self.assertTrue(check(question, Response(cells=correct)))
        swapped = correct | {(0, 0): 1, (0, 1): 3}
        self.assertFalse(check(question, Response(cells=swapped)))
        self.assertFalse(check(question, Response(cells=correct | {(1, 1): 1})))
        current = replace(lesson(), independent=question)
        changed = replace(current, independent=replace(question, fraction_area_model=(2, 1)))
        self.assertNotEqual(task_fingerprint(current, "independent"), task_fingerprint(changed, "independent"))
        self.assertNotEqual(source_fingerprint(current), source_fingerprint(changed))
        for change in ({"fraction_area_model": []}, {"fraction_area_model": [0, 1]},
                       {"fraction_area_model": [3, 1]}, {"fraction_area_model": [1, 2]},
                       {"counts": [2, 1, 1]}, {"dynamic_grid": True}, {"layout": "circle"},
                       {"row_counts": [3, 1]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                task("tiles", **(fields | change))

    def test_number_line_partition_choice_schema_and_fingerprints(self):
        fields = dict(minimum=0, maximum=1, denominator=2, values=["1/2"],
                      partition=True, partition_choices=[2, 3, 4, 6, 8])
        question = task("number_line", **fields)
        self.assertTrue(check(question, Response(positions=[Fraction(1, 2)], denominator=4)))
        self.assertFalse(check(question, Response(positions=[Fraction(1, 2)], denominator=3)))
        self.assertFalse(check(question, Response(positions=[Fraction(1, 2)], denominator=10)))
        current = replace(lesson(), independent=question)
        altered = replace(current, independent=replace(question, partition_choices=(2, 4, 6, 8)))
        self.assertNotEqual(task_fingerprint(current, "independent"), task_fingerprint(altered, "independent"))
        self.assertNotEqual(source_fingerprint(current), source_fingerprint(altered))
        for change in ({"partition": False}, {"partition_choices": []},
                       {"partition_choices": [2, 2]}, {"partition_choices": [3, 4]},
                       {"partition_choices": [2, 13]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                task("number_line", **(fields | change))

    def test_vertical_tile_regions_check_arrangement_and_both_color_orders(self):
        lesson = next(item for item in load_course() if item.id == "ENRICH.3")
        question = lesson.guided
        left_blue = {(x, y): 1 if x < 4 else 2 for y in range(3) for x in range(8)}
        left_gold = {point: 3-color for point, color in left_blue.items()}
        checkerboard = {(x, y): 1+(x+y) % 2 for y in range(3) for x in range(8)}
        stripes = {(x, y): 1+x % 2 for y in range(3) for x in range(8)}
        self.assertTrue(check(question, Response(cells=left_blue)))
        self.assertTrue(check(question, Response(cells=left_gold)))
        self.assertFalse(check(question, Response(cells=checkerboard)))
        self.assertFalse(check(question, Response(cells=stripes)))
        self.assertFalse(check(question, Response(cells={p: c for p, c in left_blue.items() if p != (0, 0)})))
        self.assertTrue(check(question, witness(question)))
        for fields in (
            {"columns": 3, "rows": 2, "counts": [3, 3], "vertical_split": True},
            {"columns": 4, "rows": 2, "counts": [5, 3], "vertical_split": True},
            {"columns": 4, "rows": 2, "counts": [4, 4], "vertical_split": "true"},
            {"columns": 4, "rows": 2, "counts": [4, 4], "vertical_split": True, "layout": "circle"},
            {"columns": 4, "rows": 2, "counts": [4, 4], "vertical_split": True, "dynamic_grid": True},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                task("tiles", **fields)

    def test_region_constraint_invalidates_only_affected_evidence(self):
        lessons = {item.id: item for item in load_course()}
        lesson = lessons["ENRICH.3"]
        question = lesson.guided
        without_constraint = replace(lesson, guided=replace(question, vertical_split=False))
        self.assertNotEqual(task_fingerprint(lesson, "guided"), task_fingerprint(without_constraint, "guided"))
        self.assertNotEqual(source_fingerprint(lesson), source_fingerprint(without_constraint))
        legacy = replace(lesson, guided=replace(question, vertical_split=False,
            prompt="Represent a 3-by-8 array split into two equal-width regions.",
            hint="Each cell is one unit square; count full cells with no gaps or overlaps."))
        self.assertEqual(task_fingerprint(legacy, "guided"), "3b70a11f0ee9a5e0c932137c73cd5b7c3f9c4920e3d100f4e727e9faf5610378")
        progress = CourseProgress()
        checkerboard = Response(cells={(x, y): 1+(x+y) % 2 for y in range(3) for x in range(8)})
        self.assertTrue(check(legacy.guided, checkerboard))
        progress.record(legacy, "guided", True, checkerboard, now=1000)
        self.assertIsNone(progress.evidence(lesson, "guided"))
        self.assertEqual(task_fingerprint(lessons["K.CC.A.1"], "guided"),
                         "7f08e0c9980d4cc1f90b840fce99bbb9fe3f5064f46e78cad46e91321affce0a")
        self.assertEqual(source_fingerprint(lessons["3.OA.A.1"]),
                         "6e347530a99dd22e36f315663737787aa02b1a08a74cc2de4982300344061e27")

    def test_tens_rows_reject_scattered_tiles_and_accept_different_rows(self):
        lessons = {item.id: item for item in load_course()}
        for key in ("1.NBT.C.4", "1.NBT.C.6"):
            question = lessons[key].application
            with self.subTest(key=key):
                blue_rows = (0, 2) if key.endswith(".4") else (0, 2, 4)
                valid = {(x, y): 1 for y in blue_rows for x in range(10)}
                if key.endswith(".4"):
                    valid.update({(x, 1): 2 for x in range(3, 10)})
                scattered = dict(valid)
                scattered[(0, 0)] = 2 if key.endswith(".4") else 1
                if key.endswith(".4"):
                    scattered[(3, 1)] = 1
                else:
                    del scattered[(0, 0)]
                    scattered[(0, 1)] = 1
                self.assertTrue(check(question, Response(cells=valid)))
                self.assertFalse(check(question, Response(cells=scattered)))
                self.assertFalse(check(question, Response(cells={p: c for p, c in valid.items() if p != (1, 0)})))
                self.assertTrue(check(question, witness(question)))
        for fields in (
            {"columns": 9, "rows": 3, "counts": [20, 7]},
            {"columns": 10, "rows": 3, "counts": [19, 7]},
            {"columns": 10, "rows": 3, "counts": [0, 7]},
            {"columns": 10, "rows": 3, "counts": [10, 10]},
            {"columns": 10, "rows": 3, "counts": [10, 5, 5]},
            {"columns": 10, "rows": 3, "counts": [20, 7], "layout": "circle"},
            {"columns": 10, "rows": 3, "counts": [20, 7], "dynamic_grid": True},
            {"columns": 10, "rows": 3, "counts": [20, 7], "row_counts": [10, 10, 7]},
            {"columns": 10, "rows": 2, "counts": [10, 10], "vertical_split": True},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                task("tiles", blue_tens_rows=True, **fields)
        with self.assertRaises(ValueError):
            task("tiles", columns=10, rows=3, counts=[20, 7], blue_tens_rows="true")

    def test_teen_construction_requires_a_ten_and_invalidates_old_independent_evidence(self):
        current = next(item for item in load_course() if item.id == "K.NBT.A.1")
        question = current.independent
        self.assertTrue(check(question, witness(question)))
        other_row = Response(cells={(x, 1): 1 for x in range(10)})
        other_row.cells.update({(x, 0): 2 for x in range(4)})
        self.assertTrue(check(question, other_row))
        scattered = dict(other_row.cells)
        scattered[(0, 1)], scattered[(0, 0)] = 2, 1
        self.assertFalse(check(question, Response(cells=scattered)))
        old = Task.from_data({
            "kind": "entry", "prompt": "Write a place-value total.", "hint": "Keep the named unit fixed.",
            "explanation": "The answers show extra ones and total value.",
            "labels": ["14 = 10 + __", "10 ones and 8 extra ones"], "answers": ["4", "18"],
        })
        progress = CourseProgress()
        progress.record(replace(current, independent=old), "independent", True, witness(old), now=1000)
        self.assertIsNone(progress.evidence(current, "independent"))

    def test_tens_rows_invalidate_affected_fixed_evidence(self):
        cases = (
            ("1.NBT.C.4", "Show 23 plus 4 as tens and ones. Use BLUE for color 1, GOLD for color 2.",
             "d50c4b1a0d8c830803d3f5abab206f4c36fa14c2f0b45dee4d21b74ea95e135a"),
            ("1.NBT.C.6", "Show 50 minus 20 as full tens. Use BLUE for color 1.",
             "cee401c0105f9ea85b4ed56b148e987d83926ff5b6f2065900e051a065515e96"),
        )
        lessons = {item.id: item for item in load_course()}
        for key, prompt, old_hash in cases:
            with self.subTest(key=key):
                lesson = lessons[key]
                legacy = replace(lesson, application=replace(lesson.application, prompt=prompt, blue_tens_rows=False))
                self.assertEqual(task_fingerprint(legacy, "application"), old_hash)
                self.assertNotEqual(task_fingerprint(lesson, "application"), task_fingerprint(
                    replace(lesson, application=replace(lesson.application, blue_tens_rows=False)), "application"))
                progress = CourseProgress()
                progress.record(legacy, "application", True, witness(legacy.application), now=1000)
                self.assertIsNone(progress.evidence(lesson, "application"))

    def test_graphs_require_exact_positions_and_no_duplicates(self):
        question = task("plot", bounds=[-4, 4, -4, 4], points=[[1, 2], [-2, 3]],
                        ordered=False, closed=False)
        self.assertTrue(check(question, Response(points=[(-2, 3), (1, 2)])))
        self.assertFalse(check(question, Response(points=[(1, 2), (1, 2)])))
        self.assertFalse(check(question, Response(points=[(1, 2), (-2, 2)])))
        ordered = replace(question, ordered=True)
        self.assertFalse(check(ordered, Response(points=[(-2, 3), (1, 2)])))

    def test_geometric_construction_accepts_other_valid_solutions_not_a_single_trace(self):
        question = task("plot", bounds=[-6, 6, -6, 6], points=[[0, 0], [3, 0], [3, 4], [0, 4]],
                        ordered=True, closed=True,
                        constraints={"vertices": 4, "shape": "rectangle", "area": "12", "perimeter": "14"})
        self.assertTrue(check(question, Response(points=[(-4, -2), (-4, 1), (0, 1), (0, -2)])))
        self.assertFalse(check(question, Response(points=[(0, 0), (2, 0), (2, 6), (0, 6)])))
        self.assertFalse(check(question, Response(points=[(0, 0), (3, 4), (3, 0), (0, 4)])))
        with self.assertRaises(ValueError):
            task("plot", bounds=[0, 6, 0, 6], points=[[0, 0], [2, 0], [2, 2], [0, 2]],
                 ordered=True, closed=True,
                 constraints={"vertices": 4, "shape": "rectangle", "area": "12"})

    def test_number_line_bar_and_sequence_checks(self):
        line = task("number_line", minimum=-2, maximum=2, denominator=4, values=["-1/2", "3/4"])
        self.assertTrue(check(line, Response(positions=[Fraction(3, 4), Fraction(-1, 2)])))
        self.assertFalse(check(line, Response(positions=[Fraction(3, 4), Fraction(3, 4)])))
        bars = task("bars", labels=["A", "B"], values=[0, 4], maximum=8)
        self.assertTrue(check(bars, Response(heights=[0, 4])))
        self.assertFalse(check(bars, Response(heights=[4, 0])))
        sequence = task("sequence", start=20, stop=0, step=-5)
        self.assertTrue(check(sequence, Response(sequence=[20, 15, 10, 5, 0])))
        self.assertFalse(check(sequence, Response(sequence=[20, 15, 10, 5])))

    def test_continuous_graphs_accept_alternative_sufficient_points_but_reject_wrong_functions(self):
        linear = task("plot", bounds=[-6, 6, -6, 6], points=[[0, 1], [1, 3]], ordered=True,
                      closed=False, curve="linear")
        quadratic = task("plot", bounds=[-4, 4, -2, 8], points=[[-2, 3], [0, -1], [2, 3]],
                         ordered=True, closed=False, curve="quadratic")
        self.assertEqual(curve_coefficients(linear.points, 1), (Fraction(1), Fraction(2)))
        self.assertTrue(check(linear, Response(points=[(-2, -3), (2, 5)])))
        self.assertFalse(check(linear, Response(points=[(0, 1)])))
        self.assertFalse(check(linear, Response(points=[(0, 1), (0, 3)])))
        self.assertTrue(check(quadratic, Response(points=[(-1, 0), (1, 0), (3, 8)])))
        self.assertFalse(check(quadratic, Response(points=[(-1, 0), (1, 0), (2, 2)])))
        self.assertFalse(check(quadratic, Response(points=[(-1, 0), (1, 0)])))

    def test_partitions_and_repeated_observations_are_part_of_the_answer(self):
        partition = task("number_line", minimum=0, maximum=1, denominator=4, values=["1/4"], partition=True)
        self.assertFalse(check(partition, Response(positions=[Fraction(1, 4)], denominator=8)))
        self.assertTrue(check(partition, Response(positions=[Fraction(1, 4)], denominator=4)))
        tiles = task("tiles", columns=4, rows=1, counts=[1], dynamic_grid=True, layout="circle")
        self.assertFalse(check(tiles, Response(cells={(0, 0): 1}, columns=2, rows=2)))
        self.assertTrue(check(tiles, Response(cells={(0, 0): 1}, columns=4, rows=1)))
        dots = task("dot_plot", minimum=0, maximum=6, denominator=1, values=["1", "1", "4"])
        self.assertTrue(check(dots, Response(positions=[Fraction(4), Fraction(1), Fraction(1)])))
        self.assertFalse(check(dots, Response(positions=[Fraction(1), Fraction(4)])))
        box = task("box_plot", minimum=0, maximum=6, denominator=1, values=["1", "1", "2", "3", "5"])
        self.assertTrue(check(box, Response(positions=list(box.values))))
        self.assertFalse(check(box, Response(positions=[Fraction(n) for n in (1, 2, 1, 3, 5)])))

    def test_invalid_or_unreachable_task_shapes_are_rejected(self):
        invalid = (
            ("entry", {"labels": ["A"], "answers": ["1", "2"]}),
            ("order", {"cards": ["A", "B"], "answer": [0]}),
            ("plot", {"bounds": [0, 2, 0, 2], "points": [[3, 0]], "ordered": False, "closed": False}),
            ("number_line", {"minimum": 0, "maximum": 1, "denominator": 2, "values": ["1/3"]}),
            ("tiles", {"rows": 2, "columns": 2, "counts": [5]}),
            ("sequence", {"start": 0, "stop": 5, "step": 2}),
            ("sequence", {"start": 0, "stop": 5, "step": 0}),
            ("bars", {"labels": ["A"], "values": [6], "maximum": 5}),
            ("tiles", {"rows": 2, "columns": 2, "counts": [2], "row_counts": [2, 0], "column_counts": [2, 0]}),
            ("box_plot", {"minimum": 0, "maximum": 6, "denominator": 1, "values": ["1", "3", "2", "4", "5"]}),
            ("plot", {"bounds": [-2, 2, -2, 2], "points": [[0, 0], [1, 1], [2, 2]],
                      "ordered": True, "closed": False, "curve": "quadratic"}),
        )
        for kind, fields in invalid:
            with self.subTest(kind=kind, fields=fields):
                with self.assertRaises(ValueError):
                    task(kind, **fields)


class CourseEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.profile, self.lesson = CourseProgress(), lesson()
        self.response = Response(entries=["3/4"])

    def test_guided_hints_and_retries_do_not_invent_first_attempt_independent_success(self):
        self.profile.record(self.lesson, "guided", True, self.response, now=100)
        self.assertEqual(self.profile.status(self.lesson), "Practicing")
        self.profile.record(self.lesson, "independent", True, self.response, assisted=True, now=101)
        self.assertEqual(self.profile.evidence(self.lesson, "independent").unaided_at, 0)
        self.profile.record(self.lesson, "independent", False, self.response, now=102)
        self.profile.record(self.lesson, "independent", True, self.response, now=103)
        evidence = self.profile.evidence(self.lesson, "independent")
        self.assertFalse(evidence.first_unaided)
        self.assertEqual((evidence.attempts, evidence.assisted_attempts, evidence.unaided_at), (3, 1, 103))

    def test_retention_requires_delay_after_independent_application_and_latest_support(self):
        self.profile.record(self.lesson, "independent", True, self.response, now=1000)
        self.profile.record(self.lesson, "retention", True, self.response, now=1010)
        self.assertFalse(self.profile.evidence(self.lesson, "retention").delayed_at)
        self.profile.record(self.lesson, "application", True, self.response, now=1020)
        self.assertFalse(self.profile.retention_due(self.lesson, 1020 + DAY - 1))
        self.profile.studied(self.lesson, 1020 + DAY - 2)
        self.assertFalse(self.profile.retention_due(self.lesson, 1020 + DAY))
        due = 1020 + 2 * DAY
        self.assertTrue(self.profile.retention_due(self.lesson, due))
        self.profile.record(self.lesson, "retention", True, self.response, now=due)
        self.assertEqual(self.profile.evidence(self.lesson, "retention").delayed_at, due)
        self.assertEqual(self.profile.status(self.lesson, due), "Delayed check passed")
        self.assertFalse(self.profile.retention_due(self.lesson, due + DAY - 1))

    def test_early_review_resets_delay_and_later_mistakes_are_visible(self):
        self.profile.record(self.lesson, "independent", True, self.response, now=1000)
        self.profile.record(self.lesson, "application", True, self.response, now=1010)
        self.profile.record(self.lesson, "retention", True, self.response, now=1000 + DAY - 1)
        self.assertFalse(self.profile.retention_due(self.lesson, 1010 + DAY))
        self.profile.record(self.lesson, "retention", False, self.response, now=1000 + DAY)
        self.assertEqual(self.profile.status(self.lesson), "More practice needed")

    def test_retention_requires_current_unaided_checks_not_only_past_successes(self):
        for stage, change in (("independent", "incorrect"), ("application", "assisted"),
                              ("independent", "pending_help")):
            with self.subTest(stage=stage, change=change):
                profile = CourseProgress()
                profile.record(self.lesson, "independent", True, self.response, now=1000)
                profile.record(self.lesson, "application", True, self.response, now=1001)
                if change == "pending_help":
                    profile.help_used(self.lesson, stage, now=1002)
                else:
                    profile.record(self.lesson, stage, change != "incorrect", self.response,
                                   assisted=change == "assisted", now=1002)
                profile = CourseProgress.from_data(profile.to_data())
                self.assertFalse(profile.retention_due(self.lesson, 1002 + 2 * DAY))
                profile.record(self.lesson, "retention", True, self.response, now=1003 + 2 * DAY)
                self.assertFalse(profile.evidence(self.lesson, "retention").delayed_at)
                profile.record(self.lesson, stage, True, self.response, now=1004 + 2 * DAY)
                if change == "pending_help":
                    profile.record(self.lesson, stage, True, self.response, now=1005 + 2 * DAY)
                latest = 1005 if change == "pending_help" else 1004
                self.assertFalse(profile.retention_due(self.lesson, latest + 3 * DAY - 1))
                self.assertTrue(profile.retention_due(self.lesson, latest + 3 * DAY))

    def test_content_changes_invalidate_only_affected_task_evidence(self):
        self.profile.record(self.lesson, "independent", True, self.response, now=1000)
        changed = replace(self.lesson, independent=replace(self.lesson.independent, answers=("1/2",)))
        self.assertIsNone(self.profile.evidence(changed, "independent"))
        self.assertEqual(self.profile.status(changed), "Practicing")

    def test_version_three_save_migrates_and_course_evidence_survives_atomic_restart(self):
        self.profile.record(self.lesson, "independent", True, self.response, now=1000)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save.json"
            legacy = new_save()
            legacy["schema_version"] = 3
            legacy.pop("course")
            path.write_text(json.dumps(legacy), encoding="utf-8")
            store = SaveStore(path)
            migrated = store.load()
            self.assertEqual(migrated["course"], {})
            migrated["course"] = self.profile.to_data()
            store.write(migrated)
            restored = CourseProgress.from_data(SaveStore(path).load()["course"])
            self.assertEqual(restored.to_data(), self.profile.to_data())

    def test_corrupt_course_evidence_is_not_silently_discarded(self):
        self.profile.record(self.lesson, "independent", True, self.response, now=1000)
        data = self.profile.to_data()
        data["lessons"][self.lesson.id]["independent"]["attempts"] = -1
        with self.assertRaises(ValueError):
            CourseProgress.from_data(data)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save.json"
            saved = new_save()
            saved["course"] = data
            path.write_text(json.dumps(saved), encoding="utf-8")
            with self.assertRaises(SaveError):
                SaveStore(path).load()

    def test_unsubmitted_hint_survives_restart_without_manufacturing_an_attempt(self):
        self.profile.help_used(self.lesson, "independent")
        restored = CourseProgress.from_data(self.profile.to_data())
        self.assertEqual(restored.evidence(self.lesson, "independent").attempts, 0)
        evidence = restored.record(self.lesson, "independent", True, self.response, now=1000)
        self.assertFalse(evidence.first_unaided)
        self.assertEqual((evidence.assisted_attempts, evidence.unaided_at), (1, 0))


class CourseWorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.environment = patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy", "SDL_AUDIODRIVER": "dummy"})
        cls.environment.start()
        cls.addClassCleanup(cls.environment.stop)
        import pygame
        pygame.init()
        cls.addClassCleanup(pygame.quit)
        cls.surface = pygame.Surface((1920, 1080))

    def setUp(self):
        import pygame
        from course_ui import CourseTool
        self.profile = CourseProgress()
        self.tool = CourseTool((lesson(),), self.profile, lambda size: pygame.font.Font(None, size), lambda: None, 3)

    def show(self, question):
        current = replace(lesson(), independent=question)
        self.tool.open(current, 4)
        self.tool.draw(self.surface)
        return current

    def test_equivalent_fraction_strip_is_built_with_keyboard(self):
        import pygame
        lessons = {item.id: item for item in load_course()}
        for key in ("3.NF.A.3b", "4.NF.A.1"):
            with self.subTest(lesson=key):
                current = lessons[key]
                self.tool.open(current, 4)
                question = self.tool.task
                self.assertEqual(question.kind, "tiles")
                self.tool.draw(self.surface)
                for row, parts in enumerate(question.strip_partitions):
                    if row:
                        self.tool.handle_key(pygame.K_DOWN)
                        for _ in range(question.columns):
                            self.tool.handle_key(pygame.K_LEFT)
                    filled_parts = question.row_counts[row] * parts // question.columns
                    for part in range(filled_parts):
                        self.tool.handle_key(pygame.K_RETURN)
                        if part + 1 < filled_parts:
                            self.tool.handle_key(pygame.K_RIGHT)
                self.tool.submit()
                self.assertTrue(self.tool.solved)
                self.assertTrue(self.profile.evidence(current, "independent").last_first_unaided)

    def test_fraction_location_chooses_partition_with_keyboard(self):
        import pygame
        current = next(item for item in load_course() if item.id == "3.NF.A.2b")
        self.tool.open(current, 4)
        question = self.tool.task
        assert question is not None
        self.assertEqual(self.tool.response.denominator, 1)
        for _ in range(question.denominator - 1):
            self.tool.handle_key(pygame.K_PLUS)
        for _ in range(question.values[0].numerator * question.denominator // question.values[0].denominator):
            self.tool.handle_key(pygame.K_RIGHT)
        self.tool.handle_key(pygame.K_RETURN)
        self.tool.draw(self.surface)
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertTrue(self.profile.evidence(current, "independent").last_first_unaided)

    def test_fraction_area_model_keyboard_and_square_whole(self):
        import pygame
        current = next(item for item in load_course() if item.id == "5.NF.B.4b")
        self.tool.open(current, 4)
        question = self.tool.task
        assert question is not None
        transform = self.tool.tile_transform(question)
        self.assertEqual(transform.bounds.width, transform.bounds.height)
        self.tool.draw(self.surface)
        correct = witness(question).cells
        for y in range(question.rows):
            if y:
                self.tool.handle_key(pygame.K_DOWN)
                for _ in range(question.columns - 1):
                    self.tool.handle_key(pygame.K_LEFT)
            for x in range(question.columns):
                color = correct.get((x, y), 0)
                if color:
                    while self.tool.color != color:
                        self.tool.handle_key(pygame.K_TAB)
                    self.tool.handle_key(pygame.K_RETURN)
                if x + 1 < question.columns:
                    self.tool.handle_key(pygame.K_RIGHT)
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertTrue(self.profile.evidence(current, "independent").last_first_unaided)

    def test_fraction_area_model_pointer_hits_rectangular_cells(self):
        current = next(item for item in load_course() if item.id == "5.NF.B.4b")
        self.tool.open(current, 4)
        question = self.tool.task
        assert question is not None
        grid = self.tool.tile_transform(question)
        for cell, color in witness(question).cells.items():
            self.tool.color = color
            self.tool.cancel_pointer()
            self.tool.paint(question, grid.cell_rect(cell).center)
        self.assertTrue(check(question, self.tool.response))

    def test_fraction_strip_pointer_paints_and_erases_whole_source_parts(self):
        current = next(item for item in load_course() if item.id == "4.NF.A.1")
        self.tool.open(current, 4)
        question = self.tool.task
        grid = self.tool.grid_representation(question).transform(self.tool._pixel_rect(self.tool.work_area()))
        group = question.columns // question.strip_partitions[0]
        self.tool.paint(question, grid.cell_rect((group - 1, 0)).center)
        self.assertEqual(self.tool.response.cells, {(x, 0): 1 for x in range(group)})
        self.tool.color = 0
        self.tool.paint(question, grid.cell_rect((0, 0)).center)
        self.assertEqual(self.tool.response.cells, {})

    def test_equivalent_fraction_explanation_accepts_keyboard_order(self):
        import pygame
        lessons = {item.id: item for item in load_course()}
        for key in ("3.NF.A.3b", "4.NF.A.1"):
            with self.subTest(lesson=key):
                current = lessons[key]
                self.tool.open(current, 5)
                self.assertEqual(self.tool.task.kind, "order")
                for index in (1, 0, 2, 3):
                    self.tool.handle_key(pygame.K_1 + self.tool.card_order.index(index))
                self.tool.submit()
                self.assertTrue(self.tool.solved)
                self.assertTrue(self.profile.evidence(current, "application").last_first_unaided)

    def test_equivalent_fraction_writing_accepts_keyboard_entry(self):
        lessons = {item.id: item for item in load_course()}
        for key in ("3.NF.A.3b", "4.NF.A.1"):
            with self.subTest(lesson=key):
                current = lessons[key]
                self.tool.open(current, 6)
                form = self.tool.assessment
                assert form is not None
                n, d, _ = form.parameters
                denominator = next(value for value in self.tool.task.answer_fraction_denominators
                                   if n * value % d == 0)
                self.tool.text_input(f"{n * denominator // d}/{denominator}")
                self.tool.submit()
                self.assertTrue(self.tool.solved)
                self.assertTrue(self.profile.evidence(current, "retention").last_first_unaided)

    def test_clock_face_draws_and_accepts_separate_time_fields(self):
        from course_ui import BLUE, INK
        question = next(item for item in load_course() if item.id == "1.MD.B.3").independent
        current = self.show(question)
        self.assertEqual(self.surface.get_at((380, 750))[:3], BLUE)
        self.assertEqual(self.surface.get_at((295, 648))[:3], INK)
        for index, value in enumerate(("8", "30")):
            self.tool.pointer_down(self.tool.entry_rect(index).center)
            self.tool.text_input(value)
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertTrue(self.profile.evidence(current, "independent").first_unaided)
        self.show(replace(question, clock=(12, 0), answers=("12", "0")))
        self.assertEqual(self.surface.get_at((380, 575))[:3], INK)
        self.assertEqual(self.surface.get_at((380, 495))[:3], BLUE)

    def test_ruler_model_draws_and_grades_all_three_lengths(self):
        from course_ui import BLUE, GOLD, INK
        question = next(item for item in load_course() if item.id == "2.MD.A.4").independent
        current = self.show(question)
        self.assertEqual(self.surface.get_at((300, 440))[:3], BLUE)
        self.assertEqual(self.surface.get_at((300, 490))[:3], GOLD)
        self.assertEqual(self.surface.get_at((160, 555))[:3], INK)
        for index, value in enumerate(("7", "4", "3")):
            self.tool.pointer_down(self.tool.entry_rect(index).center)
            self.tool.text_input(value)
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertTrue(self.profile.evidence(current, "independent").first_unaided)

    def test_model_feedback_marks_desktop_retry_as_assisted(self):
        question = next(item for item in load_course() if item.id == "2.MD.A.4").independent
        current = self.show(question)
        for index, value in enumerate(("7", "4", "4")):
            self.tool.pointer_down(self.tool.entry_rect(index).center)
            self.tool.text_input(value)
        self.tool.submit()
        self.assertFalse(self.tool.solved)
        self.assertIn("spaces between", self.tool.message)
        self.tool.clear_field()
        self.tool.text_input("3")
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertFalse(self.profile.evidence(current, "independent").first_unaided)

    def test_array_model_and_keypad_equation(self):
        from course_ui import BLUE
        question = next(item for item in load_course() if item.id == "2.OA.C.4").independent
        current = self.show(question)
        self.assertEqual(self.surface.get_at((378, 473))[:3], BLUE)
        for key in "2+2+2=6":
            self.tool.pointer_down(self.tool.buttons["key:" + key][0].center)
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertTrue(self.profile.evidence(current, "independent").first_unaided)

    def test_money_fields_accept_keypad_dollar_notation(self):
        question = next(item for item in load_course() if item.id == "2.MD.C.8").independent
        current = self.show(question)
        for index, value in enumerate(("0.50", "1.50")):
            self.tool.pointer_down(self.tool.entry_rect(index).center)
            for key in value:
                self.tool.pointer_down(self.tool.buttons["key:" + key][0].center)
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertTrue(self.profile.evidence(current, "independent").first_unaided)

    def test_constructed_entry_and_mouse_keypad_submit_real_evidence(self):
        current = self.show(task())
        for key in ("3", "/", "4"):
            self.tool.pointer_down(self.tool.buttons["key:" + key][0].center)
        self.tool.pointer_down(self.tool.buttons["check"][0].center)
        self.assertTrue(self.tool.solved)
        self.assertTrue(self.profile.evidence(current, "independent").first_unaided)

    def test_fractional_area_two_fields_and_assisted_retry(self):
        question = next(item for item in load_course() if item.id == "5.NF.B.4b").independent
        current = self.show(question)
        self.tool.pointer_down(self.tool.entry_rect(0).center)
        self.tool.text_input("90")
        self.tool.pointer_down(self.tool.entry_rect(1).center)
        self.tool.text_input("1")
        self.tool.submit()
        self.assertFalse(self.tool.solved)
        self.assertIn(question.hint, self.tool.message)
        self.assertIn("square units", self.tool.message)
        self.tool.clear_field()
        self.tool.text_input("2/5")
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertFalse(self.profile.evidence(current, "independent").first_unaided)

    def test_two_decomposition_fields_and_assisted_retry(self):
        question = next(item for item in load_course() if item.id == "K.OA.A.3").independent
        current = self.show(question)
        for index, value in enumerate(("0", "6", "6", "0")):
            self.tool.pointer_down(self.tool.entry_rect(index).center)
            self.tool.text_input(value)
        self.tool.submit()
        self.assertFalse(self.tool.solved)
        self.assertIn("same counts", self.tool.message)
        for index in (2, 3):
            self.tool.pointer_down(self.tool.entry_rect(index).center)
            self.tool.clear_field()
            self.tool.text_input("3")
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertFalse(self.profile.evidence(current, "independent").first_unaided)

    def test_kindergarten_mixed_category_counts_and_order(self):
        lesson = next(item for item in load_course() if item.id == "K.MD.B.3")
        current = self.show(lesson.independent)
        for index, value in enumerate(("3", "2", "2")):
            self.tool.pointer_down(self.tool.entry_rect(index).center)
            self.tool.text_input(value)
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertTrue(self.profile.evidence(current, "independent").first_unaided)
        current = self.show(lesson.application)
        for index in (2, 1, 0):
            row = self.tool.card_order.index(index)
            self.tool.pointer_down(self.tool.card_rect(row).center)
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertTrue(self.profile.evidence(current, "independent").first_unaided)

    def test_one_to_one_counting_in_desktop_workspace(self):
        from course_ui import BLUE
        question = next(item for item in load_course() if item.id == "K.CC.B.4a").independent
        current = self.show(question)
        for index in range(4):
            rect = self.tool.entry_rect(index)
            self.assertEqual(self.surface.get_at((rect.x + 14, rect.y - 35))[:3], BLUE)
        for index, value in enumerate(("1", "2", "2", "4")):
            self.tool.pointer_down(self.tool.entry_rect(index).center)
            self.tool.text_input(value)
        self.tool.submit()
        self.assertFalse(self.tool.solved)
        self.assertIn("do not skip or reuse", self.tool.message)
        self.tool.pointer_down(self.tool.entry_rect(2).center)
        self.tool.clear_field()
        self.tool.text_input("3")
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertFalse(self.profile.evidence(current, "independent").first_unaided)

    def test_grade_one_story_unknown_in_desktop_workspace(self):
        question = next(item for item in load_course() if item.id == "1.OA.A.1").independent
        current = self.show(question)
        self.tool.text_input("2")
        self.tool.submit()
        self.assertFalse(self.tool.solved)
        self.assertIn(question.hint, self.tool.message)
        self.tool.clear_field()
        self.tool.text_input("12")
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertFalse(self.profile.evidence(current, "independent").first_unaided)

    def test_number_line_within_100_draws_and_accepts_markers(self):
        question = next(item for item in load_course() if item.id == "2.MD.B.6").independent
        current = self.show(question)
        y = self.tool.work_area().centery
        for value in (72, 80):
            point = (self.tool.line_x(question, Fraction(value)), y)
            self.tool.pointer_down(point)
            self.tool.pointer_up(point)
        self.assertEqual(set(self.tool.response.positions), {Fraction(72), Fraction(80)})
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertTrue(self.profile.evidence(current, "independent").first_unaided)

    def test_counterexample_alternative_works_in_pygame_workspace(self):
        question = next(item for item in load_course() if item.id == "ENRICH.3").independent
        current = self.show(question)
        self.tool.text_input("12")
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertTrue(self.profile.evidence(current, "independent").first_unaided)

    def test_counting_collection_draws_dots_and_accepts_input(self):
        from course_ui import BLUE, WHITE
        question = next(item for item in load_course() if item.id == "K.CC.B.5").application
        current = self.show(question)
        columns, rows = len(question.collection[0]), len(question.collection)
        for y, row in enumerate(question.collection):
            for x, cell in enumerate(row):
                center = (round(140 + (x + .5) * 950 / columns),
                          round(430 + (y + .5) * 260 / rows))
                self.assertEqual(self.surface.get_at(center)[:3], BLUE if cell == "x" else WHITE)
        self.tool.pointer_down(self.tool.entry_rect(0).center)
        self.tool.text_input("5")
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertTrue(self.profile.evidence(current, "independent").first_unaided)

    def test_grid_plot_and_line_respond_to_dragged_positions(self):
        plotted = task("plot", bounds=[-3, 3, -3, 3], points=[[2, 1]], ordered=False, closed=False)
        self.show(plotted)
        self.tool.pointer_down(self.tool.graph_position(plotted, (0, 0)))
        self.tool.pointer_move(self.tool.graph_position(plotted, (2, 1)))
        self.tool.pointer_up(self.tool.graph_position(plotted, (2, 1)))
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        line = task("number_line", minimum=-2, maximum=2, denominator=4, values=["-3/4"])
        self.show(line)
        y = self.tool.work_area().centery
        self.tool.pointer_down((self.tool.line_x(line, Fraction(0)), y))
        self.tool.pointer_move((self.tool.line_x(line, Fraction(-3, 4)), y))
        self.tool.pointer_up((self.tool.line_x(line, Fraction(-3, 4)), y))
        self.tool.submit()
        self.assertTrue(self.tool.solved)

    def test_tile_painting_and_bars_check_actual_geometry(self):
        tiles = task("tiles", columns=3, rows=2, counts=[3])
        self.show(tiles)
        rect, size = self.tool.tile_rect(tiles)
        for x in range(3):
            point = (rect.x + x * size + size // 2, rect.y + size // 2)
            self.tool.pointer_down(point)
            self.tool.pointer_up(point)
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        bars = task("bars", labels=["A", "B"], values=[2, 4], maximum=6)
        self.show(bars)
        rect = self.tool.bar_rect()
        for index, value in enumerate((2, 4)):
            point = (rect.x + (index + .5) * rect.w / 2, rect.bottom - value / 6 * rect.h)
            self.tool.pointer_down(point)
            self.tool.pointer_up(point)
        self.tool.submit()
        self.assertTrue(self.tool.solved)

    def test_reasoning_order_follows_shuffled_cards_and_sequence_requires_all_terms(self):
        import pygame
        ordered = task("order", cards=["First", "Then", "Finally"], answer=[0, 1, 2])
        self.show(ordered)
        for index in ordered.answer:
            row = self.tool.card_order.index(index)
            self.tool.pointer_down(self.tool.card_rect(row).center)
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.show(task("sequence", start=5, stop=15, step=5))
        for value in ("5", "10"):
            self.tool.text_input(value)
            self.tool.handle_key(pygame.K_RETURN)
            self.assertFalse(self.tool.solved)
        self.tool.text_input("15")
        self.tool.handle_key(pygame.K_RETURN)
        self.assertTrue(self.tool.solved)

    def test_hint_and_reset_cannot_erase_assistance(self):
        current = self.show(task())
        self.tool.perform("hint")
        self.assertEqual(self.profile.activities[-1].kind, "hint_requested")
        self.tool.perform("reset")
        self.tool.text_input("0.75")
        self.tool.submit()
        self.assertFalse(self.profile.evidence(current, "independent").first_unaided)
        self.assertEqual(self.profile.evidence(current, "independent").assisted_attempts, 1)

    def test_incorrect_entry_feedback_identifies_field_and_marks_retry_assisted(self):
        question = task("entry", labels=["First", "Second"], answers=["3/4", "5"],
                        hint="Compare the quantities.")
        current = self.show(question)
        self.tool.response.entries = ["0.75", "4"]
        self.tool.submit()
        self.assertIn("Review: Second.", self.tool.message)
        self.assertEqual(self.profile.activities[-1].kind, "feedback_shown")
        self.assertNotIn("Review: First", self.tool.message)
        self.assertIn(question.hint, self.tool.message)
        self.tool.perform("reset")
        self.tool.response.entries = ["3/4", "5"]
        self.tool.submit()
        evidence = self.profile.evidence(current, "independent")
        self.assertEqual(evidence.assisted_attempts, 1)
        self.assertEqual(evidence.unaided_at, 0)

    def test_incorrect_sequence_feedback_marks_next_attempt_assisted(self):
        question = task("sequence", start=5, stop=10, step=5, hint="Add five.")
        current = self.show(question)
        self.tool.input = "4"
        self.tool.submit()
        self.assertIn("does not follow the counting rule", self.tool.message)
        self.assertIn(question.hint, self.tool.message)
        self.tool.input = "5"
        self.tool.submit()
        self.tool.input = "10"
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertEqual(self.profile.evidence(current, "independent").assisted_attempts, 1)

    def test_fresh_reset_restart_and_keyboard_controls_preserve_form_identity_and_help(self):
        import pygame
        current = next(item for item in load_course() if item.id == "3.OA.A.1")
        self.tool.open(current, 4)
        first = self.tool.assessment
        self.tool.perform("hint")
        self.tool.perform("reset")
        self.assertEqual(self.tool.assessment, first)
        self.tool.profile = self.profile = CourseProgress.from_data(self.profile.to_data())
        self.tool.open(current, 4)
        self.assertEqual(self.tool.assessment, first)
        self.tool.response = witness(self.tool.task)
        self.tool.submit()
        self.assertEqual(self.profile.evidence(current, "independent").fresh_unaided, 0)
        self.tool.handle_key(pygame.K_F7)
        fresh = self.tool.assessment
        self.assertNotEqual(first.mathematical_key, fresh.mathematical_key)
        self.tool.handle_key(pygame.K_F8)
        self.assertIsNone(self.tool.assessment)
        self.assertEqual(self.tool.task, current.independent)
        self.tool.handle_key(pygame.K_F8)
        self.assertEqual(self.tool.assessment, fresh)
        self.tool.response = witness(self.tool.task)
        self.tool.submit()
        self.assertEqual(self.profile.evidence(current, "independent").fresh_unaided, 1)
        self.tool.draw(self.surface)
        self.assertIn("new_problem", self.tool.buttons)
        self.assertIn("Fresh-form first responses", self.tool.evidence_text(current))

    def test_fresh_domain_exhaustion_offers_explicit_authored_access_without_fake_novelty(self):
        from curriculum.assessments import parameter_pool
        current = next(item for item in load_course() if item.id == "K.NBT.A.1")
        self.tool.open(current, 4)
        for _ in range(len(parameter_pool(current.id))):
            self.tool.perform("new_problem")
        self.assertTrue(self.tool.error)
        self.assertIn("No unseen forms", self.tool.message)
        with self.assertLogs(level="ERROR"):
            self.tool.set_stage(5)
        self.assertIsNone(self.tool.assessment)
        self.assertTrue(self.tool.error)
        self.assertIn("Showing fixed authored practice", self.tool.message)
        self.tool.response = witness(self.tool.task)
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.assertEqual(self.profile.evidence(current, "application").fresh_first_attempts, 0)

    def test_reviewed_fresh_workspaces_render_and_check_the_actual_generated_task(self):
        from curriculum.assessments import BINDINGS, PARAMETER_STAGES
        for current in load_course():
            if current.id not in BINDINGS:
                continue
            for index, stage in enumerate(PARAMETER_STAGES, 4):
                with self.subTest(lesson=current.id, stage=stage):
                    self.tool.open(current, index)
                    self.assertIsNotNone(self.tool.assessment)
                    self.tool.response = witness(self.tool.task)
                    self.tool.draw(self.surface)
                    self.tool.submit()
                    self.assertTrue(self.tool.solved)
                    self.assertEqual(self.profile.evidence(current, stage).fresh_first_attempts, 1)

    def test_all_authored_workspaces_render_and_check_actual_responses(self):
        for current in load_course():
            for index, stage in enumerate(TASK_STAGES, 3):
                with self.subTest(lesson=current.id, stage=stage):
                    self.tool.open(current, index)
                    if self.tool.assessment is not None:
                        self.tool.perform("toggle_authored")
                    self.tool.draw(self.surface)
                    self.tool.response = witness(current.task(stage))
                    self.tool.draw(self.surface)
                    self.tool.submit()
                    self.assertTrue(self.tool.solved)
                    self.tool.draw(self.surface)

    def test_point_plot_accepts_reverse_order_in_workspace(self):
        current = next(item for item in load_course() if item.id == "ALG.F.IF.7b")
        self.tool.open(current, 3)
        self.tool.response.points = list(reversed(self.tool.task.points))
        self.tool.draw(self.surface)
        self.tool.submit()
        self.assertTrue(self.tool.solved)

    def test_partitions_circles_and_repeated_dots_have_working_mouse_and_keyboard_input(self):
        import math
        import pygame
        self.show(task("number_line", minimum=0, maximum=1, denominator=4, values=["1/4"], partition=True))
        for _ in range(3):
            self.tool.handle_key(pygame.K_PLUS)
        self.tool.handle_key(pygame.K_RIGHT)
        self.tool.handle_key(pygame.K_RETURN)
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.show(task("tiles", columns=4, rows=1, counts=[1], dynamic_grid=True, layout="circle"))
        for _ in range(3):
            self.tool.handle_key(pygame.K_PLUS)
        center, radius = self.tool.circles(self.tool.board_task)[0]
        angle = -math.pi / 4
        point = (center[0] + math.cos(angle) * radius / 2, center[1] + math.sin(angle) * radius / 2)
        self.tool.pointer_down(point)
        self.tool.pointer_up(point)
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.show(task("dot_plot", minimum=0, maximum=6, denominator=1, values=["2", "2", "4"]))
        for value in (2, 2, 4):
            point = (self.tool.line_x(self.tool.task, Fraction(value)), self.tool.work_area().centery)
            self.tool.pointer_down(point)
            self.tool.pointer_up(point)
        self.tool.submit()
        self.assertTrue(self.tool.solved)
        self.show(task("box_plot", minimum=0, maximum=8, denominator=1, values=["1", "2", "4", "4", "7"]))
        for index, value in enumerate((1, 2, 4, 4, 7)):
            self.tool.pointer_down(self.tool.buttons[f"marker:{index}"][0].center)
            point = (self.tool.line_x(self.tool.task, Fraction(value)), self.tool.work_area().centery)
            self.tool.pointer_down(point)
            self.tool.pointer_up(point)
        self.tool.draw(self.surface)
        axis_x = self.tool.line_x(self.tool.task, Fraction(0))
        axis_y = self.tool.work_area().bottom - 70
        self.assertEqual(self.surface.get_at((axis_x, axis_y - 140))[:3], (255, 255, 255))
        self.assertEqual(self.surface.get_at((axis_x, axis_y))[:3], (46, 36, 88))
        self.tool.submit()
        self.assertTrue(self.tool.solved)

    def test_on_screen_keyboard_can_enter_every_authored_answer_character(self):
        self.show(task())
        available = set()
        for _ in range(3):
            self.tool.draw(self.surface)
            available.update(key[4:] for key in self.tool.buttons if key.startswith("key:") and len(key[4:]) == 1)
            self.tool.perform("key:letters")
        for current in load_course():
            for stage in TASK_STAGES:
                for answer in current.task(stage).answers:
                    self.assertTrue(set(answer.lower().replace(" ", "")) <= available, (current.id, stage, answer))

    def test_wrong_counting_term_is_preserved_in_recent_mistake_evidence(self):
        current = self.show(task("sequence", start=5, stop=15, step=5))
        self.tool.text_input("99")
        self.tool.submit()
        self.assertIn("attempted next term: 99", self.profile.evidence(current, "independent").last_mistake)
        self.assertEqual(self.tool.response.sequence, [])

    def test_all_advanced_routes_and_units_are_keyboard_accessible_without_locks(self):
        import pygame
        self.tool.lessons = load_course()
        self.tool.handle_key(pygame.K_RIGHT)
        self.assertEqual(self.tool.track, "enrichment")
        self.assertTrue(self.tool.available)
        self.tool.handle_key(pygame.K_RIGHT)
        for unit in ALGEBRA_I:
            self.assertEqual([current.id for current in self.tool.available], ["ALG." + key for key in unit.standards])
            self.tool.handle_key(pygame.K_END)
        self.tool.handle_key(pygame.K_RETURN)
        for index in range(1, 7):
            self.tool.handle_key(pygame.K_F6)
            self.assertEqual(self.tool.stage, index)
        self.assertEqual(self.profile.records, {})

    def test_evidence_view_does_not_create_attempts_or_erase_an_unsubmitted_response(self):
        import pygame
        current = self.show(task())
        self.tool.text_input("3/4")
        self.tool.handle_key(pygame.K_F4)
        self.assertTrue(self.tool.evidence_view)
        self.assertIsNone(self.tool.task)
        self.tool.draw(self.surface)
        self.assertEqual(self.profile.records, {})
        self.tool.handle_key(pygame.K_F4)
        self.assertEqual(self.tool.response.entries, ["3/4"])
        self.tool.submit()
        self.assertEqual(self.profile.evidence(current, "independent").attempts, 1)

    def test_counting_start_endpoint_and_bar_source_counts_are_actually_displayed(self):
        question = task("sequence", start=91, stop=100, step=1)
        with patch.object(self.tool, "label", wraps=self.tool.label) as rendered:
            self.show(question)
        self.assertTrue(any("Start: 91. End: 100. Step: 1." in call.args[1] for call in rendered.call_args_list))
        with patch.object(self.tool, "label", wraps=self.tool.label) as rendered:
            self.show(task("bars", labels=["Blue", "Gold"], values=[2, 4], maximum=5))
        self.assertTrue(any("Source counts: Blue: 2; Gold: 4" in call.args[1] for call in rendered.call_args_list))


if __name__ == "__main__":
    unittest.main()
