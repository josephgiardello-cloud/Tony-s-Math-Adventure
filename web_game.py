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
import logging
from pathlib import Path
import secrets
import threading
import time
from urllib.parse import parse_qs, urlencode, urlsplit

from accessibility import AccessibilitySettings
from accessible_math import checked_math_input, fraction_input
from course_progress import CourseProgress
from curriculum.assessments import Assessment, binding_for, PARAMETER_STAGES
from curriculum.course import CourseLesson, Response, STAGES, TASK_STAGES, Task, check, load_course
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

    @property
    def task(self) -> Task:
        return self.assessment.task if self.assessment is not None else self.lesson.task(self.stage)

    def reset(self) -> None:
        task = self.task
        self.response = Response(entries=[""]*len(task.answers), heights=[0]*len(task.heights),
                                 columns=1 if task.dynamic_grid else task.columns,
                                 rows=1 if task.dynamic_grid else task.rows,
                                 denominator=1 if task.partition else task.denominator)
        if task.kind == "box_plot":
            self.response.positions = [Fraction(task.minimum)]*5
        self.solved = False
        self.token = secrets.token_urlsafe(24)


class BrowserGame:
    def __init__(self, path: Path = DEFAULT_SAVE):
        self.store = SaveStore(path)
        self.notice = ""
        try:
            self.saved = self.store.load()
            self.notice = self.store.notice
        except SaveError as error:
            logging.error("Browser progress cannot be loaded: %s", error)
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
        except (SaveError, OSError) as error:
            logging.error("Browser progress was not saved: %s", error)
            self.notice = f"Progress is NOT saved. {error}"

    def open_course(self, key: str, stage: str, authored: bool = False, new: bool = False) -> CourseWorkspace:
        if key not in self.lessons or stage not in STAGES:
            raise ValueError("Choose an existing lesson and instructional stage")
        if self.story is not None:
            self.story.pause_timing()
        self.workspace = CourseWorkspace(self.lessons[key], stage, authored)
        ws = self.workspace
        if stage in TASK_STAGES:
            if not authored and stage in PARAMETER_STAGES and binding_for(ws.lesson) is not None:
                try:
                    ws.assessment = self.course.offer(ws.lesson, stage, new=new)
                except ValueError as error:
                    logging.warning("Fresh browser form unavailable: %s", error)
                    self.message, self.error = f"{error} Showing fixed authored practice.", True
            ws.reset()
        else:
            self.course.studied(ws.lesson)
        self.persist()
        return ws

    def course_url(self) -> str:
        if self.workspace is None:
            return "/academy"
        ws = self.workspace
        return "/lesson?" + urlencode({"id": ws.lesson.id, "stage": ws.stage, "authored": int(ws.authored)})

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
                for x in range(old.columns):
                    color = number(fields, f"cell{x}_{y}", 0, len(task.counts), "0")
                    if color:
                        result.cells[x,y] = color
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
                self.message = plan.reason
                return self.course_url()+"#main"
            self.start_story(grade)
            assert self.story is not None
            self.story.practise_skill(plan.skill_key, plan.reason)
            return "/story#main"
        if command == "story_start":
            self.start_story(number(fields, "grade", 0, 8), value(fields, "location") or None)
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
            if command == "course_hint":
                edit_error = ""
                try:
                    ws.response = self.read_response(fields)
                except ValueError as error:
                    logging.warning("Hint requested with an incomplete construction: %s", error)
                    edit_error = f" The incomplete edit was not saved: {error}. Your prior construction is retained."
                self.course.help_used(ws.lesson, ws.stage, ws.assessment)
                self.course.studied(ws.lesson)
                self.message, self.error = ws.task.hint + edit_error, bool(edit_error)
            else:
                ws.response = self.read_response(fields)
            if command == "course_check":
                if ws.solved:
                    raise ValueError("This form is already checked. Choose New problem or Reset for repeated practice.")
                correct = check(ws.task, ws.response)
                record = self.course.record(ws.lesson, ws.stage, correct, ws.response, instance=ws.assessment)
                ws.solved = correct
                self.message = "Correct. " + ws.task.explanation if correct else "Not yet. Review your response, revise it, or use a hint. There is no time limit."
                self.error = not correct
                if correct and ws.stage == "retention" and record.delayed_at != record.last_at:
                    self.message += " This was practice, not a delayed-retention check."
            elif command != "course_hint":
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

    def start_story(self, grade: int, location: str | None = None) -> None:
        if location is not None and (location not in LOCATION_BY_KEY or not self.expeditions.unlocked(LOCATION_BY_KEY[location])):
            raise ValueError("This optional expedition is not unlocked. Ordinary grade practice is always open.")
        self.story = ma.MathSession(grade=grade, learner=self.learner, location_id=location,
                                   selector=self.intelligence().select_story)
        self.workspace, self.blocks, self.strips = None, None, None
        self.chapter_saved = False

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
            else:
                self.message, self.error = f"Let's learn from this. The answer is {q.answer}. {q.explanation} No story progress was lost.", True
            if story.chapter_complete and not self.chapter_saved:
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
            story.use_hint()
            self.message = q.hint
        elif command == "story_skip":
            if story.solved:
                raise ValueError("Review this checked answer and use Continue story")
            story.next_question()
            self.blocks, self.strips = None, None
            self.message = "Different problem. Skipping adds no answer attempt, reward or story progress; your existing progress is unchanged."
            return "/story#feedback"
        elif command == "story_next":
            if not story.solved:
                raise ValueError("Check this question first")
            if story.chapter_complete:
                story.start_next_chapter()
                self.chapter_saved = False
            else:
                story.next_question()
            self.blocks, self.strips = None, None
            return "/story#main"
        elif command == "story_learn":
            story.use_hint()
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
            story.use_hint()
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


class BrowserHandler(BaseHTTPRequestHandler):
    @property
    def app_server(self) -> BrowserServer:
        if not isinstance(self.server, BrowserServer):
            raise TypeError("BrowserHandler requires BrowserServer")
        return self.server

    def log_message(self, format: str, *args: object) -> None:
        logging.info("%s %s", self.command, urlsplit(self.path).path)

    def send_content(self, status: int, body: bytes, kind: str = "text/html; charset=utf-8",
                     cookie: bool = False, location: str = "") -> None:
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
        if location:
            self.send_header("Location", location)
        self.end_headers()
        self.wfile.write(body)

    def authorized(self) -> bool:
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get("Cookie", ""))
        except CookieError:
            return False
        cookie = cookies.get("tony_session")
        return cookie is not None and cookie.value.isascii() and secrets.compare_digest(cookie.value, self.app_server.session_key)

    def do_GET(self) -> None:
        from web_views import render_page, error_page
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
                    p = self.app_server.game.settings
                    css = f"html {{ font-size: {p.text_scale*100:g}%; }}"
                    if p.high_contrast:
                        css += ":root {--ink:#fff;--paper:#080808;--page:#000;--line:#fff;--accent:#9bd6ff;--focus:#ffda7a;color-scheme:dark;}"
                    css += "body {font-family:" + ("Arial,Helvetica,sans-serif" if p.readable_font else "Georgia,'Times New Roman',serif") + ";}"
                    self.send_content(200,css.encode(),"text/css")
                elif parsed.path in ("/diagram.png", "/model.png"):
                    self.send_content(200,self.app_server.game.diagram(model=parsed.path=="/model.png"),"image/png")
                elif parsed.path.startswith("/world/"):
                    world = next((w for w in ma.WORLDS if parsed.path == f"/world/{w['id']}.jpg"), None)
                    if world is None:
                        raise ValueError("Unknown world illustration")
                    self.send_content(200,Path(world["background"]).read_bytes(),"image/jpeg")
                else:
                    self.send_content(200,render_page(self.app_server.game,parsed.path,fields).encode())
        except (ValueError, KeyError) as error:
            self.send_content(400,error_page(str(error)).encode())
        except OSError as error:
            logging.error("Browser resource unavailable: %s", error)
            self.send_content(500,error_page("This local resource could not be loaded. Check the server log.").encode())

    def do_POST(self) -> None:
        from web_views import error_page
        if not self.authorized() or self.headers.get("Origin") != f"http://{self.headers.get('Host')}":
            self.send_content(403,error_page("This action must come from the authorized game window.").encode())
            return
        try:
            if self.path not in ("/action", "/timing") or self.headers.get_content_type() != "application/x-www-form-urlencoded":
                raise ValueError("Unsupported game request")
            length = int(self.headers.get("Content-Length","0"))
            if not 0<length<=65536:
                raise ValueError("This form is too large or empty")
            fields = parse_qs(self.rfile.read(length).decode("utf-8"), keep_blank_values=True, max_num_fields=512)
            game = self.app_server.game
            with game.lock:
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
        except (ValueError, KeyError) as error:
            if self.path == "/timing":
                self.send_content(409,str(error).encode(),"text/plain; charset=utf-8")
                return
            with self.app_server.game.lock:
                self.app_server.game.message, self.app_server.game.error = str(error), True
            self.send_content(400,error_page(str(error),self.app_server.game.course_url()).encode())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="Loopback by default. LAN binding is for a trusted private network only.")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--save", type=Path, default=DEFAULT_SAVE)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO,format="%(levelname)s: %(message)s")
    server = BrowserServer((args.host,args.port), BrowserGame(args.save))
    print(f"Open http://{'127.0.0.1' if args.host=='0.0.0.0' else args.host}:{server.server_port}/?key={server.session_key}",flush=True)
    print("One learner per server. Close the Pygame game before sharing its save. Ctrl+C stops the server.",flush=True)
    if args.host not in ("127.0.0.1","localhost","::1"):
        print("LAN mode: HTTP is not encrypted. Use a trusted private network, never public Wi-Fi or port forwarding. "
              "On the Chromebook, replace the host in the launch link with this computer's LAN address.",flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
