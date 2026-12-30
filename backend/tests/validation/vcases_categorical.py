"""Categorical data: the app (Python) against R and formulas written out in R."""
from __future__ import annotations

from vharness import R, app, case, rdata

# hair by eye colour (Snee 1974), summed over sex: R's HairEyeColor
_EYES = ["Brown", "Blue", "Hazel", "Green"]


def _counts(table, names):
    """A count table as the app takes it: a label column and one column per outcome."""
    return {"row": [str(i + 1) for i in range(len(table))],
            **{n: [float(r[j]) for r in table] for j, n in enumerate(names)}}


def _contingency(table, names, **opts):
    return app("contingency", _counts(table, names), data_form="counts", labels="row", count_cols=list(names), **opts)


@case("contingency", "r × c table: chi-square, G test and Cramér's V", "independent",
      "R chisq.test; R data set HairEyeColor (male students)")
def rxc(c):
    ref = R("""t <- datasets::HairEyeColor[, , 'Male']; x <- suppressWarnings(chisq.test(t, correct = FALSE))
out$tab <- unname(as.data.frame.matrix(t)); out$chi <- unname(x$statistic); out$df <- unname(x$parameter)
out$p <- x$p.value; e <- x$expected; out$G <- 2*sum(t[t > 0]*log(t[t > 0]/e[t > 0]))
out$v <- sqrt(unname(x$statistic)/(sum(t)*(min(dim(t))-1)))""")
    tab = [list(r.values()) if isinstance(r, dict) else r for r in ref["tab"]]
    out = _contingency(tab, _EYES, gtest=True)
    chi = out.row("Tests of association", test="Pearson")
    c.check("Chi-square", ref["chi"], chi["stat"], 12)
    c.check("df", ref["df"], chi["df"], 15)
    c.check("P", ref["p"], chi["p"], 9)
    c.check("G statistic", ref["G"], out.row("Tests of association", test="Likelihood-ratio")["stat"], 12)
    c.check("Cramér's V", ref["v"], out.row("Strength", measure="Cramér")["value"], 12)


@case("contingency", "r × c table: exact Fisher–Freeman–Halton test", "independent",
      "R fisher.test; R data set mtcars (cylinders by gears)")
def fisher_rxc(c):
    ref = R("""t <- table(datasets::mtcars$cyl, datasets::mtcars$gear); out$p <- fisher.test(t)$p.value
out$tab <- unname(as.data.frame.matrix(t))""")
    tab = [list(r.values()) if isinstance(r, dict) else r for r in ref["tab"]]
    out = _contingency(tab, ["g3", "g4", "g5"])
    c.check("Exact P", ref["p"], out.row("Tests of association", test="Fisher")["p"], 9)


_TWO = """a <- inp$a; b <- inp$b; cc <- inp$c; d <- inp$d; t <- matrix(c(a, cc, b, d), 2); z <- qnorm(.975)
out$chi <- unname(chisq.test(t, correct = FALSE)$statistic); out$yates <- unname(chisq.test(t)$statistic)
out$yp <- chisq.test(t)$p.value; out$fp <- fisher.test(t)$p.value
p1 <- a/(a+b); p2 <- cc/(cc+d); or <- a*d/(b*cc); rr <- p1/p2
out$or <- or; out$woolf <- or*exp(c(-z, z)*sqrt(1/a+1/b+1/cc+1/d))
out$rr <- rr; out$katz <- rr*exp(c(-z, z)*sqrt(1/a-1/(a+b)+1/cc-1/(cc+d)))
wil <- function(k, n) as.numeric(prop.test(k, n, correct = FALSE)$conf.int)
w1 <- wil(a, a+b); w2 <- wil(cc, cc+d); rd <- p1-p2; out$rd <- rd
out$newcombe <- c(rd - sqrt((p1-w1[1])^2 + (w2[2]-p2)^2), rd + sqrt((w1[2]-p1)^2 + (p2-w2[1])^2))
out$wald <- rd + c(-z, z)*sqrt(p1*(1-p1)/(a+b) + p2*(1-p2)/(cc+d))
# Koopman score interval: constrained maximum likelihood found numerically
score <- function(phi) { ll <- function(q) a*log(phi*q) + b*log(1-phi*q) + cc*log(q) + d*log(1-q)
  q <- optimize(ll, c(1e-12, min(1, 1/phi) - 1e-12), maximum = TRUE, tol = 1e-13)$maximum
  (p1 - phi*p2)^2 / (phi*q*(1-phi*q)/(a+b) + phi^2*q*(1-q)/(cc+d)) - z^2 }
out$koopman <- c(uniroot(score, c(rr/30, rr), tol = 1e-12)$root, uniroot(score, c(rr, rr*30), tol = 1e-12)$root)
# Baptista-Pike: invert the conditional exact test ordered by probability
n1 <- a+b; n2 <- cc+d; m <- a+cc; xs <- max(0, m-n2):min(n1, m)
pv <- function(lt) { lw <- lchoose(n1, xs) + lchoose(n2, m-xs) + xs*lt; pr <- exp(lw - max(lw)); pr <- pr/sum(pr)
  o <- pr[xs == a]; sum(pr[pr <= o*(1+1e-7)]) }
g <- seq(log(or)-8, log(or)+8, 0.0005); ok <- which(sapply(g, pv) > 0.05)
edge <- function(inn, outt) { for (i in 1:60) { mid <- (inn+outt)/2; if (pv(mid) > 0.05) inn <- mid else outt <- mid }; inn }
out$bp <- exp(c(edge(g[min(ok)], g[min(ok)] - 0.0005), edge(g[max(ok)], g[max(ok)] + 0.0005)))
out$sens <- a/(a+cc); out$spec <- d/(b+d); out$ppv <- p1; out$sens_ci <- wil(a, a+cc)"""


def _two_by_two(c, a, b, cc, d):
    ref = R(_TWO, a=a, b=b, c=cc, d=d)
    table = [[a, b], [cc, d]]
    out = _contingency(table, ["yes", "no"], diagnostic=True)
    c.check("Chi-square", ref["chi"], out.row("Tests of association", test="Pearson")["stat"], 12)
    y = out.row("Tests of association", test="Chi-square with Yates")
    c.check("Chi-square with Yates", ref["yates"], y["stat"], 12)
    c.check("Yates P", ref["yp"], y["p"], 9)
    c.check("Fisher exact P", ref["fp"], out.row("Tests of association", test="Fisher")["p"], 9)

    def measures(o, start):
        rows = [r for t in o.elements if t["type"] == "table" for r in t["rows"]
                if str(r.get("measure", "")).startswith(start)]
        assert rows, start
        return rows[0]

    for name, start, value, ci, digits in (("Relative risk (Koopman CI)", "Relative risk", "rr", "koopman", 6),
                                           ("Odds ratio (Baptista–Pike CI)", "Odds ratio", "or", "bp", 6),
                                           ("Risk difference (Newcombe CI)", "Risk difference", "rd", "newcombe", 9)):
        row = measures(out, start)
        c.check(name.split(" (")[0], ref[value], row["value"], 11)
        c.check(f"{name}, lower", ref[ci][0], row["lo"], digits)
        c.check(f"{name}, upper", ref[ci][1], row["hi"], digits)
    c.check("Sensitivity", ref["sens"], measures(out, "Sensitivity")["value"], 12)
    c.check("Sensitivity CI (Wilson), lower", ref["sens_ci"][0], measures(out, "Sensitivity")["lo"], 9)
    c.check("Specificity", ref["spec"], measures(out, "Specificity")["value"], 12)
    out = _contingency(table, ["yes", "no"], rr_method="katz", or_method="woolf", rd_method="wald")
    for name, start, ci in (("Relative risk, Katz CI", "Relative risk", "katz"),
                            ("Odds ratio, Woolf CI", "Odds ratio", "woolf"),
                            ("Risk difference, Wald CI", "Risk difference", "wald")):
        row = measures(out, start)
        c.check(f"{name}, lower", ref[ci][0], row["lo"], 10)
        c.check(f"{name}, upper", ref[ci][1], row["hi"], 10)


@case("contingency", "2 × 2 table: tests and effect sizes", "independent",
      "R chisq.test, fisher.test, prop.test and interval definitions written out in R (counts 15, 5, 7, 18)")
def two_by_two(c):
    _two_by_two(c, 15, 5, 7, 18)


@case("contingency", "2 × 2 table with a rare outcome", "independent",
      "as above (the aspirin/myocardial infarction counts of the Physicians' Health Study as given in "
      "statistics textbooks: 104, 10933, 189, 10845)")
def rare(c):
    _two_by_two(c, 104, 10933, 189, 10845)


@case("contingency", "Chi-square test for trend (Cochran–Armitage)", "independent",
      "R prop.trend.test; smokers among lung cancer patients as printed in ?prop.trend.test")
def trend(c):
    smokers, patients = [83, 90, 129, 70], [86, 93, 136, 82]
    ref = R("""r <- prop.trend.test(inp$s, inp$n); out$chi <- unname(r$statistic); out$p <- r$p.value""",
            s=smokers, n=patients)
    table = [[s for s in smokers], [n - s for s, n in zip(smokers, patients)]]
    out = _contingency(table, ["g1", "g2", "g3", "g4"], trend=True)
    row = out.row("Tests of association", test="Chi-square test for trend")
    c.check("Chi-square for trend", ref["chi"], row["stat"], 11)
    c.check("P", ref["p"], row["p"], 9)
    out = app("trend_test", {}, test="ca", ca_form="counts", events=", ".join(map(str, smokers)),
              totals=", ".join(map(str, patients)))
    row = out.rows("Cochran–Armitage")[0]
    c.check("Test for trend analysis: chi-square", ref["chi"], row["chi2"], 11)
    c.check("Test for trend analysis: P", ref["p"], row["p"], 9)


@case("trend_test", "Jonckheere–Terpstra test", "independent",
      "statistic and tie-corrected normal approximation written out in R; R data set PlantGrowth")
def jonckheere(c):
    d = rdata("PlantGrowth")
    order = ["trt1", "ctrl", "trt2"]
    data = {g: [w for w, gg in zip(d["weight"], d["group"]) if gg == g] for g in order}
    ref = R("""x <- list(inp$a, inp$b, inp$c); J <- 0
for (i in 1:2) for (j in (i+1):3) for (u in x[[i]]) J <- J + sum(x[[j]] > u) + 0.5*sum(x[[j]] == u)
n <- sapply(x, length); N <- sum(n); t <- as.numeric(table(unlist(x)))
m <- (N^2 - sum(n^2))/4
v <- (N*(N-1)*(2*N+5) - sum(n*(n-1)*(2*n+5)) - sum(t*(t-1)*(2*t+5)))/72 +
     sum(n*(n-1)*(n-2))*sum(t*(t-1)*(t-2))/(36*N*(N-1)*(N-2)) + sum(n*(n-1))*sum(t*(t-1))/(8*N*(N-1))
z <- (J-m)/sqrt(v); out$J <- J; out$m <- m; out$z <- z; out$p <- 2*pnorm(-abs(z))""",
            a=data["trt1"], b=data["ctrl"], c=data["trt2"])
    out = app("trend_test", data, test="jt", layout="wide", columns=order, p_method="normal")
    row = out.rows("Jonckheere")[0]
    c.check("J", ref["J"], row["j"], 15)
    c.check("Mean under H0", ref["m"], row["mean"], 15)
    c.check("z", ref["z"], row["z"], 11)
    c.check("P (normal approximation)", ref["p"], row["p_norm"], 9)


@case("binomial", "Binomial test and chi-square goodness of fit", "independent", "R binom.test and chisq.test")
def binomial(c):
    ref = R("""b <- binom.test(682, 682+243, p = 0.75); out$p <- b$p.value; out$ci <- as.numeric(b$conf.int)
x <- chisq.test(c(315, 108, 101, 32), p = c(9, 3, 3, 1)/16); out$chi <- unname(x$statistic); out$cp <- x$p.value""")
    # Mendel's counts, as used in ?binom.test
    out = app("binomial", {}, data_form="counts", observed="682, 243", names="Giant, Dwarf", expected="0.75, 0.25")
    c.check("Exact binomial P", ref["p"], out.rows("Exact binomial test")[0]["p"], 9)
    row = out.row("95% confidence interval", method="Clopper")
    c.check("Clopper–Pearson CI, lower", ref["ci"][0], row["lo"], 9)
    c.check("Clopper–Pearson CI, upper", ref["ci"][1], row["hi"], 9)
    out = app("binomial", {}, data_form="counts", observed="315, 108, 101, 32", expected="9, 3, 3, 1")
    gof = out.rows("Chi-square goodness of fit")[0]
    c.check("Goodness-of-fit chi-square", ref["chi"], gof["chi2"], 11)
    c.check("Goodness-of-fit P", ref["cp"], gof["p"], 9)


@case("mcnemar", "McNemar's test", "independent", "R mcnemar.test and binom.test; counts of the ?mcnemar.test example")
def mcnemar(c):
    ref = R("""t <- matrix(c(794, 86, 150, 570), 2)
a <- mcnemar.test(t); b <- mcnemar.test(t, correct = FALSE)
out$cc <- unname(a$statistic); out$ccp <- a$p.value; out$chi <- unname(b$statistic); out$p <- b$p.value
out$ex <- binom.test(150, 150+86)$p.value; out$or <- 150/86""")
    out = app("mcnemar", {}, data_form="counts", counts="794, 150, 86, 570")
    exact = out.row("McNemar's test", test="Exact")
    corr = out.row("McNemar's test", test="Chi-square with continuity")
    plain = out.row("McNemar's test", test="Chi-square, uncorrected")
    c.check("Exact P", ref["ex"], exact["p"], 9)
    c.check("McNemar chi-square", ref["chi"], plain["stat"], 11)
    c.check("McNemar P", ref["p"], plain["p"], 9)
    c.check("With continuity correction: chi-square", ref["cc"], corr["stat"], 11)
    c.check("With continuity correction: P", ref["ccp"], corr["p"], 9)


@case("proportions_ci", "Confidence intervals of a proportion", "independent",
      "R binom.test (Clopper–Pearson), prop.test (Wilson), Wald and Agresti–Coull formulas")
def proportion(c):
    ref = R("""k <- 7; n <- 50; z <- qnorm(.975); p <- k/n
out$cp <- as.numeric(binom.test(k, n)$conf.int); out$w <- as.numeric(prop.test(k, n, correct = FALSE)$conf.int)
out$wald <- p + c(-z, z)*sqrt(p*(1-p)/n); pt <- (k+z^2/2)/(n+z^2); out$ac <- pt + c(-z, z)*sqrt(pt*(1-pt)/(n+z^2))""")
    out = app("proportions_ci", {}, data_form="counts", numerator=7, denominator=50)
    rows = [r for t in out.elements if t["type"] == "table" for r in t["rows"] if r.get("lo") is not None]
    text = {r.get("method", r.get("Method", "")): r for r in rows}
    for key, word in (("cp", "Clopper"), ("w", "Wilson"), ("wald", "Wald"), ("ac", "Agresti")):
        row = [v for k, v in text.items() if word in k]
        assert row, f"{word} not among {list(text)}"
        c.check(f"{word} lower", ref[key][0], row[0]["lo"], 9)
        c.check(f"{word} upper", ref[key][1], row[0]["hi"], 9)


@case("enrichment", "Overlap of two lists: hypergeometric tests", "independent", "R phyper and fisher.test")
def enrichment(c):
    ref = R("""N <- 2000; a <- 100; b <- 80; k <- 20
out$up <- phyper(k-1, a, N-a, b, lower.tail = FALSE); out$down <- phyper(k, a, N-a, b)
f <- fisher.test(matrix(c(k, b-k, a-k, N-a-b+k), 2)); out$two <- f$p.value""")
    out = app("enrichment", {}, size_a=100, size_b=80, overlap=20, population=2000)
    c.check("P enrichment", ref["up"], out.row("Tests", test="Enrichment")["p"], 9)
    c.check("P depletion", ref["down"], out.row("Tests", test="Depletion")["p"], 9)
    c.check("Fisher two-sided P", ref["two"], out.row("Tests", test="Either")["p"], 9)


@case("p_adjust", "Multiple-testing corrections", "independent",
      "R p.adjust; the 15 P values of Benjamini & Hochberg (1995)")
def p_adjust(c):
    p = [0.0001, 0.0004, 0.0019, 0.0095, 0.0201, 0.0278, 0.0298, 0.0344, 0.0459, 0.3240, 0.4262, 0.5719,
         0.6528, 0.7590, 1.0]
    ref = R("""for (m in c('BH', 'BY', 'holm', 'hochberg', 'bonferroni')) out[[m]] <- p.adjust(inp$p, m)""", p=p)
    for method, key in (("fdr_bh", "BH"), ("fdr_by", "BY"), ("holm", "holm"), ("hochberg", "hochberg"),
                        ("bonferroni", "bonferroni")):
        rows = app("p_adjust", {"p": p}, p="p", method=method, sort=False).rows("Adjusted P values")
        c.each(key, ref[key], [r["adj"] for r in rows], 12)
