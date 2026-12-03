from dataclasses import replace
from fractions import Fraction
import unittest
from unittest.mock import patch

from curriculum.assessment_validation import validate
from curriculum.assessments import (
    BINDINGS, PARAMETER_STAGES, binding_for, build, difficulty_level, mathematical_key, parameter_pool, source_fingerprint,
)
from course_progress import task_fingerprint
from curriculum.course import Response, Task, check, load_course
from curriculum.domain_assessments import SPECS
from curriculum.domain_models import DomainCertificate, DomainStep
from curriculum.math_engine import MathematicalEngine
from curriculum.quality import witness, witness_is_constructible
from curriculum.skill_engine import SkillEngine


class DomainModelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.math = MathematicalEngine()

    def test_exact_statistics_and_odd_even_median_of_halves(self) -> None:
        for data, median, q1, q3 in (
            ((1, 2, 3, 7, 9), 3, Fraction(3, 2), 8),
            ((1, 2, 3, 7, 9, 12), 5, 2, 9),
            ((0, 0, 1, 1, 2, 3, 4, 6), Fraction(3, 2), Fraction(1, 2), Fraction(7, 2)),
        ):
            proof = self.math.summarize(data)
            self.assertEqual((proof.results[3], proof.results[6], proof.results[7]), (median, q1, q3))
            self.assertTrue(self.math.verify(proof))
        proof = self.math.summarize((Fraction(-1, 2), 0, 0, Fraction(1, 2)))
        self.assertEqual(proof.claims["mean"], 0)
        self.assertEqual(proof.claims["mad"], Fraction(1, 4))

    def test_uniform_pairs_not_uniform_sums_and_zero_frequency_categories(self) -> None:
        proof = self.math.sample_space(3, 3, 4)
        self.assertEqual(proof.results, (3, 9, Fraction(1, 3)))
        self.assertEqual(proof.claims["probability"], Fraction(1, 3))
        self.assertEqual([step.values[:2] for step in proof.steps[:-1] if step.values[2]],
                         [(Fraction(3), Fraction(1)), (Fraction(2), Fraction(2)), (Fraction(1), Fraction(3))])
        self.assertEqual(self.math.sample_space(2, 3, 6).results, (0, 6, 0))
        self.assertEqual(self.math.frequency_model((0, 2, 3)).results, (5, 0, Fraction(2, 5), Fraction(3, 5)))

    def test_affine_composition_fractional_packing_and_exact_geometry(self) -> None:
        image = self.math.affine_image(((2, 2), (4, 2), (2, 4)),
                                       (0, Fraction(-1, 2), 2, Fraction(1, 2), 0, -2))
        self.assertEqual(image.results, (1, -1, 1, 0, 0, -1))
        prism = self.math.prism(Fraction(3, 2), 1, Fraction(1, 2), Fraction(1, 2))
        self.assertEqual(prism.results[:3], (Fraction(3, 4), Fraction(11, 2), 6))
        circle = self.math.circular_measurements(3, 4)
        self.assertEqual(circle.results, (6, 9, 36, 12, 36))
        distance = self.math.exact_distance((3, -2), (-3, 6))
        self.assertEqual(distance.results, (6, 8, 100, 10))
        self.assertIn("nonnegative", self.math.explain(distance)[-1].statement)

    def test_invalid_inputs_and_unsupported_irrational_distance_are_explicit(self) -> None:
        with self.assertRaises(ValueError):
            self.math.summarize((1, 2, 3, True))
        with self.assertRaises(ValueError):
            self.math.frequency_model((0, 0))
        with self.assertRaises(ValueError):
            self.math.prism(1, 1, 1, Fraction(2, 3))
        with self.assertRaises(ValueError):
            self.math.affine_image(((0, 0),), (1, 1, 0, 2, 2, 0))
        with self.assertRaisesRegex(ValueError, "rational square root"):
            self.math.exact_distance((0, 0), (1, 1))

    def test_exact_unit_factors_preserve_system_dimension_and_direction(self) -> None:
        for amount, source, target, expected in (
            (Fraction(3, 2), 3, 2, 150), (450, 2, 3, Fraction(9, 2)),
            (2, 8, 5, 126720), (3, 12, 11, 48), (Fraction(3, 4), 17, 16, 45),
            (Fraction(5, 2), 10, 9, 2500), (250, 13, 14, Fraction(1, 4)),
        ):
            proof = self.math.convert_units(amount, source, target)
            self.assertEqual(proof.claims["converted"], expected)
            self.assertEqual(self.math.convert_units(proof.results[1], target, source).results[1], amount)
        for args in ((1, 3, 10), (1, 3, 6), (1, True, 2), (-1, 3, 2), (1, 99, 2)):
            with self.assertRaises(ValueError):
                self.math.convert_units(*args)

    def test_ratio_order_parts_and_proportional_outputs_are_distinct(self) -> None:
        ratio = self.math.ratio_model(8, 12)
        self.assertEqual(ratio.results, (2, 3, 20, Fraction(2, 5), Fraction(3, 5)))
        self.assertEqual(self.math.ratio_model(12, 8).results[:2], (3, 2))
        proof = self.math.proportional_model(Fraction(2, 3), Fraction(3, 4), (0, 1, 4))
        self.assertEqual(proof.results, (Fraction(9, 8), 0, Fraction(9, 8), Fraction(9, 2)))
        with self.assertRaises(ValueError):
            self.math.proportional_model(0, 1, (1,))

    def test_proportionality_checks_origin_and_does_not_confuse_equal_differences(self) -> None:
        for points, fits in (
            (((0, 0), (2, 3), (4, 6)), 1),
            (((0, 1), (2, 3), (4, 6)), 0),
            (((1, 3), (2, 5), (3, 7)), 0),
            (((-2, 3), (0, 0), (2, -3)), 1),
        ):
            self.assertEqual(self.math.test_proportion(points).claims["fits_proportion"], fits)
        with self.assertRaises(ValueError):
            self.math.test_proportion(((0, 0), (0, 0)))

    def test_percentages_use_original_base_and_recover_it_by_division(self) -> None:
        self.assertEqual(self.math.percent_model(80, -25).results, (80, -20, 60, Fraction(3, 4)))
        recovered = self.math.percent_model(60, -25, 1)
        self.assertEqual(recovered.claims["base"], 80)
        self.assertIn("60", self.math.explain(recovered)[2].statement)
        self.assertEqual(self.math.percent_model(20, 25, 2).claims["base"], 80)
        self.assertEqual(self.math.percent_model(40, 125).claims["change"], 50)
        self.assertEqual(self.math.percent_model(40, -100).claims["final"], 0)
        for args in ((0, -100, 1), (20, 0, 2), (20, -25, 2), (20, -101, 0), (1, 10, True)):
            with self.assertRaises(ValueError):
                self.math.percent_model(*args)

    def test_inequality_sign_reversal_strictness_and_fractional_boundaries(self) -> None:
        for relation, code, direction, included in (
            ("<", 2, 1, 0), ("<=", 3, 1, 1), (">", 0, -1, 0), (">=", 1, -1, 1),
        ):
            proof = self.math.solve_inequality(-2, 1, 7, relation)
            self.assertEqual(proof.results, (-3, code, direction, included))
            self.assertIn("reverse", self.math.explain(proof)[1].statement)
            boundary = proof.claims["boundary"]
            original = {"<": lambda v: v < 7, "<=": lambda v: v <= 7,
                        ">": lambda v: v > 7, ">=": lambda v: v >= 7}[relation]
            for value in (boundary-1, boundary-Fraction(1, 1000), boundary,
                          boundary+Fraction(1, 1000), boundary+1):
                represented = value < boundary if direction < 0 else value > boundary
                represented |= bool(included and value == boundary)
                self.assertEqual(original(-2*value+1), represented)
        positive = self.math.solve_inequality(Fraction(2, 3), -1, 0, "<=")
        self.assertEqual(positive.results, (Fraction(3, 2), 1, -1, 1))
        with self.assertRaises(ValueError):
            self.math.solve_inequality(0, 1, 2, "<")
        with self.assertRaises(ValueError):
            self.math.solve_inequality(1, 0, 2, "=")

    def test_root_bounds_use_exact_midpoint_powers_and_signed_cube_order(self) -> None:
        for value, degree, places, expected in (
            (2, 2, 2, (Fraction(141, 100), Fraction(71, 50), Fraction(141, 100))),
            (Fraction(32, 5), 2, 0, (2, 3, 3)),
            (Fraction(9, 4), 2, 0, (1, 2, 2)),
            (Fraction(-27, 8), 3, 0, (-2, -1, -2)),
            (-2, 3, 2, (Fraction(-63, 50), Fraction(-5, 4), Fraction(-63, 50))),
            (Fraction(9999, 100), 2, 1, (Fraction(99, 10), 10, 10)),
            (0, 2, 3, (0, 0, 0)),
            (8, 3, 2, (2, 2, 2)),
        ):
            with self.subTest(value=value, degree=degree, places=places):
                proof = self.math.root_bounds(value, degree, places)
                self.assertEqual(proof.results, expected)
                self.assertTrue(self.math.verify(proof))
                self.assertIn("midpoint", self.math.explain(proof)[-1].statement)
        # A rational root need not lie on a finite decimal grid.
        third = self.math.root_bounds(Fraction(1, 9), 2, 3)
        self.assertLess(third.claims["lower"], Fraction(1, 3))
        self.assertGreater(third.claims["upper"], Fraction(1, 3))
        proof = self.math.root_bounds(Fraction(32, 5), 2, 0)
        wrong = replace(proof, results=(Fraction(2), Fraction(3), Fraction(2)),
                        steps=(proof.steps[0], DomainStep("root.round", (Fraction(5, 2), Fraction(25, 4), Fraction(2)))))
        self.assertFalse(self.math.verify(wrong))
        for args in ((-1, 2, 1), (2, 4, 1), (2, True, 1), (2, 2, True), (2, 2, 4)):
            with self.assertRaises(ValueError):
                self.math.root_bounds(*args)

    def test_power_roots_are_complete_and_do_not_confuse_principal_root_with_solutions(self) -> None:
        for value, degree, expected in (
            (Fraction(1, 9), 2, (Fraction(-1, 3), Fraction(1, 3))),
            (Fraction(-8, 27), 3, (Fraction(-2, 3),)),
            (0, 2, (0,)), (0, 3, (0,)), (125, 3, (5,)),
        ):
            proof = self.math.power_roots(value, degree)
            self.assertEqual(proof.results, expected)
            self.assertTrue(self.math.verify(proof))
        proof = self.math.power_roots(9)
        missing_negative = replace(proof, results=(Fraction(3),),
                                   steps=(proof.steps[0], DomainStep("power.real_solutions", (Fraction(3),))))
        self.assertFalse(self.math.verify(missing_negative))
        self.assertIn("Both signs", self.math.explain(proof)[-1].statement)
        for value, degree in ((2, 2), (2, 3), (-1, 2), (9, True)):
            with self.assertRaises(ValueError):
                self.math.power_roots(value, degree)

    def test_verifier_rejects_forged_results_omitted_steps_and_wrong_intermediates(self) -> None:
        proofs = (
            self.math.summarize((0, 1, 1, 4, 6)), self.math.frequency_model((2, 3, 4)),
            self.math.sample_space(2, 3, 4), self.math.affine_image(((2, 3),), (0, -1, 2, 1, 0, -2)),
            self.math.plane_measurements(3, 4), self.math.prism(2, 3, 4, 1),
            self.math.circular_measurements(3, 4), self.math.exact_distance((0, 0), (3, 4)),
            self.math.convert_units(Fraction(3, 2), 3, 2), self.math.ratio_model(8, 12),
            self.math.proportional_model(3, 7, (0, 1, 6)),
            self.math.test_proportion(((0, 1), (1, 3), (2, 5))), self.math.percent_model(60, -25, 1),
            self.math.solve_inequality(-2, 1, 7, "<="),
            self.math.root_bounds(2, 2, 2), self.math.power_roots(Fraction(9, 4)),
        )
        for proof in proofs:
            for corrupted in (
                replace(proof, results=(proof.results[0]+1, *proof.results[1:])),
                replace(proof, steps=proof.steps[:-1]),
                replace(proof, steps=(DomainStep(proof.steps[0].rule, (Fraction(999),)), *proof.steps[1:])),
                replace(proof, steps=(None,)),
                replace(proof, steps=None),
            ):
                with self.subTest(kind=proof.kind):
                    self.assertFalse(self.math.verify(corrupted))
                    with self.assertRaisesRegex(ValueError, "unverified"):
                        self.math.explain(corrupted)


class DomainAssessmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lessons = {lesson.id: lesson for lesson in load_course()}

    def test_complete_finite_batch_is_constructible_checked_and_grade_bounded(self) -> None:
        for key in SPECS:
            lesson = self.lessons[key]
            self.assertIsNotNone(binding_for(lesson), key)
            pool = parameter_pool(key)
            binding = BINDINGS[key]
            identities = {mathematical_key(binding.family, p) for p in pool}
            self.assertEqual(len(pool), len(identities))
            self.assertTrue(identities.isdisjoint(mathematical_key(binding.family, p) for p in binding.excluded))
            for p in pool:
                self.assertIn(difficulty_level(binding.family, p), (1, 2, 3))
                for stage in PARAMETER_STAGES:
                    with self.subTest(lesson=key, parameters=p, stage=stage):
                        form = build(lesson, stage, p)
                        self.assertTrue(witness_is_constructible(form.task, witness(form.task)))

    def test_same_count_wrong_event_membership_fails_and_generator_is_not_trusted(self) -> None:
        lesson = self.lessons["7.SP.C.8a"]
        form = build(lesson, "independent", (2, 3, 3, 0))
        response = witness(form.task)
        marked = next(iter(response.cells))
        blank = next((x, y) for y in range(form.task.rows) for x in range(form.task.columns)
                     if (x, y) not in response.cells)
        response.cells[blank] = response.cells.pop(marked)
        self.assertFalse(check(form.task, response))
        cells = list(form.task.cell_targets)
        i, j = marked[1]*form.task.columns+marked[0], blank[1]*form.task.columns+blank[0]
        cells[i], cells[j] = cells[j], cells[i]
        with self.assertRaisesRegex(ValueError, "Independent mathematics"):
            validate(replace(form, task=replace(form.task, cell_targets=tuple(cells))))
        certificate = form.certificate
        assert isinstance(certificate, DomainCertificate)
        forged = replace(certificate, results=(Fraction(999), *certificate.results[1:]))
        with patch("curriculum.domain_assessments.derive", return_value=forged):
            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                build(lesson, "application", form.parameters)

    def test_root_practice_requires_both_solutions_and_distinguishes_bounds_from_estimates(self) -> None:
        power_pool = parameter_pool("8.EE.A.2")
        square_parameters = next(p for p in power_pool if Fraction(p[0], p[1]) == 2 and p[2] == 2)
        cube_parameters = next(p for p in power_pool if Fraction(p[0], p[1]) == 2 and p[2] == 3)
        square = build(self.lessons["8.EE.A.2"], "independent", square_parameters)
        self.assertTrue(check(square.task, Response(entries=["2", "-2", "2"])))
        self.assertFalse(check(square.task, Response(entries=["-2", "-2", "2"])))
        self.assertFalse(check(square.task, Response(entries=["2", "2", "2"])))
        cube = build(self.lessons["8.EE.A.2"], "application", cube_parameters)
        self.assertTrue(check(cube.task, Response(entries=["2"])))
        self.assertFalse(check(cube.task, Response(entries=["-2"])))
        lesson = self.lessons["8.NS.A.2"]
        brackets = build(lesson, "independent", (3, 2))
        self.assertTrue(check(brackets.task, Response(entries=["1.73", "1.74", "1.73"])))
        self.assertFalse(check(brackets.task, Response(entries=["1.7", "1.8", "1.73"])))
        perimeter = build(lesson, "application", (3, 2))
        self.assertTrue(check(perimeter.task, Response(entries=["6.92", "6.96", "1.73"])))
        plotted = build(lesson, "application", (3, 1))
        self.assertTrue(check(plotted.task, Response(positions=[Fraction(17, 10)])))
        self.assertFalse(check(plotted.task, Response(positions=[Fraction(3)])))
        for form, task in (
            (square, replace(square.task, answers=("2", "2", "2"))),
            (brackets, replace(brackets.task, answers=("1.7", "1.8", "1.73"))),
            (plotted, replace(plotted.task, values=(Fraction(18, 10),))),
            (perimeter, replace(perimeter.task, answers=("6.92", "6.92", "1.73"))),
        ):
            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                validate(replace(form, task=task))

    def test_any_valid_area_construction_but_whole_corresponding_transformed_image(self) -> None:
        lesson = self.lessons["6.G.A.3"]
        p = next(p for p in parameter_pool(lesson.id) if p[0]*p[1] == 16)
        form = build(lesson, "independent", p)
        alternative = Response(points=[(-1, -4), (1, -4), (1, 4), (-1, 4)])
        self.assertTrue(check(form.task, alternative))
        image = build(self.lessons["8.G.A.4"], "independent", (7, 2, 2, 2, 2))
        correct = witness(image.task)
        self.assertTrue(check(image.task, correct))
        self.assertFalse(check(image.task, Response(points=correct.points[:1])))
        self.assertFalse(check(image.task, Response(points=list(reversed(correct.points)))))
        with self.assertRaisesRegex(ValueError, "Independent mathematics"):
            validate(replace(image, task=replace(image.task, reference_points=((0, 0), (2, 0), (0, 2)))))

    def test_replay_review_pins_and_cosmetic_or_scaled_duplicates(self) -> None:
        engine = SkillEngine(tuple(self.lessons[key] for key in SPECS))
        for key in SPECS:
            challenge = engine.generate(key, "independent", seed=17)
            assert challenge is not None
            self.assertEqual(engine.replay(engine.reference(challenge)), challenge)
            self.assertTrue(engine.explain(challenge))
        for family, first, second in (
            ("data_summary", (1, 2, 2, 3, 4, 5), (5, 4, 3, 2, 2, 1)),
            ("frequency_count", (2, 3, 4), (4, 2, 3)),
            ("empirical_probability", (1, 2, 3), (2, 4, 6)),
            ("compound_event", (2, 3, 4, 0), (3, 2, 4, 0)),
            ("rectangle_construction", (2, 8), (4, 4)),
        ):
            self.assertEqual(mathematical_key(family, first), mathematical_key(family, second))
        lesson = self.lessons["8.G.A.3"]
        self.assertIsNone(binding_for(replace(lesson, worked=lesson.worked + " Revised.")))

    def test_difficulty_bands_follow_sample_size_products_fractions_and_composition(self) -> None:
        cases = (
            ("data_summary", (0, 0, 1, 2, 4, 4), 1),
            ("data_summary", (0, 1, 1, 2, 3, 4, 5), 2),
            ("data_summary", (0, 1, 1, 2, 3, 4, 4, 5, 7), 3),
            ("compound_event", (3, 3, 4, 0), 1),
            ("compound_event", (3, 3, 4, 1), 2),
            ("compound_event", (4, 5, 4, 0), 3),
            ("prism_volume", (2, 4, 6, 2), 1),
            ("prism_volume", (3, 4, 5, 2), 2),
            ("prism_volume", (2, 4, 5, 3), 3),
            ("similar_image", (5, 0, 0, 2, 2), 1),
            ("similar_image", (6, 0, 0, 2, 2), 2),
            ("similar_image", (7, 0, 0, 2, 2), 3),
        )
        for family, parameters, expected in cases:
            self.assertEqual(difficulty_level(family, parameters), expected)

    def test_event_grid_schema_rejects_ambiguous_or_inconsistent_labels(self) -> None:
        raw = dict(kind="tiles", prompt="Mark the event.", hint="Use labels.", explanation="Check pairs.",
                   columns=2, rows=2, counts=[2], cell_targets=[0, 1, 1, 0],
                   column_labels=["1", "2"], row_labels=["1", "2"])
        self.assertTrue(check(Task.from_data(raw), Response(cells={(1, 0): 1, (0, 1): 1})))
        for changes in ({"counts": [3]}, {"column_labels": ["1", "1"]},
                        {"cell_targets": [0, 1]}, {"dynamic_grid": True}):
            with self.assertRaises(ValueError):
                Task.from_data(dict(raw, **changes))

    def test_quantity_forms_reject_unit_swaps_bad_rates_and_percent_base_misconceptions(self) -> None:
        p = next(p for p in parameter_pool("7.RP.A.1") if
                 (Fraction(p[0], p[1]), Fraction(p[2], p[3])) == (Fraction(1, 2), Fraction(1, 4)))
        fractional = build(self.lessons["7.RP.A.1"], "application", p)
        self.assertTrue(check(fractional.task, Response(entries=["2", "1/2"])))
        self.assertFalse(check(fractional.task, Response(entries=["1/2", "2"])))
        with self.assertRaisesRegex(ValueError, "Independent mathematics"):
            validate(replace(fractional, task=replace(fractional.task, answers=("1/2", "2"))))
        reverse = build(self.lessons["7.RP.A.3"], "application", (100, -25, 1))
        self.assertTrue(check(reverse.task, Response(entries=["100"])))
        self.assertFalse(check(reverse.task, Response(entries=["93.75"])))
        form = build(self.lessons["4.MD.A.1"], "independent", (2, 1, 3, 2))
        with self.assertRaisesRegex(ValueError, "Independent mathematics"):
            validate(replace(form, task=replace(form.task, labels=("kg",))))
        with patch("curriculum.domain_assessments.derive", return_value=MathematicalEngine().convert_units(2, 10, 9)):
            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                build(self.lessons["4.MD.A.1"], "independent", form.parameters)

    def test_ratio_and_proportion_constructions_require_every_requested_point(self) -> None:
        form = build(self.lessons["6.RP.A.3a"], "independent", (2, 4))
        self.assertTrue(check(form.task, Response(points=[(6, 12), (2, 4), (4, 8)])))
        self.assertFalse(check(form.task, Response(points=[(2, 4), (4, 8)])))
        self.assertFalse(check(form.task, Response(points=[(2, 4), (4, 8), (6, 10)])))
        with self.assertRaisesRegex(ValueError, "Independent mathematics"):
            validate(replace(form, task=replace(form.task, points=((2, 4), (4, 8), (6, 10)))))
        graph = build(self.lessons["7.RP.A.2d"], "application", (3, 2))
        self.assertTrue(check(graph.task, Response(indices=[1])))
        self.assertFalse(check(graph.task, Response(indices=[2])))

    def test_solution_ray_checks_boundary_direction_and_endpoint_not_just_a_sample(self) -> None:
        lesson = self.lessons["7.EE.B.4b"]
        p = next(p for p in parameter_pool(lesson.id) if p[0] < 0 and p[5] == 1)
        form = build(lesson, "independent", p)
        correct = witness(form.task)
        self.assertEqual(correct.entries, ["right", "closed"])
        self.assertTrue(check(form.task, correct))
        self.assertFalse(check(form.task, replace(correct, entries=[])))
        self.assertFalse(check(form.task, replace(correct, entries=["left", "closed"])))
        self.assertFalse(check(form.task, replace(correct, entries=["right", "open"])))
        self.assertFalse(check(form.task, replace(correct, positions=[correct.positions[0]+1])))
        self.assertFalse(check(form.task, replace(correct, positions=[correct.positions[0], correct.positions[0]+1])))
        with self.assertRaisesRegex(ValueError, "Independent mathematics"):
            validate(replace(form, task=replace(form.task, solution_relation="<=")))
        raw = dict(kind="number_line", prompt="Construct x < 1.", hint="Use an open left ray.",
                   explanation="All real values below one.", minimum=-2, maximum=2, denominator=2,
                   values=["1"], solution_relation="<")
        for changes in ({"values": ["-2"]}, {"values": ["0", "1"]}, {"partition": True},
                        {"solution_relation": "="}):
            with self.assertRaises(ValueError):
                Task.from_data(dict(raw, **changes))
        original = replace(lesson, independent=Task.from_data(raw))
        changed = replace(original, independent=replace(original.independent, solution_relation=">"))
        self.assertNotEqual(source_fingerprint(original), source_fingerprint(changed))
        self.assertNotEqual(task_fingerprint(original, "independent"), task_fingerprint(changed, "independent"))


if __name__ == "__main__":
    unittest.main()
