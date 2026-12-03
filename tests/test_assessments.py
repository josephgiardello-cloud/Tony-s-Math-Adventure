from dataclasses import replace
from fractions import Fraction
import json
import math
from pathlib import Path
import random
import re
import tempfile
import unittest
from unittest.mock import patch

from course_progress import CourseProgress, DAY
from curriculum.assessments import (
    BINDINGS, FAMILY_STAGE_REVISIONS, PARAMETER_STAGES, binding_for, build, choose, mathematical_key,
    parameter_pool, source_fingerprint,
)
from curriculum.assessment_validation import (validate, verify_fraction_comparison_certificate,
                                               verify_fraction_equivalence_certificate,
                                               verify_fraction_product_certificate,
                                               verify_fraction_quotient_certificate, verify_fraction_sum_certificate)
from curriculum.authored_validation import validate_authored
from curriculum.course import Response, Task, check, load_course
from curriculum.equation_engine import Equation, EquationCertificate, EquivalenceCertificate, derive_equation
from curriculum.fraction_engine import (ComparisonExpression, EquivalenceExpression, FractionCertificate, FractionExpression,
                                        RationalTerm, derive_comparison, derive_equivalence, derive_product,
                                        derive_quotient, derive_sum)
from curriculum.proof_validation import verify_equation_certificate, verify_equivalence_certificate
from curriculum.quality import validate_generated, witness, witness_is_constructible
from learner_intelligence import LearnerIntelligence
from learning import LearnerProfile
from storage import SaveStore, new_save


class FreshAssessmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lessons = {lesson.id: lesson for lesson in load_course()}

    def test_affine_equivalence_fresh_forms_use_verified_distinct_mathematics(self):
        lesson = self.lessons["6.EE.A.4"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual(len(pool), 54)
        self.assertEqual({p[2] for p in pool}, {0, 1})
        self.assertEqual(sum(p[2] == 0 for p in pool), 27)
        keys = [mathematical_key(binding.family, p) for p in pool]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(set(keys).isdisjoint(mathematical_key(binding.family, p) for p in binding.excluded))
        for a, b, variant in pool:
            for stage in PARAMETER_STAGES:
                form = build(lesson, stage, (a, b, variant))
                certificate = form.certificate
                assert isinstance(certificate, EquivalenceCertificate)
                self.assertTrue(verify_equivalence_certificate(certificate))
                self.assertEqual(certificate.answer, stage == "retention" or variant == 0)
                expected = str(a * b) if stage == "retention" else "yes" if variant == 0 else "no"
                self.assertEqual(form.task.answers, (expected,))
                self.assertTrue(check(form.task, Response(entries=[expected])))
                self.assertFalse(check(form.task, Response(entries=["999" if stage == "retention" else
                                                                   "no" if variant == 0 else "yes"])))
                self.assertEqual(form.mathematical_key, mathematical_key(binding.family, (a, b, 1 - variant)))
                validate(form)

    def test_affine_equivalence_rejects_tampering_and_preserves_old_evidence(self):
        lesson = self.lessons["6.EE.A.4"]
        parameters = next(p for p in parameter_pool(lesson.id) if p[2] == 1)
        for stage in PARAMETER_STAGES:
            form = build(lesson, stage, parameters)
            certificate = form.certificate
            assert isinstance(certificate, EquivalenceCertificate)
            for changed in (
                replace(form, certificate=None),
                replace(form, certificate=replace(certificate, answer=not certificate.answer)),
                replace(form, certificate=replace(certificate, skill_id="wrong")),
                replace(form, task=replace(form.task, answers=("wrong",))),
                replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")),
            ):
                with self.subTest(stage=stage), self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(changed)
        progress = CourseProgress()
        with patch.dict(BINDINGS, dict(BINDINGS), clear=True):
            BINDINGS.pop(lesson.id)
            progress.record(lesson, "independent", True, witness(lesson.independent), now=1000)
        restored = CourseProgress.from_data(progress.to_data())
        evidence = restored.evidence(lesson, "independent")
        assert evidence is not None
        self.assertEqual(evidence.fresh_first_attempts, 0)
        assisted = restored.offer(lesson, "independent", now=1001, rng=random.Random(3))
        assert assisted is not None
        restored.help_used(lesson, "independent", assisted, kind="hint_requested", now=1002)
        restored = CourseProgress.from_data(restored.to_data())
        self.assertEqual(restored.offer(lesson, "independent", now=1003), assisted)
        result = restored.record(lesson, "independent", True, witness(assisted.task), now=1004, instance=assisted)
        self.assertEqual(result.fresh_unaided, 0)
        independent = restored.offer(lesson, "independent", now=1005, new=True, rng=random.Random(3))
        application = restored.offer(lesson, "application", now=1006, rng=random.Random(3))
        assert independent is not None and application is not None
        restored.record(lesson, "independent", True, witness(independent.task), now=1007, instance=independent)
        restored.record(lesson, "application", True, witness(application.task), now=1008, instance=application)
        self.assertFalse(restored.retention_due(lesson, 1008 + DAY - 1))
        retention = restored.offer(lesson, "retention", now=1008 + DAY, rng=random.Random(3))
        assert retention is not None
        result = restored.record(lesson, "retention", True, witness(retention.task),
                                 now=1008 + DAY + 1, instance=retention)
        self.assertEqual(result.delayed_at, 1008 + DAY + 1)
        self.assertEqual(len({f.mathematical_key for f in (assisted, independent, application, retention)}), 4)

    def test_fraction_stories_generate_distinct_verified_variants(self):
        lesson = self.lessons["5.NF.A.2"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual({p[0] for p in pool}, {0, 1, 2})
        keys = [mathematical_key(binding.family, p) for p in pool]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(set(keys).isdisjoint(mathematical_key(binding.family, p) for p in binding.excluded))
        prompts = {stage: set() for stage in PARAMETER_STAGES}
        for variant, a, b, c, d in pool:
            expected = (Fraction(a, b) + Fraction(c, d) if variant == 0 else
                        Fraction(a, b) - Fraction(c, d) if variant == 1 else Fraction(a, b))
            for stage in PARAMETER_STAGES:
                form = build(lesson, stage, (variant, a, b, c, d))
                self.assertNotIn(form.task.prompt, prompts[stage])
                prompts[stage].add(form.task.prompt)
                self.assertEqual(Fraction(form.task.answers[0]), expected)
                self.assertEqual(form.mathematical_key, mathematical_key(
                    binding.family, (2, c, d, a, b)))
                self.assertTrue(witness_is_constructible(form.task, witness(form.task)))
                self.assertTrue(check(form.task, Response(entries=[str(expected)])))
                self.assertFalse(check(form.task, Response(entries=[str(expected + 1)])))
                self.assertNotIn(str(expected), form.task.hint)
                if variant == 2:
                    self.assertIsInstance(form.certificate, EquationCertificate)
                    self.assertTrue(verify_equation_certificate(form.certificate))
                else:
                    self.assertTrue(verify_fraction_sum_certificate(
                        form.certificate, lesson.id, (variant, a, b, c, d)))
                validate(form)

    def test_fraction_story_rejects_tampered_answer_prompt_and_proof(self):
        lesson = self.lessons["5.NF.A.2"]
        pool = parameter_pool(lesson.id)
        for variant in (0, 1, 2):
            parameters = next(p for p in pool if p[0] == variant)
            for stage in PARAMETER_STAGES:
                form = build(lesson, stage, parameters)
                certificate = form.certificate
                assert isinstance(certificate, (FractionCertificate, EquationCertificate))
                assert isinstance(certificate.answer, Fraction)
                wrong = replace(certificate, answer=certificate.answer + 1)
                if isinstance(certificate, EquationCertificate):
                    proof_tampered = replace(certificate, left=replace(
                        certificate.left, constant=certificate.left.constant + 1))
                else:
                    assert certificate.proof is not None
                    proof_tampered = replace(certificate, proof=replace(
                        certificate.proof, value=certificate.proof.value + 1))
                for changed in (
                    replace(form, certificate=None), replace(form, certificate=wrong),
                    replace(form, certificate=proof_tampered),
                    replace(form, task=replace(form.task, answers=("999",))),
                    replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")),
                    replace(form, task=replace(form.task, explanation="Incorrect.")),
                ):
                    with self.subTest(variant=variant, stage=stage), self.assertRaisesRegex(
                            ValueError, "Independent mathematics"):
                        validate(changed)

    def test_fraction_story_preserves_fixed_evidence_and_tracks_fresh_retention(self):
        lesson = self.lessons["5.NF.A.2"]
        legacy = replace(lesson, teaching=lesson.teaching[:-1],
                         worked=("A 1/4-km morning walk and 2/3-km afternoon walk total 11/12 km. "
                                 "The sum is just under one kilometer, matching the estimate."))
        progress = CourseProgress()
        with patch.dict(BINDINGS, dict(BINDINGS), clear=True):
            BINDINGS.pop(lesson.id)
            progress.record(legacy, "independent", True, witness(legacy.independent), now=1000)
        restored = CourseProgress.from_data(progress.to_data())
        old = restored.evidence(lesson, "independent")
        self.assertIsNotNone(old)
        assert old is not None
        self.assertEqual(old.fresh_first_attempts, 0)
        form = restored.offer(lesson, "independent", now=1001, rng=random.Random(3))
        assert form is not None
        restored.help_used(lesson, "independent", form, kind="hint_requested", now=1002)
        restored = CourseProgress.from_data(restored.to_data())
        resumed = restored.offer(lesson, "independent", now=1003, rng=random.Random(4))
        self.assertEqual(form, resumed)
        assert resumed is not None
        evidence = restored.record(lesson, "independent", True, witness(resumed.task), now=1004, instance=resumed)
        self.assertEqual((evidence.fresh_first_correct, evidence.fresh_unaided), (1, 0))
        independent = restored.offer(lesson, "independent", now=1005, new=True, rng=random.Random(3))
        application = restored.offer(lesson, "application", now=1006, rng=random.Random(3))
        assert independent is not None and application is not None
        restored.record(lesson, "independent", True, witness(independent.task), now=1007, instance=independent)
        restored.record(lesson, "application", True, witness(application.task), now=1008, instance=application)
        self.assertFalse(restored.retention_due(lesson, 1008 + DAY - 1))
        retention = restored.offer(lesson, "retention", now=1008 + DAY, rng=random.Random(3))
        assert retention is not None
        result = restored.record(lesson, "retention", True, witness(retention.task),
                                 now=1008 + DAY + 1, instance=retention)
        self.assertEqual(result.delayed_at, 1008 + DAY + 1)
        self.assertEqual(len({f.mathematical_key for f in (form, independent, application, retention)}), 4)
        evidence_view = LearnerIntelligence(LearnerProfile(), restored, tuple(self.lessons.values())).evidence_for_objective(lesson.id)
        fresh_attempts = [item for item in evidence_view.attempts if item.item_id in
                          {form.id, independent.id, application.id, retention.id}]
        self.assertEqual(len(fresh_attempts), 4)
        self.assertTrue(all(item.source == "academy" and item.association == "objective_task"
                            and item.source_key == lesson.id for item in fresh_attempts))
        self.assertTrue(next(item for item in fresh_attempts if item.item_id == form.id).assisted)
        self.assertTrue(next(item for item in fresh_attempts if item.item_id == retention.id).retention_context)

    def test_one_step_certificates_cover_all_forms_and_preserve_tasks(self):
        lesson = self.lessons["6.EE.B.7"]
        for op, a, b, c, d in parameter_pool(lesson.id):
            coefficient, total = Fraction(a, b), Fraction(c, d)
            answer = total - coefficient if op == 0 else total / coefficient
            for stage in PARAMETER_STAGES:
                form = build(lesson, stage, (op, a, b, c, d))
                certificate = form.certificate
                self.assertIsInstance(certificate, EquationCertificate)
                self.assertTrue(verify_equation_certificate(certificate))
                assert isinstance(certificate, EquationCertificate)
                self.assertEqual(certificate.answer, answer)
                self.assertEqual(form.id, replace(form, certificate=None).id)
                prompt = (f"A machine adds {coefficient} to a number and gets {total}. Find its input." if op == 0 else
                          f"A machine multiplies a number by {coefficient} and gets {total}. Find its input.") \
                    if stage == "application" else (
                        f"Solve x + ({coefficient}) = {total}." if op == 0 else
                        f"Solve ({coefficient}) * x = {total}.")
                previous = Task.from_data({
                    "kind": "entry", "prompt": prompt,
                    "hint": "Undo the operation on both sides; substitute to check.",
                    "explanation": f"Check the relationship: x = {answer}.",
                    "labels": ["x"], "answers": [str(answer)],
                })
                self.assertEqual(form.task, previous)
                self.assertTrue(check(form.task, witness(form.task)))
                validate(form)

    def test_one_step_rejects_tampered_certificate_and_task(self):
        lesson = self.lessons["6.EE.B.7"]
        for stage in PARAMETER_STAGES:
            form = build(lesson, stage, parameter_pool(lesson.id)[0])
            certificate = form.certificate
            assert isinstance(certificate, EquationCertificate)
            for modified in (
                None,
                replace(certificate, skill_id="wrong"),
                replace(certificate, answer=certificate.answer + 1),
                replace(certificate, left=replace(certificate.left, constant=certificate.left.constant + 1)),
                derive_product(lesson.id, (1, 2, 1, 3)),
            ):
                with self.subTest(stage=stage, certificate=modified), self.assertRaisesRegex(
                        ValueError, "Independent mathematics"):
                    validate(replace(form, certificate=modified))
            for task in (replace(form.task, prompt=form.task.prompt + " Extra."),
                         replace(form.task, answers=("999",))):
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=task))

    def test_one_step_certificate_preserves_assistance_and_delayed_retention(self):
        lesson = self.lessons["6.EE.B.7"]
        progress = CourseProgress()
        form = progress.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert form is not None and isinstance(form.certificate, EquationCertificate)
        damaged = replace(form, certificate=replace(form.certificate, answer=form.certificate.answer + 1))
        with self.assertRaisesRegex(ValueError, "active validated form"):
            progress.record(lesson, "independent", True, witness(form.task), now=1001, instance=damaged)
        progress.help_used(lesson, "independent", form, kind="hint_requested", now=1001)
        saved = progress.to_data()
        self.assertNotIn("certificate", json.dumps(saved))
        progress = CourseProgress.from_data(saved)
        resumed = progress.offer(lesson, "independent", now=1002, rng=random.Random(4))
        self.assertEqual(form, resumed)
        assert resumed is not None
        evidence = progress.record(lesson, "independent", True, witness(resumed.task), now=1003, instance=resumed)
        self.assertEqual((evidence.fresh_first_correct, evidence.fresh_unaided), (1, 0))
        self.assertFalse(progress.retention_due(lesson, 1003 + DAY))
        independent = progress.offer(lesson, "independent", now=1004, new=True, rng=random.Random(3))
        application = progress.offer(lesson, "application", now=1005, rng=random.Random(3))
        assert independent is not None and application is not None
        progress.record(lesson, "independent", True, witness(independent.task), now=1006, instance=independent)
        progress.record(lesson, "application", True, witness(application.task), now=1007, instance=application)
        self.assertFalse(progress.retention_due(lesson, 1007 + DAY - 1))
        retention = progress.offer(lesson, "retention", now=1007 + DAY, rng=random.Random(3))
        assert retention is not None
        evidence = progress.record(lesson, "retention", True, witness(retention.task),
                                   now=1007 + DAY + 1, instance=retention)
        self.assertEqual(evidence.delayed_at, 1007 + DAY + 1)
        self.assertEqual(len({f.mathematical_key for f in (form, independent, application, retention)}), 4)

    def test_linear_certificates_cover_all_forms_and_preserve_tasks(self):
        for lesson_id in ("7.EE.B.4a", "8.EE.C.7b", "ALG.A.REI.3"):
            lesson = self.lessons[lesson_id]
            for parameters in parameter_pool(lesson_id):
                if lesson_id == "8.EE.C.7b":
                    a, b, c, d = parameters
                    answer = Fraction(d - b, a - c)
                else:
                    a, b, total = parameters
                    answer = Fraction(total - b, a)
                for stage in PARAMETER_STAGES:
                    form = build(lesson, stage, parameters)
                    certificate = form.certificate
                    self.assertIsInstance(certificate, EquationCertificate)
                    self.assertTrue(verify_equation_certificate(certificate))
                    assert isinstance(certificate, EquationCertificate)
                    self.assertEqual(certificate.answer, answer)
                    self.assertEqual(form.id, replace(form, certificate=None).id)
                    if lesson_id == "8.EE.C.7b":
                        prompt = (f"Two machines give equal outputs: A gives {a} * x + ({b}); "
                                  f"B gives {c} * x + ({d}). Find x." if stage == "application" else
                                  f"Solve {a} * x + ({b}) = {c} * x + ({d}).")
                    else:
                        prompt = (f"A machine multiplies its input by {a}, then adds ({b}), giving {total}. "
                                  "Find the input." if stage == "application" else
                                  f"Solve {a} * x + ({b}) = {total}.")
                    previous = Task.from_data({
                        "kind": "entry", "prompt": prompt,
                        "hint": "Keep both sides equal when moving variable and constant terms.",
                        "explanation": f"Check the relationship: x = {answer}.",
                        "labels": ["x"], "answers": [str(answer)],
                    })
                    self.assertEqual(form.task, previous)
                    self.assertTrue(check(form.task, witness(form.task)))
                    validate(form)

    def test_linear_certificates_bind_expression_and_reject_tampering(self):
        for lesson_id in ("7.EE.B.4a", "8.EE.C.7b", "ALG.A.REI.3"):
            lesson = self.lessons[lesson_id]
            for stage in PARAMETER_STAGES:
                form = build(lesson, stage, parameter_pool(lesson_id)[0])
                certificate = form.certificate
                assert isinstance(certificate, EquationCertificate)
                reversed_equation = derive_equation(
                    certificate.skill_id, Equation(certificate.equation.right, certificate.equation.left))
                self.assertTrue(verify_equation_certificate(reversed_equation))
                for modified in (None, replace(certificate, skill_id="wrong"), reversed_equation,
                                 replace(certificate, answer=certificate.answer + 1),
                                 replace(certificate, transformations=certificate.transformations[:-1]),
                                 replace(certificate, left=replace(
                                     certificate.left, coefficient=certificate.left.coefficient + 1))):
                    with self.subTest(lesson=lesson_id, stage=stage, certificate=modified), \
                            self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, certificate=modified))
                for task in (replace(form.task, prompt=form.task.prompt + " Extra."),
                             replace(form.task, answers=("999",))):
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, task=task))

    def test_two_sided_equation_preserves_assistance_and_retention_on_resume(self):
        lesson = self.lessons["8.EE.C.7b"]
        progress = CourseProgress()
        form = progress.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert form is not None and isinstance(form.certificate, EquationCertificate)
        damaged = replace(form, certificate=replace(form.certificate, answer=form.certificate.answer + 1))
        with self.assertRaisesRegex(ValueError, "active validated form"):
            progress.record(lesson, "independent", True, witness(form.task), now=1001, instance=damaged)
        progress.help_used(lesson, "independent", form, kind="hint_requested", now=1001)
        saved = progress.to_data()
        self.assertNotIn("certificate", json.dumps(saved))
        progress = CourseProgress.from_data(saved)
        resumed = progress.offer(lesson, "independent", now=1002, rng=random.Random(4))
        self.assertEqual(form, resumed)
        assert resumed is not None
        evidence = progress.record(lesson, "independent", True, witness(resumed.task), now=1003, instance=resumed)
        self.assertEqual((evidence.fresh_first_correct, evidence.fresh_unaided), (1, 0))
        self.assertFalse(progress.retention_due(lesson, 1003 + DAY))
        independent = progress.offer(lesson, "independent", now=1004, new=True, rng=random.Random(3))
        application = progress.offer(lesson, "application", now=1005, rng=random.Random(3))
        assert independent is not None and application is not None
        progress.record(lesson, "independent", True, witness(independent.task), now=1006, instance=independent)
        progress.record(lesson, "application", True, witness(application.task), now=1007, instance=application)
        self.assertFalse(progress.retention_due(lesson, 1007 + DAY - 1))
        retention = progress.offer(lesson, "retention", now=1007 + DAY, rng=random.Random(3))
        assert retention is not None
        evidence = progress.record(lesson, "retention", True, witness(retention.task),
                                   now=1007 + DAY + 1, instance=retention)
        self.assertEqual(evidence.delayed_at, 1007 + DAY + 1)
        self.assertEqual(len({f.mathematical_key for f in (form, independent, application, retention)}), 4)

    def test_equivalent_fraction_certificates_cover_each_form_and_representation(self):
        for key in ("3.NF.A.3b", "4.NF.A.1"):
            for parameters in parameter_pool(key):
                n, d, target = parameters
                for stage in PARAMETER_STAGES:
                    with self.subTest(lesson=key, parameters=parameters, stage=stage):
                        form = build(self.lessons[key], stage, parameters)
                        certificate = form.certificate
                        assert certificate is not None
                        self.assertTrue(verify_fraction_equivalence_certificate(certificate, key, parameters))
                        self.assertEqual(certificate.answer, Fraction(n, d))
                        self.assertEqual(certificate.steps[0].value, RationalTerm(n * target // d, target))
                        self.assertEqual(form.id, replace(form, certificate=None).id)
                        self.assertTrue(witness_is_constructible(form.task, witness(form.task)))
                        validate(form)

    def test_equivalent_fraction_certificate_rejects_tampering(self):
        lesson = self.lessons["4.NF.A.1"]
        parameters = parameter_pool(lesson.id)[0]
        for stage in PARAMETER_STAGES:
            form = build(lesson, stage, parameters)
            certificate = form.certificate
            assert certificate is not None
            assert isinstance(certificate.answer, Fraction)
            expression = certificate.expression
            assert isinstance(expression, EquivalenceExpression)
            step = certificate.steps[0]
            bad_step = replace(step, value=RationalTerm(step.value.numerator + 1, step.value.denominator))
            for modified in (
                replace(certificate, skill_id="3.NF.A.3b"),
                replace(certificate, expression=replace(expression, target_denominator=parameters[1])),
                replace(certificate, preconditions=("positive_denominators",)),
                replace(certificate, steps=(replace(step, rule="unknown"),)),
                replace(certificate, steps=(bad_step,)),
                replace(certificate, steps=()),
                replace(certificate, answer=certificate.answer + 1),
                derive_sum(lesson.id, (0, 1, 2, 1, 3)),
            ):
                with self.subTest(stage=stage, certificate=modified):
                    self.assertFalse(verify_fraction_equivalence_certificate(modified, lesson.id, parameters))
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, certificate=modified))
            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                validate(replace(form, certificate=None))

    def test_equivalent_fraction_derivation_rejects_invalid_refinements(self):
        for parameters in ((1, 0, 2), (0, 2, 4), (3, 2, 4), (1, 2, 2),
                           (1, 2, 3), (1, -2, 4), (True, 2, 4), (1, 2)):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                derive_equivalence("4.NF.A.1", parameters)
        certificate = derive_equivalence("3.NF.A.3b", (2, 2, 4))
        self.assertEqual(certificate.answer, 1)
        self.assertEqual(certificate.steps[0].value, RationalTerm(4, 4))

    def test_equivalent_fraction_strip_constructs_given_amount_and_deduplicates_exposure(self):
        lesson = self.lessons["4.NF.A.1"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        for n, d, target in pool:
            form = build(lesson, "independent", (n, d, target))
            task = form.task
            self.assertEqual((task.columns, task.rows), (target, 2))
            self.assertEqual(task.strip_partitions, (d, target))
            self.assertTrue(witness_is_constructible(task, witness(task)))
            count = n * target // d
            self.assertFalse(check(task, Response(cells={})))
            self.assertFalse(check(task, Response(cells={(x, y): 1 for y in range(2) for x in range(count - 1)})))
            self.assertFalse(check(task, Response(cells={(x, 0): 1 for x in range(count)})))
            self.assertFalse(check(task, Response(cells={(x, 1): 1 for x in range(count)})))
            self.assertFalse(check(task, Response(cells={(target, 0): 1})))
            for bad in (replace(task, counts=(2 * count + 1,)),
                        replace(task, strip_partitions=(target, target)),
                        replace(task, columns=target - 1),
                        replace(task, prompt=task.prompt + " Extra.")):
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=bad))

        seen = {mathematical_key(binding.family, (1, 2, 8))}
        candidates = {(2, 4, 8)}
        seen.update(mathematical_key(binding.family, p) for p in pool if p not in candidates)
        self.assertIsNone(choose(lesson, "independent", seen))

    def test_equivalent_strip_revision_preserves_exposures_and_other_stage_evidence(self):
        lesson = self.lessons["4.NF.A.1"]
        progress = CourseProgress()
        old_revisions = {("kindergarten_story", "application"): 2,
                         ("equivalent", "application"): 2,
                         ("equivalent_grade3", "application"): 2,
                         ("equivalent", "retention"): 2,
                         ("equivalent_grade3", "retention"): 2}
        with patch.dict("curriculum.assessments.FAMILY_STAGE_REVISIONS", old_revisions, clear=True):
            old = progress.offer(lesson, "independent", now=1000, rng=random.Random(3))
            retention = progress.offer(lesson, "retention", now=1001, rng=random.Random(4))
            assert old is not None and retention is not None
            n, d, target = old.parameters
            old_task = Task.from_data({
                "kind": "entry", "prompt": f"Complete {n}/{d} = ?/{target}.",
                "hint": "Scale both numbers.", "explanation": "Use equal fractions.",
                "labels": ["Missing numerator"], "answers": [str(n * target // d)],
            })
            old = replace(old, task=old_task)
            with patch("curriculum.assessments._render", return_value=old_task), \
                    patch("curriculum.assessment_validation.validate"):
                progress.record(lesson, "independent", True, witness(old_task), now=1002, instance=old)
            progress.record(lesson, "retention", True, witness(retention.task), now=1003, instance=retention)
            saved = progress.to_data()
        restored = CourseProgress.from_data(saved)
        self.assertIsNone(restored.evidence(lesson, "independent"))
        self.assertIsNotNone(restored.evidence(lesson, "retention"))
        replacement = restored.offer(lesson, "independent", now=1004, rng=random.Random(3))
        assert replacement is not None
        self.assertNotEqual(old.mathematical_key, replacement.mathematical_key)
        self.assertNotEqual((Fraction(old.parameters[0], old.parameters[1]), old.parameters[2]),
                            (Fraction(replacement.parameters[0], replacement.parameters[1]), replacement.parameters[2]))

    def test_paired_strip_revision_preserves_single_strip_exposure_and_other_stages(self):
        old_revisions = {("kindergarten_story", "application"): 2,
                         ("equivalent", "independent"): 2,
                         ("equivalent", "application"): 2,
                         ("equivalent_grade3", "application"): 2,
                         ("equivalent", "retention"): 2,
                         ("equivalent_grade3", "retention"): 2}
        for key in ("3.NF.A.3b", "4.NF.A.1"):
            with self.subTest(lesson=key):
                lesson = self.lessons[key]
                progress = CourseProgress()
                with patch.dict("curriculum.assessments.FAMILY_STAGE_REVISIONS", old_revisions, clear=True):
                    old = progress.offer(lesson, "independent", now=1000, rng=random.Random(3))
                    retention = progress.offer(lesson, "retention", now=1001, rng=random.Random(4))
                    assert old is not None and retention is not None
                    n, d, target = old.parameters
                    old_task = Task.from_data({
                        "kind": "tiles", "prompt": "Paint the given fraction.",
                        "hint": "Think about equal parts.", "explanation": "The amounts are equal.",
                        "columns": target, "rows": 1, "counts": [n * target // d],
                    })
                    old = replace(old, task=old_task)
                    with patch("curriculum.assessments._render", return_value=old_task), \
                            patch("curriculum.assessment_validation.validate"):
                        progress.record(lesson, "independent", True, witness(old_task), now=1002, instance=old)
                    progress.record(lesson, "retention", True, witness(retention.task), now=1003, instance=retention)
                    saved = progress.to_data()
                restored = CourseProgress.from_data(saved)
                self.assertIsNone(restored.evidence(lesson, "independent"))
                self.assertIsNotNone(restored.evidence(lesson, "retention"))
                new = restored.offer(lesson, "independent", now=1004, rng=random.Random(3))
                assert new is not None
                self.assertNotEqual(Fraction(*old.parameters[:2]), Fraction(*new.parameters[:2]))
                self.assertEqual(len(new.task.strip_partitions), 2)

    def test_grade_three_equivalent_models_are_grade_scoped_and_fresh(self):
        lesson = self.lessons["3.NF.A.3b"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual(len(pool), 5)
        self.assertTrue(any(n < d for n, d, _ in pool))
        self.assertTrue(any(n == d for n, d, _ in pool))
        self.assertEqual(mathematical_key(binding.family, (1, 2, 8)),
                         mathematical_key(binding.family, (2, 4, 8)))
        self.assertTrue({mathematical_key(binding.family, p) for p in binding.excluded}.isdisjoint(
            mathematical_key(binding.family, p) for p in pool))
        for n, d, target in pool:
            self.assertIn(d, (2, 3, 4, 6, 8))
            self.assertIn(target, (2, 3, 4, 6, 8))
            forms = [build(lesson, stage, (n, d, target)) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            for form in forms:
                task = form.task
                self.assertTrue(witness_is_constructible(task, witness(task)))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(task, prompt=task.prompt + " Extra.")))
            model = forms[0].task
            count = n * target // d
            self.assertFalse(check(model, Response(cells={})))
            self.assertTrue(check(model, Response(cells={(x, y): 1 for y in range(2) for x in range(count)})))
            self.assertFalse(check(model, Response(cells={(x, y): 1 for y in range(2) for x in range(count - 1)})))
            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                validate(replace(forms[0], task=replace(model, counts=(count - 1,))))
            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                validate(replace(forms[2], task=replace(forms[2].task, answers=("999",))))

        profile = CourseProgress()
        profile.record(lesson, "independent", True, witness(lesson.independent), now=1000)
        profile = CourseProgress.from_data(profile.to_data())
        self.assertTrue(profile.evidence(lesson, "independent").last_correct)
        seen = set()
        for index, stage in enumerate(PARAMETER_STAGES):
            form = profile.offer(lesson, stage, now=1001 + 2 * index, rng=random.Random(index))
            assert form is not None
            self.assertNotIn(form.mathematical_key, seen)
            seen.add(form.mathematical_key)
            profile.record(lesson, stage, True, witness(form.task), now=1002 + 2 * index, instance=form)
            profile = CourseProgress.from_data(profile.to_data())
        self.assertIsNone(choose(lesson, "independent",
                                 {mathematical_key(binding.family, p) for p in pool}))
        self.assertEqual(profile.evidence(lesson, "independent").fresh_first_correct, 1)

    def test_equivalent_fraction_explanations_accept_both_premise_orders(self):
        for key in ("3.NF.A.3b", "4.NF.A.1"):
            lesson = self.lessons[key]
            for parameters in parameter_pool(key):
                with self.subTest(lesson=key, parameters=parameters):
                    form = build(lesson, "application", parameters)
                    task = form.task
                    self.assertTrue(witness_is_constructible(task, witness(task)))
                    self.assertTrue(check(task, Response(indices=[0, 1, 2, 3])))
                    self.assertTrue(check(task, Response(indices=[1, 0, 2, 3])))
                    self.assertFalse(check(task, Response(indices=[0, 2, 1, 3])))
                    self.assertFalse(check(task, Response(indices=[0, 1, 2])))
                    self.assertFalse(check(task, Response(indices=[0, 1, 2, 2])))
                    bad_cards = list(task.cards)
                    bad_cards[2] = bad_cards[2].replace("parts.", "different parts.")
                    for bad in (replace(task, cards=tuple(bad_cards)),
                                replace(task, order_dependencies=()),
                                replace(task, prompt=task.prompt + " Extra.")):
                        with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                            validate(replace(form, task=bad))

    def test_explanation_revision_preserves_old_exposure_and_other_evidence(self):
        for key in ("3.NF.A.3b", "4.NF.A.1"):
            with self.subTest(lesson=key):
                lesson = self.lessons[key]
                progress = CourseProgress()
                old_revisions = {("kindergarten_story", "application"): 2,
                                 ("equivalent", "independent"): 3,
                                 ("equivalent_grade3", "independent"): 3,
                                 ("equivalent", "retention"): 2,
                                 ("equivalent_grade3", "retention"): 2}
                with patch.dict("curriculum.assessments.FAMILY_STAGE_REVISIONS", old_revisions, clear=True):
                    old = progress.offer(lesson, "application", now=1000, rng=random.Random(3))
                    retention = progress.offer(lesson, "retention", now=1001, rng=random.Random(4))
                    assert old is not None and retention is not None
                    n, d, target = old.parameters
                    old_task = Task.from_data({
                        "kind": "entry", "prompt": f"Complete {n}/{d} = ?/{target}.",
                        "hint": "Scale both numbers.", "explanation": "Use equal fractions.",
                        "labels": ["Missing numerator"], "answers": [str(n * target // d)],
                    })
                    old = replace(old, task=old_task)
                    with patch("curriculum.assessments._render", return_value=old_task), \
                            patch("curriculum.assessment_validation.validate"):
                        progress.record(lesson, "application", True, witness(old_task), now=1002, instance=old)
                    progress.record(lesson, "retention", True, witness(retention.task), now=1003, instance=retention)
                    saved = progress.to_data()
                restored = CourseProgress.from_data(saved)
                self.assertIsNone(restored.evidence(lesson, "application"))
                self.assertIsNotNone(restored.evidence(lesson, "retention"))
                replacement = restored.offer(lesson, "application", now=1004, rng=random.Random(3))
                assert replacement is not None
                self.assertNotEqual(old.mathematical_key, replacement.mathematical_key)
                self.assertNotEqual((Fraction(old.parameters[0], old.parameters[1]), old.parameters[2]),
                                    (Fraction(replacement.parameters[0], replacement.parameters[1]),
                                     replacement.parameters[2]))

    def test_equivalent_fraction_writing_accepts_all_allowed_alternatives(self):
        for key in ("3.NF.A.3b", "4.NF.A.1"):
            lesson = self.lessons[key]
            binding = binding_for(lesson)
            assert binding is not None
            pool = parameter_pool(key)
            for n, d, target in pool:
                form = build(lesson, "retention", (n, d, target))
                question = form.task
                with self.subTest(lesson=key, parameters=(n, d, target)):
                    self.assertTrue(witness_is_constructible(question, witness(question)))
                    for denominator in question.answer_fraction_denominators:
                        if n * denominator % d == 0:
                            answer = f"{n * denominator // d}/{denominator}"
                            self.assertTrue(check(question, Response(entries=[answer])))
                        else:
                            self.assertFalse(check(question, Response(entries=[f"1/{denominator}"])))
                    for bad in (f"{n}/{d}", "1/0", "0.5", "999/100"):
                        self.assertFalse(check(question, Response(entries=[bad])))
                    for bad in (replace(question, answer_fraction_denominators=(*question.answer_fraction_denominators, d)),
                                replace(question, answers=("999/2",)),
                                replace(question, prompt=question.prompt + " Extra.")):
                        with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                            validate(replace(form, task=bad))

            first = pool[0]
            seen = {mathematical_key(binding.family, p) for p in pool
                    if Fraction(p[0], p[1]) != Fraction(first[0], first[1])}
            seen.add(mathematical_key(binding.family, first))
            for stage in PARAMETER_STAGES:
                self.assertIsNone(choose(lesson, stage, seen))
        report = validate_generated((self.lessons["3.NF.A.3b"], self.lessons["4.NF.A.1"]))
        self.assertFalse(report.has_errors)
        self.assertEqual(report.counts["fresh_distinct_mathematics"], 13)

    def test_fraction_writing_revision_preserves_old_exposure_and_other_evidence(self):
        for key in ("3.NF.A.3b", "4.NF.A.1"):
            with self.subTest(lesson=key):
                lesson = self.lessons[key]
                progress = CourseProgress()
                old_revisions = {("kindergarten_story", "application"): 2,
                                 ("equivalent", "independent"): 3,
                                 ("equivalent_grade3", "independent"): 3,
                                 ("equivalent", "application"): 2,
                                 ("equivalent_grade3", "application"): 2}
                with patch.dict("curriculum.assessments.FAMILY_STAGE_REVISIONS", old_revisions, clear=True):
                    old = progress.offer(lesson, "retention", now=1000, rng=random.Random(3))
                    independent = progress.offer(lesson, "independent", now=1001, rng=random.Random(4))
                    assert old is not None and independent is not None
                    n, d, target = old.parameters
                    old_task = Task.from_data({
                        "kind": "entry", "prompt": f"Complete {n}/{d} = ?/{target}.",
                        "hint": "Scale both numbers.", "explanation": "Use equal fractions.",
                        "labels": ["Missing numerator"], "answers": [str(n * target // d)],
                    })
                    old = replace(old, task=old_task)
                    with patch("curriculum.assessments._render", return_value=old_task), \
                            patch("curriculum.assessment_validation.validate"):
                        progress.record(lesson, "retention", True, witness(old_task), now=1002, instance=old)
                    progress.record(lesson, "independent", True, witness(independent.task), now=1003, instance=independent)
                    saved = progress.to_data()
                restored = CourseProgress.from_data(saved)
                self.assertIsNone(restored.evidence(lesson, "retention"))
                self.assertIsNotNone(restored.evidence(lesson, "independent"))
                replacement = restored.offer(lesson, "retention", now=1004, rng=random.Random(3))
                assert replacement is not None
                self.assertNotEqual(Fraction(old.parameters[0], old.parameters[1]),
                                    Fraction(replacement.parameters[0], replacement.parameters[1]))

    def test_fraction_locations_are_fresh_across_contexts_and_exact(self):
        lesson = self.lessons["3.NF.A.2b"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual(len(pool), 15)
        self.assertEqual({denominator for _, denominator in pool}, {2, 3, 4, 6, 8})
        self.assertTrue(any(n < d for n, d in pool))
        self.assertTrue(any(n > d for n, d in pool))
        self.assertEqual(mathematical_key(binding.family, (1, 2)), mathematical_key(binding.family, (4, 8)))
        self.assertTrue({mathematical_key(binding.family, p) for p in binding.excluded}.isdisjoint(
            mathematical_key(binding.family, p) for p in pool))
        for numerator, denominator in pool:
            forms = [build(lesson, stage, (numerator, denominator)) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            for form in forms:
                task = form.task
                self.assertEqual(task.values, (Fraction(numerator, denominator),))
                self.assertTrue(verify_fraction_product_certificate(
                    form.certificate, lesson.id, (numerator, 1, 1, denominator)))
                self.assertEqual(form.id, replace(form, certificate=None).id)
                self.assertTrue(witness_is_constructible(task, witness(task)))
                self.assertTrue(check(task, Response(positions=[Fraction(numerator, denominator)],
                                                     denominator=denominator)))
                self.assertFalse(check(task, Response(positions=[Fraction(0)])))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(task, values=(Fraction(0),))))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(task, prompt=task.prompt + " Extra.")))
            independent = forms[0].task
            for parts in (1, 2, 3, 4, 5, 6, 8, 12):
                position = Fraction(numerator, denominator)
                response = Response(positions=[position], denominator=parts)
                expected = parts in (2, 3, 4, 6, 8) and (position * parts).denominator == 1
                self.assertEqual(check(independent, response), expected)
                self.assertEqual(witness_is_constructible(independent, response), expected)
            self.assertFalse(check(independent, Response(positions=[Fraction(0)], denominator=denominator)))
            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                validate(replace(forms[0], task=replace(independent, partition_choices=(2, 3, 4, 6, 8, 12))))
        progress = CourseProgress()
        first = progress.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert first is not None
        progress.record(lesson, "independent", True, witness(first.task), now=1001, instance=first)
        progress = CourseProgress.from_data(progress.to_data())
        second = progress.offer(lesson, "application", now=1002, rng=random.Random(3))
        assert second is not None
        self.assertNotEqual(first.mathematical_key, second.mathematical_key)
        self.assertIsNone(choose(lesson, "retention",
                                 {mathematical_key(binding.family, p) for p in pool}))

    def test_fraction_location_certificate_rejects_tampering(self):
        lesson = self.lessons["3.NF.A.2b"]
        numerator, denominator = parameter_pool(lesson.id)[0]
        for stage in PARAMETER_STAGES:
            form = build(lesson, stage, (numerator, denominator))
            certificate = form.certificate
            assert certificate is not None and certificate.proof is not None
            assert isinstance(certificate.answer, Fraction)
            step = certificate.steps[0]
            for modified in (
                None,
                replace(certificate, skill_id="wrong"),
                replace(certificate, steps=(replace(step, value=RationalTerm(
                    step.value.numerator + 1, step.value.denominator)),)),
                replace(certificate, answer=certificate.answer + 1),
                replace(certificate, proof=replace(certificate.proof, value=certificate.proof.value + 1)),
                derive_product(lesson.id, (numerator, denominator, 1, 1)),
            ):
                with self.subTest(stage=stage, certificate=modified):
                    self.assertFalse(verify_fraction_product_certificate(
                        modified, lesson.id, (numerator, 1, 1, denominator)))
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, certificate=modified))

    def test_fraction_location_certificate_preserves_pending_save_and_assistance(self):
        lesson = self.lessons["3.NF.A.2b"]
        progress = CourseProgress()
        form = progress.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert form is not None
        progress.help_used(lesson, "independent", form, kind="hint_requested", now=1001)
        saved = progress.to_data()
        self.assertNotIn("certificate", json.dumps(saved))
        restored = CourseProgress.from_data(saved)
        resumed = restored.offer(lesson, "independent", now=1002, rng=random.Random(4))
        self.assertEqual(form, resumed)
        assert resumed is not None
        evidence = restored.record(lesson, "independent", True, witness(resumed.task),
                                   now=1003, instance=resumed)
        self.assertEqual((evidence.fresh_first_correct, evidence.fresh_unaided), (1, 0))
        self.assertFalse(restored.retention_due(lesson, now=1003 + DAY))
        independent = restored.offer(lesson, "independent", now=1004, new=True, rng=random.Random(3))
        application = restored.offer(lesson, "application", now=1005, rng=random.Random(3))
        assert independent is not None and application is not None
        restored.record(lesson, "independent", True, witness(independent.task), now=1006, instance=independent)
        restored.record(lesson, "application", True, witness(application.task), now=1007, instance=application)
        self.assertFalse(restored.retention_due(lesson, now=1007 + DAY - 1))
        retention = restored.offer(lesson, "retention", now=1007 + DAY, rng=random.Random(3))
        assert retention is not None
        evidence = restored.record(lesson, "retention", True, witness(retention.task),
                                   now=1007 + DAY + 1, instance=retention)
        self.assertEqual(evidence.delayed_at, 1007 + DAY + 1)
        self.assertEqual(len({f.mathematical_key for f in (form, independent, application, retention)}), 4)
        self.assertEqual(CourseProgress.from_data(restored.to_data()).to_data(), restored.to_data())

    def test_fraction_location_tasks_match_previous_generated_content(self):
        lesson = self.lessons["3.NF.A.2b"]
        for n, d in parameter_pool(lesson.id):
            for stage in PARAMETER_STAGES:
                data = {"kind": "number_line", "minimum": 0, "maximum": 1 if n < d else 2,
                        "denominator": d, "values": [f"{n}/{d}"]}
                if stage == "independent":
                    data.update({
                        "prompt": (f"Choose 2, 3, 4, 6, or 8 equal parts per whole so a tick can show "
                                   f"{n}/{d}. Mark that point on the number line."),
                        "hint": "Choose equal parts that can locate the amount exactly, then count from 0.",
                        "explanation": (f"{d} equal parts per whole is one way to locate {n}/{d}; "
                                        "other supported partitions can also work."),
                        "partition": True, "partition_choices": [2, 3, 4, 6, 8],
                    })
                else:
                    data.update({
                        "prompt": (f"A trail is {n}/{d} kilometers long. Mark its length on the number line."
                                   if stage == "application" else
                                   f"Start at 0 and take {n} steps of size 1/{d}. Mark where you land."),
                        "hint": f"Each whole has {d} equal intervals. Count from 0.",
                        "explanation": f"{n} steps of size 1/{d} end at {n}/{d}.",
                    })
                with self.subTest(parameters=(n, d), stage=stage):
                    self.assertEqual(build(lesson, stage, (n, d)).task, Task.from_data(data))

    def test_fraction_location_partition_revision_keeps_prior_exposure(self):
        lesson = self.lessons["3.NF.A.2b"]
        progress = CourseProgress()
        old_revisions = dict(FAMILY_STAGE_REVISIONS)
        old_revisions.pop(("fraction_location", "independent"))
        with patch.dict("curriculum.assessments.FAMILY_STAGE_REVISIONS", old_revisions, clear=True):
            old = progress.offer(lesson, "independent", now=1000, rng=random.Random(3))
            application = progress.offer(lesson, "application", now=1001, rng=random.Random(4))
            assert old is not None and application is not None
            n, d = old.parameters
            fixed = Task.from_data({
                "kind": "number_line", "prompt": f"Mark {n}/{d} on the number line.",
                "hint": "Count equal steps.", "explanation": "The marker shows the given fraction.",
                "minimum": 0, "maximum": 1 if n < d else 2, "denominator": d, "values": [f"{n}/{d}"],
            })
            old = replace(old, task=fixed)
            with patch("curriculum.assessments._render", return_value=fixed), \
                    patch("curriculum.assessment_validation.validate"):
                progress.record(lesson, "independent", True, witness(fixed), now=1002, instance=old)
            progress.record(lesson, "application", True, witness(application.task), now=1003, instance=application)
            saved = progress.to_data()
        restored = CourseProgress.from_data(saved)
        self.assertIsNone(restored.evidence(lesson, "independent"))
        self.assertIsNotNone(restored.evidence(lesson, "application"))
        replacement = restored.offer(lesson, "independent", now=1004, rng=random.Random(3))
        assert replacement is not None
        self.assertNotEqual(old.mathematical_key, replacement.mathematical_key)
        self.assertTrue(replacement.task.partition_choices)

    def test_parity_forms_check_pairing_and_share_exposure(self):
        lesson = self.lessons["2.OA.C.3"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual(set(pool), {(n,) for n in (1, 2, 3, 4, 6, 7, 10, 13, 15, 19)})
        self.assertTrue({mathematical_key(binding.family, p) for p in pool}.isdisjoint(
            mathematical_key(binding.family, p) for p in binding.excluded))
        for (n,) in pool:
            independent, application, retention = [build(lesson, stage, (n,)) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in (independent, application, retention)}), 1)
            for form in (independent, application, retention):
                self.assertTrue(witness_is_constructible(form.task, witness(form.task)))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")))
            self.assertFalse(check(independent.task, Response(entries=["even" if n % 2 else "odd"])))
            self.assertFalse(check(application.task, Response(entries=[str(n // 2), str(1 - n % 2)])))
            cells = witness(retention.task).cells
            self.assertEqual(sum(sum((x, y) in cells for y in range(2)) == 2
                                 for x in range(retention.task.columns)), n // 2)
            self.assertFalse(check(retention.task, Response(cells={})))
            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                validate(replace(application, task=replace(application.task, answers=("0", "0"))))
            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                validate(replace(retention, task=replace(retention.task, columns=retention.task.columns + 1)))

        profile = CourseProgress()
        profile.record(lesson, "independent", True, witness(lesson.independent), now=1000)
        abandoned = profile.offer(lesson, "independent", now=1001, rng=random.Random(3))
        assert abandoned is not None
        profile = CourseProgress.from_data(profile.to_data())
        self.assertTrue(profile.evidence(lesson, "independent").last_correct)
        self.assertEqual(profile.offer(lesson, "independent", now=1002).id, abandoned.id)
        application = profile.offer(lesson, "application", now=1003, rng=random.Random(3))
        assert application is not None
        self.assertNotEqual(abandoned.mathematical_key, application.mathematical_key)
        profile.record(lesson, "application", True, witness(application.task), now=1004, instance=application)
        seen = {mathematical_key(binding.family, p) for p in pool}
        self.assertIsNone(choose(lesson, "retention", seen, random.Random(1)))
        for i in range(len(pool) - 2):
            profile.offer(lesson, "retention", new=True, now=1010 + i, rng=random.Random(i))
        profile = CourseProgress.from_data(profile.to_data())
        reused = profile.offer(lesson, "independent", new=True, now=1100)
        assert reused is not None
        self.assertEqual(reused.id, abandoned.id)

    def test_whole_fraction_forms_use_distinct_reviewed_facts_and_representations(self):
        lesson = self.lessons["3.NF.A.3c"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual(len(pool), 11)
        self.assertTrue({mathematical_key(binding.family, p) for p in pool}.isdisjoint(
            mathematical_key(binding.family, p) for p in binding.excluded))
        for whole, denominator in pool:
            forms = [build(lesson, stage, (whole, denominator)) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            for form in forms:
                self.assertTrue(witness_is_constructible(form.task, witness(form.task)))
                self.assertTrue(check(form.task, witness(form.task)))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")))
            independent, application, retention = forms
            self.assertEqual(independent.task.answer_denominators, (denominator,))
            self.assertFalse(check(independent.task, Response(entries=[str(whole)])))
            self.assertEqual(application.task.values, (Fraction(whole),))
            self.assertFalse(check(application.task, Response(positions=[Fraction(0)])))
            self.assertEqual(retention.task.answers, (str(whole),))
            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                validate(replace(application, task=replace(application.task, values=(Fraction(0),))))

        seen = set()
        for _ in pool:
            form = choose(lesson, "independent", seen, random.Random(len(seen)))
            assert form is not None
            seen.add(form.mathematical_key)
        self.assertEqual(len(seen), len(pool))
        self.assertIsNone(choose(lesson, "retention", seen, random.Random(1)))
        profile = CourseProgress()
        for index in range(len(pool)):
            self.assertIsNotNone(profile.offer(lesson, "independent", new=True,
                                               now=1000 + index, rng=random.Random(index)))
        profile = CourseProgress.from_data(profile.to_data())
        with self.assertRaisesRegex(ValueError, "All reviewed fresh forms"):
            profile.offer(lesson, "application", now=1100)

    def test_whole_fraction_fixed_evidence_and_fresh_exposures_survive_reload(self):
        lesson = self.lessons["3.NF.A.3c"]
        profile = CourseProgress()
        profile.record(lesson, "independent", True, witness(lesson.independent), now=1000)
        fixed = profile.evidence(lesson, "independent")
        self.assertIsNotNone(fixed)
        first = profile.offer(lesson, "independent", now=1001, rng=random.Random(3))
        assert first is not None
        profile = CourseProgress.from_data(profile.to_data())
        self.assertIsNotNone(profile.evidence(lesson, "independent"))
        self.assertEqual(profile.offer(lesson, "independent", now=1002).id, first.id)
        profile.record(lesson, "independent", True, witness(first.task), now=1002, instance=first)
        second = profile.offer(lesson, "application", now=1003, rng=random.Random(3))
        assert second is not None
        self.assertNotEqual(first.mathematical_key, second.mathematical_key)
        profile.record(lesson, "application", True, witness(second.task), now=1004, instance=second)
        retention = profile.offer(lesson, "retention", now=1004 + DAY + 1, rng=random.Random(3))
        assert retention is not None
        self.assertNotIn(retention.mathematical_key, {first.mathematical_key, second.mathematical_key})
        record = profile.record(lesson, "retention", True, witness(retention.task),
                                now=1004 + DAY + 2, instance=retention)
        self.assertTrue(record.delayed_at)
        self.assertEqual(CourseProgress.from_data(profile.to_data()).to_data(), profile.to_data())

    def test_decimal_place_forms_use_exact_values_and_shared_exposure(self):
        lesson = self.lessons["5.NBT.A.3a"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        keys = {mathematical_key(binding.family, p) for p in pool}
        self.assertEqual(len(keys), len(pool))
        self.assertTrue(keys.isdisjoint(mathematical_key(binding.family, p) for p in binding.excluded))
        self.assertEqual(mathematical_key(binding.family, (1, 2, 100)),
                         mathematical_key(binding.family, (1, 20, 1000)))
        zero_digit = False
        for parameters in pool:
            forms = [build(lesson, stage, parameters) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            for form in forms:
                self.assertTrue(witness_is_constructible(form.task, witness(form.task)))
                self.assertFalse(check(form.task, Response(entries=["1/2"])))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")))
            if forms[2].task.answers == ("0.00",):
                zero_digit = True
        self.assertTrue(zero_digit)
        profile = CourseProgress()
        abandoned = profile.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert abandoned is not None
        profile = CourseProgress.from_data(profile.to_data())
        application = profile.offer(lesson, "application", now=1001, rng=random.Random(3))
        assert application is not None
        self.assertNotEqual(abandoned.mathematical_key, application.mathematical_key)

    def test_grade_three_place_value_forms_share_facts_and_exclude_examples(self):
        lesson = self.lessons["3.NBT.A.2"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        blocked = {mathematical_key(binding.family, p) for p in binding.excluded}
        self.assertTrue(blocked.isdisjoint(mathematical_key(binding.family, p) for p in pool))
        self.assertEqual({p[0] for p in pool}, {0, 1})
        self.assertTrue(any(a == 0 or b == 0 for _, a, b in pool))
        self.assertTrue(any(op == 1 and a == b for op, a, b in pool))
        for op, a, b in pool:
            answer = a + b if op == 0 else a - b
            self.assertTrue(0 <= answer <= 1000)
        profile = CourseProgress()
        independent = profile.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert independent is not None
        profile.record(lesson, "independent", True, witness(independent.task), now=1001, instance=independent)
        application = profile.offer(lesson, "application", now=1002, rng=random.Random(3))
        assert application is not None
        self.assertNotEqual(independent.mathematical_key, application.mathematical_key)
        self.assertIn("cart", application.task.prompt)
        profile.record(lesson, "application", True, witness(application.task), now=1003, instance=application)
        retention = profile.offer(lesson, "retention", now=1003 + DAY + 1, rng=random.Random(3))
        assert retention is not None
        self.assertNotIn(retention.mathematical_key,
                         {independent.mathematical_key, application.mathematical_key})
        record = profile.record(lesson, "retention", True, witness(retention.task),
                                now=1003 + DAY + 2, instance=retention)
        self.assertTrue(record.delayed_at)
        self.assertEqual(CourseProgress.from_data(profile.to_data()).to_data(), profile.to_data())

    def test_decomposition_forms_require_distinct_pairs_and_share_whole_exposure(self):
        lesson = self.lessons["K.OA.A.3"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual(set(pool), {(2,), (3,), (4,), (5,), (10,)})
        self.assertEqual(set(binding.excluded), {(6,), (7,), (8,), (9,)})
        for (total,) in pool:
            forms = [build(lesson, stage, (total,)) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            task = forms[0].task
            for first in range(total + 1):
                for second in range(total + 1):
                    response = Response(entries=[str(first), str(total - first),
                                                 str(second), str(total - second)])
                    self.assertEqual(check(task, response),
                                     sorted((first, total - first)) != sorted((second, total - second)))
            for form in forms:
                self.assertTrue(witness_is_constructible(form.task, witness(form.task)))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")))
            self.assertEqual(forms[1].task.kind, "tiles")
            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                validate(replace(forms[1], task=replace(forms[1].task, counts=(0, total))))
            self.assertFalse(check(task, Response(entries=["0", str(total), str(total), "0"])))

        profile = CourseProgress()
        authored = lesson.independent
        profile.record(lesson, "independent", True, witness(authored), now=1000)
        abandoned = profile.offer(lesson, "application", now=1001, rng=random.Random(1))
        assert abandoned is not None
        profile = CourseProgress.from_data(profile.to_data())
        self.assertTrue(profile.evidence(lesson, "independent").first_unaided)
        independent = profile.offer(lesson, "independent", now=1002, rng=random.Random(1))
        assert independent is not None
        self.assertNotEqual(abandoned.mathematical_key, independent.mathematical_key)
        seen = {mathematical_key(binding.family, p) for p in pool}
        self.assertIsNone(choose(lesson, "retention", seen, random.Random(1)))

    def test_make_ten_assessments_check_split_strategy_and_related_fact_without_reuse(self):
        lesson = self.lessons["1.OA.B.3"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertGreaterEqual(len(pool), 15)
        taught = {(7, 6), (8, 3), (7, 5), (9, 4), (8, 7), (6, 9), (6, 8), (5, 8), (2, 6, 4)}
        self.assertEqual({mathematical_key(binding.family, p) for p in binding.excluded},
                         {mathematical_key(binding.family, p) for p in taught})
        self.assertTrue({mathematical_key(binding.family, p) for p in pool}.isdisjoint(
            {mathematical_key(binding.family, p) for p in taught}))
        positions = set()
        self.assertEqual({len(p) for p in pool}, {2, 3})
        for parameters in pool:
            key = mathematical_key(binding.family, parameters)
            self.assertEqual(key, mathematical_key(binding.family, parameters[::-1]))
            forms = [build(lesson, stage, parameters) for stage in PARAMETER_STAGES]
            self.assertEqual({form.mathematical_key for form in forms}, {key})
            if len(parameters) == 2:
                a, b = parameters
                split, strategy, related = (form.task for form in forms)
                first, second, total = map(int, split.answers)
                self.assertEqual((a + first, first + second, total), (10, b, a + b))
                self.assertEqual(related.answers, (str(b),))
                positions.add(strategy.answer[0])
                self.assertFalse(check(split, Response(entries=[str(first), str(second + 1), str(total)])))
            else:
                a, b, c = parameters
                self.assertEqual(a + b, 10)
                self.assertEqual(forms[1].task.answers, (str(b), str(c), str(a + b + c)))
                positions.add(forms[0].task.answer[0])
                self.assertEqual(forms[2].task.kind, "order")
            for form in forms:
                self.assertTrue(witness_is_constructible(form.task, witness(form.task)))
                self.assertTrue(check(form.task, witness(form.task)))
                corrupted = (replace(form.task, answer=form.task.answer[1:] + form.task.answer[:1])
                             if form.task.kind == "order"
                             else replace(form.task, answer=((form.task.answer[0] + 1) % 4,))
                             if form.task.kind == "select"
                             else replace(form.task, answers=tuple("99" for _ in form.task.answers)))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=corrupted))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")))
        self.assertGreaterEqual(len(positions), 3)
        profile = CourseProgress()
        abandoned = profile.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert abandoned is not None
        profile = CourseProgress.from_data(profile.to_data())
        first = profile.offer(lesson, "independent", now=1001, new=True, rng=random.Random(3))
        assert first is not None
        profile.help_used(lesson, "independent", first)
        record = profile.record(lesson, "independent", True, witness(first.task), now=1002, instance=first)
        self.assertFalse(record.last_first_unaided)
        independent = profile.offer(lesson, "independent", now=1003, new=True, rng=random.Random(3))
        application = profile.offer(lesson, "application", now=1004, rng=random.Random(3))
        assert independent is not None and application is not None
        profile.record(lesson, "independent", True, witness(independent.task), now=1005, instance=independent)
        profile.record(lesson, "application", True, witness(application.task), now=1006, instance=application)
        retention = profile.offer(lesson, "retention", now=1006 + DAY + 1, rng=random.Random(3))
        assert retention is not None
        record = profile.record(lesson, "retention", True, witness(retention.task),
                                now=1006 + DAY + 2, instance=retention)
        self.assertEqual(record.delayed_at, 1006 + DAY + 2)
        self.assertEqual(len({form.mathematical_key for form in
                              (abandoned, first, independent, application, retention)}), 5)
        seen = {mathematical_key(binding.family, p) for p in pool}
        self.assertIsNone(choose(lesson, "retention", seen, random.Random(3)))

    def test_equality_assessments_exclude_taught_facts_and_require_comparison_and_reasoning(self):
        lesson = self.lessons["1.OA.D.7"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertGreater(len(pool), 50)
        taught = {(3, 5), (4, 7), (3, 9), (2, 6), (2, 5), (4, 6),
                  (3, 3), (3, 6), (4, 5), (5, 7), (3, 4)}
        for a, b, c, d in pool:
            self.assertNotIn((a, b), taught)
            self.assertNotIn((c, d), taught)
            self.assertEqual(a + b, c + d)
            key = mathematical_key(binding.family, (a, b, c, d))
            self.assertEqual(key, mathematical_key(binding.family, (d, c, b, a)))
            forms = [build(lesson, stage, (a, b, c, d)) for stage in PARAMETER_STAGES]
            self.assertEqual({form.mathematical_key for form in forms}, {key})
            for form in forms:
                self.assertTrue(witness_is_constructible(form.task, witness(form.task)))
                self.assertTrue(check(form.task, witness(form.task)))
                corrupted = (replace(form.task, answer=((form.task.answer[0] + 1) % 4,))
                             if form.task.kind == "select"
                             else replace(form.task, answers=tuple("wrong" for _ in form.task.answers)))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=corrupted))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")))
        profile = CourseProgress()
        forms = []
        for index, stage in enumerate(PARAMETER_STAGES):
            instance = profile.offer(lesson, stage, now=1000 + index, rng=random.Random(3))
            assert instance is not None
            forms.append(instance)
        self.assertEqual(len({form.mathematical_key for form in forms}), 3)
        self.assertEqual(CourseProgress.from_data(profile.to_data()).to_data(), profile.to_data())

    def test_three_digit_comparisons_cover_each_decisive_place_without_reusing_examples(self):
        lesson = self.lessons["2.NBT.A.4"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        taught = {(582, 528), (504, 499), (472, 527), (836, 796), (618, 581),
                  (618, 605), (581, 605), (426, 462), (591, 519), (308, 380),
                  (700, 70), (245, 245), (617, 671)}
        self.assertEqual(len(pool), 632)
        self.assertEqual({mathematical_key(binding.family, p) for p in binding.excluded},
                         {mathematical_key(binding.family, p) for p in taught})
        self.assertTrue({mathematical_key(binding.family, p) for p in pool}.isdisjoint(
            {mathematical_key(binding.family, p) for p in taught}))
        decisions = set()
        symbols = set()
        answer_positions = set()
        for a, b in pool:
            self.assertEqual(mathematical_key(binding.family, (a, b)),
                             mathematical_key(binding.family, (b, a)))
            forms = [build(lesson, stage, (a, b)) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            for form in forms:
                task = form.task
                self.assertTrue(witness_is_constructible(task, witness(task)))
                self.assertTrue(check(task, witness(task)))
                if form.stage == "independent":
                    symbol = "<" if a < b else ">" if a > b else "="
                    symbols.add(symbol)
                    self.assertEqual(task.answers, (symbol,))
                    corrupted = replace(task, answers=("=" if symbol != "=" else "<",))
                else:
                    answer_positions.add((form.stage, task.answer[0]))
                    corrupted = replace(task, answer=((task.answer[0] + 1) % len(task.cards),))
                    if form.stage == "retention":
                        expected = ("hundreds" if a // 100 != b // 100 else
                                    "tens" if a // 10 % 10 != b // 10 % 10 else
                                    "ones" if a % 10 != b % 10 else "equal")
                        self.assertEqual(task.cards[task.answer[0]], expected)
                        decisions.add(expected)
                self.assertFalse(check(task, witness(corrupted)))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=corrupted))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(task, prompt=task.prompt + " Extra.")))
        self.assertEqual(decisions, {"hundreds", "tens", "ones", "equal"})
        self.assertEqual(symbols, {"<", ">", "="})
        self.assertEqual({position for stage, position in answer_positions if stage == "application"}, {0, 1, 2})
        self.assertEqual({position for stage, position in answer_positions if stage == "retention"}, {0, 1, 2, 3})
        self.assertTrue(any("0" in str(a) or "0" in str(b) for a, b in pool))

    def test_three_digit_comparison_exposure_assistance_and_delayed_retention(self):
        lesson = self.lessons["2.NBT.A.4"]
        profile = CourseProgress()
        abandoned = profile.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert abandoned is not None
        profile = CourseProgress.from_data(profile.to_data())
        first = profile.offer(lesson, "independent", now=1001, new=True, rng=random.Random(3))
        assert first is not None
        profile.help_used(lesson, "independent", first)
        result = profile.record(lesson, "independent", True, witness(first.task), now=1002, instance=first)
        self.assertEqual((result.fresh_first_attempts, result.fresh_unaided), (1, 0))
        independent = profile.offer(lesson, "independent", now=1003, new=True, rng=random.Random(3))
        application = profile.offer(lesson, "application", now=1004, rng=random.Random(3))
        assert independent is not None and application is not None
        profile.record(lesson, "independent", True, witness(independent.task), now=1005, instance=independent)
        profile.record(lesson, "application", True, witness(application.task), now=1006, instance=application)
        retention = profile.offer(lesson, "retention", now=1006 + DAY + 1, rng=random.Random(3))
        assert retention is not None
        result = profile.record(lesson, "retention", True, witness(retention.task),
                                now=1006 + DAY + 2, instance=retention)
        self.assertEqual(result.delayed_at, 1006 + DAY + 2)
        forms = (abandoned, first, independent, application, retention)
        self.assertEqual(len({form.mathematical_key for form in forms}), len(forms))
        seen = {mathematical_key("compare_three_digit", p) for p in parameter_pool(lesson.id)}
        self.assertIsNone(choose(lesson, "retention", seen, random.Random(3)))
        self.assertEqual(CourseProgress.from_data(profile.to_data()).to_data(), profile.to_data())

    def test_kindergarten_stories_exclude_related_taught_facts_and_cover_unknowns(self):
        lesson = self.lessons["K.OA.A.2"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        taught = {(4, 2), (5, 3), (4, 5), (6, 3), (2, 5), (6, 4)}
        self.assertEqual(len(pool), 30)
        self.assertEqual({mathematical_key(binding.family, p) for p in binding.excluded},
                         {mathematical_key(binding.family, p) for p in taught})
        self.assertTrue({mathematical_key(binding.family, p) for p in pool}.isdisjoint(
            {mathematical_key(binding.family, p) for p in taught}))
        story_types = set()
        visual_count = 0
        for a, b in pool:
            self.assertEqual(mathematical_key(binding.family, (a, b)),
                             mathematical_key(binding.family, (b, a)))
            forms = [build(lesson, stage, (a, b)) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            for form in forms:
                task = form.task
                self.assertTrue(witness_is_constructible(task, witness(task)))
                self.assertTrue(check(task, witness(task)))
                if form.stage == "application":
                    self.assertEqual(task.kind, "tiles")
                    wrong = replace(task, counts=(task.counts[0] + 1, task.counts[1]))
                    incorrect = witness(task)
                    if incorrect.cells:
                        cell = next(iter(incorrect.cells))
                        incorrect.cells.pop(cell)
                    else:
                        incorrect.cells[(0, 0)] = 1
                    self.assertFalse(check(task, incorrect))
                else:
                    self.assertFalse(check(task, Response(entries=[str(int(task.answers[0]) + 1)])))
                    wrong = replace(task, answers=(str(int(task.answers[0]) + 1),))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=wrong))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(task, prompt=task.prompt + " Extra.")))
                if task.collection:
                    visual_count += 1
                    self.assertEqual(sum(row.count("x") for row in task.collection[:2]), a)
                    self.assertEqual(sum(row.count("x") for row in task.collection[2:]), b)
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, task=replace(task, collection=(".",) * 4)))
                if form.stage == "application":
                    prompt = task.prompt
                    story_types.add("join-start" if prompt.startswith("Some birds") else
                                    "join-change" if "How many birds joined?" in prompt else
                                    "join-result" if "How many birds are there now?" in prompt else
                                    "take-start" if "did he have at first?" in prompt else
                                    "take-change" if "did he give away?" in prompt else "take-result")
        self.assertEqual(story_types, {"join-start", "join-change", "join-result",
                                       "take-start", "take-change", "take-result"})
        self.assertGreater(visual_count, 0)
        self.assertIn((0, 0), pool)
        self.assertTrue(any(a + b == 10 for a, b in pool))

    def test_story_model_upgrade_preserves_exposures_and_other_stage_evidence(self):
        lesson = self.lessons["K.OA.A.2"]
        profile = CourseProgress()
        with patch.dict("curriculum.assessments.FAMILY_STAGE_REVISIONS", {}, clear=True):
            old = profile.offer(lesson, "application", now=1000, rng=random.Random(3))
            independent = profile.offer(lesson, "independent", now=1001, rng=random.Random(4))
            assert old is not None and independent is not None
            a, b = old.parameters
            variant = ((a + b) * 7 + min(a, b) * 11 + 1) % 6
            old_task = Task.from_data({
                "kind": "entry", "prompt": old.task.prompt.split(" Paint BLUE")[0],
                "hint": old.task.hint, "explanation": old.task.explanation,
                "labels": ["birds" if variant in (0, 1, 4) else "shells"],
                "answers": [str((a + b, b, b, b, b, a + b)[variant])],
                "answer_formats": ["numeral"],
            })
            old = replace(old, task=old_task)
            with patch("curriculum.assessments._render", return_value=old_task), \
                    patch("curriculum.assessment_validation.validate"):
                profile.record(lesson, "application", True, witness(old.task), now=1002, instance=old)
            profile.record(lesson, "independent", True, witness(independent.task), now=1003, instance=independent)
            saved = profile.to_data()
        restored = CourseProgress.from_data(saved)
        self.assertIsNone(restored.evidence(lesson, "application"))
        self.assertIsNotNone(restored.evidence(lesson, "independent"))
        replacement = restored.offer(lesson, "application", now=1004, rng=random.Random(3))
        assert replacement is not None
        self.assertEqual(replacement.task.kind, "tiles")
        self.assertNotEqual(replacement.mathematical_key, old.mathematical_key)
        self.assertIn(old.id, restored.forms)
        incorrect = witness(replacement.task)
        if incorrect.cells:
            incorrect.cells.pop(next(iter(incorrect.cells)))
        else:
            incorrect.cells[(0, 0)] = 1
        result = restored.record(lesson, "application", False, incorrect, now=1005, instance=replacement)
        self.assertEqual((result.attempts, result.successes, result.fresh_unaided), (1, 0, 0))
        self.assertEqual(CourseProgress.from_data(restored.to_data()).to_data(), restored.to_data())

    def test_kindergarten_story_exposure_assistance_and_delayed_retention(self):
        lesson = self.lessons["K.OA.A.2"]
        profile = CourseProgress()
        abandoned = profile.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert abandoned is not None
        profile = CourseProgress.from_data(profile.to_data())
        first = profile.offer(lesson, "independent", now=1001, new=True, rng=random.Random(3))
        assert first is not None
        profile.help_used(lesson, "independent", first)
        result = profile.record(lesson, "independent", True, witness(first.task), now=1002, instance=first)
        self.assertEqual((result.fresh_first_attempts, result.fresh_unaided), (1, 0))
        independent = profile.offer(lesson, "independent", now=1003, new=True, rng=random.Random(3))
        application = profile.offer(lesson, "application", now=1004, rng=random.Random(3))
        assert independent is not None and application is not None
        profile.record(lesson, "independent", True, witness(independent.task), now=1005, instance=independent)
        profile.record(lesson, "application", True, witness(application.task), now=1006, instance=application)
        retention = profile.offer(lesson, "retention", now=1006 + DAY + 1, rng=random.Random(3))
        assert retention is not None
        result = profile.record(lesson, "retention", True, witness(retention.task),
                                now=1006 + DAY + 2, instance=retention)
        self.assertEqual(result.delayed_at, 1006 + DAY + 2)
        forms = (abandoned, first, independent, application, retention)
        self.assertEqual(len({form.mathematical_key for form in forms}), len(forms))
        seen = {mathematical_key("kindergarten_story", p) for p in parameter_pool(lesson.id)}
        self.assertIsNone(choose(lesson, "retention", seen, random.Random(3)))
        self.assertEqual(CourseProgress.from_data(profile.to_data()).to_data(), profile.to_data())

    def test_numeral_comparison_forms_exclude_taught_pairs_and_have_correct_answers(self):
        lesson = self.lessons["K.CC.C.7"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        excluded = {(7, 4), (8, 5), (4, 4), (9, 2), (9, 6), (2, 6), (3, 8), (5, 4), (1, 7), (10, 8)}
        self.assertEqual(len(pool), 56)
        self.assertEqual({mathematical_key(binding.family, p) for p in binding.excluded},
                         {mathematical_key(binding.family, p) for p in excluded})
        self.assertTrue({mathematical_key(binding.family, p) for p in pool}.isdisjoint(
            {mathematical_key(binding.family, p) for p in excluded}))
        comparisons = set()
        for a, b in pool:
            symbol = "<" if a < b else ">" if a > b else "="
            comparisons.add(symbol)
            self.assertEqual(mathematical_key(binding.family, (a, b)),
                             mathematical_key(binding.family, (b, a)))
            forms = [build(lesson, stage, (a, b)) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            for form in forms:
                task = form.task
                self.assertTrue(witness_is_constructible(task, witness(task)))
                self.assertTrue(check(task, witness(task)))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(task, prompt=task.prompt + " Extra.")))
                if form.stage == "independent":
                    self.assertEqual(task.labels, (f"{a} __ {b}",))
                    self.assertEqual(task.answers, (symbol,))
                    corrupted = replace(task, answers=("=" if symbol != "=" else "<",))
                elif form.stage == "application":
                    self.assertEqual(task.answers, ("equal" if a == b else str(max(a, b)),))
                    corrupted = replace(task, answers=("wrong",))
                else:
                    self.assertEqual(task.cards[task.answer[0]], f"{a} {symbol} {b}")
                    corrupted = replace(task, answer=((task.answer[0] + 1) % 3,))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=corrupted))
        self.assertEqual(comparisons, {"<", "=", ">"})
        self.assertTrue(any(0 in pair for pair in pool))
        self.assertTrue(any(a == b for a, b in pool))

    def test_numeral_comparison_stages_share_exposure_and_delayed_evidence(self):
        lesson = self.lessons["K.CC.C.7"]
        profile = CourseProgress()
        abandoned = profile.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert abandoned is not None
        profile = CourseProgress.from_data(profile.to_data())
        first = profile.offer(lesson, "independent", now=1001, new=True, rng=random.Random(3))
        assert first is not None
        profile.help_used(lesson, "independent", first)
        result = profile.record(lesson, "independent", True, witness(first.task), now=1002, instance=first)
        self.assertEqual((result.fresh_first_attempts, result.fresh_unaided), (1, 0))
        independent = profile.offer(lesson, "independent", now=1003, new=True, rng=random.Random(3))
        assert independent is not None
        profile.record(lesson, "independent", True, witness(independent.task), now=1004, instance=independent)
        application = profile.offer(lesson, "application", now=1005, rng=random.Random(3))
        assert application is not None
        profile.record(lesson, "application", True, witness(application.task), now=1006, instance=application)
        retention = profile.offer(lesson, "retention", now=1006 + DAY + 1, rng=random.Random(3))
        assert retention is not None
        result = profile.record(lesson, "retention", True, witness(retention.task),
                                now=1006 + DAY + 2, instance=retention)
        self.assertEqual(result.delayed_at, 1006 + DAY + 2)
        forms = (abandoned, first, independent, application, retention)
        self.assertEqual(len({form.mathematical_key for form in forms}), len(forms))
        seen = {mathematical_key("compare_numerals", p) for p in parameter_pool(lesson.id)}
        self.assertIsNone(choose(lesson, "retention", seen, random.Random(3)))
        self.assertEqual(CourseProgress.from_data(profile.to_data()).to_data(), profile.to_data())

    def test_one_more_assessments_exclude_taught_facts_and_check_each_representation(self):
        lesson = self.lessons["K.CC.B.4c"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual({n for n, in pool}, {0, 1, 2, 10, 11, 12, 13, 14, 15, 16})
        self.assertTrue({mathematical_key(binding.family, p) for p in pool}.isdisjoint(
            {mathematical_key(binding.family, p) for p in binding.excluded}))
        for n, in pool:
            forms = [build(lesson, stage, (n,)) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            for form in forms:
                task = form.task
                self.assertTrue(witness_is_constructible(task, witness(task)))
                self.assertTrue(check(task, witness(task)))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(task, prompt=task.prompt + " Extra.")))
                if form.stage == "application":
                    self.assertEqual(task.counts, (n, 1))
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, task=replace(task, counts=(n, 2))))
                else:
                    self.assertEqual(task.answers, (str(n + 1),))
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, task=replace(task, answers=(str(n),))))
                if form.stage == "independent":
                    self.assertEqual(sum(row.count("x") for row in task.collection[:2]), n)
                    self.assertEqual(sum(row.count("x") for row in task.collection[2:]), 1)
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, task=replace(task, collection_groups=False)))
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, task=replace(task, collection=(".",) * 4)))

    def test_one_more_exposure_assistance_delayed_review_and_exhaustion(self):
        lesson = self.lessons["K.CC.B.4c"]
        profile = CourseProgress()
        abandoned = profile.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert abandoned is not None
        profile = CourseProgress.from_data(profile.to_data())
        first = profile.offer(lesson, "independent", now=1001, new=True, rng=random.Random(3))
        assert first is not None
        profile.help_used(lesson, "independent", first)
        result = profile.record(lesson, "independent", True, witness(first.task), now=1002, instance=first)
        self.assertEqual((result.fresh_first_attempts, result.fresh_unaided), (1, 0))
        independent = profile.offer(lesson, "independent", now=1003, new=True, rng=random.Random(3))
        application = profile.offer(lesson, "application", now=1004, rng=random.Random(3))
        assert independent is not None and application is not None
        profile.record(lesson, "independent", True, witness(independent.task), now=1005, instance=independent)
        profile.record(lesson, "application", True, witness(application.task), now=1006, instance=application)
        retention = profile.offer(lesson, "retention", now=1006 + DAY + 1, rng=random.Random(3))
        assert retention is not None
        result = profile.record(lesson, "retention", True, witness(retention.task),
                                now=1006 + DAY + 2, instance=retention)
        self.assertEqual(result.delayed_at, 1006 + DAY + 2)
        forms = (abandoned, first, independent, application, retention)
        self.assertEqual(len({form.mathematical_key for form in forms}), len(forms))
        seen = {mathematical_key("one_more", p) for p in parameter_pool(lesson.id)}
        self.assertIsNone(choose(lesson, "retention", seen, random.Random(3)))
        self.assertEqual(CourseProgress.from_data(profile.to_data()).to_data(), profile.to_data())

    def test_cardinality_assessments_use_fresh_quantities_and_constructed_sets(self):
        lesson = self.lessons["K.CC.B.4b"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual({n for n, in pool}, set(range(1, 21)) - {4, 5, 6, 7, 8, 9})
        for n, in pool:
            forms = [build(lesson, stage, (n,)) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            for form in forms:
                task = form.task
                self.assertTrue(witness_is_constructible(task, witness(task)))
                if form.stage == "retention":
                    self.assertEqual(task.counts, (n,))
                    corrupted = replace(task, counts=(n - 1,))
                else:
                    self.assertEqual(task.answers, (str(n),))
                    corrupted = replace(task, answers=(str(n + 1),))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=corrupted))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(task, prompt=task.prompt + " Extra.")))
        profile = CourseProgress()
        abandoned = profile.offer(lesson, "independent", now=1000, rng=random.Random(3))
        application = profile.offer(lesson, "application", now=1001, rng=random.Random(3))
        retention = profile.offer(lesson, "retention", now=1002, rng=random.Random(3))
        assert abandoned is not None and application is not None and retention is not None
        self.assertEqual(len({abandoned.mathematical_key, application.mathematical_key,
                              retention.mathematical_key}), 3)
        profile.help_used(lesson, "retention", retention)
        result = profile.record(lesson, "retention", True, witness(retention.task), now=1003, instance=retention)
        self.assertEqual((result.fresh_first_attempts, result.fresh_unaided), (1, 0))
        self.assertEqual(CourseProgress.from_data(profile.to_data()).to_data(), profile.to_data())
        self.assertIsNone(choose(lesson, "retention",
                                 {mathematical_key(binding.family, p) for p in pool}, random.Random(3)))

    def test_sorting_assessments_count_mixed_lists_and_preserve_distinct_exposure(self):
        lesson = self.lessons["K.MD.B.3"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertGreaterEqual(len(pool), 10)
        self.assertTrue(any(0 in counts for counts in pool))
        blocked = {mathematical_key(binding.family, counts) for counts in binding.excluded}
        for counts in pool:
            self.assertNotIn(mathematical_key(binding.family, counts), blocked)
            self.assertEqual(mathematical_key(binding.family, counts),
                             mathematical_key(binding.family, tuple(reversed(counts))))
            for stage in PARAMETER_STAGES:
                form = build(lesson, stage, counts)
                self.assertTrue(witness_is_constructible(form.task, witness(form.task)))
                validate(form)
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")))
                if stage == "independent":
                    wrong = list(form.task.answers)
                    wrong[0] = str(counts[0] + 1)
                    self.assertFalse(check(form.task, Response(entries=wrong)))
                elif stage == "application":
                    self.assertFalse(check(form.task, Response(indices=list(reversed(form.task.answer)))))
                else:
                    wrong = list(form.task.answers)
                    wrong[1] = str(int(wrong[1]) + 1)
                    self.assertFalse(check(form.task, Response(entries=wrong)))
        profile = CourseProgress()
        forms = [profile.offer(lesson, stage, now=1000 + i, rng=random.Random(i))
                 for i, stage in enumerate(PARAMETER_STAGES)]
        self.assertTrue(all(form is not None for form in forms))
        self.assertEqual(len({form.mathematical_key for form in forms}), 3)
        self.assertEqual(CourseProgress.from_data(profile.to_data()).to_data(), profile.to_data())
        self.assertIsNone(choose(lesson, "retention",
                                 {mathematical_key(binding.family, p) for p in pool}, random.Random(3)))

    def test_kindergarten_counting_builds_and_counts_unseen_collections(self):
        lesson = self.lessons["K.CC.B.5"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual({n for n, in pool}, set(range(1, 21)) - {5, 6, 9, 13, 17})
        for n, in pool:
            for stage in PARAMETER_STAGES:
                form = build(lesson, stage, (n,))
                task = form.task
                response = witness(task)
                self.assertTrue(witness_is_constructible(task, response))
                self.assertTrue(check(task, response))
                self.assertEqual(form.mathematical_key, mathematical_key(binding.family, (n,)))
                if stage == "application":
                    self.assertEqual(task.counts, (n,))
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, task=replace(task, counts=(n - 1,))))
                else:
                    self.assertEqual(sum(row.count("x") for row in task.collection), n)
                    self.assertEqual(len(task.collection), 5 if stage == "retention" and n <= 10 else 4)
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, task=replace(task, answers=(str(n + 1),))))
                    changed = ("." * len(task.collection[0]), *task.collection[1:])
                    if changed != task.collection:
                        with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                            validate(replace(form, task=replace(task, collection=changed)))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(task, prompt=task.prompt + " Extra.")))

    def test_kindergarten_counting_exposure_is_shared_and_help_is_not_independent(self):
        lesson = self.lessons["K.CC.B.5"]
        profile = CourseProgress()
        abandoned = profile.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert abandoned is not None
        profile = CourseProgress.from_data(profile.to_data())
        first = profile.offer(lesson, "independent", now=1001, new=True, rng=random.Random(3))
        assert first is not None
        profile.help_used(lesson, "independent", first)
        result = profile.record(lesson, "independent", True, witness(first.task), now=1002, instance=first)
        self.assertEqual((result.fresh_first_attempts, result.fresh_unaided), (1, 0))
        application = profile.offer(lesson, "application", now=1003, rng=random.Random(3))
        retention = profile.offer(lesson, "retention", now=1004, rng=random.Random(3))
        assert application is not None and retention is not None
        self.assertEqual(len({form.mathematical_key for form in (abandoned, first, application, retention)}), 4)

    def test_kindergarten_group_comparison_uses_distinct_group_sizes_and_valid_models(self):
        lesson = self.lessons["K.CC.C.6"]
        binding = binding_for(lesson)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual(len(pool), 58)
        self.assertIn((0, 0), pool)
        self.assertEqual(len({mathematical_key(binding.family, p) for p in pool}), len(pool))
        self.assertTrue({mathematical_key(binding.family, p) for p in pool}.isdisjoint(
            {mathematical_key(binding.family, p) for p in binding.excluded}))
        answers = set()
        for a, b in pool:
            self.assertEqual(mathematical_key(binding.family, (a, b)),
                             mathematical_key(binding.family, (b, a)))
            for stage in PARAMETER_STAGES:
                form = build(lesson, stage, (a, b))
                response = witness(form.task)
                self.assertTrue(witness_is_constructible(form.task, response))
                self.assertTrue(check(form.task, response))
                answers.add(form.task.answers[0])
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, answers=("incorrect",))))
                if form.task.collection and (a or b):
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, task=replace(form.task, collection=(".",) * 4)))
                if form.task.collection:
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, task=replace(form.task, collection_groups=False)))
        self.assertEqual(answers, {"more", "fewer", "equal"})

    def test_kindergarten_comparisons_share_exposure_across_stages_and_restart(self):
        lesson = self.lessons["K.CC.C.6"]
        profile = CourseProgress()
        abandoned = profile.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert abandoned is not None
        profile = CourseProgress.from_data(profile.to_data())
        application = profile.offer(lesson, "application", now=1001, rng=random.Random(3))
        assert application is not None
        self.assertNotEqual(abandoned.mathematical_key, application.mathematical_key)
        profile.record(lesson, "application", True, witness(application.task), now=1002, instance=application)
        retention = profile.offer(lesson, "retention", now=1003, rng=random.Random(3))
        assert retention is not None
        self.assertEqual(len({abandoned.mathematical_key, application.mathematical_key,
                              retention.mathematical_key}), 3)

    def test_grade_three_group_families_vary_structure_without_reusing_facts(self):
        for key in ("3.OA.A.3", "3.OA.A.4"):
            lesson = self.lessons[key]
            binding = binding_for(lesson)
            assert binding is not None
            pool = parameter_pool(key)
            self.assertGreaterEqual(len(pool), 45)
            self.assertEqual({p[2] for p in pool}, set(range(6)))
            blocked = {mathematical_key(binding.family, p) for p in binding.excluded}
            identities = {mathematical_key(binding.family, p) for p in pool}
            self.assertEqual(len(identities), len(pool))
            self.assertTrue(blocked.isdisjoint(identities))
            for stage in PARAMETER_STAGES:
                forms = [build(lesson, stage, p).task for p in pool]
                if key == "3.OA.A.3" and stage == "independent":
                    self.assertEqual({task.kind for task in forms}, {"tiles"})
                elif stage == "application" or key == "3.OA.A.3":
                    self.assertEqual({task.labels[0] for task in forms}, {"shells", "centimeters", "rows"})
                else:
                    self.assertEqual({(task.prompt.split()[2], task.prompt.replace(".", "").split().index("?"))
                                      for task in forms},
                                     {("*", 1), ("*", 3), ("*", 5),
                                      ("/", 1), ("/", 3), ("/", 5)})
            for a, b, variant in pool:
                self.assertEqual(mathematical_key(binding.family, (a, b, variant)),
                                 mathematical_key(binding.family, (b, a, (variant + 1) % 6)))
                forms = [build(lesson, stage, (a, b, variant)) for stage in PARAMETER_STAGES]
                self.assertEqual(len({form.mathematical_key for form in forms}), 1)
                for form in forms:
                    with self.subTest(lesson=key, stage=form.stage, parameters=form.parameters):
                        response = witness(form.task)
                        self.assertTrue(witness_is_constructible(form.task, response))
                        self.assertTrue(check(form.task, response))
                        with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                            validate(replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")))
                        if form.task.kind == "entry":
                            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                                validate(replace(form, task=replace(form.task, answers=("999",))))
                            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                                validate(replace(form, task=replace(form.task, one_to_one=True)))
                        else:
                            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                                validate(replace(form, task=replace(form.task, counts=(a*b-1,))))
            self.assertEqual(build(lesson, "independent", pool[0]).task.kind,
                             "tiles" if key.endswith(".3") else "entry")

    def test_grade_three_group_exposures_and_evidence_stay_separate_across_stages(self):
        for key in ("3.OA.A.3", "3.OA.A.4"):
            lesson = self.lessons[key]
            profile = CourseProgress()
            abandoned = profile.offer(lesson, "independent", now=1000, rng=random.Random(1))
            first = profile.offer(lesson, "independent", now=1001, new=True, rng=random.Random(1))
            assert abandoned is not None and first is not None
            self.assertNotEqual(abandoned.mathematical_key, first.mathematical_key)
            profile.help_used(lesson, "independent", first)
            result = profile.record(lesson, "independent", True, witness(first.task), now=1002, instance=first)
            self.assertEqual((result.fresh_first_attempts, result.fresh_unaided), (1, 0))
            independent = profile.offer(lesson, "independent", now=1003, new=True, rng=random.Random(1))
            assert independent is not None
            profile.record(lesson, "independent", True, witness(independent.task), now=1004, instance=independent)
            application = profile.offer(lesson, "application", now=1005, rng=random.Random(1))
            assert application is not None
            profile.record(lesson, "application", True, witness(application.task), now=1006, instance=application)
            retention = profile.offer(lesson, "retention", now=1006 + DAY + 1, rng=random.Random(1))
            assert retention is not None
            self.assertEqual(len({form.mathematical_key for form in
                                  (abandoned, first, independent, application, retention)}), 5)
            result = profile.record(lesson, "retention", True, witness(retention.task),
                                    now=1006 + DAY + 2, instance=retention)
            self.assertEqual(result.delayed_at, 1006 + DAY + 2)

    def test_related_group_lessons_share_exposure_and_example_exclusions(self):
        first, second = (self.lessons[key] for key in ("3.OA.A.3", "3.OA.A.4"))
        first_binding, second_binding = binding_for(first), binding_for(second)
        assert first_binding is not None and second_binding is not None
        self.assertEqual({mathematical_key(first_binding.family, p) for p in first_binding.excluded},
                         {mathematical_key(second_binding.family, p) for p in second_binding.excluded})
        profile = CourseProgress()
        abandoned = profile.offer(first, "application", now=1000, rng=random.Random(3))
        assert abandoned is not None
        profile = CourseProgress.from_data(profile.to_data())
        other = profile.offer(second, "application", now=1001, rng=random.Random(3))
        assert other is not None
        self.assertNotEqual(abandoned.mathematical_key, other.mathematical_key)
        self.assertEqual(mathematical_key("group_story", (3, 5, 0)),
                         mathematical_key("group_unknown", (5, 3, 5)))

    def test_row_array_forms_require_equations_and_share_facts_across_stages(self):
        lesson = self.lessons["2.OA.C.4"]
        binding = binding_for(lesson)
        self.assertIsNotNone(binding)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual(len(pool), 6)
        self.assertTrue(any(rows == 1 for rows, _ in pool))
        self.assertTrue(any(columns == 1 for _, columns in pool))
        self.assertIn((5, 5), pool)
        self.assertEqual(mathematical_key(binding.family, (2, 3)), mathematical_key(binding.family, (3, 2)))
        self.assertTrue({mathematical_key(binding.family, p) for p in binding.excluded}.isdisjoint(
            {mathematical_key(binding.family, p) for p in pool}))
        for rows, columns in pool:
            forms = [build(lesson, stage, (rows, columns)) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            self.assertEqual([form.task.show_array for form in forms], [True, False, False])
            for form in forms:
                self.assertEqual(form.task.row_equation, (rows, columns))
                self.assertTrue(witness_is_constructible(form.task, witness(form.task)))
                self.assertTrue(check(form.task, witness(form.task)))
                self.assertFalse(check(form.task, Response(entries=[str(rows*columns)])))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, answers=("1=999",))))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, row_equation=(rows, columns % 5 + 1))))
        progress = CourseProgress()
        first = progress.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert first is not None
        progress.help_used(lesson, "independent", first)
        restored = CourseProgress.from_data(progress.to_data())
        self.assertEqual(restored.offer(lesson, "independent", now=1001), first)
        record = restored.record(lesson, "independent", True, witness(first.task), now=1002, instance=first)
        self.assertFalse(record.last_first_unaided)
        following = restored.offer(lesson, "retention", now=1003, rng=random.Random(3))
        assert following is not None
        self.assertNotEqual(first.mathematical_key, following.mathematical_key)

    def test_ruler_forms_check_endpoints_difference_and_missing_length(self):
        lesson = self.lessons["2.MD.A.4"]
        binding = binding_for(lesson)
        self.assertIsNotNone(binding)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual(len(pool), 64)
        self.assertEqual({p[0] for p in pool}, {0, 1})
        self.assertEqual({a > b for _, a, b in pool}, {True, False})
        self.assertTrue({mathematical_key(binding.family, p) for p in binding.excluded}.isdisjoint(
            {mathematical_key(binding.family, p) for p in pool}))
        self.assertEqual(mathematical_key(binding.family, (0, 4, 7)),
                         mathematical_key(binding.family, (1, 7, 4)))
        for parameters in pool:
            code, a, b = parameters
            forms = [build(lesson, stage, parameters) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            self.assertEqual(forms[0].task.ruler, (("cm", "inches")[code], a, b))
            self.assertEqual(forms[0].task.answers, (str(a), str(b), str(abs(a-b))))
            self.assertEqual(forms[2].task.answers, (str(min(a, b)),))
            self.assertIsNone(forms[2].task.ruler)
            for form in forms:
                self.assertTrue(witness_is_constructible(form.task, witness(form.task)))
                self.assertTrue(check(form.task, witness(form.task)))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")))
                changed = list(form.task.answers)
                changed[-1] = str(int(changed[-1]) + 1)
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, answers=tuple(changed))))
            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                validate(replace(forms[0], task=replace(forms[0].task, ruler=(("cm", "inches")[code], b, a))))
        progress = CourseProgress()
        first = progress.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert first is not None
        progress.help_used(lesson, "independent", first)
        restored = CourseProgress.from_data(progress.to_data())
        self.assertEqual(restored.offer(lesson, "independent", now=1001), first)
        record = restored.record(lesson, "independent", True, witness(first.task), now=1002, instance=first)
        self.assertFalse(record.last_first_unaided)
        following = restored.offer(lesson, "retention", now=1003, rng=random.Random(3))
        assert following is not None
        self.assertNotEqual(first.mathematical_key, following.mathematical_key)

    def test_money_forms_count_coins_spend_and_record_dollars(self):
        lesson = self.lessons["2.MD.C.8"]
        binding = binding_for(lesson)
        self.assertIsNotNone(binding)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual(len(pool), 218)
        self.assertTrue(set(binding.excluded).isdisjoint(pool))
        totals = set()
        changes = set()
        for parameters in pool:
            q, d, n, pennies = parameters
            total = 25*q + 10*d + 5*n + pennies
            totals.add(total)
            forms = [build(lesson, stage, parameters) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            self.assertEqual(forms[0].task.answers, (str(total),))
            self.assertEqual(Fraction(forms[2].task.answers[0]), Fraction(total, 100))
            changes.add(int(forms[1].task.answers[0]))
            for form in forms:
                self.assertTrue(witness_is_constructible(form.task, witness(form.task)))
                self.assertTrue(check(form.task, witness(form.task)))
                if form.stage != "retention":
                    self.assertFalse(check(form.task, Response(entries=["$" + form.task.answers[0]])))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")))
                bad_answer = "9.99" if form.stage == "retention" else "999"
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, answers=(bad_answer,))))
        self.assertIn(0, changes)
        self.assertTrue(any(total < 100 for total in totals))
        self.assertTrue(any(total >= 100 for total in totals))
        progress = CourseProgress()
        first = progress.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert first is not None
        progress.help_used(lesson, "independent", first)
        restored = CourseProgress.from_data(progress.to_data())
        self.assertEqual(restored.offer(lesson, "independent", now=1001), first)
        record = restored.record(lesson, "independent", True, witness(first.task), now=1002, instance=first)
        self.assertFalse(record.last_first_unaided)
        following = restored.offer(lesson, "application", now=1003, rng=random.Random(3))
        assert following is not None
        self.assertNotEqual(first.mathematical_key, following.mathematical_key)

    def test_clock_forms_use_distinct_times_and_correct_hand_positions(self):
        lesson = self.lessons["1.MD.B.3"]
        pool = parameter_pool(lesson.id)
        self.assertEqual(len(pool), 17)
        self.assertTrue({(12, 0), (12, 30)} <= set(pool))
        for hour, minute in pool:
            forms = [build(lesson, stage, (hour, minute)) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            for form in forms:
                task = form.task
                self.assertEqual(task.answers, (str(hour), str(minute)))
                self.assertTrue(check(task, witness(task)))
                self.assertFalse(check(task, Response(entries=[str(hour % 12 + 1), str(minute)])))
                self.assertEqual(task.clock, () if form.stage == "retention" else (hour, minute))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(task, answers=(str(hour % 12 + 1), str(minute)))))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(task, prompt=task.prompt + " Extra.")))
                if task.clock:
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, task=replace(task, clock=(hour, 30-minute))))
        seen = {mathematical_key("half_hour_clock", pool[0])}
        self.assertNotIn(choose(lesson, "application", seen, random.Random(1)).mathematical_key, seen)

    def test_clock_form_resumes_with_help_and_shared_exposure(self):
        lesson = self.lessons["1.MD.B.3"]
        progress = CourseProgress()
        original = progress.offer(lesson, "independent", now=1000, rng=random.Random(3))
        self.assertIsNotNone(original)
        assert original is not None
        progress.help_used(lesson, "independent", original)
        restored = CourseProgress.from_data(progress.to_data())
        resumed = restored.offer(lesson, "independent", now=1001)
        self.assertEqual(resumed, original)
        record = restored.record(lesson, "independent", True, witness(original.task), now=1002, instance=original)
        self.assertFalse(record.last_first_unaided)
        following = restored.offer(lesson, "application", now=1003, rng=random.Random(3))
        self.assertIsNotNone(following)
        assert following is not None
        self.assertNotEqual(original.mathematical_key, following.mathematical_key)

    def test_teen_forms_group_ten_and_vary_stage_tasks_without_reusing_totals(self):
        lesson = self.lessons["K.NBT.A.1"]
        pool = parameter_pool(lesson.id)
        self.assertEqual(set(pool), {(11,), (12,), (13,), (17,), (19,)})
        for parameters in pool:
            total, = parameters
            forms = [build(lesson, stage, parameters) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            construction, story, retrieval = forms
            self.assertEqual(construction.task.counts, (10, total - 10))
            self.assertTrue(check(construction.task, witness(construction.task)))
            scattered = dict(witness(construction.task).cells)
            scattered[(0, 0)] = 2
            scattered[(total - 11, 1)] = 1
            self.assertFalse(check(construction.task, Response(cells=scattered)))
            self.assertEqual(story.task.answers, (str(total - 10),))
            self.assertEqual(retrieval.task.answers, (str(total - 10),))
            for form in forms:
                validate(form)
                self.assertTrue(check(form.task, witness(form.task)))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")))
            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                validate(replace(construction, task=replace(construction.task, blue_tens_rows=False)))
            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                validate(replace(story, task=replace(story.task, answers=(str(total - 9),))))
        seen = {mathematical_key("teen", pool[0])}
        self.assertNotIn(choose(lesson, "application", seen, random.Random(1)).mathematical_key, seen)

    def test_revised_teen_generator_retires_old_evidence_but_retains_exposure(self):
        lesson = self.lessons["K.NBT.A.1"]
        binding = BINDINGS[lesson.id]
        parameter_pool(lesson.id)
        old_binding = replace(binding, excluded=((15,), (16,), (14,), (18,), (19,), (17,)))
        progress = CourseProgress()
        with patch.dict(BINDINGS, {lesson.id: old_binding}):
            old = progress.offer(lesson, "independent", now=1000, rng=random.Random(3))
            self.assertIsNotNone(old)
            assert old is not None
            progress.record(lesson, "independent", True, witness(old.task), now=1001, instance=old)
        self.assertIsNone(progress.evidence(lesson, "independent"))
        restored = CourseProgress.from_data(progress.to_data())
        new = restored.offer(lesson, "independent", now=1002, rng=random.Random(3))
        self.assertIsNotNone(new)
        assert new is not None
        self.assertNotEqual(old.mathematical_key, new.mathematical_key)

    def test_grade_one_story_forms_cover_unknowns_without_repeating_facts(self):
        lesson = self.lessons["1.OA.A.1"]
        binding = binding_for(lesson)
        self.assertIsNotNone(binding)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual(len(pool), 94)
        self.assertEqual({kind for kind, _, _ in pool}, {0, 1, 2, 3})
        blocked = {tuple(sorted(pair)) for pair in ((8, 3), (8, 5), (5, 7), (4, 5), (8, 6), (6, 4))}
        self.assertTrue(blocked.isdisjoint({tuple(sorted((a, b))) for _, a, b in pool}))
        self.assertEqual(mathematical_key("word_problem", (0, 3, 5)),
                         mathematical_key("word_problem", (2, 5, 3)))
        for parameters in pool:
            kind, a, b = parameters
            self.assertTrue(1 <= a <= b and a + b <= 20)
            for stage in PARAMETER_STAGES:
                form = build(lesson, stage, parameters)
                self.assertTrue(witness_is_constructible(form.task, witness(form.task)))
                self.assertTrue(check(form.task, witness(form.task)))
                self.assertEqual(form.task.answers, (str(a + b if kind == 1 else b),))
                corrupted = replace(form.task, answers=(str(int(form.task.answers[0]) + 1),))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=corrupted))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")))
        seen = {mathematical_key(binding.family, pool[0])}
        self.assertNotIn(choose(lesson, "application", seen, random.Random(1)).mathematical_key, seen)

    def test_grade_two_two_step_forms_cover_operation_orders_and_unknown_starts(self):
        lesson = self.lessons["2.OA.A.1"]
        binding = binding_for(lesson)
        self.assertIsNotNone(binding)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        self.assertEqual(len(pool), 618)
        self.assertEqual({(first > 0, second > 0) for _, first, second in pool},
                         {(False, False), (False, True), (True, False), (True, True)})
        blocked = {mathematical_key(binding.family, p) for p in binding.excluded}
        self.assertTrue(blocked.isdisjoint({mathematical_key(binding.family, p) for p in pool}))
        self.assertEqual(mathematical_key(binding.family, (28, -9, 6)),
                         mathematical_key(binding.family, (28, 6, -9)))
        for parameters in pool:
            start, first, second = parameters
            self.assertTrue(all(0 <= amount <= 100 for amount in (start, start + first, start + first + second)))
            forms = [build(lesson, stage, parameters) for stage in PARAMETER_STAGES]
            self.assertEqual(len({form.mathematical_key for form in forms}), 1)
            for form in forms:
                expected = start if form.stage == "retention" else start + first + second
                self.assertEqual(form.task.answers, (str(expected),))
                self.assertTrue(check(form.task, witness(form.task)))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, answers=(str(expected + 1),))))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra.")))
        seen = {mathematical_key(binding.family, pool[0])}
        self.assertNotIn(choose(lesson, "retention", seen, random.Random(1)).mathematical_key, seen)

    def test_every_registered_family_has_constructible_independently_checked_stage_forms(self):
        for key in BINDINGS:
            lesson = self.lessons[key]
            self.assertIsNotNone(binding_for(lesson))
            pool = parameter_pool(key)
            for stage in PARAMETER_STAGES:
                for parameters in (pool[0], pool[len(pool)//2], pool[-1]):
                    with self.subTest(lesson=key, stage=stage, parameters=parameters):
                        instance = build(lesson, stage, parameters)
                        validate(instance)
                        self.assertTrue(witness_is_constructible(instance.task, witness(instance.task)))

    def test_separate_oracle_rejects_bad_answers_even_when_the_grader_accepts_their_witness(self):
        for key in BINDINGS:
            instance = build(self.lessons[key], "application", parameter_pool(key)[0])
            task = instance.task
            if instance.family == "fraction_compare":
                corrupted = replace(task, answers=(">" if task.answers[0] != ">" else "<",))
            elif instance.family == "affine_equivalence":
                corrupted = replace(task, answers=("no" if task.answers[0] == "yes" else "yes",))
            elif instance.family == "compare_groups":
                corrupted = replace(task, answers=("fewer" if task.answers[0] != "fewer" else "more",))
            elif instance.family == "compare_numerals":
                corrupted = replace(task, answers=("0" if task.answers[0] == "equal" else "equal",))
            elif instance.family == "decimal_place":
                corrupted = replace(task, answers=("9.999",))
            elif instance.family == "row_array":
                rows, columns = task.row_equation
                wrong_columns = columns % 5 + 1
                wrong_equation = " + ".join([str(wrong_columns)] * rows) + f" = {rows * wrong_columns}"
                corrupted = replace(task, row_equation=(rows, wrong_columns), answers=(wrong_equation,))
            elif instance.family == "sort_groups":
                corrupted = replace(task, answer=tuple(reversed(task.answer)))
            elif task.kind == "number_line":
                alternate = next(Fraction(value) for value in range(task.minimum, task.maximum + 1)
                                 if Fraction(value) not in task.values)
                corrupted = replace(task, values=(alternate, *task.values[1:]))
            elif task.kind == "entry" and task.answer_fraction_denominators:
                numerator, denominator = map(int, task.answers[0].split("/"))
                corrupted = replace(task, answers=(f"{numerator + denominator}/{denominator}",))
            elif task.kind == "entry":
                corrupted = replace(task, answers=(str(Fraction(task.answers[0])+1), *task.answers[1:]))
            elif task.kind == "tiles":
                corrupted = replace(task, counts=(task.counts[0]-1 if task.counts[0] else 1, *task.counts[1:]))
            elif task.kind == "select":
                corrupted = replace(task, answer=((task.answer[0] + 1) % len(task.cards),))
            elif task.kind == "order":
                corrupted = replace(task, answer=tuple(reversed(task.answer)), order_dependencies=())
            else:
                corrupted = replace(task, start=task.start+1, stop=task.stop+1)
            with self.subTest(lesson=key):
                self.assertTrue(check(corrupted, witness(corrupted)))
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(replace(instance, task=corrupted))

    def test_cosmetic_stages_commutativity_and_equivalent_operands_do_not_create_novel_math(self):
        pairs = (
            ("binary", (0, 3, 5), (0, 5, 3)),
            ("multiply", (3, 5), (5, 3)),
            ("volume", (2, 3, 4), (4, 2, 3)),
            ("fraction_add", (0, 1, 2, 1, 3), (0, 2, 6, 2, 4)),
            ("fraction_times", (1, 2, 3), (2, 4, 3)),
            ("fraction_compare", (1, 2, 1, 3), (2, 6, 2, 4)),
            ("fraction_area", (1, 2, 1, 3), (2, 6, 2, 4)),
            ("number_line_move", (72, 8, 0), (80, 8, 1)),
            ("powers", (0, 2, 3, -1), (0, 2, -1, 3)),
        )
        for family, left, right in pairs:
            self.assertEqual(mathematical_key(family, left), mathematical_key(family, right))
        lesson = self.lessons["3.OA.A.1"]
        forms = [build(lesson, stage, parameter_pool(lesson.id)[0]) for stage in PARAMETER_STAGES]
        self.assertEqual(len({form.mathematical_key for form in forms}), 1)
        seen = {forms[0].mathematical_key}
        self.assertNotIn(choose(lesson, "application", seen, random.Random(1)).mathematical_key, seen)

    def test_domains_respect_reviewed_number_ranges_and_exclude_taught_facts(self):
        for key, binding in BINDINGS.items():
            blocked = {mathematical_key(binding.family, p) for p in binding.excluded}
            pool = parameter_pool(key)
            self.assertTrue(pool)
            identities = [mathematical_key(binding.family, p) for p in pool]
            self.assertEqual(len(identities), len(set(identities)))
            self.assertFalse(blocked.intersection(identities))
            for p in pool:
                if key == "K.OA.A.5":
                    op, a, b = p
                    self.assertTrue(0 <= (a+b if op == 0 else a-b) <= 5)
                elif key in ("1.OA.C.6", "2.OA.B.2"):
                    op, a, b = p
                    self.assertTrue(0 <= (a+b if op == 0 else a-b) <= 20)
                elif key == "K.NBT.A.1":
                    self.assertIn(p[0], range(11, 20))
                elif key == "3.NF.A.1":
                    self.assertIn(p[1], (2, 3, 4, 6, 8))
                elif key == "4.NF.B.3a":
                    self.assertEqual(p[2], p[4])

    def test_changed_or_unsupported_content_stays_authored_and_stale_bindings_fail_quality(self):
        lesson = self.lessons["3.OA.A.1"]
        changed = replace(lesson, worked=lesson.worked + " Changed.")
        self.assertIsNone(binding_for(changed))
        self.assertIsNone(CourseProgress().offer(changed, "independent", now=1000))
        report = validate_generated((changed,))
        self.assertTrue(report.has_errors)
        self.assertEqual(report.findings[0].code, "stale_generator_binding")
        self.assertIsNone(CourseProgress().offer(self.lessons["ENRICH.3"], "application", now=1000))
        with self.assertRaises(ValueError):
            build(lesson, "guided", parameter_pool(lesson.id)[0])
        with self.assertRaises(ValueError):
            build(lesson, "independent", (9999, 9999))

    def test_fraction_form_revision_invalidates_evidence_but_retains_exposure(self):
        lesson = self.lessons["3.NF.A.1"]
        legacy = replace(lesson, independent=replace(lesson.independent, answer_denominators=()))
        original = replace(BINDINGS[lesson.id], source=source_fingerprint(legacy))
        self.assertEqual(original.source, "9ab2866345cb8444b485153842db75451c3efd75ec14ce8076e823b994106913")
        self.assertIsNone(binding_for(legacy))
        progress = CourseProgress()
        with patch.dict(BINDINGS, {lesson.id: original}):
            old_form = progress.offer(legacy, "independent", now=1000, rng=random.Random(3))
            self.assertIsNotNone(old_form)
            assert old_form is not None
            progress.record(legacy, "independent", True, witness(old_form.task), now=1001, instance=old_form)
        self.assertIsNone(progress.evidence(lesson, "independent"))
        new_form = progress.offer(lesson, "independent", now=1002, rng=random.Random(3))
        self.assertIsNotNone(new_form)
        assert new_form is not None
        self.assertNotEqual(old_form.mathematical_key, new_form.mathematical_key)

    def test_ribbon_explanation_revision_invalidates_evidence_but_retains_exposure(self):
        lesson = self.lessons["6.EE.B.7"]
        old_task = replace(lesson.application, explanation="Undo multiplication by dividing both sides by the nonzero coefficient; verify by substitution. The result is 3/2.")
        legacy = replace(lesson, application=old_task)
        original = replace(BINDINGS[lesson.id], source=source_fingerprint(legacy))
        self.assertEqual(original.source, "62a302678197067f2b35c60285a7431a30a1e22f993d774cb0d8fac55ba766d0")
        self.assertIsNone(binding_for(legacy))
        self.assertIsNotNone(binding_for(lesson))
        excluded = mathematical_key("one_step", (0, 1, 2, 2, 1))
        self.assertNotIn(excluded, {mathematical_key("one_step", p) for p in parameter_pool(lesson.id)})
        progress = CourseProgress()
        progress.record(legacy, "application", True, witness(old_task), now=999)
        self.assertIsNone(progress.evidence(lesson, "application"))
        with patch.dict(BINDINGS, {lesson.id: original}):
            old_form = progress.offer(legacy, "independent", now=1000, rng=random.Random(3))
            self.assertIsNotNone(old_form)
            assert old_form is not None
            progress.record(legacy, "independent", True, witness(old_form.task), now=1001, instance=old_form)
        self.assertIsNone(progress.evidence(lesson, "independent"))
        new_form = progress.offer(lesson, "independent", now=1002, rng=random.Random(3))
        self.assertIsNotNone(new_form)
        assert new_form is not None
        self.assertNotEqual(old_form.mathematical_key, new_form.mathematical_key)

    def test_equal_sharing_revision_invalidates_evidence_but_retains_exposure(self):
        lesson = self.lessons["3.OA.A.2"]
        old_task = replace(lesson.guided, prompt="Share 56 beads among 7 bags. How many per bag?")
        legacy = replace(lesson, guided=old_task)
        original = replace(BINDINGS[lesson.id], source=source_fingerprint(legacy))
        self.assertEqual(original.source, "af2301166f18161f2d435c306276ce8f43b26844062da31b85b96af626620474")
        self.assertIsNone(binding_for(legacy))
        self.assertIsNotNone(binding_for(lesson))
        excluded = mathematical_key("divide", (56, 7))
        self.assertNotIn(excluded, {mathematical_key("divide", p) for p in parameter_pool(lesson.id)})
        progress = CourseProgress()
        progress.record(legacy, "guided", True, witness(old_task), now=999)
        self.assertIsNone(progress.evidence(lesson, "guided"))
        with patch.dict(BINDINGS, {lesson.id: original}):
            old_form = progress.offer(legacy, "independent", now=1000, rng=random.Random(3))
            self.assertIsNotNone(old_form)
            assert old_form is not None
            progress.record(legacy, "independent", True, witness(old_form.task), now=1001, instance=old_form)
        self.assertIsNone(progress.evidence(lesson, "independent"))
        new_form = progress.offer(lesson, "independent", now=1002, rng=random.Random(3))
        self.assertIsNotNone(new_form)
        assert new_form is not None
        self.assertNotEqual(old_form.mathematical_key, new_form.mathematical_key)

    def test_ten_neighbor_revision_invalidates_fresh_evidence_and_retains_exposure(self):
        lesson = self.lessons["1.NBT.C.5"]
        legacy = replace(lesson, application=replace(lesson.application, prompt="Order a number with its ten-neighbors."))
        original = replace(BINDINGS[lesson.id], source=source_fingerprint(legacy))
        self.assertEqual(original.source, "849f4672ace1b1f92e1ad077703273cbfccdb41a9b55ce388ac7e08518311db0")
        self.assertIsNone(binding_for(legacy))
        self.assertIsNotNone(binding_for(lesson))
        progress = CourseProgress()
        with patch.dict(BINDINGS, {lesson.id: original}):
            old_form = progress.offer(legacy, "independent", now=1000, rng=random.Random(3))
            self.assertIsNotNone(old_form)
            assert old_form is not None
            progress.record(legacy, "independent", True, witness(old_form.task), now=1001, instance=old_form)
        self.assertIsNone(progress.evidence(lesson, "independent"))
        new_form = progress.offer(lesson, "independent", now=1002, rng=random.Random(3))
        self.assertIsNotNone(new_form)
        assert new_form is not None
        self.assertNotEqual(old_form.mathematical_key, new_form.mathematical_key)

    def test_counting_prompt_revision_invalidates_fresh_evidence_and_retains_exposure(self):
        lesson = self.lessons["K.CC.A.2"]
        old_retention = Task.from_data({
            "kind": "tiles", "prompt": "Paint exactly 13 counters in the grid. Use BLUE for color 1.",
            "hint": "Count each blue square once.", "explanation": "Thirteen squares represent thirteen counters.",
            "columns": 5, "rows": 4, "counts": [13],
        })
        previous = replace(lesson, retention=old_retention,
                           misconception="Counting a group twice, skipping an object, or restarting at one can change the recorded result; keep one-to-one count and use the final count.")
        legacy = replace(previous,
                         guided=replace(previous.guided, prompt="Continue counting from the displayed start."),
                         independent=replace(previous.independent, prompt="Continue by ones from a different start."))
        original = replace(BINDINGS[lesson.id], source=source_fingerprint(legacy),
                           excluded=((43,), (37,), (91,), (48,), (79,)))
        self.assertEqual(original.source, "35405ee8fb9fc998686999802f11fd95d06e9c6f150a960ac5f3798903d173a3")
        self.assertEqual(source_fingerprint(previous), "7c6a8fc1e69864f78c16f691255d0ce6ed57141cf2203e26ef322343e01e691c")
        self.assertIsNone(binding_for(legacy))
        self.assertIsNone(binding_for(previous))
        self.assertNotIn((67,), parameter_pool(lesson.id))
        progress = CourseProgress()
        with patch.dict(BINDINGS, {lesson.id: original}):
            old_form = progress.offer(legacy, "independent", now=1000, rng=random.Random(3))
            self.assertIsNotNone(old_form)
            assert old_form is not None
            progress.record(legacy, "independent", True, witness(old_form.task), now=1001, instance=old_form)
        self.assertIsNone(progress.evidence(lesson, "independent"))
        new_form = progress.offer(lesson, "independent", now=1002, rng=random.Random(3))
        self.assertIsNotNone(new_form)
        assert new_form is not None
        self.assertNotEqual(old_form.mathematical_key, new_form.mathematical_key)

    def test_grade_two_regrouping_revision_invalidates_old_fresh_evidence(self):
        lesson = self.lessons["2.NBT.B.5"]
        previous = replace(
            lesson,
            teaching=("Separate hundreds, tens, and ones before applying the operation.",
                      "Regroup a place only by exchanging equal value, such as ten ones for one ten.",
                      "Check the written result with the inverse operation or a place-value estimate."),
            guided=replace(lesson.guided, hint="Track the operation sign and choose a strategy.",
                           explanation="Check with an inverse fact.", labels=("63 - 23", "86 - 22"),
                           answers=("40", "64")),
            independent=replace(lesson.independent, prompt="Find the unknown in each equation.",
                                hint="Use the related operation.", explanation="The missing values balance the equations.",
                                labels=("12 + __ = 16", "18 - __ = 13"), answers=("4", "5")),
            application=replace(lesson.application, prompt="Solve a new pair of facts.",
                                hint="Use place-value parts or count on/back.", explanation="Check with the inverse.",
                                labels=("40 + 23", "64 + 22"), answers=("63", "86")),
            misconception="A digit's value depends on its place; do not treat a tens or hundreds digit as a count of single ones.",
            support_note="This lesson assesses selected in-game examples only; finite exact-response interactions do not establish mastery of every context or subclause in the full grade-level expectation.")
        old_excluded = ((1,63,28),(1,63,23),(1,86,22),(0,12,4),(1,18,5),(0,40,23),(0,64,22),(1,76,38),(0,47,26))
        original = replace(BINDINGS[lesson.id], source=source_fingerprint(previous), excluded=old_excluded)
        self.assertEqual(original.source, "b6ba958c5efd933e4a797561f2a47b3221ace2d8137716a24f5758afedfaa522")
        self.assertIsNone(binding_for(previous))
        progress = CourseProgress()
        with patch.dict(BINDINGS, {lesson.id: original}):
            old_form = progress.offer(previous, "independent", now=1000, rng=random.Random(3))
            self.assertIsNotNone(old_form)
            assert old_form is not None
            progress.record(previous, "independent", True, witness(old_form.task), now=1001, instance=old_form)
        self.assertIsNone(progress.evidence(lesson, "independent"))
        new_form = progress.offer(lesson, "independent", now=1002, rng=random.Random(3))
        self.assertIsNotNone(new_form)
        assert new_form is not None
        self.assertNotEqual(old_form.mathematical_key, new_form.mathematical_key)
        pool = {mathematical_key("binary", p) for p in parameter_pool(lesson.id)}
        for example in ((0,52,29),(1,61,27),(0,38,45),(1,72,36),(0,48,27),(1,63,26)):
            self.assertNotIn(mathematical_key("binary", example), pool)

    def test_three_digit_regrouping_scaffolds_subtraction_without_reusing_examples(self):
        lesson = self.lessons["2.NBT.B.7"]
        self.assertIn("604 = 500 + 90 + 14", lesson.worked)
        self.assertIn("326 + 278 = 604", lesson.worked)
        self.assertIn("502 = 400 + 90 + 12", lesson.guided.hint)
        self.assertEqual(lesson.guided.labels, ("368 + 457", "502 - 176"))
        self.assertTrue(check(lesson.guided, Response(entries=["825", "326"])))
        self.assertFalse(check(lesson.guided, Response(entries=["825", "376"])))
        checked = validate_authored(lesson.guided)
        assert checked is not None
        self.assertTrue(checked.valid)
        corrupted = validate_authored(replace(lesson.guided, answers=("825", "376")))
        assert corrupted is not None
        self.assertFalse(corrupted.valid)
        pool = {mathematical_key("binary", p) for p in parameter_pool(lesson.id)}
        for example in ((0, 326, 158), (1, 604, 278), (0, 368, 457), (1, 502, 176),
                        (1, 603, 275), (1, 742, 368), (0, 475, 268), (0, 519, 386),
                        (1, 900, 456), (1, 731, 285)):
            self.assertNotIn(mathematical_key("binary", example), pool)
        self.assertIsNotNone(binding_for(lesson))
        self.assertFalse(validate_generated((lesson,)).has_errors)

    def test_grade_two_application_samples_the_other_operation_after_fresh_independent_success(self):
        for key in ("2.NBT.B.5", "2.NBT.B.7"):
            lesson = self.lessons[key]
            for operation, seed in ((0, 1), (1, 0)):
                with self.subTest(objective=key, operation=operation):
                    parameters = next(p for p in parameter_pool(key) if p[0] == operation)
                    initial = build(lesson, "independent", parameters)
                    progress = CourseProgress()
                    with patch("course_progress.choose", return_value=initial):
                        independent = progress.offer(lesson, "independent", now=1000)
                    assert independent is not None
                    progress.record(lesson, "independent", True, witness(independent.task),
                                    now=1001, instance=independent)
                    progress = CourseProgress.from_data(progress.to_data())
                    application = progress.offer(lesson, "application", now=1002, rng=random.Random(seed))
                    assert application is not None
                    self.assertEqual(application.parameters[0], 1 - operation)
                    self.assertNotEqual(application.mathematical_key, independent.mathematical_key)
                    self.assertTrue(check(application.task, witness(application.task)))
                    restored = CourseProgress.from_data(progress.to_data())
                    self.assertEqual(restored.offer(lesson, "application", now=1003), application)

    def test_grade_two_complementary_operation_keeps_active_forms_and_reports_exhaustion(self):
        lesson = self.lessons["2.NBT.B.7"]
        progress = CourseProgress()
        active = progress.offer(lesson, "application", now=1000, rng=random.Random(3))
        assert active is not None
        parameters = next(p for p in parameter_pool(lesson.id) if p[0] == active.parameters[0]
                          and mathematical_key("binary", p) != active.mathematical_key)
        initial = build(lesson, "independent", parameters)
        with patch("course_progress.choose", return_value=initial):
            independent = progress.offer(lesson, "independent", now=1001)
        assert independent is not None
        progress.record(lesson, "independent", True, witness(independent.task), now=1002, instance=independent)
        self.assertEqual(progress.offer(lesson, "application", now=1003), active)
        with patch("curriculum.assessments.parameter_pool", return_value=()):
            with self.assertRaisesRegex(ValueError, "No unseen .*operation"):
                progress.offer(lesson, "application", now=1004, new=True)
        self.assertEqual(CourseProgress.from_data(progress.to_data()).offer(
            lesson, "application", now=1005), active)

    def test_grade_two_operation_preference_does_not_infer_fresh_unaided_evidence(self):
        lesson = self.lessons["2.NBT.B.5"]
        parameters = next(p for p in parameter_pool(lesson.id) if p[0] == 0)
        candidate = next(p for p in parameter_pool(lesson.id) if p[0] == 0 and p != parameters)
        for case in ("fixed", "assisted", "retry"):
            with self.subTest(case=case):
                progress = CourseProgress()
                if case == "fixed":
                    progress.record(lesson, "independent", True, witness(lesson.independent), now=1001)
                else:
                    initial = build(lesson, "independent", parameters)
                    with patch("course_progress.choose", return_value=initial):
                        independent = progress.offer(lesson, "independent", now=1000)
                    assert independent is not None
                    if case == "retry":
                        progress.record(lesson, "independent", False, Response(entries=["-999"]),
                                        now=1000.5, instance=independent)
                    progress.record(lesson, "independent", True, witness(independent.task), assisted=case == "assisted",
                                    now=1001, instance=independent)
                same_operation = build(lesson, "application", candidate)
                with patch("course_progress.choose", return_value=same_operation) as choose_form:
                    application = progress.offer(lesson, "application", now=1002)
                choose_form.assert_called_once()
                self.assertEqual(application, same_operation)

    def test_retention_form_does_not_count_delayed_if_check_needs_new_help_after_issue(self):
        lesson = self.lessons["2.NBT.B.7"]
        progress = CourseProgress()
        independent = progress.offer(lesson, "independent", now=1000, rng=random.Random(3))
        assert independent is not None
        progress.record(lesson, "independent", True, witness(independent.task), now=1001, instance=independent)
        application = progress.offer(lesson, "application", now=1002, rng=random.Random(3))
        assert application is not None
        progress.record(lesson, "application", True, witness(application.task), now=1003, instance=application)
        review = progress.offer(lesson, "retention", now=1003 + DAY, rng=random.Random(3))
        assert review is not None
        self.assertTrue(progress.forms[review.id].delayed_eligible)
        progress.help_used(lesson, "independent", independent, now=1004 + DAY)
        progress = CourseProgress.from_data(progress.to_data())
        result = progress.record(lesson, "retention", True, witness(review.task),
                                 now=1005 + DAY, instance=review)
        self.assertFalse(result.delayed_at)
        self.assertFalse(progress.events[-1].delayed)
        CourseProgress.from_data(progress.to_data())

    def test_pending_diagnostic_blocks_delayed_review_after_a_retry(self):
        lesson = self.lessons["2.NBT.B.5"]
        progress = CourseProgress()
        progress.record(lesson, "application", True, witness(lesson.application), now=999)
        parameters = next(p for p in parameter_pool(lesson.id) if p[0] == 0 and p[1] >= p[2] > 0)
        initial = build(lesson, "independent", parameters)
        with patch("course_progress.choose", return_value=initial):
            independent = progress.offer(lesson, "independent", now=1000)
        assert independent is not None
        _, a, b = parameters
        progress.record(lesson, "independent", False, Response(entries=[str(a - b)]),
                        now=1001, instance=independent)
        episode = progress.operation_episode(lesson)
        assert episode is not None
        self.assertEqual(episode.status, "probe")
        progress.record(lesson, "independent", True, witness(independent.task), now=1002, instance=independent)
        progress = CourseProgress.from_data(progress.to_data())
        self.assertFalse(progress.retention_due(lesson, 1002 + 2 * DAY))
        review = progress.offer(lesson, "retention", now=1002 + 2 * DAY, rng=random.Random(3))
        assert review is not None
        self.assertFalse(progress.forms[review.id].delayed_eligible)
        result = progress.record(lesson, "retention", True, witness(review.task),
                                 now=1003 + 2 * DAY, instance=review)
        self.assertFalse(result.delayed_at)

    def test_three_digit_revision_keeps_history_but_expires_pending_diagnostic(self):
        lesson = self.lessons["2.NBT.B.7"]
        legacy = replace(
            lesson,
            discover="At the number-bundling station, a puzzle asks you to compute across hundreds, tens, and ones. Explore a small case first, then look for the rule that makes the next case work.",
            teaching=("Separate hundreds, tens, and ones before applying the operation.",
                      "Regroup a place only by exchanging equal value, such as ten ones for one ten.",
                      "Check the written result with the inverse operation or a place-value estimate."),
            worked="For 326+158, 6+8=14; regroup ten ones, then combine tens and hundreds for 484.",
            guided=replace(lesson.guided, prompt="Add across hundreds, tens, and ones.",
                           labels=("368 + 457", "584 + 239"), answers=("825", "823"),
                           hint="Combine ones first; regroup a full ten or hundred.",
                           explanation="The totals are 825 and 823."),
            misconception="A digit's value depends on its place; do not treat a tens or hundreds digit as a count of single ones.",
            support_note="This lesson assesses selected in-game examples only; finite exact-response interactions do not establish mastery of every context or subclause in the full grade-level expectation.")
        old_binding = replace(BINDINGS[lesson.id], source=source_fingerprint(legacy))
        self.assertEqual(old_binding.source, "654970393c4cabc8630b9867c4bbf68c57cb4cec86a5efa2522ffaa9cc87529c")
        progress = CourseProgress()
        progress.record(legacy, "application", True, witness(legacy.application), now=999)
        with patch.dict(BINDINGS, {lesson.id: old_binding}):
            trigger_form = build(legacy, "independent", (1, 101, 11))
            with patch("course_progress.choose", return_value=trigger_form):
                trigger = progress.offer(legacy, "independent", now=1000)
            assert trigger is not None
            progress.record(legacy, "independent", False, Response(entries=["112"]), now=1001, instance=trigger)
            probe = progress.offer(legacy, "independent", now=1002, rng=random.Random(3))
            assert probe is not None
            _, a, b = probe.parameters
            progress.record(legacy, "independent", False, Response(entries=[str(a + b)]),
                            now=1003, instance=probe)
            progress.viewed(legacy, "teaching", now=1004)
            progress.record(legacy, "guided", True, witness(legacy.guided), now=1005)
            episode = progress.operation_episode(legacy)
            assert episode is not None
            self.assertEqual(episode.status, "retest")
            old_retest = progress.offer(legacy, "independent", now=1006, rng=random.Random(3))
            assert old_retest is not None
        saved = progress.to_data()
        restored = CourseProgress.from_data(saved)
        self.assertEqual(restored.to_data(), saved)
        self.assertIsNone(restored.evidence(lesson, "guided"))
        self.assertIsNone(restored.evidence(lesson, "independent"))
        application = restored.evidence(lesson, "application")
        assert application is not None
        self.assertTrue(application.first_unaided)
        with self.assertRaisesRegex(ValueError, "changed"):
            restored.offer(lesson, "independent", now=1007)
        episode = restored.operation_episode(lesson)
        assert episode is not None
        self.assertEqual(episode.status, "unavailable")
        self.assertEqual(episode.guided_at, 1005)
        restored = CourseProgress.from_data(restored.to_data())
        new_form = restored.offer(lesson, "independent", now=1008, rng=random.Random(3))
        assert new_form is not None
        self.assertNotIn(new_form.mathematical_key,
                         {trigger.mathematical_key, probe.mathematical_key, old_retest.mathematical_key})

    def test_tens_row_revisions_invalidate_fresh_evidence_and_retain_exposure(self):
        cases = (
            ("1.NBT.C.4", "Show 23 plus 4 as tens and ones. Use BLUE for color 1, GOLD for color 2.",
             "f1d93e3a311e9e72b5937acc7976e3969d84384d72083bfb841ee7679aafa4e0", (0, 23, 4)),
            ("1.NBT.C.6", "Show 50 minus 20 as full tens. Use BLUE for color 1.",
             "067dad8bb7b0c2b67b3208eba34b1d8894b26e86df1a0f8ece58923e354749b9", (1, 50, 20)),
        )
        for key, prompt, old_hash, excluded in cases:
            with self.subTest(key=key):
                lesson = self.lessons[key]
                legacy = replace(lesson, application=replace(lesson.application, prompt=prompt, blue_tens_rows=False))
                original = replace(BINDINGS[key], source=source_fingerprint(legacy))
                self.assertEqual(original.source, old_hash)
                self.assertIsNone(binding_for(legacy))
                self.assertIsNotNone(binding_for(lesson))
                self.assertIn(excluded, BINDINGS[key].excluded)
                self.assertNotIn(mathematical_key("binary", excluded),
                                 {mathematical_key("binary", p) for p in parameter_pool(key)})
                progress = CourseProgress()
                with patch.dict(BINDINGS, {key: original}):
                    old_form = progress.offer(legacy, "independent", now=1000, rng=random.Random(3))
                    self.assertIsNotNone(old_form)
                    assert old_form is not None
                    progress.record(legacy, "independent", True, witness(old_form.task), now=1001, instance=old_form)
                self.assertIsNone(progress.evidence(lesson, "independent"))
                new_form = progress.offer(lesson, "independent", now=1002, rng=random.Random(3))
                self.assertIsNotNone(new_form)
                assert new_form is not None
                self.assertNotEqual(old_form.mathematical_key, new_form.mathematical_key)

    def test_notation_constraint_invalidates_reviewed_generator_binding(self):
        lesson = self.lessons["3.NF.A.1"]
        changed = replace(lesson, independent=replace(lesson.independent, answer_formats=("fraction",)))
        self.assertNotEqual(source_fingerprint(lesson), source_fingerprint(changed))
        self.assertIsNone(binding_for(changed))

    def test_multiple_constraint_invalidates_reviewed_generator_binding(self):
        lesson = self.lessons["3.NF.A.1"]
        changed = replace(lesson, independent=replace(lesson.independent, answer_multiples=(4,)))
        self.assertNotEqual(source_fingerprint(lesson), source_fingerprint(changed))
        self.assertIsNone(binding_for(changed))

    def test_fraction_prompts_preserve_same_grade_four_and_unlike_grade_five_units(self):
        for key in ("4.NF.B.3a", "5.NF.A.1"):
            for p in parameter_pool(key):
                _, a, b, c, d = p
                for stage in PARAMETER_STAGES:
                    prompt = build(self.lessons[key], stage, p).task.prompt
                    displayed = re.findall(r"(\d+)/(\d+)", prompt)
                    self.assertCountEqual(displayed, [(str(a), str(b)), (str(c), str(d))])
                    self.assertEqual(displayed[0][1] == displayed[1][1], key.startswith("4."))

    def test_fraction_sum_certificates_are_bound_to_each_generated_form(self):
        for key in ("4.NF.B.3a", "5.NF.A.1"):
            for operation in (0, 1):
                parameters = next(p for p in parameter_pool(key) if p[0] == operation)
                for stage in PARAMETER_STAGES:
                    with self.subTest(lesson=key, operation=operation, stage=stage):
                        problem = build(self.lessons[key], stage, parameters)
                        certificate = problem.certificate
                        self.assertIsNotNone(certificate)
                        assert certificate is not None
                        self.assertTrue(verify_fraction_sum_certificate(certificate, key, parameters))
                        self.assertEqual(Fraction(problem.task.answers[0]), certificate.answer)
                        assert isinstance(certificate.expression, FractionExpression)
                        self.assertEqual(certificate.expression.operation,
                                         "add" if operation == 0 else "subtract")
                        validate(problem)

    def test_fraction_sum_certificate_rejects_tampering(self):
        lesson = self.lessons["5.NF.A.1"]
        parameters = next(p for p in parameter_pool(lesson.id) if p[0] == 0)
        problem = build(lesson, "independent", parameters)
        certificate = problem.certificate
        assert certificate is not None
        assert isinstance(certificate.answer, Fraction)
        first = certificate.steps[0]
        bad_step = replace(first, value=RationalTerm(first.value.numerator + 1, first.value.denominator))
        for modified in (
            replace(certificate, skill_id="4.NF.B.3a"),
            replace(certificate, preconditions=()),
            replace(certificate, steps=(bad_step, *certificate.steps[1:])),
            replace(certificate, steps=certificate.steps[:-1]),
            replace(certificate, answer=certificate.answer + 1),
        ):
            with self.subTest(certificate=modified):
                self.assertFalse(verify_fraction_sum_certificate(modified, lesson.id, parameters))
                with self.assertRaises(ValueError):
                    validate(replace(problem, certificate=modified))
        with self.assertRaises(ValueError):
            validate(replace(problem, certificate=None))
        with self.assertRaises(ValueError):
            validate(replace(problem, task=replace(problem.task, answers=("999",))))

    def test_arithmetic_assessments_reject_invalid_expression_proofs(self):
        for key in ("4.NF.B.3a", "5.NF.A.1", "5.NF.B.4a", "5.NF.B.4b", "6.NS.A.1"):
            lesson = self.lessons[key]
            parameters = parameter_pool(key)[0]
            for stage in PARAMETER_STAGES:
                form = build(lesson, stage, parameters)
                certificate = form.certificate
                assert certificate is not None and certificate.proof is not None
                proof = certificate.proof
                child = proof.children[0]
                damaged_child = replace(child, value=child.value + 1)
                damaged = replace(proof, children=(damaged_child, *proof.children[1:]))
                for invalid in (None, damaged, replace(proof, value=proof.value + 1)):
                    with self.subTest(lesson=key, stage=stage, proof=invalid):
                        with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                            validate(replace(form, certificate=replace(certificate, proof=invalid)))

    def test_tampered_proof_cannot_be_submitted_as_active_form(self):
        lesson = self.lessons["5.NF.A.1"]
        progress = CourseProgress()
        form = progress.offer(lesson, "independent", now=1000, rng=random.Random(12))
        assert form is not None and form.certificate is not None and form.certificate.proof is not None
        proof = form.certificate.proof
        damaged = replace(proof, value=proof.value + 1)
        altered = replace(form, certificate=replace(form.certificate, proof=damaged))
        self.assertEqual(form.id, altered.id)
        with self.assertRaisesRegex(ValueError, "active validated form"):
            progress.record(lesson, "independent", True, witness(form.task), now=1001, instance=altered)
        evidence = progress.record(lesson, "independent", True, witness(form.task), now=1002, instance=form)
        self.assertEqual(evidence.fresh_first_correct, 1)

    def test_fraction_sum_derivation_rejects_invalid_domains(self):
        for parameters in ((0, 1, 0, 1, 2), (1, 1, 2, 1, -3), (2, 1, 2, 1, 3),
                           (0, True, 2, 1, 3), (0, 1, 2)):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                derive_sum("5.NF.A.1", parameters)
        self.assertEqual(derive_sum("5.NF.A.1", (1, 1, 3, 5, 6)).answer, Fraction(-1, 2))

    def test_fraction_comparisons_cover_reviewed_strategies_and_exclude_examples(self):
        examples = {
            "3.NF.A.3d": ((2, 6, 5, 6), (1, 4, 1, 8), (2, 8, 5, 8),
                           (2, 3, 2, 8), (3, 4, 3, 8), (3, 6, 4, 6)),
            "4.NF.A.2": ((1, 2, 2, 6), (2, 3, 5, 6), (3, 4, 2, 3),
                         (3, 5, 7, 10), (5, 8, 3, 4), (5, 6, 3, 4)),
        }
        for key, taught in examples.items():
            pool = parameter_pool(key)
            identities = {mathematical_key("fraction_compare", p) for p in pool}
            self.assertFalse(identities & {mathematical_key("fraction_compare", p) for p in taught})
            symbols = set()
            strategies = set()
            for a, b, c, d in pool:
                if key.startswith("3."):
                    self.assertIn(b, (2, 3, 4, 6, 8))
                    self.assertIn(d, (2, 3, 4, 6, 8))
                    self.assertTrue(a == c or b == d)
                    strategies.add("numerator" if a == c else "denominator")
                else:
                    self.assertNotEqual(a, c)
                    self.assertNotEqual(b, d)
                    self.assertTrue(any(t % b == t % d == 0 for t in (2, 3, 4, 5, 6, 8, 10, 12, 100))
                                    or (2*a-b)*(2*c-d) <= 0)
                for stage in PARAMETER_STAGES:
                    instance = build(self.lessons[key], stage, (a, b, c, d))
                    self.assertTrue(verify_fraction_comparison_certificate(
                        instance.certificate, key, (a, b, c, d)))
                    self.assertEqual(instance.id, replace(instance, certificate=None).id)
                    self.assertEqual(re.findall(r"(\d+)/(\d+)", instance.task.prompt),
                                     [(str(a), str(b)), (str(c), str(d))])
                    self.assertEqual(instance.task.answers[0],
                                     "<" if a*d < c*b else ">" if a*d > c*b else "=")
                    self.assertEqual("ribbon" in instance.task.prompt, stage == "application")
                    self.assertIn(f"{a}/{b} {instance.task.answers[0]} {c}/{d}", instance.task.explanation)
                    symbols.add(instance.task.answers[0])
            self.assertTrue({"<", ">"} <= symbols)
            if key.startswith("3."):
                self.assertEqual(strategies, {"numerator", "denominator"})
            else:
                self.assertIn("=", symbols)

    def test_fraction_comparison_certificate_rejects_tampering(self):
        lesson = self.lessons["4.NF.A.2"]
        parameters = parameter_pool(lesson.id)[0]
        for stage in PARAMETER_STAGES:
            form = build(lesson, stage, parameters)
            certificate = form.certificate
            assert certificate is not None
            expression = certificate.expression
            assert isinstance(expression, ComparisonExpression)
            step = certificate.steps[0]
            bad_step = replace(step, value=RationalTerm(step.value.numerator + 1, step.value.denominator))
            for modified in (
                replace(certificate, skill_id="3.NF.A.3d"),
                replace(certificate, expression=replace(expression, left=expression.right)),
                replace(certificate, preconditions=()),
                replace(certificate, steps=(bad_step, certificate.steps[1])),
                replace(certificate, steps=(replace(step, rule="unknown"), certificate.steps[1])),
                replace(certificate, steps=()),
                replace(certificate, answer="=" if certificate.answer != "=" else "<"),
                derive_sum(lesson.id, (0, 1, 2, 1, 3)),
            ):
                with self.subTest(stage=stage, certificate=modified):
                    self.assertFalse(verify_fraction_comparison_certificate(modified, lesson.id, parameters))
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, certificate=modified))
            for changed in (replace(form, certificate=None),
                            replace(form, task=replace(form.task, answers=("invalid",))),
                            replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra."))):
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(changed)

    def test_fraction_comparison_derivation_handles_equality_and_invalid_inputs(self):
        for parameters, answer in (((1, 2, 2, 4), "="), ((-1, 2, 1, 3), "<"),
                                   ((5, 3, 3, 2), ">")):
            certificate = derive_comparison("4.NF.A.2", parameters)
            self.assertEqual(certificate.answer, answer)
            self.assertTrue(verify_fraction_comparison_certificate(certificate, "4.NF.A.2", parameters))
        for parameters in ((1, 0, 1, 2), (1, 2, 1, -3), (True, 2, 1, 3), (1, 2, 3)):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                derive_comparison("4.NF.A.2", parameters)

    def test_number_line_movement_domain_excludes_examples_and_checks_each_stage(self):
        lesson = self.lessons["2.MD.B.6"]
        binding = binding_for(lesson)
        self.assertIsNotNone(binding)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        blocked = {mathematical_key(binding.family, p) for p in binding.excluded}
        taught = ((31, 12, 0), (72, 8, 0), (90, 6, 1), (9, 5, 1), (12, 7, 1),
                  (3, 4, 0), (7, 4, 0), (3, 8, 0), (0, 10, 0), (10, 10, 0))
        self.assertTrue({mathematical_key(binding.family, p) for p in taught} <= blocked)
        seen, directions, endpoints = set(), set(), set()
        for start, distance, direction in pool:
            end = start + distance if direction == 0 else start - distance
            self.assertTrue(0 <= start <= 100 and 0 <= end <= 100 and 1 <= distance <= 12)
            identity = mathematical_key(binding.family, (start, distance, direction))
            self.assertNotIn(identity, blocked)
            self.assertNotIn(identity, seen)
            seen.add(identity)
            directions.add(direction)
            endpoints.update((start, end))
            for stage in PARAMETER_STAGES:
                instance = build(lesson, stage, (start, distance, direction))
                self.assertEqual(instance.mathematical_key, identity)
                if stage == "retention":
                    self.assertEqual(instance.task.kind, "entry")
                    self.assertEqual(instance.task.answers, (str(distance),))
                else:
                    self.assertEqual(instance.task.kind, "number_line")
                    self.assertEqual(set(instance.task.values), {Fraction(start), Fraction(end)})
        self.assertEqual(directions, {0, 1})
        self.assertTrue({0, 100} <= endpoints)
        for p in (pool[0], pool[len(pool)//2], pool[-1]):
            for stage in PARAMETER_STAGES:
                task = build(lesson, stage, p).task
                result = validate_authored(task)
                self.assertIsNotNone(result)
                assert result is not None
                self.assertTrue(result.valid, result.detail)
        recall = build(lesson, "retention", pool[0]).task
        self.assertIsNone(validate_authored(replace(recall, labels=("marker",))))
        self.assertIsNone(validate_authored(replace(
            recall, prompt="A robot moved from marker 20 to marker 20. How many units did it move?")))
        self.assertIsNone(validate_authored(replace(
            recall, prompt="A robot moved from marker 20 to marker 101. How many units did it move?")))
        first = build(lesson, "independent", pool[0])
        next_form = choose(lesson, "retention", {first.mathematical_key}, random.Random(1))
        self.assertIsNotNone(next_form)
        assert next_form is not None
        self.assertNotEqual(first.mathematical_key, next_form.mathematical_key)

    def test_fractional_area_models_and_square_tiles_use_fresh_mathematics(self):
        lesson = self.lessons["5.NF.B.4b"]
        binding = binding_for(lesson)
        self.assertIsNotNone(binding)
        assert binding is not None
        pool = parameter_pool(lesson.id)
        blocked = {mathematical_key(binding.family, p) for p in binding.excluded}
        seen = set()
        for a, b, c, d in pool:
            identity = mathematical_key("fraction_area", (a, b, c, d))
            self.assertNotIn(identity, blocked)
            self.assertNotIn(identity, seen)
            seen.add(identity)
            self.assertTrue(0 < a < b <= 6 and 0 < c < d <= 6)
            for stage in PARAMETER_STAGES:
                instance = build(lesson, stage, (a, b, c, d))
                self.assertTrue(verify_fraction_product_certificate(instance.certificate, lesson.id, (a, b, c, d)))
                self.assertEqual(instance.id, replace(instance, certificate=None).id)
                if stage == "independent":
                    model = instance.task
                    self.assertEqual((model.columns, model.rows, model.fraction_area_model), (b, d, (a, c)))
                    correct = {(x, y): (3 if x < a and y < c else 1 if x < a else 2)
                               for y in range(d) for x in range(b) if x < a or y < c}
                    self.assertTrue(check(model, Response(cells=correct)))
                    self.assertTrue(witness_is_constructible(model, witness(model)))
                    self.assertFalse(check(model, Response(cells={})))
                    wrong = dict(correct)
                    wrong[(0, 0)] = 1
                    self.assertFalse(check(model, Response(cells=wrong)))
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(instance, task=replace(model, fraction_area_model=(a + 1, c))))
                else:
                    result = validate_authored(instance.task)
                    self.assertIsNotNone(result)
                    assert result is not None
                    self.assertTrue(result.valid, result.detail)
                    count, area = map(Fraction, instance.task.answers)
                    self.assertEqual(area, Fraction(a, b) * Fraction(c, d))
                    self.assertIn(f"{count} squares", instance.task.explanation)
                self.assertEqual(instance.mathematical_key, identity)
                self.assertEqual("garden" in instance.task.prompt, stage == "application")
            instance = build(lesson, "application", (a, b, c, d))
            wrong_area = replace(instance.task, answers=(instance.task.answers[0], "999"))
            with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                validate(replace(instance, task=wrong_area))
        first = build(lesson, "independent", pool[0])
        next_form = choose(lesson, "retention", {first.mathematical_key}, random.Random(1))
        self.assertIsNotNone(next_form)
        assert next_form is not None
        self.assertNotEqual(first.mathematical_key, next_form.mathematical_key)

    def test_fraction_times_whole_certificates_cover_each_form_and_stage(self):
        lesson = self.lessons["5.NF.B.4a"]
        for n, d, whole in parameter_pool(lesson.id):
            for stage in PARAMETER_STAGES:
                with self.subTest(parameters=(n, d, whole), stage=stage):
                    form = build(lesson, stage, (n, d, whole))
                    self.assertTrue(verify_fraction_product_certificate(
                        form.certificate, lesson.id, (n, d, whole, 1)))
                    self.assertEqual(Fraction(form.task.answers[0]), Fraction(n, d) * whole)
                    self.assertEqual(form.id, replace(form, certificate=None).id)
                    validate(form)

    def test_fraction_product_certificates_reject_tampering(self):
        for key in ("5.NF.B.4a", "5.NF.B.4b"):
            lesson = self.lessons[key]
            parameters = parameter_pool(key)[0]
            product_parameters = ((*parameters, 1) if key == "5.NF.B.4a" else parameters)
            for stage in PARAMETER_STAGES:
                form = build(lesson, stage, parameters)
                certificate = form.certificate
                assert certificate is not None
                assert isinstance(certificate.answer, Fraction)
                expression = certificate.expression
                assert isinstance(expression, FractionExpression)
                step = certificate.steps[0]
                bad_step = replace(step, value=RationalTerm(step.value.numerator + 1, step.value.denominator))
                for modified in (
                    replace(certificate, skill_id="wrong"),
                    replace(certificate, expression=replace(expression, operation="add")),
                    replace(certificate, preconditions=()),
                    replace(certificate, steps=(bad_step,)),
                    replace(certificate, steps=(replace(step, rule="unknown"),)),
                    replace(certificate, steps=()),
                    replace(certificate, answer=certificate.answer + 1),
                    derive_comparison(key, (1, 2, 1, 3)),
                ):
                    with self.subTest(lesson=key, stage=stage, certificate=modified):
                        self.assertFalse(verify_fraction_product_certificate(modified, key, product_parameters))
                        with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                            validate(replace(form, certificate=modified))
                for changed in (replace(form, certificate=None),
                                replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra."))):
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(changed)

    def test_fraction_product_derivation_handles_zero_signed_and_invalid_inputs(self):
        for parameters, answer in (((0, 3, 5, 2), 0), ((-1, 2, 3, 4), Fraction(-3, 8)),
                                   ((5, 3, 3, 2), Fraction(5, 2))):
            certificate = derive_product("5.NF.B.4b", parameters)
            self.assertEqual(certificate.answer, answer)
            self.assertTrue(verify_fraction_product_certificate(certificate, "5.NF.B.4b", parameters))
        for parameters in ((1, 0, 1, 2), (1, 2, 1, -3), (True, 2, 1, 3), (1, 2, 3)):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                derive_product("5.NF.B.4b", parameters)

    def test_fraction_quotient_certificates_cover_each_form_and_stage(self):
        lesson = self.lessons["6.NS.A.1"]
        for parameters in parameter_pool(lesson.id):
            a, b, c, d = parameters
            for stage in PARAMETER_STAGES:
                with self.subTest(parameters=parameters, stage=stage):
                    form = build(lesson, stage, parameters)
                    self.assertTrue(verify_fraction_quotient_certificate(form.certificate, lesson.id, parameters))
                    self.assertEqual(Fraction(form.task.answers[0]), Fraction(a, b) / Fraction(c, d))
                    self.assertEqual(form.id, replace(form, certificate=None).id)
                    validate(form)

    def test_fraction_quotient_certificate_rejects_tampering(self):
        lesson = self.lessons["6.NS.A.1"]
        parameters = parameter_pool(lesson.id)[0]
        for stage in PARAMETER_STAGES:
            form = build(lesson, stage, parameters)
            certificate = form.certificate
            assert certificate is not None
            assert isinstance(certificate.answer, Fraction)
            expression = certificate.expression
            assert isinstance(expression, FractionExpression)
            reciprocal, result = certificate.steps
            bad_reciprocal = replace(reciprocal, value=RationalTerm(
                reciprocal.value.numerator + 1, reciprocal.value.denominator))
            bad_result = replace(result, value=RationalTerm(result.value.numerator + 1, result.value.denominator))
            for modified in (
                replace(certificate, skill_id="wrong"),
                replace(certificate, expression=replace(expression, operation="multiply")),
                replace(certificate, preconditions=("positive_denominators",)),
                replace(certificate, steps=(bad_reciprocal, result)),
                replace(certificate, steps=(reciprocal, bad_result)),
                replace(certificate, steps=(reciprocal,)),
                replace(certificate, answer=certificate.answer + 1),
                derive_product(lesson.id, (1, 2, 1, 3)),
            ):
                with self.subTest(stage=stage, certificate=modified):
                    self.assertFalse(verify_fraction_quotient_certificate(modified, lesson.id, parameters))
                    with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                        validate(replace(form, certificate=modified))
            for changed in (replace(form, certificate=None),
                            replace(form, task=replace(form.task, answers=("999",))),
                            replace(form, task=replace(form.task, prompt=form.task.prompt + " Extra."))):
                with self.assertRaisesRegex(ValueError, "Independent mathematics"):
                    validate(changed)

    def test_fraction_quotient_derivation_handles_signs_zero_and_invalid_inputs(self):
        for parameters, answer in (((0, 3, 5, 2), 0), ((1, 2, -3, 4), Fraction(-2, 3)),
                                   ((-5, 3, -3, 2), Fraction(10, 9))):
            certificate = derive_quotient("6.NS.A.1", parameters)
            self.assertEqual(certificate.answer, answer)
            self.assertTrue(verify_fraction_quotient_certificate(certificate, "6.NS.A.1", parameters))
        for parameters in ((1, 0, 1, 2), (1, 2, 0, 3), (1, 2, 1, -3),
                           (True, 2, 1, 3), (1, 2, 3)):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                derive_quotient("6.NS.A.1", parameters)

    def test_fractional_area_revision_preserves_exposures_and_other_stages(self):
        lesson = self.lessons["5.NF.B.4b"]
        progress = CourseProgress()
        old_revisions = dict(FAMILY_STAGE_REVISIONS)
        old_revisions.pop(("fraction_area", "independent"))
        with patch.dict("curriculum.assessments.FAMILY_STAGE_REVISIONS", old_revisions, clear=True):
            old = progress.offer(lesson, "independent", now=1000, rng=random.Random(3))
            application = progress.offer(lesson, "application", now=1001, rng=random.Random(4))
            assert old is not None and application is not None
            a, b, c, d = old.parameters
            denominator = math.lcm(b, d)
            columns, rows = a * (denominator // b), c * (denominator // d)
            old_task = Task.from_data({
                "kind": "entry",
                "prompt": (f"A rectangle is {a}/{b} unit by {c}/{d} unit. "
                           f"It is tiled with squares of side 1/{denominator} unit. "
                           "How many squares cover it, and what is its area in square units?"),
                "hint": "Count the rows and columns; the area of one square is its side times its side.",
                "explanation": (f"{columns} columns and {rows} rows make {columns*rows} squares. "
                                f"Each has area 1/{denominator*denominator}, so the area is "
                                f"{columns*rows}/{denominator*denominator} square units."),
                "labels": ["squares", "square units"], "answers": [str(columns*rows), str(Fraction(a*c, b*d))],
            })
            old = replace(old, task=old_task)
            with patch("curriculum.assessments._render", return_value=old_task), \
                    patch("curriculum.assessment_validation.validate"):
                progress.record(lesson, "independent", True, witness(old_task), now=1002, instance=old)
            progress.record(lesson, "application", True, witness(application.task), now=1003, instance=application)
            saved = progress.to_data()
        restored = CourseProgress.from_data(saved)
        self.assertIsNone(restored.evidence(lesson, "independent"))
        self.assertIsNotNone(restored.evidence(lesson, "application"))
        replacement = restored.offer(lesson, "independent", now=1004, rng=random.Random(3))
        assert replacement is not None
        self.assertNotEqual(old.mathematical_key, replacement.mathematical_key)
        self.assertTrue(replacement.task.fraction_area_model)

    def test_comparison_revision_invalidates_previous_fixed_evidence(self):
        for key in ("3.NF.A.3d", "4.NF.A.2"):
            lesson = self.lessons[key]
            old_prompt = ("For the same whole, compare 3/6 and 2/6 using <, >, or =."
                          if key.startswith("3.") else
                          "For the same whole, compare 5/6 and 3/4 using <, >, or =.")
            old_task = replace(lesson.application, prompt=old_prompt,
                               answers=(">",))
            old_lesson = replace(lesson, application=old_task)
            progress = CourseProgress()
            progress.record(old_lesson, "application", True, witness(old_task), now=1000)
            self.assertIsNone(progress.evidence(lesson, "application"))


class FreshEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lessons = load_course()
        cls.lesson = next(lesson for lesson in cls.lessons if lesson.id == "3.OA.A.1")

    def setUp(self):
        self.profile = CourseProgress()

    def offer(self, stage="independent", now=1000, new=False):
        return self.profile.offer(self.lesson, stage, now=now, new=new, rng=random.Random(3))

    def answer(self, instance, now, correct=True):
        response = witness(instance.task) if correct else Response(entries=["-999"])
        return self.profile.record(self.lesson, instance.stage, correct, response, now=now, instance=instance)

    def test_pending_form_and_hint_survive_atomic_restart_but_a_new_form_starts_unaided(self):
        first = self.offer()
        self.profile.help_used(self.lesson, "independent", first)
        with tempfile.TemporaryDirectory() as directory:
            store = SaveStore(Path(directory) / "save.json")
            saved = new_save()
            saved["course"] = self.profile.to_data()
            store.write(saved)
            self.profile = CourseProgress.from_data(store.load()["course"])
        self.assertEqual(self.offer(now=1001), first)
        record = self.answer(first, 1002)
        self.assertEqual((record.fresh_first_attempts, record.fresh_first_correct, record.fresh_unaided), (1, 1, 0))
        second = self.offer(now=1003, new=True)
        self.assertNotEqual(first.mathematical_key, second.mathematical_key)
        record = self.answer(second, 1004)
        self.assertEqual((record.fresh_first_attempts, record.fresh_first_correct, record.fresh_unaided), (2, 2, 1))
        self.assertTrue(record.last_first_unaided)
        self.assertFalse(record.first_unaided)

    def test_retries_do_not_farm_rewards_but_first_success_on_new_math_can_recover(self):
        independent = self.offer()
        self.answer(independent, 1001)
        application = self.offer("application", 1002)
        self.answer(application, 1003, False)
        self.answer(application, 1004)
        engine = LearnerIntelligence(LearnerProfile(), self.profile, self.lessons)
        self.assertNotIn(self.lesson.id, engine.reward_targets())
        self.assertEqual(engine.next_action(3, 1005).stage, "application")
        self.assertIn("seen form", engine.next_action(3, 1005).reason)
        fresh = self.offer("application", 1005, True)
        record = self.answer(fresh, 1006)
        self.assertTrue(record.last_first_unaided)
        self.assertIn(self.lesson.id, engine.reward_targets())
        self.assertEqual(engine.fresh_summary(3), (3, 2, 2))
        self.assertEqual(engine.story.skills, {})
        self.answer(fresh, 1007)
        self.assertEqual(engine.fresh_summary(3), (3, 2, 2))
        self.assertNotIn(self.lesson.id, engine.reward_targets())

    def test_retention_seen_early_cannot_become_delayed_evidence_by_waiting_with_it_open(self):
        self.answer(self.offer(), 1001)
        self.answer(self.offer("application", 1002), 1003)
        early = self.offer("retention", 1004)
        self.profile = CourseProgress.from_data(self.profile.to_data())
        self.assertEqual(self.offer("retention", 1004 + DAY), early)
        record = self.answer(early, 1005 + DAY)
        self.assertEqual(record.delayed_at, 0)
        fresh = self.offer("retention", 1006 + 2*DAY, True)
        self.assertNotEqual(early.mathematical_key, fresh.mathematical_key)
        record = self.answer(fresh, 1007 + 2*DAY)
        self.assertEqual(record.delayed_at, 1007 + 2*DAY)

    def test_abandoned_exposures_are_shared_across_stages_and_exhaustion_is_explicit(self):
        lesson = next(lesson for lesson in self.lessons if lesson.id == "K.NBT.A.1")
        keys = set()
        for i in range(len(parameter_pool(lesson.id))):
            instance = self.profile.offer(lesson, "independent", now=1000+i, new=True)
            self.assertNotIn(instance.mathematical_key, keys)
            keys.add(instance.mathematical_key)
        self.assertEqual(self.profile.offer(lesson, "independent", now=1100, new=True), instance)
        with self.assertRaisesRegex(ValueError, "All reviewed fresh forms"):
            self.profile.offer(lesson, "application", now=1101)
        record = self.profile.record(lesson, "application", True, witness(lesson.application), now=1102)
        self.assertEqual(record.fresh_first_attempts, 0)

    def test_form_provenance_clock_and_grading_mismatches_are_rejected(self):
        first = self.offer()
        with self.assertRaises(ValueError):
            self.answer(first, 999)
        with self.assertRaises(ValueError):
            self.profile.record(self.lesson, "independent", True, Response(), now=1001, instance=first)
        second = self.offer(now=1002, new=True)
        with self.assertRaises(ValueError):
            self.answer(first, 1003)
        self.answer(second, 1004)
        data = self.profile.to_data()
        data["active"][self.lesson.id]["application"] = second.id
        with self.assertRaises(ValueError):
            CourseProgress.from_data(data)

    def test_retired_generator_does_not_erase_history_or_corrupt_fixed_form_counts(self):
        fixed_response = witness(self.lesson.independent)
        self.profile.record(self.lesson, "independent", True, fixed_response, now=999)
        self.answer(self.offer(), 1001)
        changed = replace(self.lesson, worked=self.lesson.worked + " Revised.")
        self.assertIsNone(self.profile.evidence(changed, "independent"))
        record = self.profile.record(changed, "independent", True, fixed_response, now=1002)
        self.assertEqual((record.attempts, record.fresh_first_attempts), (3, 1))
        self.assertFalse(record.last_first_unaided)
        restored = CourseProgress.from_data(self.profile.to_data())
        self.assertEqual(restored.to_data(), self.profile.to_data())

    def test_version_five_migration_preserves_fixed_history_without_inventing_fresh_success(self):
        self.profile.record(self.lesson, "independent", True, witness(self.lesson.independent), now=1000)
        old = self.profile.to_data()
        del old["forms"], old["active"], old["events"]
        record = old["lessons"][self.lesson.id]["independent"]
        for field in ("instance_id", "last_first_unaided", "fresh_first_attempts", "fresh_first_correct", "fresh_unaided"):
            del record[field]
        saved = new_save()
        saved.update(schema_version=5, course=old)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save.json"
            path.write_text(json.dumps(saved), encoding="utf-8")
            self.profile = CourseProgress.from_data(SaveStore(path).load()["course"])
        self.assertEqual(self.profile.evidence(self.lesson, "independent").fresh_first_attempts, 0)
        self.profile.record(self.lesson, "independent", True, witness(self.lesson.independent), now=1001)
        self.assertFalse(self.profile.evidence(self.lesson, "independent").last_first_unaided)
        fresh = self.offer(now=1002)
        record = self.answer(fresh, 1003)
        self.assertEqual((record.attempts, record.fresh_first_attempts, record.fresh_unaided), (3, 1, 1))
