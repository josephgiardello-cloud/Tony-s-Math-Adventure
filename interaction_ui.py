"""Reusable modal input contract and the first interactive mathematics tool."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import pygame

from manipulatives import BaseTenBoard, ManipulationError, PLACE_NAMES
from representations import BaseTenRepresentation, GridTransform

Point = tuple[float, float]
Action = tuple[str, int]
INK = (46, 36, 88)
WHITE = (255, 255, 255)
COLORS = {100: (46, 196, 96), 10: (64, 156, 255), 1: (255, 160, 50)}


class MathTool(Protocol):
    close_requested: bool

    def pointer_down(self, pos: Point) -> None: ...
    def pointer_move(self, pos: Point) -> None: ...
    def pointer_up(self, pos: Point) -> None: ...
    def cancel_pointer(self) -> None: ...
    def handle_key(self, key: int) -> None: ...
    def draw(self, surface: pygame.Surface) -> None: ...


@dataclass(frozen=True)
class ToolButton:
    rect: pygame.Rect
    label: str
    action: Action
    enabled: bool = True


@dataclass
class Drag:
    unit: int
    point: Point
    index: int | None = None  # None means a new block from the supply.


class ToolText:
    font: Callable[[int], pygame.font.Font]

    def text(self, surface: pygame.Surface, text: str, rect: pygame.Rect, size: int = 28,
             color: tuple[int, int, int] = INK, center: bool = False) -> None:
        fitted = max(16, size)
        while True:
            font = self.font(fitted)
            lines: list[str] = []
            line = ""
            for word in text.split():
                trial = f"{line} {word}".strip()
                if line and font.size(trial)[0] > rect.w:
                    lines.append(line)
                    line = word
                else:
                    line = trial
            if line:
                lines.append(line)
            if len(lines) * font.get_linesize() <= rect.h or fitted <= 16:
                break
            fitted = max(16, fitted - 2)
        y = rect.centery - len(lines) * font.get_linesize() // 2 if center else rect.y
        for line in lines:
            image = font.render(line, True, color)
            x = rect.centerx - image.get_width() // 2 if center else rect.x
            surface.blit(image, (x, y))
            y += font.get_linesize()


class BaseTenTool(ToolText):
    heading = "Build with base-ten blocks"
    caption = "Guided practice: changes here do not change the puzzle or earn stars."
    instructions = "Drag a block to a neighboring column: 10 small blocks trade for 1 bigger block, or split 1 into 10."
    keyboard_help = "Keys: Left/Right or Tab choose place; Enter add; G group; S split; Delete remove; R reset; C clear; Esc close."

    def __init__(self, board: BaseTenBoard, font: Callable[[int], pygame.font.Font], prompt: str):
        self.board = board
        self.representation = BaseTenRepresentation(board)
        self.font = font
        self.prompt = prompt
        self.block_size = 10 if 100 in board.units else 20
        self.focus = board.units[-1]
        self.pages = {unit: 0 for unit in board.units}
        width = (1780 - 24 * (len(board.units) - 1)) // len(board.units)
        self.columns = {unit: pygame.Rect(70 + i * (width + 24), 330, width, 500)
                        for i, unit in enumerate(board.units)}
        self.remove_rect = pygame.Rect(70, 850, 330, 76)
        self.drag: Drag | None = None
        self.pressed: Action | None = None
        self.close_requested = False
        self.message = "Try splitting a ten into 10 ones, then group them back. The total stays the same!"
        self.error = False

    def grid(self, unit: int) -> tuple[pygame.Rect, int, int, int, int]:
        column = self.columns[unit]
        area = pygame.Rect(column.x + 24, 452, column.w - 48, 324)
        cell_w, cell_h = {100: (108, 108), 10: (50, self.block_size * 10 + 20), 1: (42, 42)}[unit]
        cols, rows = max(1, area.w // cell_w), max(1, area.h // cell_h)
        if unit == 1:
            cols = min(10, cols)
        return area, cell_w, cell_h, cols, rows

    def page_size(self, unit: int) -> int:
        _, _, _, cols, rows = self.grid(unit)
        return cols * rows

    def normalize_pages(self) -> None:
        for unit in self.representation.units:
            last = max(0, self.representation.count(unit) - 1) // self.page_size(unit)
            self.pages[unit] = min(self.pages[unit], last)

    def blocks(self, unit: int) -> list[tuple[int, pygame.Rect]]:
        area, cell_w, cell_h, cols, _ = self.grid(unit)
        start = self.pages[unit] * self.page_size(unit)
        stop = min(self.representation.count(unit), start + self.page_size(unit))
        transform = GridTransform.from_cell_size(
            (area.x, area.y), cols, self.page_size(unit) // cols, cell_w, cell_h)
        blocks: list[tuple[int, pygame.Rect]] = []
        for index in range(start, stop):
            cell = transform.cell_rect(((index - start) % cols, (index - start) // cols))
            blocks.append((index, pygame.Rect(cell.x, cell.y, cell_w - 4, cell_h - 4)))
        return blocks

    def controls(self) -> list[ToolButton]:
        controls = [
            ToolButton(pygame.Rect(1490, 60, 350, 76), "Back to puzzle", ("close", 0)),
            ToolButton(self.remove_rect, "Remove a block", ("remove", 0), self.representation.count(self.focus) > 0),
            ToolButton(pygame.Rect(420, 850, 250, 76), "Reset mat", ("reset", 0)),
            ToolButton(pygame.Rect(690, 850, 250, 76), "Clear mat", ("clear", 0)),
        ]
        for unit, column in self.columns.items():
            actions = [("add", f"Add {unit}", self.representation.total + unit <= self.representation.maximum)]
            if unit * 10 in self.representation.units:
                actions.append(("group", "Group 10", self.representation.count(unit) >= 10))
            if unit > 1:
                actions.append(("split", "Split 1", self.representation.count(unit) > 0))
            width = (column.w - 48 - 12 * (len(actions) - 1)) // len(actions)
            for i, (command, label, enabled) in enumerate(actions):
                controls.append(ToolButton(pygame.Rect(column.x + 24 + i * (width + 12), 392, width, 58),
                                           label, (command, unit), enabled))
            controls.extend([
                ToolButton(pygame.Rect(column.x + 24, 777, 54, 44), "<", ("previous", unit), self.pages[unit] > 0),
                ToolButton(pygame.Rect(column.right - 78, 777, 54, 44), ">", ("next", unit),
                           (self.pages[unit] + 1) * self.page_size(unit) < self.representation.count(unit)),
            ])
        return controls

    def cancel_pointer(self) -> None:
        self.drag = None
        self.pressed = None

    def pointer_down(self, pos: Point) -> None:
        self.cancel_pointer()
        for button in self.controls():
            if button.rect.collidepoint(pos):
                command, unit = button.action
                if unit:
                    self.focus = unit
                if command == "add" and button.enabled:
                    self.drag = Drag(unit, pos)
                else:
                    self.pressed = button.action
                return
        for unit, column in self.columns.items():
            if column.collidepoint(pos):
                self.focus = unit
                for index, rect in self.blocks(unit):
                    if rect.collidepoint(pos):
                        self.drag = Drag(unit, pos, index)
                        return
                return

    def pointer_move(self, pos: Point) -> None:
        if self.drag is not None:
            self.drag.point = pos

    def pointer_up(self, pos: Point) -> None:
        drag, pressed = self.drag, self.pressed
        self.cancel_pointer()
        if drag is not None:
            destination = next((unit for unit, rect in self.columns.items() if rect.collidepoint(pos)), None)
            supply = next(button.rect for button in self.controls() if button.action == ("add", drag.unit))
            if drag.index is None:
                if destination == drag.unit or supply.collidepoint(pos):
                    self.perform(("add", drag.unit))
                else:
                    self.message = "Drop a new block into its matching column, or click Add."
                    self.error = True
            elif self.remove_rect.collidepoint(pos):
                self.perform(("remove", drag.unit))
            elif destination == drag.unit:
                self.message, self.error = "Same blocks, same total. Try a neighboring column to trade.", False
            elif destination == drag.unit * 10:
                self.perform(("group", drag.unit))
            elif destination is not None and destination * 10 == drag.unit:
                self.perform(("split", drag.unit))
            else:
                self.message = "Trade with a neighboring column, or drop in the Remove box."
                self.error = True
        elif pressed is not None:
            if any(button.action == pressed and button.rect.collidepoint(pos) for button in self.controls()):
                self.perform(pressed)

    def perform(self, action: Action) -> None:
        command, unit = action
        self.error = False
        try:
            if command == "close":
                self.close_requested = True
            elif command == "add":
                self.board.add(unit)
                self.pages[unit] = (self.representation.count(unit) - 1) // self.page_size(unit)
                self.message = f"Added a {PLACE_NAMES[unit]}. Your mat shows {self.representation.total}."
            elif command == "remove":
                unit = unit or self.focus
                self.board.remove(unit)
                self.message = f"Removed a {PLACE_NAMES[unit]}. Your mat shows {self.representation.total}."
            elif command == "group":
                self.board.group(unit)
                self.message = f"10 {PLACE_NAMES[unit]}s = 1 {PLACE_NAMES[unit * 10]}. Total is still {self.representation.total}!"
                self.pages[unit * 10] = (self.representation.count(unit * 10) - 1) // self.page_size(unit * 10)
            elif command == "split":
                self.board.split(unit)
                self.message = f"1 {PLACE_NAMES[unit]} = 10 {PLACE_NAMES[unit // 10]}s. Total is still {self.representation.total}!"
                self.pages[unit // 10] = (self.representation.count(unit // 10) - 1) // self.page_size(unit // 10)
            elif command == "reset":
                self.board.reset()
                self.pages = {place: 0 for place in self.representation.units}
                self.message = "The starting blocks are back. Your question has not changed."
            elif command == "clear":
                self.board.clear()
                self.pages = {place: 0 for place in self.representation.units}
                self.message = "An empty mat is zero. Add blocks to build a new number!"
            elif command in ("previous", "next"):
                page = self.pages[unit] + (1 if command == "next" else -1)
                if not 0 <= page <= max(0, self.representation.count(unit) - 1) // self.page_size(unit):
                    raise ManipulationError("There are no more blocks in that direction.")
                self.pages[unit] = page
            else:
                raise ValueError(f"unknown interaction action {command!r}")
        except ManipulationError as error:
            self.message, self.error = str(error), True
        self.normalize_pages()

    def handle_key(self, key: int) -> None:
        self.cancel_pointer()
        if key == pygame.K_ESCAPE:
            self.close_requested = True
        elif key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_TAB):
            step = -1 if key == pygame.K_LEFT else 1
            self.focus = self.representation.units[
                (self.representation.units.index(self.focus) + step) % len(self.representation.units)]
        else:
            actions = {
                pygame.K_RETURN: ("add", self.focus), pygame.K_KP_ENTER: ("add", self.focus),
                pygame.K_SPACE: ("add", self.focus), pygame.K_g: ("group", self.focus),
                pygame.K_s: ("split", self.focus), pygame.K_DELETE: ("remove", self.focus),
                pygame.K_BACKSPACE: ("remove", self.focus), pygame.K_r: ("reset", 0),
                pygame.K_c: ("clear", 0), pygame.K_PAGEUP: ("previous", self.focus),
                pygame.K_PAGEDOWN: ("next", self.focus),
            }
            if key in actions:
                self.perform(actions[key])

    @staticmethod
    def draw_block(surface: pygame.Surface, unit: int, center: Point, size: int) -> None:
        width, height = (size * 10, size * 10) if unit == 100 else (size, size * 10) if unit == 10 else (size, size)
        rect = pygame.Rect(0, 0, width, height)
        rect.center = (round(center[0]), round(center[1]))
        pygame.draw.rect(surface, COLORS[unit], rect, border_radius=2)
        for step in range(size, height, size):
            pygame.draw.line(surface, INK, (rect.x, rect.y + step), (rect.right, rect.y + step), 1)
        for step in range(size, width, size):
            pygame.draw.line(surface, INK, (rect.x + step, rect.y), (rect.x + step, rect.bottom), 1)
        pygame.draw.rect(surface, INK, rect, 2, border_radius=2)

    def draw(self, surface: pygame.Surface) -> None:
        veil = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        veil.fill((20, 10, 40, 180))
        surface.blit(veil, (0, 0))
        pygame.draw.rect(surface, (249, 248, 255), (40, 40, 1840, 1000), border_radius=36)
        self.text(surface, self.heading, pygame.Rect(70, 60, 1400, 76), 54)
        self.text(surface, self.prompt, pygame.Rect(70, 146, 1770, 66), 30)
        self.text(surface, self.caption,
                  pygame.Rect(70, 220, 1770, 40), 27)
        expression = " + ".join(f"{self.representation.count(unit)} {PLACE_NAMES[unit]}"
                                f"{'' if self.representation.count(unit) == 1 else 's'}"
                                for unit in self.representation.units)
        self.text(surface, f"{expression} = {self.representation.total}    "
                           f"(build up to {self.representation.maximum})",
                  pygame.Rect(70, 266, 1770, 56), 38, center=True)
        for unit, column in self.columns.items():
            pygame.draw.rect(surface, WHITE, column, border_radius=24)
            pygame.draw.rect(surface, COLORS[unit] if unit == self.focus else (218, 215, 232),
                             column, 5 if unit == self.focus else 2, border_radius=24)
            self.text(surface, f"{PLACE_NAMES[unit].title()}s", pygame.Rect(column.x, 340, column.w, 48),
                      36, center=True)
            for index, rect in self.blocks(unit):
                if self.drag is not None and self.drag.unit == unit and self.drag.index == index:
                    continue
                pygame.draw.rect(surface, (244, 246, 254), rect.inflate(-4, -4), border_radius=9)
                self.draw_block(surface, unit, rect.center, self.block_size)
            count = self.representation.count(unit)
            start = self.pages[unit] * self.page_size(unit) + 1 if count else 0
            stop = min(count, (self.pages[unit] + 1) * self.page_size(unit))
            self.text(surface, f"Showing {start}-{stop} of {count}",
                      pygame.Rect(column.x + 86, 779, column.w - 172, 40), 24, center=True)
        for button in self.controls():
            focused = self.pressed == button.action
            color = (226, 231, 252) if button.enabled else (237, 237, 242)
            if button.action[0] == "close":
                color = (184, 238, 205)
            elif button.action[0] == "continue":
                color = (255, 216, 96)
            pygame.draw.rect(surface, color, button.rect, border_radius=18)
            pygame.draw.rect(surface, INK if focused else (204, 205, 222), button.rect,
                             4 if focused else 2, border_radius=18)
            self.text(surface, button.label, button.rect.inflate(-14, -4), 28,
                      INK if button.enabled else (118, 114, 132), center=True)
        self.text(surface, self.message, pygame.Rect(980, 850, 860, 86), 28,
                  (160, 50, 40) if self.error else INK)
        self.text(surface, self.instructions,
                  pygame.Rect(70, 942, 1770, 36), 25)
        self.text(surface, self.keyboard_help,
                  pygame.Rect(70, 985, 1770, 36), 23)
        if self.drag is not None:
            self.draw_block(surface, self.drag.unit, self.drag.point, self.block_size)
