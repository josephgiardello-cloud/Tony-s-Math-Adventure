"""Display-independent mathematics for reusable learning tools."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

PLACE_NAMES = {100: "hundred", 10: "ten", 1: "one"}


class ManipulationError(ValueError):
    """An unavailable mathematical action, with a learner-facing explanation."""


@dataclass(frozen=True)
class ArithmeticSpec:
    start: int
    change: int
    subtract: bool = False
    missing_change: bool = False

    def __post_init__(self) -> None:
        if any(type(n) is not int or n < 0 for n in (self.start, self.change)):
            raise ValueError("arithmetic operands must be nonnegative integers")
        if type(self.subtract) is not bool or type(self.missing_change) is not bool:
            raise ValueError("arithmetic operation flags must be booleans")
        if self.subtract and self.change > self.start:
            raise ValueError("these arithmetic problems require nonnegative results")

    @property
    def result(self) -> int:
        return self.start - self.change if self.subtract else self.start + self.change

    @property
    def fact_key(self) -> tuple[bool, int, int]:
        a, b = self.start, self.change
        return (True, a, b) if self.subtract else (False, min(a, b), max(a, b))


@dataclass(frozen=True)
class BaseTenSpec:
    hundreds: int = 0
    tens: int = 0
    ones: int = 0
    maximum: int = 999

    def __post_init__(self) -> None:
        if type(self.maximum) is not int or not 1 <= self.maximum <= 999:
            raise ValueError("base-ten mats support a maximum from 1 to 999")
        for count in (self.hundreds, self.tens, self.ones):
            if type(count) is not int or count < 0:
                raise ValueError("block counts must be nonnegative integers")
        if 100 * self.hundreds + 10 * self.tens + self.ones > self.maximum:
            raise ValueError("starting blocks exceed this mat's maximum")


class BaseTenBoard:
    def __init__(self, spec: BaseTenSpec):
        self.spec = spec
        self._counts = {100: spec.hundreds, 10: spec.tens, 1: spec.ones}

    @property
    def units(self) -> tuple[int, ...]:
        return tuple(unit for unit in PLACE_NAMES if unit <= self.spec.maximum)

    @property
    def total(self) -> int:
        return sum(unit * count for unit, count in self._counts.items())

    def count(self, unit: int) -> int:
        self._check_unit(unit)
        return self._counts[unit]

    def _check_unit(self, unit: int) -> None:
        if type(unit) is not int or unit not in self.units:
            raise ManipulationError("That place is not used on this mat.")

    def add(self, unit: int) -> None:
        self._check_unit(unit)
        if self.total + unit > self.spec.maximum:
            raise ManipulationError(f"This mat builds numbers up to {self.spec.maximum}. Remove a block first.")
        self._counts[unit] += 1

    def remove(self, unit: int) -> None:
        self._check_unit(unit)
        if not self._counts[unit]:
            raise ManipulationError(f"There is no {PLACE_NAMES[unit]} to remove.")
        self._counts[unit] -= 1

    def group(self, unit: int) -> None:
        self._check_unit(unit)
        if unit * 10 not in self.units:
            raise ManipulationError("This is the largest place on this mat. Try splitting a block instead.")
        if self._counts[unit] < 10:
            raise ManipulationError(f"You need 10 {PLACE_NAMES[unit]}s to make a {PLACE_NAMES[unit * 10]}.")
        self._counts[unit] -= 10
        self._counts[unit * 10] += 1

    def split(self, unit: int) -> None:
        self._check_unit(unit)
        if unit == 1:
            raise ManipulationError("A one is the smallest block. Group 10 ones to make a ten.")
        if not self._counts[unit]:
            raise ManipulationError(f"Add a {PLACE_NAMES[unit]} before splitting it.")
        self._counts[unit] -= 1
        self._counts[unit // 10] += 10

    def clear(self) -> None:
        self._counts = {unit: 0 for unit in PLACE_NAMES}

    def reset(self) -> None:
        self._counts = {100: self.spec.hundreds, 10: self.spec.tens, 1: self.spec.ones}


@dataclass(frozen=True)
class FractionStrip:
    numerator: int
    denominator: int

    def __post_init__(self) -> None:
        if type(self.denominator) is not int or not 1 <= self.denominator <= 32:
            raise ValueError("fraction strips need between 1 and 32 equal parts")
        if type(self.numerator) is not int or not 0 <= self.numerator <= self.denominator:
            raise ValueError("fraction strips represent amounts from 0 to 1 whole")

    @property
    def value(self) -> Fraction:
        return Fraction(self.numerator, self.denominator)

    @property
    def label(self) -> str:
        return f"{self.numerator}/{self.denominator}"


@dataclass(frozen=True)
class FractionStripSpec:
    left: FractionStrip
    right: FractionStrip
    denominators: tuple[int, ...]

    def __post_init__(self) -> None:
        if (type(self.denominators) is not tuple or not self.denominators
                or any(type(d) is not int or not 1 <= d <= 32 for d in self.denominators)):
            raise ValueError("allowed partitions must be a nonempty tuple of integers from 1 to 32")
        if tuple(sorted(set(self.denominators))) != self.denominators:
            raise ValueError("allowed partitions must be unique and increasing")
        if type(self.left) is not FractionStrip or type(self.right) is not FractionStrip:
            raise ValueError("both starting rows must be fraction strips")
        if any(strip.denominator not in self.denominators for strip in (self.left, self.right)):
            raise ValueError("starting partitions must be allowed on this mat")


class FractionStripBoard:
    def __init__(self, spec: FractionStripSpec):
        self.spec = spec
        self._rows = [spec.left, spec.right]

    @staticmethod
    def _check_row(row: int) -> None:
        if type(row) is not int or row not in (0, 1):
            raise ManipulationError("Choose strip A or strip B.")

    def strip(self, row: int) -> FractionStrip:
        self._check_row(row)
        return self._rows[row]

    def set_numerator(self, row: int, numerator: int) -> None:
        strip = self.strip(row)
        if type(numerator) is not int or not 0 <= numerator <= strip.denominator:
            raise ManipulationError("Build from zero up to one whole. Each piece must be a full equal part.")
        self._rows[row] = FractionStrip(numerator, strip.denominator)

    def repartition(self, row: int, denominator: int) -> None:
        strip = self.strip(row)
        if type(denominator) is not int or denominator not in self.spec.denominators:
            raise ManipulationError("That number of equal parts is not available on this mat.")
        numerator = strip.value * denominator
        if numerator.denominator != 1:
            raise ManipulationError(
                f"{strip.label} cannot use {denominator} equal parts exactly. "
                "Choose another partition, or clear this row to build a different amount.")
        self._rows[row] = FractionStrip(numerator.numerator, denominator)

    def clear(self, row: int) -> None:
        self.set_numerator(row, 0)

    def reset(self) -> None:
        self._rows = [self.spec.left, self.spec.right]

    @property
    def relation(self) -> str:
        left, right = (strip.value for strip in self._rows)
        return "<" if left < right else ">" if left > right else "="

    def check_match(self) -> None:
        if self.relation != "=":
            raise ManipulationError("Not the same length yet. Build equal amounts on the same-sized whole.")
        if self._rows[0].denominator == self._rows[1].denominator:
            raise ManipulationError("The lengths match! Now choose different partitions to show equivalent fractions.")
