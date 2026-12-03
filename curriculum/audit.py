"""Validate the independent standards audit and render its reproducible report.

Run ``python -m curriculum.audit`` to print the report, or supply ``--output``.
This module does not interpret catalog tags as proof of standards completion.
"""
from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
from typing import Iterable, TypeGuard

from . import CURRICULUM
from .course import TASK_STAGES, load_course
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
    "MP.1": "Staged tasks, retries and revision exist; explicit grade-specific planning, monitoring and strategy-revision rubrics remain incomplete.",
    "MP.2": "Authored tasks connect story quantities, numeric models and diagrams; unrestricted abstraction and interpretation are not assessed.",
    "MP.3": "Scaffolded argument ordering and critique now exist; unrestricted arguments and comprehensive grade-specific rubrics are not assessed.",
    "MP.4": "Constrained models and transfer questions exist; arbitrary learner-built models, assumptions and limitations lack comprehensive rubrics.",
    "MP.5": "Construction tools exist, but the task usually assigns the tool; independently choosing and justifying a suitable tool is not assessed.",
    "MP.6": "Learners enter numbers and text instead of only selecting answers; precision and communication across contexts remain constrained.",
    "MP.7": "Structure is practiced through place value, geometric constraints and reasoning cards; unrestricted structural explanations remain unassessed.",
    "MP.8": "Sequences and finite rule checks are available; independently generating and defending general rules is not comprehensively assessed.",
}


def _cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def render_report(entries: tuple[AuditEntry, ...]) -> str:
    from .assessments import SCOPES, binding_for, parameter_pool

    entries = validate_audit([
        {"id": e.id, "expectation": e.expectation, "practice_skills": list(e.practice_skills),
         "evidence": list(e.evidence), "gap": e.gap} for e in entries
    ])
    course = load_course()
    course_by_id = {lesson.id: lesson for lesson in course}
    lines = [
        "# Full K-8 curriculum audit and extension scope",
        "",
        "**Result: no grade is currently a complete curriculum. A playable authored course now has "
        "lessons for all 287 K-8 leaf expectations, nine enrichment investigations and 60 Algebra I "
        "targets. Lesson presence is not proof that every clause or Mathematical Practice is fulfilled.**",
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
        "The original practice mappings below audit the legacy question catalog. The new Academy is "
        "reported separately for each expectation so that a legacy gap is not mistaken for a claim "
        "that a newly implemented tool is absent. Each course lesson contains original instruction, "
        "a worked example, and distinct guided, independent, application and retention tasks. "
        "All assessment is in-game; no adult review or external worksheet is required. Each lesson "
        "retains an explicit scope note rather than treating an introductory example as full coverage.",
        "",
        f"A fresh-assessment pilot covers **{sum(binding_for(lesson) is not None for lesson in course)} lessons** "
        "across K-8 and Algebra I. Independent, application and retention forms share finite per-lesson "
        "exposure history; the other lessons remain authored-only. New parameters and first responses "
        "are saved separately from repeats, with exact independent answer checks in `curriculum.quality`. "
        "This does not establish full standards coverage, instructional quality or learning outcomes. "
        "Authored examples remain accessible; the per-leaf notes distinguish their limits from fresh scope.",
        "The Grade 3 and 4 equivalent-fractions pilots include independent construction of a specified "
        "amount on two same-sized strips with fixed partitions and left-aligned painting, an application task "
        "orders supplied explanation steps, and retention asks "
        "the learner to write a fraction with a different supported denominator. It does not assess "
        "choosing a strip partition or unrestricted explanations. "
        "The five Grade 3 parameter forms cover only three source amounts; the 20 Grade 4 forms "
        "cover ten. Forms with the same source amount share exposure across stages.",
        "A separate Grade 3 fraction-location pilot asks learners to choose 2, 3, 4, 6 or 8 equal "
        "number-line intervals per whole and place an exact point. More than one supported partition "
        "can be correct; this does not assess drawing intervals or explaining the choice.",
        "A preliminary Grade 3 fraction inventory records intended prerequisites, representations "
        "and misconception labels. These static entries are not verified against every runtime graph "
        "edge or response mode and do not implement diagnostics, remediation or difficulty adaptation.",
        "The Grade 5 fractional-area pilot adds independent construction of two overlapping proper-fraction "
        "bands on a prepartitioned square whole. Application and retention still ask about described square "
        "tiles; the pilot does not assess creating partitions or unrestricted explanations.",
        "",
        "A complete claim additionally requires accurate content across the required range, a discover/"
        "demonstrate/guided/independent/application/retention sequence, appropriate response modes, "
        "independent outcomes and misconception checks, and grade-appropriate Mathematical Practice "
        "evidence. The JSON deliberately has no editable 'complete' flag that tags could falsely satisfy.",
        "",
        "## Grade 4-5 fraction instructional review",
        "",
        "This content review inspected the teaching, worked example and guided, independent, application "
        "and retention tasks in the core `4.NF` and `5.NF` lessons, plus the relevant fresh-assessment "
        "bindings. It is an engineering review, not certification by an educator or evidence of student "
        "learning. The table describes authored tasks unless a fresh task is identified explicitly; "
        "an application stage name does not guarantee a new real-world context.",
        "",
        "| Lesson(s) | Instruction and worked example | Guided / independent / application review and remaining gap |",
        "| --- | --- | --- |",
        "| 4.NF.A.1 | The worked 3/5 = 6/10 example explains equal repartitioning; the teaching is generic. | All three authored tasks complete numerators without a story. Fresh independent builds paired strips and application orders supplied reasoning steps; neither is an unrestricted explanation. |",
        "| 4.NF.A.2 | Explains a common unit, a half benchmark and 2/3 versus 5/6 using twelfths. | Guided and independent compare unlike fractions; application compares ribbon lengths. Answers are symbols, not justifications or learner-built models. |",
        "| 4.NF.B.3a | The worked strip joins sixths; generic teaching does not explicitly explain both operations. | Guided joins oats, independent removes ribbon, and application joins sixths on a strip. Fresh forms include ribbon stories but do not assess a constructed explanation. |",
        "| 4.NF.B.3b | Worked 5/8 decomposes in two ways; teaching is generic. | All three tasks fill a missing numerator in a supplied split; none asks the learner to create multiple decompositions or a model. |",
        "| 4.NF.B.3c | The worked example combines whole parts and thirds; teaching is generic. | Guided adds and independent subtracts mixed numbers; application is another bare calculation. Regrouping appears in retention, not the worked example or guided practice. |",
        "| 4.NF.B.3d | A worked wire problem subtracts eighths; teaching is generic. | Guided, independent and application use trail, bottle and plot contexts. They check answers, not student-generated equations or visual justification. |",
        "| 4.NF.B.4a | The worked example represents 5/6 as five unit sixths; teaching is generic. | Guided, independent and application ask for unit-fraction counts. The application is symbolic, and learners do not construct the repeated-unit model. |",
        "| 4.NF.B.4b | The worked example repeats 1/8; teaching is generic. | Guided, independent and application calculate whole-number multiples of fractions. The worked example does not model repeating a non-unit fraction and application is not contextual. |",
        "| 4.NF.B.4c | A worked batch problem repeats 2/5 cup; teaching is generic. | Guided, independent and application calculate quantities for ribbons, servings and laps. No visual or student-generated equation is assessed. |",
        "| 4.NF.C.5 | Teaching and the worked example rename tenths as hundredths before addition. | Guided renames; independent and application add tenths and hundredths. The application is a bare calculation, not a transfer story. |",
        "| 4.NF.C.6 | Teaching links tenths and hundredths to decimals and the number line. | Guided and independent convert fractions to decimals; application converts a decimal to a fraction. Number-line placement appears only in retention. |",
        "| 4.NF.C.7 | A worked example compares decimals using hundredths; teaching is generic. | Guided, independent and application compare decimal numerals, with no learner-generated justification or context. |",
        "| 5.NF.A.1 | The worked example converts thirds and fourths to twelfths; teaching is generic. | Guided adds, independent subtracts, and application adds a mixed number, all as calculations. Fresh application uses a ribbon story; neither path assesses a constructed explanation. |",
        "| 5.NF.A.2 | Teaching uses benchmarks; worked examples check a trail estimate and find a missing starting amount. | Authored tasks use trail, jug and board stories. Fresh word problems include totals, remainders and missing starts; responses check exact answers, not an independently supplied estimate or model. |",
        "| 5.NF.B.3 | A worked equal-sharing example connects 3 divided by 4 to 3/4; teaching is generic. | Guided shares pies, independent writes a quotient as a fraction, and application divides a length. Learners do not construct the sharing model. |",
        "| 5.NF.B.4a | The worked example repeats 3/5 six times; teaching is generic. | All three authored tasks multiply a fraction by a whole number; fresh application uses a ribbon story. Fraction-by-fraction multiplication is not assessed in this lesson. |",
        "| 5.NF.B.4b | Explicit fractional-square tiling connects both side lengths to area and a worked product. | Guided computes area; authored independent and application count tiles and area, including a garden. Fresh independent constructs overlapping bands, but the square is prepartitioned. |",
        "| 5.NF.B.5a-5b | Teaching and examples distinguish scaling below, above and equal to one for positive quantities. | Guided and independent classify size changes; applications classify a product or write an equivalent fraction. They do not assess a learner's explanation of the comparison. |",
        "| 5.NF.B.6 | A worked route multiplies a mixed number by a whole; teaching is generic. | Guided, independent and application are distance, recipe and craft stories, each using a whole-number multiplier. Fraction-by-fraction and mixed-number-by-fraction stories remain a gap. |",
        "| 5.NF.B.7a-7c | Worked examples use equal shares or count unit fractions per whole; teaching is mostly generic. | Guided, independent and application include computations and some sharing or measurement stories. They do not independently assess a visual division model or explanation. |",
        "",
        "The fraction-as-number progression is introduced in Grade 3 number-line lessons, but the "
        "reviewed Grade 4-5 fraction tasks rarely require a number-line construction or explicit "
        "connection between a number, a model and an equation. Several discovery prompts are "
        "truncated and several lessons reuse generic, cross-grade teaching and misconception text.",
        "",
        "## Fraction misconception-coverage matrix",
        "",
        "A wrong answer can be consistent with several ways of thinking; it does not identify a "
        "misconception. Only the Grade 5 unlike-denominator addition pattern below has a linked "
        "fraction follow-up; the other examples are possible probes, not implemented diagnostic "
        "rules. A follow-up is not proof that a misconception was corrected.",
        "",
        "| Potential misconception | Existing opportunity to expose it | Explanation currently available | Targeted remediation and fresh post-remediation check |",
        "| --- | --- | --- | --- |",
        "| Larger denominator always means larger fraction | Grade 4 comparison asks for a symbol; a wrong symbol alone cannot establish the reason. | 4.NF.A.2 explains common units and warns against comparing denominator size alone. | No configured fraction-specific remediation episode or linked fresh retest. |",
        "| Add numerators and denominators separately | In 5.NF.A.1, a fresh unaided addition response equal to (a+c)/(b+d) triggers a different addition probe; this numeric match does not establish reasoning. Subtraction and other fraction lessons are not classified. | The follow-up explains common-sized units and why denominators are not added, using the existing worked example. | A repeated match offers the explanation and existing guided addition, then a different unaided retest and an immediate fresh check in the other stage. This is not educator-reviewed or evidence of lasting correction. |",
        "| Equivalent fractions require identical numerators | 4.NF.A.1 asks for a changed numerator and its fresh independent form uses paired strips; an error does not establish the reason. | The worked example explains that splitting each fifth doubles the number of pieces without changing the amount. | No configured fraction-specific remediation episode or linked fresh retest. |",
        "| Multiplication always makes a number larger | 5.NF.B.5a-5b ask whether positive products grow or shrink; answers do not reveal the reason. | Teaching contrasts factors below, above and equal to one. | No configured fraction-specific remediation episode or linked fresh retest; these lessons are authored-only. |",
        "| A fraction is only part of a shape | Grade 3 fraction-location tasks require placement on a number line; success or failure alone cannot establish the belief. | 3.NF.A.2 lessons introduce fractions on a number line. | No configured fraction-specific remediation episode or linked fresh retest. |",
        "",
        "The existing episode system links explanation, guided practice and a fresh retest for the "
        "one configured fraction pattern. Elsewhere optional lesson text and generic feedback do "
        "not enforce that sequence. Retention scheduling exists after current unaided independent "
        "and application evidence, but is not itself a misconception retest or evidence of long-term "
        "learning.",
        "",
        "## Grade inventory",
        "",
        "| Grade | Numbered standards | Leaf expectations | Legacy partial-practice leaves | No legacy mapping | Authored course lessons | Complete curriculum |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for grade in range(9):
        subset = [entry for entry in entries if STANDARD_BY_ID[entry.id].grade == grade]
        parents = sum(s.grade == grade and s.parent is None for s in STANDARDS)
        partial = sum(bool(entry.practice_skills) for entry in subset)
        lines.append(f"| {'K' if grade == 0 else grade} | {parents} | {len(subset)} | "
                     f"{partial} | {len(subset) - partial} | "
                     f"{sum(l.grade == grade and l.track == 'core' for l in course)} | No |")
    lines += [
        "",
        "Academy checks and legacy story questions retain separate evidence denominators. "
        "A shared instructional layer now uses both for next steps, related story selection and "
        "application-based expedition rewards; this does not certify standards completion. "
        "It supports numeric/text entry, counting sequences, reasoning cards, tile and geometric "
        "construction, number lines, and data/function graphs. Scope still varies by expectation: "
        "finite argument cards are not unrestricted proofs, and a bounded grid is not arbitrary "
        "geometric construction. Neither Academy checks nor legacy adaptive readiness certify mastery.",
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
        "## Gifted/enrichment segment: playable investigations and target scope",
        "",
        ACCESS_POLICY,
        "",
        "Depth means justification, nonroutine constraints, multiple representations, generalization, "
        "counterexamples, and transfer, not merely larger numbers. Nine introductory investigations "
        "now have authored instruction and in-game assessment. The following broader targets "
        "still need deeper, less constrained exploration; they are not a complete gifted curriculum.",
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
        "### Implemented enrichment investigations",
        "",
        "| Grade | Playable lesson | Current scope limit |",
        "| --- | --- | --- |",
    ]
    for lesson in course:
        if lesson.track == "enrichment":
            lines.append(f"| {'K' if lesson.grade == 0 else lesson.grade} | "
                         f"{lesson.id}: {_cell(lesson.title)} | {_cell(lesson.support_note)} |")
    lines += [
        "",
        "### Optional acceleration through Algebra I",
        "",
        "Appendix A is a model course pathway, not a federal mandate. These five units retain the "
        "original pathway's restrictions; a listed high-school standard does not assign all its content "
        "to this course. IDs use Appendix A's notation, distinct from the K-8 registry. All 60 unique "
        "listed targets now have authored Academy lessons. Repeated standards occur in more than one "
        "unit and are counted once. Each unit remains partial in scope; see the per-lesson limitations "
        "below. All eight Mathematical Practices still require comprehensive performance rubrics.",
        "",
    ]
    for index, unit in enumerate(ALGEBRA_I, 1):
        lines += [
            f"#### Unit {index}: {unit.title}",
            "",
            f"Source PDF pages {unit.pages[0]}-{unit.pages[1]}. Status: **introductory lessons implemented; scope partial**.",
            "",
            f"Standards: {', '.join(unit.standards)}.",
            "",
            unit.restrictions,
            "",
        ]
    lines += [
        "### Algebra I lesson-level scope",
        "",
        "| Target | Lesson | Assessment modes | Current limit |",
        "| --- | --- | --- | --- |",
    ]
    for lesson in course:
        if lesson.track == "algebra":
            modes = ", ".join(sorted({lesson.task(stage).kind for stage in TASK_STAGES}))
            lines.append(f"| {lesson.standards[0]} | {_cell(lesson.title)} | {modes} | {_cell(lesson.support_note)} |")
    lines.append("")
    lines += [
        "### Gifted-programming audit boundary",
        "",
        "NAGC guidance calls for differentiated, coherent, challenging content and varied assessment, "
        "including performance and product evidence; both enrichment and acceleration are appropriate "
        "options. Constructed responses improve the evidence, but bounded tasks alone do not validate "
        "a complete gifted program. Individual needs, "
        "culturally responsive access, learner reflection, social-emotional support, and family "
        "communication also need deliberate design. A game cannot establish a school's identification "
        "quality, educator professional learning, or program effectiveness. No NAGC compliance, gifted "
        "identification, or accredited course claim is made.",
        "",
        "## Standard-by-standard findings",
        "",
        "No legacy mapping means no adequate activity was identified in the original question deck, "
        "not that an Academy lesson is absent. Some related legacy activities map across tags within "
        "the same grade. The Academy column reports the actual new assessment modes and its current "
        "scope note, additional to the shared Mathematical Practice limitations above.",
        "",
    ]
    for grade in range(9):
        first, last = CONTENT_PAGES[grade]
        lines += [
            f"### Grade {'K' if grade == 0 else grade}",
            "",
            f"Source: [CCSS-M PDF pages {first}-{last}]({CONTENT_SOURCE}#page={first}).",
            "",
            "| Standard | Expected mathematics | Legacy partial practice | Legacy gap | Academy assessment and current limit | Legacy source references |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for entry in entries:
            if STANDARD_BY_ID[entry.id].grade != grade:
                continue
            source = STANDARD_BY_ID[entry.id].source_url
            practice = ", ".join(entry.practice_skills) or "**None mapped**"
            references = "; ".join(f"`{reference}`" for reference in entry.evidence) or "No supporting activity"
            lesson = course_by_id[entry.id]
            modes = ", ".join(sorted({lesson.task(stage).kind for stage in TASK_STAGES}))
            academy = f"{modes}. {lesson.support_note}"
            binding = binding_for(lesson)
            if binding is not None:
                scope_count = (f"{len(parameter_pool(lesson.id))} per-lesson parameter forms; "
                               f"{len({Fraction(n, d) for n, d, _ in parameter_pool(lesson.id)})} "
                               "distinct source amounts share exposure across stages."
                               if binding.family in ("equivalent", "equivalent_grade3") else
                               f"{len(parameter_pool(lesson.id))} per-lesson mathematical forms shared across three stages.")
                academy = (f"Authored: {academy} Fresh pilot: {SCOPES[binding.family]}; "
                           f"{scope_count}")
            lines.append(f"| [{entry.id}]({source}) | {_cell(entry.expectation)} | "
                         f"{_cell(practice)} | {_cell(entry.gap)} | {_cell(academy)} | {references} |")
        lines.append("")
    lines += [
        "## Completion work still required",
        "",
        "Two degenerate activities identified during this audit have been corrected: Kindergarten "
        "Flat or Solid now includes both kinds, and Grade 5 decimal place values vary across seven "
        "places including zero digits. These repairs do not close the broader standards or instruction gaps.",
        "",
        "1. Close the specific Academy scope limits listed above rather than assuming that a lesson "
        "for every ID fulfills every clause. Verify full mathematical ranges, representations and contexts.",
        "2. Expand fresh assessment beyond its limited pilot and verify independent transfer and "
        "retention, not just changed parameters. Extend unsupported constructions, measurement "
        "interactions and unrestricted reasoning without substituting a numeric proxy for the required behavior.",
        "3. Add explicit grade-level performance rubrics for all eight Mathematical Practices; do not "
        "award them automatically from tool use, attempts, or story participation.",
        "4. Deepen and validate the implemented open enrichment investigations and five-unit Algebra I "
        "course, preserving its course restrictions and per-lesson scope limits.",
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
