"""Math pictures drawn on the question card (see curriculum/core.py for the vocabulary).

`draw_visual(surface, area, visual, accent, ui)` draws one visual tuple into
`area`. `ui` is the game_ui module, passed in to avoid a circular import
(it provides blit_text/panel/draw_icon and the TEXT renderer).
"""
from __future__ import annotations

from fractions import Fraction
import math
from numbers import Number

import pygame

INK = (46, 36, 88)
WHITE = (255, 255, 255)
GOLD = (255, 204, 51)
RED = (235, 70, 90)
SOFT_INK = (120, 110, 150)
NAMED_COLORS = {"red": (235, 70, 90), "blue": (64, 140, 255), "green": (46, 190, 100), "yellow": (255, 204, 51),
                "purple": (160, 100, 240), "orange": (255, 140, 50)}
SERIES = ((255, 104, 120), (64, 156, 255), (255, 178, 36), (150, 104, 248), (46, 196, 96))


def lighten(color, amount):
    return tuple(min(255, int(v + (255 - v) * amount)) for v in color[:3])


def darken(color, amount):
    return tuple(max(0, int(v * (1 - amount))) for v in color[:3])


def label(value) -> str:
    """Pretty text for numbers used as labels (Fractions as mixed numbers, true minus)."""
    if isinstance(value, Fraction):
        if value.denominator == 1:
            value = int(value)
        else:
            whole, rest = divmod(abs(value.numerator), value.denominator)
            sign = "−" if value < 0 else ""
            return f"{sign}{whole} {rest}/{value.denominator}" if whole else f"{sign}{rest}/{value.denominator}"
    if isinstance(value, float):
        value = int(value) if value.is_integer() else value
    if isinstance(value, int):
        return f"−{abs(value)}" if value < 0 else str(value)
    return str(value)


# ---------------------------------------------------------------------------
# Item icons
# ---------------------------------------------------------------------------
_icon_cache = {}


def _poly(surf, color, points, outline=None, width=2):
    pygame.draw.polygon(surf, color, points)
    if outline:
        pygame.draw.polygon(surf, outline, points, width)


def item_icon(kind, size):
    size = max(8, int(size))
    key = (kind, size)
    if key in _icon_cache:
        return _icon_cache[key]
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    s = size
    w = max(2, s // 28)
    if kind == "egg":
        body = pygame.Rect(s * .18, s * .05, s * .64, s * .9)
        pygame.draw.ellipse(surf, (252, 242, 214), body)
        for (fx, fy, fr, color) in ((.38, .35, .09, (110, 200, 140)), (.6, .55, .11, (255, 160, 90)), (.42, .72, .07, (120, 170, 240))):
            pygame.draw.circle(surf, color, (s * fx, s * fy), s * fr)
        pygame.draw.ellipse(surf, (200, 172, 120), body, w)
        pygame.draw.ellipse(surf, (255, 255, 255, 200), (s * .3, s * .14, s * .14, s * .22))
    elif kind == "berry":
        pygame.draw.circle(surf, (128, 60, 190), (s * .5, s * .56), s * .38)
        pygame.draw.circle(surf, (170, 100, 230), (s * .44, s * .5), s * .26)
        pygame.draw.circle(surf, (255, 255, 255, 210), (s * .38, s * .42), s * .08)
        pygame.draw.ellipse(surf, (70, 170, 80), (s * .45, s * .06, s * .32, s * .18))
    elif kind == "leaf":
        leaf = pygame.Surface((s, s), pygame.SRCALPHA)
        pygame.draw.ellipse(leaf, (76, 184, 86), (s * .28, s * .06, s * .44, s * .88))
        pygame.draw.ellipse(leaf, (40, 130, 60), (s * .28, s * .06, s * .44, s * .88), w)
        pygame.draw.line(leaf, (40, 130, 60), (s * .5, s * .12), (s * .5, s * .9), w)
        surf = pygame.transform.smoothscale(pygame.transform.rotate(leaf, -30), (s, s))
    elif kind == "star":
        points = [(s * .5 + math.cos(-math.pi / 2 + i * math.pi / 5) * s * (.46 if i % 2 == 0 else .2),
                   s * .52 + math.sin(-math.pi / 2 + i * math.pi / 5) * s * (.46 if i % 2 == 0 else .2)) for i in range(10)]
        _poly(surf, GOLD, points, (232, 146, 20), max(2, s // 20))
    elif kind == "apple":
        pygame.draw.circle(surf, (225, 50, 60), (s * .37, s * .58), s * .3)
        pygame.draw.circle(surf, (225, 50, 60), (s * .63, s * .58), s * .3)
        pygame.draw.circle(surf, (255, 255, 255, 170), (s * .32, s * .48), s * .08)
        pygame.draw.line(surf, (110, 70, 30), (s * .5, s * .32), (s * .55, s * .1), max(2, s // 14))
        pygame.draw.ellipse(surf, (70, 170, 80), (s * .56, s * .1, s * .26, s * .14))
    elif kind == "ball":
        pygame.draw.circle(surf, (64, 156, 255), (s * .5, s * .5), s * .44)
        pygame.draw.arc(surf, WHITE, (s * .06, s * .3, s * .88, s * .4), 0, math.pi, max(3, s // 12))
        pygame.draw.circle(surf, (255, 204, 51), (s * .5, s * .5), s * .44, max(2, s // 16))
        pygame.draw.circle(surf, (255, 255, 255, 190), (s * .34, s * .3), s * .08)
    elif kind == "fish":
        _poly(surf, (255, 140, 50), [(s * .7, s * .5), (s * .96, s * .26), (s * .96, s * .74)], (200, 90, 20))
        pygame.draw.ellipse(surf, (255, 170, 60), (s * .06, s * .24, s * .7, s * .52))
        pygame.draw.ellipse(surf, (200, 90, 20), (s * .06, s * .24, s * .7, s * .52), w)
        pygame.draw.circle(surf, INK, (s * .24, s * .44), s * .05)
    elif kind == "flower":
        for i in range(5):
            angle = i * math.tau / 5 - math.pi / 2
            pygame.draw.circle(surf, (255, 120, 170), (s * .5 + math.cos(angle) * s * .24, s * .5 + math.sin(angle) * s * .24), s * .19)
        pygame.draw.circle(surf, (255, 204, 51), (s * .5, s * .5), s * .16)
    elif kind == "rock":
        points = [(s * .1, s * .7), (s * .2, s * .35), (s * .45, s * .2), (s * .75, s * .3), (s * .92, s * .62), (s * .7, s * .85), (s * .3, s * .86)]
        _poly(surf, (150, 140, 160), points, (90, 80, 110), max(2, s // 18))
        pygame.draw.circle(surf, (190, 182, 200), (s * .4, s * .42), s * .08)
    elif kind == "feather":
        feather = pygame.Surface((s, s), pygame.SRCALPHA)
        pygame.draw.ellipse(feather, (120, 200, 255), (s * .32, s * .04, s * .36, s * .8))
        pygame.draw.ellipse(feather, (40, 120, 200), (s * .32, s * .04, s * .36, s * .8), w)
        pygame.draw.line(feather, (40, 90, 160), (s * .5, s * .1), (s * .5, s * .96), w)
        surf = pygame.transform.smoothscale(pygame.transform.rotate(feather, -35), (s, s))
    elif kind == "shell":
        pygame.draw.circle(surf, (255, 190, 170), (s * .5, s * .58), s * .38, draw_top_left=True, draw_top_right=True)
        pygame.draw.rect(surf, (255, 190, 170), (s * .3, s * .56, s * .4, s * .3))
        for i in range(5):
            angle = math.pi + (i + 1) * math.pi / 6
            pygame.draw.line(surf, (210, 120, 110), (s * .5, s * .8), (s * .5 + math.cos(angle) * s * .36, s * .58 + math.sin(angle) * s * .36), w)
        pygame.draw.circle(surf, (210, 120, 110), (s * .5, s * .58), s * .38, w, draw_top_left=True, draw_top_right=True)
    elif kind == "gear":
        center = (s * .5, s * .5)
        teeth = []
        for i in range(16):
            angle = i * math.tau / 16
            radius = s * (.46 if i % 2 == 0 else .36)
            teeth.append((center[0] + math.cos(angle) * radius, center[1] + math.sin(angle) * radius))
        _poly(surf, (150, 160, 180), teeth, (80, 90, 110), max(2, s // 20))
        pygame.draw.circle(surf, (110, 120, 140), center, s * .14)
    else:
        pygame.draw.circle(surf, (64, 156, 255), (s * .5, s * .5), s * .4)
    _icon_cache[key] = surf
    return surf


def draw_items(ui, surface, area, kind, count, faded_from=None, max_size=120, per_row=None):
    if count <= 0:
        return
    if per_row is None:
        per_row = count if count <= 5 else math.ceil(count / 2)
    rows = math.ceil(count / per_row)
    gap = max(6, min(16, area.w // 60))
    size = int(min(max_size, (area.w - gap * (per_row - 1)) / per_row, (area.h - gap * (rows - 1)) / rows))
    total_h = rows * size + (rows - 1) * gap
    for i in range(count):
        row, col = divmod(i, per_row)
        in_row = min(per_row, count - row * per_row)
        row_w = in_row * size + (in_row - 1) * gap
        x = area.centerx - row_w / 2 + col * (size + gap)
        y = area.centery - total_h / 2 + row * (size + gap)
        icon = item_icon(kind, size)
        if faded_from is not None and i >= faded_from:
            ghost = icon.copy()
            ghost.set_alpha(80)
            surface.blit(ghost, (x, y))
            ui.draw_icon(surface, "cross", (x + size / 2, y + size / 2), size * .9, (235, 70, 90))
        else:
            surface.blit(icon, (x, y))


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------
def shape_points(name, center, size):
    cx, cy = center
    r = size / 2

    def regular(n, rotation=-math.pi / 2):
        return [(cx + math.cos(rotation + i * math.tau / n) * r, cy + math.sin(rotation + i * math.tau / n) * r) for i in range(n)]

    table = {
        "triangle": lambda: regular(3),
        "equilateral triangle": lambda: regular(3),
        "square": lambda: [(cx - r * .8, cy - r * .8), (cx + r * .8, cy - r * .8), (cx + r * .8, cy + r * .8), (cx - r * .8, cy + r * .8)],
        "rectangle": lambda: [(cx - r * 1.3, cy - r * .65), (cx + r * 1.3, cy - r * .65), (cx + r * 1.3, cy + r * .65), (cx - r * 1.3, cy + r * .65)],
        "rhombus": lambda: [(cx, cy - r), (cx + r * .7, cy), (cx, cy + r), (cx - r * .7, cy)],
        "kite": lambda: [(cx, cy - r), (cx + r * .6, cy - r * .3), (cx, cy + r), (cx - r * .6, cy - r * .3)],
        "trapezoid": lambda: [(cx - r * .6, cy - r * .6), (cx + r * .6, cy - r * .6), (cx + r * 1.2, cy + r * .6), (cx - r * 1.2, cy + r * .6)],
        "parallelogram": lambda: [(cx - r * .7, cy - r * .6), (cx + r * 1.3, cy - r * .6), (cx + r * .7, cy + r * .6), (cx - r * 1.3, cy + r * .6)],
        "pentagon": lambda: regular(5),
        "hexagon": lambda: regular(6, 0),
        "octagon": lambda: regular(8, math.pi / 8),
        "right triangle": lambda: [(cx - r * .9, cy - r * .9), (cx - r * .9, cy + r * .8), (cx + r * 1.1, cy + r * .8)],
        "isosceles triangle": lambda: [(cx, cy - r), (cx + r * .55, cy + r * .8), (cx - r * .55, cy + r * .8)],
        "obtuse triangle": lambda: [(cx - r * 1.4, cy + r * .6), (cx + r * 1.2, cy + r * .6), (cx - r * .8, cy - r * .2)],
        "acute triangle": lambda: [(cx - r * .9, cy + r * .75), (cx + r * .95, cy + r * .75), (cx + r * .15, cy - r * .9)],
    }
    maker = table.get(name)
    return maker() if maker else None


def draw_shape(surface, name, center, size, fill, outline=INK, width=5):
    if name == "circle":
        pygame.draw.circle(surface, fill, center, size / 2)
        pygame.draw.circle(surface, outline, center, size / 2, width)
        return
    if name == "oval":
        rect = pygame.Rect(0, 0, size * 1.4, size * .9)
        rect.center = center
        pygame.draw.ellipse(surface, fill, rect)
        pygame.draw.ellipse(surface, outline, rect, width)
        return
    points = shape_points(name, center, size)
    if points is None:
        return
    pygame.draw.polygon(surface, fill, points)
    pygame.draw.polygon(surface, outline, points, width)
    if name == "right triangle":
        corner = points[1]
        mark = size * .1
        pygame.draw.lines(surface, outline, False, [(corner[0], corner[1] - mark), (corner[0] + mark, corner[1] - mark), (corner[0] + mark, corner[1])], 3)


def draw_solid(surface, name, center, size, color):
    cx, cy = center
    s = size
    face, side, top = color, darken(color, .22), lighten(color, .3)
    if name == "sphere":
        pygame.draw.circle(surface, face, center, s * .48)
        pygame.draw.circle(surface, lighten(color, .55), (cx - s * .15, cy - s * .16), s * .14)
        pygame.draw.ellipse(surface, darken(color, .3), (cx - s * .48, cy - s * .1, s * .96, s * .2), 2)
        pygame.draw.circle(surface, INK, center, s * .48, 4)
    elif name in ("cylinder", "cone"):
        rx, ry = s * .36, s * .1
        bottom = cy + s * .4
        if name == "cylinder":
            top_y = cy - s * .4
            pygame.draw.rect(surface, face, (cx - rx, top_y, rx * 2, bottom - top_y))
            pygame.draw.ellipse(surface, face, (cx - rx, bottom - ry, rx * 2, ry * 2))
            pygame.draw.ellipse(surface, top, (cx - rx, top_y - ry, rx * 2, ry * 2))
            pygame.draw.ellipse(surface, INK, (cx - rx, top_y - ry, rx * 2, ry * 2), 4)
            pygame.draw.line(surface, INK, (cx - rx, top_y), (cx - rx, bottom), 4)
            pygame.draw.line(surface, INK, (cx + rx, top_y), (cx + rx, bottom), 4)
        else:
            apex = (cx, cy - s * .48)
            pygame.draw.polygon(surface, face, [apex, (cx - rx, bottom), (cx + rx, bottom)])
            pygame.draw.ellipse(surface, face, (cx - rx, bottom - ry, rx * 2, ry * 2))
            pygame.draw.line(surface, INK, apex, (cx - rx, bottom), 4)
            pygame.draw.line(surface, INK, apex, (cx + rx, bottom), 4)
        pygame.draw.arc(surface, INK, (cx - rx, bottom - ry, rx * 2, ry * 2), math.pi, math.tau, 4)
        pygame.draw.arc(surface, darken(color, .35), (cx - rx, bottom - ry, rx * 2, ry * 2), 0, math.pi, 2)
    elif name in ("cube", "rectangular prism"):
        fw, fh = (s * .6, s * .6) if name == "cube" else (s * .95, s * .5)
        d = s * .25
        fx, fy = cx - (fw + d) / 2, cy - (fh - d) / 2
        front = [(fx, fy), (fx + fw, fy), (fx + fw, fy + fh), (fx, fy + fh)]
        roof = [(fx, fy), (fx + d, fy - d), (fx + fw + d, fy - d), (fx + fw, fy)]
        wall = [(fx + fw, fy), (fx + fw + d, fy - d), (fx + fw + d, fy + fh - d), (fx + fw, fy + fh)]
        for poly, col in ((roof, top), (wall, side), (front, face)):
            pygame.draw.polygon(surface, col, poly)
            pygame.draw.polygon(surface, INK, poly, 4)
    elif name == "square pyramid":
        base = [(cx - s * .42, cy + s * .3), (cx + s * .22, cy + s * .3), (cx + s * .42, cy + s * .12), (cx - s * .22, cy + s * .12)]
        apex = (cx, cy - s * .48)
        pygame.draw.polygon(surface, side, [apex, base[1], base[2]])
        pygame.draw.polygon(surface, face, [apex, base[0], base[1]])
        for a, b in ((apex, base[0]), (apex, base[1]), (apex, base[2]), (base[0], base[1]), (base[1], base[2])):
            pygame.draw.line(surface, INK, a, b, 4)
        for a, b in ((base[2], base[3]), (base[3], base[0]), (apex, base[3])):
            pygame.draw.line(surface, darken(color, .35), a, b, 2)
    elif name == "triangular prism":
        d = (s * .45, -s * .2)
        tri = [(cx - s * .45, cy + s * .32), (cx - s * .05, cy + s * .32), (cx - s * .25, cy - s * .2)]
        back = [(x + d[0], y + d[1]) for x, y in tri]
        pygame.draw.polygon(surface, side, [tri[1], back[1], back[2], tri[2]])
        pygame.draw.polygon(surface, top, [tri[0], tri[2], back[2], back[0]])
        pygame.draw.polygon(surface, face, tri)
        pygame.draw.polygon(surface, INK, tri, 4)
        for a, b in zip(tri[1:], back[1:]):
            pygame.draw.line(surface, INK, a, b, 4)
        pygame.draw.line(surface, INK, back[1], back[2], 4)
        pygame.draw.line(surface, darken(color, .35), tri[0], back[0], 2)
        pygame.draw.line(surface, darken(color, .35), back[0], back[1], 2)
        pygame.draw.line(surface, darken(color, .35), back[0], back[2], 2)


# ---------------------------------------------------------------------------
# Building blocks
# ---------------------------------------------------------------------------
def nice_step(span, max_lines=8):
    for step in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000, 10000):
        if span / step <= max_lines:
            return step
    return 10 ** max(1, len(str(int(span))) - 1)


def number_line(ui, surface, rect, lo, hi, ticks, marked=None, label_ticks=True, accent=(64, 156, 255), font=32):
    lo, hi = Fraction(lo), Fraction(hi)
    y = rect.centery + 10
    left, right = rect.x + 40, rect.right - 40
    pygame.draw.line(surface, INK, (left - 26, y), (right + 26, y), 5)
    for direction, end in ((-1, left - 30), (1, right + 30)):
        pygame.draw.polygon(surface, INK, [(end, y), (end - direction * 18, y - 11), (end - direction * 18, y + 11)])
    to_x = lambda v: float(left + (Fraction(v) - lo) / (hi - lo) * (right - left))
    ticks = max(1, int(ticks))
    size = font if ticks <= 10 else max(20, font - (ticks - 10) * 2)
    for i in range(ticks + 1):
        value = lo + (hi - lo) * i / ticks
        x = to_x(value)
        major = i in (0, ticks) or label_ticks
        pygame.draw.line(surface, INK, (x, y - (18 if major else 12)), (x, y + (18 if major else 12)), 4)
        if major and not (marked is not None and Fraction(marked) == value):
            ui.blit_text(surface, label(value), size, INK, (x, y + 44))
    if marked is not None:
        x = to_x(marked)
        pygame.draw.circle(surface, RED, (x, y), 15)
        pygame.draw.circle(surface, WHITE, (x, y), 15, 4)
        ui.blit_text(surface, "?", 44, RED, (x, y - 46))
    return to_x, y


def axes_grid(ui, surface, rect, x_range, y_range, accent, label_every=1, square=True):
    (x0, x1), (y0, y1) = x_range, y_range
    ux = (rect.w - 60) / (x1 - x0)
    uy = (rect.h - 40) / (y1 - y0)
    if square:
        ux = uy = min(ux, uy)
    width, height = ux * (x1 - x0), uy * (y1 - y0)
    ox = rect.centerx - width / 2 - x0 * ux
    oy = rect.centery + height / 2 + y0 * uy
    to_px = lambda gx, gy: (ox + gx * ux, oy - gy * uy)
    grid = lighten(accent, .55)
    for gx in range(int(x0), int(x1) + 1):
        pygame.draw.line(surface, grid, to_px(gx, y0), to_px(gx, y1), 2)
    for gy in range(int(y0), int(y1) + 1):
        pygame.draw.line(surface, grid, to_px(x0, gy), to_px(x1, gy), 2)
    ax_y = 0 if y0 <= 0 <= y1 else y0
    ax_x = 0 if x0 <= 0 <= x1 else x0
    pygame.draw.line(surface, INK, to_px(x0, ax_y), to_px(x1, ax_y), 4)
    pygame.draw.line(surface, INK, to_px(ax_x, y0), to_px(ax_x, y1), 4)
    size = 22 if min(ux, uy) < 22 else 26
    label_every = max(label_every, 1 if min(ux, uy) >= 26 else 2 if min(ux, uy) >= 13 else 5)
    for gx in range(int(x0), int(x1) + 1):
        if gx != ax_x and gx % label_every == 0:
            px, py = to_px(gx, ax_y)
            ui.blit_text(surface, label(gx), size, SOFT_INK, (px, py + 14))
    for gy in range(int(y0), int(y1) + 1):
        if gy != ax_y and gy % label_every == 0:
            px, py = to_px(ax_x, gy)
            ui.blit_text(surface, label(gy), size, SOFT_INK, (px - 8, py), anchor="midright")
    return to_px, min(ux, uy)


def arc_label(ui, surface, vertex, start_deg, end_deg, radius, text, color=RED, size=34, gap=34):
    """Draws an angle arc between two directions (degrees, counter-clockwise, screen y up)."""
    if end_deg < start_deg:
        start_deg, end_deg = end_deg, start_deg
    if text == "x":
        size += 8
    rect = pygame.Rect(0, 0, radius * 2, radius * 2)
    rect.center = vertex
    pygame.draw.arc(surface, color, rect, math.radians(start_deg), math.radians(end_deg), 4)
    mid = math.radians((start_deg + end_deg) / 2)
    pos = (vertex[0] + math.cos(mid) * (radius + gap), vertex[1] - math.sin(mid) * (radius + gap))
    ui.blit_text(surface, text, size, color, pos)


def ray(surface, vertex, deg, length, color=INK, width=5, arrow=True):
    end = (vertex[0] + math.cos(math.radians(deg)) * length, vertex[1] - math.sin(math.radians(deg)) * length)
    pygame.draw.line(surface, color, vertex, end, width)
    if arrow:
        a = math.radians(deg)
        back = (end[0] - math.cos(a) * 18, end[1] + math.sin(a) * 18)
        nx, ny = math.sin(a) * 9, math.cos(a) * 9
        pygame.draw.polygon(surface, color, [end, (back[0] + nx, back[1] + ny), (back[0] - nx, back[1] - ny)])
    return end


def deg_text(value):
    return f"{value}°" if isinstance(value, Number) else str(value)


# ---------------------------------------------------------------------------
# The visual dispatcher
# ---------------------------------------------------------------------------
def draw_visual(surface, area, visual, accent, ui):
    kind = visual[0]
    ui.panel(surface, area, lighten(accent, .82), 30)
    inner = area.inflate(-40, -32)
    handler = _HANDLERS.get(kind)
    if handler is None:
        return
    previous = surface.get_clip()
    surface.set_clip(area)
    try:
        handler(ui, surface, inner, visual, accent)
    finally:
        surface.set_clip(previous)


def _count(ui, surface, inner, visual, accent):
    if visual[2] == 0:
        ui.blit_text(surface, "Empty collection", 34, INK, inner.center)
        return
    draw_items(ui, surface, inner, visual[1], visual[2])


def _add(ui, surface, inner, visual, accent):
    _, item, a, b = visual
    plus_w = 90
    left_w = (inner.w - plus_w) * max(a, 1) / (max(a, 1) + max(b, 1))
    draw_items(ui, surface, pygame.Rect(inner.x, inner.y, left_w, inner.h), item, a)
    ui.blit_text(surface, "+", 90, darken(accent, .3), (inner.x + left_w + plus_w / 2, inner.centery))
    draw_items(ui, surface, pygame.Rect(inner.x + left_w + plus_w, inner.y, inner.w - left_w - plus_w, inner.h), item, b)


def _take(ui, surface, inner, visual, accent):
    _, item, a, b = visual
    draw_items(ui, surface, inner, item, a, faded_from=a - b)


def _compare(ui, surface, inner, visual, accent):
    _, item, a, b = visual
    half = inner.w // 2
    for index, count in enumerate((a, b)):
        box = pygame.Rect(inner.x + index * half + 20, inner.y + 4, half - 40, inner.h - 8)
        pygame.draw.rect(surface, WHITE, box, border_radius=24)
        pygame.draw.rect(surface, lighten(accent, .4), box, 4, border_radius=24)
        draw_items(ui, surface, box.inflate(-30, -24), item, count, max_size=80)
    pygame.draw.line(surface, darken(accent, .2), (inner.centerx, inner.y + 10), (inner.centerx, inner.bottom - 10), 4)


def _tenframe(ui, surface, inner, visual, accent):
    n = visual[1]
    frames = 2 if n > 10 else 1
    cell = int(min(70, (inner.h - 10) / 2, (inner.w - 60 * (frames - 1)) / (5 * frames)))
    total = frames * cell * 5 + (frames - 1) * 60
    x0 = inner.centerx - total / 2
    for f in range(frames):
        fx = x0 + f * (cell * 5 + 60)
        fy = inner.centery - cell
        for i in range(10):
            row, col = divmod(i, 5)
            rect = pygame.Rect(fx + col * cell, fy + row * cell, cell, cell)
            pygame.draw.rect(surface, WHITE, rect)
            pygame.draw.rect(surface, INK, rect, 3)
            if f * 10 + i < n:
                pygame.draw.circle(surface, RED, rect.center, cell * .36)
                pygame.draw.circle(surface, darken(RED, .3), rect.center, cell * .36, 3)
        pygame.draw.rect(surface, INK, (fx, fy, cell * 5, cell * 2), 5)


def _blocks(ui, surface, inner, visual, accent):
    tens, ones = visual[1], visual[2]
    hundreds = visual[3] if len(visual) > 3 else 0
    groups = (hundreds > 0) + (tens > 0) + (ones > 0)
    gaps = hundreds * 14 + tens * 10 + ones * 8 + 50 * max(0, groups - 1)
    units = hundreds * 10 + tens + ones
    cube = max(5, min(18, (inner.w - gaps) / max(units, 1), (inner.h - 6) / 10))
    x = inner.centerx - (units * cube + gaps) / 2
    top = inner.centery - cube * 5
    for _ in range(hundreds):
        rect = pygame.Rect(x, top, cube * 10, cube * 10)
        pygame.draw.rect(surface, (46, 196, 96), rect)
        for k in range(1, 10):
            pygame.draw.line(surface, (30, 130, 60), (x + k * cube, top), (x + k * cube, top + cube * 10), 1)
            pygame.draw.line(surface, (30, 130, 60), (x, top + k * cube), (x + cube * 10, top + k * cube), 1)
        pygame.draw.rect(surface, (20, 100, 50), rect, 3)
        x += cube * 10 + 14
    if hundreds and (tens or ones):
        x += 36
    for _ in range(tens):
        for k in range(10):
            rect = pygame.Rect(x, top + k * cube, cube, cube)
            pygame.draw.rect(surface, (64, 156, 255), rect)
            pygame.draw.rect(surface, (30, 90, 180), rect, 2)
        x += cube + 10
    if tens and ones:
        x += 40
    for k in range(ones):
        rect = pygame.Rect(x, top + 9 * cube, cube, cube)
        pygame.draw.rect(surface, (255, 150, 50), rect)
        pygame.draw.rect(surface, (190, 90, 20), rect, 2)
        x += cube + 8


def _coins(ui, surface, inner, visual, accent):
    quarters, dimes, nickels = visual[1], visual[2], visual[3]
    pennies = visual[4] if len(visual) > 4 else 0
    silver, copper = (214, 218, 228), (214, 140, 90)
    coins = ([("25¢", 52, silver)] * quarters + [("10¢", 40, silver)] * dimes
             + [("5¢", 46, silver)] * nickels + [("1¢", 38, copper)] * pennies)
    if not coins:
        return
    total_w = sum(r * 2 + 18 for _, r, _ in coins)
    scale = min(1.0, (inner.w - 10) / total_w)
    x = inner.centerx - total_w * scale / 2
    for text, radius, color in coins:
        radius *= scale
        center = (x + radius, inner.centery)
        pygame.draw.circle(surface, darken(color, .25), (center[0], center[1] + 5), radius)
        pygame.draw.circle(surface, color, center, radius)
        pygame.draw.circle(surface, darken(color, .2), center, max(2, radius - 6), 3)
        ui.blit_text(surface, text, max(14, int(radius * .62)), darken(color, .55), center)
        x += (radius * 2 + 18 * scale)


def _array(ui, surface, inner, visual, accent):
    _, rows, cols, item = visual
    gap = 10
    size = int(min(70, (inner.w - gap * (cols - 1)) / cols, (inner.h - gap * (rows - 1)) / rows))
    total_w, total_h = cols * size + (cols - 1) * gap, rows * size + (rows - 1) * gap
    x0, y0 = inner.centerx - total_w / 2, inner.centery - total_h / 2
    for r in range(rows):
        for c in range(cols):
            surface.blit(item_icon(item, size), (x0 + c * (size + gap), y0 + r * (size + gap)))


def _cube_layers(ui, surface, inner, visual, accent):
    _, rows, columns, layers = visual
    gap = 30
    cell = min(45, (inner.w - gap * (layers - 1)) // (layers * columns), (inner.h - 40) // rows)
    total_width = layers * columns * cell + gap * (layers - 1)
    left = inner.centerx - total_width // 2
    top = inner.centery - rows * cell // 2 + 12
    for layer in range(layers):
        x = left + layer * (columns * cell + gap)
        ui.blit_text(surface, f"Layer {layer + 1}", 20, INK, (x + columns * cell / 2, top - 17))
        for row in range(rows):
            for column in range(columns):
                rect = pygame.Rect(x + column * cell, top + row * cell, cell, cell)
                pygame.draw.rect(surface, lighten(accent, .4), rect)
                pygame.draw.rect(surface, INK, rect, 2)


def _fraction(ui, surface, inner, visual, accent):
    _, n, d = visual
    bar = pygame.Rect(0, 0, min(inner.w, 860), min(120, inner.h - 20))
    bar.center = inner.center
    part_w = bar.w / d
    for i in range(d):
        rect = pygame.Rect(round(bar.x + i * part_w), bar.y, round(bar.x + (i + 1) * part_w) - round(bar.x + i * part_w), bar.h)
        pygame.draw.rect(surface, GOLD if i < n else WHITE, rect)
        pygame.draw.rect(surface, INK, rect, 4)


def _pie_at(surface, center, radius, n, d, fill=GOLD):
    pygame.draw.circle(surface, WHITE, center, radius)
    for i in range(d):
        if i < n:
            a0, a1 = -math.pi / 2 + i * math.tau / d, -math.pi / 2 + (i + 1) * math.tau / d
            steps = max(2, int(48 / d))
            points = [center] + [(center[0] + math.cos(a0 + (a1 - a0) * k / steps) * radius,
                                  center[1] + math.sin(a0 + (a1 - a0) * k / steps) * radius) for k in range(steps + 1)]
            pygame.draw.polygon(surface, fill, points)
    if d > 1:
        for i in range(d):
            a = -math.pi / 2 + i * math.tau / d
            pygame.draw.line(surface, INK, center, (center[0] + math.cos(a) * radius, center[1] + math.sin(a) * radius), 4)
    pygame.draw.circle(surface, INK, center, radius, 5)


def _pie(ui, surface, inner, visual, accent):
    _, n, d = visual
    _pie_at(surface, inner.center, inner.h * .47, n, d)


def _parts(ui, surface, inner, visual, accent):
    _, shape, d, shaded = visual
    if shape == "circle":
        _pie_at(surface, inner.center, inner.h * .47, shaded, d)
        return
    if shape == "square":
        side = inner.h - 10
        rect = pygame.Rect(0, 0, side, side)
    else:
        rect = pygame.Rect(0, 0, min(inner.w * .7, (inner.h - 10) * 2.2), inner.h - 10)
    rect.center = inner.center
    if d == 4 and shape == "square":
        cells = [pygame.Rect(rect.x + (i % 2) * rect.w / 2, rect.y + (i // 2) * rect.h / 2, rect.w / 2, rect.h / 2) for i in range(4)]
    else:
        cells = [pygame.Rect(rect.x + i * rect.w / d, rect.y, rect.w / d + 1, rect.h) for i in range(d)]
    for i, cell in enumerate(cells):
        pygame.draw.rect(surface, GOLD if i < shaded else WHITE, cell)
        pygame.draw.rect(surface, INK, cell, 4)
    pygame.draw.rect(surface, INK, rect, 5)


def _numberline(ui, surface, inner, visual, accent):
    _, lo, hi, ticks, marked = visual[:5]
    label_ticks = visual[5] if len(visual) > 5 else True
    number_line(ui, surface, inner, lo, hi, ticks, marked, label_ticks, accent)


def _clock(ui, surface, inner, visual, accent):
    _, hour, minute = visual
    r = inner.h * .48
    c = inner.center
    pygame.draw.circle(surface, darken(accent, .2), (c[0], c[1] + 6), r + 8)
    pygame.draw.circle(surface, WHITE, c, r + 2)
    pygame.draw.circle(surface, INK, c, r + 2, 6)
    for i in range(60):
        a = math.radians(i * 6 - 90)
        inner_r = r * (.86 if i % 5 == 0 else .92)
        pygame.draw.line(surface, INK, (c[0] + math.cos(a) * inner_r, c[1] + math.sin(a) * inner_r),
                         (c[0] + math.cos(a) * r * .97, c[1] + math.sin(a) * r * .97), 3 if i % 5 == 0 else 1)
    for n in range(1, 13):
        a = math.radians(n * 30 - 90)
        ui.blit_text(surface, str(n), max(18, int(r * .2)), INK, (c[0] + math.cos(a) * r * .7, c[1] + math.sin(a) * r * .7))
    hour_angle = math.radians((hour % 12 + minute / 60) * 30 - 90)
    minute_angle = math.radians(minute * 6 - 90)
    pygame.draw.line(surface, INK, c, (c[0] + math.cos(hour_angle) * r * .45, c[1] + math.sin(hour_angle) * r * .45), 9)
    pygame.draw.line(surface, RED, c, (c[0] + math.cos(minute_angle) * r * .78, c[1] + math.sin(minute_angle) * r * .78), 6)
    pygame.draw.circle(surface, INK, c, 9)


def _ruler(ui, surface, inner, visual, accent):
    _, length, unit = visual
    span = max(int(math.ceil(length)) + 1, 6)
    left, right = inner.x + 40, inner.right - 40
    unit_px = (right - left) / span
    ruler = pygame.Rect(left - 20, inner.centery + 4, right - left + 40, 86)
    pygame.draw.rect(surface, (255, 226, 140), ruler, border_radius=10)
    pygame.draw.rect(surface, (200, 150, 60), ruler, 3, border_radius=10)
    minor = 2 if unit == "in" else 1
    for i in range(span * minor + 1):
        x = left + i * unit_px / minor
        whole = i % minor == 0
        pygame.draw.line(surface, INK, (x, ruler.y), (x, ruler.y + (30 if whole else 18)), 3 if whole else 2)
        if whole:
            ui.blit_text(surface, str(i // minor), 26, INK, (x, ruler.y + 52))
    ui.blit_text(surface, unit, 24, SOFT_INK, (ruler.right - 30, ruler.bottom - 18))
    bar = pygame.Rect(left, ruler.y - 64, length * unit_px, 44)
    pygame.draw.rect(surface, accent, bar, border_radius=20)
    pygame.draw.rect(surface, darken(accent, .35), bar, 4, border_radius=20)
    pygame.draw.circle(surface, WHITE, (bar.x + 22, bar.centery), 8)


def _lengths(ui, surface, inner, visual, accent):
    pairs = visual[1]
    longest = max(length for _, length in pairs)
    row_h = min(56, inner.h / len(pairs))
    top = inner.centery - row_h * len(pairs) / 2
    name_w = max(ui.TEXT.width(str(name), 30) for name, _ in pairs) + 30
    track = inner.w - name_w - 30
    for i, (name, length) in enumerate(pairs):
        y = top + i * row_h + row_h / 2
        ui.blit_text(surface, str(name), 30, INK, (inner.x + name_w - 14, y), anchor="midright")
        bar = pygame.Rect(inner.x + name_w, y - row_h * .32, track * length / longest, row_h * .64)
        color = SERIES[i % len(SERIES)]
        pygame.draw.rect(surface, color, bar, border_radius=int(row_h * .3))
        pygame.draw.rect(surface, darken(color, .3), bar, 3, border_radius=int(row_h * .3))


def _balance(ui, surface, inner, visual, accent):
    _, heavy, light = visual
    c = (inner.centerx, inner.y + 70)
    pygame.draw.polygon(surface, darken(accent, .3), [(c[0], c[1] + 10), (c[0] - 50, inner.bottom), (c[0] + 50, inner.bottom)])
    tilt = math.radians(10)
    arm = min(300, inner.w * .28)
    left = (c[0] - math.cos(tilt) * arm, c[1] + math.sin(tilt) * arm)
    right = (c[0] + math.cos(tilt) * arm, c[1] - math.sin(tilt) * arm)
    pygame.draw.line(surface, INK, left, right, 8)
    pygame.draw.circle(surface, INK, c, 12)
    for end, item in ((left, heavy), (right, light)):
        pan = pygame.Rect(0, 0, 170, 30)
        pan.midtop = (end[0], end[1] + 40)
        pygame.draw.line(surface, INK, end, pan.topleft, 3)
        pygame.draw.line(surface, INK, end, pan.topright, 3)
        pygame.draw.ellipse(surface, (200, 200, 215), pan)
        pygame.draw.ellipse(surface, INK, pan, 3)
        size = 90 if item in ("rock", "apple", "ball", "egg", "fish", "gear", "shell") else 64
        surface.blit(item_icon(item, size), (pan.centerx - size / 2, pan.y - size + 10))


def _shape(ui, surface, inner, visual, accent):
    draw_shape(surface, visual[1], inner.center, inner.h * .9, lighten(accent, .35))


def _solid(ui, surface, inner, visual, accent):
    labels = visual[2:]
    center = (inner.centerx - (110 if labels else 0), inner.centery)
    draw_solid(surface, visual[1], center, inner.h * .95, lighten(accent, .25))
    for i, text in enumerate(labels):
        ui.blit_text(surface, str(text), 38, INK, (center[0] + inner.h * .6, inner.centery + (i - (len(labels) - 1) / 2) * 50), anchor="midleft")


def _grid_rect(ui, surface, inner, visual, accent):
    length, width = visual[1], visual[2]
    unit = visual[3] if len(visual) > 3 else ""
    suffix = f" {unit}" if unit else ""
    cell = min((inner.w - 180) / length, (inner.h - 56) / width, 44)
    grid = pygame.Rect(0, 0, cell * length, cell * width)
    grid.center = (inner.centerx - 30, inner.centery - 18)
    for gx in range(length):
        for gy in range(width):
            rect = pygame.Rect(grid.x + gx * cell, grid.y + gy * cell, math.ceil(cell), math.ceil(cell))
            pygame.draw.rect(surface, lighten(accent, .45), rect)
            pygame.draw.rect(surface, darken(accent, .2), rect, 2)
    pygame.draw.rect(surface, INK, grid, 4)
    ui.blit_text(surface, f"{label(length)}{suffix}", 34, INK, (grid.centerx, grid.bottom + 24))
    ui.blit_text(surface, f"{label(width)}{suffix}", 34, INK, (grid.right + 14, grid.centery), anchor="midleft")


def _lshape(ui, surface, inner, visual, accent):
    w1, h1, w2, h2 = visual[1:5]
    unit = visual[5] if len(visual) > 5 else ""
    suffix = f" {unit}" if unit else ""
    total_h = h1 + h2
    cell = min((inner.w - 240) / max(w1, w2), (inner.h - 44) / total_h, 40)
    x0 = inner.centerx - max(w1, w2) * cell / 2
    y0 = inner.centery - total_h * cell / 2 - 16
    cells = [(gx, h2 + gy) for gx in range(w1) for gy in range(h1)] + [(gx, gy) for gx in range(w2) for gy in range(h2)]
    for gx, gy in cells:
        rect = pygame.Rect(x0 + gx * cell, y0 + gy * cell, math.ceil(cell), math.ceil(cell))
        pygame.draw.rect(surface, lighten(accent, .45), rect)
        pygame.draw.rect(surface, darken(accent, .2), rect, 2)
    outline = [(x0, y0), (x0 + w2 * cell, y0), (x0 + w2 * cell, y0 + h2 * cell), (x0 + w1 * cell, y0 + h2 * cell),
               (x0 + w1 * cell, y0 + total_h * cell), (x0, y0 + total_h * cell)]
    pygame.draw.polygon(surface, INK, outline, 4)
    ui.blit_text(surface, f"{label(w1)}{suffix}", 30, INK, (x0 + w1 * cell / 2, y0 + total_h * cell + 22))
    ui.blit_text(surface, f"{label(h1)}{suffix}", 30, INK,
                 (x0 + w1 * cell + 14, y0 + (h2 + h1 / 2) * cell), anchor="midleft")
    ui.blit_text(surface, f"{label(w2)}{suffix}", 30, INK, (x0 + w2 * cell + 14, y0 + 14), anchor="midleft")
    ui.blit_text(surface, f"{label(h2)}{suffix}", 30, INK, (x0 - 12, y0 + h2 * cell / 2), anchor="midright")


def _box(ui, surface, inner, visual, accent):
    _, length, width, height = visual
    cell = min(inner.w * .5 / (length + width * .5), inner.h * .65 / (height + width * .5), 44)
    depth = (width * cell * .5, -width * cell * .5)
    front = pygame.Rect(0, 0, length * cell, height * cell)
    front.center = (inner.centerx - depth[0] / 2, inner.centery - depth[1] / 2 - 8)
    top = [front.topleft, front.topright, (front.right + depth[0], front.top + depth[1]), (front.left + depth[0], front.top + depth[1])]
    side = [front.topright, front.bottomright, (front.right + depth[0], front.bottom + depth[1]), (front.right + depth[0], front.top + depth[1])]
    pygame.draw.polygon(surface, lighten(accent, .2), top)
    pygame.draw.polygon(surface, darken(accent, .15), side)
    pygame.draw.rect(surface, accent, front)
    if all(isinstance(v, int) for v in (length, width, height)):
        for gx in range(1, length):
            pygame.draw.line(surface, darken(accent, .3), (front.x + gx * cell, front.y), (front.x + gx * cell, front.bottom), 2)
        for gy in range(1, height):
            pygame.draw.line(surface, darken(accent, .3), (front.x, front.y + gy * cell), (front.right, front.y + gy * cell), 2)
    for shape in (top, side):
        pygame.draw.polygon(surface, INK, shape, 3)
    pygame.draw.rect(surface, INK, front, 3)
    ui.blit_text(surface, label(length), 34, INK, (front.centerx, front.bottom + 22))
    ui.blit_text(surface, label(height), 34, INK, (front.left - 14, front.centery), anchor="midright")
    ui.blit_text(surface, label(width), 34, INK, (front.right + depth[0] / 2 + 16, front.bottom + depth[1] / 2 + 8), anchor="midleft")


def _triangle(ui, surface, inner, visual, accent):
    _, base, height = visual
    unit = min((inner.w - 300) / float(base), (inner.h - 60) / float(height))
    bw, hh = float(base) * unit, float(height) * unit
    left = inner.centerx - bw / 2
    bottom = inner.centery + hh / 2 - 12
    apex = (left + bw * .35, bottom - hh)
    pygame.draw.polygon(surface, lighten(accent, .4), [(left, bottom), (left + bw, bottom), apex])
    pygame.draw.polygon(surface, INK, [(left, bottom), (left + bw, bottom), apex], 4)
    for y in range(int(apex[1]), int(bottom), 18):
        pygame.draw.line(surface, INK, (apex[0], y), (apex[0], min(bottom, y + 9)), 3)
    ui.blit_text(surface, f"base {label(base)}", 32, INK, (left + bw / 2, bottom + 24))
    ui.blit_text(surface, f"height {label(height)}", 32, INK, (left + bw + 20, (apex[1] + bottom) / 2), anchor="midleft")


def _right_triangle(ui, surface, inner, visual, accent):
    _, a, b, c = visual
    num = lambda v: isinstance(v, Number)
    leg_a = float(a) if num(a) else math.sqrt(max(float(c) ** 2 - float(b) ** 2, 1))
    leg_b = float(b) if num(b) else math.sqrt(max(float(c) ** 2 - float(a) ** 2, 1))
    unit = min((inner.w - 260) / leg_b, (inner.h - 50) / leg_a)
    bw, hh = leg_b * unit, leg_a * unit
    left = inner.centerx - bw / 2
    bottom = inner.centery + hh / 2 - 12
    points = [(left, bottom), (left + bw, bottom), (left, bottom - hh)]
    pygame.draw.polygon(surface, lighten(accent, .4), points)
    pygame.draw.polygon(surface, INK, points, 4)
    pygame.draw.rect(surface, INK, (left, bottom - 24, 24, 24), 3)
    colors = [RED if not num(v) else INK for v in (a, b, c)]
    ui.blit_text(surface, label(a), 36, colors[0], (left - 16, bottom - hh / 2), anchor="midright")
    ui.blit_text(surface, label(b), 36, colors[1], (left + bw / 2, bottom + 22))
    ui.blit_text(surface, label(c), 36, colors[2], (left + bw / 2 + 24, bottom - hh / 2 - 18), anchor="midleft")


def _circle(ui, surface, inner, visual, accent):
    radius = inner.h * .46
    center = inner.center
    pygame.draw.circle(surface, lighten(accent, .4), center, radius)
    pygame.draw.circle(surface, INK, center, radius, 4)
    pygame.draw.line(surface, INK, center, (center[0] + radius, center[1]), 4)
    pygame.draw.circle(surface, INK, center, 7)
    text = visual[1] if isinstance(visual[1], str) else f"r = {label(visual[1])}"
    ui.blit_text(surface, text, 34, INK, (center[0] + radius / 2, center[1] - 24))


def _angle(ui, surface, inner, visual, accent):
    _, degrees, text = visual
    vertex = (inner.centerx - min(240, inner.w * .2) + (60 if degrees > 90 else 0), inner.bottom - 26)
    length = min(inner.h - 30, 300)
    ray(surface, vertex, 0, length + (80 if degrees > 90 else 0))
    ray(surface, vertex, degrees, length)
    pygame.draw.circle(surface, INK, vertex, 7)
    if degrees == 90:
        pygame.draw.rect(surface, RED, (vertex[0], vertex[1] - 34, 34, 34), 4)
        ui.blit_text(surface, deg_text(text), 34, RED, (vertex[0] + 70, vertex[1] - 60))
    else:
        arc_label(ui, surface, vertex, 0, degrees, 60, deg_text(text), gap=44)


def _protractor(ui, surface, inner, visual, accent):
    degrees = visual[1]
    center = (inner.centerx, inner.bottom - 22)
    radius = min(inner.h - 42, inner.w // 2 - 35)
    bounds = pygame.Rect(0, 0, radius * 2, radius * 2)
    bounds.center = center
    pygame.draw.arc(surface, INK, bounds, 0, math.pi, 3)
    for tick in range(0, 181, 5):
        angle = math.radians(tick)
        direction = (math.cos(angle), -math.sin(angle))
        outer = (center[0] + direction[0] * radius, center[1] + direction[1] * radius)
        inside = (center[0] + direction[0] * (radius - (10 if tick % 10 == 0 else 6)),
                  center[1] + direction[1] * (radius - (10 if tick % 10 == 0 else 6)))
        pygame.draw.line(surface, INK, inside, outer, 2)
        if tick % 10 == 0:
            position = (center[0] + direction[0] * (radius - 25), center[1] + direction[1] * (radius - 25))
            if tick in (0, 180):
                position = (position[0], position[1] - 12)
            ui.blit_text(surface, str(tick), 16, SOFT_INK, position)
    ray(surface, center, 0, radius, color=INK, width=4, arrow=False)
    ray(surface, center, degrees, radius, color=RED, width=4, arrow=False)
    pygame.draw.circle(surface, INK, center, 5)


def _angle_pair(ui, surface, inner, visual, accent):
    _, kind, known = visual
    k = float(known)
    if kind == "supplementary":
        vertex = (inner.centerx, inner.bottom - 30)
        ray(surface, vertex, 0, 420)
        ray(surface, vertex, 180, 420)
        ray(surface, vertex, k, min(inner.h - 40, 200))
        arc_label(ui, surface, vertex, 0, k, 54, f"{label(known)}°", INK, gap=40)
        arc_label(ui, surface, vertex, k, 180, 74, "x", RED, gap=36)
    elif kind == "complementary":
        vertex = (inner.centerx - 120, inner.bottom - 20)
        ray(surface, vertex, 0, 360)
        ray(surface, vertex, 90, inner.h - 30)
        ray(surface, vertex, k, min(inner.h - 30, 260))
        pygame.draw.rect(surface, INK, (vertex[0], vertex[1] - 22, 22, 22), 3)
        arc_label(ui, surface, vertex, 0, k, 70, f"{label(known)}°", INK, gap=40)
        arc_label(ui, surface, vertex, k, 90, 110, "x", RED, gap=30)
    elif kind == "vertical":
        vertex = inner.center
        tilt = k / 2
        for deg in (tilt, tilt + 180, -tilt, 180 - tilt):
            ray(surface, vertex, deg, min(inner.h * .55, 300), arrow=True)
        arc_label(ui, surface, vertex, -tilt, tilt, 50, f"{label(known)}°", INK, gap=44)
        arc_label(ui, surface, vertex, 180 - tilt, 180 + tilt, 50, "x", RED, gap=36)
    elif kind in ("transversal", "same_side"):
        y_top, y_bottom = inner.y + 76, inner.bottom - 40
        for y in (y_top, y_bottom):
            pygame.draw.line(surface, INK, (inner.x + 60, y), (inner.right - 60, y), 5)
            for x in (inner.right - 120, inner.right - 100):
                pygame.draw.lines(surface, INK, False, [(x, y - 10), (x + 12, y), (x, y + 10)], 3)
        # transversal: known k at the top crossing (upper right), x in the corresponding spot -> x = k
        # same_side: known k at the top crossing (lower right), x at the bottom crossing (upper right) -> x = 180 - k
        theta = k if kind == "transversal" else 180 - k
        slope_deg = max(25.0, min(155.0, theta))
        dx = (y_bottom - y_top) / math.tan(math.radians(slope_deg))
        top_pt = (inner.centerx + dx / 2, y_top)
        bottom_pt = (inner.centerx - dx / 2, y_bottom)
        extend = 50
        ux, uy = (top_pt[0] - bottom_pt[0]), (top_pt[1] - bottom_pt[1])
        norm = math.hypot(ux, uy)
        ux, uy = ux / norm, uy / norm
        pygame.draw.line(surface, INK, (bottom_pt[0] - ux * extend, bottom_pt[1] - uy * extend),
                         (top_pt[0] + ux * extend, top_pt[1] + uy * extend), 5)
        if kind == "transversal":
            arc_label(ui, surface, top_pt, 0, slope_deg, 40, f"{label(known)}°", INK, size=30, gap=34)
        else:
            arc_label(ui, surface, top_pt, slope_deg - 180, 0, 40, f"{label(known)}°", INK, size=30, gap=34)
        arc_label(ui, surface, bottom_pt, 0, slope_deg, 40, "x", RED, size=40, gap=30)


def _tri_angles(ui, surface, inner, visual, accent):
    _, a, b = visual
    a_r, b_r = math.radians(float(a)), math.radians(float(b))
    base = 1.0
    # apex from the two base angles (law of sines)
    c_r = math.pi - a_r - b_r
    side_left = base * math.sin(b_r) / max(math.sin(c_r), 1e-6)
    apex = (side_left * math.cos(a_r), side_left * math.sin(a_r))
    xs = [0, base, apex[0]]
    ys = [0, 0, apex[1]]
    width, height = max(xs) - min(xs), max(ys) - min(ys)
    unit = min((inner.w - 300) / width, (inner.h - 50) / max(height, .01))
    ox = inner.centerx - (min(xs) + width / 2) * unit
    oy = inner.centery + height * unit / 2
    p = [(ox + x * unit, oy - y * unit) for x, y in zip(xs, ys)]
    pygame.draw.polygon(surface, lighten(accent, .4), p)
    pygame.draw.polygon(surface, INK, p, 4)
    arc_label(ui, surface, p[0], 0, math.degrees(a_r), 36, f"{label(a)}°", INK, size=30, gap=34)
    arc_label(ui, surface, p[1], 180 - math.degrees(b_r), 180, 36, f"{label(b)}°", INK, size=30, gap=34)
    apex_px = p[2]
    cx, cy = sum(x for x, _ in p) / 3, sum(y for _, y in p) / 3
    dist = math.hypot(cx - apex_px[0], cy - apex_px[1]) or 1
    step = min(48, dist * .7)
    ui.blit_text(surface, "x", 40, RED, (apex_px[0] + (cx - apex_px[0]) / dist * step, apex_px[1] + (cy - apex_px[1]) / dist * step))


def _bars(ui, surface, inner, visual, accent):
    labels, values = visual[1], visual[2]
    top_value = max(max(values), 1)
    step = nice_step(top_value, 5)
    axis_max = int(math.ceil(top_value / step) * step)
    plot = pygame.Rect(inner.x + 90, inner.y + 10, inner.w - 120, inner.h - 56)
    for v in range(0, axis_max + 1, step):
        y = plot.bottom - v / axis_max * plot.h
        pygame.draw.line(surface, lighten(accent, .5), (plot.x, y), (plot.right, y), 2)
        ui.blit_text(surface, str(v), 24, SOFT_INK, (plot.x - 12, y), anchor="midright")
    slot = plot.w / len(values)
    for i, (name, value) in enumerate(zip(labels, values)):
        bar_h = value / axis_max * plot.h
        bar = pygame.Rect(plot.x + i * slot + slot * .2, plot.bottom - bar_h, slot * .6, bar_h)
        color = SERIES[i % len(SERIES)]
        pygame.draw.rect(surface, color, bar, border_top_left_radius=10, border_top_right_radius=10)
        pygame.draw.rect(surface, darken(color, .3), bar, 3, border_top_left_radius=10, border_top_right_radius=10)
        ui.blit_text(surface, str(name), 26, INK, (bar.centerx, plot.bottom + 22))
    pygame.draw.line(surface, INK, plot.bottomleft, plot.bottomright, 4)
    pygame.draw.line(surface, INK, plot.bottomleft, plot.topleft, 4)


def _pictograph(ui, surface, inner, visual, accent):
    labels, values, item = visual[1], visual[2], visual[3]
    per_icon = visual[4] if len(visual) > 4 else 1
    rows = len(labels)
    key_h = 34 if per_icon != 1 else 0
    row_h = (inner.h - key_h) / rows
    name_w = max(ui.TEXT.width(str(name), 28) for name in labels) + 30
    icon = int(min(row_h - 8, 54, (inner.w - name_w - 20) / max(max(values), 1) - 6))
    for i, (name, value) in enumerate(zip(labels, values)):
        y = inner.y + i * row_h
        if i % 2 == 0:
            pygame.draw.rect(surface, lighten(accent, .65), (inner.x, y, inner.w, row_h), border_radius=10)
        ui.blit_text(surface, str(name), 28, INK, (inner.x + name_w - 14, y + row_h / 2), anchor="midright")
        for k in range(int(value)):
            surface.blit(item_icon(item, icon), (inner.x + name_w + k * (icon + 6), y + (row_h - icon) / 2))
    if key_h:
        key_y = inner.bottom - key_h / 2
        surface.blit(item_icon(item, 30), (inner.right - 270, key_y - 15))
        ui.blit_text(surface, f"= {per_icon}", 28, INK, (inner.right - 232, key_y), anchor="midleft")


def _dotplot(ui, surface, inner, visual, accent):
    _, lo, hi, step, values = visual
    lo, hi, step = Fraction(lo), Fraction(hi), Fraction(step)
    ticks = int((hi - lo) / step)
    line_rect = pygame.Rect(inner.x, inner.bottom - 112, inner.w, 90)
    to_x, y = number_line(ui, surface, line_rect, lo, hi, ticks, None, True, accent, font=28)
    counts = {}
    for v in values:
        counts[Fraction(v)] = counts.get(Fraction(v), 0) + 1
    tallest = max(counts.values()) if counts else 1
    gap = min(30, (y - inner.y - 20) / tallest)
    for value, count in counts.items():
        x = to_x(value)
        for k in range(count):
            cy = y - 30 - k * gap
            ui.blit_text(surface, "X", int(min(32, gap + 4)), darken(accent, .35), (x, cy))


def _histogram(ui, surface, inner, visual, accent):
    _, start, width, counts = visual
    axis_max = max(5, max(counts))
    plot = pygame.Rect(inner.x + 65, inner.y + 18, inner.w - 100, inner.h - 70)
    for value in range(axis_max + 1):
        y = plot.bottom - value * plot.h / axis_max
        pygame.draw.line(surface, lighten(accent, .5), (plot.left, y), (plot.right, y), 1)
        ui.blit_text(surface, str(value), 22, SOFT_INK, (plot.left - 10, y), anchor="midright")
    slot = plot.w / len(counts)
    for index, count in enumerate(counts):
        x1 = round(plot.left + index * slot)
        x2 = round(plot.left + (index + 1) * slot)
        height = round(count * plot.h / axis_max)
        if height:
            bar = pygame.Rect(x1, plot.bottom - height, x2 - x1, height)
            pygame.draw.rect(surface, lighten(accent, .2), bar)
            pygame.draw.rect(surface, INK, bar, 2)
    for index in range(len(counts) + 1):
        x = plot.left + index * slot
        pygame.draw.line(surface, INK, (x, plot.bottom), (x, plot.bottom + 5), 2)
        ui.blit_text(surface, str(start + index * width), 22, INK, (x, plot.bottom + 20))
    pygame.draw.line(surface, INK, plot.bottomleft, plot.bottomright, 3)
    pygame.draw.line(surface, INK, plot.bottomleft, plot.topleft, 3)
    ui.blit_text(surface, "Count", 20, INK, (plot.left - 5, plot.top - 10), anchor="midright")


def _boxplot(ui, surface, inner, visual, accent):
    _, minimum, q1, median, q3, maximum = visual
    lo, hi = minimum - 1, maximum + 1
    line_rect = pygame.Rect(inner.x, inner.bottom - 112, inner.w, 90)
    to_x, y = number_line(ui, surface, line_rect, lo, hi, hi - lo, None, True, accent, font=24)
    box_y = y - 58
    pygame.draw.line(surface, INK, (to_x(minimum), box_y), (to_x(maximum), box_y), 3)
    for value in (minimum, maximum):
        pygame.draw.line(surface, INK, (to_x(value), box_y - 15), (to_x(value), box_y + 15), 3)
    box = pygame.Rect(to_x(q1), box_y - 22, to_x(q3) - to_x(q1), 44)
    pygame.draw.rect(surface, lighten(accent, .35), box)
    pygame.draw.rect(surface, INK, box, 3)
    pygame.draw.line(surface, INK, (to_x(median), box.top), (to_x(median), box.bottom), 4)


def _triangular_prism_net(ui, surface, inner, visual, accent):
    _, a, b, c, length = visual
    scale = min((inner.w - 30) / (a + b + c), (inner.h - 20) / (2 * a + length))
    left = inner.centerx - (a + b + c) * scale / 2
    top = inner.centery - length * scale / 2
    for offset, side in ((0, a), (a, b), (a + b, c)):
        rect = pygame.Rect(left + offset * scale, top, side * scale, length * scale)
        pygame.draw.rect(surface, lighten(accent, .35), rect)
        pygame.draw.rect(surface, INK, rect, 2)
        ui.blit_text(surface, str(side * length), 20, INK, rect.center)
    x1, x2 = left + a * scale, left + (a + b) * scale
    for edge_y, direction in ((top, -1), (top + length * scale, 1)):
        points = ((x1, edge_y), (x2, edge_y), (x1, edge_y + direction * a * scale))
        pygame.draw.polygon(surface, lighten(accent, .55), points)
        pygame.draw.polygon(surface, INK, points, 2)
        ui.blit_text(surface, str(a * b // 2), 20, INK,
                     ((2 * x1 + x2) / 3, edge_y + direction * a * scale / 3))


def _table(ui, surface, inner, visual, accent):
    rows = visual[1]
    cols = max(len(row) for row in rows)
    head_w = max(ui.TEXT.width(str(row[0]), 30) for row in rows) + 40
    cell_w = min(130, (inner.w - head_w) / max(cols - 1, 1))
    row_h = min(60, inner.h / len(rows))
    total_w = head_w + cell_w * (cols - 1)
    x0 = inner.centerx - total_w / 2
    y0 = inner.centery - row_h * len(rows) / 2
    for r, row in enumerate(rows):
        y = y0 + r * row_h
        for c in range(cols):
            x = x0 if c == 0 else x0 + head_w + (c - 1) * cell_w
            w = head_w if c == 0 else cell_w
            rect = pygame.Rect(x, y, w, row_h)
            fill = lighten(accent, .45) if c == 0 else WHITE
            pygame.draw.rect(surface, fill, rect)
            pygame.draw.rect(surface, darken(accent, .25), rect, 3)
            if c < len(row):
                text = str(row[c])
                ui.blit_text(surface, text, 30 if ui.TEXT.width(text, 30) < w - 10 else 22,
                             RED if text == "?" else INK, rect.center)


def _coord(ui, surface, inner, visual, accent):
    points = visual[1]
    polygons = visual[2] if len(visual) > 2 else ()
    quadrants = visual[3] if len(visual) > 3 else 1
    coords = [(x, y) for _, x, y in points] + [pt for poly in polygons for pt in poly]
    extent = max([abs(v) for pt in coords for v in pt] + [4]) + 1
    if quadrants == 4:
        rng = (-extent, extent)
        to_px, unit = axes_grid(ui, surface, inner, rng, rng, accent, label_every=2 if extent > 6 else 1)
    else:
        to_px, unit = axes_grid(ui, surface, inner, (0, extent), (0, extent), accent, label_every=2 if extent > 8 else 1)
    for i, poly in enumerate(polygons):
        pts = [to_px(x, y) for x, y in poly]
        color = SERIES[i % len(SERIES)]
        fill = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        pygame.draw.polygon(fill, (*color, 110), pts)
        surface.blit(fill, (0, 0))
        pygame.draw.polygon(surface, darken(color, .25), pts, 4)
    for name, x, y in points:
        px, py = to_px(x, y)
        pygame.draw.circle(surface, RED, (px, py), 10)
        pygame.draw.circle(surface, WHITE, (px, py), 10, 3)
        if name:
            ui.blit_text(surface, str(name), 28, RED, (px + 12, py - 16), anchor="midleft")


def _line(ui, surface, inner, visual, accent):
    _, x1, y1, x2, y2 = visual
    lo_x, hi_x = min(x1, x2, 0) - 1, max(x1, x2, 0) + 1
    lo_y, hi_y = min(y1, y2, 0) - 1, max(y1, y2, 0) + 1
    to_px, unit = axes_grid(ui, surface, inner, (lo_x, hi_x), (lo_y, hi_y), accent,
                            label_every=2 if max(hi_x - lo_x, hi_y - lo_y) > 12 else 1)
    pygame.draw.line(surface, darken(accent, .2), to_px(x1, y1), to_px(x2, y2), 6)
    for px, py in ((x1, y1), (x2, y2)):
        pygame.draw.circle(surface, RED, to_px(px, py), 11)
        pygame.draw.circle(surface, WHITE, to_px(px, py), 11, 3)


def _scatter(ui, surface, inner, visual, accent):
    points, trend = visual[1], visual[2] if len(visual) > 2 else None
    to_px, unit = axes_grid(ui, surface, inner, (0, 10), (0, 10), accent, label_every=2, square=False)
    if trend:
        m, b = trend
        xs = [x / 10 for x in range(0, 101)]
        segment = [to_px(x, m * x + b) for x in xs if 0 <= m * x + b <= 10]
        if len(segment) > 1:
            pygame.draw.line(surface, darken(accent, .3), segment[0], segment[-1], 5)
    for x, y in points:
        pygame.draw.circle(surface, RED, to_px(x, y), 9)
        pygame.draw.circle(surface, WHITE, to_px(x, y), 9, 2)


def _gems(ui, surface, inner, visual, accent):
    _, red, blue, green = visual
    gems = [NAMED_COLORS["red"]] * red + [NAMED_COLORS["blue"]] * blue + [NAMED_COLORS["green"]] * green
    if not gems:
        return
    size = min(64, (inner.w - 10) / len(gems) - 10)
    x = inner.centerx - len(gems) * (size + 10) / 2
    for color in gems:
        cx, cy = x + size / 2, inner.centery
        shape = [(cx, cy - size * .6), (cx + size * .45, cy - size * .1), (cx, cy + size * .6), (cx - size * .45, cy - size * .1)]
        pygame.draw.polygon(surface, color, shape)
        pygame.draw.polygon(surface, darken(color, .35), shape, 3)
        pygame.draw.circle(surface, WHITE, (cx - size * .12, cy - size * .18), max(2, size * .08))
        x += size + 10


def _spinner(ui, surface, inner, visual, accent):
    colors = visual[1]
    c, r = inner.center, inner.h * .47
    n = len(colors)
    for i, name in enumerate(colors):
        a0, a1 = -math.pi / 2 + i * math.tau / n, -math.pi / 2 + (i + 1) * math.tau / n
        points = [c] + [(c[0] + math.cos(a0 + (a1 - a0) * k / 24) * r, c[1] + math.sin(a0 + (a1 - a0) * k / 24) * r) for k in range(25)]
        pygame.draw.polygon(surface, NAMED_COLORS.get(name, (200, 200, 200)), points)
        pygame.draw.line(surface, WHITE, c, (c[0] + math.cos(a0) * r, c[1] + math.sin(a0) * r), 4)
    pygame.draw.circle(surface, INK, c, r, 5)
    tip = (c[0] + math.cos(math.radians(-60)) * r * .75, c[1] + math.sin(math.radians(-60)) * r * .75)
    pygame.draw.line(surface, INK, c, tip, 8)
    pygame.draw.circle(surface, INK, c, 12)


_HANDLERS = {
    "count": _count, "add": _add, "take": _take, "compare": _compare, "tenframe": _tenframe, "blocks": _blocks,
    "coins": _coins, "array": _array, "cube_layers": _cube_layers, "fraction": _fraction, "pie": _pie, "parts": _parts, "numberline": _numberline,
    "clock": _clock, "ruler": _ruler, "lengths": _lengths, "balance": _balance, "shape": _shape, "solid": _solid,
    "rect": _grid_rect, "lshape": _lshape, "box": _box, "triangle": _triangle, "right_triangle": _right_triangle,
    "circle": _circle, "angle": _angle, "protractor": _protractor, "angle_pair": _angle_pair, "tri_angles": _tri_angles, "bars": _bars,
    "pictograph": _pictograph, "dotplot": _dotplot, "histogram": _histogram, "boxplot": _boxplot,
    "triangular_prism_net": _triangular_prism_net,
    "table": _table, "coord": _coord, "line": _line,
    "scatter": _scatter, "gems": _gems, "spinner": _spinner,
}
VISUAL_KINDS = frozenset(_HANDLERS)
