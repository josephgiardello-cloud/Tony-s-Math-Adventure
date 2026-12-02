"""Display-independent models and exact coordinate transforms for math visuals."""
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from math import cos, floor, pi, sin
from typing import MutableMapping

from manipulatives import BaseTenBoard, FractionStrip, FractionStripBoard

Coordinate = int | float | Fraction
Cell = tuple[int, int]


def clock_point(position: float, radius: float, center: tuple[float, float]) -> tuple[float, float]:
    angle = position * pi / 6 - pi / 2
    return center[0] + cos(angle) * radius, center[1] + sin(angle) * radius


def clock_hands(hour: int, minute: int, radius: float, center: tuple[float, float]) -> tuple[tuple[float, float], tuple[float, float]]:
    return (clock_point(hour % 12 + minute / 60, radius * .48, center),
            clock_point(minute / 5, radius * .78, center))


def number_axis_labels(minimum: int, maximum: int) -> tuple[int, ...]:
    span = maximum - minimum
    step = next(size for size in (1, 2, 5, 10, 20, 50, 100, 200) if span <= size * 12)
    interior = (value for value in range(minimum + 1, maximum)
                if value % step == 0 and 2 * (value - minimum) >= step
                and 2 * (maximum - value) >= step)
    return (minimum, *interior, maximum)


def _new_cells() -> MutableMapping[Cell, int]:
    return {}


def _fraction(value: Coordinate) -> Fraction:
    if isinstance(value, Fraction):
        return value
    if type(value) is int:
        return Fraction(value)
    if type(value) is float:
        return Fraction(str(value))
    raise TypeError("coordinates must be integers, floats, or fractions")


def _positive_integer(value: int, name: str) -> None:
    if type(value) is not int or value <= 0:
        raise ValueError(f"{name} must be a positive integer")


@dataclass(frozen=True)
class RepresentationCapabilities:
    """Operations and value guarantees offered by a visual representation."""

    exact_values: bool
    editable: bool
    partitionable: bool
    coordinate_input: bool


BASE_TEN_CAPABILITIES = RepresentationCapabilities(True, True, False, False)
FRACTION_STRIP_CAPABILITIES = RepresentationCapabilities(True, True, True, False)
NUMBER_AXIS_CAPABILITIES = RepresentationCapabilities(True, True, True, True)
CARTESIAN_CAPABILITIES = RepresentationCapabilities(True, True, False, True)
GRID_CAPABILITIES = RepresentationCapabilities(True, True, False, True)


@dataclass(frozen=True)
class PixelRect:
    """Integer pixel bounds without a dependency on a rendering library."""

    x: int
    y: int
    width: int
    height: int

    def __post_init__(self) -> None:
        if any(type(value) is not int for value in (self.x, self.y, self.width, self.height)):
            raise ValueError("pixel rectangle coordinates and dimensions must be integers")
        if self.width < 0 or self.height < 0:
            raise ValueError("pixel rectangle dimensions cannot be negative")

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height

    @property
    def center(self) -> tuple[int, int]:
        return self.x + self.width // 2, self.y + self.height // 2

    def contains(self, point: tuple[Coordinate, Coordinate]) -> bool:
        x, y = map(_fraction, point)
        return self.x <= x < self.right and self.y <= y < self.bottom

    def inflate(self, horizontal: int, vertical: int) -> PixelRect:
        return PixelRect(self.x - horizontal // 2, self.y - vertical // 2,
                         self.width + horizontal, self.height + vertical)


@dataclass(frozen=True)
class AxisTransform:
    """An affine mapping between an exact value interval and a pixel interval."""

    value_start: Fraction
    value_end: Fraction
    pixel_start: Fraction
    pixel_end: Fraction

    def __post_init__(self) -> None:
        if self.value_start == self.value_end or self.pixel_start == self.pixel_end:
            raise ValueError("axis intervals must have nonzero length")

    @classmethod
    def from_values(
        cls,
        value_start: Coordinate,
        value_end: Coordinate,
        pixel_start: Coordinate,
        pixel_end: Coordinate,
    ) -> AxisTransform:
        return cls(*map(_fraction, (value_start, value_end, pixel_start, pixel_end)))

    def to_pixel(self, value: Coordinate) -> Fraction:
        value = _fraction(value)
        return self.pixel_start + ((value - self.value_start) /
                                   (self.value_end - self.value_start) *
                                   (self.pixel_end - self.pixel_start))

    def to_value(self, pixel: Coordinate) -> Fraction:
        pixel = _fraction(pixel)
        return self.value_start + ((pixel - self.pixel_start) /
                                   (self.pixel_end - self.pixel_start) *
                                   (self.value_end - self.value_start))

    def nearest_index(self, pixel: Coordinate, divisions: int, ties_up: bool = False) -> int:
        """Return the nearest division, using half-even or half-up for exact ties."""
        _positive_integer(divisions, "divisions")
        position = (self.to_value(pixel) - self.value_start) * divisions / (
            self.value_end - self.value_start)
        return floor(position + Fraction(1, 2)) if ties_up else round(position)


@dataclass(frozen=True)
class NumberAxis:
    """An exact number axis and the transform that places it on screen."""

    minimum: Fraction
    maximum: Fraction
    step: Fraction
    transform: AxisTransform

    def __post_init__(self) -> None:
        if self.minimum >= self.maximum or self.step <= 0:
            raise ValueError("number axis needs an increasing range and positive step")
        divisions = (self.maximum - self.minimum) / self.step
        if divisions.denominator != 1:
            raise ValueError("axis step must divide its range exactly")
        if (self.transform.value_start, self.transform.value_end) != (self.minimum, self.maximum):
            raise ValueError("axis transform must use the axis value range")

    @classmethod
    def horizontal(
        cls,
        minimum: Coordinate,
        maximum: Coordinate,
        step: Coordinate,
        pixel_start: Coordinate,
        pixel_end: Coordinate,
    ) -> NumberAxis:
        low, high, increment = map(_fraction, (minimum, maximum, step))
        divisions = (high - low) / increment
        if divisions.denominator != 1:
            raise ValueError("axis step must divide its range exactly")
        return cls(low, high, increment,
                   AxisTransform(low, high, _fraction(pixel_start), _fraction(pixel_end)))

    @property
    def divisions(self) -> int:
        return int((self.maximum - self.minimum) / self.step)

    def value_at(self, pixel: Coordinate) -> Fraction:
        index = max(0, min(self.divisions, self.transform.nearest_index(pixel, self.divisions)))
        return self.minimum + index * self.step

    def pixel_at(self, value: Coordinate) -> int:
        return round(self.transform.to_pixel(value))


@dataclass(frozen=True)
class CartesianGraph:
    """An exact Cartesian coordinate system fitted uniformly inside a pixel area."""

    bounds: tuple[int, int, int, int]
    area: PixelRect
    scale: Fraction = field(init=False)
    plot: PixelRect = field(init=False)

    def __post_init__(self) -> None:
        if len(self.bounds) != 4 or any(type(value) is not int for value in self.bounds):
            raise ValueError("graph bounds must be four integers")
        x_min, x_max, y_min, y_max = self.bounds
        if x_min >= x_max or y_min >= y_max:
            raise ValueError("graph bounds must increase on both axes")
        if self.area.width <= 0 or self.area.height <= 0:
            raise ValueError("graph area must have positive dimensions")
        scale = min(Fraction(self.area.width, x_max - x_min),
                    Fraction(self.area.height, y_max - y_min))
        width, height = round((x_max - x_min) * scale), round((y_max - y_min) * scale)
        center_x, center_y = self.area.center
        object.__setattr__(self, "scale", scale)
        object.__setattr__(self, "plot", PixelRect(center_x - width // 2, center_y - height // 2,
                                                    width, height))

    def to_screen(self, point: tuple[Coordinate, Coordinate]) -> tuple[int, int]:
        x, y = map(_fraction, point)
        x_min, _, y_min, _ = self.bounds
        return (round(Fraction(self.plot.x) + (x - x_min) * self.scale),
                round(Fraction(self.plot.bottom) - (y - y_min) * self.scale))

    def to_math(self, point: tuple[Coordinate, Coordinate]) -> tuple[int, int]:
        x_min, x_max, y_min, y_max = self.bounds
        pixel_x, pixel_y = map(_fraction, point)
        x = round(Fraction(x_min) + (pixel_x - self.plot.x) / self.scale)
        y = round(Fraction(y_min) + (self.plot.bottom - pixel_y) / self.scale)
        return max(x_min, min(x_max, x)), max(y_min, min(y_max, y))


@dataclass(frozen=True)
class GridTransform:
    """Map integer grid cells to screen bounds and back."""

    origin_x: Fraction
    origin_y: Fraction
    columns: int
    rows: int
    cell_width: Fraction
    cell_height: Fraction

    def __post_init__(self) -> None:
        _positive_integer(self.columns, "columns")
        _positive_integer(self.rows, "rows")
        if self.cell_width <= 0 or self.cell_height <= 0:
            raise ValueError("grid cell dimensions must be positive")

    @classmethod
    def from_cell_size(
        cls,
        origin: tuple[Coordinate, Coordinate],
        columns: int,
        rows: int,
        cell_width: Coordinate,
        cell_height: Coordinate,
    ) -> GridTransform:
        return cls(_fraction(origin[0]), _fraction(origin[1]), columns, rows,
                   _fraction(cell_width), _fraction(cell_height))

    @classmethod
    def fit(cls, area: PixelRect, columns: int, rows: int) -> GridTransform:
        _positive_integer(columns, "columns")
        _positive_integer(rows, "rows")
        cell = int(min(Fraction(area.width, columns), Fraction(area.height, rows)))
        if cell <= 0:
            raise ValueError("grid cells must occupy at least one pixel")
        width, height = cell * columns, cell * rows
        center_x, center_y = area.center
        return cls.from_cell_size((center_x - width // 2, center_y - height // 2),
                                  columns, rows, cell, cell)

    @property
    def bounds(self) -> PixelRect:
        width = round(self.cell_width * self.columns)
        height = round(self.cell_height * self.rows)
        return PixelRect(round(self.origin_x), round(self.origin_y), width, height)

    def contains_cell(self, cell: Cell) -> bool:
        x, y = cell
        return type(x) is int and type(y) is int and 0 <= x < self.columns and 0 <= y < self.rows

    def cell_at(self, point: tuple[Coordinate, Coordinate]) -> Cell | None:
        x, y = map(_fraction, point)
        column = floor((x - self.origin_x) / self.cell_width)
        row = floor((y - self.origin_y) / self.cell_height)
        cell = (column, row)
        return cell if self.contains_cell(cell) else None

    def cell_rect(self, cell: Cell, inset: int = 0) -> PixelRect:
        if not self.contains_cell(cell):
            raise ValueError("cell is outside the grid")
        if type(inset) is not int or inset < 0:
            raise ValueError("cell inset must be a nonnegative integer")
        column, row = cell
        x = round(self.origin_x + column * self.cell_width) + inset
        y = round(self.origin_y + row * self.cell_height) + inset
        width = round(self.cell_width) - inset * 2
        height = round(self.cell_height) - inset * 2
        if width < 0 or height < 0:
            raise ValueError("cell inset is larger than a grid cell")
        return PixelRect(x, y, width, height)


@dataclass(frozen=True)
class BaseTenRepresentation:
    """Read-only visual adapter over the existing base-ten board model."""

    board: BaseTenBoard
    capabilities: RepresentationCapabilities = field(default=BASE_TEN_CAPABILITIES, init=False)

    @property
    def units(self) -> tuple[int, ...]:
        return self.board.units

    @property
    def total(self) -> int:
        return self.board.total

    @property
    def maximum(self) -> int:
        return self.board.spec.maximum

    def count(self, unit: int) -> int:
        return self.board.count(unit)

    def block_value(self, unit: int) -> int:
        if type(unit) is not int or unit not in self.units:
            raise ValueError("place is not used by this base-ten mat")
        return unit


@dataclass(frozen=True)
class FractionStripRepresentation:
    """Exact-value adapter over the existing fraction-strip board model."""

    board: FractionStripBoard
    capabilities: RepresentationCapabilities = field(default=FRACTION_STRIP_CAPABILITIES, init=False)

    @property
    def strips(self) -> tuple[FractionStrip, FractionStrip]:
        return self.board.strip(0), self.board.strip(1)

    def strip(self, row: int) -> FractionStrip:
        return self.board.strip(row)

    def partition_index(self, row: int, pixel: Coordinate, pixel_start: Coordinate,
                        pixel_end: Coordinate) -> int:
        strip = self.strip(row)
        transform = AxisTransform.from_values(0, 1, pixel_start, pixel_end)
        return max(0, min(strip.denominator,
                          transform.nearest_index(pixel, strip.denominator, ties_up=True)))

    def partition_pixel(self, row: int, numerator: int, pixel_start: Coordinate,
                        pixel_end: Coordinate) -> int:
        strip = self.strip(row)
        if type(numerator) is not int or not 0 <= numerator <= strip.denominator:
            raise ValueError("partition index is outside the strip")
        transform = AxisTransform.from_values(0, 1, pixel_start, pixel_end)
        return round(transform.to_pixel(Fraction(numerator, strip.denominator)))


@dataclass
class GridConstruction:
    """A model adapter for rectangular cell constructions and their screen layout."""

    columns: int
    rows: int
    cells: MutableMapping[Cell, int] = field(default_factory=_new_cells)
    capabilities: RepresentationCapabilities = field(default=GRID_CAPABILITIES, init=False)

    def __post_init__(self) -> None:
        _positive_integer(self.columns, "columns")
        _positive_integer(self.rows, "rows")

    def contains(self, cell: Cell) -> bool:
        x, y = cell
        return type(x) is int and type(y) is int and 0 <= x < self.columns and 0 <= y < self.rows

    def color_at(self, cell: Cell) -> int:
        if not self.contains(cell):
            raise ValueError("cell is outside the construction")
        return self.cells.get(cell, 0)

    def place(self, cell: Cell, color: int) -> None:
        if not self.contains(cell):
            raise ValueError("cell is outside the construction")
        if type(color) is not int or color <= 0:
            raise ValueError("placed cell colors must be positive integers")
        self.cells[cell] = color

    def clear(self, cell: Cell) -> None:
        if not self.contains(cell):
            raise ValueError("cell is outside the construction")
        self.cells.pop(cell, None)

    def transform(self, area: PixelRect) -> GridTransform:
        return GridTransform.fit(area, self.columns, self.rows)
