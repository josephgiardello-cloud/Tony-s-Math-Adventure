"""Common Core-aligned question generators for every grade (K = 0 through 8).

``CURRICULUM[grade]`` is a tuple of :class:`Skill` (name, CCSS-M standard code,
generator). See core.py for the generator contract and visual vocabulary.
"""
from . import grade_1, grade_2, grade_3, grade_4, grade_5, grade_6, grade_7, grade_8, grade_k
from .core import Skill, answers_match, finalize, normalize_answer, numeric_value

CURRICULUM: tuple[tuple[Skill, ...], ...] = tuple(
    module.SKILLS for module in (grade_k, grade_1, grade_2, grade_3, grade_4, grade_5, grade_6, grade_7, grade_8)
)

__all__ = ["CURRICULUM", "Skill", "answers_match", "finalize", "normalize_answer", "numeric_value"]
