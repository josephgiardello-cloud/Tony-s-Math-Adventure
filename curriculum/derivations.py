"""Readable steps for certificates already checked against a reviewed assessment."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from .equation_engine import (
    EquationCertificate, EquivalenceCertificate,
)
from .expressions import format_expression as _expression
from .domain_models import DomainCertificate
from .units import UNITS
from .fraction_engine import (
    ComparisonExpression, EquivalenceExpression, FractionCertificate, RationalTerm,
)


@dataclass(frozen=True)
class SolutionStep:
    rule: str
    statement: str


def _term(value: RationalTerm) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _affine(coefficient: Fraction, constant: Fraction) -> str:
    if not coefficient:
        return str(constant)
    variable = "x" if coefficient == 1 else "-x" if coefficient == -1 else f"({coefficient}) * x"
    return variable if not constant else f"{variable} {'+' if constant > 0 else '-'} {abs(constant)}"


def _fraction_steps(certificate: FractionCertificate) -> tuple[SolutionStep, ...]:
    expression, steps = certificate.expression, certificate.steps
    if isinstance(expression, EquivalenceExpression):
        source, scaled = expression.source, steps[0].value
        factor = scaled.denominator // source.denominator
        return (SolutionStep(steps[0].rule,
                             f"Multiply numerator and denominator by {factor}: {_term(source)} = {_term(scaled)}."),)
    if isinstance(expression, ComparisonExpression):
        left, right = steps[0].value, steps[1].value
        return (
            SolutionStep(steps[0].rule, f"Use equal-sized units: {_term(expression.left)} = {_term(left)}."),
            SolutionStep(steps[1].rule, f"Use the same units: {_term(expression.right)} = {_term(right)}."),
            SolutionStep("compare_like_units",
                         f"The denominators match, so compare {left.numerator} and {right.numerator}: "
                         f"{_term(expression.left)} {certificate.answer} {_term(expression.right)}."),
        )
    if not isinstance(expression.left, RationalTerm) or not isinstance(expression.right, RationalTerm):
        raise ValueError("This fraction certificate has no supported readable derivation")
    left, right = expression.left, expression.right
    lines: list[SolutionStep] = []
    if expression.operation in ("add", "subtract"):
        first, second, result = (step.value for step in steps)
        symbol = "+" if expression.operation == "add" else "-"
        lines.extend((
            SolutionStep(steps[0].rule, f"Use equal-sized units: {_term(left)} = {_term(first)}."),
            SolutionStep(steps[1].rule, f"Use the same units: {_term(right)} = {_term(second)}."),
            SolutionStep(steps[2].rule,
                         f"Combine the numerators and keep the common denominator: "
                         f"{_term(first)} {symbol} {_term(second)} = {_term(result)}."),
        ))
    elif expression.operation == "multiply":
        result = steps[0].value
        lines.append(SolutionStep(
            steps[0].rule, f"Multiply the numerators and multiply the denominators: "
            f"({_term(left)}) * ({_term(right)}) = {_term(result)}."))
    elif expression.operation == "divide":
        reciprocal, result = (step.value for step in steps)
        lines.extend((
            SolutionStep(steps[0].rule,
                         f"The divisor {_term(right)} is nonzero. Its reciprocal is {_term(reciprocal)}."),
            SolutionStep(steps[1].rule,
                         f"Multiply by that reciprocal: ({_term(left)}) / ({_term(right)}) = "
                         f"({_term(left)}) * ({_term(reciprocal)}) = {_term(result)}."),
        ))
    else:
        raise ValueError("This fraction operation has no supported readable derivation")
    lines.append(SolutionStep(
        "simplify_fraction",
        f"Write the result in simplest form: {_term(result)} = {certificate.answer}."))
    return tuple(lines)


def _domain_steps(proof: DomainCertificate) -> tuple[SolutionStep, ...]:
    lines: list[SolutionStep] = []
    for step in proof.steps:
        v = step.values
        if step.rule == "root.bracket":
            value, degree, _ = proof.givens
            lower, lower_power, upper, upper_power = v
            statement = (f"Compare powers on the {'nonnegative' if degree == 2 else 'real'} number line: "
                         f"({lower})^{int(degree)} = {lower_power} and ({upper})^{int(degree)} = {upper_power}. "
                         f"The root of {value} is {'exactly ' + str(lower) if lower == upper else f'strictly between {lower} and {upper}'}.")
        elif step.rule == "root.round":
            value, degree, places = proof.givens
            statement = (f"The midpoint is {v[0]}; its {int(degree)}-th power is {v[1]}. "
                         f"Compare {value} with {v[1]}, not with the midpoint itself. "
                         f"To {int(places)} decimal places the nearest root estimate is {v[2]}; "
                         "midpoint ties round away from zero. An estimate is not generally the exact root.")
        elif step.rule == "root.evaluate":
            statement = f"The {'nonnegative square' if proof.givens[1] == 2 else 'real cube'} root is {v[0]} because ({v[0]})^{int(proof.givens[1])} = {v[1]}."
        elif step.rule == "power.real_solutions":
            statement = (f"All real solutions of x^{int(proof.givens[1])} = {proof.givens[0]}: "
                         + ", ".join(map(str, v)) + ". "
                         + ("Both signs square to the same positive value; the square-root symbol alone denotes the nonnegative root."
                            if len(v) == 2 else "There is exactly one real solution in this case."))
        elif step.rule == "inequality.subtract":
            a, b, c, relation = proof.givens
            sign = ("<", "<=", ">", ">=")[int(relation)]
            statement = f"Subtract ({b}) from both sides: ({a})*x {sign} ({c})-({b}) = {v[0]}."
        elif step.rule in ("inequality.divide_positive", "inequality.divide_negative_reverse"):
            a = proof.givens[0]
            sign = ("<", "<=", ">", ">=")[int(v[1])]
            reason = "reverse the inequality because the divisor is negative" if a < 0 else "keep the inequality direction because the divisor is positive"
            statement = f"Divide both sides by ({a}); {reason}: x {sign} {v[0]}."
        elif step.rule == "inequality.ray":
            statement = (f"Place an {'included (closed)' if v[2] else 'excluded (open)'} endpoint at {v[0]}; "
                         f"shade {'left toward smaller' if v[1] < 0 else 'right toward larger'} real values. "
                         "The arrow continues beyond the displayed window, not just through its tick marks.")
        elif step.rule == "units.factor":
            _, source, target = proof.givens
            statement = (f"Use the equivalence within {UNITS[int(source)].family.replace('_', ' ')}: "
                         f"1 {UNITS[int(source)].symbol} = {v[0]} {UNITS[int(target)].symbol}.")
        elif step.rule == "units.convert":
            amount, source, target = proof.givens
            statement = (f"Cancel {UNITS[int(source)].symbol}: ({amount}) * ({proof.results[0]}) "
                         f"= {v[0]} {UNITS[int(target)].symbol}.")
        elif step.rule == "ratio.reduce":
            statement = f"Divide both ordered counts by their greatest common divisor {v[0]}: {v[1]} to {v[2]}."
        elif step.rule == "ratio.total":
            statement = f"Add the two parts for the whole: {proof.givens[0]} + {proof.givens[1]} = {v[0]}."
        elif step.rule == "ratio.parts":
            statement = f"Compare each part to that whole, not to the other part: {v[0]} and {v[1]}."
        elif step.rule == "proportion.unit_rate":
            statement = f"Output per one input = ({proof.givens[1]}) / ({proof.givens[0]}) = {v[0]}; y = ({v[0]})*x."
        elif step.rule == "proportion.scale":
            statement = f"At input {v[0]}, multiply by the same unit rate: ({proof.results[0]}) * ({v[0]}) = {v[1]}."
        elif step.rule == "proportion.candidate":
            statement = f"Use the nonzero input {v[0]}: candidate k = ({v[1]}) / ({v[0]}) = {v[2]}."
        elif step.rule == "proportion.check":
            statement = f"For ({v[0]}, {v[1]}), k*x = {v[2]}; this {'matches' if v[3] else 'does not match'} y = {v[1]}."
        elif step.rule == "percent.rate":
            statement = f"Convert percent to a fraction per hundred: ({proof.givens[1]}) / 100 = {v[0]}."
        elif step.rule == "percent.multiplier":
            statement = f"The final amount is the base times 1 + ({proof.givens[1]})/100 = {v[0]}."
        elif step.rule == "percent.recover_base":
            divisor = proof.results[3] if proof.givens[2] == 1 else proof.givens[1]/100
            statement = f"Recover the base using the nonzero factor: ({proof.givens[0]}) / ({divisor}) = {v[0]}."
        elif step.rule == "percent.change":
            statement = f"The signed percentage amount is ({proof.results[0]}) * ({proof.givens[1]})/100 = {v[0]}."
        elif step.rule == "percent.final":
            statement = f"Add the signed change to the original base: {proof.results[0]} + ({proof.results[1]}) = {v[0]}."
        elif step.rule == "data.sort":
            statement = "Sort every observation, keeping repeats: " + ", ".join(map(str, v)) + "."
        elif step.rule == "data.mean":
            statement = f"The total is {v[0]} across {v[1]} observations. Mean = {v[0]} / {v[1]} = {v[2]}."
        elif step.rule == "data.median":
            statement = f"The middle value, or average of the two middle values, is {v[0]}."
        elif step.rule == "data.quartiles":
            statement = f"Exclude the overall median for odd-sized data. The lower-half median is {v[0]}; the upper-half median is {v[1]}. IQR = {v[1]-v[0]}."
        elif step.rule == "data.absolute_deviations":
            statement = "Distances from the mean are " + ", ".join(map(str, v)) + "."
        elif step.rule == "data.mad":
            statement = f"Average those absolute distances: MAD = {v[0]}."
        elif step.rule == "frequency.total":
            statement = "Add all category counts: " + " + ".join(map(str, proof.givens)) + f" = {v[0]}."
        elif step.rule == "frequency.normalize":
            statement = ("Divide each category count by the total, in the given category order: "
                         + ", ".join(map(str, v)) + ". These ratios sum to one. "
                         "For observed trials they are estimates, not guarantees about future outcomes.")
        elif step.rule == "event.classify_pair":
            relation = "=" if proof.givens[3] == 0 else ">="
            statement = f"Pair ({v[0]}, {v[1]}) has sum {v[0]+v[1]}; the condition sum {relation} {proof.givens[2]} is {'true' if v[2] else 'false'}."
        elif step.rule == "event.probability":
            statement = f"The draws are independent and uniform, so every ordered pair is equally likely. Count {v[0]} event pairs out of {v[1]}: P = {v[2]}."
        elif step.rule == "coordinate.affine":
            index = len(lines)
            a, b, tx, c, d, ty = proof.givens[:6]
            x, y = proof.givens[6+2*index:8+2*index]
            statement = (f"Vertex {'ABCDEFGH'[index]} at ({x}, {y}): "
                         f"x' = ({a})*({x}) + ({b})*({y}) + ({tx}) = {sum(v[:3])}; "
                         f"y' = ({c})*({x}) + ({d})*({y}) + ({ty}) = {sum(v[3:])}.")
        else:
            names = {
                "rectangle.area": "Base times height gives rectangle area",
                "triangle.area": "Half of base times perpendicular height gives triangle area",
                "rectangle.perimeter": "Add the lengths of all four rectangle sides",
                "prism.face_areas": "Multiply each pair of edges for the three face types",
                "prism.volume": "Multiply length, width and height for cubic units",
                "prism.surface_area": "Double the sum of the three face areas for square units",
                "prism.pack_cubes": "Divide prism volume by one packing cube's volume",
                "circle.circumference": "The coefficient of pi in circumference is 2*r",
                "circle.area": "The coefficient of pi in circle area is r squared",
                "cylinder.volume": "The coefficient of pi in cylinder volume is r squared times h",
                "cone.volume": "A cone has one third of the corresponding cylinder volume",
                "sphere.volume": "The coefficient of pi in sphere volume is four thirds of r cubed",
                "distance.differences": "Subtract endpoint coordinates for the signed perpendicular differences",
                "distance.squared": "Square the two perpendicular differences and add",
                "distance.nonnegative_root": "Take the nonnegative square root for a length",
            }
            calculation = ", ".join(map(str, v))
            if proof.kind == "plane":
                b, h = proof.givens
                calculation = {"rectangle.area": f"({b})*({h})",
                               "triangle.area": f"({b})*({h})/2",
                               "rectangle.perimeter": f"2*({b}+{h})"}[step.rule] + f" = {v[0]}"
            elif proof.kind == "prism":
                length, width, height, unit = proof.givens
                volume, _, _, face1, face2, face3 = proof.results
                calculations = {
                    "prism.face_areas": f"({length})*({width}) = {face1}; ({length})*({height}) = {face2}; ({width})*({height}) = {face3}",
                    "prism.volume": f"({length})*({width})*({height}) = {volume}",
                    "prism.surface_area": f"2*({face1}+{face2}+{face3}) = {proof.results[1]}",
                    "prism.pack_cubes": f"({volume})/({unit})^3 = {proof.results[2]}",
                }
                calculation = calculations[step.rule]
            elif proof.kind == "circle":
                radius, height = proof.givens
                expressions = {"circle.circumference": f"2*({radius})",
                               "circle.area": f"({radius})^2",
                               "cylinder.volume": f"({radius})^2*({height})",
                               "cone.volume": f"({radius})^2*({height})/3",
                               "sphere.volume": f"4*({radius})^3/3"}
                calculation = expressions[step.rule] + f" = {v[0]}"
            elif proof.kind == "distance":
                x1, y1, x2, y2 = proof.givens
                if step.rule == "distance.differences":
                    calculation = f"({x2})-({x1}) = {v[0]}; ({y2})-({y1}) = {v[1]}"
                elif step.rule == "distance.squared":
                    calculation = f"({x2-x1})^2+({y2-y1})^2 = {v[0]}"
                else:
                    calculation = f"sqrt({proof.results[2]}) = {v[0]}, since ({v[0]})^2 = {proof.results[2]} and {v[0]} >= 0"
            statement = names[step.rule] + ": " + calculation + "."
        lines.append(SolutionStep(step.rule, statement))
    if proof.kind == "data":
        lines.append(SolutionStep("data.range", f"Range = maximum - minimum = {proof.results[5]} - {proof.results[4]} = {proof.results[5]-proof.results[4]}."))
    return tuple(lines)


def render_certificate(certificate: FractionCertificate | EquationCertificate | EquivalenceCertificate | DomainCertificate
                       ) -> tuple[SolutionStep, ...]:
    """Format checked mathematical steps; this formatter is not a proof verifier."""
    if isinstance(certificate, DomainCertificate):
        return _domain_steps(certificate)
    if isinstance(certificate, FractionCertificate):
        return _fraction_steps(certificate)
    if isinstance(certificate, EquivalenceCertificate):
        left, right = certificate.left, certificate.right
        lines = [
            SolutionStep("normalize_left",
                         f"The left expression {_expression(certificate.expressions.left)} becomes "
                         f"{_affine(left.coefficient, left.constant)}."),
            SolutionStep("normalize_right",
                         f"The right expression {_expression(certificate.expressions.right)} becomes "
                         f"{_affine(right.coefficient, right.constant)}."),
        ]
        if certificate.answer:
            lines.append(SolutionStep(
                "compare_coefficients", "Both the x coefficients and constants match. "
                "The expressions are equal for every rational x."))
        elif certificate.counterexample is not None:
            value = certificate.counterexample
            lines.append(SolutionStep(
                "counterexample", f"At x = {value}, the left expression gives "
                f"{left.coefficient * value + left.constant} and the right gives "
                f"{right.coefficient * value + right.constant}. "
                "These are different, so the expressions are not equivalent."))
        return tuple(lines)
    equation = certificate.equation
    left, right = certificate.left, certificate.right
    lines = [
        SolutionStep("given_equation",
                     f"Start with {_expression(equation.left)} = {_expression(equation.right)}."),
        SolutionStep("normalize_equation",
                     f"Collect variable and constant terms: {_affine(left.coefficient, left.constant)} = "
                     f"{_affine(right.coefficient, right.constant)}."),
    ]
    coefficient, constant, right_coefficient = left.coefficient, left.constant, right.coefficient
    for step in certificate.transformations:
        if step.rule == "subtract_right_variable":
            instruction = f"Subtract ({right_coefficient}) * x from both sides"
        elif step.rule == "subtract_left_constant":
            instruction = f"Subtract ({constant}) from both sides"
        elif step.rule == "divide_nonzero_coefficient":
            instruction = f"Divide both sides by the nonzero coefficient ({coefficient})"
        else:
            raise ValueError("This equation rule has no supported readable derivation")
        state = step.equation
        lines.append(SolutionStep(
            step.rule, f"{instruction}: {_affine(state.left_coefficient, state.left_constant)} = "
            f"{_affine(state.right_coefficient, state.right_constant)}."))
        coefficient, constant, right_coefficient = state.left_coefficient, state.left_constant, state.right_coefficient
    answer = certificate.answer
    lines.append(SolutionStep(
        "substitute_solution", f"Check x = {answer} in the original equation: the left side gives "
        f"{left.coefficient * answer + left.constant} and the right side gives "
        f"{right.coefficient * answer + right.constant}."))
    return tuple(lines)
