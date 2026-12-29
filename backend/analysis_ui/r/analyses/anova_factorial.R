# Factorial (N-way) ANOVA / ANCOVA.
# data: y, f1..fk (factors), x1..xm (covariates)

# ANCOVA assumes that the slope of every covariate is the same in all groups.
# Test it by adding the factor x covariate interactions to the model (F test
# of the model with vs without them), one covariate at a time and all together.
.ancova_slopes <- function(fit, data, factors, covs, model, names, alpha) {
  fac_rhs <- st_rhs(factors, switch(model, full = "full", twoway = "twoway", "none"))
  test <- function(cv) {
    upd <- stats::as.formula(paste(". ~ . +", paste0("(", fac_rhs, "):", cv, collapse = " + ")))
    big <- tryCatch(st_with_sum_contrasts(stats::update(fit, upd, data = data)), error = function(e) NULL)
    if (is.null(big) || stats::df.residual(big) < 1 || stats::df.residual(big) >= stats::df.residual(fit)) return(c(NA, NA, NA, NA))
    a <- tryCatch(stats::anova(fit, big), error = function(e) NULL)
    if (is.null(a)) return(c(NA, NA, NA, NA))
    c(a$F[2], a$Df[2], a$Res.Df[2], a$`Pr(>F)`[2])
  }
  rows <- lapply(covs, function(cv) c(list(Covariate = st_name(names, cv)), as.list(test(cv))))
  if (length(covs) > 1) rows[[length(rows) + 1]] <- c(list(Covariate = "All covariates together"), as.list(test(covs)))
  tab <- do.call(rbind, lapply(rows, function(r) data.frame(
    Covariate = r[[1]], F = r[[2]], df1 = r[[3]], df2 = r[[4]], p = r[[5]], stringsAsFactors = FALSE)))
  tab$Reading <- ifelse(is.na(tab$p), "Could not be tested",
                        ifelse(tab$p < alpha, "Slopes differ between groups", "No evidence that slopes differ"))
  per <- tab[seq_along(covs), , drop = FALSE]
  bad <- per$Covariate[!is.na(per$p) & per$p < alpha]
  reading <- if (length(bad)) paste0(
      "The relationship between the outcome and ", paste(bad, collapse = ", "), " differs between the groups (P < ", format(alpha),
      "). The ANCOVA assumption of parallel regression lines is therefore doubtful: the difference between groups depends on the value of the covariate, ",
      "so the adjusted means and group comparisons above describe the groups only at the mean covariate value. ",
      "Consider fitting the factor \u00d7 covariate interaction explicitly (Multiple linear regression with interactions) and comparing the groups at several covariate values.")
    else if (all(is.na(per$p))) "The interaction model could not be fitted (too few observations per group), so the assumption could not be checked."
    else paste0("No evidence that the covariate slopes differ between the groups, which is consistent with the ANCOVA assumption of parallel regression lines. ",
                "With small groups this test has little power, so also plot the outcome against the covariate for each group.")
  aui_table("Homogeneity of regression slopes", tab, formats = c(df1 = "int", df2 = "int", p = "p"),
            labels = c(df1 = "df numerator", df2 = "df denominator", p = "P value"),
            footnotes = c(paste0("F test comparing the ANCOVA model with a model that also contains the interactions between the factor terms (",
                                 st_pretty(fac_rhs, names), ") and the covariate. A small P value is evidence that the slope of the covariate is not the same in every group."),
                          reading))
  invisible(tab)
}

run <- function(data, options) {
  aui_need("ggplot2", "car", "emmeans")
  names <- st_names(options)
  alpha <- st_alpha(options)
  factors <- aui_vars(options, "_factors")
  covs <- aui_vars(options, "_covariates")
  model <- aui_opt(options, "model", "full")
  type <- if (identical(as.character(aui_opt(options, "ss_type", "3")), "2")) 2L else 3L
  ylab <- st_name(names, "y")
  nf <- length(factors)
  summary_data <- aui_flag(options, "_summary")      # rebuilt from mean, SD and N: no individual values
  if (summary_data) st_emit_summary_note(options)

  rhs <- st_rhs(factors, switch(model, full = "full", twoway = "twoway", "none"))
  if (length(covs)) rhs <- paste(rhs, "+", paste(covs, collapse = " + "))
  form <- stats::as.formula(paste("y ~", rhs))

  empty <- st_empty_cells(data, factors, names)
  fit <- st_with_sum_contrasts(stats::lm(form, data = data))
  if (anyNA(stats::coef(fit))) {
    if (length(empty)) {
      aui_stop("Some combinations of factor levels have no data (", paste(utils::head(empty, 3), collapse = "; "),
               if (length(empty) > 3) "; \u2026" else "", "), so not all interactions can be estimated. ",
               "Choose \u201cMain effects only\u201d (or fewer interactions) under Model, or remove a factor.")
    }
    aui_stop("The model terms are perfectly confounded with one another (for example two factors that define ",
             "the same groups, or a covariate that is constant within groups), so their effects cannot be separated. Remove one of them.")
  }
  if (stats::df.residual(fit) < 1) {
    aui_stop("There is only one observation per combination of factor levels, so no residual variation is left to test ",
             "the full model. Choose \u201cMain effects only\u201d under Model (the interaction then serves as the error term), or add replicates.")
  }
  ss_res <- sum(stats::residuals(fit)^2)
  ss_tot <- sum((data$y - mean(data$y))^2)
  if (ss_res <= ss_tot * 1e-14) aui_stop("The model reproduces the data exactly (no residual variation), so F ratios cannot be computed.")
  if (length(empty)) {
    aui_warn(paste0("Some combinations of factor levels have no data (", paste(utils::head(empty, 3), collapse = "; "),
                    if (length(empty) > 3) "; \u2026" else "", "). Estimated marginal means involving these cells are not available."))
  }

  a <- as.data.frame(st_try(car::Anova(fit, type = type), "The ANOVA table could not be computed for this design."))
  a <- a[rownames(a) != "(Intercept)", , drop = FALSE]
  is_res <- rownames(a) == "Residuals"
  df_res <- a$Df[is_res]; ms_res <- a$`Sum Sq`[is_res] / df_res
  eta_p <- ifelse(is_res, NA, a$`Sum Sq` / (a$`Sum Sq` + a$`Sum Sq`[is_res]))
  tab <- data.frame(
    Source = c(ifelse(is_res, "Residual", st_pretty(rownames(a), names)), "Total (corrected)"),
    SS = c(a$`Sum Sq`, ss_tot), df = c(a$Df, nrow(data) - 1),
    MS = c(a$`Sum Sq` / a$Df, NA), F = c(a$`F value`, NA), p = c(a$`Pr(>F)`, NA),
    stars = c(ifelse(is_res, "", aui_stars(a$`Pr(>F)`)), ""), eta_p = c(eta_p, NA), stringsAsFactors = FALSE)
  balanced <- length(unique(as.vector(table(data[, factors, drop = FALSE])))) == 1
  title <- paste0(if (length(covs)) "ANCOVA" else "ANOVA", " table")
  aui_table(title, tab, formats = c(df = "int", p = "p", stars = "stars"),
            labels = c(p = "P value", stars = "Summary", eta_p = "Partial \u03b7\u00b2"),
            footnotes = c(
              paste0("Type ", if (type == 3) "III" else "II", " sums of squares",
                     if (type == 3) " (each effect adjusted for all others; sum-to-zero contrasts)" else " (each effect adjusted for the others, ignoring interactions that contain it)",
                     if (balanced && !length(covs)) "; the design is balanced, so Type II and III agree." else if (!balanced) "; the design is unbalanced, so the sums of squares need not add up to the total." else "."),
              "Partial \u03b7\u00b2 = SS effect / (SS effect + SS residual).",
              if (length(covs)) "Covariate effects are slopes adjusted for the factors; factor effects are adjusted for the covariates.",
              st_dropped_note(options)))

  if (aui_flag(options, "descriptives", TRUE)) {
    aui_table("Descriptive statistics", st_cell_descriptives(data$y, data, factors, names),
              formats = c(n = "int"), labels = c(mean = "Mean", sd = "SD", sem = "SEM"))
  }

  emm_note <- c(if (nf > 1) "Marginal means give equal weight to every level of the other factors.",
                if (length(covs)) paste0("Evaluated at the mean of ", paste(vapply(covs, function(v) st_name(names, v), ""), collapse = ", "), "."))
  if (aui_flag(options, "emm", TRUE)) {
    aui_heading("Estimated marginal means")
    for (f in factors) st_emit_emm(fit, f, names, alpha, footnotes = emm_note)
    if (nf > 1) st_emit_emm(fit, factors, names, alpha,
                            footnotes = if (length(covs)) emm_note[length(emm_note)] else NULL)
  }

  st_factorial_posthoc(fit, factors, names, options, alpha)

  res <- stats::residuals(fit)
  if (aui_flag(options, "assumptions", TRUE) && !summary_data) {
    aui_heading("Assumption checks")
    cell <- interaction(data[, factors, drop = FALSE], drop = TRUE)
    lv <- st_levene(if (length(covs)) res else data$y, cell, stats::median)
    aui_table("Equal variances", data.frame(
      Test = "Brown\u2013Forsythe (Levene, median-centred)", F = lv$F, df1 = lv$df1, df2 = lv$df2, p = lv$p,
      stringsAsFactors = FALSE), formats = c(df1 = "int", df2 = "int", p = "p"), labels = c(p = "P value"),
      footnotes = c(paste0("Compares the spread of ", if (length(covs)) "the residuals" else "the values", " across all ",
                           nlevels(cell), " cells of the design. A small P value is evidence of unequal variances."),
                    if (is.na(lv$F)) "Not available: every cell needs more than one value."))
    st_emit_normality(res, alpha)
    if (length(covs)) .ancova_slopes(fit, data, factors, covs, model, names, alpha)
  }
  if (aui_flag(options, "resid_plots") && !summary_data) st_emit_residual_plots(stats::fitted(fit), res)

  if (aui_flag(options, "show_plot", TRUE)) {
    pf <- factors[seq_len(min(3, nf))]
    em <- st_emit_emm(fit, pf, names, alpha, emit = FALSE)
    aui_plot(if (nf > 1) paste0("Interaction plot (estimated marginal means \u00b1 ", st_pct(alpha), " CI)")
             else paste0("Estimated marginal means \u00b1 ", st_pct(alpha), " CI"),
             st_emm_plot(em, pf, names, ylab, alpha), width = if (nf > 2) 8 else 5.6, height = 4)
  }

  eff <- !is_res
  parts <- sprintf("%s: %s, %s", st_pretty(rownames(a)[eff], names),
                   mapply(st_fmt_f, a$`F value`[eff], a$Df[eff], df_res), vapply(a$`Pr(>F)`[eff], st_p_text, ""))
  sig <- a$`Pr(>F)`[eff] < alpha
  inter <- grepl(":", rownames(a)[eff], fixed = TRUE)
  txt <- paste0(if (length(covs)) "ANCOVA" else paste0(c("One", "Two", "Three", "Four")[nf], "-way ANOVA"),
                " (Type ", if (type == 3) "III" else "II", "). ", paste(parts, collapse = "; "), ". ")
  txt <- paste0(txt, if (!any(sig)) "No effect is statistically significant."
                else paste0("Significant: ", paste(st_pretty(rownames(a)[eff][sig], names), collapse = ", "), "."))
  if (any(inter & sig)) txt <- paste0(txt, " Because an interaction is significant, the effect of one factor depends on the level of the other; look at the simple effects rather than the main effects alone.")
  aui_summary(txt)

  if (summary_data) {
    aui_graph("Create a grouped bar graph of these data", "grouped_bar", options[["_summary_graph"]])
  } else if (nf >= 2) {
    aui_graph("Create a grouped bar graph of these data", "grouped_bar",
              list(layout = "long", dep = st_name(names, "y"), x = st_name(names, factors[1]), group = st_name(names, factors[2])))
  }
}
