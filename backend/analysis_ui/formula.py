"""Column formulas: arithmetic, comparisons and a fixed set of maths functions, nothing else.

The formula is parsed and evaluated here, node by node. It is never handed to ``eval`` (Python's or pandas'):
those can call any method of a column, which would let a formula read or write files.
"""
from __future__ import annotations

import ast
import re

import numpy as np
import pandas as pd

from .core.errors import AnalysisError

MAX_LENGTH = 2000

FUNCTIONS = {
    "abs": np.abs, "sqrt": np.sqrt, "exp": np.exp, "expm1": np.expm1,
    "log": np.log, "ln": np.log, "log2": np.log2, "log10": np.log10, "log1p": np.log1p,
    "sin": np.sin, "cos": np.cos, "tan": np.tan, "arcsin": np.arcsin, "arccos": np.arccos, "arctan": np.arctan,
    "sinh": np.sinh, "cosh": np.cosh, "tanh": np.tanh,
    "arcsinh": np.arcsinh, "arccosh": np.arccosh, "arctanh": np.arctanh,
    "floor": np.floor, "ceil": np.ceil, "round": np.round,
    "arctan2": np.arctan2,
}
_TWO_ARGUMENTS = {"arctan2"}

_BINARY = {
    ast.Add: np.add, ast.Sub: np.subtract, ast.Mult: np.multiply, ast.Div: np.true_divide,
    ast.FloorDiv: np.floor_divide, ast.Mod: np.mod, ast.Pow: np.power,
    ast.BitAnd: np.logical_and, ast.BitOr: np.logical_or, ast.BitXor: np.logical_xor,
}
_COMPARE = {
    ast.Eq: np.equal, ast.NotEq: np.not_equal, ast.Lt: np.less, ast.LtE: np.less_equal,
    ast.Gt: np.greater, ast.GtE: np.greater_equal,
}

_HELP = ("Use numbers, column names, + - * / ** ( ), comparisons and functions such as log10, sqrt, exp and abs. "
         "Put column names that contain spaces or symbols in backticks, e.g. `Drug A` / `Control`.")


def evaluate(formula: str, columns: dict[str, pd.Series], rows: int) -> pd.Series:
    """The value of ``formula`` for every row. ``columns`` maps a column name to its numbers."""
    if len(formula) > MAX_LENGTH:
        raise AnalysisError("The formula is too long.")
    quoted: dict[str, str] = {}

    def placeholder(match: re.Match) -> str:
        key = f"__column{len(quoted)}"
        quoted[key] = match.group(1)
        return key

    text = re.sub(r"`([^`]*)`", placeholder, formula.strip())

    def fail(why: str):
        raise AnalysisError(f"The formula could not be evaluated: {why}. {_HELP}")

    def column(name: str):
        real = quoted.get(name, name)
        if real not in columns:
            fail(f"there is no column named “{real}”")
        return np.asarray(columns[real], dtype=float)

    def walk(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (bool, int, float)):
            return np.float64(node.value)          # floats: 9**9**9 overflows at once instead of running for ever
        if isinstance(node, ast.Name):
            return column(node.id)
        if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
            return _BINARY[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp):
            value = walk(node.operand)
            if isinstance(node.op, ast.USub):
                return np.negative(value)
            if isinstance(node.op, ast.UAdd):
                return value
            return np.logical_not(value)
        if isinstance(node, ast.BoolOp):
            join = np.logical_and if isinstance(node.op, ast.And) else np.logical_or
            result = walk(node.values[0])
            for part in node.values[1:]:
                result = join(result, walk(part))
            return result
        if isinstance(node, ast.Compare) and all(type(op) in _COMPARE for op in node.ops):
            left, result = walk(node.left), True
            for op, right_node in zip(node.ops, node.comparators):
                right = walk(right_node)
                result = np.logical_and(result, _COMPARE[type(op)](left, right))
                left = right
            return result
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            function = FUNCTIONS.get(node.func.id)
            if function is None:
                fail(f"“{node.func.id}” is not a function that formulas can use")
            if len(node.args) != (2 if node.func.id in _TWO_ARGUMENTS else 1):
                fail(f"“{node.func.id}” was given the wrong number of values")
            return function(*[walk(a) for a in node.args])
        fail("it contains something that is not arithmetic")

    try:
        tree = ast.parse(text, mode="eval")
        with np.errstate(all="ignore"):
            value = walk(tree.body)
    except AnalysisError:
        raise
    except (SyntaxError, ValueError):
        fail("it is not a complete expression")
    except (RecursionError, MemoryError):
        fail("it is too deeply nested")
    except TypeError:
        fail("these values cannot be combined that way")
    return pd.Series(np.broadcast_to(np.asarray(value, dtype=float), (rows,)).copy())
