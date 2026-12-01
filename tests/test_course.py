from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from course_progress import CourseProgress, DAY
from curriculum.course import CourseLesson, Response, TASK_STAGES, Task, check, curve_coefficients, load_course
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
    def test_numeric_entry_requires_every_field_and_accepts_exact_equivalents(self):
        question = task("entry", labels=["Fraction", "Integer"], answers=["3/4", "1200"])
        self.assertTrue(check(question, Response(entries=["0.75", "1,200"])))
        self.assertFalse(check(question, Response(entries=["3/4"])))
        self.assertFalse(check(question, Response(entries=["0.74", "1200"])))
        self.assertFalse(check(question, Response(entries=["0.75", "1200", "extra"])))

    def test_order_and_selection_check_the_complete_argument(self):
        ordered = task("order", cards=["Subtract 2", "Divide by 3", "Start with 3x+2=11"], answer=[2, 0, 1])
        selected = task("select", cards=["2 is even", "3 is even", "4 is even"], answer=[0, 2])
        self.assertTrue(check(ordered, Response(indices=[2, 0, 1])))
        self.assertFalse(check(ordered, Response(indices=[0, 1, 2])))
        self.assertTrue(check(selected, Response(indices=[2, 0])))
        self.assertFalse(check(selected, Response(indices=[0])))
        self.assertFalse(check(selected, Response(indices=[0, 2, 2])))

    def test_tiles_check_shape_constraints_and_each_color_not_just_total(self):
        question = task("tiles", columns=3, rows=2, counts=[2, 2],
                        row_counts=[2, 2], column_counts=[2, 2, 0])
        cells = {(0, 0): 1, (1, 0): 2, (0, 1): 1, (1, 1): 2}
        self.assertTrue(check(question, Response(cells=cells)))
        self.assertFalse(check(question, Response(cells={key: 1 for key in cells})))
        wrong_layout = {(0, 0): 1, (1, 0): 2, (2, 0): 1, (1, 1): 2}
        self.assertFalse(check(question, Response(cells=wrong_layout)))
        self.assertFalse(check(question, Response(cells=cells | {(8, 8): 1})))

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

    def test_constructed_entry_and_mouse_keypad_submit_real_evidence(self):
        current = self.show(task())
        for key in ("3", "/", "4"):
            self.tool.pointer_down(self.tool.buttons["key:" + key][0].center)
        self.tool.pointer_down(self.tool.buttons["check"][0].center)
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
        self.tool.perform("reset")
        self.tool.text_input("0.75")
        self.tool.submit()
        self.assertFalse(self.profile.evidence(current, "independent").first_unaided)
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
