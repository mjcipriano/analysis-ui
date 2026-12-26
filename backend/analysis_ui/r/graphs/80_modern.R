# SuperPlot, estimation plot, Venn diagram, UpSet plot and dot-plot matrix.
# The payloads are documented in graphs/types_modern.py (_prep_* docstrings).

nz_label <- function(s) if (is.null(s) || length(s) != 1 || is.na(s) || !nzchar(s)) NULL else s

# Several ggplots on one page (patchwork) with the figure's titles, caption and background.
combine_plots <- function(ctx, plots, ...) {
  L <- ctx$labels; f <- ctx$f
  pad <- max(5, f$base * 0.55)
  th <- gg_theme(ctx, legend = "none") + theme(
    plot.background = element_rect(fill = if (ctx$th$transparent) NA else ctx$th$bg, colour = NA),
    plot.margin = margin(if (nzchar(L$title) || nzchar(L$subtitle)) pad else 0, 0, if (nzchar(L$caption)) pad else 0,
                         if (nzchar(L$title) || nzchar(L$subtitle) || nzchar(L$caption)) pad else 0),
    plot.title.position = "plot")
  patchwork::wrap_plots(plots, ...) +
    patchwork::plot_annotation(title = nz_label(L$title), subtitle = nz_label(L$subtitle), caption = nz_label(L$caption),
                               theme = th)
}

# ============================================================== superplot
MEAN_SHAPES <- c(21, 22, 24, 23)

kind_superplot <- function(ctx, S) {
  o <- ctx$o; comp <- ctx$computed
  means <- ctx$frames$means
  reps <- chr_vec(comp$replicates)
  if (!length(reps)) reps <- unique(as.character(S$main$replicate))
  show_points <- opt_flag(o, "show_points", TRUE)
  show_summary <- opt_flag(o, "show_summary", TRUE)
  connect <- opt_flag(comp, "connect")
  auto_shape <- opt_chr(o, "mean_shape", "circle") == "auto"
  s <- S$summ
  nr <- max(length(reps), 1); step <- min(0.5 / nr, 0.1)
  if (!has_rows(means)) means <- data.frame(group = character(0), replicate = character(0), value = numeric(0))
  means <- means[is.finite(means$value) & as.character(means$group) %in% S$gl, , drop = FALSE]
  means$gi <- match(as.character(means$group), S$gl)
  means$ri <- match(as.character(means$replicate), reps)
  means$cx <- means$gi + (means$ri - (nr + 1) / 2) * step
  means$cell <- paste(means$gi, means$gi, sep = ":")
  means$key <- as.character(means$replicate)
  cand_v <- c(if (show_points) S$main$value, means$value, if (show_summary) pmax(s$hi, s$center, na.rm = TRUE))
  cand_c <- c(if (show_points) S$main$cell, means$cell, if (show_summary) s$cell)
  ok <- is.finite(cand_v)
  tops <- if (any(ok)) tapply(cand_v[ok], cand_c[ok], max) else NULL
  title <- if (nzchar(ctx$labels$legend)) ctx$labels$legend else NULL
  extra <- if (auto_shape) list(scale_shape_manual(
    values = stats::setNames(MEAN_SHAPES[(seq_along(reps) - 1) %% 4 + 1], reps), breaks = reps, name = title, drop = FALSE))
  list(range = finite_range(if (show_points) S$main$value, means$value, if (show_summary) c(s$lo, s$hi, s$center)),
       tops = tops, keys = reps, legend_default = "right", extra = extra,
       layers = function(ax, M) {
         out <- list()
         if (show_points) {
           spec <- marker_spec(ctx, size = opt_num(o, "point_size", 3), shape = "circle",
                               alpha = opt_num(o, "point_alpha", 0.45), mode = "group")
           df <- S$main[on_scale(ax, S$main$value), , drop = FALSE]
           if (nrow(df)) {
             half <- min(opt_num(o, "jitter", 0.36), 0.48)
             off <- spread_points(ax$tr(df$value), df$cell, opt_chr(o, "point_layout", "swarm"), half,
                                  spec$d / M$unit_pt, spec$d / M$vlen * diff(ax$tlim))
             out <- c(out, list(marker_layer(spec, data.frame(x = df$cx + off, y = df$value,
                                                              key = as.character(df$replicate)))))
           }
         }
         md <- means[on_scale(ax, means$value), , drop = FALSE]
         if (nrow(md)) {
           if (connect) {
             md <- md[order(md$key, md$cx), , drop = FALSE]
             out <- c(out, list(geom_line(aes(x = .data$cx, y = .data$value, group = .data$key, colour = .data$key),
                                          data = md, linewidth = lw(opt_num(o, "line_width", 1.2)), show.legend = FALSE)))
           }
           d_pt <- opt_num(o, "mean_size", 9)
           stroke <- max(0.8, min(1.4, d_pt / 8)) / 1.417
           m <- aes(x = .data$cx, y = .data$value, fill = .data$key)
           args <- list(data = md, colour = ctx$ink, stroke = stroke, size = pt_size(d_pt, 21, stroke), show.legend = TRUE)
           if (auto_shape) m$shape <- quote(.data$key) else args$shape <- 21
           args$mapping <- m
           out <- c(out, list(do.call(geom_point, args)))
         }
         if (show_summary) {
           sf <- summary_frame(S, ax)
           ew <- opt_num(o, "error_width", 1.2)
           sw <- opt_num(o, "summary_width", 0.5)
           out <- c(out, errorbar_layers(sf, opt_num(o, "error_cap", 0.2), ew, colour = ctx$ink))
           if (nrow(sf)) out <- c(out, list(geom_segment(
             aes(x = .data$x - sw / 2, xend = .data$x + sw / 2, y = .data$center, yend = .data$center),
             data = sf, colour = ctx$ink, linewidth = lw(max(ew * 1.5, 1.4)), lineend = "butt", show.legend = FALSE)))
         }
         out
       })
}
register("superplot", categorical(kind_superplot, FALSE))

# ======================================================== estimation plot
render_estimation <- function(ctx) {
  o <- ctx$o; comp <- ctx$computed; f <- ctx$f
  main <- ctx$frames$main; summ <- ctx$frames$summary; eff <- ctx$frames$effects; dist <- ctx$frames$dist
  if (!has_rows(main)) aui_stop("There are no numeric values to plot yet.")
  groups <- chr_vec(comp$groups)
  if (!length(groups)) groups <- unique(as.character(main$group))
  k <- length(groups)
  main$g <- as.character(main$group)
  main <- main[is.finite(main$value) & main$g %in% groups, , drop = FALSE]
  main$gi <- match(main$g, groups)
  floating <- identical(opt_chr(comp, "layout", "stacked"), "floating") && k == 2
  paired <- opt_flag(comp, "paired")
  ref <- opt_num(comp, "ref", 0); scale <- opt_num(comp, "scale", 1)
  if (!is.finite(scale) || scale == 0) scale <- 1
  control <- opt_chr(comp, "control", groups[1])
  ename <- opt_chr(comp, "effect_label", "Difference")
  width <- opt_num(o, "violin_width", 0.45); alpha <- opt_num(o, "fill_alpha", 0.45)
  ew <- opt_num(o, "error_width", 1.6); msize <- opt_num(o, "effect_size", 7)
  has_eff <- has_rows(eff); has_dist <- has_rows(dist) && width > 0
  if (has_eff) { eff$g <- as.character(eff$group); eff$gi <- match(eff$g, groups) }
  if (has_dist) { dist$g <- as.character(dist$group); dist$gi <- match(dist$g, groups) }
  if (!has_rows(summ)) summ <- data.frame(group = character(0), n = numeric(0), center = numeric(0), lo = numeric(0), hi = numeric(0))
  summ$g <- as.character(summ$group); summ$gi <- match(summ$g, groups)
  n_by <- stats::setNames(summ$n, summ$g)
  tr <- if (floating) function(v) ref + scale * v else identity
  eff_vals <- c(if (has_eff) c(eff$effect, eff$lo, eff$hi), if (has_dist) dist$y)
  E <- ctx$frames$excluded                             # values excluded in the data table: raw-data axis only
  if (has_rows(E)) {
    E <- data.frame(value = E$value, gi = match(as.character(E$group), groups))
    E <- E[is.finite(E$value) & !is.na(E$gi), , drop = FALSE]
  }
  # y_min / y_max belong to the raw-data axis (the floating effect axis is tied to it and follows)
  ax <- axis_spec(ctx, "y", finite_range(main$value, summ$lo, summ$hi, if (floating) tr(eff_vals),
                                         if (has_rows(E)) E$value), mult = c(0.07, 0.07))
  count <- function(g) { v <- n_by[g]; ifelse(is.na(v), 0, v) }
  top_labels <- sprintf("%s\nN = %s", groups, count(groups))
  if (floating) top_labels <- c(top_labels, sprintf("%s\nminus\n%s", groups[2], control))
  xlim <- c(0.4, if (floating) 3 + max(width, 0.25) + 0.15 else k + 0.6 + (if (width > 0.3) 0.15 else 0))
  legend <- legend_position(ctx, "none")
  val_w <- max_text_w(ctx, axis_breaks(ctx, ax, minor_ok = FALSE)$labels, f$tick)
  right_w <- if (floating) f$tick * 3.2 + f$axis_title * 1.7 else 0
  P <- panel_size(ctx, left_w = val_w, bottom_h = f$tick * 1.15 * (if (floating) 3 else 2), right = right_w,
                  legend = legend, legend_labels = groups)
  vlen <- if (floating) P$h else max((P$h - f$tick * 1.15 * 3 - 14) * 0.62, 20)
  unit_pt <- P$w / diff(xlim)
  angle <- tick_angle(opt_chr(o, "x_tick_angle", "auto"))
  soft <- mix_col(ctx$th$text, ctx$th$panel_bg, 0.55)

  # ---- raw data
  layers <- list()
  add <- function(...) layers <<- c(layers, list(...))
  spec <- marker_spec(ctx)
  d <- main[on_scale(ax, main$value), , drop = FALSE]
  off <- 0
  if (paired && !is.null(d$subject)) {
    ld <- d[!is.na(d$subject), , drop = FALSE]
    ld <- ld[order(ld$subject, ld$gi), , drop = FALSE]
    if (nrow(ld)) add(geom_line(aes(x = .data$gi, y = .data$value, group = .data$subject), data = ld, colour = ctx$muted,
                                linewidth = lw(opt_num(o, "line_width", 0.9)), alpha = opt_num(o, "line_alpha", 0.5)))
  } else if (nrow(d)) {
    off <- spread_points(ax$tr(d$value), d$gi, opt_chr(o, "point_layout", "swarm"), min(opt_num(o, "jitter", 0.18), 0.48),
                         spec$d / unit_pt, spec$d / vlen * diff(ax$tlim))
  }
  if (nrow(d)) add(marker_layer(spec, data.frame(x = d$gi + off, y = d$value, key = spec$key(d$g)),
                                show.legend = legend != "none"))
  if (has_rows(E)) layers <- c(layers, excluded_layers(ctx, data.frame(x = E$gi, y = E$value)))
  if (opt_flag(o, "show_summary", TRUE)) {
    span <- diff(finite_range(main$value))
    gap <- 0.012 * (if (is.finite(span) && span > 0) span else 1)
    s <- summ[is.finite(summ$center) & !is.na(summ$gi), , drop = FALSE]
    if (nrow(s)) {
      sx <- s$gi + (if (paired) ifelse(s$gi == 1, -0.22, 0.22) else 0.3)
      seg <- rbind(data.frame(x = sx, y = s$lo, yend = s$center - gap), data.frame(x = sx, y = s$center + gap, yend = s$hi))
      seg <- seg[is.finite(seg$y) & is.finite(seg$yend) & seg$yend > seg$y, , drop = FALSE]
      if (nrow(seg)) add(geom_segment(aes(x = .data$x, xend = .data$x, y = .data$y, yend = .data$yend), data = seg,
                                      colour = ctx$ink, linewidth = lw(ew), lineend = "butt"))
    }
  }

  # ---- effects: bootstrap distribution, confidence interval, estimate
  effect_layers <- function(xpos, trf) {
    out <- list()
    if (has_dist) {
      dd <- dist[order(dist$gi, dist$y), , drop = FALSE]
      poly <- do.call(rbind, lapply(split(dd, dd$g), function(q) {
        if (!nrow(q)) return(NULL)
        x0 <- xpos(q$gi[1])
        data.frame(x = c(x0, x0 + q$d * width, x0), y = trf(c(q$y[1], q$y, q$y[nrow(q)])), key = q$g[1])
      }))
      if (has_rows(poly)) out <- c(out, list(geom_polygon(
        aes(x = .data$x, y = .data$y, group = .data$key, fill = .data$key), data = poly, alpha = alpha, colour = NA,
        show.legend = FALSE)))
    }
    if (has_eff) {
      ci <- eff[is.finite(eff$lo) & is.finite(eff$hi), , drop = FALSE]
      if (nrow(ci)) out <- c(out, list(geom_segment(
        aes(x = .data$x, xend = .data$x, y = .data$y, yend = .data$yend),
        data = data.frame(x = xpos(ci$gi), y = trf(ci$lo), yend = trf(ci$hi)), colour = ctx$ink,
        linewidth = lw(max(ew * 1.25, 1.5)), lineend = "butt")))
      pt <- eff[is.finite(eff$effect), , drop = FALSE]
      if (nrow(pt)) out <- c(out, list(geom_point(
        aes(x = .data$x, y = .data$y), data = data.frame(x = xpos(pt$gi), y = trf(pt$effect)), shape = 21,
        fill = ctx$ink, colour = ctx$th$panel_bg, stroke = 0.6 / 1.417, size = pt_size(msize, 21, 0.6 / 1.417))))
    }
    out
  }
  cols <- colour_scales(ctx, groups, extra = dark_extra(ctx, groups), legend = legend)
  no_vgrid <- theme(panel.grid.major.x = element_blank())

  if (floating) {
    reach <- 3 + width + 0.1
    add(annotate("segment", x = 1, xend = reach, y = ref, yend = ref, colour = soft, linewidth = lw(0.8)))
    if (has_eff && is.finite(eff$effect[1])) {
      add(annotate("segment", x = 2, xend = reach, y = tr(eff$effect[1]), yend = tr(eff$effect[1]), colour = soft,
                   linewidth = lw(0.8)))
    }
    e_lim <- sort((ax$lim - ref) / scale)
    br <- scales::extended_breaks(n = 5)(e_lim)
    br <- br[br >= e_lim[1] & br <= e_lim[2]]
    ys <- axis_scale(ctx, axis_on_page(ax, P$h, FALSE),
                     sec.axis = sec_axis(~ (. - ref) / scale, name = ename, breaks = br, labels = fmt_num(br)))
    return(ggplot() + ref_lines(ctx, NULL, ax) + layers + effect_layers(function(gi) rep(3, length(gi)), tr) +
             scale_x_continuous(breaks = 1:3, labels = top_labels, expand = c(0, 0)) + ys + cols +
             coord_cartesian(xlim = xlim, ylim = ax$lim, expand = FALSE) +
             gg_labs(ctx) + gg_theme(ctx, legend = legend, x_angle = angle) + no_vgrid +
             theme(axis.title.y.right = element_text(angle = 90, margin = margin(l = f$axis_title * 0.5)),
                   axis.text.y.right = element_text(margin = margin(l = max(2, f$tick * 0.25)), hjust = 0)))
  }

  ax_e <- axis_spec(ctx, "effect", finite_range(eff_vals, 0), mult = c(0.08, 0.08))    # effect_min / effect_max
  ax_e$which <- "y"
  pad <- max(5, f$base * 0.55)
  clear <- theme(plot.background = element_blank())
  top <- ggplot() + ref_lines(ctx, NULL, ax) + layers +
    scale_x_continuous(breaks = seq_len(k), labels = top_labels, expand = c(0, 0)) +
    axis_scale(ctx, axis_on_page(ax, vlen, FALSE)) + cols +
    coord_cartesian(xlim = xlim, ylim = ax$lim, expand = FALSE) +
    labs(x = NULL, y = nz_label(ctx$labels$y)) + gg_theme(ctx, legend = legend, x_angle = angle) + no_vgrid + clear +
    theme(plot.margin = margin(pad, pad + 3, 2, pad))
  bot_labels <- c("", sprintf("%s\nminus\n%s", groups[-1], control))
  bottom <- ggplot() + geom_hline(yintercept = 0, colour = soft, linewidth = lw(0.8)) + effect_layers(identity, identity) +
    scale_x_continuous(breaks = seq_len(k), labels = bot_labels, expand = c(0, 0)) +
    axis_scale(ctx, axis_on_page(ax_e, vlen * 0.6, FALSE)) +
    colour_scales(ctx, groups, extra = dark_extra(ctx, groups), legend = "none") +
    coord_cartesian(xlim = xlim, ylim = ax_e$lim, expand = FALSE) +
    labs(x = nz_label(ctx$labels$x), y = ename) + gg_theme(ctx, legend = "none", x_angle = angle) + no_vgrid + clear +
    theme(plot.margin = margin(2, pad + 3, pad, pad))
  combine_plots(ctx, list(top, bottom), ncol = 1, heights = c(0.62, 0.38))
}
register("estimation_plot", render_estimation)

# =================================================================== venn
render_venn <- function(ctx) {
  o <- ctx$o; comp <- ctx$computed; f <- ctx$f
  circles <- ctx$frames$circles; regions <- ctx$frames$regions; nm <- ctx$frames$names
  if (!has_rows(circles)) aui_stop("There are no sets to draw yet.")
  circles$key <- as.character(circles$set)
  sets <- if (is.factor(circles$set)) levels(circles$set) else unique(circles$key)
  xlim <- num_vec(comp$xlim); ylim <- num_vec(comp$ylim)
  if (length(xlim) != 2 || any(!is.finite(xlim))) xlim <- range(circles$x)
  if (length(ylim) != 2 || any(!is.finite(ylim))) ylim <- range(circles$y)
  alpha <- opt_num(o, "fill_alpha", 0.4)
  outline <- opt_chr(o, "outline", "match"); ow <- opt_num(o, "outline_width", 1.5)
  fs <- opt_num(o, "label_size", f$base)
  layers <- list(geom_polygon(aes(x = .data$x, y = .data$y, group = .data$key, fill = .data$key), data = circles,
                              alpha = alpha, colour = NA, show.legend = FALSE))
  if (outline != "none" && ow > 0) {
    m <- aes(x = .data$x, y = .data$y, group = .data$key)
    layers <- c(layers, list(if (outline == "match") {
      m$colour <- quote(.data$key)
      geom_path(m, data = circles, linewidth = lw(ow), lineend = "round", show.legend = FALSE)
    } else geom_path(m, data = circles, linewidth = lw(ow), lineend = "round", colour = ctx$ink, show.legend = FALSE)))
  }
  if (has_rows(regions)) {
    rt <- regions[!is.na(regions$text) & nzchar(as.character(regions$text)), , drop = FALSE]
    if (nrow(rt)) layers <- c(layers, list(geom_text(aes(x = .data$x, y = .data$y, label = .data$text), data = rt,
                                                     size = ts(fs), colour = ctx$th$text, family = f$family, lineheight = 0.95)))
  }
  if (has_rows(nm)) {
    nm <- nm[!is.na(nm$text) & nzchar(as.character(nm$text)), , drop = FALSE]
    if (nrow(nm)) {
      cols <- group_cols(ctx, as.character(nm$set))
      if (!ctx$dark) cols <- darken(cols, 0.25)
      layers <- c(layers, list(geom_text(aes(x = .data$x, y = .data$y, label = .data$text), data = nm, colour = unname(cols),
                                         vjust = ifelse(as.character(nm$va) == "top", 1, 0), fontface = "bold",
                                         size = ts(fs), family = f$family, lineheight = 0.95)))
    }
  }
  ggplot() + layers + colour_scales(ctx, sets, legend = "none") +
    scale_x_continuous(expand = c(0, 0)) + scale_y_continuous(expand = c(0, 0)) +
    coord_fixed(xlim = xlim, ylim = ylim, expand = FALSE, clip = "off") +
    gg_labs(ctx, x = "", y = "") + gg_theme(ctx, legend = "none", void = TRUE)
}
register("venn", render_venn)

# ================================================================== upset
render_upset <- function(ctx) {
  o <- ctx$o; comp <- ctx$computed; f <- ctx$f
  sets_df <- ctx$frames$sets; inter <- ctx$frames$intersections; mat <- ctx$frames$matrix
  if (!has_rows(inter) || !has_rows(sets_df)) aui_stop("There are no intersections to draw yet.")
  names <- as.character(sets_df$set); n <- length(names)
  ids <- as.character(inter$id); k <- length(ids)
  col_i <- unname(group_cols(ctx, "Intersection size")); col_s <- unname(group_cols(ctx, "Set size"))
  show_sets <- opt_flag(comp, "show_set_sizes", TRUE)
  bw <- min(max(opt_num(o, "bar_width", 0.6), 0.02), 1)
  inter$x <- seq_len(k)
  inter$text <- ifelse(is.na(inter$text), "", as.character(inter$text))
  has_text <- any(nzchar(inter$text))
  ax <- axis_spec(ctx, "y", c(0, max(inter$count, 1)), zero = TRUE, flush = TRUE, mult = c(0, if (has_text) 0.12 else 0.05))
  xlim <- c(0.4, k + 0.6)
  row_pt <- max(min(f$tick * 1.75, ctx$H * 72 * 0.5 / max(n, 1)), 9)
  pad <- max(5, f$base * 0.55)
  base <- gg_theme(ctx, legend = "none") + theme(
    plot.background = element_blank(), panel.background = element_blank(), panel.border = element_blank(),
    panel.grid.major.x = element_blank(), panel.grid.major.y = element_blank())
  panel_w <- (ctx$W * 72 - 2 * pad - f$tick * 4) * (if (show_sets) 0.76 else 1)
  fs <- f$tick * 0.85
  if (has_text) {                                     # shrink the counts to the bar spacing; hide them when unreadable
    fs <- fs * min(1, 0.95 * panel_w / max(k, 1) / max(max_text_w(ctx, inter$text, fs), 0.01))
    if (fs < 4.5) has_text <- FALSE
  }
  bars <- ggplot(inter) +
    geom_rect(aes(xmin = .data$x - bw / 2, xmax = .data$x + bw / 2, ymin = 0, ymax = .data$count), fill = col_i) +
    (if (has_text) geom_text(aes(x = .data$x, y = .data$count, label = .data$text), vjust = -0.45, size = ts(fs),
                             colour = ctx$th$text, family = f$family)) +
    scale_x_continuous(breaks = NULL, expand = c(0, 0)) + axis_scale(ctx, ax) +
    coord_cartesian(xlim = xlim, ylim = ax$lim, expand = FALSE, clip = "off") +
    labs(x = NULL, y = nz_label(ctx$labels$y)) + base +
    theme(axis.line.x = element_blank(), axis.ticks.x = element_blank(), plot.margin = margin(pad, pad + 3, 3, 2),
          # the panels are aligned with the matrix below, whose row labels are wider than these tick labels:
          # pull the axis title back to its own axis
          axis.title.y = element_text(angle = 90, margin = margin(r = f$axis_title * 0.5 - max(
            0, max_text_w(ctx, names, f$tick) - max_text_w(ctx, axis_breaks(ctx, ax, minor_ok = FALSE)$labels, f$tick)))))

  mat$x <- match(as.character(mat$id), ids)
  mat$y <- n + 1 - match(as.character(mat$set), names)
  on <- mat[is.finite(mat$member) & mat$member > 0, , drop = FALSE]
  off <- mat[!(is.finite(mat$member) & mat$member > 0), , drop = FALSE]
  d_pt <- min(opt_num(o, "point_size", 8), row_pt * 0.8, panel_w / max(k, 1) * 0.8)
  bands <- data.frame(y = seq(n, 1, by = -2))
  seg <- if (nrow(on)) do.call(rbind, lapply(split(on, on$x), function(q) {
    if (nrow(q) > 1) data.frame(x = q$x[1], y = min(q$y), yend = max(q$y))
  }))
  mp <- ggplot() +
    geom_rect(aes(xmin = -Inf, xmax = Inf, ymin = .data$y - 0.5, ymax = .data$y + 0.5), data = bands,
              fill = mix_col(ctx$th$text, ctx$th$panel_bg, 0.94)) +
    (if (nrow(off)) geom_point(aes(x = .data$x, y = .data$y), data = off, shape = 16, size = pt_size(d_pt, 16),
                               colour = mix_col(ctx$th$text, ctx$th$panel_bg, 0.82))) +
    (if (has_rows(seg)) geom_segment(aes(x = .data$x, xend = .data$x, y = .data$y, yend = .data$yend), data = seg,
                                     colour = col_i, linewidth = lw(opt_num(o, "line_width", 1.6)))) +
    (if (nrow(on)) geom_point(aes(x = .data$x, y = .data$y), data = on, shape = 16, size = pt_size(d_pt, 16),
                              colour = col_i)) +
    scale_x_continuous(breaks = NULL, expand = c(0, 0)) +
    scale_y_continuous(breaks = seq_len(n), labels = rev(names), expand = c(0, 0)) +
    coord_cartesian(xlim = xlim, ylim = c(0.5, n + 0.5), expand = FALSE) +
    labs(x = NULL, y = NULL) + base +
    theme(axis.line = element_blank(), axis.ticks = element_blank(), plot.margin = margin(0, pad + 3, pad, 2))
  heights <- grid::unit(c(1, n * row_pt), c("null", "pt"))
  if (!show_sets) return(combine_plots(ctx, list(bars, mp), ncol = 1, heights = heights))

  sets_df$y <- n + 1 - seq_len(n)
  top <- max(sets_df$size, 1)
  br <- scales::extended_breaks(n = 3)(c(0, top))
  br <- br[br >= 0 & br <= top * 1.06]
  h <- min(bw, 0.7)
  sp <- ggplot(sets_df) +
    geom_rect(aes(xmin = -.data$size, xmax = 0, ymin = .data$y - h / 2, ymax = .data$y + h / 2), fill = col_s) +
    scale_x_continuous(breaks = -br, labels = fmt_num(br), expand = c(0, 0)) +
    scale_y_continuous(breaks = NULL, expand = c(0, 0)) +
    coord_cartesian(xlim = c(-top * 1.06, 0), ylim = c(0.5, n + 0.5), expand = FALSE) +
    labs(x = nz_label(ctx$labels$x), y = NULL) + base +
    theme(axis.line.y = element_blank(), axis.ticks.y = element_blank(), plot.margin = margin(0, 2, pad, pad))
  combine_plots(ctx, list(patchwork::plot_spacer(), bars, sp, mp), ncol = 2, widths = c(0.24, 0.76), heights = heights)
}
register("upset", render_upset)

# ============================================================= dot matrix
render_dot_matrix <- function(ctx) {
  o <- ctx$o; comp <- ctx$computed; f <- ctx$f
  d <- ctx$frames$main; key <- ctx$frames$size_key
  if (!has_rows(d)) aui_stop("There are no values to plot yet.")
  xs <- chr_vec(comp$x_levels); ys <- chr_vec(comp$y_levels)
  if (!length(xs)) xs <- unique(as.character(d$x))
  if (!length(ys)) ys <- unique(as.character(d$y))
  nx <- length(xs); ny <- length(ys)
  d$px <- match(as.character(d$x), xs)
  d$py <- ny + 1 - match(as.character(d$y), ys)                 # first level at the top
  d <- d[is.finite(d$d) & d$d > 0 & !is.na(d$px) & !is.na(d$py), , drop = FALSE]
  # split into panels: the categories, the colour scale and the dot sizes are shared
  levels <- chr_vec(comp$facets)
  if (length(levels) && !is.null(d$facet)) {
    ctx$computed$facet_axes <- "shared"
    ctx$facet <- facet_layout(ctx, levels, free_x_ok = FALSE)
    d$facet <- factor(as.character(d$facet), levels = levels)
  }
  has_color <- opt_flag(comp, "has_color"); has_size <- opt_flag(comp, "has_size")
  vmin <- opt_num(comp, "vmin", 0); vmax <- opt_num(comp, "vmax", 1)
  if (!is.finite(vmin) || !is.finite(vmax) || vmax <= vmin) { vmin <- 0; vmax <- 1 }
  stops <- chr_vec(o[["_colormap"]])
  if (length(stops) < 2) stops <- c("#440154", "#21908C", "#FDE725")
  neutral <- mix_col(ctx$th$text, ctx$th$panel_bg, 0.3)
  outline <- opt_flag(o, "dot_outline")
  stroke <- if (outline) 0.6 / 1.417 else 0
  show_bar <- has_color && opt_flag(o, "show_colorbar", TRUE)
  if (has_rows(key)) key <- key[is.finite(key$d) & !duplicated(round(key$d, 4)), , drop = FALSE]
  show_key <- has_size && opt_flag(o, "show_size_legend", TRUE) && has_rows(key)
  legend <- if (show_bar || show_key) "right" else "none"
  ctitle <- opt_chr(comp, "color_label", ""); stitle <- opt_chr(comp, "size_label", "")

  # ---- sizes (pt)
  row_w <- max_text_w(ctx, ys, f$tick); col_w <- max_text_w(ctx, xs, f$tick)
  side <- 0
  if (show_bar) side <- max(side, f$legend * 1.1 + max_text_w(ctx, c(fmt_num(c(vmin, vmax)), ctitle), f$legend) * 0.8 + f$legend * 2)
  if (show_key) side <- max(side, min(max(key$d), 0.12 * ctx$W * 72) +
                              max_text_w(ctx, c(as.character(key$label), stitle), f$legend) + f$legend * 2)
  P0 <- panel_size(ctx, left_w = row_w, bottom_h = f$tick * 1.1, right = side)
  cw <- P0$w / (nx + 0.2)
  choice <- opt_chr(o, "x_tick_angle", "auto")
  angle <- if (choice == "auto") {
    if (col_w <= cw * 0.92) NULL else if (f$tick * 1.5 > cw) tick_angle(90) else tick_angle(45)
  } else tick_angle(choice)
  a <- if (is.null(angle)) 0 else angle$angle
  bottom_h <- if (a == 0) f$tick * 1.15 else col_w * sin(a * pi / 180) + f$tick * cos(a * pi / 180)
  P <- panel_size(ctx, left_w = row_w, bottom_h = bottom_h, right = side)
  cw <- P$w / (nx + 0.2); ch <- P$h / (ny + 0.2)
  shrink <- min(1, 0.96 * min(cw, ch) / max(d$d, 1e-9))
  d$size <- pt_size(d$d * shrink, 21, stroke)

  m <- aes(x = .data$px, y = .data$py, size = .data$size)
  args <- list(data = d, shape = 21, stroke = stroke, colour = if (outline) ctx$ink else "transparent")
  if (has_color) m$fill <- quote(.data$color) else args$fill <- neutral
  args$mapping <- m
  scales <- list(scale_size_identity(
    guide = if (show_key) guide_legend(order = 2, title = if (nzchar(stitle)) stitle else NULL,
                                       override.aes = list(fill = neutral, colour = if (outline) ctx$ink else "transparent")) else "none",
    breaks = if (show_key) pt_size(key$d * shrink, 21, stroke) else NULL,
    labels = if (show_key) as.character(key$label) else NULL))
  if (has_color) {
    scales <- c(scales, list(scale_fill_gradientn(
      colours = stops, limits = c(vmin, vmax), oob = scales::squish, na.value = mix_col(ctx$th$text, ctx$th$panel_bg, 0.7),
      labels = fmt_num,
      guide = if (!show_bar) "none" else guide_colourbar(
        order = 1, title = if (nzchar(ctitle)) ctitle else NULL, title.position = "top",
        barwidth = grid::unit(f$legend * 1.1, "pt"), barheight = grid::unit(min(max(P$h * 0.35, 30), 150), "pt"),
        frame.colour = NA, ticks.colour = ctx$th$panel_bg, ticks.linewidth = lw(0.6)))))
  }
  thin <- function(labels, cell_pt) {
    every <- max(1, ceiling(f$tick * 1.05 / max(cell_pt, 0.01)))
    i <- seq_along(labels)
    if (every > 1) labels[(i - 1) %% every != 0] <- ""
    labels
  }
  ggplot() + ref_lines(ctx) + do.call(geom_point, args) + scales +
    scale_x_continuous(breaks = seq_len(nx), labels = thin(xs, cw), expand = c(0, 0)) +
    scale_y_continuous(breaks = seq_len(ny), labels = rev(thin(ys, ch)), expand = c(0, 0)) +
    coord_cartesian(xlim = c(0.4, nx + 0.6), ylim = c(0.4, ny + 0.6), expand = FALSE, clip = "off") +
    (if (!is.null(ctx$facet)) facet_layers(ctx)) +
    gg_labs(ctx) + gg_theme(ctx, legend = legend, x_angle = angle) +
    theme(legend.title = element_text(colour = ctx$th$text, size = f$legend, face = "bold",
                                      margin = margin(b = f$legend * 0.4)),
          legend.spacing.y = grid::unit(f$legend * 0.9, "pt"))
}
register("dot_matrix", render_dot_matrix)
