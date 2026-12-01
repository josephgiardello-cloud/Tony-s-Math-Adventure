"""A replayable instructional mission using the shared base-ten workmat."""
from __future__ import annotations

from collections.abc import Callable

import pygame

from interaction_ui import Action, BaseTenTool, Point, ToolButton
from lessons import ArithmeticLesson, GuidedStep, PlaceValueLesson
from manipulatives import BaseTenBoard
from representations import BaseTenRepresentation


class PlaceValueLessonTool(BaseTenTool):
    heading = "Learn place value"

    def __init__(self, lesson: PlaceValueLesson | ArithmeticLesson,
                 font: Callable[[int], pygame.font.Font], companion: str):
        super().__init__(BaseTenBoard(lesson.discover.blocks), font, "")
        self.lesson = lesson
        self.heading = lesson.heading
        self.companion = companion
        self.stage = 0
        self.practice_requested = False
        self.read_requested = False
        self.show_stage()

    @property
    def guided_stage(self) -> int:
        return len(self.lesson.demonstration) + 1

    @property
    def ready_stage(self) -> int:
        return self.guided_stage + len(self.lesson.guided_steps)

    @property
    def guided_step(self) -> GuidedStep | None:
        index = self.stage - self.guided_stage
        return self.lesson.guided_steps[index] if 0 <= index < len(self.lesson.guided_steps) else None

    @property
    def narration(self) -> str:
        step = self.guided_step
        help_text = step.hint if step is not None else ""
        return f"Step {self.stage + 1} of {self.ready_stage + 1}. {self.prompt} {help_text}".strip()

    def show_stage(self) -> None:
        self.cancel_pointer()
        step = self.guided_step
        arithmetic = isinstance(self.lesson, ArithmeticLesson)
        if self.stage == 0:
            spec = self.lesson.discover.blocks
            self.prompt = f"Help {self.companion} pack the delivery cart! {self.lesson.discover.text}"
            name, self.message = "Discover", "Bundles make it easier to carry and count our supplies."
            if arithmetic:
                self.message = "Let's plan a delivery. Watch the example, then build a different one together."
        elif self.stage < self.guided_stage:
            frame = self.lesson.demonstration[self.stage - 1]
            spec, self.prompt = frame.blocks, frame.text
            name, self.message = "Watch and learn", "Watch the blocks change. The number of supplies stays the same!"
            if arithmetic:
                self.message = "Adding and removing changes the total. Trading blocks keeps the same total."
        elif step is not None:
            spec, self.prompt = step.start, step.instruction
            name, self.message = "Your turn", step.hint
        else:
            spec = self.lesson.guided_steps[-1].goal
            self.prompt = "Your bundles fit the cart! A fresh delivery puzzle is waiting for you to solve on your own."
            name, self.message = "Ready for independent practice", "The lesson is not a test. Only your next puzzle can earn stars."
        self.board = BaseTenBoard(spec)
        self.representation = BaseTenRepresentation(self.board)
        self.pages = {unit: 0 for unit in self.board.units}
        self.focus = self.board.units[-1]
        self.caption = f"Step {self.stage + 1} of {self.ready_stage + 1}: {name}. No stars or mastery scores for lesson activity."
        self.instructions = ("Drag to the next larger column to trade 10 blocks for 1, or use Group 10. Keep the same total."
                             if step is not None
                             else "Follow the delivery mission, or pause and return to your puzzle at any time.")
        if arithmetic and step is not None:
            self.instructions = "Follow this step only. Use Add, Remove, Group 10 or Split 1, then check your blocks."
        self.keyboard_help = ("Keys: N check/continue; V read; Home replay; Esc pause. During your turn: arrows choose; Enter add; Del remove; G group; S split; R reset.")
        self.error = False
        self.read_requested = False

    def controls(self) -> list[ToolButton]:
        label = ("Start lesson" if self.stage == 0 else
                 "Check my blocks" if self.guided_step is not None else
                 "Try on my own" if self.stage == self.ready_stage else "Show next step")
        controls = [
            ToolButton(pygame.Rect(700, 60, 180, 76), "Replay", ("restart", 0)),
            ToolButton(pygame.Rect(900, 60, 180, 76), "Read", ("read", 0)),
            ToolButton(pygame.Rect(1110, 60, 350, 76), label, ("continue", 0)),
            ToolButton(pygame.Rect(1490, 60, 350, 76), "Pause lesson", ("close", 0)),
        ]
        if self.guided_step is not None:
            controls.extend(button for button in super().controls() if button.action != ("close", 0))
        return controls

    def perform(self, action: Action) -> None:
        command, _ = action
        if command == "restart":
            self.stage = 0
            self.practice_requested = False
            self.show_stage()
        elif command == "read":
            self.read_requested = True
        elif command == "close":
            self.close_requested = True
        elif command == "continue":
            step = self.guided_step
            if step is not None and not step.matches(self.board):
                self.message = f"Not packed yet! {step.hint}"
                self.error = True
            elif self.stage == self.ready_stage:
                self.practice_requested = self.close_requested = True
            else:
                self.stage += 1
                self.show_stage()
        elif self.guided_step is not None:
            super().perform(action)
        else:
            self.message = "Watch this step first. You can move the blocks during Your turn."
            self.error = True

    def pointer_down(self, pos: Point) -> None:
        super().pointer_down(pos)
        if self.guided_step is None:
            self.drag = None

    def handle_key(self, key: int) -> None:
        self.cancel_pointer()
        if key == pygame.K_n or (self.guided_step is None and key in (
                pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)):
            self.perform(("continue", 0))
        elif key == pygame.K_v:
            self.perform(("read", 0))
        elif key == pygame.K_HOME:
            self.perform(("restart", 0))
        elif key == pygame.K_ESCAPE:
            self.perform(("close", 0))
        elif self.guided_step is not None:
            super().handle_key(key)
