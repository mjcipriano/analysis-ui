# Synergy surface, spider plot and swimmer plot (payloads: graphs/types_drug.py).
# The synergy heat map uses the ordinary heat-map renderer.

# ======================================================== synergy_surface
render_synergy_surface <- function(ctx) {
  polys <- ctx$frames$polys
  if (!has_rows(polys)) aui_stop("There are no values to plot yet.")
  stops <- chr_vec(ctx$o[["_colormap"]])
  if (length(stops) < 2) stops <- c("#2166AC", "#F7F7F7", "#B2182B")
  ramp <- grDevices::colorRamp(stops)
  t <- pmin(pmax(as.numeric(as.character(polys$key)), 0), 1)
  rgbv <- ramp(t)
  polys$col <- grDevices::rgb(rgbv[, 1], rgbv[, 2], rgbv[, 3], maxColorValue = 255)
  soft <- mix_col(ctx$th$text, ctx$th$panel_bg, 0.55)
  edge <- mix_col(ctx$th$text, ctx$th$panel_bg, 0.45)
  line_fn <- function(style, key) {
    if (style == "axis") list(colour = ctx$th$axis, lwd = 0.8, z = -1) else list(colour = soft, lwd = 0.4, z = -1)
  }
  text_fn <- function(style, key) list(colour = ctx$th$text, size = if (style == "title") ctx$f$axis_title else ctx$f$tick)
  ctx$frames$polys <- NULL
  parts <- canvas_parts(ctx, function(style, key) list(), line_fn, text_fn)
  # one layer for all faces: ids are numbered back to front, which is the drawing order
  faces <- geom_polygon(aes(x = .data$x, y = .data$y, group = .data$id, fill = .data$col), data = polys,
                        colour = edge, linewidth = lw(0.5), linejoin = "round", show.legend = FALSE)
  n <- length(parts$layers)
  parts$layers <- c(parts$layers[seq_len(n - 1)], list(faces), parts$layers[n])
  canvas_plot(ctx, parts, scales = list(scale_fill_identity()))
}
register("synergy_surface", render_synergy_surface)

# ================================================================= spider
render_spider <- function(ctx) {
  o <- ctx$o; comp <- ctx$computed; f <- ctx$f
  d <- ctx$frames$lines; ends <- ctx$frames$ends
  if (!has_rows(d)) aui_stop("There are no subjects to plot yet.")
  d <- keyed(d, "key"); ends <- keyed(ends, "key")
  keys <- chr_vec(comp$keys)
  th <- comp$thresholds %||% list()
  marks <- vapply(th, function(t) as.numeric(t$value), numeric(1))
  labels <- vapply(th, function(t) as.character(t$label %||% ""), character(1))
  size <- opt_num(o, "point_size", 3.5); lwd <- opt_num(o, "line_width", 1.4); alpha <- opt_num(o, "line_alpha", 0.9)
  label_subjects <- isTRUE(comp$label_subjects)
  going <- ends[as.logical(ends$ongoing), , drop = FALSE]
  has_going <- nrow(going) > 0
  xr <- range(d$x); span <- max(diff(xr), 1e-9)
  ax_x <- axis_spec(ctx, "x", c(xr[1], xr[2] + span * (if (label_subjects) 0.1 else 0.03)), mult = c(0.02, 0.02))
  ax_y <- axis_spec(ctx, "y", finite_range(d$y, marks, ctx$hlines), mult = c(0.07, 0.07))
  legend <- legend_position(ctx, if ((length(keys) > 1 && length(keys) <= 24) || has_going) "right" else "none")
  soft <- ctx$muted
  layers <- list()
  if (isTRUE(comp$zero)) layers <- c(layers, list(geom_hline(yintercept = 0, colour = soft, linewidth = lw(0.8))))
  if (length(marks)) {
    layers <- c(layers, list(geom_hline(yintercept = marks, colour = soft, linewidth = lw(0.9), linetype = "42")))
    tl <- data.frame(x = ax_x$lim[2], y = marks, text = labels)
    tl <- tl[nzchar(tl$text), , drop = FALSE]
    if (nrow(tl)) layers <- c(layers, list(geom_text(aes(x = .data$x, y = .data$y, label = .data$text), data = tl,
                                                     hjust = 1.05, vjust = -0.45, colour = soft, family = f$family,
                                                     size = ts(f$tick * 0.85))))
  }
  layers <- c(layers, list(geom_path(aes(x = .data$x, y = .data$y, group = .data$subject, colour = .data$key), data = d,
                                     linewidth = lw(lwd), alpha = alpha, lineend = "round", linejoin = "round",
                                     show.legend = c(colour = TRUE, shape = FALSE))))
  if (isTRUE(comp$show_points)) {
    layers <- c(layers, list(geom_point(aes(x = .data$x, y = .data$y, colour = .data$key), data = d, shape = 16,
                                        size = pt_size(size, 16), stroke = 0, alpha = alpha, show.legend = FALSE)))
  }
  if (has_going) {
    layers <- c(layers, list(geom_text(aes(x = .data$x, y = .data$y, colour = .data$key), data = going, label = "▶",
                                       hjust = -0.35, size = ts(max(size + 3, 7)), family = f$family,
                                       show.legend = FALSE)))
  }
  if (label_subjects) {
    ends$hj <- if (has_going) -0.6 else -0.25
    layers <- c(layers, list(geom_text(aes(x = .data$x, y = .data$y, label = .data$subject, colour = .data$key),
                                       data = ends, hjust = ends$hj, size = ts(f$tick * 0.8), family = f$family,
                                       show.legend = FALSE)))
  }
  extra <- list()
  if (has_going) {
    dummy <- data.frame(x = NA_real_, y = NA_real_, status = "Still on study")
    layers <- c(layers, list(geom_point(aes(x = .data$x, y = .data$y, shape = .data$status), data = dummy,
                                        colour = ctx$ink, size = 2.5, na.rm = TRUE,
                                        show.legend = c(shape = TRUE, colour = FALSE))))
    extra <- list(scale_shape_manual(values = c("Still on study" = "▶"), name = NULL,
                                     guide = guide_legend(order = 2)))
  }
  ggplot() + layers + ref_lines(ctx, ax_x, ax_y) +
    colour_scales(ctx, keys, legend = legend, aesthetics = "colour", key_w = 2) + extra +
    axis_scale(ctx, ax_x) + axis_scale(ctx, ax_y) +
    coord_cartesian(xlim = ax_x$lim, ylim = ax_y$lim, expand = FALSE, clip = "off") +
    gg_theme(ctx, legend = legend, key_w = 2) + gg_labs(ctx)
}
register("spider", render_spider)

# ================================================================ swimmer
SWIM_PCH <- c(circle = 21, square = 22, diamond = 23, triangle = 24, circle_open = 1, triangle_open = 2,
              square_open = 0)
SWIM_GLYPH <- c(circle = "●", square = "■", diamond = "◆", triangle = "▲", circle_open = "○", triangle_open = "△",
                square_open = "□")

render_swimmer <- function(ctx) {
  o <- ctx$o; comp <- ctx$computed; f <- ctx$f
  bars <- ctx$frames$bars; events <- ctx$frames$events; arrows <- ctx$frames$arrows
  if (!has_rows(bars)) aui_stop("There are no subjects to plot yet.")
  subjects <- chr_vec(comp$subjects); n <- length(subjects)
  pos <- function(s) n - match(as.character(s), subjects)          # the first subject at the top
  width <- opt_num(o, "bar_width", 0.7); alpha <- opt_num(o, "fill_alpha", 0.85); size <- opt_num(o, "point_size", 7)
  bars <- keyed(bars, "key")
  bars$yc <- pos(bars$subject)
  keys <- chr_vec(comp$groups)
  has_group <- isTRUE(comp$has_group)
  ev <- comp$events %||% list()
  names_ev <- vapply(ev, function(e) as.character(e$name), character(1))
  has_events <- has_rows(events)
  has_arrows <- has_rows(arrows)
  legend <- legend_position(ctx, if (has_group || length(names_ev) || has_arrows) "right" else "none")
  x_all <- c(bars$start, bars$end, if (has_events) events$time)
  lo <- min(0, x_all); hi <- max(x_all)
  ax_x <- axis_spec(ctx, "x", c(lo, hi + (hi - lo) * 0.04), zero = TRUE, flush = TRUE, mult = c(0, 0.02))
  layers <- list(geom_rect(aes(xmin = .data$start, xmax = .data$end, ymin = .data$yc - width / 2,
                               ymax = .data$yc + width / 2, fill = .data$key), data = bars,
                           colour = ctx$th$panel_bg, linewidth = lw(0.6), alpha = alpha,
                           show.legend = if (has_group) c(fill = TRUE, shape = FALSE) else FALSE))
  ongoing_label <- as.character(comp$ongoing_label %||% "Ongoing")
  glyphs <- character(0); glyph_col <- character(0); breaks <- character(0)
  for (e in ev) {
    nm <- as.character(e$name); shape <- as.character(e$shape)
    col <- unname(group_cols(ctx, nm)); pch <- unname(SWIM_PCH[shape])
    open <- pch < 20
    sub <- if (has_events) events[as.character(events$event) == nm, , drop = FALSE] else events
    if (has_rows(sub)) {
      d <- data.frame(x = sub$time, y = pos(sub$subject))
      stroke <- if (open) 1.1 else 0.6
      layers <- c(layers, list(geom_point(aes(x = .data$x, y = .data$y), data = d, shape = pch,
                                          colour = if (open) col else "#FFFFFF", fill = col,
                                          size = pt_size(size, pch, stroke), stroke = stroke / 1.417,
                                          show.legend = FALSE)))
    }
    breaks <- c(breaks, nm); glyphs <- c(glyphs, unname(SWIM_GLYPH[shape])); glyph_col <- c(glyph_col, col)
  }
  if (has_arrows) {
    a <- keyed(arrows, "key")
    a$yc <- pos(a$subject)
    layers <- c(layers, list(geom_text(aes(x = .data$end, y = .data$yc, colour = .data$key), data = a, label = "▶",
                                       hjust = -0.15, size = ts(size + 1), family = f$family, show.legend = FALSE)))
    breaks <- c(breaks, ongoing_label); glyphs <- c(glyphs, "▶"); glyph_col <- c(glyph_col, ctx$ink)
  }
  extra <- list()
  if (length(breaks)) {
    # legend keys of the events: an invisible point per entry carries the glyph
    key_df <- data.frame(x = NA_real_, y = NA_real_, ev = factor(breaks, levels = breaks))
    layers <- c(layers, list(geom_point(aes(x = .data$x, y = .data$y, shape = .data$ev), data = key_df, na.rm = TRUE,
                                        size = pt_size(size, 16), colour = ctx$ink,
                                        show.legend = c(shape = TRUE, fill = FALSE, colour = FALSE))))
    extra <- list(scale_shape_manual(values = stats::setNames(glyphs, breaks), breaks = breaks, limits = breaks,
                                     name = NULL,
                                     guide = guide_legend(order = 2, override.aes = list(colour = glyph_col))))
  }
  tick <- min(f$tick, ctx$H * 72 * 0.78 / max(n, 1) / 1.1)
  fills <- colour_scales(ctx, keys, legend = if (has_group) legend else "none", aesthetics = "fill")
  ggplot() + layers + ref_lines(ctx, ax_x) + fills +
    colour_scales(ctx, keys, legend = "none", aesthetics = "colour") + extra +
    axis_scale(ctx, ax_x) +
    scale_y_continuous(breaks = rev(seq_len(n) - 1), labels = subjects, expand = c(0, 0)) +
    coord_cartesian(xlim = ax_x$lim, ylim = c(-0.6, n - 0.4), expand = FALSE, clip = "off") +
    gg_theme(ctx, legend = legend) + gg_labs(ctx) +
    guides(colour = "none") +
    theme(axis.text.y = element_text(size = tick), axis.ticks.y = element_blank())
}
register("swimmer", render_swimmer)
