"""Small, exact local calculator. Only parse expressions in the supported grammar."""
import ast
import re
import math
import statistics
from fractions import Fraction


def display(n):
    """Keep repeating decimals as fractions and render terminating decimals exactly."""
    d = n.denominator
    for factor in (2, 5):
        while d % factor == 0:
            d //= factor
    if d != 1:
        return str(n)
    integer, rest = divmod(abs(n.numerator), n.denominator)
    text = ("-" if n < 0 else "") + str(integer)
    if rest:
        text += "."
    while rest:
        digit, rest = divmod(rest * 10, n.denominator)
        text += str(digit)
    return text


def linear(source, variable):
    """Return a,b for a*x + b. No evaluation of Python code."""
    source = re.sub(r"(?<=\d)(?=x|\()", "*", source.strip())
    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return Fraction(0), Fraction(ast.get_source_segment(source, node))
        if variable and isinstance(node, ast.Name) and node.id == "x":
            return Fraction(1), Fraction(0)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            a, b = visit(node.operand)
            return (-a, -b) if isinstance(node.op, ast.USub) else (a, b)
        if not isinstance(node, ast.BinOp):
            raise ValueError("Unsupported expression.")
        a, b = visit(node.left)
        c, d = visit(node.right)
        op = node.op
        if isinstance(op, ast.Add):
            result = a+c, b+d
        elif isinstance(op, ast.Sub):
            result = a-c, b-d
        elif isinstance(op, ast.Mult) and not (a and c):
            result = a*d+b*c, b*d
        elif isinstance(op, ast.Div) and not c:
            result = a/d, b/d
        elif isinstance(op, ast.Mod) and not (a or c):
            result = Fraction(0), b % d
        elif isinstance(op, ast.Pow) and not (a or c):
            if d.denominator != 1 or abs(d) > 100:
                raise ValueError("Use a whole-number exponent between −100 and 100.")
            result = Fraction(0), b ** int(d)
        else:
            raise ValueError("Use arithmetic or a linear equation in x.")
        if any(max(abs(n.numerator), n.denominator) > 10**100 for n in result):
            raise ValueError("Result exceeds calculator limit.")
        return result
    return visit(ast.parse(source, mode="eval").body)


def prices(question):
    # Require both item names, the direction of the comparison and the target.
    item = r"(?:(?:a|an|the) )?([a-z]+)"
    cost = r"(₹|\$|£|€|rs\.? )?(\d+(?:\.\d+)?)\s*(rupees?|dollars?|pounds?|euros?)?"
    match = re.fullmatch(
        item + " and " + item + r" (?:together )?costs? " + cost +
        r"(?: in total| together| altogether)?[.,] " + item +
        " costs? " + cost + r" (more|less) than " + item +
        r"[.,] (?:how much does " + item + r" cost|what is the (?:cost|price) of " + item +
        r")(?:\?|\.|$)(?: answer in one sentence\.?)?", question)
    if not match:
        return
    first, second, sign, total, unit, left, sign2, gap, unit2, relation, right, ask, alt = match.groups()
    target = ask or alt
    if first == second or {first, second} != {left, right} or target not in {left, right}:
        return
    if (sign, unit) != (sign2, unit2):
        return
    total, gap = Fraction(total), Fraction(gap)
    if total < gap:
        return "Those prices would require a negative cost. Please check the total and difference."
    low = (total-gap)/2
    high = low+gap
    value = high if (target == left) == (relation == "more") else low
    return (f"The {target} costs {sign or ''}{display(value)}" + (f" {unit}" if unit else "") +
            f". Check — {display(low)} + {display(high)} = {display(total)}"
            f" and {display(high)} − {display(low)} = {display(gap)}.")


def extended(expr):
    decimal = r"(-?\d+(?:\.\d+)?)"
    match = re.fullmatch(r"(?:the )?(mean|average|median|sum|range|minimum|maximum) (?:of )?([\d., \-]+)",expr)
    if match:
        values = [Fraction(x.strip()) for x in match[2].split(",")]
        operation = {"mean":statistics.mean,"average":statistics.mean,"sum":sum,
                     "median":statistics.median,"minimum":min,"maximum":max,
                     "range":lambda xs:max(xs)-min(xs)}[match[1]]
        return display(operation(values))
    match = re.fullmatch(r"(?:the )?(?:square root of |sqrt\()"+decimal+r"\)?",expr)
    if match:
        value = Fraction(match[1])
        if value < 0:
            return "No real square root."
        n,d = math.isqrt(value.numerator), math.isqrt(value.denominator)
        return display(Fraction(n,d)) if n*n==value.numerator and d*d==value.denominator else f"≈ {math.sqrt(value):.12g}"
    match = re.fullmatch(r"(?:convert )?"+decimal+r"\s*°?([a-z]+) (?:to|in) °?([a-z]+)",expr)
    if match:
        value,unit,target=Fraction(match[1]),match[2],match[3]
        if {unit,target} <= {"c","f","k"}:
            c = {"c":value,"f":(value-32)*5/9,"k":value-Fraction("273.15")}[unit]
            if c < Fraction("-273.15"):
                return "That temperature is below absolute zero."
            result={"c":c,"f":c*9/5+32,"k":c+Fraction("273.15")}[target]
            return display(result)+" "+target.upper()
        for units in ({"mm":".001","cm":".01","m":"1","km":"1000","ft":".3048","in":".0254","mi":"1609.344"},
                      {"g":"1","kg":"1000","mg":".001","lb":"453.59237"},
                      {"s":"1","min":"60","h":"3600","days":"86400"}):
            if unit in units and target in units:
                return display(value*Fraction(units[unit])/Fraction(units[target]))+" "+target
    match = re.fullmatch(r"([+-]?\d*)x(?:\^2|²)([+-]\d*x)?([+-]\d+)?=0",expr.replace(" ",""))
    if match:
        def coefficient(text):
            return int(text+"1" if text in ("","+","-") else text)
        a = coefficient(match[1])
        b = coefficient(match[2][:-1]) if match[2] else 0
        c = int(match[3] or 0)
        if a:
            disc=b*b-4*a*c
            if disc<0:
                return f"No real roots. Complex roots are ({-b} ± i√{abs(disc)}) / ({2*a})."
            r=math.isqrt(disc)
            if r*r==disc:
                roots=sorted({Fraction(-b-r,2*a), Fraction(-b+r,2*a)})
                return "x = "+" or ".join(display(v) for v in roots)
            return f"x = ({-b} ± √{disc}) / ({2*a})"


def solve(question):
    q = " ".join(question.casefold().split())
    if len(q) > 400:
        return
    if " cost" in q and " than " in q:
        return prices(q)
    expr = re.sub(r"^(?:please )?(?:what(?:'s| is)|how much is|calculate|evaluate|solve(?: for x)?|find x)\s*:?\s+", "", q).rstrip("?").strip()
    if len(expr)<=120:
        extra = extended(expr)
        if extra:
            return extra
    number = r"(-?\d+(?:\.\d+)?)"
    m = re.fullmatch(number + r"\s*(?:%|percent) of " + number, expr)
    if m:
        return display(Fraction(m[1])*Fraction(m[2])/100)
    m = re.fullmatch(r"(increase|decrease) " + number + r" by " + number + r"\s*(?:%|percent)", expr)
    if m:
        return display(Fraction(m[2])*(1 + (1 if m[1]=="increase" else -1)*Fraction(m[3])/100))
    m = re.fullmatch(number + r" (?:is )?what (?:percent|percentage) of " + number, expr)
    if m:
        return display(100*Fraction(m[1])/Fraction(m[2])) + "%"
    expr = expr.replace("×","*").replace("÷","/").replace("^","**").replace("−","-")
    expr = re.sub(r"(?<=\d)\s*x\s*(?=\d)", "*", expr)
    expr = re.sub(r"(?<=\d)% of ", "/100 * ", expr)
    for word, op in [("plus","+"), ("minus","-"), ("times","*"), ("multiplied by","*"), ("divided by","/")]:
        expr = expr.replace(" "+word+" ",op)
    if len(expr) > 120 or not re.fullmatch(r"[0-9x=+*/%(). \-]+", expr) or not re.search(r"\d",expr):
        return
    if expr.count("=") == 1 and "x" in expr:
        left, right = expr.split("=")
        a, b = linear(left, True)
        c, d = linear(right, True)
        if a == c:
            return "All real x satisfy this equation." if b == d else "No solution."
        x = (d-b)/(a-c)
        return f"x = {display(x)}\n\nCheck — both sides equal {display(a*x+b)}."
    if "x" in expr or "=" in expr:
        return
    return display(linear(expr, False)[1])


def calculate(question):
    try:
        text = solve(question)
    except SyntaxError:
        return None
    except ZeroDivisionError:
        text = "Division by zero is undefined."
    except ValueError as exc:
        if str(exc).startswith(("Invalid literal","Use arithmetic","Unsupported expression")):
            return None
        text = str(exc)
    if text:
        return dict(text=text, chat=True, model="Calculator")
