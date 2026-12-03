from .core import *
from .core import FixedQuestionData, QuestionData
import random
from fractions import Fraction
import math

import re

_core_q, _core_pick = q, pick

def _pretty_data(data):
    def pretty(value: object) -> str:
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

# Ratios and proportional relationships

def _ratios(rng: random.Random) -> QuestionData:
    a,b,k=rng.randint(2,6),rng.randint(2,8),rng.randint(2,5)
    return q(f"Dr. Inkwell sees {a} coral for every {b} fish. If there are {a*k} coral, how many fish?",b*k,f"Scale {a}:{b} by {k}: {a*k}:{b*k}.","Multiply both ratio terms by the same number.",[b*k+a,b*k-k,b+k,a*k])

def _unit_rate(rng: random.Random) -> QuestionData:
    h=rng.randint(2,8); rate=rng.randint(4,15); dist=h*rate
    return q(f"The sub travels {dist} km in {h} hours. What is the speed?",f"{rate} km/h",f"{dist} ÷ {h} = {rate} km/h.","Divide distance by time.",[f"{dist-h} km/h",f"{rate+1} km/h",f"{rate-1} km/h",f"{dist*h} km/h"])

def _ratio_table(rng: random.Random) -> QuestionData:
    a,b,k=rng.randint(2,5),rng.randint(3,9),rng.randint(2,8)
    n,ans=a*k,b*k
    return q(f"Coral-to-fish ratio is {a}:{b}. How many fish for {n} coral?",ans,f"Scale both terms by {k}: {n}:{ans}.","Find the scale from the coral counts.",[ans+b,ans-b,n+b,a*b])

def _percent(rng: random.Random) -> QuestionData:
    p=rng.choice((10,20,25,50,75)); whole=rng.choice((40,80,120,200)); ans=whole*p//100
    return q(f"Dr. Inkwell tags {p}% of {whole} fish. How many?",ans,f"{p}% × {whole} = {ans} fish.","Turn the percent into a fraction.",[whole-ans,p,ans+10,whole//p if p else whole])

def _ratio_convert(rng: random.Random) -> QuestionData:
    ft=rng.randint(2,9); ans=ft*12
    return q(f"A sample is {ft} ft below the lab. How many inches?",ans,f"{ft} × 12 = {ans} inches.","Use 1 foot = 12 inches.",[ft*10,ft+12,ans+12,ans-12])


def _unit_price(rng: random.Random) -> QuestionData:
    count, cents = rng.randint(2, 8), rng.randint(20, 90)
    total = count * cents
    return q(f"{count} identical shells cost {total} cents. What is the price per shell in cents?", cents,
             f"{total} ÷ {count} = {cents} cents per shell.", "Divide the total cost by the number of shells.",
             [cents + 1, cents - 1, total, cents + count])


def _percent_whole(rng: random.Random) -> QuestionData:
    percent = rng.choice((10, 20, 25, 50, 75))
    whole = rng.choice((40, 80, 120, 200, 240))
    part = whole * percent // 100
    return q(f"{part} fish are {percent}% of a school. How many fish are in the whole school?", whole,
             f"{part} ÷ {percent}/100 = {whole} fish.", "Divide the part by the percent as a fraction.",
             [part, whole + 10, whole - 10, whole + part])

# Number system

def _divide_fraction(rng: random.Random) -> QuestionData:
    a,b,c,d=rng.randint(1,4),rng.randint(2,6),rng.randint(1,4),rng.randint(2,6)
    ans=Fraction(a,b)/Fraction(c,d)
    return q(f"Divide {fmt_fraction(Fraction(a,b))} ÷ {fmt_fraction(Fraction(c,d))}.",fmt_fraction(ans),f"Multiply by the reciprocal: {fmt_fraction(ans)}.","Keep, change, flip.",[fmt_fraction(ans+1),fmt_fraction(ans+Fraction(1,10)),fmt_fraction(Fraction(a,c)),fmt_fraction(Fraction(b,d))])

def _division(rng: random.Random) -> QuestionData:
    d=rng.randint(12,25); quotient=rng.randint(20,60); prod=d*quotient
    return q(f"Pack {prod} shells into bags of {d}. How many bags?",quotient,f"{prod} ÷ {d} = {quotient}.","Divide, then check by multiplying.",[quotient+1,quotient-1,prod-d,d*quotient//10])

def _decimals(rng: random.Random) -> QuestionData:
    kind=rng.choice(("add","sub","mul")); a=rng.randint(12,95); b=rng.randint(11,89)
    if kind=="add":
        ans=Fraction(a+b,100); p=f"Add {fmt_decimal(Fraction(a,100))} + {fmt_decimal(Fraction(b,100))}."
        bad=[fmt_decimal(Fraction(abs(a-b),100)),fmt_decimal(Fraction(a*b,10000)),fmt_decimal(Fraction(a+b+1,100)),fmt_decimal(Fraction(a+b,10))]
        ex=f"Align decimals: {fmt_decimal(ans)}."
    elif kind=="sub":
        x,y=max(a,b),min(a,b); ans=Fraction(x-y,100); p=f"Subtract {fmt_decimal(Fraction(y,100))} from {fmt_decimal(Fraction(x,100))}."
        bad=[fmt_decimal(Fraction(x+y,100)),fmt_decimal(Fraction(x-y+1,100)),fmt_decimal(Fraction(abs(x-y),10)),fmt_decimal(Fraction(y-x,100))]
        ex=f"Align decimals: {fmt_decimal(ans)}."
    else:
        ans=Fraction(a*b,10000); p=f"Multiply {fmt_decimal(Fraction(a,100))} × {fmt_decimal(Fraction(b,100))}."
        bad=[fmt_decimal(Fraction(a*b,100)),fmt_decimal(Fraction(a+b,100)),fmt_decimal(Fraction(a*b+1,10000)),fmt_decimal(Fraction(a*b,1000))]
        ex=f"Multiply, then place 4 decimal places: {fmt_decimal(ans)}."
    return q(p,fmt_decimal(ans),ex,"Line up place values.",bad)

def _gcf(rng: random.Random) -> QuestionData:
    g=1 if rng.randrange(10)==0 else rng.randint(2,9)
    a=rng.randint(2,9); b=rng.choice([n for n in range(2,10) if math.gcd(a,n)==1])
    x,y=g*a,g*b
    return q(f"Find the GCF of {x} and {y}.",g,f"The greatest common factor is {g}.","List factors or use primes.",[g+1,g-1 if g>1 else g+2,abs(x-y),g*2])

def _lcm(rng: random.Random) -> QuestionData:
    a,b=rng.randint(4,12),rng.randint(4,12); l=a*b//math.gcd(a,b)
    return q(f"Find the LCM of {a} and {b}.",l,f"The least common multiple is {l}.","Find the first shared multiple.",[l+1,l-a if l>a else l+2,a*b,max(a,b)])

def _factor_gcf(rng: random.Random) -> QuestionData:
    g=rng.randint(2,8); a=rng.randint(2,9); b=rng.choice([n for n in range(2,10) if math.gcd(a,n)==1])
    return q(f"Factor the GCF: {g*a} + {g*b}.",f"{g}({a} + {b})",f"Both terms share {g}: {g}({a} + {b}).","Find the greatest common factor.",[f"{g*a*b}",f"{g}({a*b})",f"{g*2}({a}+{b})",f"{g}({a}-{b})"])

def _negative(rng: random.Random) -> QuestionData:
    depth=rng.randint(10,80); rise=rng.randint(5,depth); ans=-(depth-rise)
    return q(f"A sub at −{depth} m rises {rise} m. New depth?",fmt_signed(ans),f"−{depth} + {rise} = {fmt_signed(ans)} m.","Rising makes the value less negative.",[fmt_signed(depth-rise),fmt_signed(-(depth+rise)),fmt_signed(rise-depth),fmt_signed(ans-1)])

def _opposite(rng: random.Random) -> QuestionData:
    n=rng.randint(1,30)
    return q(f"What is the opposite of {n}?",fmt_signed(-n),f"The opposite of {n} is {fmt_signed(-n)}.","Opposites are equal distance from zero.",[fmt_signed(n),fmt_signed(-n+1),fmt_signed(n+1),"0"])

def _order_rational(rng: random.Random) -> FixedQuestionData:
    a,b,c=sorted(rng.sample(range(-9,10),3))
    return pick(f"Which set is least to greatest?",f"{a}, {b}, {c}",[f"{c}, {b}, {a}",f"{b}, {a}, {c}",f"{a}, {c}, {b}"],f"On the number line: {a} < {b} < {c}.","Negative values increase toward zero.")

def _absolute(rng: random.Random) -> QuestionData:
    n=rng.randint(-40,-2); ans=abs(n)
    return q(f"What is |{fmt_signed(n)}|?",ans,f"The distance from {n} to 0 is {ans}.","Absolute value is distance.",[n,-ans,ans+1,ans-1])

def _quadrant(rng: random.Random) -> FixedQuestionData:
    x=rng.choice((-5,-3,2,4)); y=rng.choice((-5,-3,2,4)); qd="I" if x>0 and y>0 else "II" if x<0 and y>0 else "III" if x<0 and y<0 else "IV"
    return pick(f"Point ({x}, {y}) is in which quadrant?",qd,["I","II","III","IV" if qd!= "IV" else "I"][:0] if False else [o for o in ("I","II","III","IV") if o!=qd],f"The signs place ({x}, {y}) in Quadrant {qd}.","Use the signs of x and y.",("coord",((("P",x,y),)),(),4))

def _distance(rng: random.Random) -> QuestionData:
    axis=rng.choice(("x","y")); a=rng.randint(-8,4); b=rng.randint(a+2,9); ans=b-a
    point=f"({a}, 3) and ({b}, 3)" if axis=="x" else f"(2, {a}) and (2, {b})"
    return q(f"Find distance between {point}.",ans,f"Subtract matching coordinates: {b} − {a} = {ans}.","Only the coordinate that changes matters.",[ans+1,ans-1,abs(a)+abs(b),b+a])


def _reflection(rng: random.Random) -> QuestionData:
    x, y = rng.choice((-7, -5, -3, 2, 4, 6)), rng.choice((-6, -4, -2, 3, 5, 7))
    axis = rng.choice(("x", "y"))
    reflected = (x, -y) if axis == "x" else (-x, y)
    answer = f"({reflected[0]}, {reflected[1]})"
    data = q(f"Reflect P ({x}, {y}) across the {axis}-axis. What are the coordinates?", answer,
             f"Reflection across the {axis}-axis changes the {'y' if axis == 'x' else 'x'} sign: {answer}.",
             "The coordinate perpendicular to the mirror axis changes sign.",
             [f"({x}, {y})", f"({-x}, {-y})", f"({-x if axis == 'x' else x}, {y if axis == 'x' else -y})"],
             ("coord", (("P", x, y),), (), 4))
    data["structure"] = axis
    return data


def _temperature_order(rng: random.Random) -> FixedQuestionData:
    near, far = sorted(rng.sample(range(1, 21), 2))
    kind = rng.choice(("warmer", "magnitude"))
    answer = f"−{near}°C" if kind == "warmer" else f"−{far}°C"
    other = f"−{far}°C" if kind == "warmer" else f"−{near}°C"
    prompt = (f"Which of −{near}°C and −{far}°C is warmer?" if kind == "warmer" else
              f"Which of −{near}°C and −{far}°C has the greater distance from zero?")
    data = pick(prompt, answer, [other, f"{near}°C", f"{far}°C"],
                f"−{near} > −{far}, but |−{near}| < |−{far}|.",
                "Ordering signed values and comparing distances from zero are different.")
    data["structure"] = kind
    return data

# Expressions and equations

def _exponent(rng: random.Random) -> QuestionData:
    n=rng.randint(2,5); b=rng.randint(2,6); ans=b**n
    return q(f"Evaluate {b}{superscript(n)}.",ans,f"Multiply {b} by itself {n} times: {ans}.","Read the exponent as repeated multiplication.",[b*n,b+n,b**(n-1),ans+1])

def _evaluate(rng: random.Random) -> QuestionData:
    a,b,x=rng.randint(2,6),rng.randint(1,9),rng.randint(2,8); ans=a*x+b
    return q(f"Evaluate {a}x + {b} when x = {x}.",ans,f"{a} × {x} + {b} = {ans}.","Substitute, then multiply before adding.",[a+x+b,a*(x+b),a*x+b*2,ans-1])

def _order_ops(rng: random.Random) -> QuestionData:
    a,b,c=rng.randint(2,8),rng.randint(2,8),rng.randint(2,8); ans=a+b*c
    return q(f"Evaluate {a} + {b} × {c}.",ans,f"{b} × {c} = {b*c}, then {a} + {b*c} = {ans}.","Multiplication before addition.",[a*b+c,(a+b)*c,a+b+c,ans+1])

def _equivalent(rng: random.Random) -> FixedQuestionData:
    a,b=rng.randint(2,8),rng.randint(2,8)
    coeff=a+b; product=a*b if a*b!=coeff else a*b+1; difference=abs(a-b)+1
    return pick(f"Which equals {a}x + {b}x?",f"{coeff}x",[f"{product}x",term(difference),f"{coeff}x²"],f"Combine like terms: {coeff}x.","Add coefficients of the same variable.")
def _combine(rng: random.Random) -> QuestionData:
    a,b,c=rng.randint(2,6),rng.randint(2,6),rng.randint(1,9)
    return q(f"Combine {a}x + {c} + {b}x.",f"{a+b}x + {c}",f"Combine x terms: {a+b}x, then keep + {c}.","Add only like terms.",[f"{a+b}x + {c+1}",f"{a*b}x + {c}",f"{a+b+c}x",f"{a}x + {b+c}"])


def _expression_parts(rng: random.Random) -> QuestionData | FixedQuestionData:
    a, b = rng.randint(2, 9), rng.randint(2, 9)
    kind = rng.choice(("coefficient", "operation"))
    if kind == "coefficient":
        data = q(f"In {a}x + {b}, what is the coefficient of x?", a,
                 f"The coefficient multiplying x is {a}.", "Find the factor multiplying x.",
                 [a + 1, a - 1, b, a + 2])
    else:
        expression, answer = rng.choice(((f"{a}(x + {b})", "product"), (f"x + {b}", "sum"),
                                         (f"x − {b}", "difference"), (f"x ÷ {b}", "quotient")))
        data = pick(f"What is the outermost operation in {expression}?", answer,
                    [name for name in ("sum", "product", "difference", "quotient") if name != answer],
                    f"The expression as a whole is a {answer}.", "Treat parentheses as a single quantity.")
    data["structure"] = kind
    return data


def _test_equivalence(rng: random.Random) -> FixedQuestionData:
    a, b = rng.randint(2, 8), rng.randint(2, 8)
    equivalent = rng.choice((True, False))
    constant = a * b if equivalent else a * b + rng.randint(1, 4)
    yes = f"Equivalent: both are {a}x + {a * b}."
    no = "Not equivalent: their constant terms differ."
    answer = yes if equivalent else no
    data = pick(f"Are {a}(x + {b}) and {a}x + {constant} equivalent?", answer,
                [option for option in (yes, no, "Not equivalent: their x coefficients differ.",
                                       "Equivalent: all expressions match at x = 0.") if option != answer],
                f"Distribute: {a}(x + {b}) = {a}x + {a * b}.",
                "Compare coefficients and constants after distributing.")
    data["structure"] = "equivalent" if equivalent else "not_equivalent"
    return data


def _test_solutions(rng: random.Random) -> FixedQuestionData:
    values = sorted(rng.sample(range(0, 10), 3))
    addend = rng.randint(1, 6)
    kind = rng.choice(("equation_solution", "equation_none", "less", "greater"))
    if kind.startswith("equation"):
        target = addend + (rng.choice(values) if kind == "equation_solution" else 15)
        symbol = "="
        solutions = [value for value in values if value + addend == target]
    else:
        target = rng.randint(1, 15)
        symbol = "<" if kind == "less" else ">"
        solutions = [value for value in values if (value + addend < target if kind == "less" else value + addend > target)]
    def show(items: list[int]) -> str:
        return "none" if not items else "{" + ", ".join(map(str, items)) + "}"
    subsets = [show([value for index, value in enumerate(values) if mask & (1 << index)]) for mask in range(8)]
    answer = show(solutions)
    data = pick(f"From {{{', '.join(map(str, values))}}}, which values make x + {addend} {symbol} {target} true?",
                answer, rng.sample([option for option in subsets if option != answer], 3),
                f"Substitute each candidate; the solutions are {answer}.", "Test each given value in the statement.")
    data["structure"] = kind
    return data


def _write_expression(rng: random.Random) -> FixedQuestionData:
    amount = rng.randint(2, 9)
    kind = rng.choice(("add", "subtract", "multiply", "divide"))
    expressions = {"add": f"n + {amount}", "subtract": f"n − {amount}",
                   "multiply": f"{amount}n", "divide": f"n ÷ {amount}"}
    prompts = {"add": f"Inkwell has n shells and finds {amount} more. Which expression is the total?",
               "subtract": f"Inkwell has n shells and gives away {amount} (n ≥ {amount}). Which expression is left?",
               "multiply": f"There are n bags with {amount} shells each. Which expression is the shell count?",
               "divide": f"Share n shells equally among {amount} bags. Which expression is the number per bag?"}
    answer = expressions[kind]
    data = pick(prompts[kind], answer, [value for value in expressions.values() if value != answer],
                f"The situation is represented by {answer}.", "Choose the operation and preserve the order.")
    data["structure"] = kind
    return data

def _eq_add(rng: random.Random) -> QuestionData:
    p=rng.randint(1,15); x=rng.randint(0,20); sum=x+p
    return q(f"Solve x + {p} = {fmt_signed(sum)}.",fmt_signed(x),f"Subtract {p}: x = {fmt_signed(sum)} − {p} = {fmt_signed(x)}.","Undo addition by subtracting.",[fmt_signed(sum+p),fmt_signed(p-x),fmt_signed(x+1),fmt_signed(-x)])

def _eq_mul(rng: random.Random) -> QuestionData:
    p=rng.randint(2,9); x=rng.randint(0,12); prod=p*x
    return q(f"Solve {p}x = {fmt_signed(prod)}.",fmt_signed(x),f"Divide by {p}: x = {fmt_signed(prod)} ÷ {p}.","Undo multiplication by dividing.",[fmt_signed(-x),fmt_signed(prod-p),fmt_signed(x+1),fmt_signed(p*x+1)])

def _inequality(rng: random.Random) -> FixedQuestionData:
    c=rng.randint(-5,12)
    return pick(f"Which value makes x > {c} true?",f"{c+1}",[fmt_signed(c),fmt_signed(c-1),fmt_signed(c-2)],f"{c+1} is greater than {c}.","Values to the right are greater.")

def _variables(rng: random.Random) -> QuestionData:
    rate=rng.randint(2,9)
    return q(f"A sub dives h hours at {rate} km/h. Which equation gives distance d?",f"d = {rate}h",f"Distance = rate × time: d = {rate}h.","The independent variable is time.",[f"h = {rate}d",f"d = h + {rate}",f"d = {rate}",f"d = {rate*h if False else 1}h"])

# Geometry and statistics

def _triangle_area(rng: random.Random) -> QuestionData:
    b=rng.randint(3,12); h=rng.randint(2,10); ans=Fraction(b*h,2)
    return q(f"A coral fin has base {b} cm and height {h} cm. Area?",fmt_mixed(ans),f"½ × {b} × {h} = {fmt_mixed(ans)} cm².","A triangle is half a rectangle.",[fmt_mixed(Fraction(b*h)),fmt_mixed(Fraction(b+h)),fmt_mixed(Fraction(b*h,4)),fmt_mixed(Fraction(abs(b-h)))],("triangle",b,h))

def _quad_area(rng: random.Random) -> QuestionData:
    kind=rng.choice(("rectangle","parallelogram","trapezoid"))
    if kind=="trapezoid":
        a,b,h=rng.randint(3,8),rng.randint(3,8),rng.randint(2,7); ans=Fraction((a+b)*h,2)
        p=f"Trapezoid bases {a} and {b}, height {h}. Area?"; ex=f"½ × ({a}+{b}) × {h} = {fmt_mixed(ans)}."; bad=[fmt_mixed(Fraction((a+b)*h)),fmt_mixed(Fraction(a+b+h)),fmt_mixed(Fraction(abs(a-b)*h,2)),fmt_mixed(Fraction(a*b,2))]; vis=()
    else:
        b,h=rng.randint(3,12),rng.randint(2,9); ans=Fraction(b*h)
        p=f"{kind.title()} has base {b} and height {h}. Area?"; ex=f"{b} × {h} = {b*h}."; bad=[fmt_mixed(Fraction(b+h)),fmt_mixed(Fraction(b*h,2)),fmt_mixed(Fraction(b*h+1)),fmt_mixed(Fraction(abs(b-h)))]; vis=("rect",b,h,"units") if kind=="rectangle" else ()
    return q(p,fmt_mixed(ans),ex,"Use the shape's area formula.",bad,vis)

def _fraction_volume(rng: random.Random) -> QuestionData:
    edges=[rng.choice((Fraction(1,2),Fraction(3,4),Fraction(3,2),Fraction(5,2),Fraction(7,4))) for _ in range(3)]
    length,width,height=edges; ans=length*width*height
    return q(f"A prism has length {fmt_mixed(length)}, width {fmt_mixed(width)}, and height {fmt_mixed(height)} units. Volume?",fmt_mixed(ans),
             f"Multiply the 3 edges: {fmt_mixed(ans)} cubic units.","Length × width × height.",
             [fmt_mixed(ans+1),fmt_mixed(ans+Fraction(1,2)),fmt_mixed(ans+Fraction(1,4)),fmt_mixed(length+width+height)])

def _polygon_coord(rng: random.Random) -> QuestionData:
    x,y=rng.randint(-3,-1),rng.randint(-3,-1); w=rng.randint(3,6); h=rng.randint(2,5); pts=(("A",x,y),("B",x+w,y),("C",x+w,y+h),("D",x,y+h)); ans=w*h
    return q(f"A-D form a rectangle on the grid. What is its area?",ans,f"Width {w} × height {h} = {ans} square units.","Subtract coordinate differences.",[w+h,2*w+2*h,ans+1,ans-1],("coord",pts,(((x,y),(x+w,y),(x+w,y+h),(x,y+h)),),4))

def _surface(rng: random.Random) -> QuestionData:
    l,w,h=rng.randint(2,6),rng.randint(2,6),rng.randint(2,6); ans=2*(l*w+l*h+w*h)
    return q(f"Find surface area of a {l}×{w}×{h} prism.",ans,f"2({l*w}+{l*h}+{w*h}) = {ans} square units.","Add areas of all face pairs.",[l*w*h,2*(l*w+l*h),2*(l*w+w*h),ans+2],("solid","rectangular prism",f"l={l}",f"w={w}",f"h={h}"))


def _triangular_prism_net(rng: random.Random) -> QuestionData:
    a, b, c = rng.choice(((3, 4, 5), (5, 12, 13)))
    length = rng.randint(2, 9)
    triangle_area = a * b // 2
    rectangles = [a * length, b * length, c * length]
    answer = 2 * triangle_area + sum(rectangles)
    return q("The net labels each face's area in square units. What is the prism's surface area?",
             answer, f"Two triangles and three rectangles: {2 * triangle_area} + {sum(rectangles)} = {answer}.",
             "Add the areas of all five faces, including both triangles.",
             [sum(rectangles) + triangle_area, sum(rectangles), answer + triangle_area, answer + length],
             ("triangular_prism_net", a, b, c, length))

def _stat_question(rng: random.Random) -> FixedQuestionData:
    return pick("Which question is statistical?","Fish count by day?",["Tank depth?","Octopus arm count?","What is 3 + 5?"],"Its answers vary across days.","A statistical question has varied answers.")

def _center_spread(rng: random.Random) -> QuestionData:
    vals=sorted(rng.sample(range(4,20),5)); kind=rng.choice(("range","median","mean"))
    if kind=="range": ans=str(vals[-1]-vals[0]); ex=f"Maximum − minimum = {vals[-1]} − {vals[0]} = {ans}."
    elif kind=="median": ans=str(vals[2]); ex=f"The middle value is {vals[2]}."
    else:
        mean=Fraction(sum(vals),5); ans=fmt_decimal(mean) if mean.denominator!=1 else str(mean.numerator); ex=f"Sum ÷ 5 = {sum(vals)} ÷ 5 = {ans}."
    return q(f"For {', '.join(map(str,vals))}, find the {kind}.",ans,ex,"Organize the data first.",[str(vals[-1]-vals[0]+1),str(vals[2]+1),fmt_decimal(Fraction(sum(vals)+1,5)),str(sum(vals))])

def _iqr(rng: random.Random) -> QuestionData:
    vals=sorted(rng.sample(range(2,30),7)); q1=vals[1]; q3=vals[5]; ans=q3-q1
    return q(f"Find IQR for {', '.join(map(str,vals))}. Exclude the median from each half.",ans,f"Q3 − Q1 = {q3} − {q1} = {ans}.","Subtract lower quartile from upper quartile.",[q1+q3,ans+1,ans+2,vals[-1]-vals[0]])

def _dotplot(rng: random.Random) -> QuestionData:
    lo=rng.randint(1,3); mode=rng.randint(lo,lo+4)
    vals=[mode]*4+[n for n in range(lo,lo+5) if n!=mode]
    rng.shuffle(vals)
    return q("What is the mode of the dot plot data?",mode,f"{mode} occurs most: 4 times.","Look for the tallest stack.",[mode+1,mode-1,max(vals),min(vals)],("dotplot",lo,lo+4,1,vals))


def _distribution_shape(rng: random.Random) -> FixedQuestionData:
    center = rng.randint(6, 14)
    shape = rng.choice(("symmetric", "skewed left", "skewed right"))
    shapes: dict[str, tuple[int, ...]] = {
        "symmetric": (-2, -1, -1, 0, 0, 0, 1, 1, 2),
        "skewed left": (-4, -3, -2, -1, -1, 0, 0, 0),
        "skewed right": (0, 0, 0, 1, 1, 2, 3, 4),
    }
    offsets = shapes[shape]
    values = [center + offset for offset in offsets]
    data = pick("Which best describes the shape of the dot plot?", shape,
                [option for option in ("symmetric", "skewed left", "skewed right", "uniform") if option != shape],
                f"The distribution is {shape}.", "Look at the balance and the direction of any longer tail.",
                ("dotplot", min(values), max(values), 1, values))
    data["structure"] = shape.replace(" ", "_")
    return data


def _histogram_read(rng: random.Random) -> QuestionData:
    start, width = rng.randint(0, 4), rng.choice((2, 3))
    counts = tuple(rng.randint(0, 5) for _ in range(4))
    index = rng.randrange(4)
    low, high = start + width * index, start + width * (index + 1)
    answer = counts[index]
    return q(f"How many lengths are at least {low} cm but less than {high} cm?", answer,
             f"The bar from {low} to less than {high} has height {answer}.",
             "Read the height of that interval's bar.", [answer + 1, max(0, answer - 1), answer + 2, sum(counts)],
             ("histogram", start, width, counts))


def _boxplot_read(rng: random.Random) -> QuestionData:
    values = sorted(rng.sample(range(1, 16), 7))
    minimum, q1, median, q3, maximum = values[0], values[1], values[3], values[5], values[6]
    kind = rng.choice(("median", "iqr", "range"))
    answer = {"median": median, "iqr": q3 - q1, "range": maximum - minimum}[kind]
    prompt = {"median": "What is the median shown by the box plot?",
              "iqr": "What is the interquartile range shown by the box plot?",
              "range": "What is the range shown by the box plot?"}[kind]
    explanation = {"median": f"The line inside the box is the median: {median}.",
                   "iqr": f"Q3 − Q1 = {q3} − {q1} = {q3 - q1}.",
                   "range": f"Maximum − minimum = {maximum} − {minimum} = {maximum - minimum}."}[kind]
    data = q(prompt, answer, explanation, "Read the marked positions on the number line.",
             [answer + 1, answer - 1, q1, q3], ("boxplot", minimum, q1, median, q3, maximum))
    data["structure"] = kind
    return data


def _mean_absolute_deviation(rng: random.Random) -> QuestionData:
    center, step = rng.randint(7, 18), rng.randint(1, 3)
    values = [center - 2*step, center - step, center, center + step, center + 2*step]
    deviation = Fraction(6*step, 5)
    answer = fmt_decimal(deviation)
    return q(f"Fish lengths in cm: {', '.join(map(str, values))}. What is the mean absolute deviation in cm?",
             answer, f"The mean is {center}; the five distances sum to {6*step}, so MAD = {answer} cm.",
             "Find each distance from the mean, then average the distances.",
             [fmt_decimal(deviation + Fraction(1, 5)), fmt_decimal(deviation + 1),
              fmt_decimal(deviation + Fraction(2, 5)), fmt_decimal(Fraction(6*step))])


def _observation_count(rng: random.Random) -> QuestionData:
    values = [rng.randint(2, 20) for _ in range(rng.randint(4, 9))]
    count = len(values)
    return q(f"Fish lengths in cm: {', '.join(map(str, values))}. How many fish were measured?", count,
             f"The list has {count} observations, including repeats.", "Count each observation, even repeated values.",
             [count + 1, count - 1, len(set(values)), count + 2])


def _measured_attribute(rng: random.Random) -> FixedQuestionData:
    prompt, answer, others = rng.choice((
        ("A ruler measured each fish in centimeters. What was recorded?",
         "fish length in centimeters", ("fish mass in centimeters", "fish length in kilograms", "fish count in minutes")),
        ("A scale measured each shell in grams. What was recorded?",
         "shell mass in grams", ("shell length in grams", "shell mass in liters", "shell count in centimeters")),
        ("A clock timed each dive in minutes. What was recorded?",
         "dive duration in minutes", ("dive depth in minutes", "dive duration in meters", "dive count in grams")),
    ))
    return pick(prompt, answer, others, f"The measurements describe {answer}.",
                "Use the tool and unit to identify the measured attribute.")


def _choose_data_summary(rng: random.Random) -> FixedQuestionData:
    outlier = rng.choice((True, False))
    if outlier:
        values = rng.choice(((3, 3, 4, 4, 4, 4, 5, 5, 30),
                             (2, 2, 3, 3, 3, 3, 4, 4, 25),
                             (5, 5, 6, 6, 6, 6, 7, 7, 40)))
        prompt = f"Fish lengths: {', '.join(map(str, values))} cm. Which pair is less affected by the high outlier?"
        answer = "median and IQR"
        explanation = "Median and IQR are less sensitive to an extreme high value than mean and MAD."
    else:
        values = rng.choice(((2, 3, 4, 5, 6), (4, 5, 6, 7, 8), (6, 7, 8, 9, 10)))
        prompt = f"Fish lengths: {', '.join(map(str, values))} cm. Which pair uses every observation?"
        answer = "mean and MAD"
        explanation = "The mean and mean absolute deviation use every data value."
    choices = ("median and IQR", "mean and MAD", "median and range", "range and IQR")
    return pick(prompt, answer, [choice for choice in choices if choice != answer], explanation,
                "Consider how extreme values affect each measure.")


SKILLS=(
Skill("Ratios","6.RP.A.1",_ratios),Skill("Unit Rate","6.RP.A.2",_unit_rate),Skill("Ratio Tables","6.RP.A.3",_ratio_table),Skill("Percent Of A Quantity","6.RP.A.3",_percent),Skill("Ratio Conversions","6.RP.A.3",_ratio_convert),
Skill("Unit Prices","6.RP.A.3b",_unit_price),Skill("Find Percent Whole","6.RP.A.3c",_percent_whole),
Skill("Divide Fractions","6.NS.A.1",_divide_fraction),Skill("Multi-Digit Division","6.NS.B.2",_division),Skill("Decimal Operations","6.NS.B.3",_decimals),Skill("Greatest Common Factor","6.NS.B.4",_gcf),Skill("Least Common Multiple","6.NS.B.4",_lcm),Skill("Factor With GCF","6.NS.B.4",_factor_gcf),
Skill("Negative Depth","6.NS.C.5",_negative),Skill("Rational Opposites","6.NS.C.6",_opposite),Skill("Order Rational Numbers","6.NS.C.7",_order_rational),Skill("Absolute Value","6.NS.C.7",_absolute),Skill("Coordinate Quadrants","6.NS.C.6",_quadrant),Skill("Coordinate Distance","6.NS.C.8",_distance),
Skill("Reflect Coordinates","6.NS.C.6b",_reflection),Skill("Temperature Order","6.NS.C.7b",_temperature_order),
Skill("Exponents","6.EE.A.1",_exponent),Skill("Evaluate Expressions","6.EE.A.2",_evaluate),Skill("Order Of Operations","6.EE.A.2",_order_ops),Skill("Equivalent Expressions","6.EE.A.3",_equivalent),Skill("Combine Like Terms","6.EE.A.3",_combine),Skill("Solve One-Step Addition","6.EE.B.7",_eq_add),Skill("Solve One-Step Products","6.EE.B.7",_eq_mul),Skill("Inequalities","6.EE.B.8",_inequality),Skill("Dependent Variables","6.EE.C.9",_variables),
Skill("Expression Parts","6.EE.A.2b",_expression_parts),Skill("Test Equivalence","6.EE.A.4",_test_equivalence),Skill("Test Solution Sets","6.EE.B.5",_test_solutions),Skill("Write Variable Expressions","6.EE.B.6",_write_expression),
Skill("Triangle Area","6.G.A.1",_triangle_area),Skill("Quadrilateral Area","6.G.A.1",_quad_area),Skill("Fraction Prism Volume","6.G.A.2",_fraction_volume),Skill("Coordinate Polygon Area","6.G.A.3",_polygon_coord),Skill("Prism Surface Area","6.G.A.4",_surface),Skill("Statistical Questions","6.SP.A.1",_stat_question),Skill("Center And Spread","6.SP.A.3",_center_spread),Skill("Interquartile Range","6.SP.B.5",_iqr),Skill("Dot Plot Mode","6.SP.B.4",_dotplot),
Skill("Triangular Prism Net","6.G.A.4",_triangular_prism_net),
Skill("Distribution Shape","6.SP.A.2",_distribution_shape),Skill("Read Histogram","6.SP.B.4",_histogram_read),Skill("Read Box Plot","6.SP.B.4",_boxplot_read),
Skill("Mean Absolute Deviation","6.SP.B.5c",_mean_absolute_deviation),Skill("Observation Counts","6.SP.B.5a",_observation_count),Skill("Measured Attributes","6.SP.B.5b",_measured_attribute),Skill("Choose Data Summary","6.SP.B.5d",_choose_data_summary)
)