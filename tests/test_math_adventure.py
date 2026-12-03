import os
import math
import random
import re
import sys
import unittest
from fractions import Fraction
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import math_adventure as ma
from curriculum import CURRICULUM
from curriculum.core import VISUAL_KINDS, choice_key, numeric_value

GRADE_PREFIXES = ("K.", "1.", "2.", "3.", "4.", "5.", "6.", "7.", "8.")
REQUIRED_CLUSTERS = (
    "CC.A CC.B CC.C OA.A NBT.A MD.A MD.B G.A G.B",
    "OA.A OA.B OA.C OA.D NBT.A NBT.B NBT.C MD.A MD.B MD.C G.A",
    "OA.A OA.B OA.C NBT.A NBT.B MD.A MD.B MD.C MD.D G.A",
    "OA.A OA.B OA.C OA.D NBT.A NF.A MD.A MD.B MD.C MD.D G.A",
    "OA.A OA.B OA.C NBT.A NBT.B NF.A NF.B NF.C MD.A MD.B MD.C G.A",
    "OA.A OA.B NBT.A NBT.B NF.A NF.B MD.A MD.B MD.C G.A G.B",
    "RP.A NS.A NS.B NS.C EE.A EE.B EE.C G.A SP.A SP.B",
    "RP.A NS.A EE.A EE.B G.A G.B SP.A SP.B SP.C",
    "NS.A EE.A EE.B EE.C F.A F.B G.A G.B G.C SP.A",
)
MAX_CHOICE = (100, 120, 1000, 1000, 1_000_000)
SEEDS = 40


def wrong_choice(session):
    return next(c for c in session.question.choices if not ma.answers_match(c, session.question.answer))


class IdentityTests(unittest.TestCase):
    def test_shared_universe_ids_are_stable(self):
        self.assertEqual(ma.UNIVERSE_ID, "tony-adventure-universe")
        self.assertEqual(ma.GAME_ID, "math-adventure")


class WorldContentTests(unittest.TestCase):
    def test_one_world_per_grade_with_full_story(self):
        self.assertEqual(len(ma.WORLDS), 9)
        self.assertEqual(len({w["id"] for w in ma.WORLDS}), 9)
        for grade, world in enumerate(ma.WORLDS):
            self.assertEqual(world["grade"], grade)
            self.assertIs(ma.world_for_grade(grade), world)
            self.assertEqual(len(world["beats"]), ma.QUESTIONS_PER_CHAPTER)
            for key in ("name", "companion", "intro", "finale"):
                self.assertTrue(world[key], f"{world['id']} missing {key}")
            self.assertTrue(world["cheers"] and world["encourages"])

    def test_world_for_grade_rejects_out_of_range(self):
        for grade in (-1, 9):
            with self.assertRaises(ValueError):
                ma.world_for_grade(grade)

    def test_each_grade_has_its_own_skill_track(self):
        self.assertEqual(len(ma.GRADE_SKILLS), 9)
        self.assertEqual(len(set(ma.GRADE_SKILLS)), 9)


class CurriculumStandardsTests(unittest.TestCase):
    def test_grade_eight_new_story_practice(self):
        names = {
            "Repeating Decimal Fractions": "8.NS.A.1", "Classify Square Roots": "8.NS.A.1",
            "Similar Triangle Slopes": "8.EE.B.6",
            "System Intersection Meaning": "8.EE.C.8a", "System Story": "8.EE.C.8c",
            "Function Graph": "8.F.A.1", "Compare Function Forms": "8.F.A.2",
            "Linear Context Equation": "8.F.B.4", "Interpret Linear Context": "8.F.B.4",
            "Translate Triangle": "8.G.A.3", "Reflect Triangle": "8.G.A.3",
            "Rotate Triangle": "8.G.A.3", "Dilate Triangle": "8.G.A.3",
            "AA Triangle Similarity": "8.G.A.5", "Ladder Length": "8.G.B.7",
            "Cargo Space Diagonal": "8.G.B.7", "Judge Line Fit": "8.SP.A.2", "Choose Line Fit": "8.SP.A.2",
            "Predict From Fit": "8.SP.A.3", "Interpret Fit Model": "8.SP.A.3",
        }
        structures = {name: set() for name in ("Reflect Triangle", "Rotate Triangle", "Function Graph",
                                                "AA Triangle Similarity", "Classify Square Roots")}
        for seed in range(500):
            for name, standard in names.items():
                with self.subTest(seed=seed, name=name):
                    question = ma.generate_question(8, random.Random(seed), name)
                    prompt = question.prompt.replace("−", "-")
                    numbers = [int(value) for value in re.findall(r"\d+", prompt)]
                    self.assertEqual(question.standard, standard)
                    self.assertEqual(len({choice_key(choice) for choice in question.choices}), 4)
                    if name in structures:
                        structures[name].add(question.structure)
                    if name == "Repeating Decimal Fractions":
                        digits = re.search(r"0\.(\d)(\d)\d\d", prompt)
                        first, repeat = map(int, digits.groups())
                        self.assertEqual(numeric_value(question.answer), Fraction(9*first+repeat, 90))
                    elif name == "Classify Square Roots":
                        n = numbers[0]
                        rational = math.isqrt(n)**2 == n
                        self.assertEqual(question.structure, "rational" if rational else "irrational")
                        self.assertTrue(question.answer.startswith("Rational:" if rational else "Irrational:"))
                    elif name == "Similar Triangle Slopes":
                        rise, run, scaled_rise, scaled_run = numbers
                        self.assertEqual(Fraction(rise, run), Fraction(scaled_rise, scaled_run))
                        self.assertEqual(numeric_value(question.answer), Fraction(rise, run))
                    elif name == "System Story":
                        total, first, second, cost = numbers
                        x, y = map(int, re.findall(r"\d+", question.answer))
                        self.assertEqual((x+y, first*x+second*y), (total, cost))
                    elif name == "System Intersection Meaning":
                        match = re.search(r"y = x\s*([+-]\s*\d+)? and y = -x \+ (\d+) meet at \((\d+), (\d+)\)", prompt)
                        offset = int(match.group(1).replace(" ", "")) if match.group(1) else 0
                        second, x, y = map(int, match.groups()[1:])
                        self.assertEqual((x+offset, -x+second), (y, y))
                        self.assertEqual(question.answer, "It satisfies both equations")
                    elif name == "Function Graph":
                        points = question.visual[1]
                        by_x = {}
                        for _, x, y in points:
                            by_x.setdefault(x, set()).add(y)
                        is_function = all(len(outputs) == 1 for outputs in by_x.values())
                        self.assertEqual(question.structure, "function" if is_function else "not_function")
                        self.assertTrue(question.answer.startswith("Yes:" if is_function else "No:"))
                    elif name == "Compare Function Forms":
                        match = re.search(r"\(0,(\d+)\), \(2,(\d+)\).*y = (?:(\d+)x|x)", prompt)
                        initial, final = int(match.group(1)), int(match.group(2))
                        rate = int(match.group(3) or 1)
                        self.assertEqual(question.answer, "A" if Fraction(final-initial, 2) > rate else "B")
                    elif name == "Linear Context Equation":
                        initial, rate = numbers
                        self.assertEqual(question.answer, f"y = {rate}x + {initial}")
                    elif name in ("Interpret Linear Context", "Interpret Fit Model"):
                        rate, initial = numbers
                        self.assertTrue(question.answer.startswith(str(initial)))
                        self.assertIn(f"{rate} ", question.answer)
                    elif name.endswith("Triangle") and name != "AA Triangle Similarity":
                        points = question.visual[2][0]
                        if name == "Translate Triangle":
                            dx, dy = map(int, re.findall(r"[−-]?\d+", question.prompt.replace("−", "-"))[:2])
                            expected = [(x+dx, y+dy) for x, y in points]
                        elif name == "Reflect Triangle":
                            expected = [(x, -y) if question.structure == "x" else (-x, y) for x, y in points]
                        elif name == "Rotate Triangle":
                            expected = [(y, -x) if question.structure == "clockwise" else (-y, x) for x, y in points]
                        else:
                            scale = numbers[0]
                            expected = [(scale*x, scale*y) for x, y in points]
                        actual = [tuple(map(int, pair)) for pair in re.findall(
                            r"\((-?\d+),(-?\d+)\)", question.answer.replace("−", "-"))]
                        self.assertEqual(actual, expected)
                        self.assertEqual([(x, y) for _, x, y in question.visual[1]], list(points))
                    elif name == "AA Triangle Similarity":
                        first = sorted(numbers[:3]); second = sorted(numbers[3:])
                        self.assertEqual(sum(first), 180)
                        self.assertEqual(sum(second), 180)
                        self.assertEqual(question.structure, "similar" if first == second else "not_similar")
                        self.assertTrue(question.answer.startswith("Similar:" if first == second else "Not similar:"))
                    elif name == "Ladder Length":
                        wall, ground = numbers
                        self.assertEqual(numeric_value(question.answer)**2, wall*wall+ground*ground)
                    elif name == "Cargo Space Diagonal":
                        a, b, h = numbers
                        self.assertEqual(numeric_value(question.answer)**2, a*a+b*b+h*h)
                    elif name == "Judge Line Fit":
                        _, points, (slope, intercept) = question.visual
                        residuals = [y-(slope*x+intercept) for x, y in points]
                        self.assertTrue(all(value == residuals[0] for value in residuals))
                        if question.structure == "close":
                            self.assertEqual(residuals[0], 0)
                            self.assertEqual(question.answer, "Close: points lie on the line")
                        else:
                            self.assertIn(residuals[0], (2, 3))
                            self.assertEqual(question.answer, f"Poor: points lie {residuals[0]} units above the line")
                    elif name == "Choose Line Fit":
                        points = question.visual[1]
                        match = re.fullmatch(r"y = (?:(\d+)x|x)(?: \+ (\d+))?", question.answer)
                        slope, intercept = int(match.group(1) or 1), int(match.group(2) or 0)
                        self.assertTrue(all(y == slope*x+intercept for x, y in points))
                    elif name == "Predict From Fit":
                        rate, initial, hours = numbers
                        self.assertEqual(numeric_value(question.answer), rate*hours+initial)
        self.assertEqual(structures["Reflect Triangle"], {"x", "y"})
        self.assertEqual(structures["Rotate Triangle"], {"clockwise", "counterclockwise"})
        self.assertEqual(structures["Function Graph"], {"function", "not_function"})
        self.assertEqual(structures["AA Triangle Similarity"], {"similar", "not_similar"})
        self.assertEqual(structures["Classify Square Roots"], {"rational", "irrational"})

    def test_grade_seven_equivalent_presentations_do_not_create_extra_evidence(self):
        examples = {}
        for seed in range(500):
            for name in ("Sample Estimate Variation", "Uniform Probability Model"):
                question = ma.generate_question(7, random.Random(seed), name)
                numbers = tuple(map(int, re.findall(r"\d+", question.prompt)))
                fact = tuple(sorted(numbers)) if name == "Sample Estimate Variation" else numbers[:2]
                key = (name, fact)
                if key in examples:
                    self.assertEqual(question.fingerprint, examples[key])
                else:
                    examples[key] = question.fingerprint

    def test_grade_seven_new_story_practice(self):
        names = {
            "Test Proportional Table": "7.RP.A.2a", "Rate Equations": "7.RP.A.2c", "Unit Rate Point": "7.RP.A.2d",
            "Commission": "7.RP.A.3", "Percent Error": "7.RP.A.3",
            "Context Expressions": "7.EE.A.2", "Interpret Percent Multiplier": "7.EE.A.2", "Rational Journey": "7.EE.B.3",
            "Estimate Rational Journey": "7.EE.B.3", "Composite Floor Area": "7.G.B.6",
            "Composite Tower Volume": "7.G.B.6", "Sample Population Estimate": "7.SP.A.2",
            "Sample Estimate Variation": "7.SP.A.2", "Compare Centers To MAD": "7.SP.B.3",
            "Population Inference": "7.SP.B.4", "Uniform Probability Model": "7.SP.C.7a",
            "Compare Model And Results": "7.SP.C.7a", "Frequency Probability Model": "7.SP.C.7b",
            "Frequency Model Prediction": "7.SP.C.7b", "Compound Event Probability": "7.SP.C.8a",
            "Complete Sample Space": "7.SP.C.8b", "Design Compound Simulation": "7.SP.C.8c",
            "Compound Simulation Results": "7.SP.C.8c",
        }
        for seed in range(150):
            for name, standard in names.items():
                with self.subTest(seed=seed, name=name):
                    question = ma.generate_question(7, random.Random(seed), name)
                    prompt = question.prompt.replace("−", "-")
                    self.assertEqual(question.standard, standard)
                    self.assertEqual(len({choice_key(choice) for choice in question.choices}), 4)
                    numbers = [int(value) for value in re.findall(r"\d+", prompt)]
                    if name == "Test Proportional Table":
                        x1, y1, x2, y2 = numbers
                        proportional = Fraction(y1, x1) == Fraction(y2, x2)
                        self.assertEqual(question.structure, "proportional" if proportional else "not_proportional")
                        self.assertEqual(question.answer, "Yes: equal unit rates" if proportional else "No: different unit rates")
                    elif name == "Rate Equations":
                        self.assertEqual(question.answer, f"y = {numbers[0]}x")
                    elif name == "Unit Rate Point":
                        point = question.visual[1][1]
                        self.assertEqual(point[:2], ("U", 1))
                        self.assertEqual(question.answer, f"1 map earns {point[2]} gems")
                    elif name == "Commission":
                        base, rate, sales = numbers
                        self.assertEqual(numeric_value(question.answer), base + sales * rate // 100)
                    elif name == "Percent Error":
                        estimate, actual = numbers
                        self.assertEqual(question.answer, f"{100 * abs(estimate-actual) // actual}%")
                    elif name == "Context Expressions":
                        rate = numbers[0]
                        self.assertEqual(Fraction(question.answer[:-1]), Fraction(100+rate, 100))
                    elif name == "Interpret Percent Multiplier":
                        self.assertEqual(question.answer, "Original price plus the increase")
                    elif name == "Rational Journey":
                        match = re.search(r"at (-[\d.]+) meters.*rises (\d+/\d+|\d+) meter.*descends (\d+/\d+|\d+) meter", prompt)
                        start, rise, drop = map(Fraction, match.groups())
                        self.assertEqual(numeric_value(question.answer), start + rise - drop)
                    elif name == "Estimate Rational Journey":
                        start, _, rise, _, _, drop = numbers
                        value = -Fraction(2*start+1, 2) + rise + Fraction(1, 4) - drop
                        lo, hi = map(int, re.findall(r"-?\d+", question.answer.replace("−", "-")))
                        self.assertLess(lo, value)
                        self.assertLess(value, hi)
                        self.assertEqual(hi-lo, 1)
                    elif name == "Composite Floor Area":
                        w1, h1, w2, h2 = numbers
                        self.assertEqual(numeric_value(question.answer), w1*h1 + w2*h2)
                    elif name == "Composite Tower Volume":
                        length, width, h1, h2 = numbers
                        self.assertEqual(numeric_value(question.answer), length*width*(h1+h2))
                    elif name == "Sample Population Estimate":
                        sample, favorable, population = numbers
                        self.assertEqual(numeric_value(question.answer), Fraction(favorable*population, sample))
                    elif name == "Sample Estimate Variation":
                        self.assertEqual(numeric_value(question.answer), max(numbers)-min(numbers))
                    elif name == "Compare Centers To MAD":
                        first, second, mad = numbers
                        self.assertEqual(numeric_value(question.answer), Fraction(abs(first-second), mad))
                    elif name == "Population Inference":
                        _, a, b, mad = numbers
                        self.assertGreaterEqual(abs(a-b), 3*mad)
                        self.assertIn(f"suggest team {'A' if a > b else 'B'}", question.answer)
                    elif name == "Uniform Probability Model":
                        sections, trials, observed = numbers
                        self.assertEqual(numeric_value(question.answer), Fraction(trials, sections))
                        self.assertNotEqual(observed, numeric_value(question.answer))
                    elif name == "Compare Model And Results":
                        sections, trials, observed = numbers
                        self.assertEqual(numeric_value(question.answer), abs(observed-Fraction(trials, sections)))
                    elif name == "Frequency Probability Model":
                        red, blue, green = numbers
                        self.assertEqual(len({red, blue, green}), 3)
                        pairs = re.findall(r"(\d+)/(\d+)", question.answer)
                        self.assertEqual([Fraction(int(a), int(b)) for a, b in pairs],
                                         [Fraction(x, red+blue+green) for x in (red, blue, green)])
                    elif name == "Frequency Model Prediction":
                        red, blue, green, total, future = numbers
                        self.assertEqual(total, red+blue+green)
                        self.assertEqual(numeric_value(question.answer), Fraction(red*future, total))
                    elif name == "Compound Event Probability":
                        first, second, _ = numbers
                        self.assertEqual(numeric_value(question.answer), Fraction(1, first*second))
                    elif name == "Complete Sample Space":
                        second = numbers[3]
                        listed = {tuple(map(int, pair)) for pair in re.findall(r"\((\d+),(\d+)\)", prompt)}
                        answer = tuple(map(int, re.findall(r"\d+", question.answer)))
                        self.assertNotIn(answer, listed)
                        self.assertEqual(listed | {answer}, {(a, b) for a in range(1, 3) for b in range(1, second+1)})
                    elif name == "Design Compound Simulation":
                        self.assertIn("independently and uniformly", question.answer)
                    elif name == "Compound Simulation Results":
                        trials, _, hits = numbers
                        self.assertEqual(numeric_value(question.answer), Fraction(hits, trials))

    def test_grade_six_new_story_practice_is_correct_and_varied(self):
        names = {
            "Unit Prices": "6.RP.A.3b", "Find Percent Whole": "6.RP.A.3c",
            "Reflect Coordinates": "6.NS.C.6b", "Temperature Order": "6.NS.C.7b",
            "Expression Parts": "6.EE.A.2b", "Test Equivalence": "6.EE.A.4",
            "Test Solution Sets": "6.EE.B.5", "Write Variable Expressions": "6.EE.B.6",
            "Distribution Shape": "6.SP.A.2", "Read Histogram": "6.SP.B.4", "Read Box Plot": "6.SP.B.4",
            "Mean Absolute Deviation": "6.SP.B.5c", "Observation Counts": "6.SP.B.5a",
            "Measured Attributes": "6.SP.B.5b", "Choose Data Summary": "6.SP.B.5d",
            "Triangular Prism Net": "6.G.A.4",
        }
        seen = {name: set() for name in names}
        for seed in range(500):
            for name, standard in names.items():
                question = ma.generate_question(6, random.Random(seed), name)
                self.assertEqual(question.standard, standard)
                seen[name].add(question.structure)
                if name == "Unit Prices":
                    count, total = map(int, re.findall(r"\d+", question.prompt))
                    self.assertEqual(int(question.answer), total // count)
                    self.assertEqual(total % count, 0)
                elif name == "Find Percent Whole":
                    part, percent = map(int, re.findall(r"\d+", question.prompt))
                    self.assertEqual(Fraction(question.answer) * percent / 100, part)
                elif name == "Reflect Coordinates":
                    _, points, _, _ = question.visual
                    _, x, y = points[0]
                    actual = tuple(int(n.replace("−", "-")) for n in re.findall(r"[−-]?\d+", question.answer))
                    self.assertEqual(actual, (x, -y) if question.structure == "x" else (-x, y))
                elif name == "Temperature Order":
                    near, far = map(int, re.findall(r"−(\d+)°C", question.prompt))
                    self.assertLess(near, far)
                    self.assertEqual(question.answer, f"−{near if question.structure == 'warmer' else far}°C")
                elif name == "Expression Parts":
                    if question.structure == "coefficient":
                        self.assertEqual(int(question.answer), int(re.search(r"In (\d+)x", question.prompt).group(1)))
                    else:
                        expression = question.prompt.split(" in ", 1)[1][:-1]
                        expected = ("product" if "(" in expression else "sum" if "+" in expression else
                                    "difference" if "−" in expression else "quotient")
                        self.assertEqual(question.answer, expected)
                elif name == "Test Equivalence":
                    a, b, coefficient, constant = map(int, re.findall(r"\d+", question.prompt))
                    self.assertEqual(a, coefficient)
                    self.assertEqual(question.structure == "equivalent", a*b == constant)
                    self.assertTrue(question.answer.startswith("Equivalent:" if a*b == constant else "Not equivalent:"))
                elif name == "Test Solution Sets":
                    match = re.fullmatch(r"From \{([\d, ]+)\}, which values make x \+ (\d+) ([=<>]) (\d+) true\?", question.prompt)
                    values = list(map(int, match.group(1).split(", ")))
                    addend, symbol, target = int(match.group(2)), match.group(3), int(match.group(4))
                    truth = [v for v in values if {"=": v + addend == target, "<": v + addend < target,
                                                   ">": v + addend > target}[symbol]]
                    expected = "{" + ", ".join(map(str, truth)) + "}" if truth else "none"
                    self.assertEqual(question.answer, expected)
                    if question.structure == "equation_none":
                        self.assertFalse(truth)
                elif name == "Write Variable Expressions":
                    amount = int(re.search(r"\d+", question.prompt).group())
                    self.assertEqual(question.answer, {"add": f"n + {amount}", "subtract": f"n − {amount}",
                                                       "multiply": f"{amount}n", "divide": f"n ÷ {amount}"}[question.structure])
                elif name == "Distribution Shape":
                    _, _, _, _, values = question.visual
                    mode = max(set(values), key=values.count)
                    if question.structure == "symmetric":
                        self.assertEqual(sorted(values), sorted(2*mode - value for value in values))
                    elif question.structure == "skewed_left":
                        self.assertGreater(mode - min(values), max(values) - mode)
                    else:
                        self.assertGreater(max(values) - mode, mode - min(values))
                    self.assertEqual(question.answer.replace(" ", "_"), question.structure)
                elif name == "Read Histogram":
                    _, start, width, counts = question.visual
                    low, high = map(int, re.findall(r"\d+", question.prompt))
                    self.assertEqual(high - low, width)
                    self.assertEqual(int(question.answer), counts[(low - start) // width])
                elif name == "Read Box Plot":
                    _, minimum, q1, median, q3, maximum = question.visual
                    self.assertEqual(int(question.answer), {"median": median, "iqr": q3-q1, "range": maximum-minimum}[question.structure])
                elif name == "Mean Absolute Deviation":
                    values = list(map(int, re.search(r"cm: ([\d, ]+)\.", question.prompt).group(1).split(", ")))
                    mean = Fraction(sum(values), len(values))
                    mad = sum((abs(value - mean) for value in values), Fraction()) / len(values)
                    self.assertEqual(numeric_value(question.answer), mad)
                elif name == "Observation Counts":
                    values = re.search(r"cm: ([\d, ]+)\.", question.prompt).group(1).split(", ")
                    self.assertEqual(int(question.answer), len(values))
                elif name == "Measured Attributes":
                    expected = ("fish length in centimeters" if "ruler" in question.prompt else
                                "shell mass in grams" if "scale" in question.prompt else "dive duration in minutes")
                    self.assertEqual(question.answer, expected)
                elif name == "Triangular Prism Net":
                    _, a, b, c, length = question.visual
                    self.assertEqual(a*a + b*b, c*c)
                    self.assertEqual(int(question.answer), a*b + (a+b+c)*length)
                elif name == "Choose Data Summary":
                    self.assertEqual(question.answer, "median and IQR" if "outlier" in question.prompt else "mean and MAD")
        for name, structures in (
            ("Reflect Coordinates", {"x", "y"}), ("Temperature Order", {"warmer", "magnitude"}),
            ("Expression Parts", {"coefficient", "operation"}), ("Test Equivalence", {"equivalent", "not_equivalent"}),
            ("Test Solution Sets", {"equation_solution", "equation_none", "less", "greater"}),
            ("Write Variable Expressions", {"add", "subtract", "multiply", "divide"}),
            ("Distribution Shape", {"symmetric", "skewed_left", "skewed_right"}),
            ("Read Box Plot", {"median", "iqr", "range"}),
        ):
            self.assertEqual(seen[name], structures)

    def test_grade_five_new_and_revised_skills_are_correct_across_structures(self):
        names = {
            "Decimal Place Shifts": "5.NBT.A.1", "Fraction Word Problems": "5.NF.A.2",
            "Fraction Multiply Stories": "5.NF.B.6", "Unit Cubes": "5.MD.C.3a",
            "Count Unit Cubes": "5.MD.C.4", "Coordinate Stories": "5.G.A.2",
            "Classify Shape Groups": "5.G.B.4", "Decimal Expanded Form": "5.NBT.A.3a",
            "Decimal Operations": "5.NBT.B.7",
            "Add Unlike Fractions": "5.NF.A.1", "Volume Prism Formula": "5.MD.C.5",
        }
        seen = {name: set() for name in names}
        units, classifications = set(), set()
        number = r"(?:\d+ \d+/\d+|\d+/\d+|\d+(?:\.\d+)?)"
        for seed in range(500):
            for name, standard in names.items():
                question = ma.generate_question(5, random.Random(seed), name)
                self.assertEqual(question.standard, standard)
                seen[name].add(question.structure)
                if name == "Decimal Place Shifts":
                    value = Fraction(re.search(r"value (\d+(?:\.\d+)?)", question.prompt).group(1))
                    self.assertEqual(Fraction(question.answer), value * 10 if question.structure == "left" else value / 10)
                elif name == "Fraction Word Problems":
                    if question.structure == "benchmark":
                        n, d, e, claim_n, claim_d = map(int, re.search(
                            r"says (\d+)/(\d+) \+ 1/(\d+) = (\d+)/(\d+)", question.prompt).groups())
                        self.assertGreater(Fraction(n, d), Fraction(1, 2))
                        self.assertLess(Fraction(claim_n, claim_d), Fraction(1, 2))
                        self.assertNotEqual(Fraction(n, d) + Fraction(1, e), Fraction(claim_n, claim_d))
                    else:
                        a, b = [Fraction(text) for text in re.findall(r"\d+/\d+", question.prompt)]
                        self.assertNotEqual(a.denominator, b.denominator)
                        self.assertEqual(numeric_value(question.answer), a + b if question.structure == "add" else a - b)
                elif name == "Fraction Multiply Stories":
                    values = re.findall(number, question.prompt)
                    a, b = map(numeric_value, values)
                    self.assertEqual(numeric_value(question.answer), a * b)
                    self.assertTrue(a > 1 or b > 1)
                    if question.structure == "mixed_batches":
                        self.assertTrue(a > 1 and b > 1)
                elif name == "Unit Cubes":
                    self.assertEqual(question.answer, "1")
                    self.assertEqual(question.visual[:2], ("solid", "cube"))
                elif name == "Count Unit Cubes":
                    _, rows, columns, layers = question.visual
                    self.assertEqual(int(question.answer), rows * columns * layers)
                    units.add(re.search(r"volume in (.+)\?", question.prompt).group(1))
                    self.assertEqual(question.count_quantity, rows * columns * layers)
                elif name == "Coordinate Stories":
                    _, points, _, _ = question.visual
                    _, x, y = points[0]
                    self.assertEqual(int(question.answer), x if question.structure == "hours" else y)
                elif name == "Classify Shape Groups":
                    classifications.add((question.prompt, question.answer))
                elif name == "Decimal Expanded Form":
                    target = Fraction(re.search(r"equals (\d+\.\d+)", question.prompt).group(1))
                    values = [sum((Fraction(part.strip()) for part in choice.split("+")), Fraction())
                              for choice in question.choices]
                    self.assertEqual(sum(value == target for value in values), 1)
                    self.assertEqual(sum((Fraction(part.strip()) for part in question.answer.split("+")), Fraction()), target)
                elif name in ("Decimal Operations", "Add Unlike Fractions"):
                    a, symbol, b = re.search(rf"calculates ({number}) ([+−×÷]) ({number})", question.prompt).groups()
                    left, right = numeric_value(a), numeric_value(b)
                    result = {"+": lambda: left + right, "−": lambda: left - right,
                              "×": lambda: left * right, "÷": lambda: left / right}[symbol]()
                    self.assertEqual(numeric_value(question.answer), result)
                    if name == "Add Unlike Fractions":
                        self.assertNotEqual(left.denominator, right.denominator)
                        self.assertEqual(left > 1 and right > 1, question.structure.endswith("_mixed"))
                    if question.structure in ("multiply_decimal", "divide_decimal"):
                        self.assertLess(right, 1)
                elif name == "Volume Prism Formula":
                    values = list(map(int, re.findall(r"\d+", question.prompt)))
                    if question.structure == "dimensions":
                        expected = values[0] * values[1] * values[2]
                    elif question.structure == "base_area":
                        expected = values[0] * values[1]
                    else:
                        expected = values[0] // values[1]
                    self.assertEqual(int(question.answer), expected)
        self.assertEqual(seen["Decimal Place Shifts"], {"left", "right"})
        self.assertEqual(seen["Fraction Word Problems"], {"add", "subtract", "benchmark"})
        self.assertEqual(seen["Fraction Multiply Stories"], {"fraction_of_mixed", "mixed_batches"})
        self.assertEqual(units, {"cubic cm", "cubic in", "cubic ft", "toy-block units"})
        self.assertEqual(seen["Coordinate Stories"], {"hours", "miles"})
        self.assertEqual(classifications, {
            ("A square belongs to which two groups?", "rectangles and rhombuses"),
            ("Which group includes every rectangle?", "parallelograms"),
            ("Which group includes every rhombus?", "parallelograms"),
            ("A four-sided figure with four right angles belongs to which group?", "rectangles"),
            ("A parallelogram with four equal sides belongs to which group?", "rhombuses"),
        })
        self.assertEqual(seen["Decimal Operations"], {"add_decimal", "subtract_decimal", "multiply_whole",
                                                       "multiply_decimal", "divide_whole", "divide_decimal"})
        self.assertEqual(seen["Add Unlike Fractions"], {"add_proper", "subtract_proper", "add_mixed", "subtract_mixed"})
        self.assertEqual(seen["Volume Prism Formula"], {"dimensions", "base_area", "missing_height"})

    def test_grade_five_power_division_and_unit_fraction_division_scope(self):
        powers, divisions, dividends = set(), set(), set()
        superscripts = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
        for seed in range(500):
            power = ma.generate_question(5, random.Random(seed), "Powers and Exponents")
            value, exponent = re.search(r"(?:multiplies|divides) ([\d,]+) by 10([²³⁴])", power.prompt).groups()
            value, exponent = int(value.replace(",", "")), int(exponent.translate(superscripts))
            multiplying = "multiplies" in power.prompt
            powers.add("multiply" if multiplying else "divide")
            self.assertEqual(numeric_value(power.answer), value * 10 ** exponent if multiplying else Fraction(value, 10 ** exponent))
            question = ma.generate_question(5, random.Random(seed), "Divide Fractions and Wholes")
            values = list(map(int, re.findall(r"\d+", question.prompt)))
            if question.prompt.startswith("Share"):
                numerator, denominator, whole = values
                self.assertEqual(numerator, 1)
                self.assertEqual(numeric_value(question.answer), Fraction(1, denominator * whole))
                divisions.add("unit_by_whole")
            else:
                whole, numerator, denominator = values
                self.assertEqual(numerator, 1)
                self.assertEqual(numeric_value(question.answer), whole * denominator)
                divisions.add("whole_by_unit")
            long_division = ma.generate_question(5, random.Random(seed), "Divide Multi-Digit")
            dividend, divisor = map(int, re.findall(r"\d+", long_division.prompt))
            parts = re.fullmatch(r"(\d+)(?: R(\d+))?", long_division.answer)
            quotient, remainder = int(parts.group(1)), int(parts.group(2) or 0)
            self.assertEqual(dividend, divisor * quotient + remainder)
            self.assertLess(remainder, divisor)
            self.assertLess(dividend, 10000)
            self.assertIn(divisor, range(10, 100))
            dividends.add(len(str(dividend)))
        self.assertEqual(powers, {"multiply", "divide"})
        self.assertEqual(divisions, {"unit_by_whole", "whole_by_unit"})
        self.assertIn(4, dividends)

    def test_grade_four_new_skills_have_correct_tags_and_answers(self):
        names = {
            "Comparison Equations": "4.OA.A.1", "Tenfold Place Value": "4.NBT.A.1",
            "Tenths and Hundredths": "4.NF.C.5", "Measurement Word Problems": "4.MD.A.2",
            "Read a Protractor": "4.MD.C.6", "Lines and Rays": "4.G.A.1",
            "Classify Triangles": "4.G.A.2", "Lines Angles Symmetry": "4.G.A.3",
        }
        structures, fraction_forms, angles, geometry = set(), set(), set(), set()
        for seed in range(300):
            for name, standard in names.items():
                question = ma.generate_question(4, random.Random(seed), name)
                self.assertEqual(question.standard, standard)
                self.assertEqual(sum(ma.answers_match(c, question.answer) for c in question.choices), 1)
                if name == "Comparison Equations":
                    factor, base = map(int, re.search(r"makes (\d+) times as many parts as (\d+) parts", question.prompt).groups())
                    self.assertEqual(question.answer, f"{factor} × {base} = {factor * base}")
                elif name == "Tenfold Place Value":
                    value = int(re.search(r"value ([\d,]+)", question.prompt).group(1).replace(",", ""))
                    self.assertEqual(int(question.answer.replace(",", "")), value * 10)
                elif name == "Tenths and Hundredths":
                    tenths = int(re.search(r"Complete (\d+)/10", question.prompt).group(1))
                    extra_match = re.search(r"\+ (\d+)/100", question.prompt)
                    extra = int(extra_match.group(1)) if extra_match else 0
                    self.assertEqual(int(question.answer), tenths * 10 + extra)
                    fraction_forms.add(question.structure)
                elif name == "Measurement Word Problems":
                    structures.add(question.structure)
                    numbers = re.findall(r"\d+(?:\.\d+)?", question.prompt)
                    if question.structure == "length":
                        expected = Fraction(numbers[0]) * 100 + int(numbers[1])
                    elif question.structure == "time":
                        expected = int(numbers[0]) * 60 - int(numbers[1])
                    elif question.structure == "money":
                        expected = Fraction(numbers[0]) * 100 * int(numbers[1])
                    elif question.structure == "mass":
                        expected = int(numbers[0]) * 1000 // int(numbers[1])
                    else:
                        expected = int(numbers[0]) * 1000 - int(numbers[1])
                    self.assertEqual(int(question.answer), expected)
                elif name == "Read a Protractor":
                    self.assertEqual(question.visual, ("protractor", int(question.answer)))
                    angles.add(int(question.answer))
                elif name == "Classify Triangles":
                    self.assertEqual(question.answer, question.visual[1].split()[0])
                    geometry.add(question.answer)
                elif name == "Lines Angles Symmetry":
                    self.assertEqual(question.structure, "symmetry_count")
        self.assertEqual(structures, {"length", "time", "money", "mass", "volume"})
        self.assertEqual(fraction_forms, {"equivalent_hundredths", "add_hundredths"})
        self.assertEqual(angles, set(range(20, 165, 5)))
        self.assertEqual(geometry, {"acute", "right", "obtuse"})

    def test_grade_three_story_standards_are_separated_and_mathematically_correct(self):
        names = {
            "Equal Groups Problems": "3.OA.A.3", "Division and Factors": "3.OA.B.6",
            "Time Volume Mass": "3.MD.A.1", "Volume and Mass": "3.MD.A.2",
            "Graphs and Line Plots": "3.MD.B.3", "Fractional Line Plots": "3.MD.B.4",
            "Unit Squares": "3.MD.C.5", "Count Square Units": "3.MD.C.6",
        }
        groups, plot_steps, volume_units, volume_operations = set(), set(), set(), set()
        for seed in range(300):
            for name, standard in names.items():
                question = ma.generate_question(3, random.Random(seed), name)
                self.assertEqual(question.standard, standard)
                self.assertEqual(sum(ma.answers_match(c, question.answer) for c in question.choices), 1)
                if name == "Equal Groups Problems":
                    groups.add(question.structure)
                    a, b = question.multiplicative_fact
                    expected = {"multiply_groups": a * b, "share_groups": b, "measure_groups": a}
                    self.assertLessEqual(a * b, 100)
                    self.assertEqual(int(question.answer), expected[question.structure])
                elif name == "Division and Factors":
                    total, divisor = map(int, re.search(r"solve (\d+) ÷ (\d+)", question.prompt).groups())
                    factor, product = map(int, re.fullmatch(r"(\d+) × \? = (\d+)", question.answer).groups())
                    self.assertEqual((factor, product), (divisor, total))
                elif name == "Time Volume Mass":
                    self.assertEqual(question.visual[0], "clock")
                elif name == "Volume and Mass":
                    match = re.search(r"has (\d+) (L|g|kg) of \w+ and (uses|adds) (\d+) \2", question.prompt)
                    self.assertIsNotNone(match)
                    first, unit, action, second = match.groups()
                    expected = int(first) - int(second) if action == "uses" else int(first) + int(second)
                    self.assertEqual(int(question.answer), expected)
                    volume_units.add(unit)
                    volume_operations.add(action)
                elif name == "Graphs and Line Plots":
                    self.assertEqual(question.visual[0], "bars")
                elif name == "Fractional Line Plots":
                    _, lo, hi, step, values = question.visual
                    plot_steps.add(step)
                    target = Fraction(re.search(r"length of (\S+) on", question.prompt).group(1))
                    self.assertEqual(int(question.answer), values.count(target))
                    self.assertTrue(all(lo <= value <= hi and (value / step).denominator == 1 for value in values))
                elif name == "Unit Squares":
                    self.assertEqual(question.answer, "1 square unit")
                elif name == "Count Square Units":
                    _, width, height, unit = question.visual
                    self.assertIn(unit, ("cm", "m", "in", "ft"))
                    self.assertEqual(int(question.answer), width * height)
        self.assertEqual(groups, {"multiply_groups", "share_groups", "measure_groups"})
        self.assertEqual(plot_steps, {Fraction(1, 2), Fraction(1, 4)})
        self.assertEqual(volume_units, {"L", "g", "kg"})
        self.assertEqual(volume_operations, {"uses", "adds"})

    def test_grade_three_fraction_comparisons_and_perimeter_variants(self):
        structures = set()
        for seed in range(600):
            equivalent = ma.generate_question(3, random.Random(seed), "Complete Equivalent Fraction")
            n, d, target = map(int, re.search(r"(\d+)/(\d+) = \?/(\d+)", equivalent.prompt).groups())
            self.assertEqual(Fraction(int(equivalent.answer), target), Fraction(n, d))
            fraction = ma.generate_question(3, random.Random(seed), "Compare Fractions")
            n1, d1, n2, d2 = map(int, re.search(r"(\d+)/(\d+) and (\d+)/(\d+)", fraction.prompt).groups())
            self.assertTrue(n1 == n2 or d1 == d2)
            a, b = Fraction(n1, d1), Fraction(n2, d2)
            self.assertEqual(fraction.answer, "<" if a < b else ">" if a > b else "=")
            question = ma.generate_question(3, random.Random(seed), "Perimeter and Area")
            structures.add(question.structure)
            if question.structure == "missing_side":
                perimeter, length = map(int, re.search(r"perimeter (\d+) units and length (\d+)", question.prompt).groups())
                self.assertEqual(2 * (length + int(question.answer)), perimeter)
            elif question.structure == "same_area":
                self.assertEqual(question.answer, "2 by 6")
                self.assertEqual(2 * 6, 3 * 4)
                self.assertNotEqual(2 * (2 + 6), 2 * (3 + 4))
            elif question.structure == "same_perimeter":
                self.assertEqual(question.answer, "3 by 7")
                self.assertEqual(2 * (3 + 7), 2 * (4 + 6))
                self.assertNotEqual(3 * 7, 4 * 6)
        self.assertEqual(structures, {"perimeter", "missing_side", "same_perimeter", "same_area"})

    def test_grade_two_unit_size_questions_measure_one_length_and_compare_counts(self):
        structures = set()
        for seed in range(400):
            question = ma.generate_question(2, random.Random(seed), "Compare Unit Sizes")
            self.assertEqual(question.standard, "2.MD.A.2")
            structures.add(question.structure)
            if question.structure == "unit_count":
                match = re.search(r"ribbon is (\d+) cm long.*each (\d+) cm long", question.prompt)
                self.assertIsNotNone(match)
                length, unit = map(int, match.groups())
                self.assertEqual(question.visual, ("ruler", length, "cm"))
                self.assertEqual(int(question.answer) * unit, length)
            else:
                match = re.search(r"spans (\d+) one-cm units or (\d+) (\d+)-cm units", question.prompt)
                self.assertIsNotNone(match)
                small_count, large_count, unit = map(int, match.groups())
                self.assertEqual(small_count, large_count * unit)
                self.assertGreater(small_count, large_count)
                self.assertEqual(question.answer, "one-cm units")
            self.assertEqual(sum(ma.answers_match(c, question.answer) for c in question.choices), 1)
        self.assertEqual(structures, {"unit_count", "compare_unit_counts"})

    def test_grade_two_three_digit_operations_include_regrouping_and_no_regrouping(self):
        structures = set()
        across_zero = False
        for seed in range(3000):
            question = ma.generate_question(2, random.Random(seed), "Add and Subtract to 1000")
            self.assertEqual(question.standard, "2.NBT.B.7")
            match = re.search(r"(\d+) ([+-]) (\d+) = \?", question.prompt)
            self.assertIsNotNone(match)
            a, operation, b = match.groups()
            a, b = int(a), int(b)
            self.assertTrue(100 <= a <= 999 and 100 <= b <= 999)
            answer = a + b if operation == "+" else a - b
            self.assertTrue(0 <= answer <= 1000)
            self.assertEqual(int(question.answer), answer)
            regroup = (a % 10 + b % 10 >= 10 or a % 100 + b % 100 >= 100
                       if operation == "+" else a % 10 < b % 10 or a % 100 < b % 100)
            self.assertEqual(question.structure, f"{'add' if operation == '+' else 'subtract'}_"
                                                 f"{'regroup' if regroup else 'no_regroup'}")
            structures.add(question.structure)
            across_zero |= operation == "-" and a // 10 % 10 == 0 and a % 10 < b % 10
            self.assertEqual(sum(ma.answers_match(c, question.answer) for c in question.choices), 1)
        self.assertEqual(structures, {"add_regroup", "add_no_regroup", "subtract_regroup", "subtract_no_regroup"})
        self.assertTrue(across_zero)

    def test_kindergarten_length_comparison_and_ten_complements_match_their_tags(self):
        complements = set()
        for seed in range(300):
            length = ma.generate_question(0, random.Random(seed), "Compare Lengths")
            self.assertEqual(length.standard, "K.MD.A.2")
            self.assertEqual(length.visual[0], "lengths")

            question = ma.generate_question(0, random.Random(seed), "Unknown Addend")
            self.assertEqual(question.standard, "K.OA.A.4")
            match = re.search(r"Dot has (\d+) eggs? and wants 10 eggs", question.prompt)
            self.assertIsNotNone(match)
            known = int(match.group(1))
            self.assertTrue(1 <= known <= 9)
            self.assertEqual(known + int(question.answer), 10)
            self.assertEqual(sum(ma.answers_match(c, question.answer) for c in question.choices), 1)
            complements.add(known)
        self.assertEqual(complements, set(range(1, 10)))

    def test_grade_one_addition_and_tens_subtraction_stay_in_scope(self):
        addition_types, subtraction_cases = set(), set()
        for seed in range(600):
            addition = ma.generate_question(1, random.Random(seed), "Add Within 100")
            match = re.match(r"Leo has (\d+) blocks and adds (\d+)\.", addition.prompt)
            self.assertIsNotNone(match)
            a, b = map(int, match.groups())
            self.assertTrue(10 <= a <= 99 and 0 <= a + b <= 100)
            self.assertTrue(b <= 9 or (b % 10 == 0 and 10 <= b <= 90))
            self.assertEqual(int(addition.answer), a + b)
            self.assertEqual(addition.visual, ("blocks", a // 10, a % 10))
            addition_types.add("one" if b < 10 else "tens")

            subtraction = ma.generate_question(1, random.Random(seed), "Subtract Tens")
            match = re.match(r"Leo has (\d+) safari sticks\. He takes away (\d+)\.", subtraction.prompt)
            self.assertIsNotNone(match)
            a, b = map(int, match.groups())
            self.assertTrue(10 <= b <= a <= 90 and a % 10 == b % 10 == 0)
            self.assertEqual(int(subtraction.answer), a - b)
            subtraction_cases.add((b == 10, a == b))
        self.assertEqual(addition_types, {"one", "tens"})
        self.assertTrue(any(ten for ten, _ in subtraction_cases))
        self.assertTrue(any(equal for _, equal in subtraction_cases))

    def test_grade_one_orders_three_lengths_and_compares_via_a_third(self):
        modes = set()
        for seed in range(150):
            question = ma.generate_question(1, random.Random(seed), "Order by Length")
            if question.visual:
                modes.add("order")
                kind, lengths = question.visual
                self.assertEqual(kind, "lengths")
                self.assertEqual(len(lengths), 3)
                self.assertEqual(question.answer, ", ".join(label for label, _ in sorted(lengths, key=lambda x: x[1])))
            else:
                modes.add("indirect")
                match = re.match(r"Track ([ABC]) is shorter than ([ABC])\. ([ABC]) is shorter than ([ABC])\.",
                                 question.prompt)
                self.assertIsNotNone(match)
                shorter, middle, repeated, longer = match.groups()
                self.assertEqual(middle, repeated)
                self.assertEqual(len({shorter, middle, longer}), 3)
                self.assertEqual(question.answer, shorter)
            self.assertEqual(sum(ma.answers_match(c, question.answer) for c in question.choices), 1)
        self.assertEqual(modes, {"order", "indirect"})

    def test_grade_one_graphs_ask_counts_totals_and_differences(self):
        modes, saw_zero = set(), False
        for seed in range(300):
            question = ma.generate_question(1, random.Random(seed), "Read Picture Data")
            kind, labels, values = question.visual
            self.assertEqual(kind, "bars")
            self.assertEqual(len(labels), 3)
            saw_zero |= 0 in values
            if "in all?" in question.prompt:
                modes.add("total")
                expected = sum(values)
            elif "more " in question.prompt:
                modes.add("comparison")
                match = re.search(r"more (\w+) than (\w+) ", question.prompt)
                self.assertIsNotNone(match)
                first, second = match.groups()
                expected = values[labels.index(first)] - values[labels.index(second)]
            else:
                modes.add("count")
                match = re.search(r"How many (\w+) are", question.prompt)
                self.assertIsNotNone(match)
                expected = values[labels.index(match.group(1))]
            self.assertEqual(int(question.answer), expected)
            self.assertEqual(sum(ma.answers_match(c, question.answer) for c in question.choices), 1)
        self.assertEqual(modes, {"count", "total", "comparison"})
        self.assertTrue(saw_zero)

    def test_grade_one_equal_shares_include_halves_fourths_and_quarters(self):
        answers, shapes = set(), set()
        for seed in range(300):
            question = ma.generate_question(1, random.Random(seed), "Halves and Fourths")
            answers.add(question.answer)
            if question.visual:
                kind, shape, parts, _ = question.visual
                self.assertEqual(kind, "parts")
                self.assertIn("equal shares", question.prompt)
                self.assertIn(parts, (2, 4))
                shapes.add(shape)
                if parts == 2:
                    self.assertIn(question.answer, ("halves", "one half"))
                else:
                    self.assertIn(question.answer, ("fourths", "quarters", "one fourth", "one quarter"))
            else:
                self.assertIn("same-size", question.prompt)
                self.assertEqual(question.answer, "fourths")
            self.assertEqual(sum(ma.answers_match(c, question.answer) for c in question.choices), 1)
        self.assertEqual(shapes, {"circle", "rectangle"})
        self.assertTrue({"halves", "fourths", "quarters", "one half", "one fourth", "one quarter"} <= answers)

    def test_every_grade_covers_all_common_core_clusters(self):
        for grade, skills in enumerate(CURRICULUM):
            covered = {".".join(s.standard.split(".")[1:3]) for s in skills}
            for cluster in REQUIRED_CLUSTERS[grade].split():
                self.assertIn(cluster, covered, f"{GRADE_PREFIXES[grade]}{cluster} has no skill")

    def test_skills_are_tagged_with_their_own_grade(self):
        for grade, skills in enumerate(CURRICULUM):
            names = [s.name for s in skills]
            self.assertEqual(len(names), len(set(names)), f"duplicate skill names in grade {grade}")
            for s in skills:
                self.assertTrue(s.standard.startswith(GRADE_PREFIXES[grade]), s)
                self.assertLessEqual(len(s.name), 28, s.name)
            self.assertEqual(ma.GRADE_STANDARDS[grade][names[0]], skills[0].standard)

    def test_kindergarten_classifies_both_plane_and_solid_shapes(self):
        examples = {}
        solids = {"cube", "sphere", "cone", "cylinder"}
        for seed in range(100):
            question = ma.generate_question(0, random.Random(seed), skill="Flat or Solid")
            kind, shape = question.visual
            expected = "solid" if shape in solids else "flat"
            self.assertEqual(question.answer, expected)
            self.assertEqual(kind, "solid" if shape in solids else "shape")
            examples[shape] = question.answer
        self.assertEqual(set(examples.values()), {"flat", "solid"})
        self.assertEqual(set(examples), solids | {"circle", "triangle", "square", "rectangle", "hexagon"})

    def test_grade_two_parity_practice_uses_groups_within_twenty(self):
        seen = set()
        for seed in range(300):
            question = ma.generate_question(2, random.Random(seed), skill="Odd and Even")
            kind, item, count = question.visual
            self.assertEqual((kind, item), ("count", "apple"))
            self.assertIn(count, range(1, 21))
            self.assertEqual(question.answer, "odd" if count % 2 else "even")
            self.assertIn(f"{count // 2} pair", question.explanation)
            self.assertIn("one is left" if count % 2 else "none is left", question.explanation)
            seen.add(count)
        self.assertEqual(seen, set(range(1, 21)))

    def test_grade_two_ten_hundred_changes_cover_boundary_and_regrouping(self):
        for start in (100, 101, 109, 190, 199, 200, 899, 900):
            for change in (10, 100):
                for direction in ("more", "less"):
                    with self.subTest(start=start, change=change, direction=direction):
                        rng = random.Random(3)
                        with patch.object(rng, "randint", return_value=start) as randint, \
                             patch.object(rng, "choice", side_effect=[change, direction]):
                            question = ma.generate_question(2, rng, "Ten or Hundred Change")
                        randint.assert_called_once_with(100, 900)
                        answer = start + (change if direction == "more" else -change)
                        self.assertEqual(question.answer, str(answer))
                        self.assertEqual(sum(ma.answers_match(c, question.answer) for c in question.choices), 1)
                        self.assertEqual(len(set(question.choices)), 4)
                        self.assertNotIn("Change only the chosen place", question.hint)
                        if change == 10 and start // 100 != answer // 100:
                            self.assertIn("ten tens", question.explanation.lower())
                            self.assertIn("hundred", question.hint)
                        if change == 100:
                            self.assertIn("tens and ones stay the same", question.hint)

    def test_grade_five_place_values_vary_and_are_mathematically_correct(self):
        units = {"thousands": 1000, "hundreds": 100, "tens": 10, "ones": 1,
                 "tenths": Fraction(1, 10), "hundredths": Fraction(1, 100),
                 "thousandths": Fraction(1, 1000)}
        seen_places, seen_digits, answers = set(), set(), set()
        for seed in range(300):
            question = ma.generate_question(5, random.Random(seed), skill="Place Value Decimals")
            match = re.fullmatch(r"What is the value of the (\w+) digit in (\d+\.\d{3})\?", question.prompt)
            if match is None:
                self.fail(question.prompt)
            place, text = match.groups()
            unit = units[place]
            digit = int(Fraction(text) / unit) % 10
            self.assertEqual(Fraction(question.answer), digit * unit)
            seen_places.add(place)
            seen_digits.add(digit)
            answers.add(question.answer)
        self.assertEqual(seen_places, set(units))
        self.assertEqual(seen_digits, set(range(10)))
        self.assertGreater(len(answers), 30)


class QuestionGenerationTests(unittest.TestCase):
    def test_every_skill_gives_four_unique_choices_with_one_correct(self):
        for grade, skills in enumerate(ma.GRADE_SKILLS):
            for skill in skills:
                for seed in range(SEEDS):
                    q = ma.generate_question(grade, random.Random(seed), skill=skill)
                    label = f"grade {grade} {skill} seed {seed}"
                    self.assertEqual(q.skill, skill, label)
                    self.assertEqual(q.world_id, ma.WORLDS[grade]["id"], label)
                    self.assertEqual(len(q.choices), ma.CHOICE_COUNT, label)
                    self.assertEqual(len({choice_key(c) for c in q.choices}), ma.CHOICE_COUNT, label)
                    matches = [c for c in q.choices if ma.answers_match(c, q.answer)]
                    self.assertEqual(len(matches), 1, label)
                    self.assertTrue(q.prompt and q.explanation and q.hint and q.standard, label)

    def test_question_text_limits_and_known_visuals(self):
        for grade, skills in enumerate(ma.GRADE_SKILLS):
            for skill in skills:
                for seed in range(SEEDS):
                    q = ma.generate_question(grade, random.Random(seed), skill=skill)
                    label = f"grade {grade} {skill} seed {seed}"
                    self.assertLessEqual(len(q.prompt), 150, label)
                    self.assertLessEqual(len(q.explanation), 110, label)
                    self.assertLessEqual(len(q.hint), 90, label)
                    if q.visual:
                        self.assertIn(q.visual[0], VISUAL_KINDS, label)

    def test_choices_follow_grade_level_rules(self):
        for grade, skills in enumerate(ma.GRADE_SKILLS):
            for skill in skills:
                for seed in range(SEEDS):
                    q = ma.generate_question(grade, random.Random(seed), skill=skill)
                    label = f"grade {grade} {skill} seed {seed}"
                    if grade < 3:
                        self.assertNotIn("/", q.prompt, label)
                    for choice in q.choices:
                        value = numeric_value(choice)
                        if grade < 6:
                            self.assertFalse(choice.lstrip().startswith(("-", "−")), f"{label}: {choice}")
                        if grade < 3:
                            self.assertNotIn("/", choice, f"{label}: {choice}")
                        if grade < 4 and "$" not in choice:
                            self.assertNotIn(".", choice, f"{label}: {choice}")
                        if grade < len(MAX_CHOICE) and value is not None:
                            self.assertLessEqual(abs(value), MAX_CHOICE[grade], f"{label}: {choice}")

    def test_successful_new_learner_explores_unpractised_skills(self):
        s = ma.MathSession(grade=3, seed=9)
        skills = ma.GRADE_SKILLS[3]
        seen = []
        for _ in range(len(skills)):
            seen.append(s.question.skill)
            s.submit(s.question.answer)
            if s.chapter_complete:
                s.start_next_chapter()
            else:
                s.next_question()
        self.assertEqual(sorted(seen), sorted(skills))

    def test_same_seed_gives_same_question(self):
        a = ma.generate_question(5, random.Random(42))
        b = ma.generate_question(5, random.Random(42))
        self.assertEqual(a, b)

    def test_nonlinear_question_keeps_distinct_linear_distractors_when_random_one_matches_a_fixed_one(self):
        question = ma.generate_question(8, random.Random(477), "Linear Vs Nonlinear")
        self.assertIn(question.answer, ("y = x²", "y = 1/x", "y = √x"))
        self.assertEqual(len(set(question.choices)), 4)
        self.assertEqual(sum(ma.answers_match(c, question.answer) for c in question.choices), 1)

    def test_invalid_grade_or_skill_raises(self):
        with self.assertRaises(ValueError):
            ma.generate_question(9)
        with self.assertRaises(ValueError):
            ma.generate_question(0, skill="Calculus")


class AnswerMatchingTests(unittest.TestCase):
    def test_equivalent_forms_match(self):
        self.assertTrue(ma.answers_match("2/4", "1/2"))
        self.assertTrue(ma.answers_match("0.50", "1/2"))
        self.assertTrue(ma.answers_match("−3", "-3"))
        self.assertTrue(ma.answers_match("$1.25", "1.25"))
        self.assertTrue(ma.answers_match("75¢", "75"))
        self.assertTrue(ma.answers_match("16π", "16pi"))
        self.assertTrue(ma.answers_match(" Circle ", "circle"))

    def test_different_answers_do_not_match(self):
        self.assertFalse(ma.answers_match("1/3", "1/2"))
        self.assertFalse(ma.answers_match("16π", "8π"))
        self.assertFalse(ma.answers_match("(1, 23)", "(12, 3)"))
        self.assertFalse(ma.answers_match("2 1/3", "21/3"))

    def test_mixed_numbers_and_thousands_separators(self):
        self.assertTrue(ma.answers_match("2 1/3", "7/3"))
        self.assertTrue(ma.answers_match("12,500", "12500"))


class SessionTests(unittest.TestCase):
    def test_missed_fluency_fact_gets_one_assisted_repeat_after_reload(self):
        for grade, level in ((1, 1), (2, 1), (2, 3)):
            with self.subTest(grade=grade, level=level):
                spec = ma.CATALOG[ma.skill_key(grade, "Add and Subtract 20")]
                selector = lambda grade, rng, now, recent: ma.Selection(spec, "Practice")
                learner = ma.LearnerProfile()
                learner.progress(spec.key).level = level
                session = ma.MathSession(grade=grade, seed=3, learner=learner, selector=selector)
                missed = session.question.mathematical_key
                self.assertEqual(session.submit(wrong_choice(session)), "retry")
                self.assertEqual(session.submit(session.question.answer), "correct")
                learner = ma.LearnerProfile.from_data(session.learner.to_data())
                resumed = ma.MathSession(grade=grade, seed=8, learner=learner, selector=selector)
                self.assertEqual(resumed.question.mathematical_key, missed)
                self.assertTrue(resumed.assisted)
                self.assertFalse(resumed.retention_question)
                self.assertEqual(resumed.selection_reason, "Assisted repeat: missed fact")
                self.assertEqual(resumed.submit(resumed.question.answer), "correct")
                progress = learner.progress(spec.key)
                self.assertFalse(progress.recent[-1].independent)
                self.assertEqual(len(progress.distinct_recent), 1)
                self.assertEqual(progress.independent_correct, 0)
                resumed.next_question()
                self.assertNotEqual(resumed.question.mathematical_key, missed)

    def test_fact_support_respects_excluded_facts_and_legacy_evidence(self):
        spec = ma.CATALOG[ma.skill_key(2, "Add and Subtract 20")]
        selector = lambda grade, rng, now, recent: ma.Selection(spec, "Practice")
        session = ma.MathSession(grade=2, seed=3, selector=selector)
        missed = session.question.mathematical_key
        session.submit(wrong_choice(session))
        session.submit(session.question.answer)
        saved = session.learner.to_data()
        learner = ma.LearnerProfile.from_data(saved)
        excluded = lambda grade, rng, now, recent: ma.Selection(
            spec, "Practice", excluded_mathematical_keys=(missed,))
        session = ma.MathSession(grade=2, seed=8, learner=learner, selector=excluded)
        self.assertFalse(session.assisted)
        self.assertNotEqual(session.selection_reason, "Assisted repeat: missed fact")
        learner = ma.LearnerProfile.from_data(saved)
        learner.progress(spec.key).recent[-1].mathematical_key = ""
        session = ma.MathSession(grade=2, seed=8, learner=learner, selector=selector)
        self.assertFalse(session.assisted)
        self.assertNotEqual(session.selection_reason, "Assisted repeat: missed fact")

    def test_revealed_fluency_fact_repeat_stays_assisted_and_is_not_repeated_forever(self):
        spec = ma.CATALOG[ma.skill_key(2, "Add and Subtract 20")]
        session = ma.MathSession(grade=2, seed=3,
                                 selector=lambda grade, rng, now, recent: ma.Selection(spec, "Practice"))
        missed = session.question.mathematical_key
        wrong = [choice for choice in session.question.choices
                 if not ma.answers_match(choice, session.question.answer)]
        self.assertEqual(session.submit(wrong[0]), "retry")
        self.assertEqual(session.submit(wrong[1]), "reveal")
        session.next_question()
        self.assertEqual(session.question.mathematical_key, missed)
        self.assertTrue(session.assisted)
        wrong = [choice for choice in session.question.choices
                 if not ma.answers_match(choice, session.question.answer)]
        session.submit(wrong[0])
        session.submit(wrong[1])
        session.next_question()
        self.assertNotEqual(session.question.mathematical_key, missed)

    def test_fact_support_does_not_replace_lesson_checks_or_due_review(self):
        spec = ma.CATALOG[ma.skill_key(2, "Add and Subtract 20")]
        learner = ma.LearnerProfile()
        progress = learner.progress(spec.key)
        progress.level = 2
        selector = lambda grade, rng, now, recent: ma.Selection(spec, "Practice")
        session = ma.MathSession(grade=2, seed=3, learner=learner, selector=selector)
        missed = session.question.mathematical_key
        session.submit(wrong_choice(session))
        session.start_arithmetic_practice((), ())
        self.assertNotEqual(session.question.mathematical_key, missed)
        self.assertFalse(session.assisted)
        self.assertEqual(session.selection_reason, "After lesson")
        with patch.object(type(progress), "is_retention", return_value=True):
            session.next_question()
        self.assertFalse(session.assisted)
        self.assertNotEqual(session.question.mathematical_key, missed)
        self.assertTrue(session.retention_question)

    def test_station_route_changes_cargo_only_after_correct_answers(self):
        route_keys = {}
        for route, first, second, cargoes, deliveries in (
                ("bakery", "bakery", "library", (44, 25, 38, 20, 30, 0), (19, 18)),
                ("library", "library", "bakery", (44, 26, 39, 20, 30, 0), (18, 19))):
            with self.subTest(route=route):
                s = ma.MathSession(grade=2, seed=3, mission_route=route)
                self.assertIn(f"{first} first", s.story_line)
                self.assertFalse(s.retention_question)
                wrong = [c for c in s.question.choices if not ma.answers_match(c, s.question.answer)]
                self.assertEqual(s.submit(wrong[0]), "retry")
                self.assertEqual(s.submit(wrong[1]), "reveal")
                self.assertEqual((s.mission.cargo, s.story_progress), (28, 0))
                original_key = s.question.mathematical_key
                s.next_question()
                self.assertEqual(s.question.mathematical_key, original_key)
                self.assertTrue(s.assisted)
                route_keys[route] = []
                for index, cargo in enumerate(cargoes):
                    route_keys[route].append(s.question.mathematical_key)
                    if index in (1, 3):
                        stop, amount = (first, deliveries[0]) if index == 1 else (second, deliveries[1])
                        self.assertIn(f"Deliver {amount} to the {stop}", s.question.prompt)
                        self.assertEqual(int(s.question.answer), cargo)
                    self.assertEqual(s.submit(s.question.answer), "correct")
                    self.assertEqual((s.mission.cargo, s.story_progress), (cargo, index + 1))
                    if index == 0:
                        self.assertEqual((s.last_stars, s.chapter_first_try), (ma.STARS_SECOND_TRY, 0))
                    if index == 1:
                        self.assertIn(f"{first} receives {deliveries[0]}", s.story_line)
                    if index == 3:
                        self.assertIn(f"{second} receives {deliveries[1]}", s.story_line)
                    if index < 5:
                        s.next_question()
                self.assertTrue(s.chapter_complete)
                self.assertEqual((s.chapter_first_try, s.chapter_stars), (5, 5 * ma.STARS_FIRST_TRY + ma.STARS_SECOND_TRY))
                progress = s.learner.progress("2:One-Step Word Problems")
                self.assertEqual((progress.questions, progress.first_correct, progress.independent_correct), (7, 6, 5))
                self.assertTrue(progress.recent[1].assisted)
                self.assertFalse(any(item.retention for item in progress.recent))
                s.start_next_chapter()
                self.assertEqual((s.mission.cargo, s.story_progress), (28, 0))
        for index in (0, 4, 5):
            self.assertEqual(route_keys["bakery"][index], route_keys["library"][index])
        for index in (1, 2, 3):
            self.assertNotEqual(route_keys["bakery"][index], route_keys["library"][index])

    def test_station_mission_rejects_invalid_routes_and_other_grades(self):
        for kwargs in ({"grade": 2, "mission_route": "unknown"},
                       {"grade": 1, "mission_route": "bakery"},
                       {"grade": 2, "mission_route": "bakery", "location_id": "2:1"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                ma.MathSession(**kwargs)

    def test_station_load_choices_change_cargo_and_survive_checkpoints(self):
        for route, load, cargoes in (
                ("bakery", 12, (40, 21, 34, 16, 30, 0)),
                ("library", 12, (40, 22, 35, 16, 30, 0)),
                ("bakery", 16, (44, 25, 38, 20, 30, 0)),
                ("library", 16, (44, 26, 39, 20, 30, 0))):
            with self.subTest(route=route, load=load):
                s = ma.MathSession(grade=2, seed=3, mission_route=route, mission_load=load)
                self.assertEqual(s.question.answer, str(28 + load))
                for index, cargo in enumerate(cargoes):
                    wrong = wrong_choice(s)
                    self.assertEqual(s.submit(wrong), "retry")
                    checkpoint = s.station_checkpoint()
                    s = ma.MathSession.resume_station(checkpoint, s.learner)
                    self.assertEqual(s.mission.initial_load, load)
                    if index == 4:
                        self.assertEqual(int(s.question.answer), 14 if load == 12 else 10)
                    self.assertEqual(s.submit(s.question.answer), "correct")
                    self.assertEqual(s.mission.cargo, cargo)
                    s = ma.MathSession.resume_station(s.station_checkpoint(), s.learner) if index < 5 else s
                    if index < 5:
                        s.next_question()
                self.assertTrue(s.chapter_complete)
                s.start_next_chapter()
                self.assertEqual(s.mission.initial_load, load)

    def test_station_load_rejects_invalid_values_and_legacy_checkpoint_defaults(self):
        for load in (True, False, 13, 0, "12", 12.0, None):
            with self.subTest(load=load), self.assertRaises(ValueError):
                ma.MathSession(grade=2, mission_route="bakery", mission_load=load)
        s = ma.MathSession(grade=2, seed=3, mission_route="bakery")
        for solved in (False, True):
            if solved:
                s.submit(s.question.answer)
            old = s.station_checkpoint()
            old["version"] = 1
            del old["initial_load"]
            restored = ma.MathSession.resume_station(old, s.learner)
            self.assertEqual(restored.mission.initial_load, 16)
            self.assertEqual(restored.mission.cargo, 44 if solved else 28)
            self.assertEqual(restored.solved, solved)

    def test_station_hint_without_reveal_keeps_first_try_star_rules(self):
        s = ma.MathSession(grade=2, seed=3, mission_route="bakery")
        s.use_hint(kind="hint_requested")
        self.assertEqual(s.submit(s.question.answer), "correct")
        self.assertEqual((s.last_stars, s.chapter_first_try), (ma.STARS_FIRST_TRY, 1))
        self.assertTrue(s.learner.progress("2:One-Step Word Problems").recent[-1].assisted)

    def test_station_checkpoint_preserves_partial_attempt_and_solved_step(self):
        s = ma.MathSession(grade=2, seed=3, mission_route="library")
        s.use_hint(kind="hint_requested")
        wrong = next(choice for choice in s.question.choices if not ma.answers_match(choice, s.question.answer))
        self.assertEqual(s.submit(wrong), "retry")
        original_id = s.question_id
        activities = len(s.learner.progress("2:One-Step Word Problems").activities)
        restored = ma.MathSession.resume_station(s.station_checkpoint(), s.learner)
        self.assertEqual((restored.question_id, restored.mission.cargo, restored.tries_left),
                         (original_id, 28, 1))
        self.assertTrue(restored.assisted)
        self.assertIn(wrong, restored.wrong_choices)
        self.assertEqual(len(restored.learner.progress("2:One-Step Word Problems").activities), activities)
        self.assertEqual(restored.submit(restored.question.answer), "correct")
        self.assertEqual((restored.mission.cargo, restored.last_stars), (44, ma.STARS_SECOND_TRY))
        solved = ma.MathSession.resume_station(restored.station_checkpoint(), restored.learner)
        self.assertTrue(solved.solved)
        self.assertEqual(solved.submit(solved.question.answer), "ignored")
        solved.next_question()
        self.assertIn("Deliver 18 to the library", solved.question.prompt)
        self.assertEqual(solved.mission.cargo, 44)

    def test_station_checkpoint_restores_revealed_step_as_assisted(self):
        s = ma.MathSession(grade=2, seed=3, mission_route="bakery", mission_load=12)
        wrong = [choice for choice in s.question.choices if not ma.answers_match(choice, s.question.answer)]
        for choice in wrong[:2]:
            s.submit(choice)
        restored = ma.MathSession.resume_station(s.station_checkpoint(), s.learner)
        self.assertTrue(restored.revealed)
        self.assertEqual(restored.mission.cargo, 28)
        restored.next_question()
        self.assertTrue(restored.assisted and restored.mission_answer_exposed)
        self.assertEqual(restored.submit(restored.question.answer), "correct")
        self.assertEqual((restored.last_stars, restored.chapter_first_try), (ma.STARS_SECOND_TRY, 0))

    def test_station_old_retry_does_not_invent_first_attempt_evidence(self):
        from learning import HISTORY_LIMIT, RECENT_LIMIT

        for intervening in (RECENT_LIMIT, RECENT_LIMIT + HISTORY_LIMIT):
            for reveal in (False, True):
                with self.subTest(intervening=intervening, reveal=reveal):
                    session = ma.MathSession(grade=2, seed=3, mission_route="bakery")
                    question = session.question
                    wrong = [c for c in question.choices if not ma.answers_match(c, question.answer)]
                    session.submit(wrong[0])
                    checkpoint = session.station_checkpoint()
                    key = ma.skill_key(2, question.skill)
                    for index in range(intervening):
                        session.learner.record(
                            key, f"intervening-{index}", timestamp=1000 + index,
                            prompt=question.prompt, solution=question.answer, explanation=question.explanation,
                            difficulty=question.difficulty, representation=question.representation,
                            structure=question.structure, fingerprint=question.fingerprint,
                            mathematical_key=question.mathematical_key, assisted=True, retention=False,
                            answer=question.answer, correct=True, seconds=1, finished=True)
                    progress = session.learner.progress(key)
                    self.assertEqual(any(e.question_id == session.question_id for e in progress.history),
                                     intervening == RECENT_LIMIT)
                    counts = (progress.attempts, progress.first_correct, progress.independent_correct)
                    restored = ma.MathSession.resume_station(checkpoint, session.learner)
                    self.assertTrue(restored.mission_evidence_unavailable)
                    self.assertEqual(restored.question_id, session.question_id)
                    self.assertEqual(restored.submit(wrong[1] if reveal else question.answer),
                                     "reveal" if reveal else "correct")
                    self.assertEqual((progress.attempts, progress.first_correct, progress.independent_correct), counts)
                    if reveal:
                        restored = ma.MathSession.resume_station(restored.station_checkpoint(), session.learner)
                        restored.next_question()
                        self.assertTrue(restored.mission_answer_exposed)
                        self.assertEqual(restored.submit(restored.question.answer), "correct")
                    self.assertEqual((restored.last_stars, restored.chapter_first_try), (ma.STARS_SECOND_TRY, 0))

    def test_first_try_earns_three_stars_and_advances_story(self):
        s = ma.MathSession(grade=2, seed=1)
        self.assertEqual(s.submit(s.question.answer), "correct")
        self.assertEqual((s.last_stars, s.total_stars, s.story_progress), (ma.STARS_FIRST_TRY, 3, 1))
        self.assertEqual(s.story_line, s.world["beats"][0])

    def test_second_try_earns_one_star(self):
        s = ma.MathSession(grade=4, seed=2)
        self.assertEqual(s.submit(wrong_choice(s)), "retry")
        self.assertEqual(s.submit(s.question.answer), "correct")
        self.assertEqual(s.last_stars, ma.STARS_SECOND_TRY)
        self.assertEqual(s.streak, 1)

    def test_two_misses_reveal_without_advancing_story(self):
        s = ma.MathSession(grade=6, seed=3)
        wrong = [c for c in s.question.choices if not ma.answers_match(c, s.question.answer)]
        self.assertEqual(s.submit(wrong[0]), "retry")
        self.assertEqual(s.submit(wrong[1]), "reveal")
        self.assertTrue(s.revealed and s.solved)
        self.assertEqual((s.story_progress, s.total_stars, s.streak), (0, 0, 0))

    def test_repeat_or_late_submissions_are_ignored(self):
        s = ma.MathSession(grade=1, seed=4)
        wrong = wrong_choice(s)
        s.submit(wrong)
        self.assertEqual(s.submit(wrong), "ignored")
        self.assertEqual(s.attempts, 1)
        s.submit(s.question.answer)
        self.assertEqual(s.submit(s.question.answer), "ignored")

    def test_chapter_completes_after_six_answers_then_resets(self):
        s = ma.MathSession(grade=8, seed=5)
        for _ in range(ma.QUESTIONS_PER_CHAPTER):
            self.assertEqual(s.submit(s.question.answer), "correct")
            s.next_question()
        self.assertTrue(s.chapter_complete)
        self.assertEqual(s.chapter_rating, 3)
        self.assertEqual(s.submit(s.question.answer), "ignored")
        s.start_next_chapter()
        self.assertEqual((s.chapter, s.story_progress, s.chapter_stars), (2, 0, 0))
        self.assertEqual(s.total_stars, ma.QUESTIONS_PER_CHAPTER * ma.STARS_FIRST_TRY)

    def test_set_grade_resets_progress(self):
        s = ma.MathSession(grade=3, seed=6)
        s.submit(s.question.answer)
        s.set_grade(7)
        self.assertEqual((s.grade, s.total_stars, s.story_progress, s.chapter), (7, 0, 0, 1))
        self.assertEqual(s.question.grade, 7)
        with self.assertRaises(ValueError):
            s.set_grade(12)


if __name__ == "__main__":
    unittest.main()
