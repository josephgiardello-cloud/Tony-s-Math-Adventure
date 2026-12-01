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
from curriculum.course import COURSE_FILES, CourseLesson, Task, load_course
from curriculum.quality import Report, run_quality, validate_lessons, witness, witness_is_constructible


ROOT = Path(__file__).resolve().parent.parent


class QualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lessons = load_course()
        cls.lesson = cls.lessons[0]

    def report_for(self, task: Task) -> Report:
        return validate_lessons((replace(self.lesson, independent=task),))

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

    def test_course_parser_rejects_structurally_invalid_fixture(self) -> None:
        path = ROOT / "curriculum" / COURSE_FILES[0]
        rows = json.loads(path.read_text(encoding="utf-8"))
        rows[0]["standards"] = ["8.F.A.1"]
        with self.assertRaises(ValueError):
            CourseLesson.from_data(rows[0])


if __name__ == "__main__":
    unittest.main()
