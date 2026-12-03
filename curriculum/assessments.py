"""Explicit, bounded fresh-assessment families; never rewrite arbitrary prose."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from fractions import Fraction
from functools import lru_cache
import hashlib
from itertools import combinations
import math
import random

from .course import CourseLesson, TASK_STAGES, Task
from . import domain_assessments
from .domain_models import DomainCertificate
from .equation_engine import (AlgebraicExpression, Equation, EquationCertificate, EquivalenceCertificate,
                              Variable, derive_equation, derive_equivalence as derive_affine_equivalence,
                              linear_equation, one_step_equation)
from .fraction_engine import (ComparisonExpression, EquivalenceExpression, FractionCertificate,
                              FractionExpression, RationalTerm, derive_comparison, derive_equivalence, derive_product,
                              derive_quotient, derive_sum)

PARAMETER_STAGES = ("independent", "application", "retention")
REVISION = 1
FAMILY_STAGE_REVISIONS = {
    ("kindergarten_story", "application"): 2,
    ("fraction_location", "independent"): 2,
    ("fraction_area", "independent"): 2,
    ("equivalent", "independent"): 3,
    ("equivalent_grade3", "independent"): 3,
    ("equivalent", "application"): 2,
    ("equivalent_grade3", "application"): 2,
    ("equivalent", "retention"): 2,
    ("equivalent_grade3", "retention"): 2,
}
Parameters = tuple[int, ...]


@dataclass(frozen=True)
class Binding:
    family: str
    source: str
    excluded: tuple[Parameters, ...]


# Source fingerprints make content changes require explicit re-review, rather
# than silently attaching an old generator to a revised lesson.
BINDINGS = {
    "K.CC.A.2": Binding("count", "54e3f813f52d52bd790b75ea3b8f07de6952b9d8a95379df57913f68addbd2c8", ((43,), (37,), (91,), (48,), (79,), (67,))),
    "K.CC.B.4c": Binding("one_more", "840dd7107cf598fa9a622143a9a90205bfaff108eff3abad239a160749f6f0a1",
                         ((3,), (4,), (5,), (6,), (7,), (8,), (9,))),
    "K.CC.B.4b": Binding("cardinality", "e06a69422fe916c3ea0ea1d4d93f57d5b65a6db46d45d4b1b4e706191f087b85",
                         ((4,), (5,), (6,), (7,), (8,), (9,))),
    "K.CC.B.5": Binding("count_collection", "934603920b51be00976a98f42e48a6f4bad3949771c23be637651a52e92ecc9f",
                        ((5,),(6,),(9,),(13,),(17,))),
    "K.CC.C.6": Binding("compare_groups", "be5dcbb5bd30015d1581e0557651ceb6a817eaf9af12760996d650476fe66536",
                        ((8,5),(4,6),(7,5),(4,4),(3,8),(2,8),(2,6),(6,8))),
    "K.CC.C.7": Binding("compare_numerals", "18cef53483a059909cf7166595abb57abd197d7509ef2c44c3c22ef480a3a167",
                        ((7,4),(8,5),(4,4),(9,2),(9,6),(2,6),(3,8),(5,4),(1,7),(10,8))),
    "K.OA.A.2": Binding("kindergarten_story", "a29a46f53016dd2cebf3c0b5ddb3161eb790745dfb110a36c73269f26a2e2bf4",
                        ((4,2),(5,3),(4,5),(6,3),(2,5),(6,4))),
    "K.OA.A.3": Binding("decompose_whole", "25d3e5a018a117b4435ed7b71950ef92e7d9e00556bf023eaf7a1b4c70ed955c",
                        ((6,), (7,), (8,), (9,))),
    "K.OA.A.5": Binding("binary", "4eb98d8d0b78cf8e9510444374f18f584664830c8f4de008f425c16a99757e9c", ((0,4,1),(1,5,2),(0,2,1),(1,4,2),(0,3,2),(0,1,3),(1,5,1),(0,2,2))),
    "K.NBT.A.1": Binding("teen", "745179126e7a29d2575f69adb39ac36d470425e4780b5e7595ac7869aa61ac73", ((14,),(15,),(16,),(18,))),
    "K.MD.B.3": Binding("sort_groups", "a546a821ec5fde75e40ed4bd5e02a531d4a681f282fd54679fc2f179bfea734b",
                        ((1,2,3),(2,3,4),(2,2,3),(1,2,4),(0,1,4))),
    "1.OA.A.1": Binding("word_problem", "fd4a5da9d80163354dd0bc958ea1ffd10f45fa3e9725f5908762570ac7c5b31a",
                        ((0,8,3),(0,8,5),(1,5,7),(2,4,5),(3,8,6),(0,6,4))),
    "1.OA.B.3": Binding("make_ten_strategy", "952bd8299ad2b99fae71f05bbf29a8e50f22618e1e4f44fc1cf6b513376152d4",
                        ((7,6),(8,3),(7,5),(9,4),(8,7),(6,9),(6,8),(5,8),(2,6,4))),
    "1.OA.D.7": Binding("balance_equations", "20b49b57aa92b6a60bea898487c519dc4af70cc4cccf7c5c394585ae0e52083c", ()),
    "1.MD.B.3": Binding("half_hour_clock", "b5295268103f6dfebc4747324958c3fb74e4bec1cf977786bad82bab63c6dbb9",
                        ((4,30),(3,0),(7,30),(8,30),(11,0),(2,30),(10,30))),
    "1.OA.C.6": Binding("binary", "b7ce09a3cb563e85693c2a4f1f3ebe213765ccfd72df9533ed3b7291304ea298", ((1,13,5),(1,18,6),(1,19,3),(0,13,4),(1,19,5),(0,12,6),(0,16,3),(0,9,8),(1,16,7))),
    "1.NBT.C.4": Binding("binary", "991d19bb693923c637149f03c4a4c832c377a8264d16afddc91d83193ce41290", ((0,59,6),(0,28,5),(0,46,7),(0,34,20),(0,61,30),(0,23,4),(0,37,8),(0,58,6))),
    "1.NBT.C.5": Binding("binary", "2a403661961189bfe2fe1ab97f7f98a48f843d5304d942d28bf9cbbe0846ed0b", ((0,36,10),(1,36,10),(0,47,10),(1,62,10),(0,35,10),(1,89,10),(0,48,10),(0,58,10),(1,58,10),(1,68,10),(0,62,10),(1,64,10))),
    "1.NBT.C.6": Binding("binary", "e3e4dbc57a66abc877b88a36f92bd78739b4d0edec24779c823cb026230a0912", ((1,90,60),(1,70,30),(1,80,50),(1,90,20),(1,60,60),(1,50,20),(1,40,10),(1,80,70))),
    "2.OA.A.1": Binding("two_step_story", "48f4552eb1d9640ebd50757f3f1a3dfa059e8939e87a7bb8e392e8a3b6cf69fb",
                        ((38,16,-9),(26,12,-9),(28,-9,15),(26,18,-7),(28,-9,6))),
    "2.OA.B.2": Binding("binary", "7ab4abadc136fd74dc2f823c297c33c8f952fef9beaeb516e6e14ee9c2fed354", ((0,9,8),(0,8,7),(0,6,9),(0,7,6),(0,9,7),(0,5,8),(0,4,9),(0,6,6))),
    "2.OA.C.3": Binding("parity_pairs", "97687244e0955c31433540635cf3409e94113973104508428ea814a403566df6",
                         ((5,), (8,), (9,), (11,), (12,), (14,), (16,), (17,), (18,), (20,))),
    "2.OA.C.4": Binding("row_array", "fffc4e9a893676fcb77109b404ac0ca816f24a2637bf51b7140102ba6feb4d1e", ((5,3),(3,4),(3,2),(4,2),(1,5),(2,2),(1,4),(2,5),(4,5))),
    "2.NBT.B.5": Binding("binary", "05e3919b989be665afff2f73a868589581bd9d82862a417bc26c1a9e3bdc5145", ((1,63,28),(1,63,23),(1,86,22),(0,12,4),(1,18,5),(0,40,23),(0,64,22),(1,76,38),(0,47,26),(0,52,29),(1,61,27),(0,38,45),(1,72,36),(0,48,27),(1,63,26))),
    "2.NBT.A.4": Binding("compare_three_digit", "a0a5d8bad8f1b16d7a1c828c50ac3022811bc32e0d6bae1b58931f42fe51e0cc",
                         ((582,528),(504,499),(472,527),(836,796),(618,581),(618,605),(581,605),
                          (426,462),(591,519),(308,380),(700,70),(245,245),(617,671))),
    "2.NBT.B.7": Binding("binary", "5fe6e6a1c9ac55bc6a2322c996821822cdeab0cefe7fdb93068eb45e8055df67", ((0,326,158),(0,368,457),(0,584,239),(1,603,275),(1,742,368),(0,475,268),(0,519,386),(1,900,456),(1,731,285))),
    "2.MD.A.4": Binding("ruler_difference", "0422540f0b4770788177ccac8718decdf31805641e27194651fe704a378c1123", ((0,7,4),(1,12,5))),
    "2.MD.B.6": Binding("number_line_move", "b5ecbc50028894332b632b650ea9589b04d130d68f628c82be83afd310f17265", ((31,12,0),(72,8,0),(90,6,1),(9,5,1),(12,7,1),(3,4,0),(7,4,0),(3,8,0),(0,10,0),(10,10,0))),
    "2.MD.C.8": Binding("coin_money", "9c7faf49a34d4a58f00777d2e1ac1c11288607d69f64523c5c81d911620d0671", ((0,3,0,2),(0,2,0,3),(1,0,2,0),(1,2,1,0),(1,0,1,0))),
    "3.OA.A.1": Binding("multiply", "6e347530a99dd22e36f315663737787aa02b1a08a74cc2de4982300344061e27", ((4,6),(3,4),(5,5),(7,2))),
    "3.OA.A.2": Binding("divide", "a277b0e8a5485e5a734cd3aa3dd8b2a2332aef46e7b7b425f3256ae564b6d25b", ((35,5),(56,7),(77,7),(60,6),(56,8))),
    "3.OA.A.3": Binding("group_story", "8f56345c57bf550487f7d6b44d707ebc63254294e93f23ef67592a221fff6a82",
                        ((4,9,0),(8,7,0),(6,9,0),(7,9,0),(8,9,0),(6,8,0))),
    "3.OA.A.4": Binding("group_unknown", "006b25e245c062f0c24373eadb69adc1ab315bbeb1b7c9e37db58280a4529507",
                        ((7,8,0),(9,6,0),(9,7,0),(6,8,0),(4,9,0),(8,9,0))),
    "3.NBT.A.2": Binding("binary", "c249f911cacd71b556e2cd32dd2c906c5757f87c04883743a1793dd54fd5bcd5",
                         ((0,425,367),(0,348,276),(1,905,478),(0,456,389),(1,700,265))),
    "3.NF.A.1": Binding("fraction_model", "f8351ca5550139a64a65e29ee1f803daf2e3d0a41c7a8fbdbb631abdc2840f53", ((3,8),(1,8),(3,4),(1,6),(5,8),(2,3))),
    "3.NF.A.2b": Binding("fraction_location", "ca7511a64fb49df47ecb92c3daa1e2e6fe452f694e404d23c6f3a338470837e2",
                         ((3,4),(1,1),(5,4),(4,6),(7,6),(7,8),(3,8),(1,8))),
    "3.NF.A.3b": Binding("equivalent_grade3", "97a4a76f9bb4cf5a8ad5ec45cc10b4aefc7ca36dcaa62fc922394195e5942969",
                         ((2,3,6),(1,2,4),(1,3,6),(3,4,8),(2,4,2),
                          (3,6,2),(1,2,6),(2,6,3))),
    "3.NF.A.3c": Binding("whole_fraction", "0e622e6a57e14fd07f91c413b168ddd0c43e0a4eadc71f423793bc500023ea53",
                          ((3,3),(2,4),(3,4),(3,6))),
    "3.NF.A.3d": Binding("fraction_compare", "401914a8ae3a3df1f710920b3dcb303af0130b43d381fb011b875324da6284d5", ((2,6,5,6),(1,4,1,8),(2,8,5,8),(2,3,2,8),(3,4,3,8),(3,6,4,6))),
    "3.MD.C.7b": Binding("area", "957d834c3fb0b5909124ee44edc746b2f60083a638e6be7191921ad5b648eedc", ((6,4),(3,4),(7,4),(5,3),(2,2),(6,8),(6,3),(6,5))),
    "4.NBT.B.4": Binding("binary", "b64e533ee71997d3dfb51d062a70a72788d47bcee8054201e16087be97fa2e3c", ((0,3648,2579),(0,4786,2957),(1,8003,2468))),
    "4.NBT.B.5": Binding("multiply", "a41f1b519f62362d0a0e1fead257e22c93ef92e8315515de9df2ff10e5fee31f", ((23,14),(2314,4),(3105,6),(27,34),(46,25))),
    "4.NF.A.1": Binding("equivalent", "60b7673232ec56aa97381f50ef1c9aaabe373c5d1cf22ba476f548e689c1fb01", ((3,5,10),(1,2,4),(2,3,6),(3,4,8),(4,10,100))),
    "4.NF.A.2": Binding("fraction_compare", "3e811e1c18ea65e7a5ceb0ffab53cc267ec430d161c5949044121cc82bc98fd3", ((1,2,2,6),(2,3,5,6),(3,4,2,3),(3,5,7,10),(5,8,3,4),(5,6,3,4))),
    "4.NF.B.3a": Binding("fraction_add", "c554c02036f1f1954a362a4e7731fc44d8156295e982ae054d4f6d95193eb4aa", ((0,1,6,4,6),(0,2,8,3,8),(1,7,10,2,10),(0,4,6,1,6),(1,7,8,3,8))),
    "4.MD.A.3": Binding("rectangle", "52292553a557f2c1749121b97ad52a2ec456f44c3aca1cdf02401fe235e91de6", ((8,3),(9,4),(3,4),(5,5),(3,7))),
    "5.NBT.B.7": Binding("decimal", "e9b3dae67c5d2d150ee7ea6a373419da03abc9229f3e9f45f07f5ce56cf75002", ((0,235,140),(0,428,135),(1,800,347))),
    "5.NBT.A.3a": Binding("decimal_place", "ccfc5d40660961f1d6ef688f37cc8ebbab84fc6fa395da1ceb7a7a7c5ac85568",
                          ((4,263,1000),(3,407,1000),(6,25,1000),(2,8,100),(3,47,1000))),
    "5.NF.A.1": Binding("fraction_add", "0c15fc9dfc9ba0c02c423fc74d544f0bec40f2751d000d394220dc761b8a3760", ((0,2,3,3,4),(0,1,3,1,4),(1,5,6,1,4),(0,3,2,2,3),(1,9,4,5,8))),
    "5.NF.A.2": Binding("fraction_story", "c2e42e3f0672c7c94533ee11350c8a6107889705bc197820472da1cf569e933b",
                         ((0,1,4,2,3),(0,2,3,3,4),(1,5,6,1,4),
                          (0,3,5,1,2),(1,7,8,2,3),(2,1,3,1,2))),
    "5.NF.B.4a": Binding("fraction_times", "8621e01d1f2c38f976ae9d71445de84ddac507049d6542047625b32dc7cfa585", ((3,5,6),(2,3,4),(3,5,2),(1,4,6),(2,7,3))),
    "5.NF.B.4b": Binding("fraction_area", "ce2e9aacf1b0a288c19ce7dea1b9f5600bc329841b866f51fc1223af98bc75b8", ((1,2,1,4),(1,2,2,3),(1,2,3,4),(2,3,3,5),(2,5,1,3),(4,10,5,10))),
    "5.MD.C.5b": Binding("volume", "fba8943ef4386572215a06341009244cbba1a2eeacec79f892f50e4ccc698b9b", ((4,2,3),(3,2,2),(5,3,4),(2,3,4),(1,3,4))),
    "6.RP.A.3b": Binding("rate", "69476f12500f23e23a9ff42e66f3789bb9ccb1ea1f4513f1475d750b2e1321f6", ((3,18),(4,6),(3,150),(7,14),(4,24))),
    "6.NS.A.1": Binding("fraction_divide", "bb7b2361c8be368cd706be21236faaa9b97b84dab0e1a6ffecd63c39b63b57f9", ((3,4,1,8),(3,2,1,4),(2,3,4,5),(5,6,1,3),(3,5,9,10))),
    "6.EE.A.4": Binding("affine_equivalence", "42b1a7729f2866d4ca2f029c624354f78f4da6dec10b18143e62818a3ce91f67",
                        ((2, 3, 0), (3, 1, 0))),
    "6.EE.B.7": Binding("one_step", "ae38212a8af397a4ce6710277486db3fa59fe285f9cebf7341cdc5293e247864", ((1,1,2,4,1),(0,5,2,6,1),(1,3,1,15,1),(0,1,2,2,1),(1,2,3,4,1))),
    "7.NS.A.1d": Binding("signed_sum", "a876a6230923f6c026a2af3267ffcca7edc89afcf3b247a4ce09c3ea26529915", ((-3,7,3,1),(-4,9,4,1),(5,-3,6,2),(-5,10,5,2),(2,-3,2,4))),
    "7.NS.A.2c": Binding("signed_product", "220cd243b8bad0869812e708b1007677bcc755c7fca9963cfd76e1c08cc176b4", ((0,-5,2,4,1),(1,3,1,-1,2),(0,-3,4,8,1),(0,-2,5,5,3),(0,-2,3,1,2))),
    "7.EE.B.4a": Binding("linear", "41101168db3e8222006d273f101a88611b1d43dbf3bc17f1922f6eafb3418d7c", ((3,2,14),(2,3,11),(3,3,18),(2,4,14))),
    "8.EE.A.1": Binding("powers", "996820496524a9201a958bf789a8c5da92eace233d03796315f8f47c16873158", ((0,2,3,-5),(1,2,4,2),(0,2,3,-2),(0,5,0,2))),
    "8.EE.C.7b": Binding("two_sides", "e376f1c48b33140ecb091389a2eafbe51766ff0bbc143f41379a42d4614c6bfe", ()),
    "8.F.B.4": Binding("slope", "102424a1856297428eef7bee65b0d904d47340b9ead60dbf93b379592dd65bc4", ((1,5,3,11),(0,2,2,8),(0,1,2,5),(0,-1,2,3),(0,10,4,22))),
    "ALG.A.REI.3": Binding("linear", "45fd93b473c148654fc1e03aae3e58bf359b3ac38c49adc3e5a5190b24fe5d28", ((2,3,11),(3,4,19),(-2,5,11),(2,-2,10))),
    "ALG.F.BF.2": Binding("arithmetic", "abb3dedefc89e685230132712481bc506b20596113bb255ad07be6e024bb74e0", ((3,4,6),(5,3,8),(10,-3,3))),
}

BINDINGS.update({key: Binding(*spec) for key, spec in domain_assessments.SPECS.items()})

SCOPES = {
    "count": "consecutive counting within 100",
    "one_more": "finding one more from visual groups, constructing a set and recalling a successor through seventeen",
    "count_collection": "counting organized sets through twenty and scattered sets through ten, and constructing requested sets",
    "cardinality": "counting sets, interpreting the final count after rearrangement and constructing a matching set",
    "sort_groups": "counting, ordering and comparing three categories in mixed lists of at most ten items",
    "compare_groups": "comparing two groups of zero through ten displayed dots or described objects as more, fewer or equal",
    "compare_numerals": "comparing written numbers from zero through ten using symbols, a marker story and true statements",
    "compare_three_digit": "comparing three-digit numerals and described hundreds, tens and ones, and identifying the decisive place",
    "kindergarten_story": "joining and separating within ten with unknown starts, changes or results, using dots, two-color story models and equations",
    "decompose_whole": "finding two distinct pairs, constructing a two-color part-whole model and finding a missing part within ten",
    "decimal_place": "writing decimal quantities from place-value names and identifying a hundredths digit's value",
    "number_line_move": "whole-number start and landing points and distances within 100, with steps of 1 through 12",
    "word_problem": "joining, separating and comparing stories within 20 with selected unknown starts, changes and differences",
    "make_ten_strategy": "splitting or grouping addends to make ten, selecting total-preserving strategies and checking related facts",
    "balance_equations": "checking equal and unequal two-sided sums, explaining equal values and completing a missing addend",
    "two_step_story": "two successive additions or subtractions within 100, with unknown final or starting amounts",
    "half_hour_clock": "reading analog clocks and converting worded whole-hour and half-hour times",
    "coin_money": "mixed coin totals, dollar notation and spending from those totals",
    "ruler_difference": "reading two aligned strips on a whole-unit ruler and comparing or finding a missing length",
    "row_array": "writing equal-addend row equations from arrays, equal-row stories and total-and-row retrieval",
    "parity_pairs": "identifying odd and even quantities, counting pairs and leftovers, and constructing two-row pair models",
    "binary": "addition and subtraction in the lesson's grade-level number range",
    "teen": "constructing a full ten and extra ones, interpreting a story, and recording a missing addend",
    "multiply": "whole-number products", "divide": "whole-number equal sharing and grouping",
    "group_story": "equal-group arrays and one-step multiplication, sharing and grouping stories within 100",
    "group_unknown": "unknown factors, products, dividends, divisors and quotients in nonzero whole-number facts within 100",
    "fraction_model": "constructing proper fractions with equal-part strips",
    "fraction_location": "locating fractional distances up to two wholes, with a choice of Grade 3 partitions in independent practice",
    "whole_fraction": "whole numbers expressed and located using fractional units",
    "fraction_compare": "proper fractions of the same whole; grade 3 uses unequal shared-numerator or shared-denominator pairs, grade 4 uses different numerators and denominators up to 12 with a supported common unit or half benchmark",
    "fraction_area": "constructing overlapping proper-fraction bands, and counting square tiles and calculating fractional area",
    "area": "area of a single rectangle", "rectangle": "rectangle area and perimeter",
    "equivalent": "constructing equivalent proper-fraction strips, ordering a bounded explanation and writing equivalent fractions with chosen supported denominators",
    "equivalent_grade3": "constructing strips, ordering a bounded explanation and writing equivalent proper fractions and wholes with chosen supported denominators",
    "fraction_add": "fraction addition and nonnegative subtraction",
    "fraction_story": "same-container fraction stories with totals, remainders and missing starts",
    "decimal": "decimal addition and subtraction to hundredths",
    "fraction_times": "a fraction multiplied by a whole number",
    "volume": "volume of one rectangular prism", "rate": "constant unit rates",
    "fraction_divide": "division of positive fractions", "one_step": "one-step positive rational equations",
    "signed_sum": "sums of three signed rational numbers",
    "signed_product": "signed rational multiplication and division",
    "affine_equivalence": "distributive-property equivalence, a grouped-token context and missing constants",
    "linear": "two-step linear equations (not inequalities)",
    "powers": "same-base exponent products and quotients",
    "two_sides": "linear equations with variables on both sides",
    "slope": "rate and initial value from two points",
    "arithmetic": "terms of arithmetic sequences (not geometric sequences)",
}


SCOPES.update(domain_assessments.SCOPES)


def source_fingerprint(lesson: CourseLesson) -> str:
    signature = repr(lesson)
    constraints = tuple((stage, lesson.task(stage).answer_denominators)
                        for stage in TASK_STAGES if lesson.task(stage).answer_denominators)
    if constraints:
        signature += repr(constraints)
    fraction_denominators = tuple((stage, lesson.task(stage).answer_fraction_denominators)
                                  for stage in TASK_STAGES if lesson.task(stage).answer_fraction_denominators)
    if fraction_denominators:
        signature += repr(("answer_fraction_denominators", fraction_denominators))
    formats = tuple((stage, lesson.task(stage).answer_formats)
                    for stage in TASK_STAGES if lesson.task(stage).answer_formats)
    if formats:
        signature += repr(("answer_formats", formats))
    multiples = tuple((stage, lesson.task(stage).answer_multiples)
                      for stage in TASK_STAGES if lesson.task(stage).answer_multiples)
    if multiples:
        signature += repr(("answer_multiples", multiples))
    decompositions = tuple((stage, lesson.task(stage).decomposition_total)
                           for stage in TASK_STAGES if lesson.task(stage).decomposition_total is not None)
    if decompositions:
        signature += repr(("decomposition_total", decompositions))
    one_to_one = tuple(stage for stage in TASK_STAGES if lesson.task(stage).one_to_one)
    if one_to_one:
        signature += repr(("one_to_one", one_to_one))
    collections = tuple((stage, lesson.task(stage).collection)
                        for stage in TASK_STAGES if lesson.task(stage).collection)
    if collections:
        signature += repr(("collection", collections))
    clocks = tuple((stage, lesson.task(stage).clock)
                   for stage in TASK_STAGES if lesson.task(stage).clock)
    if clocks:
        signature += repr(("clock", clocks))
    rulers = tuple((stage, lesson.task(stage).ruler)
                   for stage in TASK_STAGES if lesson.task(stage).ruler)
    if rulers:
        signature += repr(("ruler", rulers))
    row_equations = tuple((stage, lesson.task(stage).row_equation, lesson.task(stage).show_array)
                          for stage in TASK_STAGES if lesson.task(stage).row_equation)
    if row_equations:
        signature += repr(("row_equation", row_equations))
    order_dependencies = tuple((stage, lesson.task(stage).order_dependencies)
                               for stage in TASK_STAGES if lesson.task(stage).order_dependencies)
    if order_dependencies:
        signature += repr(("order_dependencies", order_dependencies))
    splits = tuple(stage for stage in TASK_STAGES if lesson.task(stage).vertical_split)
    if splits:
        signature += repr(("vertical_split", splits))
    tens_rows = tuple(stage for stage in TASK_STAGES if lesson.task(stage).blue_tens_rows)
    if tens_rows:
        signature += repr(("blue_tens_rows", tens_rows))
    strip_partitions = tuple((stage, lesson.task(stage).strip_partitions)
                             for stage in TASK_STAGES if lesson.task(stage).strip_partitions)
    if strip_partitions:
        signature += repr(("strip_partitions", strip_partitions))
    fraction_area_models = tuple((stage, lesson.task(stage).fraction_area_model)
                                 for stage in TASK_STAGES if lesson.task(stage).fraction_area_model)
    if fraction_area_models:
        signature += repr(("fraction_area_model", fraction_area_models))
    partition_choices = tuple((stage, lesson.task(stage).partition_choices)
                              for stage in TASK_STAGES if lesson.task(stage).partition_choices)
    if partition_choices:
        signature += repr(("partition_choices", partition_choices))
    for name in ("cell_targets", "column_labels", "row_labels", "reference_points", "solution_relation"):
        values = tuple((stage, getattr(lesson.task(stage), name))
                       for stage in TASK_STAGES if getattr(lesson.task(stage), name))
        if values:
            signature += repr((name, values))
    return hashlib.sha256(signature.encode()).hexdigest()


def binding_for(lesson: CourseLesson) -> Binding | None:
    binding = BINDINGS.get(lesson.id)
    return binding if binding is not None and binding.source == source_fingerprint(lesson) else None


def definition(lesson: CourseLesson, stage: str) -> str:
    binding = binding_for(lesson)
    if binding is None or stage not in PARAMETER_STAGES:
        raise ValueError("This lesson stage has no reviewed fresh-assessment binding")
    signature: tuple[object, ...] = (REVISION, binding, stage)
    if (revision := FAMILY_STAGE_REVISIONS.get((binding.family, stage))) is not None:
        signature += (revision,)
    return hashlib.sha256(repr(signature).encode()).hexdigest()


def mathematical_key(family: str, values: Parameters) -> str:
    canonical: tuple[object, ...] = values
    if family in domain_assessments.SCOPES:
        canonical = domain_assessments.canonical(family, values)
    elif family in ("multiply", "area", "rectangle", "volume", "make_ten_strategy", "sort_groups"):
        canonical = tuple(sorted(values))
    elif family == "balance_equations":
        a, b, c, d = values
        sides = (tuple(sorted((a, b))), tuple(sorted((c, d))))
        canonical = tuple(sorted(sides))
    elif family == "row_array":
        canonical = tuple(sorted(values))
    elif family == "fraction_location":
        canonical = (Fraction(*values),)
    elif family == "equivalent_grade3":
        n, d, target = values
        canonical = (Fraction(n, d), target)
    elif family == "decimal_place":
        whole, numerator, denominator = values
        canonical = (Fraction(whole) + Fraction(numerator, denominator),)
    elif family in ("compare_groups", "compare_numerals", "compare_three_digit", "kindergarten_story"):
        canonical = tuple(sorted(values))
    elif family in ("group_story", "group_unknown"):
        a, b, _ = values
        canonical = tuple(sorted((a, b)))
        family = "group_fact"
    elif family in ("binary", "decimal"):
        op, a, b = values
        canonical = (op, *sorted((a, b))) if op == 0 else values
    elif family in ("fraction_add", "signed_product"):
        op, a, b, c, d = values
        operands = (Fraction(a, b), Fraction(c, d))
        canonical = (op, *(sorted(operands) if op == 0 else operands))
    elif family == "fraction_story":
        _, a, b, c, d = values
        canonical = tuple(sorted((Fraction(a, b), Fraction(c, d))))
    elif family == "fraction_divide":
        a, b, c, d = values
        canonical = (Fraction(a, b), Fraction(c, d))
    elif family in ("fraction_compare", "fraction_area"):
        a, b, c, d = values
        canonical = tuple(sorted((Fraction(a, b), Fraction(c, d))))
    elif family == "number_line_move":
        start, distance, direction = values
        end = start + distance if direction == 0 else start - distance
        canonical = tuple(sorted((start, end)))
    elif family == "ruler_difference":
        _, a, b = values
        canonical = tuple(sorted((a, b)))
    elif family == "word_problem":
        _, a, b = values
        canonical = tuple(sorted((a, b)))
    elif family == "two_step_story":
        start, first, second = values
        canonical = (start, *sorted((first, second)))
    elif family == "signed_sum":
        a, b, c, d = values
        canonical = tuple(sorted((Fraction(a, d), Fraction(b, d), Fraction(c, d))))
    elif family == "one_step":
        op, a, b, c, d = values
        canonical = (op, Fraction(a, b), Fraction(c, d))
    elif family == "affine_equivalence":
        a, b, _ = values
        canonical = (a, b)
    elif family == "powers" and values[0] == 0:
        op, base, m, n = values
        canonical = (op, base, *sorted((m, n)))
    elif family == "fraction_times":
        n, d, whole = values
        canonical = (Fraction(n, d), whole)
    return hashlib.sha256(repr((family, canonical)).encode()).hexdigest()


def difficulty_level(family: str, values: Parameters) -> int:
    """Return a stable 1-3 level for a reviewed fresh assessment."""
    if family in domain_assessments.SCOPES:
        return domain_assessments.difficulty(family, values)
    if family in ("equivalent", "equivalent_grade3"):
        n, d, target = values
        if family == "equivalent_grade3":
            if d <= 3 and target <= 6:
                return 1
            if n == 2 and d == 4 and target == 8:
                return 2
            return 3
        if d <= 3 and target <= 6:
            return 1
        if d <= 4 and target <= 8:
            return 2
        return 3
    if family == "fraction_location":
        n, d = values
        if n <= d and d <= 4:
            return 1
        if n <= d and d <= 6:
            return 2
        return 3
    if family == "fraction_area":
        a, b, c, d = values
        if max(a, b, c, d) <= 4:
            return 1
        if max(a, b, c, d) <= 5:
            return 2
        return 3
    if family == "fraction_add":
        return 1 if max(values[1], values[3]) <= 4 else 2 if max(values[1], values[3]) <= 8 else 3
    if family == "fraction_compare":
        return 1 if max(values[1], values[3]) <= 4 else 2 if max(values[1], values[3]) <= 8 else 3
    return 1


def _raw_parameters(key: str) -> tuple[Parameters, ...]:
    family = BINDINGS[key].family
    if family in domain_assessments.SCOPES:
        return domain_assessments.raw_parameters(family)
    if family == "count":
        return tuple((start,) for start in range(2, 95))
    if family == "one_more":
        return tuple((n,) for n in range(17))
    if family == "count_collection":
        return tuple((n,) for n in range(1, 21))
    if family == "parity_pairs":
        return tuple((n,) for n in range(1, 21))
    if family == "cardinality":
        return tuple((n,) for n in range(1, 21))
    if family == "sort_groups":
        triples = (counts for counts in combinations(range(7), 3) if 3 <= sum(counts) <= 10)
        return tuple(counts[(sum(counts) % 3):] + counts[:(sum(counts) % 3)] for counts in triples)
    if family in ("compare_groups", "compare_numerals"):
        return tuple((b, a) if (a * 7 + b * 11) % 5 < 2 else (a, b)
                     for a in range(11) for b in range(a, 11))
    if family == "kindergarten_story":
        return tuple((b, a) if (a * 7 + b * 11) % 2 else (a, b)
                     for a in range(11) for b in range(a, 11) if a + b <= 10)
    if family == "decompose_whole":
        return tuple((n,) for n in range(2, 11))
    if family == "decimal_place":
        return tuple((whole, numerator, denominator) for whole in range(7)
                     for denominator in (100, 1000) for numerator in range(1, 50))
    if family == "compare_three_digit":
        pairs = ([(100*h + 10*t + u, 100*(h + 1) + 10*(9 - t) + 9 - u)
                  for h in range(1, 9) for t in (0, 3, 6, 9) for u in (0, 2, 5, 8)]
                 + [(100*h + 10*t + u, 100*h + 10*(t + 1) + 9 - u)
                    for h in range(1, 10) for t in (0, 2, 4, 6, 8) for u in (0, 3, 6, 9)]
                 + [(100*h + 10*t + u, 100*h + 10*t + u + 1)
                    for h in range(1, 10) for t in (0, 3, 6, 9) for u in (0, 2, 4, 6, 8)]
                 + [(n, n) for h in range(1, 10) for t in (0, 3, 6, 9)
                    for u in (0, 2, 5, 8) for n in (100*h + 10*t + u,)])
        return tuple((b, a) if int(hashlib.sha256(f"{a}:{b}".encode()).hexdigest()[:8], 16) % 2
                     else (a, b) for a, b in pairs)
    if family == "number_line_move":
        return tuple((start, distance, direction) for start in range(101)
                     for distance in range(1, 13) for direction in (0, 1)
                     if 0 <= (start + distance if direction == 0 else start - distance) <= 100)
    if family == "teen":
        return tuple((n,) for n in range(11, 20))
    if family == "half_hour_clock":
        return tuple((hour, minute) for hour in range(1, 13) for minute in (0, 30))
    if family == "row_array":
        return tuple((a, b) if (a+b) % 2 == 0 else (b, a)
                     for a in range(1, 6) for b in range(a, 6))
    if family == "fraction_location":
        return tuple((n, d) for d in (8, 6, 4, 3, 2) for n in range(1, 2*d))
    if family in ("group_story", "group_unknown"):
        return tuple((a, b, (a * 7 + b * 11) % 6)
                     for a in range(1, 11) for b in range(a, 11))
    if family == "ruler_difference":
        return tuple(((longer + shorter) % 2, longer, shorter) if longer % 2
                     else ((longer + shorter) % 2, shorter, longer)
                     for longer in range(2, 13) for shorter in range(1, longer))
    if family == "coin_money":
        return tuple((q, d, n, p) for q in range(4) for d in range(4)
                     for n in range(3) for p in range(5)
                     if sum(count > 0 for count in (q, d, n, p)) >= 2
                     and 10 <= 25*q + 10*d + 5*n + p <= 119)
    if family == "word_problem":
        return tuple((int(hashlib.sha256(f"{a}:{b}".encode()).hexdigest()[:8], 16) % 4, a, b)
                     for a in range(1, 11) for b in range(a, 21-a))
    if family == "make_ten_strategy":
        taught = {tuple(sorted(pair)) for pair in BINDINGS[key].excluded if len(pair) == 2}
        pairs = tuple((a, b) if (a + b) % 2 == 0 else (b, a)
                      for a in range(2, 10) for b in range(a, 10) if a + b > 10)
        triples = tuple((a, 10 - a, c) for a in range(1, 6) for c in range(1, 10)
                        if c not in (a, 10 - a)
                        and all(tuple(sorted(pair)) not in taught
                                for pair in combinations((a, 10 - a, c), 2)))
        return pairs + triples
    if family == "balance_equations":
        taught = {(3, 5), (4, 7), (3, 9), (2, 6), (2, 5), (4, 6),
                  (3, 3), (3, 6), (4, 5), (5, 7), (3, 4)}
        return tuple((a, total-a, c, total-c)
                     for total in range(4, 20)
                     for a in range(1, total // 2 + 1)
                     for c in range(a + 1, total // 2 + 1)
                     if (a, total-a) not in taught and (c, total-c) not in taught)
    if family == "two_step_story":
        return tuple((start, first, second)
                     for start in range(12, 90, 7)
                     for first in (-15, -12, -9, -6, -3, 3, 6, 9, 12, 15)
                     for second in (-15, -12, -9, -6, -3, 3, 6, 9, 12, 15)
                     if 0 <= start + first <= 100 and 0 <= start + first + second <= 100)
    if family in ("binary", "decimal"):
        if key == "K.OA.A.5":
            a_values, b_values, limit, operations = range(6), range(6), 5, (0, 1)
        elif key in ("1.OA.C.6", "2.OA.B.2"):
            a_values, b_values, limit, operations = range(20), range(10), 20, (0, 1)
        elif key == "1.NBT.C.4":
            a_values, b_values, limit, operations = range(10, 90), (*range(1, 10), *range(10, 90, 10)), 99, (0,)
        elif key == "1.NBT.C.5":
            a_values, b_values, limit, operations = range(10, 90), (10,), 99, (0, 1)
        elif key == "1.NBT.C.6":
            a_values, b_values, limit, operations = range(10, 100, 10), range(10, 100, 10), 99, (1,)
        elif key == "2.NBT.B.5":
            a_values, b_values, limit, operations = range(11, 100, 3), range(2, 90, 3), 100, (0, 1)
        elif key == "2.NBT.B.7":
            a_values, b_values, limit, operations = range(101, 900, 13), range(11, 500, 17), 1000, (0, 1)
        elif key == "3.NBT.A.2":
            a_values, b_values, limit, operations = range(0, 1001, 29), range(0, 1001, 31), 1000, (0, 1)
        elif family == "decimal":
            a_values, b_values, limit, operations = range(121, 9000, 157), range(14, 2000, 73), 10000, (0, 1)
        else:
            a_values, b_values, limit, operations = range(1001, 9999, 137), range(111, 8000, 211), 20000, (0, 1)
        return tuple((op, a, b) for op in operations for a in a_values for b in b_values
                     if 0 <= (a + b if op == 0 else a - b) <= limit)
    if family in ("multiply", "divide", "area", "rectangle"):
        if key == "4.NBT.B.5":
            return tuple((a, b) for a in range(12, 100, 7) for b in range(12, 100, 11)) + tuple(
                (a, b) for a in range(101, 2000, 113) for b in range(2, 10))
        if family == "divide":
            return tuple((a*b, a) for a in range(2, 11) for b in range(2, 13) if a*b <= 100)
        return tuple((a, b) for a in range(2, 11 if family != "rectangle" else 21)
                     for b in range(2, 11 if family != "rectangle" else 21))
    denominators = (2, 3, 4, 5, 6, 8, 10, 12)
    if family == "fraction_model":
        return tuple((n, d) for d in (2, 3, 4, 6, 8) for n in range(1, d))
    if family == "whole_fraction":
        return tuple((whole, denominator) for whole in range(1, 4)
                     for denominator in (2, 3, 4, 6, 8))
    if family == "fraction_compare":
        choices = (2, 3, 4, 6, 8) if key == "3.NF.A.3d" else denominators
        return tuple((a, b, c, d) for b in choices for a in range(1, b)
                     for d in choices for c in range(1, d)
                     if (a, b) != (c, d)
                     and ((a == c or b == d) if key == "3.NF.A.3d" else
                          (a != c and b != d and
                           (any(t % b == 0 and t % d == 0 for t in denominators + (100,))
                            or (2*a-b)*(2*c-d) <= 0))))
    if family == "fraction_area":
        return tuple((a, b, c, d) for b in range(2, 7) for a in range(1, b)
                     for d in range(2, 7) for c in range(1, d) if math.lcm(b, d) <= 12)
    if family in ("equivalent", "equivalent_grade3"):
        if family == "equivalent_grade3":
            denominators = (2, 3, 4, 6, 8)
            return tuple((n, d, target) for d in denominators for n in range(1, d + 1)
                         for target in denominators if target > d and target % d == 0)
        return tuple((n, d, target) for d in denominators for n in range(1, d)
                     for target in denominators if target > d and target % d == 0)
    if family in ("fraction_add", "fraction_divide"):
        return tuple((op, a, b, c, d) if family == "fraction_add" else (a, b, c, d)
                     for op in ((0, 1) if family == "fraction_add" else (0,))
                     for b in denominators for a in range(1, b)
                     for d in denominators for c in range(1, d)
                     if (key != "4.NF.B.3a" or b == d)
                     and (key != "5.NF.A.1" or b != d)
                     and (op != 1 or a*d >= c*b))
    if family == "fraction_times":
        return tuple((n, d, whole) for d in range(2, 13) for n in range(1, d) for whole in range(2, 13))
    if family == "fraction_story":
        amounts = sorted({Fraction(n, d) for d in (2, 3, 4, 5, 6, 8, 10, 12) for n in range(1, d)})
        result: list[Parameters] = []
        for index, smaller in enumerate(amounts):
            for larger in amounts[index + 1:]:
                if smaller.denominator == larger.denominator:
                    continue
                digest = hashlib.sha256(f"{smaller}:{larger}".encode()).hexdigest()
                variant = int(digest[:8], 16) % 3
                first, second = (larger, smaller) if variant == 1 else (smaller, larger)
                result.append((variant, first.numerator, first.denominator, second.numerator, second.denominator))
        return tuple(result)
    if family == "volume":
        return tuple((a, b, c) for a in range(1, 13) for b in range(a, 13) for c in range(b, 13))
    if family == "rate":
        return tuple((n, n*price) for n in range(2, 13) for price in range(2, 26))
    if family == "one_step":
        result: list[Parameters] = []
        for op in (0, 1):
            for n in range(1, 13):
                for d in (1, 2, 4):
                    for x in range(1, 13):
                        for xd in (1, 2):
                            p, answer = Fraction(n, d), Fraction(x, xd)
                            q = p + answer if op == 0 else p * answer
                            result.append((op, n, d, q.numerator, q.denominator))
        return tuple(result)
    if family == "affine_equivalence":
        pairs = sorted(((a, b) for a in range(2, 9) for b in range(1, 9)),
                       key=lambda pair: hashlib.sha256(f"{pair[0]}:{pair[1]}".encode()).digest())
        return tuple((a, b, index % 2) for index, (a, b) in enumerate(pairs))
    if family == "signed_sum":
        return tuple((a, b, c, d) for a in range(-20, 21, 4) for b in range(-15, 16, 3)
                     for c in (-7, -3, 2, 6) for d in (2, 5))
    if family == "signed_product":
        return tuple((op, a, da, b, db) for op in (0, 1) for a in range(-20, 21, 4)
                     for b in range(-15, 16, 3) if b for da in (1, 2) for db in (1, 2))
    if family == "linear":
        return tuple((a, b, a*x+b) for a in (-5, -3, -2, 2, 3, 5)
                     for b in range(-9, 10) for x in range(-9, 10))
    if family == "two_sides":
        return tuple((a, b, c, (a-c)*x+b) for a in (-3, -2, 2, 3, 5)
                     for c in (-1, 1, 4) for b in range(-6, 7) for x in range(-6, 7))
    if family == "powers":
        return tuple((op, base, m, n) for op in (0, 1) for base in range(2, 7)
                     for m in range(-4, 5) for n in range(-4, 5))
    if family == "slope":
        return tuple((x, m*x+b, x+dx, m*(x+dx)+b) for m in range(-4, 5)
                     for b in range(-8, 9) for x in (-3, -1, 1, 3) for dx in (1, 2, 3))
    if family == "arithmetic":
        return tuple((first, difference, n) for first in range(-10, 11)
                     for difference in (-5, -3, -2, 2, 3, 5) for n in range(3, 13))
    raise ValueError(f"No parameter domain for {family}")


@lru_cache(maxsize=None)
def parameter_pool(key: str) -> tuple[Parameters, ...]:
    binding = BINDINGS[key]
    blocked = {mathematical_key(binding.family, p) for p in binding.excluded}
    unique = {mathematical_key(binding.family, p): p for p in _raw_parameters(key)}
    if binding.family == "fraction_compare":
        for signature, p in unique.items():
            a, b, c, d = p
            want_less = int(signature[-1], 16) % 2 == 0
            if (a*d < c*b and not want_less) or (a*d > c*b and want_less):
                unique[signature] = (c, d, a, b)
    if binding.family == "number_line_move":
        for signature, p in unique.items():
            start, distance, direction = p
            want_right = int(signature[-1], 16) % 2 == 0
            if (direction == 0) != want_right:
                end = start + distance if direction == 0 else start - distance
                unique[signature] = (end, distance, 1 - direction)
    return tuple(p for signature, p in unique.items() if signature not in blocked)


def _decimal(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"


def _entry(prompt: str, hint: str, labels: tuple[str, ...], answers: tuple[object, ...]) -> Task:
    rendered = tuple(str(answer) for answer in answers)
    return Task.from_data({"kind": "entry", "prompt": prompt, "hint": hint,
                          "explanation": "Check the relationship: " + "; ".join(
                              f"{label} = {answer}" for label, answer in zip(labels, rendered)) + ".",
                          "labels": list(labels), "answers": list(rendered)})


def _render(family: str, p: Parameters, stage: str, grade: int,
            certificate: FractionCertificate | EquationCertificate | EquivalenceCertificate | DomainCertificate | None = None) -> Task:
    if family in domain_assessments.SCOPES:
        if not isinstance(certificate, DomainCertificate):
            raise ValueError("Domain assessments require a verified mathematical certificate")
        return domain_assessments.render(family, p, stage, certificate)
    app = stage == "application"
    if family == "parity_pairs":
        n, = p
        if stage == "independent":
            return Task.from_data({
                "kind": "entry", "prompt": f"Is a group of {n} counters odd or even? Write odd or even.",
                "hint": "Imagine pairing every counter. Is one left over?",
                "explanation": f"{n} makes {n // 2} {'pair' if n // 2 == 1 else 'pairs'} with {n % 2} left over.",
                "labels": ["odd or even"], "answers": ["odd" if n % 2 else "even"],
            })
        if app:
            return Task.from_data({
                "kind": "entry", "prompt": f"Rosie packs {n} apples in pairs. How many pairs can she make, and how many apples are left?",
                "hint": "Count two apples for each pair, then count any apple without a partner.",
                "explanation": f"{n} {'apple makes' if n == 1 else 'apples make'} {n // 2} {'pair' if n // 2 == 1 else 'pairs'} with {n % 2} left over.",
                "labels": ["pairs", "apples left"], "answers": [str(n // 2), str(n % 2)],
                "answer_formats": ["numeral", "numeral"],
            })
        return Task.from_data({
            "kind": "tiles", "prompt": f"Paint {n} BLUE counters. Put each pair in one column; if one is left, leave it by itself.",
            "hint": "Use two counters for each full column and count every counter once.",
            "explanation": f"The {n} counters form {n // 2} {'pair' if n // 2 == 1 else 'pairs'} with {n % 2} left over.",
            "columns": (n + 1) // 2, "rows": 2, "counts": [n],
        })
    if family == "decimal_place":
        whole, numerator, denominator = p
        places = 2 if denominator == 100 else 3
        number = f"{whole}.{numerator:0{places}d}"
        name = "hundredths" if denominator == 100 else "thousandths"
        hint = "Use place-value positions and zeros as placeholders."
        if stage == "retention":
            digit = (numerator * (1000 // denominator) // 10) % 10
            return Task.from_data({
                "kind": "entry", "prompt": f"In {number}, what is the value of the digit in the hundredths place? Write a decimal.",
                "hint": hint, "explanation": f"The digit {digit} in the hundredths place has value {digit}/100.",
                "labels": ["digit value"], "answers": [f"0.{digit:02d}"], "answer_formats": ["decimal"],
            })
        prompt = (f"A trail sign lists {whole} and {numerator} {name} kilometers. Write this distance as a decimal."
                  if app else f"Write {whole} and {numerator} {name} as a decimal.")
        return Task.from_data({
            "kind": "entry", "prompt": prompt, "hint": hint,
            "explanation": f"{whole} plus {numerator}/{denominator} is {number}.",
            "labels": ["decimal"], "answers": [number], "answer_formats": ["decimal"],
        })
    if family == "decompose_whole":
        total, = p
        hint = "Both parts together must make the whole. A part can be zero."
        if stage == "independent":
            return Task.from_data({
                "kind": "entry",
                "prompt": f"Split {total} counters into two parts in two different ways. Use two pairs that are not just reversed.",
                "hint": hint, "explanation": f"Each pair must make {total}, and the pairs must be different.",
                "labels": ["first way: part 1", "first way: part 2", "second way: part 1", "second way: part 2"],
                "answers": ["0", str(total), "1", str(total - 1)],
                "answer_formats": ["numeral"] * 4, "decomposition_total": total,
            })
        part = total // 2
        if app:
            return Task.from_data({
                "kind": "tiles",
                "prompt": f"Tony packs {total} eggs in two baskets. Paint {part} BLUE and the rest GOLD.",
                "hint": hint, "explanation": f"{part} and {total - part} make {total}.",
                "columns": 5, "rows": 2, "counts": [part, total - part],
            })
        return Task.from_data({
            "kind": "entry", "prompt": "Find the missing part.",
            "hint": hint, "explanation": f"{part} and {total - part} make {total}.",
            "labels": [f"{total} = {part} + __"], "answers": [str(total - part)],
            "answer_formats": ["numeral"],
        })
    if family == "make_ten_strategy":
        if len(p) == 3:
            a, b, c = p
            hint = "Find two groups that make ten; keep the third group too."
            if stage == "independent":
                cards = (f"{a} + {b} + {c} = 10 + {c}",
                         f"{a} + {b} + {c} = 10 + {c + 1}",
                         f"{a} + {c} = 10", f"{a} + {b} = 11")
                correct = cards[0]
                offset = (a * 7 + b * 11 + c) % len(cards)
                cards = cards[offset:] + cards[:offset]
                return Task.from_data({
                    "kind": "select", "prompt": f"Which way correctly groups {a} + {b} + {c} to make ten?",
                    "hint": hint, "explanation": f"{a} and {b} make ten; keep the {c} remaining.",
                    "cards": list(cards), "answer": [cards.index(correct)],
                })
            if app:
                return Task.from_data({
                    "kind": "entry",
                    "prompt": f"Tony packs groups of {a}, {b} and {c} shells. Pair {a} with another group to make ten.",
                    "hint": hint, "explanation": f"{a} + {b} = 10; the {c} remaining makes {10 + c}.",
                    "labels": ["other group in the pair", "group left over", "total"],
                    "answers": [str(b), str(c), str(10 + c)], "answer_formats": ["numeral"] * 3,
                })
            cards = (f"{a} + {b} + {c}", f"({a} + {b}) + {c}", f"10 + {c}")
            offset = (a + c) % len(cards)
            shuffled = cards[offset:] + cards[:offset]
            return Task.from_data({
                "kind": "order", "prompt": "Put the regrouping steps in order, starting with the three groups.",
                "hint": hint, "explanation": f"Group {a} and {b}; they make ten, with {c} left.",
                "cards": list(shuffled), "answer": [shuffled.index(card) for card in cards],
            })
        a, b = p
        needed, left = 10 - a, a + b - 10
        hint = "Split the second group so the first part fills the first group to ten. Keep all the counters."
        if stage == "independent":
            return Task.from_data({
                "kind": "entry",
                "prompt": f"Make ten to solve {a} + {b}. Split {b} into two parts.",
                "hint": hint, "explanation": f"Split {b} into {needed} and {left}. {a} + {needed} = 10; 10 + {left} = {a + b}.",
                "labels": [f"part added to {a} to make ten", f"part of {b} left over", "total"],
                "answers": [str(needed), str(left), str(a + b)], "answer_formats": ["numeral"] * 3,
            })
        if app:
            cards = (f"{a} + {needed} + {left} = 10 + {left}",
                     f"{a} + {needed} + {left + 1} = 10 + {left + 1}",
                     f"{a} + {needed} + {left - 1} = 10 + {left - 1}",
                     f"{a} + {b} = {a} + {needed}")
            correct = cards[0]
            offset = (a * 7 + b * 11) % len(cards)
            cards = cards[offset:] + cards[:offset]
            return Task.from_data({
                "kind": "select",
                "prompt": f"Tony packs {a} shells, then {b} more. Which strategy makes ten without changing the total?",
                "hint": hint, "explanation": f"{needed} and {left} make {b}; the total stays {a + b}.",
                "cards": list(cards), "answer": [cards.index(correct)],
            })
        return Task.from_data({
            "kind": "entry", "prompt": "Use the related addition fact to find the difference.",
            "hint": "Think of the missing part in the addition fact.",
            "explanation": f"{a} + {b} = {a + b}, so {a + b} - {a} = {b}.",
            "labels": [f"{a + b} - {a} = __"], "answers": [str(b)], "answer_formats": ["numeral"],
        })
    if family == "balance_equations":
        a, b, c, d = p
        total = a + b
        hint = "Find each side's value, then compare. Equal means the same value."
        if stage == "independent":
            equations = (f"{a} + {b} = {c} + {d}", f"{a} + {b} = {c} + {d + 1}")
            answers = ("true", "false")
            if (a + c) % 2:
                equations, answers = equations[::-1], answers[::-1]
            return Task.from_data({
                "kind": "entry", "prompt": "Write true or false for each equation.",
                "hint": hint, "explanation": f"The left side is {total}. The right sides are {total} and {total + 1}.",
                "labels": list(equations), "answers": list(answers),
            })
        if app:
            cards = ("Both sides have the same total", "Both sides have the same numbers",
                     "Only the left side needs a total", "The equal sign means add one")
            offset = (a + b + c) % len(cards)
            cards = cards[offset:] + cards[:offset]
            return Task.from_data({
                "kind": "select",
                "prompt": f"Tony packs {a} and {b} shells. Mia packs {c} and {d} shells. Why are their totals equal?",
                "hint": hint, "explanation": f"Each total is {total}, even though the parts can differ.",
                "cards": list(cards), "answer": [cards.index("Both sides have the same total")],
            })
        return Task.from_data({
            "kind": "entry", "prompt": "Complete the equation so both sides have the same value.",
            "hint": hint, "explanation": f"Both sides equal {total}; the missing part is {d}.",
            "labels": [f"{a} + {b} = {c} + __"], "answers": [str(d)], "answer_formats": ["numeral"],
        })
    if family == "compare_three_digit":
        a, b = p
        hint = "Compare hundreds first, then tens and ones only when the earlier places match."
        symbol = "<" if a < b else ">" if a > b else "="
        explanation = f"The amounts are {a} and {b}; {a} {symbol} {b}."
        if stage == "independent":
            return Task.from_data({
                "kind": "entry", "prompt": "Write <, >, or = to compare the numbers.",
                "hint": hint, "explanation": explanation,
                "labels": [f"{a} __ {b}"], "answers": [symbol],
            })
        if app:
            ah, at, ao = a // 100, a // 10 % 10, a % 10
            bh, bt, bo = b // 100, b // 10 % 10, b % 10
            prompt = (f"Tony has {ah} hundreds, {at} tens and {ao} ones. "
                      f"Mia has {bh} hundreds, {bt} tens and {bo} ones. Who has more?")
            cards = ("Tony has more", "Mia has more", "They have equal amounts")
            correct = cards[0 if a > b else 1 if a < b else 2]
        else:
            prompt = f"Compare {a} and {b}. Which place decides? If they are equal, select equal."
            cards = ("hundreds", "tens", "ones", "equal")
            correct = ("hundreds" if a // 100 != b // 100 else
                       "tens" if a // 10 % 10 != b // 10 % 10 else
                       "ones" if a % 10 != b % 10 else "equal")
            explanation += (f" The {correct} place is the first that differs." if correct != "equal"
                            else " All three places match.")
        offset = int(hashlib.sha256(f"{stage}:{a}:{b}".encode()).hexdigest()[:8], 16) % len(cards)
        cards = cards[offset:] + cards[:offset]
        return Task.from_data({
            "kind": "select", "prompt": prompt, "hint": hint, "explanation": explanation,
            "cards": list(cards), "answer": [cards.index(correct)],
        })
    if family == "kindergarten_story":
        a, b = p
        whole = a + b
        variant = (whole * 7 + min(a, b) * 11) % 6
        if app:
            variant = (variant + 1) % 6
        elif stage == "retention":
            variant = (variant + 2) % 6
        hint = "Identify the starting amount, the change, and the ending amount. Join or take away, then check."
        explanation = f"The two parts {a} and {b} make {whole}."
        answers = (whole, b, b, b, b, whole)
        if app:
            prompts = (
                f"Tony sees {a} birds. {b} more birds join. How many birds are there now?",
                f"Tony sees {a} birds. More birds join until there are {whole}. How many birds joined?",
                f"Tony has {whole} shells and gives away {a}. How many shells remain?",
                f"Tony has {whole} shells and gives some away. {a} remain. How many shells did he give away?",
                f"Some birds are here. {a} more birds join until there are {whole}. How many birds were there at first?",
                f"Tony gives away {a} shells and has {b} left. How many shells did he have at first?",
            )
            joining = variant in (0, 1, 4)
            instruction = ("Paint BLUE for the starting birds and GOLD for the birds that joined."
                           if joining else
                           "Paint BLUE for the shells left and GOLD for the shells given away.")
            counts = ((a, b), (a, b), (b, a), (a, b), (b, a), (b, a))[variant]
            return Task.from_data({
                "kind": "tiles", "prompt": f"{prompts[variant]} {instruction}",
                "hint": hint, "explanation": explanation, "columns": 5, "rows": 2, "counts": list(counts),
            })
        elif stage == "independent" and variant == 0:
            collection = [("x" * min(a, 5)).ljust(5, "."), ("x" * max(a - 5, 0)).ljust(5, "."),
                          ("x" * min(b, 5)).ljust(5, "."), ("x" * max(b - 5, 0)).ljust(5, ".")]
            return Task.from_data({
                "kind": "entry",
                "prompt": "Group A and Group B join. How many dots are there altogether?",
                "hint": hint, "explanation": explanation, "labels": ["dots altogether"],
                "answers": [str(whole)], "answer_formats": ["numeral"],
                "collection": collection, "collection_groups": True,
            })
        else:
            prompt = ("Solve the equation. Write the missing amount." if stage == "independent"
                      else "Find the missing amount in the equation.")
            label = (f"{a} + {b} = ?", f"{a} + ? = {whole}",
                     f"{whole} - {a} = ?", f"{whole} - ? = {a}",
                     f"? + {a} = {whole}", f"? - {a} = {b}")[variant]
        return Task.from_data({
            "kind": "entry", "prompt": prompt, "hint": hint, "explanation": explanation,
            "labels": [label], "answers": [str(answers[variant])], "answer_formats": ["numeral"],
        })
    if family == "compare_numerals":
        a, b = p
        symbol = "<" if a < b else ">" if a > b else "="
        hint = "Compare both numbers on the same count path. Equal numbers use =."
        explanation = f"{a} {symbol} {b}."
        if app:
            answer = "equal" if a == b else str(max(a, b))
            return Task.from_data({
                "kind": "entry",
                "prompt": f"Tony sees route markers {a} and {b}. Write the greater numeral, or type equal if they are the same.",
                "hint": hint, "explanation": explanation,
                "labels": ["greater numeral or equal"], "answers": [answer],
            })
        if stage == "retention":
            symbols = ("<", "=", ">")
            return Task.from_data({
                "kind": "select", "prompt": "Select the true comparison.",
                "hint": hint, "explanation": explanation,
                "cards": [f"{a} {item} {b}" for item in symbols], "answer": [symbols.index(symbol)],
            })
        return Task.from_data({
            "kind": "entry", "prompt": "Write <, >, or = to compare the numerals.",
            "hint": hint, "explanation": explanation,
            "labels": [f"{a} __ {b}"], "answers": [symbol],
        })
    if family == "one_more":
        n, = p
        if app:
            return Task.from_data({
                "kind": "tiles",
                "prompt": f"Show {n} starting counters in BLUE and one more counter in GOLD.",
                "hint": "Paint the starting counters blue, then paint exactly one more gold.",
                "explanation": f"{n} starting counters and one more make {n + 1}.",
                "columns": 5, "rows": 4, "counts": [n, 1],
            })
        if stage == "retention":
            return Task.from_data({
                "kind": "entry",
                "prompt": f"There are {n} dots. One more dot joins. How many dots are there now?",
                "hint": "Say the next number after the starting count.",
                "explanation": f"One more than {n} is {n + 1}.",
                "labels": ["dots now"], "answers": [str(n + 1)], "answer_formats": ["numeral"],
            })
        collection = [("x" * min(n, 8)).ljust(8, "."),
                      ("x" * max(n - 8, 0)).ljust(8, "."), "x.......", "........"]
        return Task.from_data({
            "kind": "entry",
            "prompt": "Group A shows the starting dots; Group B shows one more dot. How many dots are there altogether?",
            "hint": "Count the starting dots, then count one more.",
            "explanation": f"The starting {n} dots and one more make {n + 1}.",
            "labels": ["dots altogether"], "answers": [str(n + 1)], "answer_formats": ["numeral"],
            "collection": collection, "collection_groups": True,
        })
    if family == "count_collection":
        n, = p
        if app:
            return Task.from_data({
                "kind": "tiles", "prompt": f"Help Tony prepare {n} counters. Paint exactly {n} BLUE tiles.",
                "hint": "Count each tile once and stop at the requested number.",
                "explanation": f"The {n} painted tiles show {n} counters.",
                "columns": 5, "rows": 4, "counts": [n],
            })
        if stage == "retention" and n <= 10:
            positions = ((0,0),(3,0),(5,1),(1,2),(4,2),(0,3),(3,3),(5,4),(2,4),(1,1))
            chosen = set(positions[:n])
            collection = ["".join("x" if (x, y) in chosen else "." for x in range(6))
                          for y in range(5)]
        else:
            positions = [(x, y) for y in range(4) for x in range(5)]
            if stage == "retention":
                positions.reverse()
            chosen = set(positions[:n])
            collection = ["".join("x" if (x, y) in chosen else "." for x in range(5))
                          for y in range(4)]
        return Task.from_data({
            "kind": "entry",
            "prompt": ("Count the dots in the rows. Write how many as a numeral." if stage == "independent"
                       else "Count the dots in this collection. Write how many as a numeral."),
            "hint": "Choose a path and count each dot once. The last number tells how many.",
            "explanation": f"Counting each dot once gives {n}.", "labels": ["objects"],
            "answers": [str(n)], "answer_formats": ["numeral"], "collection": collection,
        })
    if family == "cardinality":
        n, = p
        hint = "Count each object once. The last number counted tells how many are in the whole set."
        explanation = f"The last count is {n}, so the set contains {n} objects."
        if app:
            return Task.from_data({
                "kind": "entry",
                "prompt": f"Tony counts each shell once and ends at {n}. He moves the same shells without adding or removing any. How many are there now?",
                "hint": "Moving the same objects does not change how many there are.",
                "explanation": explanation, "labels": ["shells now"], "answers": [str(n)],
                "answer_formats": ["numeral"],
            })
        if stage == "retention":
            return Task.from_data({
                "kind": "tiles", "prompt": f"A set was counted once. The last count was {n}. Paint that many BLUE tiles.",
                "hint": hint, "explanation": explanation, "columns": 5, "rows": 4, "counts": [n],
            })
        positions = [(x, y) for y in range(4) for x in range(5)]
        chosen = set(positions[:n])
        collection = ["".join("x" if (x, y) in chosen else "." for x in range(5)) for y in range(4)]
        return Task.from_data({
            "kind": "entry", "prompt": "Count the dots once. What number tells how many are in the whole set?",
            "hint": hint, "explanation": explanation, "labels": ["dots in the set"],
            "answers": [str(n)], "answer_formats": ["numeral"], "collection": collection,
        })
    if family == "sort_groups":
        names = ("dog", "cat", "bird") if app else ("red", "blue", "green")
        items = [name for index in range(max(p)) for name, count in zip(names, p) if index < count]
        listing = ", ".join(items)
        hint = "Look through the whole list and count each kind once."
        explanation = "; ".join(f"{name}: {count}" for name, count in zip(names, p)) + "."
        if app:
            order = sorted(range(3), key=lambda index: p[index])
            return Task.from_data({
                "kind": "order",
                "prompt": f"Animals: {listing}. Order dog, cat and bird groups from fewest to most.",
                "hint": hint, "explanation": explanation, "cards": list(names), "answer": order,
            })
        if stage == "retention":
            largest = max(range(3), key=lambda index: p[index])
            return Task.from_data({
                "kind": "entry",
                "prompt": f"Tokens: {listing}. Which of red, blue and green has the most, and how many?",
                "hint": hint, "explanation": explanation, "labels": ["color with most", "number of tokens"],
                "answers": [names[largest], str(p[largest])], "answer_formats": ["any", "numeral"],
            })
        return Task.from_data({
            "kind": "entry",
            "prompt": f"Tokens: {listing}. Count red, blue and green tokens, even if a color has none.",
            "hint": hint, "explanation": explanation, "labels": [f"{name} tokens" for name in names],
            "answers": [str(count) for count in p], "answer_formats": ["numeral"] * 3,
        })
    if family == "compare_groups":
        a, b = p
        comparison = "more" if a > b else "fewer" if a < b else "equal"
        if app:
            return _entry(f"Tony has {a} shells and Mia has {b} shells. Does Tony have more, fewer, or an equal number?",
                          "Pair one shell from each group or count both groups.",
                          ("Tony has: more, fewer, or equal",), (comparison,))
        def group(n: int) -> list[str]:
            counts = (min(n, 5), max(n - 5, 0))
            return [("x" * count).ljust(5, ".") if stage == "independent"
                    else ("x" * count).rjust(5, ".") for count in counts]
        return Task.from_data({
            "kind": "entry",
            "prompt": "The top two rows show Group A; the bottom two rows show Group B. Does A have more, fewer, or an equal number?",
            "hint": "Pair one dot from each group or count each group. Nothing left over means equal.",
            "explanation": f"Group A has {a} and Group B has {b}, so A has {comparison}.",
            "collection": group(a) + group(b), "collection_groups": True,
            "labels": ["A has: more, fewer, or equal"], "answers": [comparison],
        })
    if family == "count":
        start, = p
        return Task.from_data({"kind": "sequence", "prompt": f"A trail starts at marker {start}. Enter six consecutive markers, including {start}."
                              if app else f"Count six numbers by ones, starting with {start}.",
                              "hint": "Keep the starting number, then add one each time.",
                              "explanation": f"The sequence starts at {start} and ends at {start+5}.",
                              "start": start, "stop": start+5, "step": 1})
    if family == "number_line_move":
        start, distance, direction = p
        end = start + distance if direction == 0 else start - distance
        if stage == "retention":
            return _entry(f"A robot moved from marker {start} to marker {end}. How many units did it move?",
                          "Find the difference between the two marker numbers.", ("units",), (distance,))
        motion = "right" if direction == 0 else "left"
        prompt = (f"A robot starts at {start} and moves {distance} units {motion}. Mark the start and landing point."
                  if app else f"Start at {start} and move {distance} units {motion}. Mark the start and landing point.")
        return Task.from_data({"kind": "number_line", "prompt": prompt,
                               "hint": f"Find the starting point, then count equal steps to the {motion}.",
                               "explanation": f"Moving {distance} units {motion} from {start} lands at {end}.",
                               "minimum": 0, "maximum": 100, "denominator": 1,
                               "values": [str(start), str(end)]})
    if family == "teen":
        n, = p
        if stage == "independent":
            return Task.from_data({"kind": "tiles",
                                   "prompt": f"Build {n} counters. Paint one full BLUE row for ten and the extra ones GOLD.",
                                   "hint": "Make a full row of ten, then count on to the total.",
                                   "explanation": f"{n} is 10 and {n-10}.", "columns": 10, "rows": 2,
                                   "counts": [10, n-10], "blue_tens_rows": True})
        if app:
            return _entry(f"Tony has {n} shells. He packs 10 in a box. How many shells are outside the box?",
                          "Take the ten in the box away from the total.", ("shells outside",), (n-10,))
        return _entry(f"Complete the teen number: {n} = 10 + __.",
                      "Think of the extra ones after one group of ten.", ("extra ones",), (n-10,))
    if family == "half_hour_clock":
        hour, minute = p
        hint = "Use the hour already passed by the short hand; 12 on the long hand means 00 and 6 means 30."
        if stage == "retention":
            wording = f"half past {hour}" if minute else f"{hour} o'clock"
            prompt = f"Write {wording} as an hour and minutes in the two boxes."
        else:
            prompt = ("The garden opens when this clock shows its opening time. Enter the hour and the minutes in the two boxes."
                      if app else "Read the clock. Enter the hour and the minutes in the two boxes.")
        data = {"kind": "entry", "prompt": prompt, "hint": hint,
                "explanation": f"The time is {hour}:{minute:02d}.", "labels": ["hour", "minutes"],
                "answers": [str(hour), str(minute)], "answer_formats": ["numeral", "numeral"]}
        if stage != "retention":
            data["clock"] = [hour, minute]
        return Task.from_data(data)
    if family == "ruler_difference":
        unit_code, a, b = p
        unit = ("cm", "inches")[unit_code]
        longer, shorter = max(a, b), min(a, b)
        if stage == "retention":
            return _entry(f"A rope is {longer} {unit} long and is {longer-shorter} {unit} longer than a cord. How long is the cord?",
                          "The cord plus the difference equals the rope's length.", (unit,), (shorter,))
        prompt = ("Tony needs to compare two strips for a trail marker. Measure A and B on the ruler and enter both lengths and their difference."
                  if app else "Measure strips A and B on the ruler. Enter both lengths and the difference between them.")
        return Task.from_data({"kind": "entry", "prompt": prompt,
                               "hint": "Start at zero, read each end mark, then subtract the shorter length from the longer.",
                               "explanation": f"A is {a} {unit} and B is {b} {unit}. Their difference is {longer-shorter} {unit}.",
                               "labels": [f"A ({unit})", f"B ({unit})", f"difference ({unit})"],
                               "answers": [str(a), str(b), str(longer-shorter)],
                               "answer_formats": ["numeral"] * 3, "ruler": {"unit": unit, "lengths": [a, b]}})
    if family in ("group_story", "group_unknown"):
        a, b, variant = p
        total = a * b
        if family == "group_story" and stage == "independent":
            return Task.from_data({"kind": "tiles",
                                   "prompt": f"Build an array with {a} rows and {b} counters in each row.",
                                   "hint": "Paint every cell in each row to show equal groups.",
                                   "explanation": f"{a} rows of {b} show {a} × {b} = {total} counters.",
                                   "columns": b, "rows": a, "counts": [total], "layout": "rectangle"})
        if stage == "application" or family == "group_story":
            kind = (variant + (1 if stage == "retention" else 0)) % 3
            if kind == 0:
                return _entry(f"Tony packs {a} bags with {b} shells in each bag. How many shells altogether?",
                              "Multiply the number of bags by the shells in each bag.", ("shells",), (total,))
            if kind == 1:
                return _entry(f"A {total} cm ribbon is cut into {a} equal pieces. How many centimeters in each piece?",
                              "Divide the total length by the number of equal pieces.", ("centimeters",), (b,))
            return _entry(f"Tony plants {total} seeds with {b} seeds in each row. How many equal rows?",
                          "Divide the total seeds by the number in one row.", ("rows",), (a,))
        kind = (variant + (3 if stage == "retention" else 0)) % 6
        equations = ((f"? * {b} = {total}", a), (f"{a} * ? = {total}", b),
                     (f"{a} * {b} = ?", total), (f"? / {a} = {b}", total),
                     (f"{total} / ? = {b}", a), (f"{total} / {a} = ?", b))
        equation, answer = equations[kind]
        return _entry(f"Complete {equation}.",
                      "Use a related multiplication or division fact, then check the equation.",
                      ("missing number",), (answer,))
    if family == "row_array":
        rows, columns = p
        row_word = "row" if rows == 1 else "rows"
        if stage == "independent":
            prompt = "Use the array to write an addition equation with one addend for each row."
        elif app:
            prompt = (f"Tony plants {rows} {row_word} with {columns} seeds in each row. "
                      "Write an addition equation with one addend for each row.")
        else:
            prompt = (f"A shelf has {rows*columns} books arranged in {rows} equal {row_word}. "
                      "Write an addition equation with one addend for each row.")
        equation = " + ".join([str(columns)] * rows) + f" = {rows*columns}"
        return Task.from_data({"kind": "entry", "prompt": prompt,
                               "hint": "Find the number in one row and write it once for each row; include the total.",
                               "explanation": f"The row equation is {equation}.",
                               "labels": ["row equation"], "answers": [equation],
                               "row_equation": [rows, columns], "show_array": stage == "independent"})
    if family == "coin_money":
        q, d, n, pennies = p
        coins = ", ".join(f"{count} {name if count == 1 else plural}"
                          for count, name, plural in ((q, "quarter", "quarters"), (d, "dime", "dimes"),
                                                      (n, "nickel", "nickels"), (pennies, "penny", "pennies"))
                          if count)
        total = 25*q + 10*d + 5*n + pennies
        if app:
            price = total if (q + d + n + pennies) % 4 == 0 else total // 2
            prompt = f"Tony has {coins}. He spends {price} cents at the market. How many cents remain?"
            hint, label, answer = "Count the coin values in cents, then subtract the price.", "cents remaining", total - price
        elif stage == "independent":
            prompt = f"Count {coins}. How many cents is that?"
            hint, label, answer = "Count each coin by its value in cents.", "cents", total
        else:
            return Task.from_data({"kind": "entry",
                                   "prompt": f"Write the value of {coins} in dollars.",
                                   "hint": "100 cents makes one dollar. Write two digits after the decimal point.",
                                   "explanation": f"The coins total {total} cents, or ${_decimal(total)}.",
                                   "labels": ["dollars ($)"], "answers": [_decimal(total)],
                                   "answer_formats": ["dollars"]})
        return Task.from_data({"kind": "entry",
                               "prompt": prompt, "hint": hint, "explanation": f"{label}: {answer} cents.",
                               "labels": [label], "answers": [str(answer)], "answer_formats": ["numeral"]})
    if family == "two_step_story":
        start, first, second = p
        noun = {"independent": "stickers", "application": "seeds", "retention": "buttons"}[stage]
        action1 = "added" if first > 0 else "taken away"
        action2 = "added" if second > 0 else "taken away"
        changes = f"{abs(first)} are {action1}, then {abs(second)} are {action2}."
        if stage == "retention":
            return _entry(f"Tony starts with some {noun}. {changes} At the end there are {start+first+second} {noun}. How many {noun} did Tony start with?",
                          "Undo the last change first, then undo the first change.", ("at first",), (start,))
        opening = f"At the garden there are {start} {noun}." if app else f"Tony starts with {start} {noun}."
        return _entry(f"{opening} {changes} How many {noun} are there now?",
                      "Find the amount after the first change, then use the second change.", ("at the end",),
                      (start+first+second,))
    if family == "word_problem":
        kind, a, b = p
        noun = {"independent": "sticker", "application": "shell", "retention": "button"}[stage]
        plural = noun + "s"
        item = noun if a == 1 else plural
        verb = "was" if a == 1 else "were"
        if kind == 0:
            return _entry(f"There {verb} {a} {item}. Some more were added, making {a+b}. How many were added?",
                          "Compare the amount at the start with the amount at the end.", ("added",), (b,))
        if kind == 1:
            return _entry(f"Some {plural} were on a table. {a} {verb} taken away and {b} remained. How many were there at first?",
                          "Imagine putting the removed items back with the ones that remain.", ("at first",), (a+b,))
        if kind == 2:
            return _entry(f"One box has {a+b} {plural}. Another has {a}. How many more are in the first box?",
                          "Match the smaller group to the larger group and count what is unmatched.", ("more",), (b,))
        return _entry(f"There were {a+b} {plural}. Some were taken away, leaving {a}. How many were taken away?",
                      "Compare the amount at the start with the amount left.", ("taken away",), (b,))
    if family in ("binary", "decimal"):
        op, a, b = p
        answer = a+b if op == 0 else a-b
        left, right = (_decimal(a), _decimal(b)) if family == "decimal" else (str(a), str(b))
        sign = "+" if op == 0 else "-"
        unit = "kg" if family == "decimal" else "boxes"
        prompt = (f"A cart has {left} {unit} and receives {right} {unit}. How much in total?" if op == 0 else
                  f"A cart starts with {left} {unit} and delivers {right} {unit}. How much remains?") if app else f"Compute {left} {sign} {right}."
        hint = "Combine the quantities." if op == 0 else "Find what remains after taking away the second quantity."
        if family == "binary" and grade == 0:
            return Task.from_data({"kind": "tiles", "prompt": f"Show the answer with BLUE counters: {a} {sign} {b}.",
                                  "hint": hint, "explanation": f"{a} {sign} {b} = {answer}.",
                                  "columns": 5, "rows": 1, "counts": [answer]})
        return _entry(prompt, hint, ("Total" if op == 0 else "Remaining",),
                      (_decimal(answer) if family == "decimal" else answer,))
    if family in ("multiply", "divide", "area", "rectangle"):
        a, b = p
        if family == "divide":
            return _entry(f"Pack {a} cards with {b} cards per box. How many boxes?" if app else
                          f"Share {a} counters equally among {b} groups. How many per group?",
                          "Use a related multiplication fact to check.", ("Number",), (a//b,))
        if family in ("area", "rectangle"):
            return _entry(f"A garden is {a} m long and {b} m wide. Find " +
                          ("its area and the fence length around it." if family == "rectangle" else "its area."),
                          "Area counts square units; a perimeter adds all four side lengths.",
                          ("Area (square meters)", "Perimeter (meters)") if family == "rectangle" else ("Area (square meters)",),
                          (a*b, 2*(a+b)) if family == "rectangle" else (a*b,))
        return _entry(f"A display has {a} rows of {b} objects. How many objects?" if app else
                      f"There are {a} equal groups with {b} objects each. Find the total.",
                      "Multiply the number of groups by the number in one group.", ("Objects",), (a*b,))
    if family == "fraction_model":
        n, d = p
        return Task.from_data({"kind": "tiles", "prompt": f"A garden strip is one whole. Paint {n}/{d} BLUE."
                              if app else f"This strip is one whole. Paint {n}/{d} BLUE.",
                              "hint": "Every cell is one equal part of the same whole.",
                              "explanation": f"{n} out of {d} equal parts represent {n}/{d}.",
                              "columns": d, "rows": 1, "counts": [n]})
    if family == "fraction_compare":
        a, b, c, d = p
        if (not isinstance(certificate, FractionCertificate) or not isinstance(certificate.expression, ComparisonExpression)
                or not isinstance(certificate.answer, str)):
            raise ValueError("Fraction comparison requires a derivation certificate")
        symbol = certificate.answer
        prompt = (f"A blue ribbon is {a}/{b} meter long and a red ribbon is {c}/{d} meter long. "
                  "Compare the blue length to the red length using <, >, or =.") if app else (
                  f"For the same whole, compare {a}/{b} and {c}/{d} using <, >, or =.")
        if grade == 3 and b == d:
            hint = "The pieces are the same size; compare how many pieces are taken."
            explanation = f"Each piece is 1/{b} of a whole; compare {a} pieces with {c} pieces."
        elif grade == 3:
            hint = "There are the same number of pieces; a larger denominator means smaller pieces."
            unit_symbol = "<" if b > d else ">"
            explanation = f"Each fraction has {a} pieces, and 1/{b} {unit_symbol} 1/{d}."
        else:
            common = next((t for t in (2, 3, 4, 5, 6, 8, 10, 12, 100)
                           if t % b == 0 and t % d == 0), None)
            if common is not None:
                hint = "Rename both fractions using equal-sized parts, then compare their counts."
                explanation = (f"Using parts of size 1/{common}, {a}/{b} = {a*(common//b)}/{common} "
                               f"and {c}/{d} = {c*(common//d)}/{common}.")
            else:
                hint = "Compare each fraction to one half of the same whole."
                left_half = "<" if 2*a < b else ">" if 2*a > b else "="
                right_half = "<" if 2*c < d else ">" if 2*c > d else "="
                explanation = f"{a}/{b} {left_half} 1/2 and {c}/{d} {right_half} 1/2."
        return Task.from_data({"kind": "entry", "prompt": prompt, "hint": hint,
                               "explanation": f"{explanation} Therefore {a}/{b} {symbol} {c}/{d}.",
                               "labels": ["Comparison"], "answers": [symbol]})
    if family == "fraction_area":
        a, b, c, d = p
        if (not isinstance(certificate, FractionCertificate) or not isinstance(certificate.expression, FractionExpression)
                or certificate.expression.operation != "multiply"
                or not isinstance(certificate.answer, Fraction)):
            raise ValueError("Fraction area requires a product certificate")
        product = certificate.steps[0].value
        if stage == "independent":
            return Task.from_data({
                "kind": "tiles",
                "prompt": (f"Tony is building a signal on a square whole. Use the {b} columns and {d} rows "
                           f"to show {a}/{b} of the width from the left and {c}/{d} of the height from the top. "
                           "Paint the width-only region blue, the height-only region gold, and their overlap green. "
                           "Leave the rest empty."),
                "hint": "The green overlap belongs to both bands. Compare each cell with the chosen width and height.",
                "explanation": (f"The overlap has {product.numerator} of the {product.denominator} equal parts of the whole, "
                                f"so {a}/{b} times {c}/{d} is {product.numerator}/{product.denominator}."),
                "columns": b, "rows": d,
                "counts": [a*(d-c), c*(b-a), product.numerator], "fraction_area_model": [a, c],
            })
        denominator = math.lcm(b, d)
        columns, rows = a * (denominator // b), c * (denominator // d)
        count = columns * rows
        tile_area = denominator * denominator
        if stage == "retention":
            prompt = (f"A rectangle is covered by {rows} rows of {columns} squares, each with side "
                      f"1/{denominator} unit. How many squares cover it, and what is its area in square units?")
        elif app:
            prompt = (f"A rectangular garden is {a}/{b} meter by {c}/{d} meter. "
                      f"It is tiled with squares of side 1/{denominator} meter. "
                      "How many squares cover it, and what is its area in square meters?")
        else:
            prompt = (f"A rectangle is {a}/{b} unit by {c}/{d} unit. "
                      f"It is tiled with squares of side 1/{denominator} unit. "
                      "How many squares cover it, and what is its area in square units?")
        return Task.from_data({"kind": "entry", "prompt": prompt,
                               "hint": "Count the rows and columns; the area of one square is its side times its side.",
                               "explanation": f"{columns} columns and {rows} rows make {count} squares. "
                                              f"Each has area 1/{tile_area}, so the area is {count}/{tile_area} "
                                              f"{'square meters' if app else 'square units'}.",
                               "labels": ["squares", "square meters" if app else "square units"],
                               "answers": [str(count), str(certificate.answer)]})
    if family == "fraction_location":
        numerator, denominator = p
        if (not isinstance(certificate, FractionCertificate) or not isinstance(certificate.expression, FractionExpression)
                or certificate.expression.operation != "multiply"
                or not isinstance(certificate.answer, Fraction)):
            raise ValueError("Fraction location requires a unit-step certificate")
        if stage == "independent":
            return Task.from_data({
                "kind": "number_line",
                "prompt": (f"Choose 2, 3, 4, 6, or 8 equal parts per whole so a tick can show "
                           f"{numerator}/{denominator}. Mark that point on the number line."),
                "hint": "Choose equal parts that can locate the amount exactly, then count from 0.",
                "explanation": (f"{denominator} equal parts per whole is one way to locate "
                                f"{numerator}/{denominator}; other supported partitions can also work."),
                "minimum": 0, "maximum": 1 if numerator < denominator else 2,
                "denominator": denominator, "values": [str(certificate.answer)],
                "partition": True, "partition_choices": [2, 3, 4, 6, 8],
            })
        elif stage == "application":
            prompt = f"A trail is {numerator}/{denominator} kilometers long. Mark its length on the number line."
        else:
            prompt = f"Start at 0 and take {numerator} steps of size 1/{denominator}. Mark where you land."
        return Task.from_data({"kind": "number_line", "prompt": prompt,
                               "hint": f"Each whole has {denominator} equal intervals. Count from 0.",
                               "explanation": f"{numerator} steps of size 1/{denominator} end at {numerator}/{denominator}.",
                               "minimum": 0, "maximum": 1 if numerator < denominator else 2,
                               "denominator": denominator, "values": [str(certificate.answer)]})
    if family == "whole_fraction":
        whole, denominator = p
        numerator = whole * denominator
        if stage == "independent":
            return Task.from_data({"kind": "entry", "prompt": f"Write {whole} whole{'s' if whole != 1 else ''} as a fraction with denominator {denominator}.",
                                   "hint": f"Count {denominator} equal parts for each whole.",
                                   "explanation": f"{whole} whole{'s contain' if whole != 1 else ' contains'} {numerator} parts of size 1/{denominator}, so {whole} = {numerator}/{denominator}.",
                                   "labels": ["fraction"], "answers": [f"{numerator}/{denominator}"],
                                   "answer_denominators": [denominator]})
        if stage == "application":
            return Task.from_data({"kind": "number_line",
                                   "prompt": f"A trail is {numerator}/{denominator} kilometers long. Mark its length on the number line.",
                                   "hint": f"Each kilometer contains {denominator} equal steps. Count the steps from zero.",
                                   "explanation": f"{numerator} parts of size 1/{denominator} make {whole} kilometers.",
                                   "minimum": 0, "maximum": whole + 1, "denominator": denominator,
                                   "values": [str(whole)]})
        return Task.from_data({"kind": "entry",
                               "prompt": f"How many wholes are {numerator} parts of size 1/{denominator}?",
                               "hint": f"Group {denominator} equal parts to make each whole.",
                               "explanation": f"{numerator} parts make {whole} whole{'s' if whole != 1 else ''}.",
                               "labels": ["wholes"], "answers": [str(whole)], "answer_formats": ["numeral"]})
    if family in ("equivalent", "equivalent_grade3"):
        n, d, target = p
        if not isinstance(certificate, FractionCertificate) or not isinstance(certificate.expression, EquivalenceExpression):
            raise ValueError("Fraction equivalence requires a derivation certificate")
        selected = certificate.steps[0].value.numerator
        if stage == "independent":
            return Task.from_data({
                "kind": "tiles",
                "prompt": (f"Tony needs {n}/{d} of a ribbon. Paint that amount on strip A, "
                           f"then paint the same amount on strip B. Both strips are the same-sized whole. "
                           f"Strip A has {d} equal parts; strip B has {target} equal parts. Start at the left."),
                "hint": "Split each original part into the same number of smaller parts.",
                "explanation": (f"Each of the {d} original parts becomes {target//d} smaller parts. "
                                f"The same amount is {selected}/{target} of the whole."),
                "columns": target, "rows": 2, "counts": [2*selected],
                "row_counts": [selected, selected], "strip_partitions": [d, target],
            })
        if app:
            smaller = selected
            return Task.from_data({
                "kind": "order",
                "prompt": (f"Tony compares two same-sized ribbons. Arrange an explanation of why "
                           f"{n}/{d} of a ribbon equals {smaller}/{target} of a ribbon."),
                "hint": "Put the starting amount and equal split before their consequences.",
                "explanation": (f"Splitting each original part into {target//d} equal pieces makes "
                                f"{target} pieces in the whole and {smaller} in the selected amount. "
                                "The amount and the whole stay the same."),
                "cards": [
                    f"Start with {n} of {d} equal parts of the whole.",
                    f"Split every original part into {target//d} equal smaller parts.",
                    f"The whole has {target} parts and the selected amount has {smaller} parts.",
                    f"The amount and the whole did not change, so {n}/{d} = {smaller}/{target}.",
                ],
                "answer": [0, 1, 2, 3],
                "order_dependencies": [[0, 2], [1, 2], [2, 3]],
            })
        allowed = (2, 3, 4, 6, 8) if family == "equivalent_grade3" else (2, 3, 4, 5, 6, 8, 10, 12, 100)
        return Task.from_data({
            "kind": "entry",
            "prompt": (f"Write a fraction equal to {n}/{d} using a different denominator. "
                       f"Choose a denominator from {', '.join(map(str, allowed))}."),
            "hint": "Keep the whole and amount the same when you change the size of the parts.",
            "explanation": f"One possible equivalent fraction is {selected}/{target}.",
            "labels": ["Equivalent fraction"],
            "answers": [f"{selected}/{target}"],
            "answer_formats": ["fraction"],
            "answer_fraction_denominators": [value for value in allowed if value != d],
        })
    if family == "fraction_story":
        variant, a, b, c, d = p
        if not isinstance(certificate, (FractionCertificate, EquationCertificate)) or not isinstance(certificate.answer, Fraction):
            raise ValueError("A fraction story requires a derivation certificate")
        vessel = "jug" if stage == "independent" else "tank" if app else "bottle"
        if variant == 0:
            prompt = (f"A {vessel} holds {a}/{b} liters of water. Tony adds {c}/{d} liters. "
                      f"How many liters are in the {vessel} now?")
            explanation = f"Add the amounts using equal-sized units: {a}/{b} + {c}/{d} = {certificate.answer} liters."
        elif variant == 1:
            prompt = (f"A {vessel} holds {a}/{b} liters of water. Tony pours out {c}/{d} liters. "
                      f"How many liters remain in the {vessel}?")
            explanation = f"Subtract using equal-sized units: {a}/{b} - {c}/{d} = {certificate.answer} liters."
        else:
            total = Fraction(a, b) + Fraction(c, d)
            prompt = (f"A {vessel} holds {total} liters after Tony added {c}/{d} liters of water. "
                      f"How many liters were in the {vessel} before he added water?")
            explanation = (f"The starting amount plus {c}/{d} equals {total}. "
                           f"Subtract: {total} - {c}/{d} = {certificate.answer} liters.")
        return Task.from_data({"kind": "entry", "prompt": prompt,
                               "hint": "Identify the missing amount, then use equal-sized fraction units.",
                               "explanation": explanation, "labels": ["liters"],
                               "answers": [str(certificate.answer)]})
    if family in ("fraction_add", "fraction_divide", "signed_product"):
        if family == "fraction_divide":
            a, b, c, d = p
            op = 1
        else:
            op, a, b, c, d = p
        left, right = Fraction(a, b), Fraction(c, d)
        if family == "fraction_add":
            if not isinstance(certificate, FractionCertificate) or not isinstance(certificate.answer, Fraction):
                raise ValueError("Fraction addition requires a derivation certificate")
            sign, answer = ("+" if op == 0 else "-"), certificate.answer
            left_text, right_text = f"{a}/{b}", f"{c}/{d}"
            prompt = (f"Join {left_text} m and {right_text} m of ribbon. Total meters?" if op == 0 else
                      f"Use {right_text} m from a {left_text}-meter ribbon. Meters remaining?") if app else f"Compute ({left_text}) {sign} ({right_text})."
            hint = "Use equal-sized fraction units before combining or separating."
        else:
            if family == "fraction_divide":
                if (not isinstance(certificate, FractionCertificate) or not isinstance(certificate.expression, FractionExpression)
                        or certificate.expression.operation != "divide"
                        or not isinstance(certificate.answer, Fraction)):
                    raise ValueError("Fraction division requires a quotient certificate")
                sign, answer = "/", certificate.answer
            else:
                sign, answer = ("*", left*right) if op == 0 else ("/", left/right)
            prompt = (f"A change of {left} meters per minute lasts {right} minutes. Net change in meters?"
                      if family == "signed_product" and op == 0 and right > 0 else
                      f"A ribbon is {left} meters long. One piece-length is {right} meters. How many piece-lengths?"
                      if family == "fraction_divide" else f"Compute ({left}) {sign} ({right}).") if app else f"Compute ({left}) {sign} ({right})."
            hint = "Use multiplication to check a quotient; track the signs."
        return _entry(prompt, hint, ("Value",), (answer,))
    if family == "fraction_times":
        n, d, whole = p
        if (not isinstance(certificate, FractionCertificate) or not isinstance(certificate.expression, FractionExpression)
                or certificate.expression.operation != "multiply"
                or not isinstance(certificate.answer, Fraction)):
            raise ValueError("Fraction multiplication requires a product certificate")
        return _entry(f"Each of {whole} projects needs {n}/{d} meter of ribbon. Total meters?" if app else
                      f"Find ({n}/{d}) * {whole}.", "Count that many copies of the fraction.",
                      ("Value",), (certificate.answer,))
    if family == "affine_equivalence":
        a, b, variant = p
        if not isinstance(certificate, EquivalenceCertificate):
            raise ValueError("Expression equivalence requires a derivation certificate")
        constant = a * b + variant
        if stage == "independent":
            prompt = (f"Are {a} * (x + {b}) and {a} * x + {constant} equal for every rational x? "
                      "Answer yes or no.")
        elif app:
            prompt = (f"Tony fills {a} bags, each with x green tokens and {b} gold tokens. "
                      f"Is {a} * x + {constant} the total for every nonnegative whole-number x? Answer yes or no.")
        else:
            prompt = f"Complete {a} * (x + {b}) = {a} * x + __ for every rational x."
        answer = a * b if stage == "retention" else "yes" if certificate.answer else "no"
        return Task.from_data({
            "kind": "entry", "prompt": prompt,
            "hint": "Distribute the number of groups to both parts inside the parentheses.",
            "explanation": f"Distributing gives {a} * x + {a * b}.",
            "labels": ["constant" if stage == "retention" else "yes or no"], "answers": [str(answer)],
        })
    if family == "volume":
        a, b, c = p
        return _entry(f"An exhibit box is {a} cm long, {b} cm wide and {c} cm high. Find its volume.",
                      "Count one layer of unit cubes, then the equal layers.", ("Volume (cubic centimeters)",), (a*b*c,))
    if family == "rate":
        n, total = p
        price = Fraction(total, n)
        return _entry(f"{n} kits cost ${total}. Find dollars per kit" +
                      (f" and the cost of {n+1} kits at that rate." if app else "."),
                      "Divide the total cost by the number of kits.",
                      ("Dollars per kit", "New cost (dollars)") if app else ("Dollars per kit",),
                      (price, price*(n+1)) if app else (price,))
    if family == "one_step":
        op, a, b, c, d = p
        coefficient, total = Fraction(a, b), Fraction(c, d)
        if not isinstance(certificate, EquationCertificate):
            raise ValueError("A one-step equation requires a derivation certificate")
        prompt = (f"A machine adds {coefficient} to a number and gets {total}. Find its input." if op == 0 else
                  f"A machine multiplies a number by {coefficient} and gets {total}. Find its input.") if app else (
                      f"Solve x + ({coefficient}) = {total}." if op == 0 else f"Solve ({coefficient}) * x = {total}.")
        return _entry(prompt, "Undo the operation on both sides; substitute to check.", ("x",), (certificate.answer,))
    if family == "signed_sum":
        a, b, c, d = p
        terms = tuple(Fraction(value, d) for value in (a, b, c))
        expression = " + ".join(f"({value})" for value in terms)
        return _entry(f"A balance changes by {', '.join(str(v) for v in terms)} dollars. Find the net change."
                      if app else f"Compute {expression}.", "Regroup rational numbers without changing their signs.",
                      ("Net change" if app else "Value",), (sum(terms),))
    if family in ("linear", "two_sides"):
        if not isinstance(certificate, EquationCertificate):
            raise ValueError("A linear equation requires a derivation certificate")
        if family == "linear":
            a, b, total = p
            prompt = (f"A machine multiplies its input by {a}, then adds ({b}), giving {total}. Find the input."
                      if app else f"Solve {a} * x + ({b}) = {total}.")
        else:
            a, b, c, d = p
            prompt = (f"Two machines give equal outputs: A gives {a} * x + ({b}); B gives {c} * x + ({d}). Find x."
                      if app else f"Solve {a} * x + ({b}) = {c} * x + ({d}).")
        return _entry(prompt, "Keep both sides equal when moving variable and constant terms.",
                      ("x",), (certificate.answer,))
    if family == "powers":
        op, base, m, n = p
        return _entry(f"Find the missing integer exponent: ({base}^{m}) {'*' if op == 0 else '/'} ({base}^{n}) = {base}^?.",
                      "Use the same-base product or quotient rule.", ("Exponent",), (m+n if op == 0 else m-n,))
    if family == "slope":
        x1, y1, x2, y2 = p
        rate = Fraction(y2-y1, x2-x1)
        return _entry(f"At time {x1} a robot is at position {y1}; at time {x2} it is at {y2}. Motion is linear. Find rate and position at time zero."
                      if app else f"A line passes through ({x1}, {y1}) and ({x2}, {y2}). Find its slope and y-intercept.",
                      "Divide the change in output by the change in input, then use a point.",
                      ("Rate / slope", "Initial value / y-intercept"), (rate, y1-rate*x1))
    if family == "arithmetic":
        first, difference, n = p
        return _entry(f"An arithmetic pattern starts at {first} and changes by ({difference}) each step. Find term {n}, counting the start as term 1.",
                      "There are one fewer changes than the term number.", ("Term",), (first+(n-1)*difference,))
    raise ValueError(f"Unknown assessment family: {family}")


@dataclass(frozen=True)
class Assessment:
    lesson_id: str
    stage: str
    definition: str
    family: str
    parameters: Parameters
    mathematical_key: str
    task: Task
    certificate: FractionCertificate | EquationCertificate | EquivalenceCertificate | DomainCertificate | None = field(default=None, repr=False)

    @property
    def id(self) -> str:
        return hashlib.sha256(repr((self.lesson_id, self.stage, self.definition, self.mathematical_key)).encode()).hexdigest()


def build(lesson: CourseLesson, stage: str, parameters: Parameters) -> Assessment:
    binding = binding_for(lesson)
    if binding is None or parameters not in parameter_pool(lesson.id):
        raise ValueError("Assessment parameters are outside the reviewed lesson domain")
    if binding.family in domain_assessments.SCOPES:
        certificate = domain_assessments.derive(binding.family, parameters)
    elif binding.family == "fraction_add":
        certificate = derive_sum(lesson.id, parameters)
    elif binding.family in ("equivalent", "equivalent_grade3"):
        certificate = derive_equivalence(lesson.id, parameters)
    elif binding.family == "fraction_compare":
        certificate = derive_comparison(lesson.id, parameters)
    elif binding.family == "fraction_area":
        certificate = derive_product(lesson.id, parameters)
    elif binding.family == "fraction_times":
        n, d, whole = parameters
        certificate = derive_product(lesson.id, (n, d, whole, 1))
    elif binding.family == "fraction_location":
        n, d = parameters
        certificate = derive_product(lesson.id, (n, 1, 1, d))
    elif binding.family == "fraction_divide":
        certificate = derive_quotient(lesson.id, parameters)
    elif binding.family == "fraction_story":
        variant, a, b, c, d = parameters
        if variant == 2:
            equation = Equation(AlgebraicExpression("add", Variable(), RationalTerm(c, d)),
                                RationalTerm(a * d + c * b, b * d))
            certificate = derive_equation(lesson.id, equation)
        else:
            certificate = derive_sum(lesson.id, parameters)
    elif binding.family == "affine_equivalence":
        a, b, variant = parameters
        constant = a * b + (0 if stage == "retention" else variant)
        expressions = Equation(
            AlgebraicExpression("multiply", RationalTerm(a, 1),
                                AlgebraicExpression("add", Variable(), RationalTerm(b, 1))),
            AlgebraicExpression("add",
                                AlgebraicExpression("multiply", RationalTerm(a, 1), Variable()),
                                RationalTerm(constant, 1)))
        certificate = derive_affine_equivalence(lesson.id, expressions)
    elif binding.family == "one_step":
        certificate = derive_equation(lesson.id, one_step_equation(parameters))
    elif binding.family in ("linear", "two_sides"):
        certificate = derive_equation(lesson.id, linear_equation(parameters))
    else:
        certificate = None
    result = Assessment(lesson.id, stage, definition(lesson, stage), binding.family, parameters,
                        mathematical_key(binding.family, parameters),
                        _render(binding.family, parameters, stage, lesson.grade, certificate), certificate)
    from .assessment_validation import validate
    validate(result)
    return result


def choose(lesson: CourseLesson, stage: str, seen: set[str], rng: random.Random | None = None,
           *, parameter_filter: Callable[[Parameters], bool] | None = None) -> Assessment | None:
    binding = binding_for(lesson)
    if binding is None or stage not in PARAMETER_STAGES:
        raise ValueError("No reviewed generator for this assessment")
    available = [p for p in parameter_pool(lesson.id) if mathematical_key(binding.family, p) not in seen]
    if binding.family in ("equivalent", "equivalent_grade3"):
        seen_amounts = {Fraction(n, d) for n, d, target in _raw_parameters(lesson.id)
                        if mathematical_key(binding.family, (n, d, target)) in seen}
        available = [p for p in available if Fraction(p[0], p[1]) not in seen_amounts]
    if parameter_filter is not None:
        available = [p for p in available if parameter_filter(p)]
    return build(lesson, stage, (rng or random.SystemRandom()).choice(available)) if available else None
