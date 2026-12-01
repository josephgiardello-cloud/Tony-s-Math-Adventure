from dataclasses import replace
from fractions import Fraction
import http.client
from pathlib import Path
import random
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from accessibility import AccessibilitySettings
from accessible_math import describe_visual, fraction_input, math_markup
from curriculum.assessments import BINDINGS
from curriculum.course import TASK_STAGES
from curriculum.quality import witness
from learning import CATALOG
from manipulatives import BaseTenSpec, FractionStrip, FractionStripSpec
import math_adventure as ma
from storage import SaveStore, new_save, validate_save
from web_game import BrowserGame, BrowserServer
from web_views import render_page, response_controls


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
    elif task.kind == "bars":
        fields.update((f"height{i}",[str(v)]) for i,v in enumerate(response.heights))
    elif task.kind == "sequence":
        fields["sequence"]=[",".join(str(n) for n in response.sequence)]
    return fields


class AccessibilityPreferencesTests(unittest.TestCase):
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
        self.assertIn("First-attempt correct",render_page(restored,"/parent",{}))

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


class BrowserHTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.server=BrowserServer(("127.0.0.1",0),BrowserGame(Path(self.temp.name)/"save.json"))
        thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.port=self.server.server_port
        self.cookie=f"tony_session={self.server.session_key}"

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
        status,headers,html=self.request("GET","/",headers={"Cookie":self.cookie})
        self.assertEqual(status,200)
        self.assertIn("frame-ancestors 'none'",headers["Content-Security-Policy"])
        self.assertNotIn('src="http',html)
        self.assertEqual(self.request("POST","/action",{"action":"story_start","grade":"0"},{"Cookie":self.cookie})[0],403)
        status,_,_=self.request("POST","/action",{"action":"story_start","grade":"0"},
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


if __name__=="__main__":
    unittest.main()
