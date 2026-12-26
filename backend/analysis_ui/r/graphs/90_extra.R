# Rose plot, MA plot, Manhattan plot and flow diagram.
#
# `rose` and `flow_diagram` share the *canvas* payload documented in
# graphs/types_extra.py: polygons, paths and texts in one coordinate system
# with equal units, drawn by canvas_plot().

EM_FILL <- 0.95               # font size as a fraction of the em unit of an "em" canvas
CANVAS_LINE_H <- 1.3          # line height of multi-line texts (as in the layout and the other engines)

accent_col <- function(ctx, col, amount = 0.35) {
  if (ctx$dark) mix_col(col, "white", amount) else darken(col, amount)
}

# One row per vertex -> the same rows with the drawing properties of each
# primitive. `style_fn(style, key)` returns a named list of scalars.
canvas_style <- function(df, style_fn) {
  if (!has_rows(df)) return(NULL)
  df$style <- as.character(df$style); df$key <- as.character(df$key)
  df$key[is.na(df$key)] <- ""
  combo <- unique(df[, c("style", "key"), drop = FALSE])
  props <- lapply(seq_len(nrow(combo)), function(i) style_fn(combo$style[i], combo$key[i]))
  idx <- match(paste(df$style, df$key, sep = "\r"), paste(combo$style, combo$key, sep = "\r"))
  for (nm in unique(unlist(lapply(props, names)))) {
    vals <- lapply(props, function(p) if (is.null(p[[nm]])) NA else p[[nm]])
    df[[paste0(".", nm)]] <- unlist(vals)[idx]
  }
  df
}

# Layers, limits and text size of a canvas payload.
#   poly_fn  -> list(fill, colour, lwd (pt), alpha)      NA fill / colour = none
#   line_fn  -> list(colour, lwd (pt), z)                z < 0: under the polygons
#   text_fn  -> list(colour, size (pt), bold)
canvas_parts <- function(ctx, poly_fn, line_fn, text_fn, text_pt = NULL, legend = "none") {
  comp <- ctx$computed; f <- ctx$f
  xlim <- num_vec(comp$xlim); ylim <- num_vec(comp$ylim)
  polys <- canvas_style(ctx$frames$polys, poly_fn)
  lines <- canvas_style(ctx$frames$lines, line_fn)
  texts <- ctx$frames$texts
  xe <- diff(xlim); ye <- diff(ylim)
  scale_txt <- NA
  if (isTRUE(comp$em)) {
    # one unit = one em: never larger than the font, smaller when the drawing must shrink to fit
    P <- panel_size(ctx, left_w = 0, bottom_h = 0, has_x_title = FALSE, has_y_title = FALSE, legend = legend)
    pt <- if (is.null(text_pt) || !is.finite(text_pt)) f$base else text_pt
    s <- min(P$w / xe, P$h / ye, pt / EM_FILL)                    # points per em
    xlim <- mean(xlim) + c(-1, 1) * max(P$w / s, xe) / 2
    ylim <- mean(ylim) + c(-1, 1) * max(P$h / s, ye) / 2
    scale_txt <- s * EM_FILL
  }
  path_layer <- function(d) {
    if (!has_rows(d)) return(NULL)
    lapply(split(d, paste(d$.colour, d$.lwd)), function(q) {
      geom_path(aes(x = .data$x, y = .data$y, group = .data$id), data = q, colour = q$.colour[1],
                linewidth = lw(q$.lwd[1]), lineend = "butt", linejoin = "round", show.legend = FALSE)
    })
  }
  poly_layer <- function(d) {
    if (!has_rows(d)) return(NULL)
    lapply(split(d, factor(paste(d$style, d$key), levels = unique(paste(d$style, d$key)))), function(q) {
      geom_polygon(aes(x = .data$x, y = .data$y, group = .data$id), data = q,
                   fill = if (is.na(q$.fill[1])) NA else q$.fill[1], alpha = if (is.na(q$.fill[1])) NA else q$.alpha[1],
                   colour = if (is.na(q$.colour[1])) NA else q$.colour[1], linewidth = lw(q$.lwd[1]),
                   linejoin = "mitre", show.legend = FALSE)
    })
  }
  under <- if (has_rows(lines)) lines[lines$.z < 0, , drop = FALSE] else NULL
  over <- if (has_rows(lines)) lines[lines$.z >= 0, , drop = FALSE] else NULL
  front <- if (has_rows(polys)) polys[polys$.z > 0, , drop = FALSE] else NULL
  back <- if (has_rows(polys)) polys[polys$.z <= 0, , drop = FALSE] else NULL
  layers <- c(path_layer(under), poly_layer(back), path_layer(over), poly_layer(front))
  if (has_rows(texts)) {
    texts$style <- as.character(texts$style); texts$key <- as.character(texts$key)
    tp <- lapply(seq_len(nrow(texts)), function(i) text_fn(texts$style[i], texts$key[i]))
    get <- function(nm, default) vapply(tp, function(p) if (is.null(p[[nm]])) default else p[[nm]], default)
    size <- if (is.finite(scale_txt)) rep(scale_txt, nrow(texts)) else get("size", f$tick)
    layers <- c(layers, list(geom_text(
      aes(x = .data$x, y = .data$y, label = .data$text), data = texts, colour = get("colour", ctx$th$text),
      size = ts(size), family = f$family, lineheight = CANVAS_LINE_H,
      fontface = ifelse(get("bold", FALSE), "bold", "plain"),
      hjust = c(left = 0, center = 0.5, right = 1)[as.character(texts$ha)],
      vjust = c(top = 1, middle = 0.5, bottom = 0)[as.character(texts$va)])))
  }
  list(layers = layers, xlim = xlim, ylim = ylim)
}

canvas_plot <- function(ctx, parts, legend = "none", scales = NULL) {
  ggplot() + parts$layers + scales +
    scale_x_continuous(expand = c(0, 0)) + scale_y_continuous(expand = c(0, 0)) +
    coord_fixed(xlim = parts$xlim, ylim = parts$ylim, expand = FALSE, clip = "off") +
    gg_labs(ctx, x = "", y = "") + gg_theme(ctx, legend = legend, void = TRUE)
}

# ==================================================================== rose
render_rose <- function(ctx) {
  o <- ctx$o; comp <- ctx$computed; f <- ctx$f
  if (!has_rows(ctx$frames$polys) && !has_rows(ctx$frames$lines)) aui_stop("There are no values to plot yet.")
  alpha <- opt_num(o, "fill_alpha", 0.6)
  outline <- opt_chr(o, "outline", "panel")
  grid <- ctx$th$grid_color
  soft <- ctx$muted
  fs <- opt_num(o, "label_size", f$tick)
  groups <- chr_vec(comp$groups)
  show_legend <- isTRUE(comp$legend)
  legend <- if (show_legend) legend_position(ctx, "right") else "none"
  poly_fn <- function(style, key) {
    col <- unname(group_cols(ctx, key))
    if (style == "wedge") {
      ec <- switch(outline, panel = ctx$th$panel_bg, match = col, black = ctx$ink, NA)
      list(fill = col, colour = ec, lwd = if (is.na(ec)) 0 else 0.6, alpha = alpha, z = 0)
    } else list(fill = accent_col(ctx, col), colour = NA, lwd = 0, alpha = 1, z = 1)
  }
  line_fn <- function(style, key) {
    if (style %in% c("mean", "ci")) list(colour = accent_col(ctx, unname(group_cols(ctx, key))),
                                         lwd = if (style == "mean") 1.8 else 2.4, z = 1)
    else if (style == "frame") list(colour = soft, lwd = 0.8, z = -1)
    else list(colour = grid, lwd = 0.6, z = -1)
  }
  text_fn <- function(style, key) {
    if (style == "ring") list(size = fs * 0.8, colour = soft)
    else if (style == "panel") list(size = f$base, bold = TRUE)
    else list(size = fs)
  }
  parts <- canvas_parts(ctx, poly_fn, line_fn, text_fn, legend = legend)
  scales <- NULL
  if (show_legend) {
    # an invisible layer that only carries the legend keys
    key_df <- data.frame(x = mean(parts$xlim), y = mean(parts$ylim), key = factor(groups, levels = groups))
    parts$layers <- c(parts$layers, list(geom_tile(aes(x = .data$x, y = .data$y, fill = .data$key), data = key_df,
                                                    width = 0, height = 0, alpha = alpha, show.legend = TRUE)))
    scales <- c(colour_scales(ctx, groups, legend = legend, aesthetics = "fill"),
                list(guides(fill = guide_legend(override.aes = list(alpha = alpha, colour = NA)))))
  }
  canvas_plot(ctx, parts, legend = legend, scales = scales)
}
register("rose", render_rose)

# ============================================================ flow_diagram
render_flow_diagram <- function(ctx) {
  o <- ctx$o
  if (!has_rows(ctx$frames$polys)) aui_stop("There are no steps to draw yet.")
  lwd <- opt_num(o, "line_width", 1)
  tint <- opt_chr(o, "box_fill", "none") == "tint"
  poly_fn <- function(style, key) {
    if (style == "arrow_head") return(list(fill = ctx$ink, colour = ctx$ink, lwd = lwd * 0.5, alpha = 1, z = 1))
    col <- unname(group_cols(ctx, key))
    list(fill = if (tint) mix_col(col, ctx$th$panel_bg, 0.86) else NA, colour = if (tint) col else ctx$ink,
         lwd = lwd, alpha = 1, z = 0)
  }
  parts <- canvas_parts(ctx, poly_fn, function(style, key) list(colour = ctx$ink, lwd = lwd, z = 1),
                        function(style, key) list(colour = ctx$th$text), text_pt = opt_num(o, "text_size", NA))
  canvas_plot(ctx, parts)
}
register("flow_diagram", render_flow_diagram)

# ================================================================= ma_plot
render_ma_plot <- function(ctx) {
  o <- ctx$o; comp <- ctx$computed; f <- ctx$f
  d <- ctx$frames$main
  if (!has_rows(d)) aui_stop("There are no complete mean / fold change rows to plot yet.")
  d <- keyed(d, "status")
  d <- d[is.finite(d$x) & is.finite(d$y), , drop = FALSE]
  keys <- levels(d$status)
  counts <- comp$counts %||% list()
  labels <- stats::setNames(vapply(keys, function(kk) {
    n <- opt_num(counts, kk, sum(d$key == kk))
    sprintf("%s (%s)", kk, format(n, big.mark = ","))
  }, character(1)), keys)
  yt <- opt_num(comp, "y_threshold", 0)
  yr <- finite_range(d$y)
  symmetric <- is.na(opt_num(o, "y_min")) && is.na(opt_num(o, "y_max")) && opt_chr(o, "y_scale", "linear") == "linear" &&
    all(is.finite(yr))
  if (symmetric) yr <- c(-1, 1) * max(abs(yr), yt * 1.15)
  ax_x <- axis_spec(ctx, "x", finite_range(d$x), mult = c(0.04, 0.04))
  ax_y <- axis_spec(ctx, "y", yr, mult = c(0.07, 0.07))
  legend <- legend_position(ctx, "right")
  d <- d[on_scale(ax_x, d$x) & on_scale(ax_y, d$y), , drop = FALSE]
  layers <- list()
  if (opt_flag(o, "show_thresholds", TRUE)) {
    lwd <- lw(0.8)
    if (on_scale(ax_y, 0)) layers <- c(layers, list(geom_hline(yintercept = 0, colour = ctx$muted, linewidth = lwd)))
    v <- c(-yt, yt); v <- v[is.finite(v) & v != 0 & on_scale(ax_y, v)]
    if (yt > 0 && length(v)) layers <- c(layers, list(geom_hline(yintercept = v, colour = ctx$muted, linewidth = lwd, linetype = "42")))
  }
  dia <- opt_num(o, "point_size", 3); alpha <- opt_num(o, "point_alpha", 0.7)
  ns <- d$key == "Not significant" | !(d$key %in% c("Up", "Down"))
  d <- rbind(d[ns, , drop = FALSE], d[!ns, , drop = FALSE])     # significant points on top
  layers <- c(layers, list(geom_point(aes(x = .data$x, y = .data$y, colour = .data$key), data = d, shape = 16,
                                      size = pt_size(dia, 16), stroke = 0, alpha = alpha, show.legend = TRUE)))
  lab <- d[!is.na(d$label) & nzchar(d$label), , drop = FALSE]
  if (nrow(lab)) {
    size_pt <- opt_num(o, "label_size", f$tick * 0.85)
    layers <- c(layers, list(ggrepel::geom_text_repel(
      aes(x = .data$x, y = .data$y, label = .data$label), data = lab, size = ts(size_pt), colour = ctx$th$text,
      family = f$family, seed = 1, max.overlaps = Inf, max.time = 0.3, max.iter = 4000, min.segment.length = 0.2,
      segment.size = lw(0.5), segment.colour = ctx$muted, box.padding = 0.3, point.padding = dia / 72.27 / 2 + 0.01,
      show.legend = FALSE)))
  }
  xy_assemble(ctx, ax_x, ax_y, layers, legend, keys, key_labels = labels, dark = FALSE) +
    guides(colour = guide_legend(override.aes = list(size = pt_size(max(dia, 6), 16), alpha = 1), reverse = TRUE),
           fill = "none")
}
register("ma_plot", render_ma_plot)

# =============================================================== manhattan
# All points are drawn as vectors (ggplot2 has no built-in rasterised layer);
# the thinning done by the data preparation keeps the number of points bounded.
render_manhattan <- function(ctx) {
  o <- ctx$o; comp <- ctx$computed; f <- ctx$f
  d <- ctx$frames$main; ticks <- ctx$frames$ticks
  if (!has_rows(d)) aui_stop("There are no complete chromosome / position / P value rows to plot yet.")
  d <- keyed(d, "status")
  d <- d[is.finite(d$x) & is.finite(d$y), , drop = FALSE]
  keys <- levels(d$status)
  g_line <- opt_num(comp, "genome_line", NA); s_line <- opt_num(comp, "suggestive_line", NA)
  xr <- num_vec(comp$x_range)
  if (length(xr) != 2 || any(!is.finite(xr))) xr <- finite_range(d$x)
  pad <- diff(xr) * 0.012; if (!is.finite(pad) || pad <= 0) pad <- 1
  d$label <- ifelse(is.na(d$label), "", as.character(d$label))
  has_labels <- any(nzchar(d$label))
  ax_x <- axis_spec(ctx, "x", c(xr[1] - pad, xr[2] + pad), mult = c(0, 0))
  ax_y <- axis_spec(ctx, "y", finite_range(d$y, 0, g_line, s_line), zero = TRUE, flush = TRUE,
                    mult = c(0, if (has_labels) 0.14 else 0.06))
  P <- xy_panel(ctx, ax_y, "none")
  ax_x <- axis_on_page(ax_x, P$w, TRUE); ax_y <- axis_on_page(ax_y, P$h, FALSE)
  d <- d[on_scale(ax_y, d$y) | !ax_y$is_log, , drop = FALSE]
  layers <- list()
  if (is.finite(s_line) && on_scale(ax_y, s_line)) layers <- c(layers, list(geom_hline(
    yintercept = s_line, colour = mix_col(ctx$ink, ctx$th$panel_bg, 0.45), linewidth = lw(0.9), linetype = "13")))
  if (is.finite(g_line) && on_scale(ax_y, g_line)) layers <- c(layers, list(geom_hline(
    yintercept = g_line, colour = mix_col(ctx$ink, ctx$th$panel_bg, 0.2), linewidth = lw(0.9), linetype = "53")))
  dia <- opt_num(o, "point_size", 2.5); alpha <- opt_num(o, "point_alpha", 0.9)
  sig <- d$key == "Genome-wide significant"
  layers <- c(layers, list(
    geom_point(aes(x = .data$x, y = .data$y, colour = .data$key), data = d[!sig, , drop = FALSE], shape = 16,
               size = pt_size(dia, 16), stroke = 0, alpha = alpha, show.legend = FALSE),
    if (any(sig)) geom_point(aes(x = .data$x, y = .data$y, colour = .data$key), data = d[sig, , drop = FALSE], shape = 16,
                             size = pt_size(dia * 1.25, 16), stroke = 0, alpha = alpha, show.legend = FALSE)))
  lab <- d[nzchar(d$label), , drop = FALSE]
  if (nrow(lab)) {
    size_pt <- opt_num(o, "label_size", f$tick * 0.85)
    layers <- c(layers, list(ggrepel::geom_text_repel(
      aes(x = .data$x, y = .data$y, label = .data$label), data = lab, size = ts(size_pt), colour = ctx$th$text,
      family = f$family, seed = 1, max.overlaps = Inf, max.time = 0.3, max.iter = 4000, min.segment.length = 0.2,
      segment.size = lw(0.5), segment.colour = ctx$muted, box.padding = 0.3, point.padding = dia / 72.27 / 2 + 0.01,
      show.legend = FALSE)))
  }
  # chromosome names at the centre of each chromosome; names that would run into their neighbour are left out
  angle <- tick_angle(opt_chr(o, "x_tick_angle", "auto"))
  tx <- as.numeric(ticks$x); tl <- as.character(ticks$label)
  w <- if (is.null(angle)) text_w(ctx, tl, f$tick) else rep(f$tick, length(tl))
  left <- (tx - ax_x$lim[1]) / diff(ax_x$lim) * P$w - w / 2
  last <- -Inf
  for (i in seq_along(tl)) {
    if (left[i] < last + 1.5) tl[i] <- "" else last <- left[i] + w[i]
  }
  ggplot() + ref_lines(ctx, ax_x, ax_y) + layers +
    axis_scale(ctx, ax_x, breaks = tx, labels = tl) + axis_scale(ctx, ax_y) +
    colour_scales(ctx, keys, legend = "none") +
    coord_cartesian(xlim = ax_x$lim, ylim = ax_y$lim, expand = FALSE) +
    gg_labs(ctx) + gg_theme(ctx, legend = "none", x_angle = angle) +
    theme(panel.grid.major.x = element_blank(), panel.grid.minor.x = element_blank())
}
register("manhattan", render_manhattan)
