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
import hashlib
import os
import random
import time
import uuid
from typing import TypedDict

from curriculum import CURRICULUM, answers_match, finalize, normalize_answer  # noqa: F401 (re-exported)
from curriculum.place_value import question as place_value_question
from curriculum.arithmetic import PREREQUISITES, question as arithmetic_question
from curriculum.grade_k import compare_groups_question, decompose_question
from curriculum.grade_1 import equal_sign_question
from curriculum.grade_2 import array_question, compare_three_question, one_step_question
from curriculum.grade_3 import divide_pearls_question
from learning import CATALOG, MISCONCEPTION_HINTS, LearnerProfile, Selection, skill_key, structure_for
from manipulatives import ArithmeticSpec, BaseTenBoard, BaseTenSpec, FractionStripSpec
from lessons import arithmetic_strategy
from expeditions import LOCATION_BY_KEY, Location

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

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(repr((self.prompt, self.visual)).encode("utf-8")).hexdigest()

    @property
    def mathematical_key(self) -> str:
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
            identity = ("multiplication-v1", *sorted(self.multiplicative_fact))
            return hashlib.sha256(repr(identity).encode("utf-8")).hexdigest()
        if self.arithmetic is None:
            return ""
        problem = self.arithmetic
        operands = ((problem.start, problem.change) if problem.missing_change
                    else problem.fact_key[1:])
        identity = ("arithmetic-v1", problem.subtract, problem.missing_change, operands)
        return hashlib.sha256(repr(identity).encode("utf-8")).hexdigest()

    def hint_for(self, answer: str) -> str:
        category = next((category for choice, category in self.misconceptions
                         if answers_match(choice, answer)), "")
        return MISCONCEPTION_HINTS.get(category, self.hint)


# ---------------------------------------------------------------------------
# Questions come from the standards-aligned curriculum package (one module per
# grade, every skill tagged with its Common Core code).
# ---------------------------------------------------------------------------
GRADE_SKILLS = tuple(tuple(skill.name for skill in skills) for skills in CURRICULUM)
GRADE_STANDARDS = tuple({skill.name: skill.standard for skill in skills} for skills in CURRICULUM)


class IndependentPracticeError(ValueError):
    """A fresh assessment could not be generated without repeating instruction."""


def world_for_grade(grade: int) -> WorldSpec:
    if not 0 <= grade < len(WORLDS):
        raise ValueError(f"grade must be between 0 and {len(WORLDS) - 1}")
    return WORLDS[grade]


def generate_question(grade: int, rng: random.Random | None = None, skill: str | None = None, *,
                      difficulty: int | None = None, representation: str | None = None) -> MathQuestion:
    """Generate a themed multiple-choice question for a grade (0 = Kindergarten)."""
    world = world_for_grade(grade)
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
    elif grade == 3 and chosen.name == "Divide Pearls":
        data = divide_pearls_question(rng, difficulty or 1, representation or spec.representations[0])
    elif spec.max_difficulty > 1 and difficulty is not None:
        data = place_value_question(rng, grade, difficulty, representation or "blocks")
    else:
        data = chosen.generate(rng)
    return MathQuestion(
        grade=grade, world_id=world["id"], skill=chosen.name, prompt=data["prompt"], answer=data["answer"],
        explanation=data["explanation"], hint=data["hint"], choices=finalize(data, rng),
        visual=tuple(data["visual"]), standard=chosen.standard,
        difficulty=difficulty or 1,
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
    )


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
    rng: random.Random = field(init=False, repr=False)
    question: MathQuestion = field(init=False)

    def __post_init__(self):
        if self.location_id is not None:
            if self.location_id not in LOCATION_BY_KEY or LOCATION_BY_KEY[self.location_id].grade != self.grade:
                raise ValueError("unknown expedition or expedition grade mismatch")
        self.rng = random.Random(self.seed)
        self.set_grade(self.grade)

    def set_grade(self, grade: int) -> None:
        world_for_grade(grade)
        if grade != self.grade:
            self.location_id = None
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

    @property
    def world(self) -> WorldSpec:
        base = WORLDS[self.grade]
        location = self.location
        if location is None:
            return base
        return {**base, "intro": location.intro, "beats": location.beats, "finale": location.finale}

    @property
    def location(self) -> Location | None:
        return LOCATION_BY_KEY[self.location_id] if self.location_id is not None else None

    @property
    def title(self) -> str:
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
        if self.story_progress == 0:
            return self.world["intro"]
        return self.world["beats"][min(self.story_progress, self.chapter_length) - 1]

    def next_question(self) -> None:
        """Balance new skills, support and due reviews using persisted evidence."""
        now = self.wall_clock()
        choose = self.learner.select if self.selector is None else self.selector
        selection = choose(self.grade, self.rng, now, self.recent_skills)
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
                      excluded_results: tuple[int, ...] = ()) -> None:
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
        candidates = [generate_question(spec.grade, self.rng, spec.name, difficulty=progress.level,
                                       representation=representation) for _ in range(16)]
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
        repeated = progress.has_seen(self.question.fingerprint, self.question.mathematical_key)
        self.selection_reason = selection.reason
        self.retention_question = (not (excluded_numbers or excluded_arithmetic)
                                   and not repeated
                                   and progress.is_retention(spec, now))
        if repeated and progress.is_retention(spec, now):
            self.selection_reason = "Repeated practice; review again after a break"
        self.recent_skills.append(spec.key)
        del self.recent_skills[:-3]
        self.question_id = uuid.uuid4().hex
        self.assisted = False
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

    def use_hint(self) -> None:
        if not self.solved:
            self.assisted = True

    def _record_response(self, answer: str, correct: bool) -> None:
        elapsed = self._elapsed
        if self._timing_since is not None:
            elapsed += max(0.0, self.timer() - self._timing_since)
        seconds = max(0.0, elapsed - self.response_seconds)
        self.response_seconds = elapsed
        q = self.question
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
        )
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
            first_try = self.tries_left == MAX_TRIES
            self.last_stars = STARS_FIRST_TRY if first_try else STARS_SECOND_TRY
            self.chapter_first_try += int(first_try)
            self.total_stars += self.last_stars
            self.chapter_stars += self.last_stars
            self.correct += 1
            stats[0] += 1
            self.streak += 1
            self.best_streak = max(self.best_streak, self.streak)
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
