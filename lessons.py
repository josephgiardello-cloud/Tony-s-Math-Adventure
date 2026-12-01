"""Authored instruction, kept separate from assessed question evidence."""
from __future__ import annotations

from dataclasses import dataclass

from manipulatives import ArithmeticSpec, BaseTenBoard, BaseTenSpec


@dataclass(frozen=True)
class LessonFrame:
    text: str
    blocks: BaseTenSpec


@dataclass(frozen=True)
class GuidedStep:
    start: BaseTenSpec
    goal: BaseTenSpec
    instruction: str
    hint: str

    def matches(self, board: BaseTenBoard) -> bool:
        target = BaseTenBoard(self.goal)
        return board.units == target.units and all(board.count(unit) == target.count(unit)
                                                  for unit in target.units)


@dataclass(frozen=True)
class PlaceValueLesson:
    discover: LessonFrame
    demonstration: tuple[LessonFrame, ...]
    guided_start: BaseTenSpec
    goal: BaseTenSpec
    instruction: str
    hint: str

    @property
    def heading(self) -> str:
        return "Learn place value"

    @property
    def guided_steps(self) -> tuple[GuidedStep, ...]:
        return (GuidedStep(self.guided_start, self.goal, self.instruction, self.hint),)

    @property
    def example_numbers(self) -> tuple[int, ...]:
        frames = (self.discover, *self.demonstration)
        return tuple(sorted({BaseTenBoard(frame.blocks).total for frame in frames}
                            | {BaseTenBoard(self.goal).total}))

    def matches(self, board: BaseTenBoard) -> bool:
        return self.guided_steps[0].matches(board)


@dataclass(frozen=True)
class ArithmeticLesson:
    heading: str
    discover: LessonFrame
    demonstration: tuple[LessonFrame, ...]
    guided_steps: tuple[GuidedStep, ...]
    examples: tuple[ArithmeticSpec, ...]

    @property
    def example_numbers(self) -> tuple[int, ...]:
        boards = [self.discover.blocks, *(frame.blocks for frame in self.demonstration)]
        boards.extend(spec for step in self.guided_steps for spec in (step.start, step.goal))
        return tuple(sorted({BaseTenBoard(spec).total for spec in boards}))


def arithmetic_strategy(problem: ArithmeticSpec) -> str | None:
    if problem.missing_change:
        return None
    a, b = problem.start, problem.change
    if problem.subtract:
        if 10 < a < 20 and a % 10 < b < 10:
            return "subtract-through-ten"
        if 20 <= a <= 100 and 10 <= b < a and a % 10 < b % 10:
            return "regroup-subtraction"
    else:
        if 0 < a < 10 and 0 < b < 10 and a + b > 10:
            return "make-ten"
        if 10 <= a and 10 <= b and a + b <= 100 and a % 10 + b % 10 >= 10:
            return "regroup-addition"
    return None


def arithmetic_lesson(grade: int, skill: str, problem: ArithmeticSpec | None) -> ArithmeticLesson | None:
    supported = {
        1: ("Word Problems Add", "Word Problems Subtract", "Add and Subtract 20"),
        2: ("Add and Subtract 20", "Add Within 100", "Subtract Within 100"),
    }
    if problem is None or skill not in supported.get(grade, ()):
        return None
    strategy = arithmetic_strategy(problem)
    if strategy == "make-ten":
        return ArithmeticLesson(
            "Make a ten",
            LessonFrame("The cart has 8 supply packs. We need to add 5. Let's stop at ten first!",
                        BaseTenSpec(ones=8, maximum=20)),
            (LessonFrame("Split 5 into 2 and 3. Add 2 ones to 8: 8 + 2 = 10. Keep the other 3 for later.",
                         BaseTenSpec(ones=10, maximum=20)),
             LessonFrame("Trade the 10 ones for 1 ten. It is still 10 supplies.",
                         BaseTenSpec(tens=1, maximum=20)),
             LessonFrame("Now add the remaining 3 ones: 10 + 3 = 13. So 8 + 5 = 13.",
                         BaseTenSpec(tens=1, ones=3, maximum=20))),
            (GuidedStep(BaseTenSpec(ones=9, maximum=20), BaseTenSpec(tens=1, maximum=20),
                        "Your turn: build 9 + 6. First add 1 one to the 9, then group 10 into 1 ten.",
                        "Split 6 into 1 and 5. Add just 1 one now, then choose Group 10 for Ones."),
             GuidedStep(BaseTenSpec(tens=1, maximum=20), BaseTenSpec(tens=1, ones=5, maximum=20),
                        "You used 1 of the 6. Add the remaining 5 ones to the ten. What is 9 + 6?",
                        "Keep your ten. Click Add 1 five times: 10 + 5 = 15.")),
            (ArithmeticSpec(8, 5), ArithmeticSpec(9, 6)))
    if strategy == "subtract-through-ten":
        return ArithmeticLesson(
            "Subtract through ten",
            LessonFrame("The cart has 13 supplies. Deliver 5. We can subtract in two small parts!",
                        BaseTenSpec(tens=1, ones=3, maximum=20)),
            (LessonFrame("Trade 1 ten for 10 ones. Now all 13 supplies are loose; none were added or lost.",
                         BaseTenSpec(ones=13, maximum=20)),
             LessonFrame("Split the 5 to deliver into 3 and 2. Take away 3 first: 13 - 3 = 10.",
                         BaseTenSpec(ones=10, maximum=20)),
             LessonFrame("Take away the remaining 2: 10 - 2 = 8. We removed 5 in all, so 13 - 5 = 8.",
                         BaseTenSpec(ones=8, maximum=20))),
            (GuidedStep(BaseTenSpec(tens=1, ones=4, maximum=20), BaseTenSpec(ones=14, maximum=20),
                        "Your turn: build 14 - 6. First split the ten into ones so you can move them.",
                        "Choose Tens, then Split 1. Keep all 14 supplies for now."),
             GuidedStep(BaseTenSpec(ones=14, maximum=20), BaseTenSpec(ones=10, maximum=20),
                        "Split the 6 to deliver into 4 and 2. Remove 4 ones first to reach 10.",
                        "Choose Ones and remove a block four times. Save the last 2 removals for next."),
             GuidedStep(BaseTenSpec(ones=10, maximum=20), BaseTenSpec(ones=8, maximum=20),
                        "Now remove the remaining 2 ones. You have delivered 6 altogether. What is 14 - 6?",
                        "Remove 2 more ones. There should be 8 supplies left.")),
            (ArithmeticSpec(13, 5, True), ArithmeticSpec(14, 6, True)))
    if strategy == "regroup-addition":
        return ArithmeticLesson(
            "Regroup to add",
            LessonFrame("Pack 28 supplies and then 15 more. Let's add tens and ones to fill the cart.",
                        BaseTenSpec(tens=2, ones=8, maximum=100)),
            (LessonFrame("The 15 has 1 ten and 5 ones. Add its ten first: 2 tens + 1 ten = 3 tens.",
                         BaseTenSpec(tens=3, ones=8, maximum=100)),
             LessonFrame("Add its 5 ones: 8 + 5 = 13 ones. Now we have 3 tens and 13 ones.",
                         BaseTenSpec(tens=3, ones=13, maximum=100)),
             LessonFrame("Trade 10 ones for 1 ten: 4 tens and 3 ones. So 28 + 15 = 43.",
                         BaseTenSpec(tens=4, ones=3, maximum=100))),
            (GuidedStep(BaseTenSpec(tens=3, ones=6, maximum=100),
                        BaseTenSpec(tens=5, ones=6, maximum=100),
                        "Your turn: build 36 + 27. The 27 has 2 tens and 7 ones. Add its 2 tens first.",
                        "Click Add 10 twice. Keep the 6 starting ones."),
             GuidedStep(BaseTenSpec(tens=5, ones=6, maximum=100),
                        BaseTenSpec(tens=5, ones=13, maximum=100),
                        "Now add the 7 ones from 27. Keep them loose for this step.",
                        "Click Add 1 seven times. You will have 5 tens and 13 ones."),
             GuidedStep(BaseTenSpec(tens=5, ones=13, maximum=100),
                        BaseTenSpec(tens=6, ones=3, maximum=100),
                        "Trade 10 of the 13 ones for a ten. What is 36 + 27?",
                        "Choose Ones, then Group 10. The extra ten makes 6 tens and 3 ones: 63.")),
            (ArithmeticSpec(28, 15), ArithmeticSpec(36, 27)))
    if strategy == "regroup-subtraction":
        return ArithmeticLesson(
            "Regroup to subtract",
            LessonFrame("The cart has 42 supplies. Deliver 17. There are only 2 loose ones, but we need to take 7.",
                        BaseTenSpec(tens=4, ones=2, maximum=100)),
            (LessonFrame("Trade 1 ten for 10 ones: 3 tens and 12 ones. The total is still 42.",
                         BaseTenSpec(tens=3, ones=12, maximum=100)),
             LessonFrame("The 17 has 1 ten and 7 ones. Remove its 7 ones first: 12 - 7 = 5 ones.",
                         BaseTenSpec(tens=3, ones=5, maximum=100)),
             LessonFrame("Remove its 1 ten: 3 tens - 1 ten = 2 tens. So 42 - 17 = 25.",
                         BaseTenSpec(tens=2, ones=5, maximum=100))),
            (GuidedStep(BaseTenSpec(tens=5, ones=3, maximum=100),
                        BaseTenSpec(tens=4, ones=13, maximum=100),
                        "Your turn: build 53 - 28. We need 8 ones. First trade a ten for 10 ones.",
                        "Choose Tens, then Split 1. Keep the total at 53: 4 tens and 13 ones."),
             GuidedStep(BaseTenSpec(tens=4, ones=13, maximum=100),
                        BaseTenSpec(tens=4, ones=5, maximum=100),
                        "Remove the 8 ones from 28. Keep the tens for the next step.",
                        "Choose Ones and remove a block eight times. Leave 4 tens and 5 ones."),
             GuidedStep(BaseTenSpec(tens=4, ones=5, maximum=100),
                        BaseTenSpec(tens=2, ones=5, maximum=100),
                        "Now remove the 2 tens from 28. What is 53 - 28?",
                        "Choose Tens and remove a block twice. You have 2 tens and 5 ones: 25.")),
            (ArithmeticSpec(42, 17, True), ArithmeticSpec(53, 28, True)))
    return None


def place_value_lesson(grade: int, skill: str) -> PlaceValueLesson | None:
    if grade in (0, 1) and skill == "Tens and Ones":
        if grade == 0:
            return PlaceValueLesson(
                LessonFrame("We have 12 loose supplies. Bundles of ten will make them easier to carry!",
                            BaseTenSpec(ones=12, maximum=19)),
                (LessonFrame("Trade 10 ones for 1 ten. Two ones are left. We still have 12 supplies.",
                             BaseTenSpec(tens=1, ones=2, maximum=19)),
                 LessonFrame("One ten is 10. Add the 2 ones: 10 + 2 = 12. Trading did not change the total.",
                             BaseTenSpec(tens=1, ones=2, maximum=19))),
                BaseTenSpec(ones=14, maximum=19), BaseTenSpec(tens=1, ones=4, maximum=19),
                "Your turn! Pack 14 supplies as 1 ten and 4 ones, then check your blocks.",
                "Choose Ones and group 10, or drag a one into Tens. Leave 4 ones loose.")
        return PlaceValueLesson(
            LessonFrame("We have 23 loose supplies. Let's pack them in bundles of ten.",
                        BaseTenSpec(ones=23, maximum=99)),
            (LessonFrame("The first 10 ones become 1 ten. There are 13 ones left. The total is still 23.",
                         BaseTenSpec(tens=1, ones=13, maximum=99)),
             LessonFrame("Bundle 10 more ones. Now 2 tens are worth 20, and 3 ones are worth 3: 20 + 3 = 23.",
                         BaseTenSpec(tens=2, ones=3, maximum=99))),
            BaseTenSpec(tens=2, ones=14, maximum=99), BaseTenSpec(tens=3, ones=4, maximum=99),
            "Your turn! Pack 34 supplies as 3 tens and 4 ones, then check your blocks.",
            "There are already 2 tens. Group 10 of the 14 ones to make one more ten.")
    if grade == 2 and skill == "Place Value to 1000":
        return PlaceValueLesson(
            LessonFrame("We have 12 bundles of ten and 3 loose supplies: 120 + 3 = 123. Let's pack a bigger crate!",
                        BaseTenSpec(tens=12, ones=3)),
            (LessonFrame("Ten tens trade for 1 hundred. We now have 1 hundred, 2 tens and 3 ones. Still 123!",
                         BaseTenSpec(1, 2, 3)),
             LessonFrame("Place tells value: the 1 means 100, the 2 means 20, and the 3 means 3. 100 + 20 + 3 = 123.",
                         BaseTenSpec(1, 2, 3))),
            BaseTenSpec(1, 13, 4), BaseTenSpec(2, 3, 4),
            "Your turn! Pack 234 supplies as 2 hundreds, 3 tens and 4 ones, then check your blocks.",
            "There is already 1 hundred. Group 10 of the 13 tens to make one more hundred.")
    return None
