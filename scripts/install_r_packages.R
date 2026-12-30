# Install the R packages used by Analysis UI (run once):  Rscript scripts/install_r_packages.R
# (The desktop application runs this file for you:  analysis-ui --install-r-packages)
pkgs <- c("jsonlite", "ggplot2", "svglite", "ragg", "systemfonts", "scales", "patchwork", "cowplot",
          "gridExtra", "ggbeeswarm", "ggsignif", "ggrepel", "ggridges", "ggforce", "ggpubr", "survminer",
          "viridis", "emmeans", "lme4", "lmerTest", "car", "afex", "multcomp", "rstatix", "effectsize",
          "broom", "survival", "nlme", "MASS", "minpack.lm", "nortest", "pROC", "psych", "pwr", "coin",
          "dplyr", "tidyr", "mvtnorm", "GPArotation", "beeswarm", "gtable", "rlang")
# Without write access to R's own library (the usual case on Windows and macOS) use the personal library,
# creating it if needed: a non-interactive R would otherwise stop with "lib is not writable".
if (file.access(.libPaths()[1], 2) != 0) {
  user_lib <- Sys.getenv("R_LIBS_USER")
  if (nzchar(user_lib) && !identical(user_lib, "NULL")) {
    user_lib <- path.expand(user_lib)
    dir.create(user_lib, recursive = TRUE, showWarnings = FALSE)
    .libPaths(c(user_lib, .libPaths()))
  }
}
message("R library: ", .libPaths()[1])
# Where the packages come from: CRAN, or the repository named in AUI_CRAN_REPO (a mirror, or Posit Public Package
# Manager, which has ready-built packages for Linux as well: nothing has to be compiled).
repo <- Sys.getenv("AUI_CRAN_REPO")
if (!nzchar(repo)) repo <- "https://cloud.r-project.org"
if (grepl("__linux__", repo, fixed = TRUE)) {
  # Posit's server sends ready-built Linux packages only to an R that says which one it is
  options(HTTPUserAgent = sprintf("R/%s R (%s)", getRversion(),
                                  paste(getRversion(), R.version$platform, R.version$arch, R.version$os)))
}
message(R.version.string, " on ", R.version$platform, ", package type ", .Platform$pkgType, ", repository ", repo)
missing <- setdiff(pkgs, rownames(installed.packages()))
if (length(missing)) {
  message("Installing: ", paste(missing, collapse = ", "))
  install.packages(missing, repos = repo)
  failed <- setdiff(missing, rownames(installed.packages()))
  if (length(failed)) {
    message("Could not install: ", paste(failed, collapse = ", "))
    quit(status = 1)
  }
} else {
  message("All R packages are already installed.")
}
