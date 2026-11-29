"""Tony's Math Adventure — the math counterpart in the Tony's game universe.

Run with: python math_adventure.py
Requires: pygame (same dependency as Tony's Typing Tutor).

This first vertical slice is deliberately independent of Mario2k26.py. The
universe metadata and small public interfaces are designed for a later shared
launcher/profile/progression layer; this file does not modify typing progress.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import random
import pygame

# ---------------------------------------------------------------------------
# Shared-universe contract. Keep these identifiers stable when a launcher or
# shared profile service is introduced.
# ---------------------------------------------------------------------------
UNIVERSE_ID = "tony-adventure-universe"
GAME_ID = "math-adventure"
GAME_TITLE = "TONY'S MATH ADVENTURE"
GAME_VERSION = "0.1.0"
CANVAS_SIZE = (640, 360)
FPS = 60

# A familiar five-world structure, extended to nine grade levels. Grade bands
# are a presentation choice; skills remain individually tagged below.
WORLDS = (
    {"id": "number-woods", "name": "NUMBER WOODS", "grades": (0, 1), "accent": (105, 190, 115)},
    {"id": "addition-shore", "name": "ADDITION SHORE", "grades": (2, 3), "accent": (75, 175, 220)},
    {"id": "fraction-peaks", "name": "FRACTION PEAKS", "grades": (4, 5), "accent": (180, 145, 235)},
    {"id": "integer-caverns", "name": "INTEGER CAVERNS", "grades": (6, 7), "accent": (225, 145, 95)},
    {"id": "algebra-galaxy", "name": "ALGEBRA GALAXY", "grades": (8,), "accent": (100, 205, 205)},
)

PALETTE = {
    "ink": (29, 28, 51), "night": (22, 29, 57), "panel": (48, 54, 91),
    "cream": (250, 245, 225), "white": (255, 255, 255),
    "gold": (255, 211, 91), "mint": (115, 232, 190),
    "coral": (255, 125, 115), "muted": (178, 185, 211),
}


@dataclass(frozen=True)
class MathQuestion:
    """One answerable item; answers are normalized strings for exact checking."""
    prompt: str
    answer: str
    explanation: str
    skill: str
    grade: int
    world_id: str


def _fmt_fraction(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _question(prompt: str, answer: int | float | Fraction, explanation: str,
              skill: str, grade: int, world_id: str) -> MathQuestion:
    if isinstance(answer, Fraction):
        answer_text = _fmt_fraction(answer)
    elif isinstance(answer, float):
        answer_text = f"{answer:.2f}".rstrip("0").rstrip(".")
    else:
        answer_text = str(answer)
    return MathQuestion(prompt, answer_text, explanation, skill, grade, world_id)


def generate_question(grade: int, rng: random.Random | None = None) -> MathQuestion:
    """Generate a grade-banded question. Kindergarten is grade 0."""
    if not 0 <= grade <= 8:
        raise ValueError("grade must be between 0 (Kindergarten) and 8")
    rng = rng or random.Random()
    world = next(w for w in WORLDS if grade in w["grades"])
    world_id = str(world["id"])

    if grade == 0:
        a, b = rng.randint(0, 5), rng.randint(0, 5)
        if rng.random() < 0.5:
            return _question(f"You have {a} stars and find {b} more. How many stars?", a+b,
                             f"Count on from {a}: {a+b} stars.", "counting-addition", grade, world_id)
        a = rng.randint(1, 5)
        b = rng.randint(0, a)
        return _question(f"There are {a} apples. You eat {b}. How many are left?", a-b,
                         f"Take {b} away from {a}. That leaves {a-b}.", "counting-subtraction", grade, world_id)

    if grade == 1:
        a, b = rng.randint(0, 10), rng.randint(0, 10)
        if rng.random() < 0.5:
            return _question(f"What is {a} + {b}?", a+b, f"{a} plus {b} equals {a+b}.",
                             "addition-within-20", grade, world_id)
        a, b = max(a, b), min(a, b)
        return _question(f"What is {a} - {b}?", a-b, f"{a} take away {b} equals {a-b}.",
                         "subtraction-within-20", grade, world_id)

    if grade == 2:
        operation = rng.choice(("+", "-", "×"))
        if operation == "+":
            a, b = rng.randint(10, 99), rng.randint(10, 99)
            ans, explain = a+b, f"Add the tens and ones: {a} + {b} = {a+b}."
        elif operation == "-":
            a, b = sorted((rng.randint(10, 99), rng.randint(10, 99)), reverse=True)
            ans, explain = a-b, f"Subtract {b} from {a}: {a-b}."
        else:
            a, b = rng.randint(2, 5), rng.randint(2, 5)
            ans, explain = a*b, f"{a} groups of {b} make {a*b}."
        return _question(f"What is {a} {operation} {b}?", ans, explain, "place-value-and-operations", grade, world_id)

    if grade == 3:
        mode = rng.choice(("multiply", "divide", "fraction"))
        if mode == "multiply":
            a, b = rng.randint(2, 10), rng.randint(2, 10)
            return _question(f"What is {a} × {b}?", a*b, f"{a} groups of {b} equal {a*b}.",
                             "multiplication-facts", grade, world_id)
        if mode == "divide":
            b, ans = rng.randint(2, 10), rng.randint(2, 10)
            total = b*ans
            return _question(f"What is {total} ÷ {b}?", ans, f"{b} × {ans} = {total}, so {total} ÷ {b} = {ans}.",
                             "division-facts", grade, world_id)
        denominator = rng.choice((2, 3, 4, 5, 6, 8))
        numerator = rng.randint(1, denominator-1)
        return _question(f"What fraction of the whole is {numerator} out of {denominator} equal parts?",
                         Fraction(numerator, denominator),
                         f"{numerator} of {denominator} equal parts is {numerator}/{denominator}.",
                         "unit-fractions", grade, world_id)

    if grade == 4:
        mode = rng.choice(("multi", "division", "equivalent"))
        if mode == "multi":
            a, b = rng.randint(12, 45), rng.randint(2, 9)
            return _question(f"What is {a} × {b}?", a*b, f"{a} × {b} = {a*b}.",
                             "multi-digit-multiplication", grade, world_id)
        if mode == "division":
            divisor, quotient = rng.randint(2, 12), rng.randint(3, 15)
            dividend = divisor*quotient
            return _question(f"What is {dividend} ÷ {divisor}?", quotient,
                             f"{divisor} × {quotient} = {dividend}.", "division", grade, world_id)
        n = rng.randint(2, 6)
        return _question(f"Complete the equivalent fraction: {n}/{n*2} = 1 / ?", 2,
                         f"Divide numerator and denominator by {n}: {n}/{n*2} = 1/2.",
                         "equivalent-fractions", grade, world_id)

    if grade == 5:
        mode = rng.choice(("fraction-add", "decimal", "volume"))
        if mode == "fraction-add":
            denominator = rng.choice((2, 3, 4, 5, 6, 8, 10))
            a = rng.randint(1, denominator-1)
            b = rng.randint(1, denominator-a)
            total = Fraction(a, denominator) + Fraction(b, denominator)
            return _question(f"What is {a}/{denominator} + {b}/{denominator}?",
                             total, f"Keep the denominator: {a}+{b}={a+b}, so the sum is {_fmt_fraction(total)}.",
                             "fraction-addition", grade, world_id)
        if mode == "decimal":
            a, b = rng.randint(10, 90), rng.randint(10, 90)
            return _question(f"What is {a/100:.2f} + {b/100:.2f}?",
                             (a+b)/100, f"Add hundredths: {a}+{b}={a+b} hundredths.",
                             "decimal-addition", grade, world_id)
        length, width, height = (rng.randint(2, 8) for _ in range(3))
        return _question(f"A box is {length} × {width} × {height} units. What is its volume?",
                         length*width*height, f"Volume = length × width × height = {length*width*height} cubic units.",
                         "volume", grade, world_id)

    if grade == 6:
        mode = rng.choice(("ratio", "percent", "negative", "area"))
        if mode == "ratio":
            a, b, scale = rng.randint(1, 5), rng.randint(2, 6), rng.randint(2, 8)
            return _question(f"A mix uses {a}:{b}. If the first amount is {a*scale}, what is the second?",
                             b*scale, f"Multiply both parts by {scale}: {a*scale}:{b*scale}.",
                             "ratios", grade, world_id)
        if mode == "percent":
            base, percent = rng.choice((40, 60, 80, 100, 120, 200)), rng.choice((10, 20, 25, 50))
            answer = base*percent/100
            return _question(f"What is {percent}% of {base}?", answer,
                             f"{percent}% = {percent}/100; {base} × {percent}/100 = {answer:g}.",
                             "percent-of-a-number", grade, world_id)
        if mode == "negative":
            a, b = rng.randint(-12, 12), rng.randint(-12, 12)
            return _question(f"What is {a} + ({b})?", a+b, f"Move {b} units on the number line from {a}: {a+b}.",
                             "signed-number-addition", grade, world_id)
        length, width = rng.randint(3, 12), rng.randint(3, 12)
        return _question(f"A rectangle is {length} units by {width} units. What is its area?",
                         length*width, f"Area = {length} × {width} = {length*width} square units.",
                         "area", grade, world_id)

    if grade == 7:
        mode = rng.choice(("fraction", "proportion", "integer", "circle"))
        if mode == "fraction":
            a, b, c, d = rng.randint(1, 5), rng.randint(2, 8), rng.randint(1, 5), rng.randint(2, 8)
            value = Fraction(a, b) * Fraction(c, d)
            return _question(f"What is {a}/{b} × {c}/{d}?", value,
                             f"Multiply across: ({a}×{c})/({b}×{d}) = {_fmt_fraction(value)}.",
                             "fraction-multiplication", grade, world_id)
        if mode == "proportion":
            a, b, scale = rng.randint(2, 8), rng.randint(2, 9), rng.randint(2, 6)
            return _question(f"Solve the proportion: {a}/{b} = x/{b*scale}. What is x?",
                             a*scale, f"Multiply {a} by the same scale factor {scale}: x = {a*scale}.",
                             "proportions", grade, world_id)
        if mode == "integer":
            a, b = rng.randint(-9, 9), rng.randint(-9, 9)
            return _question(f"What is ({a}) × ({b})?", a*b,
                             "A negative times a negative is positive; different signs give a negative product.",
                             "integer-multiplication", grade, world_id)
        radius = rng.randint(2, 10)
        return _question(f"A circle has radius {radius}. What is its circumference in terms of π?",
                         f"{2*radius}pi", f"Circumference = 2πr = {2*radius}π.",
                         "circle-circumference", grade, world_id)

    # Grade 8: linear equations, exponents, slope, and Pythagorean theorem.
    mode = rng.choice(("equation", "exponent", "slope", "pythagorean"))
    if mode == "equation":
        x, a, b = rng.randint(-8, 12), rng.randint(2, 6), rng.randint(-12, 12)
        total = a*x+b
        return _question(f"Solve for x: {a}x + ({b}) = {total}", x,
                         f"Subtract {b}, then divide by {a}: x = {x}.",
                         "linear-equations", grade, world_id)
    if mode == "exponent":
        base, power = rng.randint(2, 5), rng.randint(2, 4)
        return _question(f"What is {base}^{power}?", base**power,
                         f"{base}^{power} means multiply {base} by itself {power} times.",
                         "exponents", grade, world_id)
    if mode == "slope":
        x1, y1, rise, run = rng.randint(-4, 4), rng.randint(-4, 4), rng.randint(-5, 5), rng.randint(1, 5)
        return _question(f"Find the slope from ({x1}, {y1}) to ({x1+run}, {y1+rise}).",
                         Fraction(rise, run), "Slope = change in y ÷ change in x.",
                         "slope", grade, world_id)
    a, b = rng.randint(3, 9), rng.randint(3, 9)
    return _question(f"A right triangle has legs {a} and {b}. What is the hypotenuse? (exact form)",
                     f"sqrt({a*a+b*b})", f"Use a² + b² = c²: c = √({a*a+b*b}).",
                     "pythagorean-theorem", grade, world_id)


def normalize_answer(value: str) -> str:
    """Normalize harmless formatting differences without accepting approximations."""
    value = value.strip().lower().replace(" ", "").replace("×", "*").replace("÷", "/")
    value = value.replace("π", "pi").replace("²", "^2")
    return value


def answers_match(user_answer: str, expected: str) -> bool:
    candidate, target = normalize_answer(user_answer), normalize_answer(expected)
    if candidate == target:
        return True
    # Fractions and ordinary numeric answers compare exactly, not by rounding.
    try:
        return Fraction(candidate) == Fraction(target)
    except (ValueError, ZeroDivisionError):
        return False


class MathSession:
    """Small state object that a future universe-level session manager can own."""
    def __init__(self, grade: int = 0, seed: int | None = None):
        self.grade = grade
        self.rng = random.Random(seed)
        self.score = 0
        self.streak = 0
        self.attempts = 0
        self.correct = 0
        self.question = generate_question(grade, self.rng)
        self.feedback = "Solve the problem, then press ENTER."
        self.feedback_color = PALETTE["muted"]
        self.solved = False

    @property
    def accuracy(self) -> float:
        return 100.0 * self.correct / self.attempts if self.attempts else 0.0

    def set_grade(self, grade: int) -> None:
        self.grade = max(0, min(8, grade))
        self.next_question()

    def next_question(self) -> None:
        self.question = generate_question(self.grade, self.rng)
        self.solved = False

    def submit(self, answer: str) -> bool:
        if self.solved:
            self.feedback = "Problem solved. Press N for the next challenge."
            self.feedback_color = PALETTE["gold"]
            return False
        if not answer.strip():
            self.feedback = "Type an answer first."
            self.feedback_color = PALETTE["gold"]
            return False
        self.attempts += 1
        correct = answers_match(answer, self.question.answer)
        if correct:
            self.solved = True
            self.correct += 1
            self.streak += 1
            self.score += 10 + min(self.streak, 10)
            self.feedback = f"CORRECT! {self.question.explanation}"
            self.feedback_color = PALETTE["mint"]
        else:
            self.streak = 0
            self.feedback = f"Not quite. Answer: {self.question.answer}. {self.question.explanation}"
            self.feedback_color = PALETTE["coral"]
        return correct


def _font(size: int, bold: bool = False) -> pygame.font.Font:
    return pygame.font.SysFont("consolas,dejavusansmono,monospace", size, bold=bold)


def _text(surface: pygame.Surface, value: str, size: int, color: tuple[int, int, int],
          center: tuple[int, int], bold: bool = False) -> None:
    image = _font(size, bold).render(value, True, color)
    surface.blit(image, image.get_rect(center=center))


def _wrap(value: str, limit: int = 66) -> list[str]:
    words, lines, current = value.split(), [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) > limit and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def draw_game(screen: pygame.Surface, session: MathSession, answer: str) -> None:
    screen.fill(PALETTE["night"])
    # Pixel-like stars and a layered horizon establish the shared universe look.
    for x, y in ((35, 42), (112, 82), (210, 35), (335, 75), (480, 40), (590, 96)):
        screen.fill(PALETTE["gold"], (x, y, 3, 3))
    pygame.draw.rect(screen, PALETTE["panel"], (0, 286, 640, 74))
    pygame.draw.rect(screen, PALETTE["ink"], (0, 305, 640, 55))
    world = next(w for w in WORLDS if session.grade in w["grades"])
    pygame.draw.rect(screen, world["accent"], (0, 282, 640, 5))

    _text(screen, GAME_TITLE, 22, PALETTE["cream"], (320, 25), True)
    grade_label = "KINDERGARTEN" if session.grade == 0 else f"GRADE {session.grade}"
    _text(screen, f"{grade_label}  •  {world['name']}", 12, PALETTE["gold"], (320, 52), True)
    _text(screen, f"SCORE {session.score}", 13, PALETTE["white"], (85, 82), True)
    _text(screen, f"STREAK {session.streak}", 13, PALETTE["mint"], (555, 82), True)

    pygame.draw.rect(screen, PALETTE["panel"], (42, 103, 556, 116), border_radius=8)
    pygame.draw.rect(screen, world["accent"], (42, 103, 556, 4))
    prompt_lines = _wrap(session.question.prompt, 57)
    start_y = 145 - (len(prompt_lines)-1)*12
    for index, line in enumerate(prompt_lines[:3]):
        _text(screen, line, 17 if len(line) < 48 else 15, PALETTE["cream"],
              (320, start_y + index*25), True)

    pygame.draw.rect(screen, PALETTE["cream"], (140, 235, 360, 38), border_radius=4)
    pygame.draw.rect(screen, PALETTE["gold"], (140, 235, 360, 3))
    shown = answer[-28:] if answer else "TYPE YOUR ANSWER"
    _text(screen, shown, 19, PALETTE["ink"] if answer else (115, 117, 140), (320, 255), True)

    feedback_lines = _wrap(session.feedback, 76)
    for index, line in enumerate(feedback_lines[:2]):
        _text(screen, line, 10, session.feedback_color, (320, 316 + index*14))
    _text(screen, "ENTER: CHECK   •   N: NEXT   •   ←/→: GRADE   •   ESC: QUIT",
          9, PALETTE["muted"], (320, 348))


def main() -> int:
    pygame.init()
    pygame.display.set_caption(GAME_TITLE)
    screen = pygame.display.set_mode(CANVAS_SIZE, pygame.RESIZABLE)
    canvas = pygame.Surface(CANVAS_SIZE)
    clock = pygame.time.Clock()
    session = MathSession()
    answer = ""
    running = True

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                    delta = -1 if event.key == pygame.K_LEFT else 1
                    session.set_grade((session.grade + delta) % 9)
                    answer = ""
                elif event.key == pygame.K_RETURN:
                    if session.submit(answer):
                        answer = ""
                    # Keep a wrong answer visible so a learner can edit it.
                elif event.key == pygame.K_n:
                    session.next_question()
                    answer = ""
                    session.feedback = "New problem. You can do this."
                    session.feedback_color = PALETTE["muted"]
                elif event.key == pygame.K_BACKSPACE:
                    answer = answer[:-1]
                elif event.unicode and event.unicode.isprintable() and len(answer) < 24:
                    if event.unicode.isalnum() or event.unicode in "-+./()^":
                        answer += event.unicode

        draw_game(canvas, session, answer)
        # Preserve the 16:9 canvas while allowing window resizing.
        scale = min(screen.get_width()/CANVAS_SIZE[0], screen.get_height()/CANVAS_SIZE[1])
        size = (max(1, int(CANVAS_SIZE[0]*scale)), max(1, int(CANVAS_SIZE[1]*scale)))
        scaled = pygame.transform.scale(canvas, size)
        screen.fill((8, 10, 25))
        screen.blit(scaled, ((screen.get_width()-size[0])//2, (screen.get_height()-size[1])//2))
        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
