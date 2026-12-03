"""A short, optional Grade 2 delivery mission with a changing cargo count."""
from __future__ import annotations

from dataclasses import dataclass

from curriculum.core import QuestionData, q


@dataclass
class StationMission:
    route: str
    cargo: int = 28
    step: int = 0
    outcome: str = ""

    def __post_init__(self) -> None:
        if self.route not in ("bakery", "library"):
            raise ValueError("Choose the bakery or library route")

    @property
    def stops(self) -> tuple[str, str]:
        return ("bakery", "library") if self.route == "bakery" else ("library", "bakery")

    @property
    def intro(self) -> str:
        first, second = self.stops
        return (f"Rosie's train starts with 28 packages. You chose {first} first, then {second}. "
                "Calculate each load and delivery to prepare the festival train!")

    def question(self) -> tuple[QuestionData, int]:
        first, second = self.stops
        cargo = self.cargo
        if self.step == 0:
            prompt = f"The train has {cargo} packages. Rosie loads 16 more. How many are aboard?"
            answer, change, structure, difficulty = cargo + 16, 16, "join_result", 2
            hint = "Add the new packages to the packages already on the train."
        elif self.step == 1:
            prompt = f"The train has {cargo} packages. Deliver 19 to the {first}. How many remain?"
            answer, change, structure, difficulty = cargo - 19, 19, "take_result", 2
            hint = "Subtract the packages delivered from the number on the train."
        elif self.step == 2:
            prompt = f"After the {first} delivery, {cargo} packages remain. Load 13 more. How many are aboard?"
            answer, change, structure, difficulty = cargo + 13, 13, "join_result", 2
            hint = "Add the new load to the remaining packages."
        elif self.step == 3:
            prompt = f"The train has {cargo} packages. Deliver 18 to the {second}. How many remain?"
            answer, change, structure, difficulty = cargo - 18, 18, "take_result", 2
            hint = "Subtract the delivery from the packages aboard."
        elif self.step == 4:
            prompt = f"The festival needs 30 packages. There are {cargo} aboard. How many more should Rosie load?"
            answer, change, structure, difficulty = 30 - cargo, 30 - cargo, "join_change", 3
            hint = "Find the missing part: packages aboard plus the new load must make 30."
        elif self.step == 5:
            prompt = f"The train has {cargo} festival packages. Deliver all {cargo}. How many remain aboard?"
            answer, change, structure, difficulty = 0, cargo, "take_result", 2
            hint = "Taking the whole load away leaves no packages on the train."
        else:
            raise ValueError("The station delivery is complete")
        if structure == "take_result":
            parts = (answer, change)
            explanation = f"{cargo} - {change} = {answer}."
        else:
            parts = (cargo, change)
            explanation = f"{cargo} + {change} = {cargo + change}."
        data = q(prompt, answer, explanation, hint,
                 [answer + 10, max(0, answer - 10), answer + 1, answer + 2])
        data["representation"] = "stories"
        data["structure"] = structure
        data["part_whole"] = parts
        return data, difficulty

    def advance(self) -> None:
        if self.step == 0:
            self.cargo += 16
            self.outcome = f"The train is loaded with {self.cargo} packages and heads to the {self.stops[0]}."
        elif self.step == 1:
            self.cargo -= 19
            self.outcome = f"The {self.stops[0]} receives 19 packages. {self.cargo} remain on the train."
        elif self.step == 2:
            self.cargo += 13
            self.outcome = f"Rosie loads 13 more. The train carries {self.cargo} packages to the {self.stops[1]}."
        elif self.step == 3:
            self.cargo -= 18
            self.outcome = f"The {self.stops[1]} receives 18 packages. {self.cargo} remain aboard."
        elif self.step == 4:
            self.cargo = 30
            self.outcome = "The festival load is ready: 30 packages are aboard the train."
        elif self.step == 5:
            self.cargo = 0
            self.outcome = "All 30 packages reach the festival. The empty train rolls back to the station!"
        else:
            raise ValueError("The station delivery is complete")
        self.step += 1
