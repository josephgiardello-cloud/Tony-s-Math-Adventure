"""Reusable same-whole fraction strips, using the shared modal input contract."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pygame

from interaction_ui import Action, INK, Point, ToolButton, ToolText, WHITE
from manipulatives import FractionStrip, FractionStripBoard, ManipulationError
from representations import FractionStripRepresentation


@dataclass
class StripDrag:
    row: int
    numerator: int


class FractionStripTool(ToolText):
    COLORS = ((64, 156, 255), (150, 104, 248))

    def __init__(self, board: FractionStripBoard, font: Callable[[int], pygame.font.Font], prompt: str):
        self.board = board
        self.font = font
        self.prompt = prompt
        self.focus = 0
        self.strips = (pygame.Rect(360, 360, 1440, 96), pygame.Rect(360, 630, 1440, 96))
        self.drag: StripDrag | None = None
        self.pressed: Action | None = None
        self.close_requested = False
        self.message = "Build equal lengths using different partitions. Parts buttons keep the amount; clear a row to build a different fraction."
        self.error = False

    @property
    def representation(self) -> FractionStripRepresentation:
        return FractionStripRepresentation(self.board)

    def display_strip(self, row: int) -> FractionStrip:
        strip = self.board.strip(row)
        return (FractionStrip(self.drag.numerator, strip.denominator)
                if self.drag is not None and self.drag.row == row else strip)

    def controls(self) -> list[ToolButton]:
        controls = [
            ToolButton(pygame.Rect(1490, 60, 350, 76), "Back to puzzle", ("close", 0)),
            ToolButton(pygame.Rect(70, 920, 330, 72), "Check my match", ("match", 0)),
            ToolButton(pygame.Rect(420, 920, 250, 72), "Reset mat", ("reset", 0)),
            ToolButton(pygame.Rect(690, 920, 250, 72), f"Clear {'AB'[self.focus]}", ("clear", self.focus)),
        ]
        width = min(110, (1440 - 8 * (len(self.board.spec.denominators) - 1))
                    // len(self.board.spec.denominators))
        for row, rect in enumerate(self.strips):
            strip = self.board.strip(row)
            for index, denominator in enumerate(self.board.spec.denominators):
                exact = (strip.value * denominator).denominator == 1
                controls.append(ToolButton(
                    pygame.Rect(rect.x + index * (width + 8), rect.y + 132, width, 54),
                    str(denominator), (f"parts-{row}", denominator), exact))
        return controls

    def cancel_pointer(self) -> None:
        self.drag = None
        self.pressed = None

    def snapped_numerator(self, row: int, x: float) -> int:
        rect = self.strips[row]
        return self.representation.partition_index(row, x, rect.x, rect.right)

    def pointer_down(self, pos: Point) -> None:
        self.cancel_pointer()
        for button in self.controls():
            if button.rect.collidepoint(pos):
                self.pressed = button.action
                return
        for row, rect in enumerate(self.strips):
            if rect.inflate(32, 24).collidepoint(pos):
                self.focus = row
                self.drag = StripDrag(row, self.snapped_numerator(row, pos[0]))
                return

    def pointer_move(self, pos: Point) -> None:
        if self.drag is not None:
            self.drag.numerator = self.snapped_numerator(self.drag.row, pos[0])

    def pointer_up(self, pos: Point) -> None:
        drag, pressed = self.drag, self.pressed
        self.cancel_pointer()
        if drag is not None:
            if self.strips[drag.row].inflate(32, 24).collidepoint(pos):
                self.board.set_numerator(drag.row, self.snapped_numerator(drag.row, pos[0]))
                self.message = f"Strip {'AB'[drag.row]} now shows {self.board.strip(drag.row).label} of one whole."
                self.error = False
            else:
                self.message, self.error = "Drop on the same strip to set its length. Your amount has not changed.", True
        elif pressed is not None and any(b.action == pressed and b.rect.collidepoint(pos) for b in self.controls()):
            self.perform(pressed)

    def perform(self, action: Action) -> None:
        command, value = action
        self.error = False
        try:
            if command == "close":
                self.close_requested = True
            elif command == "reset":
                self.board.reset()
                self.message = "Starting strips restored. Your puzzle has not changed."
            elif command == "clear":
                self.board.clear(value)
                self.focus = value
                self.message = "This strip is zero. Choose its equal parts, then build a new amount."
            elif command == "match":
                self.board.check_match()
                left, right = self.board.strip(0), self.board.strip(1)
                self.message = f"Same length! {left.label} = {right.label}. Different partitions, same amount."
            elif command in ("parts-0", "parts-1"):
                row = int(command[-1])
                self.focus = row
                previous = self.board.strip(row)
                self.board.repartition(row, value)
                self.message = f"Same amount: {previous.label} = {self.board.strip(row).label}."
            elif command == "adjust":
                strip = self.board.strip(self.focus)
                self.board.set_numerator(self.focus, strip.numerator + value)
                self.message = f"Strip {'AB'[self.focus]} now shows {self.board.strip(self.focus).label} of one whole."
            else:
                raise ValueError(f"unknown fraction interaction action {command!r}")
        except ManipulationError as error:
            self.message, self.error = str(error), True

    def handle_key(self, key: int) -> None:
        self.cancel_pointer()
        if key == pygame.K_ESCAPE:
            self.perform(("close", 0))
        elif key in (pygame.K_UP, pygame.K_DOWN, pygame.K_TAB):
            self.focus = 1 - self.focus
        elif key in (pygame.K_LEFT, pygame.K_RIGHT):
            self.perform(("adjust", 1 if key == pygame.K_RIGHT else -1))
        elif key in (pygame.K_LEFTBRACKET, pygame.K_RIGHTBRACKET):
            current = self.board.strip(self.focus)
            choices = [d for d in self.board.spec.denominators if (current.value * d).denominator == 1
                       and (d > current.denominator if key == pygame.K_RIGHTBRACKET else d < current.denominator)]
            if choices:
                self.perform((f"parts-{self.focus}", min(choices) if key == pygame.K_RIGHTBRACKET else max(choices)))
            else:
                self.message, self.error = "No exact partition in that direction. Clear this row to build another amount.", True
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            self.perform(("match", 0))
        elif key in (pygame.K_c, pygame.K_DELETE, pygame.K_BACKSPACE):
            self.perform(("clear", self.focus))
        elif key == pygame.K_r:
            self.perform(("reset", 0))

    def draw(self, surface: pygame.Surface) -> None:
        veil = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        veil.fill((20, 10, 40, 180))
        surface.blit(veil, (0, 0))
        pygame.draw.rect(surface, (249, 248, 255), (40, 40, 1840, 1000), border_radius=36)
        self.text(surface, "Fraction workshop", pygame.Rect(70, 60, 1350, 76), 54)
        self.text(surface, self.prompt, pygame.Rect(70, 146, 1770, 66), 30)
        self.text(surface, "Same-sized wholes make a fair comparison. This workmat is guided help, not an assessment.",
                  pygame.Rect(70, 220, 1770, 40), 27)
        self.text(surface, "One whole = 1", pygame.Rect(70, 266, 270, 56), 30, center=True)
        pygame.draw.rect(surface, (255, 226, 130), (360, 280, 1440, 36), border_radius=10)
        pygame.draw.rect(surface, INK, (360, 280, 1440, 36), 2, border_radius=10)
        for row, rect in enumerate(self.strips):
            strip = self.display_strip(row)
            color = self.COLORS[row]
            self.text(surface, f"{'AB'[row]}: {strip.label}", pygame.Rect(70, rect.y, 270, 96), 48, center=True)
            pygame.draw.rect(surface, WHITE, rect)
            filled = self.representation.partition_pixel(row, strip.numerator, rect.x, rect.right) - rect.x
            if filled:
                pygame.draw.rect(surface, color, (rect.x, rect.y, filled, rect.h))
            for tick in range(1, strip.denominator):
                x = self.representation.partition_pixel(row, tick, rect.x, rect.right)
                pygame.draw.line(surface, INK, (x, rect.y), (x, rect.bottom), 2)
            pygame.draw.rect(surface, color if row == self.focus else INK, rect, 5 if row == self.focus else 2)
            handle = (rect.x + filled, rect.centery)
            pygame.draw.circle(surface, WHITE, handle, 16)
            pygame.draw.circle(surface, INK, handle, 16, 3)
            self.text(surface, f"{strip.numerator} of {strip.denominator} equal parts shaded",
                      pygame.Rect(rect.x, rect.bottom + 5, rect.w, 24), 22, center=True)
            self.text(surface, "Equal parts:", pygame.Rect(70, rect.y + 132, 270, 54), 30, center=True)
        for button in self.controls():
            command, value = button.action
            color = (226, 231, 252) if button.enabled else (237, 237, 242)
            if command == "close":
                color = (184, 238, 205)
            elif command == "match":
                color = (255, 216, 96)
            selected = command in ("parts-0", "parts-1") and self.board.strip(int(command[-1])).denominator == value
            pygame.draw.rect(surface, color, button.rect, border_radius=16)
            pygame.draw.rect(surface, INK if selected or self.pressed == button.action else (204, 205, 222),
                             button.rect, 4 if selected else 2, border_radius=16)
            self.text(surface, button.label, button.rect.inflate(-8, -4), 28,
                      INK if button.enabled else (118, 114, 132), center=True)
        left, right = self.display_strip(0), self.display_strip(1)
        relation = "<" if left.value < right.value else ">" if left.value > right.value else "="
        self.text(surface, f"{left.label} {relation} {right.label}",
                  pygame.Rect(70, 832, 1770, 66), 48, center=True)
        self.text(surface, self.message, pygame.Rect(980, 915, 860, 86), 27,
                  (160, 50, 40) if self.error else INK)
        self.text(surface, "Drag/click to build. Keys: Up/Down row; Left/Right amount; [ ] partitions; Enter check; C clear row; R reset; Esc close.",
                  pygame.Rect(70, 1000, 1770, 30), 22)
