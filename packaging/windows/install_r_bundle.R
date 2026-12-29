# Install the R packages the app uses (and what they depend on) as Windows binaries into one library folder:
#   Rscript packaging/windows/install_r_bundle.R <library folder>
# Only packages that the R scripts in backend/analysis_ui/r really load are listed here (the longer list in
# scripts/install_r_packages.R is for people who also work in R themselves).
args <- commandArgs(trailingOnly = TRUE)
lib <- if (length(args)) normalizePath(args[1], mustWork = FALSE) else .Library
dir.create(lib, recursive = TRUE, showWarnings = FALSE)
pkgs <- c("jsonlite", "ggplot2", "scales", "systemfonts", "ragg", "svglite", "beeswarm", "ggrepel", "patchwork",
          "gtable", "rlang", "lme4", "lmerTest", "emmeans", "car", "afex", "survival", "MASS", "pROC", "psych",
          "GPArotation", "nortest", "mvtnorm")
options(repos = c(CRAN = "https://cloud.r-project.org"), timeout = 600, Ncpus = 2L)
message("R ", R.version.string, "; library: ", lib)
have <- rownames(installed.packages(lib.loc = c(lib, .Library)))
todo <- setdiff(pkgs, have)
if (length(todo)) {
  message("Installing (binary): ", paste(todo, collapse = ", "))
  install.packages(todo, lib = lib, type = "binary", dependencies = c("Depends", "Imports", "LinkingTo"))
}
ok <- vapply(pkgs, function(p) requireNamespace(p, lib.loc = c(lib, .Library), quietly = TRUE), logical(1))
if (!all(ok)) {
  message("FAILED to install: ", paste(pkgs[!ok], collapse = ", "))
  quit(status = 1)
}
ip <- installed.packages(lib.loc = unique(c(lib, .Library)))[, c("Package", "Version", "License")]
ip <- ip[order(tolower(ip[, "Package"])), , drop = FALSE]
out <- c(paste0(R.version.string, "  (https://cran.r-project.org/src/base/)"),
         "R packages (sources: https://cran.r-project.org/src/contrib/ and its Archive):", "",
         sprintf("%-18s %-12s %s", ip[, "Package"], ip[, "Version"], ip[, "License"]))
writeLines(out, file.path(dirname(lib), "BUNDLED-VERSIONS.txt"))
message(nrow(ip), " packages in the library.")
