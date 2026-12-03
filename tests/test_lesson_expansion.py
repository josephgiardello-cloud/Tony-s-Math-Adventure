import unittest

from curriculum.assessments import difficulty_level, parameter_pool
from curriculum.course import load_course
from curriculum.assessment_validation import validate_fraction_arithmetic
from curriculum.expansion import (GRADE_3_FRACTION_EXPANSIONS,
                                  GRADE_4_5_6_FRACTION_STANDARDS,
                                  validate_lesson_expansions)
from curriculum.quality import validate_generated
from curriculum.course import Task
from learning_graph import learning_graph


class LessonExpansionTests(unittest.TestCase):
    def test_grade_three_fraction_contract_covers_the_seven_lessons(self):
        lessons = load_course()
        errors = validate_lesson_expansions(lessons)
        self.assertEqual(errors, ())
        self.assertEqual(len(GRADE_3_FRACTION_EXPANSIONS), 7)

    def test_grade_three_equivalent_forms_have_three_difficulty_levels(self):
        lesson = next(item for item in load_course() if item.id == "3.NF.A.3b")
        family = "equivalent_grade3"
        pool = parameter_pool(lesson.id)
        levels = {difficulty_level(family, parameters) for parameters in pool}
        self.assertEqual(levels, {1, 2, 3})

    def test_fraction_location_forms_have_three_difficulty_levels(self):
        pool = parameter_pool("3.NF.A.2b")
        levels = {difficulty_level("fraction_location", parameters) for parameters in pool}
        self.assertEqual(levels, {1, 2, 3})

    def test_fraction_area_forms_have_three_difficulty_levels(self):
        pool = parameter_pool("5.NF.B.4b")
        levels = {difficulty_level("fraction_area", parameters) for parameters in pool}
        self.assertEqual(levels, {1, 2, 3})

    def test_generated_quality_reports_difficulty_distribution(self):
        lessons = load_course()
        lesson = next(item for item in lessons if item.id == "3.NF.A.3b")
        report = validate_generated((lesson,))
        self.assertFalse(report.has_errors)
        for level in (1, 2, 3):
            self.assertGreater(report.counts[f"difficulty_{level}_forms"], 0)

    def test_fraction_multiplication_prerequisites_are_registered(self):
        graph = learning_graph()
        self.assertIn("5.NF.B.4a", graph.objective_prerequisites)
        self.assertIn("5.NF.B.4b", graph.objective_prerequisites)
        self.assertIn("3.NF.A.1", graph.objective_prerequisites["5.NF.B.4a"])
        self.assertIn("5.NF.B.4a", graph.objective_prerequisites["5.NF.B.4b"])

    def test_required_grade_four_five_and_six_fraction_lessons_exist_with_stages(self):
        lessons = {lesson.id: lesson for lesson in load_course()}
        for lesson_id in GRADE_4_5_6_FRACTION_STANDARDS:
            with self.subTest(lesson=lesson_id):
                lesson = lessons[lesson_id]
                self.assertEqual(lesson.grade, int(lesson_id.split(".", 1)[0][-1]))
                self.assertTrue(lesson.standards)
                self.assertTrue(lesson.misconception.strip())
                for stage in ("guided", "independent", "application", "retention"):
                    task = lesson.task(stage)
                    self.assertTrue(task.prompt.strip())
                    self.assertTrue(task.hint.strip())
                    self.assertTrue(task.explanation.strip())
                prompts = tuple(lesson.task(stage).prompt for stage in
                                ("guided", "independent", "application", "retention"))
                self.assertEqual(len(set(prompts)), 4)

    def test_fraction_generators_are_unique_and_difficulty_graded(self):
        lessons = load_course()
        for lesson_id, family in (
            ("3.NF.A.2b", "fraction_location"),
            ("3.NF.A.3b", "equivalent_grade3"),
            ("4.NF.A.1", "equivalent"),
            ("5.NF.B.4b", "fraction_area"),
        ):
            lesson = next(item for item in lessons if item.id == lesson_id)
            pool = parameter_pool(lesson_id)
            keys = {difficulty_level(family, parameters) for parameters in pool}
            self.assertEqual(keys, {1, 2, 3})
            self.assertGreater(len({tuple(sorted(parameters)) for parameters in pool}), 1)
            report = validate_generated((lesson,))
            self.assertFalse(report.has_errors)

    def test_independent_fraction_arithmetic_oracle_is_derived_not_stored(self):
        add = Task.from_data({
            "kind": "entry", "prompt": "Add.", "hint": "Add like units.",
            "explanation": "The sum is 5/6.",
            "labels": ["sum"], "answers": ["5/6"],
        })
        wrong = Task.from_data({
            "kind": "entry", "prompt": "Add.", "hint": "Add like units.",
            "explanation": "The sum is stored incorrectly.",
            "labels": ["sum"], "answers": ["4/6"],
        })
        self.assertTrue(validate_fraction_arithmetic("fraction_add", (0, 1, 6, 4, 6), add))
        self.assertFalse(validate_fraction_arithmetic("fraction_add", (0, 1, 6, 4, 6), wrong))
        multiply = Task.from_data({
            "kind": "entry", "prompt": "Multiply.", "hint": "Repeat.",
            "explanation": "The product is 6/5.",
            "labels": ["product"], "answers": ["6/5"],
        })
        self.assertTrue(validate_fraction_arithmetic("fraction_times", (3, 5, 2), multiply))
        divide = Task.from_data({
            "kind": "entry", "prompt": "Divide.", "hint": "Multiply by reciprocal.",
            "explanation": "The quotient is 5/6.",
            "labels": ["quotient"], "answers": ["5/6"],
        })
        self.assertTrue(validate_fraction_arithmetic("fraction_divide", (2, 3, 4, 5), divide))



if __name__ == "__main__":
    unittest.main()
