"""The audit denominator: CCSS requirements, independent of implemented skills."""
from __future__ import annotations

from dataclasses import dataclass


CONTENT_SOURCE = "https://learning.ccsso.org/wp-content/uploads/2022/11/ADA-Compliant-Math-Standards.pdf"
CONTENT_PAGES = ((11, 12), (15, 16), (19, 20), (23, 26), (29, 32),
                 (35, 38), (42, 45), (48, 51), (54, 56))
APPENDIX_SOURCE = "https://camc.memberclicks.net/assets/docs/CCSSI_Mathematics_Appendix_A.pdf"
GIFTED_SOURCE = "https://assets.noviams.com/novi-file-uploads/nagc/NAGC_2019_PreK-Grade_12_Standards_updated.pdf"

# Inclusive numbered ranges within each published cluster.
CLUSTERS: tuple[dict[str, tuple[int, int]], ...] = (
    {"CC.A": (1, 3), "CC.B": (4, 5), "CC.C": (6, 7), "OA.A": (1, 5),
     "NBT.A": (1, 1), "MD.A": (1, 2), "MD.B": (3, 3), "G.A": (1, 3), "G.B": (4, 6)},
    {"OA.A": (1, 2), "OA.B": (3, 4), "OA.C": (5, 6), "OA.D": (7, 8),
     "NBT.A": (1, 1), "NBT.B": (2, 3), "NBT.C": (4, 6),
     "MD.A": (1, 2), "MD.B": (3, 3), "MD.C": (4, 4), "G.A": (1, 3)},
    {"OA.A": (1, 1), "OA.B": (2, 2), "OA.C": (3, 4), "NBT.A": (1, 4),
     "NBT.B": (5, 9), "MD.A": (1, 4), "MD.B": (5, 6), "MD.C": (7, 8),
     "MD.D": (9, 10), "G.A": (1, 3)},
    {"OA.A": (1, 4), "OA.B": (5, 6), "OA.C": (7, 7), "OA.D": (8, 9),
     "NBT.A": (1, 3), "NF.A": (1, 3), "MD.A": (1, 2), "MD.B": (3, 4),
     "MD.C": (5, 7), "MD.D": (8, 8), "G.A": (1, 2)},
    {"OA.A": (1, 3), "OA.B": (4, 4), "OA.C": (5, 5), "NBT.A": (1, 3),
     "NBT.B": (4, 6), "NF.A": (1, 2), "NF.B": (3, 4), "NF.C": (5, 7),
     "MD.A": (1, 3), "MD.B": (4, 4), "MD.C": (5, 7), "G.A": (1, 3)},
    {"OA.A": (1, 2), "OA.B": (3, 3), "NBT.A": (1, 4), "NBT.B": (5, 7),
     "NF.A": (1, 2), "NF.B": (3, 7), "MD.A": (1, 1), "MD.B": (2, 2),
     "MD.C": (3, 5), "G.A": (1, 2), "G.B": (3, 4)},
    {"RP.A": (1, 3), "NS.A": (1, 1), "NS.B": (2, 4), "NS.C": (5, 8),
     "EE.A": (1, 4), "EE.B": (5, 8), "EE.C": (9, 9), "G.A": (1, 4),
     "SP.A": (1, 3), "SP.B": (4, 5)},
    {"RP.A": (1, 3), "NS.A": (1, 3), "EE.A": (1, 2), "EE.B": (3, 4),
     "G.A": (1, 3), "G.B": (4, 6), "SP.A": (1, 2), "SP.B": (3, 4), "SP.C": (5, 8)},
    {"NS.A": (1, 2), "EE.A": (1, 4), "EE.B": (5, 6), "EE.C": (7, 8),
     "F.A": (1, 3), "F.B": (4, 5), "G.A": (1, 5), "G.B": (6, 8),
     "G.C": (9, 9), "SP.A": (1, 4)},
)

SUBSTANDARDS: dict[str, str] = {
    "K.CC.B.4": "abc",
    "1.NBT.B.2": "abc",
    "2.NBT.A.1": "ab",
    "3.NF.A.2": "ab", "3.NF.A.3": "abcd", "3.MD.C.5": "ab", "3.MD.C.7": "abcd",
    "4.NF.B.3": "abcd", "4.NF.B.4": "abc", "4.MD.C.5": "ab",
    "5.NBT.A.3": "ab", "5.NF.B.4": "ab", "5.NF.B.5": "ab", "5.NF.B.7": "abc",
    "5.MD.C.3": "ab", "5.MD.C.5": "abc",
    "6.RP.A.3": "abcd", "6.NS.C.6": "abc", "6.NS.C.7": "abcd",
    "6.EE.A.2": "abc", "6.SP.B.5": "abcd",
    "7.RP.A.2": "abcd", "7.NS.A.1": "abcd", "7.NS.A.2": "abcd",
    "7.EE.B.4": "ab", "7.SP.C.7": "ab", "7.SP.C.8": "abc",
    "8.EE.C.7": "ab", "8.EE.C.8": "abc", "8.G.A.1": "abc",
}


@dataclass(frozen=True)
class Standard:
    id: str
    grade: int
    parent: str | None = None

    @property
    def source_url(self) -> str:
        grade, domain, cluster, number = self.id.split(".")
        suffix = f"{number[:-1]}/{number[-1]}" if number[-1].isalpha() else number
        return f"https://www.thecorestandards.org/Math/Content/{grade}/{domain}/{cluster}/{suffix}/"


def _standards() -> tuple[Standard, ...]:
    records: list[Standard] = []
    for grade, clusters in enumerate(CLUSTERS):
        prefix = "K" if grade == 0 else str(grade)
        for cluster, (first, last) in clusters.items():
            for number in range(first, last + 1):
                identifier = f"{prefix}.{cluster}.{number}"
                records.append(Standard(identifier, grade))
                records.extend(Standard(identifier + letter, grade, identifier)
                               for letter in SUBSTANDARDS.get(identifier, ""))
    return tuple(records)


STANDARDS = _standards()
STANDARD_BY_ID = {standard.id: standard for standard in STANDARDS}
LEAF_STANDARDS = tuple(standard for standard in STANDARDS if standard.id not in SUBSTANDARDS)

MATHEMATICAL_PRACTICES: dict[str, str] = {
    "MP.1": "Choose a plan, monitor progress, and revise it when a problem is difficult.",
    "MP.2": "Connect quantities and units in a situation to abstract mathematical representations.",
    "MP.3": "Justify a claim and evaluate or improve another person's mathematical argument.",
    "MP.4": "Build a mathematical model, test its assumptions, and interpret its limitations.",
    "MP.5": "Choose a suitable mathematical tool and explain why it helps.",
    "MP.6": "Communicate accurately with definitions, notation, units, and appropriate precision.",
    "MP.7": "Use mathematical structure to explain relationships and simplify a problem.",
    "MP.8": "Generalize a repeated method and check that the resulting rule makes sense.",
}
