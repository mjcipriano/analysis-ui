"""Pre-computed summary tables (mean, SD or SEM, N) as input.

The wire contract: ``layout="summary"`` with ``mean=<column>``,
``error=<column>``, ``error_type="sd"|"sem"`` and ``n=<column>``, one row per
group (or per combination of factor levels, or per series and X). Graph types
keep the SD / SEM column in ``error_col`` because their ``error`` option is the
kind of error bar to draw.

Nothing here registers an analysis; analyses and graphs share this reader.

Several calculations reuse the raw-data code through :func:`pseudo_values`:
*n* numbers with exactly the given mean and SD. Everything that depends only on
n, mean and SD (t tests, ANOVA, linear and nonlinear least squares, …) then
gives the same answer as the raw values would; anything that looks at
individual values (ranks, pairs, medians, normality) must not use them.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ..core import AnalysisError, Context, opt

SUMMARY = "summary"
SUMMARY_CHOICE = (SUMMARY, "Summary values: mean, SD or SEM, and N")
ERROR_TYPES = [("sd", "SD (standard deviation)"), ("sem", "SEM (standard error of the mean)")]
#: most values the reconstructed data of one analysis may hold (sum of all N)
MAX_TOTAL_N = 1_000_000

VISIBLE = {"layout": SUMMARY}


def is_summary(ctx: Context) -> bool:
    return ctx.opt("layout") == SUMMARY


# ---------------------------------------------------------------- options
def summary_options(section: str = "Data", error_name: str = "error") -> list[dict]:
    """The four options describing a summary table (shown for the summary layout)."""
    return [
        opt.variable("mean", "Means", opt.CONTINUOUS, section=section, visible=dict(VISIBLE),
                     help="The column holding the mean of each group."),
        opt.variable(error_name, "SD or SEM", opt.CONTINUOUS, section=section, visible=dict(VISIBLE),
                     required=error_name == "error",
                     help="The column holding the standard deviation or the standard error of each mean."),
        opt.choice("error_type", "That column holds", ERROR_TYPES, default="sd", section=section,
                   visible=dict(VISIBLE),
                   help="Say whether the numbers are SDs or SEMs. Mixing them up changes every result."),
        opt.variable("n", "N (number of values)", opt.CONTINUOUS, section=section, visible=dict(VISIBLE),
                     help="The column holding how many values each mean was calculated from."),
    ]


def with_summary(layout_options: list[dict], section: str = "Data", error_name: str = "error") -> list[dict]:
    """Add the summary layout to the options of :func:`opt.group_layout`."""
    out = []
    for o in layout_options:
        if o["name"] == "layout":
            o = dict(o, choices=o["choices"] + [{"value": SUMMARY_CHOICE[0], "label": SUMMARY_CHOICE[1]}])
        elif o["name"] == "group":
            o = dict(o, visible={"layout": ["long", SUMMARY]})
        out.append(o)
    return out + summary_options(section, error_name)


# ----------------------------------------------------------------- reading
@dataclass
class SummaryTable:
    """``data``: one row per group with columns ``k0, k1, …`` (the keys, in the
    order asked for), ``mean``, ``sd`` (NaN when unknown) and ``n`` (int)."""
    data: pd.DataFrame
    keys: list[str]                               # the user's column names behind k0, k1 …
    mean_name: str
    error_name: str
    n_name: str
    error_type: str
    notes: list[str] = field(default_factory=list)

    @property
    def value_name(self) -> str:
        """What the measured quantity can be called on an axis."""
        return "Value" if self.mean_name.strip().lower() == "mean" else self.mean_name

    def levels(self, i: int = 0) -> list[str]:
        return [str(v) for v in self.data[f"k{i}"].cat.categories]


def _join(labels) -> str:
    return " · ".join(str(v) for v in labels)


def _check_error_type(name: str, error_type: str) -> str | None:
    """A warning when the column name contradicts the SD / SEM setting."""
    words = set(re.split(r"[^a-z]+", name.lower()))
    if error_type == "sd" and words & {"sem", "se", "stderr"} and not words & {"sd", "stdev"}:
        return (f"The column “{name}” looks like a standard error, but it is being read as SDs. "
                "Check the “That column holds” setting.")
    if error_type == "sem" and words & {"sd", "stdev", "std"} and not words & {"sem", "se", "error"}:
        return (f"The column “{name}” looks like a standard deviation, but it is being read as SEMs. "
                "Check the “That column holds” setting.")
    return None


def read_summary(ctx: Context, keys: list[str], *, numeric_keys: tuple[str, ...] = (),
                 error_option: str = "error", require_sd: bool = True, unique: int | None = None) -> SummaryTable:
    """Read and check a summary table.

    ``keys`` are the columns that identify a row (group, factors, series, X);
    those listed in ``numeric_keys`` are numbers, the others categories.
    ``unique``: how many leading keys must identify a row (default: all).
    With ``require_sd`` every group with N > 1 needs an SD / SEM.
    """
    mean_name = ctx.var("mean")
    error_name = ctx.var(error_option, required=require_sd)
    n_name = ctx.var("n")
    error_type = ctx.opt("error_type", "sd")
    roles = [*keys, mean_name, *([error_name] if error_name else []), n_name]
    for name in roles:
        ctx.column(name)
        if roles.count(name) > 1:
            raise AnalysisError(f"The column “{name}” is used in more than one role. The groups, the means, "
                                "the SD or SEM and N each need their own column.")
    out = pd.DataFrame(index=range(len(ctx.df)))
    for i, name in enumerate(keys):
        col = ctx.numeric(name) if name in numeric_keys else ctx.factor(name)
        out[f"k{i}"] = col.reset_index(drop=True)
    out["mean"] = ctx.numeric(mean_name).to_numpy()
    out["err"] = ctx.numeric(error_name).to_numpy() if error_name else np.nan
    out["n"] = ctx.numeric(n_name).to_numpy()
    notes: list[str] = []
    warn = _check_error_type(error_name, error_type) if error_name else None
    if warn:
        notes.append(warn)

    stats_cols = ["mean", "err", "n"]
    out = out[~out[stats_cols].isna().all(axis=1)]                     # blank rows are padding
    key_cols = [f"k{i}" for i in range(len(keys))]
    missing_key = out[key_cols].isna().any(axis=1) if key_cols else pd.Series(False, index=out.index)
    if missing_key.any():
        k = int(missing_key.sum())
        notes.append(f"{k} row{'' if k == 1 else 's'} without a group label (or X value) "
                     f"{'was' if k == 1 else 'were'} left out.")
        out = out[~missing_key]
    label = lambda row: _join(f"{row[c]:g}" if keys[i] in numeric_keys else row[c]     # noqa: E731
                              for i, c in enumerate(key_cols))
    no_mean = out["mean"].isna()
    if no_mean.any():
        notes.append("Left out because the mean is missing: "
                     + ", ".join(f"“{label(r)}”" for _, r in out[no_mean].head(6).iterrows()) + ".")
        out = out[~no_mean]
    if out.empty:
        raise AnalysisError("There are no rows with a mean in the summary table.")

    sds = []
    for _, row in out.iterrows():
        who, n, err = label(row), row["n"], row["err"]
        if not math.isfinite(n):
            raise AnalysisError(f"N is missing for “{who}”. Every mean needs the number of values behind it.")
        if n < 1 or abs(n - round(n)) > 1e-9:
            raise AnalysisError(f"N for “{who}” is {n:g}, but it must be a whole number of at least 1.")
        if math.isfinite(err) and err < 0:
            raise AnalysisError(f"The {error_type.upper()} for “{who}” is negative ({err:g}).")
        n = int(round(n))
        if n == 1:
            sd = math.nan                                              # one value has no spread
        elif math.isfinite(err):
            sd = err * math.sqrt(n) if error_type == "sem" else err
        else:
            if require_sd:
                raise AnalysisError(f"The {error_type.upper()} is missing for “{who}” (N = {n}).")
            sd = math.nan
        sds.append(sd)
    out = out.assign(sd=sds, n=out["n"].round().astype(int)).drop(columns="err").reset_index(drop=True)

    uniq = key_cols[:len(key_cols) if unique is None else unique]
    if uniq:
        dup = out.duplicated(uniq, keep=False)
        if dup.any():
            row = out[dup].iloc[0]
            who = _join(f"{row[c]:g}" if keys[i] in numeric_keys else row[c] for i, c in enumerate(uniq))
            raise AnalysisError(
                f"“{who}” appears in more than one row. A summary table needs exactly one row per group "
                "(or per combination of factor levels, or per series and X value). If your rows are single "
                "values, choose a raw-data layout instead.")
    total = int(out["n"].sum())
    if total > MAX_TOTAL_N:
        raise AnalysisError(f"The N values add up to {total:,}; summary tables are limited to "
                            f"{MAX_TOTAL_N:,} values in total.")
    for i, name in enumerate(keys):
        if name not in numeric_keys:
            out[f"k{i}"] = out[f"k{i}"].cat.remove_unused_categories()
    return SummaryTable(out, list(keys), mean_name, error_name or "", n_name, error_type, notes)


# ------------------------------------------------------------ pseudo values
def pseudo_values(n: int, mean: float, sd: float) -> np.ndarray:
    """``n`` numbers whose mean and sample SD are exactly ``mean`` and ``sd``
    (all equal to the mean when n = 1 or the SD is 0 or unknown)."""
    n = int(n)
    if n < 2 or not math.isfinite(sd) or sd == 0:
        return np.full(n, float(mean))
    z = np.arange(n, dtype=float) - (n - 1) / 2.0
    z /= math.sqrt(float(np.dot(z, z)) / (n - 1))
    return mean + sd * z


def expand(table: SummaryTable) -> pd.DataFrame:
    """Reconstructed rows: the key columns ``k0 …`` plus ``value``."""
    d = table.data
    idx = np.repeat(np.arange(len(d)), d["n"].to_numpy())
    keys = [c for c in d.columns if c.startswith("k")]
    out = d.iloc[idx][keys].reset_index(drop=True)
    out["value"] = np.concatenate([pseudo_values(r.n, r.mean, r.sd) for r in d.itertuples()])
    return out


def constant(mean: float, sd: float) -> bool:
    return not math.isfinite(sd) or sd <= 1e-12 * abs(mean)      # relative: data may be in mol/L


def graph_options(ctx: Context) -> dict:
    """Options for a one-click graph of the same summary table."""
    out = {"layout": SUMMARY, "group": ctx.options.get("group"), "mean": ctx.options.get("mean"),
           "error_col": ctx.options.get("error"), "error_type": ctx.opt("error_type", "sd"),
           "n": ctx.options.get("n"), "error": ctx.opt("error_type", "sd")}
    return {k: v for k, v in out.items() if v}


def source_note(table: SummaryTable, impossible: str) -> str:
    """The sentence every result computed from a summary table carries."""
    return (f"Computed from summary data: “{table.mean_name}” (mean), “{table.error_name}” "
            f"({table.error_type.upper()}) and “{table.n_name}” (N). The results equal those of the raw values "
            f"as far as these numbers are exact (rounded means and SDs give slightly different P values). "
            f"Not possible without the raw values: {impossible}.")
