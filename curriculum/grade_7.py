from .core import *
from .core import FixedQuestionData, QuestionData
from collections.abc import Sequence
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

def _fraction_unit_rate(rng: random.Random) -> QuestionData:
    miles=rng.randint(3,12); hours=rng.choice((2,3,4)); dist=Fraction(miles,hours)
    return q(f"Juniper hikes {fmt_fraction(dist)} km in 1/{hours} hour. Unit speed?",f"{fmt_fraction(dist*hours)} km/h",f"Multiply {fmt_fraction(dist)} by {hours}: {fmt_fraction(dist*hours)} km/h.","Divide distance by fraction of an hour.",[f"{fmt_fraction(dist)} km/h",f"{fmt_fraction(dist+1)} km/h",f"{fmt_fraction(dist*Fraction(1,2))} km/h",f"{fmt_fraction(dist+Fraction(1,hours))} km/h"])

def _proportion(rng: random.Random) -> QuestionData:
    a,b,k=rng.randint(2,9),rng.randint(2,9),rng.randint(2,8); ans=b*k
    return q(f"Temple glyph: {a}/{b} = {a*k}/x. Solve x.",ans,f"Scale {a} to {a*k} by {k}; x = {b}×{k} = {ans}.","Find the scale factor.",[b+k,a*k,b*k+k,a*b])

def _constant(rng: random.Random) -> QuestionData:
    k=rng.randint(2,9); x=rng.randint(2,8); y=k*x
    return q(f"A proportional map has (x,y)=({x},{y}). Find k in y=kx.",k,f"k = y/x = {y}/{x} = {k}.","Divide y by x.",[x,y,k+1,k-1])

def _test_proportion(rng: random.Random) -> FixedQuestionData:
    rate = rng.randint(2, 8); x1 = rng.randint(1, 3); x2 = x1 + rng.randint(1, 4)
    proportional = rng.choice((True, False))
    y1 = rate*x1; y2 = rate*x2 + (0 if proportional else 1)
    answer = "Yes: equal unit rates" if proportional else "No: different unit rates"
    choices = ("Yes: equal unit rates", "No: different unit rates", "Yes: different unit rates", "No: equal unit rates")
    data = pick(f"A map table shows (x,y) = ({x1},{y1}) and ({x2},{y2}), with x the number of maps. "
                "Is y proportional to x?", answer, [choice for choice in choices if choice != answer],
                f"The rates are {y1}/{x1} and {y2}/{x2}; they are {'equal' if proportional else 'different'}.",
                "Compare y ÷ x for both pairs.")
    data["representation"] = "text"
    data["structure"] = "proportional" if proportional else "not_proportional"
    return data

def _tax_tip(rng: random.Random) -> QuestionData:
    kind=rng.choice(("tax","tip")); pct=rng.choice((5,8,10,15,20)); price=rng.choice((20,40,50,80,120)); cents=price*pct
    return q(f"Juniper's ${price} meal has {pct}% {kind}. What is the extra?",fmt_money(cents),f"{pct}% of ${price} = {fmt_money(cents)}.","Percent × the original amount.",[fmt_money(price*100+cents),fmt_money(cents+100),fmt_money(cents+200),fmt_money(cents+500)])

def _markup_discount(rng: random.Random) -> QuestionData:
    kind=rng.choice(("discount","markup")); pct=rng.choice((10,20,25,30,50)); price=rng.choice((20,40,50,80,200)); change=price*pct
    ans=price*100 + (-change if kind=="discount" else change)
    return q(f"A temple lantern costs ${price}. It gets a {pct}% {kind}. New price?",fmt_money(ans),f"The change is {fmt_money(change)}; the new price is {fmt_money(ans)}.","Subtract for discount, add for markup.",[fmt_money(change),fmt_money(price*100 + (change if kind=="discount" else -change)),fmt_money(ans+100),fmt_money(ans+200)])

def _percent_change(rng: random.Random) -> QuestionData:
    old=rng.choice((20,40,50,100)); percent=rng.choice((10,20,25,50,75)); change=old*percent//100
    if change*100 != old*percent: old,change=100,percent
    increase=rng.choice((True,False)); new=old+change if increase else old-change
    kind="increase" if increase else "decrease"
    return q(f"Temple visitors change from {old} to {new}. Percent {kind}?",f"{percent}%",f"Change is {change}; {change} ÷ {old} × 100 = {percent}%.","Divide the change by the original amount.",[f"{percent+10}%",f"{percent+20}%",f"{percent+30}%"])

def _simple_interest(rng: random.Random) -> QuestionData:
    p=rng.choice((100,200,500,800)); r=rng.choice((2,3,4,5)); t=rng.randint(2,6); ans=p*r*t//100
    return q(f"At {r}% simple interest, ${p} earns for {t} years. Interest?",f"${ans}",f"I = ${p}×{r}/100×{t} = ${ans}.","Interest = principal × rate × time.",[f"${p+ans}",f"${ans+r}",f"${ans+10}",f"${r*t}"])

def _rate_equation(rng: random.Random) -> QuestionData:
    rate = rng.randint(2, 9)
    return q(f"Juniper earns {rate} gems for each map. If x maps earn y gems, which equation represents this?",
             f"y = {rate}x", f"Each map earns {rate} gems, so y = {rate}x.", "Multiply the number of maps by the rate.",
             [f"y = x + {rate}", f"y = x/{rate}", f"y = {rate} + x/{rate}"])

def _unit_rate_point(rng: random.Random) -> QuestionData:
    rate = rng.randint(2, 9)
    return q("The graph shows maps x and gems y earned at a constant rate. What does point U mean?",
             f"1 map earns {rate} gems", f"U is (1, {rate}): one map earns {rate} gems.",
             "Read x as maps and y as gems.",
             [f"{rate} maps earn 1 gem", f"0 maps earn {rate} gems", f"1 map earns {rate + 1} gems"],
             ("coord", (("O", 0, 0), ("U", 1, rate)), (), 1))

def _commission(rng: random.Random) -> QuestionData:
    sales = rng.choice((100, 200, 300, 400, 500)); rate = rng.choice((5, 10, 15, 20)); base = rng.choice((20, 30, 40, 50))
    commission = sales * rate // 100
    answer = base + commission
    return q(f"Juniper earns ${base} plus {rate}% commission on ${sales} of map sales. Total pay?",
             answer, f"Commission is ${commission}; ${base} + ${commission} = ${answer}.",
             "Find the commission, then add base pay.", [commission, base + sales, answer + rate, answer - 1])

def _percent_error(rng: random.Random) -> QuestionData:
    actual = rng.choice((40, 80, 100, 200)); percent = rng.choice((10, 20, 25, 50))
    difference = actual * percent // 100
    estimate = actual + rng.choice((-difference, difference))
    return q(f"A map estimate is {estimate} meters; the actual distance is {actual} meters. Percent error?",
             f"{percent}%", f"The absolute error is {difference}; {difference} ÷ {actual} × 100 = {percent}%.",
             "Divide the absolute error by the actual distance.",
             [f"{percent + 5}%", f"{percent + 10}%", f"{percent + 20}%"])

# Number system

def _rational_arithmetic(rng: random.Random, kinds: Sequence[str]) -> QuestionData:
    a=rng.randint(2,12); b=rng.randint(2,12); kind=rng.choice(kinds)
    if kind=="add": ans= -a+b; p=f"{fmt_signed(-a)} + {b}"; ex=f"−{a}+{b}={fmt_signed(ans)}"
    elif kind=="sub": ans=-a-b; p=f"{fmt_signed(-a)} − {b}"; ex=f"−{a}−{b}={fmt_signed(ans)}"
    elif kind=="multiply": ans=a*b if rng.random()<.5 else -a*b; p=f"(−{a}) × (−{b})" if ans>0 else f"(−{a}) × {b}"; ex=f"The product is {fmt_signed(ans)}."
    else: ans=Fraction(-a,b); p=f"(−{a}) ÷ {b}"; ex=f"(−{a}) ÷ {b} = {fmt_signed(ans)}"; ans=fmt_fraction(ans)
    if kind!="divide": ans=fmt_signed(ans)
    return q(f"What is {p}?",ans,ex,"Track the sign carefully.",[fmt_signed(a+b),fmt_signed(a-b),fmt_signed(-a+b),fmt_signed(-a-b)])

def _rational_ops(rng: random.Random) -> QuestionData:
    return _rational_arithmetic(rng, ("add", "sub"))

def _rational_products(rng: random.Random) -> QuestionData:
    return _rational_arithmetic(rng, ("multiply", "divide"))

def _rational_problem(rng: random.Random) -> QuestionData:
    start=rng.randint(-15,-2); change=rng.randint(3,12); ans=start-change if rng.random()<.5 else start+change
    action="descends" if ans==start-change else "rises"
    return q(f"Juniper is at {start} steps and {action} {change}. Level?",ans,f"{start} {'−' if action=='descends' else '+'} {change} = {ans}.","Moving down subtracts; moving up adds.",[start+change if action=="descends" else start-change,-start,abs(start),ans+1])

def _decimal_fraction(rng: random.Random) -> QuestionData:
    if rng.randrange(3)==0:
        num=rng.choice((1,2)); answer=f"0.{num*3}{num*3}{num*3}..."
        return q(f"Convert {num}/3 to a repeating decimal.",answer,f"{num} ÷ 3 = {answer}","Keep dividing to find the repeating digit.",[f"0.{num*3}",f"0.{num*3}{num*3}","0.999..." if num==1 else "0.333..."])
    den=rng.choice((2,4,5,8)); num=rng.randint(1,den-1); ans=Fraction(num,den)
    dec=fmt_decimal(ans)
    low=ans-Fraction(1,10) if ans>Fraction(1,10) else ans+Fraction(1,10)
    return q(f"Convert {fmt_fraction(ans)} to a decimal.",dec,f"{ans.numerator} ÷ {ans.denominator} = {dec}.","Divide numerator by denominator.",[fmt_decimal(low),fmt_decimal(ans+Fraction(1,10)),fmt_decimal(ans+Fraction(1,100)),fmt_decimal(Fraction(1,1))])

# Expressions and equations

def _context_expression(rng: random.Random) -> QuestionData:
    percent = rng.choice((5, 10, 15, 20, 25, 30, 40))
    multiplier = fmt_decimal(Fraction(100 + percent, 100))
    increase = fmt_decimal(Fraction(percent, 100))
    return q(f"A lantern costs x gems. After a {percent}% increase, x + {increase}x gives its price. "
             "Which equivalent form shows the total multiplier?",
             f"{multiplier}x", f"x is 1x, so 1x + {increase}x = {multiplier}x; the multiplier includes the original price.",
             "Add the original 1x and the increase.", [f"{increase}x", f"{percent}x", f"{fmt_decimal(Fraction(200 + percent, 100))}x"])

def _interpret_multiplier(rng: random.Random) -> QuestionData:
    percent = rng.choice((5, 10, 15, 20, 25, 30, 40))
    multiplier = fmt_decimal(Fraction(100 + percent, 100))
    return q(f"A lantern costs x gems. What does {multiplier}x represent after a {percent}% increase?",
             "Original price plus the increase", f"{multiplier}x combines 100% of x and {percent}% of x.",
             "The multiplier is greater than 1, so it includes the original price.",
             ["Only the increase", "The original price minus the increase", "The original price with no change"])

def _rational_journey(rng: random.Random) -> QuestionData:
    start = Fraction(-2 * rng.randint(2, 10) - 1, 2)
    rise = Fraction(rng.choice((1, 3, 5, 7)), 4)
    drop = Fraction(rng.randint(1, 5), 2)
    answer = start + rise - drop
    return q(f"Juniper starts at {fmt_decimal(start)} meters relative to sea level, rises {fmt_fraction(rise)} meter, "
             f"then descends {fmt_fraction(drop)} meter. Final elevation in meters?",
             fmt_decimal(answer), f"{fmt_decimal(start)} + {fmt_fraction(rise)} − {fmt_fraction(drop)} = {fmt_decimal(answer)} meters.",
             "Use decimals or a common denominator; rising adds and descending subtracts.",
             [fmt_decimal(start - rise - drop), fmt_decimal(start + rise + drop), fmt_decimal(start - rise + drop)])

def _rational_estimate(rng: random.Random) -> QuestionData:
    start = rng.randint(3, 12); rise = rng.randint(1, 3); drop = rng.randint(1, 3)
    result = Fraction(-2 * start - 1, 2) + Fraction(4 * rise + 1, 4) - drop
    lower = math.floor(result)
    answer = f"between {lower} and {lower + 1}"
    return q(f"A lift starts at −{start}.5 meters, rises {rise} 1/4 meters, then drops {drop} meters. "
             "Which interval contains the final elevation?",
             answer, f"The final elevation is {fmt_decimal(result)} meters, {answer}.",
             "Estimate the signed changes, then check the nearest integers.",
             [f"between {lower - 2} and {lower - 1}", f"between {lower - 1} and {lower}",
              f"between {lower + 1} and {lower + 2}"])

def _linear_expression(rng: random.Random) -> QuestionData:
    a,b=rng.randint(2,6),rng.randint(2,6); c=rng.randint(-8,8)
    ans=f"{a+b}x" if c==0 else (f"{a+b}x + {c}" if c>0 else f"{a+b}x − {abs(c)}")
    coeff=a+b
    product=a*b if a*b!=coeff else a*b+1
    return q(f"Simplify {a}x + {b}x {('+' if c>=0 else '−')} {abs(c)}.",ans,f"Combine {a}x and {b}x, keep {c}.","Combine like terms.",[f"{product}x",f"{coeff}x²",f"{term(a)}{const(b+c)}",f"{term(coeff+1)}{const(c)}"])

def _expand(rng: random.Random) -> QuestionData:
    a,b,c=rng.randint(2,6),rng.randint(2,8),rng.randint(-5,5)
    ans=f"{term(a*b)}{const(a*c)}"; inner=f"{term(b)}{const(c)}"
    return q(f"Expand {a}({inner}).",ans,f"Multiply {a} by both terms: {ans}.","Distribute the factor.",[f"{term(a*b+i)}{const(a*c)}" for i in (1,2,3,4)])

def _factor(rng: random.Random) -> QuestionData:
    g=rng.randint(2,6); a=rng.randint(2,8); b=rng.choice([n for n in range(1,10) if math.gcd(a,n)==1])
    ans=f"{g}({a}x + {b})"
    return q(f"Factor {g*a}x + {g*b}.",ans,f"The GCF is {g}: {ans}.","Factor out the greatest common factor.",[f"{g*a*b}x",f"{g}({a}x − {b})",f"{g*a}({a}x+{b})",f"{g}({a+b}x)"])

def _equation(rng: random.Random) -> QuestionData:
    p=rng.randint(2,8); constant=rng.randint(-9,9); x=rng.randint(-8,8); c=p*x+constant
    ans=x
    inner=f"{p}x {'+' if constant>=0 else '−'} {abs(constant)}"
    return q(f"Solve {inner} = {c}.",ans,f"Undo {constant}: x = ({c}−{constant})/{p} = {x}.","Undo addition first, then multiplication.",[ -x if x else 1,x+1,x-1,(c+p)//p])

def _paren_equation(rng: random.Random) -> QuestionData:
    coefficient=rng.randint(2,6); constant=rng.randint(1,8); x=rng.randint(-5,8); c=coefficient*(x+constant)
    return q(f"Solve {coefficient}(x + {constant}) = {c}.",x,f"Divide by {coefficient}: x + {constant} = {c//coefficient}; x = {x}.","Undo parentheses by dividing first.",[ -x if x else 1,x+1,x-1,c//coefficient+constant])

def _inequality(rng: random.Random) -> QuestionData:
    coefficient=rng.randint(2,6); constant=rng.randint(-8,8); right=rng.randint(-10,10); threshold=right-constant
    ans=f"x > {threshold//coefficient}" if threshold%coefficient==0 else f"x > {fmt_fraction(Fraction(threshold,coefficient))}"
    return q(f"Solve {coefficient}x {'+' if constant>=0 else '−'} {abs(constant)} > {right}.",ans,f"{coefficient}x > {right-constant}; divide by {coefficient}: {ans}.","Keep the inequality sign when dividing positively.",[f"x < {threshold//coefficient}",f"x ≥ {threshold//coefficient}",f"x ≤ {threshold//coefficient}",f"x = {threshold//coefficient}"])

# Geometry

def _scale(rng: random.Random) -> QuestionData:
    scale=rng.randint(2,5); l=rng.randint(3,8); w=rng.randint(2,6); ans=(l*scale,w*scale)
    return q(f"Scale {l}×{w} cm by factor {scale}. New dimensions?",f"{ans[0]}×{ans[1]} cm",f"Multiply both sides: {l*scale}×{w*scale} cm.","Scale length and width equally.",[f"{l+scale}×{w+scale} cm",f"{l*scale}×{w} cm",f"{l}×{w*scale} cm",f"{ans[0]+1}×{ans[1]} cm"])

def _triangle_construct(rng: random.Random) -> QuestionData:
    a,b=rng.randint(3,8),rng.randint(3,8); answer=a+b-1
    return q(f"Juniper needs a triangle with sides {a}, {b}, and x. Which x works?",answer,
             f"{a} + {b} > {answer}, and the other side sums also exceed the third side.",
             "The sum of any two sides must exceed the third.",[a+b,a+b+1,a+b+2])


def _cross_section(rng: random.Random) -> FixedQuestionData:
    cases=(("cube cut parallel to a face", "square"),("cylinder cut parallel to its circular base", "circle"),("cone cut through its tip and the center of its base", "triangle"))
    desc,shape=rng.choice(cases)
    return pick(f"What is the cross section of a {desc}?",shape,[x for x in ("square","circle","triangle","hexagon") if x!=shape],f"This cut makes a {shape}.","Imagine the flat face made by the cut.")

def _circle(rng: random.Random) -> QuestionData:
    r=rng.randint(2,10); kind=rng.choice(("area","circumference")); ans=f"{r*r}π" if kind=="area" else f"{2*r}π"
    return q(f"A temple wheel radius {r}. {kind.title()} with π?",ans,f"Use πr² or 2πr: {ans}.","Area: πr²; circumference: 2πr.",[f"{2*r}π" if kind=="area" else f"{r*r}π",f"{r}π",f"{r*r+1}π",f"{2*r+2}π"],("circle",r))

def _angles(rng: random.Random) -> QuestionData:
    kind=rng.choice(("supplementary","complementary","vertical","transversal")); known=rng.randint(30,150) if kind=="supplementary" else rng.randint(20,70) if kind=="complementary" else rng.randint(20,160) if kind=="vertical" else rng.randint(30,150); ans=180-known if kind=="supplementary" else 90-known if kind=="complementary" else known
    if ans<0: ans=known
    if kind=="transversal": ans=known
    return q(f"Find x in a {kind} angle pair with a {known}° angle.",f"{ans}°",f"The relationship gives x = {ans}°.","Use supplementary 180°, complementary 90°, or equal vertical angles.",[f"{180-ans}°",f"{ans+10}°",f"{ans-10}°",f"{90-ans if 90-ans>0 else ans+20}°"],("angle_pair",kind,known))

def _prism(rng: random.Random) -> QuestionData:
    l,w,h=rng.randint(2,8),rng.randint(2,8),rng.randint(2,8); kind=rng.choice(("volume","surface area")); ans=l*w*h if kind=="volume" else 2*(l*w+l*h+w*h)
    p=f"A {l}×{w}×{h} prism. Find {kind}."; ex=f"{('length × width × height' if kind=='volume' else 'sum of 6 face areas')} = {ans}."
    return q(p,ans,ex,"Use V=lwh or add 6 face areas.",[l*w*h+1 if kind=="surface area" else l*w*h//2,2*(l*w+l*h+w*h)+2 if kind=="volume" else l*w*h,l+w+h,abs(l*w-l*h)],("box",l,w,h))

def _composite_area(rng: random.Random) -> QuestionData:
    w1 = rng.randint(4, 9); h1 = rng.randint(2, 5); w2 = rng.randint(2, w1 - 1); h2 = rng.randint(1, 4)
    area = w1 * h1 + w2 * h2
    return q(f"A temple floor is made from two nonoverlapping rectangles: {w1} by {h1} meters and "
             f"{w2} by {h2} meters. Total area in square meters?",
             area, f"Add rectangle areas: {w1} × {h1} + {w2} × {h2} = {area}.",
             "Find each rectangle's area before adding.", [w1*h1, w2*h2, (w1+w2)*(h1+h2), area+1])

def _composite_volume(rng: random.Random) -> QuestionData:
    length = rng.randint(2, 7); width = rng.randint(2, 7); h1 = rng.randint(2, 6); h2 = rng.randint(1, 5)
    volume = length * width * (h1 + h2)
    return q(f"A tower has two nonoverlapping rectangular prisms, each {length} by {width} meters at the base. "
             f"Their heights are {h1} and {h2} meters. Total volume in cubic meters?",
             volume, f"Add the two volumes: {length} × {width} × ({h1} + {h2}) = {volume}.",
             "Add the volumes of the two prisms.", [length*width*h1, length*width*h2, volume+length, volume+1])

# Statistics and probability

def _sampling(rng: random.Random) -> FixedQuestionData:
    pop=rng.choice(("temple visitors","lava-hill students","mapmakers"))
    return pick(f"Which is the best random sample of {pop}?","Randomly chosen",["Juniper's friends","First volunteers","At one statue"],"Random selection gives each member a fair chance.","Avoid one convenient group.")

def _population(rng: random.Random) -> FixedQuestionData:
    a=rng.sample(range(2,10),4); b=rng.sample(range(2,10),4); ma=Fraction(sum(a),4); mb=Fraction(sum(b),4); ans="Team A" if ma>mb else "Team B"
    if ma==mb: ans="Equal means"
    others=[o for o in ("Team A","Team B","Equal means","Not enough data") if o!=ans][:3]
    return pick(f"Team A: {', '.join(map(str,a))}. Team B: {', '.join(map(str,b))}. Which has the greater mean, or are they equal?",ans,others,f"Compare means {fmt_decimal(ma)} and {fmt_decimal(mb)}.","Add, then divide by 4.")

def _mad(rng: random.Random) -> QuestionData:
    a=rng.randint(2,6); b=rng.randint(1,a-1); mean=rng.randint(a+1,15)
    vals=[mean-a,mean-b,mean+b,mean+a]; rng.shuffle(vals)
    mad=Fraction(a+b,2); ans=fmt_decimal(mad)
    return q(f"Find MAD for {', '.join(map(str,vals))}.",ans,
             f"Mean = {mean}; distances {a}, {b}, {b}, {a} average {ans}.","Find average absolute distance from the mean.",
             [fmt_decimal(mad+1),fmt_decimal(mad+Fraction(1,2)),str(mean),str(2*a)])

def _probability(rng: random.Random) -> QuestionData:
    red=rng.randint(1,7); blue=rng.randint(1,7); total=red+blue
    ans=Fraction(red,total)
    return q(f"A bag has {red} red and {blue} blue gems. P(red)?",fmt_fraction(ans),f"{red} favorable out of {total}: {fmt_fraction(ans)}.","Favorable outcomes ÷ total outcomes.",["1/3","1/4","2/3","3/4"],("gems",red,blue,0))

def _compound(rng: random.Random) -> QuestionData:
    a=rng.randint(2,5); b=rng.randint(2,5); total=a*b
    return q(f"Two spinners have {a} and {b} equal sections. How many ordered outcomes?",total,f"{a} × {b} = {total} outcomes.","Use a sample-space table or product.",[a+b,a*b+a,a*b-b,a+b+1])

def _experimental(rng: random.Random) -> QuestionData:
    trials=rng.randint(20,40); hits=rng.randint(5,trials); ans=Fraction(hits,trials)
    distractors=[Fraction(trials-hits,trials),Fraction(trials,hits),Fraction(hits-1,trials),Fraction(hits,trials+1),Fraction(hits+1,trials)]
    return q(f"Juniper hits the target {hits} times in {trials} tries. Experimental probability?",fmt_fraction(ans),
             f"{hits} hits out of {trials} tries: {fmt_fraction(ans)}.","Use actual trials: hits ÷ tries.",
             [fmt_fraction(value) for value in distractors])

def _sample_estimate(rng: random.Random) -> QuestionData:
    sample = rng.choice((10, 20, 25)); favorable = rng.randint(1, sample - 1)
    population = sample * rng.randint(4, 12)
    estimate = favorable * population // sample
    return q(f"A random sample of {sample} temple visitors includes {favorable} who prefer lanterns. "
             f"Estimate how many of {population} visitors prefer lanterns.",
             estimate, f"Use the sample proportion: {favorable}/{sample} × {population} = {estimate}.",
             "Scale the sample proportion to the population.", [favorable, population-estimate, estimate+1, estimate+sample])

def _sample_variation(rng: random.Random) -> QuestionData:
    low = rng.randint(10, 30); middle = low + rng.randint(1, 5); high = middle + rng.randint(1, 5)
    values = (middle, high, low)
    return q(f"Three same-size random samples estimate {values[0]}, {values[1]}, and {values[2]} percent of visitors "
             "prefer lanterns. What is the range of these estimates in percentage points?",
             high-low, f"The estimates vary from {low}% to {high}%, a range of {high-low} percentage points.",
             "Subtract the smallest estimate from the largest.", [high, middle-low, high-middle, high-low+1])

def _center_difference(rng: random.Random) -> QuestionData:
    mad = rng.randint(1, 5); multiples = rng.randint(2, 6); first = rng.randint(10, 30); second = first + mad*multiples
    return q(f"Two random samples of map lengths have means {first} and {second} cm and both have MAD {mad} cm. "
             "The difference between their means is how many MADs?",
             multiples, f"The means differ by {second-first} cm; {second-first} ÷ {mad} = {multiples} MADs.",
             "Divide the difference in means by the shared MAD.", [second-first, multiples+1, multiples+2, mad])

def _population_inference(rng: random.Random) -> QuestionData:
    mad = rng.randint(1, 4); low = rng.randint(10, 25); high = low + rng.randint(3, 6)*mad
    high_team = rng.choice(("A", "B")); a, b = (high, low) if high_team == "A" else (low, high)
    other = "B" if high_team == "A" else "A"
    return q(f"Random samples of 30 route times from teams A and B have means {a} and {b} minutes; "
             f"both MADs are {mad} minutes. What is a cautious inference?",
             f"Samples suggest team {high_team} has longer average times",
             f"Team {high_team}'s mean is {high-low} minutes higher, several MADs. Samples suggest, not prove, a population difference.",
             "Compare the difference in sample means with their variability; avoid guarantees.",
             [f"Every route for team {high_team} is longer", f"Team {other} definitely has the longer average",
              "The samples prove both population averages are equal"])

def _uniform_model(rng: random.Random) -> QuestionData:
    sections = rng.randint(3, 8); trials = sections * rng.randint(4, 15)
    expected = trials // sections
    observed = expected + 1
    return q(f"A fair spinner has {sections} equal sections, one star. In {trials} spins, a star appears {observed} times. "
             "How many stars does the uniform model predict on average?",
             expected, f"P(star) = 1/{sections}; {trials} × 1/{sections} = {expected}. "
             f"The observed {observed} can differ because of chance.",
             "Use the model probability, not the observed count.", [observed, sections, expected+1, expected+2])

def _model_comparison(rng: random.Random) -> QuestionData:
    sections = rng.randint(3, 8); trials = sections * rng.randint(4, 15)
    expected = trials // sections; observed = expected + rng.choice((-3, -2, -1, 1, 2, 3))
    difference = abs(observed-expected)
    return q(f"A fair spinner has {sections} equal sections, one star. In {trials} spins, a star appears {observed} times. "
             "How far is the observed count from the model's expected count?",
             difference, f"The model expects {trials} ÷ {sections} = {expected}; "
             f"the observed count differs by {difference}. Chance can produce a difference.",
             "Find the expected count, then the absolute difference.", [expected, observed, difference+1, difference+2])

def _nonuniform_model(rng: random.Random) -> QuestionData:
    red, blue, green = rng.sample(range(2, 10), 3); total = red+blue+green
    answer = f"red {red}/{total}, blue {blue}/{total}, green {green}/{total}"
    return q(f"Juniper records {red} red, {blue} blue, and {green} green results. "
             "Which probability model uses all these observed frequencies?",
             answer, f"There are {total} observations; divide each color's count by {total}.",
             "Use each count over the same total.", [f"red {red}/{total+1}, blue {blue}/{total+1}, green {green}/{total+1}",
              f"red {blue}/{total}, blue {green}/{total}, green {red}/{total}",
              "red 1/3, blue 1/3, green 1/3", f"red {red}/{total+2}, blue {blue}/{total+2}, green {green}/{total+2}"])

def _frequency_prediction(rng: random.Random) -> QuestionData:
    red, blue, green = rng.sample(range(2, 10), 3); total = red+blue+green; factor = rng.randint(2, 6)
    prediction = red*factor
    return q(f"A model uses {red} red, {blue} blue, and {green} green results from {total} trials. "
             f"Using this model, how many red results are expected in {total*factor} new trials?",
             prediction, f"P(red) = {red}/{total}; {total*factor} × {red}/{total} = {prediction}.",
             "Multiply the model's red probability by the new number of trials.",
             [red, blue*factor, green*factor, prediction+1])

def _compound_probability(rng: random.Random) -> QuestionData:
    first = rng.randint(2, 6); second = rng.randint(2, 6); total = first*second
    answer = Fraction(1, total)
    return q(f"Two independent fair spinners have {first} and {second} equal numbered sections. "
             "What is the probability both land on 1?",
             fmt_fraction(answer), f"Only (1, 1) is favorable out of {first} × {second} = {total} ordered outcomes.",
             "Count the favorable ordered pair over all ordered pairs.",
             [fmt_fraction(Fraction(1, first)), fmt_fraction(Fraction(1, second)),
              fmt_fraction(Fraction(2, total)), fmt_fraction(Fraction(1, total+1)),
              fmt_fraction(Fraction(1, total+2))])

def _compound_sample_space(rng: random.Random) -> QuestionData:
    second = rng.randint(2, 5); missing_first = rng.randint(1, 2); missing_second = rng.randint(1, second)
    remaining = [(a, b) for a in range(1, 3) for b in range(1, second+1)
                 if (a, b) != (missing_first, missing_second)]
    listed = ", ".join(f"({a},{b})" for a, b in remaining)
    answer = f"({missing_first},{missing_second})"
    return q(f"Spinners 1–2 and 1–{second}. Complete the ordered sample space: {listed}.",
             answer, f"The full list pairs each first-spinner result with each second-spinner result; {answer} is missing.",
             "List each possible second result for each first result.",
             [f"({a},{b})" for a, b in remaining])

def _simulation_design(rng: random.Random) -> QuestionData:
    first = rng.randint(2, 6); second = rng.randint(2, 6)
    return q(f"To simulate independent fair spinners numbered 1–{first} and 1–{second}, which method works?",
             f"Choose 1–{first} and 1–{second} independently and uniformly",
             "Independent uniform draws give every ordered pair the same chance.",
             "Each spinner needs a separate equally likely draw.",
             [f"Always choose 1 for the first spinner",
              f"Choose 1–{first} and always choose 1 for the second",
              "Use only outcomes where both numbers are equal"])

def _compound_simulation(rng: random.Random) -> QuestionData:
    trials = rng.randint(20, 80); hits = rng.randint(1, trials-1)
    answer = Fraction(hits, trials)
    return q(f"A simulation of two independent spinners is run {trials} times; both land on 1 in {hits} trials. "
             "What experimental probability does the simulation estimate?",
             fmt_fraction(answer), f"Both landed on 1 in {hits} of {trials} trials, so the estimate is {fmt_fraction(answer)}.",
             "Use compound-event successes divided by simulated trials.",
             [fmt_fraction(Fraction(trials-hits, trials)), fmt_fraction(Fraction(hits, trials+1)),
              fmt_fraction(Fraction(hits+1, trials)), fmt_fraction(Fraction(1, trials))])

SKILLS=(
Skill("Fraction Unit Rate","7.RP.A.1",_fraction_unit_rate),Skill("Proportional Relationships","7.RP.A.2",_proportion),Skill("Constant Of Proportionality","7.RP.A.2",_constant),Skill("Tax And Tip","7.RP.A.3",_tax_tip),Skill("Markup And Discount","7.RP.A.3",_markup_discount),Skill("Percent Change","7.RP.A.3",_percent_change),Skill("Simple Interest","7.RP.A.3",_simple_interest),
Skill("Add And Subtract Rationals","7.NS.A.1",_rational_ops),Skill("Multiply Divide Rationals","7.NS.A.2",_rational_products),Skill("Real-World Rational Numbers","7.NS.A.3",_rational_problem),Skill("Fraction To Decimal","7.NS.A.2",_decimal_fraction),
Skill("Combine Linear Expressions","7.EE.A.1",_linear_expression),Skill("Expand Expressions","7.EE.A.1",_expand),Skill("Factor Expressions","7.EE.A.1",_factor),Skill("Solve Two-Step Equations","7.EE.B.4",_equation),Skill("Solve Equations With Groups","7.EE.B.4",_paren_equation),Skill("Solve Inequalities","7.EE.B.4",_inequality),
Skill("Scale Drawings","7.G.A.1",_scale),Skill("Triangle Conditions","7.G.A.2",_triangle_construct),Skill("Cross Sections","7.G.A.3",_cross_section),Skill("Circle Measurements","7.G.B.4",_circle),Skill("Angle Pairs","7.G.B.5",_angles),Skill("Prism Volume Surface Area","7.G.B.6",_prism),
Skill("Random Sampling","7.SP.A.1",_sampling),Skill("Compare Populations","7.SP.B.3",_population),Skill("Mean Absolute Deviation","7.SP.B.3",_mad),Skill("Basic Probability","7.SP.C.5",_probability),Skill("Compound Outcomes","7.SP.C.8",_compound),Skill("Experimental Probability","7.SP.C.6",_experimental),
Skill("Test Proportional Table","7.RP.A.2a",_test_proportion),Skill("Rate Equations","7.RP.A.2c",_rate_equation),Skill("Unit Rate Point","7.RP.A.2d",_unit_rate_point),
Skill("Commission","7.RP.A.3",_commission),Skill("Percent Error","7.RP.A.3",_percent_error),
Skill("Context Expressions","7.EE.A.2",_context_expression),Skill("Interpret Percent Multiplier","7.EE.A.2",_interpret_multiplier),
Skill("Rational Journey","7.EE.B.3",_rational_journey),
Skill("Estimate Rational Journey","7.EE.B.3",_rational_estimate),
Skill("Composite Floor Area","7.G.B.6",_composite_area),Skill("Composite Tower Volume","7.G.B.6",_composite_volume),
Skill("Sample Population Estimate","7.SP.A.2",_sample_estimate),Skill("Sample Estimate Variation","7.SP.A.2",_sample_variation),
Skill("Compare Centers To MAD","7.SP.B.3",_center_difference),Skill("Population Inference","7.SP.B.4",_population_inference),
Skill("Uniform Probability Model","7.SP.C.7a",_uniform_model),Skill("Compare Model And Results","7.SP.C.7a",_model_comparison),
Skill("Frequency Probability Model","7.SP.C.7b",_nonuniform_model),Skill("Frequency Model Prediction","7.SP.C.7b",_frequency_prediction),
Skill("Compound Event Probability","7.SP.C.8a",_compound_probability),Skill("Complete Sample Space","7.SP.C.8b",_compound_sample_space),
Skill("Design Compound Simulation","7.SP.C.8c",_simulation_design),Skill("Compound Simulation Results","7.SP.C.8c",_compound_simulation)
)