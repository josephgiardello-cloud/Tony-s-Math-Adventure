"""Validate the independent standards audit and render its reproducible report.

Run ``python -m curriculum.audit`` to print the report, or supply ``--output``.
This module does not interpret catalog tags as proof of standards completion.
"""
from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Iterable, TypeGuard

from . import CURRICULUM
from .extension_scope import ACCESS_POLICY, ALGEBRA_I, ENRICHMENT
from .standards import (
    APPENDIX_SOURCE, CONTENT_PAGES, CONTENT_SOURCE, GIFTED_SOURCE,
    LEAF_STANDARDS, MATHEMATICAL_PRACTICES, STANDARD_BY_ID, STANDARDS,
)


ROOT = Path(__file__).resolve().parent.parent
AUDIT_FILES = ("coverage_0_2.json", "coverage_3_5.json", "coverage_6_8.json")


@dataclass(frozen=True)
class AuditEntry:
    id: str
    expectation: str
    practice_skills: tuple[str, ...]
    evidence: tuple[str, ...]
    gap: str


def _is_list(value: object) -> TypeGuard[list[object]]:
    return isinstance(value, list)


def _is_mapping(value: object) -> TypeGuard[dict[object, object]]:
    return isinstance(value, dict)


def _text(value: object, field: str, identifier: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{identifier}: {field} must be nonempty text")
    return value


def _strings(value: object, field: str, identifier: str) -> tuple[str, ...]:
    if not _is_list(value):
        raise ValueError(f"{identifier}: {field} must be a list of nonempty strings")
    result = tuple(_text(item, field, identifier) for item in value)
    if len(set(result)) != len(result):
        raise ValueError(f"{identifier}: duplicate {field}")
    return result


def validate_audit(rows: Iterable[object], root: Path = ROOT) -> tuple[AuditEntry, ...]:
    """Reject incomplete inventories, invalid mappings and stale evidence references."""
    expected = {standard.id for standard in LEAF_STANDARDS}
    skills = {f"{grade}:{skill.name}": grade
              for grade, catalog in enumerate(CURRICULUM) for skill in catalog}
    fields = {"id", "expectation", "practice_skills", "evidence", "gap"}
    entries: dict[str, AuditEntry] = {}
    symbols: dict[Path, set[str]] = {}
    root = root.resolve()
    for row in rows:
        if not _is_mapping(row) or set(row) != fields:
            raise ValueError("Each audit row must have exactly the documented fields")
        identifier = row["id"]
        if not isinstance(identifier, str) or identifier not in expected:
            raise ValueError(f"Unknown or non-leaf audit ID: {identifier!r}")
        if identifier in entries:
            raise ValueError(f"Duplicate audit ID: {identifier}")
        expectation = _text(row["expectation"], "expectation", identifier)
        gap = _text(row["gap"], "gap", identifier)
        mapped = _strings(row["practice_skills"], "practice_skills", identifier)
        evidence = _strings(row["evidence"], "evidence", identifier)
        for key in mapped:
            if key not in skills or skills[key] != STANDARD_BY_ID[identifier].grade:
                raise ValueError(f"{identifier}: unknown or wrong-grade skill {key!r}")
        if mapped and not evidence:
            raise ValueError(f"{identifier}: practice mapping requires source evidence")
        for citation in evidence:
            relative, separator, symbol = citation.rpartition(":")
            path = (root / relative.replace("\\", "/")).resolve()
            if not separator or not symbol or not path.is_relative_to(root) or not path.is_file():
                raise ValueError(f"{identifier}: invalid evidence reference {citation!r}")
            if path not in symbols:
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
                symbols[path] = {
                    node.name for node in ast.walk(tree)
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                }
            if symbol not in symbols[path]:
                raise ValueError(f"{identifier}: missing evidence symbol {citation!r}")
        entries[identifier] = AuditEntry(
            identifier, expectation, mapped, evidence, gap)
    missing = expected - entries.keys()
    if missing:
        raise ValueError("Missing audit IDs: " + ", ".join(sorted(missing)))
    return tuple(entries[standard.id] for standard in LEAF_STANDARDS)


def load_audit(directory: Path | None = None) -> tuple[AuditEntry, ...]:
    directory = Path(__file__).parent if directory is None else directory
    rows: list[object] = []
    for name in AUDIT_FILES:
        data: object = json.loads((directory / name).read_text(encoding="utf-8"))
        if not _is_list(data):
            raise ValueError(f"{name}: audit must be a JSON list")
        rows.extend(data)
    return validate_audit(rows)


def parent_status(identifier: str, entries: Iterable[AuditEntry]) -> str:
    """Roll up all children, never promoting a parent from one matching skill tag."""
    if identifier not in STANDARD_BY_ID:
        raise ValueError(f"Unknown standard: {identifier}")
    required = {standard.id for standard in LEAF_STANDARDS
                if standard.id == identifier or standard.parent == identifier}
    mapped = {entry.id: entry for entry in entries}
    if not required <= mapped.keys():
        raise ValueError(f"Incomplete evidence for {identifier}")
    return ("partial supporting practice" if any(mapped[key].practice_skills for key in required)
            else "no mapped independent practice")


PRACTICE_GAPS = {
    "MP.1": "Retries and hints support persistence, but no scored planning, monitoring, or strategy revision is elicited.",
    "MP.2": "Some story quantities and diagrams are supplied; independently abstracting and interpreting a model is not assessed.",
    "MP.3": "Worked explanations are supplied. Learner arguments, peer-argument critique, and counterexample rubrics are absent.",
    "MP.4": "A story wrapper is not a learner-built model. Assumptions, model revision, and limitations are not assessed.",
    "MP.5": "Blocks and fraction tools exist for selected skills; independent strategic tool choice and justification are not assessed.",
    "MP.6": "Answer choices supply notation and units. Independent precise communication and suitable precision are not assessed.",
    "MP.7": "Place-value trades and some patterns illustrate structure, but independent structural explanations are not assessed.",
    "MP.8": "Repeated templates do not assess learner-generated generalizations or checking a general rule against new cases.",
}


def _cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def render_report(entries: tuple[AuditEntry, ...]) -> str:
    entries = validate_audit([
        {"id": e.id, "expectation": e.expectation, "practice_skills": list(e.practice_skills),
         "evidence": list(e.evidence), "gap": e.gap} for e in entries
    ])
    lines = [
        "# Full K-8 curriculum audit and extension scope",
        "",
        "**Result: no grade is currently a complete curriculum. The gifted/enrichment and Algebra I "
        "sections below are scoped targets, not implemented programs.**",
        "",
        "## Baseline and method",
        "",
        "The United States has no single mandatory national mathematics curriculum. This audit uses "
        "the requested Common Core State Standards for Mathematics (CCSS-M), not a claim about every "
        "state's additions or local course requirements. Expectations below are original paraphrases; "
        "the linked primary source controls mathematical wording, examples, restrictions, and footnotes.",
        "",
        f"- [CCSS-M content and Mathematical Practices]({CONTENT_SOURCE}); practices on PDF pages 6-8.",
        f"- [Original CCSSI Appendix A, traditional Algebra I pathway]({APPENDIX_SOURCE}), PDF pages 15-26.",
        f"- [NAGC 2019 Pre-K-Grade 12 Gifted Programming Standards]({GIFTED_SOURCE}); "
        "programming guidance, not a separate national gifted-math syllabus or product certification.",
        "",
        "The independent denominator contains **229 numbered K-8 standards and 287 leaf expectations** "
        "(317 identifiers including lettered children). A parent with children is audited through every "
        "child, not counted again as a leaf. The accessible source prints 1.OA.B.3 with a zero in OA; "
        "the registry normalizes that typographical error to the canonical letter O.",
        "",
        "Each leaf has a requirement, actual supporting activities, source-symbol references, and a "
        "specific gap. A mapping is partial supporting practice only, not a completion percentage. "
        "Evidence references are statically checked for existing files and symbols; that catches stale "
        "references, not mathematical correctness. Human content review and runtime tests remain necessary.",
        "",
        "A complete claim additionally requires accurate content across the required range, a discover/"
        "demonstrate/guided/independent/application/retention sequence, appropriate response modes, "
        "independent outcomes and misconception checks, and grade-appropriate Mathematical Practice "
        "evidence. The JSON deliberately has no editable 'complete' flag that tags could falsely satisfy.",
        "",
        "## Grade inventory",
        "",
        "| Grade | Numbered standards | Leaf expectations | Partial-practice leaves | No mapped independent practice | Complete curriculum |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for grade in range(9):
        subset = [entry for entry in entries if STANDARD_BY_ID[entry.id].grade == grade]
        parents = sum(s.grade == grade and s.parent is None for s in STANDARDS)
        partial = sum(bool(entry.practice_skills) for entry in subset)
        lines.append(f"| {'K' if grade == 0 else grade} | {parents} | {len(subset)} | "
                     f"{partial} | {len(subset) - partial} | No |")
    lines += [
        "",
        "All nine grades lack complete independently assessed instructional sequences. Existing K-2 "
        "place-value and selected Grade 1-2 arithmetic lessons are genuine but narrow pilots. Their "
        "guided construction is not an independently assessed construction task. The fraction workshop "
        "is exploration within one whole, not a complete fraction curriculum. Adaptive readiness is a "
        "heuristic for a skill entry, not proof of fulfilling every clause of its standard.",
        "",
        "## Mathematical Practices: audited in every grade",
        "",
        "For **each grade K, 1, 2, 3, 4, 5, 6, 7, and 8**, none of the eight practices currently has "
        "an explicit independently scored, grade-specific performance rubric. Thus all 72 grade/practice "
        "pairs remain incomplete. The following shared findings apply to every grade; the enrichment "
        "targets below illustrate age-specific work that could supply some of the missing evidence.",
        "",
        "| Practice | Required behavior (paraphrase) | Current gap in each grade |",
        "| --- | --- | --- |",
    ]
    for key, expectation in MATHEMATICAL_PRACTICES.items():
        lines.append(f"| {key} | {expectation} | {PRACTICE_GAPS[key]} |")
    lines += [
        "",
        "## Gifted/enrichment segment: target scope, not playable content",
        "",
        ACCESS_POLICY,
        "",
        "Depth means justification, nonroutine constraints, multiple representations, generalization, "
        "counterexamples, and transfer, not merely larger numbers. Each target still needs authored "
        "instruction, accessible interactions, feedback, independent assessment, and delayed checks. "
        "The following nine targets are examples for the segment, not a complete gifted curriculum.",
        "",
        "| Grade | Investigation | CCSS content | Practices | Required student evidence |",
        "| --- | --- | --- | --- | --- |",
    ]
    for target in ENRICHMENT:
        lines.append(f"| {'K' if target.grade == 0 else target.grade} | "
                     f"**{target.title}** {target.task} | {', '.join(target.standards)} | "
                     f"{', '.join(target.practices)} | {target.evidence_required} |")
    lines += [
        "",
        "### Optional acceleration through Algebra I",
        "",
        "Appendix A is a model course pathway, not a federal mandate. These five units retain the "
        "original pathway's restrictions; a listed high-school standard does not assign all its content "
        "to this course. IDs use Appendix A's notation, distinct from the K-8 registry. Every unit is "
        "**not implemented**: Grade 8 precursors are not an Algebra I course. All eight Mathematical "
        "Practices must recur in its eventual instruction and assessment.",
        "",
    ]
    for index, unit in enumerate(ALGEBRA_I, 1):
        lines += [
            f"#### Unit {index}: {unit.title}",
            "",
            f"Source PDF pages {unit.pages[0]}-{unit.pages[1]}. Status: **not implemented**.",
            "",
            f"Standards: {', '.join(unit.standards)}.",
            "",
            unit.restrictions,
            "",
        ]
    lines += [
        "### Gifted-programming audit boundary",
        "",
        "NAGC guidance calls for differentiated, coherent, challenging content and varied assessment, "
        "including performance and product evidence; both enrichment and acceleration are appropriate "
        "options. The current multiple-choice-centered evidence is insufficient. Individual needs, "
        "culturally responsive access, learner reflection, social-emotional support, and family "
        "communication also need deliberate design. A game cannot establish a school's identification "
        "quality, educator professional learning, or program effectiveness. No NAGC compliance, gifted "
        "identification, or accredited course claim is made.",
        "",
        "## Standard-by-standard findings",
        "",
        "No mapped independent practice means no adequate catalog activity was identified, even when "
        "a passive explanation or related tool exists. Some related activities are intentionally mapped "
        "across tags within the same grade. Every listed gap is additional to the shared instructional "
        "and Mathematical Practice gaps above.",
        "",
    ]
    for grade in range(9):
        first, last = CONTENT_PAGES[grade]
        lines += [
            f"### Grade {'K' if grade == 0 else grade}",
            "",
            f"Source: [CCSS-M PDF pages {first}-{last}]({CONTENT_SOURCE}#page={first}).",
            "",
            "| Standard | Expected mathematics | Existing partial practice | Specific missing evidence/content | Source references |",
            "| --- | --- | --- | --- | --- |",
        ]
        for entry in entries:
            if STANDARD_BY_ID[entry.id].grade != grade:
                continue
            source = STANDARD_BY_ID[entry.id].source_url
            practice = ", ".join(entry.practice_skills) or "**None mapped**"
            references = "; ".join(f"`{reference}`" for reference in entry.evidence) or "No supporting activity"
            lines.append(f"| [{entry.id}]({source}) | {_cell(entry.expectation)} | "
                         f"{_cell(practice)} | {_cell(entry.gap)} | {references} |")
        lines.append("")
    lines += [
        "## Completion work still required",
        "",
        "Two degenerate activities identified during this audit have been corrected: Kindergarten "
        "Flat or Solid now includes both kinds, and Grade 5 decimal place values vary across seven "
        "places including zero digits. These repairs do not close the broader standards or instruction gaps.",
        "",
        "1. Repair narrow or degenerate generators and fill entirely missing mathematical expectations. "
        "Examples include Grade 2 operations within 1,000, Grade 5 adjacent-place reasoning, Grade 6 "
        "histograms/box plots, and Grade 8 proof and converse reasoning.",
        "2. Author the six instructional stages for every skill, with full ranges, multiple contexts, "
        "alternative representations, misconception feedback, and independent constructed-response "
        "checks where the standard requires making, drawing, explaining, or proving.",
        "3. Add explicit grade-level performance rubrics for all eight Mathematical Practices; do not "
        "award them automatically from tool use, attempts, or story participation.",
        "4. Implement and validate the open enrichment investigations and the five-unit Algebra I "
        "course rather than relabeling ordinary practice as gifted content.",
        "5. Review the completed instruction and assessments with qualified mathematics educators, "
        "test accessibility and grade appropriateness, and check retention and transfer before any "
        "complete-curriculum claim.",
        "",
        "## Reproducing this audit",
        "",
        "Run `python -m curriculum.audit --output CURRICULUM_AUDIT.md` from the repository root. "
        "The command validates exact leaf coverage, unique IDs, same-grade stable skill keys, required "
        "text fields, and source references before writing. Run "
        "`python -m unittest discover -s tests -p test_curriculum_audit.py` for regression checks. "
        "Review and update the underlying coverage JSON when generators or instructional content change.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write the validated Markdown report to this path")
    args = parser.parse_args()
    report = render_report(load_audit())
    if args.output is None:
        print(report)
    else:
        args.output.write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
