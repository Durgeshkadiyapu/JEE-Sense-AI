"""Conservative contradiction checks for explicit arithmetic in untrusted drafts.
Unsupported notation is skipped. Passing this check is not a proof of correctness.
"""

import ast
import itertools
import re
from fractions import Fraction

EXPRESSION = re.compile(r"[0-9.()+*/ -]{1,96}")
SINGLE = re.compile(r"([1-9][0-9]*)?([a-zA-Z])\s*=\s*([-+]?\d+(?:\.\d+)?)\Z")


def value(source):
    """Only bounded integer/decimal sums, products, quotients and signs."""
    if not EXPRESSION.fullmatch(source) or "**" in source or "//" in source:
        return None

    def arithmetic(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return Fraction(source[node.col_offset : node.end_col_offset])
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            n = arithmetic(node.operand)
            return -n if isinstance(node.op, ast.USub) else n
        if isinstance(node, ast.BinOp):
            a, b = arithmetic(node.left), arithmetic(node.right)
            if isinstance(node.op, ast.Add):
                return a + b
            if isinstance(node.op, ast.Sub):
                return a - b
            if isinstance(node.op, ast.Mult):
                return a * b
            if isinstance(node.op, ast.Div):
                return a / b
        raise ValueError

    try:
        return arithmetic(ast.parse(source, mode="eval").body)
    except (SyntaxError, ValueError, ArithmeticError, RecursionError):
        return None


def inspect_steps(steps):
    checked = 0
    contradictions = []
    for step_number, step in enumerate(steps, 1):
        clean = step.translate(str.maketrans({"−": "-", "×": "*", "÷": "/", "·": "*"}))
        for group in re.split(r"[;:\n]|(?<![0-9]),\s+|\.\s+", clean):
            assignments = {}
            for part in re.split(r"→|⇒|->|=>", group):
                part = part.strip().removesuffix(".")
                if "=" not in part:
                    continue
                term = SINGLE.fullmatch(part)
                if term:
                    coefficient, variable, rhs = term.groups()
                    result = Fraction(rhs) / int(coefficient or 1)
                    if variable in assignments:
                        checked += 1
                        if result != assignments[variable]:
                            contradictions.append(step_number)
                    assignments[variable] = result
                values = [value(piece.strip()) for piece in part.split("=")]
                for left, right in itertools.pairwise(values):
                    if left is not None and right is not None:
                        checked += 1
                        if left != right:
                            contradictions.append(step_number)
    return {"comparisons": checked, "conflicting_steps": sorted(set(contradictions))}
