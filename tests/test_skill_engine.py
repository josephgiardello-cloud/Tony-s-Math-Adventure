from dataclasses import replace
from fractions import Fraction
import random
import unittest
from unittest.mock import patch

from course_progress import CourseProgress
from curriculum.assessments import BINDINGS, PARAMETER_STAGES, build, choose, mathematical_key, parameter_pool
from curriculum.course import Response, load_course
from curriculum.domain_models import DomainCertificate
from curriculum.equation_engine import EquationCertificate, EquivalenceCertificate
from curriculum.fraction_engine import FractionCertificate, FractionExpression, derive_sum
from curriculum.quality import witness
from curriculum.skill_engine import ChallengeChanged, FractionConstraints, FractionStructure, SkillEngine


class SkillEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lessons = {lesson.id: lesson for lesson in load_course()}
        cls.engine = SkillEngine(cls.lessons.values())

    def test_registry_exposes_only_reviewed_generators_and_original_grade_scope(self):
        self.assertEqual(set(self.engine.skills), set(BINDINGS))
        for skill in self.engine.skills.values():
            lesson = self.lessons[skill.id]
            self.assertEqual(skill.grade, lesson.grade)
            self.assertEqual(skill.title, lesson.title)
            self.assertEqual(skill.stages, PARAMETER_STAGES)
            self.assertTrue(skill.scope)
        changed = replace(self.lessons["5.NF.A.1"], title="Changed lesson")
        with self.assertRaisesRegex(ValueError, "re-review"):
            SkillEngine([changed])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            SkillEngine([self.lessons["5.NF.A.1"]] * 2)

    def test_seeded_generation_matches_existing_path_for_each_registered_skill_and_stage(self):
        for skill_id in self.engine.skills:
            for stage in PARAMETER_STAGES:
                with self.subTest(skill=skill_id, stage=stage):
                    lesson = self.lessons[skill_id]
                    expected = choose(lesson, stage, set(), random.Random(17))
                    actual = self.engine.generate(skill_id, stage, seed=17)
                    self.assertEqual(actual, expected)
                    self.assertEqual(actual, self.engine.generate(skill_id, stage, seed=17))
                    assert actual is not None
                    reference = self.engine.reference(actual)
                    self.assertEqual(self.engine.replay(reference), actual)

    def test_exposure_is_respected_without_mutating_the_callers_history(self):
        skill_id = "4.NF.A.1"
        first = self.engine.generate(skill_id, "independent", seed=3)
        assert first is not None
        seen = {first.mathematical_key}
        second = self.engine.generate(skill_id, "retention", seed=3, seen=seen)
        assert second is not None
        self.assertNotEqual(Fraction(*first.parameters[:2]), Fraction(*second.parameters[:2]))
        self.assertEqual(seen, {first.mathematical_key})
        exhausted = {mathematical_key(BINDINGS[skill_id].family, p) for p in parameter_pool(skill_id)}
        self.assertIsNone(self.engine.generate(skill_id, "application", seed=3, seen=exhausted))
        self.assertEqual(self.engine.replay(self.engine.reference(first)), first)

    def test_invalid_requests_do_not_fall_back_to_another_skill_or_stage(self):
        for skill, stage, seed in (
            ("missing", "independent", 0), ("5.NF.A.1", "guided", 0),
            ("5.NF.A.1", "independent", True),
        ):
            with self.subTest(skill=skill, stage=stage, seed=seed), self.assertRaises(ValueError):
                self.engine.generate(skill, stage, seed=seed)

    def test_replay_rejects_definition_answer_prompt_and_proof_drift(self):
        challenge = self.engine.generate("5.NF.A.1", "independent", seed=9)
        assert challenge is not None
        reference = self.engine.reference(challenge)
        with self.assertRaises(ChallengeChanged):
            self.engine.replay(replace(reference, definition="old"))
        with self.assertRaises(ChallengeChanged):
            self.engine.replay(replace(reference, content_digest="wrong"))
        other_parameters = next(p for p in parameter_pool(challenge.lesson_id) if p != challenge.parameters)
        with self.assertRaises(ChallengeChanged):
            self.engine.replay(replace(reference, parameters=other_parameters))
        certificate = challenge.certificate
        assert isinstance(certificate, FractionCertificate) and certificate.proof is not None
        changed_proof = replace(certificate.proof, value=certificate.proof.value + 1)
        modified = (
            replace(challenge, task=replace(challenge.task, prompt="Changed prompt")),
            replace(challenge, task=replace(challenge.task, answers=("999",))),
            replace(challenge, certificate=replace(certificate, proof=changed_proof)),
        )
        for changed in modified:
            with self.subTest(changed=changed), patch("curriculum.skill_engine.build", return_value=changed):
                with self.assertRaises(ChallengeChanged):
                    self.engine.replay(reference)
            with self.assertRaisesRegex(ValueError, "does not match"):
                self.engine.reference(changed)

    def test_generation_still_rejects_an_incorrect_arithmetic_rule(self):
        from curriculum.fraction_engine import ARITHMETIC_RULES, RationalTerm

        def incorrect_add(_left: RationalTerm, _right: RationalTerm) -> RationalTerm:
            return RationalTerm(999, 1)

        broken = replace(ARITHMETIC_RULES["add"], transform=incorrect_add)
        with patch("curriculum.fraction_engine.ARITHMETIC_RULES", dict(ARITHMETIC_RULES, add=broken)):
            for constraints in (None, FractionConstraints(operation="add", conversions=1)):
                with self.subTest(constraints=constraints), self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    self.engine.generate("5.NF.A.1", "independent", seed=9, fraction=constraints)

    def test_fraction_and_equation_certificates_and_assessment_ids_are_preserved(self):
        for skill, certificate_type in (("5.NF.A.1", FractionCertificate), ("7.EE.B.4a", EquationCertificate)):
            challenge = self.engine.generate(skill, "application", seed=10)
            assert challenge is not None
            self.assertIsInstance(challenge.certificate, certificate_type)
            previous = build(self.lessons[skill], challenge.stage, challenge.parameters)
            self.assertEqual(challenge.id, previous.id)
            self.assertEqual(challenge.definition, previous.definition)
            self.assertEqual(challenge.task, previous.task)

    def test_fraction_structures_match_common_unit_derivations_across_reviewed_domains(self):
        for skill_id in ("4.NF.B.3a", "5.NF.A.1"):
            observed: set[FractionStructure] = set()
            for parameters in parameter_pool(skill_id):
                structure = self.engine.fraction_structure(skill_id, parameters)
                certificate = derive_sum(skill_id, parameters)
                assert isinstance(certificate.expression, FractionExpression)
                self.assertEqual(structure.operation, certificate.expression.operation)
                self.assertEqual(structure.common_denominator, certificate.steps[0].value.denominator)
                self.assertEqual(structure.common_denominator, certificate.steps[1].value.denominator)
                _, _, left, _, right = parameters
                self.assertEqual(structure.conversions, sum(d != structure.common_denominator for d in (left, right)))
                if structure.denominator_relation == "same":
                    self.assertEqual(left, right)
                    self.assertEqual(structure.conversions, 0)
                elif structure.denominator_relation == "multiple":
                    self.assertNotEqual(left, right)
                    self.assertEqual(max(left, right) % min(left, right), 0)
                    self.assertEqual(structure.conversions, 1)
                elif structure.denominator_relation == "shared_factor":
                    self.assertTrue(any(left % n == right % n == 0 for n in range(2, min(left, right) + 1)))
                    self.assertNotEqual(max(left, right) % min(left, right), 0)
                    self.assertEqual(structure.conversions, 2)
                else:
                    self.assertFalse(any(left % n == right % n == 0 for n in range(2, min(left, right) + 1)))
                    self.assertEqual(structure.common_denominator, left * right)
                observed.add(structure)
            self.assertEqual(set(self.engine.fraction_structures(skill_id)), observed)

    def test_constrained_generation_checks_actual_shapes_and_denominator_limits(self):
        requests = (
            ("4.NF.B.3a", FractionConstraints(operation="add", denominator_relation="same",
                                            conversions=0, max_common_denominator=8)),
            ("4.NF.B.3a", FractionConstraints(operation="subtract", max_common_denominator=10)),
            ("5.NF.A.1", FractionConstraints(operation="add", denominator_relation="multiple",
                                           conversions=1, max_common_denominator=12)),
            ("5.NF.A.1", FractionConstraints(operation="subtract", denominator_relation="shared_factor",
                                           conversions=2, max_common_denominator=24)),
        )
        for skill_id, constraints in requests:
            for stage in PARAMETER_STAGES:
                for seed in range(12):
                    with self.subTest(skill=skill_id, stage=stage, seed=seed, constraints=constraints):
                        challenge = self.engine.generate(skill_id, stage, seed=seed, fraction=constraints)
                        assert challenge is not None
                        structure = self.engine.fraction_structure(skill_id, challenge.parameters)
                        self.assertTrue(constraints.matches(structure))
                        self.assertEqual(challenge, self.engine.generate(skill_id, stage, seed=seed,
                                                                         fraction=constraints))
                        self.assertEqual(challenge, build(self.lessons[skill_id], stage, challenge.parameters))
                        self.assertEqual(challenge, self.engine.replay(self.engine.reference(challenge)))
                        self.assertIn(challenge.parameters, parameter_pool(skill_id))
                        if constraints.max_common_denominator is not None:
                            certificate = challenge.certificate
                            assert isinstance(certificate, FractionCertificate)
                            self.assertLessEqual(certificate.steps[0].value.denominator,
                                                 constraints.max_common_denominator)

    def test_constraints_distinguish_unsupported_shapes_from_exhaustion_without_fallback(self):
        constraints = FractionConstraints(operation="add", conversions=1)
        skill_id = "5.NF.A.1"
        matching = {mathematical_key("fraction_add", p) for p in parameter_pool(skill_id)
                    if constraints.matches(self.engine.fraction_structure(skill_id, p))}
        self.assertTrue(matching)
        self.assertLess(len(matching), len(parameter_pool(skill_id)))
        before = matching.copy()
        self.assertIsNone(self.engine.generate(skill_id, "retention", seed=1, seen=matching, fraction=constraints))
        self.assertEqual(matching, before)
        self.assertIsNotNone(self.engine.generate(skill_id, "retention", seed=1, seen=matching))
        for skill, impossible in (
            ("5.NF.A.1", FractionConstraints(denominator_relation="coprime")),
            ("5.NF.A.1", FractionConstraints(denominator_relation="same")),
            ("4.NF.B.3a", FractionConstraints(conversions=1)),
            ("5.NF.A.1", FractionConstraints(denominator_relation="multiple", conversions=2)),
            ("5.NF.A.1", FractionConstraints(max_common_denominator=1)),
        ):
            with self.subTest(skill=skill, constraints=impossible), self.assertRaisesRegex(ValueError, "No reviewed parameters"):
                self.engine.generate(skill, "independent", seed=1, fraction=impossible)
        with self.assertRaisesRegex(ValueError, "no reviewed fraction-structure"):
            self.engine.generate("7.EE.B.4a", "independent", seed=1, fraction=FractionConstraints())
        with self.assertRaises(ValueError):
            self.engine.fraction_structure("5.NF.A.1", (0, 1, 0, 1, 2))
        with self.assertRaises(ValueError):
            self.engine.fraction_structures("missing")
        for invalid in (-1, 3, True):
            with self.subTest(conversions=invalid), self.assertRaises(ValueError):
                FractionConstraints(conversions=invalid)
        for invalid in (-1, 0, True):
            with self.subTest(limit=invalid), self.assertRaises(ValueError):
                FractionConstraints(max_common_denominator=invalid)

    def test_parameter_filter_keeps_shared_equivalent_amount_exposure_rules(self):
        skill_id = "4.NF.A.1"
        lesson = self.lessons[skill_id]
        first = self.engine.generate(skill_id, "independent", seed=3)
        assert first is not None
        amount = Fraction(*first.parameters[:2])
        def same_amount(parameters: tuple[int, ...]) -> bool:
            return Fraction(*parameters[:2]) == amount

        self.assertIsNotNone(choose(lesson, "retention", set(), random.Random(3), parameter_filter=same_amount))
        self.assertIsNone(choose(lesson, "retention", {first.mathematical_key}, random.Random(3),
                                 parameter_filter=same_amount))

    def test_live_progress_uses_engine_without_changing_random_streams_or_saved_forms(self):
        with patch.object(SkillEngine, "select", autospec=True, side_effect=SkillEngine.select) as select:
            with patch.object(SkillEngine, "rebuild", autospec=True, side_effect=SkillEngine.rebuild) as rebuild:
                for skill_id, skill in self.engine.skills.items():
                    progress = CourseProgress()
                    seen: set[str] = set()
                    original_rng, live_rng = random.Random(71), random.Random(71)
                    for index, stage in enumerate(PARAMETER_STAGES):
                        with self.subTest(skill=skill_id, stage=stage):
                            lesson = self.lessons[skill_id]
                            expected = choose(lesson, stage, seen, original_rng)
                            actual = progress.offer(lesson, stage, now=1000 + index * 2, rng=live_rng)
                            self.assertEqual(actual, expected)
                            self.assertEqual(live_rng.getstate(), original_rng.getstate())
                            assert actual is not None
                            seen.add(mathematical_key(skill.family, actual.parameters))
                            stored = progress.to_data()
                            progress = CourseProgress.from_data(stored)
                            self.assertEqual(progress.to_data(), stored)
                            self.assertEqual(progress.offer(lesson, stage, now=1001 + index * 2, rng=live_rng),
                                             actual)
                            self.assertEqual(live_rng.getstate(), original_rng.getstate())
                self.assertEqual(select.call_count, len(self.engine.skills) * len(PARAMETER_STAGES))
                self.assertGreaterEqual(rebuild.call_count, select.call_count)

    def test_live_diagnostic_selection_uses_engine_and_preserves_eligible_random_choice(self):
        lesson = self.lessons["5.NF.A.1"]
        parameters = next(p for p in parameter_pool(lesson.id) if p[0] == 0)
        initial = build(lesson, "independent", parameters)
        progress = CourseProgress()
        with patch("course_progress.choose", return_value=initial):
            progress.offer(lesson, "independent", now=1000)
        _, a, b, c, d = parameters
        progress.record(lesson, "independent", False, Response(entries=[str(Fraction(a + c, b + d))]),
                        now=1001, instance=initial)
        episode = progress.operation_episode(lesson)
        assert episode is not None
        self.assertEqual(episode.status, "probe")
        self.assertEqual((episode.pattern, episode.operation), ("fraction_add_parts", 0))
        candidates = [p for p in parameter_pool(lesson.id)
                      if p[0] == 0
                      and mathematical_key(initial.family, p) != initial.mathematical_key]
        original_rng, live_rng = random.Random(13), random.Random(13)
        expected = build(lesson, initial.stage, original_rng.choice(candidates))
        with patch.object(SkillEngine, "select", autospec=True, side_effect=SkillEngine.select) as select:
            actual = progress.offer(lesson, "independent", now=1002, rng=live_rng)
        select.assert_called_once()
        self.assertIsNotNone(select.call_args.kwargs["parameter_filter"])
        self.assertEqual(actual, expected)
        self.assertEqual(live_rng.getstate(), original_rng.getstate())
        self.assertEqual(CourseProgress.from_data(progress.to_data()).to_data(), progress.to_data())

    def test_live_complementary_operation_uses_engine_without_changing_selection(self):
        lesson = self.lessons["2.NBT.B.7"]
        progress = CourseProgress()
        independent = progress.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert independent is not None
        progress.record(lesson, "independent", True, witness(independent.task), now=1001, instance=independent)
        candidates = [p for p in parameter_pool(lesson.id) if p[0] == 1 - independent.parameters[0]
                      and mathematical_key("binary", p) != independent.mathematical_key]
        original_rng, live_rng = random.Random(21), random.Random(21)
        expected = build(lesson, "application", original_rng.choice(candidates))
        with patch.object(SkillEngine, "select", autospec=True, side_effect=SkillEngine.select) as select:
            actual = progress.offer(lesson, "application", now=1002, rng=live_rng)
        select.assert_called_once()
        self.assertIsNotNone(select.call_args.kwargs["parameter_filter"])
        self.assertEqual(actual, expected)
        self.assertEqual(live_rng.getstate(), original_rng.getstate())

    def test_readable_steps_cover_every_certified_skill_and_stage_without_changing_content(self):
        explained: set[str] = set()
        for skill_id in self.engine.skills:
            pool = parameter_pool(skill_id)
            for parameters in (pool[0], pool[len(pool) // 2], pool[-1]):
                for stage in PARAMETER_STAGES:
                    challenge = self.engine.rebuild(skill_id, stage, parameters)
                    if challenge.certificate is None:
                        continue
                    explained.add(skill_id)
                    reference = self.engine.reference(challenge)
                    steps = self.engine.explain(challenge)
                    self.assertTrue(steps)
                    self.assertTrue(all(step.rule and step.statement for step in steps))
                    self.assertEqual(self.engine.reference(challenge), reference)
                    certificate = challenge.certificate
                    if isinstance(certificate, (FractionCertificate, DomainCertificate)):
                        self.assertEqual(tuple(step.rule for step in steps[:len(certificate.steps)]),
                                         tuple(step.rule for step in certificate.steps))
                    elif isinstance(certificate, EquationCertificate):
                        self.assertEqual(tuple(step.rule for step in steps[2:-1]),
                                         tuple(step.rule for step in certificate.transformations))
                        self.assertIn(f"x = {certificate.answer}", steps[-1].statement)
                    else:
                        self.assertIsInstance(certificate, EquivalenceCertificate)
                        self.assertEqual(steps[-1].rule,
                                         "compare_coefficients" if certificate.answer else "counterexample")
                        if certificate.counterexample is not None:
                            self.assertIn(f"x = {certificate.counterexample}", steps[-1].statement)
        self.assertTrue({"5.NF.A.1", "6.NS.A.1", "7.EE.B.4a", "6.EE.A.4"} <= explained)

    def test_solution_steps_reject_corrupt_proofs_and_unbound_or_uncertified_tasks(self):
        challenge = self.engine.generate("5.NF.A.1", "independent", seed=9)
        assert challenge is not None
        certificate = challenge.certificate
        assert isinstance(certificate, FractionCertificate) and certificate.proof is not None
        for changed in (
            replace(challenge, certificate=replace(certificate, proof=replace(certificate.proof, value=Fraction(999)))),
            replace(challenge, task=replace(challenge.task, answers=("999",))),
            replace(challenge, lesson_id="missing"),
            replace(challenge, certificate=None),
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                self.engine.explain(changed)
        plain = self.engine.generate("K.CC.A.2", "independent", seed=9)
        assert plain is not None
        with self.assertRaisesRegex(ValueError, "no verified solution"):
            self.engine.explain(plain)


if __name__ == "__main__":
    unittest.main()
