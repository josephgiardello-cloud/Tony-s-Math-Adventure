"""Tony's Math Adventure: a story-driven K-8 math game for Tony's game universe.

Run with: py math_adventure.py   (or python math_adventure.py)
Requires: pygame.

This module holds the game content and rules (worlds, story, question
generation, session state) and has no display side effects, so it can be
imported and tested headlessly. The pygame front end lives in game_ui.py.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from collections.abc import Callable
from functools import lru_cache
import hashlib
import os
import random
import time
import uuid
from typing import TypedDict

from curriculum import CURRICULUM, answers_match, finalize, normalize_answer  # noqa: F401 (re-exported)
from curriculum.core import FixedQuestionData, QuestionData, Skill, multiplication_identity
from curriculum.place_value import question as place_value_question
from curriculum.arithmetic import PREREQUISITES, question as arithmetic_question, repeat_fact
from curriculum.grade_k import compare_groups_question, count_objects_question, decompose_question
from curriculum.grade_1 import equal_sign_question
from curriculum.grade_2 import array_question, array_question_for_dimensions, compare_three_question, one_step_question, two_step_question
from curriculum.grade_3 import divide_pearls_question
from diagnostics import ARRAY_LESSON, ARRAY_SIGNAL, ARRAY_SKILL, DIAGNOSTIC_EXPOSURE_LIMIT
from learning import CATALOG, JSONValue, MISCONCEPTION_HINTS, LearnerProfile, Selection, SkillProgress, SkillSpec, skill_key, structure_for
from manipulatives import ArithmeticSpec, BaseTenBoard, BaseTenSpec, FractionStripSpec
from lessons import arithmetic_strategy
from expeditions import LOCATION_BY_KEY, Location
from station_mission import StationMission, validate_checkpoint

# ---------------------------------------------------------------------------
# Shared-universe contract. Keep these identifiers stable when a launcher or
# shared profile service is introduced.
# ---------------------------------------------------------------------------
UNIVERSE_ID = "tony-adventure-universe"
GAME_ID = "math-adventure"
GAME_TITLE = "Tony's Math Adventure"
GAME_VERSION = "0.5.0"
PLAYER_NAME = "Tony"

QUESTIONS_PER_CHAPTER = 6
QUESTIONS_PER_EXPEDITION = 10
MAX_TRIES = 2
STARS_FIRST_TRY = 3
STARS_SECOND_TRY = 1
CHOICE_COUNT = 4

ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

GRADE_NAMES = (
    "Kindergarten", "Grade 1", "Grade 2", "Grade 3", "Grade 4",
    "Grade 5", "Grade 6", "Grade 7", "Grade 8",
)
GRADE_BADGES = ("K", "1", "2", "3", "4", "5", "6", "7", "8")


class WorldSpec(TypedDict):
    id: str
    grade: int
    name: str
    tagline: str
    accent: tuple[int, int, int]
    companion: str
    species: str
    intro: str
    beats: tuple[str, ...]
    finale: str
    cheers: tuple[str, ...]
    encourages: tuple[str, ...]
    background: str
    character: str


def _world(world_id: str, grade: int, name: str, tagline: str, accent: tuple[int, int, int],
           companion: str, species: str, intro: str, beats: tuple[str, ...], finale: str,
           cheers: tuple[str, ...], encourages: tuple[str, ...]) -> WorldSpec:
    return {
        "id": world_id,
        "grade": grade,
        "name": name,
        "tagline": tagline,
        "accent": accent,
        "companion": companion,
        "species": species,
        "intro": intro,
        "beats": beats,
        "finale": finale,
        "cheers": cheers,
        "encourages": encourages,
        "background": os.path.join(ASSET_DIR, "backgrounds", f"{world_id}.jpg"),
        "character": os.path.join(ASSET_DIR, "characters", f"{world_id}.png"),
    }


WORLDS = (
    _world(
        "dino-valley", 0, "Dino Valley", "Count with dinosaurs!", (88, 196, 120),
        "Dot", "baby triceratops",
        "Hi Tony! I'm Dot! A big storm scattered my family's eggs all over Dino Valley. Can you help me count them and bring them home?",
        (
            "Yay! We found the first nest by the waterfall!",
            "Look! Big footprints! Mama Long-Neck is showing us the way!",
            "The river stones make a bridge. Hop, hop, hop!",
            "The baby pterodactyls are cheering for us!",
            "I can see my home nest past the giant ferns!",
            "Every egg is safe in the nest. CRACK! A new baby dino says hi!",
        ),
        "You saved every egg, Tony! Dino Valley is throwing a stomping dance party for you!",
        ("Roar-some!", "Dino-mite!", "Stomp, stomp, hooray!", "You counted it!"),
        ("Let's count together, slowly.", "Use your finger to point at each one!", "Almost! Try again, Tony!"),
    ),
    _world(
        "safari-sunrise", 1, "Safari Sunrise", "Add & take away on the savanna", (240, 168, 60),
        "Leo", "lion cub",
        "Rawr, Tony! I'm Leo! The great Sunrise Parade starts today, but the animal herds are all mixed up. Help me get everyone ready!",
        (
            "The zebras are lined up and ready to march!",
            "The giraffes can see the parade path from up high!",
            "The elephants splash water to start the drums!",
            "The flamingos are dancing in a pink row!",
            "The hippos made the watering hole sparkle!",
            "The sun rises and the Sunrise Parade begins! Everyone's here!",
        ),
        "The whole savanna is roaring your name, Tony! Best parade ever!",
        ("ROAR-tastic!", "Wild work!", "The herd cheers!", "Pawsome!"),
        ("Count on from the bigger number.", "Think about making a ten!", "Nice try! Give it another go!"),
    ),
    _world(
        "busy-town", 2, "Busy Town", "City math on the go", (240, 110, 130),
        "Rosie", "raccoon courier",
        "Tony, quick! I'm Rosie, the fastest courier in Busy Town. Today is the Big City Festival and every package has to be delivered on time!",
        (
            "Package one delivered to the bakery! It smells like cupcakes!",
            "We caught the sky tram across the river!",
            "The traffic lights turn green just for us!",
            "The fire station got their new hose. Whoosh!",
            "The museum's dinosaur bones arrived safely!",
            "The last package is the festival fireworks. KA-BOOM!",
        ),
        "Every package delivered! The mayor gave you a golden key to Busy Town!",
        ("Special delivery!", "Right on time!", "City superstar!", "Beep beep, correct!"),
        ("Line up the tens and the ones.", "Break the number into tens and ones.", "So close! Try again!"),
    ),
    _world(
        "pirate-cove", 3, "Pirate Cove", "Multiply your way to treasure", (60, 170, 220),
        "Captain Polly", "macaw pirate",
        "Ahoy, Tony! I be Captain Polly! The legendary Golden Seashell is hidden in Pirate Cove, and only math can crack the map's riddles. Set sail!",
        (
            "The map glows! The first clue points to Skull Rock!",
            "We sailed past the sleepy sea serpent. Shhh!",
            "Our crew found a bottle with a secret message!",
            "The parrot lookout spots Treasure Island! Land ho!",
            "We dug up a chest with a giant lock and number dials!",
            "CLICK! The chest opens. The Golden Seashell is ours!",
        ),
        "Arr! Ye found the Golden Seashell, Captain Tony! The whole crew sings your sea shanty!",
        ("Shiver me timbers!", "Treasure-tastic!", "Yo ho ho!", "A true pirate brain!"),
        ("Think of equal groups.", "Skip-count to help!", "Arr, nearly! Try again, matey!"),
    ),
    _world(
        "robot-workshop", 4, "Robot Workshop", "Build bots with big numbers", (255, 140, 50),
        "Bolt", "helper robot",
        "Beep boop! Hello Tony! I am Bolt! The Robot Workshop's power core went offline. If we solve the circuit puzzles, we can power the whole factory back up!",
        (
            "Power at 17%! The conveyor belts are moving!",
            "The robot arms woke up and gave us a wave!",
            "The gear tower is spinning again! Whirrr!",
            "My robot friends are rebooting. Hello, friends!",
            "Power at 99%! One more circuit!",
            "POWER CORE ONLINE! The whole workshop lights up!",
        ),
        "System message: Tony is an official Master Engineer! Robots everywhere are doing the robot dance!",
        ("Computation complete!", "Beep boop, correct!", "Circuit connected!", "Gears turning!"),
        ("Break it into smaller steps.", "Check your place values.", "Recalculating... try again!"),
    ),
    _world(
        "dragon-castle", 5, "Dragon Castle", "Fractions, decimals & magic", (170, 110, 235),
        "Ember", "baby dragon",
        "Tony! I'm Ember! A sneaky spell put my castle's magic stars to sleep. Each math potion we brew wakes one up. Will you help me?",
        (
            "The first magic star twinkles awake above the tower!",
            "The drawbridge creaks down. We're in!",
            "The talking portraits are cheering us on!",
            "The potion lab bubbles with purple sparkles!",
            "The sleepy knight woke up and saluted us!",
            "All the stars shine! The castle glows with magic again!",
        ),
        "You broke the sleepy spell, Tony! You're now a Royal Math Wizard of Dragon Castle!",
        ("Magical!", "Spell-tacular!", "Fire-tastic!", "Wizard-level work!"),
        ("Find a common denominator.", "Remember the order of operations!", "The potion fizzled... try again!"),
    ),
    _world(
        "deep-sea-lab", 6, "Deep Sea Lab", "Ratios, percents & negatives", (40, 200, 200),
        "Dr. Inkwell", "octopus scientist",
        "Greetings, Tony! I'm Dr. Inkwell. Our submarine must dive to the Glowing Trench to study a mysterious light. The controls need precise math!",
        (
            "Ballast tanks filled. The sub is diving!",
            "A school of glowing fish guides our path!",
            "We mapped a brand-new coral reef!",
            "Sonar ping! A giant whale says hello!",
            "We reached the Glowing Trench. Lights on!",
            "Discovery! The light is a family of rainbow jellyfish!",
        ),
        "Data complete! Tony, your name goes on the discovery: the Tony Rainbow Jellyfish!",
        ("Excellent science!", "Data confirmed!", "Eight arms of applause!", "Sub-lime!"),
        ("Write it as a ratio first.", "Think about the number line.", "Hypothesis rejected. Try again!"),
    ),
    _world(
        "volcano-temple", 7, "Volcano Temple", "Proportions & equations", (240, 90, 60),
        "Juniper", "fox explorer",
        "Tony! It's Juniper. The ancient Volcano Temple has a sealed door, and the volcano is rumbling. Solve the temple's math glyphs before the lava rises!",
        (
            "The first glyph glows. The stone door shifts!",
            "We swung across the lava river on a vine!",
            "The rolling boulder trap is stopped!",
            "Secret tunnel found behind the waterfall of lava!",
            "The temple guardian statue bows to us!",
            "The Sun Crystal is ours, and the volcano calms down!",
        ),
        "You did it, Tony! The Sun Crystal is safe, and the temple names you Keeper of the Flame!",
        ("Legendary!", "Ancient wisdom!", "Temple master!", "Red-hot answer!"),
        ("Do the same thing to both sides.", "Set up a proportion.", "The glyph flickers... try again!"),
    ),
    _world(
        "star-voyage", 8, "Star Voyage", "Algebra across the galaxy", (110, 140, 255),
        "Captain Nova", "space explorer",
        "Mission control to Tony! I'm Captain Nova. Our starship needs a navigator to reach the lost planet Algebra Prime. Equations are our engines!",
        (
            "Engines on! We blasted past the Moon!",
            "We slingshotted around Jupiter's giant storm!",
            "Asteroid field cleared. Great piloting!",
            "Friendly aliens sent us a coordinate message!",
            "Hyperdrive charged! The stars stretch into lines!",
            "Touchdown on Algebra Prime! A whole new world!",
        ),
        "Mission accomplished, Navigator Tony! The galaxy will remember this voyage!",
        ("Out of this world!", "Stellar!", "Mission success!", "Galactic genius!"),
        ("Get the variable by itself.", "Rise over run!", "Course correction needed. Try again!"),
    ),
)

WORLD_BY_ID = {world["id"]: world for world in WORLDS}


@dataclass(frozen=True)
class MathQuestion:
    grade: int
    world_id: str
    skill: str
    prompt: str
    answer: str
    explanation: str
    hint: str = ""
    choices: tuple[str, ...] = ()
    visual: tuple[object, ...] = ()
    standard: str = ""
    difficulty: int = 1
    representation: str = "text"
    structure: str = ""
    misconceptions: tuple[tuple[str, str], ...] = ()
    interaction: BaseTenSpec | None = None
    fraction_interaction: FractionStripSpec | None = None
    arithmetic: ArithmeticSpec | None = None
    comparison: tuple[int, int] | None = None
    multiplicative_fact: tuple[int, int] | None = None
    balance_fact: tuple[int, int, int, int] | None = None
    part_whole: tuple[int, int] | None = None
    count_quantity: int | None = None
    two_step_fact: tuple[int, int, int] | None = None

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(repr((self.prompt, self.visual)).encode("utf-8")).hexdigest()

    @property
    def mathematical_key(self) -> str:
        if self.two_step_fact is not None:
            start, first, second = self.two_step_fact
            identity = ("two-step-v1", start, *sorted((first, second)))
            return hashlib.sha256(repr(identity).encode("utf-8")).hexdigest()
        if self.count_quantity is not None:
            identity = ("count-quantity-v1", self.count_quantity)
            return hashlib.sha256(repr(identity).encode("utf-8")).hexdigest()
        if self.part_whole is not None:
            identity = ("part-whole-v1", *sorted(self.part_whole))
            return hashlib.sha256(repr(identity).encode("utf-8")).hexdigest()
        if self.balance_fact is not None:
            a, b, c, d = self.balance_fact
            sides = (tuple(sorted((a, b))), tuple(sorted((c, d))))
            identity = ("balance-v1", *sorted(sides))
            return hashlib.sha256(repr(identity).encode("utf-8")).hexdigest()
        if self.comparison is not None:
            identity = ("comparison-v1", *sorted(self.comparison))
            return hashlib.sha256(repr(identity).encode("utf-8")).hexdigest()
        if self.multiplicative_fact is not None:
            return multiplication_identity(*self.multiplicative_fact)
        if self.arithmetic is None:
            return ""
        return _arithmetic_identity(self.arithmetic)

    def hint_for(self, answer: str) -> str:
        category = next((category for choice, category in self.misconceptions
                         if answers_match(choice, answer)), "")
        return MISCONCEPTION_HINTS.get(category, self.hint)


def _arithmetic_identity(problem: ArithmeticSpec) -> str:
    operands = ((problem.start, problem.change) if problem.missing_change else problem.fact_key[1:])
    identity = ("arithmetic-v1", problem.subtract, problem.missing_change, operands)
    return hashlib.sha256(repr(identity).encode("utf-8")).hexdigest()


@lru_cache(maxsize=1)
def _within_twenty_facts() -> dict[str, ArithmeticSpec]:
    facts: dict[str, ArithmeticSpec] = {}
    for start in range(21):
        for change in range(21):
            for subtract in (False, True):
                if (subtract and change > start) or (not subtract and start + change > 20):
                    continue
                for missing in (False, True):
                    problem = ArithmeticSpec(start, change, subtract, missing)
                    facts[_arithmetic_identity(problem)] = problem
    return facts


def _missed_fact(progress: SkillProgress, excluded: tuple[str, ...], missing_change: bool) -> ArithmeticSpec | None:
    seen: set[str] = set()
    facts = _within_twenty_facts()
    for evidence in reversed(progress.recent):
        key = evidence.mathematical_key
        if not key or key in seen:
            continue
        seen.add(key)
        if (key in excluded or evidence.difficulty != progress.level or evidence.assisted
                or not evidence.responses or evidence.responses[0].correct):
            continue
        problem = facts.get(key)
        if problem is not None and problem.missing_change == missing_change:
            return problem
    return None


# ---------------------------------------------------------------------------
# Questions come from the standards-aligned curriculum package (one module per
# grade, every skill tagged with its Common Core code).
# ---------------------------------------------------------------------------
GRADE_SKILLS = tuple(tuple(skill.name for skill in skills) for skills in CURRICULUM)
GRADE_STANDARDS = tuple({skill.name: skill.standard for skill in skills} for skills in CURRICULUM)


class IndependentPracticeError(ValueError):
    """A fresh assessment could not be generated without repeating instruction."""


@lru_cache(maxsize=1)
def _array_instruction_facts() -> frozenset[tuple[int, ...]] | None:
    from curriculum.assessments import binding_for
    from curriculum.course import load_course

    lesson = next(lesson for lesson in load_course() if lesson.id == ARRAY_LESSON)
    binding = binding_for(lesson)
    if binding is None or binding.family != "row_array":
        return None
    return frozenset(tuple(sorted(fact)) for fact in binding.excluded)


def world_for_grade(grade: int) -> WorldSpec:
    if not 0 <= grade < len(WORLDS):
        raise ValueError(f"grade must be between 0 and {len(WORLDS) - 1}")
    return WORLDS[grade]


def _build_question(grade: int, chosen: Skill, data: QuestionData | FixedQuestionData,
                    rng: random.Random, difficulty: int) -> MathQuestion:
    return MathQuestion(
        grade=grade, world_id=world_for_grade(grade)["id"], skill=chosen.name, prompt=data["prompt"], answer=data["answer"],
        explanation=data["explanation"], hint=data["hint"], choices=finalize(data, rng),
        visual=tuple(data["visual"]), standard=chosen.standard,
        difficulty=difficulty,
        representation=data.get("representation", str(data["visual"][0]) if data["visual"] else "text"),
        structure=data.get("structure", structure_for(data["prompt"])),
        misconceptions=tuple(data.get("misconceptions", {}).items()),
        interaction=data.get("interaction"),
        fraction_interaction=data.get("fraction_interaction"),
        arithmetic=data.get("arithmetic"),
        comparison=data.get("comparison"),
        multiplicative_fact=data.get("multiplicative_fact"),
        balance_fact=data.get("balance_fact"),
        part_whole=data.get("part_whole"),
        count_quantity=data.get("count_quantity"),
        two_step_fact=data.get("two_step_fact"),
    )


def generate_question(grade: int, rng: random.Random | None = None, skill: str | None = None, *,
                      difficulty: int | None = None, representation: str | None = None) -> MathQuestion:
    """Generate a themed multiple-choice question for a grade (0 = Kindergarten)."""
    world_for_grade(grade)
    rng = rng or random.Random()
    skills = CURRICULUM[grade]
    if skill is None:
        chosen = rng.choice(skills)
    else:
        matches = [s for s in skills if s.name == skill]
        if not matches:
            raise ValueError(f"unknown skill {skill!r} for grade {grade}")
        chosen = matches[0]
    spec = CATALOG[skill_key(grade, chosen.name)]
    if difficulty is not None and not 1 <= difficulty <= spec.max_difficulty:
        raise ValueError(f"unsupported difficulty for {chosen.name}")
    if representation is not None and representation not in spec.representations:
        raise ValueError(f"unsupported representation for {chosen.name}")
    if (grade, chosen.name) in PREREQUISITES:
        data = arithmetic_question(rng, grade, chosen.name, difficulty or 1,
                                   representation or spec.representations[0])
    elif grade == 0 and chosen.name == "Count Objects":
        data = count_objects_question(rng, difficulty or 1, representation or spec.representations[0])
    elif grade == 0 and chosen.name == "Compare Groups":
        data = compare_groups_question(rng, difficulty or 1, representation or spec.representations[0])
    elif grade == 0 and chosen.name == "Decompose Numbers":
        data = decompose_question(rng, difficulty or 1, representation or spec.representations[0])
    elif grade == 2 and chosen.name == "Compare Three-Digit":
        data = compare_three_question(rng, difficulty or 1, representation or spec.representations[0])
    elif grade == 1 and chosen.name == "True or False Equations":
        data = equal_sign_question(rng, difficulty or 1, representation or spec.representations[0])
    elif grade == 2 and chosen.name == "Arrays as Addition":
        data = array_question(rng, difficulty or 1, representation or spec.representations[0])
    elif grade == 2 and chosen.name == "One-Step Word Problems":
        data = one_step_question(rng, difficulty or 1, representation or spec.representations[0])
    elif grade == 2 and chosen.name == "Two-Step Word Problems":
        data = two_step_question(rng, difficulty or 1, representation or spec.representations[0])
    elif grade == 3 and chosen.name == "Divide Pearls":
        data = divide_pearls_question(rng, difficulty or 1, representation or spec.representations[0])
    elif spec.max_difficulty > 1 and difficulty is not None:
        data = place_value_question(rng, grade, difficulty, representation or "blocks")
    else:
        data = chosen.generate(rng)
    return _build_question(grade, chosen, data, rng, difficulty or 1)


# ---------------------------------------------------------------------------
# Each correct answer advances the current chapter or expedition by one beat.
# Two tries per question.
# ---------------------------------------------------------------------------
@dataclass
class MathSession:
    grade: int = 0
    seed: int | None = None
    learner: LearnerProfile = field(default_factory=LearnerProfile)
    wall_clock: Callable[[], float] = field(default=time.time, repr=False)
    timer: Callable[[], float] = field(default=time.monotonic, repr=False)
    location_id: str | None = None
    selector: Callable[[int, random.Random, float, list[str]], Selection] | None = field(default=None, repr=False)
    mission_route: str | None = None
    mission_load: int = 16
    rng: random.Random = field(init=False, repr=False)
    question: MathQuestion = field(init=False)
    mission_evidence_unavailable: bool = field(init=False, default=False)

    def __post_init__(self):
        if self.mission_route is not None:
            if self.grade != 2 or self.location_id is not None:
                raise ValueError("Station Delivery is a separate Grade 2 mission")
            StationMission(self.mission_route, initial_load=self.mission_load)
        elif self.mission_load != 16 or type(self.mission_load) is not int:
            raise ValueError("Starting loads apply only to Station Delivery")
        if self.location_id is not None:
            if self.location_id not in LOCATION_BY_KEY or LOCATION_BY_KEY[self.location_id].grade != self.grade:
                raise ValueError("unknown expedition or expedition grade mismatch")
        self.rng = random.Random(self.seed)
        self.set_grade(self.grade)

    def set_grade(self, grade: int) -> None:
        world_for_grade(grade)
        if grade != self.grade:
            self.location_id = None
            self.mission_route = None
            self.mission_load = 16
        self.grade = grade
        self.total_stars = 0
        self.correct = 0
        self.attempts = 0
        self.streak = 0
        self.best_streak = 0
        self.chapter = 1
        self.skill_stats: dict[str, list[int]] = {}
        self.recent_skills: list[str] = []
        self._start_chapter_state()
        self.next_question()

    def _start_chapter_state(self) -> None:
        self.story_progress = 0
        self.chapter_stars = 0
        self.chapter_first_try = 0
        self.mission = StationMission(self.mission_route, initial_load=self.mission_load) if self.mission_route is not None else None

    def station_checkpoint(self) -> dict[str, JSONValue]:
        if self.mission is None or self.chapter_complete:
            raise ValueError("No unfinished Station Delivery mission to save")
        result = "revealed" if self.revealed else "correct" if self.solved else "active"
        question_step = self.mission.step - (result == "correct")
        elapsed = self._elapsed
        if self._timing_since is not None:
            elapsed += max(0.0, self.timer() - self._timing_since)
        data: dict[str, JSONValue] = {
            "version": 2, "route": self.mission.route, "initial_load": self.mission.initial_load,
            "question_step": question_step,
            "result": result, "question_id": self.question_id, "wrong_choices": sorted(self.wrong_choices),
            "assisted": self.assisted, "answer_exposed": self.mission_answer_exposed,
            "chapter": self.chapter, "chapter_stars": self.chapter_stars,
            "chapter_first_try": self.chapter_first_try, "total_stars": self.total_stars,
            "attempts": self.attempts, "correct": self.correct, "streak": self.streak,
            "best_streak": self.best_streak, "last_stars": self.last_stars,
            "elapsed": elapsed, "response_seconds": self.response_seconds,
        }
        validate_checkpoint(data, self.mission.route)
        return data

    @classmethod
    def resume_station(cls, data: dict[str, JSONValue], learner: LearnerProfile) -> MathSession:
        route = data.get("route")
        if not isinstance(route, str):
            raise ValueError("Invalid Station Delivery route")
        validate_checkpoint(data, route)
        step, result = data["question_step"], data["result"]
        assert isinstance(step, int) and isinstance(result, str)
        initial_load = data.get("initial_load", 16)
        assert isinstance(initial_load, int)
        session = cls(grade=2, learner=LearnerProfile(), mission_route=route, mission_load=initial_load)
        session.learner = learner
        assert session.mission is not None
        for _ in range(step):
            session.mission.advance()
        question, difficulty = session.mission.question()
        skill = next(item for item in CURRICULUM[2] if item.name == "One-Step Word Problems")
        session.question = _build_question(2, skill, question, session.rng, difficulty)
        session._activate_question(CATALOG[skill_key(2, skill.name)], "Station Delivery mission",
                                   retention=False, diagnostic_phase="")
        if result == "correct":
            session.mission.advance()
        session.story_progress = session.mission.step
        for name in ("chapter", "chapter_stars", "chapter_first_try", "total_stars",
                     "attempts", "correct", "streak", "best_streak", "last_stars"):
            setattr(session, name, data[name])
        session.skill_stats = {skill.name: [session.correct, session.attempts]}
        question_id, wrong = data["question_id"], data["wrong_choices"]
        assisted, exposed = data["assisted"], data["answer_exposed"]
        elapsed, response_seconds = data["elapsed"], data["response_seconds"]
        assert (isinstance(question_id, str) and isinstance(wrong, list)
                and all(isinstance(item, str) for item in wrong)
                and isinstance(assisted, bool) and isinstance(exposed, bool)
                and isinstance(elapsed, (int, float)) and isinstance(response_seconds, (int, float)))
        session.question_id = question_id
        session.wrong_choices = set(wrong)
        session.tries_left = MAX_TRIES - len(wrong)
        session.assisted, session.mission_answer_exposed = assisted, exposed
        session.solved, session.revealed = result != "active", result == "revealed"
        session._elapsed, session.response_seconds = float(elapsed), float(response_seconds)
        session._timing_since = None if session.solved else session.timer()
        progress = learner.progress(skill_key(2, skill.name))
        if wrong and not any(item.question_id == question_id for item in progress.recent):
            session.mission_evidence_unavailable = True
            session.assisted = True
        return session

    @property
    def world(self) -> WorldSpec:
        base = WORLDS[self.grade]
        if self.mission is not None:
            return {**base, "intro": self.mission.intro,
                    "finale": "The festival train has delivered its load and returned to the station!"}
        location = self.location
        if location is None:
            return base
        return {**base, "intro": location.intro, "beats": location.beats, "finale": location.finale}

    @property
    def location(self) -> Location | None:
        return LOCATION_BY_KEY[self.location_id] if self.location_id is not None else None

    @property
    def title(self) -> str:
        if self.mission is not None:
            return "Station Delivery"
        return self.location.name if self.location is not None else self.world["name"]

    @property
    def accuracy(self) -> float:
        return 0.0 if not self.attempts else 100.0 * self.correct / self.attempts

    @property
    def chapter_length(self) -> int:
        return QUESTIONS_PER_EXPEDITION if self.location_id is not None else QUESTIONS_PER_CHAPTER

    @property
    def chapter_complete(self) -> bool:
        return self.story_progress >= self.chapter_length

    @property
    def chapter_rating(self) -> int:
        """1-3 trophy stars for the finished chapter."""
        best = self.chapter_length * STARS_FIRST_TRY
        if self.chapter_stars * 6 >= best * 5:
            return 3
        if self.chapter_stars >= best // 2:
            return 2
        return 1

    @property
    def story_line(self) -> str:
        if self.mission is not None:
            return self.mission.outcome or self.mission.intro
        if self.story_progress == 0:
            return self.world["intro"]
        return self.world["beats"][min(self.story_progress, self.chapter_length) - 1]

    def next_question(self) -> None:
        """Balance new skills, support and due reviews using persisted evidence."""
        now = self.wall_clock()
        if self.mission is not None:
            unrecorded_reveal = self.mission_evidence_unavailable and self.revealed
            data, difficulty = self.mission.question()
            skill = next(item for item in CURRICULUM[2] if item.name == "One-Step Word Problems")
            self.question = _build_question(2, skill, data, self.rng, difficulty)
            spec = CATALOG[skill_key(2, skill.name)]
            self._activate_question(spec, "Station Delivery mission",
                                    retention=False, diagnostic_phase="")
            progress = self.learner.progress(spec.key)
            if unrecorded_reveal or any((item.fingerprint == self.question.fingerprint
                    or (self.question.mathematical_key and item.mathematical_key == self.question.mathematical_key))
                   and len(item.responses) == MAX_TRIES and not any(response.correct for response in item.responses)
                   for item in (*progress.history, *progress.recent)):
                self.mission_answer_exposed = True
                self.use_hint()
            return
        choose = self.learner.select if self.selector is None else self.selector
        selection = choose(self.grade, self.rng, now, self.recent_skills)
        progress = self.learner.skills.get(ARRAY_SKILL)
        episode = progress.diagnostics[-1] if progress is not None and progress.diagnostics else None
        if (self.grade == 2 and self.location_id is None and episode is not None
                and episode.status in ("probe", "retest")):
            phase = episode.status
            after = episode.trigger_at if phase == "probe" else episode.instruction_at
            if now > after:
                reason = "Fresh array follow-up" if phase == "probe" else "Fresh check after guided array practice"
                self._new_question(Selection(CATALOG[ARRAY_SKILL], reason,
                                             excluded_mathematical_keys=selection.excluded_mathematical_keys),
                                   now, diagnostic_phase=phase)
                return
        self._new_question(selection, now)

    def start_independent_practice(self, excluded_numbers: tuple[int, ...]) -> None:
        """A fresh same-skill check after instruction, never a delayed-retention check."""
        q = self.question
        if q.interaction is None or self.chapter_complete:
            raise ValueError("independent lesson practice requires an active place-value question")
        excluded = (*excluded_numbers, BaseTenBoard(q.interaction).total)
        self._new_question(Selection(CATALOG[skill_key(q.grade, q.skill)], "After lesson"),
                           self.wall_clock(), excluded_numbers=excluded)

    def practise_skill(self, key: str, reason: str) -> None:
        if key not in CATALOG or CATALOG[key].grade > self.grade:
            raise ValueError("Recommended practice must use an available grade or foundation")
        self._new_question(Selection(CATALOG[key], reason), self.wall_clock())

    def start_arithmetic_practice(self, examples: tuple[ArithmeticSpec, ...],
                                  excluded_results: tuple[int, ...]) -> None:
        """Check the same strategy with an unseen fact and an unrevealed result."""
        q = self.question
        if q.arithmetic is None or arithmetic_strategy(q.arithmetic) is None or self.chapter_complete:
            raise ValueError("independent arithmetic practice requires an active strategy question")
        self._new_question(
            Selection(CATALOG[skill_key(q.grade, q.skill)], "After lesson"), self.wall_clock(),
            excluded_arithmetic=(*examples, q.arithmetic),
            excluded_results=(*excluded_results, q.arithmetic.result))

    def _new_question(self, selection: Selection, now: float, *,
                      excluded_numbers: tuple[int, ...] = (),
                      excluded_arithmetic: tuple[ArithmeticSpec, ...] = (),
                      excluded_results: tuple[int, ...] = (), diagnostic_phase: str = "") -> None:
        spec = selection.spec
        progress = self.learner.progress(spec.key)
        recent = progress.recent
        representation = None
        if selection.representation in spec.representations:
            representation = selection.representation
        elif spec.representations:
            previous = recent[-1].representation if recent else None
            alternatives = [r for r in spec.representations if r != previous]
            representation = self.rng.choice(alternatives or list(spec.representations))
        if (spec.grade in (1, 2) and spec.name == "Add and Subtract 20" and not diagnostic_phase
                and not (excluded_numbers or excluded_arithmetic or excluded_results)
                and not progress.is_retention(spec, now)):
            problem = _missed_fact(progress, selection.excluded_mathematical_keys,
                                   spec.grade == 2 and progress.level == 3)
            if problem is not None:
                assert representation is not None
                skill = next(item for item in CURRICULUM[spec.grade] if item.name == spec.name)
                data = repeat_fact(self.rng, spec.grade, progress.level, representation, problem)
                self.question = _build_question(spec.grade, skill, data, self.rng, progress.level)
                self._activate_question(spec, "Assisted repeat: missed fact",
                                        retention=False, diagnostic_phase="")
                self.use_hint()
                return
        candidates = [generate_question(spec.grade, self.rng, spec.name, difficulty=progress.level,
                                       representation=representation) for _ in range(16)]
        if diagnostic_phase:
            excluded = _array_instruction_facts()
            episode = progress.diagnostics[-1]

            def diagnostic_candidate(candidate: MathQuestion) -> bool:
                return (excluded is not None and candidate.multiplicative_fact is not None
                        and tuple(sorted(candidate.multiplicative_fact)) not in excluded
                        and candidate.structure == "total"
                        and any(category == ARRAY_SIGNAL for _, category in candidate.misconceptions)
                        and candidate.mathematical_key not in (episode.trigger_key, episode.probe_key)
                        and candidate.mathematical_key not in episode.issued_keys
                        and candidate.mathematical_key not in selection.excluded_mathematical_keys
                        and len(episode.issued_keys) < DIAGNOSTIC_EXPOSURE_LIMIT
                        and not progress.has_seen(candidate.fingerprint, candidate.mathematical_key))

            fresh_candidates = [q for q in candidates if diagnostic_candidate(q)]
            if not fresh_candidates and excluded is not None and len(episode.issued_keys) < DIAGNOSTIC_EXPOSURE_LIMIT:
                row_range = range(1, 4) if progress.level == 1 else range(2, 6)
                column_range = range(1, 5) if progress.level == 1 else range(2, 6)
                dimensions = [(rows, columns) for rows in row_range for columns in column_range]
                self.rng.shuffle(dimensions)
                skill = next(item for item in CURRICULUM[spec.grade] if item.name == spec.name)
                for rows, columns in dimensions:
                    data = array_question_for_dimensions(rows, columns, representation or spec.representations[0])
                    candidate = _build_question(spec.grade, skill, data, self.rng, progress.level)
                    if diagnostic_candidate(candidate):
                        fresh_candidates.append(candidate)
                        break
            if fresh_candidates:
                candidates = fresh_candidates
            else:
                diagnostic_phase = ""
                episode.active_key = ""
                selection = Selection(spec, "No fresh array follow-up found; continue ordinary practice")
        if excluded_numbers or excluded_arithmetic:
            facts = {problem.fact_key for problem in excluded_arithmetic}
            strategy = arithmetic_strategy(excluded_arithmetic[-1]) if excluded_arithmetic else None

            def fresh(candidate: MathQuestion) -> bool:
                if excluded_arithmetic:
                    problem = candidate.arithmetic
                    return (problem is not None and arithmetic_strategy(problem) == strategy
                            and problem.fact_key not in facts and problem.result not in excluded_results)
                return (candidate.interaction is not None
                        and BaseTenBoard(candidate.interaction).total not in excluded_numbers)

            candidates = [q for q in candidates if fresh(q)]
            for _ in range(128):
                if candidates:
                    break
                candidate = generate_question(spec.grade, self.rng, spec.name, difficulty=progress.level,
                                              representation=representation)
                if fresh(candidate):
                    candidates.append(candidate)
            if not candidates:
                raise IndependentPracticeError("could not generate a fresh independent lesson problem")
        last_structure = recent[-1].structure if recent else ""
        self.question = max(candidates, key=lambda q: (
            not progress.has_seen(q.fingerprint, q.mathematical_key), q.structure != last_structure))
        if diagnostic_phase:
            episode = progress.diagnostics[-1]
            episode.issued_keys.append(self.question.mathematical_key)
            episode.active_key = self.question.mathematical_key
        repeated = progress.has_seen(self.question.fingerprint, self.question.mathematical_key)
        retention = (not (excluded_numbers or excluded_arithmetic)
                     and not repeated and progress.is_retention(spec, now))
        reason = selection.reason
        if repeated and progress.is_retention(spec, now):
            reason = "Repeated practice; review again after a break"
        self._activate_question(spec, reason, retention=retention, diagnostic_phase=diagnostic_phase)

    def _activate_question(self, spec: SkillSpec, reason: str, *, retention: bool, diagnostic_phase: str) -> None:
        self.selection_reason = reason
        self.retention_question = retention
        self.recent_skills.append(spec.key)
        del self.recent_skills[:-3]
        self.question_id = uuid.uuid4().hex
        self.diagnostic_phase = diagnostic_phase
        self.diagnostic_notice = ""
        self.assisted = False
        self.mission_answer_exposed = False
        self.mission_evidence_unavailable = False
        self.response_seconds = 0.0
        self._timing_since = self.timer()
        self._elapsed = 0.0
        self.tries_left = MAX_TRIES
        self.wrong_choices: set[str] = set()
        self.solved = False
        self.revealed = False
        self.last_stars = 0

    def pause_timing(self) -> None:
        if self._timing_since is not None:
            self._elapsed += max(0.0, self.timer() - self._timing_since)
            self._timing_since = None

    def resume_timing(self) -> None:
        if self._timing_since is None and not self.solved:
            self._timing_since = self.timer()

    def use_hint(self, *, kind: str = "support_used") -> None:
        if not self.solved:
            question = self.question
            self.learner.record_activity(skill_key(question.grade, question.skill), self.question_id,
                                         timestamp=self.wall_clock(), kind=kind,
                                         representation=question.representation,
                                         mathematical_key=question.mathematical_key)
            self.assisted = True

    def record_feedback(self) -> None:
        question = self.question
        self.learner.record_activity(skill_key(question.grade, question.skill), self.question_id,
                                     timestamp=self.wall_clock(), kind="feedback_shown",
                                     representation=question.representation,
                                     mathematical_key=question.mathematical_key)

    def _record_response(self, answer: str, correct: bool) -> None:
        elapsed = self._elapsed
        if self._timing_since is not None:
            elapsed += max(0.0, self.timer() - self._timing_since)
        seconds = max(0.0, elapsed - self.response_seconds)
        self.response_seconds = elapsed
        if self.mission_evidence_unavailable:
            if self.solved:
                self.pause_timing()
            return
        q = self.question
        self.diagnostic_notice = ""
        progress = self.learner.progress(skill_key(q.grade, q.skill))
        before = progress.diagnostics[-1].status if progress.diagnostics else ""
        first = not any(item.question_id == self.question_id for item in progress.recent)
        category = next((category for choice, category in q.misconceptions
                         if answers_match(choice, answer)), "") if not correct else ""
        self.learner.record(
            skill_key(q.grade, q.skill), self.question_id, timestamp=self.wall_clock(), prompt=q.prompt,
            solution=q.answer, explanation=q.explanation, difficulty=q.difficulty,
            representation=q.representation, structure=q.structure,
            fingerprint=q.fingerprint,
            mathematical_key=q.mathematical_key,
            assisted=self.assisted, retention=self.retention_question, answer=answer, correct=correct,
            seconds=seconds, finished=self.solved, misconception=category,
            diagnostic_phase=self.diagnostic_phase if first else "",
        )
        after = progress.diagnostics[-1].status if progress.diagnostics else ""
        if after != before:
            self.diagnostic_notice = {
                "probe": "A fresh array follow-up will help check the idea.",
                "instruction": "This pattern needs another look. Recommended: practice equal rows in the Academy.",
                "not_supported": "The follow-up did not repeat the same pattern.",
                "inconclusive": "The follow-up was assisted, so it cannot confirm the result.",
                "retest_correct": "The fresh check after guided practice was correct.",
                "retest_incorrect": "The fresh check needs more practice; one result does not diagnose the cause.",
            }.get(after, "")
        if self.solved:
            self.pause_timing()

    def submit(self, answer: str) -> str:
        """Returns 'correct', 'retry', 'reveal', or 'ignored'."""
        if self.solved or self.chapter_complete or answer in self.wrong_choices:
            return "ignored"
        self.attempts += 1
        stats = self.skill_stats.setdefault(self.question.skill, [0, 0])
        stats[1] += 1
        if answers_match(answer, self.question.answer):
            first_try = self.tries_left == MAX_TRIES and not self.mission_answer_exposed
            self.last_stars = STARS_FIRST_TRY if first_try else STARS_SECOND_TRY
            self.chapter_first_try += int(first_try)
            self.total_stars += self.last_stars
            self.chapter_stars += self.last_stars
            self.correct += 1
            stats[0] += 1
            self.streak += 1
            self.best_streak = max(self.best_streak, self.streak)
            if self.mission is not None:
                self.mission.advance()
            self.story_progress += 1
            self.solved = True
            self._record_response(answer, True)
            return "correct"
        self.wrong_choices.add(answer)
        self.streak = 0
        self.tries_left -= 1
        if self.tries_left <= 0:
            self.solved = True
            self.revealed = True
            self._record_response(answer, False)
            return "reveal"
        self._record_response(answer, False)
        return "retry"

    def start_next_chapter(self) -> None:
        self.chapter += 1
        self._start_chapter_state()
        self.next_question()


def main() -> None:
    from game_ui import run
    run()


if __name__ == "__main__":
    main()
