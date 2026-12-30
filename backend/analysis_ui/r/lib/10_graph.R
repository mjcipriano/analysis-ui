# ggplot2 graph engine — entry point.
#
# The engine itself lives in r/graphs/*.R. Those files are sourced, in name
# order, into ONE shared environment (so helpers in 00_common.R are visible
# to every renderer) and are re-sourced automatically whenever any of them
# changes, which makes editing a renderer hot-reloadable without restarting
# the worker.
#
#   aui_render_graph(req)   req = list(type, options, frames, computed,
#                                      format, dpi, editable_text, file)

# Text in graphs is UTF-8 (µ, ρ, −, ≥ ...). In a C/POSIX locale R would
# escape such characters when measuring or drawing text.
if (!isTRUE(l10n_info()[["UTF-8"]])) {
  for (.loc in c("C.UTF-8", "C.utf8", "en_US.UTF-8", "en_US.utf8")) {
    if (nzchar(suppressWarnings(Sys.setlocale("LC_CTYPE", .loc)))) break
  }
  rm(.loc)
}

.aui_gg <- new.env()

# Attach ggplot2 and pre-load the namespaces the renderers use, so the first
# graph is not slowed down by package loading.
.aui_gg$ready <- requireNamespace("ggplot2", quietly = TRUE)
if (.aui_gg$ready) {
  suppressWarnings(suppressPackageStartupMessages(library(ggplot2)))
  for (.p in c("scales", "systemfonts", "ragg", "beeswarm", "ggrepel", "patchwork", "svglite")) {
    try(suppressWarnings(suppressPackageStartupMessages(loadNamespace(.p))), silent = TRUE)
  }
  rm(.p)
}

# The font families that ship with the app (AUI_FONT_DIR), for text measuring and the svglite / ragg devices;
# a family that is installed on the system is left to the system.
.aui_register_fonts <- function(dir) {
  if (!nzchar(dir) || !dir.exists(dir) || !requireNamespace("systemfonts", quietly = TRUE)) return(invisible(NULL))
  fams <- c("Liberation Sans" = "LiberationSans", "Liberation Serif" = "LiberationSerif",
            "Liberation Mono" = "LiberationMono", "Inter" = "Inter", "IBM Plex Sans" = "IBMPlexSans",
            "IBM Plex Serif" = "IBMPlexSerif", "IBM Plex Mono" = "IBMPlexMono", "Montserrat" = "Montserrat")
  for (fam in names(fams)) {
    try({
      f <- function(style) {
        hit <- list.files(dir, pattern = paste0("^", fams[[fam]], "-", style, "\\.(ttf|otf)$"), full.names = TRUE)
        if (length(hit)) hit[1] else NULL
      }
      installed <- identical(systemfonts::font_info(fam)$family[1], fam)
      if (!installed && !is.null(f("Regular"))) {
        systemfonts::register_font(fam, plain = f("Regular"), bold = f("Bold"), italic = f("Italic"),
                                   bolditalic = f("BoldItalic"))
      }
    }, silent = TRUE)
  }
  invisible(NULL)
}
try(.aui_register_fonts(Sys.getenv("AUI_FONT_DIR", unset = "")), silent = TRUE)

# DejaVu (a font the graph options offer) comes with matplotlib; Windows and macOS do not have it installed.
.aui_register_dejavu <- function(dir) {
  if (!nzchar(dir) || !dir.exists(dir) || !requireNamespace("systemfonts", quietly = TRUE)) return(invisible(NULL))
  fams <- list("DejaVu Sans" = c("DejaVuSans", "Oblique"), "DejaVu Serif" = c("DejaVuSerif", "Italic"),
               "DejaVu Sans Mono" = c("DejaVuSansMono", "Oblique"))
  for (fam in names(fams)) {
    try({
      stem <- fams[[fam]][1]; slant <- fams[[fam]][2]
      f <- function(style) file.path(dir, paste0(stem, style, ".ttf"))
      if (!identical(systemfonts::font_info(fam)$family[1], fam) && file.exists(f(""))) {
        systemfonts::register_font(fam, plain = f(""), bold = f("-Bold"), italic = f(paste0("-", slant)),
                                   bolditalic = f(paste0("-Bold", slant)))
      }
    }, silent = TRUE)
  }
  invisible(NULL)
}
try(.aui_register_dejavu(Sys.getenv("AUI_DEJAVU_DIR", unset = "")), silent = TRUE)

aui_gg_env <- function() {
  dir <- file.path(AUI_R_DIR, "graphs")
  files <- sort(list.files(dir, pattern = "\\.R$", full.names = TRUE))
  stamp <- paste(files, as.numeric(file.info(files)$mtime), collapse = "|")
  if (!identical(.aui_gg$stamp, stamp)) {
    env <- new.env(parent = globalenv())
    for (f in files) sys.source(f, envir = env)
    .aui_gg$env <- env
    .aui_gg$stamp <- stamp
  }
  .aui_gg$env
}

aui_render_graph <- function(req) {
  if (!isTRUE(.aui_gg$ready)) {
    aui_stop("The R package 'ggplot2' is required for the ggplot2 graph engine but is not installed.")
  }
  aui_gg_env()$render(req)
}
