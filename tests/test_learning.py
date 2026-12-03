import copy
from dataclasses import replace
import random
import re
import unittest
from unittest.mock import patch

import math_adventure as ma
from curriculum.arithmetic import PREREQUISITES
from learning import CATALOG, DAY, HISTORY_LIMIT, RECENT_LIMIT, LearnerProfile, Selection, skill_key
from manipulatives import ArithmeticSpec


GENERIC = skill_key(3, "Multiply in Groups")
PLACE = skill_key(1, "Tens and Ones")


def observe(profile, key=GENERIC, *, correct=True, assisted=False, now: float = 1000, retention=False,
            difficulty=None, seconds=4, representation=None):
    progress = profile.progress(key)
    spec = CATALOG[key]
    for attempt in range(128):
        question = ma.generate_question(spec.grade, random.Random(progress.questions * 128 + attempt), spec.name,
                                       difficulty=difficulty or progress.level, representation=representation)
        if not progress.has_seen(question.fingerprint, question.mathematical_key):
            break
    answer = question.answer if correct else next(
        c for c in question.choices if not ma.answers_match(c, question.answer))
    profile.record(
        key, f"{key}:{progress.questions}", timestamp=now, prompt=question.prompt,
        solution=question.answer, explanation=question.explanation, difficulty=question.difficulty,
        representation=question.representation,
        structure=question.structure, fingerprint=question.fingerprint, mathematical_key=question.mathematical_key,
        assisted=assisted, retention=retention, answer=answer,
        correct=correct, seconds=seconds, finished=True,
    )


class EvidenceTests(unittest.TestCase):
    def test_grade_eight_new_multi_structure_skills_require_both_cases(self):
        examples = (
            ("Reflect Triangle", "x", "y"),
            ("Rotate Triangle", "clockwise", "counterclockwise"),
            ("Function Graph", "function", "not_function"),
            ("AA Triangle Similarity", "similar", "not_similar"),
            ("Classify Square Roots", "rational", "irrational"),
        )
        for name, first, second in examples:
            with self.subTest(name=name):
                key = skill_key(8, name)
                spec = CATALOG[key]
                profile = LearnerProfile()
                questions = [ma.generate_question(8, random.Random(seed), name) for seed in range(500)]
                seen = set()

                def record(question):
                    seen.add(question.fingerprint)
                    index = len(seen)
                    profile.record(key, str(index), timestamp=1000 + index, prompt=question.prompt,
                                   solution=question.answer, explanation=question.explanation, difficulty=1,
                                   representation=question.representation, structure=question.structure,
                                   fingerprint=question.fingerprint, assisted=False, retention=False,
                                   answer=question.answer, correct=True, seconds=1, finished=True)

                for question in questions:
                    if question.structure == first and question.fingerprint not in seen:
                        record(question)
                        if len(seen) == 8:
                            break
                self.assertEqual(len(seen), 8)
                self.assertFalse(profile.progress(key).demonstrated(spec))
                record(next(q for q in questions if q.structure == second and q.fingerprint not in seen))
                self.assertTrue(LearnerProfile.from_data(profile.to_data()).progress(key).demonstrated(spec))

    def test_grade_eight_fixed_story_examples_cannot_establish_readiness(self):
        for name, count in (("Ladder Length", 6), ("Judge Line Fit", 6), ("Choose Line Fit", 6)):
            with self.subTest(name=name):
                key = skill_key(8, name)
                profile = LearnerProfile()
                questions = {q.fingerprint: q for q in (
                    ma.generate_question(8, random.Random(seed), name) for seed in range(500))}
                self.assertEqual(len(questions), count)
                for index, question in enumerate(questions.values()):
                    profile.record(key, str(index), timestamp=1000 + index, prompt=question.prompt,
                                   solution=question.answer, explanation=question.explanation, difficulty=1,
                                   representation=question.representation, structure=question.structure,
                                   fingerprint=question.fingerprint, assisted=False, retention=False,
                                   answer=question.answer, correct=True, seconds=1, finished=True)
                self.assertFalse(profile.progress(key).demonstrated(CATALOG[key]))

    def test_grade_seven_fixed_percent_examples_cannot_establish_readiness(self):
        for name in ("Context Expressions", "Interpret Percent Multiplier"):
            with self.subTest(name=name):
                key = skill_key(7, name)
                profile = LearnerProfile()
                questions = {q.fingerprint: q for q in (
                    ma.generate_question(7, random.Random(seed), name) for seed in range(500))}
                self.assertEqual(len(questions), 7)
                for index, question in enumerate(questions.values()):
                    profile.record(key, str(index), timestamp=1000 + index, prompt=question.prompt,
                                   solution=question.answer, explanation=question.explanation, difficulty=1,
                                   representation=question.representation, structure=question.structure,
                                   fingerprint=question.fingerprint, assisted=False, retention=False,
                                   answer=question.answer, correct=True, seconds=1, finished=True)
                self.assertFalse(profile.progress(key).demonstrated(CATALOG[key]))

    def test_grade_seven_proportional_table_requires_both_cases(self):
        key = skill_key(7, "Test Proportional Table")
        spec = CATALOG[key]
        profile = LearnerProfile()
        questions = [ma.generate_question(7, random.Random(seed), spec.name) for seed in range(500)]
        seen = set()

        def record(question):
            seen.add(question.fingerprint)
            index = len(seen)
            profile.record(key, str(index), timestamp=1000 + index, prompt=question.prompt,
                           solution=question.answer, explanation=question.explanation, difficulty=1,
                           representation=question.representation, structure=question.structure,
                           fingerprint=question.fingerprint, assisted=False, retention=False,
                           answer=question.answer, correct=True, seconds=1, finished=True)

        for question in questions:
            if question.structure == "proportional" and question.fingerprint not in seen:
                record(question)
                if len(seen) == 8:
                    break
        self.assertEqual(len(seen), 8)
        self.assertFalse(profile.progress(key).demonstrated(spec))
        record(next(q for q in questions if q.structure == "not_proportional"))
        self.assertTrue(LearnerProfile.from_data(profile.to_data()).progress(key).demonstrated(spec))

    def test_grade_six_fixed_summary_questions_cannot_establish_readiness(self):
        for name, count in (("Measured Attributes", 3), ("Choose Data Summary", 6)):
            with self.subTest(name=name):
                key = skill_key(6, name)
                profile = LearnerProfile()
                questions = {q.fingerprint: q for q in (
                    ma.generate_question(6, random.Random(seed), name) for seed in range(500))}
                self.assertEqual(len(questions), count)
                for index, question in enumerate(questions.values()):
                    profile.record(key, str(index), timestamp=1000 + index, prompt=question.prompt,
                                   solution=question.answer, explanation=question.explanation, difficulty=1,
                                   representation=question.representation, structure=question.structure,
                                   fingerprint=question.fingerprint, assisted=False, retention=False,
                                   answer=question.answer, correct=True, seconds=1, finished=True)
                self.assertFalse(profile.progress(key).demonstrated(CATALOG[key]))

    def test_grade_six_readiness_requires_each_question_structure(self):
        examples = (
            ("Reflect Coordinates", "x", {"x", "y"}),
            ("Temperature Order", "warmer", {"warmer", "magnitude"}),
            ("Expression Parts", "coefficient", {"coefficient", "operation"}),
            ("Test Equivalence", "equivalent", {"equivalent", "not_equivalent"}),
            ("Test Solution Sets", "equation_solution", {"equation_solution", "equation_none", "less", "greater"}),
            ("Write Variable Expressions", "add", {"add", "subtract", "multiply", "divide"}),
            ("Distribution Shape", "symmetric", {"symmetric", "skewed_left", "skewed_right"}),
            ("Read Box Plot", "median", {"median", "iqr", "range"}),
        )
        for name, initial, required in examples:
            with self.subTest(name=name):
                key = skill_key(6, name)
                spec = CATALOG[key]
                profile = LearnerProfile()
                questions = [ma.generate_question(6, random.Random(seed), name) for seed in range(1000)]
                seen = set()

                def record(question):
                    seen.add(question.fingerprint)
                    index = len(seen)
                    profile.record(key, str(index), timestamp=1000 + index, prompt=question.prompt,
                                   solution=question.answer, explanation=question.explanation, difficulty=1,
                                   representation=question.representation, structure=question.structure,
                                   fingerprint=question.fingerprint, assisted=False, retention=False,
                                   answer=question.answer, correct=True, seconds=1, finished=True)

                for question in questions:
                    if question.structure == initial and question.fingerprint not in seen:
                        record(question)
                        if len(seen) == 8:
                            break
                self.assertEqual(len(seen), 8)
                self.assertFalse(profile.progress(key).demonstrated(spec))
                for structure in sorted(required - {initial}):
                    record(next(q for q in questions if q.structure == structure and q.fingerprint not in seen))
                self.assertTrue(LearnerProfile.from_data(profile.to_data()).progress(key).demonstrated(spec))

    def test_grade_five_revised_skills_preserve_old_evidence_but_exclude_it_from_readiness(self):
        for name, representation in (("Decimal Operations", "text"), ("Add Unlike Fractions", "text"),
                                     ("Volume Prism Formula", "box")):
            with self.subTest(name=name):
                key = skill_key(5, name)
                profile = LearnerProfile()
                for index in range(8):
                    profile.record(key, str(index), timestamp=1000 + index, prompt=f"old {index}", solution="4",
                                   explanation="Check", difficulty=1, representation=representation, structure="legacy",
                                   fingerprint=f"legacy-{index}", assisted=False, retention=False, answer="4",
                                   correct=True, seconds=1, finished=True)
                restored = LearnerProfile.from_data(profile.to_data()).progress(key)
                self.assertEqual(restored.questions, 8)
                self.assertIsNone(restored.readiness_for(CATALOG[key]))
                self.assertFalse(restored.demonstrated(CATALOG[key]))

    def test_grade_five_readiness_requires_each_new_structure(self):
        examples = (
            ("Decimal Place Shifts", "left", {"left", "right"}),
            ("Fraction Word Problems", "add", {"add", "subtract", "benchmark"}),
            ("Fraction Multiply Stories", "fraction_of_mixed", {"fraction_of_mixed", "mixed_batches"}),
            ("Coordinate Stories", "hours", {"hours", "miles"}),
            ("Decimal Operations", "add_decimal", {"add_decimal", "subtract_decimal", "multiply_whole",
                                                   "multiply_decimal", "divide_whole", "divide_decimal"}),
            ("Add Unlike Fractions", "add_proper", {"add_proper", "subtract_proper", "add_mixed", "subtract_mixed"}),
            ("Volume Prism Formula", "base_area", {"dimensions", "base_area", "missing_height"}),
        )
        for name, initial, required in examples:
            with self.subTest(name=name):
                key = skill_key(5, name)
                spec = CATALOG[key]
                profile = LearnerProfile()
                questions = [ma.generate_question(5, random.Random(seed), name) for seed in range(1000)]
                seen = set()

                def record(question):
                    seen.add(question.fingerprint)
                    index = len(seen)
                    profile.record(key, str(index), timestamp=1000 + index, prompt=question.prompt,
                                   solution=question.answer, explanation=question.explanation, difficulty=1,
                                   representation=question.representation, structure=question.structure,
                                   fingerprint=question.fingerprint, assisted=False, retention=False,
                                   answer=question.answer, correct=True, seconds=1, finished=True)

                for question in questions:
                    if question.structure == initial and question.fingerprint not in seen:
                        record(question)
                        if len(seen) == 8:
                            break
                self.assertEqual(len(seen), 8)
                self.assertFalse(profile.progress(key).demonstrated(spec))
                for structure in sorted(required - {initial}):
                    record(next(q for q in questions if q.structure == structure and q.fingerprint not in seen))
                self.assertTrue(LearnerProfile.from_data(profile.to_data()).progress(key).demonstrated(spec))

    def test_grade_five_cube_counts_identify_repeats_across_units(self):
        key = skill_key(5, "Count Unit Cubes")
        questions = [ma.generate_question(5, random.Random(seed), CATALOG[key].name) for seed in range(1000)]
        by_count = {}
        for question in questions:
            by_count.setdefault(question.answer, {})[question.fingerprint] = question
        repeats = next(items for items in by_count.values() if len(items) >= 8)
        profile = LearnerProfile()
        for index, question in enumerate(list(repeats.values())[:8]):
            profile.record(key, str(index), timestamp=1000 + index, prompt=question.prompt,
                           solution=question.answer, explanation=question.explanation, difficulty=1,
                           representation=question.representation, structure=question.structure,
                           fingerprint=question.fingerprint, mathematical_key=question.mathematical_key,
                           assisted=False, retention=False, answer=question.answer,
                           correct=True, seconds=1, finished=True)
        progress = LearnerProfile.from_data(profile.to_data()).progress(key)
        self.assertEqual(len(progress.distinct_recent), 1)
        self.assertFalse(progress.demonstrated(CATALOG[key]))

    def test_grade_four_old_geometry_is_preserved_but_not_current_symmetry_evidence(self):
        key = skill_key(4, "Lines Angles Symmetry")
        profile = LearnerProfile()
        for index in range(8):
            profile.record(key, str(index), timestamp=1000 + index, prompt=f"old {index}", solution="4",
                           explanation="Check", difficulty=1, representation="text", structure="legacy",
                           fingerprint=f"legacy-{index}", assisted=False, retention=False, answer="4",
                           correct=True, seconds=1, finished=True)
        restored = LearnerProfile.from_data(profile.to_data()).progress(key)
        self.assertEqual(restored.questions, 8)
        self.assertIsNone(restored.readiness_for(CATALOG[key]))
        self.assertFalse(restored.demonstrated(CATALOG[key]))
        self.assertEqual(CATALOG[key].label, "Symmetry Lines")

    def test_grade_four_fraction_and_measurement_readiness_requires_each_type(self):
        for name, initial, required in (
            ("Tenths and Hundredths", "add_hundredths", {"add_hundredths", "equivalent_hundredths"}),
            ("Measurement Word Problems", "length", {"length", "time", "money", "mass", "volume"}),
        ):
            with self.subTest(name=name):
                key = skill_key(4, name)
                spec = CATALOG[key]
                profile = LearnerProfile()
                questions = [ma.generate_question(4, random.Random(seed), name) for seed in range(1000)]
                seen = set()

                def record(question):
                    seen.add(question.fingerprint)
                    index = len(seen)
                    profile.record(key, str(index), timestamp=1000 + index, prompt=question.prompt,
                                   solution=question.answer, explanation=question.explanation, difficulty=1,
                                   representation=question.representation, structure=question.structure,
                                   fingerprint=question.fingerprint, assisted=False, retention=False,
                                   answer=question.answer, correct=True, seconds=1, finished=True)

                for question in questions:
                    if question.structure == initial and question.fingerprint not in seen:
                        record(question)
                        if len(seen) == 8:
                            break
                self.assertEqual(len(seen), 8)
                self.assertFalse(profile.progress(key).demonstrated(spec))
                for structure in sorted(required - {initial}):
                    record(next(q for q in questions if q.structure == structure and q.fingerprint not in seen))
                self.assertTrue(LearnerProfile.from_data(profile.to_data()).progress(key).demonstrated(spec))

    def test_grade_three_split_skills_preserve_old_results_without_counting_them_as_readiness(self):
        for name, representation in (("Time Volume Mass", "clock"), ("Graphs and Line Plots", "bars"),
                                     ("Perimeter and Area", "rect")):
            with self.subTest(skill=name):
                key = skill_key(3, name)
                profile = LearnerProfile()
                for index in range(8):
                    profile.record(key, str(index), timestamp=1000 + index, prompt=f"old {index}", solution="4",
                                   explanation="Check", difficulty=1, representation=representation, structure="legacy",
                                   fingerprint=f"legacy-{index}", assisted=False, retention=False, answer="4",
                                   correct=True, seconds=1, finished=True)
                restored = LearnerProfile.from_data(profile.to_data()).progress(key)
                self.assertEqual(restored.questions, 8)
                self.assertIsNone(restored.readiness_for(CATALOG[key]))
                self.assertFalse(restored.demonstrated(CATALOG[key]))

    def test_grade_three_perimeter_readiness_requires_each_new_structure(self):
        key = skill_key(3, "Perimeter and Area")
        spec = CATALOG[key]
        profile = LearnerProfile()
        questions = [ma.generate_question(3, random.Random(seed), spec.name) for seed in range(500)]
        seen = set()

        def record(question):
            seen.add(question.fingerprint)
            index = len(seen)
            profile.record(key, str(index), timestamp=1000 + index, prompt=question.prompt,
                           solution=question.answer, explanation=question.explanation, difficulty=1,
                           representation=question.representation, structure=question.structure,
                           fingerprint=question.fingerprint, assisted=False, retention=False,
                           answer=question.answer, correct=True, seconds=1, finished=True)

        for question in questions:
            if question.structure == "perimeter" and question.fingerprint not in seen:
                record(question)
                if len(seen) == 8:
                    break
        self.assertEqual(len(seen), 8)
        for structure in ("missing_side", "same_perimeter"):
            record(next(q for q in questions if q.structure == structure))
        self.assertFalse(profile.progress(key).demonstrated(spec))
        record(next(q for q in questions if q.structure == "same_area"))
        self.assertTrue(LearnerProfile.from_data(profile.to_data()).progress(key).demonstrated(spec))

    def test_grade_two_new_skills_require_independent_evidence_across_structures(self):
        examples = (
            ("Compare Unit Sizes", {"unit_count", "compare_unit_counts"}, "unit_count"),
            ("Add and Subtract to 1000",
             {"add_regroup", "add_no_regroup", "subtract_regroup", "subtract_no_regroup"}, "add_no_regroup"),
        )
        for name, required, initial in examples:
            with self.subTest(skill=name):
                key = skill_key(2, name)
                spec = CATALOG[key]
                profile = LearnerProfile()
                seen = set()

                def record(question):
                    seen.add(question.fingerprint)
                    index = len(seen)
                    profile.record(key, str(index), timestamp=1000 + index, prompt=question.prompt,
                                   solution=question.answer, explanation=question.explanation, difficulty=1,
                                   representation=question.representation, structure=question.structure,
                                   fingerprint=question.fingerprint, assisted=False, retention=False,
                                   answer=question.answer, correct=True, seconds=1, finished=True)

                questions = [ma.generate_question(2, random.Random(seed), name) for seed in range(1000)]
                for question in questions:
                    if question.structure == initial and question.fingerprint not in seen:
                        record(question)
                        if len(seen) == 8:
                            break
                self.assertEqual(len(seen), 8)
                self.assertFalse(profile.progress(key).demonstrated(spec))
                for structure in sorted(required - {initial}):
                    question = next(q for q in questions if q.structure == structure and q.fingerprint not in seen)
                    record(question)
                restored = LearnerProfile.from_data(profile.to_data()).progress(key)
                self.assertTrue(restored.demonstrated(spec))

    def test_kindergarten_ten_complement_readiness_excludes_older_unknown_totals(self):
        key = skill_key(0, "Unknown Addend")
        spec = CATALOG[key]
        profile = LearnerProfile()

        for index in range(8):
            profile.record(key, str(index), timestamp=1000 + index, prompt=f"legacy {index}", solution="4",
                           explanation="Check", difficulty=1, representation="text", structure="legacy",
                           fingerprint=f"legacy-{index}", assisted=False, retention=False, answer="4",
                           correct=True, seconds=1, finished=True)
        progress = profile.progress(key)
        self.assertEqual(progress.questions, 8)
        self.assertIsNone(progress.readiness_for(spec))
        self.assertFalse(progress.demonstrated(spec))
        seen = set()
        for seed in range(100):
            question = ma.generate_question(0, random.Random(seed), "Unknown Addend")
            if question.fingerprint in seen:
                continue
            seen.add(question.fingerprint)
            index = 7 + len(seen)
            profile.record(key, str(index), timestamp=1000 + index, prompt=question.prompt,
                           solution=question.answer, explanation=question.explanation, difficulty=1,
                           representation=question.representation, structure=question.structure,
                           fingerprint=question.fingerprint, assisted=False, retention=False, answer=question.answer,
                           correct=True, seconds=1, finished=True)
            if len(seen) == 8:
                break
        self.assertEqual(len(seen), 8)
        restored = LearnerProfile.from_data(profile.to_data()).progress(key)
        self.assertEqual(restored.questions, 16)
        self.assertTrue(restored.demonstrated(spec))

    def test_grade_one_addition_readiness_excludes_old_out_of_scope_questions(self):
        key = skill_key(1, "Add Within 100")
        spec = CATALOG[key]
        profile = LearnerProfile()

        def record(index, structure, representation):
            profile.record(key, str(index), timestamp=1000 + index, prompt=f"problem {index}", solution="70",
                           explanation="Check", difficulty=1, representation=representation, structure=structure,
                           fingerprint=f"fact-{index}", assisted=False, retention=False, answer="70",
                           correct=True, seconds=1, finished=True)

        for index in range(8):
            record(index, "legacy_two_digit_addition", "text")
        progress = profile.progress(key)
        self.assertEqual(progress.questions, 8)
        self.assertIsNone(progress.readiness_for(spec))
        self.assertFalse(progress.demonstrated(spec))
        report = next(item for item in profile.report(1, 2000) if item["spec"].key == key)
        self.assertIsNone(report["readiness"])
        for index in range(8, 16):
            record(index, "add_one_digit" if index % 2 == 0 else "add_tens", "blocks")
        self.assertEqual(progress.questions, 16)
        self.assertTrue(progress.demonstrated(spec))

    def test_evidence_evaluation_keeps_repeats_assistance_and_small_samples_distinct(self):
        learner = LearnerProfile()

        def record(index, fact, *, correct=True, assisted=False, representation="pictures", structure="join"):
            learner.record(GENERIC, str(index), timestamp=1000 + index, prompt=f"problem {index}",
                           solution="2", explanation="count", difficulty=1, representation=representation,
                           structure=structure, fingerprint=f"prompt-{index}", mathematical_key=f"{fact:064x}",
                           assisted=assisted, retention=False, answer="2" if correct else "1",
                           correct=correct, seconds=1, finished=True)

        record(0, 1)
        first = learner.progress(GENERIC).evaluate_evidence()
        self.assertEqual((first.recent_distinct, first.recent_independent), (1, 1))
        self.assertLess(first.confidence, .2)
        self.assertFalse(learner.progress(GENERIC).demonstrated(CATALOG[GENERIC]))
        record(1, 1, representation="equations")
        record(2, 2, assisted=True, structure="separate")
        evaluation = learner.progress(GENERIC).evaluate_evidence()
        self.assertEqual((evaluation.recent_distinct, evaluation.recent_independent), (2, 1))
        self.assertEqual(evaluation.representations, ("equations", "pictures"))
        self.assertEqual(evaluation.structures, ("join",))
        self.assertLess(evaluation.estimate, first.estimate)

    def test_evidence_history_tracks_improvement_and_survives_restart(self):
        learner = LearnerProfile()
        for i in range(RECENT_LIMIT + 10):
            learner.record(GENERIC, str(i), timestamp=1000 + i, prompt=f"problem {i}",
                           solution="2", explanation="count", difficulty=1, representation="pictures",
                           structure="join", fingerprint=f"prompt-{i}", mathematical_key=f"{i + 1:064x}",
                           assisted=False, retention=False, answer="1" if i < 20 else "2", correct=i >= 20,
                           seconds=1, finished=True)
        progress = learner.progress(GENERIC)
        evaluation = progress.evaluate_evidence()
        self.assertEqual(len(progress.history), 10)
        self.assertEqual((evaluation.earlier_distinct, evaluation.recent_distinct), (26, 8))
        self.assertEqual((evaluation.earlier_independent, evaluation.recent_independent), (6, 8))
        self.assertGreater(evaluation.estimate, .5)
        restored = LearnerProfile.from_data(learner.to_data())
        self.assertEqual(restored.progress(GENERIC).evaluate_evidence(), evaluation)
        selection = restored.select(3, random.Random(1), 2000, [])
        self.assertEqual(selection.evidence, restored.progress(selection.spec.key).evaluate_evidence())

    def test_old_error_on_repeated_fact_does_not_permanently_override_recent_success(self):
        learner = LearnerProfile()
        for i in range(26):
            fact = 1 if i in (0, 25) else i + 1
            learner.record(GENERIC, str(i), timestamp=1000 + i, prompt=f"problem {i}",
                           solution="2", explanation="count", difficulty=1, representation="pictures",
                           structure="join", fingerprint=f"prompt-{i}", mathematical_key=f"{fact:064x}",
                           assisted=False, retention=False, answer="1" if i == 0 else "2", correct=i != 0,
                           seconds=1, finished=True)
        evaluation = learner.progress(GENERIC).evaluate_evidence()
        self.assertEqual(evaluation.earlier_distinct + evaluation.recent_distinct, 25)
        self.assertEqual(evaluation.recent_independent, evaluation.recent_distinct)
        self.assertEqual(evaluation.earlier_independent, evaluation.earlier_distinct)

    def test_history_is_bounded_and_legacy_totals_are_not_invented(self):
        learner = LearnerProfile()
        for i in range(HISTORY_LIMIT + RECENT_LIMIT + 2):
            learner.record(GENERIC, str(i), timestamp=1000 + i, prompt=f"problem {i}",
                           solution="2", explanation="count", difficulty=1, representation="pictures",
                           structure="join", fingerprint=f"prompt-{i}", mathematical_key=f"{i + 1:064x}",
                           assisted=False, retention=False, answer="2", correct=True, seconds=1, finished=True)
        progress = learner.progress(GENERIC)
        self.assertEqual(len(progress.history), HISTORY_LIMIT)
        self.assertEqual(progress.evaluate_evidence().unretained_questions, 2)
        data = learner.to_data()
        del data[GENERIC]["history"]
        legacy = LearnerProfile.from_data(data).progress(GENERIC).evaluate_evidence()
        self.assertEqual(legacy.unretained_questions, HISTORY_LIMIT + 2)
        self.assertEqual(legacy.earlier_distinct, RECENT_LIMIT - 8)
        self.assertEqual(legacy.recent_distinct, 8)

    def test_counting_pathway_uses_quantity_identity_and_representation_diversity(self):
        key = skill_key(0, "Count Objects")
        spec = CATALOG[key]
        self.assertEqual((spec.max_difficulty, spec.representations), (3, ("objects", "tenframes")))
        for level, bounds in ((1, (0, 6)), (2, (7, 12)), (3, (13, 20))):
            quantities = set()
            for seed in range(150):
                objects, frames = (ma.generate_question(0, random.Random(seed), spec.name, difficulty=level,
                                                        representation=representation)
                                   for representation in spec.representations)
                total = int(objects.answer)
                quantities.add(total)
                self.assertGreaterEqual(total, bounds[0])
                self.assertLessEqual(total, bounds[1])
                self.assertEqual(objects.visual, ("count", "egg", total))
                self.assertEqual(frames.visual, ("tenframe", total))
                self.assertEqual(objects.mathematical_key, frames.mathematical_key)
                self.assertEqual(frames.answer, objects.answer)
                self.assertEqual(len(set(objects.choices)), 4)
                self.assertTrue(all(0 <= int(choice) <= 20 for choice in objects.choices))
            self.assertEqual(quantities, set(range(bounds[0], bounds[1] + 1)))

        learner = LearnerProfile()
        for i in range(6):
            observe(learner, key, now=1000 + i, representation="objects")
        self.assertEqual(learner.progress(key).level, 1)
        # A repeated quantity can show format use without becoming a new fact.
        self.assertEqual(len(learner.progress(key).distinct_recent), 6)
        first = learner.progress(key).recent[0]
        same = next(ma.generate_question(0, random.Random(seed), spec.name, difficulty=1,
                                         representation="tenframes")
                    for seed in range(100)
                    if ma.generate_question(0, random.Random(seed), spec.name, difficulty=1,
                                            representation="tenframes").mathematical_key == first.mathematical_key)
        learner.record(key, "same-quantity-other-format", timestamp=1010, prompt=same.prompt,
                       solution=same.answer, explanation=same.explanation, difficulty=1,
                       representation=same.representation, structure=same.structure, fingerprint=same.fingerprint,
                       mathematical_key=same.mathematical_key, assisted=False, retention=False,
                       answer=same.answer, correct=True, seconds=1, finished=True)
        self.assertEqual(len(learner.progress(key).distinct_recent), 6)
        self.assertEqual(learner.progress(key).level, 2)
        learner = LearnerProfile()
        for i in range(16):
            observe(learner, key, now=1100 + i, representation=spec.representations[i % 2])
        progress = learner.progress(key)
        self.assertEqual(progress.level, 3)
        self.assertTrue(progress.demonstrated(spec))
        restored = LearnerProfile.from_data(learner.to_data())
        self.assertEqual(restored.to_data(), learner.to_data())

    def test_new_k2_adaptive_questions_match_their_models_and_share_identities(self):
        examples = ((0, "Decompose Numbers"), (1, "True or False Equations"), (2, "Arrays as Addition"))
        for grade, name in examples:
            spec = CATALOG[skill_key(grade, name)]
            self.assertEqual(spec.max_difficulty, 3)
            for level in (1, 2, 3):
                structures = set()
                for seed in range(120):
                    first, second = (ma.generate_question(grade, random.Random(seed), name, difficulty=level,
                                                         representation=representation)
                                     for representation in spec.representations)
                    self.assertEqual(first.mathematical_key, second.mathematical_key)
                    self.assertEqual(first.answer, second.answer)
                    self.assertEqual(len(set(first.choices)), 4)
                    self.assertEqual(sum(ma.answers_match(choice, first.answer) for choice in first.choices), 1)
                    self.assertLessEqual(len(first.prompt), 150)
                    structures.add(second.structure if grade == 0 else first.structure)
                    if grade == 0:
                        assert first.part_whole is not None
                        known, missing = first.part_whole
                        self.assertEqual(int(first.answer), missing)
                        self.assertEqual(first.visual, ("count", "egg", known + missing))
                        self.assertEqual(first.mathematical_key,
                                         replace(first, part_whole=(missing, known)).mathematical_key)
                        self.assertTrue(all(tag == "part_whole_confusion" and choice in first.choices
                                            for choice, tag in first.misconceptions))
                    elif grade == 1:
                        assert first.balance_fact is not None
                        a, b, c, d = first.balance_fact
                        left, right = (c + d, a + b) if level == 2 else (a + b, c + d)
                        expected = ("same value on both sides" if left == right else
                                    "left side is greater" if left > right else "right side is greater")
                        self.assertEqual(first.answer, expected)
                        self.assertEqual(first.mathematical_key,
                                         replace(first, balance_fact=(d, c, b, a)).mathematical_key)
                    else:
                        assert first.multiplicative_fact is not None
                        rows, columns = first.multiplicative_fact
                        self.assertEqual(first.visual, ("array", rows, columns, "apple"))
                        self.assertEqual(int(first.answer), columns if first.structure == "missing_row_size"
                                         else rows * columns)
                        self.assertEqual(first.mathematical_key,
                                         replace(first, multiplicative_fact=(columns, rows)).mathematical_key)
                        if first.misconceptions:
                            self.assertEqual(first.misconceptions, ((str(rows + columns), "array_add_dimensions"),))
                            self.assertIn(str(rows + columns), first.choices)
                if level == 3 and grade in (0, 2):
                    self.assertEqual(len(structures), 2)

    def test_new_k2_skills_require_independent_evidence_and_route_to_foundations(self):
        for grade, name in ((0, "Decompose Numbers"), (1, "True or False Equations"),
                            (2, "Arrays as Addition"), (2, "One-Step Word Problems"),
                            (2, "Two-Step Word Problems")):
            key = skill_key(grade, name)
            spec = CATALOG[key]
            learner = LearnerProfile()
            for i in range(6):
                observe(learner, key, now=1000 + i, representation=spec.representations[0])
            self.assertEqual(learner.progress(key).level, 1)
            observe(learner, key, now=1006, representation=spec.representations[1])
            self.assertEqual(learner.progress(key).level, 2)
            observe(learner, key, now=1007, correct=False)
            observe(learner, key, now=1008, correct=False)
            self.assertEqual(learner.progress(key).level, 1)
            self.assertEqual(learner.prerequisite_for(spec).key, spec.prerequisites[0])

    def test_grade_two_word_problems_cover_unknowns_without_reusing_related_facts(self):
        skill = "One-Step Word Problems"
        structures = set()
        for level in (1, 2, 3):
            for seed in range(150):
                story = ma.generate_question(2, random.Random(seed), skill, difficulty=level, representation="stories")
                equation = ma.generate_question(2, random.Random(seed), skill, difficulty=level, representation="equations")
                self.assertEqual(story.mathematical_key, equation.mathematical_key)
                self.assertEqual(story.answer, equation.answer)
                self.assertEqual(story.part_whole, equation.part_whole)
                self.assertLessEqual(len(story.prompt), 150)
                self.assertTrue(all(0 <= int(choice) <= 100 for choice in story.choices))
                expression = equation.prompt.split(": ", 1)[1]
                left, right = expression.split(" = ")
                left = left.replace("?", equation.answer)
                right = right.replace("?", equation.answer)
                tokens = left.split()
                left_value = int(tokens[0]) if len(tokens) == 1 else (
                    int(tokens[0]) + int(tokens[2]) if tokens[1] == "+" else int(tokens[0]) - int(tokens[2]))
                self.assertEqual(left_value, int(right))
                structures.add(story.structure)
                assert story.part_whole is not None
                self.assertEqual(story.mathematical_key,
                                 replace(story, part_whole=story.part_whole[::-1]).mathematical_key)
        self.assertEqual(structures, {"join_result", "take_result", "join_start", "join_change",
                                      "take_start", "take_change", "compare_difference",
                                      "compare_larger", "compare_smaller"})

    def test_two_step_stories_and_equations_share_bounded_mathematics(self):
        skill = "Two-Step Word Problems"
        structures = set()
        for level in (1, 2, 3):
            limit = 20 if level == 1 else 100
            for seed in range(250):
                story = ma.generate_question(2, random.Random(seed), skill, difficulty=level, representation="stories")
                equation = ma.generate_question(2, random.Random(seed), skill, difficulty=level, representation="equations")
                self.assertEqual(story.two_step_fact, equation.two_step_fact)
                self.assertEqual(story.mathematical_key, equation.mathematical_key)
                self.assertEqual(story.answer, equation.answer)
                self.assertEqual(len(set(story.choices)), 4)
                self.assertTrue(all(0 <= int(choice) <= limit for choice in story.choices))
                start, first, second = story.two_step_fact
                middle, end = start + first, start + first + second
                self.assertTrue(all(0 <= value <= limit for value in (start, middle, end)))
                expected = start if story.structure.startswith("start-") else end
                self.assertEqual(int(story.answer), expected)
                tokens = equation.prompt.split(": ", 1)[1].replace("?", equation.answer).split()
                left = int(tokens[0]) + (int(tokens[2]) if tokens[1] == "+" else -int(tokens[2]))
                left += int(tokens[4]) if tokens[3] == "+" else -int(tokens[4])
                self.assertEqual(left, int(tokens[6]))
                self.assertEqual(story.mathematical_key,
                                 replace(story, two_step_fact=(start, second, first)).mathematical_key)
                structures.add(story.structure)
        self.assertEqual(structures, {f"{unknown}-{first}-{second}" for unknown in ("start", "end")
                                      for first in ("join", "take") for second in ("join", "take")})

    def test_new_skills_need_final_level_evidence_for_both_concepts(self):
        cases = (
            (0, "Decompose Numbers", "missing_part", "missing_second", "missing_first",
             "1", "1"),
            (1, "True or False Equations", "two_expressions", "two_expressions", "two_expressions",
             "same value on both sides", "left side is greater"),
            (2, "Arrays as Addition", "total", "total", "missing_row_size", "4", "4"),
            (2, "Two-Step Word Problems", "end-join-take", "end-take-join", "start-join-take", "4", "4"),
        )
        for grade, name, first_structure, second_structure, needed_structure, initial_answer, needed_answer in cases:
            profile = LearnerProfile()
            spec = CATALOG[skill_key(grade, name)]
            progress = profile.progress(spec.key)
            progress.level = 3

            def record(index, representation, structure, answer):
                profile.record(spec.key, str(index), timestamp=1000 + index, prompt=str(index), solution=answer,
                               explanation="Check", difficulty=3, representation=representation,
                               structure=structure, fingerprint=str(index), assisted=False, retention=False,
                               answer=answer, correct=True, seconds=1, finished=True)

            for index in range(8):
                record(index, spec.representations[index % 2],
                       first_structure if index % 2 == 0 else second_structure, initial_answer)
            self.assertFalse(progress.demonstrated(spec), name)
            record(8, spec.representations[1], needed_structure, needed_answer)
            self.assertTrue(progress.demonstrated(spec), name)

    def test_grade_two_word_problem_readiness_requires_comparison_unknowns(self):
        profile = LearnerProfile()
        spec = CATALOG[skill_key(2, "One-Step Word Problems")]
        progress = profile.progress(spec.key)
        progress.level = 3

        def record(index, structure, assisted=False):
            profile.record(spec.key, str(index), timestamp=1000 + index, prompt=str(index), solution="4",
                           explanation="Check", difficulty=3, representation=spec.representations[index % 2],
                           structure=structure, fingerprint=str(index), assisted=assisted, retention=False,
                           answer="4", correct=True, seconds=1, finished=True)

        for index in range(8):
            record(index, "join_start")
        for index, structure in enumerate(("take_change", "compare_difference", "compare_larger"), 8):
            record(index, structure)
            self.assertFalse(progress.demonstrated(spec))
        record(11, "compare_smaller", assisted=True)
        self.assertFalse(progress.demonstrated(spec))
        record(12, "compare_smaller")
        record(13, "compare_larger")
        record(14, "compare_difference")
        self.assertTrue(progress.demonstrated(spec))

    def test_comparison_unknowns_share_a_fact_and_match_the_story(self):
        examples = (
            (4, "compare_difference", "5", "How many more did Rosie deliver?", ("28", "23")),
            (5, "compare_larger", "28", "How many did Rosie deliver?", ("23", "5")),
            (6, "compare_smaller", "23", "How many did Sam deliver?", ("28", "5")),
        )
        identities = set()
        for variant, structure, answer, ending, givens in examples:
            for representation in ("stories", "equations"):
                rng = random.Random(3)
                with patch.object(rng, "randint", side_effect=[23, 5]), \
                     patch.object(rng, "randrange", return_value=variant):
                    question = ma.generate_question(2, rng, "One-Step Word Problems",
                                                    difficulty=3, representation=representation)
                self.assertEqual((question.structure, question.answer), (structure, answer))
                if representation == "stories":
                    self.assertTrue(question.prompt.endswith(ending))
                    for given in givens:
                        self.assertIn(given, question.prompt)
                identities.add(question.mathematical_key)
        self.assertEqual(len(identities), 1)

    def test_combined_arithmetic_covers_within_ten_fact_families(self):
        expected = ({(False, a, b) for a in range(11) for b in range(a, 11 - a)}
                    | {(True, a, b) for a in range(11) for b in range(a + 1)})
        for grade in (1, 2):
            seen = set()
            for seed in range(10000):
                question = ma.generate_question(grade, random.Random(seed), "Add and Subtract 20",
                                                difficulty=1, representation="equations")
                fact = question.arithmetic
                assert fact is not None
                seen.add(fact.fact_key)
            self.assertEqual(seen, expected)

    def test_equivalent_arithmetic_facts_do_not_inflate_evidence_across_representations(self):
        key = skill_key(0, "Add Within 10")
        spec = CATALOG[key]
        picture = ma.generate_question(0, random.Random(12), spec.name, difficulty=1, representation="pictures")
        equation = ma.generate_question(0, random.Random(12), spec.name, difficulty=1, representation="equations")
        self.assertNotEqual(picture.fingerprint, equation.fingerprint)
        self.assertEqual(picture.arithmetic.fact_key, equation.arithmetic.fact_key)
        learner = LearnerProfile()
        for i, question in enumerate((picture, equation)):
            with patch.object(ma, "generate_question", return_value=question):
                session = ma.MathSession(grade=0, learner=learner, wall_clock=lambda: 1000 + i,
                                         selector=lambda grade, rng, now, recent: Selection(spec, "Practice"))
                session.submit(question.answer)
        progress = LearnerProfile.from_data(learner.to_data()).progress(key)
        self.assertEqual(progress.questions, 2)
        self.assertEqual(len(progress.distinct_recent), 1)

    def test_arithmetic_identity_distinguishes_operation_and_unknown_position(self):
        base = ma.generate_question(0, random.Random(4), "Add Within 10", difficulty=1)
        def identity(start, change, subtract=False, missing=False):
            return replace(base, arithmetic=ArithmeticSpec(start, change, subtract, missing)).mathematical_key
        self.assertEqual(identity(2, 3), identity(3, 2))
        self.assertNotEqual(identity(2, 3), identity(2, 3, missing=True))
        self.assertNotEqual(identity(2, 3, missing=True), identity(3, 2, missing=True))
        self.assertNotEqual(identity(3, 2, subtract=True), identity(2, 3))

    def test_old_evidence_uses_exact_form_and_can_join_a_new_fact_identity(self):
        key = skill_key(0, "Add Within 10")
        spec = CATALOG[key]
        picture = ma.generate_question(0, random.Random(12), spec.name, difficulty=1, representation="pictures")
        equation = ma.generate_question(0, random.Random(12), spec.name, difficulty=1, representation="equations")
        learner = LearnerProfile()
        def record(question, question_id, mathematical_key):
            learner.record(key, question_id, timestamp=1000, prompt=question.prompt,
                           solution=question.answer, explanation=question.explanation, difficulty=question.difficulty,
                           representation=question.representation, structure=question.structure,
                           fingerprint=question.fingerprint, mathematical_key=mathematical_key,
                           assisted=False, retention=False, answer=question.answer, correct=True,
                           seconds=1, finished=True)
        record(picture, "old", "")
        saved = learner.to_data()
        del saved[key]["recent"][0]["mathematical_key"]
        learner = LearnerProfile.from_data(saved)
        record(picture, "same-form", picture.mathematical_key)
        record(equation, "same-fact", equation.mathematical_key)
        restored = LearnerProfile.from_data(learner.to_data())
        self.assertEqual(len(restored.progress(key).distinct_recent), 1)
        invalid = learner.to_data()
        invalid[key]["recent"][0]["mathematical_key"] = "invalid"
        with self.assertRaises(ValueError):
            LearnerProfile.from_data(invalid)

    def test_story_prefers_a_new_arithmetic_fact_to_a_new_representation_of_an_old_one(self):
        key = skill_key(0, "Add Within 10")
        spec = CATALOG[key]
        picture = ma.generate_question(0, random.Random(12), spec.name, difficulty=1, representation="pictures")
        equivalent = ma.generate_question(0, random.Random(12), spec.name, difficulty=1, representation="equations")
        fresh = next(q for seed in range(100) if (
            q := ma.generate_question(0, random.Random(seed), spec.name, difficulty=1,
                                     representation="equations")).mathematical_key != picture.mathematical_key)
        with patch.object(ma, "generate_question", return_value=picture):
            session = ma.MathSession(grade=0, wall_clock=lambda: 1000,
                                     selector=lambda grade, rng, now, recent: Selection(spec, "Practice"))
            session.submit(picture.answer)
        with patch.object(ma, "generate_question", side_effect=[equivalent] * 15 + [fresh]):
            session.practise_skill(key, "Practice")
        self.assertEqual(session.question.mathematical_key, fresh.mathematical_key)

    def test_equivalent_arithmetic_fact_cannot_pass_delayed_review(self):
        key = skill_key(0, "Add Within 10")
        spec = CATALOG[key]
        learner = LearnerProfile()
        for i in range(16):
            observe(learner, key, now=1000 + i, representation=spec.representations[(i + 1) % 2])
        progress = learner.progress(key)
        due = progress.next_review
        self.assertTrue(progress.is_retention(spec, due))
        latest = progress.recent[-1]
        seed = next(seed for seed in range(15 * 128, 16 * 128)
                    if ma.generate_question(0, random.Random(seed), spec.name, difficulty=3).fingerprint
                    == latest.fingerprint)
        equation = ma.generate_question(0, random.Random(seed), spec.name, difficulty=3,
                                        representation="equations")
        self.assertNotEqual(equation.fingerprint, latest.fingerprint)
        self.assertEqual(equation.mathematical_key, latest.mathematical_key)
        with patch.object(ma, "generate_question", return_value=equation):
            session = ma.MathSession(grade=0, learner=learner, wall_clock=lambda: due,
                                     selector=lambda grade, rng, now, recent: Selection(spec, "Delayed review"))
            self.assertFalse(session.retention_question)
            session.submit(equation.answer)
        restored = LearnerProfile.from_data(learner.to_data()).progress(key)
        self.assertEqual(restored.retention_checks, 0)
        self.assertEqual(restored.next_review, due + DAY)

    def test_repeated_story_question_cannot_establish_readiness_or_advance_difficulty(self):
        learner = LearnerProfile()
        question = ma.generate_question(1, random.Random(1), CATALOG[PLACE].name, difficulty=1)
        with patch.object(ma, "generate_question", return_value=question):
            for i in range(12):
                observe(learner, PLACE, now=1000 + i)
        progress = learner.progress(PLACE)
        self.assertEqual(progress.questions, 12)
        self.assertEqual(progress.level, 1)
        self.assertFalse(progress.demonstrated(CATALOG[PLACE]))
        restored = LearnerProfile.from_data(learner.to_data())
        self.assertFalse(restored.progress(PLACE).demonstrated(CATALOG[PLACE]))

    def test_repeated_correct_form_does_not_count_as_delayed_review(self):
        learner = LearnerProfile()
        for i in range(8):
            observe(learner, now=1000 + i)
        progress = learner.progress(GENERIC)
        self.assertTrue(progress.demonstrated(CATALOG[GENERIC]))
        due = progress.next_review
        repeat = progress.recent[-1]
        learner.record(GENERIC, "repeat", timestamp=due, prompt=repeat.prompt, solution=repeat.solution,
                       explanation=repeat.explanation, difficulty=repeat.difficulty,
                       representation=repeat.representation, structure=repeat.structure,
                       fingerprint=repeat.fingerprint, assisted=False, retention=True,
                       answer=repeat.solution, correct=True, seconds=1, finished=True)
        self.assertEqual(progress.retention_checks, 0)
        self.assertEqual(progress.next_review, due + DAY)
        self.assertFalse(progress.is_retention(CATALOG[GENERIC], due))

    def test_repeating_a_missed_form_does_not_erase_the_miss(self):
        learner = LearnerProfile()
        observe(learner, correct=False)
        missed = learner.progress(GENERIC).recent[-1]
        for i in range(3):
            learner.record(GENERIC, f"repeat-{i}", timestamp=1001 + i, prompt=missed.prompt,
                           solution=missed.solution, explanation=missed.explanation,
                           difficulty=missed.difficulty, representation=missed.representation,
                           structure=missed.structure, fingerprint=missed.fingerprint,
                           assisted=False, retention=False, answer=missed.solution,
                           correct=True, seconds=1, finished=True)
        progress = learner.progress(GENERIC)
        self.assertEqual(len(progress.distinct_recent), 1)
        self.assertEqual(progress.readiness, 1 / 3)
        self.assertFalse(progress.demonstrated(CATALOG[GENERIC]))

    def test_story_fallback_exposes_repeat_and_reschedules_review(self):
        learner = LearnerProfile()
        for i in range(7):
            observe(learner, now=1000 + i)
        spec = CATALOG[GENERIC]
        question = next(
            q for seed in range(1000)
            if (q := ma.generate_question(3, random.Random(seed), spec.name)).fingerprint
            not in {e.fingerprint for e in learner.progress(GENERIC).recent})
        learner.record(GENERIC, "eighth", timestamp=1007, prompt=question.prompt,
                       solution=question.answer, explanation=question.explanation, difficulty=question.difficulty,
                       representation=question.representation, structure=question.structure,
                       fingerprint=question.fingerprint, assisted=False, retention=False,
                       answer=question.answer, correct=True, seconds=1, finished=True)
        progress = learner.progress(GENERIC)
        due = progress.next_review
        self.assertTrue(progress.is_retention(spec, due))
        with patch.object(ma, "generate_question", return_value=question):
            session = ma.MathSession(grade=3, learner=learner, wall_clock=lambda: due,
                                     selector=lambda grade, rng, now, recent: Selection(spec, "Delayed review"))
            self.assertFalse(session.retention_question)
            self.assertIn("after a break", session.selection_reason)
            self.assertEqual(session.submit(question.answer), "correct")
        restored = LearnerProfile.from_data(learner.to_data()).progress(GENERIC)
        self.assertEqual(restored.retention_checks, 0)
        self.assertEqual(restored.next_review, due + DAY)

    def test_retry_hint_and_ignored_submissions_do_not_inflate_mastery(self):
        clock = [0.0]
        learner = LearnerProfile()
        session = ma.MathSession(grade=3, seed=2, learner=learner, timer=lambda: clock[0])
        key = skill_key(3, session.question.skill)
        wrong = next(c for c in session.question.choices if not ma.answers_match(c, session.question.answer))
        clock[0] = 5
        self.assertEqual(session.submit(wrong), "retry")
        self.assertEqual(session.submit(wrong), "ignored")
        clock[0] = 9
        session.submit(session.question.answer)
        session.submit(session.question.answer)
        progress = learner.progress(key)
        self.assertEqual((progress.questions, progress.first_correct, progress.attempts), (1, 0, 2))
        self.assertEqual(progress.seconds, 9)
        self.assertEqual([r.seconds for r in progress.recent[0].responses], [5, 4])
        self.assertEqual(progress.independent_correct, 0)
        session.next_question()
        key = skill_key(session.question.grade, session.question.skill)
        session.use_hint()
        session.submit(session.question.answer)
        hinted = learner.progress(key)
        self.assertEqual((hinted.first_correct, hinted.independent_correct), (1, 0))
        self.assertTrue(hinted.recent[-1].assisted)

    def test_paused_and_feedback_time_are_excluded(self):
        clock = [0.0]
        session = ma.MathSession(seed=7, timer=lambda: clock[0])
        clock[0] = 3
        session.pause_timing()
        clock[0] = 300
        session.resume_timing()
        clock[0] = 302
        session.submit(session.question.answer)
        clock[0] = 900
        self.assertEqual(session.response_seconds, 5)
        key = skill_key(session.question.grade, session.question.skill)
        self.assertEqual(session.learner.progress(key).seconds, 5)

    def test_first_miss_survives_abandoning_question_and_switching_grade(self):
        session = ma.MathSession(grade=1, seed=2)
        key = skill_key(1, session.question.skill)
        wrong = next(c for c in session.question.choices if not ma.answers_match(c, session.question.answer))
        session.submit(wrong)
        session.set_grade(6)
        self.assertEqual(session.learner.progress(key).questions, 1)
        restored = LearnerProfile.from_data(session.learner.to_data())
        self.assertEqual(restored.progress(key).first_correct, 0)
        self.assertEqual(restored.progress(key).attempts, 1)

    def test_readiness_requires_evidence_and_delayed_check_for_retention(self):
        learner = LearnerProfile()
        progress = learner.progress(GENERIC)
        self.assertIsNone(progress.readiness)
        for i in range(8):
            observe(learner, now=1000 + i)
        spec = CATALOG[GENERIC]
        self.assertTrue(progress.demonstrated(spec))
        self.assertEqual(progress.status(spec, 2000), "Ready for delayed review")
        self.assertFalse(progress.is_retention(spec, 2000))
        due = progress.next_review
        self.assertTrue(progress.is_retention(spec, due))
        observe(learner, now=due, retention=True)
        self.assertEqual((progress.retention_checks, progress.retention_passes), (1, 1))
        self.assertEqual(progress.next_review, due + 3 * DAY)
        self.assertEqual(progress.status(spec, due), "Retention demonstrated")
        observe(learner, correct=False, now=progress.next_review, retention=True)
        self.assertEqual((progress.retention_checks, progress.retention_passes), (2, 1))
        self.assertEqual(progress.review_stage, 0)
        self.assertFalse(progress.demonstrated(spec))

    def test_speed_does_not_change_mastery_or_difficulty(self):
        fast, slow = LearnerProfile(), LearnerProfile()
        for i in range(10):
            observe(fast, PLACE, now=1000 + i, seconds=.5)
            observe(slow, PLACE, now=1000 + i, seconds=120)
        self.assertEqual(fast.progress(PLACE).level, slow.progress(PLACE).level)
        self.assertEqual(fast.progress(PLACE).readiness, slow.progress(PLACE).readiness)

    def test_invalid_saved_evidence_is_rejected(self):
        profile = LearnerProfile()
        observe(profile)
        original = profile.to_data()
        for field, value in (("seconds", float("nan")), ("attempts", -1), ("level", 99),
                             ("next_review", 1e100), ("first_correct", 4), ("recent", [])):
            with self.subTest(field=field):
                data = copy.deepcopy(original)
                data[GENERIC][field] = value
                with self.assertRaises(ValueError):
                    LearnerProfile.from_data(data)

    def test_recent_window_is_bounded_but_lifetime_totals_and_trends_survive(self):
        profile = LearnerProfile()
        for i in range(40):
            observe(profile, correct=i >= 35, now=1000 + i)
        progress = profile.progress(GENERIC)
        self.assertEqual((progress.questions, progress.first_correct, progress.attempts), (40, 5, 40))
        self.assertEqual(len(progress.recent), 24)
        restored = LearnerProfile.from_data(profile.to_data())
        self.assertEqual(restored.progress(GENERIC).questions, 40)
        row = next(row for row in restored.report(3, 2000) if row["spec"].key == GENERIC)
        self.assertEqual(row["trend"], 75)


class SchedulingTests(unittest.TestCase):
    def test_support_selection_considers_older_retained_evidence(self):
        other = next(spec for spec in CATALOG.values()
                     if spec.grade == 3 and spec.key != GENERIC and not spec.prerequisites)
        learner = LearnerProfile()
        for key in (GENERIC, other.key):
            for i in range(30):
                correct = i < 6 and key == GENERIC or 6 <= i < 28
                learner.record(key, f"{key}-{i}", timestamp=1000 + i, prompt=f"problem {i}",
                               solution="2", explanation="count", difficulty=1, representation="pictures",
                               structure="join", fingerprint=f"prompt-{i}", mathematical_key=f"{i + 1:064x}",
                               assisted=False, retention=False, answer="2" if correct else "1", correct=correct,
                               seconds=1, finished=True)
        for key in (GENERIC, other.key):
            learner.progress(key).next_review = 5000
        self.assertEqual(learner.progress(GENERIC).readiness, learner.progress(other.key).readiness)
        with patch("learning.CATALOG", {GENERIC: CATALOG[GENERIC], other.key: other}):
            selection = learner.select(3, random.Random(1), 2000, [])
        self.assertEqual(selection.spec.key, other.key)
        self.assertEqual(selection.evidence, learner.progress(other.key).evaluate_evidence())
        self.assertIn("retained distinct", selection.reason)

    def test_due_review_beats_unseen_skills_and_still_allows_exploration(self):
        learner = LearnerProfile()
        for i in range(8):
            observe(learner, now=1000 + i)
        due = learner.progress(GENERIC).next_review
        choice = learner.select(3, random.Random(1), due, [])
        self.assertEqual((choice.spec.key, choice.reason), (GENERIC, "Delayed review"))
        for i in range(3):
            observe(learner, now=2000 + i)
        # One of every four grade-level decisions reserves room for new skills.
        choice = learner.select(3, random.Random(1), learner.progress(GENERIC).next_review, [])
        self.assertNotEqual(choice.spec.key, GENERIC)
        self.assertEqual(choice.reason, "Explore a new skill")

    def test_struggle_returns_to_authored_prerequisite_without_immediate_repeat(self):
        learner = LearnerProfile()
        for i in range(3):
            observe(learner, PLACE, correct=False, now=1000 + i)
        choice = learner.select(1, random.Random(1), 1004, [])
        foundation = skill_key(0, "Tens and Ones")
        self.assertEqual(choice.spec.key, foundation)
        self.assertIn("Foundation", choice.reason)
        other = learner.select(1, random.Random(1), 1004, [PLACE, foundation])
        self.assertNotIn(other.spec.key, (PLACE, foundation))

    def test_promotion_uses_unaided_evidence_at_each_level_and_struggle_steps_down(self):
        learner = LearnerProfile()
        progress = learner.progress(PLACE)
        for i in range(5):
            observe(learner, PLACE, now=1000 + i)
        self.assertEqual(progress.level, 1)
        observe(learner, PLACE, now=1006)
        self.assertEqual(progress.level, 2)
        for i in range(6):
            observe(learner, PLACE, now=1010 + i)
        self.assertEqual(progress.level, 3)
        self.assertFalse(progress.demonstrated(CATALOG[PLACE]))
        for i in range(4):
            observe(learner, PLACE, now=1020 + i)
        self.assertTrue(progress.demonstrated(CATALOG[PLACE]))
        for i in range(2):
            observe(learner, PLACE, correct=False, now=1030 + i)
        self.assertEqual(progress.level, 2)
        self.assertTrue(progress.needs_support)
        for i in range(5):
            observe(learner, PLACE, now=1040 + i)
        self.assertEqual(progress.level, 2)
        self.assertFalse(progress.demonstrated(CATALOG[PLACE]))
        observe(learner, PLACE, now=1050)
        self.assertEqual(progress.level, 3)
        self.assertFalse(progress.demonstrated(CATALOG[PLACE]))
        hinted = LearnerProfile()
        for i in range(10):
            observe(hinted, PLACE, assisted=True, now=1000 + i)
        self.assertEqual(hinted.progress(PLACE).level, 1)

    def test_struggling_on_a_foundation_can_return_to_an_earlier_prerequisite(self):
        learner = LearnerProfile()
        grade_two = skill_key(2, "Place Value to 1000")
        for key in (grade_two, PLACE):
            for i in range(3):
                observe(learner, key, correct=False, now=1000 + i)
        choice = learner.select(2, random.Random(1), 1004, [])
        self.assertEqual(choice.spec.key, skill_key(0, "Tens and Ones"))
        self.assertEqual(choice.reason, "Foundation for Place Value to 1000")
        row = next(row for row in learner.report(2, 1004) if row["spec"].key == grade_two)
        self.assertIn("Grade K", row["recommendation"])

    def test_session_changes_representation_and_avoids_recent_exact_questions(self):
        learner = LearnerProfile()
        spec = CATALOG[PLACE]
        with patch.object(LearnerProfile, "select", return_value=Selection(spec, "Practice")):
            session = ma.MathSession(grade=1, seed=9, learner=learner)
            seen, previous = set(), None
            for _ in range(4):
                q = session.question
                self.assertNotIn(q.fingerprint, seen)
                self.assertNotEqual(q.representation, previous)
                previous = q.representation
                seen.add(q.fingerprint)
                session.submit(q.answer)
                session.next_question()

    def test_only_authored_wrong_choices_are_categorized_and_reported(self):
        spec = CATALOG[PLACE]
        with patch.object(LearnerProfile, "select", return_value=Selection(spec, "Practice")):
            session = ma.MathSession(grade=1, seed=5)
            for _ in range(2):
                q = session.question
                choice, category = next((choice, tag) for choice, tag in q.misconceptions
                                        if choice in q.choices)
                session.submit(choice)
                session.next_question()
            progress = session.learner.progress(PLACE)
            self.assertEqual(sum(progress.errors.values()), 2)
            self.assertNotIn("unclassified", progress.errors)
            report = next(row for row in session.learner.report(1, 1000) if row["spec"].key == PLACE)
            self.assertEqual(report["status"], "Needs support")
            self.assertIn("Grade K", report["recommendation"])


class AuthoredVariantsTests(unittest.TestCase):
    def test_grade_three_division_variants_have_correct_answers_and_shared_identities(self):
        skill = "Divide Pearls"
        structures = set[str]()
        for difficulty in (1, 2, 3):
            for seed in range(250):
                array = ma.generate_question(3, random.Random(seed), skill, difficulty=difficulty,
                                             representation="arrays")
                story = ma.generate_question(3, random.Random(seed), skill, difficulty=difficulty,
                                             representation="stories")
                assert array.multiplicative_fact is not None
                groups, each = array.multiplicative_fact
                self.assertEqual(story.multiplicative_fact, (groups, each))
                self.assertEqual(array.mathematical_key, story.mathematical_key)
                self.assertEqual(array.mathematical_key,
                                 replace(array, multiplicative_fact=(each, groups)).mathematical_key)
                self.assertNotEqual(array.fingerprint, story.fingerprint)
                self.assertEqual(array.visual, ("array", groups, each, "shell"))
                self.assertEqual(story.visual, ())
                self.assertTrue(2 <= groups <= 6)
                self.assertTrue(2 <= each <= 10)
                if difficulty == 1:
                    self.assertLessEqual(each, 5)
                if difficulty == 2:
                    self.assertGreaterEqual(each, 6)
                self.assertEqual(int(array.answer), groups if difficulty == 3 else each)
                self.assertEqual(array.answer, story.answer)
                self.assertEqual(len(array.choices), 4)
                self.assertEqual(len(set(array.choices)), 4)
                structures.add(array.structure)
        self.assertEqual(structures, {"sharing", "grouping"})
        for difficulty in (4, True):
            with self.assertRaises(ValueError):
                ma.generate_question(3, random.Random(1), skill, difficulty=difficulty)
        with self.assertRaises(ValueError):
            ma.generate_question(3, random.Random(1), skill, representation="blocks")

    def test_grade_three_division_progression_support_and_persistence(self):
        key = skill_key(3, "Divide Pearls")
        spec = CATALOG[key]
        learner = LearnerProfile()
        progress = learner.progress(key)
        for i in range(12):
            observe(learner, key, now=1000 + i)
        self.assertEqual(progress.level, 3)
        self.assertFalse(progress.demonstrated(spec))
        for i in range(4):
            observe(learner, key, now=1020 + i)
        self.assertTrue(progress.demonstrated(spec))
        due = progress.next_review
        observe(learner, key, now=due, retention=True)
        self.assertEqual(progress.retention_passes, 1)
        for i in range(2):
            observe(learner, key, assisted=True, now=due + i + 1)
        self.assertEqual(progress.level, 2)
        foundation = learner.prerequisite_for(spec)
        assert foundation is not None
        self.assertEqual(foundation.key, skill_key(2, "Arrays as Addition"))
        self.assertEqual(learner.select(3, random.Random(1), due + 3, []).spec.key, foundation.key)
        self.assertEqual(LearnerProfile.from_data(learner.to_data()).to_data(), learner.to_data())
        assisted = LearnerProfile()
        for i in range(10):
            observe(assisted, key, assisted=True, now=1000 + i)
        self.assertEqual(assisted.progress(key).level, 1)

    def test_grade_three_division_same_fact_cannot_count_as_delayed_review(self):
        key = skill_key(3, "Divide Pearls")
        spec = CATALOG[key]
        learner = LearnerProfile()
        for i in range(16):
            observe(learner, key, now=1000 + i)
        progress = learner.progress(key)
        due = progress.next_review
        latest = progress.recent[-1]
        repeated = next(q for seed in range(1000) if (
            q := ma.generate_question(3, random.Random(seed), spec.name, difficulty=3,
                                      representation="stories")).mathematical_key == latest.mathematical_key)
        with patch.object(ma, "generate_question", return_value=repeated):
            session = ma.MathSession(grade=3, learner=learner, wall_clock=lambda: due,
                                     selector=lambda grade, rng, now, recent: Selection(spec, "Delayed review"))
            self.assertFalse(session.retention_question)
            session.submit(repeated.answer)
        self.assertEqual(progress.retention_checks, 0)
        self.assertEqual(progress.next_review, due + DAY)

    def test_grade_three_division_error_is_a_possible_not_confirmed_misconception(self):
        key = skill_key(3, "Divide Pearls")
        spec = CATALOG[key]
        question = next(q for seed in range(100) if (
            q := ma.generate_question(3, random.Random(seed), spec.name, difficulty=1)).misconceptions)
        wrong, tag = question.misconceptions[0]
        self.assertIn(wrong, question.choices)
        self.assertEqual(tag, "division_subtraction")
        self.assertIn("equal groups", question.hint_for(wrong))
        with patch.object(ma, "generate_question", return_value=question):
            session = ma.MathSession(grade=3, wall_clock=lambda: 1000,
                                     selector=lambda grade, rng, now, recent: Selection(spec, "Practice"))
            self.assertEqual(session.submit(wrong), "retry")
            self.assertEqual(session.submit(question.answer), "correct")
        progress = session.learner.progress(key)
        self.assertEqual(progress.errors[tag], 1)
        self.assertFalse(progress.recent[-1].independent)

    def test_grade_three_division_session_alternates_and_prefers_fresh_facts(self):
        key = skill_key(3, "Divide Pearls")
        spec = CATALOG[key]
        learner = LearnerProfile()
        with patch.object(LearnerProfile, "select", return_value=Selection(spec, "Practice")):
            session = ma.MathSession(grade=3, seed=3, learner=learner)
            for _ in range(4):
                session.submit(session.question.answer)
                session.next_question()
        recent = learner.progress(key).recent
        self.assertEqual(len({entry.mathematical_key for entry in recent}), 4)
        self.assertEqual({entry.representation for entry in recent}, {"arrays", "stories"})
        self.assertTrue(all(a.representation != b.representation for a, b in zip(recent, recent[1:])))
        self.assertEqual(LearnerProfile.from_data(learner.to_data()).progress(key).recent, recent)

    def test_three_digit_comparison_variants_cover_places_and_shared_identities(self):
        key = skill_key(2, "Compare Three-Digit")
        spec = CATALOG[key]
        structures = set()
        symbols = set()
        zero_digit = False
        for level in (1, 2, 3):
            for seed in range(300):
                numbers = ma.generate_question(2, random.Random(seed), spec.name, difficulty=level,
                                               representation="numbers")
                bundles = ma.generate_question(2, random.Random(seed), spec.name, difficulty=level,
                                               representation="bundles")
                assert numbers.comparison is not None
                a, b = numbers.comparison
                self.assertEqual(bundles.comparison, (a, b))
                self.assertEqual(numbers.mathematical_key, bundles.mathematical_key)
                self.assertEqual(numbers.mathematical_key, replace(numbers, comparison=(b, a)).mathematical_key)
                self.assertNotEqual(numbers.fingerprint, bundles.fingerprint)
                self.assertTrue(100 <= a <= 999 and 100 <= b <= 999)
                expected_structure = ("hundreds" if a // 100 != b // 100 else
                                      "tens" if a // 10 % 10 != b // 10 % 10 else
                                      "ones" if a % 10 != b % 10 else "equal")
                expected_symbol = ">" if a > b else "<" if a < b else "="
                self.assertEqual(numbers.structure, expected_structure)
                self.assertEqual(numbers.answer, expected_symbol)
                self.assertEqual(bundles.answer, expected_symbol)
                self.assertEqual(len(set(numbers.choices)), 4)
                self.assertRegex(bundles.prompt, rf"First: {a // 100} hundreds?, {a // 10 % 10} tens?, {a % 10} ones?\.")
                if level == 1:
                    self.assertEqual(expected_structure, "hundreds")
                elif level == 2:
                    self.assertEqual(expected_structure, "tens")
                else:
                    self.assertIn(expected_structure, ("ones", "equal"))
                if a != b:
                    opposite = "<" if a > b else ">"
                    self.assertEqual(dict(numbers.misconceptions), {opposite: "comparison_symbol_direction"})
                    self.assertIn("open side", numbers.hint_for(opposite))
                else:
                    self.assertFalse(numbers.misconceptions)
                structures.add(expected_structure)
                symbols.add(expected_symbol)
                zero_digit |= "0" in str(a) or "0" in str(b)
        self.assertEqual(structures, {"hundreds", "tens", "ones", "equal"})
        self.assertEqual(symbols, {"<", ">", "="})
        self.assertTrue(zero_digit)
        with self.assertRaises(ValueError):
            ma.generate_question(2, random.Random(1), spec.name, difficulty=4)
        with self.assertRaises(ValueError):
            ma.generate_question(2, random.Random(1), spec.name, representation="blocks")

    def test_three_digit_comparison_progresses_and_revisits_specific_foundations(self):
        key = skill_key(2, "Compare Three-Digit")
        spec = CATALOG[key]
        learner = LearnerProfile()
        for i in range(30):
            observe(learner, key, now=1000 + i, representation=spec.representations[i % 2])
            if learner.progress(key).demonstrated(spec):
                break
        progress = learner.progress(key)
        self.assertEqual(progress.level, 3)
        self.assertTrue(progress.demonstrated(spec))
        due = progress.next_review
        observe(learner, key, now=due, retention=True)
        self.assertEqual(progress.retention_passes, 1)
        for i in range(2):
            observe(learner, key, assisted=True, now=due + i + 1)
        self.assertEqual(progress.level, 2)
        foundation = learner.prerequisite_for(spec)
        assert foundation is not None
        self.assertEqual(foundation.key, skill_key(2, "Place Value to 1000"))
        for i in range(16):
            observe(learner, foundation.key, now=due + 10 + i)
        self.assertTrue(learner.progress(foundation.key).demonstrated(foundation))
        foundation = learner.prerequisite_for(spec)
        assert foundation is not None
        self.assertEqual(foundation.key, skill_key(1, "Compare Two-Digit"))
        self.assertEqual(LearnerProfile.from_data(learner.to_data()).to_data(), learner.to_data())

    def test_three_digit_comparison_does_not_promote_using_legacy_question(self):
        key = skill_key(2, "Compare Three-Digit")
        learner = LearnerProfile()
        old = ma.generate_question(2, random.Random(1), "Compare Three-Digit", difficulty=1)
        old = replace(old, prompt="Which comparison is true for Rosie's numbers?", visual=(),
                      representation="text", structure="legacy", comparison=None)
        learner.record(key, "legacy", timestamp=999, prompt=old.prompt, solution=old.answer,
                       explanation=old.explanation, difficulty=1, representation=old.representation,
                       structure=old.structure, fingerprint=old.fingerprint, assisted=False, retention=False,
                       answer=old.answer, correct=True, seconds=1, finished=True)
        for i in range(5):
            observe(learner, key, now=1000 + i, representation=("numbers", "bundles")[i % 2])
        self.assertEqual(learner.progress(key).level, 1)
        observe(learner, key, now=1005, representation="bundles")
        self.assertEqual(learner.progress(key).level, 2)

    def test_three_digit_comparison_repeat_cannot_pass_delayed_review(self):
        key = skill_key(2, "Compare Three-Digit")
        spec = CATALOG[key]
        learner = LearnerProfile()
        for i in range(30):
            observe(learner, key, now=1000 + i, representation=spec.representations[i % 2])
            if learner.progress(key).demonstrated(spec):
                break
        progress = learner.progress(key)
        self.assertTrue(progress.demonstrated(spec))
        for seed in range(1000):
            original = ma.generate_question(2, random.Random(seed), spec.name, difficulty=3,
                                            representation="numbers")
            if not progress.has_seen(original.fingerprint, original.mathematical_key):
                break
        equivalent = ma.generate_question(2, random.Random(seed), spec.name, difficulty=3,
                                          representation="bundles")
        learner.record(key, "last", timestamp=1100, prompt=original.prompt, solution=original.answer,
                       explanation=original.explanation, difficulty=3, representation=original.representation,
                       structure=original.structure, fingerprint=original.fingerprint,
                       mathematical_key=original.mathematical_key, assisted=False, retention=False,
                       answer=original.answer, correct=True, seconds=1, finished=True)
        self.assertTrue(progress.demonstrated(spec))
        due = progress.next_review
        with patch.object(ma, "generate_question", return_value=equivalent):
            session = ma.MathSession(grade=2, learner=learner, wall_clock=lambda: due,
                                     selector=lambda grade, rng, now, recent: Selection(spec, "Delayed review"))
            self.assertFalse(session.retention_question)
            session.submit(equivalent.answer)
        self.assertEqual(progress.retention_checks, 0)
        self.assertEqual(progress.next_review, due + DAY)

    def test_three_digit_comparison_requires_both_representations_and_final_structures(self):
        key = skill_key(2, "Compare Three-Digit")
        spec = CATALOG[key]
        learner = LearnerProfile()
        for i in range(6):
            observe(learner, key, now=1000 + i, representation="numbers")
        self.assertEqual(learner.progress(key).level, 1)
        observe(learner, key, now=1006, representation="bundles")
        self.assertEqual(learner.progress(key).level, 2)
        for i in range(6):
            observe(learner, key, now=1010 + i, representation=spec.representations[i % 2])
        progress = learner.progress(key)
        self.assertEqual(progress.level, 3)

        def record_structure(structure, representation):
            question = next(
                item for seed in range(1000)
                if (item := ma.generate_question(2, random.Random(seed), spec.name, difficulty=3,
                                                 representation=representation)).structure == structure
                and not progress.has_seen(item.fingerprint, item.mathematical_key))
            learner.record(key, f"structure-{progress.questions}", timestamp=1100 + progress.questions,
                           prompt=question.prompt, solution=question.answer, explanation=question.explanation,
                           difficulty=3, representation=question.representation, structure=question.structure,
                           fingerprint=question.fingerprint, mathematical_key=question.mathematical_key,
                           assisted=False, retention=False, answer=question.answer, correct=True,
                           seconds=1, finished=True)

        for i in range(4):
            record_structure("ones", spec.representations[i % 2])
        self.assertFalse(progress.demonstrated(spec))
        record_structure("equal", "numbers")
        self.assertTrue(progress.demonstrated(spec))

    def test_three_digit_comparison_alternates_and_records_possible_errors(self):
        key = skill_key(2, "Compare Three-Digit")
        spec = CATALOG[key]
        learner = LearnerProfile()
        with patch.object(LearnerProfile, "select", return_value=Selection(spec, "Practice")):
            session = ma.MathSession(grade=2, seed=3, learner=learner)
            representations = []
            for _ in range(2):
                question = session.question
                representations.append(question.representation)
                wrong, tag = question.misconceptions[0]
                self.assertEqual(tag, "comparison_symbol_direction")
                self.assertEqual(session.submit(wrong), "retry")
                self.assertEqual(session.submit(question.answer), "correct")
                self.assertFalse(learner.progress(key).recent[-1].independent)
                session.next_question()
        self.assertEqual(set(representations), {"numbers", "bundles"})
        self.assertEqual(learner.progress(key).errors["comparison_symbol_direction"], 2)

    def test_kindergarten_group_comparison_variants_and_identities(self):
        key = skill_key(0, "Compare Groups")
        spec = CATALOG[key]
        seen_structures: set[str] = set()
        saw_empty = False
        for level in (1, 2, 3):
            for seed in range(300):
                picture = ma.generate_question(0, random.Random(seed), spec.name, difficulty=level,
                                               representation="pictures")
                numbers = ma.generate_question(0, random.Random(seed), spec.name, difficulty=level,
                                               representation="numbers")
                assert picture.comparison is not None
                a, b = picture.comparison
                self.assertEqual(numbers.comparison, (a, b))
                self.assertEqual(picture.mathematical_key, numbers.mathematical_key)
                self.assertEqual(picture.mathematical_key, replace(picture, comparison=(b, a)).mathematical_key)
                self.assertNotEqual(picture.fingerprint, numbers.fingerprint)
                self.assertEqual(picture.visual, ("compare", "egg", a, b))
                self.assertEqual(numbers.visual, ())
                self.assertTrue(0 <= a <= (5 if level == 1 else 10))
                self.assertTrue(0 <= b <= (5 if level == 1 else 10))
                if level < 3:
                    self.assertGreater(min(a, b), 0)
                    self.assertNotEqual(a, b)
                direction = picture.structure.split("_")[0]
                expected = ("same number" if a == b else
                            "left group" if (a > b) == (direction == "more") else "right group")
                self.assertEqual(picture.answer, expected)
                self.assertEqual(numbers.answer, expected)
                self.assertEqual(len(set(picture.choices)), 4)
                seen_structures.add(picture.structure)
                saw_empty |= min(a, b) == 0
        self.assertEqual(seen_structures, {"more_equal", "more_unequal", "fewer_equal", "fewer_unequal"})
        self.assertTrue(saw_empty)
        with self.assertRaises(ValueError):
            ma.generate_question(0, random.Random(1), spec.name, difficulty=4)
        with self.assertRaises(ValueError):
            ma.generate_question(0, random.Random(1), spec.name, representation="blocks")

    def test_group_comparison_adapts_and_routes_to_counting(self):
        key = skill_key(0, "Compare Groups")
        spec = CATALOG[key]
        learner = LearnerProfile()
        progress = learner.progress(key)
        for i in range(12):
            observe(learner, key, now=1000 + i, representation=spec.representations[i % 2])
        self.assertEqual(progress.level, 3)
        self.assertFalse(progress.demonstrated(spec))
        for i in range(4):
            observe(learner, key, now=1020 + i, representation=spec.representations[i % 2])
        self.assertTrue(progress.demonstrated(spec))
        due = progress.next_review
        observe(learner, key, now=due, retention=True)
        self.assertEqual(progress.retention_passes, 1)
        for i in range(2):
            observe(learner, key, assisted=True, now=due + i + 1)
        self.assertEqual(progress.level, 2)
        foundation = learner.prerequisite_for(spec)
        assert foundation is not None
        self.assertEqual(foundation.key, skill_key(0, "Count Objects"))
        self.assertEqual(learner.select(0, random.Random(1), due + 3, []).spec.key, foundation.key)
        restored = LearnerProfile.from_data(learner.to_data())
        self.assertEqual(restored.to_data(), learner.to_data())
        assisted = LearnerProfile()
        for i in range(10):
            observe(assisted, key, assisted=True, now=1000 + i)
        self.assertEqual(assisted.progress(key).level, 1)

    def test_group_comparison_requires_distinct_representation_and_structure_evidence(self):
        key = skill_key(0, "Compare Groups")
        spec = CATALOG[key]
        learner = LearnerProfile()
        progress = learner.progress(key)

        def record(question):
            learner.record(key, f"comparison:{progress.questions}", timestamp=1000 + progress.questions,
                           prompt=question.prompt, solution=question.answer, explanation=question.explanation,
                           difficulty=question.difficulty, representation=question.representation,
                           structure=question.structure, fingerprint=question.fingerprint,
                           mathematical_key=question.mathematical_key, assisted=False, retention=False,
                           answer=question.answer, correct=True, seconds=1, finished=True)

        def fresh(representation, structure=None):
            for seed in range(5000):
                question = ma.generate_question(0, random.Random(seed), spec.name, difficulty=progress.level,
                                                representation=representation)
                if (not progress.has_seen(question.fingerprint, question.mathematical_key)
                        and (structure is None or question.structure == structure)):
                    return question
            self.fail(f"No fresh {structure} example")

        for _ in range(6):
            record(fresh("pictures"))
        self.assertEqual(progress.level, 1)
        first = progress.recent[0]
        repeat = next(question for seed in range(1000)
                      if (question := ma.generate_question(0, random.Random(seed), spec.name,
                                                          difficulty=1, representation="numbers")).mathematical_key
                      == first.mathematical_key)
        record(repeat)
        self.assertEqual(progress.level, 1)
        record(fresh("numbers"))
        self.assertEqual(progress.level, 2)
        for i in range(6):
            record(fresh(spec.representations[i % 2]))
        self.assertEqual(progress.level, 3)
        for i in range(8):
            record(fresh(spec.representations[i % 2], "more_unequal"))
        self.assertFalse(progress.demonstrated(spec))
        record(fresh("pictures", "fewer_unequal"))
        self.assertFalse(progress.demonstrated(spec))
        record(fresh("numbers", "more_equal"))
        self.assertTrue(progress.demonstrated(spec))
        self.assertTrue(LearnerProfile.from_data(learner.to_data()).progress(key).demonstrated(spec))

    def test_group_comparison_repeated_fact_cannot_pass_review(self):
        key = skill_key(0, "Compare Groups")
        spec = CATALOG[key]
        learner = LearnerProfile()
        for i in range(16):
            observe(learner, key, now=1000 + i)
        progress = learner.progress(key)
        due = progress.next_review
        latest = progress.recent[-1]
        repeated = next(q for seed in range(1000) if (
            q := ma.generate_question(0, random.Random(seed), spec.name, difficulty=3,
                                      representation="numbers")).mathematical_key == latest.mathematical_key)
        with patch.object(ma, "generate_question", return_value=repeated):
            session = ma.MathSession(grade=0, learner=learner, wall_clock=lambda: due,
                                     selector=lambda grade, rng, now, recent: Selection(spec, "Delayed review"))
            self.assertFalse(session.retention_question)
            session.submit(repeated.answer)
        self.assertEqual(progress.retention_checks, 0)
        self.assertEqual(progress.next_review, due + DAY)

    def test_group_comparison_alternates_and_records_possible_errors(self):
        key = skill_key(0, "Compare Groups")
        spec = CATALOG[key]
        learner = LearnerProfile()
        with patch.object(LearnerProfile, "select", return_value=Selection(spec, "Practice")):
            session = ma.MathSession(grade=0, seed=3, learner=learner)
            representations: list[str] = []
            for _ in range(2):
                question = session.question
                representations.append(question.representation)
                wrong, tag = question.misconceptions[0]
                self.assertEqual(tag, "comparison_direction")
                self.assertIn("Count both groups", question.hint_for(wrong))
                self.assertEqual(session.submit(wrong), "retry")
                self.assertEqual(session.submit(question.answer), "correct")
                self.assertFalse(learner.progress(key).recent[-1].independent)
                session.next_question()
        self.assertEqual(set(representations), {"pictures", "numbers"})
        self.assertEqual(learner.progress(key).errors["comparison_direction"], 2)

    def test_all_place_value_levels_have_correct_grade_appropriate_solutions(self):
        for key in (skill_key(0, "Tens and Ones"), skill_key(1, "Tens and Ones"),
                    skill_key(2, "Place Value to 1000")):
            spec = CATALOG[key]
            for level in range(1, 4):
                for representation in spec.representations:
                    for seed in range(80):
                        q = ma.generate_question(spec.grade, random.Random(seed), spec.name,
                                                 difficulty=level, representation=representation)
                        if q.structure == "digit-value":
                            number = int(re.search(r"(?:In |show )(\d+)", q.prompt).group(1))
                            unit = next(value for place, value in (("hundreds", 100), ("tens", 10), ("ones", 1))
                                        if place + " place" in q.prompt)
                            expected = (number // unit % 10) * unit
                        elif q.visual:
                            expected = q.visual[1] * 10 + q.visual[2] + q.visual[3] * 100
                        else:
                            units = {"hundreds": 100, "tens": 10, "ones": 1}
                            expected = sum(int(count) * units[place] for count, place in
                                           re.findall(r"(\d+) (hundreds|tens|ones)", q.prompt))
                        self.assertTrue(ma.answers_match(q.answer, str(expected)), q)
                        self.assertEqual(sum(ma.answers_match(c, q.answer) for c in q.choices), 1)
                        self.assertEqual(len(set(q.choices)), 4)
                        self.assertLessEqual(len(q.prompt), 150)
                        for choice in q.choices:
                            self.assertLessEqual(int(choice), (100, 120, 1000)[spec.grade])
                            self.assertGreaterEqual(int(choice), 0)


class ArithmeticProgressionTests(unittest.TestCase):
    def test_arithmetic_promotion_requires_both_representations_without_help(self):
        for grade, name in PREREQUISITES:
            with self.subTest(grade=grade, skill=name):
                key = skill_key(grade, name)
                spec = CATALOG[key]
                learner = LearnerProfile()
                for i in range(6):
                    observe(learner, key, now=1000 + i, representation=spec.representations[0])
                self.assertEqual(learner.progress(key).level, 1)
                observe(learner, key, now=1006, assisted=True, representation=spec.representations[1])
                self.assertEqual(learner.progress(key).level, 1)
                for i in range(3):
                    observe(learner, key, now=1007 + i, representation=spec.representations[1])
                self.assertEqual(learner.progress(key).level, 2)

    def test_combined_arithmetic_readiness_requires_both_operations(self):
        for grade, name in ((0, "Fluency Within 5"), (1, "Add and Subtract 20"),
                            (2, "Add and Subtract 20")):
            with self.subTest(grade=grade, skill=name):
                key = skill_key(grade, name)
                spec = CATALOG[key]
                learner = LearnerProfile()
                for i in range(12):
                    observe(learner, key, now=1000 + i, representation=spec.representations[i % 2])
                progress = learner.progress(key)
                self.assertEqual(progress.level, 3)

                def add_fresh(operation, representation):
                    for seed in range(5000):
                        question = ma.generate_question(grade, random.Random(seed), name, difficulty=3,
                                                        representation=representation)
                        if question.structure.startswith(operation) and not progress.has_seen(
                                question.fingerprint, question.mathematical_key):
                            break
                    else:
                        self.fail(f"No fresh {operation} question")
                    learner.record(key, f"operation:{progress.questions}", timestamp=1100 + progress.questions,
                                   prompt=question.prompt, solution=question.answer, explanation=question.explanation,
                                   difficulty=3, representation=question.representation, structure=question.structure,
                                   fingerprint=question.fingerprint, mathematical_key=question.mathematical_key,
                                   assisted=False, retention=False, answer=question.answer, correct=True,
                                   seconds=1, finished=True)

                for i in range(8):
                    add_fresh("join-", spec.representations[i % 2])
                self.assertFalse(progress.demonstrated(spec))
                add_fresh("take-", spec.representations[0])
                self.assertTrue(progress.demonstrated(spec))

    def test_equations_stories_and_visuals_agree_at_every_authored_level(self):
        boundaries = set()
        for grade, name in PREREQUISITES:
            spec = CATALOG[skill_key(grade, name)]
            for level in range(1, 4):
                for seed in range(100):
                    equation = ma.generate_question(grade, random.Random(seed), name,
                                                    difficulty=level, representation="equations")
                    left, right = equation.prompt.split(": ")[1].split(" = ")
                    expression, total = (left, right) if " + " in left or " - " in left else (right, left)
                    first, operation, second = expression.split()
                    missing = level == 3 and (grade == 0 or (grade == 2 and name == "Add and Subtract 20"))
                    self.assertEqual(second == "?", missing, equation)
                    self.assertEqual(total == "?", not missing, equation)
                    a, b, result = (int(equation.answer if token == "?" else token)
                                    for token in (first, second, total))
                    self.assertEqual(a - b if operation == "-" else a + b, result, equation)
                    whole = a if operation == "-" else result
                    if "100" in name:
                        self.assertTrue(10 <= a <= 100 and 10 <= b <= 100)
                        self.assertLessEqual(whole, 100)
                        if level == 1:
                            self.assertEqual((a % 10, b % 10), (0, 0))
                        else:
                            regroup = a % 10 < b % 10 if operation == "-" else a % 10 + b % 10 >= 10
                            self.assertEqual(regroup, level == 3, equation)
                    elif grade == 0:
                        limit = ((3, 5, 5) if name == "Fluency Within 5" else (5, 10, 10))[level - 1]
                        self.assertLessEqual(whole, limit)
                        if a == 0 or b == 0 or result == 0:
                            boundaries.add((name, level, operation))
                    elif level == 1:
                        self.assertLessEqual(whole, 10)
                    else:
                        self.assertTrue(10 < whole <= 20, equation)
                        crosses = a % 10 < b if operation == "-" else a < 10
                        self.assertEqual(crosses, grade == 2 or level == 3, equation)
                    picture = ma.generate_question(grade, random.Random(seed), name,
                                                   difficulty=level, representation=spec.representations[0])
                    self.assertEqual(picture.answer, equation.answer)
                    self.assertEqual(picture.standard, ma.GRADE_STANDARDS[grade][name])
                    if "100" in name:
                        self.assertEqual(picture.visual, ("blocks", a // 10 % 10, a % 10, a // 100))
                        self.assertEqual(list(map(int, re.findall(r"\d+", picture.prompt))), [a, b, a])
                    elif missing:
                        self.assertEqual(picture.visual, ("count", "star", whole) if whole else ("tenframe", 0))
                        self.assertEqual(list(map(int, re.findall(r"\d+", picture.prompt))),
                                         [a, result] if operation == "-" else [result, a])
                    else:
                        self.assertEqual(picture.visual, ("take" if operation == "-" else "add", "star", a, b)
                                         if whole else ("tenframe", 0))
                        self.assertEqual(list(map(int, re.findall(r"\d+", picture.prompt))), [a, b])
                    for question in (equation, picture):
                        limit = 100 if "100" in name else 5 if name == "Fluency Within 5" else 10 if grade == 0 else 20
                        self.assertEqual(len(set(question.choices)), 4)
                        self.assertEqual(sum(ma.answers_match(c, question.answer) for c in question.choices), 1)
                        self.assertTrue(all(0 <= int(c) <= limit for c in question.choices), question)
                        self.assertLessEqual(len(question.prompt), 150)
                        self.assertLessEqual(len(question.explanation), 110)
                        self.assertLessEqual(len(question.hint), 90)
        for name in ("Add Within 10", "Subtract Within 10", "Fluency Within 5"):
            for level in (1, 2, 3):
                self.assertTrue(any(n == name and d == level for n, d, _ in boundaries))

    def test_only_unambiguous_authored_wrong_values_receive_error_tags(self):
        seen = set()
        for grade, name in PREREQUISITES:
            for level in (1, 2, 3):
                for seed in range(60):
                    question = ma.generate_question(grade, random.Random(seed), name,
                                                    difficulty=level, representation="equations")
                    left, right = question.prompt.split(": ")[1].split(" = ")
                    expression, total = (left, right) if " + " in left or " - " in left else (right, left)
                    first, operation, second = expression.split()
                    a, b, result = (int(question.answer if token == "?" else token)
                                    for token in (first, second, total))
                    if second == "?":
                        candidates = [(a, "part_whole_confusion"), (result, "part_whole_confusion")]
                    else:
                        candidates = [(a + b if operation == "-" else abs(a - b), "opposite_operation"),
                                      (a, "ignored_change")]
                        if "100" in name and level == 3:
                            candidates.extend([(result + 10, "regrouping"),
                                               ((a // 10 - b // 10) * 10 + abs(a % 10 - b % 10), "regrouping")]
                                              if operation == "-" else [(result - 10, "regrouping")])
                    for choice in question.choices:
                        categories = {tag for value, tag in candidates if value == int(choice)}
                        tag = dict(question.misconceptions).get(choice)
                        if tag:
                            self.assertEqual(categories, {tag}, question)
                            self.assertNotEqual(choice, question.answer)
                            self.assertNotEqual(question.hint_for(choice), question.hint)
                            seen.add(tag)
                        elif len(categories) > 1:
                            self.assertEqual(question.hint_for(choice), question.hint)
                    self.assertEqual(question.hint_for(question.answer), question.hint)
        self.assertEqual(seen, {"part_whole_confusion", "opposite_operation", "ignored_change", "regrouping"})

    def test_each_arithmetic_skill_promotes_requires_top_level_evidence_and_reviews_later(self):
        for grade, name in PREREQUISITES:
            with self.subTest(grade=grade, skill=name):
                key = skill_key(grade, name)
                spec = CATALOG[key]
                learner = LearnerProfile()
                progress = learner.progress(key)
                for i in range(12):
                    observe(learner, key, now=1000 + i, representation=spec.representations[i % 2])
                self.assertEqual(progress.level, 3)
                self.assertFalse(progress.demonstrated(CATALOG[key]))
                for i in range(4):
                    observe(learner, key, now=1020 + i, representation=spec.representations[i % 2])
                self.assertTrue(progress.demonstrated(CATALOG[key]))
                self.assertFalse(progress.is_retention(CATALOG[key], 1030))
                due = progress.next_review
                self.assertTrue(progress.is_retention(CATALOG[key], due))
                observe(learner, key, now=due, retention=True)
                self.assertEqual(progress.retention_passes, 1)
                for i in range(2):
                    observe(learner, key, assisted=True, now=due + i + 1)
                self.assertEqual(progress.level, 2)
                self.assertFalse(progress.demonstrated(CATALOG[key]))
                restored = LearnerProfile.from_data(learner.to_data())
                self.assertEqual(restored.to_data(), learner.to_data())

    def test_arithmetic_struggle_returns_to_a_foundation_in_the_same_story_world(self):
        learner = LearnerProfile()
        key = skill_key(2, "Subtract Within 100")
        for i in range(3):
            observe(learner, key, correct=False, now=1000 + i)
        session = ma.MathSession(grade=2, seed=3, learner=learner, wall_clock=lambda: 1004)
        foundation = skill_key(1, "Add and Subtract 20")
        self.assertEqual(skill_key(session.question.grade, session.question.skill), foundation)
        self.assertIn("Foundation", session.selection_reason)
        self.assertEqual(session.world["id"], ma.WORLDS[2]["id"])
        session.submit(session.question.answer)
        self.assertEqual(learner.progress(foundation).questions, 1)
        self.assertEqual(learner.progress(key).questions, 3)
        report = next(row for row in learner.report(2, 1004) if row["spec"].key == key)
        self.assertIn("Grade 1", report["recommendation"])
        selected = learner.select(2, random.Random(1), 1004, [key, foundation])
        self.assertNotIn(selected.spec.key, (key, foundation))

    def test_arithmetic_sessions_switch_representations_and_preserve_tagged_misses(self):
        key = skill_key(2, "Subtract Within 100")
        spec = CATALOG[key]
        learner = LearnerProfile()
        for i in range(12):
            observe(learner, key, now=1000 + i, representation=spec.representations[i % 2])
        with patch.object(LearnerProfile, "select", return_value=Selection(spec, "Supported practice")):
            session = ma.MathSession(grade=2, seed=8, learner=learner)
            representations, fingerprints = set(), set()
            for _ in range(2):
                question = session.question
                self.assertNotIn(question.fingerprint, fingerprints)
                fingerprints.add(question.fingerprint)
                representations.add(question.representation)
                choice, tag = next((c, t) for c, t in question.misconceptions if c in question.choices)
                self.assertEqual(session.submit(choice), "retry")
                self.assertEqual(session.submit(question.answer), "correct")
                self.assertEqual(learner.progress(key).recent[-1].responses[0].misconception, tag)
                session.next_question()
        self.assertEqual(representations, {"blocks", "equations"})
        self.assertEqual(learner.progress(key).level, 2)
        restored = LearnerProfile.from_data(learner.to_data())
        self.assertEqual(restored.progress(key).errors, learner.progress(key).errors)
        self.assertFalse(restored.progress(key).recent[-1].independent)


if __name__ == "__main__":
    unittest.main()
