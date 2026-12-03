"""Local semantic browser interface. Run ``py web_game.py``; no cloud service."""
from __future__ import annotations

import argparse
import copy
from dataclasses import dataclass, field
from fractions import Fraction
import hashlib
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import ipaddress
import logging
from pathlib import Path
import secrets
import threading
import time
from urllib.parse import parse_qs, urlencode, urlsplit

from accessibility import AccessibilitySettings
from accessible_math import checked_math_input, fraction_input
from classroom import LocalClassroom
from classroom_security import ClassroomSecurity, validate_pin
from course_progress import CourseProgress
from curriculum.assessments import Assessment, binding_for, PARAMETER_STAGES
from curriculum.course import CourseLesson, Response, STAGES, TASK_STAGES, Task, check, incorrect_feedback, load_course
from curriculum.derivations import SolutionStep
from curriculum.skill_engine import explain_challenge
from diagnostics import ARRAY_SKILL, OPERATION_STATUS_TEXT, diagnostic_text
from expeditions import ExpeditionProgress, LOCATION_BY_KEY
from learner_intelligence import LearnerIntelligence
from learning import LearnerProfile
import math_adventure as ma
import pygame
import game_ui
from manipulatives import BaseTenBoard, FractionStripBoard
from storage import SaveError, SaveStore, new_save

ROOT = Path(__file__).resolve().parent
DEFAULT_SAVE = Path.home() / ".tonys_math_adventure.json"
Fields = dict[str, list[str]]


def value(fields: Fields, key: str, default: str = "") -> str:
    values = fields.get(key, [default])
    if len(values) != 1 or len(values[0]) > 6000:
        raise ValueError(f"Invalid {key} field")
    return values[0]


def number(fields: Fields, key: str, low: int, high: int, default: str = "") -> int:
    text = value(fields, key, default)
    if not text.lstrip("-").isdigit() or len(text) > 12 or not low <= int(text) <= high:
        raise ValueError(f"{key} must be a whole number between {low} and {high}")
    return int(text)


@dataclass
class CourseWorkspace:
    lesson: CourseLesson
    stage: str
    authored: bool = False
    assessment: Assessment | None = None
    response: Response = field(default_factory=Response)
    solved: bool = False
    token: str = field(default_factory=lambda: secrets.token_urlsafe(24))
    solution_steps: tuple[SolutionStep, ...] = ()

    @property
    def task(self) -> Task:
        return self.assessment.task if self.assessment is not None else self.lesson.task(self.stage)

    def reset(self) -> None:
        task = self.task
        self.response = Response(entries=[""]*(2 if task.solution_relation else len(task.answers)), heights=[0]*len(task.heights),
                                 columns=1 if task.dynamic_grid else task.columns,
                                 rows=1 if task.dynamic_grid else task.rows,
                                 denominator=1 if task.partition else task.denominator)
        if task.kind == "box_plot":
            self.response.positions = [Fraction(task.minimum)]*5
        self.solved = False
        self.solution_steps = ()
        self.token = secrets.token_urlsafe(24)


class BrowserGame:
    def __init__(self, path: Path = DEFAULT_SAVE):
        self.classroom = LocalClassroom(path)
        self.profile_id = "default"
        self.profile_name = "Default learner"
        self.profile_context = secrets.token_urlsafe(24)
        self.persistence_failed = False
        self.store = SaveStore(path)
        self.notice = ""
        try:
            self.saved = self.store.load()
            self.notice = self.store.notice
        except SaveError as error:
            logging.error("Browser progress cannot be loaded: %s", error)
            self.persistence_failed = True
            self.saved = new_save()
            self.notice = f"Practice is in memory only. {error}"
        self.signature = self.disk_signature()
        self.story: ma.MathSession | None = None
        self.lessons = {lesson.id: lesson for lesson in load_course()}
        self.learner = LearnerProfile.from_data(self.saved["learning"])
        self.course = CourseProgress.from_data(self.saved["course"])
        self.expeditions = ExpeditionProgress.from_data(self.saved["expeditions"])
        self.settings = AccessibilitySettings.from_data(self.saved["accessibility"])
        self.workspace: CourseWorkspace | None = None
        self.blocks: BaseTenBoard | None = None
        self.strips: FractionStripBoard | None = None
        self.message = ""
        self.error = False
        self.lock = threading.RLock()
        self.write_conflict = False
        self.chapter_saved = False

    def disk_signature(self) -> bytes | None:
        try:
            return hashlib.sha256(self.store.path.read_bytes()).digest()
        except FileNotFoundError:
            return None

    def intelligence(self) -> LearnerIntelligence:
        return LearnerIntelligence(self.learner, self.course, tuple(self.lessons.values()))

    def persist(self) -> None:
        self.expeditions.refresh(self.intelligence().reward_targets())
        if self.story is not None and self.story.mission is not None:
            missions = self.saved.get("station_missions")
            if not isinstance(missions, dict):
                raise ValueError("Invalid Station Delivery checkpoints")
            missions = dict(missions)
            route = self.story.mission.route
            if self.story.chapter_complete:
                missions.pop(route, None)
            else:
                missions[route] = self.story.station_checkpoint()
            self.saved["station_missions"] = missions
        self.saved.update(learning=self.learner.to_data(), course=self.course.to_data(),
                          expeditions=self.expeditions.to_data(), accessibility=self.settings.to_data())
        try:
            if self.write_conflict or self.disk_signature() != self.signature:
                self.write_conflict = True
                raise SaveError("Another instance changed this save. Close other game windows and restart this server; "
                                "this window's new results are in memory only.")
            self.store.write(self.saved)
            self.signature = self.disk_signature()
            self.notice = self.store.notice
            self.persistence_failed = False
        except (SaveError, OSError) as error:
            logging.error("Browser progress was not saved: %s", error)
            self.persistence_failed = True
            self.notice = f"Progress is NOT saved. {error}"

    def select_profile(self, identifier: str) -> None:
        if self.persistence_failed:
            raise ValueError(f"Current progress is not safely saved. Resolve the save notice before switching learners. {self.notice}")
        store, data, name = self.classroom.load(identifier)
        self.store, self.saved = store, data
        self.profile_id, self.profile_name = identifier, name
        self.signature = self.disk_signature()
        self.learner = LearnerProfile.from_data(data["learning"])
        self.course = CourseProgress.from_data(data["course"])
        self.expeditions = ExpeditionProgress.from_data(data["expeditions"])
        self.settings = AccessibilitySettings.from_data(data["accessibility"])
        self.story = None
        self.workspace = None
        self.blocks = None
        self.strips = None
        self.chapter_saved = self.write_conflict = False
        self.notice = store.notice
        self.profile_context = secrets.token_urlsafe(24)

    def clear_profile_results(self, identifier: str) -> None:
        if self.persistence_failed:
            raise ValueError(f"Current progress is not safely saved. Resolve the save notice before clearing results. {self.notice}")
        if identifier == self.profile_id:
            self.classroom.clear_results(self.store, self.saved)
            self.select_profile(identifier)
        else:
            store, data, _ = self.classroom.load(identifier)
            self.classroom.clear_results(store, data)

    def open_course(self, key: str, stage: str, authored: bool = False, new: bool = False) -> CourseWorkspace:
        if key not in self.lessons or stage not in STAGES:
            raise ValueError("Choose an existing lesson and instructional stage")
        if self.story is not None:
            self.story.pause_timing()
        self.workspace = CourseWorkspace(self.lessons[key], stage, authored)
        ws = self.workspace
        if stage in TASK_STAGES:
            if not authored and stage in PARAMETER_STAGES:
                try:
                    ws.assessment = self.course.offer(ws.lesson, stage, new=new)
                except ValueError as error:
                    logging.warning("Fresh browser form unavailable: %s", error)
                    self.message, self.error = f"{error} Showing fixed authored practice.", True
            ws.reset()
        else:
            episode = self.course.operation_episode(ws.lesson)
            pending = stage == "teaching" and episode is not None and episode.status == "instruction"
            self.course.viewed(ws.lesson, stage)
            if stage == "teaching":
                if pending and episode is not None and episode.status == "unavailable":
                    self.message, self.error = OPERATION_STATUS_TEXT["unavailable"], True
        self.persist()
        return ws

    def course_url(self) -> str:
        if self.workspace is None:
            return "/academy"
        ws = self.workspace
        return "/lesson?" + urlencode({"id": ws.lesson.id, "stage": ws.stage, "authored": int(ws.authored),
                                       "profile_context": self.profile_context})

    def read_response(self, fields: Fields) -> Response:
        ws = self.workspace
        if ws is None:
            raise ValueError("Open a lesson first")
        task, old = ws.task, ws.response
        result = copy.deepcopy(old)
        if task.kind == "entry":
            result.entries = [checked_math_input(value(fields, f"entry{i}")) for i in range(len(task.answers))]
        elif task.kind == "select":
            indices = fields.get("selected", [])
            if len(indices)>8 or any(not x.isdigit() or not 0 <= int(x)<len(task.cards) for x in indices):
                raise ValueError("Select valid cards")
            result.indices = [int(x) for x in indices]
            if len(set(result.indices)) != len(result.indices):
                raise ValueError("A card cannot be selected twice")
        elif task.kind == "order":
            ranks = [number(fields, f"rank{i}", 0, len(task.cards), "0") for i in range(len(task.cards))]
            chosen = [(rank, i) for i, rank in enumerate(ranks) if rank]
            if len({rank for rank, _ in chosen}) != len(chosen):
                raise ValueError("Use each order position only once; use 0 for an unused card")
            if sorted(rank for rank, _ in chosen) != list(range(1, len(chosen)+1)):
                raise ValueError("Order positions must start at 1 without gaps")
            result.indices = [i for _, i in sorted(chosen)]
        elif task.kind == "tiles":
            result.cells = {}
            for y in range(old.rows):
                width = task.columns // task.strip_partitions[y] if task.strip_partitions else 1
                for x in range(0, old.columns, width):
                    color = number(fields, f"cell{x}_{y}", 0, len(task.counts), "0")
                    if color:
                        for column in range(x, x + width):
                            result.cells[column,y] = color
        elif task.kind == "plot":
            points: list[tuple[int,int]] = []
            for i in range(len(old.points)):
                points.append((number(fields, f"x{i}", task.bounds[0], task.bounds[1]),
                               number(fields, f"y{i}", task.bounds[2], task.bounds[3])))
            result.points = points
        elif task.kind in ("number_line", "dot_plot", "box_plot"):
            result.positions = [fraction_input(value(fields, f"position{i}")) for i in range(len(old.positions))]
            if any(not task.minimum <= p <= task.maximum or (p*old.denominator).denominator != 1 for p in result.positions):
                raise ValueError("Place values on a tick within the number-line bounds")
            if task.solution_relation:
                direction, endpoint = value(fields, "ray_direction"), value(fields, "ray_endpoint")
                if direction not in ("", "left", "right") or endpoint not in ("", "open", "closed"):
                    raise ValueError("Choose a valid ray direction and endpoint type")
                result.entries = [direction, endpoint]
        elif task.kind == "bars":
            result.heights = [number(fields, f"height{i}", 0, task.maximum) for i in range(len(task.labels))]
        elif task.kind == "sequence":
            raw = value(fields, "sequence")
            terms = [t for t in raw.replace(",", " ").split() if t]
            if len(terms)>120 or any(not t.lstrip("-").isdigit() or len(t)>20 for t in terms):
                raise ValueError("Enter up to 120 whole-number terms, separated by commas or spaces")
            result.sequence = [int(t) for t in terms]
        else:
            raise ValueError("This response mode is not implemented")
        return result

    def action(self, fields: Fields) -> str:
        command = value(fields, "action")
        self.message, self.error = "", False
        if command == "settings":
            data = self.settings.to_data()
            for key in ("high_contrast", "reduce_motion", "simple_layout", "readable_font", "captions_enabled", "narration_enabled"):
                data[key] = value(fields, key) == "on"
            for key in ("text_scale", "speech_volume", "speech_rate"):
                data[key] = float(value(fields, key))
            self.settings = AccessibilitySettings.from_data(data)
            self.persist()
            self.message = "Accessibility preferences applied across the browser interface."
            return "/settings#feedback"
        if command == "recommend":
            grade = number(fields, "grade", 0, 9)
            plan = self.intelligence().next_action(grade, time.time())
            if plan.source == "academy":
                self.open_course(plan.lesson_id, plan.stage)
                if not self.error:
                    self.message = plan.reason
                return self.course_url()+"#main"
            self.start_story(grade)
            assert self.story is not None
            if not (self.story.diagnostic_phase
                    or self.story.selection_reason.startswith("No fresh array follow-up")):
                self.story.practise_skill(plan.skill_key, plan.reason)
            return "/story#main"
        if command == "story_start":
            route = value(fields, "mission_route") or None
            load = number(fields, "mission_load", 12, 16, "16") if route is not None else 16
            self.start_story(number(fields, "grade", 0, 8), value(fields, "location") or None, route, load)
            return "/story#main"
        if command == "station_resume":
            self.resume_station(value(fields, "mission_route"))
            return "/story#main"
        if command.startswith("story_") or command.startswith("tool_"):
            return self.story_action(command, fields)
        if not command.startswith("course_") or self.workspace is None:
            raise ValueError("Unknown action")
        ws = self.workspace
        if not secrets.compare_digest(value(fields, "workspace"), ws.token):
            raise ValueError("This lesson changed in another tab. Reload the current lesson before submitting.")
        if ws.stage not in TASK_STAGES:
            raise ValueError("This is an instructional page, not an assessment")
        if command in ("course_new", "course_authored"):
            old = ws.assessment
            if binding_for(ws.lesson) is None or ws.stage not in PARAMETER_STAGES:
                raise ValueError("This stage has fixed authored examples only")
            self.open_course(ws.lesson.id, ws.stage, not ws.authored if command == "course_authored" else False,
                             new=command == "course_new")
            if command == "course_new" and old is not None and self.workspace.assessment == old:
                self.message = "No unseen mathematics remains. This is the same form, not new evidence."
            return self.course_url()+"#feedback"
        if command == "course_reset":
            ws.reset()
            self.message = "Construction cleared. The problem and any hint history are unchanged."
        else:
            if command in ("course_hint", "course_steps"):
                steps: tuple[SolutionStep, ...] = ()
                if command == "course_steps":
                    if ws.assessment is None:
                        raise ValueError("This authored example has no verified generated solution steps")
                    steps = explain_challenge(ws.lesson, ws.assessment)
                edit_error = ""
                try:
                    ws.response = self.read_response(fields)
                except ValueError as error:
                    logging.warning("Support requested with an incomplete construction: %s", error)
                    edit_error = f" The incomplete edit was not saved: {error}. Your prior construction is retained."
                self.course.help_used(ws.lesson, ws.stage, ws.assessment,
                                      kind="support_used" if command == "course_steps" else "hint_requested")
                self.course.studied(ws.lesson)
                if command == "course_steps":
                    ws.solution_steps = steps
                    self.message = "Solution steps shown below. This counts as help, not an unaided response." + edit_error
                else:
                    self.message = ws.task.hint + edit_error
                self.error = bool(edit_error)
            else:
                ws.response = self.read_response(fields)
            if command == "course_check":
                if ws.solved:
                    raise ValueError("This form is already checked. Choose New problem or Reset for repeated practice.")
                correct = check(ws.task, ws.response)
                attempt_id = self.course.next_attempt_id(ws.lesson, ws.stage, ws.assessment)
                record = self.course.record(ws.lesson, ws.stage, correct, ws.response,
                                            instance=ws.assessment, attempt_id=attempt_id)
                ws.solved = correct
                if correct:
                    self.message = "Correct. " + ws.task.explanation
                else:
                    feedback = incorrect_feedback(ws.task, ws.response)
                    self.course.studied(ws.lesson)
                    self.course.help_used(ws.lesson, ws.stage, ws.assessment, kind="feedback_shown")
                    self.message = feedback
                episode = self.course.operation_episode(ws.lesson)
                if episode is not None:
                    self.message += " " + diagnostic_text(episode)
                self.error = not correct
                if correct and ws.stage == "retention" and record.delayed_at != record.last_at:
                    self.message += " This was practice, not a delayed-retention check."
            elif command not in ("course_hint", "course_steps"):
                self.edit_model(command, fields, ws)
            ws.token = secrets.token_urlsafe(24)
        self.persist()
        return self.course_url()+"#feedback"

    def edit_model(self, command: str, fields: Fields, ws: CourseWorkspace) -> None:
        task, response = ws.task, ws.response
        if ws.solved:
            raise ValueError("Reset this completed construction before editing")
        if command == "course_partition":
            if task.dynamic_grid:
                columns, rows = number(fields, "columns", 1, 12), number(fields, "rows", 1, 10)
                response.columns, response.rows = columns, rows
                response.cells.clear()
            elif task.partition:
                response.denominator = number(fields, "parts", 1, 12)
                response.positions.clear()
            else:
                raise ValueError("This problem uses a fixed partition")
            self.message = "Partition changed; previous marks cleared."
        elif command == "course_add":
            if task.kind == "plot":
                if len(response.points)>=8:
                    raise ValueError("The workspace allows at most eight points")
                point = (number(fields, "new_x", task.bounds[0], task.bounds[1]),
                         number(fields, "new_y", task.bounds[2], task.bounds[3]))
                if point in response.points:
                    raise ValueError("That point is already placed")
                response.points.append(point)
            elif task.kind in ("number_line", "dot_plot"):
                position = fraction_input(value(fields, "new_position"))
                if not task.minimum <= position <= task.maximum or (position*response.denominator).denominator != 1:
                    raise ValueError("Choose a tick within the number-line range")
                if task.solution_relation:
                    response.positions.clear()
                if len(response.positions)>=(40 if task.kind == "dot_plot" else 8):
                    raise ValueError("The workspace's marker limit has been reached")
                if task.kind == "number_line" and position in response.positions:
                    raise ValueError("That marker is already placed")
                if task.kind == "dot_plot" and response.positions.count(position)>=8:
                    raise ValueError("At most eight observations can share one position")
                response.positions.append(position)
            else:
                raise ValueError("This workspace does not add point markers")
            self.message = "Point placed. Your construction is listed below."
        elif command == "course_remove":
            target = response.points if task.kind == "plot" else response.positions
            del target[number(fields, "remove", 0, len(target)-1)]
            self.message = "Selected point removed."
        elif command == "course_preview":
            self.message = "Construction updated. This is not a graded submission."
        else:
            raise ValueError("Unknown workspace action")

    def start_story(self, grade: int, location: str | None = None, mission_route: str | None = None,
                    mission_load: int = 16) -> None:
        if location is not None and (location not in LOCATION_BY_KEY or not self.expeditions.unlocked(LOCATION_BY_KEY[location])):
            raise ValueError("This optional expedition is not unlocked. Ordinary grade practice is always open.")
        self.story = ma.MathSession(grade=grade, learner=self.learner, location_id=location, mission_route=mission_route,
                                   mission_load=mission_load, selector=self.intelligence().select_story)
        self.workspace, self.blocks, self.strips = None, None, None
        self.chapter_saved = False
        progress = self.learner.skills.get(ARRAY_SKILL)
        if mission_route is not None or (grade == 2 and progress is not None and progress.diagnostics
                and progress.diagnostics[-1].status in ("probe", "retest")):
            self.persist()

    def resume_station(self, route: str) -> None:
        if self.persistence_failed:
            raise ValueError(f"Current progress is not safely saved. {self.notice}")
        missions = self.saved.get("station_missions")
        checkpoint = missions.get(route) if isinstance(missions, dict) else None
        if not isinstance(checkpoint, dict):
            raise ValueError("No saved Station Delivery mission for this route")
        self.story = ma.MathSession.resume_station(checkpoint, self.learner)
        self.workspace, self.blocks, self.strips = None, None, None
        self.chapter_saved = False
        self.persist()

    def story_action(self, command: str, fields: Fields) -> str:
        story = self.story
        if story is None or value(fields, "question") != story.question_id:
            raise ValueError("This story question is no longer active. Return to the current story.")
        q = story.question
        if command == "story_answer":
            answer = value(fields, "answer")
            if answer not in q.choices:
                raise ValueError("Choose one of this question's answer choices")
            result = story.submit(answer)
            if result == "ignored":
                raise ValueError("That answer was already checked; review the current feedback")
            if result == "correct":
                self.saved["stars"] = int(str(self.saved["stars"])) + story.last_stars
                self.message = "Correct. " + q.explanation + " " + story.story_line
            elif result == "retry":
                self.message, self.error = "Not yet. " + q.hint_for(answer) + " Try another choice when ready.", True
                story.record_feedback()
            else:
                self.message, self.error = f"Let's learn from this. The answer is {q.answer}. {q.explanation} No story progress was lost.", True
                story.record_feedback()
            if story.diagnostic_notice:
                self.message += " " + story.diagnostic_notice
            if story.chapter_complete and not self.chapter_saved:
                if story.mission is None:
                    worlds = copy.deepcopy(self.saved["worlds"])
                    if not isinstance(worlds, dict):
                        raise ValueError("Invalid saved world data")
                    previous = worlds.get(story.world["id"], {})
                    if not isinstance(previous, dict):
                        raise ValueError("Invalid saved chapter")
                    worlds[story.world["id"]] = {"best": max(int(str(previous.get("best",0))), story.chapter_rating),
                                                 "chapters": int(str(previous.get("chapters",0)))+1}
                    self.saved["worlds"] = worlds
                self.chapter_saved = True
        elif command == "story_hint":
            story.use_hint(kind="hint_requested")
            self.message = q.hint
        elif command == "story_skip":
            if story.solved:
                raise ValueError("Review this checked answer and use Continue story")
            if story.mission is not None:
                raise ValueError("This delivery depends on the current load. Use Hint or Learn, or restart the mission from Worlds.")
            previous_phase = story.diagnostic_phase
            story.next_question()
            if previous_phase or story.diagnostic_phase:
                self.persist()
            self.blocks, self.strips = None, None
            self.message = "Different problem. Skipping adds no answer attempt, reward or story progress; your existing progress is unchanged."
            return "/story#feedback"
        elif command == "story_next":
            if not story.solved:
                raise ValueError("Check this question first")
            previous_phase = story.diagnostic_phase
            if story.chapter_complete:
                story.start_next_chapter()
                self.chapter_saved = False
            else:
                story.next_question()
            if story.mission is not None or previous_phase or story.diagnostic_phase:
                self.persist()
            self.blocks, self.strips = None, None
            return "/story#main"
        elif command == "story_learn":
            story.use_hint(kind="lesson_opened")
            self.persist()
            linked = self.intelligence().linked(ma.skill_key(q.grade, q.skill))
            if not linked:
                self.message = "Browse the Academy for related instruction. This pending question is marked as assisted."
                return "/academy"
            self.open_course(linked[0].id, "teaching")
            return self.course_url()+"#main"
        elif command == "story_tools":
            if story.solved or (q.interaction is None and q.fraction_interaction is None):
                raise ValueError("This question has no active exploration mat")
            story.use_hint(kind="tool_opened")
            if q.interaction is not None and self.blocks is None:
                self.blocks = BaseTenBoard(q.interaction)
            if q.fraction_interaction is not None and self.strips is None:
                self.strips = FractionStripBoard(q.fraction_interaction)
            self.message = "Exploration is guided help, not a submitted answer."
            self.persist()
            return "/tools#main"
        elif command.startswith("tool_"):
            self.workshop_action(command, fields)
            self.persist()
            return "/tools#feedback"
        else:
            raise ValueError("Unknown story action")
        self.persist()
        return "/story#feedback"

    def workshop_action(self, command: str, fields: Fields) -> None:
        if self.blocks is not None:
            board = copy.deepcopy(self.blocks)
            unit = number(fields, "unit", 1, 100)
            if command == "tool_count":
                count = number(fields, "count", 0, board.spec.maximum)
                difference = count - board.count(unit)
                if board.total + difference*unit > board.spec.maximum:
                    raise ValueError("That construction exceeds this grade's mat limit")
                for _ in range(abs(difference)):
                    (board.add if difference>0 else board.remove)(unit)
            elif command == "tool_group":
                board.group(unit)
            elif command == "tool_split":
                board.split(unit)
            else:
                raise ValueError("Unknown block action")
            self.blocks = board
            self.message = f"Model updated: total {board.total}. No answer was submitted."
        elif self.strips is not None:
            row = number(fields, "row", 0, 1)
            if command == "tool_parts":
                self.strips.repartition(row, number(fields, "denominator", 1, 32))
            elif command == "tool_count":
                self.strips.set_numerator(row, number(fields, "numerator", 0, 32))
            else:
                raise ValueError("Unknown fraction action")
            self.message = f"Model updated. Strip A {self.strips.relation} strip B. No answer was submitted."
        else:
            raise ValueError("Open an exploration mat from its question first")

    def diagram(self, model: bool = False) -> bytes:
        if self.story is None:
            raise ValueError("No current question diagram")
        visual = self.story.question.visual
        if model:
            if self.blocks is None:
                raise ValueError("No active block model")
            b = self.blocks
            visual = ("blocks",b.count(10) if 10 in b.units else 0,b.count(1),b.count(100) if 100 in b.units else 0)
        if not visual:
            raise ValueError("No current question diagram")
        pygame.font.init()
        game_ui.TEXT = game_ui.Text()
        surface = pygame.Surface((1000,400))
        surface.fill((255,255,255))
        game_ui.draw_visual(surface, pygame.Rect(0,0,1000,400), visual, self.story.world["accent"])
        output = io.BytesIO()
        pygame.image.save(surface, output, "diagram.png")
        return output.getvalue()


class BrowserServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address: tuple[str,int], game: BrowserGame):
        super().__init__(address, BrowserHandler)
        self.game = game
        self.session_key = secrets.token_urlsafe(32)
        self.security = ClassroomSecurity(game.classroom.legacy_path)
        self.teacher_sessions: dict[str, tuple[float, bytes]] = {}
        self.learner_key = ""
        self.learner_revision = b""
        self.failures: dict[str, list[float]] = {}

    def guard_attempt(self, kind: str) -> None:
        now = time.monotonic()
        self.failures[kind] = [moment for moment in self.failures.get(kind, []) if now - moment < 60]
        if len(self.failures[kind]) >= 5:
            raise ValueError("Too many attempts. Wait one minute and try again.")

    def failed_attempt(self, kind: str) -> None:
        self.failures[kind].append(time.monotonic())
        raise ValueError("Those access details were not accepted.")


class BrowserHandler(BaseHTTPRequestHandler):
    @property
    def app_server(self) -> BrowserServer:
        if not isinstance(self.server, BrowserServer):
            raise TypeError("BrowserHandler requires BrowserServer")
        return self.server

    def log_message(self, format: str, *args: object) -> None:
        logging.info("%s %s", self.command, urlsplit(self.path).path)

    def send_content(self, status: int, body: bytes, kind: str = "text/html; charset=utf-8",
                     cookie: bool = False, location: str = "", extra_cookie: str = "") -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; "
                         "img-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        if cookie:
            self.send_header("Set-Cookie", f"tony_session={self.app_server.session_key}; HttpOnly; SameSite=Strict; Path=/")
        if extra_cookie:
            self.send_header("Set-Cookie", extra_cookie)
        if location:
            self.send_header("Location", location)
        self.end_headers()
        self.wfile.write(body)

    def cookie_value(self, name: str) -> str:
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get("Cookie", ""))
        except CookieError:
            return ""
        cookie = cookies.get(name)
        return cookie.value if cookie is not None and cookie.value.isascii() else ""

    def authorized(self) -> bool:
        return secrets.compare_digest(self.cookie_value("tony_session"), self.app_server.session_key)

    def teacher_authorized(self) -> bool:
        token = self.cookie_value("tony_teacher")
        session = self.app_server.teacher_sessions.get(token)
        return bool(session and session[0] > time.monotonic()
                    and session[1] == self.app_server.security.fingerprint())

    def learner_authorized(self) -> bool:
        token = self.cookie_value("tony_learner")
        server = self.app_server
        return bool(token and server.learner_key and secrets.compare_digest(token, server.learner_key)
                    and server.learner_revision == server.security.fingerprint())

    @staticmethod
    def access_cookie(name: str, token: str, max_age: int | None = None) -> str:
        age = f"; Max-Age={max_age}" if max_age is not None else ""
        return f"{name}={token}; HttpOnly; SameSite=Strict; Path=/{age}"

    def security_action(self, fields: Fields) -> None:
        from web_access import recovery_code
        server, game, security = self.app_server, self.app_server.game, self.app_server.security
        command = value(fields, "action")
        if command == "setup":
            password = value(fields, "password")
            if password != value(fields, "confirm"):
                raise ValueError("The teacher passwords do not match.")
            code = security.initialize(password, value(fields, "pin"))
            self.send_content(200, recovery_code(code).encode())
            return
        if not security.configured():
            raise ValueError("Set up classroom access first.")
        if command == "recover":
            password = value(fields, "password")
            if password != value(fields, "confirm"):
                raise ValueError("The teacher passwords do not match.")
            server.guard_attempt("recovery")
            old_revision = security.fingerprint()
            try:
                code = security.recover(value(fields, "code"), password)
            except ValueError:
                server.failed_attempt("recovery")
                return
            server.failures.pop("recovery", None)
            server.teacher_sessions.clear()
            if server.learner_key and server.learner_revision == old_revision:
                server.learner_revision = security.fingerprint()
            self.send_content(200, recovery_code(code).encode())
            return
        if command == "teacher_login":
            server.guard_attempt("teacher")
            if not security.verify_teacher(value(fields, "password")):
                server.failed_attempt("teacher")
            server.failures.pop("teacher", None)
            token = secrets.token_urlsafe(32)
            now = time.monotonic()
            server.teacher_sessions = {key: session for key, session in server.teacher_sessions.items() if session[0] > now}
            server.teacher_sessions[token] = (now + 900, security.fingerprint())
            self.send_content(303, b"", location="/profiles",
                              extra_cookie=self.access_cookie("tony_teacher", token, 900))
            return
        if command == "learner_login":
            server.guard_attempt("pin")
            try:
                valid = security.verify_pin(value(fields, "profile"), value(fields, "pin"))
            except ValueError:
                valid = False
            if not valid:
                server.failed_attempt("pin")
            server.failures.pop("pin", None)
            game.select_profile(value(fields, "profile"))
            server.learner_key = secrets.token_urlsafe(32)
            server.learner_revision = security.fingerprint()
            self.send_content(303, b"", location="/",
                              extra_cookie=self.access_cookie("tony_learner", server.learner_key))
            return
        if command == "learner_logout":
            if not self.learner_authorized():
                raise ValueError("Sign in as the learner first.")
            if game.persistence_failed:
                raise ValueError("Current progress is not safely saved. Resolve the save notice before locking.")
            if game.story is not None:
                game.story.pause_timing()
            server.learner_key = ""
            self.send_content(303, b"", location="/access",
                              extra_cookie=self.access_cookie("tony_learner", "", 0))
            return
        if not self.teacher_authorized():
            raise ValueError("Teacher sign-in is required.")
        if command == "teacher_logout":
            server.teacher_sessions.pop(self.cookie_value("tony_teacher"), None)
            self.send_content(303, b"", location="/teacher-login",
                              extra_cookie=self.access_cookie("tony_teacher", "", 0))
            return
        if command == "rotate_recovery":
            old_revision = security.fingerprint()
            code = security.rotate_recovery()
            token = self.cookie_value("tony_teacher")
            server.teacher_sessions = {token: (time.monotonic()+900, security.fingerprint())}
            if server.learner_key and server.learner_revision == old_revision:
                server.learner_revision = security.fingerprint()
            self.send_content(200, recovery_code(code).encode(),
                              extra_cookie=self.access_cookie("tony_teacher", token, 900))
            return
        if command not in ("profile_create", "pin_reset", "clear_results"):
            raise ValueError("Unknown classroom access action.")
        context = value(fields, "profile_context")
        if not context.isascii() or not secrets.compare_digest(context, game.profile_context):
            raise ValueError("The learner changed in another tab. Reload the classroom overview.")
        if game.persistence_failed:
            raise ValueError("Current progress is not safely saved. Resolve the save notice before changing access.")
        if command == "clear_results":
            if value(fields, "confirm") != "RESET":
                raise ValueError("Type RESET to confirm clearing this learner's results.")
            identifier = value(fields, "profile")
            game.clear_profile_results(identifier)
            if identifier == game.profile_id:
                server.learner_key = ""
            game.message = "Learner results cleared. Profile, PIN, and accessibility settings were kept."
            self.send_content(303, b"", location="/profiles#feedback")
            return
        pin = value(fields, "pin" if command == "profile_create" else "replacement_pin")
        validate_pin(pin)
        old_revision = security.fingerprint()
        if command == "profile_create":
            identifier = game.classroom.create(value(fields, "name"))
            try:
                security.set_pin(identifier, pin)
            except (SaveError, OSError) as error:
                raise SaveError(f"The learner was created but remains locked; set its PIN from the overview. {error}") from error
            game.message = "Learner created. Use Choose a learner and enter its PIN to begin."
        else:
            identifier = value(fields, "profile")
            game.classroom.load(identifier)
            security.set_pin(identifier, pin)
            game.message = "Learner PIN changed."
        token = self.cookie_value("tony_teacher")
        server.teacher_sessions = {token: (time.monotonic()+900, security.fingerprint())}
        if command == "pin_reset" and identifier == game.profile_id:
            server.learner_key = ""
        elif server.learner_key and server.learner_revision == old_revision:
            server.learner_revision = security.fingerprint()
        self.send_content(303, b"", location="/profiles#feedback",
                          extra_cookie=self.access_cookie("tony_teacher", token, 900))

    def do_GET(self) -> None:
        from web_views import render_page, error_page
        from web_access import access, recovery, teacher_login
        parsed = urlsplit(self.path)
        try:
            fields = parse_qs(parsed.query, keep_blank_values=True, max_num_fields=16)
            if "key" in fields and value(fields,"key").isascii() and secrets.compare_digest(value(fields,"key"), self.app_server.session_key):
                self.send_content(303,b"",cookie=True,location="/")
                return
            if not self.authorized():
                self.send_content(403,error_page("Open the launch link printed by the local server.").encode())
                return
            with self.app_server.game.lock:
                if parsed.path in ("/web.css", "/web.js"):
                    self.send_content(200, (ROOT / "web" / parsed.path[1:]).read_bytes(),
                                      "text/css" if parsed.path.endswith(".css") else "text/javascript")
                elif parsed.path == "/preferences.css":
                    css = ""
                    if self.learner_authorized() or self.teacher_authorized():
                        p = self.app_server.game.settings
                        css = f"html {{ font-size: {p.text_scale*100:g}%; }}"
                        if p.high_contrast:
                            css += ":root {--ink:#fff;--paper:#080808;--page:#000;--line:#fff;--accent:#9bd6ff;--focus:#ffda7a;color-scheme:dark;}"
                        css += "body {font-family:" + ("Arial,Helvetica,sans-serif" if p.readable_font else "Georgia,'Times New Roman',serif") + ";}"
                    self.send_content(200,css.encode(),"text/css")
                elif parsed.path in ("/access", "/teacher-login", "/recover"):
                    configured = self.app_server.security.configured()
                    if parsed.path != "/access" and not configured:
                        self.send_content(303, b"", location="/access")
                        return
                    content = (access(self.app_server.game.classroom.profiles() if configured else [], configured)
                               if parsed.path == "/access" else teacher_login() if parsed.path == "/teacher-login"
                               else recovery())
                    self.send_content(200, content.encode())
                elif parsed.path == "/profiles" and not self.teacher_authorized():
                    self.send_content(303, b"", location="/teacher-login")
                elif parsed.path != "/profiles" and not self.learner_authorized():
                    self.send_content(303, b"", location="/access")
                elif parsed.path in ("/diagram.png", "/model.png"):
                    self.send_content(200,self.app_server.game.diagram(model=parsed.path=="/model.png"),"image/png")
                elif parsed.path.startswith("/world/"):
                    world = next((w for w in ma.WORLDS if parsed.path == f"/world/{w['id']}.jpg"), None)
                    if world is None:
                        raise ValueError("Unknown world illustration")
                    self.send_content(200,Path(world["background"]).read_bytes(),"image/jpeg")
                else:
                    if parsed.path == "/lesson":
                        context = value(fields, "profile_context")
                        if not context.isascii() or not secrets.compare_digest(context, self.app_server.game.profile_context):
                            raise ValueError("The learner changed in another tab. Reload the Academy before continuing.")
                    self.send_content(200,render_page(self.app_server.game,parsed.path,fields).encode())
        except (ValueError, KeyError, SaveError) as error:
            self.send_content(400,error_page(str(error)).encode())
        except OSError as error:
            logging.error("Browser resource unavailable: %s", error)
            self.send_content(500,error_page("This local resource could not be loaded. Check the server log.").encode())

    def do_POST(self) -> None:
        from web_views import error_page
        if not self.authorized() or self.headers.get("Origin") != f"http://{self.headers.get('Host')}":
            self.send_content(403,error_page("This action must come from the authorized game window.").encode())
            return
        fields: Fields = {}
        try:
            if self.path not in ("/action", "/timing", "/security") or self.headers.get_content_type() != "application/x-www-form-urlencoded":
                raise ValueError("Unsupported game request")
            length = int(self.headers.get("Content-Length","0"))
            if not 0<length<=65536:
                raise ValueError("This form is too large or empty")
            fields = parse_qs(self.rfile.read(length).decode("utf-8"), keep_blank_values=True, max_num_fields=512)
            game = self.app_server.game
            with game.lock:
                if self.path == "/security":
                    self.security_action(fields)
                    return
                if not self.learner_authorized():
                    raise ValueError("Learner sign-in is required.")
                context = value(fields, "profile_context")
                if not context.isascii() or not secrets.compare_digest(context, game.profile_context):
                    raise ValueError("The learner changed in another tab. Reload before continuing.")
                if self.path == "/timing":
                    if game.story is None or value(fields,"question") != game.story.question_id:
                        raise ValueError("This question is no longer active")
                    paused = value(fields,"paused")
                    if paused not in ("true", "false"):
                        raise ValueError("Invalid visible-time state")
                    (game.story.pause_timing if paused=="true" else game.story.resume_timing)()
                    self.send_content(204,b"")
                    return
                destination = game.action(fields)
            self.send_content(303,b"",location=destination)
        except (ValueError, KeyError, SaveError) as error:
            if self.path == "/timing":
                self.send_content(409,str(error).encode(),"text/plain; charset=utf-8")
                return
            if self.path == "/security":
                actions = fields.get("action", [])
                command = actions[0] if len(actions) == 1 else ""
                back = ("/teacher-login" if command == "teacher_login" else
                        "/recover" if command == "recover" else
                        "/profiles#feedback" if command in ("profile_create", "pin_reset", "clear_results", "rotate_recovery") else
                        "/access")
                self.send_content(400, error_page(str(error), back, security=True).encode())
                return
            with self.app_server.game.lock:
                self.app_server.game.message, self.app_server.game.error = str(error), True
            self.send_content(400,error_page(str(error),self.app_server.game.course_url()).encode())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="Loopback by default. LAN binding is for a trusted private network only.")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--save", type=Path, default=DEFAULT_SAVE)
    parser.add_argument("--allow-insecure-lan", action="store_true",
                        help="Explicitly allow unencrypted LAN access, including passwords and PINs.")
    args = parser.parse_args()
    try:
        loopback = args.host == "localhost" or ipaddress.ip_address(args.host).is_loopback
    except ValueError:
        loopback = False
    if not loopback and not args.allow_insecure_lan:
        parser.error("Non-loopback HTTP exposes passwords and PINs. Use --allow-insecure-lan only on a trusted network.")
    logging.basicConfig(level=logging.INFO,format="%(levelname)s: %(message)s")
    server = BrowserServer((args.host,args.port), BrowserGame(args.save))
    print(f"Open http://{'127.0.0.1' if args.host=='0.0.0.0' else args.host}:{server.server_port}/?key={server.session_key}",flush=True)
    print("Local learner profiles share this server, one active learner at a time. Ctrl+C stops the server.",flush=True)
    if not loopback:
        print("WARNING: LAN HTTP exposes passwords, PINs, recovery codes and learner data. "
              "Use a trusted private network, never public Wi-Fi or port forwarding. "
              "On the Chromebook, replace the host in the launch link with this computer's LAN address.",flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
