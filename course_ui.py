"""In-game course navigation and reusable constructed-response workspaces."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from fractions import Fraction
import logging
import math
import random

import pygame

from course_progress import CourseProgress
from curriculum.course import CourseLesson, Response, STAGES, TASK_STAGES, Task, check, curve_coefficients, incorrect_feedback
from curriculum.assessments import Assessment, PARAMETER_STAGES, binding_for
from curriculum.derivations import SolutionStep
from curriculum.skill_engine import explain_challenge
from curriculum.extension_scope import ALGEBRA_I
from diagnostics import OPERATION_STATUS_TEXT, PATTERN_INSTRUCTION, diagnostic_text, transfer_summary
from interaction_ui import Point, ToolText
from representations import CartesianGraph, GridConstruction, GridTransform, NumberAxis, PixelRect, clock_hands, clock_point, number_axis_labels
from text_layout import wrap_text


INK = (46, 36, 88)
WHITE = (255, 255, 255)
BLUE = (64, 156, 255)
GOLD = (255, 191, 55)
GREEN = (46, 181, 111)
COLORS = (BLUE, GOLD, GREEN)
STAGE_NAMES = ("Discover", "Learn", "Worked example", "Guided", "Independent", "Application", "Retention")


class CourseTool(ToolText):
    def __init__(self, lessons: tuple[CourseLesson, ...], profile: CourseProgress,
                 font: Callable[[int], pygame.font.Font], changed: Callable[[], None], grade: int = 0,
                 next_learning: Callable[[], None] | None = None):
        self.lessons, self.profile, self.font, self.changed = lessons, profile, font, changed
        self.grade, self.track, self.page, self.focus = grade, "core", 0, 0
        self.unit = 0
        self.next_learning = next_learning
        self.lesson: CourseLesson | None = None
        self.evidence_view = False
        self.stage = 0
        self.close_requested = False
        self.response = Response()
        self.field = 0
        self.input = ""
        self.keyboard_mode = 0
        self.assessment: Assessment | None = None
        self.authored = False
        self.solved = False
        self.message = ""
        self.solution_steps: tuple[SolutionStep, ...] = ()
        self.error = False
        self.color = 1
        self.drag: tuple[str, int] | None = None
        self.last_cell: tuple[int, int] | None = None
        self.cursor = (0, 0)
        self.line_cursor = Fraction(0)
        self.bar = 0
        self.marker = 0
        self.scroll = 0
        self.max_scroll = 0
        self.buttons: dict[str, tuple[pygame.Rect, str]] = {}
        self.card_order: list[int] = []
        pygame.key.start_text_input()

    @property
    def available(self) -> tuple[CourseLesson, ...]:
        if self.track == "algebra":
            lessons = {lesson.id: lesson for lesson in self.lessons}
            return tuple(lessons["ALG." + key] for key in ALGEBRA_I[self.unit].standards)
        return tuple(lesson for lesson in self.lessons if lesson.grade == self.grade and lesson.track == self.track)

    @property
    def task(self) -> Task | None:
        if self.lesson is None or self.evidence_view or self.solution_steps or STAGES[self.stage] not in TASK_STAGES:
            return None
        return self.assessment.task if self.assessment is not None else self.lesson.task(STAGES[self.stage])

    @property
    def board_task(self) -> Task | None:
        task = self.task
        if task is not None and task.dynamic_grid:
            return replace(task, columns=self.response.columns, rows=self.response.rows)
        if task is not None and task.partition:
            return replace(task, denominator=self.response.denominator)
        return task

    def cancel_pointer(self) -> None:
        self.drag = None
        self.last_cell = None

    def open(self, lesson: CourseLesson, stage: int = 0) -> None:
        self.grade, self.track = lesson.grade, lesson.track
        if self.track == "algebra" and lesson.id[4:] not in ALGEBRA_I[self.unit].standards:
            self.unit = next(i for i, unit in enumerate(ALGEBRA_I) if lesson.id[4:] in unit.standards)
        self.lesson, self.stage = lesson, stage
        self.evidence_view = False
        self.authored = False
        self.prepare()
        if stage < 3:
            self.note_study(view=True)

    def reset(self) -> None:
        self.cancel_pointer()
        self.response, self.field, self.input = Response(), 0, ""
        self.solved, self.error, self.message, self.scroll = False, False, "", 0
        self.solution_steps = ()
        task = self.task
        if task is None or self.lesson is None:
            return
        self.response.entries = [""] * (2 if task.solution_relation else len(task.answers))
        self.response.heights = [0] * len(task.heights)
        self.response.columns = 1 if task.dynamic_grid else task.columns
        self.response.rows = 1 if task.dynamic_grid else task.rows
        self.response.denominator = 1 if task.partition else task.denominator
        if task.kind == "box_plot":
            self.response.positions = [Fraction(task.minimum)] * 5
        self.marker = 0
        self.card_order = list(range(len(task.cards)))
        random.Random(f"{self.lesson.id}:{STAGES[self.stage]}").shuffle(self.card_order)
        if task.bounds:
            self.cursor = (max(task.bounds[0], min(0, task.bounds[1])),
                           max(task.bounds[2], min(0, task.bounds[3])))
        elif task.kind == "tiles":
            self.cursor = (0, 0)
        self.line_cursor = Fraction(task.minimum)
        self.bar, self.color = 0, 1

    def set_stage(self, stage: int) -> None:
        self.evidence_view = False
        self.stage = max(0, min(len(STAGES) - 1, stage))
        self.prepare()
        if self.stage < 3:
            self.note_study(view=True)

    def prepare(self, *, new: bool = False) -> None:
        previous = self.assessment
        self.assessment = None
        notice = ""
        if self.lesson is not None and not self.authored:
            try:
                self.assessment = self.profile.offer(self.lesson, STAGES[self.stage], new=new)
                if self.assessment is not None:
                    self.changed()
                    if new and previous is not None and previous.id == self.assessment.id:
                        notice = "No unseen forms remain. This is the same problem, not new evidence; authored practice remains open."
            except ValueError as error:
                logging.error("Cannot offer fresh Academy assessment: %s", error)
                notice = f"Fresh assessment unavailable: {error} Showing fixed authored practice."
                self.changed()
        self.reset()
        if notice:
            self.message, self.error = notice, True

    def note_study(self, *, view: bool = False) -> None:
        if self.lesson is None:
            return
        try:
            if view:
                episode = self.profile.operation_episode(self.lesson)
                pending = STAGES[self.stage] == "teaching" and episode is not None and episode.status == "instruction"
                self.profile.viewed(self.lesson, STAGES[self.stage])
                if pending and episode is not None and episode.status == "unavailable":
                    self.message, self.error = OPERATION_STATUS_TEXT["unavailable"], True
            else:
                self.profile.studied(self.lesson)
            self.changed()
        except ValueError as error:
            logging.error("Cannot record course study time: %s", error)
            self.message, self.error = str(error), True

    def perform(self, command: str) -> None:
        if command == "recommend" and self.next_learning is not None:
            self.next_learning()
        elif command == "close":
            pygame.key.stop_text_input()
            self.close_requested = True
        elif command == "catalog":
            self.lesson = None
            self.assessment = None
            self.cancel_pointer()
            self.message = ""
        elif command.startswith("stage:"):
            self.set_stage(int(command.split(":")[1]))
        elif command in ("grade_prev", "grade_next"):
            self.grade = (min(self.grade, 8) + (1 if command.endswith("next") else -1)) % 9
            self.track, self.page, self.focus = "core", 0, 0
        elif command in ("core", "enrichment", "algebra"):
            self.track = command
            self.grade = 9 if command == "algebra" else min(self.grade, 8)
            self.page = self.focus = 0
        elif command in ("unit_prev", "unit_next"):
            self.unit = (self.unit + (1 if command.endswith("next") else -1)) % len(ALGEBRA_I)
            self.page = self.focus = 0
        elif command in ("page_prev", "page_next"):
            pages = max(1, (len(self.available) + 7) // 8)
            self.page = (self.page + (1 if command.endswith("next") else -1)) % pages
            self.focus = self.page * 8
        elif command.startswith("lesson:"):
            self.focus = int(command.split(":")[1])
        elif command == "evidence":
            self.solution_steps = ()
            if self.lesson is None and self.available:
                self.lesson, self.stage = self.available[self.focus], 0
                self.evidence_view = True
            elif self.lesson is not None:
                self.evidence_view = not self.evidence_view
            self.scroll = 0
            self.cancel_pointer()
        elif command in ("start", "independent", "review"):
            available = self.available
            if available:
                self.open(available[self.focus], {"start": 0, "independent": 4, "review": 6}[command])
        elif command == "reset":
            self.reset()
        elif command in ("new_problem", "toggle_authored") and self.lesson is not None:
            if STAGES[self.stage] in PARAMETER_STAGES and binding_for(self.lesson) is not None:
                self.authored = not self.authored if command == "toggle_authored" else False
                self.prepare(new=command == "new_problem")
        elif command == "hint" and self.task is not None:
            if self.lesson is not None:
                self.profile.help_used(self.lesson, STAGES[self.stage], self.assessment, kind="hint_requested")
            self.message, self.error = self.task.hint, False
            self.note_study()
        elif command == "steps" and (self.task is not None or self.solution_steps):
            if self.solution_steps:
                self.solution_steps = ()
                self.scroll = 0
                return
            try:
                if self.lesson is None or self.assessment is None:
                    raise ValueError("This authored example has no verified generated solution steps")
                steps = explain_challenge(self.lesson, self.assessment)
                self.profile.help_used(self.lesson, STAGES[self.stage], self.assessment, kind="support_used")
                self.cancel_pointer()
                self.solution_steps = steps
                self.evidence_view = False
                self.scroll = 0
                self.message, self.error = "Solution shown. This counts as help, not an unaided response.", False
                self.note_study()
            except ValueError as error:
                logging.error("Cannot show Academy solution steps: %s", error)
                self.message, self.error = str(error), True
        elif command == "check":
            self.submit()
        elif command in ("ray_left", "ray_right", "ray_open", "ray_closed") and self.task is not None and self.task.solution_relation and not self.solved:
            selected = command.removeprefix("ray_")
            self.response.entries[0 if selected in ("left", "right") else 1] = selected
        elif command == "next":
            if self.stage == len(STAGES) - 1:
                self.perform("catalog")
            elif self.task is None or self.solved:
                self.set_stage(self.stage + 1)
            else:
                self.message, self.error = "Check your construction first, or choose another stage above.", True
        elif command == "previous":
            self.set_stage(self.stage - 1)
        elif command.startswith("color:"):
            self.color = int(command.split(":")[1])
        elif command in ("columns_more", "columns_less", "rows_more", "rows_less"):
            field = "columns" if command.startswith("columns") else "rows"
            value = getattr(self.response, field) + (1 if command.endswith("more") else -1)
            setattr(self.response, field, max(1, min(12 if field == "columns" else 10, value)))
            self.response.cells.clear()
            self.cursor = (0, 0)
            self.message = "The partition changed. Paint the shares on your new equal-part grid."
        elif command in ("parts_more", "parts_less"):
            self.response.denominator = max(1, min(12, self.response.denominator +
                                                   (1 if command.endswith("more") else -1)))
            self.response.positions.clear()
            self.line_cursor = Fraction(self.task.minimum) if self.task else Fraction(0)
        elif command.startswith("marker:"):
            self.marker = int(command.split(":")[1])
        elif command.startswith("key:"):
            value = command.split(":", 1)[1]
            if value == "backspace":
                self.backspace()
            elif value == "clear":
                self.clear_field()
            elif value == "letters":
                self.keyboard_mode = (self.keyboard_mode + 1) % 3
            else:
                self.text_input(" " if value == "space" else value)
        elif command in ("left", "right", "up", "down", "place", "undo"):
            keys = {"left": pygame.K_LEFT, "right": pygame.K_RIGHT, "up": pygame.K_UP,
                    "down": pygame.K_DOWN, "place": pygame.K_RETURN, "undo": pygame.K_BACKSPACE}
            self.workspace_key(keys[command])

    def _record(self, correct: bool) -> None:
        if self.lesson is None:
            return
        stage = STAGES[self.stage]
        attempt_id = self.profile.next_attempt_id(self.lesson, stage, self.assessment)
        self.profile.record(self.lesson, stage, correct, self.response, instance=self.assessment, attempt_id=attempt_id)
        self.changed()

    def _incorrect_feedback(self, task: Task) -> None:
        if self.lesson is None:
            return
        try:
            feedback = incorrect_feedback(task, self.response)
            self.profile.studied(self.lesson)
            self.profile.help_used(self.lesson, STAGES[self.stage], self.assessment, kind="feedback_shown")
            self.message, self.error = feedback, True
            self.changed()
        except ValueError as error:
            logging.error("Cannot record course feedback: %s", error)
            self.message, self.error = str(error), True
            return

    def submit(self) -> None:
        task = self.task
        if task is None or self.solved:
            return
        if task.kind == "sequence" and len(self.response.sequence) < len(task.sequence):
            try:
                value = int(self.input.strip())
            except ValueError:
                self.message, self.error = "Enter the next whole number before checking.", True
                return
            if value != task.sequence[len(self.response.sequence)]:
                self.response.attempted_term = value
                try:
                    self._record(False)
                except ValueError as error:
                    logging.error("Cannot record course attempt: %s", error)
                    self.message, self.error = str(error), True
                    return
                self._incorrect_feedback(task)
                return
            self.response.attempted_term = None
            self.response.sequence.append(value)
            self.input = ""
            if len(self.response.sequence) < len(task.sequence):
                self.message, self.error = "Keep the same counting rule. Enter the next number.", False
                return
        correct = check(task, self.response)
        try:
            self._record(correct)
        except ValueError as error:
            logging.error("Cannot record course attempt: %s", error)
            self.message, self.error = str(error), True
            return
        self.solved = correct
        if correct:
            self.message, self.error = "Checked! " + task.explanation, False
            if STAGES[self.stage] == "retention" and self.lesson is not None:
                record = self.profile.evidence(self.lesson, "retention")
                if record is not None and not record.delayed_at:
                    self.message += " This was practice, not a delayed check; return at least a day after independent and application success."
        else:
            self._incorrect_feedback(task)
        if self.lesson is not None:
            episode = self.profile.operation_episode(self.lesson)
            if episode is not None:
                self.message += " " + diagnostic_text(episode)

    def text_input(self, value: str) -> None:
        task = self.task
        if task is None or task.kind not in ("entry", "sequence") or self.solved:
            return
        value = "".join(ch for ch in value if ch.isprintable())
        if task.kind == "entry":
            self.response.entries[self.field] = (self.response.entries[self.field] + value)[:120]
        else:
            self.input = (self.input + value)[:20]

    def backspace(self) -> None:
        if self.task is not None and self.task.kind == "entry":
            self.response.entries[self.field] = self.response.entries[self.field][:-1]
        elif self.task is not None and self.task.kind == "sequence":
            self.input = self.input[:-1]

    def clear_field(self) -> None:
        if self.task is not None and self.task.kind == "entry":
            self.response.entries[self.field] = ""
        else:
            self.input = ""

    @staticmethod
    def work_area() -> pygame.Rect:
        return pygame.Rect(90, 405, 1170, 440)

    @staticmethod
    def _pixel_rect(rect: pygame.Rect) -> PixelRect:
        return PixelRect(rect.x, rect.y, rect.w, rect.h)

    def graph_transform(self, task: Task) -> CartesianGraph:
        bounds = task.bounds
        return CartesianGraph((bounds[0], bounds[1], bounds[2], bounds[3]),
                             self._pixel_rect(self.work_area()))

    def graph(self, task: Task) -> tuple[pygame.Rect, float]:
        graph = self.graph_transform(task)
        plot = graph.plot
        return pygame.Rect(plot.x, plot.y, plot.width, plot.height), float(graph.scale)

    def graph_position(self, task: Task, point: tuple[int, int]) -> tuple[int, int]:
        return self.graph_transform(task).to_screen(point)

    def graph_point(self, task: Task, pos: Point) -> tuple[int, int]:
        return self.graph_transform(task).to_math(pos)

    def grid_representation(self, task: Task) -> GridConstruction:
        return GridConstruction(task.columns, task.rows, self.response.cells)

    def tile_transform(self, task: Task) -> GridTransform:
        task = self.board_task or task
        area = self._pixel_rect(self.work_area())
        if task.fraction_area_model:
            side = min(area.width, area.height)
            center_x, center_y = area.center
            return GridTransform.from_cell_size((center_x - side // 2, center_y - side // 2),
                                                task.columns, task.rows,
                                                Fraction(side, task.columns), Fraction(side, task.rows))
        return self.grid_representation(task).transform(area)

    def tile_rect(self, task: Task) -> tuple[pygame.Rect, int]:
        grid = self.tile_transform(task)
        bounds = grid.bounds
        return pygame.Rect(bounds.x, bounds.y, bounds.width, bounds.height), int(grid.cell_width)

    def circles(self, task: Task) -> list[tuple[tuple[int, int], int]]:
        area = self.work_area()
        across = min(5, task.rows)
        down = math.ceil(task.rows / across)
        width, height = area.w / across, area.h / down
        radius = int(min(width, height) / 2 - 12)
        return [((round(area.x + (index % across + .5) * width),
                  round(area.y + (index // across + .5) * height)), radius) for index in range(task.rows)]

    def bar_rect(self) -> pygame.Rect:
        return self.work_area().inflate(-70, -50)

    def paint_tile(self, task: Task, cell: tuple[int, int], color: int) -> None:
        x, y = cell
        width = task.columns // task.strip_partitions[y] if task.strip_partitions else 1
        start = x // width * width
        construction = self.grid_representation(task)
        for column in range(start, start + width):
            if color:
                construction.place((column, y), color)
            else:
                construction.clear((column, y))

    def paint(self, task: Task, pos: Point) -> None:
        task = self.board_task or task
        if task.layout == "circle":
            cell = None
            for index, (center, radius) in enumerate(self.circles(task)):
                if pygame.Vector2(center).distance_to(pos) <= radius:
                    angle = (math.atan2(pos[1] - center[1], pos[0] - center[0]) + math.pi / 2) % math.tau
                    cell = (min(task.columns - 1, int(angle / math.tau * task.columns)), index)
                    break
            if cell is None:
                return
        else:
            cell = self.tile_transform(task).cell_at(pos)
            if cell is None:
                return
        if cell == self.last_cell:
            return
        self.paint_tile(task, cell, self.color)
        self.last_cell = cell

    def set_bar(self, task: Task, pos: Point) -> None:
        rect = self.bar_rect()
        if not rect.collidepoint(pos):
            return
        index = min(len(task.labels) - 1, int((pos[0] - rect.x) / rect.w * len(task.labels)))
        self.bar = index
        self.response.heights[index] = max(0, min(task.maximum, round((rect.bottom - pos[1]) / rect.h * task.maximum)))

    def line_value(self, task: Task, pos: Point) -> Fraction:
        task = self.board_task or task
        rect = self.work_area().inflate(-50, 0)
        axis = NumberAxis.horizontal(task.minimum, task.maximum, Fraction(1, task.denominator),
                                     rect.x, rect.right)
        return axis.value_at(pos[0])

    def line_x(self, task: Task, value: Fraction) -> int:
        rect = self.work_area().inflate(-50, 0)
        axis = NumberAxis.horizontal(task.minimum, task.maximum, Fraction(1, task.denominator),
                                     rect.x, rect.right)
        return axis.pixel_at(value)

    def pointer_down(self, pos: Point) -> None:
        self.cancel_pointer()
        for command, (rect, _) in list(self.buttons.items()):
            if rect.collidepoint(pos):
                self.perform(command)
                return
        task = self.board_task
        if task is None or self.solved:
            return
        if task.kind == "entry":
            for index in range(len(task.labels)):
                if self.entry_rect(index).collidepoint(pos):
                    self.field = index
                    return
        elif task.kind in ("order", "select"):
            for row, index in enumerate(self.card_order):
                if self.card_rect(row).collidepoint(pos):
                    if index in self.response.indices:
                        self.response.indices.remove(index)
                    else:
                        self.response.indices.append(index)
                    return
        elif task.kind == "tiles":
            self.drag = ("tiles", 0)
            self.paint(task, pos)
        elif task.kind == "bars":
            self.drag = ("bars", 0)
            self.set_bar(task, pos)
        elif task.kind == "plot":
            rect, _ = self.graph(task)
            if not rect.inflate(20, 20).collidepoint(pos):
                return
            for index, point in enumerate(self.response.points):
                screen = self.graph_position(task, point)
                if pygame.Vector2(screen).distance_to(pos) < 18:
                    self.drag = ("plot", index)
                    return
            point = self.graph_point(task, pos)
            if point not in self.response.points and len(self.response.points) < 8:
                self.response.points.append(point)
                self.drag = ("plot", len(self.response.points) - 1)
        elif task.kind in ("number_line", "box_plot", "dot_plot"):
            if not self.work_area().collidepoint(pos):
                return
            if task.kind == "box_plot":
                self.response.positions[self.marker] = self.line_value(task, pos)
                self.drag = ("box_plot", self.marker)
                return
            if task.solution_relation:
                self.response.positions = [self.line_value(task, pos)]
                self.drag = ("number_line", 0)
                return
            for index, value in enumerate(self.response.positions):
                height = (self.work_area().centery - 27 * (self.response.positions[:index].count(value) + 1)
                          if task.kind == "dot_plot" else self.work_area().centery)
                if pygame.Vector2(self.line_x(task, value), height).distance_to(pos) < 18:
                    self.drag = ("number_line", index)
                    return
            value = self.line_value(task, pos)
            if task.kind == "dot_plot" and self.response.positions.count(value) >= 8:
                self.message, self.error = "This display supports at most eight stacked observations at a value.", True
                return
            if ((task.kind == "dot_plot" or value not in self.response.positions)
                    and len(self.response.positions) < (40 if task.kind == "dot_plot" else 8)):
                self.response.positions.append(value)
                self.drag = ("number_line", len(self.response.positions) - 1)

    def pointer_move(self, pos: Point) -> None:
        task = self.board_task
        if task is None or self.drag is None or self.solved:
            return
        kind, index = self.drag
        if kind == "tiles":
            self.paint(task, pos)
        elif kind == "bars":
            self.set_bar(task, pos)
        elif kind == "plot":
            point = self.graph_point(task, pos)
            if point not in self.response.points or self.response.points[index] == point:
                self.response.points[index] = point
        elif kind == "number_line":
            value = self.line_value(task, pos)
            if (task.kind == "dot_plot" and value != self.response.positions[index]
                    and self.response.positions.count(value) >= 8):
                return
            if (task.kind == "dot_plot" or value not in self.response.positions
                    or self.response.positions[index] == value):
                self.response.positions[index] = value
        elif kind == "box_plot":
            self.response.positions[index] = self.line_value(task, pos)

    def pointer_up(self, pos: Point) -> None:
        self.pointer_move(pos)
        self.cancel_pointer()

    def workspace_key(self, key: int) -> None:
        task = self.board_task
        if task is None or self.solved:
            return
        if task.solution_relation and key in (pygame.K_l, pygame.K_r, pygame.K_o, pygame.K_c):
            self.perform({pygame.K_l: "ray_left", pygame.K_r: "ray_right",
                          pygame.K_o: "ray_open", pygame.K_c: "ray_closed"}[key])
            return
        dx = int(key == pygame.K_RIGHT) - int(key == pygame.K_LEFT)
        dy = int(key == pygame.K_UP) - int(key == pygame.K_DOWN)
        enter = key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
        if task.partition and key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS,
                                     pygame.K_MINUS, pygame.K_KP_MINUS):
            self.perform("parts_less" if key in (pygame.K_MINUS, pygame.K_KP_MINUS) else "parts_more")
            return
        if task.dynamic_grid:
            if key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS, pygame.K_MINUS, pygame.K_KP_MINUS):
                self.perform("columns_less" if key in (pygame.K_MINUS, pygame.K_KP_MINUS) else "columns_more")
                return
            if key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
                self.perform("rows_more" if key == pygame.K_PAGEUP else "rows_less")
                return
        if task.kind == "entry":
            if key == pygame.K_TAB:
                self.field = (self.field + 1) % len(task.labels)
            elif key == pygame.K_BACKSPACE:
                self.backspace()
            elif enter:
                if self.field < len(task.labels) - 1:
                    self.field += 1
                else:
                    self.submit()
        elif task.kind == "sequence":
            if key == pygame.K_BACKSPACE:
                self.backspace()
            elif enter:
                self.submit()
        elif task.kind == "plot":
            self.cursor = (max(task.bounds[0], min(task.bounds[1], self.cursor[0] + dx)),
                           max(task.bounds[2], min(task.bounds[3], self.cursor[1] + dy)))
            if enter and self.cursor not in self.response.points and len(self.response.points) < 8:
                self.response.points.append(self.cursor)
            elif key in (pygame.K_BACKSPACE, pygame.K_DELETE) and self.response.points:
                self.response.points.pop()
        elif task.kind in ("number_line", "dot_plot"):
            self.line_cursor = max(Fraction(task.minimum), min(Fraction(task.maximum),
                                   self.line_cursor + Fraction(dx, task.denominator)))
            if enter and task.solution_relation:
                self.response.positions = [self.line_cursor]
            elif enter and task.kind == "dot_plot" and self.response.positions.count(self.line_cursor) >= 8:
                self.message, self.error = "This display supports at most eight stacked observations at a value.", True
            elif (enter and (task.kind == "dot_plot" or self.line_cursor not in self.response.positions)
                    and len(self.response.positions) < (40 if task.kind == "dot_plot" else 8)):
                self.response.positions.append(self.line_cursor)
            elif key in (pygame.K_BACKSPACE, pygame.K_DELETE) and self.response.positions:
                self.response.positions.pop()
        elif task.kind == "box_plot":
            self.marker = (self.marker - dy) % 5
            self.response.positions[self.marker] = max(Fraction(task.minimum), min(Fraction(task.maximum),
                self.response.positions[self.marker] + Fraction(dx, task.denominator)))
        elif task.kind == "bars":
            self.bar = (self.bar + dx) % len(task.labels)
            self.response.heights[self.bar] = max(0, min(task.maximum, self.response.heights[self.bar] + dy))
        elif task.kind == "tiles":
            y = max(0, min(task.rows - 1, self.cursor[1] - dy))
            width = task.columns // task.strip_partitions[y] if task.strip_partitions else 1
            x = max(0, min(task.columns // width - 1, self.cursor[0] // width + dx)) * width
            self.cursor = (x, y)
            if enter:
                self.paint_tile(task, self.cursor, self.color)
            elif key in (pygame.K_BACKSPACE, pygame.K_DELETE):
                self.paint_tile(task, self.cursor, 0)
            elif key == pygame.K_TAB:
                self.color = (self.color + 1) % (len(task.counts) + 1)
        elif task.kind in ("order", "select"):
            index = key - pygame.K_1
            if 0 <= index < len(self.card_order):
                selected = self.card_order[index]
                if selected in self.response.indices:
                    self.response.indices.remove(selected)
                else:
                    self.response.indices.append(selected)

    def handle_key(self, key: int) -> None:
        self.cancel_pointer()
        if key == pygame.K_ESCAPE:
            self.perform("catalog" if self.lesson is not None else "close")
        elif self.lesson is None:
            if key in (pygame.K_UP, pygame.K_DOWN) and self.available:
                self.focus = (self.focus + (1 if key == pygame.K_DOWN else -1)) % len(self.available)
                self.page = self.focus // 8
            elif key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
                self.perform("grade_prev" if key == pygame.K_PAGEUP else "grade_next")
            elif key in (pygame.K_LEFT, pygame.K_RIGHT):
                tracks = ("core", "enrichment", "algebra")
                self.perform(tracks[(tracks.index(self.track) + (1 if key == pygame.K_RIGHT else -1)) % 3])
            elif self.track == "algebra" and key in (pygame.K_HOME, pygame.K_END):
                self.perform("unit_prev" if key == pygame.K_HOME else "unit_next")
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.perform("start")
        elif key in (pygame.K_F5, pygame.K_F6):
            self.set_stage(self.stage + (1 if key == pygame.K_F6 else -1))
        elif key == pygame.K_F4:
            self.perform("evidence")
        elif key in (pygame.K_F7, pygame.K_F8):
            self.perform("new_problem" if key == pygame.K_F7 else "toggle_authored")
        elif key == pygame.K_F9 and (self.task is not None or self.solution_steps):
            self.perform("steps")
        elif self.solution_steps:
            if key in (pygame.K_UP, pygame.K_DOWN):
                self.wheel(2 if key == pygame.K_UP else -2)
        elif self.solved and key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            self.perform("next")
        elif self.task is None:
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_RIGHT, pygame.K_SPACE):
                self.perform("next")
            elif key == pygame.K_LEFT:
                self.perform("previous")
            elif key in (pygame.K_UP, pygame.K_DOWN):
                self.wheel(2 if key == pygame.K_UP else -2)
        elif key == pygame.K_F2:
            self.perform("hint")
        elif key == pygame.K_F3:
            self.submit()
        else:
            self.workspace_key(key)

    def wheel(self, amount: int) -> None:
        self.scroll = max(0, min(self.max_scroll, self.scroll - amount * 70))

    def button(self, surface: pygame.Surface, command: str, label: str, rect: tuple[int, int, int, int],
               color: tuple[int, int, int] = BLUE) -> None:
        area = pygame.Rect(rect)
        self.buttons[command] = (area, label)
        pygame.draw.rect(surface, color, area, border_radius=18)
        self.text(surface, label, area.inflate(-16, -12), 28, INK, center=True)

    def label(self, surface: pygame.Surface, value: str, rect: tuple[int, int, int, int],
              size: int = 28, color: tuple[int, int, int] = INK) -> None:
        self.text(surface, value, pygame.Rect(rect), size, color)

    def entry_rect(self, index: int) -> pygame.Rect:
        task = self.board_task
        if task is not None and (task.collection or task.show_array):
            return pygame.Rect(90, 780, 560, 82)
        if task is not None and task.clock:
            return pygame.Rect(735, 470 + index * 155, 480, 82)
        if task is not None and task.ruler:
            return pygame.Rect(90 + index % 2 * 600, 680 + index // 2 * 140, 560, 82)
        return pygame.Rect(90 + index % 2 * 600, 450 + index // 2 * 150, 560, 82)

    @staticmethod
    def card_rect(index: int) -> pygame.Rect:
        return pygame.Rect(90, 365 + index * 66, 1170, 60)

    def draw(self, surface: pygame.Surface) -> None:
        self.buttons.clear()
        surface.fill((236, 242, 255))
        pygame.draw.rect(surface, INK, (0, 0, 1920, 108))
        self.label(surface, "Math Academy", (48, 20, 380, 70), 48, WHITE)
        if self.task is not None:
            if self.assessment is None:
                status = "Fixed authored example"
            else:
                state = self.profile.forms[self.assessment.id]
                status = ("Checked form: result recorded" if self.solved else
                          "Repeated form: not new evidence" if state.attempts else
                          "Fresh form: hint-assisted" if state.pending_help else "Fresh form: first response")
            self.label(surface, status, (455, 25, 490, 65), 25, WHITE)
            if self.lesson is not None and binding_for(self.lesson) is not None and STAGES[self.stage] in PARAMETER_STAGES:
                self.button(surface, "new_problem", "New problem (F7)", (960, 22, 290, 66), BLUE)
                self.button(surface, "toggle_authored", "Authored example (F8)" if not self.authored else "Use fresh (F8)",
                            (1270, 22, 340, 66), GOLD)
        self.button(surface, "close", "Back to worlds", (1630, 22, 240, 66), GOLD)
        if self.lesson is None:
            self.draw_catalog(surface)
        else:
            self.draw_lesson(surface)

    def draw_catalog(self, surface: pygame.Surface) -> None:
        self.button(surface, "grade_prev", "<", (50, 126, 70, 64))
        grade = "Algebra I" if self.grade == 9 else "Kindergarten" if self.grade == 0 else f"Grade {self.grade}"
        self.label(surface, grade, (140, 135, 320, 55), 34)
        self.button(surface, "grade_next", ">", (450, 126, 70, 64))
        self.button(surface, "core", "Core course", (565, 126, 270, 64), GOLD if self.track == "core" else WHITE)
        self.button(surface, "enrichment", "Enrichment", (865, 126, 270, 64), GOLD if self.track == "enrichment" else WHITE)
        self.button(surface, "algebra", "Algebra I", (1165, 126, 270, 64), GOLD if self.track == "algebra" else WHITE)
        if self.track == "algebra":
            self.button(surface, "unit_prev", "< Unit", (1465, 126, 180, 64), WHITE)
            self.button(surface, "unit_next", "Unit >", (1660, 126, 180, 64), WHITE)
            self.label(surface, f"Unit {self.unit + 1}: {ALGEBRA_I[self.unit].title}",
                       (660, 193, 1210, 30), 23)
        available = self.available
        for row, lesson in enumerate(available[self.page * 8:self.page * 8 + 8]):
            index = self.page * 8 + row
            self.button(surface, f"lesson:{index}", f"{lesson.id}  {lesson.title}",
                        (50, 225 + row * 85, 570, 74), GOLD if index == self.focus else WHITE)
        self.button(surface, "page_prev", "Previous page", (50, 920, 260, 62))
        self.button(surface, "page_next", "Next page", (340, 920, 280, 62))
        self.label(surface, f"{len(available)} lessons. All grades and advanced routes are open.",
                   (50, 1000, 1600, 45), 25)
        if self.next_learning is not None:
            self.button(surface, "recommend", "Next learning step", (1500, 987, 350, 50), GREEN)
        self.label(surface, "Left/Right: routes. Page Up/Down: grades. Home/End: Algebra units. Up/Down: lessons. Enter: start.",
                   (50, 1045, 1820, 30), 21)
        if not available:
            self.label(surface, "No authored lessons in this view.", (690, 250, 1100, 100), 38)
            return
        lesson = available[min(self.focus, len(available) - 1)]
        pygame.draw.rect(surface, WHITE, (660, 225, 1210, 745), border_radius=28)
        self.label(surface, lesson.title, (700, 250, 1120, 115), 46)
        self.label(surface, ", ".join(lesson.standards), (700, 375, 1110, 60), 26)
        self.label(surface, lesson.discover, (700, 445, 1110, 190), 32)
        self.label(surface, self.profile.status(lesson), (700, 650, 1110, 50), 30, (30, 121, 76))
        self.label(surface, "Scope: " + lesson.support_note, (700, 710, 1110, 120), 24)
        self.button(surface, "start", "Start lesson", (700, 855, 250, 76), GREEN)
        self.button(surface, "independent", "Try independently", (975, 855, 285, 76), BLUE)
        self.button(surface, "review", "Review", (1285, 855, 220, 76), GOLD)
        self.button(surface, "evidence", "Evidence", (1530, 855, 265, 76), WHITE)

    def evidence_text(self, lesson: CourseLesson) -> str:
        lines = [
            "LOCAL LESSON EVIDENCE",
            "Fixed authored checks and new-form first responses are tracked separately. Neither certifies mastery.",
        ]
        episode = self.profile.operation_episode(lesson)
        if episode is not None:
            lines.append("Academy follow-up: " + diagnostic_text(episode))
            if episode.transfers:
                lines.append(transfer_summary(episode))
        for stage in TASK_STAGES:
            record = self.profile.evidence(lesson, stage)
            lines.append(stage.upper())
            if record is None:
                lines.append("Not checked.")
                continue
            first = ("yes" if record.first_unaided else "no") if record.attempts else "not checked"
            lines.append(f"Checks: {record.attempts}; successful: {record.successes}; "
                         f"assisted: {record.assisted_attempts}. First check unaided and correct: {first}.")
            lines.append(f"Fresh-form first responses: {record.fresh_first_attempts}; "
                         f"correct: {record.fresh_first_correct}; unaided and correct: {record.fresh_unaided}.")
            if record.pending_help:
                lines.append("A hint was used before the next submission; assistance survives closing the lesson.")
            if stage == "retention":
                lines.append("Successful delayed check recorded." if record.delayed_at else "No successful delayed check recorded.")
            if record.last_mistake:
                lines.append("Most recent incorrect response: " + record.last_mistake)
        lines.extend(("Scope: " + lesson.support_note,
                      "Academy and story totals remain separate. Unaided first-form application can support expedition marks; "
                      "repeated immediate checks cannot manufacture eligibility. All ordinary lessons remain open."))
        return "\n".join(lines)

    def reading(self, surface: pygame.Surface, content: str) -> None:
        area = pygame.Rect(90, 260, 1730, 645)
        font = self.font(34)
        lines: list[str] = []
        for paragraph in content.split("\n"):
            lines.extend(wrap_text(paragraph, lambda value: font.size(value)[0], area.w))
            lines.append("")
        line_height = font.get_linesize() + 10
        self.max_scroll = max(0, len(lines) * line_height - area.h)
        self.scroll = min(self.scroll, self.max_scroll)
        previous = surface.get_clip()
        surface.set_clip(area)
        for index, line in enumerate(lines):
            y = area.y + index * line_height - self.scroll
            if area.y - line_height <= y < area.bottom:
                surface.blit(font.render(line, True, INK), (area.x, y))
        surface.set_clip(previous)
        if self.max_scroll:
            self.label(surface, "Scroll or use Up/Down to read the whole page.", (90, 908, 1600, 35), 23)

    def draw_lesson(self, surface: pygame.Surface) -> None:
        lesson = self.lesson
        if lesson is None:
            return
        for index, name in enumerate(STAGE_NAMES):
            self.button(surface, f"stage:{index}", name, (50 + index * 261, 125, 245, 60),
                        GOLD if self.stage == index else WHITE)
        self.label(surface, f"{lesson.id}: {lesson.title}", (65, 195, 1780, 65), 34)
        task = self.task
        if self.evidence_view:
            self.reading(surface, self.evidence_text(lesson))
        elif self.solution_steps:
            self.reading(surface, "Verified solution steps\nThe answer is revealed; this counts as assistance.\n\n"
                         + "\n".join(f"{i + 1}. {step.statement}" for i, step in enumerate(self.solution_steps)))
        elif task is None:
            content = (lesson.discover if self.stage == 0 else
                       "\n".join(f"{i + 1}. {step}" for i, step in enumerate(lesson.teaching)) +
                       "\nWatch out: " + lesson.misconception if self.stage == 1 else lesson.worked)
            episode = self.profile.operation_episode(lesson)
            if self.stage == 1 and episode is not None and episode.status == "instruction":
                content = diagnostic_text(episode) + "\n\n" + PATTERN_INSTRUCTION[episode.pattern] + "\n\n" + content
            self.reading(surface, (self.message + "\n\n" if self.message else "") + content)
        else:
            self.label(surface, task.prompt, (70, 265, 1780, 88), 32)
            pygame.draw.rect(surface, WHITE, (65, 355, 1230, 550), border_radius=24)
            pygame.draw.rect(surface, WHITE, (1320, 355, 550, 550), border_radius=24)
            self.draw_workspace(surface, task)
            self.draw_sidebar(surface, task)
        self.button(surface, "catalog", "All lessons", (50, 966, 250, 72), WHITE)
        self.button(surface, "previous", "Previous", (690, 966, 210, 72), WHITE)
        self.button(surface, "next", "Finish" if self.stage == 6 else "Next stage", (930, 966, 250, 72), GREEN)
        if (task is not None or self.solution_steps) and self.assessment is not None and self.assessment.certificate is not None:
            self.button(surface, "steps", "Back to problem (F9)" if self.solution_steps else "Solution steps (F9)",
                        (315, 966, 350, 72), GOLD)
        if task is not None and not self.solution_steps:
            self.button(surface, "reset", "Reset", (1210, 966, 180, 72), WHITE)
            self.button(surface, "hint", "Hint (F2)", (1420, 966, 200, 72), GOLD)
            self.button(surface, "check", "Check (F3)", (1650, 966, 220, 72), GREEN)
        self.label(surface, "F4: evidence. F5/F6: stages. No timers or access locks. Checked examples are not certified mastery.",
                   (50, 1045, 1820, 30), 21)

    def draw_workspace(self, surface: pygame.Surface, task: Task) -> None:
        task = self.board_task or task
        if task.kind == "entry":
            if task.show_array:
                rows, columns = task.row_equation
                self.label(surface, "Each dot is one object.", (90, 375, 1050, 50), 28)
                for y in range(rows):
                    for x in range(columns):
                        center = (round(140 + (x + .5) * 950 / columns),
                                  round(430 + (y + .5) * 260 / rows))
                        pygame.draw.circle(surface, BLUE, center, 24)
                        pygame.draw.circle(surface, INK, center, 24, 2)
            if task.ruler:
                unit, a, b = task.ruler
                self.label(surface, f"Ruler ({unit}): both strips start at zero.", (90, 370, 1050, 40), 26)
                for tick in range(13):
                    x = 160 + tick * 80
                    pygame.draw.line(surface, (205, 211, 226), (x, 420), (x, 555), 1)
                for name, length, y, color in (("A", a, 432, BLUE), ("B", b, 482, GOLD)):
                    self.label(surface, name, (90, y - 15, 50, 40), 28)
                    pygame.draw.rect(surface, color, (160, y, length * 80, 20))
                    pygame.draw.rect(surface, INK, (160, y, length * 80, 20), 2)
                pygame.draw.line(surface, INK, (160, 555), (1120, 555), 3)
                for tick in range(13):
                    x = 160 + tick * 80
                    pygame.draw.line(surface, INK, (x, 547), (x, 563), 2)
                    self.text(surface, str(tick), pygame.Rect(x - 25, 566, 50, 35), 24, center=True)
            if task.clock:
                center, radius = (380, 625), 205
                pygame.draw.circle(surface, WHITE, center, radius)
                pygame.draw.circle(surface, INK, center, radius, 4)
                for number in range(1, 13):
                    x, y = clock_point(number, radius * .78, center)
                    self.text(surface, str(number), pygame.Rect(round(x) - 25, round(y) - 22, 50, 44), 30, center=True)
                short, long = clock_hands(task.clock[0], task.clock[1], radius, center)
                pygame.draw.line(surface, BLUE, center, long, 6)
                pygame.draw.line(surface, INK, center, short, 10)
                pygame.draw.circle(surface, INK, center, 8)
                self.label(surface, "Short dark hand: hour. Long blue hand: minutes.", (105, 375, 1000, 40), 24)
            if task.collection:
                self.label(surface, "Each dot is one object.", (90, 375, 1050, 50), 28)
                columns, rows = len(task.collection[0]), len(task.collection)
                if task.collection_groups:
                    self.label(surface, "Group A", (90, 430, 130, 40), 24)
                    self.label(surface, "Group B", (90, 560, 130, 40), 24)
                    pygame.draw.line(surface, (160, 165, 190), (90, 560), (1100, 560), 2)
                for y, row in enumerate(task.collection):
                    for x, cell in enumerate(row):
                        if cell == "x":
                            left, width = (230, 850) if task.collection_groups else (140, 950)
                            center = (round(left + (x + .5) * width / columns),
                                      round(430 + (y + .5) * 260 / rows))
                            pygame.draw.circle(surface, BLUE, center, 24)
                            pygame.draw.circle(surface, INK, center, 24, 2)
            for index, label in enumerate(task.labels):
                rect = self.entry_rect(index)
                if task.one_to_one:
                    pygame.draw.circle(surface, BLUE, (rect.x + 14, rect.y - 35), 12)
                self.label(surface, label, (rect.x + (40 if task.one_to_one else 0), rect.y - 62, rect.w - (40 if task.one_to_one else 0), 55), 28)
                pygame.draw.rect(surface, (237, 244, 255), rect, border_radius=15)
                pygame.draw.rect(surface, BLUE if self.field == index else (176, 184, 210), rect, 4, border_radius=15)
                self.text(surface, self.response.entries[index] or "...", rect.inflate(-20, -12), 35)
        elif task.kind == "sequence":
            self.label(surface, f"Start: {task.start}. End: {task.stop}. Step: {task.step}. Include both endpoints.",
                       (110, 380, 1100, 65), 30)
            self.label(surface, f"Enter term {len(self.response.sequence) + 1} of {len(task.sequence)}.",
                       (110, 460, 1100, 70), 36)
            self.label(surface, "Your count: " + ", ".join(str(value) for value in self.response.sequence[-15:]),
                       (110, 540, 1100, 130), 30)
            rect = pygame.Rect(120, 690, 900, 85)
            pygame.draw.rect(surface, (237, 244, 255), rect, border_radius=16)
            self.text(surface, self.input or "Type the next number, then Check or Enter.", rect.inflate(-20, -12), 34)
        elif task.kind in ("select", "order"):
            for row, index in enumerate(self.card_order):
                rect = self.card_rect(row)
                selected = index in self.response.indices
                pygame.draw.rect(surface, (205, 238, 224) if selected else (237, 244, 255), rect, border_radius=12)
                mark = (str(self.response.indices.index(index) + 1) if task.kind == "order" else "X") if selected else "-"
                self.label(surface, f"{row + 1}. [{mark}] {task.cards[index]}",
                           (rect.x + 14, rect.y + 3, rect.w - 24, rect.h - 6), 26)
        elif task.kind == "tiles":
            if task.layout == "circle":
                self.draw_circles(surface, task)
                return
            rect, _ = self.tile_rect(task)
            construction = self.grid_representation(task)
            grid = self.tile_transform(task)
            if task.cell_targets:
                for x, label in enumerate(task.column_labels):
                    cell = grid.cell_rect((x, 0))
                    self.label(surface, label, (cell.x, rect.y - 36, cell.width, 32), 20)
                for y, label in enumerate(task.row_labels):
                    cell = grid.cell_rect((0, y))
                    self.label(surface, label, (rect.x - 65, cell.y, 60, cell.height), 20)
            for y in range(task.rows):
                for x in range(task.columns):
                    color = construction.color_at((x, y))
                    square_bounds = grid.cell_rect((x, y))
                    square = pygame.Rect(square_bounds.x, square_bounds.y,
                                         square_bounds.width, square_bounds.height)
                    pygame.draw.rect(surface, COLORS[color - 1] if color else (245, 247, 252), square)
                    if not task.strip_partitions:
                        pygame.draw.rect(surface, (145, 153, 183), square, 2)
                        if (x, y) == self.cursor:
                            pygame.draw.rect(surface, INK, square.inflate(-6, -6), 3)
            if task.strip_partitions:
                for y, parts in enumerate(task.strip_partitions):
                    width = task.columns // parts
                    for part in range(parts):
                        first = grid.cell_rect((part * width, y))
                        last = grid.cell_rect(((part + 1) * width - 1, y))
                        piece = pygame.Rect(first.x, first.y, last.right - first.x, first.height)
                        pygame.draw.rect(surface, (145, 153, 183), piece, 2)
                        if self.cursor[1] == y and part == self.cursor[0] // width:
                            pygame.draw.rect(surface, INK, piece.inflate(-6, -6), 3)
                    self.label(surface, "AB"[y], (rect.x - 42, rect.y + y * rect.h // 2, 38, rect.h // 2), 28)
            if task.fraction_area_model:
                self.label(surface, "1 unit", (rect.x, rect.y - 30, rect.w, 28), 23)
                self.label(surface, "1 unit", (rect.x - 95, rect.y + rect.h // 2 - 15, 90, 30), 23)
        elif task.kind == "plot":
            graph = self.graph_transform(task)
            rect = pygame.Rect(graph.plot.x, graph.plot.y, graph.plot.width, graph.plot.height)
            unit = float(graph.scale)
            for x in range(task.bounds[0], task.bounds[1] + 1):
                px = graph.to_screen((x, task.bounds[2]))[0]
                pygame.draw.line(surface, INK if x == 0 else (215, 220, 235), (px, rect.y), (px, rect.bottom), 2 if x == 0 else 1)
                self.label(surface, str(x), (px - 16, rect.bottom + 5, 40, 25), 18)
            for y in range(task.bounds[2], task.bounds[3] + 1):
                py = graph.to_screen((task.bounds[0], y))[1]
                pygame.draw.line(surface, INK if y == 0 else (215, 220, 235), (rect.x, py), (rect.right, py), 2 if y == 0 else 1)
                self.label(surface, str(y), (rect.x - 35, py - 12, 35, 25), 18)
            points = [self.graph_position(task, point) for point in self.response.points]
            if task.reference_points:
                source = [self.graph_position(task, point) for point in task.reference_points]
                if len(source) > 1:
                    pygame.draw.lines(surface, (115, 120, 140), len(source) > 2, source, 2)
                for index, point in enumerate(source):
                    pygame.draw.circle(surface, (115, 120, 140), point, 5)
                    self.label(surface, "ABCDEFGH"[index], (point[0] + 8, point[1] + 6, 28, 28), 18)
            if task.curve:
                try:
                    coefficients = curve_coefficients(self.response.points, 1 if task.curve == "linear" else 2)
                except ValueError:
                    coefficients = ()
                if coefficients:
                    curve_points: list[tuple[int, int]] = []
                    previous_clip = surface.get_clip()
                    surface.set_clip(rect)
                    for index in range(501):
                        x = task.bounds[0] + (task.bounds[1] - task.bounds[0]) * index / 500
                        y = sum(float(coefficient) * x ** power for power, coefficient in enumerate(coefficients))
                        curve_points.append((round(rect.x + (x - task.bounds[0]) * unit),
                                             round(rect.bottom - (y - task.bounds[2]) * unit)))
                    pygame.draw.lines(surface, BLUE, False, curve_points, 4)
                    surface.set_clip(previous_clip)
            elif len(points) > 1 and (task.ordered or task.closed):
                pygame.draw.lines(surface, BLUE, task.closed and len(points) > 2, points, 4)
            for index, point in enumerate(points):
                pygame.draw.circle(surface, BLUE, point, 10)
                self.label(surface, str(index + 1), (point[0] + 12, point[1] - 25, 30, 30), 20)
            cursor = self.graph_position(task, self.cursor)
            pygame.draw.circle(surface, INK, cursor, 14, 2)
        elif task.kind in ("number_line", "box_plot", "dot_plot"):
            area = self.work_area()
            axis_labels = set(number_axis_labels(task.minimum, task.maximum))
            axis_y = area.bottom - 70 if task.kind == "box_plot" else area.centery
            y = axis_y - 140 if task.kind == "box_plot" else axis_y
            pygame.draw.line(surface, INK, (self.line_x(task, Fraction(task.minimum)), axis_y),
                             (self.line_x(task, Fraction(task.maximum)), axis_y), 4)
            for tick in range((task.maximum - task.minimum) * task.denominator + 1):
                value = Fraction(task.minimum) + Fraction(tick, task.denominator)
                x = self.line_x(task, value)
                pygame.draw.line(surface, INK, (x, axis_y - 9), (x, axis_y + 9), 2)
                if value.denominator == 1 and value in axis_labels:
                    self.label(surface, str(value), (x - 20, axis_y + 20, 55, 35), 23)
            for index, value in enumerate(self.response.positions):
                x = self.line_x(task, value)
                height = y - 27 * (self.response.positions[:index].count(value) + 1) if task.kind == "dot_plot" else y
                if task.solution_relation:
                    flags = self.response.entries
                    if len(flags) == 2 and flags[0] in ("left", "right"):
                        edge = self.line_x(task, Fraction(task.minimum if flags[0] == "left" else task.maximum))
                        pygame.draw.line(surface, BLUE, (x, height), (edge, height), 8)
                        inward = 12 if flags[0] == "left" else -12
                        pygame.draw.lines(surface, BLUE, False,
                                          [(edge+inward, height-10), (edge, height), (edge+inward, height+10)], 4)
                    if len(flags) == 2 and flags[1] in ("open", "closed"):
                        pygame.draw.circle(surface, (245, 247, 252), (x, height), 11)
                        pygame.draw.circle(surface, BLUE, (x, height), 11, 0 if flags[1] == "closed" else 3)
                    else:
                        pygame.draw.line(surface, INK, (x, height-10), (x, height+10), 3)
                        self.label(surface, "Choose endpoint", (x-90, height-60, 200, 35), 22)
                else:
                    pygame.draw.circle(surface, BLUE, (x, height), 10)
                if task.kind == "dot_plot":
                    continue
                name = ("Min", "Q1", "Median", "Q3", "Max")[index] + ": " if task.kind == "box_plot" else ""
                self.label(surface, name + str(value), (x - 60, y - 145 + (index % 2) * 55, 150, 42), 22)
            if task.kind == "box_plot":
                values = self.response.positions
                if values == sorted(values):
                    xs = [self.line_x(task, value) for value in values]
                    pygame.draw.rect(surface, BLUE, (xs[1], y - 45, max(1, xs[3] - xs[1]), 90), 3)
                    pygame.draw.line(surface, INK, (xs[2], y - 45), (xs[2], y + 45), 4)
                    pygame.draw.line(surface, INK, (xs[0], y), (xs[1], y), 3)
                    pygame.draw.line(surface, INK, (xs[3], y), (xs[4], y), 3)
                    for x in (xs[0], xs[4]):
                        pygame.draw.line(surface, INK, (x, y - 25), (x, y + 25), 3)
                pygame.draw.circle(surface, GOLD, (self.line_x(task, values[self.marker]), y), 17, 3)
            else:
                pygame.draw.circle(surface, INK, (self.line_x(task, self.line_cursor), y), 17, 2)
            if task.solution_relation:
                for index, (command, label) in enumerate((
                    ("ray_left", "Left ray [L]"), ("ray_right", "Right ray [R]"),
                    ("ray_open", "Open [O]"), ("ray_closed", "Closed [C]"),
                )):
                    active = command.removeprefix("ray_") in self.response.entries
                    self.button(surface, command, label, (100+index*285, 760, 265, 60),
                                GOLD if active else (224, 234, 252))
                self.label(surface, "Arrow: all real values in that direction, beyond the window.",
                           (100, 415, 1120, 40), 26)
        elif task.kind == "bars":
            if not task.histogram:
                self.label(surface, "Source counts: " + "; ".join(
                    f"{label}: {height}" for label, height in zip(task.labels, task.heights)),
                    (100, 360, 1160, 45), 25)
            rect = self.bar_rect()
            slot = rect.w / len(task.labels)
            for value in range(task.maximum + 1):
                y = round(rect.bottom - value / task.maximum * rect.h)
                pygame.draw.line(surface, (218, 222, 236), (rect.x, y), (rect.right, y))
                self.label(surface, str(value), (rect.x - 40, y - 12, 35, 28), 18)
            for index, label in enumerate(task.labels):
                height = self.response.heights[index]
                gap = 0 if task.histogram else 8
                bar = pygame.Rect(round(rect.x + index * slot + gap),
                                  round(rect.bottom - height / task.maximum * rect.h),
                                  round(slot - 2 * gap), round(height / task.maximum * rect.h))
                pygame.draw.rect(surface, BLUE if index == self.bar else (112, 183, 251), bar)
                if task.histogram:
                    pygame.draw.rect(surface, INK, bar, 2)
                self.label(surface, label, (round(rect.x + index * slot), rect.bottom + 12, round(slot), 48), 22)
                self.label(surface, str(height), (round(rect.x + index * slot + slot / 2 - 20),
                                                max(rect.y, bar.y - 30), 50, 30), 22)

    def draw_sidebar(self, surface: pygame.Surface, task: Task) -> None:
        instructions = {
            "entry": "Type each answer. Tab selects the next box. Fractions such as 3/4 are accepted.",
            "sequence": "Type each counting number, including the first and last. Enter checks one term at a time.",
            "order": "Click cards in the order of your argument. Click a selected card again to remove it. Keys 1-8 also select.",
            "select": "Select every correct claim, and no incorrect ones. Click again to deselect. Keys 1-8 also select.",
            "tiles": "Paint with a color or Erase. Arrows move; Enter paints; Tab changes color. For partition tasks: +/- changes columns or sectors; Page Up/Down changes rows or wholes.",
            "plot": "Click grid intersections; drag points to move them. Arrows move the ring; Enter places a point; Backspace removes the last.",
            "number_line": "Click or drag markers. Arrows move by one tick; Enter places; Backspace removes. For partition tasks, +/- changes the equal parts per unit.",
            "bars": "Click or drag to set bar heights. Left/Right selects a bar; Up/Down changes its height by one.",
            "box_plot": "Choose Min, Q1, Median, Q3, or Max below; click or drag on the line. Up/Down selects a marker; Left/Right moves it.",
            "dot_plot": "Click the axis to add an observation, even at a repeated value. Drag dots to move them. Arrows move; Enter adds; Backspace removes.",
        }
        if task.kind == "tiles" and task.strip_partitions:
            instructions["tiles"] = "Paint each whole part from the left. Arrows move between parts; Enter paints; Tab changes color to erase."
        elif task.kind == "tiles" and task.cell_targets:
            instructions["tiles"] = "Columns name the first draw; rows name the second. Mark every pair in the event. Arrows move; Enter marks; Tab selects erase."
        if task.kind == "entry" and "dollars" in task.answer_formats:
            instructions["entry"] = "Type dollars with two digits after the decimal, like 1.05. Tab selects the next box."
        elif task.kind == "entry" and "numeral" in task.answer_formats:
            instructions["entry"] = "Use whole-number digits for numeral fields. Tab selects the next box."
        elif task.kind == "entry" and task.row_equation:
            instructions["entry"] = "Write the row addends and the total on either side of =."
        self.label(surface, instructions[task.kind], (1350, 380, 485, 130), 25)
        feedback_rect = (1350, 515, 485, 335 if self.solved else 115)
        self.label(surface, self.message or "Build your response, then Check. Hints are recorded as assistance.",
                   feedback_rect, 26, (165, 44, 58) if self.error else (31, 109, 76))
        if self.solved:
            return
        if task.kind in ("entry", "sequence"):
            keys = (
                ["7", "8", "9", "backspace", "4", "5", "6", "-", "1", "2", "3", "/",
                 ".", "0", "+", "=", "<", ">", "clear", "letters"],
                list("abcdefghijklmnopqrstuvwxyz") + ["space", "backspace", "clear", "letters"],
                ["+", "=", "<", ">", ":", ",", "(", ")", "*", "^", "[", "]",
                 "space", "backspace", "clear", "letters"],
            )[self.keyboard_mode]
            columns = 6 if self.keyboard_mode == 1 else 4
            width = 480 // columns
            height = 43 if self.keyboard_mode < 2 else 52
            for index, value in enumerate(keys):
                label = {"backspace": "Bk", "clear": "Clear", "letters": ("ABC", "Symbols", "123")[self.keyboard_mode],
                         "space": "Space"}.get(value, value)
                self.button(surface, "key:" + value, label,
                            (1350 + index % columns * width, 642 + index // columns * (height + 5),
                             width - 7, height), (224, 234, 252))
        elif task.kind == "tiles":
            for color in range(len(task.counts) + 1):
                self.button(surface, f"color:{color}", ("Not event" if color == 0 else "In event") if task.cell_targets
                            else "Erase" if color == 0 else ("Blue", "Gold", "Green")[color - 1],
                            (1350 + color * 123, 650, 115, 65),
                            WHITE if color == 0 else COLORS[color - 1])
            if task.dynamic_grid:
                for index, (field, label, value) in enumerate((
                    ("columns", "Parts" if task.layout == "circle" else "Columns", self.response.columns),
                    ("rows", "Wholes" if task.layout == "circle" else "Rows", self.response.rows),
                )):
                    y = 735 + index * 75
                    self.label(surface, f"{label}: {value}", (1350, y + 10, 190, 50), 25)
                    self.button(surface, field + "_less", "-", (1550, y, 100, 60), (224, 234, 252))
                    self.button(surface, field + "_more", "+", (1680, y, 100, 60), (224, 234, 252))
            else:
                active = (("Not event" if self.color == 0 else "In event") if task.cell_targets else
                          "Erase" if self.color == 0 else ("Blue", "Gold", "Green")[self.color - 1])
                self.label(surface, "Active: " + active,
                           (1350, 825, 480, 50), 26)
        elif task.kind == "box_plot":
            for index, label in enumerate(("Min", "Q1", "Median", "Q3", "Max")):
                self.button(surface, f"marker:{index}", label,
                            (1350 + index % 3 * 165, 660 + index // 3 * 78, 150, 65),
                            GOLD if self.marker == index else (224, 234, 252))
        elif task.kind in ("plot", "number_line", "dot_plot", "bars"):
            for index, (command, label) in enumerate((
                ("left", "<"), ("right", ">"), ("up", "Up"), ("down", "Down"),
                ("place", "Place"), ("undo", "Undo"),
            )):
                self.button(surface, command, label,
                            (1350 + index % 3 * 165, 660 + index // 3 * 78, 150, 65), (224, 234, 252))
            if task.partition:
                self.button(surface, "parts_less", "- part", (1350, 815, 135, 60), (224, 234, 252))
                self.label(surface, f"{self.response.denominator} / unit", (1500, 825, 180, 45), 24)
                self.button(surface, "parts_more", "+ part", (1685, 815, 150, 60), (224, 234, 252))
                return
            position = (str(self.cursor) if task.kind == "plot" else str(self.line_cursor)
                        if task.kind in ("number_line", "dot_plot") else f"Bar {self.bar + 1}")
            self.label(surface, "Keyboard cursor: " + position, (1350, 830, 480, 50), 25)

    def draw_circles(self, surface: pygame.Surface, task: Task) -> None:
        for whole, (center, radius) in enumerate(self.circles(task)):
            for part in range(task.columns):
                start = -math.pi / 2 + part / task.columns * math.tau
                end = -math.pi / 2 + (part + 1) / task.columns * math.tau
                steps = max(5, math.ceil((end - start) * 30))
                points = [center] + [
                    (round(center[0] + math.cos(start + (end - start) * i / steps) * radius),
                     round(center[1] + math.sin(start + (end - start) * i / steps) * radius))
                    for i in range(steps + 1)]
                color = self.response.cells.get((part, whole), 0)
                pygame.draw.polygon(surface, COLORS[color - 1] if color else (245, 247, 252), points)
                pygame.draw.polygon(surface, INK, points, 2)
                if (part, whole) == self.cursor:
                    angle = (start + end) / 2
                    pygame.draw.circle(surface, INK, (round(center[0] + math.cos(angle) * radius * .65),
                                                     round(center[1] + math.sin(angle) * radius * .65)), 7)
            pygame.draw.circle(surface, INK, center, radius, 3)
