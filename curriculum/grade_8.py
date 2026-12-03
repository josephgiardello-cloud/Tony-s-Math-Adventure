from .core import *
from .core import FixedQuestionData, QuestionData
import random
from fractions import Fraction
import math

import re

_core_q, _core_pick = q, pick

def _pretty_data(data):
    def pretty(value: str) -> str:
        value = re.sub(r"-(?=\d)", "−", str(value))
        return value.replace("+ −", "− ")
    for key in ("prompt", "answer", "explanation", "hint"):
        data[key] = pretty(data[key])
    for key in ("distractors", "fixed_choices"):
        if key in data:
            data[key] = [pretty(value) for value in data[key]]
    return data

def q(*args, **kwargs) -> QuestionData:
    return _pretty_data(_core_q(*args, **kwargs))

def pick(*args, **kwargs) -> FixedQuestionData:
    return _pretty_data(_core_pick(*args, **kwargs))

# Number system

def _irrational(rng: random.Random) -> FixedQuestionData:
    n=rng.choice((2,3,5,6,7,8,10)); ans="Irrational" if n not in (4,9) else "Rational"
    if ans=="Irrational": return pick(f"Is √{n} rational or irrational?","Irrational",["Rational","Whole","Integer"],f"√{n} cannot be written as a fraction of integers.","Test whether n is a perfect square.")
    return pick(f"Is √{n} rational or irrational?","Rational",["Irrational","Negative","Prime"],f"√{n} equals a whole number.","Test whether n is a perfect square.")

def _approx_sqrt(rng: random.Random) -> QuestionData:
    n=rng.choice((10,15,20,26,30,40)); lo=int(math.sqrt(n)); hi=lo+1
    return q(f"Between which whole numbers is √{n}?",f"{lo} and {hi}",f"{lo}²={lo*lo} and {hi}²={hi*hi}, while {n} is between.","Use nearby perfect squares.",[f"{lo-1} and {lo}",f"{hi} and {hi+1}",f"{hi+1} and {hi+2}"])

def _decimal_expansion(rng: random.Random) -> FixedQuestionData:
    if rng.randrange(2):
        num=rng.choice((1,2)); value=f"{num}/3"; answer="repeats"; decimal=f"0.{num*3}{num*3}{num*3}..."
    else:
        den=rng.choice((2,4,5,8)); num=rng.randint(1,den-1); fraction=Fraction(num,den)
        value=fmt_fraction(fraction); answer="terminates"; decimal=fmt_decimal(fraction)
    return pick(f"What kind of decimal is {value}?",answer,[x for x in ("terminates","repeats","integer","non-decimal") if x!=answer],f"{value} = {decimal}.","Divide numerator by denominator.")

def _repeating_fraction(rng: random.Random) -> QuestionData:
    first = rng.randint(0, 9); repeat = rng.choice([n for n in range(10) if n != first])
    numerator = 9*first + repeat
    answer = Fraction(numerator, 90)
    alternatives = [Fraction((numerator + delta) % 90, 90) for delta in (1, 2, 3)]
    return q(f"Write 0.{first}{repeat}{repeat}{repeat}... as a fraction. Only {repeat} repeats.",
             fmt_fraction(answer), f"Let x be the decimal. 100x − 10x = {10*first+repeat} − {first} = {numerator}; "
             f"x = {fmt_fraction(answer)}.", "Multiply to align the repeating parts, then subtract.",
             [fmt_fraction(value) for value in alternatives])

def _classify_root(rng: random.Random) -> QuestionData:
    rational = rng.choice((True, False))
    n = rng.randint(2, 9)**2 if rational else rng.choice([n for n in range(2, 100) if math.isqrt(n)**2 != n])
    answer = "Rational: a whole number" if rational else "Irrational: not a ratio of integers"
    choices = ("Rational: a whole number", "Irrational: not a ratio of integers",
               "Irrational: a whole number", "Rational: not a ratio of integers")
    data = q(f"Classify √{n}.", answer,
             f"√{n} = {math.isqrt(n)}, a whole number." if rational else f"{n} is not a perfect square; its square root is irrational.",
             "A square root of a whole number is rational only when that number is a perfect square.",
             [choice for choice in choices if choice != answer])
    data["representation"] = "text"
    data["structure"] = "rational" if rational else "irrational"
    return data


# Expressions and equations

def _integer_exponents(rng: random.Random) -> QuestionData:
    kind=rng.choice(("product","quotient","power","zero","negative"))
    if kind=="zero":
        n=rng.randint(2,7)
        return q(f"For x ≠ 0, simplify x{superscript(n)} ÷ x{superscript(n)}.","1",
                 "Equal powers divide to 1 when x is nonzero.","Any nonzero number divided by itself is 1.",["0","x","x²"])
    if kind=="negative":
        base=rng.choice((2,3)); n=rng.randint(2,4); answer=Fraction(1,base**n)
        return q(f"Evaluate {base}{superscript(-n)}.",fmt_fraction(answer),
                 f"A negative exponent gives the reciprocal: 1 ÷ {base}{superscript(n)} = {fmt_fraction(answer)}.",
                 "Move the power into the denominator.",
                 [fmt_fraction(Fraction(1,base**(n-1))),fmt_fraction(Fraction(1,base**(n+1))),str(base**n)])
    m,n=rng.randint(2,5),rng.randint(2,5)
    if kind=="product":
        exponent=m+n; prompt=f"Simplify x{superscript(m)} × x{superscript(n)}."; explanation=f"Add exponents: {m} + {n} = {exponent}."
    elif kind=="quotient":
        n=rng.randint(2,5); m=n+rng.randint(1,4); exponent=m-n
        prompt=f"For x ≠ 0, simplify x{superscript(m)} ÷ x{superscript(n)}."; explanation=f"Subtract exponents: {m} − {n} = {exponent}."
    else:
        exponent=m*n; prompt=f"Simplify (x{superscript(m)}){superscript(n)}."; explanation=f"Multiply exponents: {m} × {n} = {exponent}."
    power=lambda e: "x" if e==1 else f"x{superscript(e)}"
    return q(prompt,power(exponent),explanation,"Use the exponent rule for same bases.",[power(exponent+1),power(exponent+2),power(exponent+3)])

def _roots(rng: random.Random) -> QuestionData:
    kind=rng.choice(("square","cube")); n=rng.randint(2,9)
    if kind=="square": ans=n*n; text=f"√{ans}"; result=n
    else: ans=n*n*n; text=f"³√{ans}"; result=n
    return q(f"Find {text}.",result,f"{result}×{result}{'×'+str(result) if kind=='cube' else ''} = {ans}.","Use the inverse of squaring or cubing.",[result+1,result-1 if result>1 else 2,n*n,n*n*n if kind=='square' else n*n])

def _scientific(rng: random.Random) -> QuestionData:
    coef=rng.randint(2,9); exp=rng.randint(3,6); kind=rng.choice(("to_num","to_sci"))
    if kind=="to_num":
        ans=coef*10**exp
        return q(f"Write {coef} × 10{superscript(exp)} in standard form.",f"{ans:,}",f"Move the decimal {exp} places right: {ans:,}.","The exponent gives zeros.",[f"{coef*10**(exp-1):,}",f"{coef*10**(exp+1):,}",f"{coef+exp:,}",f"{coef:,}"])
    num=rng.randint(2000,9000)
    coefficient=fmt_decimal(Fraction(num,1000))
    ans=f"{coefficient} × 10³"
    return q(f"Write {num:,} in scientific notation.",ans,f"Place a decimal after the first digit: {ans}.","Use one digit before the decimal.",[f"{fmt_decimal(Fraction(num,100))} × 10⁴",f"{fmt_decimal(Fraction(num,10000))} × 10³",f"{num//100} × 10²",f"{num} × 10⁰"])

def _sci_operations(rng: random.Random) -> QuestionData:
    e1=rng.randint(3,7); e2=rng.randint(1,2)
    if rng.choice((True,False)):
        a,b=rng.randint(2,9),rng.randint(2,9); product=a*b
        coefficient=Fraction(product,10) if product>=10 else Fraction(product)
        exponent=e1+e2+(1 if product>=10 else 0)
        expression=f"({a} × 10{superscript(e1)}) × ({b} × 10{superscript(e2)})"
        working=f"Multiply {a} × {b}, add exponents, then normalize."
    else:
        b=rng.randint(2,4); coefficient=Fraction(rng.randint(1,9//b)); a=b*coefficient.numerator
        exponent=e1-e2
        expression=f"({a} × 10{superscript(e1)}) ÷ ({b} × 10{superscript(e2)})"
        working=f"Divide {a} ÷ {b} and subtract exponents: {e1} − {e2} = {exponent}."
    coefficient_text=fmt_decimal(coefficient)
    answer=f"{coefficient_text} × 10{superscript(exponent)}"
    bad=[f"{coefficient_text} × 10{superscript(exponent+1)}",
         f"{coefficient_text} × 10{superscript(exponent-1)}",
         f"{fmt_decimal(coefficient*10)} × 10{superscript(exponent-3)}"]
    return q(f"Express {expression} in scientific notation.",answer,f"{working} {answer}.",
             "Multiply: add exponents. Divide: subtract exponents.",bad)

def _linear_slope(rng: random.Random) -> QuestionData:
    m=rng.choice(tuple(range(-5,0))+tuple(range(1,6))); b=rng.randint(-8,8)
    equation=lambda slope, intercept: f"y = {term(slope)}{const(intercept)}" if slope else f"y = {fmt_signed(intercept)}"
    ans=equation(m,b)
    return q(f"Nova's course has slope {fmt_signed(m)} and y-intercept {fmt_signed(b)}. Equation?",ans,f"y = mx + b gives {ans}.","Put slope by x and intercept after it.",[equation(m+1,b),equation(m-1,b),equation(m+2,b),equation(m,b+1)])

def _slope_points(rng: random.Random) -> QuestionData:
    x1,y1=rng.randint(-5,5),rng.randint(-5,5); dx=rng.choice((1,2,3)); dy=rng.choice((-4,-2,-1,1,2,3,4)); x2=x1+dx; y2=y1+dy
    ans=Fraction(dy,dx); text=fmt_fraction(ans)
    return q(f"Plot course from ({x1},{y1}) to ({x2},{y2}). Slope?",text,f"Rise {fmt_signed(dy)} over run {dx}: {text}.","Rise ÷ run.",[fmt_fraction(Fraction(dx,dy)),fmt_fraction(-ans),str(dy+dx),fmt_fraction(ans+1)],("line",x1,y1,x2,y2))

def _similar_triangle_slopes(rng: random.Random) -> QuestionData:
    rise = rng.randint(1, 6); run = rng.randint(2, 7); scale = rng.randint(2, 5)
    slope = fmt_fraction(Fraction(rise, run))
    return q(f"Similar slope triangles on one line have rise/run {rise}/{run} and "
             f"{rise*scale}/{run*scale}. What is their shared slope?",
             slope, f"Both rise/run ratios simplify to {slope}; similar triangles scale rise and run equally.",
             "Divide rise by run; scaling both by the same factor preserves the ratio.",
             [fmt_fraction(Fraction(run, rise)), fmt_fraction(Fraction(rise+1, run)),
              fmt_fraction(Fraction(rise, run+1)), fmt_fraction(Fraction(rise+2, run))])

def _system_story(rng: random.Random) -> QuestionData:
    x = rng.randint(2, 9); y = rng.randint(2, 9); first = rng.randint(2, 5); second = first + rng.randint(1, 3)
    total = x+y; cost = first*x+second*y
    return q(f"Nova buys {total} maps: small cost {first} gems each, large cost {second}. Total {cost} gems. "
             "How many small and large, in that order?",
             f"({x}, {y})", f"{x} + {y} = {total}; {first}×{x} + {second}×{y} = {cost}.",
             "Use one equation for the count and one for the cost.",
             [f"({x+1}, {y-1})", f"({x-1}, {y+1})", f"({x+1}, {y})"])

def _system_intersection(rng: random.Random) -> QuestionData:
    x = rng.randint(1, 7); y = rng.randint(2, 9)
    b = y-x; c = y+x
    return q(f"Lines y = x{const(b)} and y = −x + {c} meet at ({x}, {y}). What does that point mean?",
             "It satisfies both equations", f"At x = {x}, both equations give y = {y}.",
             "An intersection lies on both graphs.",
             ["It satisfies only the first", "It satisfies only the second", "It satisfies neither equation"])

def _equation_solution(rng: random.Random) -> QuestionData | FixedQuestionData:
    kind=rng.choice(("one","none","infinite")); a=rng.randint(2,6)
    if kind=="one":
        x=rng.randint(-5,8); b=rng.randint(1,8); rhs=a*x+b
        return q(f"Solve {a}x + {b} = {fmt_signed(rhs)}.",fmt_signed(x),f"Subtract {b} and divide by {a}: x = {fmt_signed(x)}.","Undo addition, then multiplication.",[fmt_signed(x+1),fmt_signed(x-1),fmt_signed(x+2)])
    if kind=="none":
        return pick(f"How many solutions? {a}x + 3 = {a}x + 7", "None",["One", "Two", "Infinitely many"],"Subtracting the x terms gives 3 = 7, which is false.","Compare the constants after removing x terms.")
    return pick(f"How many solutions? {a}(x + 2) = {a}x + {2*a}","Infinitely many",["None", "One", "Two"],"Distributing makes both sides identical.","Expand the left side.")

def _system(rng: random.Random) -> QuestionData:
    x=rng.randint(-3,5); y=rng.randint(-3,5); a,b=rng.randint(1,4),rng.randint(1,4); c=a*x+b*y
    d,e=rng.choice([(u,v) for u in range(1,5) for v in range(1,5) if a*v != b*u]); f=d*x+e*y
    return q(f"Solve system {a}x + {b}y = {c}; {d}x + {e}y = {f}.",f"({x}, {y})",f"Substitute ({x}, {y}): both equations are true.","Test a pair in both equations.",[f"({x+1}, {y})",f"({x}, {y+1})",f"({x-1}, {y})",f"({x}, {y-1})"])

def _function(rng: random.Random) -> QuestionData:
    x=rng.randint(-4,5); m=rng.randint(2,7); b=rng.randint(-9,9); ans=m*x+b
    formula=f"f(x) = {m}x {'+' if b>=0 else '−'} {abs(b)}"
    return q(f"For {formula}, find f({x}).",ans,f"f({x}) = {m}({x}) {'+' if b>=0 else '−'} {abs(b)} = {ans}.","Substitute x, then use order of operations.",[m+x+b,m*x-b,ans+1,-ans if ans else 2])

def _compare_functions(rng: random.Random) -> FixedQuestionData:
    m1,m2=rng.sample(range(2,7),2)
    return pick("Which function has the greatest slope?",f"y = {max(m1,m2)}x + 2",[f"y = {min(m1,m2)}x + 9","y = x + 100","y = −3x + 4"],f"The coefficient of x is the slope.","Compare coefficients of x.")

def _compare_function_forms(rng: random.Random) -> QuestionData:
    table_rate, equation_rate = rng.sample(range(1, 8), 2)
    initial = rng.randint(1, 5); intercept = rng.randint(0, 5)
    return q(f"Function A: (0,{initial}), (2,{initial+2*table_rate}). Function B: y = {term(equation_rate)}{const(intercept)}. "
             "Which has the greater rate?",
             "A" if table_rate > equation_rate else "B",
             f"A's rate is ({initial+2*table_rate} − {initial})/2 = {table_rate}; B's is {equation_rate}.",
             "Find the table's change in y per x; compare it to B's coefficient.",
             ["B" if table_rate > equation_rate else "A", "Equal rates", "Not enough data"])

def _linear_context(rng: random.Random) -> QuestionData:
    rate = rng.randint(2, 8); initial = rng.randint(1, 9)
    return q(f"Nova starts with {initial} fuel cells and gains {rate} per hour. If x is hours, which equation gives y cells?",
             f"y = {rate}x + {initial}", f"The initial {initial} plus {rate} per hour gives y = {rate}x + {initial}.",
             "Add the starting amount to the rate times the hours.",
             [f"y = {initial}x + {rate}", f"y = {rate}x", f"y = {rate} + {initial}", f"y = {rate}x − {initial}"])

def _interpret_linear_context(rng: random.Random) -> QuestionData:
    rate = rng.randint(2, 8); initial = rng.randint(1, 9)
    return q(f"Nova's fuel cells follow y = {rate}x + {initial}, where x is hours. What do the numbers mean?",
             f"{initial} initially; {rate} cells gained per hour",
             f"At x = 0 there are {initial} cells; each hour adds {rate}.",
             "The intercept is the start; the slope is the hourly change.",
             [f"{rate} initially; {initial} cells gained per hour",
              f"{initial} initially; {rate} cells lost per hour", f"{rate} initially; no hourly change",
              f"0 initially; {rate} cells gained per hour"])

def _linear_nonlinear(rng: random.Random) -> FixedQuestionData:
    kind=rng.choice(("linear","nonlinear")); linear=f"y = {term(rng.randint(2,6))}{const(rng.randint(-5,5))}"; nonlinear=rng.choice(("y = x²","y = 1/x","y = √x"))
    if kind=="linear":
        return pick(f"Which equation is {kind}?",linear,["y = x²","y = 1/x","y = √x"],"Linear equations have constant rate and no variable powers or reciprocals.","Look for a power or reciprocal.")
    others=[linear]+[candidate for candidate in ("y = 2x − 1","y = 3x + 4","y = 4x + 1")
                     if candidate != linear][:2]
    return pick(f"Which equation is {kind}?",nonlinear,others,"Nonlinear equations have variable powers or reciprocals.","Look for a power or reciprocal.")

def _construct_function(rng: random.Random) -> QuestionData:
    x1=rng.randint(-3,2); y1=rng.randint(-8,8); dx=rng.choice((1,2)); dy=rng.choice((-4,-2,2,4)); x2=x1+dx; y2=y1+dy
    m=dy//dx; b=y1-m*x1
    equation=lambda slope, intercept: f"y = {term(slope)}{const(intercept)}" if slope else f"y = {fmt_signed(intercept)}"
    ans=equation(m,b)
    return q(f"A line through ({fmt_signed(x1)},{fmt_signed(y1)}) and ({fmt_signed(x2)},{fmt_signed(y2)}). Equation?",ans,f"Slope={fmt_signed(m)}, then b={fmt_signed(b)}.","Use slope, then y − mx = b.",[equation(m,b+1),equation(m,b-1),equation(m+1,b),equation(m-1,b)])

def _qual_graph(rng: random.Random) -> FixedQuestionData:
    cases=(("increasing",(1,2,3,4)),("decreasing",(4,3,2,1)),("constant",(2,2,2,2)),("down then up",(4,2,1,3)))
    answer,vals=rng.choice(cases)
    choices=[x for x in ("increasing","decreasing","constant","down then up","up then down") if x!=answer][:3]
    return pick(f"Nova's distance at minutes 1, 2, 3, 4 is {vals[0]}, {vals[1]}, {vals[2]}, {vals[3]}. Describe the trend.",answer,choices,f"Reading the values in order shows {answer}.","Read the values in time order.")

def _transform(rng: random.Random) -> QuestionData:
    kind=rng.choice(("translation","reflection","rotation","dilation")); x,y=rng.randint(-3,3),rng.randint(-3,3)
    if kind=="translation":
        dx,dy=rng.randint(1,3),rng.randint(-3,3); nx,ny=x+dx,y+dy
        action=f"translate by ({fmt_signed(dx)}, {fmt_signed(dy)})"; ex=f"Add ({fmt_signed(dx)}, {fmt_signed(dy)}) to the coordinates."
    elif kind=="reflection":
        nx,ny=-x,y; action="reflect across the y-axis"; ex="Reflection over the y-axis changes x to −x."
    elif kind=="rotation":
        nx,ny=-y,x; action="rotate 90° counterclockwise about the origin"; ex="A 90° counterclockwise rotation maps (x,y) to (−y,x)."
    else:
        k=rng.randint(2,3); nx,ny=k*x,k*y; action=f"dilate by factor {k} about the origin"; ex=f"Multiply both coordinates by {k}."
    point=lambda a,b: f"({fmt_signed(a)}, {fmt_signed(b)})"
    return q(f"{action.capitalize()} point {point(x,y)}. Result?",point(nx,ny),ex,"Track the coordinate rule.",[point(nx+1,ny),point(nx,ny+1),point(nx-1,ny)],("coord",(("P",x,y),),(),4))

def _triangle_transform(rng: random.Random, kind: str) -> QuestionData:
    x, y = rng.randint(-3, 1), rng.randint(-3, 1)
    points = ((x, y), (x+2, y), (x, y+2))
    structure = kind
    if kind == "translate":
        dx, dy = rng.choice((-2, -1, 1, 2)), rng.choice((-2, -1, 1, 2))
        transformed = tuple((a+dx, b+dy) for a, b in points)
        action = f"Translate by ({fmt_signed(dx)}, {fmt_signed(dy)})"
        rule = f"Add {fmt_signed(dx)} to x and {fmt_signed(dy)} to y."
    elif kind == "reflect":
        axis = rng.choice(("x", "y"))
        structure = axis
        transformed = tuple((a, -b) if axis == "x" else (-a, b) for a, b in points)
        action = f"Reflect across the {axis}-axis"
        rule = f"Change the sign of {'y' if axis == 'x' else 'x'} for each vertex."
    elif kind == "rotate":
        direction = rng.choice(("clockwise", "counterclockwise"))
        structure = direction
        transformed = tuple((b, -a) if direction == "clockwise" else (-b, a) for a, b in points)
        action = f"Rotate 90° {direction} about the origin"
        rule = ("Use (x, y) → (y, −x)." if direction == "clockwise" else "Use (x, y) → (−y, x).")
    else:
        scale = rng.choice((2, 3))
        transformed = tuple((scale*a, scale*b) for a, b in points)
        action = f"Dilate by {scale} about the origin"
        rule = f"Multiply both coordinates of each vertex by {scale}."
    def format_points(values: tuple[tuple[int, int], ...]) -> str:
        return "; ".join(f"({fmt_signed(a)},{fmt_signed(b)})" for a, b in values)
    alternatives = (tuple((a+1, b) for a, b in transformed),
                    tuple((a, b+1) for a, b in transformed),
                    tuple((a-1, b) for a, b in transformed))
    visual = ("coord", tuple((label, *point) for label, point in zip(("A", "B", "C"), points)),
              (points,), 4)
    vertices = " ".join(f"{label}({fmt_signed(a)},{fmt_signed(b)})"
                        for label, (a, b) in zip(("A", "B", "C"), points))
    data = q(f"{action} triangle {vertices}. Choose A′, B′, C′ in order.", format_points(transformed),
             rule, "Apply the same coordinate rule to every vertex.",
             [format_points(values) for values in alternatives], visual)
    data["representation"] = "coord"
    data["structure"] = structure
    return data

def _translate_triangle(rng: random.Random) -> QuestionData:
    return _triangle_transform(rng, "translate")

def _reflect_triangle(rng: random.Random) -> QuestionData:
    return _triangle_transform(rng, "reflect")

def _rotate_triangle(rng: random.Random) -> QuestionData:
    return _triangle_transform(rng, "rotate")

def _dilate_triangle(rng: random.Random) -> QuestionData:
    return _triangle_transform(rng, "dilate")

def _aa_similarity(rng: random.Random) -> QuestionData:
    angle = rng.randint(30, 70)
    third = 180-2*angle
    similar = rng.choice((True, False))
    other = angle if similar else rng.choice([n for n in range(25, 80) if n != angle and n != third])
    remaining = 180-angle-other
    answer = "Similar: two matching angles" if similar else "Not similar: angle sets differ"
    choices = ("Similar: two matching angles", "Not similar: angle sets differ",
               "Similar: one matching angle always suffices", "Not similar: side lengths must be equal")
    data = q(f"Triangle A has angles {angle}°, {angle}°, {third}°. Triangle B has "
             f"{angle}°, {other}°, {remaining}°. Are they similar?",
             answer, "Two matching angles give AA similarity." if similar else "Their angle sets differ, so they are not similar.",
             "Similar triangles have matching angle measures.", [choice for choice in choices if choice != answer])
    data["representation"] = "text"
    data["structure"] = "similar" if similar else "not_similar"
    return data

def _angles_parallel(rng: random.Random) -> QuestionData:
    kind=rng.choice(("triangle","exterior","transversal"))
    if kind=="triangle":
        a=rng.randint(30,80); b=rng.randint(20,150-a); answer=180-a-b
        prompt=f"A triangle has angles {a}° and {b}°. Find the third angle x."
        explanation=f"Angles sum to 180°: 180 − {a} − {b} = {answer}°."
        visual=("tri_angles",a,b)
    elif kind=="exterior":
        a=rng.randint(20,70); b=rng.randint(20,70); answer=a+b
        prompt=f"A triangle has remote angles {a}° and {b}°. Find the exterior angle at the third vertex."
        explanation=f"The exterior angle is {a}° + {b}° = {answer}°."
        visual=()
    else:
        known=rng.randint(30,150); answer=known
        prompt=f"The lines are parallel. Find x, corresponding to the {known}° angle."
        explanation=f"Corresponding angles are equal, so x = {known}°."
        visual=("angle_pair","transversal",known)
    bad=[f"{answer+10}°",f"{answer-10}°",f"{answer+20}°"]
    return q(prompt,f"{answer}°",explanation,"Use the angle relationship.",bad,visual)

def _pythag(rng: random.Random) -> QuestionData:
    triples=((3,4,5),(5,12,13),(8,15,17),(7,24,25),(6,8,10),(9,12,15))
    a,b,c=rng.choice(triples)
    if rng.choice((True,False)):
        answer=c; prompt=f"A right triangle has legs {a} and {b}. Hypotenuse?"
        explanation=f"{a}² + {b}² = {c}², so the hypotenuse is {c}."
        bad=[a+b,c-1,c+1,c*c]; visual=("right_triangle",a,b,"?")
    else:
        answer=b; prompt=f"A right triangle has hypotenuse {c} and leg {a}. Other leg?"
        explanation=f"{c}² − {a}² = {b}², so the other leg is {b}."
        bad=[c-a,c+a,b+1,b-1]; visual=("right_triangle",a,"?",c)
    return q(prompt,answer,explanation,"Use a²+b²=c².",bad,visual)

def _ladder_length(rng: random.Random) -> QuestionData:
    a, b, c = rng.choice(((3,4,5), (5,12,13), (8,15,17), (7,24,25), (9,12,15), (6,8,10)))
    return q(f"A ladder reaches {b} meters up a wall and its foot is {a} meters from the wall. Ladder length in meters?",
             c, f"The wall and ground form legs: √({a}² + {b}²) = {c} meters.",
             "The ladder is the hypotenuse of a right triangle.", [a+b, c-1, c+1, a*b])

def _space_diagonal(rng: random.Random) -> QuestionData:
    a, b, height, base, diagonal = rng.choice(((3,4,12,5,13), (9,12,8,15,17)))
    factor = rng.randint(1, 5)
    a, b, height, base, diagonal = (value*factor for value in (a, b, height, base, diagonal))
    return q(f"A rectangular cargo box is {a} by {b} by {height} meters. How long is its space diagonal in meters?",
             diagonal, f"The base diagonal is {base}; √({base}² + {height}²) = {diagonal}.",
             "Find the base diagonal, then use it with the height.",
             [base, height, a+b+height, diagonal+1])

def _distance(rng: random.Random) -> QuestionData:
    x1,y1=rng.randint(-5,0),rng.randint(-5,0); x2,y2=rng.randint(1,5),rng.randint(1,5)
    dx,dy=x2-x1,y2-y1; root=dx*dx+dy*dy; square=math.isqrt(root)
    text=str(square) if square*square==root else f"√{root}"
    ex=f"Distance = √({dx}² + {dy}²) = {text}."
    return q(f"Distance from ({fmt_signed(x1)},{fmt_signed(y1)}) to ({x2},{y2})?",text,ex,"Use the Pythagorean distance formula.",[f"√{root+1}",str(dx+dy),str(abs(dx-dy)),f"√{root-1}"],("coord",(("A",x1,y1),("B",x2,y2)),(),4))

def _volume(rng: random.Random) -> QuestionData:
    kind=rng.choice(("cone","cylinder","sphere")); r=rng.randint(2,6)
    if kind=="cylinder":
        h=rng.randint(3,10); coeff=r*r*h; ans=f"{coeff}π"; ex=f"πr²h = π({r}²)({h}) = {ans}."; bad=[f"{coeff*2}π",f"{2*r*h}π",f"{r*h}π",f"{r*r+h}π"]; vis=("solid","cylinder",f"r={r}",f"h={h}")
    elif kind=="cone":
        h=rng.randint(3,10); coeff=Fraction(r*r*h,3); ans=f"{fmt_fraction(coeff)}π"; ex=f"⅓πr²h = {ans}."; bad=[f"{fmt_fraction(coeff+1)}π",f"{fmt_fraction(coeff-Fraction(1,3))}π",f"{r*r*h}π",f"{2*r*h}π"]; vis=("solid","cone",f"r={r}",f"h={h}")
    else:
        coeff=Fraction(4*r*r*r,3); ans=f"{fmt_fraction(coeff)}π"; ex=f"(4/3)πr³ = {ans}."; bad=[f"{r*r*r}π",f"{fmt_fraction(coeff+1)}π",f"{fmt_fraction(coeff-Fraction(1,3))}π",f"{2*r*r*r}π"]; vis=("solid","sphere",f"r={r}")
    return q(f"Find the volume of a {kind} with π. Radius {r}{' and height '+str(h) if kind!='sphere' else ''}.",ans,ex,"Use the named 3-D volume formula.",bad,vis)

# Statistics

def _scatter(rng: random.Random) -> QuestionData:
    offset=rng.randint(0,2); points=((1,1+offset),(3,3+offset),(5,5+offset),(7,7+offset))
    return q("What association appears in Nova's scatter plot?","Positive linear","The points rise as x increases.","Read the direction of the trend.",["Negative linear","No association","Curved downward"],("scatter",points,None))

def _best_fit(rng: random.Random) -> QuestionData:
    x=rng.randint(2,8); m=rng.randint(1,3); b=rng.randint(0,5); pred=m*x+b
    return q(f"A fit line is y={term(m)}{const(b)}. Predict y at x={x}.",pred,f"y={m}({x})+{b}={pred}.","Substitute x into the line.",[m*x-b,pred+1,pred-1,m+b+x])

def _judge_line_fit(rng: random.Random) -> QuestionData:
    offset = rng.randint(0, 1); close = rng.choice((True, False)); shift = 0 if close else rng.choice((2, 3))
    points = ((1, 2+offset), (3, 4+offset), (5, 6+offset), (7, 8+offset))
    intercept = 1+offset-shift
    answer = "Close: points lie on the line" if close else f"Poor: points lie {shift} units above the line"
    alternatives = (["Poor: points lie above the line", "Poor: points lie below the line", "Close: points lie below the line"]
                    if close else ["Close: points lie on the line", f"Poor: points lie {shift} units below the line",
                                   "Close: the line passes through every point"])
    data = q("A close fit stays within 1 y-unit of every point. Does the drawn line fit Nova's scatter data?", answer,
             "The points lie on the line." if close else f"Every point is {shift} units above the line, so the fit is poor.",
             "Compare the plotted points with the drawn line.",
             alternatives, ("scatter", points, (1, intercept)))
    data["representation"] = "scatter"
    data["structure"] = "close" if close else "poor"
    return data

def _choose_line_fit(rng: random.Random) -> QuestionData:
    slope = rng.randint(1, 2); intercept = rng.randint(0, 2)
    points = tuple((x, slope*x+intercept) for x in range(1, 5))
    def equation(m: int, b: int) -> str:
        return f"y = {term(m)}{const(b)}"
    return q("Which line passes through all four points in Nova's scatter plot?", equation(slope, intercept),
             f"For each point, y = {term(slope)}{const(intercept)} gives the plotted value.",
             "Check both the rise and where the line meets the y-axis.",
             [equation(slope+1, intercept), equation(slope, intercept+1), equation(slope, intercept+2)],
             ("scatter", points, None))

def _fit_prediction(rng: random.Random) -> QuestionData:
    rate = rng.randint(2, 8); initial = rng.randint(1, 9); hours = rng.randint(2, 9)
    prediction = rate*hours+initial
    return q(f"A plant height model is h = {rate}t + {initial} cm, with t in hours. Predict height after {hours} hours.",
             prediction, f"At t = {hours}, h = {rate} × {hours} + {initial} = {prediction} cm.",
             "Substitute the number of hours into the model.",
             [rate*hours, rate+hours+initial, prediction+1, prediction+2])

def _interpret_fit(rng: random.Random) -> QuestionData:
    rate = rng.randint(2, 8); initial = rng.randint(1, 9)
    return q(f"Plant height h (cm) is modeled by h = {rate}t + {initial}, with t in hours. What do the numbers mean?",
             f"{initial} cm initially; {rate} cm per hour",
             f"The intercept is {initial} cm at t = 0; the model grows {rate} cm per hour.",
             "The intercept is initial height; slope is change per hour.",
             [f"{rate} cm initially; {initial} cm per hour", f"{initial} cm initially; {rate} cm lost per hour",
              f"{rate} cm initially; no growth", f"0 cm initially; {rate} cm per hour"])

def _two_way(rng: random.Random) -> QuestionData:
    a,b,c,d=rng.randint(5,15),rng.randint(5,15),rng.randint(5,15),rng.randint(5,15); ans=a+c
    return q(f"Team A: {a} trained, {b} not. Team B: {c} trained, {d} not. How many trained?",ans,f"Add trained crew: {a} + {c} = {ans}.","Add frequencies in the same column.",[a+b,c+d,b+d,ans+1],("table",(("Team", "Trained", "Not"),("A",str(a),str(b)),("B",str(c),str(d)))))

def _proportional_line(rng: random.Random) -> QuestionData:
    m=rng.randint(2,8); x=rng.randint(2,7); y=m*x
    return q(f"Nova flies {y} km in {x} minutes at a constant speed. Find k in d = kt.",m,
             f"k = {y} ÷ {x} = {m} km per minute.","Divide distance by time.",[m+1,m-1,y,x])

def _function_definition(rng: random.Random) -> FixedQuestionData:
    a,b,c=rng.sample(range(1,9),3)
    answer=f"(1,{a}), (2,{b})"
    wrong=[f"(1,{a}), (1,{b})",f"(2,{a}), (2,{c})",f"(3,{b}), (3,{c})"]
    return pick("Which relation is a function?",answer,wrong,
                "Each input in the answer has exactly one output.","Look for an input with two different outputs.")

def _function_graph(rng: random.Random) -> QuestionData:
    a, b, c = rng.sample((1, 3, 5, 7, 9), 3)
    is_function = rng.choice((True, False))
    points = (("A", 1, a), ("B", 3 if is_function else 1, b), ("C", 5, c))
    answer = "Yes: each input has one output" if is_function else "No: an input has two outputs"
    choices = ("Yes: each input has one output", "No: an input has two outputs",
               "Yes: an input has two outputs", "No: each input has one output")
    data = q("The graph shows all points in a relation. Is the relation a function?", answer,
             "Each plotted input has one output." if is_function else "Two plotted points have x = 1 but different outputs.",
             "Check whether any input has two outputs.", [choice for choice in choices if choice != answer],
             ("coord", points, (), 1))
    data["representation"] = "coord"
    data["structure"] = "function" if is_function else "not_function"
    return data

def _congruence(rng: random.Random) -> FixedQuestionData:
    return pick("Nova rotates and then shifts a triangle. How do the original and image compare?",
                "Congruent",["Similar only","Different shape","Cannot tell"],
                "Rotations and translations preserve side lengths and angles.","Rigid motions preserve size and shape.")

def _similarity(rng: random.Random) -> QuestionData:
    a,b=rng.randint(2,6),rng.randint(2,6); k=rng.randint(2,5)
    return q(f"Similar triangles have corresponding sides {a}, {b} and {a*k}, {b*k}. Scale factor from first to second?",k,
             f"Each side is multiplied by {k}: {a} × {k} = {a*k}.","Divide a new side by its matching old side.",[k+1,k-1,k+2,k+3])

SKILLS=(
Skill("Irrational Numbers","8.NS.A.1",_irrational),Skill("Rational Approximations","8.NS.A.2",_approx_sqrt),Skill("Decimal Expansion","8.NS.A.1",_decimal_expansion),
Skill("Integer Exponent Rules","8.EE.A.1",_integer_exponents),Skill("Square And Cube Roots","8.EE.A.2",_roots),Skill("Scientific Notation","8.EE.A.3",_scientific),Skill("Scientific Operations","8.EE.A.4",_sci_operations),
Skill("Graph Linear Relations","8.EE.B.6",_linear_slope),Skill("Proportional Line Rate","8.EE.B.5",_proportional_line),Skill("Slope From Points","8.EE.B.6",_slope_points),Skill("Linear Equation Solutions","8.EE.C.7",_equation_solution),Skill("Systems Of Equations","8.EE.C.8",_system),
Skill("Functions","8.F.A.1",_function),Skill("Function Definition","8.F.A.1",_function_definition),Skill("Compare Functions","8.F.A.2",_compare_functions),Skill("Linear Vs Nonlinear","8.F.A.3",_linear_nonlinear),Skill("Construct Linear Function","8.F.B.4",_construct_function),Skill("Qualitative Graphs","8.F.B.5",_qual_graph),
Skill("Transformations","8.G.A.1",_transform),Skill("Congruence","8.G.A.2",_congruence),Skill("Similarity","8.G.A.4",_similarity),Skill("Angles And Triangles","8.G.A.5",_angles_parallel),Skill("Pythagorean Theorem","8.G.B.6",_pythag),Skill("Distance Formula","8.G.B.8",_distance),Skill("Sphere Cone Cylinder Volume","8.G.C.9",_volume),
Skill("Scatter Plot Association","8.SP.A.1",_scatter),Skill("Line Of Best Fit","8.SP.A.3",_best_fit),Skill("Two-Way Tables","8.SP.A.4",_two_way),
Skill("Repeating Decimal Fractions","8.NS.A.1",_repeating_fraction),Skill("Classify Square Roots","8.NS.A.1",_classify_root),
Skill("Similar Triangle Slopes","8.EE.B.6",_similar_triangle_slopes),
Skill("System Intersection Meaning","8.EE.C.8a",_system_intersection),Skill("System Story","8.EE.C.8c",_system_story),
Skill("Function Graph","8.F.A.1",_function_graph),Skill("Compare Function Forms","8.F.A.2",_compare_function_forms),Skill("Linear Context Equation","8.F.B.4",_linear_context),
Skill("Interpret Linear Context","8.F.B.4",_interpret_linear_context),
Skill("Translate Triangle","8.G.A.3",_translate_triangle),Skill("Reflect Triangle","8.G.A.3",_reflect_triangle),
Skill("Rotate Triangle","8.G.A.3",_rotate_triangle),Skill("Dilate Triangle","8.G.A.3",_dilate_triangle),
Skill("AA Triangle Similarity","8.G.A.5",_aa_similarity),Skill("Ladder Length","8.G.B.7",_ladder_length),
Skill("Cargo Space Diagonal","8.G.B.7",_space_diagonal),Skill("Judge Line Fit","8.SP.A.2",_judge_line_fit),
Skill("Choose Line Fit","8.SP.A.2",_choose_line_fit),Skill("Predict From Fit","8.SP.A.3",_fit_prediction),
Skill("Interpret Fit Model","8.SP.A.3",_interpret_fit)
)