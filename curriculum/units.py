"""Exact unit definitions. Identifiers are stable in mathematical certificates."""
from dataclasses import dataclass
from fractions import Fraction
from types import MappingProxyType


@dataclass(frozen=True)
class Unit:
    symbol: str
    family: str
    base_units: Fraction


UNITS = MappingProxyType({
    1: Unit("mm", "metric_length", Fraction(1)),
    2: Unit("cm", "metric_length", Fraction(10)),
    3: Unit("m", "metric_length", Fraction(1000)),
    4: Unit("km", "metric_length", Fraction(1000000)),
    5: Unit("in", "customary_length", Fraction(1)),
    6: Unit("ft", "customary_length", Fraction(12)),
    7: Unit("yd", "customary_length", Fraction(36)),
    8: Unit("mi", "customary_length", Fraction(63360)),
    9: Unit("g", "metric_mass", Fraction(1)),
    10: Unit("kg", "metric_mass", Fraction(1000)),
    11: Unit("oz", "customary_mass", Fraction(1)),
    12: Unit("lb", "customary_mass", Fraction(16)),
    13: Unit("mL", "metric_capacity", Fraction(1)),
    14: Unit("L", "metric_capacity", Fraction(1000)),
    15: Unit("s", "time", Fraction(1)),
    16: Unit("min", "time", Fraction(60)),
    17: Unit("h", "time", Fraction(3600)),
    18: Unit("day", "time", Fraction(86400)),
})
