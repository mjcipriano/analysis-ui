"""Drug-discovery analyses (synergy, non-compartmental PK) against a second
implementation written here in R from the published definitions, and against
closed-form results."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from vharness import R, app, case

SAMPLES = Path(__file__).resolve().parents[2] / "analysis_ui" / "sample_data"

# ================================================================= synergy
_R_SYNERGY = r"""
library(minpack.lm)
d <- data.frame(a = inp$a, b = inp$b, rep = inp$rep, y = inp$y)
A <- sort(unique(d$a)); B <- sort(unique(d$b))
mat <- function(s) unname(tapply(s$y, list(factor(s$a, A), factor(s$b, B)), mean))
reps <- lapply(sort(unique(d$rep)), function(r) mat(d[d$rep == r, ]))

# y = baseline + (top - baseline) z / (1 + z), z = (dose / EC50)^h; top fitted unless given
hill <- function(dose, y, baseline = 0, top = NULL) {
  x <- log10(dose); free <- is.null(top)
  pred <- function(p, x) { z <- exp(pmin(pmax(10^p[2] * log(10) * (x - p[1]), -700), 700))
    baseline + ((if (free) p[3] else top) - baseline) * z / (1 + z) }
  lo <- c(min(x) - 2, -1, if (free) 0); hi <- c(max(x) + 2, 1, if (free) 125)
  best <- NULL
  for (m in quantile(x, c(0.1, 0.35, 0.65, 0.9))) for (lh in c(0, 0.35)) {
    start <- c(m, lh, if (free) min(max(max(y), 5), 120))
    f <- nls.lm(start, lower = lo, upper = hi, fn = function(p) pred(p, x) - y,
                control = nls.lm.control(ftol = 1e-15, ptol = 1e-15, maxiter = 1000, maxfev = 10000))
    if (is.null(best) || sum(f$fvec^2) < sum(best$fvec^2)) best <- f
  }
  p <- best$par
  list(ec50 = 10^p[1], h = 10^p[2], top = if (free) p[3] else top,
       at = function(dose) ifelse(dose > 0, pred(p, log10(pmax(dose, 1e-300))), 0))
}

score <- function(E) {
  na <- length(A); nb <- length(B); i <- 2:na; j <- 2:nb
  ea <- E[, 1]; eb <- E[1, ]
  hsa <- E[i, j] - outer(ea[i], eb[j], pmax)
  bliss <- E[i, j] - (outer(ea[i], eb[j], "+") - outer(ea[i], eb[j]) / 100)
  ca <- hill(A[-1], E[-1, 1]); cb <- hill(B[-1], E[1, -1])
  need <- function(cur, y) if (y >= cur$top) Inf else cur$ec50 * (y / (cur$top - y))^(1 / cur$h)
  loewe <- matrix(0, na - 1, nb - 1)
  for (r in i) for (s in j) {
    f <- function(y) A[r] / need(ca, y) + B[s] / need(cb, y) - 1
    top <- max(ca$top, cb$top)
    loewe[r - 1, s - 1] <- E[r, s] - uniroot(f, c(top * 1e-9, top * (1 - 1e-12)), tol = 1e-12)$root
  }
  zip <- function(fixed) {
    ca <- hill(A[-1], E[-1, 1], top = fixed); cb <- hill(B[-1], E[1, -1], top = fixed)
    ya <- ca$at(A) / 1; yb <- cb$at(B)
    by_a <- matrix(NA, na, nb); by_b <- by_a
    for (s in j) by_a[i, s] <- hill(A[-1], E[-1, s], baseline = yb[s], top = fixed)$at(A[-1])
    for (r in i) by_b[r, j] <- hill(B[-1], E[r, -1], baseline = ya[r], top = fixed)$at(B[-1])
    (by_a[i, j] + by_b[i, j]) / 2 - (outer(ya[i], yb[j], "+") - outer(ya[i], yb[j]) / 100)
  }
  list(hsa = mean(hsa), bliss = mean(bliss), loewe = mean(loewe), zip = mean(zip(NULL)), zipfull = mean(zip(100)),
       ec50 = c(ca$ec50, cb$ec50), h = c(ca$h, cb$h), top = c(ca$top, cb$top))
}
per <- lapply(reps, score)
for (k in c("hsa", "bliss", "loewe", "zip", "zipfull")) {
  v <- sapply(per, `[[`, k)
  out[[k]] <- mean(v); out[[paste0(k, "_sem")]] <- sd(v) / sqrt(length(v))
  out[[paste0(k, "_lo")]] <- mean(v) - qt(0.975, length(v) - 1) * sd(v) / sqrt(length(v))
}
E <- mat(d)
s <- score(E); out$ec50 <- s$ec50; out$h <- s$h; out$top <- s$top

# Chou-Talalay from the mean matrix
me <- function(dose, e) {
  keep <- dose > 0 & e > 0 & e < 100
  x <- log10(dose[keep]); y <- log10(e[keep] / (100 - e[keep])); f <- lm(y ~ x)
  list(m = unname(coef(f)[2]), dm = unname(10^(-coef(f)[1] / coef(f)[2])), r = cor(x, y))
}
ma <- me(A, E[, 1]); mb <- me(B, E[1, ])
dx <- function(f, fa) f$dm * (fa / (1 - fa))^(1 / f$m)
ci <- c()
for (r in 2:length(A)) for (s in 2:length(B)) { fa <- E[r, s] / 100
  ci <- c(ci, A[r] / dx(ma, fa) + B[s] / dx(mb, fa)) }
out$ci <- ci
out$dm <- c(ma$dm, mb$dm); out$m <- c(ma$m, mb$m); out$r <- c(ma$r, mb$r)
"""

_DOSE_A, _DOSE_B, _RESP = "Drug A (µM)", "Drug B (µM)", "Inhibition (%)"


def _matrix_sample():
    d = pd.read_csv(SAMPLES / "synergy_matrix.csv")
    data = {c: d[c].tolist() for c in d.columns}
    return data, {"a": d[_DOSE_A], "b": d[_DOSE_B], "rep": d["Replicate"], "y": d[_RESP]}


@case("drug_synergy", "Synergy scores and combination index of a 6 × 6 matrix in triplicate", "independent",
      "the model definitions written out in R (curves fitted with minpack.lm, Loewe solved with uniroot, "
      "median-effect lines with lm)")
def _synergy_models(rec):
    data, inputs = _matrix_sample()
    ref = R(_R_SYNERGY, **inputs)
    opts = dict(layout="long", dose_a=_DOSE_A, dose_b=_DOSE_B, response=_RESP, replicate="Replicate")
    out = app("drug_synergy", data, **opts)
    for key, name in (("hsa", "HSA"), ("bliss", "Bliss"), ("loewe", "Loewe"), ("zip", "ZIP")):
        row = out.row("Synergy scores", model=name)
        exact = key in ("hsa", "bliss")
        rec.check(f"{name} score", ref[key], row["score"], 9 if exact else 4)
        rec.check(f"{name} SEM", ref[f"{key}_sem"], row["sem"], 9 if exact else 3)
        rec.check(f"{name} 95% CI low", ref[f"{key}_lo"], row["lo"], 9 if exact else 3)
    for i, row in enumerate(out.rows("Each drug alone")):
        rec.check(f"single-drug EC50 [{i + 1}]", ref["ec50"][i], row["ec50"], 4)
        rec.check(f"single-drug Hill slope [{i + 1}]", ref["h"][i], row["h"], 4)
        rec.check(f"single-drug maximum [{i + 1}]", ref["top"][i], row["emax"], 4)
    for i, row in enumerate(out.rows("Median-effect fits")):
        rec.check(f"median-effect dose [{i + 1}]", ref["dm"][i], row["dm"], 9)
        rec.check(f"median-effect slope [{i + 1}]", ref["m"][i], row["m"], 9)
        rec.check(f"median-effect r [{i + 1}]", ref["r"][i], row["r"], 9)
    rec.each("combination index", ref["ci"], [row["ci"] for row in out.rows("Combination index")], 9)
    full = app("drug_synergy", data, **opts, zip_efficacy="full", combination_index=False)
    rec.check("ZIP score, curves reaching 100 %", ref["zipfull"], full.row("Synergy scores", model="ZIP")["score"], 4)


@case("drug_synergy", "A combination built to be exactly Bliss independent", "independent",
      "closed form: effects generated as E_A + E_B − E_A·E_B have no excess over Bliss")
def _synergy_null(rec):
    doses = [0.0, 0.1, 0.3, 1.0, 3.0]

    def curve(d, ec50):
        return 0.0 if d == 0 else 90 * d ** 1.5 / (d ** 1.5 + ec50 ** 1.5)
    a, b, y = [], [], []
    for x in doses:
        for z in doses:
            ea, eb = curve(x, 0.5), curve(z, 0.8)
            a.append(x)
            b.append(z)
            y.append(ea + eb - ea * eb / 100)
    out = app("drug_synergy", {"A": a, "B": b, "E": y}, layout="long", dose_a="A", dose_b="B", response="E",
              combination_index=False)
    rec.check("Bliss score", 0.0, out.row("Synergy scores", model="Bliss")["score"], abs_tol=1e-9)
    rec.check("EC50 of the first drug", 0.5, out.rows("Each drug alone")[0]["ec50"], 6)
    rec.check("maximum of the second drug", 90.0, out.rows("Each drug alone")[1]["emax"], 6)


# ===================================================================== PK
_R_NCA = r"""
d <- data.frame(id = inp$id, t = inp$t, c = inp$c, stringsAsFactors = FALSE)
dose <- inp$dose          # mg
nca <- function(s, method) {
  s <- s[order(s$t), ]
  below <- s$c == "BLQ"
  conc <- suppressWarnings(as.numeric(s$c))
  first <- which(!below & conc > 0)[1]
  conc[below & seq_along(conc) < first] <- 0
  keep <- !is.na(conc)                      # later below-limit samples are left out
  t <- s$t[keep]; conc <- conc[keep]
  imax <- which.max(conc); last <- max(which(conc > 0))
  auc <- 0; aumc <- 0
  for (i in seq_len(last - 1)) {
    t1 <- t[i]; t2 <- t[i + 1]; c1 <- conc[i]; c2 <- conc[i + 1]
    if (method == "linlog" && c2 < c1 && c2 > 0) {
      k <- log(c1 / c2) / (t2 - t1)                      # exponential between the two samples
      auc <- auc + integrate(function(u) c1 * exp(-k * (u - t1)), t1, t2, rel.tol = 1e-12)$value
      aumc <- aumc + integrate(function(u) u * c1 * exp(-k * (u - t1)), t1, t2, rel.tol = 1e-12)$value
    } else {
      auc <- auc + (c1 + c2) / 2 * (t2 - t1)
      aumc <- aumc + (t1 * c1 + t2 * c2) / 2 * (t2 - t1)
    }
  }
  use <- which(conc > 0 & t > t[imax])
  best <- NULL
  for (n in 3:length(use)) {
    u <- tail(use, n); f <- lm(log(conc[u]) ~ t[u]); if (coef(f)[2] >= 0) next
    adj <- summary(f)$adj.r.squared
    if (is.null(best) || adj > best$adj + 1e-4 || (adj >= best$adj - 1e-4 && n > best$n))
      best <- list(adj = adj, n = n, lz = -unname(coef(f)[2]))
  }
  lz <- best$lz; clast <- conc[last]; tlast <- t[last]
  inf <- auc + clast / lz
  mrt <- (aumc + tlast * clast / lz + clast / lz^2) / inf
  # ng/mL = µg/L, so dose in µg divided by AUC in ng·h/mL is L/h
  cl <- dose * 1000 / inf
  list(cmax = conc[imax], tmax = t[imax], auc_last = auc, auc_inf = inf, half_life = log(2) / lz,
       adj_r2 = best$adj, lz_n = best$n, mrt = mrt, cl = cl, vz = cl / lz)
}
ids <- unique(d$id)
for (m in c("linlog", "linear")) {
  res <- lapply(ids, function(i) nca(d[d$id == i, ], m))
  for (k in names(res[[1]])) out[[paste(m, k, sep = "_")]] <- sapply(res, `[[`, k)
}
gm <- function(x) exp(mean(log(x)))
grp <- inp$group[match(ids, d$id)]
for (g in unique(grp)) for (k in c("cmax", "auc_inf")) {
  x <- out[[paste0("linlog_", k)]][grp == g]
  out[[paste(k, g, "gmean")]] <- gm(x)
  out[[paste(k, g, "gcv")]] <- 100 * sqrt(exp(var(log(x))) - 1)
}
out$ids <- ids; out$groups <- unique(grp)
"""


@case("pk_nca", "Oral profiles of eight subjects with below-limit samples", "independent",
      "the non-compartmental definitions written out in R (areas of the exponential segments by numerical "
      "integration, terminal slopes with lm)")
def _nca_oral(rec):
    d = pd.read_csv(SAMPLES / "pk_oral.csv", dtype={"Concentration (ng/mL)": str}, keep_default_na=False)
    conc = d["Concentration (ng/mL)"].tolist()
    ref = R(_R_NCA, id=d["Subject"], t=d["Time (h)"].astype(float), c=conc, group=d["Formulation"], dose=100.0)
    data = {"Subject": d["Subject"].tolist(), "Formulation": d["Formulation"].tolist(),
            "Time": d["Time (h)"].astype(float).tolist(),
            "Conc": [v if v == "BLQ" or v == "" else float(v) for v in conc]}
    opts = dict(layout="long", time="Time", conc="Conc", subject="Subject", group="Formulation", dose=100.0,
                dose_unit="mg", conc_unit="ng/mL")
    for method, label in (("linlog", "linear up / log down"), ("linear", "linear trapezoids")):
        out = app("pk_nca", data, **opts, auc_method=method)
        exposure = out.rows("Exposure")
        disposition = out.rows("Elimination and disposition")
        for key, rows, digits in (("cmax", exposure, 12), ("tmax", exposure, 12), ("auc_last", exposure, 9),
                                  ("auc_inf", exposure, 9), ("half_life", disposition, 9),
                                  ("adj_r2", disposition, 8), ("lz_n", disposition, 12), ("mrt", disposition, 9),
                                  ("cl", disposition, 9), ("vz", disposition, 9)):
            rec.each(f"{key}, {label}", ref[f"{method}_{key}"], [row[key] for row in rows], digits)
        if method == "linlog":
            for g in ref["groups"]:
                for key, name in (("cmax", "Cmax"), ("auc_inf", "AUC 0–∞")):
                    row = out.row("Summary", param=name, group=g)
                    rec.check(f"geometric mean of {name}, {g}", ref[f"{key} {g} gmean"], row["gmean"], 9)
                    rec.check(f"geometric CV of {name}, {g}", ref[f"{key} {g} gcv"], row["gcv"], 8)


@case("pk_nca", "An intravenous bolus that follows one exponential exactly", "independent",
      "closed form of the one-compartment model: AUC = C0/k, MRT = 1/k, CL = dose/AUC, V = CL/k")
def _nca_bolus(rec):
    c0, k, dose = 100.0, 0.3, 10.0                       # µg/mL, 1/h, mg
    times = [0.25, 0.5, 1.0, 2.0, 4.0, 6.0, 8.0, 12.0]
    out = app("pk_nca", {"t": times, "c": [c0 * math.exp(-k * t) for t in times]}, layout="long", time="t",
              conc="c", route="iv_bolus", dose=dose, dose_unit="mg", conc_unit="µg/mL")
    e, d = out.rows("Exposure")[0], out.rows("Elimination and disposition")[0]
    rec.check("C0", c0, e["c0"], 10)
    rec.check("AUC 0–∞", c0 / k, e["auc_inf"], 10)
    rec.check("half-life", math.log(2) / k, d["half_life"], 10)
    rec.check("MRT", 1 / k, d["mrt"], 10)
    rec.check("clearance (L/h)", dose * k / c0, d["cl"], 10)
    rec.check("volume of distribution (L)", dose / c0, d["vz"], 10)
    rec.check("steady-state volume (L)", dose / c0, d["vss"], 10)


@case("pk_nca", "A constant-rate infusion", "independent",
      "closed form of the one-compartment model with a finely sampled profile: AUC = dose/CL, MRT = 1/k")
def _nca_infusion(rec):
    cl, v, dose, tinf = 5.0, 20.0, 100.0, 2.0            # L/h, L, mg, h
    k, rate = cl / v, dose / tinf
    times = [i / 100 for i in range(1, 2401)]
    conc = [rate / cl * (1 - math.exp(-k * min(t, tinf))) * math.exp(-k * max(t - tinf, 0)) for t in times]
    out = app("pk_nca", {"t": times, "c": conc}, layout="long", time="t", conc="c", route="iv_infusion",
              tinf=tinf, dose=dose, dose_unit="mg", conc_unit="mg/L")
    e, d = out.rows("Exposure")[0], out.rows("Elimination and disposition")[0]
    rec.check("AUC 0–∞", dose / cl, e["auc_inf"], 5)
    rec.check("half-life", math.log(2) / k, d["half_life"], 8)
    rec.check("MRT", 1 / k, d["mrt"], 4)
    rec.check("clearance (L/h)", cl, d["cl"], 5)
    rec.check("volume of distribution (L)", v, d["vz"], 5)
