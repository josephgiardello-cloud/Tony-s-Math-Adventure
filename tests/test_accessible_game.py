from dataclasses import replace
from fractions import Fraction
import http.client
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from accessibility import AccessibilitySettings
from accessible_math import describe_visual, fraction_input, math_markup
from classroom import LocalClassroom
from classroom_security import ClassroomSecurity
from course_progress import CourseProgress
from curriculum.assessments import BINDINGS
from curriculum.course import Response, TASK_STAGES
from curriculum.quality import witness
from diagnostics import ARRAY_LESSON, ARRAY_SIGNAL, ARRAY_SKILL
from learning import CATALOG, Selection
from learning_graph import learning_graph
from manipulatives import BaseTenSpec, FractionStrip, FractionStripSpec
import math_adventure as ma
from storage import SaveError, SaveStore, new_save, validate_save
from web_game import BrowserGame, BrowserServer
from web_views import plot_preview, render_page, response_controls, story


def fields_for(task, response):
    fields = {}
    if task.kind == "entry":
        fields.update((f"entry{i}",[v]) for i,v in enumerate(response.entries))
    elif task.kind == "select":
        if response.indices:
            fields["selected"]=[str(i) for i in response.indices]
    elif task.kind == "order":
        fields.update((f"rank{i}",[str(response.indices.index(i)+1 if i in response.indices else 0)]) for i in range(len(task.cards)))
    elif task.kind == "tiles":
        fields.update((f"cell{x}_{y}",[str(response.cells.get((x,y),0))]) for y in range(response.rows) for x in range(response.columns))
    elif task.kind == "plot":
        for i,(x,y) in enumerate(response.points):
            fields[f"x{i}"],fields[f"y{i}"]=[str(x)],[str(y)]
    elif task.kind in ("number_line","dot_plot","box_plot"):
        fields.update((f"position{i}",[str(v)]) for i,v in enumerate(response.positions))
        if task.solution_relation:
            fields["ray_direction"], fields["ray_endpoint"] = [response.entries[0]], [response.entries[1]]
    elif task.kind == "bars":
        fields.update((f"height{i}",[str(v)]) for i,v in enumerate(response.heights))
    elif task.kind == "sequence":
        fields["sequence"]=[",".join(str(n) for n in response.sequence)]
    return fields


class AccessibilityPreferencesTests(unittest.TestCase):
    def test_grade_eight_graph_descriptions_match_visuals(self):
        for name in ("Reflect Triangle", "Function Graph"):
            question = ma.generate_question(8, random.Random(5), name)
            description = describe_visual(question.visual)
            for label, x, y in question.visual[1]:
                self.assertIn(f"{label} at ({x}, {y})", description)
        question = ma.generate_question(8, random.Random(5), "Judge Line Fit")
        description = describe_visual(question.visual)
        for x, y in question.visual[1]:
            self.assertIn(f"({x}, {y})", description)
        self.assertIn("drawn trend line passes through", description)

    def test_grade_seven_unit_rate_point_has_a_matching_text_description(self):
        question = ma.generate_question(7, random.Random(4), "Unit Rate Point")
        _, _, rate = question.visual[1][1]
        self.assertIn(f"U at (1, {rate})", describe_visual(question.visual))
        self.assertEqual(question.answer, f"1 map earns {rate} gems")

    def test_histogram_and_box_plot_descriptions_match_marks(self):
        self.assertIn("at least 4 and less than 6: 3", describe_visual(("histogram", 2, 2, (1, 3, 0, 2))))
        self.assertIn("line inside box at 6", describe_visual(("boxplot", 1, 3, 6, 8, 10)))
        with self.assertRaises(ValueError):
            describe_visual(("histogram", 0, 0, (1, 2)))
        with self.assertRaises(ValueError):
            describe_visual(("boxplot", 1, 3, 2, 8, 10))
        description = describe_visual(("triangular_prism_net", 3, 4, 5, 2))
        self.assertIn("6, 8, and 10", description)
        self.assertIn("each labeled 6", description)

    def test_cube_layers_description_exposes_each_layer_without_a_total(self):
        description = describe_visual(("cube_layers", 2, 3, 2))
        self.assertEqual(description.count("row with 3 cubes"), 4)
        self.assertNotIn("12", description)
        with self.assertRaises(ValueError):
            describe_visual(("cube_layers", 0, 3, 2))

    def test_protractor_description_matches_the_visible_scale(self):
        self.assertIn("tick labeled 40 degrees", describe_visual(("protractor", 40)))
        self.assertIn("halfway between 40 and 50 degrees", describe_visual(("protractor", 45)))
        with self.assertRaises(ValueError):
            describe_visual(("protractor", 43))

    def test_schema_six_migration_preserves_progress_and_defaults_without_autoplay(self):
        legacy=dict(new_save(),schema_version=6,stars=12,worlds={"dino-valley":{"best":2,"chapters":1}})
        del legacy["accessibility"]
        migrated=validate_save(legacy)
        self.assertEqual(migrated["stars"],12)
        self.assertEqual(migrated["worlds"],legacy["worlds"])
        self.assertEqual(migrated["accessibility"],AccessibilitySettings().to_data())
        self.assertFalse(AccessibilitySettings.from_data(migrated["accessibility"]).narration_enabled)

    def test_rejects_malformed_nonfinite_and_out_of_bounds_preferences(self):
        for key,bad in (("text_scale",True),("text_scale",0.9),("text_scale",2.01),("speech_rate","1"),
                        ("speech_volume",float("nan")),("speech_rate",float("inf")),("reduce_motion",1)):
            with self.subTest(key=key,bad=bad), self.assertRaises(ValueError):
                AccessibilitySettings.from_data(dict(AccessibilitySettings().to_data(),**{key:bad}))
        with self.assertRaises(ValueError):
            validate_save(dict(new_save(),accessibility=None))

    def test_diagram_descriptions_cover_real_generators_without_using_solution_field(self):
        for spec in CATALOG.values():
            for seed in range(3):
                q=ma.generate_question(spec.grade,random.Random(seed),skill=spec.name)
                if q.visual:
                    self.assertTrue(describe_visual(q.visual))
                    self.assertEqual(describe_visual(q.visual),describe_visual(replace(q,answer="DO NOT REVEAL").visual))
        line=describe_visual(("numberline",0,1,4,Fraction(3,4),False))
        self.assertIn("3 intervals",line)
        self.assertNotIn("3/4",line)
        self.assertNotIn("45",describe_visual(("angle",45,"x")))
        trend=describe_visual(("scatter",[(0,1),(2,5)],(2,1)))
        self.assertIn("(0, 1)",trend)
        self.assertNotIn("y =",trend)
        self.assertIn("<mfrac>",math_markup("Use 3/4 of <script>"))
        self.assertNotIn("<script>",math_markup("Use 3/4 of <script>"))
        self.assertIn(" squared ",math_markup("x²"))
        self.assertEqual(fraction_input("-3/4"),Fraction(-3,4))
        with self.assertRaisesRegex(ValueError,"exponents"):
            fraction_input("1e999999999")


class BrowserLearningTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"save.json"
        self.game=BrowserGame(self.path)

    def action(self,command,**values):
        fields={k:[str(v)] for k,v in values.items()}
        fields["action"]=[command]
        if self.game.workspace:
            fields.setdefault("workspace",[self.game.workspace.token])
        return self.game.action(fields)

    def test_domain_event_grid_and_full_image_persist_and_grade_in_browser(self):
        for key in ("7.SP.C.8a", "8.G.A.4", "6.SP.B.4", "4.MD.A.1", "5.MD.A.1",
                    "6.RP.A.1", "6.RP.A.2", "6.RP.A.3a", "6.RP.A.3c", "7.RP.A.1",
                    "7.RP.A.2a", "7.RP.A.2d", "7.RP.A.3", "6.EE.B.8", "7.EE.B.4b",
                    "8.EE.A.2", "8.NS.A.2"):
            for stage in ("independent", "application", "retention"):
                ws = self.game.open_course(key, stage)
                form = ws.assessment
                assert form is not None
                html = response_controls(ws)
                if ws.task.cell_targets:
                    self.assertIn("In event", html)
                    self.assertIn('scope="row"', html)
                    self.assertIn('scope="col"', html)
                    self.assertNotIn("cell_targets", html)
                if ws.task.reference_points:
                    self.assertIn("Given figure", html)
                    self.assertIn("stroke-dasharray", html)
                self.game = BrowserGame(self.path)
                restored = self.game.open_course(key, stage)
                self.assertEqual(restored.assessment, form)
                target = witness(restored.task)
                if restored.task.kind == "plot":
                    for x, y in target.points:
                        self.game.action(dict(fields_for(restored.task, restored.response), action=["course_add"],
                                              new_x=[str(x)], new_y=[str(y)], workspace=[restored.token]))
                elif restored.task.kind in ("dot_plot", "number_line"):
                    for value in target.positions:
                        self.game.action(dict(fields_for(restored.task, restored.response), action=["course_add"],
                                              new_position=[str(value)], workspace=[restored.token]))
                self.game.action(dict(fields_for(restored.task, witness(restored.task)),
                                      action=["course_check"], workspace=[restored.token]))
                self.assertTrue(restored.solved)

    def test_domain_solution_reveal_stays_assisted_after_restart(self):
        ws = self.game.open_course("8.G.A.3", "independent")
        self.action("course_steps")
        self.assertTrue(ws.solution_steps)
        self.action("course_reset")
        self.game = BrowserGame(self.path)
        restored = self.game.open_course(ws.lesson.id, ws.stage)
        for x, y in witness(restored.task).points:
            self.game.action(dict(fields_for(restored.task, restored.response), action=["course_add"],
                                  new_x=[str(x)], new_y=[str(y)], workspace=[restored.token]))
        self.game.action(dict(fields_for(restored.task, witness(restored.task)),
                              action=["course_check"], workspace=[restored.token]))
        evidence = self.game.course.evidence(restored.lesson, restored.stage)
        assert evidence is not None
        self.assertTrue(evidence.last_correct and evidence.last_assisted)
        self.assertEqual(evidence.fresh_unaided, 0)

    def test_solution_ray_flags_preview_validation_and_revealed_help_persist(self):
        ws = self.game.open_course("7.EE.B.4b", "independent")
        self.assertEqual(ws.response.entries, ["", ""])
        expected = witness(ws.task)
        self.action("course_add", new_position=str(expected.positions[0]))
        self.assertNotIn('class="ray-endpoint ', response_controls(ws))
        self.game.action(dict(fields_for(ws.task, expected), action=["course_add"],
                              new_position=[str(expected.positions[0])], workspace=[ws.token]))
        for direction in ("left", "right"):
            for endpoint in ("open", "closed"):
                self.action("course_preview", position0=str(expected.positions[0]),
                            ray_direction=direction, ray_endpoint=endpoint)
                html = response_controls(ws)
                self.assertIn('solution-ray', html)
                self.assertIn(f'ray-endpoint {endpoint}', html)
                self.assertIn(f"Your ray: {direction}, {endpoint}", html)
        with self.assertRaisesRegex(ValueError, "valid ray"):
            self.action("course_preview", position0=str(expected.positions[0]), ray_direction="both", ray_endpoint="open")
        self.action("course_steps", **{"position0": str(expected.positions[0]),
                                      "ray_direction": "", "ray_endpoint": ""})
        self.assertTrue(ws.solution_steps)
        self.game = BrowserGame(self.path)
        restored = self.game.open_course(ws.lesson.id, ws.stage)
        self.assertEqual(restored.response.entries, ["", ""])
        self.game.action(dict(fields_for(restored.task, expected), action=["course_add"],
                              new_position=[str(expected.positions[0])], workspace=[restored.token]))
        self.game.action(dict(fields_for(restored.task, expected), action=["course_check"],
                              workspace=[restored.token]))
        evidence = self.game.course.evidence(restored.lesson, restored.stage)
        self.assertTrue(restored.solved and evidence.last_assisted)
        self.assertEqual(evidence.fresh_unaided, 0)

    def test_verified_solution_steps_require_explicit_help_and_survive_reset_as_assistance(self):
        ws = self.game.open_course("5.NF.A.1", "independent")
        html = render_page(self.game, "/lesson", {"id": [ws.lesson.id], "stage": [ws.stage]})
        self.assertNotIn('<h3 id="solution-steps">', html)
        self.assertIn('value="course_steps" formnovalidate', html)
        self.assertFalse(self.game.course.forms[ws.assessment.id].pending_help)
        self.action("course_steps", entry0="")
        self.assertTrue(ws.solution_steps)
        self.assertFalse(ws.solved)
        state = self.game.course.forms[ws.assessment.id]
        self.assertTrue(state.pending_help)
        self.assertEqual(state.attempts, 0)
        html = render_page(self.game, "/lesson", {"id": [ws.lesson.id], "stage": [ws.stage]})
        self.assertIn('<h3 id="solution-steps">Verified solution steps</h3>', html)
        self.assertIn("Combine the numerators", html)
        self.assertEqual(self.game.course.activities[-1].kind, "support_used")
        self.action("course_reset")
        self.assertFalse(ws.solution_steps)
        self.assertTrue(state.pending_help)
        self.game = BrowserGame(self.path)
        restored = self.game.open_course(ws.lesson.id, ws.stage)
        self.assertEqual(restored.assessment.id, ws.assessment.id)
        self.assertFalse(restored.solution_steps)
        self.assertTrue(self.game.course.forms[restored.assessment.id].pending_help)
        self.game.action(dict(fields_for(restored.task, witness(restored.task)),
                              action=["course_check"], workspace=[restored.token]))
        evidence = self.game.course.evidence(restored.lesson, restored.stage)
        self.assertEqual(evidence.fresh_first_attempts, 1)
        self.assertEqual(evidence.fresh_unaided, 0)

    def test_uncertified_browser_form_does_not_offer_or_invent_verified_steps(self):
        ws = self.game.open_course("K.CC.A.2", "independent")
        html = render_page(self.game, "/lesson", {"id": [ws.lesson.id], "stage": [ws.stage]})
        self.assertNotIn('value="course_steps"', html)
        with self.assertRaisesRegex(ValueError, "no verified solution"):
            self.action("course_steps")
        self.assertFalse(ws.solution_steps)
        self.assertFalse(self.game.course.forms[ws.assessment.id].pending_help)

    def test_grade_six_story_activities_render_and_persist(self):
        names = ("Unit Prices", "Find Percent Whole", "Reflect Coordinates", "Temperature Order",
                 "Expression Parts", "Test Equivalence", "Test Solution Sets", "Write Variable Expressions",
                 "Distribution Shape", "Read Histogram", "Read Box Plot", "Mean Absolute Deviation",
                 "Observation Counts", "Measured Attributes", "Choose Data Summary", "Triangular Prism Net")
        for name in names:
            with self.subTest(name=name):
                key = ma.skill_key(6, name)
                self.game.story = ma.MathSession(
                    grade=6, seed=3, learner=self.game.learner,
                    selector=lambda grade, rng, now, recent: Selection(CATALOG[key], "Practice"))
                session = self.game.story
                page = story(self.game)
                self.assertIn(math_markup(session.question.prompt), page)
                if session.question.visual:
                    self.assertIn(math_markup(describe_visual(session.question.visual)), page)
                    self.assertTrue(self.game.diagram().startswith(b"\x89PNG"))
                self.action("story_answer", question=session.question_id, answer=session.question.answer)
                progress = BrowserGame(self.path).learner.progress(key)
                self.assertEqual(progress.questions, 1)
                self.assertEqual(progress.recent[0].structure, session.question.structure)

    def test_grade_five_story_activities_render_and_persist(self):
        names = ("Decimal Place Shifts", "Decimal Expanded Form", "Fraction Word Problems", "Fraction Multiply Stories", "Unit Cubes",
                 "Count Unit Cubes", "Coordinate Stories", "Classify Shape Groups",
                 "Decimal Operations", "Add Unlike Fractions", "Volume Prism Formula")
        for name in names:
            with self.subTest(name=name):
                key = ma.skill_key(5, name)
                self.game.story = ma.MathSession(
                    grade=5, seed=3, learner=self.game.learner,
                    selector=lambda grade, rng, now, recent: Selection(CATALOG[key], "Practice"))
                session = self.game.story
                page = story(self.game)
                self.assertIn(math_markup(session.question.prompt), page)
                if session.question.visual:
                    self.assertIn(math_markup(describe_visual(session.question.visual)), page)
                    self.assertTrue(self.game.diagram().startswith(b"\x89PNG"))
                self.action("story_answer", question=session.question_id, answer=session.question.answer)
                progress = BrowserGame(self.path).learner.progress(key)
                self.assertEqual(progress.questions, 1)
                self.assertEqual(progress.recent[0].structure, session.question.structure)

    def test_grade_four_story_activities_render_and_persist(self):
        names = ("Comparison Equations", "Tenfold Place Value", "Tenths and Hundredths",
                 "Measurement Word Problems", "Read a Protractor", "Lines and Rays",
                 "Classify Triangles", "Lines Angles Symmetry")
        for name in names:
            with self.subTest(name=name):
                key = ma.skill_key(4, name)
                self.game.story = ma.MathSession(
                    grade=4, seed=3, learner=self.game.learner,
                    selector=lambda grade, rng, now, recent: Selection(CATALOG[key], "Practice"))
                session = self.game.story
                page = story(self.game)
                self.assertIn(math_markup(session.question.prompt), page)
                self.assertIn(CATALOG[key].label, page)
                if session.question.visual:
                    self.assertIn(math_markup(describe_visual(session.question.visual)), page)
                    self.assertTrue(self.game.diagram().startswith(b"\x89PNG"))
                self.action("story_answer", question=session.question_id, answer=session.question.answer)
                progress = BrowserGame(self.path).learner.progress(key)
                self.assertEqual(progress.questions, 1)
                self.assertEqual(progress.recent[0].structure, session.question.structure)

    def test_browser_settings_preserve_desktop_voice_choice(self):
        self.game.saved["accessibility"]["desktop_online_voice"] = True
        self.game.settings = replace(self.game.settings, desktop_online_voice=True)
        self.action("settings", text_scale=1, high_contrast="", reduce_motion="", simple_layout="",
                    readable_font="", captions_enabled="on", narration_enabled="", speech_volume=1, speech_rate=1)
        restored = BrowserGame(self.path)
        self.assertTrue(restored.settings.desktop_online_voice)
        self.assertFalse(restored.settings.narration_enabled)

    def test_fraction_number_line_fresh_form_survives_restart(self):
        lesson = self.game.lessons["3.NF.A.2b"]
        workspace = self.game.open_course(lesson.id, "independent")
        form = workspace.assessment
        assert form is not None
        self.assertIn("number line", render_page(self.game, "/lesson",
                                                 {"id": [lesson.id], "stage": ["independent"]}))
        self.game = BrowserGame(self.path)
        workspace = self.game.open_course(lesson.id, "independent")
        self.assertEqual(workspace.assessment, form)
        options = [d for d in workspace.task.partition_choices
                   if (workspace.task.values[0] * d).denominator == 1]
        self.action("course_partition", parts=options[-1])
        self.action("course_add", new_position=str(workspace.task.values[0]))
        self.game.action(dict(fields_for(workspace.task, witness(workspace.task)),
                              action=["course_check"], workspace=[workspace.token]))
        restored = BrowserGame(self.path)
        record = restored.course.evidence(lesson, "independent")
        assert record is not None
        self.assertTrue(record.last_correct and record.last_first_unaided)
        next_form = restored.open_course(lesson.id, "application").assessment
        assert next_form is not None
        self.assertNotEqual(form.mathematical_key, next_form.mathematical_key)

    def test_fraction_location_wrong_attempt_remains_assisted(self):
        lesson = self.game.lessons["3.NF.A.2b"]
        ws = self.game.open_course(lesson.id, "independent")
        self.action("course_partition", parts=ws.task.denominator)
        self.action("course_add", new_position="0")
        self.game.action(dict(fields_for(ws.task, ws.response), action=["course_check"], workspace=[ws.token]))
        self.assertFalse(ws.solved)
        self.game = BrowserGame(self.path)
        ws = self.game.open_course(lesson.id, "independent")
        self.action("course_partition", parts=ws.task.denominator)
        self.action("course_add", new_position=str(ws.task.values[0]))
        self.game.action(dict(fields_for(ws.task, ws.response), action=["course_check"], workspace=[ws.token]))
        record = BrowserGame(self.path).course.evidence(lesson, "independent")
        assert record is not None
        self.assertTrue(record.last_correct and record.last_assisted)
        self.assertEqual(record.fresh_unaided, 0)

    def test_fraction_location_hint_survives_restart(self):
        lesson = self.game.lessons["3.NF.A.2b"]
        ws = self.game.open_course(lesson.id, "independent")
        self.action("course_hint")
        self.game = BrowserGame(self.path)
        ws = self.game.open_course(lesson.id, "independent")
        self.action("course_partition", parts=ws.task.denominator)
        self.action("course_add", new_position=str(ws.task.values[0]))
        self.game.action(dict(fields_for(ws.task, ws.response), action=["course_check"], workspace=[ws.token]))
        record = BrowserGame(self.path).course.evidence(lesson, "independent")
        assert record is not None
        self.assertTrue(record.last_correct and record.last_assisted)
        self.assertEqual(record.fresh_unaided, 0)

    def test_equivalent_fraction_strip_is_accessible_and_persists(self):
        lesson = self.game.lessons["4.NF.A.1"]
        ws = self.game.open_course(lesson.id, "independent")
        form = ws.assessment
        assert form is not None
        self.assertEqual(ws.task.kind, "tiles")
        controls = response_controls(ws)
        self.assertIn("Fraction strip construction", controls)
        self.assertIn("Strip A, part 1", controls)
        self.assertIn("Strip B, part 1", controls)
        self.game = BrowserGame(self.path)
        ws = self.game.open_course(lesson.id, "independent")
        self.assertEqual(ws.assessment, form)
        self.game.action(dict(fields_for(ws.task, witness(ws.task)),
                              action=["course_check"], workspace=[ws.token]))
        restored = BrowserGame(self.path)
        record = restored.course.evidence(lesson, "independent")
        assert record is not None
        self.assertTrue(record.last_correct and record.last_first_unaided)

    def test_grade_three_equivalent_strip_hint_remains_assisted_after_restart(self):
        lesson = self.game.lessons["3.NF.A.3b"]
        ws = self.game.open_course(lesson.id, "independent")
        form = ws.assessment
        assert form is not None
        self.assertEqual(ws.task.kind, "tiles")
        self.assertIn("Strip A, part 1", response_controls(ws))
        self.game.action(dict(fields_for(ws.task, ws.response),
                              action=["course_hint"], workspace=[ws.token]))
        self.game = BrowserGame(self.path)
        ws = self.game.open_course(lesson.id, "independent")
        self.assertEqual(ws.assessment, form)
        self.game.action(dict(fields_for(ws.task, witness(ws.task)),
                              action=["course_check"], workspace=[ws.token]))
        record = BrowserGame(self.path).course.evidence(lesson, "independent")
        assert record is not None
        self.assertTrue(record.last_correct and record.last_assisted)
        self.assertEqual(record.fresh_unaided, 0)

    def test_fraction_strip_browser_groups_parts_and_does_not_grade_preview(self):
        lesson = self.game.lessons["4.NF.A.1"]
        ws = self.game.open_course(lesson.id, "independent")
        task = ws.task
        width = task.columns // task.strip_partitions[0]
        self.game.action({"cell0_0": ["1"], "action": ["course_preview"], "workspace": [ws.token]})
        self.assertEqual(ws.response.cells, {(x, 0): 1 for x in range(width)})
        self.assertIn('class="sector pattern1"', response_controls(ws))
        self.assertIsNone(self.game.course.evidence(lesson, "independent"))
        self.game.action(dict(fields_for(task, ws.response), action=["course_check"], workspace=[ws.token]))
        self.assertFalse(ws.solved)
        self.game.action(dict(fields_for(task, witness(task)), action=["course_check"], workspace=[ws.token]))
        record = BrowserGame(self.path).course.evidence(lesson, "independent")
        assert record is not None
        self.assertTrue(record.last_correct)
        self.assertFalse(record.last_first_unaided)

    def test_fraction_explanations_accept_either_premise_order_in_browser(self):
        for key in ("3.NF.A.3b", "4.NF.A.1"):
            with self.subTest(lesson=key):
                ws = self.game.open_course(key, "application")
                self.assertEqual(ws.task.kind, "order")
                self.assertIn("Order position for card", response_controls(ws))
                self.action("course_check", rank0=2, rank1=1, rank2=3, rank3=4)
                self.assertTrue(ws.solved)
                lesson = ws.lesson
                record = BrowserGame(self.path).course.evidence(lesson, "application")
                assert record is not None
                self.assertTrue(record.last_correct and record.last_first_unaided)

    def test_fraction_writing_accepts_alternative_denominators_in_browser(self):
        for key in ("3.NF.A.3b", "4.NF.A.1"):
            with self.subTest(lesson=key):
                ws = self.game.open_course(key, "retention")
                form = ws.assessment
                assert form is not None
                n, d, target = form.parameters
                candidates = [value for value in ws.task.answer_fraction_denominators if n * value % d == 0]
                denominator = next((value for value in candidates if value != target), target)
                self.assertIn("Equivalent fraction", response_controls(ws))
                self.action("course_check", entry0=f"{n * denominator // d}/{denominator}")
                self.assertTrue(ws.solved)
                record = BrowserGame(self.path).course.evidence(ws.lesson, "retention")
                assert record is not None
                self.assertTrue(record.last_correct and record.last_first_unaided)

    def test_foundational_recommendation_continues_pages_after_restart(self):
        lesson = self.game.lessons["2.NBT.B.7"]
        now = time.time() - 10
        for key in learning_graph().objective_prerequisites[lesson.id]:
            prerequisite = self.game.lessons[key]
            for stage in ("independent", "application"):
                self.game.course.record(prerequisite, stage, True, witness(prerequisite.task(stage)), now=now)
        self.game.open_course(lesson.id, "discover")
        for expected in ("teaching", "worked", "guided"):
            self.game = BrowserGame(self.path)
            self.action("recommend", grade=2)
            workspace = self.game.workspace
            assert workspace is not None
            self.assertEqual((workspace.lesson.id, workspace.stage), (lesson.id, expected))
        guided = self.game.workspace
        assert guided is not None
        self.game.action(dict(fields_for(guided.task, witness(guided.task)),
                              action=["course_check"], workspace=[guided.token]))
        self.game = BrowserGame(self.path)
        self.action("recommend", grade=2)
        independent = self.game.workspace
        assert independent is not None
        self.assertEqual((independent.lesson.id, independent.stage), (lesson.id, "independent"))
        assert independent.assessment is not None
        independent_key = independent.assessment.mathematical_key
        independent_operation = independent.assessment.parameters[0]
        self.game.action(dict(fields_for(independent.task, witness(independent.task)),
                              action=["course_check"], workspace=[independent.token]))
        self.game = BrowserGame(self.path)
        self.action("recommend", grade=2)
        application = self.game.workspace
        assert application is not None
        self.assertEqual((application.lesson.id, application.stage), (lesson.id, "application"))
        assert application.assessment is not None
        self.assertNotEqual(application.assessment.mathematical_key, independent_key)
        self.assertEqual(application.assessment.parameters[0], 1 - independent_operation)
        self.game.action(dict(fields_for(application.task, witness(application.task)),
                              action=["course_check"], workspace=[application.token]))
        restored = BrowserGame(self.path)
        independent_evidence = restored.course.evidence(lesson, "independent")
        application_evidence = restored.course.evidence(lesson, "application")
        assert independent_evidence is not None and application_evidence is not None
        self.assertTrue(independent_evidence.last_correct)
        self.assertTrue(application_evidence.last_correct)

    def test_story_progress_uses_the_selected_route_length(self):
        for location, length in ((None, 6), ("0:1", 10)):
            self.game.story = ma.MathSession(grade=0, seed=2, location_id=location)
            self.assertIn(f"Chapter progress: 0 of {length}.", story(self.game))

    def test_grade_one_revised_story_skills_render_and_save_answers(self):
        names = ("Add Within 100", "Subtract Tens", "Order by Length", "Read Picture Data", "Halves and Fourths")
        for name in names:
            with self.subTest(skill=name):
                key = ma.skill_key(1, name)
                self.game.story = ma.MathSession(
                    grade=1, seed=3, learner=self.game.learner,
                    selector=lambda grade, rng, now, recent: Selection(CATALOG[key], "Practice"))
                session = self.game.story
                page = story(self.game)
                self.assertIn(math_markup(session.question.prompt), page)
                if session.question.visual:
                    self.assertIn(describe_visual(session.question.visual), page)
                self.action("story_answer", question=session.question_id, answer=session.question.answer)
                progress = BrowserGame(self.path).learner.progress(key)
                self.assertEqual(progress.questions, 1)

    def test_grade_two_new_story_skills_render_and_save_answers(self):
        for name in ("Compare Unit Sizes", "Add and Subtract to 1000"):
            with self.subTest(skill=name):
                key = ma.skill_key(2, name)
                self.game.story = ma.MathSession(
                    grade=2, seed=3, learner=self.game.learner,
                    selector=lambda grade, rng, now, recent: Selection(CATALOG[key], "Practice"))
                session = self.game.story
                page = story(self.game)
                self.assertIn(math_markup(session.question.prompt), page)
                if session.question.visual:
                    self.assertIn(describe_visual(session.question.visual), page)
                self.action("story_answer", question=session.question_id, answer=session.question.answer)
                progress = BrowserGame(self.path).learner.progress(key)
                self.assertEqual(progress.questions, 1)
                self.assertEqual(progress.recent[0].structure, session.question.structure)

    def test_grade_three_split_story_skills_render_and_save_answers(self):
        for name in ("Time Volume Mass", "Volume and Mass", "Graphs and Line Plots",
                     "Fractional Line Plots", "Unit Squares", "Count Square Units",
                     "Equal Groups Problems", "Division and Factors"):
            with self.subTest(skill=name):
                key = ma.skill_key(3, name)
                self.game.story = ma.MathSession(
                    grade=3, seed=3, learner=self.game.learner,
                    selector=lambda grade, rng, now, recent: Selection(CATALOG[key], "Practice"))
                session = self.game.story
                page = story(self.game)
                self.assertIn(math_markup(session.question.prompt), page)
                self.assertIn(CATALOG[key].label, page)
                if session.question.visual:
                    self.assertIn(math_markup(describe_visual(session.question.visual)), page)
                self.action("story_answer", question=session.question_id, answer=session.question.answer)
                self.assertEqual(BrowserGame(self.path).learner.progress(key).questions, 1)

    def test_two_step_story_answer_is_saved_as_story_evidence(self):
        key = "2:Two-Step Word Problems"
        self.game.story = ma.MathSession(
            grade=2, seed=7, learner=self.game.learner,
            selector=lambda grade, rng, now, recent: Selection(CATALOG[key], "Two-step practice"))
        session = self.game.story
        self.assertIn(math_markup(session.question.prompt), story(self.game))
        self.action("story_answer", question=session.question_id, answer=session.question.answer)
        restored = BrowserGame(self.path)
        progress = restored.learner.progress(key)
        self.assertEqual((session.story_progress, progress.questions), (1, 1))
        self.assertEqual(progress.recent[0].mathematical_key, session.question.mathematical_key)

    def test_missed_fact_followup_is_labeled_and_saved_as_assisted(self):
        key = "2:Add and Subtract 20"
        self.game.story = ma.MathSession(
            grade=2, seed=3, learner=self.game.learner,
            selector=lambda grade, rng, now, recent: Selection(CATALOG[key], "Practice"))
        session = self.game.story
        missed = session.question.mathematical_key
        wrong = next(choice for choice in session.question.choices
                     if not ma.answers_match(choice, session.question.answer))
        self.action("story_answer", question=session.question_id, answer=wrong)
        self.action("story_answer", question=session.question_id, answer=session.question.answer)
        self.action("story_next", question=session.question_id)
        self.assertIn("Assisted repeat: missed fact", story(self.game))
        self.assertEqual(session.question.mathematical_key, missed)
        self.action("story_answer", question=session.question_id, answer=session.question.answer)
        progress = BrowserGame(self.path).learner.progress(key)
        self.assertEqual((progress.questions, progress.independent_correct), (2, 0))
        self.assertTrue(progress.recent[-1].assisted)

    def test_parity_story_picture_and_answer_are_accessible_and_saved(self):
        key = "2:Odd and Even"
        self.game.story = ma.MathSession(
            grade=2, seed=3, learner=self.game.learner,
            selector=lambda grade, rng, now, recent: Selection(CATALOG[key], "Pairing practice"))
        session = self.game.story
        question = session.question
        page = story(self.game)
        self.assertIn(describe_visual(question.visual), page)
        self.assertIn(math_markup(question.prompt), page)
        self.action("story_answer", question=session.question_id, answer=question.answer)
        restored = BrowserGame(self.path)
        self.assertEqual(restored.learner.progress(key).questions, 1)

    def test_station_mission_uses_route_and_keeps_cargo_after_a_miss(self):
        self.action("story_start", grade=2, mission_route="library")
        session = self.game.story
        self.assertIn("library first", story(self.game))
        self.assertNotIn("Try a different problem", story(self.game))
        self.assertEqual(session.mission.cargo, 28)
        with self.assertRaisesRegex(ValueError, "current load"):
            self.action("story_skip", question=session.question_id)
        wrong = next(choice for choice in session.question.choices
                     if not ma.answers_match(choice, session.question.answer))
        self.action("story_answer", question=session.question_id, answer=wrong)
        self.assertEqual(session.mission.cargo, 28)
        self.action("story_answer", question=session.question_id, answer=session.question.answer)
        self.assertIn("44 packages", story(self.game))
        self.action("story_next", question=session.question_id)
        self.assertIn("Deliver 18 to the library", story(self.game))
        restored = BrowserGame(self.path)
        self.assertEqual(restored.learner.progress("2:One-Step Word Problems").questions, 1)
        for index in range(1, 6):
            self.action("story_answer", question=session.question_id, answer=session.question.answer)
            if index < 5:
                self.action("story_next", question=session.question_id)
        self.assertTrue(session.chapter_complete)
        self.assertNotIn(session.world["id"], self.game.saved["worlds"])
        self.assertGreater(self.game.saved["stars"], 0)

    def test_station_load_choice_is_validated_and_resume_uses_saved_branch(self):
        self.action("story_start", grade=2, mission_route="library", mission_load=12)
        library = self.game.saved["station_missions"]["library"]
        self.action("story_start", grade=2, mission_route="bakery", mission_load=12)
        session = self.game.story
        self.assertIn("loads 12 more", session.question.prompt)
        for invalid in ("13", "true", "", "99"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.action("story_start", grade=2, mission_route="bakery", mission_load=invalid)
            self.assertEqual(self.game.saved["station_missions"]["bakery"]["question_id"], session.question_id)
        self.action("story_answer", question=session.question_id, answer=session.question.answer)
        stars = self.game.saved["stars"]
        self.game = BrowserGame(self.path)
        self.action("station_resume", mission_route="bakery", mission_load=16)
        self.assertEqual((self.game.story.mission.initial_load, self.game.story.mission.cargo), (12, 40))
        self.assertEqual(self.game.saved["stars"], stars)
        self.assertEqual(self.game.saved["station_missions"]["library"], library)
        self.action("story_start", grade=2, mission_route="bakery", mission_load=16)
        self.assertEqual(self.game.saved["station_missions"]["bakery"]["initial_load"], 16)
        self.assertEqual(self.game.saved["station_missions"]["library"], library)

    def test_station_revealed_step_remains_assisted_after_restart(self):
        self.action("story_start", grade=2, mission_route="bakery")
        session = self.game.story
        wrong = [choice for choice in session.question.choices
                 if not ma.answers_match(choice, session.question.answer)]
        for answer in wrong[:2]:
            self.action("story_answer", question=session.question_id, answer=answer)
        self.action("story_next", question=session.question_id)
        self.assertIn("counts as assisted practice", story(self.game))
        self.assertEqual(session.mission.cargo, 28)
        self.game = BrowserGame(self.path)
        self.action("story_start", grade=2, mission_route="bakery")
        self.assertTrue(self.game.story.assisted)
        self.assertIn("counts as assisted practice", story(self.game))
        self.assertIn("earns one star, not first-try credit", story(self.game))
        session = self.game.story
        self.action("story_answer", question=session.question_id, answer=session.question.answer)
        self.assertEqual((session.last_stars, session.chapter_first_try), (ma.STARS_SECOND_TRY, 0))
        restored = BrowserGame(self.path)
        self.assertEqual(restored.saved["stars"], ma.STARS_SECOND_TRY)

    def test_station_route_checkpoints_resume_and_preserve_attempts(self):
        self.action("story_start", grade=2, mission_route="bakery")
        session = self.game.story
        self.action("story_hint", question=session.question_id)
        wrong = next(choice for choice in session.question.choices
                     if not ma.answers_match(choice, session.question.answer))
        self.action("story_answer", question=session.question_id, answer=wrong)
        question_id = session.question_id
        self.action("story_start", grade=2, mission_route="library")
        self.action("story_answer", question=self.game.story.question_id, answer=self.game.story.question.answer)
        self.game = BrowserGame(self.path)
        self.assertEqual(set(self.game.saved["station_missions"]), {"bakery", "library"})
        self.action("station_resume", mission_route="bakery")
        session = self.game.story
        self.assertEqual((session.question_id, session.tries_left, session.mission.cargo), (question_id, 1, 28))
        self.assertTrue(session.assisted)
        self.assertIn(wrong, session.wrong_choices)
        self.action("story_answer", question=session.question_id, answer=session.question.answer)
        saved_stars = self.game.saved["stars"]
        self.game = BrowserGame(self.path)
        self.action("station_resume", mission_route="bakery")
        self.assertTrue(self.game.story.solved)
        self.assertEqual(self.game.story.mission.cargo, 44)
        with self.assertRaisesRegex(ValueError, "already checked"):
            self.action("story_answer", question=self.game.story.question_id, answer=self.game.story.question.answer)
        self.assertEqual(self.game.saved["stars"], saved_stars)
        self.action("story_next", question=self.game.story.question_id)
        self.game = BrowserGame(self.path)
        self.action("station_resume", mission_route="bakery")
        self.assertIn("Deliver 19 to the bakery", self.game.story.question.prompt)
        self.action("station_resume", mission_route="library")
        self.assertTrue(self.game.story.solved)
        self.assertEqual(self.game.story.mission.cargo, 44)

    def test_station_restart_completion_and_profiles_keep_route_slots_separate(self):
        self.action("story_start", grade=2, mission_route="library")
        library_id = self.game.story.question_id
        self.action("story_start", grade=2, mission_route="bakery")
        self.action("story_answer", question=self.game.story.question_id, answer=self.game.story.question.answer)
        old_bakery = self.game.story.question_id
        self.action("story_start", grade=2, mission_route="bakery")
        self.assertNotEqual(self.game.story.question_id, old_bakery)
        self.assertEqual(self.game.saved["station_missions"]["library"]["question_id"], library_id)
        for step in range(6):
            session = self.game.story
            self.action("story_answer", question=session.question_id, answer=session.question.answer)
            if step < 5:
                self.action("story_next", question=session.question_id)
        stars = self.game.saved["stars"]
        self.assertEqual(set(self.game.saved["station_missions"]), {"library"})
        self.game = BrowserGame(self.path)
        self.assertEqual(self.game.saved["stars"], stars)
        self.assertEqual(set(self.game.saved["station_missions"]), {"library"})
        identifier = self.game.classroom.create("Learner A")
        self.game.select_profile(identifier)
        self.assertEqual(self.game.saved["station_missions"], {})
        self.action("story_start", grade=2, mission_route="bakery")
        self.game.select_profile("default")
        self.assertEqual(set(self.game.saved["station_missions"]), {"library"})
        self.game.select_profile(identifier)
        self.assertEqual(set(self.game.saved["station_missions"]), {"bakery"})

    def test_station_save_failure_and_conflict_do_not_split_checkpoint_and_evidence(self):
        self.action("story_start", grade=2, mission_route="bakery", mission_load=12)
        session = self.game.story
        with patch.object(self.game.store, "write", side_effect=SaveError("simulated failure")):
            self.action("story_answer", question=session.question_id, answer=session.question.answer)
        self.assertTrue(self.game.persistence_failed)
        disk = BrowserGame(self.path)
        self.assertEqual(disk.saved["stars"], 0)
        self.assertEqual(disk.saved["station_missions"]["bakery"]["result"], "active")
        self.assertEqual(disk.saved["station_missions"]["bakery"]["initial_load"], 12)
        self.assertEqual(disk.learner.progress(ma.skill_key(2, session.question.skill)).attempts, 0)
        stale = BrowserGame(self.path)
        disk.action({"action": ["story_start"], "grade": ["2"], "mission_route": ["library"]})
        stale.action({"action": ["station_resume"], "mission_route": ["bakery"]})
        self.assertTrue(stale.persistence_failed)
        self.assertIn("NOT saved", stale.notice)
        self.assertEqual(set(BrowserGame(self.path).saved["station_missions"]), {"bakery", "library"})

    def test_story_hint_before_answer_is_saved_as_help_not_an_attempt(self):
        self.game.start_story(1)
        session = self.game.story
        key = ma.skill_key(session.question.grade, session.question.skill)
        self.action("story_hint", question=session.question_id)
        restored = BrowserGame(self.path).learner.progress(key)
        self.assertEqual((restored.questions, restored.attempts, len(restored.events)), (0, 0, 0))
        self.assertEqual((restored.activities[-1].kind, restored.activities[-1].question_id),
                         ("hint_requested", session.question_id))

    def test_story_feedback_is_persisted_separately_from_requested_help(self):
        from learning import replay_story_activities

        self.game.start_story(1)
        session = self.game.story
        question = session.question
        key = ma.skill_key(question.grade, question.skill)
        wrong = [choice for choice in question.choices if not ma.answers_match(choice, question.answer)]
        self.action("story_answer", question=session.question_id, answer=wrong[0])
        first = BrowserGame(self.path).learner.progress(key)
        self.assertEqual((first.questions, first.attempts), (1, 1))
        self.assertEqual((first.activities[-1].kind, first.activities[-1].question_id),
                         ("feedback_shown", session.question_id))
        self.assertEqual(replay_story_activities(first.activities).feedback, 1)
        self.assertEqual(replay_story_activities(first.activities).requested_hints, 0)
        self.action("story_answer", question=session.question_id, answer=wrong[1])
        restored = BrowserGame(self.path).learner.progress(key)
        self.assertEqual((restored.questions, restored.attempts), (1, 2))
        self.assertEqual(replay_story_activities(restored.activities).feedback, 2)
        self.assertEqual((restored.first_correct, restored.independent_correct), (0, 0))

    def test_array_followup_is_accessible_persisted_and_retained_by_recommendation(self):
        clock = [1000.0]
        spec = CATALOG[ARRAY_SKILL]
        for seed in range(100):
            session = ma.MathSession(grade=2, seed=seed, learner=self.game.learner,
                                     wall_clock=lambda: clock[0],
                                     selector=lambda grade, rng, now, recent: ma.Selection(spec, "Array practice"))
            if any(tag == ARRAY_SIGNAL for _, tag in session.question.misconceptions):
                break
        self.game.story = session
        wrong = next(choice for choice, tag in session.question.misconceptions if tag == ARRAY_SIGNAL)
        self.action("story_answer", question=session.question_id, answer=wrong)
        clock[0] += 1
        self.action("story_skip", question=session.question_id)
        abandoned = session.question.mathematical_key
        saved = SaveStore(self.path).load()
        episode = ma.LearnerProfile.from_data(saved["learning"]).progress(ARRAY_SKILL).diagnostics[-1]
        self.assertEqual(episode.active_key, abandoned)
        wrong = next(choice for choice, tag in session.question.misconceptions if tag == ARRAY_SIGNAL)
        self.action("story_answer", question=session.question_id, answer=wrong)
        self.assertIn("Open recommended equal-row practice", story(self.game))
        self.action("recommend", grade=2)
        self.assertEqual((self.game.workspace.lesson.id, self.game.workspace.stage), (ARRAY_LESSON, "teaching"))
        ws = self.game.open_course(ARRAY_LESSON, "guided")
        self.game.action(dict(fields_for(ws.task, witness(ws.task)), action=["course_check"], workspace=[ws.token]))
        self.action("recommend", grade=2)
        self.assertEqual(self.game.story.diagnostic_phase, "retest")
        q = self.game.story.question
        self.assertNotEqual(q.mathematical_key, abandoned)
        saved = SaveStore(self.path).load()
        episode = ma.LearnerProfile.from_data(saved["learning"]).progress(ARRAY_SKILL).diagnostics[-1]
        self.assertEqual(episode.active_key, q.mathematical_key)
        self.action("story_answer", question=self.game.story.question_id, answer=q.answer)
        self.assertEqual(self.game.learner.progress(ARRAY_SKILL).diagnostics[-1].status, "retest_correct")

    def test_operation_diagnostic_recommendation_teaching_and_retest_survive_restart(self):
        for index in range(50):
            ws = self.game.open_course("1.NBT.C.4", "independent", new=index > 0)
            op, a, b = ws.assessment.parameters
            if a >= b and b:
                break
        else:
            self.fail("No suitable operation form")
        self.assertEqual(op, 0)
        self.action("course_check", entry0=a-b)
        self.assertEqual(self.game.course.operation_episode(ws.lesson).status, "probe")
        self.action("recommend", grade=1)
        probe_ws = self.game.workspace
        self.assertNotEqual(probe_ws.assessment.mathematical_key, ws.assessment.mathematical_key)
        _, a, b = probe_ws.assessment.parameters
        self.action("course_check", entry0=a-b)
        self.assertEqual(self.game.course.operation_episode(ws.lesson).status, "instruction")
        self.game = BrowserGame(self.path)
        self.action("recommend", grade=1)
        self.assertEqual(self.game.workspace.stage, "teaching")
        activity = self.game.course.activities[-1]
        self.assertEqual((activity.kind, activity.stage, activity.diagnostic_status),
                         ("stage_opened", "teaching", "started"))
        from web_views import lesson as lesson_view
        self.assertIn("Adding combines amounts", lesson_view(self.game, self.game.workspace))
        self.action("recommend", grade=1)
        guided = self.game.workspace
        self.assertEqual(guided.stage, "guided")
        self.game.action(dict(fields_for(guided.task, witness(guided.task)),
                              action=["course_check"], workspace=[guided.token]))
        self.action("recommend", grade=1)
        retest = self.game.workspace
        self.assertEqual(retest.stage, "independent")
        self.assertNotIn(retest.assessment.mathematical_key,
                         {ws.assessment.mathematical_key, probe_ws.assessment.mathematical_key})
        self.game.action(dict(fields_for(retest.task, witness(retest.task)),
                              action=["course_check"], workspace=[retest.token]))
        self.assertEqual(BrowserGame(self.path).course.operation_episode(ws.lesson).status, "transfer")
        self.action("recommend", grade=1)
        transfer = self.game.workspace
        self.assertEqual(transfer.stage, "application")
        self.game.action(dict(fields_for(transfer.task, witness(transfer.task)),
                              action=["course_check"], workspace=[transfer.token]))
        self.assertEqual(BrowserGame(self.path).course.operation_episode(ws.lesson).status, "transfer_complete")
        from web_views import parent
        self.assertIn("fresh other-context check was correct", parent(self.game, 1))

    def test_operation_diagnostic_exhaustion_is_visible_in_browser_recommendation(self):
        lesson = self.game.lessons["1.NBT.C.5"]
        for _ in range(100):
            instance = self.game.course.offer(lesson, "independent", new=True)
            op, a, b = instance.parameters
            if op == 1 or a >= b:
                break
        else:
            self.fail("No suitable operation form")
        response = Response(entries=[str(a-b if op == 0 else a+b)])
        self.game.course.record(lesson, "independent", False, response, instance=instance)
        with patch("curriculum.assessments.parameter_pool", return_value=()):
            self.action("recommend", grade=1)
        self.assertIn("No unseen diagnostic", self.game.message)
        self.assertTrue(self.game.error)
        self.assertIsNone(self.game.workspace.assessment)
        self.assertEqual(BrowserGame(self.path).course.operation_episode(lesson).status, "unavailable")

    def test_fraction_followup_teaches_common_units_in_browser(self):
        from curriculum.assessments import build, parameter_pool
        lesson = self.game.lessons["5.NF.A.1"]
        parameters = next(p for p in parameter_pool(lesson.id) if p[0] == 0)
        with patch("course_progress.choose", return_value=build(lesson, "independent", parameters)):
            ws = self.game.open_course(lesson.id, "independent")
        _, a, b, c, d = ws.assessment.parameters
        self.action("course_check", entry0=f"{a+c}/{b+d}")
        self.action("recommend", grade=5)
        ws = self.game.workspace
        _, a, b, c, d = ws.assessment.parameters
        self.action("course_check", entry0=f"{a+c}/{b+d}")
        self.game = BrowserGame(self.path)
        self.action("recommend", grade=5)
        from web_views import lesson as lesson_view
        self.assertIn("A denominator names the size of the equal parts",
                      lesson_view(self.game, self.game.workspace))
        self.assertEqual(self.game.course.operation_episode(ws.lesson).pattern, "fraction_add_parts")

    def test_comparison_followup_teaches_place_value_in_browser(self):
        ws = self.game.open_course("2.NBT.A.4", "independent")
        for _ in range(100):
            a, b = ws.assessment.parameters
            if a != b:
                break
            ws = self.game.open_course("2.NBT.A.4", "independent", new=True)
        else:
            self.fail("No unequal comparison")
        self.action("course_check", entry0=">" if a < b else "<")
        self.action("recommend", grade=2)
        ws = self.game.workspace
        a, b = ws.assessment.parameters
        self.action("course_check", entry0=">" if a < b else "<")
        self.assertEqual(self.game.course.operation_episode(ws.lesson).pattern, "reverse_comparison")
        self.game = BrowserGame(self.path)
        self.action("recommend", grade=2)
        from web_views import lesson as lesson_view
        self.assertIn("check which person has more", lesson_view(self.game, self.game.workspace))
        self.action("recommend", grade=2)
        guided = self.game.workspace
        self.game.action(dict(fields_for(guided.task, witness(guided.task)),
                              action=["course_check"], workspace=[guided.token]))
        self.action("recommend", grade=2)
        retest = self.game.workspace
        self.game.action(dict(fields_for(retest.task, witness(retest.task)),
                              action=["course_check"], workspace=[retest.token]))
        self.assertEqual(BrowserGame(self.path).course.operation_episode(ws.lesson).status, "transfer")
        self.action("recommend", grade=2)
        transfer = self.game.workspace
        self.assertEqual(transfer.stage, "application")
        wrong = Response(indices=[(transfer.task.answer[0] + 1) % len(transfer.task.cards)])
        self.game.action(dict(fields_for(transfer.task, wrong),
                              action=["course_check"], workspace=[transfer.token]))
        self.assertEqual(BrowserGame(self.path).course.operation_episode(ws.lesson).status, "transfer_support")
        self.game = BrowserGame(self.path)
        self.action("recommend", grade=2)
        guided = self.game.workspace
        self.assertEqual(guided.stage, "guided")
        self.game.action(dict(fields_for(guided.task, witness(guided.task)),
                              action=["course_check"], workspace=[guided.token]))
        self.action("recommend", grade=2)
        retry = self.game.workspace
        self.assertEqual(retry.stage, "application")
        self.assertNotEqual(retry.assessment.mathematical_key, transfer.assessment.mathematical_key)
        self.game.action(dict(fields_for(retry.task, witness(retry.task)),
                              action=["course_check"], workspace=[retry.token]))
        episode = BrowserGame(self.path).course.operation_episode(ws.lesson)
        self.assertEqual(episode.status, "transfer_complete")
        self.assertEqual([attempt.outcome for attempt in episode.transfers], ["incorrect", "correct"])
        from web_views import parent
        self.assertIn("Other-context first responses: 2", parent(self.game, 2))

    def test_three_digit_story_comparison_retry_records_possible_error(self):
        key = ma.skill_key(2, "Compare Three-Digit")
        with patch.object(ma.LearnerProfile, "select", return_value=ma.Selection(CATALOG[key], "Practice")):
            self.game.start_story(2)
        session = self.game.story
        question = session.question
        self.assertIn("Which symbol fits", story(self.game))
        wrong, tag = question.misconceptions[0]
        self.action("story_answer", question=session.question_id, answer=wrong)
        self.assertIn("open side", self.game.message)
        self.action("story_answer", question=session.question_id, answer=question.answer)
        self.assertIn("Correct.", self.game.message)
        progress = self.game.learner.progress(key)
        self.assertEqual(progress.errors[tag], 1)
        self.assertFalse(progress.recent[-1].independent)
        self.assertEqual(BrowserGame(self.path).learner.to_data(), self.game.learner.to_data())

    def test_every_authored_response_mode_is_constructible_and_uses_same_grader(self):
        seen=set()
        for lesson in self.game.lessons.values():
            for stage in TASK_STAGES:
                task=lesson.task(stage)
                if task.kind in seen:
                    continue
                seen.add(task.kind)
                ws=self.game.open_course(lesson.id,stage,authored=True)
                self.assertIn("fieldset",response_controls(ws))
                expected=witness(task)
                if task.kind in ("plot","number_line","dot_plot"):
                    ws.response.points=list(expected.points)
                    ws.response.positions=list(expected.positions)
                if task.kind=="tiles":
                    ws.response.columns,ws.response.rows=expected.columns,expected.rows
                if task.partition:
                    ws.response.denominator=expected.denominator
                fields=dict(fields_for(task,expected),action=["course_check"],workspace=[ws.token])
                self.game.action(fields)
                self.assertTrue(ws.solved,(lesson.id,stage))
                self.assertIn("fieldset",response_controls(ws))
                self.assertIn("Correct.",self.game.message)
                self.assertEqual(self.game.course.evidence(lesson,stage).attempts,1)
        self.assertEqual(seen,{"entry","select","order","tiles","plot","number_line","bars","sequence","dot_plot","box_plot"})
        self.assertEqual(SaveStore(self.path).load()["course"],self.game.course.to_data())

    def test_unordered_point_plot_accepts_reverse_order_without_connecting_points(self):
        for lesson,stage in (("ALG.F.IF.7b","guided"),("5.OA.B.3","independent"),("ENRICH.5","application")):
            with self.subTest(lesson=lesson):
                ws=self.game.open_course(lesson,stage,authored=True)
                ws.response.points=list(reversed(ws.task.points))
                preview=plot_preview(ws)
                self.assertNotIn("<polyline",preview)
                self.assertEqual(preview.count('<circle class="marker"'),len(ws.task.points))
                fields=dict(fields_for(ws.task,ws.response),action=["course_check"],workspace=[ws.token])
                self.game.action(fields)
                self.assertTrue(ws.solved)
                self.assertIn("Correct.",self.game.message)

    def test_equal_width_regions_reject_checkerboard_and_accept_swapped_colors(self):
        ws=self.game.open_course("ENRICH.3","guided",authored=True)
        checkerboard=Response(cells={(x,y):1+(x+y)%2 for y in range(3) for x in range(8)},
                             columns=8,rows=3)
        fields=dict(fields_for(ws.task,checkerboard),action=["course_check"],workspace=[ws.token])
        self.game.action(fields)
        self.assertFalse(ws.solved)
        valid=Response(cells={(x,y):2 if x<4 else 1 for y in range(3) for x in range(8)},
                       columns=8,rows=3)
        fields=dict(fields_for(ws.task,valid),action=["course_check"],workspace=[ws.token])
        self.game.action(fields)
        self.assertTrue(ws.solved)
        self.assertIn("Correct.",self.game.message)

    def test_tens_rows_reject_scattered_blue_then_accept_full_rows(self):
        for lesson in ("1.NBT.C.4","1.NBT.C.6"):
            with self.subTest(lesson=lesson):
                ws=self.game.open_course(lesson,"application",authored=True)
                valid=witness(ws.task)
                scattered=replace(valid,cells=dict(valid.cells))
                if lesson.endswith(".4"):
                    scattered.cells[(0,0)],scattered.cells[(0,2)]=2,1
                else:
                    del scattered.cells[(0,0)]
                    scattered.cells[(0,3)]=1
                self.game.action(dict(fields_for(ws.task,scattered),action=["course_check"],workspace=[ws.token]))
                self.assertFalse(ws.solved)
                self.game.action(dict(fields_for(ws.task,valid),action=["course_check"],workspace=[ws.token]))
                self.assertTrue(ws.solved)
                self.assertIn("Correct.",self.game.message)

    def test_counterexample_accepts_an_alternative_and_records_evidence(self):
        ws=self.game.open_course("ENRICH.3","independent",authored=True)
        self.action("course_check",entry0="12")
        self.assertTrue(ws.solved)
        self.assertIn("Correct.",self.game.message)
        self.assertTrue(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)

    def test_kindergarten_two_decompositions_accept_alternatives_and_mark_retry_assisted(self):
        ws=self.game.open_course("K.OA.A.3","independent",authored=True)
        html=response_controls(ws)
        for label in ws.task.labels:
            self.assertIn(label,html)
        self.action("course_check",entry0="0",entry1="6",entry2="6",entry3="0")
        self.assertFalse(ws.solved)
        self.assertIn("same counts",self.game.message)
        self.action("course_check",entry0="0",entry1="6",entry2="3",entry3="3")
        self.assertTrue(ws.solved)
        self.assertFalse(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)
        ws=self.game.open_course("K.OA.A.3","application",authored=True)
        self.action("course_check",entry0="0",entry1="7",entry2="3",entry3="4")
        self.assertTrue(ws.solved)
        self.assertTrue(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)

    def test_fresh_decomposition_accepts_different_pairs_and_a_tile_model(self):
        ws = self.game.open_course("K.OA.A.3", "independent")
        assert ws.assessment is not None
        total, = ws.assessment.parameters
        self.action("course_check", entry0="0", entry1=str(total),
                    entry2=str(total), entry3="0")
        self.assertFalse(ws.solved)
        self.action("course_check", entry0=str(total), entry1="0",
                    entry2=str(total - 1), entry3="1")
        self.assertTrue(ws.solved)
        self.assertFalse(self.game.course.evidence(ws.lesson, ws.stage).first_unaided)
        model = self.game.open_course("K.OA.A.3", "application")
        assert model.assessment is not None
        self.assertNotEqual(ws.assessment.mathematical_key, model.assessment.mathematical_key)
        self.assertIn("Gold / pattern 2", response_controls(model))
        self.game.action(dict(fields_for(model.task, witness(model.task)),
                              action=["course_check"], workspace=[model.token]))
        self.assertTrue(model.solved)

    def test_fresh_affine_equivalence_stages_grade_and_persist_in_browser(self):
        seen = set()
        for stage in ("independent", "application", "retention"):
            ws = self.game.open_course("6.EE.A.4", stage)
            assert ws.assessment is not None
            self.assertNotIn(ws.assessment.mathematical_key, seen)
            seen.add(ws.assessment.mathematical_key)
            self.game.action(dict(fields_for(ws.task, witness(ws.task)),
                                  action=["course_check"], workspace=[ws.token]))
            self.assertTrue(ws.solved)
        restored = BrowserGame(self.path)
        self.assertEqual(len([s for s in restored.course.forms.values()
                              if s.lesson_id == "6.EE.A.4" and s.family == "affine_equivalence"]), 3)

    def test_fresh_parity_checks_and_model_use_browser_grader(self):
        seen = set()
        for stage in ("independent", "application", "retention"):
            ws = self.game.open_course("2.OA.C.3", stage)
            assert ws.assessment is not None
            self.assertNotIn(ws.assessment.mathematical_key, seen)
            seen.add(ws.assessment.mathematical_key)
            self.game.action(dict(fields_for(ws.task, witness(ws.task)),
                                  action=["course_check"], workspace=[ws.token]))
            self.assertTrue(ws.solved)
        restored = BrowserGame(self.path)
        self.assertEqual(len([s for s in restored.course.forms.values()
                              if s.lesson_id == "2.OA.C.3" and s.family == "parity_pairs"]), 3)

    def test_grade_three_place_value_fresh_application_and_retention(self):
        seen = set()
        for stage in ("independent", "application", "retention"):
            ws = self.game.open_course("3.NBT.A.2", stage)
            assert ws.assessment is not None
            self.assertNotIn(ws.assessment.mathematical_key, seen)
            seen.add(ws.assessment.mathematical_key)
            if stage == "application":
                self.assertIn("cart", ws.task.prompt)
            self.game.action(dict(fields_for(ws.task, witness(ws.task)),
                                  action=["course_check"], workspace=[ws.token]))
            self.assertTrue(ws.solved)

    def test_grade_five_decimal_place_forms_use_browser_decimal_fields(self):
        seen = set()
        for stage in ("independent", "application", "retention"):
            ws = self.game.open_course("5.NBT.A.3a", stage)
            assert ws.assessment is not None
            self.assertNotIn(ws.assessment.mathematical_key, seen)
            seen.add(ws.assessment.mathematical_key)
            self.action("course_check", entry0="1/2")
            self.assertFalse(ws.solved)
            self.game.action(dict(fields_for(ws.task, witness(ws.task)),
                                  action=["course_check"], workspace=[ws.token]))
            self.assertTrue(ws.solved)

    def test_kindergarten_sorts_mixed_items_and_orders_groups(self):
        ws=self.game.open_course("K.MD.B.3","independent",authored=True)
        self.assertIn("red, blue, green",ws.task.prompt)
        self.action("course_check",entry0="2",entry1="2",entry2="2")
        self.assertFalse(ws.solved)
        self.assertIn("red tokens",self.game.message)
        self.action("course_check",entry0="3",entry1="2",entry2="2")
        self.assertTrue(ws.solved)
        self.assertFalse(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)
        ws=self.game.open_course("K.MD.B.3","application",authored=True)
        self.action("course_check",rank0="3",rank1="2",rank2="1")
        self.assertTrue(ws.solved)
        self.assertTrue(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)

    def test_fresh_kindergarten_sorting_works_across_browser_stages(self):
        keys = set()
        for stage in ("independent", "application", "retention"):
            ws = self.game.open_course("K.MD.B.3", stage)
            self.assertIsNotNone(ws.assessment)
            self.assertNotIn(ws.assessment.mathematical_key, keys)
            keys.add(ws.assessment.mathematical_key)
            self.game.action(dict(fields_for(ws.task, witness(ws.task)), action=["course_check"], workspace=[ws.token]))
            self.assertTrue(ws.solved)
            self.assertEqual(self.game.course.evidence(ws.lesson, stage).fresh_unaided, 1)
        restored = CourseProgress.from_data(SaveStore(self.path).load()["course"])
        self.assertEqual(restored.to_data(), self.game.course.to_data())

    def test_one_to_one_counting_accepts_different_starting_objects(self):
        ws=self.game.open_course("K.CC.B.4a","independent",authored=True)
        html=response_controls(ws)
        self.assertEqual(html.count('&#9679;'),4)
        for label in ws.task.labels:
            self.assertIn(label,html)
        self.action("course_check",entry0="4",entry1="1",entry2="1",entry3="2")
        self.assertFalse(ws.solved)
        self.assertIn("do not skip or reuse",self.game.message)
        self.action("course_check",entry0="4",entry1="1",entry2="3",entry3="2")
        self.assertTrue(ws.solved)
        self.assertFalse(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)
        ws=self.game.open_course("K.CC.B.4a","application",authored=True)
        self.action("course_check",entry0="4",entry1="3",entry2="2",entry3="1")
        self.assertTrue(ws.solved)
        self.assertTrue(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)

    def test_grade_one_story_unknowns_and_assisted_retry(self):
        ws=self.game.open_course("1.OA.A.1","independent",authored=True)
        self.assertIn("5 flew away and 7 remained",ws.task.prompt)
        self.action("course_check",entry0="2")
        self.assertFalse(ws.solved)
        self.assertIn(ws.task.hint,self.game.message)
        self.action("course_check",entry0="12")
        self.assertTrue(ws.solved)
        self.assertFalse(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)
        ws=self.game.open_course("1.OA.A.1","application",authored=True)
        self.action("course_check",entry0="5")
        self.assertTrue(ws.solved)
        self.assertTrue(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)

    def test_grade_one_fresh_story_uses_the_same_browser_grader(self):
        ws=self.game.open_course("1.OA.A.1","independent")
        self.assertIsNotNone(ws.assessment)
        self.assertEqual(ws.assessment.family,"word_problem")
        self.game.action(dict(fields_for(ws.task,witness(ws.task)),action=["course_check"],workspace=[ws.token]))
        self.assertTrue(ws.solved)
        self.assertEqual(self.game.course.evidence(ws.lesson,ws.stage).fresh_unaided,1)

    def test_decimal_question_rejects_a_fraction_then_accepts_a_decimal(self):
        ws=self.game.open_course("7.NS.A.2d","independent",authored=True)
        self.action("course_check",entry0="7/8")
        self.assertFalse(ws.solved)
        self.action("course_check",entry0="0.875")
        self.assertTrue(ws.solved)
        self.assertFalse(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)

    def test_incorrect_feedback_marks_retry_assisted_across_reset(self):
        ws=self.game.open_course("3.OA.A.1","independent")
        self.assertIsNotNone(ws.assessment)
        wrong=Response(entries=["wrong"] * len(ws.task.answers))
        self.game.action(dict(fields_for(ws.task,wrong),action=["course_check"],workspace=[ws.token]))
        self.assertEqual(self.game.course.activities[-1].kind, "feedback_shown")
        self.assertIn(ws.task.hint,self.game.message)
        self.assertIn(ws.task.labels[0],self.game.message)
        self.assertTrue(self.game.course.evidence(ws.lesson,ws.stage).pending_help)
        self.action("course_reset")
        self.game.action(dict(fields_for(ws.task,witness(ws.task)),action=["course_check"],workspace=[ws.token]))
        evidence=self.game.course.evidence(ws.lesson,ws.stage)
        self.assertTrue(ws.solved)
        self.assertEqual(evidence.assisted_attempts,1)
        self.assertEqual(evidence.fresh_unaided,0)
        self.assertEqual(evidence.unaided_at,0)

    def test_fractional_area_fixed_fields_and_feedback(self):
        ws=self.game.open_course("5.NF.B.4b","independent",authored=True)
        html=response_controls(ws)
        self.assertIn("square units",html)
        self.assertIn("squares",html)
        self.action("course_check",entry0=ws.task.answers[0],entry1="1")
        self.assertFalse(ws.solved)
        self.assertIn(ws.task.labels[1],self.game.message)
        self.assertIn(ws.task.hint,self.game.message)
        self.action("course_check",entry0=ws.task.answers[0],entry1=ws.task.answers[1])
        self.assertTrue(ws.solved)
        self.assertFalse(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)

    def test_fractional_area_fresh_constructs_bands_and_retains_retry(self):
        ws = self.game.open_course("5.NF.B.4b", "independent")
        form = ws.assessment
        assert form is not None
        self.assertIn("square whole", response_controls(ws))
        correct = witness(ws.task)
        wrong = witness(ws.task)
        blue = next(cell for cell, color in wrong.cells.items() if color == 1)
        wrong.cells[blue], wrong.cells[(0, 0)] = 3, 1
        self.game.action(dict(fields_for(ws.task, wrong), action=["course_check"], workspace=[ws.token]))
        self.assertFalse(ws.solved)
        self.game = BrowserGame(self.path)
        ws = self.game.open_course("5.NF.B.4b", "independent")
        self.assertEqual(ws.assessment, form)
        self.game.action(dict(fields_for(ws.task, correct), action=["course_check"], workspace=[ws.token]))
        evidence = BrowserGame(self.path).course.evidence(ws.lesson, ws.stage)
        assert evidence is not None
        self.assertTrue(evidence.last_correct and evidence.last_assisted)
        self.assertEqual(evidence.fresh_unaided, 0)

    def test_fractional_area_hint_survives_restart(self):
        ws = self.game.open_course("5.NF.B.4b", "independent")
        self.game.action(dict(fields_for(ws.task, ws.response), action=["course_hint"], workspace=[ws.token]))
        self.game = BrowserGame(self.path)
        ws = self.game.open_course("5.NF.B.4b", "independent")
        self.game.action(dict(fields_for(ws.task, witness(ws.task)), action=["course_check"], workspace=[ws.token]))
        evidence = BrowserGame(self.path).course.evidence(ws.lesson, ws.stage)
        assert evidence is not None
        self.assertTrue(evidence.last_correct and evidence.last_assisted)
        self.assertEqual(evidence.fresh_unaided, 0)

    def test_number_line_to_100_renders_tens_and_accepts_markers(self):
        ws=self.game.open_course("2.MD.B.6","independent",authored=True)
        html=response_controls(ws)
        for value in range(0,101,10):
            self.assertIn(f">{value}</text>",html)
        self.assertNotIn(">72</text>",html)
        for position in (72,80):
            fields=dict(fields_for(ws.task,ws.response),action=["course_add"],workspace=[ws.token],
                        new_position=[str(position)])
            self.game.action(fields)
        self.game.action(dict(fields_for(ws.task,ws.response),action=["course_check"],workspace=[ws.token]))
        self.assertTrue(ws.solved)
        self.assertTrue(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)

    def test_revised_measurement_tasks_render_and_accept_correct_responses(self):
        for key in ("1.MD.A.1","1.MD.A.2","2.MD.B.5"):
            for stage in TASK_STAGES:
                with self.subTest(key=key,stage=stage):
                    ws=self.game.open_course(key,stage,authored=True)
                    html=render_page(self.game,"/lesson",{"id":[key],"stage":[stage],"authored":["1"]})
                    if key=="1.MD.A.2":
                        self.assertIn("[unit]",html)
                    self.game.action(dict(fields_for(ws.task,witness(ws.task)),action=["course_check"],workspace=[ws.token]))
                    self.assertTrue(ws.solved)

    def test_kindergarten_counting_and_positions_render_and_grade(self):
        for key,stages in (("K.CC.A.1",("retention",)),("K.CC.A.2",("retention",)),
                           ("K.CC.A.3",("independent","application","retention")),("K.G.A.1",TASK_STAGES)):
            for stage in stages:
                with self.subTest(key=key,stage=stage):
                    ws=self.game.open_course(key,stage,authored=True)
                    html=render_page(self.game,"/lesson",{"id":[key],"stage":[stage],"authored":["1"]})
                    if key=="K.CC.A.3":
                        self.assertIn("whole-number digits",html)
                    self.game.action(dict(fields_for(ws.task,witness(ws.task)),action=["course_check"],workspace=[ws.token]))
                    self.assertTrue(ws.solved)
        ws=self.game.open_course("K.CC.A.3","independent",authored=True)
        self.action("course_check",entry0="2+3",entry1="0")
        self.assertFalse(ws.solved)

    def test_kindergarten_shape_tasks_render_and_give_feedback(self):
        for key in ("K.G.A.3","K.G.B.4"):
            for stage in TASK_STAGES:
                with self.subTest(key=key,stage=stage):
                    ws=self.game.open_course(key,stage,authored=True)
                    html=render_page(self.game,"/lesson",{"id":[key],"stage":[stage],"authored":["1"]})
                    self.assertIn("Your mathematical response",html)
                    if ws.task.kind=="entry":
                        wrong=Response(entries=["wrong"]*len(ws.task.answers))
                    else:
                        wrong=Response(indices=list(range(len(ws.task.cards))))
                    self.game.action(dict(fields_for(ws.task,wrong),action=["course_check"],workspace=[ws.token]))
                    self.assertFalse(ws.solved)
                    self.assertIn(ws.task.hint,self.game.message)
                    self.game.action(dict(fields_for(ws.task,witness(ws.task)),action=["course_check"],workspace=[ws.token]))
                    self.assertTrue(ws.solved)

    def test_counting_collections_render_and_grade_in_browser(self):
        for stage in ("independent","application","retention"):
            with self.subTest(stage=stage):
                ws=self.game.open_course("K.CC.B.5",stage,authored=True)
                html=render_page(self.game,"/lesson",{"id":["K.CC.B.5"],"stage":[stage],"authored":["1"]})
                self.assertEqual(html.count("&#9679;"),int(ws.task.answers[0]))
                self.assertEqual(html.count('class="sr-only">object'),int(ws.task.answers[0]))
                self.assertEqual(html.count('class="sr-only">empty'),
                                 sum(row.count(".") for row in ws.task.collection))
                self.action("course_check",entry0="0")
                self.assertFalse(ws.solved)
                self.assertIn(ws.task.hint,self.game.message)
                self.action("course_check",entry0=ws.task.answers[0])
                self.assertTrue(ws.solved)

    def test_fresh_group_comparison_labels_each_row_and_grades(self):
        ws = self.game.open_course("K.CC.C.6", "independent")
        assert ws.assessment is not None
        html = response_controls(ws)
        for label in ("Group A, row 1", "Group A, row 2", "Group B, row 1", "Group B, row 2"):
            self.assertIn(label, html)
        self.assertEqual(html.count('class="sr-only">object'), sum(ws.assessment.parameters))
        wrong = "fewer" if ws.task.answers[0] != "fewer" else "more"
        self.action("course_check", entry0=wrong)
        self.assertFalse(ws.solved)
        self.action("course_check", entry0=ws.task.answers[0])
        self.assertTrue(ws.solved)

    def test_fresh_one_more_representations_grade_in_browser(self):
        seen = set()
        for stage in ("independent", "application", "retention"):
            ws = self.game.open_course("K.CC.B.4c", stage)
            assert ws.assessment is not None
            n, = ws.assessment.parameters
            self.assertNotIn(n, seen)
            seen.add(n)
            html = response_controls(ws)
            if stage == "independent":
                self.assertIn("Group A, row 1", html)
                self.assertIn("Group B, row 1", html)
                self.assertEqual(html.count('class="sr-only">object'), n + 1)
            elif stage == "application":
                self.assertIn('aria-label="Tile construction"', html)
                self.assertEqual(ws.task.counts, (n, 1))
            self.game.action(dict(fields_for(ws.task, witness(ws.task)),
                                  action=["course_check"], workspace=[ws.token]))
            self.assertTrue(ws.solved)

    def test_fresh_numeral_comparisons_grade_in_browser(self):
        seen = set()
        for stage in ("independent", "application", "retention"):
            ws = self.game.open_course("K.CC.C.7", stage)
            assert ws.assessment is not None
            self.assertNotIn(ws.assessment.mathematical_key, seen)
            seen.add(ws.assessment.mathematical_key)
            html = response_controls(ws)
            self.assertIn("Your mathematical response", html)
            self.game.action(dict(fields_for(ws.task, witness(ws.task)),
                                  action=["course_check"], workspace=[ws.token]))
            self.assertTrue(ws.solved)

    def test_fresh_kindergarten_stories_grade_in_browser(self):
        seen = set()
        for stage in ("independent", "application", "retention"):
            ws = self.game.open_course("K.OA.A.2", stage)
            assert ws.assessment is not None
            self.assertNotIn(ws.assessment.mathematical_key, seen)
            seen.add(ws.assessment.mathematical_key)
            html = response_controls(ws)
            self.assertIn("Your mathematical response", html)
            if stage == "application":
                self.assertEqual(ws.task.kind, "tiles")
                self.assertIn("Blue / pattern 1", html)
                self.assertIn("Gold / pattern 2", html)
                wrong = witness(ws.task)
                if wrong.cells:
                    wrong.cells.pop(next(iter(wrong.cells)))
                else:
                    wrong.cells[(0, 0)] = 1
                self.game.action(dict(fields_for(ws.task, wrong),
                                      action=["course_check"], workspace=[ws.token]))
                self.assertFalse(ws.solved)
            self.game.action(dict(fields_for(ws.task, witness(ws.task)),
                                  action=["course_check"], workspace=[ws.token]))
            self.assertTrue(ws.solved)
            if stage == "application":
                self.assertFalse(self.game.course.evidence(ws.lesson, stage).first_unaided)

    def test_fresh_three_digit_comparisons_grade_in_browser(self):
        seen = set()
        for stage in ("independent", "application", "retention"):
            ws = self.game.open_course("2.NBT.A.4", stage)
            assert ws.assessment is not None
            self.assertNotIn(ws.assessment.mathematical_key, seen)
            seen.add(ws.assessment.mathematical_key)
            self.assertIn("Your mathematical response", response_controls(ws))
            self.game.action(dict(fields_for(ws.task, witness(ws.task)),
                                  action=["course_check"], workspace=[ws.token]))
            self.assertTrue(ws.solved)

    def test_fresh_whole_fractions_grade_across_browser_stages(self):
        seen = set()
        for stage in ("independent", "application", "retention"):
            ws = self.game.open_course("3.NF.A.3c", stage)
            assert ws.assessment is not None
            self.assertNotIn(ws.assessment.mathematical_key, seen)
            seen.add(ws.assessment.mathematical_key)
            if stage == "application":
                self.assertEqual(ws.task.kind, "number_line")
                self.assertIn("number line", response_controls(ws).lower())
                self.game.action({"action": ["course_add"], "workspace": [ws.token],
                                  "new_position": [str(witness(ws.task).positions[0])]})
            self.game.action(dict(fields_for(ws.task, witness(ws.task)),
                                  action=["course_check"], workspace=[ws.token]))
            self.assertTrue(ws.solved, (stage, ws.task, self.game.message))
        restored = BrowserGame(self.path)
        self.assertTrue(restored.course.evidence(ws.lesson, "application").last_correct)

    def test_fresh_counting_collections_and_constructions_grade_in_browser(self):
        seen = set()
        for stage in ("independent", "application", "retention"):
            ws = self.game.open_course("K.CC.B.5", stage)
            assert ws.assessment is not None
            n, = ws.assessment.parameters
            self.assertNotIn(n, seen)
            seen.add(n)
            html = response_controls(ws)
            if stage == "application":
                self.assertIn('aria-label="Tile construction"', html)
            else:
                self.assertEqual(html.count('class="sr-only">object'), n)
            self.game.action(dict(fields_for(ws.task, witness(ws.task)),
                                  action=["course_check"], workspace=[ws.token]))
            self.assertTrue(ws.solved)

    def test_teen_construction_checks_grouping_and_records_retry_help(self):
        ws=self.game.open_course("K.NBT.A.1","independent",authored=True)
        html=render_page(self.game,"/lesson",{"id":["K.NBT.A.1"],"stage":["independent"],"authored":["1"]})
        self.assertIn("one full BLUE row",html)
        valid=witness(ws.task)
        scattered=Response(cells=dict(valid.cells),columns=valid.columns,rows=valid.rows)
        scattered.cells[(0,0)],scattered.cells[(0,1)]=2,1
        self.game.action(dict(fields_for(ws.task,scattered),action=["course_check"],workspace=[ws.token]))
        self.assertFalse(ws.solved)
        self.assertIn(ws.task.hint,self.game.message)
        self.game.action(dict(fields_for(ws.task,valid),action=["course_check"],workspace=[ws.token]))
        self.assertTrue(ws.solved)
        self.assertFalse(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)

    def test_grade_two_fresh_stories_grade_and_record_assisted_retries(self):
        for stage in ("independent","application","retention"):
            with self.subTest(stage=stage):
                ws=self.game.open_course("2.OA.A.1",stage)
                self.assertIsNotNone(ws.assessment)
                html=render_page(self.game,"/lesson",{"id":["2.OA.A.1"],"stage":[stage]})
                self.assertIn("How many",html)
                self.action("course_check",entry0="999")
                self.assertFalse(ws.solved)
                self.assertIn(ws.task.hint,self.game.message)
                self.game.action(dict(fields_for(ws.task,witness(ws.task)),action=["course_check"],workspace=[ws.token]))
                self.assertTrue(ws.solved)
                evidence=self.game.course.evidence(ws.lesson,stage)
                self.assertEqual(evidence.fresh_first_attempts,1)
                self.assertEqual(evidence.fresh_unaided,0)

    def test_grade_one_fresh_strategy_forms_render_grade_and_record_help(self):
        from curriculum.assessments import build, mathematical_key, parameter_pool

        for size in (2, 3):
            def choose_size(lesson, stage, seen, rng):
                parameters = next(p for p in parameter_pool(lesson.id)
                                  if len(p) == size and mathematical_key("make_ten_strategy", p) not in seen)
                return build(lesson, stage, parameters)

            for stage in ("independent", "application", "retention"):
                with self.subTest(size=size, stage=stage), patch("course_progress.choose", choose_size):
                    ws = self.game.open_course("1.OA.B.3", stage, new=True)
                    self.assertIsNotNone(ws.assessment)
                    html = render_page(self.game, "/lesson", {"id": ["1.OA.B.3"], "stage": [stage]})
                    self.assertIn("Your mathematical response", html)
                    task = ws.task
                    wrong = (Response(entries=["0"] * len(task.answers)) if task.kind == "entry" else
                             Response(indices=[(task.answer[0] + 1) % len(task.cards)]) if task.kind == "select"
                             else Response(indices=list(reversed(task.answer))))
                    self.game.action(dict(fields_for(task, wrong), action=["course_check"], workspace=[ws.token]))
                    self.assertFalse(ws.solved)
                    self.game.action(dict(fields_for(task, witness(task)), action=["course_check"], workspace=[ws.token]))
                    self.assertTrue(ws.solved)
                    evidence = self.game.course.evidence(ws.lesson, stage)
                    self.assertFalse(evidence.last_first_unaided)

    def test_clock_face_is_described_and_grades_separate_fields(self):
        ws=self.game.open_course("1.MD.B.3","independent",authored=True)
        html=response_controls(ws)
        self.assertIn('role="img"',html)
        self.assertIn("short hand points halfway between 8 and 9",html)
        self.assertIn("long hand points to 6",html)
        self.assertNotIn("8:30",html)
        self.action("course_check",entry0="9",entry1="30")
        self.assertFalse(ws.solved)
        self.assertIn("already passed",self.game.message)
        self.action("course_check",entry0="8",entry1="30")
        self.assertTrue(ws.solved)
        self.assertFalse(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)

    def test_money_notation_instructions_and_browser_grading(self):
        ws=self.game.open_course("2.MD.C.8","independent",authored=True)
        html=response_controls(ws)
        self.assertIn("two digits after the decimal point",html)
        self.action("course_check",entry0="0.5",entry1="1.50")
        self.assertFalse(ws.solved)
        self.action("course_check",entry0="0.50",entry1="1.50")
        self.assertTrue(ws.solved)
        self.assertFalse(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)

    def test_ruler_model_is_described_and_grades_measurements(self):
        ws=self.game.open_course("2.MD.A.4","independent",authored=True)
        html=response_controls(ws)
        self.assertIn('role="img"',html)
        self.assertIn("Strip A starts at 0 and ends at 7",html)
        self.assertIn("Strip B starts at 0 and ends at 4",html)
        self.action("course_check",entry0="7",entry1="4",entry2="4")
        self.assertFalse(ws.solved)
        self.assertIn("spaces between",self.game.message)
        self.action("course_check",entry0="7",entry1="4",entry2="3")
        self.assertTrue(ws.solved)
        self.assertFalse(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)

    def test_array_is_available_to_screen_readers_and_grades_equation(self):
        ws=self.game.open_course("2.OA.C.4","independent",authored=True)
        html=response_controls(ws)
        self.assertIn("Each dot is one object",html)
        self.assertEqual(html.count('<span class="sr-only">object</span>'),6)
        self.action("course_check",entry0="6")
        self.assertFalse(ws.solved)
        self.action("course_check",entry0="2+2+2=6")
        self.assertTrue(ws.solved)
        self.assertFalse(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)
        from curriculum.assessments import build
        ws.assessment=build(ws.lesson,"independent",(5,5))
        ws.reset()
        self.assertEqual(response_controls(ws).count('<span class="sr-only">object</span>'),25)

    def test_grade_one_and_two_revised_tasks_render_and_grade(self):
        for key in ("K.OA.A.4","1.OA.B.4","1.OA.D.8","1.NBT.A.1","1.NBT.B.2b","2.OA.A.1","2.NBT.A.1a","2.NBT.A.1b","2.NBT.A.3","2.NBT.B.5","2.MD.A.4","2.MD.D.9"):
            for stage in TASK_STAGES:
                with self.subTest(key=key,stage=stage):
                    ws=self.game.open_course(key,stage,authored=True)
                    html=render_page(self.game,"/lesson",{"id":[key],"stage":[stage],"authored":["1"]})
                    self.assertIn("Your mathematical response",html)
                    if ws.task.kind=="dot_plot":
                        for position in witness(ws.task).positions:
                            self.game.action(dict(fields_for(ws.task,ws.response),action=["course_add"],
                                                  new_position=[str(position)],workspace=[ws.token]))
                    self.game.action(dict(fields_for(ws.task,witness(ws.task)),action=["course_check"],workspace=[ws.token]))
                    self.assertTrue(ws.solved)

    def test_expression_fields_accept_equivalent_grouped_symbolic_forms(self):
        ws=self.game.open_course("5.OA.A.2","guided",authored=True)
        self.action("course_check",entry0="2*9+4")
        self.assertFalse(ws.solved)
        self.action("course_check",entry0="(4+9)*2")
        self.assertTrue(ws.solved)
        ws=self.game.open_course("5.OA.A.2","application",authored=True)
        self.action("course_check",entry0="6*8-5")
        self.assertTrue(ws.solved)

    def test_expression_interpretations_accept_selected_descriptions(self):
        for stage in ("independent","retention"):
            with self.subTest(stage=stage):
                ws=self.game.open_course("5.OA.A.2",stage,authored=True)
                self.game.action(dict(fields_for(ws.task,Response(indices=[1])),action=["course_check"],workspace=[ws.token]))
                self.assertFalse(ws.solved)
                self.game.action(dict(fields_for(ws.task,Response(indices=[0])),action=["course_check"],workspace=[ws.token]))
                self.assertTrue(ws.solved)
                self.assertIn("Correct.",self.game.message)

    def test_argument_order_accepts_swapped_independent_premises(self):
        ws=self.game.open_course("8.G.A.5","independent",authored=True)
        self.action("course_check",rank0="1",rank1="2",rank2="3",rank3="4")
        self.assertTrue(ws.solved)
        self.assertTrue(self.game.course.evidence(ws.lesson,ws.stage).first_unaided)
        ws=self.game.open_course("8.G.A.5","guided",authored=True)
        self.action("course_check",rank0="2",rank1="1",rank2="3",rank3="4")
        self.assertTrue(ws.solved)

    def test_unsimplified_fraction_is_required_in_browser(self):
        ws=self.game.open_course("5.NF.B.5b","application",authored=True)
        self.action("course_check",entry0="2/3")
        self.assertFalse(ws.solved)
        self.action("course_check",entry0="8/12")
        self.assertTrue(ws.solved)

    def test_fresh_form_reset_hints_and_stale_tabs_do_not_fabricate_independent_evidence(self):
        ws=self.game.open_course("3.OA.A.1","independent")
        instance=ws.assessment
        self.assertIsNotNone(instance)
        self.action("course_hint",**{f"entry{i}":"" for i in range(len(ws.task.answers))})
        self.action("course_reset")
        self.assertEqual(ws.assessment,instance)
        old_token=ws.token
        self.game.action(dict(fields_for(ws.task,witness(ws.task)),action=["course_check"],workspace=[ws.token]))
        evidence=self.game.course.evidence(ws.lesson,ws.stage)
        self.assertEqual(evidence.fresh_first_attempts,1)
        self.assertEqual(evidence.fresh_unaided,0)
        with self.assertRaisesRegex(ValueError,"another tab"):
            self.game.action(dict(fields_for(ws.task,witness(ws.task)),action=["course_check"],workspace=[old_token]))
        self.assertEqual(evidence.attempts,1)
        self.action("course_new")
        self.assertNotEqual(self.game.workspace.assessment.mathematical_key,instance.mathematical_key)
        self.assertEqual(self.game.course.evidence(ws.lesson,ws.stage).fresh_first_attempts,1)

    def test_all_authored_and_pilot_pages_render_without_leaking_hidden_answers(self):
        with patch.object(self.game,"persist"):
            for l in self.game.lessons.values():
                for stage in TASK_STAGES:
                    ws=self.game.open_course(l.id,stage,authored=True)
                    html=response_controls(ws)
                    self.assertNotIn('data-answer',html)
                if l.id in BINDINGS:
                    for stage in ("independent","application","retention"):
                        ws=self.game.open_course(l.id,stage)
                        self.assertTrue(response_controls(ws))

    def test_external_save_changes_are_not_overwritten(self):
        self.game.persist()
        other=SaveStore(self.path)
        data=other.load()
        data["stars"]=77
        other.write(data)
        with self.assertLogs(level="ERROR"):
            self.game.persist()
        self.assertIn("NOT saved",self.game.notice)
        self.assertEqual(SaveStore(self.path).load()["stars"],77)

    def test_story_response_and_model_help_survive_restart(self):
        self.game.start_story(0)
        s=self.game.story
        previous=s.question_id
        self.action("story_skip",question=s.question_id)
        self.assertNotEqual(s.question_id,previous)
        self.assertEqual((s.story_progress,s.attempts,self.game.saved["stars"]),(0,0,0))
        self.assertEqual(sum(skill.questions for skill in self.game.learner.skills.values()),0)
        self.action("story_hint",question=s.question_id)
        self.action("story_answer",question=s.question_id,answer=s.question.answer)
        self.assertIn("Correct.",self.game.message)
        restored=BrowserGame(self.path)
        progress=restored.learner.progress(ma.skill_key(0,s.question.skill))
        self.assertEqual(progress.questions,1)
        self.assertEqual(progress.independent_correct,0)
        html=render_page(restored,"/parent",{})
        self.assertIn("First-attempt correct",html)
        self.assertIn("Sample weight:",html)
        self.assertIn("not a probability of mastery",html)

    def test_non_drag_block_and_fraction_models_preserve_values_and_assistance(self):
        self.game.start_story(1)
        story=self.game.story
        story.question=replace(story.question,interaction=BaseTenSpec(ones=10,maximum=99),fraction_interaction=None)
        self.action("story_tools",question=story.question_id)
        self.action("tool_group",question=story.question_id,unit=1)
        self.assertEqual((self.game.blocks.count(10),self.game.blocks.count(1)),(1,0))
        self.action("tool_split",question=story.question_id,unit=10)
        self.assertEqual(self.game.blocks.total,10)
        self.action("tool_count",question=story.question_id,unit=1,count=34)
        self.assertEqual(self.game.blocks.total,34)
        with self.assertRaises(ValueError):
            self.action("tool_count",question=story.question_id,unit=10,count=99)
        self.assertEqual(self.game.blocks.total,34)
        self.assertIn("/model.png",render_page(self.game,"/tools",{}))
        self.assertTrue(self.game.diagram(model=True).startswith(b"\x89PNG"))
        self.action("story_answer",question=story.question_id,answer=story.question.answer)
        self.assertEqual(self.game.learner.progress(ma.skill_key(1,story.question.skill)).independent_correct,0)
        self.game.start_story(3)
        story=self.game.story
        story.question=replace(story.question,interaction=None,
            fraction_interaction=FractionStripSpec(FractionStrip(1,2),FractionStrip(2,4),(2,4,8)))
        self.action("story_tools",question=story.question_id)
        self.action("tool_parts",question=story.question_id,row=0,denominator=8)
        self.assertEqual(self.game.strips.strip(0).value,Fraction(1,2))
        self.assertIn("filled, filled, filled, filled, empty",render_page(self.game,"/tools",{}))
        self.action("tool_count",question=story.question_id,row=0,numerator=6)
        self.assertEqual(self.game.strips.relation,">")

    def test_saved_settings_apply_across_every_route(self):
        self.action("settings",text_scale=2,high_contrast="on",reduce_motion="on",simple_layout="on",
                    readable_font="on",captions_enabled="on",narration_enabled="on",speech_volume=.4,speech_rate=.8)
        restored=BrowserGame(self.path)
        for path in ("/","/story","/academy","/expeditions","/parent","/settings","/help"):
            html=render_page(restored,path,{})
            self.assertIn('class="contrast reduce-motion simple readable"',html)
            self.assertIn('data-speech-volume="0.4"',html)
            self.assertIn("/preferences.css",html)
            self.assertNotRegex(html,r"<[^>]*\bautoplay")

    def test_local_profiles_keep_existing_story_academy_and_settings_separate(self):
        self.game.start_story(0)
        story = self.game.story
        self.action("story_answer", question=story.question_id, answer=story.question.answer)
        ws = self.game.open_course("K.OA.A.1", "guided", authored=True)
        self.game.action(dict(fields_for(ws.task, witness(ws.task)), action=["course_check"], workspace=[ws.token]))
        self.action("settings",text_scale=2,high_contrast="on",reduce_motion="",simple_layout="",
                    readable_font="",captions_enabled="on",narration_enabled="",speech_volume=1,speech_rate=1)
        old_context = self.game.profile_context
        identifier = self.game.classroom.create("Learner A")
        self.game.select_profile(identifier)
        self.assertNotEqual(old_context, self.game.profile_context)
        self.assertEqual(self.game.profile_name, "Learner A")
        self.assertFalse(self.game.learner.skills)
        self.assertFalse(self.game.course.records)
        self.assertEqual(self.game.settings.text_scale, 1)
        self.assertIsNone(self.game.story)
        self.assertIsNone(self.game.workspace)
        self.game.start_story(1)
        story2 = self.game.story
        self.action("story_answer", question=story2.question_id, answer=story2.question.answer)
        fresh = self.game.open_course("3.OA.A.1", "independent")
        self.assertIsNotNone(fresh.assessment)
        self.game.action(dict(fields_for(fresh.task, witness(fresh.task)), action=["course_check"], workspace=[fresh.token]))
        overview = render_page(self.game, "/profiles", {})
        self.assertIn("Default learner", overview)
        self.assertIn("Learner A", overview)
        self.assertIn('<th scope="row">Default learner</th><td>1</td><td>1</td><td>1</td>', overview)
        self.assertIn('<th scope="row">Learner A</th><td>0</td><td>0</td><td>0</td>', overview)
        restored = BrowserGame(self.path)
        self.assertEqual(restored.profile_id, "default")
        self.assertEqual(restored.settings.text_scale, 2)
        self.assertEqual(sum(p.questions for p in restored.learner.skills.values()), 1)
        self.assertTrue(restored.course.records)
        restored.select_profile(identifier)
        self.assertEqual(sum(p.questions for p in restored.learner.skills.values()), 1)
        self.assertIn("3.OA.A.1", restored.course.records)
        self.assertNotIn("K.OA.A.1", restored.course.records)
        self.assertEqual(restored.course.evidence(fresh.lesson, "independent").fresh_unaided, 1)
        self.assertEqual(restored.settings.text_scale, 1)

    def test_profile_errors_and_backup_are_visible_without_overwriting_progress(self):
        classroom = LocalClassroom(self.path)
        with self.assertRaises(ValueError):
            classroom.create("   ")
        with self.assertRaises(ValueError):
            classroom.path("../save")
        identifier = classroom.create("Reader")
        with self.assertRaises(ValueError):
            classroom.create("reader")
        store, data, _ = classroom.load(identifier)
        store.write(data)
        store.path.unlink()
        self.assertIn(identifier, [p.identifier for p in classroom.profiles()])
        recovered, _, _ = classroom.load(identifier)
        self.assertTrue(recovered.recovered)
        store.backup.write_text("{", encoding="utf-8")
        with self.assertLogs(level="ERROR"):
            html = render_page(self.game, "/profiles", {})
        self.assertIn("Unable to load saved evidence", html)
        self.game.persist()
        other = SaveStore(self.path)
        changed = other.load()
        changed["stars"] = 99
        other.write(changed)
        with self.assertLogs(level="ERROR"):
            self.game.persist()
        with self.assertRaisesRegex(ValueError, "not safely saved"):
            self.game.select_profile(identifier)
        self.assertEqual(self.game.profile_id, "default")
        self.assertEqual(SaveStore(self.path).load()["stars"], 99)

    def test_clear_results_preserves_identity_preferences_and_other_players(self):
        identifier = self.game.classroom.create("Reader")
        self.game.start_story(0)
        story_session = self.game.story
        self.action("story_answer", question=story_session.question_id, answer=story_session.question.answer)
        ws = self.game.open_course("K.OA.A.1", "guided", authored=True)
        self.game.action(dict(fields_for(ws.task, witness(ws.task)), action=["course_check"], workspace=[ws.token]))
        self.assertTrue(self.game.learner.skills)
        self.assertTrue(self.game.course.records)
        self.game.saved["stars"] = 12
        self.game.settings = AccessibilitySettings(text_scale=2)
        self.game.persist()
        other_store, other, _ = self.game.classroom.load(identifier)
        other["stars"] = 7
        other_store.write(other)
        self.game.clear_profile_results(identifier)
        _, cleared, name = self.game.classroom.load(identifier)
        self.assertEqual((name, cleared["stars"]), ("Reader", 0))
        self.assertEqual(self.game.saved["stars"], 12)
        old_context = self.game.profile_context
        self.game.story = ma.MathSession(grade=0, seed=3)
        self.game.clear_profile_results("default")
        self.assertEqual(self.game.saved["stars"], 0)
        self.assertEqual(self.game.settings.text_scale, 2)
        self.assertFalse(self.game.learner.skills)
        self.assertFalse(self.game.course.records)
        self.assertFalse(self.game.expeditions.skills)
        self.assertIsNone(self.game.story)
        self.assertIsNone(self.game.workspace)
        self.assertNotEqual(self.game.profile_context, old_context)
        self.assertEqual(SaveStore(self.path).load()["stars"], 0)
        self.assertTrue(self.game.store.backup.exists())

    def test_clear_active_results_rejects_stale_saves(self):
        other = SaveStore(self.path)
        data = other.load()
        data["stars"] = 99
        other.write(data)
        with self.assertRaises(SaveError):
            self.game.clear_profile_results("default")
        self.assertEqual(SaveStore(self.path).load()["stars"], 99)


class BrowserHTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.server=BrowserServer(("127.0.0.1",0),BrowserGame(Path(self.temp.name)/"save.json"))
        self.recovery = self.server.security.initialize("test password 123", "123456")
        thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.port=self.server.server_port
        self.launch_cookie=f"tony_session={self.server.session_key}"
        status, headers, _ = self.request("POST", "/security",
            {"action":"learner_login","profile":"default","pin":"123456"},
            {"Cookie":self.launch_cookie,"Origin":f"http://127.0.0.1:{self.port}",
             "Content-Type":"application/x-www-form-urlencoded"})
        self.assertEqual(status, 303)
        self.cookie = self.launch_cookie + "; " + headers["Set-Cookie"].split(";")[0]

    def request(self,method,path,fields=None,headers=None):
        conn=http.client.HTTPConnection("127.0.0.1",self.port,timeout=10)
        self.addCleanup(conn.close)
        conn.request(method,path,body=urlencode(fields or {}),headers=headers or {})
        response=conn.getresponse()
        return response.status,dict(response.getheaders()),response.read().decode()

    def test_session_exchange_origin_checks_and_no_remote_resources(self):
        self.assertEqual(self.request("GET","/")[0],403)
        status,headers,_=self.request("GET","/?key="+self.server.session_key)
        self.assertEqual(status,303)
        self.assertIn("HttpOnly",headers["Set-Cookie"])
        self.assertEqual(headers["Location"],"/")
        self.assertEqual(self.request("GET","/parent",headers={"Cookie":self.launch_cookie})[0],303)
        self.assertEqual(self.request("GET","/profiles",headers={"Cookie":self.cookie})[0],303)
        status,headers,html=self.request("GET","/",headers={"Cookie":self.cookie})
        self.assertEqual(status,200)
        self.assertIn("frame-ancestors 'none'",headers["Content-Security-Policy"])
        self.assertNotIn('src="http',html)
        self.assertEqual(self.request("POST","/action",{"action":"story_start","grade":"0"},{"Cookie":self.cookie})[0],403)
        status,_,_=self.request("POST","/action",{"action":"story_start","grade":"0","profile_context":self.server.game.profile_context},
                               {"Cookie":self.cookie,"Origin":f"http://127.0.0.1:{self.port}","Content-Type":"application/x-www-form-urlencoded"})
        self.assertEqual(status,303)
        self.assertEqual(self.request("GET","/story",headers={"Cookie":self.cookie})[0],200)
        self.assertEqual(self.request("POST","/timing",{"question":"expired","paused":"true"},
            {"Cookie":self.cookie,"Origin":f"http://127.0.0.1:{self.port}","Content-Type":"application/x-www-form-urlencoded"})[0],409)
        self.assertEqual(self.server.game.message,"")
        self.server.game.story.question=ma.generate_question(0,random.Random(1),skill="Count Objects")
        connection=http.client.HTTPConnection("127.0.0.1",self.port,timeout=10)
        self.addCleanup(connection.close)
        connection.request("GET","/diagram.png",headers={"Cookie":self.cookie})
        response=connection.getresponse()
        self.assertEqual(response.status,200)
        self.assertTrue(response.read().startswith(b"\x89PNG"))

    def test_stale_tabs_cannot_record_actions_or_study_for_another_learner(self):
        headers = {"Cookie":self.cookie,"Origin":f"http://127.0.0.1:{self.port}",
                   "Content-Type":"application/x-www-form-urlencoded"}
        old = self.server.game.profile_context
        stale_lesson = "/lesson?" + urlencode({"id":"K.OA.A.1","stage":"teaching","profile_context":old})
        status, login_headers, _ = self.request("POST", "/security",
                                               {"action":"teacher_login","password":"test password 123"}, headers)
        self.assertEqual(status, 303)
        headers["Cookie"] += "; " + login_headers["Set-Cookie"].split(";")[0]
        status, _, _ = self.request("POST", "/security",
            {"action":"profile_create","name":"Learner B","pin":"654321","profile_context":old}, headers)
        self.assertEqual(status, 303)
        identifier = next(p.identifier for p in self.server.game.classroom.profiles() if p.name == "Learner B")
        status, login_headers, _ = self.request("POST", "/security",
            {"action":"learner_login","profile":identifier,"pin":"654321"}, headers)
        self.assertEqual(status, 303)
        headers["Cookie"] = self.launch_cookie + "; " + login_headers["Set-Cookie"].split(";")[0]
        self.assertNotEqual(old, self.server.game.profile_context)
        status, _, body = self.request("POST", "/action",
                                       {"action":"story_start","grade":"0","profile_context":old}, headers)
        self.assertEqual(status, 400)
        self.assertIn("learner changed", body)
        self.assertIsNone(self.server.game.story)
        self.assertEqual(self.request("GET", stale_lesson, headers={"Cookie":headers["Cookie"]})[0], 400)
        self.assertFalse(self.server.game.course.study)
        self.assertEqual(self.request("POST", "/timing",
            {"question":"expired","paused":"true","profile_context":old}, headers)[0], 409)

    def test_teacher_and_learner_access_pin_reset_and_recovery(self):
        headers = {"Cookie":self.cookie,"Origin":f"http://127.0.0.1:{self.port}",
                   "Content-Type":"application/x-www-form-urlencoded"}
        context = self.server.game.profile_context
        self.assertEqual(self.request("POST", "/security",
            {"action":"pin_reset","profile":"default","replacement_pin":"222222","profile_context":context}, headers)[0], 400)
        self.assertEqual(self.request("POST", "/security",
            {"action":"learner_login","profile":"default","pin":"999999"}, headers)[0], 400)
        status, login_headers, _ = self.request("POST", "/security",
            {"action":"teacher_login","password":"test password 123"}, headers)
        self.assertEqual(status, 303)
        teacher_cookie = login_headers["Set-Cookie"].split(";")[0]
        headers["Cookie"] += "; " + teacher_cookie
        self.assertEqual(self.request("GET", "/profiles", headers={"Cookie":headers["Cookie"]})[0], 200)
        self.assertEqual(self.request("POST", "/security",
            {"action":"pin_reset","profile":"default","replacement_pin":"222222","profile_context":context}, headers)[0], 303)
        self.assertEqual(self.request("GET", "/parent", headers={"Cookie":self.cookie})[0], 303)
        self.assertEqual(self.request("POST", "/security",
            {"action":"learner_login","profile":"default","pin":"123456"}, headers)[0], 400)
        status, fresh, _ = self.request("POST", "/security",
            {"action":"learner_login","profile":"default","pin":"222222"}, headers)
        self.assertEqual(status, 303)
        learner_cookie = self.launch_cookie + "; " + fresh["Set-Cookie"].split(";")[0]
        status, _, html = self.request("POST", "/security",
            {"action":"recover","code":self.recovery,"password":"new password 456","confirm":"new password 456"}, headers)
        self.assertEqual(status, 200)
        self.assertIn("Recovery code:", html)
        self.assertEqual(self.request("GET", "/profiles", headers={"Cookie":self.launch_cookie+"; "+teacher_cookie})[0], 303)
        self.assertEqual(self.request("GET", "/parent", headers={"Cookie":learner_cookie})[0], 200)
        self.assertEqual(self.request("POST", "/security",
            {"action":"recover","code":self.recovery,"password":"new password 789","confirm":"new password 789"}, headers)[0], 400)

    def test_clear_results_requires_teacher_and_confirmation_and_locks_active_learner(self):
        game = self.server.game
        game.saved["stars"] = 9
        game.persist()
        context = game.profile_context
        headers = {"Cookie":self.cookie,"Origin":f"http://127.0.0.1:{self.port}",
                   "Content-Type":"application/x-www-form-urlencoded"}
        fields = {"action":"clear_results","profile":"default","confirm":"RESET","profile_context":context}
        self.assertEqual(self.request("POST", "/security", fields, headers)[0], 400)
        status, response, _ = self.request("POST", "/security",
            {"action":"teacher_login","password":"test password 123"}, headers)
        self.assertEqual(status, 303)
        headers["Cookie"] += "; " + response["Set-Cookie"].split(";")[0]
        status, _, body = self.request("POST", "/security", dict(fields, confirm="no"), headers)
        self.assertEqual(status, 400)
        self.assertIn('href="/profiles#feedback"', body)
        self.assertNotIn("previous answer has not been graded", body)
        self.assertEqual(SaveStore(game.store.path).load()["stars"], 9)
        self.assertEqual(self.request("POST", "/security", fields, headers)[0], 303)
        self.assertEqual(SaveStore(game.store.path).load()["stars"], 0)
        self.assertEqual(self.request("GET", "/parent", headers={"Cookie":self.cookie})[0], 303)
        self.assertNotEqual(game.profile_context, context)
        self.assertTrue(self.server.security.verify_pin("default", "123456"))
        self.assertEqual(self.request("POST", "/security", fields, headers)[0], 400)

    def test_failed_pin_attempts_are_temporarily_limited(self):
        headers = {"Cookie":self.launch_cookie,"Origin":f"http://127.0.0.1:{self.port}",
                   "Content-Type":"application/x-www-form-urlencoded"}
        for _ in range(5):
            self.assertEqual(self.request("POST", "/security",
                {"action":"learner_login","profile":"default","pin":"999999"}, headers)[0], 400)
        status, _, text = self.request("POST", "/security",
            {"action":"learner_login","profile":"default","pin":"123456"}, headers)
        self.assertEqual(status, 400)
        self.assertIn("Too many attempts", text)
        self.server.failures["pin"] = [time.monotonic()-61] * 5
        self.assertEqual(self.request("POST", "/security",
            {"action":"learner_login","profile":"default","pin":"123456"}, headers)[0], 303)

    def test_external_credential_change_revokes_existing_sessions(self):
        headers = {"Cookie":self.cookie,"Origin":f"http://127.0.0.1:{self.port}",
                   "Content-Type":"application/x-www-form-urlencoded"}
        status, response, _ = self.request("POST", "/security",
            {"action":"teacher_login","password":"test password 123"}, headers)
        self.assertEqual(status, 303)
        teacher = self.launch_cookie + "; " + response["Set-Cookie"].split(";")[0]
        self.server.security.set_pin("default", "555555")
        self.assertEqual(self.request("GET", "/parent", headers={"Cookie":self.cookie})[0], 303)
        self.assertEqual(self.request("GET", "/profiles", headers={"Cookie":teacher})[0], 303)

    def test_teacher_signout_and_expiry_revoke_copied_cookie(self):
        headers = {"Cookie":self.cookie,"Origin":f"http://127.0.0.1:{self.port}",
                   "Content-Type":"application/x-www-form-urlencoded"}
        status, response, _ = self.request("POST", "/security",
            {"action":"teacher_login","password":"test password 123"}, headers)
        self.assertEqual(status, 303)
        teacher = response["Set-Cookie"].split(";")[0]
        headers["Cookie"] += "; " + teacher
        self.assertEqual(self.request("GET", "/profiles", headers={"Cookie":headers["Cookie"]})[0], 200)
        self.assertEqual(self.request("POST", "/security", {"action":"teacher_logout"}, headers)[0], 303)
        self.assertEqual(self.request("GET", "/profiles", headers={"Cookie":headers["Cookie"]})[0], 303)
        status, response, _ = self.request("POST", "/security",
            {"action":"teacher_login","password":"test password 123"}, headers)
        self.assertEqual(status, 303)
        token = response["Set-Cookie"].split(";")[0].split("=")[1]
        expiry, revision = self.server.teacher_sessions[token]
        self.server.teacher_sessions[token] = (time.monotonic()-1, revision)
        self.assertGreater(expiry, time.monotonic())
        self.assertEqual(self.request("GET", "/profiles",
            headers={"Cookie":self.launch_cookie+"; tony_teacher="+token})[0], 303)

    def test_insecure_lan_requires_explicit_opt_in(self):
        result = subprocess.run([sys.executable, "web_game.py", "--host", "0.0.0.0"],
                                capture_output=True, text=True, timeout=15, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--allow-insecure-lan", result.stderr)


class BrowserSetupHTTPTests(unittest.TestCase):
    def test_first_run_setup_and_recovery_do_not_erase_legacy_progress(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "legacy.json"
            game = BrowserGame(path)
            game.saved["stars"] = 9
            game.persist()
            server = BrowserServer(("127.0.0.1",0), game)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            port = server.server_port
            cookie = f"tony_session={server.session_key}"
            headers = {"Cookie":cookie, "Origin":f"http://127.0.0.1:{port}",
                       "Content-Type":"application/x-www-form-urlencoded"}
            def request(method, route, fields=None):
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                try:
                    conn.request(method, route, body=urlencode(fields or {}), headers=headers)
                    response = conn.getresponse()
                    return response.status, response.read().decode()
                finally:
                    conn.close()
            status, body = request("GET", "/access")
            self.assertEqual(status, 200)
            self.assertIn("Set up classroom access", body)
            self.assertIn('minlength="7"', body)
            status, body = request("POST", "/security", {"action":"setup","password":"abc123",
                                                        "confirm":"abc123","pin":"123456"})
            self.assertEqual(status, 400)
            self.assertIn('href="/access"', body)
            status, body = request("POST", "/security", {"action":"setup","password":"abc1234",
                                                        "confirm":"abc1234","pin":"123456"})
            self.assertEqual(status, 200)
            match = re.search(r"<code>([^<]+)</code>", body)
            self.assertIsNotNone(match)
            code = match.group(1)
            self.assertEqual(SaveStore(path).load()["stars"], 9)
            self.assertEqual(request("POST", "/security", {"action":"setup","password":"teacher password test",
                "confirm":"teacher password test","pin":"123456"})[0], 400)
            self.assertEqual(request("POST", "/security", {"action":"recover","code":code,
                "password":"replacement password","confirm":"replacement password"})[0], 200)
            self.assertEqual(request("POST", "/security", {"action":"recover","code":code,
                "password":"replacement password","confirm":"replacement password"})[0], 400)
            self.assertEqual(SaveStore(path).load()["stars"], 9)
            server.security.path.write_text("{", encoding="utf-8")
            status, body = request("GET", "/access")
            self.assertEqual(status, 400)
            self.assertNotIn("Set up classroom access", body)


if __name__=="__main__":
    unittest.main()
