import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from curriculum import CURRICULUM
from curriculum.audit import AUDIT_FILES, ROOT, load_audit, parent_status, render_report, validate_audit
from curriculum.extension_scope import ENRICHMENT
from curriculum.standards import LEAF_STANDARDS, MATHEMATICAL_PRACTICES, STANDARD_BY_ID, STANDARDS


class CurriculumAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        for name in AUDIT_FILES:
            cls.rows.extend(json.loads((ROOT / "curriculum" / name).read_text(encoding="utf-8")))
        cls.entries = load_audit()

    def test_denominator_matches_published_grade_inventory_and_real_tags(self):
        self.assertEqual(len(STANDARDS), 317)
        self.assertEqual(sum(s.parent is None for s in STANDARDS), 229)
        self.assertEqual([sum(s.grade == g for s in LEAF_STANDARDS) for g in range(9)],
                         [24, 23, 27, 33, 34, 34, 42, 37, 33])
        self.assertEqual(len({s.id for s in STANDARDS}), len(STANDARDS))
        for catalog in CURRICULUM:
            for skill in catalog:
                self.assertIn(skill.standard, STANDARD_BY_ID)

    def test_kindergarten_attribute_and_comparison_mappings_are_distinct(self):
        entries = {entry.id: entry for entry in self.entries}
        self.assertFalse(entries["K.MD.A.1"].practice_skills)
        self.assertIn("0:Compare Lengths", entries["K.MD.A.2"].practice_skills)

    def test_grade_two_new_practice_is_mapped_without_claiming_completeness(self):
        entries = {entry.id: entry for entry in self.entries}
        self.assertIn("2:Compare Unit Sizes", entries["2.MD.A.2"].practice_skills)
        self.assertIn("2:Add and Subtract to 1000", entries["2.NBT.B.7"].practice_skills)
        self.assertEqual(parent_status("2.MD.A.2", self.entries), "partial supporting practice")
        self.assertEqual(parent_status("2.NBT.B.7", self.entries), "partial supporting practice")

    def test_missing_duplicate_parent_and_unknown_ids_are_rejected(self):
        for rows, message in (
            (self.rows[:-1], "Missing audit IDs"),
            (self.rows + [self.rows[0]], "Duplicate audit ID"),
            ([dict(self.rows[0], id="K.CC.B.4")] + self.rows[1:], "non-leaf"),
            ([dict(self.rows[0], id="9.OA.A.1")] + self.rows[1:], "Unknown"),
        ):
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    validate_audit(rows)

    def test_stale_mappings_empty_gaps_and_invalid_evidence_are_rejected(self):
        mutations = (
            {"practice_skills": ["1:Tens and Ones"]},
            {"practice_skills": ["0:Not a real skill"]},
            {"gap": " "},
            {"expectation": ""},
            {"evidence": []},
            {"evidence": ["curriculum\\grade_k.py:missing_symbol"]},
            {"evidence": ["..\\outside.py:escape"]},
            {"practice_skills": "0:Count by Tens"},
            {"complete": True},
        )
        for changes in mutations:
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    validate_audit([dict(self.rows[0], **changes)] + self.rows[1:])

    def test_parent_requires_every_child_and_never_promotes_a_partial_mapping(self):
        children = [e for e in self.entries if e.id.startswith("K.CC.B.4")]
        self.assertEqual(parent_status("K.CC.B.4", children), "partial supporting practice")
        with self.assertRaisesRegex(ValueError, "Incomplete evidence"):
            parent_status("K.CC.B.4", children[:-1])
        self.assertEqual(parent_status("K.G.B.5", self.entries), "no mapped independent practice")
        with self.assertRaises(ValueError):
            parent_status("missing", self.entries)

    def test_report_contains_every_leaf_and_conservative_extension_status(self):
        report = render_report(self.entries)
        self.assertEqual((ROOT / "CURRICULUM_AUDIT.md").read_text(encoding="utf-8"), report)
        for standard in LEAF_STANDARDS:
            self.assertEqual(report.count(f"| [{standard.id}]("), 1)
        self.assertIn("no grade is currently a complete curriculum", report)
        self.assertIn("all 72 grade/practice", report)
        self.assertEqual(report.count("Status: **introductory lessons implemented; scope partial**"), 5)
        self.assertNotIn("not playable content", report)
        self.assertIn("Academy assessment and current limit", report)
        self.assertEqual({target.grade for target in ENRICHMENT}, set(range(9)))
        for target in ENRICHMENT:
            for standard in target.standards:
                self.assertEqual(STANDARD_BY_ID[standard].grade, target.grade)
            self.assertTrue(set(target.practices) <= MATHEMATICAL_PRACTICES.keys())


if __name__ == "__main__":
    unittest.main()
