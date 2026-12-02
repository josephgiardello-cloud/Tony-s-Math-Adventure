"""Desktop player chooser and adult-protected player management."""
from __future__ import annotations

from collections.abc import Callable
import logging
import time

import pygame

from classroom import LocalClassroom, LocalProfile
from classroom_security import ClassroomSecurity, validate_pin
from interaction_ui import INK, WHITE, Point, ToolText
from storage import SaveError


class PlayersTool(ToolText):
    def __init__(self, classroom: LocalClassroom, security: ClassroomSecurity,
                 font: Callable[[int], pygame.font.Font], current: Callable[[], tuple[str, str]],
                 select: Callable[[str], None], clear: Callable[[str], None],
                 verify_admin: Callable[[str], None], can_manage: Callable[[], bool]):
        self.classroom, self.security, self.font = classroom, security, font
        self.current, self.select, self.clear = current, select, clear
        self.verify_admin, self.can_manage = verify_admin, can_manage
        self.close_requested = False
        self.mode = "choose"
        self.profiles: list[LocalProfile] = []
        self.selected = 0
        self.page = 0
        self.fields: list[tuple[str, str, bool, int]] = []
        self.values: list[str] = []
        self.field = 0
        self.message = ""
        self.error = False
        self.recovery = ""
        self.pending_action: str | None = None
        self.admin_until = 0.0
        self.admin_revision = b""
        self.pressed: str | None = None
        self.refresh()
        self.selected = next((i for i, profile in enumerate(self.profiles)
                              if profile.identifier == self.current()[0]), 0)
        self.page = self.selected // 6

    def refresh(self) -> None:
        try:
            self.profiles = self.classroom.profiles()
            self.selected = min(self.selected, len(self.profiles) - 1)
            self.page = self.selected // 6
        except (SaveError, OSError) as error:
            logging.error("Cannot list players: %s", error)
            self.profiles = []
            self.message, self.error = str(error), True

    def admin_active(self) -> bool:
        return (time.monotonic() < self.admin_until
                and self.admin_revision == self.security.fingerprint())

    def start(self, mode: str) -> None:
        if not self.can_manage():
            raise ValueError("Current progress is not safely saved. Resolve the save warning first.")
        if not self.security.configured():
            self.pending_action = mode if mode != "admin" else None
            self.mode = "setup"
            self.fields = [("Admin password (7-128 characters)", "password", True, 128),
                           ("Confirm admin password", "confirm", True, 128),
                           ("Default player PIN for browser (six digits)", "pin", True, 6)]
        elif not self.admin_active():
            self.admin_until, self.admin_revision = 0, b""
            self.pending_action = mode if mode != "admin" else None
            self.mode = "login"
            self.fields = [("Admin password", "password", True, 128)]
        elif mode == "create":
            self.mode = mode
            self.fields = [("Player nickname", "name", False, 40),
                           ("Player PIN for browser (six digits)", "pin", True, 6)]
        elif mode == "reset":
            if not self.profiles or self.profiles[self.selected].error:
                raise ValueError("Choose a readable player first.")
            self.mode = mode
            self.fields = [("Type RESET to confirm", "confirm", False, 5)]
        else:
            return
        self.values = [""] * len(self.fields)
        self.field = 0
        self.message, self.error = "", False

    def buttons(self) -> list[tuple[str, str, pygame.Rect]]:
        if self.mode == "choose":
            result = [(f"profile:{index}", profile.name, pygame.Rect(160, 250 + (index % 6) * 92, 850, 76))
                      for index, profile in enumerate(self.profiles) if index // 6 == self.page]
            result.extend([
                ("previous", "Previous", pygame.Rect(160, 820, 200, 66)),
                ("next", "Next", pygame.Rect(380, 820, 200, 66)),
                ("select", "Play as selected", pygame.Rect(1120, 250, 600, 86)),
                ("create", "Create player", pygame.Rect(1120, 365, 600, 86)),
                ("reset", "Clear selected results", pygame.Rect(1120, 480, 600, 86)),
                ("admin", "Sign out admin" if time.monotonic() < self.admin_until else "Admin setup / sign in",
                 pygame.Rect(1120, 595, 600, 86)),
                ("close", "Back to worlds", pygame.Rect(1120, 820, 600, 80)),
            ])
            return result
        if self.mode == "recovery":
            return [("back", "I saved the recovery code", pygame.Rect(530, 780, 860, 86))]
        return [("submit", "Continue" if self.mode in ("setup", "login") else
                 "Create player" if self.mode == "create" else "Clear results",
                 pygame.Rect(1030, 800, 570, 86)),
                ("back", "Cancel", pygame.Rect(320, 800, 570, 86))]

    def submit(self) -> None:
        data = {field[1]: value for field, value in zip(self.fields, self.values)}
        if not self.can_manage():
            raise ValueError("Current progress is not safely saved. Resolve the save warning first.")
        if self.mode == "setup":
            if data["password"] != data["confirm"]:
                raise ValueError("The admin passwords do not match.")
            self.recovery = self.security.initialize(data["password"], data["pin"])
            self.admin_revision = self.security.fingerprint()
            self.admin_until = time.monotonic() + 900
            self.values = []
            self.fields = []
            self.mode = "recovery"
            return
        if self.mode == "login":
            self.verify_admin(data["password"])
            self.admin_revision = self.security.fingerprint()
            self.admin_until = time.monotonic() + 900
            self.values, self.fields = [], []
            self.mode = "choose"
            pending, self.pending_action = self.pending_action, None
            if pending:
                self.start(pending)
            else:
                self.message, self.error = "Admin signed in for up to 15 minutes or until this screen closes.", False
            return
        if not self.admin_active():
            self.admin_until, self.admin_revision = 0, b""
            raise ValueError("Admin access expired or changed. Cancel and sign in again.")
        if self.mode == "create":
            validate_pin(data["pin"])
            identifier = self.classroom.create(data["name"])
            try:
                self.security.set_pin(identifier, data["pin"])
            except (SaveError, OSError) as error:
                self.mode, self.fields, self.values = "choose", [], []
                self.refresh()
                raise SaveError(f"Player created, but the browser PIN was not saved. Set it in the browser teacher overview. {error}") from error
            self.admin_revision = self.security.fingerprint()
            self.refresh()
            self.selected = next(i for i, profile in enumerate(self.profiles) if profile.identifier == identifier)
            self.page = self.selected // 6
            self.message = "Player created and selected. Choose Play to begin."
        elif self.mode == "reset":
            if data["confirm"] != "RESET":
                raise ValueError("Type RESET to confirm clearing this player's results.")
            name = self.profiles[self.selected].name
            self.clear(self.profiles[self.selected].identifier)
            self.message = f"Results cleared for {name}. Profile and settings were kept."
        self.mode = "choose"
        self.fields = []
        self.values = []
        self.error = False

    def activate(self, action: str) -> None:
        try:
            if action.startswith("profile:"):
                self.selected = int(action.split(":")[1])
            elif action == "previous":
                self.page = max(0, self.page - 1)
                self.selected = self.page * 6
            elif action == "next" and (self.page + 1) * 6 < len(self.profiles):
                self.page += 1
                self.selected = self.page * 6
            elif action == "select":
                if not self.profiles or self.profiles[self.selected].error:
                    raise ValueError("Choose a readable player first.")
                self.select(self.profiles[self.selected].identifier)
                self.close_requested = True
            elif action in ("create", "reset"):
                self.start(action)
            elif action == "admin":
                if time.monotonic() < self.admin_until:
                    self.admin_until, self.admin_revision = 0, b""
                    self.message, self.error = "Admin signed out.", False
                else:
                    self.start("admin")
            elif action == "submit":
                self.submit()
            elif action == "back":
                pending = self.pending_action if self.mode == "recovery" else None
                self.pending_action = None
                self.mode = "choose"
                self.fields, self.values, self.recovery = [], [], ""
                self.message, self.error = "", False
                self.refresh()
                if pending:
                    self.start(pending)
            elif action == "close":
                self.close_requested = True
        except (SaveError, ValueError, OSError) as error:
            logging.error("Player management failed: %s", error)
            self.message, self.error = str(error), True

    def text_input(self, text: str) -> None:
        if not self.fields:
            return
        limit = self.fields[self.field][3]
        self.values[self.field] = (self.values[self.field] +
                                   "".join(ch for ch in text if ch.isprintable()))[:limit]

    def handle_key(self, key: int) -> None:
        if key == pygame.K_ESCAPE:
            self.activate("close" if self.mode == "choose" else "back")
        elif self.fields:
            if key == pygame.K_TAB:
                self.field = (self.field + 1) % len(self.fields)
            elif key == pygame.K_BACKSPACE:
                self.values[self.field] = self.values[self.field][:-1]
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                if self.field + 1 < len(self.fields):
                    self.field += 1
                else:
                    self.activate("submit")
        elif self.mode == "recovery" and key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.activate("back")
        elif self.mode == "choose" and self.profiles:
            if key in (pygame.K_UP, pygame.K_DOWN):
                self.selected = (self.selected + (-1 if key == pygame.K_UP else 1)) % len(self.profiles)
                self.page = self.selected // 6
            elif key in (pygame.K_LEFT, pygame.K_PAGEUP):
                self.activate("previous")
            elif key in (pygame.K_RIGHT, pygame.K_PAGEDOWN):
                self.activate("next")
            elif key == pygame.K_n:
                self.activate("create")
            elif key == pygame.K_r:
                self.activate("reset")
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.activate("select")

    def cancel_pointer(self) -> None:
        self.pressed = None

    def pointer_down(self, pos: Point) -> None:
        self.pressed = None
        for i in range(len(self.fields)):
            if pygame.Rect(320, 325 + i * 145, 1280, 72).collidepoint(pos):
                self.field = i
                return
        for action, _, rect in self.buttons():
            if rect.collidepoint(pos):
                self.pressed = action
                return

    def pointer_move(self, pos: Point) -> None:
        pass

    def pointer_up(self, pos: Point) -> None:
        action, self.pressed = self.pressed, None
        if action and any(name == action and rect.collidepoint(pos) for name, _, rect in self.buttons()):
            self.activate(action)

    def draw(self, surface: pygame.Surface) -> None:
        pygame.draw.rect(surface, (245, 246, 255), (40, 40, 1840, 1000), border_radius=32)
        pygame.draw.rect(surface, (100, 90, 180), (40, 40, 1840, 1000), 5, border_radius=32)
        title = {"choose": "Players", "setup": "Set up admin access", "login": "Admin sign in", "recovery": "Save your recovery code",
                 "create": "Create a player", "reset": "Clear player results"}[self.mode]
        self.text(surface, title, pygame.Rect(140, 70, 1600, 70), 54)
        if self.mode == "choose":
            self.text(surface, f"Current player: {self.current()[1]}. Select a player, then choose Play. "
                      "Keys: Up/Down select, Enter play, N create, R reset.",
                      pygame.Rect(140, 155, 1640, 70), 28)
        elif self.mode == "setup":
            self.text(surface, "Choose an admin password and a six-digit PIN for the default player in the browser. Longer passwords are safer.",
                      pygame.Rect(320, 155, 1280, 100), 30)
        elif self.mode == "login":
            self.text(surface, "Sign in once to manage players. Access ends after 15 minutes or when Players closes.",
                      pygame.Rect(320, 155, 1280, 100), 30)
        elif self.mode == "recovery":
            self.text(surface, "Save this code privately. It is shown only once and can reset the adult password in the browser.",
                      pygame.Rect(300, 190, 1320, 120), 32)
            self.text(surface, self.recovery, pygame.Rect(300, 365, 1320, 100), 38, center=True)
            self.text(surface, "If both password and recovery code are lost, access cannot be recovered.",
                      pygame.Rect(300, 510, 1320, 90), 30)
        elif self.mode == "reset":
            name = self.profiles[self.selected].name
            self.text(surface, f"Clear ALL progress for {name}? Stars, rewards and learning history will be reset. "
                      "Their profile and settings remain. A backup may retain old results. Close other game windows first.",
                      pygame.Rect(320, 150, 1280, 120), 30)
        else:
            self.text(surface, "Use a nickname. The PIN is needed to open this player in the browser.",
                      pygame.Rect(320, 160, 1280, 70), 30)
        for i, (label, _, secret, _) in enumerate(self.fields):
            y = 285 + i * 145
            self.text(surface, label, pygame.Rect(320, y, 1280, 38), 29)
            rect = pygame.Rect(320, y + 40, 1280, 72)
            pygame.draw.rect(surface, WHITE, rect, border_radius=12)
            pygame.draw.rect(surface, (35, 110, 200) if i == self.field else (160, 165, 190), rect, 3, border_radius=12)
            value = "*" * len(self.values[i]) if secret else self.values[i]
            self.text(surface, value, rect.inflate(-24, -10), 30)
        for action, label, rect in self.buttons():
            selected = action == f"profile:{self.selected}"
            pygame.draw.rect(surface, (110, 180, 240) if selected else (220, 229, 248), rect, border_radius=18)
            pygame.draw.rect(surface, (45, 80, 145), rect, 3, border_radius=18)
            self.text(surface, label, rect.inflate(-20, -8), 32, center=True)
        if self.message:
            self.text(surface, self.message, pygame.Rect(140, 930, 1640, 70), 27,
                      (165, 30, 30) if self.error else (20, 105, 50))
