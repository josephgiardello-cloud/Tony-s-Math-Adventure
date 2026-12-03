"""A short, optional Grade 2 delivery mission with a changing cargo count."""
from __future__ import annotations

from dataclasses import dataclass
import math
import random
import re

from curriculum.core import QuestionData, finalize, q

DELIVERIES = {"bakery": 19, "library": 18}
LOAD_OPTIONS = (12, 16)


def validate_checkpoint(data: object, route: str) -> None:
    fields = {"version", "route", "question_step", "result", "question_id", "wrong_choices",
              "assisted", "answer_exposed", "chapter", "chapter_stars", "chapter_first_try",
              "total_stars", "attempts", "correct", "streak", "best_streak", "last_stars",
              "elapsed", "response_seconds"}
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] not in (1, 2):
        raise ValueError("Invalid Station Delivery checkpoint fields")
    if data["version"] == 2:
        fields.add("initial_load")
    if set(data) != fields:
        raise ValueError("Invalid Station Delivery checkpoint fields")
    if route not in DELIVERIES or data["route"] != route:
        raise ValueError("Invalid Station Delivery checkpoint route")
    step, result = data["question_step"], data["result"]
    if type(step) is not int or not 0 <= step < 6 or result not in ("active", "correct", "revealed"):
        raise ValueError("Invalid Station Delivery checkpoint step")
    if not isinstance(data["question_id"], str) or re.fullmatch(r"[0-9a-f]{32}", data["question_id"]) is None:
        raise ValueError("Invalid Station Delivery checkpoint question")
    if type(data["assisted"]) is not bool or type(data["answer_exposed"]) is not bool:
        raise ValueError("Invalid Station Delivery checkpoint assistance")
    if data["answer_exposed"] and not data["assisted"]:
        raise ValueError("An exposed answer must be assisted")
    initial_load = data.get("initial_load", 16)
    if type(initial_load) is not int or initial_load not in LOAD_OPTIONS:
        raise ValueError("Invalid Station Delivery starting load")
    mission = StationMission(route, initial_load=initial_load)
    for _ in range(step):
        mission.advance()
    question, _ = mission.question()
    choices = finalize(question, random.Random(0))
    wrong = data["wrong_choices"]
    if (not isinstance(wrong, list) or any(not isinstance(item, str) or item not in choices
                                            or item == question["answer"] for item in wrong)
            or len(set(wrong)) != len(wrong) or len(wrong) > 2
            or (result == "active" and len(wrong) > 1)
            or (result == "revealed" and len(wrong) != 2)
            or (result == "correct" and len(wrong) > 1)):
        raise ValueError("Invalid Station Delivery checkpoint responses")
    names = ("chapter", "chapter_stars", "chapter_first_try", "total_stars",
             "attempts", "correct", "streak", "best_streak", "last_stars")
    if any(type(data[name]) is not int or data[name] < 0 for name in names):
        raise ValueError("Invalid Station Delivery checkpoint score")
    completed = step + (result == "correct")
    if (data["chapter"] < 1 or data["chapter_first_try"] > completed
            or data["chapter_stars"] != completed + 2 * data["chapter_first_try"]
            or data["total_stars"] < data["chapter_stars"] or data["correct"] < completed
            or data["attempts"] < data["correct"] + len(wrong)
            or data["streak"] > data["best_streak"] or data["best_streak"] > data["correct"]
            or data["last_stars"] not in (0, 1, 3)
            or (result == "correct" and data["last_stars"] not in (1, 3))
            or (result != "correct" and data["last_stars"] != 0)):
        raise ValueError("Inconsistent Station Delivery checkpoint score")
    for name in ("elapsed", "response_seconds"):
        value = data[name]
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError("Invalid Station Delivery checkpoint timing")
    if data["response_seconds"] > data["elapsed"]:
        raise ValueError("Inconsistent Station Delivery checkpoint timing")


@dataclass
class StationMission:
    route: str
    initial_load: int = 16
    cargo: int = 28
    step: int = 0
    outcome: str = ""

    def __post_init__(self) -> None:
        if self.route not in ("bakery", "library"):
            raise ValueError("Choose the bakery or library route")
        if type(self.initial_load) is not int or self.initial_load not in LOAD_OPTIONS:
            raise ValueError("Choose a starting load of 12 or 16 packages")

    @property
    def stops(self) -> tuple[str, str]:
        return ("bakery", "library") if self.route == "bakery" else ("library", "bakery")

    @property
    def intro(self) -> str:
        first, second = self.stops
        return (f"Rosie's train starts with 28 packages. You chose to load {self.initial_load} more, "
                f"then visit the {first} first and the {second} second. "
                "The bakery needs 19 packages and the library needs 18. "
                "Calculate each load and delivery to prepare the festival train!")

    def question(self) -> tuple[QuestionData, int]:
        first, second = self.stops
        cargo = self.cargo
        if self.step == 0:
            prompt = f"The train has {cargo} packages. Rosie loads {self.initial_load} more. How many are aboard?"
            answer, change, structure, difficulty = cargo + self.initial_load, self.initial_load, "join_result", 2
            hint = "Add the new packages to the packages already on the train."
        elif self.step == 1:
            delivery = DELIVERIES[first]
            prompt = f"The train has {cargo} packages. Deliver {delivery} to the {first}. How many remain?"
            answer, change, structure, difficulty = cargo - delivery, delivery, "take_result", 2
            hint = "Subtract the packages delivered from the number on the train."
        elif self.step == 2:
            prompt = f"After the {first} delivery, {cargo} packages remain. Load 13 more. How many are aboard?"
            answer, change, structure, difficulty = cargo + 13, 13, "join_result", 2
            hint = "Add the new load to the remaining packages."
        elif self.step == 3:
            delivery = DELIVERIES[second]
            prompt = f"The train has {cargo} packages. Deliver {delivery} to the {second}. How many remain?"
            answer, change, structure, difficulty = cargo - delivery, delivery, "take_result", 2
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
            self.cargo += self.initial_load
            self.outcome = f"The train is loaded with {self.cargo} packages and heads to the {self.stops[0]}."
        elif self.step == 1:
            delivery = DELIVERIES[self.stops[0]]
            self.cargo -= delivery
            self.outcome = f"The {self.stops[0]} receives {delivery} packages. {self.cargo} remain on the train."
        elif self.step == 2:
            self.cargo += 13
            self.outcome = f"Rosie loads 13 more. The train carries {self.cargo} packages to the {self.stops[1]}."
        elif self.step == 3:
            delivery = DELIVERIES[self.stops[1]]
            self.cargo -= delivery
            self.outcome = f"The {self.stops[1]} receives {delivery} packages. {self.cargo} remain aboard."
        elif self.step == 4:
            self.cargo = 30
            self.outcome = "The festival load is ready: 30 packages are aboard the train."
        elif self.step == 5:
            self.cargo = 0
            self.outcome = "All 30 packages reach the festival. The empty train rolls back to the station!"
        else:
            raise ValueError("The station delivery is complete")
        self.step += 1
