# XY graphs: scatter, line graph, dose-response, bubble (render type "xy").

LINETYPES <- c("solid", "42", "13", "4212", "62", "2262")
SHAPE_CYCLE <- c(16, 15, 17, 18, 1, 0, 2, 5)

# shared tail of every graph with two numeric axes
xy_assemble <- function(ctx, ax_x, ax_y, layers, legend, keys, key_labels = NULL, key_w = 1, extra_cols = NULL,
                        scales = list(), coord = NULL, theme_extra = NULL, dark = TRUE,
                        x_breaks = NULL, y_breaks = NULL, y_scale = NULL, glyph = NULL) {
  parts <- list(y_scale = y_scale, ax_x = ax_x, ax_y = ax_y, layers = layers, legend = legend, keys = keys, key_labels = key_labels,
                key_w = key_w, extra_cols = extra_cols, scales = scales, coord = coord, theme_extra = theme_extra,
                dark = dark, x_breaks = x_breaks, y_breaks = y_breaks, glyph = glyph)
  if (isTRUE(ctx$collect)) parts else xy_finish(ctx, parts)
}

xy_finish <- function(ctx, parts) {
  ax_x <- parts$ax_x; ax_y <- parts$ax_y; keys <- parts$keys
  Fc <- ctx$facet
  free_x <- !is.null(Fc) && Fc$free_x; free_y <- !is.null(Fc) && Fc$free_y
  angle <- tick_angle(opt_chr(ctx$o, "x_tick_angle", "auto"))
  P <- xy_panel(ctx, ax_y, parts$legend, parts$key_labels %||% keys, parts$key_w)
  if (is.null(ax_x$len_pt)) ax_x <- axis_on_page(ax_x, P$w, is.null(angle))
  if (is.null(ax_y$len_pt)) ax_y <- axis_on_page(ax_y, P$h, FALSE)
  panel_axes <- function(which) lapply(parts$panels, function(p) p[[which]])
  sx <- if (free_x) list(free_axis_scale(ctx, ax_x), facet_limits(panel_axes("ax_x"), "x", Fc$levels))
        else axis_scale(ctx, ax_x, breaks = parts$x_breaks, labels = if (!is.null(parts$x_breaks)) fmt_num(parts$x_breaks))
  sy <- if (!is.null(parts$y_scale)) list(parts$y_scale, if (free_y) facet_limits(panel_axes("ax_y"), "y", Fc$levels))
        else if (free_y) list(free_axis_scale(ctx, ax_y), facet_limits(panel_axes("ax_y"), "y", Fc$levels))
        else axis_scale(ctx, ax_y, breaks = parts$y_breaks, labels = if (!is.null(parts$y_breaks)) fmt_num(parts$y_breaks))
  coord <- parts$coord %||% coord_cartesian(xlim = if (!free_x) ax_x$lim, ylim = if (!free_y) ax_y$lim, expand = FALSE)
  layers <- parts$layers
  if (!is.null(ctx$series) && !is.null(parts$glyph)) layers <- series_legend(layers, keys, parts$glyph)
  plot <- ggplot() + ref_lines(ctx, ax_x, ax_y) + layers + sx + sy +
    colour_scales(ctx, keys, labels = parts$key_labels, extra = c(if (parts$dark) dark_extra(ctx, keys), parts$extra_cols),
                  legend = parts$legend, key_w = parts$key_w) + parts$scales +
    coord + (if (!is.null(Fc)) facet_layers(ctx)) +
    gg_labs(ctx) + gg_theme(ctx, legend = parts$legend, x_angle = angle, key_w = parts$key_w) + parts$theme_extra
  with_break_marks(ctx, with_break_marks(ctx, plot, ax_x, TRUE), ax_y, FALSE)
}

# panel size for two numeric axes
xy_panel <- function(ctx, ax_y, legend = "none", legend_labels = NULL, key_w = 1, right = 0) {
  left_w <- max_text_w(ctx, axis_breaks(ctx, ax_y, minor_ok = FALSE)$labels, ctx$f$tick)
  panel_size(ctx, left_w = left_w, legend = legend, legend_labels = legend_labels, key_w = key_w, right = right)
}

render_xy <- function(ctx) {
  o <- ctx$o; comp <- ctx$computed
  main <- ctx$frames$main
  if (!has_rows(main)) aui_stop("There are no complete X–Y pairs to plot yet.")
  if (!is.factor(main$group)) main$group <- factor(as.character(main$group), levels = unique(as.character(main$group)))
  keys <- levels(main$group)
  summ <- ctx$frames$summary; fit <- ctx$frames$fit
  mode <- opt_chr(comp, "mode", "points")
  if (!has_rows(summ)) mode <- "points"
  has_fit <- has_rows(fit)
  show_points <- opt_flag(o, "show_points", TRUE)
  connect <- opt_chr(o, "connect", "none")
  line_pt <- opt_num(o, "line_width", 1.5)
  style <- opt_chr(o, "line_style", "solid")
  err_style <- opt_chr(o, "error_style", "bars")
  bubbles <- opt_flag(comp, "has_size") && !is.null(main$size) && any(is.finite(main$size)) && mode == "points"

  # ---- axes
  excl <- ctx$frames$excluded                          # values excluded in the data table
  if (!has_rows(excl)) excl <- NULL
  yv <- if (mode == "summary") c(summ$center, summ$lo, summ$hi) else c(main$y, if (mode == "both") c(summ$lo, summ$hi))
  yr <- finite_range(yv, excl$y)
  if (has_fit && all(is.finite(yr))) {              # let the curve in, but not runaway extrapolation
    slack <- max(diff(yr), abs(yr[1]) * 0.05, 1e-9) * 0.5
    fy <- fit$y[is.finite(fit$y)]
    yr <- range(yr, pmin(pmax(fy, yr[1] - slack), yr[2] + slack))
  }
  ax_x <- axis_spec(ctx, "x", finite_range(main$x, if (has_fit) fit$x, excl$x), mult = if (bubbles) c(0.07, 0.07) else c(0.05, 0.05))
  # in a panel grid the fit results are written inside each panel (the legend is shared)
  fits <- records(comp$fits, c("group", "label"))
  fits <- fits[!is.na(fits$label) & fits$group %in% keys, , drop = FALSE]
  panel_fit_text <- !is.null(ctx$facet) && has_fit && opt_flag(o, "fit_legend", TRUE) && nrow(fits) > 0
  fit_pt <- ctx$f$tick * 0.85
  fit_room <- 0
  if (panel_fit_text) {                                # shrink to the panel; leave the text out when it cannot fit
    P0 <- panel_size(ctx, legend = legend_position(ctx, if (length(keys) > 1) "right" else "none"),
                     legend_labels = keys, key_w = 2.2)
    fit_pt <- max(min(fit_pt, fit_pt * (P0$w - 10) / max_text_w(ctx, fits$label, fit_pt)), 5.5)
    fit_room <- nrow(fits) * fit_pt * 1.25 / P0$h
    if (fit_room > 0.4 || max_text_w(ctx, fits$label, fit_pt) > P0$w) { panel_fit_text <- FALSE; fit_room <- 0 }
  }
  ax_y <- axis_spec(ctx, "y", yr, mult = if (bubbles) c(0.09, 0.09) else c(0.05, 0.05 + min(fit_room, 0.4) * 1.1))
  axes_ready(ctx, "any", x = ax_x, y = ax_y)

  # ---- legend
  fit_labels <- NULL
  if (has_fit && opt_flag(o, "fit_legend", TRUE) && nrow(fits) && is.null(ctx$facet)) {
    lab <- stats::setNames(fits$label, fits$group)
    lab <- lab[!is.na(lab) & names(lab) %in% keys]
    if (length(lab)) fit_labels <- if (length(keys) == 1) lab else stats::setNames(paste0(names(lab), "\n", lab), names(lab))
  }
  legend_labels <- keys
  if (!is.null(fit_labels)) legend_labels[match(names(fit_labels), keys)] <- fit_labels
  default <- if (length(keys) > 1 || !is.null(fit_labels) || bubbles) "right" else "none"
  if (default == "right" && !is.null(fit_labels) &&
      max_text_w(ctx, legend_labels, ctx$f$legend) > ctx$W * 72 * 0.3) default <- "bottom"
  legend <- legend_position(ctx, default)
  has_lines <- connect != "none" || has_fit
  key_w <- if (has_lines) 2.2 else 1
  P <- xy_panel(ctx, ax_y, legend, legend_labels, key_w)

  on_xy <- function(d, xc = "x", yc = "y") d[on_scale(ax_x, d[[xc]]) & on_scale(ax_y, d[[yc]]), , drop = FALSE]
  main <- on_xy(main)
  main$key <- as.character(main$group)
  if (mode != "points") {
    summ <- on_xy(summ, "x", "center")
    summ$key <- as.character(summ$group)
    bad <- function(v) !is.na(v) & !on_scale(ax_y, v)
    summ$lo[bad(summ$lo)] <- NA; summ$hi[bad(summ$hi)] <- NA
  }
  layers <- list()
  add <- function(...) layers <<- c(layers, list(...))
  lt_map <- style == "auto"
  lt_const <- switch(style, dashed = "42", dotted = "13", "solid")
  # "auto" shapes and dashes follow the position of a series in the full list, hidden ones included
  place <- vapply(keys, function(k) as.numeric(comp$series_index[[k]] %||% (match(k, keys) - 1)), numeric(1))
  auto_dash <- stats::setNames(LINETYPES[place %% length(LINETYPES) + 1], keys)
  series_dash <- function(k) {
    s <- sty(ctx, k)$line_style
    if (!is.null(s)) unname(SERIES_DASH[s]) else if (lt_map) unname(auto_dash[k]) else lt_const
  }
  line_geom <- function(geom, data, mapping, ...) {
    if (!is.null(ctx$series)) {                        # one layer per series: its own thickness and dashes
      args <- list(...); args$show.legend <- FALSE
      return(lapply(unique(as.character(data$key)), function(k) do.call(geom, c(list(
        mapping, data = data[as.character(data$key) == k, , drop = FALSE],
        linewidth = lw(sty(ctx, k)$line_width %||% line_pt), linetype = series_dash(k)), args))))
    }
    if (lt_map) { mapping$linetype <- quote(.data$key); geom(mapping, data = data, linewidth = lw(line_pt), ...) }
    else geom(mapping, data = data, linewidth = lw(line_pt), linetype = lt_const, ...)
  }

  # ---- bands
  if (has_fit) {
    fit <- fit[on_scale(ax_x, fit$x) & on_scale(ax_y, fit$y), , drop = FALSE]
    fit$key <- as.character(fit$group)
    fit <- fit[order(fit$group, fit$x), , drop = FALSE]
    if (!is.null(ctx$facet) && ctx$facet$free_y) {
      # a free panel axis is trained on the data: keep the curve and its band inside the resolved limits
      fit$y[fit$y < ax_y$lim[1] | fit$y > ax_y$lim[2]] <- NA
      fit$lo <- pmin(pmax(fit$lo, ax_y$lim[1]), ax_y$lim[2]); fit$hi <- pmin(pmax(fit$hi, ax_y$lim[1]), ax_y$lim[2])
    }
    band <- fit[is.finite(fit$lo) & is.finite(fit$hi), , drop = FALSE]
    if (opt_flag(o, "fit_band", TRUE) && nrow(band)) {
      if (ax_y$is_log) band$lo <- pmax(band$lo, ax_y$lim[1] * 1e-3)
      add(geom_ribbon(aes(x = .data$x, ymin = .data$lo, ymax = .data$hi, fill = .data$key, group = .data$key), data = band,
                      alpha = 0.18, colour = NA, show.legend = FALSE))
    }
  }
  centre <- if (mode == "points") NULL else summ[order(summ$group, summ$x), , drop = FALSE]
  if (!is.null(centre) && err_style == "band") {
    eb <- centre[is.finite(centre$lo) & is.finite(centre$hi), , drop = FALSE]
    if (nrow(eb)) add(geom_ribbon(aes(x = .data$x, ymin = .data$lo, ymax = .data$hi, fill = .data$key, group = .data$key),
                                  data = eb, alpha = 0.22, colour = NA, show.legend = FALSE))
  }
  # ---- lines
  if (connect != "none") {
    ld <- if (is.null(centre)) data.frame(x = main$x, y = main$y, key = main$key, g = main$group)
          else data.frame(x = centre$x, y = centre$center, key = centre$key, g = centre$group)
    ld <- ld[order(ld$g, ld$x), , drop = FALSE]
    m <- aes(x = .data$x, y = .data$y, colour = .data$key, group = .data$key)
    if (connect == "step") add(line_geom(geom_step, ld, m, direction = "hv", show.legend = TRUE))
    else add(line_geom(geom_line, ld, m, show.legend = TRUE))
  }
  if (has_fit && nrow(fit)) {
    add(line_geom(geom_line, fit, aes(x = .data$x, y = .data$y, colour = .data$key, group = .data$key), show.legend = TRUE,
                  na.rm = TRUE))
  }
  # ---- points
  shape_opt <- opt_chr(o, "point_shape", "circle")
  d_pt <- opt_num(o, "point_size", 6)
  spec <- marker_spec(ctx, mode = "group")
  point_layer <- function(df, spec, show.legend) {
    if (shape_opt == "auto" && !bubbles && !is.null(ctx$series)) {
      for (k in keys) if (is.null(ctx$series[[k]]$shape)) spec$ctx$series[[k]]$shape <-
          SERIES_SHAPES[place[[k]] %% length(SERIES_SHAPES) + 1]
      spec$args$shape <- "circle"
      marker_layer(spec, df, show.legend = show.legend)
    } else if (shape_opt == "auto" && !bubbles) {
      geom_point(aes(x = .data$x, y = .data$y, colour = .data$key, shape = .data$key), data = df,
                 size = pt_size(d_pt, 16), stroke = max(0.6, min(d_pt / 6, 1.6)) / 1.417, alpha = spec$alpha,
                 show.legend = show.legend)
    } else marker_layer(spec, df, show.legend = show.legend)
  }
  if (mode == "both" && show_points) {
    raw <- marker_spec(ctx, size = max(d_pt * 0.6, 2), alpha = min(spec$alpha, 0.45), mode = "group")
    add(point_layer(data.frame(x = main$x, y = main$y, key = main$key), raw, FALSE))
  }
  if (!is.null(centre) && err_style != "band") {
    eb <- centre[is.finite(centre$lo) | is.finite(centre$hi), , drop = FALSE]
    eb$lo[!is.finite(eb$lo)] <- eb$center[!is.finite(eb$lo)]
    eb$hi[!is.finite(eb$hi)] <- eb$center[!is.finite(eb$hi)]
    cap <- 2 * opt_num(o, "error_cap", 3) / P$w * diff(ax_x$tlim)
    error_pt <- if (is.null(ctx$series)) max(0.75, min(line_pt * 0.7, 1.5))
                else pmax(0.75, pmin(sty_each(ctx, eb$key, "line_width", line_pt) * 0.7, 1.5))
    if (nrow(eb)) add(geom_errorbar(aes(x = .data$x, ymin = .data$lo, ymax = .data$hi, colour = .data$key), data = eb,
                                    width = cap, linewidth = lw(error_pt), show.legend = FALSE))
  }
  if (show_points) {
    if (is.null(centre)) {
      pd <- data.frame(x = main$x, y = main$y, key = main$key)
      if (bubbles) {
        pd$size <- main$size
        pd <- pd[is.finite(pd$size) & pd$size >= 0, , drop = FALSE]
        pd <- pd[order(-pd$size), , drop = FALSE]            # small bubbles on top
        add(geom_point(aes(x = .data$x, y = .data$y, fill = .data$key, size = .data$size), data = pd, shape = 21,
                       colour = ctx$th$panel_bg, stroke = 0.35, alpha = spec$alpha, show.legend = TRUE))
      } else add(point_layer(pd, spec, TRUE))
    } else {
      add(point_layer(data.frame(x = centre$x, y = centre$center, key = centre$key), spec, TRUE))
    }
  }
  if (!is.null(excl)) layers <- c(layers, excluded_layers(ctx, on_xy(excl)))
  layers <- c(split_break_layers(layers, ax_x, ax_y), break_layers(ctx, ax_x, ax_y), break_layers(ctx, ax_y, ax_x))   # broken axis
  # ---- labels and rug
  if (opt_flag(comp, "has_label") && !is.null(main$label) && mode == "points") {
    ld <- main[!is.na(main$label) & nzchar(main$label), , drop = FALSE]
    if (nrow(ld)) add(ggrepel::geom_text_repel(
      aes(x = .data$x, y = .data$y, label = .data$label), data = ld, size = ts(ctx$f$tick * 0.9), colour = ctx$th$text,
      family = ctx$f$family, seed = 1, max.overlaps = if (nrow(ld) > 80) 8 else 20, max.time = 0.25, max.iter = 3000,
      min.segment.length = 0.3, segment.size = lw(0.5), segment.colour = ctx$muted,
      box.padding = 0.25, point.padding = d_pt / 72.27 / 2, show.legend = FALSE))
  }
  if (panel_fit_text) {
    i <- seq_len(nrow(fits))
    ft <- data.frame(x = ax_x$inv(ax_x$tlim[1] + diff(ax_x$tlim) * 6 / P$w),
                     y = ax_y$inv(ax_y$tlim[2] - diff(ax_y$tlim) * (4 + (i - 1) * fit_pt * 1.25) / P$h),
                     label = fits$label, key = fits$group)
    add(geom_text(aes(x = .data$x, y = .data$y, label = .data$label, colour = paste0(.data$key, DARK_SUFFIX)), data = ft,
                  hjust = 0, vjust = 1, size = ts(fit_pt), family = ctx$f$family, show.legend = FALSE))
  }
  if (opt_flag(o, "marginal_rug")) {
    add(geom_rug(aes(x = .data$x, y = .data$y, colour = .data$key), data = main, sides = "bl", alpha = 0.55,
                 linewidth = lw(0.6), length = grid::unit(min(0.03, 6 / P$h), "npc"), show.legend = FALSE))
  }

  title <- if (nzchar(ctx$labels$legend)) ctx$labels$legend else NULL
  guide <- legend_guide(ctx, legend, legend_labels, key_w)       # same guide on every scale, so the legends merge
  scales <- list()
  if (lt_map && is.null(ctx$series)) scales <- c(scales, list(scale_linetype_manual(
    values = auto_dash, breaks = keys, labels = legend_labels, name = title, drop = FALSE, guide = guide)))
  if (shape_opt == "auto" && !bubbles && is.null(ctx$series)) scales <- c(scales, list(scale_shape_manual(
    values = stats::setNames(SHAPE_CYCLE[place %% length(SHAPE_CYCLE) + 1], keys),
    breaks = keys, labels = legend_labels, name = title, drop = FALSE, guide = guide)))
  # the legend key of a series with its own styles
  glyph <- if (!is.null(ctx$series) && !bubbles) function(k) {
    g <- list()
    if (has_lines || !show_points) g$line <- list(colour = unname(group_cols(ctx, k)),
                                                  width = as.numeric(sty(ctx, k)$line_width %||% line_pt),
                                                  dash = series_dash(k))
    if (show_points) {
      a <- spec$args
      a$shape <- if (shape_opt == "auto") SERIES_SHAPES[place[[k]] %% length(SERIES_SHAPES) + 1] else shape_opt
      g$point <- series_marker(ctx, k, a)
    }
    g
  }
  if (bubbles) {
    size_title <- opt_chr(o, "size", "Size")
    scales <- c(scales, list(
      scale_size_area(max_size = pt_size(opt_num(o, "size_max", 22), 21, 0.35), name = size_title,
                      guide = guide_legend(order = 2, override.aes = list(fill = ctx$muted, alpha = 1))),
      guides(fill = if (length(keys) > 1) guide_legend(order = 1, override.aes = list(size = pt_size(8, 21, 0.35), alpha = 1))
                    else "none", colour = "none")))
  }
  extra <- list(
    if (bubbles) theme(legend.title = element_text(colour = ctx$th$text, size = ctx$f$legend, face = "bold")),
    if (!is.null(fit_labels)) theme(legend.spacing.y = grid::unit(ctx$f$legend * 0.45, "pt")))
  if (!is.null(o[["_inset"]]) && is.null(ctx$facet) && !isTRUE(ctx$is_inset) && !isTRUE(ctx$collect)) {
    layers <- c(layers, xy_inset_layers(ctx, o[["_inset"]], ax_x, ax_y, P))
  }
  xy_assemble(ctx, ax_x, ax_y, layers, legend, keys, key_labels = stats::setNames(legend_labels, keys),
              key_w = key_w, scales = scales, theme_extra = extra,
              x_breaks = ctx$inset_ticks$x, y_breaks = ctx$inset_ticks$y, glyph = glyph)
}

# Zoomed inset (options$`_inset`, see graphs/axes.py): the graph is rendered again
# as a small, boxed figure restricted to the region and placed inside the main
# panel; the region is outlined on the main graph and joined to the inset.
#   ax_x, ax_y  the resolved axes of the main graph;  P  its panel size (pt)
xy_inset_layers <- function(ctx, ins, ax_x, ax_y, P) {
  box <- num_vec(ins$box); rx <- num_vec(ins$x); ry <- num_vec(ins$y)
  if (length(box) != 4 || length(rx) != 2 || length(ry) != 2) return(list())
  ci <- ctx
  ci$is_inset <- TRUE
  for (k in c("x_min", "x_max", "y_min", "y_max", "x_tick_step", "y_tick_step", "_x_break", "_y_break", "_y_range",
              "_y2", "_minor")) ci$o[[k]] <- NULL
  ci$o$legend_position <- "none"; ci$o$x_tick_angle <- "0"
  ci$labels <- lapply(ci$labels, function(l) "")
  ci$th$frame <- "box"; ci$th$grid <- "none"; ci$th$axis_width <- max(ctx$th$axis_width * 0.8, 0.6)
  ci$f$tick <- ctx$f$tick * 0.8
  ci$hlines <- ctx$hlines; ci$vlines <- ctx$vlines
  iw <- (box[3] - box[1]) * P$w; ih <- (box[4] - box[2]) * P$h          # size of the inset's panel (pt)
  left <- ci$f$tick * 2.4 + 6; bottom <- ci$f$tick * 1.2 + 6             # room for its tick labels
  ci$W <- (iw + left + 4) / 72; ci$H <- (ih + bottom + 4) / 72
  ci$fixed_axes <- list(x = axis_spec(ci, "x", rx, mult = c(0, 0), fixed = rx),
                        y = axis_spec(ci, "y", ry, mult = c(0, 0), fixed = ry))
  ci$inset_ticks <- list(x = num_vec(ins$x_ticks), y = num_vec(ins$y_ticks))
  sub <- render_xy(ci) + theme(plot.margin = margin(0, 0, 0, 0), plot.background = element_rect(fill = NA, colour = NA),
                               axis.title = element_blank(), axis.title.x = element_blank(), axis.title.y = element_blank(),
                               axis.ticks.length = grid::unit(max(2, ci$f$tick * 0.3), "pt"),
                               legend.position = "none")
  gt <- ggplotGrob(sub)
  cell <- gt$layout[gt$layout$name == "panel", , drop = FALSE]
  pt <- function(u) if (length(u)) grid::convertUnit(sum(u), "pt", valueOnly = TRUE) else 0
  dl <- pt(gt$widths[seq_len(cell$l - 1)]); dr <- pt(gt$widths[seq_len(length(gt$widths) - cell$r) + cell$r])
  db <- pt(gt$heights[seq_len(length(gt$heights) - cell$b) + cell$b]); dt <- pt(gt$heights[seq_len(cell$t - 1)])
  # main panel fractions -> data units
  fx <- function(f) ax_x$inv(ax_x$tlim[1] + f * diff(ax_x$tlim))
  fy <- function(f) ax_y$inv(ax_y$tlim[1] + f * diff(ax_y$tlim))
  out <- list()
  if (opt_flag(ins, "outline", TRUE)) {
    lwd <- lw(max(ci$th$axis_width * 0.9, 0.6))
    rect <- c((ax_x$tr(rx[1]) - ax_x$tlim[1]) / diff(ax_x$tlim), (ax_y$tr(ry[1]) - ax_y$tlim[1]) / diff(ax_y$tlim),
              (ax_x$tr(rx[2]) - ax_x$tlim[1]) / diff(ax_x$tlim), (ax_y$tr(ry[2]) - ax_y$tlim[1]) / diff(ax_y$tlim))
    x0 <- rect[1] < box[1]; x1 <- rect[3] < box[3]; y0 <- rect[2] < box[2]; y1 <- rect[4] < box[4]
    use <- c(xor(x0, y0), x0 == y1, x1 == y0, xor(x1, y1))        # lower left, upper left, lower right, upper right
    cx <- c(1, 1, 3, 3); cy <- c(2, 4, 2, 4)
    seg <- data.frame(x = fx(rect[cx]), y = fy(rect[cy]), xend = fx(box[cx]), yend = fy(box[cy]))[use, , drop = FALSE]
    out <- c(out, list(annotate("rect", xmin = rx[1], xmax = rx[2], ymin = ry[1], ymax = ry[2], fill = NA,
                                colour = ctx$th$axis, linewidth = lwd)))
    if (nrow(seg)) out <- c(out, list(geom_segment(
      aes(x = .data$x, y = .data$y, xend = .data$xend, yend = .data$yend), data = seg, colour = ctx$th$axis,
      linewidth = lwd, show.legend = FALSE, inherit.aes = FALSE)))
  }
  c(out, list(annotation_custom(gt, xmin = fx(box[1] - dl / P$w), xmax = fx(box[3] + dr / P$w),
                                ymin = fy(box[2] - db / P$h), ymax = fy(box[4] + dt / P$h))))
}
register("xy", function(ctx) with_facets(ctx, render_xy, xy_finish))
