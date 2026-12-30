"""User-typed curve equations: ``Y = f(x; parameters)``.

The text is parsed with Python's ``ast`` module and turned, node by node, into
a small tree of functions defined here. It is never handed to ``eval``: only
numbers, names, arithmetic, comparisons and the functions listed below exist.

Derivatives are computed alongside the values by forward-mode automatic
differentiation, so they are exact for every function, including ``abs``,
``min``, ``max``, ``floor`` and ``where`` (for which the complex-step method
used for the built-in models would silently give wrong numbers).

    eq = parse_equation("Y = Bottom + (Top - Bottom) / (1 + (x / IC50)^Hill)")
    eq.params                      -> ["Bottom", "Top", "IC50", "Hill"]
    eq.value(x, values)            -> fitted values
    eq.value_and_jacobian(x, values, ["IC50", "Hill"])
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass

import numpy as np
from scipy import special

from .errors import AnalysisError

MAX_LENGTH = 2000
MAX_NODES = 600
MAX_PARAMS = 30

X_NAMES = ("x", "X")
CONSTANTS = {"pi": np.float64(np.pi), "e": np.float64(np.e)}

# name -> (value(u), derivative(u, value))
_UNARY = {
    "abs": (np.abs, lambda u, v: np.sign(u)),
    "sqrt": (np.sqrt, lambda u, v: 0.5 / v),
    "exp": (np.exp, lambda u, v: v),
    "expm1": (np.expm1, lambda u, v: v + 1),
    "ln": (np.log, lambda u, v: 1 / u),
    "log": (np.log, lambda u, v: 1 / u),
    "log10": (np.log10, lambda u, v: 1 / (u * np.log(10))),
    "log2": (np.log2, lambda u, v: 1 / (u * np.log(2))),
    "log1p": (np.log1p, lambda u, v: 1 / (1 + u)),
    "sin": (np.sin, lambda u, v: np.cos(u)),
    "cos": (np.cos, lambda u, v: -np.sin(u)),
    "tan": (np.tan, lambda u, v: 1 + v * v),
    "asin": (np.arcsin, lambda u, v: 1 / np.sqrt(1 - u * u)),
    "acos": (np.arccos, lambda u, v: -1 / np.sqrt(1 - u * u)),
    "atan": (np.arctan, lambda u, v: 1 / (1 + u * u)),
    "sinh": (np.sinh, lambda u, v: np.cosh(u)),
    "cosh": (np.cosh, lambda u, v: np.sinh(u)),
    "tanh": (np.tanh, lambda u, v: 1 - v * v),
    "erf": (special.erf, lambda u, v: 2 / np.sqrt(np.pi) * np.exp(-u * u)),
    "floor": (np.floor, None),
    "ceil": (np.ceil, None),
    "round": (np.round, None),
}
_UNARY.update({"arcsin": _UNARY["asin"], "arccos": _UNARY["acos"], "arctan": _UNARY["atan"]})
_STEP = ("floor", "ceil", "round")
FUNCTION_NAMES = sorted(set(_UNARY) | {"min", "max", "where", "arctan2"})

_COMPARE = {ast.Lt: np.less, ast.LtE: np.less_equal, ast.Gt: np.greater, ast.GtE: np.greater_equal,
            ast.Eq: np.equal, ast.NotEq: np.not_equal}

SYNTAX_HELP = ("Write x for the X value and a name for each parameter, with + - * / ^ and ( ), for example "
               "Y = Bottom + (Top - Bottom) / (1 + (x / IC50)^Hill). Functions: exp, ln (= log, natural), log10, "
               "sqrt, abs, sin, cos, atan, erf, min, max, floor, ceil, round and where(condition, a, b). "
               "Multiplication needs a *.")


def _times(coefficient, d):
    """coefficient × derivative, where a zero derivative stays zero even if the
    coefficient is infinite (a curve far out on its plateau)."""
    if d is None:
        return None
    return np.where(d == 0, 0.0, coefficient * d)


def _plus(a, b):
    if a is None:
        return b
    if b is None:
        return a
    return a + b


# ------------------------------------------------------------ node functions
# Each takes the environment {name: (value, derivative or None)} and returns (value, derivative or None).
def _constant(v):
    return lambda env: (v, None)


def _name(n):
    return lambda env: env[n]


def _add(a, b, sign=1):
    def f(env):
        (u, du), (v, dv) = a(env), b(env)
        if sign > 0:
            return u + v, _plus(du, dv)
        return u - v, _plus(du, None if dv is None else -dv)
    return f


def _mul(a, b):
    def f(env):
        (u, du), (v, dv) = a(env), b(env)
        return u * v, _plus(_times(v, du), _times(u, dv))
    return f


def _div(a, b):
    def f(env):
        (u, du), (v, dv) = a(env), b(env)
        w = np.true_divide(u, v)
        if dv is None:
            return w, _times(np.true_divide(1.0, v), du)
        top = _plus(du, _times(-w, dv))
        return w, _times(np.true_divide(1.0, v), top)
    return f


def _pow(a, b):
    def f(env):
        (u, du), (v, dv) = a(env), b(env)
        w = np.power(u, v)
        d = None
        if du is not None:
            d = _times(np.where(np.equal(v, 0), 0.0, v * np.power(u, v - 1)), du)
        if dv is not None:
            d = _plus(d, _times(np.where(np.equal(u, 0) & np.greater(v, 0), 0.0, w * np.log(u)), dv))
        return w, d
    return f


def _neg(a):
    def f(env):
        u, du = a(env)
        return -u, None if du is None else -du
    return f


def _unary(name, a):
    value, derivative = _UNARY[name]

    def f(env):
        u, du = a(env)
        v = value(u)
        if du is None or derivative is None:
            return v, None
        return v, _times(derivative(u, v), du)
    return f


def _select(condition, a, b):
    """``a`` where ``condition`` holds, else ``b`` (with the matching derivative)."""
    def f(env):
        c = np.not_equal(condition(env)[0], 0)
        (u, du), (v, dv) = a(env), b(env)
        d = None
        if du is not None or dv is not None:
            d = np.where(c, 0.0 if du is None else du, 0.0 if dv is None else dv)
        return np.where(c, u, v), d
    return f


def _extreme(name, parts):
    better = np.greater_equal if name == "max" else np.less_equal

    def f(env):
        u, du = parts[0](env)
        for part in parts[1:]:
            v, dv = part(env)
            keep = better(u, v) | np.isnan(u)
            if du is not None or dv is not None:
                du = np.where(keep, 0.0 if du is None else du, 0.0 if dv is None else dv)
            u = np.where(keep, u, v)
        return u, du
    return f


def _arctan2(a, b):
    def f(env):
        (u, du), (v, dv) = a(env), b(env)
        r2 = u * u + v * v
        return np.arctan2(u, v), _plus(_times(v / r2, du), _times(-u / r2, dv))
    return f


def _compare(ops, parts):
    def f(env):
        left = parts[0](env)[0]
        result = True
        for op, part in zip(ops, parts[1:]):
            right = part(env)[0]
            result = np.logical_and(result, op(left, right))
            left = right
        return np.asarray(result, dtype=float), None
    return f


def _logical(op, parts):
    def f(env):
        out = np.not_equal(parts[0](env)[0], 0)
        for part in parts[1:]:
            out = op(out, np.not_equal(part(env)[0], 0))
        return np.asarray(out, dtype=float), None
    return f


def _not(a):
    return lambda env: (np.asarray(np.equal(a(env)[0], 0), dtype=float), None)


# ------------------------------------------------------------------ parsing
@dataclass
class Equation:
    text: str                       # as shown to the user: "Y = …"
    params: list[str]               # in order of first appearance
    linear: list[str]               # parameters the curve is jointly linear in
    jumpy: list[str]                # only inside floor/ceil/round or comparisons: not fittable
    switching: list[str]            # appear in a condition or step function
    _definitions: list              # [(name, node function)], the last is y

    def _environment(self, x, values: dict, wrt: list[str]):
        env = {n: (CONSTANTS[n], None) for n in CONSTANTS}
        for n in X_NAMES:
            env[n] = (x, None)
        index = {n: i for i, n in enumerate(wrt)}
        for n in self.params:
            d = None
            if n in index:
                d = np.zeros((len(wrt), len(x)))
                d[index[n]] = 1.0
            env[n] = (np.float64(values[n]), d)
        return env

    def _run(self, x, values: dict, wrt: list[str]):
        x = np.asarray(x, dtype=float)
        env = self._environment(x, values, wrt)
        with np.errstate(all="ignore"):
            out = None
            for name, fn in self._definitions:
                out = fn(env)
                if name is not None:
                    env[name] = out
        return x, out

    def value(self, x, values: dict) -> np.ndarray:
        x, (v, _) = self._run(x, values, [])
        return np.broadcast_to(np.asarray(v, dtype=float), x.shape).copy()

    def value_and_jacobian(self, x, values: dict, wrt: list[str]) -> tuple[np.ndarray, np.ndarray]:
        """``(values, J)`` with ``J[i, j] = dY_i / d wrt[j]``."""
        x, (v, d) = self._run(x, values, wrt)
        v = np.broadcast_to(np.asarray(v, dtype=float), x.shape).copy()
        if d is None:
            return v, np.zeros((len(x), len(wrt)))
        return v, np.array(np.broadcast_to(d, (len(wrt), len(x))), dtype=float).T


def _fail(why: str):
    raise AnalysisError(f"The equation could not be read: {why}. {SYNTAX_HELP}")


def _clean(text: str) -> str:
    for old, new in (("−", "-"), ("–", "-"), ("×", "*"), ("·", "*"), ("⋅", "*"), ("÷", "/"), ("²", "^2"),
                     ("³", "^3"), ("≤", "<="), ("≥", ">="), ("≠", "!="), ("π", "pi"), ("\r", "\n")):
        text = text.replace(old, new)
    return text


class _Builder:
    def __init__(self):
        self.params: list[str] = []
        self.smooth: set[str] = set()
        self.stepped: set[str] = set()
        self.defined: dict[str, set[str]] = {}     # intermediate name -> parameters it involves
        self.nodes = 0

    def name(self, identifier: str, step: bool):
        if identifier in X_NAMES or identifier in CONSTANTS:
            return _name(identifier)
        if identifier in self.defined:
            (self.stepped if step else self.smooth).update(self.defined[identifier])
            return _name(identifier)
        if identifier in FUNCTION_NAMES:
            _fail(f"“{identifier}” is a function; it needs brackets, like {identifier}(x)")
        if identifier.startswith("__"):
            _fail(f"“{identifier}” cannot be used as a name")
        if identifier.lower() == "y":
            _fail("Y is the result and cannot also be a parameter")
        if identifier not in self.params:
            self.params.append(identifier)
        (self.stepped if step else self.smooth).add(identifier)
        return _name(identifier)

    def build(self, node, step: bool = False, depth: int = 0):
        self.nodes += 1
        if self.nodes > MAX_NODES or depth > 60:
            _fail("it is too long or too deeply nested")
        walk = lambda n, s=step: self.build(n, s, depth + 1)          # noqa: E731
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return _constant(np.float64(node.value))
        if isinstance(node, ast.Name):
            return self.name(node.id, step)
        if isinstance(node, ast.BinOp):
            op = type(node.op)
            if op in (ast.BitAnd, ast.BitOr):
                join = np.logical_and if op is ast.BitAnd else np.logical_or
                return _logical(join, [walk(node.left, True), walk(node.right, True)])
            a, b = walk(node.left), walk(node.right)
            if op is ast.Add:
                return _add(a, b)
            if op is ast.Sub:
                return _add(a, b, -1)
            if op is ast.Mult:
                return _mul(a, b)
            if op is ast.Div:
                return _div(a, b)
            if op is ast.Pow:
                return _pow(a, b)
            _fail("only + - * / and ^ can be used between values")
        if isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.USub):
                return _neg(walk(node.operand))
            if isinstance(node.op, ast.UAdd):
                return walk(node.operand)
            return _not(walk(node.operand, True))
        if isinstance(node, ast.BoolOp):
            join = np.logical_and if isinstance(node.op, ast.And) else np.logical_or
            return _logical(join, [walk(v, True) for v in node.values])
        if isinstance(node, ast.Compare):
            if not all(type(op) in _COMPARE for op in node.ops):
                _fail("use <, <=, >, >=, == or != to compare values")
            return _compare([_COMPARE[type(op)] for op in node.ops],
                            [walk(n, True) for n in [node.left, *node.comparators]])
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.keywords:
                _fail("it contains something that is not arithmetic")
            f, args = node.func.id, node.args
            if f == "where":
                if len(args) != 3:
                    _fail("where needs three values: where(condition, value if true, value if false)")
                return _select(walk(args[0], True), walk(args[1]), walk(args[2]))
            if f in ("min", "max"):
                if len(args) < 2:
                    _fail(f"{f} needs at least two values")
                return _extreme(f, [walk(a) for a in args])
            if f == "arctan2":
                if len(args) != 2:
                    _fail("arctan2 needs two values")
                return _arctan2(walk(args[0]), walk(args[1]))
            if f in _UNARY:
                if len(args) != 1:
                    _fail(f"{f} takes one value")
                return _unary(f, walk(args[0], step or f in _STEP))
            _fail(f"“{f}” is not a function that equations can use")
        _fail("it contains something that is not arithmetic")


def _degree(node, linear: set[str], defined: dict[str, int]) -> int:
    """0: does not involve ``linear``; 1: affine in them together; 2: anything else."""
    walk = lambda n: _degree(n, linear, defined)           # noqa: E731
    if isinstance(node, ast.Name):
        return defined.get(node.id, 1 if node.id in linear else 0)
    if isinstance(node, ast.Constant):
        return 0
    if isinstance(node, ast.BinOp):
        a, b = walk(node.left), walk(node.right)
        if isinstance(node.op, (ast.Add, ast.Sub)):
            return max(a, b)
        if isinstance(node.op, ast.Mult):
            return min(2, a + b)
        if isinstance(node.op, ast.Div):
            return a if b == 0 else 2
        return 0 if a == b == 0 else 2
    if isinstance(node, ast.UnaryOp):
        a = walk(node.operand)
        return a if isinstance(node.op, (ast.USub, ast.UAdd)) else (2 if a else 0)
    if isinstance(node, ast.Call):
        degrees = [walk(a) for a in node.args]
        if node.func.id == "where":
            return 2 if degrees[0] else max(degrees[1:])
        return 2 if any(degrees) else 0
    children = [walk(c) for c in ast.iter_child_nodes(node) if isinstance(c, ast.expr)]
    return 2 if any(children) else 0


def parse_equation(text: str) -> Equation:
    """Read ``Y = …`` (with optional earlier lines ``name = …`` that define
    intermediate quantities)."""
    text = _clean(text or "").strip()
    if not text:
        raise AnalysisError("Type your equation first, for example "
                            "Y = Bottom + (Top - Bottom) / (1 + (x / IC50)^Hill).")
    if len(text) > MAX_LENGTH:
        raise AnalysisError("The equation is too long.")
    if "[" in text or "]" in text or "{" in text:
        _fail("use round brackets ( ) only, and plain names for concentrations (S rather than [S])")
    statements = [s.strip() for s in re.split(r"[;\n]+", text) if s.strip()]
    builder = _Builder()
    definitions, trees, shown = [], [], []
    for k, statement in enumerate(statements):
        last = k == len(statements) - 1
        statement = re.sub(r"^[A-Za-z_]\w*\s*\(\s*[xX]\s*\)\s*=(?!=)", "y =", statement)
        m = re.match(r"^([A-Za-z_]\w*)\s*=(?!=)\s*(.*)$", statement, re.S)
        name, expression = (m.group(1), m.group(2)) if m else (None, statement)
        if not last:
            if name is None:
                _fail("every line but the last must read name = …, and the last gives Y")
            if name in builder.params or name in X_NAMES or name in CONSTANTS or name in FUNCTION_NAMES \
                    or name in builder.defined or name.lower() == "y":
                _fail(f"“{name}” is defined too late or already has a meaning")
        elif name is not None and name.lower() != "y":
            _fail(f"the last line must give Y (it gives “{name}”)")
        if not expression.strip():
            _fail("there is nothing after the equals sign")
        try:
            tree = ast.parse(expression.strip().replace("^", "**"), mode="eval").body
        except SyntaxError:
            _fail(f"“{expression.strip()}” is not a complete expression (is a * or a bracket missing?)")
        except (ValueError, RecursionError, MemoryError):
            _fail("it is too deeply nested or contains characters that cannot be read")
        # parameters used in an intermediate line are counted where the line is used
        smooth, stepped = builder.smooth, builder.stepped
        builder.smooth, builder.stepped = set(), set()
        fn = builder.build(tree)
        used_smooth, used_stepped = builder.smooth, builder.stepped
        builder.smooth, builder.stepped = smooth, stepped
        if last:
            builder.smooth |= used_smooth
            builder.stepped |= used_stepped
            definitions.append((None, fn))
            shown.append(f"Y = {expression.strip()}")
        else:
            builder.defined[name] = used_smooth | used_stepped
            builder.stepped |= used_stepped
            definitions.append((name, fn))
            shown.append(f"{name} = {expression.strip()}")
        trees.append((None if last else name, tree))
    params = builder.params
    if not params:
        _fail("it has no parameters to fit (every name other than x, pi and e is a parameter)")
    if len(params) > MAX_PARAMS:
        _fail(f"it has more than {MAX_PARAMS} parameters")

    def degree(linear: set[str]) -> int:
        defined: dict[str, int] = {}
        d = 0
        for name, tree in trees:
            d = _degree(tree, linear, defined)
            if name is not None:
                defined[name] = d
        return d

    linear: set[str] = set()
    for p in params:
        if p not in builder.stepped and degree(linear | {p}) <= 1:
            linear.add(p)
    return Equation(text="; ".join(shown), params=params, linear=[p for p in params if p in linear],
                    jumpy=[p for p in params if p not in builder.smooth],
                    switching=[p for p in params if p in builder.stepped], _definitions=definitions)
