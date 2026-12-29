# Install the R packages used by Analysis UI (run once):  Rscript scripts/install_r_packages.R
# (The desktop application runs this file for you:  analysis-ui --install-r-packages)
pkgs <- c("jsonlite", "ggplot2", "svglite", "ragg", "systemfonts", "scales", "patchwork", "cowplot",
          "gridExtra", "ggbeeswarm", "ggsignif", "ggrepel", "ggridges", "ggforce", "ggpubr", "survminer",
          "viridis", "emmeans", "lme4", "lmerTest", "car", "afex", "multcomp", "rstatix", "effectsize",
          "broom", "survival", "nlme", "MASS", "minpack.lm", "nortest", "pROC", "psych", "pwr", "coin",
          "epitools", "dplyr", "tidyr", "mvtnorm", "GPArotation", "beeswarm", "gtable", "rlang")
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
missing <- setdiff(pkgs, rownames(installed.packages()))
if (length(missing)) {
  message("Installing: ", paste(missing, collapse = ", "))
  install.packages(missing, repos = "https://cloud.r-project.org")
  failed <- setdiff(missing, rownames(installed.packages()))
  if (length(failed)) {
    message("Could not install: ", paste(failed, collapse = ", "))
    quit(status = 1)
  }
} else {
  message("All R packages are already installed.")
}
