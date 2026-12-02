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

SKILLS=(
Skill("Fraction Unit Rate","7.RP.A.1",_fraction_unit_rate),Skill("Proportional Relationships","7.RP.A.2",_proportion),Skill("Constant Of Proportionality","7.RP.A.2",_constant),Skill("Tax And Tip","7.RP.A.3",_tax_tip),Skill("Markup And Discount","7.RP.A.3",_markup_discount),Skill("Percent Change","7.RP.A.3",_percent_change),Skill("Simple Interest","7.RP.A.3",_simple_interest),
Skill("Add And Subtract Rationals","7.NS.A.1",_rational_ops),Skill("Multiply Divide Rationals","7.NS.A.2",_rational_products),Skill("Real-World Rational Numbers","7.NS.A.3",_rational_problem),Skill("Fraction To Decimal","7.NS.A.2",_decimal_fraction),
Skill("Combine Linear Expressions","7.EE.A.1",_linear_expression),Skill("Expand Expressions","7.EE.A.1",_expand),Skill("Factor Expressions","7.EE.A.1",_factor),Skill("Solve Two-Step Equations","7.EE.B.4",_equation),Skill("Solve Equations With Groups","7.EE.B.4",_paren_equation),Skill("Solve Inequalities","7.EE.B.4",_inequality),
Skill("Scale Drawings","7.G.A.1",_scale),Skill("Triangle Conditions","7.G.A.2",_triangle_construct),Skill("Cross Sections","7.G.A.3",_cross_section),Skill("Circle Measurements","7.G.B.4",_circle),Skill("Angle Pairs","7.G.B.5",_angles),Skill("Prism Volume Surface Area","7.G.B.6",_prism),
Skill("Random Sampling","7.SP.A.1",_sampling),Skill("Compare Populations","7.SP.B.3",_population),Skill("Mean Absolute Deviation","7.SP.B.3",_mad),Skill("Basic Probability","7.SP.C.5",_probability),Skill("Compound Outcomes","7.SP.C.8",_compound),Skill("Experimental Probability","7.SP.C.6",_experimental)
)