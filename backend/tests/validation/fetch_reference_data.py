"""Download the reference datasets and certified values used by the validation
suite, and write them to ``data/``.

No certified value is typed by hand: every number in ``data/`` is either a
file copied byte for byte (the NIST ``.dat`` files) or extracted by this
script from a public test suite that carries the NIST values. ``SOURCES.json``
records the address and SHA-256 of every download.

Run again only to refresh or audit the data:

    python tests/validation/fetch_reference_data.py            # download and rewrite
    python tests/validation/fetch_reference_data.py --check    # download and compare
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"

_SCIPY = "https://raw.githubusercontent.com/scipy/scipy/v1.18.1/scipy/stats/tests/data"
_LMFIT = "https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD"
_GSL = "https://raw.githubusercontent.com/ampl/gsl/master"
_MATH = ("https://raw.githubusercontent.com/apache/commons-math/master/commons-math-legacy/"
         "src/test/java/org/apache/commons/math4/legacy/stat/regression")
_GLM = "https://raw.githubusercontent.com/JuliaStats/GLM.jl/master/test/runtests.jl"

ANOVA = ["SiRstv", "SmLs01", "SmLs02", "SmLs03", "AtmWtAg", "SmLs04", "SmLs05", "SmLs06",
         "SmLs07", "SmLs08", "SmLs09"]
# The NIST nonlinear problems whose model is one of the app's built-in models.
NONLINEAR = ["Misra1a", "BoxBOD", "DanWood", "Misra1d", "Eckerle4", "Rat42", "Rat43", "MGH17"]
# The other NIST nonlinear problems: their equations are typed into the app as user-defined equations.
NONLINEAR_TYPED = ["Chwirut1", "Chwirut2", "Lanczos1", "Lanczos2", "Lanczos3", "Gauss1", "Gauss2", "Gauss3",
                   "Misra1b", "Misra1c", "Kirby2", "Hahn1", "Nelson", "Roszman1", "ENSO", "MGH09", "Thurber",
                   "MGH10", "Bennett5"]

# file in data/ -> where it was copied from
COPIES = {**{f"{n}.dat": f"{_SCIPY}/nist_anova/{n}.dat" for n in ANOVA},
          "Norris.dat": f"{_SCIPY}/nist_linregress/Norris.dat",
          **{f"{n}.dat": f"{_LMFIT}/{n}.dat" for n in NONLINEAR + NONLINEAR_TYPED}}


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "reference-data-fetch"}),
                                timeout=60) as resp:
        return resp.read()


def numbers(block: str) -> list[float]:
    block = re.sub(r"/\*.*?\*/|//[^\n]*", "", block, flags=re.S)
    return [float(tok) for tok in re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", block)]


def c_array(text: str, name: str) -> list[float]:
    """The numbers of a C array definition ``name[..] = { ... }``."""
    m = re.search(r"\b" + name + r"\s*\[[^\]]*\]\s*(?:\[[^\]]*\]\s*)?=\s*\{(.*?)\}\s*;", text, re.S)
    if not m:
        raise ValueError(f"array {name} not found")
    return numbers(m.group(1))


def c_scalar(text: str, name: str, after: str = "") -> float:
    start = text.index(after) if after else 0
    m = re.compile(r"\b" + name + r"\s*=\s*([-+0-9.eE]+)\s*;").search(text, start)
    if not m:
        raise ValueError(f"value {name} not found")
    return float(m.group(1))


def gsl_regression(text: str, name: str, p: int, design: bool) -> dict:
    x, y = c_array(text, f"{name}_x"), c_array(text, f"{name}_y")
    out = {"y": y}
    if design:                      # rows of [1, x1 .. x6]
        for j in range(1, p):
            out[f"x{j}"] = x[j::p]
    else:
        out["x"] = x
    return {"data": out,
            "certified": {"coef": c_array(text, "expected_c"), "se": c_array(text, "expected_sd"),
                          "rss": c_scalar(text, "expected_chisq")}}


def java_method(text: str, name: str) -> str:
    start = text.index(f"public void {name}()")
    end = text.find("@Test", start)
    return text[start:end if end > 0 else len(text)]


def java_doubles(body: str, k: int) -> list[float]:
    """The k-th ``new double[]{...}`` literal of a method."""
    return numbers(re.findall(r"new double\[\]\s*\{(.*?)\}", body, re.S)[k])


def wampler(text: str, i: int) -> dict:
    body = java_method(text, f"testWampler{i}")
    raw = java_doubles(body, 0)                       # y, x, y, x, ...
    tail = body[body.index("result.getStdErrorOfEstimates"):]
    r2 = float(re.search(r"assertEquals\(\s*([0-9.eE+-]+),\s*result\.getRSquared", tail).group(1))
    rss = float(re.search(r"assertEquals\(\s*([0-9.eE+-]+),\s*result\.getErrorSumSquares", tail).group(1))
    return {"data": {"y": raw[0::2], "x": raw[1::2]},
            "certified": {"coef": java_doubles(body, 1), "se": java_doubles(body, 2), "r2": r2, "rss": rss}}


def noint(text: str, i: int) -> dict:
    start = text.index(f'"Test with NoInt{i} Dataset"')
    body = text[start:text.index("@testset", start + 30)]
    m = re.search(r"DataFrame\(; x=(\[[^\]]*\]|\d+:\d+), y=(\[[^\]]*\]|\d+:\d+)\)", body)

    def vec(s):
        if s.startswith("["):
            return numbers(s)
        a, b = (int(v) for v in s.split(":"))
        return [float(v) for v in range(a, b + 1)]

    def value(pattern):
        return float(re.search(pattern, body).group(1).replace("[", "").replace("]", ""))

    return {"data": {"x": vec(m.group(1)), "y": vec(m.group(2))},
            "certified": {"coef": [value(r"coef\(mdl\) ≈ \[([^\]]+)\]")],
                          "se": [value(r"stderror\(mdl\) ≈ \[([^\]]+)\]")],
                          "r2": value(r"\br2\(mdl\) ≈ ([0-9.]+)"),
                          "rss": value(r"deviance\(mdl\) ≈ ([0-9.]+)\n\s*@test aic")}}


def univariate(text: str) -> dict:
    out = {}
    for name in ("lew", "lottery", "mavro", "michelson", "pidigits", "numacc1"):
        out[name] = c_array(text, name)
    # NumAcc2-4 are defined by a rule: a first value, then 500 alternating pairs.
    for i in (2, 3, 4):
        first = float(re.search(rf"numacc{i}\[0\]\s*=\s*([0-9.]+)", text).group(1))
        lo = float(re.search(rf"numacc{i}\[i\]\s*=\s*([0-9.]+)", text).group(1))
        hi = float(re.search(rf"numacc{i}\[i\+1\]\s*=\s*([0-9.]+)", text).group(1))
        out[f"numacc{i}"] = [first] + [lo, hi] * 500
    result = {}
    for name, values in out.items():
        key = "acc" + name[-1] if name.startswith("numacc") else name
        anchor = f'"{key} gsl_stats_mean"'
        head = text[:text.index(anchor)]
        mean = float(re.findall(r"expected_mean\s*=\s*([-+0-9.eE]+)", head)[-1])
        sd = float(re.findall(r"expected_sd\s*=\s*([-+0-9.eE]+)", head)[-1])
        result[name] = {"data": {"y": values}, "certified": {"mean": mean, "sd": sd}}
    return result


def build() -> tuple[dict[str, bytes], dict]:
    files: dict[str, bytes] = {}
    sources: dict[str, dict] = {}
    cache: dict[str, bytes] = {}

    def get(url):
        if url not in cache:
            cache[url] = fetch(url)
        return cache[url]

    def record(name, *urls):
        sources[name] = {"sources": [{"url": u, "sha256": hashlib.sha256(get(u)).hexdigest()} for u in urls]}

    for name, url in COPIES.items():
        files[name] = get(url)
        record(name, url)

    def put(name, obj, *urls):
        files[name] = (json.dumps(obj, separators=(",", ":")) + "\n").encode()
        record(name, *urls)

    text = {k: get(u).decode() for k, u in {
        "pontius": f"{_GSL}/multifit/test_pontius.c", "longley": f"{_GSL}/multifit/test_longley.c",
        "filip": f"{_GSL}/multifit/test_filip.c", "uni": f"{_GSL}/statistics/test_nist.c",
        "miller": f"{_MATH}/MillerUpdatingRegressionTest.java", "glm": _GLM}.items()}
    miller = f"{_MATH}/MillerUpdatingRegressionTest.java"

    put("Pontius.json", gsl_regression(text["pontius"], "pontius", 3, False), f"{_GSL}/multifit/test_pontius.c")

    longley = gsl_regression(text["longley"], "longley", 7, True)
    other = java_method(text["miller"], "testLongley")
    # two independent transcriptions of the NIST values must agree
    assert longley["certified"]["coef"] == java_doubles(other, 1), "Longley coefficients differ between sources"
    assert longley["certified"]["se"] == java_doubles(other, 2), "Longley standard errors differ between sources"
    longley["certified"]["r2"] = float(re.search(r"assertEquals\(([0-9.]+), result\.getRSquared", other).group(1))
    put("Longley.json", longley, f"{_GSL}/multifit/test_longley.c", miller)

    filip = gsl_regression(text["filip"], "filip", 11, False)
    other = java_method(text["miller"], "testFilippelli")
    assert filip["certified"]["coef"] == java_doubles(other, 1), "Filip coefficients differ between sources"
    assert filip["certified"]["se"] == java_doubles(other, 2), "Filip standard errors differ between sources"
    filip["certified"]["r2"] = float(re.search(r"assertEquals\(([0-9.]+), result\.getRSquared", other).group(1))
    put("Filip.json", filip, f"{_GSL}/multifit/test_filip.c", miller)

    for i in (1, 2, 3, 4):
        put(f"Wampler{i}.json", wampler(text["miller"], i), miller)
    for i in (1, 2):
        put(f"NoInt{i}.json", noint(text["glm"], i), _GLM)
    put("univariate.json", univariate(text["uni"]), f"{_GSL}/statistics/test_nist.c")
    return files, sources


def main() -> int:
    check = "--check" in sys.argv
    files, sources = build()
    files["SOURCES.json"] = (json.dumps(sources, indent=1, sort_keys=True) + "\n").encode()
    DATA.mkdir(exist_ok=True)
    changed = [n for n, b in files.items() if not (DATA / n).exists() or (DATA / n).read_bytes() != b]
    if check:
        print("differs from the download: " + ", ".join(changed) if changed else "data/ matches the sources")
        return 1 if changed else 0
    for name, blob in files.items():
        (DATA / name).write_bytes(blob)
    print(f"wrote {len(files)} files to {DATA}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
