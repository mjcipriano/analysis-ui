"""NIST Statistical Reference Datasets: certified values.

Required agreement follows what double-precision arithmetic can deliver on
each problem, fixed per NIST's level of difficulty; see the notes."""
from __future__ import annotations

import math

from vdata import extracted, nist_anova, nist_nonlinear, nist_norris
from vharness import app, app_error, case

_NIST = "NIST Statistical Reference Datasets"

# ------------------------------------------------------------------ univariate
_UNIVARIATE = {"lew": ("Lew", 13), "lottery": ("Lottery", 13), "mavro": ("Mavro", 12), "michelson": ("Michelso", 12),
               "pidigits": ("PiDigits", 13), "numacc1": ("NumAcc1", 13), "numacc2": ("NumAcc2", 13),
               "numacc3": ("NumAcc3", 9), "numacc4": ("NumAcc4", 8)}


def _univariate(key: str, label: str, sd_digits: int):
    def func(c):
        d = extracted("univariate")[key]
        out = app("descriptives", {"y": d["data"]["y"]}, columns=["y"])
        c.check("Mean", d["certified"]["mean"], out.row("Descriptive", stat="Mean")["g0"], 14)
        c.check("Standard deviation", d["certified"]["sd"], out.row("Descriptive", stat="Std. deviation")["g0"],
                sd_digits)
        if key in ("numacc3", "numacc4"):
            c.remark("Values with many constant leading digits: the SD limit is that of the numbers as stored in double "
                     "precision.")

    func.__name__ = key
    case("descriptives", f"StRD univariate: {label}", "certified",
         f"{_NIST}, univariate summary statistics, {label} (data/univariate.json)")(func)


for _key, (_label, _digits) in _UNIVARIATE.items():
    _univariate(_key, _label, _digits)

# ------------------------------------------------------------------ one-way ANOVA
# SmLs04-06 share 7 constant leading digits, SmLs07-09 share 13: a double holds
# about 16, so little is left of the differences between the values.
_ANOVA = {"SiRstv": 10, "SmLs01": 12, "SmLs02": 12, "SmLs03": 11, "AtmWtAg": 9, "SmLs04": 9, "SmLs05": 9,
          "SmLs06": 9, "SmLs07": 3.5, "SmLs08": 3.5, "SmLs09": 3.5}


def _anova(name: str, digits: int):
    def func(c):
        d = nist_anova(name)
        cert = d["certified"]
        out = app("anova_oneway", {"treatment": d["group"], "y": d["value"]}, layout="long", dep="y",
                  group="treatment", compare="none", assumptions=False, descriptives=False)
        between, within = out.row("One-way ANOVA", Source="Between"), out.row("One-way ANOVA", Source="Within")
        c.check("df between groups", cert["df_between"], between["df"], 15)
        c.check("df within groups", cert["df_within"], within["df"], 15)
        c.check("SS between groups", cert["ss_between"], between["SS"], digits)
        c.check("SS within groups", cert["ss_within"], within["SS"], digits)
        c.check("MS between groups", cert["ms_between"], between["MS"], digits)
        c.check("MS within groups", cert["ms_within"], within["MS"], digits)
        c.check("F", cert["f"], between["F"], digits)
        c.check("R²", cert["r2"], out.row("Effect size", Measure="R²")["value"], digits)
        if name in ("SmLs07", "SmLs08", "SmLs09"):
            c.remark("The values share 13 leading digits and a double-precision number holds 15–17: exact arithmetic on "
                     "the numbers as stored agrees with the certified F to only about 4 digits, so no program that reads "
                     "them as ordinary numbers can do much better.")

    func.__name__ = name
    case("anova_oneway", f"StRD ANOVA: {name}", "certified", f"{_NIST}, analysis of variance, {name} "
         f"(data/{name}.dat)")(func)


for _name, _digits in _ANOVA.items():
    _anova(_name, _digits)


# ------------------------------------------------------------------ linear regression
@case("linear_regression", "StRD linear regression: Norris", "certified", f"{_NIST}, Norris (data/Norris.dat)")
def norris(c):
    d = nist_norris()
    cert = d["certified"]
    out = app("linear_regression", {"x": d["x"], "y": d["y"]}, x="x", y="y")
    best, se = out.rows("Best-fit values")[0], out.rows("Standard errors")[0]
    gof, f = out.rows("Goodness of fit")[0], out.rows("Is the slope")[0]
    c.check("Intercept", cert["coef"][0], best["inter"], 11)
    c.check("Slope", cert["coef"][1], best["slope"], 13)
    c.check("SE of intercept", cert["se"][0], se["se_inter"], 11)
    c.check("SE of slope", cert["se"][1], se["se_slope"], 11)
    c.check("Residual SD", cert["resid_sd"], gof["syx"], 11)
    c.check("R²", cert["r2"], gof["r2"], 13)
    c.check("F", cert["f"], f["f"], 11)


def _noint(i: int):
    def func(c):
        d = extracted(f"NoInt{i}")
        cert = d["certified"]
        out = app("linear_regression", d["data"], x="x", y="y", origin=True)
        c.check("Slope", cert["coef"][0], out.rows("Best-fit values")[0]["slope"], 13)
        c.check("SE of slope", cert["se"][0], out.rows("Standard errors")[0]["se_slope"], 12)
        c.check("R² (uncentred)", cert["r2"], out.rows("Goodness of fit")[0]["r2"], 13)
        gof = out.rows("Goodness of fit")[0]
        c.check("Residual sum of squares", cert["rss"], gof["syx"] ** 2 * gof["df"], 12)

    func.__name__ = f"noint{i}"
    case("linear_regression", f"StRD linear regression through the origin: NoInt{i}", "certified",
         f"{_NIST}, NoInt{i} (data/NoInt{i}.json)")(func)


_noint(1)
_noint(2)


def _multiple(c, name: str, terms: str | None, coef_digits: int, se_digits: int):
    d = extracted(name)
    cert = d["certified"]
    predictors = [k for k in d["data"] if k != "y"]
    options = dict(dep="y", covariates=predictors, standardized=False, vif=False, assumptions=False)
    if terms:
        options.update(interactions="custom", formula=terms)
    out = app("multiple_regression", d["data"], **options)
    rows = out.rows("Coefficients")
    c.each("Coefficient B", cert["coef"], [r["est"] for r in rows], coef_digits)
    c.each("SE of B", cert["se"], [r["se"] for r in rows], se_digits)
    c.check("Residual sum of squares", cert["rss"], out.row("ANOVA table", Source="Residual")["SS"], 11)
    if "r2" in cert:
        shown = out.row("Model summary", Measure="R²")["value"]       # shown with 4 significant digits
        c.check("R² (as displayed)", float(f"{cert['r2']:.4g}"), float(shown), 15)


def _powers(degree: int) -> str:
    return " + ".join(["`x`"] + [f"I(`x`^{k})" for k in range(2, degree + 1)])


@case("multiple_regression", "StRD linear regression: Longley (six collinear predictors)", "certified",
      f"{_NIST}, Longley (data/Longley.json)")
def longley(c):
    _multiple(c, "Longley", None, 11, 12)


@case("multiple_regression", "StRD linear regression: Pontius (quadratic)", "certified",
      f"{_NIST}, Pontius (data/Pontius.json)")
def pontius(c):
    _multiple(c, "Pontius", _powers(2), 11, 11)


def _wampler(i: int, coef_digits: int):
    def func(c):
        _multiple(c, f"Wampler{i}", _powers(5), coef_digits, 11)

    func.__name__ = f"wampler{i}"
    case("multiple_regression", f"StRD linear regression: Wampler{i} (fifth-degree polynomial)", "certified",
         f"{_NIST}, Wampler{i} (data/Wampler{i}.json)")(func)


_wampler(3, 8)
_wampler(4, 7)


def _wampler_exact(i: int):
    def func(c):
        d = extracted(f"Wampler{i}")
        c.declined = app_error("multiple_regression", d["data"], dep="y", covariates=["x"],
                               interactions="custom", formula=_powers(5))
        c.check("The app says why it declines", "yes",
                "yes" if "reproduce the outcome exactly" in c.declined else c.declined)

    func.__name__ = f"wampler{i}"
    case("multiple_regression", f"StRD linear regression: Wampler{i} (exact polynomial, no scatter)", "certified",
         f"{_NIST}, Wampler{i} (data/Wampler{i}.json)")(func)


_wampler_exact(1)
_wampler_exact(2)


@case("multiple_regression", "StRD linear regression: Filip (tenth-degree polynomial)", "certified",
      f"{_NIST}, Filip (data/Filip.json)")
def filip(c):
    d = extracted("Filip")
    c.declined = app_error("multiple_regression", d["data"], dep="y", covariates=["x"], interactions="custom",
                           formula=_powers(10))
    c.check("The app gives no number rather than a wrong one", "yes",
            "yes" if "collinearity" in c.declined else c.declined)


@case("nonlinear_regression", "StRD linear regression: Pontius with the built-in quadratic", "certified",
      f"{_NIST}, Pontius (data/Pontius.json)")
def pontius_curve(c):
    d = extracted("Pontius")
    cert = d["certified"]
    out = app("nonlinear_regression", d["data"], x="x", y=["y"], model="quadratic", ci_method="asymptotic")
    rows = out.rows("Best-fit values")
    c.each("Coefficient B", cert["coef"], [r["value"] for r in rows], 10)
    c.each("SE of B", cert["se"], [r["se"] for r in rows], 8)
    c.check("Residual sum of squares", cert["rss"], out.rows("Goodness of fit")[0]["ss"], 10)


# ------------------------------------------------------------------ nonlinear regression
# Eight NIST problems use a model the app has built in (some after a change of
# variable that leaves Y, and therefore the fit, unchanged). The app uses its
# own starting values, not NIST's.
NLS_DIGITS, NLS_SE_DIGITS = 8, 7


def _nls(name: str, label: str, model: str, mapping, constraints: str = "", x_of=lambda v: v, note: str = ""):
    """``mapping``: app parameter → (certified value, certified SE or None),
    both computed from the dictionary of certified b1, b2, …"""

    def func(c):
        d = nist_nonlinear(name)
        out = app("nonlinear_regression", {"x": [x_of(v) for v in d["x"]], "y": d["y"]}, x="x", y=["y"],
                  model=model, constraints=constraints, ci_method="asymptotic")
        for param, (value, se) in mapping(d["certified"]).items():
            row = out.row("Best-fit values", param=param)
            c.check(param, value, row["value"], NLS_DIGITS)
            if se is not None:
                c.check(f"SE of {param}", se, row["se"], NLS_SE_DIGITS)
        gof = out.rows("Goodness of fit")[0]
        c.check("Residual sum of squares", d["rss"], gof["ss"], 8)
        c.check("Residual standard deviation", d["resid_sd"], gof["syx"], 8)
        c.remark(f"NIST difficulty: {d['difficulty'].lower()}." + (f" {note}" if note else ""))

    func.__name__ = label
    case("nonlinear_regression", f"StRD nonlinear regression: {name} as “{model}”", "certified",
         f"{_NIST}, {name} (data/{name}.dat)")(func)


def _b(cert, key):
    return cert[key]


_nls("Misra1a", "misra1a", "exp_assoc", lambda b: {"Plateau": b["b1"], "K": b["b2"]}, constraints="Y0=0")
_nls("BoxBOD", "boxbod", "exp_assoc", lambda b: {"Plateau": b["b1"], "K": b["b2"]}, constraints="Y0=0")
_nls("DanWood", "danwood", "power", lambda b: {"A": b["b1"], "B": b["b2"]})
_nls("Misra1d", "misra1d", "michaelis_menten",
     lambda b: {"Vmax": b["b1"], "Km": (1 / b["b2"][0], b["b2"][1] / b["b2"][0] ** 2)},
     note="Km = 1/b2.")
_nls("Eckerle4", "eckerle4", "gaussian",
     lambda b: {"Amplitude": (b["b1"][0] / b["b2"][0], None), "Mean": b["b3"], "SD": b["b2"]},
     note="Amplitude = b1/b2.")
_nls("Rat42", "rat42_growth", "logistic_growth",
     lambda b: {"YM": b["b1"], "k": b["b3"], "Y0": (b["b1"][0] / (1 + math.exp(b["b2"][0])), None)},
     note="Y0 = b1/(1 + exp(b2)).")
_nls("Rat42", "rat42_doseresponse", "4pl_log",
     lambda b: {"Top": b["b1"], "HillSlope": b["b3"],
                "LogEC50": (b["b2"][0] / (b["b3"][0] * math.log(10)), None)},
     constraints="Bottom=0", x_of=lambda v: v / math.log(10),
     note="The 4-parameter logistic with Bottom = 0 and X = x/ln 10.")
_nls("Rat43", "rat43", "5pl",
     lambda b: {"Top": b["b1"], "HillSlope": b["b3"], "S": (1 / b["b4"][0], b["b4"][1] / b["b4"][0] ** 2),
                "EC50": (math.exp(b["b2"][0] / b["b3"][0]), None)},
     constraints="Bottom=0", x_of=math.exp,
     note="The 5-parameter logistic with Bottom = 0 and X = exp(x); S = 1/b4.")
_nls("MGH17", "mgh17", "exp_decay2",
     lambda b: {"Plateau": b["b1"], "SpanFast": b["b3"], "KFast": b["b5"], "SpanSlow": b["b2"], "KSlow": b["b4"]})


# ------------------------------------------------------------------ nonlinear regression, typed equations
# The other 19 NIST problems, each equation typed into the app as a user-defined equation. Every problem is run from
# both of NIST's starting points (typed as starting values) and, where the search succeeds, with the app's own
# automatic starting values. Parameters of the sum-of-exponentials and two-peak problems can come out in another
# order then, so only the sum of squares is compared for the automatic run.
_PEAKS = "b1*exp(-b2*x) + b3*exp(-(x-b4)^2/b5^2) + b6*exp(-(x-b7)^2/b8^2)"
_EXPS = "b1*exp(-b2*x) + b3*exp(-b4*x) + b5*exp(-b6*x)"
_CUBIC = "(b1 + b2*x + b3*x^2 + b4*x^3) / (1 + b5*x + b6*x^2 + b7*x^3)"
_TYPED = {
    "Chwirut1": "exp(-b1*x) / (b2 + b3*x)", "Chwirut2": "exp(-b1*x) / (b2 + b3*x)",
    "Lanczos1": _EXPS, "Lanczos2": _EXPS, "Lanczos3": _EXPS, "Gauss1": _PEAKS, "Gauss2": _PEAKS, "Gauss3": _PEAKS,
    "Misra1b": "b1 * (1 - (1 + b2*x/2)^(-2))", "Misra1c": "b1 * (1 - (1 + 2*b2*x)^(-0.5))",
    "Kirby2": "(b1 + b2*x + b3*x^2) / (1 + b4*x + b5*x^2)", "Hahn1": _CUBIC, "Thurber": _CUBIC,
    "Roszman1": "b1 - b2*x - atan(b3/(x - b4))/pi",
    "ENSO": "b1 + b2*cos(2*pi*x/12) + b3*sin(2*pi*x/12) + b5*cos(2*pi*x/b4) + b6*sin(2*pi*x/b4) "
            "+ b8*cos(2*pi*x/b7) + b9*sin(2*pi*x/b7)",
    "MGH09": "b1*(x^2 + x*b2) / (x^2 + x*b3 + b4)", "MGH10": "b1*exp(b2/(x + b3))", "Bennett5": "b1*(b2 + x)^(-1/b3)",
}
_NO_AUTO = ("Gauss2", "ENSO")     # automatic starting values end in another minimum on these two


def _typed(name: str, equation: str):
    def func(c):
        d = nist_nonlinear(name)
        # Lanczos1's data are exact to 14 digits, so its residuals (and the SEs from them) are rounding noise
        rss_digits, se_digits = (2, 2) if name == "Lanczos1" else (8, NLS_SE_DIGITS)
        for k, start in enumerate((*d["starts"], None)):
            if start is None and name in _NO_AUTO:
                c.remark("With automatic starting values the app does not find this solution; NIST's (typed as "
                         "starting values) are needed.")
                continue
            label = f"start {k + 1}" if start else "automatic start"
            out = app("nonlinear_regression", {"x": d["x"], "y": d["y"]}, x="x", y=["y"], model="custom",
                      equation="y = " + equation, ci_method="asymptotic",
                      start=", ".join(f"{p}={v!r}" for p, v in (start or {}).items()))
            gof = out.rows("Goodness of fit")[0]
            if start:
                for param, (value, se) in d["certified"].items():
                    row = out.row("Best-fit values", param=param)
                    c.check(f"{param}, {label}", value, row["value"], NLS_DIGITS)
                    c.check(f"SE of {param}, {label}", se, row["se"], se_digits)
            c.check(f"Residual sum of squares, {label}", d["rss"], gof["ss"], rss_digits)
            c.check(f"Residual standard deviation, {label}", d["resid_sd"], gof["syx"], rss_digits)
        c.remark(f"NIST difficulty: {d['difficulty'].lower()}.")

    func.__name__ = "typed_" + name.lower()
    case("nonlinear_regression", f"StRD nonlinear regression: {name} as a typed equation", "certified",
         f"{_NIST}, {name} (data/{name}.dat)")(func)


for _name, _equation in _TYPED.items():
    _typed(_name, _equation)


@case("global_curve_fit", "StRD nonlinear regression: Nelson as a global fit", "certified",
      f"{_NIST}, Nelson (data/Nelson.dat)")
def nelson(c):
    d = nist_nonlinear("Nelson")
    temps = [f"{t:g}" for t in sorted(set(d["x2"]))]      # second predictor: a known value per data set
    data = {"x1": d["x"], "logy": [math.log(v) for v in d["y"]], "temp": [f"{t:g}" for t in d["x2"]]}
    for k, start in enumerate((*d["starts"], None)):
        label = f"start {k + 1}" if start else "automatic start"
        out = app("global_curve_fit", data, x="x1", y=["logy"], group="temp", model="custom",
                  equation="y = b1 - b2*x*exp(-b3*x2)", values="x2 = " + ", ".join(temps), sharing="all", test="none",
                  ci_method="asymptotic", start=", ".join(f"{p}={v!r}" for p, v in (start or {}).items()))
        for param, (value, se) in d["certified"].items():
            row = out.row("Best-fit values", param=param)
            c.check(f"{param}, {label}", value, row["value"], NLS_DIGITS)
            c.check(f"SE of {param}, {label}", se, row["se"], NLS_SE_DIGITS)
        gof = out.rows("Goodness of fit")[0]
        c.check(f"Residual sum of squares, {label}", d["rss"], gof["ss"], 8)
        c.check(f"Residual standard deviation, {label}", d["resid_sd"], gof["syx"], 8)
    c.remark("The response is log(y) and the second predictor (temperature) is the known value of each of the four "
             "data sets; all parameters are shared.")
