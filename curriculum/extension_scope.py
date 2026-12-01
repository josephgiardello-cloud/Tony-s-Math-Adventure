"""Standards-referenced extension targets, not claims of playable content."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EnrichmentTarget:
    grade: int
    title: str
    standards: tuple[str, ...]
    practices: tuple[str, ...]
    task: str
    evidence_required: str


ENRICHMENT = (
    EnrichmentTarget(
        0, "Many ways to build a nest", ("K.OA.A.3", "K.G.B.6"), ("MP.3", "MP.7"),
        "Build every two-color arrangement of five eggs by quantity, then compare ways to tile the same nest.",
        "Construct each unordered number pair, explain why none are missing, and show two shape compositions."),
    EnrichmentTarget(
        1, "The fair safari", ("1.OA.B.3", "1.OA.D.7", "1.G.A.3"), ("MP.2", "MP.3", "MP.7"),
        "Find different equal-value expressions for a supply total and compare fair partitions with different orientations.",
        "Create and defend equations with expressions on both sides; partition and justify equal shares."),
    EnrichmentTarget(
        2, "Design the market", ("2.OA.A.1", "2.NBT.B.9", "2.MD.D.10"), ("MP.1", "MP.4", "MP.6"),
        "Plan a market within a budget, build a customer graph, and revise the plan when a constraint changes.",
        "Supply a model, two-step equations, a graph, units, and a place-value explanation; test the revised plan."),
    EnrichmentTarget(
        3, "Equal treasure, different maps", ("3.NF.A.3", "3.MD.D.8"), ("MP.3", "MP.5", "MP.7"),
        "Design same-perimeter rooms with different areas and defend equivalent treasure shares on a line and a strip.",
        "Construct contrasting examples, choose appropriate tools, and explain equivalence with a shared whole."),
    EnrichmentTarget(
        4, "A counterexample factory", ("4.OA.C.5", "4.NF.A.2", "4.G.A.2"), ("MP.3", "MP.7", "MP.8"),
        "Test claims about growing patterns, fraction sizes, and shape categories; repair false claims.",
        "Give a counterexample, explain the failed assumption, state a corrected claim, and test a fresh case."),
    EnrichmentTarget(
        5, "Build a rescue station", ("5.NF.B.4", "5.MD.C.5", "5.G.A.2"), ("MP.2", "MP.4", "MP.6"),
        "Design a station from rectangular prisms and compare fractional material quantities on a coordinate plan.",
        "Construct a labeled model, explain volume additivity and fractional products, and evaluate constraints."),
    EnrichmentTarget(
        6, "Which town needs a bridge?", ("6.RP.A.3", "6.EE.C.9", "6.SP.B.5"), ("MP.4", "MP.5", "MP.6"),
        "Compare bridge plans using unit rates, variable relationships, and distributions with different spreads.",
        "Create tables and graphs, justify tool and summary choices, and explain limitations of the recommendation."),
    EnrichmentTarget(
        7, "Is the carnival fair?", ("7.RP.A.3", "7.SP.A.2", "7.SP.C.8"), ("MP.1", "MP.3", "MP.4"),
        "Design a chance game, simulate it, and compare claims based on random samples and compound-event models.",
        "Construct the sample space, calculate probabilities, repeat sampling, and distinguish variation from bias."),
    EnrichmentTarget(
        8, "Choose an emergency route", ("8.EE.C.8", "8.F.B.4", "8.G.B.6", "8.SP.A.4"),
        ("MP.3", "MP.4", "MP.7"),
        "Compare route-cost models and travel-distance claims, including a proposed geometric shortcut.",
        "Construct and interpret a system, defend a geometric argument, and qualify a recommendation using data."),
)


@dataclass(frozen=True)
class AlgebraUnit:
    title: str
    pages: tuple[int, int]
    standards: tuple[str, ...]
    restrictions: str


# Appendix A's traditional pathway, using its own abbreviated standard notation.
ALGEBRA_I = (
    AlgebraUnit(
        "Relationships between quantities and reasoning with equations", (17, 18),
        ("N.Q.1", "N.Q.2", "N.Q.3", "A.SSE.1a", "A.SSE.1b",
         "A.CED.1", "A.CED.2", "A.CED.3", "A.CED.4", "A.REI.1", "A.REI.3"),
        "Begin with linear and integer-exponent exponential expressions. Exponential equations use evaluation "
        "at integer inputs; constraints and rearranged formulas are linear in the variable of interest."),
    AlgebraUnit(
        "Linear and exponential relationships", (19, 21),
        ("N.RN.1", "N.RN.2", "A.REI.5", "A.REI.6", "A.REI.10", "A.REI.11", "A.REI.12",
         "F.IF.1", "F.IF.2", "F.IF.3", "F.IF.4", "F.IF.5", "F.IF.6", "F.IF.7a", "F.IF.7e",
         "F.IF.9", "F.BF.1a", "F.BF.1b", "F.BF.2", "F.BF.3",
         "F.LE.1a", "F.LE.1b", "F.LE.1c", "F.LE.2", "F.LE.3", "F.LE.5"),
        "Use linear and exponential functions, including recursive and explicit sequences; emphasize "
        "integer-input exponentials initially and vertical translations of lines. The presence of F.IF.7e "
        "does not assign logarithmic or trigonometric graphing to Algebra I."),
    AlgebraUnit(
        "Descriptive statistics", (22, 22),
        ("S.ID.1", "S.ID.2", "S.ID.3", "S.ID.5", "S.ID.6a", "S.ID.6b", "S.ID.6c",
         "S.ID.7", "S.ID.8", "S.ID.9"),
        "Use distribution shape, center, spread and outliers; two-way tables, scatter plots, linear fits, "
        "residuals and technology-supported correlation. Distinguish association from causation."),
    AlgebraUnit(
        "Expressions and equations", (23, 24),
        ("A.SSE.1a", "A.SSE.1b", "A.SSE.2", "A.SSE.3a", "A.SSE.3b", "A.SSE.3c",
         "A.APR.1", "A.CED.1", "A.CED.2", "A.CED.4", "A.REI.4a", "A.REI.4b", "A.REI.7"),
        "Extend to quadratic and exponential structure and rational exponents; polynomial operations "
        "focus on expressions simplifying to linear or quadratic forms in a positive integer power of x. "
        "Solve real quadratics by multiple methods and linear-quadratic systems; acknowledge nonreal "
        "solutions without requiring Algebra II complex-root calculations."),
    AlgebraUnit(
        "Quadratic functions and modeling", (25, 26),
        ("N.RN.3", "F.IF.4", "F.IF.5", "F.IF.6", "F.IF.7a", "F.IF.7b", "F.IF.8a",
         "F.IF.8b", "F.IF.9", "F.BF.1a", "F.BF.1b", "F.BF.3", "F.BF.4a", "F.LE.3"),
        "Compare quadratics with linear and exponential models; include square/cube-root, absolute-value, "
        "step and piecewise graph interpretation. Build quadratic models, use multiple forms and "
        "transformations, and focus inverse work on linear functions, optionally simple quadratics."),
)

ACCESS_POLICY = (
    "Enrichment and acceleration must be open to everyone. Use independent evidence, prerequisites, "
    "retention and learner interest to recommend a starting point, never to lock access or diagnose giftedness. "
    "Do not recommend acceleration from speed, age, stars or completed chapters alone. Allow returning "
    "to foundations without losing access, and compact only content supported by pre-assessment evidence."
)
