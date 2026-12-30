"""Multivariate methods, diagnostics and agreement."""
from __future__ import annotations

import math

import numpy as np

from vharness import R, app, case, rdata


def _arrests():
    d = rdata("USArrests")
    return {k: [float(v) for v in d[k]] for k in ("Murder", "Assault", "UrbanPop", "Rape")}


@case("pca", "Principal component analysis", "independent", "R prcomp; R data set USArrests")
def pca(c):
    data = _arrests()
    ref = R("""p <- prcomp(datasets::USArrests, scale. = TRUE); out$eig <- p$sdev^2
out$load <- unname(sweep(p$rotation, 2, p$sdev, '*')); out$sc <- unname(p$x)""")
    out = app("pca", data, variables=list(data), select="fixed", n_components=2, show_scores=True)
    c.each("Eigenvalue", ref["eig"], [r["eig"] for r in out.rows("Eigenvalues")], 11)
    load, scores = np.array(ref["load"]), np.array(ref["sc"])
    for j in range(2):                                    # the sign of a component is arbitrary
        got = np.array([r[f"pc{j}"] for r in out.rows("Loadings")])
        sign = np.sign(got @ load[:, j])
        c.each(f"Loading PC{j + 1}", sign * load[:, j], got, 10)
        got = np.array([r[f"pc{j}"] for r in out.rows("PC scores")])[:8]
        c.each(f"Score PC{j + 1}", sign * scores[:8, j], got, 9)


@case("kmeans", "K-means clustering", "independent", "R kmeans with 200 random starts; R data set USArrests")
def kmeans(c):
    data = _arrests()
    ref = R("""set.seed(1); k <- kmeans(scale(datasets::USArrests), 4, nstart = 200, iter.max = 100)
out$tot <- k$tot.withinss; out$size <- sort(k$size); out$bet <- k$betweenss""")
    out = app("kmeans", data, variables=list(data), k_mode="fixed", k=4)
    ss = {r["src"]: r["ss"] for r in out.rows("Sums of squares")}
    c.check("Total within-cluster sum of squares", ref["tot"], ss["Within clusters"], 10)
    c.check("Between-cluster sum of squares", ref["bet"], ss["Between clusters"], 10)
    c.each("Cluster size (sorted)", ref["size"], sorted(r["n"] for r in out.rows("Clusters")), 15)


def _same_partition(a, b) -> int:
    """Number of items that would have to move for two labelings to agree."""
    from scipy.optimize import linear_sum_assignment
    la, lb = sorted(set(a)), sorted(set(b))
    table = np.array([[sum(x == i and y == j for x, y in zip(a, b)) for j in lb] for i in la])
    r, col = linear_sum_assignment(-table)
    return int(len(a) - table[r, col].sum())


@case("hclust", "Hierarchical clustering (Ward and average linkage)", "independent",
      "R hclust (ward.D2 and average) and cutree; R data set USArrests")
def hclust(c):
    data = _arrests()
    ref = R("""d <- dist(scale(datasets::USArrests))
w <- hclust(d, 'ward.D2'); a <- hclust(d, 'average')
out$w <- unname(cutree(w, 4)); out$a <- unname(cutree(a, 4))
out$cw <- cor(d, cophenetic(w)); out$ca <- cor(d, cophenetic(a))""")
    for linkage, key in (("ward", "w"), ("average", "a")):
        out = app("hclust", data, variables=list(data), linkage=linkage, k=4)
        got = [r["cluster"] for r in out.rows("Cluster membership")]
        c.check(f"{linkage}: items in a different cluster", 0, _same_partition(ref[key], got), 15)
        shown = out.row("Hierarchical clustering", item="Cophenetic")["value"]
        c.check(f"{linkage}: cophenetic correlation (as displayed)", float(f"{ref['c' + key]:.3g}"), float(shown), 15)


@case("reliability", "Cronbach's alpha and item statistics", "independent",
      "the alpha formulas written out in NumPy; R data set attitude")
def alpha(c):
    d = rdata("attitude")
    cols = ["rating", "complaints", "privileges", "learning", "raises"]
    X = np.column_stack([d[k] for k in cols]).astype(float)

    def a(M):
        k = M.shape[1]
        return k / (k - 1) * (1 - M.var(axis=0, ddof=1).sum() / M.sum(axis=1).var(ddof=1))

    Rm = np.corrcoef(X, rowvar=False)
    k = len(cols)
    rbar = (Rm.sum() - k) / (k * (k - 1))
    out = app("reliability", {key: d[key] for key in cols}, variables=cols, omega=False)
    get = lambda m: out.row("Scale reliability", Measure=m)["value"]  # noqa: E731
    c.check("Cronbach's alpha", a(X), get("Cronbach"), 11)
    c.check("Standardized alpha", k * rbar / (1 + (k - 1) * rbar), get("Standardized"), 11)
    c.check("Average inter-item correlation", rbar, get("Average"), 11)
    items = out.rows("Item statistics")
    c.each("Alpha if item dropped", [a(np.delete(X, j, axis=1)) for j in range(k)], [r["dropped"] for r in items], 10)
    c.each("Item-rest correlation",
           [np.corrcoef(X[:, j], np.delete(X, j, axis=1).sum(axis=1))[0, 1] for j in range(k)],
           [r["rest"] for r in items], 10)


@case("factor_analysis", "Maximum-likelihood factor analysis, two factors with varimax", "independent",
      "R stats::factanal (the app uses the psych package); R data set of six ability tests (ability.cov)")
def factor(c):
    # raw scores with exactly the published covariance matrix of ability.cov
    ref = R("""S <- datasets::ability.cov$cov; n <- datasets::ability.cov$n.obs
set.seed(1); Z <- scale(matrix(rnorm(n*6), n, 6), scale = FALSE); Z <- Z %*% solve(chol(cov(Z))) %*% chol(S)
f <- factanal(Z, 2, rotation = 'varimax'); out$x <- unname(Z); out$u <- unname(f$uniquenesses)
out$load <- unname(unclass(f$loadings))""")
    X = np.array(ref["x"])
    names = ["general", "picture", "blocks", "maze", "reading", "vocab"]
    out = app("factor_analysis", {n: X[:, i].tolist() for i, n in enumerate(names)}, variables=names,
              n_method="fixed", n_factors=2, hide_below=0, sort_loadings=False, adequacy=False)
    rows = out.tables("Factor loadings")[0]["rows"] if out.tables("Factor loadings") else out.tables("Loadings")[0]["rows"]
    by_item = {r.get("item", r.get("Item", r.get("Variable"))): r for r in rows}
    u = [next(v for k, v in by_item[n].items() if k.lower().startswith("uniq")) for n in names]
    c.each("Uniqueness", ref["u"], u, 3, note="two iterative optimisers")
    keys = [k for k in by_item[names[0]] if k not in ("item", "Item", "Variable")
            and not k.lower().startswith(("uniq", "comm", "h2", "complex"))][:2]
    got = np.array([[by_item[n][k] for k in keys] for n in names], float)
    load = np.array(ref["load"])
    # factors may come in either order and with either sign
    order = [int(np.argmax(np.abs(load.T @ got[:, j]))) for j in range(2)]
    for j in range(2):
        col = load[:, order[j]]
        col = col * np.sign(col @ got[:, j])
        for i, n in enumerate(names):
            c.check(f"Loading {n}, factor {j + 1}", float(col[i]), float(got[i, j]), abs_tol=2e-3)


@case("icc_agreement", "Intraclass correlation coefficients", "independent",
      "psych::ICC; the ratings of Shrout & Fleiss (1979), as in ?psych::ICC")
def icc(c):
    ratings = [[9, 2, 5, 8], [6, 1, 3, 2], [8, 4, 6, 8], [7, 1, 2, 6], [10, 5, 6, 9], [6, 2, 4, 7]]
    ref = R("""x <- matrix(inp$x, ncol = 4, byrow = TRUE); r <- psych::ICC(x, lmer = FALSE)$results
out$icc <- r$ICC; out$lo <- r[, 'lower bound']; out$hi <- r[, 'upper bound']; out$F <- r$F; out$p <- r$p""",
            x=[v for row in ratings for v in row])
    cols = {f"j{j + 1}": [float(row[j]) for row in ratings] for j in range(4)}
    out = app("icc_agreement", cols, variables=list(cols))
    rows = out.rows("Intraclass")
    c.each("ICC", ref["icc"], [r["icc"] for r in rows], 10)
    c.each("95% CI lower", ref["lo"], [r["lo"] for r in rows], 8)
    c.each("95% CI upper", ref["hi"], [r["hi"] for r in rows], 8)
    c.each("F", ref["F"], [r["F"] for r in rows], 10)


@case("cohen_kappa", "Cohen's kappa, unweighted and weighted", "independent",
      "psych::cohen.kappa (quadratic weights) and statsmodels cohens_kappa")
def kappa(c):
    from statsmodels.stats.inter_rater import cohens_kappa
    table = [[22, 2, 2, 0], [5, 7, 14, 0], [0, 2, 36, 0], [0, 1, 17, 10]]
    a, b = [], []
    for i, row in enumerate(table):
        for j, n in enumerate(row):
            a += [float(i + 1)] * n
            b += [float(j + 1)] * n
    for weights, wt in (("none", None), ("linear", "linear"), ("quadratic", "quadratic")):
        ref = cohens_kappa(np.array(table), wt=wt)
        out = app("cohen_kappa", {"a": a, "b": b}, rater_a="a", rater_b="b", weights=weights)
        row = out.rows("Cohen's kappa")[-1]
        c.check(f"Kappa ({weights})", ref.kappa, row["kappa"], 11)
        c.check(f"SE ({weights})", math.sqrt(ref.var_kappa), row["se"], 9)
        c.check(f"95% CI lower ({weights})", ref.kappa_low, row["lo"], 8)
    ref = R("""r <- psych::cohen.kappa(cbind(inp$a, inp$b)); out$k <- r$kappa; out$w <- r$weighted.kappa""", a=a, b=b)
    rows = app("cohen_kappa", {"a": a, "b": b}, rater_a="a", rater_b="b", weights="quadratic").rows("Cohen's kappa")
    c.check("Kappa, psych", ref["k"], rows[0]["kappa"], 11)
    c.check("Quadratic-weighted kappa, psych", ref["w"], rows[1]["kappa"], 11)


@case("bland_altman", "Bland–Altman bias and limits of agreement", "independent",
      "the formulas of Bland & Altman (1986) written out in R; R data sets women (two scalings)")
def bland(c):
    d = rdata("women")
    a = [float(v) for v in d["weight"]]
    b = [v * 1.03 + ((i * 7) % 5 - 2) for i, v in enumerate(a)]
    ref = R("""d <- inp$a - inp$b; n <- length(d); m <- mean(d); s <- sd(d); t <- qt(.975, n-1)
out$bias <- m; out$sd <- s; out$ci <- m + c(-1, 1)*t*s/sqrt(n)
out$loa <- m + c(-1, 1)*1.96*s; se <- s*sqrt(3/n)     # the multiplier and standard error of the 1986 paper
out$loci <- c(out$loa[1] + c(-1,1)*t*se, out$loa[2] + c(-1,1)*t*se)
f <- lm(d ~ I((inp$a + inp$b)/2)); out$slope <- unname(coef(f)[2])""", a=a, b=b)
    out = app("bland_altman", {"a": a, "b": b}, method_a="a", method_b="b")
    rows = {r["stat"].split(" (")[0]: r for r in out.rows("Bland–Altman")}
    c.check("Bias", ref["bias"], rows["Bias"]["value"], 11)
    c.check("SD of the differences", ref["sd"], rows["SD of bias"]["value"], 11)
    c.check("Bias CI lower", ref["ci"][0], rows["Bias"]["lo"], 10)
    lower, upper = rows["Lower 95% limit of agreement"], rows["Upper 95% limit of agreement"]
    c.check("Lower limit of agreement", ref["loa"][0], lower["value"], 10)
    c.check("Upper limit of agreement", ref["loa"][1], upper["value"], 10)
    c.check("CI of lower limit, lower", ref["loci"][0], lower["lo"], 9)
    c.check("CI of upper limit, upper", ref["loci"][3], upper["hi"], 9)
    c.check("Proportional-bias slope", ref["slope"], out.row("Proportional bias", term="Slope")["est"], 9)
    c.remark("The app follows Bland & Altman (1986): limits are bias ± 1.96 × SD (not ± 1.959964) and their standard "
             "error is the paper's approximation √(3·SD²/n). Software using the exact normal quantile and the exact "
             "standard error differs in the 4th–5th digit of the limits and in the 2nd–3rd digit of their confidence "
             "limits.")


@case("roc", "ROC curves, DeLong intervals and the comparison of two markers", "independent",
      "pROC (auc, ci.auc, roc.test); pROC data set aSAH")
def roc(c):
    d = rdata("aSAH", "pROC")
    ref = R("""d <- pROC::aSAH
a <- pROC::roc(d$outcome, d$s100b, levels = c('Good', 'Poor'), direction = '<', quiet = TRUE)
b <- pROC::roc(d$outcome, d$wfns |> as.numeric(), levels = c('Good', 'Poor'), direction = '<', quiet = TRUE)
out$auc <- c(as.numeric(a$auc), as.numeric(b$auc)); out$ci <- as.numeric(pROC::ci.auc(a)); out$wfns <- as.numeric(d$wfns)
t <- pROC::roc.test(a, b, method = 'delong'); out$z <- unname(t$statistic); out$p <- t$p.value""")
    data = {"outcome": d["outcome"], "s100b": d["s100b"], "wfns": ref["wfns"]}
    out = app("roc", data, outcome="outcome", positive="Poor", predictors=["s100b", "wfns"], direction="higher")
    rows = out.rows("Area under")
    c.check("AUC of S100B", ref["auc"][0], rows[0]["auc"], 12)
    c.check("AUC of WFNS grade", ref["auc"][1], rows[1]["auc"], 12)
    c.check("95% CI lower (DeLong)", ref["ci"][0], rows[0]["lo"], 9)
    c.check("95% CI upper (DeLong)", ref["ci"][2], rows[0]["hi"], 9)
    cmp_ = out.rows("Comparison of ROC")[0]
    c.check("DeLong z (absolute value)", abs(ref["z"]), abs(cmp_["z"]), 9)
    c.check("DeLong P", ref["p"], cmp_["p"], 8)
