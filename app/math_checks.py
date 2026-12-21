"""Bounded exact checks for explicit equalities in generated teaching steps."""

import ast
import itertools
import math
import re
from fractions import Fraction as F

# Attribute, call, subscript and other Python syntax is never evaluated.
# Each expression reduces to a*x+b with a single optional variable.
SUPER = "⁰¹²³⁴⁵⁶⁷⁸⁹⁻"
SCALE = {
    "m": ("length", F(1)),
    "km": ("length", F(1000)),
    "cm": ("length", F(1, 100)),
    "mm": ("length", F(1, 1000)),
    "s": ("time", F(1)),
    "min": ("time", F(60)),
    "h": ("time", F(3600)),
    "ms": ("time", F(1, 1000)),
    "m/s": ("speed", F(1)),
    "m/s^2": ("acceleration", F(1)),
    "cm/s^2": ("acceleration", F(1, 100)),
    "mm/s^2": ("acceleration", F(1, 1000)),
    "kg*m/s^2": ("force", F(1)),
    "N*m": ("energy", F(1)),
    "J/s": ("power", F(1)),
    "W": ("power", F(1)),
    "kW": ("power", F(1000)),
    "Pa": ("pressure", F(1)),
    "kPa": ("pressure", F(1000)),
    "N/m^2": ("pressure", F(1)),
    "Hz": ("frequency", F(1)),
    "kHz": ("frequency", F(1000)),
    "km/h": ("speed", F(5, 18)),
    "kg": ("mass", F(1)),
    "g": ("mass", F(1, 1000)),
    "mg": ("mass", F(1, 1000000)),
    "J": ("energy", F(1)),
    "kJ": ("energy", F(1000)),
    "N": ("force", F(1)),
    "V": ("voltage", F(1)),
    "A": ("current", F(1)),
    "mA": ("current", F(1, 1000)),
    "L": ("volume", F(1, 1000)),
    "mL": ("volume", F(1, 1000000)),
    "K": ("temperature", F(1)),
    "°C": ("temperature", F(1)),
}
for unit in ("m", "cm", "mm", "km"):
    for power, dimension in [(2, "area"), (3, "volume")]:
        SCALE[f"{unit}^{power}"] = (dimension, SCALE[unit][1] ** power)
UNIT = re.compile(r"(?<=\d)\s*(" + "|".join(map(re.escape, SCALE)) + r")$")


def normalize(text):
    s = text.translate(str.maketrans({"−": "-", "×": "*", "÷": "/", "·": "*"}))
    s = re.sub(
        f"([{SUPER}]+)", lambda m: "^" + m[1].translate(str.maketrans(SUPER, "0123456789-")), s
    )
    return s.replace("\u202f", " ").replace("\xa0", " ")


def square_root(match):
    n = int(match[1])
    root = math.isqrt(n)
    if root * root != n:
        raise ValueError
    return f"({root})"


def parse(text, variable=None):
    """Return exact linear coefficients or reject unsupported notation."""
    if len(text) > 128 or "**" in text or "//" in text:
        raise ValueError
    text = re.sub(
        r"(?<![\w.])(\d+(?:\.\d+)?)[eE]([+-]?\d{1,2})(?![\w.])",
        r"(\1*10^(\2))",
        text,
    )
    text = re.sub(r"√\s*(\d+)(?![\d.])", square_root, text)
    text = re.sub(r"(?<![\d.])(\d+(?:\.\d+)?)%(?!\w)", r"(\1/100)", text)
    if variable:
        text = re.sub(r"(?<=[0-9)])(?=[(x])", "*", text.replace(variable, "x"))
    if not re.fullmatch(r"[0-9.()+*/ ^x-]+", text) or ("x" in text and not variable):
        raise ValueError
    text = text.replace("^", "**")
    tree = ast.parse(text, mode="eval").body

    def walk(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return F(0), F(text[node.col_offset : node.end_col_offset])
        if isinstance(node, ast.Name) and node.id == "x":
            return F(1), F(0)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            a, b = walk(node.operand)
            return (-a, -b) if isinstance(node.op, ast.USub) else (a, b)
        if not isinstance(node, ast.BinOp):
            raise TypeError("Unsupported expression")
        a, b = walk(node.left)
        c, d = walk(node.right)
        if isinstance(node.op, ast.Add):
            return a + c, b + d
        if isinstance(node.op, ast.Sub):
            return a - c, b - d
        if isinstance(node.op, ast.Mult) and not a * c:
            return a * d + b * c, b * d
        if isinstance(node.op, ast.Div) and not c:
            return a / d, b / d
        if isinstance(node.op, ast.Pow) and not a and not c and d.denominator == 1 and abs(d) <= 12:
            if max(b.numerator.bit_length(), b.denominator.bit_length()) * abs(d) > 512:
                raise ValueError
            if b == 0 and d == 0:
                raise ValueError
            return F(0), b ** int(d)
        raise ValueError

    return walk(tree)


def quantity(piece, scale=True):
    piece = piece.strip()
    unit = UNIT.search(piece)
    if not unit:
        return parse(piece)[1], None
    dim, factor = SCALE[unit[1]]
    magnitude = parse(piece[: unit.start()].strip())[1]
    if not scale:
        return magnitude, None
    return factor * magnitude + (F("273.15") if unit[1] == "°C" else 0), dim


def solution(parts):
    if len(parts) != 2:
        return None
    letters = set(re.findall("[a-zA-Z]", "".join(parts)))
    if len(letters) != 1:
        return None
    var = letters.pop()
    if var in "eE":
        return None
    (a, b), (c, d) = [parse(p, var) for p in parts]
    if a == c:
        return None
    return var, (d - b) / (a - c)


def inspect(steps):
    checked = 0
    conflicts = set()
    for number, step in enumerate(steps, 1):
        text = normalize(step)
        for clause in re.split(r"[;:\n]|,\s+|\.\s+", text):
            solutions = {}
            for segment in re.split(r"→|⇒|->|=>", clause):
                segment = segment.strip().removesuffix(".")
                if "=" not in segment or re.search(
                    r"[≈≠<>~]|==|\b(?:approximately|rounded|about|roughly|incorrect|not)\b",
                    segment,
                    re.IGNORECASE,
                ):
                    continue
                segment = re.sub(
                    r"^(?:(?:hence|thus|so|therefore|we get|the result is)\s+)+",
                    "",
                    segment,
                    flags=re.IGNORECASE,
                )
                pieces = [p.strip() for p in segment.split("=")]
                if len(pieces) > 8 or not all(pieces):
                    continue
                try:
                    if (
                        len(pieces) == 2
                        and re.search(r"→|⇒|->|=>", clause)
                        and not any(UNIT.search(p) for p in pieces)
                    ):
                        root = solution(pieces)
                        if root:
                            var, val = root
                            if var in solutions:
                                checked += 1
                                if solutions[var] != val:
                                    conflicts.add(number)
                            solutions[var] = val
                            continue
                    if len(pieces) > 2 and re.fullmatch(r"[a-zA-Z]\w*", pieces[0]):
                        pieces = pieces[1:]
                    # A trailing unit labels the whole calculation. Conversion requires
                    # explicit units on both sides.
                    scale = all(UNIT.search(p) for p in pieces)
                    if not scale and any(UNIT.search(p) for p in pieces[:-1]):
                        continue
                    values = [quantity(p, scale) for p in pieces]
                    for (a, da), (b, db) in itertools.pairwise(values):
                        checked += 1
                        if (da and db and da != db) or a != b:
                            conflicts.add(number)
                except ZeroDivisionError:
                    conflicts.add(number)
                except (ValueError, TypeError, SyntaxError, RecursionError, OverflowError):
                    continue
    return {"comparisons": checked, "conflicting_steps": sorted(conflicts)}
