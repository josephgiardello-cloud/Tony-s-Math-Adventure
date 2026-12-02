"""Explicit, bounded fresh-assessment families; never rewrite arbitrary prose."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
import hashlib
import random

from .course import CourseLesson, TASK_STAGES, Task

PARAMETER_STAGES = ("independent", "application", "retention")
REVISION = 1
Parameters = tuple[int, ...]


@dataclass(frozen=True)
class Binding:
    family: str
    source: str
    excluded: tuple[Parameters, ...]


# Source fingerprints make content changes require explicit re-review, rather
# than silently attaching an old generator to a revised lesson.
BINDINGS = {
    "K.CC.A.2": Binding("count", "54e3f813f52d52bd790b75ea3b8f07de6952b9d8a95379df57913f68addbd2c8", ((43,), (37,), (91,), (48,), (79,), (67,))),
    "K.OA.A.5": Binding("binary", "4eb98d8d0b78cf8e9510444374f18f584664830c8f4de008f425c16a99757e9c", ((0,4,1),(1,5,2),(0,2,1),(1,4,2),(0,3,2),(0,1,3),(1,5,1),(0,2,2))),
    "K.NBT.A.1": Binding("teen", "6dee3d3c7d499bc52dcc59a2af8c9b585290f757ac0030ab651102b539cbfc1a", ((15,),(16,),(14,),(18,),(19,),(17,))),
    "1.OA.C.6": Binding("binary", "b7ce09a3cb563e85693c2a4f1f3ebe213765ccfd72df9533ed3b7291304ea298", ((1,13,5),(1,18,6),(1,19,3),(0,13,4),(1,19,5),(0,12,6),(0,16,3),(0,9,8),(1,16,7))),
    "1.NBT.C.4": Binding("binary", "991d19bb693923c637149f03c4a4c832c377a8264d16afddc91d83193ce41290", ((0,59,6),(0,28,5),(0,46,7),(0,34,20),(0,61,30),(0,23,4),(0,37,8),(0,58,6))),
    "1.NBT.C.5": Binding("binary", "2a403661961189bfe2fe1ab97f7f98a48f843d5304d942d28bf9cbbe0846ed0b", ((0,36,10),(1,36,10),(0,47,10),(1,62,10),(0,35,10),(1,89,10),(0,48,10),(0,58,10),(1,58,10),(1,68,10),(0,62,10),(1,64,10))),
    "1.NBT.C.6": Binding("binary", "e3e4dbc57a66abc877b88a36f92bd78739b4d0edec24779c823cb026230a0912", ((1,90,60),(1,70,30),(1,80,50),(1,90,20),(1,60,60),(1,50,20),(1,40,10),(1,80,70))),
    "2.OA.B.2": Binding("binary", "7ab4abadc136fd74dc2f823c297c33c8f952fef9beaeb516e6e14ee9c2fed354", ((0,9,8),(0,8,7),(0,6,9),(0,7,6),(0,9,7),(0,5,8),(0,4,9),(0,6,6))),
    "2.NBT.B.5": Binding("binary", "05e3919b989be665afff2f73a868589581bd9d82862a417bc26c1a9e3bdc5145", ((1,63,28),(1,63,23),(1,86,22),(0,12,4),(1,18,5),(0,40,23),(0,64,22),(1,76,38),(0,47,26),(0,52,29),(1,61,27),(0,38,45),(1,72,36),(0,48,27),(1,63,26))),
    "2.NBT.B.7": Binding("binary", "654970393c4cabc8630b9867c4bbf68c57cb4cec86a5efa2522ffaa9cc87529c", ((0,326,158),(0,368,457),(0,584,239),(1,603,275),(1,742,368),(0,475,268),(0,519,386),(1,900,456),(1,731,285))),
    "3.OA.A.1": Binding("multiply", "6e347530a99dd22e36f315663737787aa02b1a08a74cc2de4982300344061e27", ((4,6),(3,4),(5,5),(7,2))),
    "3.OA.A.2": Binding("divide", "a277b0e8a5485e5a734cd3aa3dd8b2a2332aef46e7b7b425f3256ae564b6d25b", ((35,5),(56,7),(77,7),(60,6),(56,8))),
    "3.NF.A.1": Binding("fraction_model", "f8351ca5550139a64a65e29ee1f803daf2e3d0a41c7a8fbdbb631abdc2840f53", ((3,8),(1,8),(3,4),(1,6),(5,8),(2,3))),
    "3.MD.C.7b": Binding("area", "957d834c3fb0b5909124ee44edc746b2f60083a638e6be7191921ad5b648eedc", ((6,4),(3,4),(7,4),(5,3),(2,2),(6,8),(6,3),(6,5))),
    "4.NBT.B.4": Binding("binary", "b64e533ee71997d3dfb51d062a70a72788d47bcee8054201e16087be97fa2e3c", ((0,3648,2579),(0,4786,2957),(1,8003,2468))),
    "4.NBT.B.5": Binding("multiply", "a41f1b519f62362d0a0e1fead257e22c93ef92e8315515de9df2ff10e5fee31f", ((23,14),(2314,4),(3105,6),(27,34),(46,25))),
    "4.NF.A.1": Binding("equivalent", "60b7673232ec56aa97381f50ef1c9aaabe373c5d1cf22ba476f548e689c1fb01", ((3,5,10),(1,2,4),(2,3,6),(3,4,8),(4,10,100))),
    "4.NF.B.3a": Binding("fraction_add", "c554c02036f1f1954a362a4e7731fc44d8156295e982ae054d4f6d95193eb4aa", ((0,1,6,4,6),(0,2,8,3,8),(1,7,10,2,10),(0,4,6,1,6),(1,7,8,3,8))),
    "4.MD.A.3": Binding("rectangle", "52292553a557f2c1749121b97ad52a2ec456f44c3aca1cdf02401fe235e91de6", ((8,3),(9,4),(3,4),(5,5),(3,7))),
    "5.NBT.B.7": Binding("decimal", "e9b3dae67c5d2d150ee7ea6a373419da03abc9229f3e9f45f07f5ce56cf75002", ((0,235,140),(0,428,135),(1,800,347))),
    "5.NF.A.1": Binding("fraction_add", "0c15fc9dfc9ba0c02c423fc74d544f0bec40f2751d000d394220dc761b8a3760", ((0,2,3,3,4),(0,1,3,1,4),(1,5,6,1,4),(0,3,2,2,3),(1,9,4,5,8))),
    "5.NF.B.4a": Binding("fraction_times", "8621e01d1f2c38f976ae9d71445de84ddac507049d6542047625b32dc7cfa585", ((3,5,6),(2,3,4),(3,5,2),(1,4,6),(2,7,3))),
    "5.MD.C.5b": Binding("volume", "fba8943ef4386572215a06341009244cbba1a2eeacec79f892f50e4ccc698b9b", ((4,2,3),(3,2,2),(5,3,4),(2,3,4),(1,3,4))),
    "6.RP.A.3b": Binding("rate", "69476f12500f23e23a9ff42e66f3789bb9ccb1ea1f4513f1475d750b2e1321f6", ((3,18),(4,6),(3,150),(7,14),(4,24))),
    "6.NS.A.1": Binding("fraction_divide", "bb7b2361c8be368cd706be21236faaa9b97b84dab0e1a6ffecd63c39b63b57f9", ((3,4,1,8),(3,2,1,4),(2,3,4,5),(5,6,1,3),(3,5,9,10))),
    "6.EE.B.7": Binding("one_step", "ae38212a8af397a4ce6710277486db3fa59fe285f9cebf7341cdc5293e247864", ((1,1,2,4,1),(0,5,2,6,1),(1,3,1,15,1),(0,1,2,2,1),(1,2,3,4,1))),
    "7.NS.A.1d": Binding("signed_sum", "a876a6230923f6c026a2af3267ffcca7edc89afcf3b247a4ce09c3ea26529915", ((-3,7,3,1),(-4,9,4,1),(5,-3,6,2),(-5,10,5,2),(2,-3,2,4))),
    "7.NS.A.2c": Binding("signed_product", "220cd243b8bad0869812e708b1007677bcc755c7fca9963cfd76e1c08cc176b4", ((0,-5,2,4,1),(1,3,1,-1,2),(0,-3,4,8,1),(0,-2,5,5,3),(0,-2,3,1,2))),
    "7.EE.B.4a": Binding("linear", "41101168db3e8222006d273f101a88611b1d43dbf3bc17f1922f6eafb3418d7c", ((3,2,14),(2,3,11),(3,3,18),(2,4,14))),
    "8.EE.A.1": Binding("powers", "996820496524a9201a958bf789a8c5da92eace233d03796315f8f47c16873158", ((0,2,3,-5),(1,2,4,2),(0,2,3,-2),(0,5,0,2))),
    "8.EE.C.7b": Binding("two_sides", "e376f1c48b33140ecb091389a2eafbe51766ff0bbc143f41379a42d4614c6bfe", ()),
    "8.F.B.4": Binding("slope", "102424a1856297428eef7bee65b0d904d47340b9ead60dbf93b379592dd65bc4", ((1,5,3,11),(0,2,2,8),(0,1,2,5),(0,-1,2,3),(0,10,4,22))),
    "ALG.A.REI.3": Binding("linear", "45fd93b473c148654fc1e03aae3e58bf359b3ac38c49adc3e5a5190b24fe5d28", ((2,3,11),(3,4,19),(-2,5,11),(2,-2,10))),
    "ALG.F.BF.2": Binding("arithmetic", "abb3dedefc89e685230132712481bc506b20596113bb255ad07be6e024bb74e0", ((3,4,6),(5,3,8),(10,-3,3))),
}

SCOPES = {
    "count": "consecutive counting within 100",
    "binary": "addition and subtraction in the lesson's grade-level number range",
    "teen": "constructing one ten and extra ones",
    "multiply": "whole-number products", "divide": "whole-number equal sharing and grouping",
    "fraction_model": "constructing proper fractions with equal-part strips",
    "area": "area of a single rectangle", "rectangle": "rectangle area and perimeter",
    "equivalent": "equivalent fractions with supported denominators",
    "fraction_add": "fraction addition and nonnegative subtraction",
    "decimal": "decimal addition and subtraction to hundredths",
    "fraction_times": "a fraction multiplied by a whole number",
    "volume": "volume of one rectangular prism", "rate": "constant unit rates",
    "fraction_divide": "division of positive fractions", "one_step": "one-step positive rational equations",
    "signed_sum": "sums of three signed rational numbers",
    "signed_product": "signed rational multiplication and division",
    "linear": "two-step linear equations (not inequalities)",
    "powers": "same-base exponent products and quotients",
    "two_sides": "linear equations with variables on both sides",
    "slope": "rate and initial value from two points",
    "arithmetic": "terms of arithmetic sequences (not geometric sequences)",
}


def source_fingerprint(lesson: CourseLesson) -> str:
    signature = repr(lesson)
    constraints = tuple((stage, lesson.task(stage).answer_denominators)
                        for stage in TASK_STAGES if lesson.task(stage).answer_denominators)
    if constraints:
        signature += repr(constraints)
    formats = tuple((stage, lesson.task(stage).answer_formats)
                    for stage in TASK_STAGES if lesson.task(stage).answer_formats)
    if formats:
        signature += repr(("answer_formats", formats))
    multiples = tuple((stage, lesson.task(stage).answer_multiples)
                      for stage in TASK_STAGES if lesson.task(stage).answer_multiples)
    if multiples:
        signature += repr(("answer_multiples", multiples))
    collections = tuple((stage, lesson.task(stage).collection)
                        for stage in TASK_STAGES if lesson.task(stage).collection)
    if collections:
        signature += repr(("collection", collections))
    order_dependencies = tuple((stage, lesson.task(stage).order_dependencies)
                               for stage in TASK_STAGES if lesson.task(stage).order_dependencies)
    if order_dependencies:
        signature += repr(("order_dependencies", order_dependencies))
    splits = tuple(stage for stage in TASK_STAGES if lesson.task(stage).vertical_split)
    if splits:
        signature += repr(("vertical_split", splits))
    tens_rows = tuple(stage for stage in TASK_STAGES if lesson.task(stage).blue_tens_rows)
    if tens_rows:
        signature += repr(("blue_tens_rows", tens_rows))
    return hashlib.sha256(signature.encode()).hexdigest()


def binding_for(lesson: CourseLesson) -> Binding | None:
    binding = BINDINGS.get(lesson.id)
    return binding if binding is not None and binding.source == source_fingerprint(lesson) else None


def definition(lesson: CourseLesson, stage: str) -> str:
    binding = binding_for(lesson)
    if binding is None or stage not in PARAMETER_STAGES:
        raise ValueError("This lesson stage has no reviewed fresh-assessment binding")
    return hashlib.sha256(repr((REVISION, binding, stage)).encode()).hexdigest()


def mathematical_key(family: str, values: Parameters) -> str:
    canonical: tuple[object, ...] = values
    if family in ("multiply", "area", "rectangle", "volume"):
        canonical = tuple(sorted(values))
    elif family in ("binary", "decimal"):
        op, a, b = values
        canonical = (op, *sorted((a, b))) if op == 0 else values
    elif family in ("fraction_add", "signed_product"):
        op, a, b, c, d = values
        operands = (Fraction(a, b), Fraction(c, d))
        canonical = (op, *(sorted(operands) if op == 0 else operands))
    elif family == "fraction_divide":
        a, b, c, d = values
        canonical = (Fraction(a, b), Fraction(c, d))
    elif family == "signed_sum":
        a, b, c, d = values
        canonical = tuple(sorted((Fraction(a, d), Fraction(b, d), Fraction(c, d))))
    elif family == "one_step":
        op, a, b, c, d = values
        canonical = (op, Fraction(a, b), Fraction(c, d))
    elif family == "powers" and values[0] == 0:
        op, base, m, n = values
        canonical = (op, base, *sorted((m, n)))
    elif family == "fraction_times":
        n, d, whole = values
        canonical = (Fraction(n, d), whole)
    return hashlib.sha256(repr((family, canonical)).encode()).hexdigest()


def _raw_parameters(key: str) -> tuple[Parameters, ...]:
    family = BINDINGS[key].family
    if family == "count":
        return tuple((start,) for start in range(2, 95))
    if family == "teen":
        return tuple((n,) for n in range(11, 20))
    if family in ("binary", "decimal"):
        if key == "K.OA.A.5":
            a_values, b_values, limit, operations = range(6), range(6), 5, (0, 1)
        elif key in ("1.OA.C.6", "2.OA.B.2"):
            a_values, b_values, limit, operations = range(20), range(10), 20, (0, 1)
        elif key == "1.NBT.C.4":
            a_values, b_values, limit, operations = range(10, 90), (*range(1, 10), *range(10, 90, 10)), 99, (0,)
        elif key == "1.NBT.C.5":
            a_values, b_values, limit, operations = range(10, 90), (10,), 99, (0, 1)
        elif key == "1.NBT.C.6":
            a_values, b_values, limit, operations = range(10, 100, 10), range(10, 100, 10), 99, (1,)
        elif key == "2.NBT.B.5":
            a_values, b_values, limit, operations = range(11, 100, 3), range(2, 90, 3), 100, (0, 1)
        elif key == "2.NBT.B.7":
            a_values, b_values, limit, operations = range(101, 900, 13), range(11, 500, 17), 1000, (0, 1)
        elif family == "decimal":
            a_values, b_values, limit, operations = range(121, 9000, 157), range(14, 2000, 73), 10000, (0, 1)
        else:
            a_values, b_values, limit, operations = range(1001, 9999, 137), range(111, 8000, 211), 20000, (0, 1)
        return tuple((op, a, b) for op in operations for a in a_values for b in b_values
                     if 0 <= (a + b if op == 0 else a - b) <= limit)
    if family in ("multiply", "divide", "area", "rectangle"):
        if key == "4.NBT.B.5":
            return tuple((a, b) for a in range(12, 100, 7) for b in range(12, 100, 11)) + tuple(
                (a, b) for a in range(101, 2000, 113) for b in range(2, 10))
        if family == "divide":
            return tuple((a*b, a) for a in range(2, 11) for b in range(2, 13) if a*b <= 100)
        return tuple((a, b) for a in range(2, 11 if family != "rectangle" else 21)
                     for b in range(2, 11 if family != "rectangle" else 21))
    denominators = (2, 3, 4, 5, 6, 8, 10, 12)
    if family == "fraction_model":
        return tuple((n, d) for d in (2, 3, 4, 6, 8) for n in range(1, d))
    if family == "equivalent":
        return tuple((n, d, target) for d in denominators for n in range(1, d)
                     for target in denominators if target > d and target % d == 0)
    if family in ("fraction_add", "fraction_divide"):
        return tuple((op, a, b, c, d) if family == "fraction_add" else (a, b, c, d)
                     for op in ((0, 1) if family == "fraction_add" else (0,))
                     for b in denominators for a in range(1, b)
                     for d in denominators for c in range(1, d)
                     if (key != "4.NF.B.3a" or b == d)
                     and (key != "5.NF.A.1" or b != d)
                     and (op != 1 or a*d >= c*b))
    if family == "fraction_times":
        return tuple((n, d, whole) for d in range(2, 13) for n in range(1, d) for whole in range(2, 13))
    if family == "volume":
        return tuple((a, b, c) for a in range(1, 13) for b in range(a, 13) for c in range(b, 13))
    if family == "rate":
        return tuple((n, n*price) for n in range(2, 13) for price in range(2, 26))
    if family == "one_step":
        result: list[Parameters] = []
        for op in (0, 1):
            for n in range(1, 13):
                for d in (1, 2, 4):
                    for x in range(1, 13):
                        for xd in (1, 2):
                            p, answer = Fraction(n, d), Fraction(x, xd)
                            q = p + answer if op == 0 else p * answer
                            result.append((op, n, d, q.numerator, q.denominator))
        return tuple(result)
    if family == "signed_sum":
        return tuple((a, b, c, d) for a in range(-20, 21, 4) for b in range(-15, 16, 3)
                     for c in (-7, -3, 2, 6) for d in (2, 5))
    if family == "signed_product":
        return tuple((op, a, da, b, db) for op in (0, 1) for a in range(-20, 21, 4)
                     for b in range(-15, 16, 3) if b for da in (1, 2) for db in (1, 2))
    if family == "linear":
        return tuple((a, b, a*x+b) for a in (-5, -3, -2, 2, 3, 5)
                     for b in range(-9, 10) for x in range(-9, 10))
    if family == "two_sides":
        return tuple((a, b, c, (a-c)*x+b) for a in (-3, -2, 2, 3, 5)
                     for c in (-1, 1, 4) for b in range(-6, 7) for x in range(-6, 7))
    if family == "powers":
        return tuple((op, base, m, n) for op in (0, 1) for base in range(2, 7)
                     for m in range(-4, 5) for n in range(-4, 5))
    if family == "slope":
        return tuple((x, m*x+b, x+dx, m*(x+dx)+b) for m in range(-4, 5)
                     for b in range(-8, 9) for x in (-3, -1, 1, 3) for dx in (1, 2, 3))
    if family == "arithmetic":
        return tuple((first, difference, n) for first in range(-10, 11)
                     for difference in (-5, -3, -2, 2, 3, 5) for n in range(3, 13))
    raise ValueError(f"No parameter domain for {family}")


@lru_cache(maxsize=None)
def parameter_pool(key: str) -> tuple[Parameters, ...]:
    binding = BINDINGS[key]
    blocked = {mathematical_key(binding.family, p) for p in binding.excluded}
    unique = {mathematical_key(binding.family, p): p for p in _raw_parameters(key)}
    return tuple(p for signature, p in unique.items() if signature not in blocked)


def _decimal(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"


def _entry(prompt: str, hint: str, labels: tuple[str, ...], answers: tuple[object, ...]) -> Task:
    rendered = tuple(str(answer) for answer in answers)
    return Task.from_data({"kind": "entry", "prompt": prompt, "hint": hint,
                          "explanation": "Check the relationship: " + "; ".join(
                              f"{label} = {answer}" for label, answer in zip(labels, rendered)) + ".",
                          "labels": list(labels), "answers": list(rendered)})


def _render(family: str, p: Parameters, stage: str, grade: int) -> Task:
    app = stage == "application"
    if family == "count":
        start, = p
        return Task.from_data({"kind": "sequence", "prompt": f"A trail starts at marker {start}. Enter six consecutive markers, including {start}."
                              if app else f"Count six numbers by ones, starting with {start}.",
                              "hint": "Keep the starting number, then add one each time.",
                              "explanation": f"The sequence starts at {start} and ends at {start+5}.",
                              "start": start, "stop": start+5, "step": 1})
    if family == "teen":
        n, = p
        return Task.from_data({"kind": "tiles", "prompt": f"Pack {n} counters: ten BLUE counters and the extra ones in GOLD.",
                              "hint": "Make one full ten, then count the extra ones.",
                              "explanation": f"{n} is 10 and {n-10}.", "columns": 10, "rows": 2, "counts": [10, n-10]})
    if family in ("binary", "decimal"):
        op, a, b = p
        answer = a+b if op == 0 else a-b
        left, right = (_decimal(a), _decimal(b)) if family == "decimal" else (str(a), str(b))
        sign = "+" if op == 0 else "-"
        unit = "kg" if family == "decimal" else "boxes"
        prompt = (f"A cart has {left} {unit} and receives {right} {unit}. How much in total?" if op == 0 else
                  f"A cart starts with {left} {unit} and delivers {right} {unit}. How much remains?") if app else f"Compute {left} {sign} {right}."
        hint = "Combine the quantities." if op == 0 else "Find what remains after taking away the second quantity."
        if family == "binary" and grade == 0:
            return Task.from_data({"kind": "tiles", "prompt": f"Show the answer with BLUE counters: {a} {sign} {b}.",
                                  "hint": hint, "explanation": f"{a} {sign} {b} = {answer}.",
                                  "columns": 5, "rows": 1, "counts": [answer]})
        return _entry(prompt, hint, ("Total" if op == 0 else "Remaining",),
                      (_decimal(answer) if family == "decimal" else answer,))
    if family in ("multiply", "divide", "area", "rectangle"):
        a, b = p
        if family == "divide":
            return _entry(f"Pack {a} cards with {b} cards per box. How many boxes?" if app else
                          f"Share {a} counters equally among {b} groups. How many per group?",
                          "Use a related multiplication fact to check.", ("Number",), (a//b,))
        if family in ("area", "rectangle"):
            return _entry(f"A garden is {a} m long and {b} m wide. Find " +
                          ("its area and the fence length around it." if family == "rectangle" else "its area."),
                          "Area counts square units; a perimeter adds all four side lengths.",
                          ("Area (square meters)", "Perimeter (meters)") if family == "rectangle" else ("Area (square meters)",),
                          (a*b, 2*(a+b)) if family == "rectangle" else (a*b,))
        return _entry(f"A display has {a} rows of {b} objects. How many objects?" if app else
                      f"There are {a} equal groups with {b} objects each. Find the total.",
                      "Multiply the number of groups by the number in one group.", ("Objects",), (a*b,))
    if family == "fraction_model":
        n, d = p
        return Task.from_data({"kind": "tiles", "prompt": f"A garden strip is one whole. Paint {n}/{d} BLUE."
                              if app else f"This strip is one whole. Paint {n}/{d} BLUE.",
                              "hint": "Every cell is one equal part of the same whole.",
                              "explanation": f"{n} out of {d} equal parts represent {n}/{d}.",
                              "columns": d, "rows": 1, "counts": [n]})
    if family == "equivalent":
        n, d, target = p
        return _entry(f"A {n}/{d}-meter ribbon is measured in {target}ths of a meter. How many of those parts?"
                      if app else f"Complete {n}/{d} = ?/{target}.",
                      "Scale the numerator and denominator by the same factor.", ("Missing numerator",), (n*target//d,))
    if family in ("fraction_add", "fraction_divide", "signed_product"):
        if family == "fraction_divide":
            a, b, c, d = p
            op = 1
        else:
            op, a, b, c, d = p
        left, right = Fraction(a, b), Fraction(c, d)
        if family == "fraction_add":
            sign, answer = ("+", left+right) if op == 0 else ("-", left-right)
            left_text, right_text = f"{a}/{b}", f"{c}/{d}"
            prompt = (f"Join {left_text} m and {right_text} m of ribbon. Total meters?" if op == 0 else
                      f"Use {right_text} m from a {left_text}-meter ribbon. Meters remaining?") if app else f"Compute ({left_text}) {sign} ({right_text})."
            hint = "Use equal-sized fraction units before combining or separating."
        else:
            sign, answer = ("*", left*right) if op == 0 else ("/", left/right)
            prompt = (f"A change of {left} meters per minute lasts {right} minutes. Net change in meters?"
                      if family == "signed_product" and op == 0 and right > 0 else
                      f"A ribbon is {left} meters long. One piece-length is {right} meters. How many piece-lengths?"
                      if family == "fraction_divide" else f"Compute ({left}) {sign} ({right}).") if app else f"Compute ({left}) {sign} ({right})."
            hint = "Use multiplication to check a quotient; track the signs."
        return _entry(prompt, hint, ("Value",), (answer,))
    if family == "fraction_times":
        n, d, whole = p
        return _entry(f"Each of {whole} projects needs {n}/{d} meter of ribbon. Total meters?" if app else
                      f"Find ({n}/{d}) * {whole}.", "Count that many copies of the fraction.",
                      ("Value",), (Fraction(n*whole, d),))
    if family == "volume":
        a, b, c = p
        return _entry(f"An exhibit box is {a} cm long, {b} cm wide and {c} cm high. Find its volume.",
                      "Count one layer of unit cubes, then the equal layers.", ("Volume (cubic centimeters)",), (a*b*c,))
    if family == "rate":
        n, total = p
        price = Fraction(total, n)
        return _entry(f"{n} kits cost ${total}. Find dollars per kit" +
                      (f" and the cost of {n+1} kits at that rate." if app else "."),
                      "Divide the total cost by the number of kits.",
                      ("Dollars per kit", "New cost (dollars)") if app else ("Dollars per kit",),
                      (price, price*(n+1)) if app else (price,))
    if family == "one_step":
        op, a, b, c, d = p
        coefficient, total = Fraction(a, b), Fraction(c, d)
        answer = total-coefficient if op == 0 else total/coefficient
        prompt = (f"A machine adds {coefficient} to a number and gets {total}. Find its input." if op == 0 else
                  f"A machine multiplies a number by {coefficient} and gets {total}. Find its input.") if app else (
                      f"Solve x + ({coefficient}) = {total}." if op == 0 else f"Solve ({coefficient}) * x = {total}.")
        return _entry(prompt, "Undo the operation on both sides; substitute to check.", ("x",), (answer,))
    if family == "signed_sum":
        a, b, c, d = p
        terms = tuple(Fraction(value, d) for value in (a, b, c))
        expression = " + ".join(f"({value})" for value in terms)
        return _entry(f"A balance changes by {', '.join(str(v) for v in terms)} dollars. Find the net change."
                      if app else f"Compute {expression}.", "Regroup rational numbers without changing their signs.",
                      ("Net change" if app else "Value",), (sum(terms),))
    if family in ("linear", "two_sides"):
        if family == "linear":
            a, b, total = p
            prompt = (f"A machine multiplies its input by {a}, then adds ({b}), giving {total}. Find the input."
                      if app else f"Solve {a} * x + ({b}) = {total}.")
            answer = Fraction(total-b, a)
        else:
            a, b, c, d = p
            prompt = (f"Two machines give equal outputs: A gives {a} * x + ({b}); B gives {c} * x + ({d}). Find x."
                      if app else f"Solve {a} * x + ({b}) = {c} * x + ({d}).")
            answer = Fraction(d-b, a-c)
        return _entry(prompt, "Keep both sides equal when moving variable and constant terms.", ("x",), (answer,))
    if family == "powers":
        op, base, m, n = p
        return _entry(f"Find the missing integer exponent: ({base}^{m}) {'*' if op == 0 else '/'} ({base}^{n}) = {base}^?.",
                      "Use the same-base product or quotient rule.", ("Exponent",), (m+n if op == 0 else m-n,))
    if family == "slope":
        x1, y1, x2, y2 = p
        rate = Fraction(y2-y1, x2-x1)
        return _entry(f"At time {x1} a robot is at position {y1}; at time {x2} it is at {y2}. Motion is linear. Find rate and position at time zero."
                      if app else f"A line passes through ({x1}, {y1}) and ({x2}, {y2}). Find its slope and y-intercept.",
                      "Divide the change in output by the change in input, then use a point.",
                      ("Rate / slope", "Initial value / y-intercept"), (rate, y1-rate*x1))
    if family == "arithmetic":
        first, difference, n = p
        return _entry(f"An arithmetic pattern starts at {first} and changes by ({difference}) each step. Find term {n}, counting the start as term 1.",
                      "There are one fewer changes than the term number.", ("Term",), (first+(n-1)*difference,))
    raise ValueError(f"Unknown assessment family: {family}")


@dataclass(frozen=True)
class Assessment:
    lesson_id: str
    stage: str
    definition: str
    family: str
    parameters: Parameters
    mathematical_key: str
    task: Task

    @property
    def id(self) -> str:
        return hashlib.sha256(repr((self.lesson_id, self.stage, self.definition, self.mathematical_key)).encode()).hexdigest()


def build(lesson: CourseLesson, stage: str, parameters: Parameters) -> Assessment:
    binding = binding_for(lesson)
    if binding is None or parameters not in parameter_pool(lesson.id):
        raise ValueError("Assessment parameters are outside the reviewed lesson domain")
    result = Assessment(lesson.id, stage, definition(lesson, stage), binding.family, parameters,
                        mathematical_key(binding.family, parameters), _render(binding.family, parameters, stage, lesson.grade))
    from .assessment_validation import validate
    validate(result)
    return result


def choose(lesson: CourseLesson, stage: str, seen: set[str], rng: random.Random | None = None) -> Assessment | None:
    binding = binding_for(lesson)
    if binding is None or stage not in PARAMETER_STAGES:
        raise ValueError("No reviewed generator for this assessment")
    available = [p for p in parameter_pool(lesson.id) if mathematical_key(binding.family, p) not in seen]
    return build(lesson, stage, (rng or random.SystemRandom()).choice(available)) if available else None
