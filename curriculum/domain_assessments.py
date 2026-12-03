"""Reviewed, finite Academy blueprints using shared mathematical domain models."""
from __future__ import annotations

from fractions import Fraction
from itertools import product
from math import isqrt

from .course import Task
from .domain_models import (
    DomainCertificate, affine_image, circular_measurements, exact_distance, frequency_model,
    plane_measurements, prism, sample_space, summarize,
    convert_units, ratio_model, proportional_model, test_proportion, percent_model, solve_inequality,
    root_bounds, power_roots,
)
from .units import UNITS

Parameters = tuple[int, ...]

# These are reviewed source snapshots, not hashes accepted dynamically at runtime.
SPECS: dict[str, tuple[str, str, tuple[Parameters, ...]]] = {
    "8.EE.A.2": ("power_roots", "d215cce2788e36b8aa0290ec1120fcae799ca53afe5e96a4302fa39d6060dab5",
                 ((3, 2, 2), (9, 1, 2), (7, 1, 2), (4, 1, 2), (3, 1, 3), (1, 2, 3))),
    "8.NS.A.2": ("root_approximation", "bf68677aa117e70a5884795c692abb82901dd1406e9677531ee176008d4c4ea6",
                 tuple((n, places) for n in (2, 5, 8, 10, 20) for places in (1, 2))),
    "6.EE.B.8": ("strict_ray", "7bcfc11b5640ad1dd7ac0704261e3fc1b6cc2b257657528ad55537a64a83282f",
                 ((3, 1, 2), (4, 1, 0), (6, 1, 2), (2, 1, 0), (0, 1, 0))),
    "7.EE.B.4b": ("affine_ray", "9676792e67f0438cbed764a046116b7906e93ac26e79cba8ae57e32fb159eba8",
                  ((-2, 1, 1, -3, 1, 0), (2, 1, 1, 3, 1, 2), (-3, 1, 0, -4, 1, 0),
                   (2, 1, 5, 5, 1, 0), (1, 2, 1, 6, 1, 0))),
    "4.MD.A.1": ("unit_conversion_whole", "7c739b2ae2d276183e63c571c6160be8ce25c0768e68e6d66fe6794c3c06677b",
                 ((4, 1, 6, 5), (3, 1, 6, 5), (5, 2, 10, 9), (4, 1, 14, 13), (3, 1, 17, 16))),
    "5.MD.A.1": ("unit_conversion", "1d8c300fc444795dd9ef4be4f1c33d1479348d811362d684fd243aa82d3632cb",
                 ((5, 2, 3, 2), (16, 5, 10, 9), (3, 2, 3, 2), (450, 1, 2, 3))),
    "6.RP.A.3d": ("unit_conversion", "5f2a7e2c05ac6c645e55caf8ec82b1029b9bce6dba1d75c6a8ab67bac5845080",
                  ((3, 1, 6, 5), (48, 1, 5, 6), (5, 1, 17, 16), (2, 1, 3, 2), (72, 1, 5, 7))),
    "6.RP.A.1": ("ratio_language", "b6ce80fd99b3ad4201f31cd319b319d4e5d44e779304bb10ed71a8bef186eb06",
                 ((4, 6), (5, 3), (6, 9), (8, 4), (7, 2))),
    "6.RP.A.2": ("unit_rate_whole", "ff49a5b2abcf3e9d9c8f6678724b2f650f80b464f3364eca0b70888a9393ae0f",
                 ((9, 4), (12, 3), (5, 2), (7, 2), (8, 5))),
    "7.RP.A.1": ("unit_rate_fraction", "c85f353d43322570026c68470c3658cbd1e7a9bbf67f6af9d4cb8a4cb28decbb",
                 ((3, 4, 2, 3), (2, 3, 1, 2), (3, 5, 3, 4), (5, 6, 2, 3), (3, 8, 1, 4))),
    "6.RP.A.3a": ("ratio_table", "9245225a6f37ff2d146314ae75cbee2a6e29d561f0ac978ad6d908aefd34a14d",
                  ((2, 3), (2, 1), (1, 2), (3, 2))),
    "7.RP.A.2a": ("proportion_test", "b9d163b96e1fcc347eb2ed951fbb63d5d2ed7fb954b3988b12caafac8f6d1462",
                  ((2, 0, 1), (3, 0, 1), (2, 4, 0), (5, 0, 0))),
    "7.RP.A.2b": ("rate_constant", "92a15359f8b17e7421b6c586483bee44f8eaac8c04f613a2a5e3e5d8f8cd63e0",
                  ((6, 3), (4, 1), (7, 2), (18, 3), (2, 4))),
    "7.RP.A.2c": ("proportional_equation", "a355c26b9a23bc95999f7dbba0b491fb43c3f9cff609619e00f64483a5e3f6ad",
                  ((10, 4), (3, 1), (6, 2), (8, 2))),
    "7.RP.A.2d": ("proportional_graph", "b5ea232c788eddb1dac4adca3aea99bde14213544dae40d78eb475a59bbfd860", ((2, 4),)),
    "6.RP.A.3c": ("percent_part", "46e35c9c6a8763e4c9ffadf77f843092b53dbde95b9dd54637b394f6fdaed79f",
                  ((80, 25, 0), (60, 30, 0), (30, 40, 2), (150, 12, 0), (70, 10, 2))),
    "7.RP.A.3": ("percent_change", "90f293dcd70daf84aafe869bb50d35ac0c5a833ba37e9c7e064ed3b9bc1eaf33",
                 ((50, -20, 0), (40, 10, 0), (80, -25, 0), (60, 5, 0))),
    "6.SP.A.3": ("data_summary", "f230b1c5f6fceb72d73c3475bf9fb17eb6a244c3309f2c6864494a16c9dcdf70", ()),
    "6.SP.B.4": ("data_display", "13fc6af5b7a484531cb6134c792f345296e4fa8b8ed12c36179c639099052e7c", ()),
    "6.SP.B.5a": ("frequency_count", "aad1064c6cf789f61ab2f9f1715490ab265f930ab3254882abd0610fe81d23c2", ((3, 2, 4),)),
    "6.SP.B.5c": ("data_context", "77eb4e038e50b2bc7b7b7922d583c36ca18fe572b5241fb4df3ee8623a4c7fc1", ()),
    "7.SP.C.5": ("event_probability", "e0543e9cae364f30536cb11663bfc774c649996956ad05b37cf16cb9e8ebb3fd", ()),
    "7.SP.C.6": ("empirical_probability", "f996b662f0c31b527ce4459dd70bfd954cb9f3d4a8f30c7376fb7dc4c7610846", ((3, 7, 0), (3, 0, 7), (3, 2, 0), (3, 0, 2))),
    "7.SP.C.7a": ("uniform_event", "5bc06b0b35dfbc253a2be22a9b07d1e1e684824608077d3cd060dc59d4bcb9dc", ((3, 3, 4, 0),)),
    "7.SP.C.7b": ("empirical_probability", "6d4b8cb004f31d117fe8998b87fb9e6161f98f2bdb9cd6bb7ce9ec39eea64f8c", ((3, 7, 0), (3, 0, 7), (2, 3, 0), (2, 0, 3))),
    "7.SP.C.8a": ("compound_event", "b19779914cc4c2d533c4c68263228c0def2c15e6b065ed1ce50f9da0c653890d", ((3, 3, 4, 0), (2, 3, 2, 0))),
    "7.SP.C.8b": ("compound_event", "39d7a140026ab2f8e1d573b9f1ebef311efcaaba62aafaceaed4ff8d1a4490de", ((3, 3, 4, 0), (2, 3, 2, 0))),
    "6.G.A.1": ("triangle_construction", "c333528578c85173a853e46b33147e3486f61e4beb0cbb116839702914fefa01", ((6, 4), (10, 5))),
    "6.G.A.2": ("prism_volume", "f8e200dcaefd6397b5864663660a3aad2309b89aadf735c61fada270f8f88c1f", ((4, 1, 1, 2), (3, 2, 1, 2))),
    "6.G.A.3": ("rectangle_construction", "1dc4dadcb0642cb8a035ce5b667df5e9dffa461d2bd41566ae078479ca6c9254", ((4, 3),)),
    "6.G.A.4": ("prism_surface", "4635d447f42a75b4462ae824a33de07bd58750de7a3f5fca077fb072f1585875", ((4, 4, 4, 2), (2, 4, 10, 2))),
    "7.G.A.1": ("scale_image", "799be26be31e0a7a749016e585e70426412ac062f59b982dbd334096f416ceca", ()),
    "7.G.B.4": ("circle_measure", "91d724749c598cf5bffa63529cece880fb7a19dc58287b8d83d457793950f9ef", ((2, 1), (3, 1), (4, 1), (5, 1))),
    "7.G.B.6": ("prism_surface", "f291170527e126eb23aab7c3857559df2f6d53acad5a5132d98e60c8d1b8ff21", ()),
    "8.G.A.2": ("rigid_image", "0e8652dee6c33b3b2dc48c9f6dd59c7e0d301a38b823605560e3453144d90ba4", ()),
    "8.G.A.3": ("coordinate_image", "c0755efe480e566cb714db07a56bdbe144e06168527cda836276d3d25f0983fd", ()),
    "8.G.A.4": ("similar_image", "7580d449eb7ab2ad9edc4afa1fb81969f28c1eed055e6931a113cab37b4e5293", ()),
    "8.G.B.7": ("pythagorean_length", "dd3f6c5ea36c3c8d2c635897cad5327886ef4e026d619bd10a8b495dc0c483db", ((3, 4, 1), (5, 12, 1), (8, 15, 1))),
    "8.G.B.8": ("coordinate_distance", "70fc0d7e71dfde5145321b37a0b60c1147aea0a5e88bbdf4cff0cca6e0196e52", ((-4, -3, 5, 12),)),
    "8.G.C.9": ("round_volume", "db7923ff8258413a7b948cfde806c350a290bb74f074a645132a16fa666eca45", ((2, 3), *((3, h) for h in range(2, 11)))),
}

SCOPES = {
    "power_roots": "principal rational square roots, both real square-equation solutions and unique real cube roots of positive rational constants; positive geometric lengths are distinguished from signed algebraic solutions; no unrestricted irrational-root notation",
    "root_approximation": "strict consecutive tenth/hundredth bounds for positive nonsquare integer square roots, midpoint-tested rounding, plotted nearest-tenth estimates and propagated square-perimeter bounds; not arbitrary irrational expressions or exact irrational placement",
    "strict_ray": "complete strict real solution rays with integer/half-integer boundaries, including negative values; no independently authored inequality from a context",
    "affine_ray": "complete real solution rays for nonzero rational-coefficient affine inequalities with integer/half-integer boundaries, all four relations and negative-divisor reversal; no compound inequalities, zero-coefficient cases or integer-domain restrictions",
    "unit_conversion_whole": "whole-number larger-to-smaller conversions in supported metric/customary length, mass, capacity and time families; no learner-built conversion tables",
    "unit_conversion": "exact rational conversions in both directions within supported systems and dimensions; no mixed-unit multi-operation construction",
    "ratio_language": "ordered positive part-to-part counts, simplest ratios and part-to-whole comparisons; no unrestricted ratio explanations",
    "unit_rate_whole": "whole-number reference amounts with rational unit rates and contextual outputs; not learner-designed ratio strategies",
    "unit_rate_fraction": "unit rates from positive fractional amounts, including reciprocal rate orientation; not arbitrary complex fractions",
    "ratio_table": "three-row equivalent-ratio tables and complete plotted pairs with small whole-number coordinates; no comparison of freely chosen recipes",
    "proportion_test": "testing all three supplied affine-generated pairs, including the origin and positive fixed fees; no inference about unseen observations",
    "rate_constant": "unit-rate coefficients from positive whole-number pairs and contextual outputs; not every graph or table representation",
    "proportional_equation": "finding a rational coefficient in y=k*x and applying it; not unrestricted learner-written equations",
    "proportional_graph": "constructing origin, unit-rate and third points and interpreting (1,k); no arbitrary graph annotations",
    "percent_part": "finding percentage parts and recovering wholes from positive percentages; no unrestricted percent explanations",
    "percent_change": "single percentage increases/decreases and recovering the original amount; no fresh compound tax/discount, interest or percent-error models",
    "data_summary": "mean, median and range for six through nine nonnegative integer observations; no free contextual interpretation",
    "data_context": "mean, MAD and median-of-halves IQR; not a complete written distribution description",
    "data_display": "constructing dot plots, four specified histogram bins and median-of-halves box plots; not freely chosen bins",
    "frequency_count": "counting observations from three or four supplied category frequencies",
    "event_probability": "exact event and complement probabilities in finite ticket models; not unrestricted probability explanations",
    "empirical_probability": "relative-frequency models from supplied observations; no expected-count construction, collected trials or long-run simulation",
    "uniform_event": "independent uniform integer draws, classifying every ordered pair and counting an event; not arbitrary probability models",
    "compound_event": "constructing sum-event membership tables and exact probabilities for two independent uniform draws; no arbitrary tree construction or simulation",
    "triangle_construction": "constructing integer-coordinate triangles of specified area and finding areas from perpendicular base-height pairs; not general polygon decomposition",
    "rectangle_construction": "constructing any in-bounds rectangle of specified area; not all coordinate polygons or rational-coordinate drawing",
    "prism_volume": "fractional rectangular-prism volumes and exact counts of small packing cubes; not interactive three-dimensional packing",
    "prism_surface": "three paired rectangular face areas and surface-area sums; no constructed nets, folding or composite solids",
    "circle_measure": "circumference and area as exact coefficients of pi for integer radii; no sector-rearrangement derivation",
    "round_volume": "cone, cylinder and sphere volumes as exact pi coefficients; no arbitrary symbolic answers or composite solids",
    "scale_image": "complete coordinate triangle images at scale factors two and one-half about the origin; not arbitrary scale drawings",
    "rigid_image": "complete triangle images under specified translations, axis reflections, quarter-turns and one two-step motion; not discovering every congruence sequence",
    "coordinate_image": "complete triangle images under specified rigid motions or origin-centered dilations by two or one-half; integer plotting only",
    "similar_image": "complete triangle images under specified dilations, including a dilation-rotation-translation sequence; not arbitrary similarity arguments",
    "pythagorean_length": "missing positive legs and hypotenuses in rational-scaled Pythagorean triples; not irrational length entry",
    "coordinate_distance": "exact rational distances with signed horizontal and vertical differences; not irrational length entry",
}

DATA_FAMILIES = {"data_summary", "data_context", "data_display"}
IMAGE_FAMILIES = {"scale_image", "rigid_image", "coordinate_image", "similar_image"}
EVENT_FAMILIES = {"uniform_event", "compound_event"}
RATE_FAMILIES = {"unit_rate_whole", "rate_constant", "proportional_equation"}
UNIT_PAIRS = ((3, 2), (4, 3), (10, 9), (12, 11), (14, 13), (17, 16), (16, 15),
              (6, 5), (7, 6), (8, 7))


def image_rule(variant: int) -> tuple[tuple[Fraction, ...], str]:
    half = Fraction(1, 2)
    rules = (
        ((1, 0, 2, 0, 1, -2), "Translate 2 units right and 2 units down."),
        ((-1, 0, 0, 0, 1, 0), "Reflect across the y-axis."),
        ((1, 0, 0, 0, -1, 0), "Reflect across the x-axis."),
        ((0, -1, 0, 1, 0, 0), "Rotate 90 degrees counterclockwise about the origin."),
        ((0, -1, 2, 1, 0, -2), "Rotate 90 degrees counterclockwise about the origin, then translate 2 right and 2 down."),
        ((2, 0, 0, 0, 2, 0), "Dilate by factor 2 about the origin."),
        ((half, 0, 0, 0, half, 0), "Dilate by factor 1/2 about the origin."),
        ((0, -half, 2, half, 0, -2), "Dilate by 1/2 about the origin, rotate 90 degrees counterclockwise about the origin, then translate 2 right and 2 down."),
    )
    coefficients, instruction = rules[variant]
    return tuple(map(Fraction, coefficients)), instruction


def raw_parameters(family: str) -> tuple[Parameters, ...]:
    if family == "power_roots":
        return tuple((n, d, degree) for n in range(1, 11) for d in (1, 2, 4, 5) for degree in (2, 3))
    if family == "root_approximation":
        return tuple((n, places) for n in range(2, 121) if isqrt(n)**2 != n for places in (1, 2))
    if family == "strict_ray":
        return tuple((n, d, relation) for n in range(-6, 7) for d in (1, 2) for relation in (0, 2))
    if family == "affine_ray":
        return tuple((a, ad, b, n, d, relation) for a in (-3, -2, -1, 1, 2, 3) for ad in (1, 2)
                     for b in (-3, 0, 3) for n in (-6, -4, -2, 0, 2, 4, 6) for d in (1, 2)
                     for relation in range(4))
    if family in ("unit_conversion", "unit_conversion_whole"):
        pairs = UNIT_PAIRS if family == "unit_conversion_whole" else (*UNIT_PAIRS, *((b, a) for a, b in UNIT_PAIRS))
        denominators = (1,) if family == "unit_conversion_whole" else (1, 2, 4, 10)
        return tuple((n, d, a, b) for a, b in pairs for n in range(1, 13) for d in denominators)
    if family == "ratio_language":
        return tuple(product(range(1, 13), repeat=2))
    if family in RATE_FAMILIES:
        return tuple((y, x) for y in range(1, 17) for x in range(1, 9))
    if family == "unit_rate_fraction":
        return tuple((a, b, c, d) for b in (2, 3, 4, 5, 6, 8) for a in range(1, b)
                     for d in (2, 3, 4, 5, 6, 8) for c in range(1, d))
    if family == "ratio_table":
        return tuple(product(range(1, 5), repeat=2))
    if family == "proportion_test":
        return tuple((k, b, start) for k in range(1, 6) for b in range(4) for start in (0, 1))
    if family == "proportional_graph":
        return tuple((k, x) for k in range(2, 7) for x in range(2, 5) if k*x <= 12)
    if family in ("percent_part", "percent_change"):
        percentages = (5, 10, 12, 15, 20, 25, 40, 50, 75, 125) if family == "percent_part" else (-50, -25, -20, -10, 5, 8, 10, 12, 20, 25, 50, 125)
        return tuple((base, percentage, 0 if (i+j) % 2 == 0 else 2 if family == "percent_part" else 1)
                     for i, base in enumerate(range(20, 201, 20)) for j, percentage in enumerate(percentages))
    if family in DATA_FAMILIES:
        patterns = ((0, 0, 1, 2, 4, 4), (0, 1, 1, 2, 3, 4, 5),
                    (0, 0, 1, 1, 2, 3, 4, 6), (0, 1, 1, 2, 3, 4, 4, 5, 7))
        return tuple(tuple(offset + step*x for x in pattern)
                     for pattern in patterns for offset in range(4) for step in (1, 2))
    if family == "frequency_count":
        return (*tuple(product(range(1, 6), repeat=3)), *tuple(product(range(1, 4), repeat=4)))
    if family in ("event_probability", "empirical_probability"):
        return tuple(p for p in product(range(6), repeat=3) if sum(p))
    if family in EVENT_FAMILIES:
        return tuple((m, n, target, relation) for m in range(2, 5) for n in range(m, 7)
                     for target in range(2, m+n+1) for relation in (0, 1))
    if family in ("triangle_construction", "rectangle_construction"):
        return tuple((w, h) for w in range(2, 9) for h in range(w, 9))
    if family in ("prism_volume", "prism_surface"):
        return tuple((l, w, h, d) for l in range(2, 7) for w in range(l, 7)
                     for h in range(w, 7) for d in (2, 3))
    if family in ("circle_measure", "round_volume"):
        return tuple((r, h) for r in range(2, 17 if family == "circle_measure" else 10)
                     for h in ((1,) if family == "circle_measure" else range(2, 11)))
    if family in IMAGE_FAMILIES:
        variant_map: dict[str, tuple[int, ...]] = {
            "scale_image": (5, 6), "rigid_image": tuple(range(5)),
            "coordinate_image": tuple(range(7)), "similar_image": (5, 6, 7)}
        variants = variant_map[family]
        candidates = tuple((v, x, y, w, h) for v in variants for x in (-2, 0, 2)
                           for y in (-2, 0, 2) for w in (2, 4) for h in (2, 4))
        return tuple(p for p in candidates if all(abs(value) <= 8 for value in derive(family, p).results))
    if family == "pythagorean_length":
        return tuple((a, b, d) for a, b in ((3, 4), (5, 12), (8, 15), (7, 24)) for d in (1, 2, 3))
    if family == "coordinate_distance":
        return tuple((x, y, a*sx, b*sy) for x in (-4, 0, 3) for y in (-3, 0, 2)
                     for a, b in ((3, 4), (5, 12), (8, 15))
                     for sx in (-1, 1) for sy in (-1, 1))
    raise ValueError(f"No reviewed domain parameters for {family}")


def canonical(family: str, p: Parameters) -> tuple[object, ...]:
    if family == "power_roots":
        return (Fraction(p[0], p[1]), p[2])
    if family == "strict_ray":
        return (Fraction(p[0], p[1]), p[2])
    if family == "affine_ray":
        return (Fraction(p[0], p[1]), p[2], Fraction(p[3], p[4]), p[5])
    if family in ("unit_conversion", "unit_conversion_whole"):
        return (Fraction(p[0], p[1]), *p[2:])
    if family == "unit_rate_fraction":
        return (Fraction(p[0], p[1]), Fraction(p[2], p[3]))
    if family in ("percent_part", "percent_change"):
        return p[:2]
    if family in DATA_FAMILIES or family == "frequency_count":
        return tuple(sorted(p))
    if family in ("event_probability", "empirical_probability"):
        return tuple(Fraction(v, sum(p)) for v in p)
    if family in EVENT_FAMILIES:
        return (*sorted(p[:2]), *p[2:])
    if family in ("triangle_construction", "rectangle_construction"):
        return (p[0]*p[1],)
    if family in ("prism_volume", "prism_surface"):
        return tuple(sorted(Fraction(v, p[3]) for v in p[:3]))
    return p


def difficulty(family: str, p: Parameters) -> int:
    """Structural bands, not an educator-calibrated difficulty scale."""
    if family == "power_roots":
        return 3 if Fraction(p[0], p[1]).denominator != 1 else 2 if p[2] == 3 else 1
    if family == "root_approximation":
        return 3 if p[1] == 2 else 2 if p[0] > 25 else 1
    if family == "strict_ray":
        return 3 if Fraction(p[0], p[1]).denominator != 1 else 2 if p[0] < 0 else 1
    if family == "affine_ray":
        return 3 if p[0] < 0 else 2 if p[2] else 1
    if family in ("unit_conversion", "unit_conversion_whole"):
        return 3 if UNITS[p[2]].base_units < UNITS[p[3]].base_units else 2 if Fraction(p[0], p[1]).denominator != 1 else 1
    if family == "unit_rate_fraction":
        return 1 if p[1] == p[3] else 2 if p[1] % p[3] == 0 or p[3] % p[1] == 0 else 3
    if family in ("percent_part", "percent_change"):
        return 3 if p[2] else 1 if abs(p[1]) in (10, 25, 50) else 2
    if family == "proportion_test":
        return 1 if p[1] == 0 else 2 if p[2] == 0 else 3
    if family in RATE_FAMILIES:
        return 1 if p[0] % p[1] == 0 else 2 if p[1] in (2, 4, 5) else 3
    if family in ("ratio_table", "proportional_graph", "ratio_language"):
        return 1 if max(p) <= 3 else 2 if max(p) <= 6 else 3
    if family in DATA_FAMILIES:
        return 1 if len(p) <= 6 else 2 if len(p) <= 8 else 3
    if family == "frequency_count":
        return 3 if len(p) == 4 else 1 if sum(p) <= 8 else 2
    if family in ("event_probability", "empirical_probability"):
        return 1 if sum(p) <= 5 else 2 if sum(p) <= 10 else 3
    if family in EVENT_FAMILIES:
        return 1 if p[0]*p[1] <= 9 and p[3] == 0 else 2 if p[0]*p[1] <= 16 else 3
    if family in ("triangle_construction", "rectangle_construction"):
        return 1 if p[0]*p[1] <= 8 else 2 if p[0]*p[1] <= 20 else 3
    if family in ("prism_volume", "prism_surface"):
        return 1 if all(v % p[3] == 0 for v in p[:3]) else 2 if p[3] == 2 else 3
    if family in IMAGE_FAMILIES:
        return 3 if p[0] in (4, 7) else 2 if p[0] in (3, 6) else 1
    if family == "pythagorean_length":
        return p[2]
    if family == "coordinate_distance":
        return 3 if p[2] < 0 and p[3] < 0 else 2 if min(p[2:]) < 0 else 1
    return 1 if p[0] <= 3 else 2 if p[0] <= 6 else 3


def derive(family: str, p: Parameters) -> DomainCertificate:
    if family == "power_roots":
        n, d, degree = p
        return power_roots(Fraction(n, d)**degree, degree)
    if family == "root_approximation":
        n, places = p
        return root_bounds(n, 2, places)
    if family == "strict_ray":
        n, d, relation = p
        return solve_inequality(1, 0, Fraction(n, d), ("<", "<=", ">", ">=")[relation])
    if family == "affine_ray":
        a, ad, b, n, d, relation = p
        coefficient, boundary = Fraction(a, ad), Fraction(n, d)
        return solve_inequality(coefficient, b, coefficient*boundary+b, ("<", "<=", ">", ">=")[relation])
    if family in ("unit_conversion", "unit_conversion_whole"):
        n, d, source, target = p
        return convert_units(Fraction(n, d), source, target)
    if family == "ratio_language":
        return ratio_model(*p)
    if family in RATE_FAMILIES:
        y, x = p
        return proportional_model(x, y, (1, 3))
    if family == "unit_rate_fraction":
        a, b, c, d = p
        return proportional_model(Fraction(c, d), Fraction(a, b), (1, 3))
    if family == "ratio_table":
        x, y = p
        return proportional_model(x, y, (x, 2*x, 3*x))
    if family == "proportion_test":
        k, b, start = p
        return test_proportion(tuple((x, k*x+b) for x in range(start, start+3)))
    if family == "proportional_graph":
        k, x = p
        return proportional_model(1, k, (0, 1, x))
    if family in ("percent_part", "percent_change"):
        base, percentage, mode = p
        amount = Fraction(base) if mode == 0 else Fraction(base)*(1+Fraction(percentage, 100) if mode == 1 else Fraction(percentage, 100))
        return percent_model(amount, percentage, mode)
    if family in DATA_FAMILIES:
        return summarize(p)
    if family in ("frequency_count", "event_probability", "empirical_probability"):
        return frequency_model(p)
    if family in EVENT_FAMILIES:
        m, n, target, relation = p
        return sample_space(m, n, target, relation)
    if family in ("triangle_construction", "rectangle_construction"):
        return plane_measurements(*p)
    if family in ("prism_volume", "prism_surface"):
        l, w, h, d = p
        return prism(Fraction(l, d), Fraction(w, d), Fraction(h, d), Fraction(1, d))
    if family in ("circle_measure", "round_volume"):
        return circular_measurements(*p)
    if family in IMAGE_FAMILIES:
        variant, x, y, w, h = p
        return affine_image(((x, y), (x+w, y), (x, y+h)), image_rule(variant)[0])
    if family == "pythagorean_length":
        a, b, d = p
        return exact_distance((0, 0), (Fraction(a, d), Fraction(b, d)))
    if family == "coordinate_distance":
        x, y, dx, dy = p
        return exact_distance((x, y), (x+dx, y+dy))
    raise ValueError(f"No reviewed domain model for {family}")


def _entry(prompt: str, hint: str, labels: tuple[str, ...], answers: tuple[Fraction, ...]) -> Task:
    return Task.from_data({
        "kind": "entry", "prompt": prompt, "hint": hint, "labels": list(labels),
        "answers": list(map(str, answers)),
        "explanation": "Check: " + "; ".join(f"{label} = {value}" for label, value in zip(labels, answers)) + ".",
    })


def render(family: str, p: Parameters, stage: str, proof: DomainCertificate) -> Task:
    r = proof.results
    app = stage == "application"
    if family == "power_roots":
        value, degree = proof.givens
        if degree == 2:
            prompt = (f"A square survey plot has area {value} square meters. Give its positive side length, then both real solutions of x^2={value}, smaller solution first."
                      if app else f"Give the nonnegative square root of {value}, then both real solutions of x^2={value}, smaller solution first.")
            labels = ("side length (meters)" if app else "nonnegative square root", "smaller real solution", "larger real solution")
            return _entry(prompt, "The square-root symbol denotes the nonnegative root; a positive square equation has two signed solutions.",
                          labels, (r[1], r[0], r[1]))
        prompt = (f"A cube-shaped crate has volume {value} cubic meters. Find its positive edge length."
                  if app else f"Find the real cube root of {value}, which is the unique real solution of x^3={value}.")
        return _entry(prompt, "Cube the numerator and denominator to check your answer. A cube equation has one real solution.",
                      ("edge length (meters)" if app else "real solution",), (r[0],))
    if family == "root_approximation":
        n, places = p
        lower, upper, rounded = r
        if app and places == 1:
            start = isqrt(n)
            return Task.from_data(dict(kind="number_line",
                prompt=f"A square plot has area {n} square meters. Place its side length sqrt({n}), rounded to the nearest tenth. The marker is an estimate, not the exact irrational length.",
                hint="Bound the root by consecutive tenths, then compare the square of their midpoint with the area.",
                explanation=f"The nearest-tenth side-length estimate is {rounded} meters, not the exact irrational length.",
                minimum=start, maximum=start+1, denominator=10, values=[str(rounded)]))
        if app:
            return _entry(
                f"A square plot has area {n} square meters. Bound its side sqrt({n}) by consecutive hundredths. Multiply those bounds by 4 to give lower and upper perimeter bounds, then give the side length rounded to the nearest hundredth.",
                "Square candidate side bounds. Multiply each bound by four; test the side midpoint before rounding.",
                ("lower perimeter bound (meters)", "upper perimeter bound (meters)", "nearest-hundredth side (meters)"),
                (4*lower, 4*upper, rounded))
        return _entry(
            f"Bound sqrt({n}) strictly between consecutive multiples of 1/{10**places}, then give its nearest value on that same decimal grid.",
            "Square each nonnegative bound. Compare the radicand with the square of their midpoint to round.",
            ("lower bound", "upper bound", "nearest estimate"), (lower, upper, rounded))
    if family in ("strict_ray", "affine_ray"):
        a, b, c, relation = proof.givens
        sign = ("<", "<=", ">", ">=")[int(relation)]
        solved = ("<", "<=", ">", ">=")[int(r[1])]
        if family == "strict_ray":
            prompt = (f"A model permits all real temperatures x {sign} {c} degrees Celsius."
                      if app else f"Represent all real solutions of x {sign} {c}.")
        else:
            prompt = (f"A sensor reports ({a})*x + ({b}) for a signed elevation change x meters. Its allowed reports satisfy ({a})*x + ({b}) {sign} {c}. Represent all real x allowed by this model."
                      if app else f"Solve ({a})*x + ({b}) {sign} {c} over the real numbers.")
        return Task.from_data(dict(kind="number_line",
            prompt=prompt + " Place the boundary, choose left or right, and choose an open or closed endpoint.",
            hint="Find the equality boundary. Reverse the sign when dividing by a negative number. Strict inequalities exclude the endpoint; <= and >= include it.",
            explanation=f"The full solution is x {solved} {r[0]}; its ray continues beyond this display.",
            minimum=-8, maximum=8, denominator=2, values=[str(r[0])], solution_relation=solved))
    if family in ("unit_conversion", "unit_conversion_whole"):
        amount, source, target = proof.givens
        first, second = UNITS[int(source)], UNITS[int(target)]
        prompt = (f"Tony measures a supply amount of {amount} {first.symbol}. Express that same amount in {second.symbol}."
                  if app else f"Convert {amount} {first.symbol} to {second.symbol}. Stay within the same measurement system.")
        return _entry(prompt, "Write the unit equivalence. Choose its direction so the starting unit cancels.",
                      (second.symbol,), (r[1],))
    if family == "ratio_language":
        a, b = p
        if app:
            return _entry(f"A trail mix contains {a} raisins and {b} nuts. Enter nuts then raisins to describe nuts:raisins, followed by nuts then all pieces for nuts:all. Use actual counts.",
                          "Order matters. The whole includes both parts.", ("nuts", "raisins", "nuts in whole", "all pieces"),
                          (Fraction(b), Fraction(a), Fraction(b), r[2]))
        return _entry(f"A collection contains {a} red and {b} blue counters. Give red:blue in simplest whole-number terms.",
                      "Keep the order and divide both counts by their greatest common divisor.",
                      ("red ratio term", "blue ratio term"), (r[0], r[1]))
    if family in RATE_FAMILIES or family == "unit_rate_fraction":
        x, y = proof.givens[:2]
        if family == "unit_rate_fraction":
            prompt = f"A printer covers {y} square meter in {x} minute at a steady rate. "
            if app:
                return _entry(prompt + "Find square meters per minute and minutes per square meter, in that order.",
                              "Swapping the units reverses the division; the two positive rates are reciprocals.",
                              ("square meters per minute", "minutes per square meter"), (r[0], 1/r[0]))
            return _entry(prompt + "Find square meters per minute.", "Divide area by time, keeping that unit order.",
                          ("square meters per minute",), (r[0],))
        if app:
            return _entry(f"A machine makes {y} meters of ribbon in {x} minutes at a constant rate from zero. Find meters per minute and meters made in 3 minutes.",
                          "Divide output by input for the rate, then multiply by the new input.",
                          ("meters per minute", "meters in 3 minutes"), (r[0], r[2]))
        if family == "unit_rate_whole":
            return _entry(f"A pump moves {y} liters in {x} minutes at a steady rate. Find liters per minute.",
                          "Divide liters by minutes to find the amount for one minute.", ("liters per minute",), (r[0],))
        prompt = f"A proportional relationship has x={x}, y={y}. Find k in y=k*x."
        return _entry(prompt, "Divide y by the nonzero x; k is output per one input.", ("k",), (r[0],))
    if family in ("ratio_table", "proportional_graph"):
        inputs, outputs = proof.givens[2:], r[1:]
        if family == "ratio_table" and app:
            return _entry(f"A recipe uses {p[0]} cups of fruit for {p[1]} cups of yogurt. Find yogurt amounts for fruit amounts {', '.join(map(str, inputs))} cups, in that order.",
                          "Keep yogurt per cup of fruit constant.", ("first yogurt amount", "second yogurt amount", "third yogurt amount"),
                          tuple(outputs))
        if family == "proportional_graph" and app:
            k, _ = p
            return Task.from_data(dict(kind="select",
                prompt=f"Distance y in kilometers is proportional to time x in hours: y={k}*x. What does point (1,{k}) mean?",
                hint="The first coordinate is time; the second is distance.",
                cards=[f"At zero hours, the distance is {k} kilometers.",
                       f"In one hour, the distance is {k} kilometers.",
                       f"In {k} hours, the distance is one kilometer."], answer=[1],
                explanation=f"(1,{k}) means {k} kilometers in one hour, the unit rate."))
        prompt = (f"Plot all three equivalent-ratio pairs for x:y={p[0]}:{p[1]}, using x={', '.join(map(str, inputs))}."
                  if family == "ratio_table" else f"For y={p[0]}*x, plot the origin, the unit-rate point, and the point with x={p[1]}.")
        points = [(int(x), int(y)) for x, y in zip(inputs, outputs)]
        return Task.from_data(dict(kind="plot", prompt=prompt,
            hint="Coordinates are (input, output). Include every requested pair.",
            explanation="Required points: " + "; ".join(f"({x}, {y})" for x, y in points) + ".",
            bounds=[0, 12, 0, 12], points=[list(point) for point in points], ordered=False, closed=False))
    if family == "proportion_test":
        pairs = tuple(zip(proof.givens[::2], proof.givens[1::2]))
        prefix = f"A machine charges a starting fee of {p[1]} dollars plus {p[0]} dollars per meter. " if app else ""
        prompt = prefix + "Pairs (x,y): " + ", ".join(f"({x},{y})" for x, y in pairs) + ". Find candidate k from the first nonzero input, decide whether all pairs fit y=k*x (yes/no), and predict y at the last input using that candidate."
        answers = (str(r[0]), "yes" if r[1] else "no", str(r[0]*pairs[-1][0]))
        labels = ("candidate k", "all pairs fit: yes/no", "candidate's last y")
        return Task.from_data(dict(kind="entry", prompt=prompt,
            hint="Equal differences alone are not enough. Check y=k*x for every pair, including x=0 when supplied.",
            labels=list(labels), answers=list(answers),
            explanation="Check: " + "; ".join(f"{label} = {value}" for label, value in zip(labels, answers)) + "."))
    if family in ("percent_part", "percent_change"):
        amount, percentage, mode = proof.givens
        if family == "percent_part":
            prompt = (f"A tank's full capacity is {amount} liters. Find {percentage}% of that capacity."
                      if mode == 0 else f"A measured {amount} liters is {percentage}% of a tank's full capacity. Find the full capacity.")
            answer = r[1] if mode == 0 else r[0]
            return _entry(prompt, "Convert percent to a fraction per hundred; multiply for a part and divide to recover the whole.",
                          ("liters",), (answer,))
        direction = "increase" if percentage > 0 else "decrease"
        prompt = (f"A price of {amount} dollars has a {abs(percentage)}% {direction}. Find the final price."
                  if mode == 0 else f"After a {abs(percentage)}% {direction}, a price is {amount} dollars. Find the original price.")
        return _entry(prompt, "The signed percent changes the original base. The multiplier is 1 plus the signed percent divided by 100.",
                      ("dollars",), (r[2] if mode == 0 else r[0],))
    if family in DATA_FAMILIES:
        context = "Tony records travel times" if app else "The team records reading times" if stage == "retention" else "Data"
        display = p[1::2] + p[::2][::-1] if app else p[::2] + p[1::2]
        prompt = f"{context} in minutes: {', '.join(map(str, display))}. "
        convention = "Exclude the overall median when splitting an odd-sized data set into lower and upper halves."
        if family == "data_display":
            base = {"prompt": prompt, "hint": "Keep every observation, including repeats. " + convention}
            if stage == "independent":
                return Task.from_data(dict(base, kind="dot_plot", minimum=0, maximum=20, denominator=1,
                    prompt=prompt + "Construct a dot plot, keeping repeated observations.",
                    values=list(map(str, p)), explanation=f"There are {len(p)} dots, one for each observation."))
            if app:
                labels = ["0 <= t < 5", "5 <= t < 10", "10 <= t < 15", "15 <= t < 20"]
                heights = [sum(lo <= value < lo+5 for value in p) for lo in (0, 5, 10, 15)]
                return Task.from_data(dict(base, kind="bars", labels=labels, values=heights, maximum=10,
                    prompt=prompt + "Construct a histogram using the labeled, left-inclusive and right-exclusive bins.",
                    histogram=True, explanation="Bin frequencies: " + ", ".join(map(str, heights)) + "."))
            return Task.from_data(dict(base, kind="box_plot", minimum=0, maximum=20, denominator=2,
                prompt=prompt + "Construct a box plot. " + convention, values=list(map(str, (r[4], r[6], r[3], r[7], r[5]))),
                explanation="Five-number summary: " + ", ".join(map(str, (r[4], r[6], r[3], r[7], r[5]))) + "."))
        if family == "data_context":
            return _entry(prompt + "Find the mean, mean absolute deviation (MAD), and interquartile range (IQR). " + convention,
                          "MAD averages distances from the mean. IQR is Q3 minus Q1. " + convention,
                          ("mean minutes", "MAD minutes", "IQR minutes"), (r[2], r[8], r[9]))
        return _entry(prompt + "Find the mean, median, and range.",
                      "Sort for the median; add and divide by the count for the mean; subtract the smallest from the largest for the range.",
                      ("mean minutes", "median minutes", "range minutes"), (r[2], r[3], r[5]-r[4]))
    if family == "frequency_count":
        frequencies = ", ".join(f"group {'ABCD'[i]}: {n}" for i, n in enumerate(p))
        return _entry(f"Tony's survey records these frequencies: {frequencies}. How many observations are recorded?",
                      "Each frequency counts observations, not just one category.", ("observations",), (r[0],))
    if family in ("event_probability", "empirical_probability"):
        a, b, c = p
        if family == "empirical_probability":
            return _entry(f"Observed spinner results: red {a}, blue {b}, green {c}. Use relative frequencies to estimate each color's probability.",
                          "Divide each count by the total. These estimates do not guarantee future outcomes.",
                          ("P(red)", "P(blue)", "P(green)"), tuple(r[1:]))
        prompt = f"A bag has {a} red, {b} blue, and {c} green tickets. Each individual ticket is equally likely. "
        labels = ("P(red or blue)", "P(green)") if app else ("P(red)", "P(not red)")
        answers = (r[1]+r[2], r[3]) if app else (r[1], 1-r[1])
        return _entry(prompt + "Find " + " and ".join(labels) + ".",
                      "Count tickets, not color names. An event and its complement have probabilities adding to one.",
                      labels, answers)
    if family in EVENT_FAMILIES:
        m, n, target, relation = p
        condition = f"sum {'equals' if relation == 0 else 'is at least'} {target}"
        prompt = f"Draw independently and uniformly from 1 through {m}, then 1 through {n}. The event is: {condition}. "
        if app:
            return _entry(prompt + "Count all ordered pairs, count event pairs, and give the event probability.",
                          "Each first draw can pair with every second draw. Keep the two draws in order.",
                          ("all pairs", "event pairs", "probability"), (r[1], r[0], r[2]))
        return Task.from_data({
            "kind": "tiles", "prompt": prompt + "Mark every event pair. Columns are first draws; rows are second draws.",
            "hint": "Use each row and column label to test the sum for that exact ordered pair.",
            "explanation": f"{r[0]} of {r[1]} equally likely ordered pairs satisfy the event; P = {r[2]}.",
            "columns": m, "rows": n, "counts": [int(r[0])],
            "cell_targets": [int(step.values[2]) for step in proof.steps[:-1]],
            "column_labels": [str(i) for i in range(1, m+1)], "row_labels": [str(i) for i in range(1, n+1)],
        })
    if family in ("triangle_construction", "rectangle_construction"):
        w, h = p
        triangle = family == "triangle_construction"
        area = r[1] if triangle else r[0]
        if app and triangle:
            return _entry(f"A triangular garden has base {w} meters and perpendicular height {h} meters. Find its area.",
                          "Two matching triangles make a parallelogram of base times height.",
                          ("square meters",), (area,))
        points = [[0, 0], [w, 0], [0, h]] if triangle else [[0, 0], [w, 0], [w, h], [0, h]]
        shape = "triangle" if triangle else "rectangle"
        return Task.from_data({
            "kind": "plot", "prompt": f"Design a {shape} of area {area} square grid units. Plot vertices in order. Any valid in-bounds {shape} with that area works.",
            "hint": "Choose a base and perpendicular height; a triangle has half the corresponding rectangle's area.",
            "explanation": "One checked example: " + "; ".join(f"({x}, {y})" for x, y in points) + ". Other valid constructions can work.",
            "bounds": [-8, 8, -8, 8], "points": points, "ordered": True, "closed": True,
            "constraints": {"vertices": len(points), "shape": shape, "area": str(area)},
        })
    if family in ("prism_volume", "prism_surface"):
        l, w, h, u = proof.givens
        prompt = f"A rectangular prism has length {l}, width {w}, and height {h} meters. "
        if family == "prism_volume":
            return _entry(prompt + f"Find its volume and how many cubes of edge {u} meter pack it exactly.",
                          "Multiply the three edges. Compare with one small cube's volume, not its edge.",
                          ("cubic meters", "packing cubes"), (r[0], r[2]))
        return _entry(prompt + "Find the areas of length-by-width, length-by-height, and width-by-height faces, then the total surface area.",
                      "There are two faces of each of the three rectangular types.",
                      ("length x width", "length x height", "width x height", "square meters"), (r[3], r[4], r[5], r[1]))
    if family in ("circle_measure", "round_volume"):
        radius, height = p
        if family == "circle_measure":
            return _entry(f"A circle has radius {radius} meters. Write circumference as C*pi meters and area as A*pi square meters. Enter C and A, not pi.",
                          "Circumference is 2*pi*r; area is pi*r squared. Keep the units distinct.",
                          ("C", "A"), (r[0], r[1]))
        return _entry(f"A cylinder and a cone each have radius {radius} meters and height {height} meters. A sphere has radius {radius} meters. Write each volume as V*pi cubic meters. Enter the three V coefficients.",
                      "Use r squared times h for a cylinder, one third of that for a cone, and four thirds of r cubed for a sphere.",
                      ("cylinder V", "cone V", "sphere V"), (r[2], r[3], r[4]))
    if family in IMAGE_FAMILIES:
        variant, x, y, w, h = p
        source = [(x, y), (x+w, y), (x, y+h)]
        image = [[int(a), int(b)] for a, b in zip(r[::2], r[1::2])]
        givens = "; ".join(f"{name}=({a},{b})" for name, (a, b) in zip("ABC", source))
        return Task.from_data({
            "kind": "plot", "prompt": f"Triangle {givens}. {image_rule(variant)[1]} Draw image vertices A, B, C in that order.",
            "hint": "Apply the whole stated sequence to each vertex, keeping the correspondence A, B, C.",
            "explanation": "Image A, B, C: " + "; ".join(f"({a}, {b})" for a, b in image) + ".",
            "bounds": [-8, 8, -8, 8], "points": image, "reference_points": [list(point) for point in source],
            "ordered": True, "closed": True,
        })
    if family in ("pythagorean_length", "coordinate_distance"):
        if family == "pythagorean_length":
            a, b, _, distance = r
            prompt = (f"A right triangle has one leg {a} meters and hypotenuse {distance} meters. Find the other positive leg."
                      if app else f"A right triangle has perpendicular legs {a} and {b} meters. Find the hypotenuse.")
            answer = b if app else distance
        else:
            x1, y1, x2, y2 = proof.givens
            prompt = f"Find the straight-line distance from ({x1}, {y1}) to ({x2}, {y2}) on a meter grid."
            answer = r[3]
        return _entry(prompt, "The squared hypotenuse equals the sum of the squared perpendicular legs. Lengths are nonnegative.",
                      ("meters",), (answer,))
    raise ValueError(f"No reviewed domain renderer for {family}")
