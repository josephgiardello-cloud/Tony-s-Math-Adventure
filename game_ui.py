"""Pygame front end for Tony's Math Adventure.

Everything is drawn on a 1920x1080 canvas that is smoothly scaled into a
resizable window (F11 toggles full screen). Art lives in assets/; every asset
has a drawn fallback so the game still runs if a file is missing.
"""
from __future__ import annotations

import array
import asyncio
import hashlib
import logging
import math
import os
from pathlib import Path
import random
import subprocess
import sys
import threading
import time
from dataclasses import replace

import pygame

try:
    import edge_tts  # optional: natural neural voice (needs internet the first time a line is spoken)
except ImportError:
    edge_tts = None

import math_adventure as ma
import visuals
from classroom import LocalClassroom
from classroom_security import ClassroomSecurity
from accessibility import AccessibilitySettings
from fraction_ui import FractionStripTool
from interaction_ui import BaseTenTool, MathTool, Point
from learning import CATALOG, MISCONCEPTIONS, LearnerProfile, Selection, skill_label
from lesson_ui import PlaceValueLessonTool
from lessons import ArithmeticLesson, arithmetic_lesson, place_value_lesson
from expeditions import LOCATIONS, LOCATION_BY_KEY, ExpeditionProgress, Location
from manipulatives import BaseTenBoard, FractionStripBoard
from storage import SaveError, SaveStore, new_save
from course_progress import CourseProgress
from diagnostics import ARRAY_SKILL, STATUS_TEXT
from course_ui import CourseTool
from curriculum.course import STAGES, load_course
from learner_intelligence import LearnerIntelligence
from accessible_math import speakable as speakable
from text_layout import wrap_text
from players_ui import PlayersTool

W, H = 1920, 1080
FPS = 60
AUTO_NARRATION_MAX_GRADE = 4
INK = (46, 36, 88)
WHITE = (255, 255, 255)
GREEN = (46, 196, 96)
GOLD = (255, 204, 51)
GOLD_DARK = (232, 146, 20)
ANSWER_COLORS = ((255, 104, 120), (64, 156, 255), (255, 178, 36), (150, 104, 248))
CONFETTI = ((255, 92, 120), (255, 204, 51), (64, 156, 255), (46, 196, 96), (170, 110, 250), (255, 140, 60))
FONT_PATH = os.path.join(ma.ASSET_DIR, "fonts", "Fredoka-SemiBold.ttf")
SAVE_PATH = os.path.join(os.path.expanduser("~"), ".tonys_math_adventure.json")

TEXT = None  # set in Game.__init__ (needs pygame.font initialised)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def lighten(color, amount):
    return tuple(min(255, int(v + (255 - v) * amount)) for v in color[:3])


def darken(color, amount):
    return tuple(max(0, int(v * (1 - amount))) for v in color[:3])


def ease_out_back(x):
    x = max(0.0, min(1.0, x))
    return 1 + 2.70158 * (x - 1) ** 3 + 1.70158 * (x - 1) ** 2


def ease_out_cubic(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def star_points(cx, cy, outer, inner=None, rotation=-math.pi / 2):
    inner = inner if inner is not None else outer * 0.48
    points = []
    for i in range(10):
        radius = outer if i % 2 == 0 else inner
        angle = rotation + i * math.pi / 5
        points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    return points


def draw_star(surface, center, radius, color=GOLD, outline=GOLD_DARK, width=0):
    points = star_points(center[0], center[1], radius)
    pygame.draw.polygon(surface, color, points, width)
    if outline and not width:
        pygame.draw.polygon(surface, outline, points, max(2, int(radius / 9)))


class Text:
    def __init__(self):
        self.fonts = {}
        self.cache = {}
        self.missing = {}
        self.notdef = None

    def font(self, size, symbol=False):
        key = (size, symbol)
        found = self.fonts.get(key)
        if found is None:
            found = None
            if not symbol and os.path.exists(FONT_PATH):
                try:
                    found = pygame.font.Font(FONT_PATH, size)
                except (OSError, pygame.error):
                    found = None
            if found is None:
                names = "segoeui,arial,dejavusans" if symbol else "comicsansms,segoeui,arial"
                found = pygame.font.SysFont(names, size, bold=True)
            self.fonts[key] = found
        return found

    def _missing(self, ch):
        """True when the game font has no glyph for `ch` (it would draw a tofu box)."""
        if ord(ch) < 128:
            return False
        found = self.missing.get(ch)
        if found is None:
            probe = self.font(40)
            if self.notdef is None:
                self.notdef = probe.metrics("\ue000")
            found = self.missing[ch] = probe.metrics(ch) == self.notdef
        return found

    def _runs(self, text):
        runs = []
        for ch in text:
            symbol = self._missing(ch)
            if runs and runs[-1][1] == symbol:
                runs[-1][0] += ch
            else:
                runs.append([ch, symbol])
        return runs

    def width(self, text, size):
        return sum(self.font(size, symbol).size(chunk)[0] for chunk, symbol in self._runs(text))

    def _plain(self, text, size, color):
        runs = self._runs(text)
        if len(runs) <= 1:
            return self.font(size, bool(runs and runs[0][1])).render(text, True, color)
        parts = [self.font(size, symbol).render(chunk, True, color) for chunk, symbol in runs]
        height = max(p.get_height() for p in parts)
        out = pygame.Surface((sum(p.get_width() for p in parts), height), pygame.SRCALPHA)
        x = 0
        for part in parts:
            out.blit(part, (x, (height - part.get_height()) // 2))
            x += part.get_width()
        return out

    def render(self, text, size, color=INK, outline=0, outline_color=INK):
        key = (text, size, color, outline, outline_color)
        surf = self.cache.get(key)
        if surf is None:
            body = self._plain(text, size, color)
            if outline:
                edge = self._plain(text, size, outline_color)
                pad = outline + 2
                surf = pygame.Surface((body.get_width() + pad * 2, body.get_height() + pad * 2 + outline), pygame.SRCALPHA)
                # chunky drop shadow then a round outline
                for i in range(20):
                    angle = i * math.tau / 20
                    surf.blit(edge, (pad + round(math.cos(angle) * outline), pad + outline + round(math.sin(angle) * outline)))
                for i in range(20):
                    angle = i * math.tau / 20
                    surf.blit(edge, (pad + round(math.cos(angle) * outline), pad + round(math.sin(angle) * outline)))
                surf.blit(body, (pad, pad))
            else:
                surf = body
            if len(self.cache) > 900:
                self.cache.clear()
            self.cache[key] = surf
        return surf

    def wrap(self, text, size, max_width):
        return wrap_text(text, lambda value: self.width(value, size), max_width)

    def fit(self, text, sizes, max_width, max_height, spacing=1.18):
        candidates = tuple(sizes) + tuple(range(sizes[-1] - 1, 0, -1))
        for size in candidates:
            lines = self.wrap(text, size, max_width)
            height = ((len(lines) - 1) * int(size * spacing) +
                      max((self.render(line, size).get_height() for line in lines), default=0))
            if height <= max_height and all(self.width(line, size) <= max_width for line in lines):
                return size, lines
        return 1, self.wrap(text, 1, max_width)


def blit_text(surface, text, size, color, pos, anchor="center", outline=0, outline_color=INK, alpha=255):
    surf = TEXT.render(text, size, color, outline, outline_color)
    if alpha < 255:
        surf = surf.copy()
        surf.set_alpha(alpha)
    rect = surf.get_rect(**{anchor: (int(pos[0]), int(pos[1]))})
    surface.blit(surf, rect)
    return rect


_panel_cache = {}


def panel(surface, rect, color, radius, alpha=255, border=0, border_color=WHITE):
    rect = pygame.Rect(rect)
    if alpha >= 255 and not border:
        pygame.draw.rect(surface, color, rect, border_radius=radius)
        return
    key = (rect.size, color, radius, alpha, border, border_color)
    surf = _panel_cache.get(key)
    if surf is None:
        surf = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(surf, (*color[:3], alpha), surf.get_rect(), border_radius=radius)
        if border:
            pygame.draw.rect(surf, border_color, surf.get_rect(), border, border_radius=radius)
        if len(_panel_cache) > 300:
            _panel_cache.clear()
        _panel_cache[key] = surf
    surface.blit(surf, rect)


_shadow_cache = {}


def draw_shadow(surface, rect, radius=30, offset=(0, 14), alpha=90, blur=22):
    rect = pygame.Rect(rect)
    key = (rect.size, radius, alpha, blur)
    surf = _shadow_cache.get(key)
    if surf is None:
        pad = blur * 2
        factor = 6
        small = pygame.Surface((max(2, (rect.w + pad * 2) // factor), max(2, (rect.h + pad * 2) // factor)), pygame.SRCALPHA)
        pygame.draw.rect(small, (20, 10, 50, alpha), (pad // factor, pad // factor, max(1, rect.w // factor), max(1, rect.h // factor)),
                         border_radius=max(1, radius // factor))
        surf = pygame.transform.smoothscale(small, (rect.w + pad * 2, rect.h + pad * 2))
        if len(_shadow_cache) > 200:
            _shadow_cache.clear()
        _shadow_cache[key] = surf
    surface.blit(surf, (rect.x - blur * 2 + offset[0], rect.y - blur * 2 + offset[1]))


def vertical_gradient(size, top, bottom):
    surf = pygame.Surface(size)
    width, height = size
    for y in range(height):
        k = y / max(1, height - 1)
        pygame.draw.line(surf, [int(top[i] + (bottom[i] - top[i]) * k) for i in range(3)], (0, y), (width, y))
    return surf


def alpha_gradient(size, color, top_alpha, bottom_alpha):
    surf = pygame.Surface(size, pygame.SRCALPHA)
    width, height = size
    for y in range(height):
        k = y / max(1, height - 1)
        pygame.draw.line(surf, (*color, int(top_alpha + (bottom_alpha - top_alpha) * k)), (0, y), (width, y))
    return surf


def round_corners(surf, radius):
    mask = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=radius)
    out = surf.convert_alpha()
    out.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return out


# ---------------------------------------------------------------------------
# Icons (drawn, so they scale crisply)
# ---------------------------------------------------------------------------
def draw_icon(surface, name, center, size, color):
    cx, cy = center
    s = size
    if name == "home":
        pygame.draw.polygon(surface, color, [(cx - s * .5, cy - s * .02), (cx, cy - s * .48), (cx + s * .5, cy - s * .02)])
        pygame.draw.rect(surface, color, (cx - s * .34, cy - s * .08, s * .68, s * .5), border_radius=int(s * .06))
        pygame.draw.rect(surface, WHITE if color != WHITE else INK, (cx - s * .1, cy + s * .14, s * .2, s * .28), border_radius=int(s * .05))
    elif name == "back":
        pygame.draw.polygon(surface, color, [(cx - s * .45, cy), (cx - s * .05, cy - s * .38), (cx - s * .05, cy + s * .38)])
        pygame.draw.rect(surface, color, (cx - s * .1, cy - s * .14, s * .52, s * .28), border_radius=int(s * .08))
    elif name == "arrow":
        pygame.draw.polygon(surface, color, [(cx + s * .45, cy), (cx + s * .05, cy - s * .38), (cx + s * .05, cy + s * .38)])
        pygame.draw.rect(surface, color, (cx - s * .42, cy - s * .14, s * .52, s * .28), border_radius=int(s * .08))
    elif name in ("speaker", "mute"):
        pygame.draw.rect(surface, color, (cx - s * .42, cy - s * .16, s * .2, s * .32), border_radius=int(s * .04))
        pygame.draw.polygon(surface, color, [(cx - s * .26, cy - s * .16), (cx + s * .02, cy - s * .4), (cx + s * .02, cy + s * .4), (cx - s * .26, cy + s * .16)])
        width = max(3, int(s * .08))
        if name == "speaker":
            for r in (.22, .4):
                pygame.draw.arc(surface, color, (cx + s * .02 - s * r, cy - s * r, s * r * 2, s * r * 2), -0.9, 0.9, width)
        else:
            pygame.draw.line(surface, color, (cx + s * .14, cy - s * .16), (cx + s * .44, cy + s * .16), width)
            pygame.draw.line(surface, color, (cx + s * .14, cy + s * .16), (cx + s * .44, cy - s * .16), width)
    elif name == "bulb":
        pygame.draw.circle(surface, color, (cx, cy - s * .1), s * .3)
        pygame.draw.rect(surface, color, (cx - s * .15, cy + s * .1, s * .3, s * .2), border_radius=int(s * .04))
        pygame.draw.rect(surface, color, (cx - s * .11, cy + s * .33, s * .22, s * .09), border_radius=int(s * .04))
    elif name == "check":
        pygame.draw.lines(surface, color, False, [(cx - s * .38, cy), (cx - s * .1, cy + s * .3), (cx + s * .42, cy - s * .32)], max(4, int(s * .16)))
    elif name == "cross":
        width = max(4, int(s * .16))
        pygame.draw.line(surface, color, (cx - s * .3, cy - s * .3), (cx + s * .3, cy + s * .3), width)
        pygame.draw.line(surface, color, (cx - s * .3, cy + s * .3), (cx + s * .3, cy - s * .3), width)
    elif name == "star":
        draw_star(surface, center, s * .5, color, None)
    elif name == "replay":
        width = max(4, int(s * .14))
        pygame.draw.arc(surface, color, (cx - s * .36, cy - s * .36, s * .72, s * .72), 0.6, 5.6, width)
        pygame.draw.polygon(surface, color, [(cx + s * .4, cy - s * .38), (cx + s * .42, cy + s * .02), (cx + s * .06, cy - s * .14)])
    elif name == "grid":
        cell = s * .26
        for gx in (-1, 1):
            for gy in (-1, 1):
                pygame.draw.rect(surface, color, (cx + gx * cell * .62 - cell / 2, cy + gy * cell * .62 - cell / 2, cell, cell), border_radius=int(s * .05))


# ---------------------------------------------------------------------------
# Buttons, particles, sound, speech, save data
# ---------------------------------------------------------------------------
class Button:
    def __init__(self, rect, label="", color=GREEN, text_color=WHITE, size=52, icon=None, radius=None, key_label=None, round_button=False):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.color = color
        self.text_color = text_color
        self.size = size
        self.icon = icon
        self.radius = radius if radius is not None else (self.rect.h // 2 if round_button else 34)
        self.key_label = key_label
        self.round = round_button
        self.enabled = True
        self.state = None
        self.hover = 0.0
        self.shake = 0.0
        self.pulse = False

    def update(self, dt, mouse):
        target = 1.0 if self.enabled and self.rect.collidepoint(mouse) else 0.0
        self.hover += (target - self.hover) * min(1.0, dt * 14)
        self.shake = max(0.0, self.shake - dt)

    def hit(self, pos):
        return self.enabled and self.rect.collidepoint(pos)

    def draw(self, surface, t):
        rect = self.rect.copy()
        lift = int(self.hover * 6)
        if self.pulse and self.enabled:
            grow = int((math.sin(t * 5) + 1) * 5)
            rect.inflate_ip(grow * 2, grow)
        if self.shake > 0:
            rect.x += int(math.sin(self.shake * 60) * 16 * (self.shake / 0.45))
        rect.y -= lift
        base = self.color
        if self.state == "correct":
            base = GREEN
        elif self.state == "wrong":
            base = (196, 192, 210)
        elif self.state == "dim":
            base = lighten(base, 0.45)
        face = lighten(base, 0.14 * self.hover)
        text_color = WHITE if self.state in ("correct", "wrong") else self.text_color
        draw_shadow(surface, rect, self.radius, offset=(0, 14 + lift), alpha=80, blur=14)
        pygame.draw.rect(surface, darken(base, 0.28), rect.move(0, 9), border_radius=self.radius)
        pygame.draw.rect(surface, face, rect, border_radius=self.radius)
        gloss = pygame.Rect(rect.x + 14, rect.y + 8, rect.w - 28, max(8, int(rect.h * .36)))
        panel(surface, gloss, WHITE, max(6, min(self.radius, gloss.h // 2)), alpha=48)
        if self.hover > 0.05 or self.state == "correct":
            pygame.draw.rect(surface, WHITE, rect, 5, border_radius=self.radius)

        if self.key_label:
            badge = (rect.x + 52, rect.centery)
            marked = self.state in ("correct", "wrong")
            pygame.draw.circle(surface, darken(base, 0.12) if marked else lighten(base, 0.35), badge, 30)
            blit_text(surface, self.key_label, 34, WHITE if marked else darken(base, 0.45), badge)
        if self.state in ("correct", "wrong"):
            draw_icon(surface, "check" if self.state == "correct" else "cross", (rect.right - 62, rect.centery), 54, WHITE)
        if self.icon and not self.label:
            draw_icon(surface, self.icon, rect.center, int(min(rect.w, rect.h) * .52), text_color)
        if self.label:
            left = rect.left + (100 if self.key_label else 20)
            right = rect.right - (100 if self.key_label or self.state in ("correct", "wrong") else 20)
            if self.icon:
                draw_icon(surface, self.icon, (left + 26, rect.centery), 52, text_color)
                left += 62
            size, lines = TEXT.fit(self.label, (self.size,), right - left, rect.h - 20)
            line_h = int(size * 1.18)
            for i, line in enumerate(lines):
                blit_text(surface, line, size, text_color,
                          ((left + right) / 2, rect.centery + (i - (len(lines) - 1) / 2) * line_h - 2))


class Particles:
    def __init__(self):
        self.items = []

    def burst(self, pos, count=70, speed=(420, 1000), kind="confetti", gravity=1500, spread=math.pi * 2, angle=-math.pi / 2):
        for _ in range(count):
            direction = angle + random.uniform(-spread / 2, spread / 2)
            velocity = random.uniform(*speed)
            self.items.append({
                "x": pos[0], "y": pos[1], "vx": math.cos(direction) * velocity, "vy": math.sin(direction) * velocity,
                "rot": random.uniform(0, math.tau), "vrot": random.uniform(-10, 10), "color": random.choice(CONFETTI),
                "size": random.uniform(10, 20), "life": random.uniform(1.4, 2.4), "age": 0.0, "kind": kind, "g": gravity,
            })

    def rain(self, count=6):
        for _ in range(count):
            self.items.append({
                "x": random.uniform(0, W), "y": -30, "vx": random.uniform(-80, 80), "vy": random.uniform(150, 350),
                "rot": random.uniform(0, math.tau), "vrot": random.uniform(-6, 6), "color": random.choice(CONFETTI),
                "size": random.uniform(12, 22), "life": 6.0, "age": 0.0, "kind": "confetti", "g": 120,
            })

    def update(self, dt):
        alive = []
        for p in self.items:
            p["age"] += dt
            p["vy"] += p["g"] * dt
            p["vx"] *= 1 - 1.4 * dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["rot"] += p["vrot"] * dt
            if p["age"] < p["life"] and p["y"] < H + 60:
                alive.append(p)
        self.items = alive[-900:]

    def draw(self, surface):
        for p in self.items:
            fade = 1 - max(0.0, (p["age"] - p["life"] + 0.4) / 0.4)
            size = p["size"] * fade
            if size < 1:
                continue
            if p["kind"] == "star":
                draw_star(surface, (p["x"], p["y"]), size, GOLD, None)
                continue
            c, s = math.cos(p["rot"]), math.sin(p["rot"])
            w, h = size, size * 0.55
            points = [(p["x"] + dx * c - dy * s, p["y"] + dx * s + dy * c) for dx, dy in ((-w, -h), (w, -h), (w, h), (-w, h))]
            pygame.draw.polygon(surface, p["color"], points)


class Sound:
    NOTES = {
        "click": ((660, .045, .30), (990, .05, .25)),
        "correct": ((523, .08, .45), (659, .08, .45), (784, .08, .45), (1047, .24, .5)),
        "wrong": ((392, .11, .35), (311, .22, .35)),
        "star": ((1568, .05, .22), (2093, .09, .2)),
        "complete": ((523, .12, .45), (659, .12, .45), (784, .12, .45), (1047, .18, .5), (784, .1, .4), (1047, .5, .5)),
        "whoosh": ((330, .04, .15), (440, .04, .15), (587, .05, .15)),
    }

    def __init__(self):
        self.enabled = True
        self.sounds = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(44100, -16, 1, 512)
            frequency, size, channels = pygame.mixer.get_init()
            if abs(size) == 16:
                self.sounds = {name: self._make(notes, frequency, channels) for name, notes in self.NOTES.items()}
        except (pygame.error, TypeError):
            self.sounds = {}

    @staticmethod
    def _make(notes, frequency, channels):
        samples = array.array("h")
        for hz, duration, volume in notes:
            count = int(frequency * duration)
            for i in range(count):
                t = i / frequency
                envelope = min(1.0, i / (frequency * 0.006)) * (1 - i / count) ** 1.6
                value = (math.sin(math.tau * hz * t) + 0.25 * math.sin(math.tau * hz * 2 * t)) * volume * envelope
                sample = int(max(-1.0, min(1.0, value)) * 26000)
                samples.extend([sample] * channels)
        return pygame.mixer.Sound(buffer=samples.tobytes())

    def play(self, name):
        if self.enabled and name in self.sounds:
            self.sounds[name].play()


class Speaker:
    """Uses the system voice unless the learner explicitly permits the online voice.

    The neural voice (Microsoft Edge "Ava" via the optional edge-tts package) needs
    an internet connection; clips are cached on disk so repeated lines play
    instantly and offline. Without it we use the built-in female SAPI voice
    (Windows) or `say` (macOS). Override the voice with TONY_TTS_VOICE.
    """

    VOICE = os.environ.get("TONY_TTS_VOICE", "en-US-AvaNeural")
    RATE = "-6%"
    CACHE_DIR = os.path.join(os.path.expanduser("~"), ".cache", "tonys_math_adventure", "tts")

    def __init__(self):
        self.proc = None
        self.enabled = True
        self.online_voice = False
        self.notice = ""
        self.generation = 0
        self.lock = threading.Lock()
        self.ready = None
        self.failures = 0
        self.neural = edge_tts is not None and bool(pygame.mixer.get_init())
        if self.neural:
            try:
                os.makedirs(self.CACHE_DIR, exist_ok=True)
            except OSError:
                self.neural = False
        self.fallback_ok = sys.platform in ("win32", "darwin")

    def _cache_path(self, text):
        digest = hashlib.sha1(f"{self.VOICE}|{self.RATE}|{text}".encode("utf-8")).hexdigest()
        return os.path.join(self.CACHE_DIR, digest + ".mp3")

    def set_online(self, enabled: bool) -> None:
        self.stop()
        with self.lock:
            self.online_voice = enabled

    def say(self, text):
        if not self.enabled:
            return
        self.stop()
        self.notice = ""
        spoken = speakable(text)
        if not spoken:
            return
        if self.online_voice and self.neural:
            path = self._cache_path(spoken)
            if os.path.exists(path) and self._play_file(path):
                return
            generation = self.generation
            threading.Thread(target=self._synthesize, args=(spoken, path, generation), daemon=True).start()
        else:
            if self.online_voice:
                self.notice = "Online voice is unavailable; using the local voice."
            self._say_fallback(spoken)

    def _synthesize(self, text, path, generation):
        with self.lock:
            if generation != self.generation or not self.online_voice:
                return
        temp = f"{path}.{os.getpid()}.{generation}.part"
        try:
            asyncio.run(edge_tts.Communicate(text, self.VOICE, rate=self.RATE).save(temp))
            if os.path.getsize(temp) == 0:
                raise OSError("empty audio")
            os.replace(temp, path)
            result = (generation, "file", path, text)
            self.failures = 0
        except Exception as error:  # network/service errors: fall back to the system voice
            logging.warning("Online narration failed; using local speech: %s", error)
            try:
                os.remove(temp)
            except OSError:
                pass
            self.failures += 1
            if self.failures >= 3:
                self.neural = False
            result = (generation, "fallback", text)
        with self.lock:
            if generation == self.generation:
                self.ready = result

    def update(self):
        """Call once per frame: starts audio that finished synthesizing (main thread only)."""
        if self.proc is not None:
            code = self.proc.poll()
            if code is not None:
                self.proc = None
                if code:
                    self.notice = "Local voice could not speak. Check the system speech settings."
                    logging.error("Local speech process exited with status %s", code)
        with self.lock:
            ready, self.ready = self.ready, None
        if not ready or ready[0] != self.generation or not self.enabled:
            return
        if ready[1] == "file":
            if not self._play_file(ready[2]):
                self.notice = "Online audio could not play; using the local voice."
                self._say_fallback(ready[3])
        else:
            self.notice = "Online voice is unavailable; using the local voice."
            self._say_fallback(ready[2])

    def _play_file(self, path):
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(1.0)
            pygame.mixer.music.play()
            return True
        except pygame.error:
            return False

    def _say_fallback(self, spoken):
        if not self.fallback_ok:
            self.notice = "Local desktop voice is unavailable on this system."
            logging.warning(self.notice)
            return
        try:
            if sys.platform == "win32":
                script = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                          "try { $s.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::Female) } catch {}; "
                          "$s.Rate = 0; $s.Speak($env:TONY_TTS_TEXT)")
                self.proc = subprocess.Popen(
                    ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                    env=dict(os.environ, TONY_TTS_TEXT=spoken), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            else:
                self.proc = subprocess.Popen(["say", "-v", "Samantha", spoken], stdout=subprocess.DEVNULL,
                                             stderr=subprocess.DEVNULL)
        except OSError as error:
            self.fallback_ok = False
            self.notice = "Local voice could not start. Check the system speech settings."
            logging.error("Cannot start local speech: %s", error)

    def stop(self):
        with self.lock:
            self.generation += 1
            self.ready = None
        try:
            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
        except pygame.error:
            pass
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.terminate()
            except OSError:
                pass
        self.proc = None


# ---------------------------------------------------------------------------
# Assets
# ---------------------------------------------------------------------------
class Assets:
    def __init__(self):
        self.backgrounds = {}
        self.characters = {}
        self._scaled = {}
        for world in ma.WORLDS:
            self.backgrounds[world["id"]] = self._load_background(world)
            self.characters[world["id"]] = self._load_character(world)

    @staticmethod
    def _load_background(world):
        try:
            image = pygame.image.load(world["background"]).convert()
            if image.get_size() != (W, H):
                image = pygame.transform.smoothscale(image, (W, H))
            return image
        except (OSError, pygame.error, FileNotFoundError):
            accent = world["accent"]
            surf = vertical_gradient((W, H), lighten(accent, .55), darken(accent, .25))
            for i in range(14):
                pygame.draw.circle(surf, lighten(accent, .3), (i * 160 + 40, H - 120 + (i % 3) * 30), 140)
            return surf

    @staticmethod
    def _load_character(world):
        try:
            return pygame.image.load(world["character"]).convert_alpha()
        except (OSError, pygame.error, FileNotFoundError):
            surf = pygame.Surface((520, 620), pygame.SRCALPHA)
            accent = world["accent"]
            pygame.draw.ellipse(surf, accent, (60, 200, 400, 420))
            pygame.draw.circle(surf, lighten(accent, .2), (260, 200), 170)
            for ex in (200, 320):
                pygame.draw.circle(surf, WHITE, (ex, 180), 40)
                pygame.draw.circle(surf, INK, (ex + 6, 186), 20)
            pygame.draw.arc(surf, INK, (190, 200, 140, 100), math.pi * 1.1, math.pi * 1.9, 8)
            return surf

    def character(self, world_id, height):
        key = (world_id, int(height))
        surf = self._scaled.get(key)
        if surf is None:
            base = self.characters[world_id]
            width = int(base.get_width() * height / base.get_height())
            surf = pygame.transform.smoothscale(base, (width, int(height)))
            if len(self._scaled) > 60:
                self._scaled.clear()
            self._scaled[key] = surf
        return surf


# ---------------------------------------------------------------------------
# Math visuals for the question card (drawn by visuals.py)
# ---------------------------------------------------------------------------
def draw_visual(surface: pygame.Surface, area: pygame.Rect, visual: tuple[object, ...],
                accent: tuple[int, int, int]) -> None:
    visuals.draw_visual(surface, area, visual, accent, sys.modules[__name__])


# ---------------------------------------------------------------------------
# The game
# ---------------------------------------------------------------------------
class Game:
    CARD_W, CARD_H = 533, 246

    def __init__(self):
        global TEXT
        if sys.platform == "win32":
            try:
                import ctypes
                ctypes.windll.user32.SetProcessDPIAware()
            except (AttributeError, OSError):
                pass
        pygame.mixer.pre_init(44100, -16, 1, 512)
        pygame.init()
        desktop = (pygame.display.get_desktop_sizes() or [(1280, 720)])[0]
        scale = min(desktop[0] * .9 / W, desktop[1] * .85 / H, 1.0)
        self.windowed_size = (int(W * scale), int(H * scale))
        self.fullscreen = False
        self.window = pygame.display.set_mode(self.windowed_size, pygame.RESIZABLE)
        pygame.display.set_caption(ma.GAME_TITLE)
        self.canvas = pygame.Surface((W, H)).convert()
        self.scaled = None
        self.view = (1.0, 0, 0)
        self.clock = pygame.time.Clock()
        TEXT = Text()
        self.assets = Assets()
        try:
            pygame.display.set_icon(pygame.transform.smoothscale(self.assets.characters["dino-valley"], (64, 64)))
        except pygame.error:
            pass
        self.sound = Sound()
        self.speaker = Speaker()
        self.classroom = LocalClassroom(Path(SAVE_PATH))
        self.classroom_security = ClassroomSecurity(Path(SAVE_PATH))
        self.profile_id = "default"
        self.profile_name = "Default learner"
        self.persistence_failed = False
        self.player_auth_failures = []
        self.store = SaveStore(SAVE_PATH)
        self.save_notice = ""
        try:
            self.save = self.store.load()
            self.save_notice = self.store.notice
        except SaveError as error:
            logging.error("Cannot load learning progress: %s", error)
            self.persistence_failed = True
            self.save = new_save()
            self.save_notice = f"Practice is temporary; saving is disabled. {error}"
        self.speaker.set_online(AccessibilitySettings.from_data(self.save["accessibility"]).desktop_online_voice)
        self.learner = LearnerProfile.from_data(self.save["learning"])
        self.expeditions = ExpeditionProgress.from_data(self.save["expeditions"])
        self.course_progress = CourseProgress.from_data(self.save["course"])
        self.course_lessons = load_course()
        self.recent_unlocks: tuple[Location, ...] = ()
        self.expedition_grade = 0
        self.expedition_focus = 0
        self.expedition_notice = ""
        self.station_plan_route = "bakery"
        self.station_plan_load = 16
        self.particles = Particles()
        self.backdrop_confetti = Particles()
        self.t = 0.0
        self.fade = 1.0
        self.state = "select"
        self.session = None
        self.muted = False
        self.focus = 0
        self.last_mouse = (0, 0)
        self.popped_stars = set()
        self.question_start = 0.0
        self.answer_buttons = []
        self.card_hover = [0.0] * len(ma.WORLDS)
        self.buttons = {}
        self.bubble_text = ""
        self.bubble_start = 0.0
        self.char_anim = (None, 0.0)
        self.star_flights = []
        self.shown_stars = 0
        self.star_pop = 0.0
        self.feedback = None
        self.interaction: MathTool | None = None
        self.blocks_tool: BaseTenTool | None = None
        self.lesson_tool: PlaceValueLessonTool | None = None
        self.fraction_tool: FractionStripTool | None = None
        self.window_focused = True
        self.complete_start = 0.0
        self.select_bg = vertical_gradient((W, H), (92, 60, 200), (40, 150, 220))
        self.bokeh = [(random.uniform(0, W), random.uniform(0, H), random.uniform(30, 140), random.uniform(.2, .8)) for _ in range(26)]
        self.bottom_shade = alpha_gradient((W, 460), (20, 10, 50), 0, 190)
        self.top_shade = alpha_gradient((W, 220), (20, 10, 50), 150, 0)
        self.cards = [self._build_card(world) for world in ma.WORLDS]
        self.report_grade = 0
        self.report_page = 0
        self.report_index = 0
        self.go("select")
        previous_marks = self.expeditions.to_data()
        self.expeditions.refresh(self.intelligence().reward_targets())
        if self.expeditions.to_data() != previous_marks:
            self.persist()

    # ---- layout helpers --------------------------------------------------
    def _build_card(self, world):
        bg = self.assets.backgrounds[world["id"]]
        thumb_h = int(bg.get_height() * self.CARD_W / bg.get_width())
        thumb = pygame.transform.smoothscale(bg, (self.CARD_W, thumb_h))
        card = pygame.Surface((self.CARD_W, self.CARD_H))
        card.blit(thumb, (0, -(thumb_h - self.CARD_H) // 2))
        card.blit(alpha_gradient((self.CARD_W, 150), (15, 8, 40), 0, 200), (0, self.CARD_H - 150))
        return round_corners(card, 32)

    def go(self, state):
        self.close_interaction()
        self.blocks_tool = None
        self.lesson_tool = None
        self.fraction_tool = None
        if self.state == "play" and state != "play" and self.session is not None:
            self.session.pause_timing()
            if self.session.mission is not None:
                self.persist()
        self.state = state
        self.fade = 1.0
        self.particles.items.clear()
        self.backdrop_confetti.items.clear()
        self.star_flights = []
        self.buttons = {}
        if state == "select":
            self.buttons = {
                "players": Button((40, 28, 300, 72), "Players", WHITE, INK, size=34),
                "parent": Button((1560, 28, 320, 72), "Parent report", WHITE, INK, size=34),
                "voice_settings": Button((40, 105, 300, 44), "Voice privacy (O)", WHITE, INK, size=26),
                "expeditions": Button((50, 154, 340, 64), "Expeditions", GOLD, INK, size=32),
                "academy": Button((415, 154, 340, 64), "Math Academy", GREEN, WHITE, size=32),
                "recommend": Button((780, 154, 410, 64), "Next learning step", WHITE, INK, size=30),
                "station:bakery": Button((1200, 154, 320, 64), "Bakery 19 first (Q)", GOLD, INK, size=25),
                "station:library": Button((1530, 154, 320, 64), "Library 18 first (V)", GOLD, INK, size=25),
            }
            missions = self.save.get("station_missions", {})
            for route, x, key, restart in (("bakery", 1200, "Q", "J"), ("library", 1530, "V", "K")):
                if route in missions:
                    name = "Bakery" if route == "bakery" else "Library"
                    self.buttons[f"resume:{route}"] = Button((x, 154, 155, 64), f"Resume {name} ({key})", GOLD, INK, size=19)
                    self.buttons[f"station:{route}"] = Button((x + 165, 154, 155, 64), f"Restart ({restart})", WHITE, INK, size=20)
        elif state == "voice_settings":
            self.buttons = {
                "back": Button((70, 40, 240, 76), "Back", WHITE, INK, size=34),
                "voice_local": Button((340, 700, 560, 100), "Use local voice (1)", GREEN, WHITE, size=36),
                "voice_online": Button((1020, 700, 560, 100), "Allow online voice (2)", GOLD, INK, size=34),
            }
        elif state == "station_plan":
            self.buttons = {
                "back": Button((70, 40, 240, 76), "Back", WHITE, INK, size=34),
                "load:12": Button((330, 635, 500, 100), "Load 12 (1)", GREEN, WHITE, size=38),
                "load:16": Button((1090, 635, 500, 100), "Load 16 (2)", GOLD, INK, size=38),
                "station_start": Button((680, 815, 560, 110), "Start delivery", GREEN, WHITE, size=42),
            }
        elif state == "expeditions":
            self.speaker.stop()
            self.expedition_notice = ""
            self.buttons = {
                "back": Button((1690, 32, 180, 76), "Back", WHITE, INK, size=38),
                "expedition_grade_prev": Button((70, 165, 76, 76), "<", WHITE, INK, size=38),
                "expedition_grade_next": Button((690, 165, 76, 76), ">", WHITE, INK, size=38),
                "practice": Button((1430, 165, 420, 76), "Play this grade", GREEN, WHITE, size=38),
            }
            for location in self.expedition_locations():
                rect = self.expedition_rect(location.required - 1)
                needed = location.required - self.expeditions.count(location.grade)
                self.buttons[f"visit:{location.key}"] = Button(
                    (rect.x + 30, rect.y + 550, 500, 66),
                    "Visit location" if self.expeditions.unlocked(location) else
                    f"{needed} more learning {'mark' if needed == 1 else 'marks'}",
                    GREEN if self.expeditions.unlocked(location) else (225, 222, 237),
                    WHITE if self.expeditions.unlocked(location) else INK, size=32)
        elif state == "parent":
            self.speaker.stop()
            self.buttons = {
                "back": Button((1690, 32, 180, 76), "Back", WHITE, INK, size=38),
                "academy": Button((1380, 32, 280, 76), "Academy evidence", GREEN, WHITE, size=28),
                "report_grade_prev": Button((70, 258, 70, 64), "<", WHITE, INK, size=38),
                "report_grade_next": Button((440, 258, 70, 64), ">", WHITE, INK, size=38),
                "report_page_prev": Button((740, 258, 70, 64), "<", WHITE, INK, size=38),
                "report_page_next": Button((1060, 258, 70, 64), ">", WHITE, INK, size=38),
                "recommend": Button((70, 1000, 1060, 60), "Grade plan: start next learning step", GREEN, WHITE, size=29),
                "recommend_skill": Button((1170, 1015, 700, 48), "Selected skill's next step", WHITE, INK, size=26),
            }
        elif state == "intro":
            world = self.session.world
            self.buttons = {
                "back": Button((40, 36, 104, 104), icon="back", color=WHITE, text_color=INK, round_button=True),
                "read": Button((1720, 36, 104, 104), icon="speaker", color=WHITE, text_color=INK, round_button=True),
                "go": Button((1380, 880, 460, 140), "Let's go!", GREEN, size=64, icon="arrow"),
            }
            self.set_bubble(self.session.mission.intro if self.session.mission is not None else world["intro"],
                            speak=self.session.grade <= AUTO_NARRATION_MAX_GRADE)
            self.buttons["go"].pulse = True
        elif state == "play":
            self.session.resume_timing()
            self.buttons = {
                "home": Button((40, 36, 104, 104), icon="home", color=WHITE, text_color=INK, round_button=True),
                "sound": Button((1776, 36, 104, 104), icon="speaker", color=WHITE, text_color=INK, round_button=True),
                "hint": Button((1626, 200, 220, 76), "Hint", GOLD, INK, size=38, icon="bulb", radius=38),
                "read": Button((1520, 200, 90, 76), icon="speaker", color=(120, 200, 255), text_color=WHITE, radius=38),
            }
            self.shown_stars = self.session.total_stars
            self.set_bubble(self.session.story_line if self.session.location is not None or self.session.mission is not None else
                            f"Let's go, {ma.PLAYER_NAME}! Solve this puzzle to start our adventure!")
            self.new_question_ui()
        elif state == "complete":
            self.complete_start = self.t
            self.popped_stars = set()
            self.sound.play("complete")
            self.buttons = {
                ("expeditions" if self.session.location is not None else "next"):
                    Button((1000, 900, 440, 130),
                           "More routes" if self.session.location is not None else "Keep going!",
                           GREEN, size=54, icon="arrow"),
                "worlds": Button((1470, 900, 380, 130), "Worlds", (120, 110, 240), size=54, icon="grid"),
            }
            self.buttons["expeditions" if self.session.location is not None else "next"].pulse = True
            self._record_progress()
            self.set_bubble(self.session.world["finale"], speak=self.session.grade <= AUTO_NARRATION_MAX_GRADE)

    def _record_progress(self):
        session = self.session
        if session.mission is None:
            worlds = self.save.setdefault("worlds", {})
            record = worlds.setdefault(session.world["id"], {"best": 0, "chapters": 0})
            record["best"] = max(record.get("best", 0), session.chapter_rating)
            record["chapters"] = record.get("chapters", 0) + 1
        if session.mission is None:
            self.save["stars"] = self.save.get("stars", 0) + session.chapter_stars
        self.persist()

    def persist(self):
        unlocked = self.expeditions.refresh(self.intelligence().reward_targets())
        self.recent_unlocks = tuple(dict.fromkeys((*self.recent_unlocks, *unlocked)))
        self.save["learning"] = self.learner.to_data()
        self.save["expeditions"] = self.expeditions.to_data()
        self.save["course"] = self.course_progress.to_data()
        if self.session is not None and self.session.mission is not None:
            missions = self.save.get("station_missions")
            if not isinstance(missions, dict):
                raise ValueError("Invalid Station Delivery checkpoints")
            missions = dict(missions)
            route = self.session.mission.route
            if self.session.chapter_complete:
                missions.pop(route, None)
            else:
                missions[route] = self.session.station_checkpoint()
            self.save["station_missions"] = missions
        try:
            self.store.write(self.save)
            self.save_notice = self.store.notice
            self.persistence_failed = False
        except SaveError as error:
            logging.error("Progress was not saved: %s", error)
            self.persistence_failed = True
            self.save_notice = f"Progress is not saved. {error}"

    def select_profile(self, identifier):
        if self.persistence_failed:
            raise ValueError(f"Current progress is not safely saved. {self.save_notice}")
        store, data, name = self.classroom.load(identifier)
        self.store, self.save = store, data
        self.profile_id, self.profile_name = identifier, name
        self.learner = LearnerProfile.from_data(data["learning"])
        self.expeditions = ExpeditionProgress.from_data(data["expeditions"])
        self.course_progress = CourseProgress.from_data(data["course"])
        self.session = None
        self.recent_unlocks = ()
        self.save_notice = store.notice
        self.speaker.set_online(AccessibilitySettings.from_data(data["accessibility"]).desktop_online_voice)

    def set_desktop_voice(self, online: bool) -> None:
        settings = AccessibilitySettings.from_data(self.save["accessibility"])
        if settings.desktop_online_voice == online:
            return
        if online and self.persistence_failed:
            self.save_notice = "Progress is not saved. Resolve the save warning before allowing the online voice."
            return
        if not online:
            self.speaker.set_online(False)
        self.save["accessibility"] = replace(settings, desktop_online_voice=online).to_data()
        self.persist()
        if online:
            if self.persistence_failed:
                self.save["accessibility"] = settings.to_data()
            else:
                self.speaker.set_online(True)

    def clear_profile_results(self, identifier):
        if self.persistence_failed:
            raise ValueError(f"Current progress is not safely saved. {self.save_notice}")
        if identifier == self.profile_id:
            self.classroom.clear_results(self.store, self.save)
            self.select_profile(identifier)
        else:
            store, data, _ = self.classroom.load(identifier)
            self.classroom.clear_results(store, data)

    def verify_player_admin(self, password):
        now = time.monotonic()
        self.player_auth_failures = [when for when in self.player_auth_failures if now - when < 60]
        if len(self.player_auth_failures) >= 5:
            raise ValueError("Too many password attempts. Wait one minute and try again.")
        if not self.classroom_security.verify_teacher(password):
            self.player_auth_failures.append(now)
            raise ValueError("Incorrect adult password.")
        self.player_auth_failures.clear()

    def open_players(self):
        if self.interaction is not None:
            return
        self.interaction = PlayersTool(
            self.classroom, self.classroom_security, lambda size: TEXT.font(size, symbol=True),
            lambda: (self.profile_id, self.profile_name), self.select_profile,
            self.clear_profile_results, self.verify_player_admin,
            lambda: not self.persistence_failed)
        pygame.key.start_text_input()

    def world_best(self, world_id):
        return self.save.get("worlds", {}).get(world_id, {}).get("best", 0)

    def set_bubble(self, text, speak=False):
        self.bubble_text = text
        self.bubble_start = self.t
        if speak and not self.muted:
            self.speaker.say(text)

    def new_question_ui(self):
        self.close_interaction()
        self.blocks_tool = None
        self.lesson_tool = None
        self.fraction_tool = None
        self.recent_unlocks = ()
        q = self.session.question
        self.feedback = None
        self.question_start = self.t
        rects = [(720, 690, 560, 150), (1300, 690, 560, 150), (720, 870, 560, 150), (1300, 870, 560, 150)]
        self.answer_buttons = []
        for i, choice in enumerate(q.choices):
            color = ANSWER_COLORS[i % len(ANSWER_COLORS)]
            button = Button(rects[i], choice, color, INK if color == ANSWER_COLORS[2] else WHITE, size=66, key_label=str(i + 1))
            self.answer_buttons.append(button)
        self.buttons.pop("next", None)
        self.buttons["hint"].enabled = True
        self.buttons.pop("blocks", None)
        self.buttons.pop("learn", None)
        self.buttons.pop("fractions", None)
        if self.session.mission_answer_exposed:
            self.set_bubble("Let's try again. The answer was explained, so this assisted step earns one star, not first-try credit.")
        if q.interaction is not None:
            self.buttons["blocks"] = Button((492, 42, 104, 92), "Blocks", GOLD, INK, size=26, radius=28)
        if (place_value_lesson(q.grade, q.skill) is not None
                or arithmetic_lesson(q.grade, q.skill, q.arithmetic) is not None):
            self.buttons["learn"] = Button((492, 172, 154, 48), "Learn", GREEN, WHITE, size=26, radius=18)
        if q.fraction_interaction is not None:
            self.buttons["fractions"] = Button((492, 172, 154, 48), "Fractions", GOLD, INK, size=26, radius=18)
        if self.session.grade <= AUTO_NARRATION_MAX_GRADE and not self.muted:
            self.read_question()

    def read_question(self):
        q = self.session.question
        choices = list(q.choices)
        self.speaker.say(f"{q.prompt} Is it {', '.join(choices[:-1])}, or {choices[-1]}?")

    # ---- input -----------------------------------------------------------
    def to_canvas(self, pos: Point) -> Point:
        width, height = self.window.get_size()
        scale = min(max(1, width) / W, max(1, height) / H)
        ox = (width - max(1, int(W * scale))) // 2
        oy = (height - max(1, int(H * scale))) // 2
        return ((pos[0] - ox) / scale, (pos[1] - oy) / scale)

    def open_blocks(self) -> None:
        session = self.session
        if self.state != "play" or session is None or session.solved or self.interaction is not None:
            return
        spec = session.question.interaction
        if spec is None:
            return
        if self.blocks_tool is None:
            self.blocks_tool = BaseTenTool(BaseTenBoard(spec), TEXT.font, session.question.prompt)
        self.speaker.stop()
        session.use_hint(kind="tool_opened")
        self.blocks_tool.close_requested = False
        self.interaction = self.blocks_tool
        self.persist()

    def open_fractions(self) -> None:
        session = self.session
        if self.state != "play" or session is None or session.solved or self.interaction is not None:
            return
        spec = session.question.fraction_interaction
        if spec is None:
            return
        if self.fraction_tool is None:
            self.fraction_tool = FractionStripTool(FractionStripBoard(spec), TEXT.font, session.question.prompt)
        self.speaker.stop()
        session.use_hint(kind="tool_opened")
        self.fraction_tool.close_requested = False
        self.interaction = self.fraction_tool
        self.persist()

    def open_lesson(self) -> None:
        session = self.session
        if self.state != "play" or session is None or session.solved or self.interaction is not None:
            return
        q = session.question
        lesson = place_value_lesson(q.grade, q.skill) or arithmetic_lesson(q.grade, q.skill, q.arithmetic)
        if lesson is None:
            return
        if self.lesson_tool is None:
            self.lesson_tool = PlaceValueLessonTool(lesson, TEXT.font, session.world["companion"])
        self.speaker.stop()
        session.use_hint(kind="lesson_opened")
        session.pause_timing()
        self.lesson_tool.close_requested = False
        self.interaction = self.lesson_tool
        self.persist()

    def intelligence(self) -> LearnerIntelligence:
        return LearnerIntelligence(self.learner, self.course_progress, self.course_lessons)

    def select_story(self, grade: int, rng: random.Random, now: float, recent: list[str]) -> Selection:
        return self.intelligence().select_story(grade, rng, now, recent)

    def recommend_learning(self, selected_skill: bool = False) -> None:
        engine, now = self.intelligence(), time.time()
        if isinstance(self.interaction, (CourseTool, PlayersTool)):
            grade = 9 if self.interaction.track == "algebra" else self.interaction.grade
            action = engine.next_action(grade, now, self.interaction.track)
        elif self.state == "parent" and selected_skill:
            keys = [key for key, spec in CATALOG.items() if spec.grade == self.report_grade]
            action = engine.for_skill(keys[self.report_index], now)
        elif self.state == "parent":
            action = engine.next_action(self.report_grade, now)
        else:
            action = engine.next_action(self.focus, now)
        self.close_interaction()
        if action.source == "story":
            self.open_world(action.grade)
            assert self.session is not None
            if not (self.session.diagnostic_phase
                    or self.session.selection_reason.startswith("No fresh array follow-up")):
                self.session.practise_skill(action.skill_key, action.reason)
        else:
            self.open_academy()
            if isinstance(self.interaction, CourseTool):
                lesson = engine.lessons[action.lesson_id]
                self.interaction.open(lesson, STAGES.index(action.stage))
                self.interaction.focus = next(i for i, item in enumerate(self.interaction.available) if item.id == lesson.id)
                self.interaction.page = self.interaction.focus // 8
                if not self.interaction.error:
                    self.interaction.message = action.reason

    def open_academy(self) -> None:
        if self.interaction is not None:
            return
        self.speaker.stop()
        try:
            lessons = load_course()
        except (OSError, ValueError) as error:
            logging.error("Cannot open authored curriculum: %s", error)
            self.save_notice = f"The curriculum could not be opened: {error}"
            return
        self.course_lessons = lessons
        grade = self.report_grade if self.state == "parent" else self.focus
        self.interaction = CourseTool(
            lessons, self.course_progress, lambda size: TEXT.font(size, symbol=True), self.persist, grade,
            next_learning=self.recommend_learning)

    def close_interaction(self) -> None:
        if self.interaction is not None:
            lesson = isinstance(self.interaction, PlaceValueLessonTool)
            if isinstance(self.interaction, CourseTool):
                pygame.key.stop_text_input()
            self.interaction.cancel_pointer()
            self.interaction = None
            if lesson:
                self.speaker.stop()
                if self.state == "play" and self.session is not None and self.window_focused:
                    self.session.resume_timing()

    def finish_interaction_input(self) -> None:
        tool = self.interaction
        if tool is None:
            return
        if isinstance(tool, PlaceValueLessonTool):
            self.speaker.stop()
            if tool.read_requested:
                tool.read_requested = False
                if self.muted:
                    tool.message = "Sound is muted. Pause the lesson and press M to turn it on."
                    tool.error = True
                else:
                    tool.message = "Let's read this step together."
                    tool.error = False
                    self.speaker.say(tool.narration)
            if tool.practice_requested and self.session is not None:
                try:
                    if isinstance(tool.lesson, ArithmeticLesson):
                        self.session.start_arithmetic_practice(tool.lesson.examples, tool.lesson.example_numbers)
                    else:
                        self.session.start_independent_practice(tool.lesson.example_numbers)
                except ma.IndependentPracticeError as error:
                    logging.error("Cannot start independent practice: %s", error)
                    tool.practice_requested = tool.close_requested = False
                    tool.message = "A fresh puzzle could not be prepared. Try again, or pause to return to your puzzle."
                    tool.error = True
                    return
                self.close_interaction()
                self.new_question_ui()
                if not self.window_focused:
                    self.session.pause_timing()
                return
        if tool.close_requested:
            self.close_interaction()


    def pointer_move(self, pos: Point) -> None:
        if self.interaction is not None:
            self.interaction.pointer_move(pos)

    def pointer_up(self, pos: Point) -> None:
        if self.interaction is not None:
            self.interaction.pointer_up(pos)
            self.finish_interaction_input()

    def card_rect(self, index):
        row, col = divmod(index, 3)
        return pygame.Rect(110 + col * (self.CARD_W + 50), 236 + row * (self.CARD_H + 30), self.CARD_W, self.CARD_H)

    def open_world(self, index):
        self.sound.play("whoosh")
        self.session = ma.MathSession(grade=index, learner=self.learner, selector=self.select_story)
        progress = self.learner.skills.get(ARRAY_SKILL)
        if (index == 2 and progress is not None and progress.diagnostics
                and progress.diagnostics[-1].status in ("probe", "retest")):
            self.persist()
        self.session.pause_timing()
        self.go("intro")

    def open_station(self, route: str) -> None:
        if route not in ("bakery", "library"):
            raise ValueError("Choose the bakery or library route")
        self.station_plan_route, self.station_plan_load = route, 16
        self.go("station_plan")

    def start_station(self) -> None:
        self.sound.play("whoosh")
        self.session = ma.MathSession(grade=2, learner=self.learner,
                                      mission_route=self.station_plan_route, mission_load=self.station_plan_load)
        self.session.pause_timing()
        self.persist()
        self.go("intro")

    def resume_station(self, route: str) -> None:
        if self.persistence_failed:
            raise ValueError(f"Current progress is not safely saved. {self.save_notice}")
        missions = self.save.get("station_missions")
        checkpoint = missions.get(route) if isinstance(missions, dict) else None
        if not isinstance(checkpoint, dict):
            raise ValueError("No saved Station Delivery mission for this route")
        self.session = ma.MathSession.resume_station(checkpoint, self.learner)
        self.persist()
        self.go("play")
        session = self.session
        for button in self.answer_buttons:
            if button.label in session.wrong_choices:
                button.enabled, button.state = False, "wrong"
        if session.solved:
            for button in self.answer_buttons:
                button.enabled = False
                if ma.answers_match(button.label, session.question.answer):
                    button.state = "correct"
            self.buttons["hint"].enabled = False
            self.feedback = "reveal" if session.revealed else "correct"
            self.set_bubble(f"Answer: {session.question.answer}. {session.story_line}")
            self.buttons["next"] = Button((1560, 470, 280, 120), "Next", GREEN, size=52, icon="arrow")
        elif session.mission_evidence_unavailable:
            self.set_bubble("Your earlier attempt is no longer available for a retry record. Finish this step; it will not count as learning evidence.")
        elif session.wrong_choices:
            self.set_bubble("Your previous attempt is saved. Try another choice.")

    def expedition_locations(self) -> tuple[Location, ...]:
        return tuple(location for location in LOCATIONS if location.grade == self.expedition_grade)

    @staticmethod
    def expedition_rect(index: int) -> pygame.Rect:
        return pygame.Rect(70 + 610 * index, 300, 560, 640)

    def open_location(self, key: str) -> None:
        location = LOCATION_BY_KEY[key]
        self.expedition_focus = location.required - 1
        if not self.expeditions.unlocked(location):
            needed = location.required - self.expeditions.count(location.grade)
            self.expedition_notice = (f"Earn {needed} more learning {'mark' if needed == 1 else 'marks'} "
                                      "in this grade. Ordinary practice is always open!")
            return
        self.sound.play("whoosh")
        self.session = ma.MathSession(grade=location.grade, learner=self.learner, location_id=location.key,
                                     selector=self.select_story)
        self.session.pause_timing()
        self.go("intro")

    def click(self, pos: Point) -> None:
        if self.interaction is not None:
            self.interaction.pointer_down(pos)
            return
        if self.state == "select":
            for i in range(len(ma.WORLDS)):
                if self.card_rect(i).collidepoint(pos):
                    self.open_world(i)
                    return
        if self.state == "parent":
            for index in range(8):
                if pygame.Rect(70, 378 + index * 58, 1060, 54).collidepoint(pos):
                    row = self.report_page * 8 + index
                    if row < len(ma.GRADE_SKILLS[self.report_grade]):
                        self.report_index = row
                    return
        for name, button in list(self.buttons.items()):
            if button.hit(pos):
                self.sound.play("click")
                self.on_button(name)
                return
        if self.state == "play":
            for i, button in enumerate(self.answer_buttons):
                if button.hit(pos):
                    self.choose(i)
                    return

    def on_button(self, name):
        if name in ("back", "home", "worlds"):
            self.speaker.stop()
            self.persist()
            self.go("select")
        elif name == "parent":
            self.report_grade = self.focus
            self.report_page = self.report_index = 0
            self.go("parent")
        elif name == "players":
            self.open_players()
        elif name == "voice_settings":
            self.go("voice_settings")
        elif name in ("voice_local", "voice_online"):
            self.set_desktop_voice(name == "voice_online")
        elif name == "academy":
            self.open_academy()
        elif name == "recommend":
            self.recommend_learning()
        elif name == "recommend_skill":
            self.recommend_learning(selected_skill=True)
        elif name == "expeditions":
            self.expedition_grade = self.focus if self.state == "select" else self.session.grade
            self.expedition_focus = 0
            self.go("expeditions")
        elif name in ("expedition_grade_prev", "expedition_grade_next"):
            self.expedition_grade = (self.expedition_grade + (1 if name.endswith("next") else -1)) % 9
            self.expedition_focus = 0
            self.go("expeditions")
        elif name == "practice":
            self.open_world(self.expedition_grade)
        elif name.startswith("station:"):
            self.open_station(name.removeprefix("station:"))
        elif name in ("load:12", "load:16"):
            self.station_plan_load = int(name.removeprefix("load:"))
        elif name == "station_start":
            self.start_station()
        elif name.startswith("resume:"):
            self.resume_station(name.removeprefix("resume:"))
        elif name.startswith("visit:"):
            self.open_location(name.removeprefix("visit:"))
        elif name in ("report_grade_prev", "report_grade_next"):
            self.report_grade = (self.report_grade + (1 if name.endswith("next") else -1)) % 9
            self.report_page = self.report_index = 0
        elif name in ("report_page_prev", "report_page_next"):
            pages = (len(ma.GRADE_SKILLS[self.report_grade]) + 7) // 8
            self.report_page = (self.report_page + (1 if name.endswith("next") else -1)) % pages
            self.report_index = self.report_page * 8
        elif name == "go":
            self.go("play")
        elif name == "read":
            if self.state == "play":
                self.read_question()
            else:
                self.speaker.say(self.bubble_text)
        elif name == "sound":
            self.muted = not self.muted
            self.sound.enabled = not self.muted
            self.buttons["sound"].icon = "mute" if self.muted else "speaker"
            if self.muted:
                self.speaker.stop()
        elif name == "hint":
            self.session.use_hint(kind="hint_requested")
            self.set_bubble(f"Here's a clue: {self.session.question.hint}",
                            speak=self.session.grade <= AUTO_NARRATION_MAX_GRADE)
            self.buttons["hint"].enabled = False
            self.persist()
        elif name == "blocks":
            self.open_blocks()
        elif name == "learn":
            self.open_lesson()
        elif name == "fractions":
            self.open_fractions()
        elif name == "next":
            self.advance()

    def advance(self):
        if self.interaction is not None:
            return
        if self.state == "complete":
            if self.session.location is not None:
                self.on_button("expeditions")
                return
            previous_phase = self.session.diagnostic_phase
            self.session.start_next_chapter()
            if self.session.mission is not None or previous_phase or self.session.diagnostic_phase:
                self.persist()
            self.go("play")
            self.set_bubble(f"Chapter {self.session.chapter}! More adventures are waiting, {ma.PLAYER_NAME}!")
            return
        if self.session.chapter_complete:
            self.go("complete")
            return
        previous_phase = self.session.diagnostic_phase
        self.session.next_question()
        if self.session.mission is not None or previous_phase or self.session.diagnostic_phase:
            self.persist()
        self.sound.play("whoosh")
        self.new_question_ui()

    def choose(self, index: int) -> None:
        session = self.session
        if session is None or self.interaction is not None or index >= len(self.answer_buttons):
            return
        button = self.answer_buttons[index]
        result = session.submit(button.label)
        if result == "ignored":
            return
        if result in ("retry", "reveal"):
            session.record_feedback()
        if result == "correct" and session.mission is not None:
            self.save["stars"] = self.save.get("stars", 0) + session.last_stars
        self.persist()
        world = session.world
        if result == "correct":
            button.state = "correct"
            self.sound.play("correct")
            self.particles.burst(button.rect.center, 90)
            for k in range(session.last_stars):
                self.star_flights.append((button.rect.center, self.t + k * 0.12))
            self.char_anim = ("hop", self.t)
            if self.recent_unlocks:
                location = self.recent_unlocks[0]
                self.set_bubble(
                    f"New expedition in {ma.WORLDS[location.grade]['name']}: {location.name}! "
                    f"Your {location.collectible} is ready. Find it in Expeditions.",
                    speak=session.grade <= AUTO_NARRATION_MAX_GRADE)
            else:
                self.set_bubble(f"{random.choice(world['cheers'])} {session.story_line} {session.diagnostic_notice}",
                                speak=session.grade <= AUTO_NARRATION_MAX_GRADE)
            self.feedback = "correct"
        else:
            button.state = "wrong"
            button.enabled = False
            button.shake = 0.45
            self.sound.play("wrong")
            self.char_anim = ("wiggle", self.t)
            if result == "retry":
                self.set_bubble(f"{random.choice(world['encourages'])} {session.question.hint_for(button.label)} "
                                f"{session.diagnostic_notice}",
                                speak=session.grade <= AUTO_NARRATION_MAX_GRADE)
                self.buttons["hint"].enabled = False
            else:
                for other in self.answer_buttons:
                    if ma.answers_match(other.label, session.question.answer):
                        other.state = "correct"
                follow_up = ("Let's try this delivery again!" if session.mission is not None
                             else "You'll get the next one!")
                self.set_bubble(f"That's okay, {ma.PLAYER_NAME}! The answer is {session.question.answer}. "
                                f"{follow_up} {session.diagnostic_notice}",
                                speak=session.grade <= AUTO_NARRATION_MAX_GRADE)
                self.feedback = "reveal"
        if session.solved:
            if "blocks" in self.buttons:
                self.buttons["blocks"].enabled = False
            if "learn" in self.buttons:
                self.buttons["learn"].enabled = False
            if "fractions" in self.buttons:
                self.buttons["fractions"].enabled = False
            for other in self.answer_buttons:
                other.enabled = False
                if other.state is None:
                    other.state = "dim"
            self.buttons["hint"].enabled = False
            done = session.chapter_complete
            self.buttons["next"] = Button((1560, 470, 280, 120), "Finish!" if done else "Next", GREEN, size=52, icon="arrow")
            self.buttons["next"].pulse = True

    def handle_key(self, key: int) -> bool:
        if key == pygame.K_F11:
            self.toggle_fullscreen()
        elif self.interaction is not None:
            self.interaction.handle_key(key)
            self.finish_interaction_input()
        elif key == pygame.K_ESCAPE:
            if self.state == "select":
                return False
            self.speaker.stop()
            self.persist()
            self.go("select")
        elif self.state == "select":
            if key == pygame.K_u:
                self.on_button("players")
            elif key == pygame.K_o:
                self.on_button("voice_settings")
            elif key == pygame.K_c:
                self.on_button("academy")
            elif key == pygame.K_n:
                self.on_button("recommend")
            elif key == pygame.K_p:
                self.on_button("parent")
            elif key == pygame.K_e:
                self.on_button("expeditions")
            elif key == pygame.K_q:
                self.on_button("resume:bakery" if "resume:bakery" in self.buttons else "station:bakery")
            elif key == pygame.K_v:
                self.on_button("resume:library" if "resume:library" in self.buttons else "station:library")
            elif key == pygame.K_j and "resume:bakery" in self.buttons:
                self.on_button("station:bakery")
            elif key == pygame.K_k and "resume:library" in self.buttons:
                self.on_button("station:library")
            elif key in (pygame.K_RIGHT, pygame.K_d):
                self.focus = (self.focus + 1) % 9
            elif key in (pygame.K_LEFT, pygame.K_a):
                self.focus = (self.focus - 1) % 9
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.focus = (self.focus + 3) % 9
            elif key in (pygame.K_UP, pygame.K_w):
                self.focus = (self.focus - 3) % 9
            elif key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.open_world(self.focus)
        elif self.state == "voice_settings":
            if key in (pygame.K_1, pygame.K_KP1):
                self.set_desktop_voice(False)
            elif key in (pygame.K_2, pygame.K_KP2):
                self.set_desktop_voice(True)
        elif self.state == "station_plan":
            if key in (pygame.K_1, pygame.K_KP1):
                self.station_plan_load = 12
            elif key in (pygame.K_2, pygame.K_KP2):
                self.station_plan_load = 16
            elif key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.start_station()
        elif self.state == "expeditions":
            if key in (pygame.K_LEFT, pygame.K_RIGHT):
                self.expedition_focus = (self.expedition_focus + (1 if key == pygame.K_RIGHT else -1)) % 3
            elif key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
                self.on_button("expedition_grade_prev" if key == pygame.K_PAGEUP else "expedition_grade_next")
            elif key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.open_location(self.expedition_locations()[self.expedition_focus].key)
            elif key == pygame.K_p:
                self.on_button("practice")
        elif self.state == "parent":
            if key == pygame.K_n:
                self.on_button("recommend")
            elif key == pygame.K_s:
                self.on_button("recommend_skill")
            elif key in (pygame.K_LEFT, pygame.K_RIGHT):
                self.on_button("report_page_prev" if key == pygame.K_LEFT else "report_page_next")
            elif key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
                self.on_button("report_grade_prev" if key == pygame.K_PAGEUP else "report_grade_next")
            elif key in (pygame.K_UP, pygame.K_DOWN):
                count = len(ma.GRADE_SKILLS[self.report_grade])
                self.report_index = (self.report_index + (1 if key == pygame.K_DOWN else -1)) % count
                self.report_page = self.report_index // 8
        elif self.state == "intro" and key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
            self.on_button("go")
        elif self.state == "play":
            numbers = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3,
                       pygame.K_KP1: 0, pygame.K_KP2: 1, pygame.K_KP3: 2, pygame.K_KP4: 3}
            if key in numbers:
                self.choose(numbers[key])
            elif key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER) and "next" in self.buttons:
                self.advance()
            elif key == pygame.K_h and self.buttons["hint"].enabled:
                self.on_button("hint")
            elif key == pygame.K_r:
                self.read_question()
            elif key == pygame.K_m:
                self.on_button("sound")
            elif key == pygame.K_b:
                self.open_blocks()
            elif key == pygame.K_l:
                self.open_lesson()
            elif key == pygame.K_f:
                self.open_fractions()
        elif self.state == "complete" and key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
            self.advance()
        return True

    def toggle_fullscreen(self):
        if self.interaction is not None:
            self.interaction.cancel_pointer()
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.window = pygame.display.set_mode(self.windowed_size, pygame.RESIZABLE)

    # ---- update ----------------------------------------------------------
    def update(self, dt):
        self.t += dt
        self.fade = max(0.0, self.fade - dt * 3.2)
        self.speaker.update()
        mouse = self.to_canvas(pygame.mouse.get_pos())
        for button in self.buttons.values():
            button.update(dt, mouse)
        if self.state == "play":
            for button in self.answer_buttons:
                button.update(dt, mouse)
        if self.state == "select":
            moved = mouse != self.last_mouse
            for i in range(len(ma.WORLDS)):
                if moved and self.card_rect(i).collidepoint(mouse):
                    self.focus = i
                target = 1.0 if i == self.focus else 0.0
                self.card_hover[i] += (target - self.card_hover[i]) * min(1.0, dt * 12)
        self.last_mouse = mouse
        if self.state == "complete" and random.random() < 0.6:
            self.backdrop_confetti.rain(2)
        self.backdrop_confetti.update(dt)
        self.particles.update(dt)
        landed = [f for f in self.star_flights if self.t - f[1] >= 0.8]
        if landed:
            self.star_flights = [f for f in self.star_flights if self.t - f[1] < 0.8]
            self.shown_stars += len(landed)
            self.star_pop = 1.0
            self.sound.play("star")
        self.star_pop = max(0.0, self.star_pop - dt * 3)

    # ---- drawing ---------------------------------------------------------
    def draw_character(self, surface, world_id, center_x, bottom, height, bob=True):
        img = self.assets.character(world_id, height)
        offset_x, offset_y = 0.0, (math.sin(self.t * 2.2) * 10 if bob else 0)
        anim, started = self.char_anim
        age = self.t - started
        if anim == "hop" and age < 0.9:
            offset_y -= abs(math.sin(age * math.pi / 0.45)) * 70 * (1 - age / 0.9)
        elif anim == "wiggle" and age < 0.6:
            offset_x = math.sin(age * 40) * 14 * (1 - age / 0.6)
        shadow_w = img.get_width() * .55
        panel(surface, (center_x - shadow_w / 2, bottom - 22, shadow_w, 36), (20, 10, 40), 18, alpha=55)
        surface.blit(img, img.get_rect(midbottom=(center_x + offset_x, bottom + offset_y)))

    def draw_bubble(self, surface, rect, tail_to, name, accent, sizes=(40, 36, 32, 28)):
        rect = pygame.Rect(rect)
        base_x = max(rect.x + 60, min(rect.right - 60, tail_to[0]))
        if tail_to[1] > rect.bottom:
            tail = [(base_x - 34, rect.bottom - 10), (base_x + 34, rect.bottom - 10), tail_to]
        else:
            base_y = max(rect.y + 60, min(rect.bottom - 60, tail_to[1]))
            tail = [(rect.x + 10, base_y - 34), (rect.x + 10, base_y + 34), tail_to]
        draw_shadow(surface, rect, 40, alpha=80)
        pygame.draw.polygon(surface, WHITE, tail)
        pygame.draw.rect(surface, WHITE, rect, border_radius=40)
        tag_w = TEXT.width(name, 32) + 48
        tag = pygame.Rect(rect.x + 34, rect.y - 26, tag_w, 54)
        pygame.draw.rect(surface, accent, tag, border_radius=27)
        pygame.draw.rect(surface, WHITE, tag, 4, border_radius=27)
        blit_text(surface, name, 32, WHITE, tag.center)
        size, lines = TEXT.fit(self.bubble_text, sizes, rect.w - 70, rect.h - 60)
        shown = int((self.t - self.bubble_start) * 70)
        y = rect.y + 40
        for line in lines:
            if shown <= 0:
                break
            part = line[:shown]
            shown -= len(line) + 1
            blit_text(surface, part, size, INK, (rect.x + 36, y), anchor="topleft")
            y += int(size * 1.18)

    def draw_select(self, surface):
        surface.blit(self.select_bg, (0, 0))
        for i, (x, y, r, a) in enumerate(self.bokeh):
            yy = (y - self.t * 12 * a) % (H + 300) - 150
            panel(surface, (x - r, yy - r, r * 2, r * 2), WHITE, int(r), alpha=int(18 + 22 * a))
        for i in range(30):
            sx = (i * 263) % W
            sy = (i * 151) % 220
            twinkle = (math.sin(self.t * 3 + i) + 1) / 2
            draw_star(surface, (sx, sy + 10), 4 + 6 * twinkle, (255, 255, 230), None)
        blit_text(surface, ma.GAME_TITLE, 104, GOLD, (W / 2, 100), outline=8)
        label = f"{self.profile_name}: pick a world!"
        size, lines = TEXT.fit(label, (34, 30, 26), 610, 56)
        for i, line in enumerate(lines):
            blit_text(surface, line, size, WHITE, (1220, 168 + i * int(size * 1.18)), anchor="topleft", outline=3)

        order = sorted(range(len(ma.WORLDS)), key=lambda k: self.card_hover[k])
        for i in order:
            world = ma.WORLDS[i]
            hover = self.card_hover[i]
            rect = self.card_rect(i)
            rect.y -= int(hover * 10)
            card = self.cards[i]
            if hover > 0.02:
                scale = 1 + 0.05 * hover
                card = pygame.transform.smoothscale(card, (int(rect.w * scale), int(rect.h * scale)))
                rect = card.get_rect(center=rect.center)
            draw_shadow(surface, rect, 32, offset=(0, 16 + int(hover * 10)), alpha=110)
            surface.blit(card, rect)
            border = lighten(world["accent"], .3) if hover > 0.3 else (255, 255, 255)
            pygame.draw.rect(surface, border if hover > 0.3 else (255, 255, 255, 120), rect, 6 if hover > 0.3 else 3, border_radius=32)

            char_h = int(rect.h * 1.02 + hover * 24)
            bob = math.sin(self.t * 4 + i) * 6 * hover
            img = self.assets.character(world["id"], char_h)
            surface.blit(img, img.get_rect(bottomright=(rect.right - 12, rect.bottom - 10 + bob)))

            pill_text = ma.GRADE_NAMES[world["grade"]]
            pill = pygame.Rect(rect.x + 20, rect.y + 18, TEXT.width(pill_text, 30) + 40, 52)
            pygame.draw.rect(surface, world["accent"], pill, border_radius=26)
            pygame.draw.rect(surface, WHITE, pill, 4, border_radius=26)
            blit_text(surface, pill_text, 30, WHITE, pill.center)
            best = self.world_best(world["id"])
            for k in range(3):
                center = (pill.right + 30 + k * 44, pill.centery)
                if k < best:
                    draw_star(surface, center, 19)
                else:
                    pygame.draw.polygon(surface, (255, 255, 255), star_points(*center, 19), 3)
            blit_text(surface, world["name"], 50, WHITE, (rect.x + 26, rect.bottom - 64), anchor="bottomleft", outline=4)
            blit_text(surface, world["tagline"], 28, (255, 240, 200), (rect.x + 30, rect.bottom - 22), anchor="bottomleft", outline=3)
        for button in self.buttons.values():
            button.draw(surface, self.t)

    def draw_voice_settings(self, surface):
        surface.blit(self.select_bg, (0, 0))
        panel(surface, (180, 160, 1560, 700), WHITE, 36)
        blit_text(surface, "Desktop voice privacy", 64, INK, (960, 205))
        settings = AccessibilitySettings.from_data(self.save["accessibility"])
        mode = "Online voice allowed" if settings.desktop_online_voice else "Local voice only"
        blit_text(surface, f"{self.profile_name}: {mode}", 40, INK, (960, 300))
        lines = (
            "Local voice is the default. Windows and macOS use their installed system voice.",
            "A local voice may not be available on other systems.",
            "Online voice sends spoken text to Microsoft and caches audio on this computer.",
            "Internet is needed for new online clips. Previously sent requests may still finish.",
            "This choice is saved for this player. Browser narration remains local-only.",
        )
        for index, line in enumerate(lines):
            blit_text(surface, line, 30, INK, (280, 375 + index * 52), anchor="topleft")
        for button in self.buttons.values():
            button.draw(surface, self.t)

    def draw_station_plan(self, surface):
        surface.blit(self.select_bg, (0, 0))
        panel(surface, (180, 155, 1560, 800), WHITE, 36)
        blit_text(surface, "Plan Rosie's delivery", 64, INK, (960, 205))
        lines = (
            f"Visit the {self.station_plan_route} first. The train starts with 28 packages.",
            "Choose 12 or 16 more packages to load at the station.",
            "The bakery needs 19 and the library needs 18.",
            "Your load changes the cargo and how much the festival will need later.",
            f"Selected: load {self.station_plan_load} packages.",
            "Starting replaces the saved mission for this route only.",
        )
        for index, line in enumerate(lines):
            blit_text(surface, line, 30, INK, (280, 300 + index * 49), anchor="topleft")
        for button in self.buttons.values():
            button.draw(surface, self.t)

    def draw_expeditions(self, surface):
        world = ma.WORLDS[self.expedition_grade]
        surface.blit(self.assets.backgrounds[world["id"]], (0, 0))
        panel(surface, (0, 0, W, H), (20, 10, 50), 0, alpha=185)
        blit_text(surface, "Expeditions", 70, GOLD, (70, 38), anchor="topleft", outline=4)
        collected = sum(self.expeditions.unlocked(location) for location in LOCATIONS)
        blit_text(surface, f"Souvenirs: {collected} / {len(LOCATIONS)}", 36, WHITE, (1080, 68), anchor="midleft")
        blit_text(surface, "Learning marks stay earned. All ordinary lessons and worlds stay open.",
                  28, WHITE, (70, 132), anchor="midleft")
        grade_label = f"{ma.GRADE_NAMES[self.expedition_grade]} - {world['name']}"
        size, lines = TEXT.fit(grade_label, (34, 30, 26), 510, 64)
        for i, line in enumerate(lines):
            blit_text(surface, line, size, WHITE, (415, 190 + i * int(size * 1.15)))
        count = self.expeditions.count(self.expedition_grade)
        opened = sum(self.expeditions.unlocked(location) for location in self.expedition_locations())
        blit_text(surface, f"{count} learning {'mark' if count == 1 else 'marks'}  |  {opened} / 3 locations open",
                  30, WHITE, (800, 205), anchor="midleft")
        thumb = pygame.transform.smoothscale(self.cards[world["grade"]], (496, 229))
        thumb = round_corners(thumb.subsurface((0, 29, 496, 170)), 24)
        for location in self.expedition_locations():
            index = location.required - 1
            rect = self.expedition_rect(index)
            unlocked = self.expeditions.unlocked(location)
            panel(surface, rect, WHITE if unlocked else (235, 233, 244), 32)
            pygame.draw.rect(surface, GOLD if index == self.expedition_focus else world["accent"],
                             rect, 7 if index == self.expedition_focus else 3, border_radius=32)
            blit_text(surface, f"{location.required} learning {'mark' if location.required == 1 else 'marks'}",
                      28, INK, (rect.x + 32, rect.y + 38), anchor="midleft")
            surface.blit(thumb, (rect.x + 32, rect.y + 64))
            if not unlocked:
                panel(surface, (rect.x + 32, rect.y + 64, 496, 170), (30, 20, 55), 24, alpha=110)
            badge = (rect.right - 72, rect.y + 194)
            pygame.draw.circle(surface, GREEN if unlocked else (105, 96, 130), badge, 32)
            pygame.draw.circle(surface, WHITE, badge, 32, 3)
            if unlocked:
                draw_icon(surface, "check", badge, 38, WHITE)
            else:
                blit_text(surface, "?", 42, WHITE, badge)
            size, lines = TEXT.fit(location.name, (44, 40, 36, 32), 496, 86)
            for i, line in enumerate(lines):
                blit_text(surface, line, size, INK, (rect.x + 32, rect.y + 256 + i * int(size * 1.15)),
                          anchor="topleft")
            size, lines = TEXT.fit(location.intro, (28, 26, 24), 496, 120)
            for i, line in enumerate(lines):
                blit_text(surface, line, size, INK, (rect.x + 32, rect.y + 352 + i * int(size * 1.15)),
                          anchor="topleft")
            souvenir = f"{'Collected' if unlocked else 'Souvenir'}: {location.collectible}"
            size, lines = TEXT.fit(souvenir, (28, 26, 24), 496, 68)
            for i, line in enumerate(lines):
                blit_text(surface, line, size, darken(world["accent"], .5),
                          (rect.x + 32, rect.y + 476 + i * int(size * 1.15)), anchor="topleft")
        note = self.expedition_notice or (
            "Apply an idea unaided in Academy, plus demonstrate story readiness or pass its independent check. "
            "Recovery needs a new-form first success or delayed check; old rewards stay earned. Not certified mastery.")
        size, lines = TEXT.fit(note, (28, 26, 24), 1780, 70)
        for i, line in enumerate(lines):
            blit_text(surface, line, size, WHITE, (70, 958 + i * int(size * 1.15)), anchor="topleft")
        blit_text(surface, "Left/Right: location   Page Up/Down: grade   Enter: visit   P: practice   Esc: worlds",
                  24, WHITE, (70, 1040), anchor="midleft")
        for button in self.buttons.values():
            button.draw(surface, self.t)

    def draw_parent(self, surface):
        surface.fill((237, 241, 252))
        blit_text(surface, "Parent learning report", 62, INK, (70, 42), anchor="topleft")
        blit_text(surface, "Local evidence, not a standardized assessment. No response-time penalties.",
                  28, INK, (70, 116), anchor="topleft")
        now = time.time()
        engine = self.intelligence()
        rows = self.learner.report(self.report_grade, now)
        course_attempts, course_independent, course_applications = engine.course_summary(self.report_grade)
        questions = sum(row["progress"].questions for row in rows)
        first = sum(row["progress"].first_correct for row in rows)
        attempts = sum(row["progress"].attempts for row in rows)
        seconds = sum(row["progress"].seconds for row in rows)
        chips = (
            (f"{sum(row['progress'].questions > 0 for row in rows)} / {len(rows)}", "story skills practised"),
            (f"{100 * first / questions:.0f}%" if questions else "--", "story first-response accuracy"),
            (f"{course_independent} indep / {course_applications} apply", f"Academy: {course_attempts} total attempts"),
            (f"{seconds / 60:.1f} min", "story response time (not Academy)"),
        )
        for i, (value, label) in enumerate(chips):
            rect = pygame.Rect(70 + 450 * i, 166, 420, 78)
            panel(surface, rect, WHITE, 18)
            blit_text(surface, value, 34, INK, (rect.x + 20, rect.y + 20), anchor="midleft")
            blit_text(surface, label, 23, INK, (rect.x + 20, rect.y + 56), anchor="midleft")
        blit_text(surface, ma.GRADE_NAMES[self.report_grade], 32, INK, (290, 290))
        pages = (len(rows) + 7) // 8
        blit_text(surface, f"Page {self.report_page + 1} of {pages}", 28, INK, (940, 290))
        for text, x in (("Skill", 90), ("Readiness*", 605), ("First try", 775), ("Evidence", 920)):
            blit_text(surface, text, 25, INK, (x, 351), anchor="midleft")
        for i, row in enumerate(rows[self.report_page * 8:(self.report_page + 1) * 8]):
            index = self.report_page * 8 + i
            rect = pygame.Rect(70, 378 + i * 58, 1060, 54)
            panel(surface, rect, (213, 226, 255) if index == self.report_index else WHITE, 12)
            progress = row["progress"]
            blit_text(surface, row["spec"].label, 28, INK, (90, rect.centery), anchor="midleft")
            value = "--" if row["readiness"] is None else f"{100 * row['readiness']:.0f}%"
            blit_text(surface, value, 28, INK, (650, rect.centery))
            accuracy = f"{100 * progress.first_correct / progress.questions:.0f}%" if progress.questions else "--"
            blit_text(surface, accuracy, 28, INK, (820, rect.centery))
            label = "Support" if progress.needs_support else ("Practised" if progress.questions else "Not yet")
            blit_text(surface, label, 26, INK, (920, rect.centery), anchor="midleft")
        panel(surface, (1170, 266, 700, 742), WHITE, 26)
        row = rows[self.report_index]
        spec, progress = row["spec"], row["progress"]
        action = engine.for_skill(spec.key, now)
        checks, independent, applications = engine.course_summary(self.report_grade, spec.key)
        fresh_attempts, fresh_correct, fresh_unaided = engine.fresh_summary(self.report_grade, spec.key)
        grade_fresh, grade_correct, grade_unaided = engine.fresh_summary(self.report_grade)
        related = len(engine.linked(spec.key))
        details = [
            spec.label, f"{spec.standard}  |  {row['status']}",
            f"Story unaided first responses: {progress.independent_correct} / {progress.questions}; {progress.attempts} attempts",
            f"Story level {progress.level}/{spec.max_difficulty}; delayed checks {progress.retention_passes}/{progress.retention_checks}",
            f"Related Academy leaves: {related}; {checks} total attempts",
            f"Academy latest unaided: {independent} independent, {applications} application checks",
            f"Fresh Academy forms: {fresh_correct}/{fresh_attempts} first responses correct; {fresh_unaided} unaided",
            "Next: " + (f"Academy {action.stage} ({action.lesson_id})" if action.source == "academy"
                        else "Story " + CATALOG[action.skill_key].label),
            action.reason,
        ]
        if progress.attempts:
            evaluation = progress.evaluate_evidence()
            details.append(f"Selection evidence: {evaluation.recent_independent}/{evaluation.recent_distinct} recent, "
                           f"{evaluation.earlier_independent}/{evaluation.earlier_distinct} earlier unaided distinct examples")
            details.append(f"Sample weight {evaluation.confidence:.0%}, not mastery; "
                           f"{evaluation.unretained_questions} older questions lack details")
            details.append(f"Average response: {progress.seconds / progress.attempts:.1f}s (not scored)")
        if row["trend"] is not None:
            details.append(f"Unaided first-try change: {row['trend']:+.0f} points (last 4 vs previous 4)")
        if progress.next_review:
            details.append("Next review: " + time.strftime("%b %d, %H:%M", time.localtime(progress.next_review)))
        repeated = [MISCONCEPTIONS[key] for key, count in progress.errors.items()
                    if count >= 2 and key != "unclassified"]
        if repeated:
            details.append("Repeated story error tags: " + "; ".join(repeated[:2]))
        if progress.diagnostics:
            details.append("Array follow-up: " + STATUS_TEXT[progress.diagnostics[-1].status])
            details.append("A single check is not a diagnosis or proof of improvement.")
        if spec.max_difficulty == 1:
            details.append("Single-level generator. Harder variants and prerequisites are not yet authored.")
        details.append("Recent mistakes:")
        mistakes = [(e, r) for e in reversed(progress.recent) for r in e.responses if not r.correct][:2]
        for evidence, response in mistakes:
            text = f"Chose {response.answer}; correct: {evidence.solution}. {evidence.explanation}"
            details.append(text if len(text) <= 220 else text[:217] + "...")
        if not mistakes:
            details.append("No recorded mistakes for this skill.")
        for body_size in (25, 23, 21, 19, 17):
            height = sum(len(TEXT.wrap(text, 34 if index == 0 else body_size, 642)) *
                         int((34 if index == 0 else body_size) * 1.15) + 10
                         for index, text in enumerate(details))
            if height <= 690:
                break
        y = 290
        for index, text in enumerate(details):
            size = 34 if index == 0 else body_size
            for line in TEXT.wrap(text, size, 642):
                blit_text(surface, line, size, INK, (1198, y), anchor="topleft")
                y += int(size * 1.15)
            y += 10
        notes = [
            f"Grade Academy fresh forms: {grade_correct}/{grade_fresh} first responses correct; {grade_unaided} unaided.",
            "*Readiness uses story responses only. Academy checks remain separate; neither certifies standards mastery.",
            "Arrows: skill/page. Page Up/Down: grade. N: grade plan. S: selected skill. Esc: worlds.",
        ]
        for i, text in enumerate(notes):
            size, lines = TEXT.fit(text, (24, 22, 20), 1060, 40)
            for line in lines:
                blit_text(surface, line, size, INK, (70, 868 + i * 39), anchor="topleft")
        for button in self.buttons.values():
            button.draw(surface, self.t)

    def draw_intro(self, surface):
        world = self.session.world
        surface.blit(self.assets.backgrounds[world["id"]], (0, 0))
        surface.blit(self.top_shade, (0, 0))
        surface.blit(self.bottom_shade, (0, H - 460))
        blit_text(surface, self.session.title, 110, WHITE, (W / 2, 110), outline=8,
                  outline_color=darken(world["accent"], .5))
        pill_text = ma.GRADE_NAMES[world["grade"]]
        pill = pygame.Rect(0, 0, TEXT.width(pill_text, 36) + 60, 60)
        pill.center = (W / 2, 205)
        pygame.draw.rect(surface, world["accent"], pill, border_radius=30)
        pygame.draw.rect(surface, WHITE, pill, 4, border_radius=30)
        blit_text(surface, pill_text, 36, WHITE, pill.center)

        entrance = ease_out_back((self.t - (self.bubble_start)) * 2.2)
        self.draw_character(surface, world["id"], 470 - (1 - entrance) * 600, 1050, 740)
        self.draw_bubble(surface, (900, 300, 940, 420), (720, 520), world["companion"], world["accent"], sizes=(50, 46, 42, 38))

        chips_y = 770
        if self.session.location is not None:
            blit_text(surface, "Optional mission - ten story steps", 36, WHITE,
                      (900, chips_y), anchor="topleft", outline=3)
            blit_text(surface, "Adaptive practice; normal hints and retry rules.", 28, WHITE,
                      (900, chips_y + 58), anchor="topleft", outline=2)
            return
        blit_text(surface, "Skills include:", 36, WHITE, (900, chips_y), anchor="topleft", outline=3)
        grade_skills = ma.GRADE_SKILLS[world["grade"]]
        skills = ", ".join(grade_skills[:5])
        if len(grade_skills) > 5:
            skills += f", and {len(grade_skills) - 5} more."
        size, lines = TEXT.fit(skills, (28, 26, 24, 22, 20), 430, 180)
        for i, line in enumerate(lines):
            blit_text(surface, line, size, WHITE, (900, chips_y + 60 + i * int(size * 1.18)),
                      anchor="topleft", outline=2)

    def draw_progress(self, surface, center_y):
        session = self.session
        accent = session.world["accent"]
        steps = session.chapter_length
        left, right = 640, 1300
        gap = (right - left) / steps
        pygame.draw.line(surface, (255, 255, 255), (left, center_y), (right, center_y), 14)
        done_x = left + gap * min(session.story_progress, steps)
        pygame.draw.line(surface, GOLD, (left, center_y), (done_x, center_y), 14)
        radius = min(30, int(gap / 2) - 4)
        for i in range(steps):
            cx = left + gap * i
            if i < session.story_progress:
                pygame.draw.circle(surface, GOLD, (cx, center_y), radius)
                pygame.draw.circle(surface, WHITE, (cx, center_y), radius, 5)
                draw_star(surface, (cx, center_y), radius * .57, WHITE, None)
            elif i == session.story_progress:
                pulse = radius + math.sin(self.t * 5) * 4
                pygame.draw.circle(surface, WHITE, (cx, center_y), pulse)
                pygame.draw.circle(surface, accent, (cx, center_y), pulse - 8)
                blit_text(surface, str(i + 1), min(32, radius), WHITE, (cx, center_y))
            else:
                pygame.draw.circle(surface, (255, 255, 255), (cx, center_y), radius - 6)
                blit_text(surface, str(i + 1), min(28, radius - 2), (170, 165, 190), (cx, center_y))
        # finish flag
        fx = right
        pygame.draw.line(surface, WHITE, (fx, center_y + 34), (fx, center_y - 46), 7)
        flag_color = GOLD if session.chapter_complete else (255, 92, 120)
        pygame.draw.polygon(surface, flag_color, [(fx + 3, center_y - 46), (fx + 66, center_y - 28), (fx + 3, center_y - 8)])
        pygame.draw.polygon(surface, WHITE, [(fx + 3, center_y - 46), (fx + 66, center_y - 28), (fx + 3, center_y - 8)], 4)

    def draw_star_counter(self, surface):
        pop = 1 + self.star_pop * 0.25
        pill = pygame.Rect(1450, 44, 300, 88)
        panel(surface, pill, WHITE, 44)
        pygame.draw.rect(surface, GOLD, pill, 5, border_radius=44)
        draw_star(surface, (pill.x + 52, pill.centery), 30 * pop)
        blit_text(surface, str(self.shown_stars), int(54 * pop), INK, (pill.x + 100, pill.centery), anchor="midleft")

    def draw_play(self, surface):
        session = self.session
        world = session.world
        q = session.question
        surface.blit(self.assets.backgrounds[world["id"]], (0, 0))
        surface.blit(self.top_shade, (0, 0))

        location = session.location
        title_size, title_lines = (TEXT.fit(location.name, (38, 34, 30, 26, 22), 240, 56)
                                   if location is not None else (38, [world["name"]]))
        name_pill = pygame.Rect(170, 50, 300 if location is not None else TEXT.width(world["name"], 38) + 60, 76)
        panel(surface, name_pill, world["accent"], 38)
        pygame.draw.rect(surface, WHITE, name_pill, 5, border_radius=38)
        line_height = int(title_size * 1.15)
        for i, line in enumerate(title_lines):
            blit_text(surface, line, title_size, WHITE,
                      (name_pill.centerx, name_pill.centery + (i - (len(title_lines) - 1) / 2) * line_height))
        self.draw_progress(surface, 88)
        self.draw_star_counter(surface)

        self.draw_character(surface, world["id"], 340, 1050, 560)
        self.draw_bubble(surface, (40, 196, 620, 270), (360, 520), world["companion"], world["accent"])
        label = f"{session.selection_reason}  |  Level {q.difficulty}"
        size, lines = TEXT.fit(label, (26, 24, 22, 18), 480, 34)
        for index, line in enumerate(lines):
            blit_text(surface, line, size, WHITE, (180, 151 + index * 22), anchor="midleft", outline=2)

        # question card slides up
        slide = (1 - ease_out_cubic((self.t - self.question_start) * 3)) * 80
        card = pygame.Rect(690, 170 + slide, 1190, 880)
        draw_shadow(surface, card, 44, alpha=110)
        panel(surface, card, (255, 253, 247), 44, alpha=240)
        pygame.draw.rect(surface, WHITE, card, 6, border_radius=44)

        name = skill_label(q.grade, q.skill)
        tag_w = min(TEXT.width(name, 30) + 44, 430)
        tag = pygame.Rect(card.x + 32, card.y + 30, tag_w, 56)
        pygame.draw.rect(surface, lighten(world["accent"], .7), tag, border_radius=28)
        skill_size, skill_lines = TEXT.fit(name, (30, 26, 22), tag.w - 24, tag.h - 10)
        for i, line in enumerate(skill_lines):
            blit_text(surface, line, skill_size, darken(world["accent"], .45),
                      (tag.centerx, tag.centery + (i - (len(skill_lines) - 1) / 2) * int(skill_size * 1.18)))
        chapter_text = f"Chapter {session.chapter}" + (f"  ·  {q.standard}" if q.standard else "")
        chapter_size, chapter_lines = TEXT.fit(chapter_text, (30, 26, 22), 1520 - tag.right - 40, 56)
        for i, line in enumerate(chapter_lines):
            blit_text(surface, line, chapter_size, (150, 140, 175),
                      (tag.right + 24, tag.centery + (i - (len(chapter_lines) - 1) / 2) * int(chapter_size * 1.18)),
                      anchor="midleft")
        for name in ("hint", "read"):
            self.buttons[name].rect.y = card.y + 26

        has_visual = bool(q.visual) and self.feedback is None
        prompt_area = pygame.Rect(card.x + 50, card.y + 100, card.w - 100, 150 if (q.visual or self.feedback) else 380)
        size, lines = TEXT.fit(q.prompt, (64, 58, 52, 46, 40), prompt_area.w, prompt_area.h)
        line_h = int(size * 1.18)
        y = prompt_area.centery - len(lines) * line_h / 2 + line_h / 2
        for line in lines:
            blit_text(surface, line, size, INK, (prompt_area.centerx, y))
            y += line_h

        visual_area = pygame.Rect(card.x + 40, card.y + 258, card.w - 80, 252)
        if has_visual:
            draw_visual(surface, visual_area, q.visual, world["accent"])
        if self.feedback:
            self.draw_feedback(surface, visual_area)

        for i, button in enumerate(self.answer_buttons):
            button.rect.y = int(card.y + 520 + (i // 2) * 180)
            button.draw(surface, self.t)
        for name, button in self.buttons.items():
            if name == "next":
                button.rect.centery = visual_area.centery
            button.draw(surface, self.t)

        for start, launched in self.star_flights:
            k = (self.t - launched) / 0.8
            if k < 0:
                continue
            k = ease_out_cubic(k)
            end = (1502, 88)
            x = start[0] + (end[0] - start[0]) * k
            y = start[1] + (end[1] - start[1]) * k - math.sin(k * math.pi) * 240
            draw_star(surface, (x, y), 34 - 10 * k)

    def draw_feedback(self, surface, area):
        q = self.session.question
        good = self.feedback == "correct"
        color = (222, 248, 228) if good else (255, 241, 214)
        panel(surface, area, color, 30)
        pygame.draw.rect(surface, GREEN if good else GOLD_DARK, area, 5, border_radius=30)
        badge = (area.x + 100, area.centery)
        pygame.draw.circle(surface, GREEN if good else GOLD_DARK, badge, 66)
        draw_icon(surface, "check" if good else "bulb", badge, 76, WHITE)
        text_x = area.x + 200
        if good:
            stars = self.session.last_stars
            title = "New route!" if self.recent_unlocks else "Awesome!" if stars == ma.STARS_FIRST_TRY else "You got it!"
            title_rect = blit_text(surface, title, 54, (24, 120, 60), (text_x, area.y + 40), anchor="topleft")
            for k in range(stars):
                draw_star(surface, (title_rect.right + 46 + k * 58, title_rect.centery), 24)
        else:
            blit_text(surface, "Let's learn it!", 54, darken(GOLD_DARK, .3), (text_x, area.y + 40), anchor="topleft")
        size, lines = TEXT.fit(q.explanation, (40, 36, 32, 28), area.right - 340 - text_x, 110)
        y = area.y + 112
        for line in lines:
            blit_text(surface, line, size, INK, (text_x, y), anchor="topleft")
            y += int(size * 1.15)

    def draw_complete(self, surface):
        session = self.session
        world = session.world
        surface.blit(self.assets.backgrounds[world["id"]], (0, 0))
        panel(surface, (0, 0, W, H), (20, 10, 50), 0, alpha=120)
        self.backdrop_confetti.draw(surface)
        age = self.t - self.complete_start
        self.char_anim = ("hop", self.complete_start + (age // 1.4) * 1.4)
        self.draw_character(surface, world["id"], 430, 1050, 760)

        card = pygame.Rect(880, 80, 990, 780)
        draw_shadow(surface, card, 50, alpha=120)
        panel(surface, card, (255, 253, 247), 50)
        pygame.draw.rect(surface, GOLD, card, 8, border_radius=50)
        blit_text(surface, "Mission Complete!" if session.location is not None else f"Chapter {session.chapter} Complete!",
                  80, GOLD, (card.centerx, card.y + 90), outline=6)

        rating = session.chapter_rating
        for k in range(3):
            appear = age - 0.5 - k * 0.45
            center = (card.centerx + (k - 1) * 200, card.y + 270 - (30 if k == 1 else 0))
            if k < rating and appear > 0:
                radius = 84 * ease_out_back(appear * 2.5)
                draw_star(surface, center, radius)
                if k not in self.popped_stars:
                    self.popped_stars.add(k)
                    self.particles.burst(center, 30, speed=(200, 600), kind="star", gravity=900)
                    self.sound.play("star")
            else:
                pygame.draw.polygon(surface, (220, 214, 232), star_points(*center, 84))

        size, lines = TEXT.fit(world["finale"], (42, 38, 34), card.w - 120, 160)
        y = card.y + 400
        for line in lines:
            blit_text(surface, line, size, INK, (card.centerx, y))
            y += int(size * 1.2)

        stats = (
            (f"{session.chapter_stars}", "stars"),
            (f"{session.chapter_first_try}/{session.chapter_length}", "first try"),
            (f"{session.best_streak}", "best streak"),
        )
        for k, (value, label) in enumerate(stats):
            chip = pygame.Rect(card.x + 70 + k * 290, card.y + 590, 270, 150)
            panel(surface, chip, lighten(world["accent"], .78), 30)
            blit_text(surface, value, 64, darken(world["accent"], .45), (chip.centerx, chip.y + 58))
            blit_text(surface, label, 32, darken(world["accent"], .3), (chip.centerx, chip.y + 116))
        for button in self.buttons.values():
            button.draw(surface, self.t)

    def draw(self):
        surface = self.canvas
        if self.state == "select":
            self.draw_select(surface)
        elif self.state == "voice_settings":
            self.draw_voice_settings(surface)
        elif self.state == "station_plan":
            self.draw_station_plan(surface)
        elif self.state == "intro":
            self.draw_intro(surface)
            for button in self.buttons.values():
                button.draw(surface, self.t)
        elif self.state == "play":
            self.draw_play(surface)
        elif self.state == "complete":
            self.draw_complete(surface)
        elif self.state == "parent":
            self.draw_parent(surface)
        elif self.state == "expeditions":
            self.draw_expeditions(surface)
        self.particles.draw(surface)
        if self.fade > 0:
            panel(surface, (0, 0, W, H), (30, 18, 70), 0, alpha=int(255 * self.fade ** 1.5))
        if self.interaction is not None:
            self.interaction.draw(surface)
        if self.save_notice:
            panel(surface, (20, H - 74, W - 40, 64), (255, 228, 210), 16)
            size, lines = TEXT.fit(self.save_notice, (25, 22, 19), W - 90, 60)
            for i, line in enumerate(lines):
                blit_text(surface, line, size, INK, (45, H - 70 + i * int(size * 1.15)), anchor="topleft")
        elif getattr(self.speaker, "notice", ""):
            panel(surface, (20, H - 74, W - 40, 64), (255, 228, 210), 16)
            blit_text(surface, self.speaker.notice, 25, INK, (45, H - 53), anchor="midleft")

    def present(self):
        window_w, window_h = self.window.get_size()
        scale = min(window_w / W, window_h / H)
        size = (max(1, int(W * scale)), max(1, int(H * scale)))
        ox, oy = (window_w - size[0]) // 2, (window_h - size[1]) // 2
        self.view = (scale, ox, oy)
        if (ox, oy) != (0, 0):
            self.window.fill((14, 8, 34))
        if size == (W, H):
            self.window.blit(self.canvas, (ox, oy))
        else:
            if self.scaled is None or self.scaled.get_size() != size:
                self.scaled = pygame.Surface(size).convert()
            pygame.transform.smoothscale(self.canvas, size, self.scaled)
            self.window.blit(self.scaled, (ox, oy))
        pygame.display.flip()

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.QUIT:
            return False
        if isinstance(self.interaction, PlayersTool) and event.type == pygame.TEXTINPUT:
            self.interaction.text_input(event.text)
            return True
        if isinstance(self.interaction, CourseTool):
            if event.type == pygame.TEXTINPUT:
                self.interaction.text_input(event.text)
                return True
            if event.type == pygame.MOUSEWHEEL:
                self.interaction.wheel(event.y)
                return True
        if event.type == pygame.KEYDOWN:
            return self.handle_key(event.key)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.click(self.to_canvas(event.pos))
        elif event.type == pygame.MOUSEMOTION:
            self.pointer_move(self.to_canvas(event.pos))
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.pointer_up(self.to_canvas(event.pos))
        elif event.type in (pygame.WINDOWSIZECHANGED, pygame.VIDEORESIZE):
            if self.interaction is not None:
                self.interaction.cancel_pointer()
        elif event.type == pygame.WINDOWFOCUSLOST:
            self.window_focused = False
            if self.interaction is not None:
                self.interaction.cancel_pointer()
            if self.session is not None:
                self.session.pause_timing()
        elif event.type == pygame.WINDOWFOCUSGAINED:
            self.window_focused = True
            if self.state == "play" and not isinstance(self.interaction, PlaceValueLessonTool):
                self.session.resume_timing()
        return True

    def loop(self):
        running = True
        while running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            for event in pygame.event.get():
                if self.handle_event(event) is False:
                    running = False
            self.update(dt)
            self.draw()
            self.present()
        self.speaker.stop()
        self.persist()
        pygame.quit()


def run():
    Game().loop()


if __name__ == "__main__":
    run()
