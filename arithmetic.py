"""Recognize complete arithmetic questions and compute them without model inference."""
from decimal import Decimal, localcontext
from fractions import Fraction
import re


UNITS = {word: n for n, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen".split()
)}
TENS = {word: n * 10 for n, word in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(), 2
)}
SCALES = {"thousand": 1000, "million": 1000000, "billion": 1000000000}
OPERATORS = {
    "times": "*", "x": "*", "multiplied by": "*", "multiply by": "*",
    "divided by": "/", "over": "/", "plus": "+",
    "to the power of": "^", "percent of": "%", "% of": "%",
}
PREFIX = re.compile(
    r"^(?:(?:hey |hi )?lyra[, ]+|please |(?:can|could|would) you |"
    r"tell me |(?:what is|what's|what does|how much is|calculate|compute|"
    r"work out|solve|evaluate)\s+)+"
)
TOKEN = re.compile(r"\d+(?:\.\d+)?|\.\d+|[a-z]+|[+*/()^%-]")


def number(tokens, index):
    """Consume a decimal literal or an English number, returning the next index."""
    first = tokens[index]
    if first[0].isdigit() or first.startswith("."):
        return Fraction(first), index + 1
    total = group = 0
    scale = float("inf")
    start = index
    while index < len(tokens):
        word = tokens[index]
        if word in TENS and group % 100 == 0:
            group += TENS[word]
        elif word in UNITS and (group % 100 == 0 or
                                group % 100 >= 20 and group % 10 == 0 and UNITS[word] < 10):
            group += UNITS[word]
        elif word == "hundred" and 0 < group < 10:
            group *= 100
        elif word in SCALES and group and SCALES[word] < scale:
            scale = SCALES[word]
            total += group * scale
            group = 0
        elif word == "and" and index > start and tokens[index - 1] in {"hundred", *SCALES}:
            pass
        else:
            break
        index += 1
    if index == start:
        raise ValueError
    value = Fraction(total + group)
    if index < len(tokens) and tokens[index] == "point":
        index += 1
        digits = ""
        while index < len(tokens) and tokens[index] in UNITS and UNITS[tokens[index]] < 10:
            digits += str(UNITS[tokens[index]])
            index += 1
        if not digits:
            raise ValueError
        value += Fraction("0." + digits)
    return value, index


def expression(tokens, index=0, minimum=0):
    """Evaluate only the supported operators, respecting precedence and grouping."""
    token = tokens[index]
    if token in {"-", "+"}:
        value, index = expression(tokens, index + 1, 3)
        if token == "-":
            value = -value
    elif token == "(":
        value, index = expression(tokens, index + 1)
        if tokens[index] != ")":
            raise ValueError
        index += 1
    else:
        value, index = number(tokens, index)
    precedence = {"+": 1, "-": 1, "*": 2, "/": 2, "%": 2, "^": 3}
    while index < len(tokens) and precedence.get(tokens[index], -1) >= minimum:
        op = tokens[index]
        right, index = expression(tokens, index + 1, precedence[op] + (op != "^"))
        if op == "+":
            value += right
        elif op == "-":
            value -= right
        elif op == "*":
            value *= right
        elif op == "/":
            value /= right
        elif op == "%":
            value = value * right / 100
        else:
            if right.denominator != 1 or abs(right) > 100:
                raise OverflowError
            value **= int(right)
        if max(value.numerator.bit_length(), value.denominator.bit_length()) > 1024:
            raise OverflowError
    return value, index


def calculate(question):
    text = question.casefold().strip().rstrip("?!., ")
    text = PREFIX.sub("", text)
    text = re.sub(r"[, ]+(?:please|equals?|equal to|give|make|lyra)$", "", text).rstrip(" =")
    pair = re.fullmatch(r"(?:the )?(product|sum) of (.+?) and (.+)", text)
    if pair:
        op = "*" if pair[1] == "product" else "+"
        text = f"({pair[2]}) {op} ({pair[3]})"
    text = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", text)
    text = text.translate(str.maketrans({"×": "*", "÷": "/", "−": "-", "–": "-"}))
    text = re.sub(r"\b(" + "|".join(TENS) + r")-([a-z]+)\b", r"\1 \2", text)
    text = re.sub(r"\b(?:negative|minus)\b", "-", text)
    for word, symbol in OPERATORS.items():
        text = re.sub(r"(?<![a-z])" + word + r"(?![a-z])", symbol, text)
    text = re.sub(r"\bsquared\b", "^2", text)
    text = re.sub(r"\bcubed\b", "^3", text)
    if not re.search(r"[+*/^%-]", text) or len(text) > 240:
        return None
    if "%" in text and not re.fullmatch(r"[\d.a-z ]+%[\d.a-z ]+", text):
        return None
    tokens = TOKEN.findall(text)
    if "".join(tokens) != re.sub(r"\s+", "", text) or len(tokens) > 64:
        return None
    if any(t.isalpha() and t not in UNITS and t not in TENS and t not in SCALES
           and t not in {"and", "hundred", "point"} for t in tokens):
        return None
    try:
        value, end = expression(tokens)
        if end != len(tokens):
            return None
    except (ValueError, IndexError):
        return None
    except ZeroDivisionError:
        return "Division by zero is undefined."
    except OverflowError:
        return "That calculation exceeds my supported range."
    if value.denominator == 1:
        return f"The answer is {value.numerator}."
    with localcontext() as context:
        context.prec = 16
        decimal = Decimal(value.numerator) / Decimal(value.denominator)
        if Fraction(decimal) == value:
            return f"The answer is {decimal:f}."
        return f"The answer is approximately {decimal:.10g}."
