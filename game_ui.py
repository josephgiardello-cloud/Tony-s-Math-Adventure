"""Pygame front end for Tony's Math Adventure.

Everything is drawn on a 1920x1080 canvas that is smoothly scaled into a
resizable window (F11 toggles full screen). Art lives in assets/; every asset
has a drawn fallback so the game still runs if a file is missing.
"""
from __future__ import annotations

import array
import asyncio
import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys
import threading

import pygame

try:
    import edge_tts  # optional: natural neural voice (needs internet the first time a line is spoken)
except ImportError:
    edge_tts = None

import math_adventure as ma
import visuals

W, H = 1920, 1080
FPS = 60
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
        lines, current = [], ""
        for word in text.split():
            trial = f"{current} {word}".strip()
            if not current or self.width(trial, size) <= max_width:
                current = trial
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
        return lines

    def fit(self, text, sizes, max_width, max_height, spacing=1.18):
        for size in sizes:
            lines = self.wrap(text, size, max_width)
            if len(lines) * size * spacing <= max_height:
                return size, lines
        size = sizes[-1]
        return size, self.wrap(text, size, max_width)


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

        content_x = rect.centerx
        if self.key_label:
            badge = (rect.x + 52, rect.centery)
            marked = self.state in ("correct", "wrong")
            pygame.draw.circle(surface, darken(base, 0.12) if marked else lighten(base, 0.35), badge, 30)
            blit_text(surface, self.key_label, 34, WHITE if marked else darken(base, 0.45), badge)
        if self.state in ("correct", "wrong"):
            draw_icon(surface, "check" if self.state == "correct" else "cross", (rect.right - 62, rect.centery), 54, WHITE)
        if self.icon and self.label:
            label_w = TEXT.render(self.label, self.size, text_color).get_width()
            total = 62 + label_w
            draw_icon(surface, self.icon, (rect.centerx - total / 2 + 26, rect.centery), 52, text_color)
            content_x = rect.centerx + 31
        elif self.icon:
            draw_icon(surface, self.icon, rect.center, int(min(rect.w, rect.h) * .52), text_color)
        if self.label:
            size = self.size
            while size > 26 and TEXT.width(self.label, size) > rect.w - (200 if self.key_label else 40):
                size -= 4
            blit_text(surface, self.label, size, text_color, (content_x, rect.centery - 2))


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


_SPEAK_WORDS = (
    ("×", " times "), ("÷", " divided by "), ("−", " minus "), ("π", " pi "), ("√", " the square root of "),
    ("≤", " less than or equal to "), ("≥", " greater than or equal to "), ("≠", " not equal to "),
    ("°", " degrees"), ("¢", " cents"), ("%", " percent"), ("^", " to the power of "), ("·", " times "),
    ("P(red)", "the chance of red"), ("½", " one half"), ("¼", " one quarter"), ("¾", " three quarters"),
    ("<", " less than "), (">", " greater than "), ("=", " equals "), ("…", "..."),
)
_SUPERSCRIPT_WORDS = {"²": " squared", "³": " cubed"}
_SUPERSCRIPT_DIGITS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")
_FRACTION_NAMES = {2: ("half", "halves"), 3: ("third", "thirds"), 4: ("fourth", "fourths"), 5: ("fifth", "fifths"),
                   6: ("sixth", "sixths"), 7: ("seventh", "sevenths"), 8: ("eighth", "eighths"), 9: ("ninth", "ninths"),
                   10: ("tenth", "tenths"), 12: ("twelfth", "twelfths"), 100: ("hundredth", "hundredths")}


def _say_fraction(match):
    whole, numerator, denominator = match.group(1), int(match.group(2)), int(match.group(3))
    names = _FRACTION_NAMES.get(denominator)
    if names:
        spoken = f"{numerator} {names[0] if numerator == 1 else names[1]}"
    else:
        spoken = f"{numerator} over {denominator}"
    return f"{whole} and {spoken}" if whole else spoken


def speakable(text):
    def power(match):
        digits = match.group(0)
        if digits in _SUPERSCRIPT_WORDS:
            return _SUPERSCRIPT_WORDS[digits]
        return " to the power of " + digits.translate(_SUPERSCRIPT_DIGITS).replace("-", "negative ")

    text = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+", power, text)
    text = re.sub(r"(?:\b(\d+) )?\b(\d+)/(\d+)\b", _say_fraction, text)
    text = re.sub(r"(?<![\w?])\?(?=\s*[=+×÷−<>)\-]|\s+\w)", "blank", text)
    for old, new in _SPEAK_WORDS:
        text = text.replace(old, new)
    text = re.sub(r"\s+([,.?!])", r"\1", text)
    return re.sub(r"\s{2,}", " ", text).strip()


class Speaker:
    """Reads text aloud with a natural neural voice, falling back to the system voice.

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
        self.generation = 0
        self.lock = threading.Lock()
        self.ready = None  # (generation, "file", path) or (generation, "fallback", text)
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

    def say(self, text):
        if not self.enabled:
            return
        self.stop()
        spoken = speakable(text)
        if not spoken:
            return
        if self.neural:
            path = self._cache_path(spoken)
            if os.path.exists(path) and self._play_file(path):
                return
            generation = self.generation
            threading.Thread(target=self._synthesize, args=(spoken, path, generation), daemon=True).start()
        else:
            self._say_fallback(spoken)

    def _synthesize(self, text, path, generation):
        temp = f"{path}.{os.getpid()}.{generation}.part"
        try:
            asyncio.run(edge_tts.Communicate(text, self.VOICE, rate=self.RATE).save(temp))
            if os.path.getsize(temp) == 0:
                raise OSError("empty audio")
            os.replace(temp, path)
            result = (generation, "file", path)
            self.failures = 0
        except Exception:  # network/service errors: fall back to the system voice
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
        with self.lock:
            ready, self.ready = self.ready, None
        if not ready or ready[0] != self.generation or not self.enabled:
            return
        if ready[1] == "file":
            if not self._play_file(ready[2]):
                self._say_fallback(ready[2])
        else:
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
        except OSError:
            self.fallback_ok = False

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


def load_save():
    try:
        with open(SAVE_PATH, encoding="utf-8") as handle:
            data = json.load(handle)
            return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_save(data):
    try:
        with open(SAVE_PATH, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
    except OSError:
        pass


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
def draw_visual(surface, area, visual, accent):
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
        self.save = load_save()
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
        self.complete_start = 0.0
        self.select_bg = vertical_gradient((W, H), (92, 60, 200), (40, 150, 220))
        self.bokeh = [(random.uniform(0, W), random.uniform(0, H), random.uniform(30, 140), random.uniform(.2, .8)) for _ in range(26)]
        self.bottom_shade = alpha_gradient((W, 460), (20, 10, 50), 0, 190)
        self.top_shade = alpha_gradient((W, 220), (20, 10, 50), 150, 0)
        self.cards = [self._build_card(world) for world in ma.WORLDS]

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
        self.state = state
        self.fade = 1.0
        self.particles.items.clear()
        self.backdrop_confetti.items.clear()
        self.star_flights = []
        self.buttons = {}
        if state == "intro":
            world = self.session.world
            self.buttons = {
                "back": Button((40, 36, 104, 104), icon="back", color=WHITE, text_color=INK, round_button=True),
                "read": Button((1720, 36, 104, 104), icon="speaker", color=WHITE, text_color=INK, round_button=True),
                "go": Button((1380, 880, 460, 140), "Let's go!", GREEN, size=64, icon="arrow"),
            }
            self.set_bubble(world["intro"], speak=self.session.grade <= 1)
            self.buttons["go"].pulse = True
        elif state == "play":
            self.buttons = {
                "home": Button((40, 36, 104, 104), icon="home", color=WHITE, text_color=INK, round_button=True),
                "sound": Button((1776, 36, 104, 104), icon="speaker", color=WHITE, text_color=INK, round_button=True),
                "hint": Button((1626, 200, 220, 76), "Hint", GOLD, INK, size=38, icon="bulb", radius=38),
                "read": Button((1520, 200, 90, 76), icon="speaker", color=(120, 200, 255), text_color=WHITE, radius=38),
            }
            self.shown_stars = self.session.total_stars
            self.set_bubble(f"Let's go, {ma.PLAYER_NAME}! Solve this puzzle to start our adventure!")
            self.new_question_ui()
        elif state == "complete":
            self.complete_start = self.t
            self.popped_stars = set()
            self.sound.play("complete")
            self.buttons = {
                "next": Button((1000, 900, 440, 130), "Keep going!", GREEN, size=54, icon="arrow"),
                "worlds": Button((1470, 900, 380, 130), "Worlds", (120, 110, 240), size=54, icon="grid"),
            }
            self.buttons["next"].pulse = True
            self._record_progress()
            self.set_bubble(self.session.world["finale"], speak=self.session.grade <= 1)

    def _record_progress(self):
        session = self.session
        worlds = self.save.setdefault("worlds", {})
        record = worlds.setdefault(session.world["id"], {"best": 0, "chapters": 0})
        record["best"] = max(record.get("best", 0), session.chapter_rating)
        record["chapters"] = record.get("chapters", 0) + 1
        self.save["stars"] = self.save.get("stars", 0) + session.chapter_stars
        write_save(self.save)

    def world_best(self, world_id):
        return self.save.get("worlds", {}).get(world_id, {}).get("best", 0)

    def set_bubble(self, text, speak=False):
        self.bubble_text = text
        self.bubble_start = self.t
        if speak and not self.muted:
            self.speaker.say(text)

    def new_question_ui(self):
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
        if self.session.grade <= 1 and not self.muted:
            self.read_question()

    def read_question(self):
        q = self.session.question
        choices = list(q.choices)
        self.speaker.say(f"{q.prompt} Is it {', '.join(choices[:-1])}, or {choices[-1]}?")

    # ---- input -----------------------------------------------------------
    def to_canvas(self, pos):
        scale, ox, oy = self.view
        return ((pos[0] - ox) / scale, (pos[1] - oy) / scale)

    def card_rect(self, index):
        row, col = divmod(index, 3)
        return pygame.Rect(110 + col * (self.CARD_W + 50), 236 + row * (self.CARD_H + 30), self.CARD_W, self.CARD_H)

    def open_world(self, index):
        self.sound.play("whoosh")
        self.session = ma.MathSession(grade=index)
        self.go("intro")

    def click(self, pos):
        if self.state == "select":
            for i in range(len(ma.WORLDS)):
                if self.card_rect(i).collidepoint(pos):
                    self.open_world(i)
                    return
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
            self.go("select")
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
            self.set_bubble(f"Here's a clue: {self.session.question.hint}", speak=self.session.grade <= 1)
            self.buttons["hint"].enabled = False
        elif name == "next":
            self.advance()

    def advance(self):
        if self.state == "complete":
            self.session.start_next_chapter()
            self.go("play")
            self.set_bubble(f"Chapter {self.session.chapter}! More adventures are waiting, {ma.PLAYER_NAME}!")
            return
        if self.session.chapter_complete:
            self.go("complete")
            return
        self.session.next_question()
        self.sound.play("whoosh")
        self.new_question_ui()

    def choose(self, index):
        if index >= len(self.answer_buttons):
            return
        button = self.answer_buttons[index]
        session = self.session
        result = session.submit(button.label)
        if result == "ignored":
            return
        world = session.world
        if result == "correct":
            button.state = "correct"
            self.sound.play("correct")
            self.particles.burst(button.rect.center, 90)
            for k in range(session.last_stars):
                self.star_flights.append((button.rect.center, self.t + k * 0.12))
            self.char_anim = ("hop", self.t)
            self.set_bubble(f"{random.choice(world['cheers'])} {session.story_line}", speak=session.grade <= 1)
            self.feedback = "correct"
        else:
            button.state = "wrong"
            button.enabled = False
            button.shake = 0.45
            self.sound.play("wrong")
            self.char_anim = ("wiggle", self.t)
            if result == "retry":
                self.set_bubble(f"{random.choice(world['encourages'])} {session.question.hint}", speak=session.grade <= 1)
                self.buttons["hint"].enabled = False
            else:
                for other in self.answer_buttons:
                    if ma.answers_match(other.label, session.question.answer):
                        other.state = "correct"
                self.set_bubble(f"That's okay, {ma.PLAYER_NAME}! The answer is {session.question.answer}. You'll get the next one!",
                                speak=session.grade <= 1)
                self.feedback = "reveal"
        if session.solved:
            for other in self.answer_buttons:
                other.enabled = False
                if other.state is None:
                    other.state = "dim"
            self.buttons["hint"].enabled = False
            done = session.chapter_complete
            self.buttons["next"] = Button((1560, 470, 280, 120), "Finish!" if done else "Next", GREEN, size=52, icon="arrow")
            self.buttons["next"].pulse = True

    def handle_key(self, key):
        if key == pygame.K_F11:
            self.toggle_fullscreen()
        elif key == pygame.K_ESCAPE:
            if self.state == "select":
                return False
            self.speaker.stop()
            self.go("select")
        elif self.state == "select":
            if key in (pygame.K_RIGHT, pygame.K_d):
                self.focus = (self.focus + 1) % 9
            elif key in (pygame.K_LEFT, pygame.K_a):
                self.focus = (self.focus - 1) % 9
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.focus = (self.focus + 3) % 9
            elif key in (pygame.K_UP, pygame.K_w):
                self.focus = (self.focus - 3) % 9
            elif key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.open_world(self.focus)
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
        elif self.state == "complete" and key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
            self.advance()
        return True

    def toggle_fullscreen(self):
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
        blit_text(surface, "Pick a world to explore!", 44, WHITE, (W / 2, 190), outline=4)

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

    def draw_intro(self, surface):
        world = self.session.world
        surface.blit(self.assets.backgrounds[world["id"]], (0, 0))
        surface.blit(self.top_shade, (0, 0))
        surface.blit(self.bottom_shade, (0, H - 460))
        blit_text(surface, world["name"], 110, WHITE, (W / 2, 110), outline=8, outline_color=darken(world["accent"], .5))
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
        blit_text(surface, "You'll practice:", 36, WHITE, (900, chips_y), anchor="topleft", outline=3)
        x, y = 900, chips_y + 60
        for skill in ma.GRADE_SKILLS[world["grade"]]:
            width = TEXT.width(skill, 28) + 36
            if x + width > 1340:
                x, y = 900, y + 58
            chip = pygame.Rect(x, y, width, 48)
            panel(surface, chip, WHITE, 24, alpha=225)
            blit_text(surface, skill, 28, darken(world["accent"], .45), chip.center)
            x += width + 12

    def draw_progress(self, surface, center_y):
        session = self.session
        accent = session.world["accent"]
        steps = ma.QUESTIONS_PER_CHAPTER
        left, right = 640, 1300
        gap = (right - left) / steps
        pygame.draw.line(surface, (255, 255, 255), (left, center_y), (right, center_y), 14)
        done_x = left + gap * min(session.story_progress, steps)
        pygame.draw.line(surface, GOLD, (left, center_y), (done_x, center_y), 14)
        for i in range(steps):
            cx = left + gap * i
            if i < session.story_progress:
                pygame.draw.circle(surface, GOLD, (cx, center_y), 30)
                pygame.draw.circle(surface, WHITE, (cx, center_y), 30, 5)
                draw_star(surface, (cx, center_y), 17, WHITE, None)
            elif i == session.story_progress:
                pulse = 30 + math.sin(self.t * 5) * 4
                pygame.draw.circle(surface, WHITE, (cx, center_y), pulse)
                pygame.draw.circle(surface, accent, (cx, center_y), pulse - 8)
                blit_text(surface, str(i + 1), 32, WHITE, (cx, center_y))
            else:
                pygame.draw.circle(surface, (255, 255, 255), (cx, center_y), 24)
                blit_text(surface, str(i + 1), 28, (170, 165, 190), (cx, center_y))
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

        name_pill = pygame.Rect(170, 50, TEXT.width(world["name"], 38) + 60, 76)
        panel(surface, name_pill, world["accent"], 38)
        pygame.draw.rect(surface, WHITE, name_pill, 5, border_radius=38)
        blit_text(surface, world["name"], 38, WHITE, name_pill.center)
        self.draw_progress(surface, 88)
        self.draw_star_counter(surface)

        self.draw_character(surface, world["id"], 340, 1050, 560)
        self.draw_bubble(surface, (40, 196, 620, 270), (360, 520), world["companion"], world["accent"])

        # question card slides up
        slide = (1 - ease_out_cubic((self.t - self.question_start) * 3)) * 80
        card = pygame.Rect(690, 170 + slide, 1190, 880)
        draw_shadow(surface, card, 44, alpha=110)
        panel(surface, card, (255, 253, 247), 44, alpha=240)
        pygame.draw.rect(surface, WHITE, card, 6, border_radius=44)

        tag_w = TEXT.width(q.skill, 30) + 44
        tag = pygame.Rect(card.x + 32, card.y + 30, tag_w, 56)
        pygame.draw.rect(surface, lighten(world["accent"], .7), tag, border_radius=28)
        blit_text(surface, q.skill, 30, darken(world["accent"], .45), tag.center)
        chapter_text = f"Chapter {session.chapter}" + (f"  ·  {q.standard}" if q.standard else "")
        blit_text(surface, chapter_text, 30, (150, 140, 175), (tag.right + 24, tag.centery), anchor="midleft")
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
            title = "Awesome!" if stars == ma.STARS_FIRST_TRY else "You got it!"
            title_rect = blit_text(surface, title, 54, (24, 120, 60), (text_x, area.y + 40), anchor="topleft")
            for k in range(stars):
                draw_star(surface, (title_rect.right + 46 + k * 58, title_rect.centery), 24)
        else:
            blit_text(surface, "Let's learn it!", 54, darken(GOLD_DARK, .3), (text_x, area.y + 40), anchor="topleft")
        size, lines = TEXT.fit(q.explanation, (40, 36, 32, 28), area.right - 340 - text_x, 110)
        y = area.y + 112
        for line in lines[:3]:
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
        blit_text(surface, f"Chapter {session.chapter} Complete!", 80, GOLD, (card.centerx, card.y + 90), outline=6)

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
            (f"{session.chapter_first_try}/{ma.QUESTIONS_PER_CHAPTER}", "first try"),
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
        elif self.state == "intro":
            self.draw_intro(surface)
            for button in self.buttons.values():
                button.draw(surface, self.t)
        elif self.state == "play":
            self.draw_play(surface)
        elif self.state == "complete":
            self.draw_complete(surface)
        self.particles.draw(surface)
        if self.fade > 0:
            panel(surface, (0, 0, W, H), (30, 18, 70), 0, alpha=int(255 * self.fade ** 1.5))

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

    def loop(self):
        running = True
        while running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    running = self.handle_key(event.key) is not False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.click(self.to_canvas(event.pos))
            self.update(dt)
            self.draw()
            self.present()
        self.speaker.stop()
        pygame.quit()


def run():
    Game().loop()


if __name__ == "__main__":
    run()
