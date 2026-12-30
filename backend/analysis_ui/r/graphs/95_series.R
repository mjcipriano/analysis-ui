# Per-series styles (options$`_series`, resolved in graphs/series.py), hatching,
# rich text in titles (options$`_rich`, see graphs/markup.py) and minor ticks.
#
# Without series styles ctx$series is NULL and none of the styled paths runs.

SERIES_DASH <- c(solid = "solid", dashed = "42", dotted = "13")
SERIES_SHAPES <- c("circle", "square", "triangle", "diamond", "circle_open", "square_open", "triangle_open")

# the style of the series behind a colour key (list() = the graph's options)
sty <- function(ctx, key) ctx$series[[sub(DARK_SUFFIX, "", as.character(key), fixed = TRUE)]] %||% list()
# one value per key: the series' own setting or `default`
sty_each <- function(ctx, keys, name, default) {
  vapply(as.character(keys), function(k) sty(ctx, k)[[name]] %||% default, default, USE.NAMES = FALSE)
}
sty_dash <- function(ctx, keys, field = "line_style", default = "solid") {
  unname(SERIES_DASH[sty_each(ctx, keys, field, default)])
}

# ---- markers ------------------------------------------------------------------
# marker_layer() for a graph with series styles: every aesthetic of every point is
# a constant of its row. The legend comes from series_legend().
styled_marker_layer <- function(spec, df, mapping, ...) {
  if (!nrow(df)) return(list())
  ctx <- spec$ctx; a <- spec$args
  n <- nrow(df)
  shape <- numeric(n); size <- numeric(n); stroke <- numeric(n); colour <- rep(NA_character_, n)
  fill <- rep(NA_character_, n)
  for (k in unique(as.character(df$key))) {
    i <- which(as.character(df$key) == k)
    p <- series_marker(ctx, k, a)
    shape[i] <- p$shape; size[i] <- p$size; stroke[i] <- p$stroke; colour[i] <- p$colour; fill[i] <- p$fill
  }
  geom_point(mapping = aes(x = .data$x, y = .data$y), data = df, shape = shape, size = size, stroke = stroke,
             colour = colour, fill = fill, alpha = spec$alpha, show.legend = FALSE, ...)
}

# the constants of one series' marker; `a` are the arguments marker_spec() was given
series_marker <- function(ctx, key, a) {
  s <- sty(ctx, key)
  size <- a$size
  if (!is.null(s$size)) {                              # `size` given: the small replicates of a means plot
    size <- if (is.null(a$size)) as.numeric(s$size)
            else max(as.numeric(s$size) * a$size / max(opt_num(ctx$o, "point_size", 6), 0.1), 1)
  }
  plain <- ctx; plain$series <- NULL
  sp <- marker_spec(plain, size = size, shape = s$shape %||% a$shape, alpha = a$alpha, mode = a$mode,
                    outlined = a$outlined)
  own <- group_cols(ctx, sub(DARK_SUFFIX, "", key, fixed = TRUE))
  if (endsWith(key, DARK_SUFFIX)) own <- darken(own, 0.35)
  list(shape = sp$shape, size = sp$size, stroke = sp$stroke, d = sp$d,
       colour = unname(sp$colour_const %||% own),
       fill = unname(if (sp$fill_group) own else sp$fill_const %||% NA_character_))
}

# ---- lines ----------------------------------------------------------------------
# one layer per series, each with its own thickness and dashes
series_lines <- function(ctx, .geom, mapping, data, line_pt, ...) {
  lapply(unique(as.character(data$key)), function(k) .geom(
    mapping, data = data[as.character(data$key) == k, , drop = FALSE],
    linewidth = lw(sty(ctx, k)$line_width %||% line_pt), linetype = sty_dash(ctx, k), show.legend = FALSE, ...))
}
line_glyph <- function(ctx, line_pt) {
  function(k) list(line = list(colour = unname(group_cols(ctx, k)), width = sty(ctx, k)$line_width %||% line_pt,
                               dash = sty_dash(ctx, k)))
}

# ---- bars, boxes, violins ------------------------------------------------------
# constants of the body of each key: fill opacity, outline colour, width (pt), dash
body_constants <- function(ctx, keys, outline, width_pt, ink, alpha) {
  keys <- as.character(keys)
  per <- lapply(keys, function(k) {
    s <- sty(ctx, k)
    fill <- unname(group_cols(ctx, k))
    colour <- if (outline == "match") fill else if (outline == "none" || width_pt <= 0) NA_character_ else ink
    width <- if (outline == "none") 0 else width_pt
    if (!is.null(s$edge)) {
      colour <- s$edge
      width <- as.numeric(s$outline_width %||% if (width > 0) width else 1.2)
    }
    list(fill = fill, colour = colour, alpha = if (isTRUE(s$open)) 0 else alpha, width = width,
         dash = unname(SERIES_DASH[s$outline_style %||% "solid"]))
  })
  get <- function(n, type) vapply(per, function(p) p[[n]], type)
  list(fill = get("fill", ""), colour = get("colour", ""), alpha = get("alpha", 0), width = get("width", 0),
       dash = get("dash", ""))
}

styled_geom <- function(.geom, .mapping, .data, .ctx, .outline, .width_pt, .alpha, ...) {
  b <- body_constants(.ctx, .data$key, .outline, .width_pt, .ctx$ink, .alpha)
  .mapping$colour <- NULL; .mapping$fill <- NULL
  args <- list(mapping = .mapping, data = .data, fill = b$fill, colour = b$colour, alpha = b$alpha,
               linewidth = lw(pmax(b$width, 0.01)), linetype = b$dash, ...)
  args$show.legend <- FALSE
  do.call(.geom, args)
}

# hatching over bodies: `d` = polygon vertices x, y, id (one polygon) and key
hatch_layers <- function(ctx, d) {
  if (!has_rows(d)) return(list())
  keys <- unique(as.character(d$key))
  keys <- keys[vapply(keys, function(k) !is.null(sty(ctx, k)$pattern), logical(1))]
  lapply(keys, function(k) {
    s <- sty(ctx, k)
    geom_aui_hatch(aes(x = .data$x, y = .data$y, group = .data$id), data = d[as.character(d$key) == k, , drop = FALSE],
                   pattern = s$pattern, colour = s$hatch)
  })
}
rect_polygons <- function(xmin, xmax, ymin, ymax, key, id = seq_along(xmin)) {
  n <- length(xmin)
  if (!n) return(data.frame(x = numeric(0), y = numeric(0), id = character(0), key = character(0)))
  data.frame(x = as.vector(rbind(xmin, xmax, xmax, xmin)),
             y = as.vector(rbind(rep_len(ymin, n), rep_len(ymin, n), ymax, ymax)),
             id = rep(as.character(id), each = 4), key = rep(as.character(key), each = 4))
}

# ---- hatching grob --------------------------------------------------------------
# Lines (or dots) clipped to a polygon, in points, with a fixed spacing whatever
# the size of the shape: scan the rotated polygon and join the crossings in pairs.
hatch_scan <- function(x, y, angle, gap, dots = FALSE) {
  a <- angle * pi / 180
  u <- x * cos(a) + y * sin(a); v <- -x * sin(a) + y * cos(a)
  u2 <- c(u[-1], u[1]); v2 <- c(v[-1], v[1])
  lo <- ceiling(min(v) / gap); hi <- floor(max(v) / gap)
  if (!is.finite(lo) || !is.finite(hi) || hi < lo || hi - lo > 2000) return(NULL)
  out <- list()
  for (k in lo:hi) {
    at <- k * gap + gap * 0.013                       # never exactly through a horizontal edge
    cross <- which((v <= at) != (v2 <= at))
    if (length(cross) < 2) next
    hit <- sort(u[cross] + (at - v[cross]) / (v2[cross] - v[cross]) * (u2[cross] - u[cross]))
    for (i in seq(1, length(hit) - 1, by = 2)) {
      if (dots) {
        from <- ceiling((hit[i] + gap * 0.2) / gap)
        to <- floor((hit[i + 1] - gap * 0.2) / gap)
        if (to < from) next
        us <- (from:to) * gap
        out[[length(out) + 1]] <- cbind(us * cos(a) - at * sin(a), us * sin(a) + at * cos(a))
      } else {
        us <- hit[c(i, i + 1)]
        out[[length(out) + 1]] <- cbind(us[1] * cos(a) - at * sin(a), us[1] * sin(a) + at * cos(a),
                                        us[2] * cos(a) - at * sin(a), us[2] * sin(a) + at * cos(a))
      }
    }
  }
  if (length(out)) do.call(rbind, out) else NULL
}

hatch_grob <- function(polys, pattern, colour) {
  grid::gTree(polys = polys, pattern = pattern, colour = colour, cl = "auihatch")
}
register_hatch <- function(x) {
  pt <- function(u) grid::unit(u, "bigpts")
  gap <- 4.2
  parts <- list()
  for (p in x$polys) {
    px <- grid::convertX(grid::unit(p$x, "npc"), "bigpts", valueOnly = TRUE)
    py <- grid::convertY(grid::unit(p$y, "npc"), "bigpts", valueOnly = TRUE)
    ok <- is.finite(px) & is.finite(py)
    if (sum(ok) < 3) next
    px <- px[ok]; py <- py[ok]
    if (x$pattern == "dots") {
      s <- hatch_scan(px, py, 0, gap, dots = TRUE)
      if (!is.null(s)) parts <- c(parts, list(grid::circleGrob(x = pt(s[, 1]), y = pt(s[, 2]), r = pt(0.7),
                                                               gp = grid::gpar(fill = x$colour, col = NA))))
    } else {
      angles <- switch(x$pattern, diagonal = 45, back_diagonal = -45, cross = c(45, -45), horizontal = 0,
                       vertical = 90, 45)
      for (a in angles) {
        s <- hatch_scan(px, py, a, gap)
        if (!is.null(s)) parts <- c(parts, list(grid::segmentsGrob(pt(s[, 1]), pt(s[, 2]), pt(s[, 3]), pt(s[, 4]),
                                                                   gp = grid::gpar(col = x$colour, lwd = 0.85,
                                                                                   lineend = "butt"))))
      }
    }
  }
  grid::setChildren(x, if (length(parts)) do.call(grid::gList, parts) else grid::gList())
}
registerS3method("makeContent", "auihatch", register_hatch, envir = asNamespace("grid"))

GeomAuiHatch <- ggproto("GeomAuiHatch", Geom,
  required_aes = c("x", "y"),
  default_aes = aes(colour = "black"),
  draw_key = draw_key_blank,
  draw_panel = function(self, data, panel_params, coord, pattern = "diagonal") {
    coords <- coord$transform(data, panel_params)
    polys <- lapply(split(coords, coords$group), function(d) list(x = d$x, y = d$y))
    hatch_grob(unname(polys), pattern, coords$colour[1])
  })
geom_aui_hatch <- function(mapping, data, pattern, colour) {
  layer(geom = GeomAuiHatch, mapping = mapping, data = data, stat = "identity", position = "identity",
        show.legend = FALSE, inherit.aes = FALSE, params = list(pattern = pattern, colour = colour))
}

# ---- legend ---------------------------------------------------------------------
# With series styles the data layers stay out of the legend and one invisible layer
# draws each key itself. `glyph(key)` returns any of
#   rect  = list(fill, alpha, colour, width, dash, pattern, hatch)
#   line  = list(colour, width, dash)
#   point = list(shape, size, stroke, colour, fill)
series_legend <- function(layers, keys, glyph) {
  layers <- flatten_layers(layers)
  for (l in layers) l$show.legend <- FALSE
  glyphs <- lapply(keys, glyph)
  draw <- function(data, params, size) {
    g <- glyphs[[max(1, min(length(glyphs), round(as.numeric(data$shape[1]))))]]
    parts <- list()
    r <- g$rect
    if (!is.null(r)) {
      parts <- c(parts, list(grid::rectGrob(width = 0.92, height = 0.92, gp = grid::gpar(
        fill = scales::alpha(r$fill, r$alpha), col = if (r$width > 0) r$colour else NA,
        lwd = min(r$width, 2) * 96 / 72, lty = r$dash))))
      if (!is.null(r$pattern)) parts <- c(parts, list(hatch_grob(
        list(list(x = c(0.04, 0.96, 0.96, 0.04), y = c(0.04, 0.04, 0.96, 0.96))), r$pattern, r$hatch)))
    }
    l <- g$line
    if (!is.null(l)) parts <- c(parts, list(grid::segmentsGrob(0.04, 0.5, 0.96, 0.5, gp = grid::gpar(
      col = l$colour, lwd = l$width * 96 / 72, lty = l$dash, lineend = "butt"))))
    p <- g$point
    if (!is.null(p)) parts <- c(parts, list(draw_key_point(
      data.frame(shape = p$shape, size = p$size, stroke = p$stroke, colour = p$colour, fill = p$fill, alpha = 1),
      params, size)))
    do.call(grid::grobTree, parts)
  }
  d <- data.frame(x = NA_real_, y = NA_real_, key = as.character(keys))
  c(layers, list(geom_point(aes(x = .data$x, y = .data$y, colour = .data$key, fill = .data$key), data = d,
                            na.rm = TRUE, show.legend = TRUE, inherit.aes = FALSE, key_glyph = draw)))
}

# ---- rich text ------------------------------------------------------------------
# runs (text, script, italic) -> a plotmath call
rich_call <- function(runs, bold = FALSE) {
  face <- function(s, italic) {
    if (italic && bold) call("bolditalic", s) else if (italic) call("italic", s) else if (bold) call("bold", s) else s
  }
  lines <- list(list())
  for (r in runs) {
    text <- as.character(r[[1]]); script <- as.integer(r[[2]]); italic <- isTRUE(as.logical(r[[3]]))
    bits <- text
    if (script == 0) {                                 # a sentinel keeps a trailing line break
      bits <- strsplit(paste0(text, "|"), "\n", fixed = TRUE)[[1]]
      bits[length(bits)] <- substr(bits[length(bits)], 1, nchar(bits[length(bits)]) - 1)
    }
    for (i in seq_along(bits)) {
      if (i > 1) lines <- c(lines, list(list()))
      s <- bits[i]
      if (!nzchar(s)) next
      n <- length(lines); parts <- lines[[n]]; k <- length(parts)
      if (script == 0) parts <- c(parts, list(face(s, italic)))
      else {
        s <- gsub("-", "\u2212", s, fixed = TRUE)
        base <- if (k) parts[[k]] else ""
        both <- call(if (script > 0) "^" else "[", base, face(s, italic))
        if (k) parts[[k]] <- both else parts <- list(both)
      }
      lines[[n]] <- parts
    }
  }
  one <- function(parts) {
    if (!length(parts)) "" else if (length(parts) == 1) parts[[1]] else as.call(c(as.name("paste"), parts))
  }
  out <- one(lines[[length(lines)]])
  for (i in rev(seq_len(length(lines) - 1))) out <- call("atop", one(lines[[i]]), out)
  out
}
rich_one <- function(ctx, s, bold = FALSE) {
  runs <- if (is.character(s) && length(s) == 1 && !is.na(s)) ctx$rich[[s]]
  if (is.null(runs)) s else as.expression(rich_call(runs, bold))
}
# tick labels: an expression vector when any of them has markup
rich_ticks <- function(ctx, labels) {
  if (!any(labels %in% names(ctx$rich))) return(labels)
  do.call(expression, lapply(labels, function(s) if (is.null(ctx$rich[[s]])) s else rich_call(ctx$rich[[s]])))
}
# replace the titles of a finished plot (and of every plot of a patchwork)
richify <- function(ctx, plot) {
  if (!length(ctx$rich) || !inherits(plot, "ggplot")) return(plot)
  th <- ctx$th
  for (n in names(plot$labels)) {
    bold <- if (n == "title") th$title_bold else if (n %in% c("x", "y")) th$axis_title_bold
            else !n %in% c("subtitle", "caption")        # the rest are legend titles
    plot$labels[[n]] <- rich_one(ctx, plot$labels[[n]], bold)
  }
  for (sc in plot$scales$scales) {
    is_position <- any(c("x", "y") %in% sc$aesthetics)
    if (is.character(sc$name)) sc$name <- rich_one(ctx, sc$name, if (is_position) th$axis_title_bold else TRUE)
    sec <- sc$secondary.axis
    if (inherits(sec, "AxisSecondary") && is.character(sec$name)) sec$name <- rich_one(ctx, sec$name, th$axis_title_bold)
  }
  if (inherits(plot, "patchwork")) plot$patches$plots <- lapply(plot$patches$plots, function(p) richify(ctx, p))
  plot
}

# ---- minor ticks ------------------------------------------------------------------
# minor positions (transformed units) of one panel axis, from its major breaks
minor_positions <- function(view, range) {
  major <- tryCatch(view$get_breaks(), error = function(e) NULL)
  major <- major[is.finite(major)]
  if (length(major) < 2) return(numeric(0))
  trans <- view$scale$trans
  inverse <- if (is.null(trans)) identity else trans$inverse
  forward <- if (is.null(trans)) identity else trans$transform
  data <- sort(inverse(major))
  step <- stats::median(diff(data))
  if (!is.finite(step) || step <= 0) return(numeric(0))
  mantissa <- 10^(log10(step) %% 1)
  parts <- if (any(abs(mantissa - c(1, 2.5, 5, 10)) < 1e-6)) 5 else 4
  small <- step / parts
  first <- data[1] - parts * small
  all <- seq(first, data[length(data)] + parts * small, by = small)
  all <- all[vapply(all, function(v) min(abs(v - data)) > small * 0.5, logical(1))]
  pos <- suppressWarnings(forward(all))
  pos[is.finite(pos) & pos >= range[1] & pos <= range[2]]
}

# ticks on the left / bottom axis of every panel that has one, for the axes that
# are numeric and linear (log axes have their own minor ticks)
minor_ticks <- function(ctx, plot, gt = NULL) {
  want <- chr_vec(ctx$o[["_minor"]])
  if (ctx$flip) want <- chartr("xy", "yx", want)
  th <- ctx$th
  if (!length(want) || th$tick_dir == "none" || th$frame == "none" || th$axis_width <= 0) return(gt %||% plot)
  if (!inherits(plot, "ggplot")) return(gt %||% plot)
  stacked <- inherits(plot, "patchwork")
  main <- if (stacked && length(plot$patches$plots)) plot$patches$plots[[1]] else plot
  build <- ggplot_build(main)
  if (is.null(gt)) gt <- if (stacked) patchwork::patchworkGrob(plot) else ggplotGrob(plot)
  cells <- gt$layout[grepl("^panel($|-[0-9])", gt$layout$name), , drop = FALSE]
  if (stacked) cells <- cells[cells$t == min(cells$t), , drop = FALSE]
  if (!nrow(cells)) return(gt)
  L <- build$layout$layout
  len <- max(2.5, ctx$f$tick * 0.32) * 0.55 * (if (th$tick_dir == "in") 1 else -1)
  gp <- grid::gpar(col = th$axis, lwd = th$axis_width * 96 / 72 * 0.75, lineend = "butt")
  cols <- sort(unique(cells$l)); rows <- sort(unique(cells$t))
  for (i in seq_len(nrow(cells))) {
    cell <- cells[i, ]
    row <- match(cell$t, rows); col <- match(cell$l, cols)
    k <- if (nrow(L) == 1) 1 else which(L$ROW == row & L$COL == col)
    if (!length(k)) next
    pp <- build$layout$panel_params[[L$PANEL[k[1]]]]
    grobs <- list()
    for (which in want) {
      edge <- if (which == "y") col == 1 else row == length(rows)   # the panels that carry tick labels
      if (!edge) next
      range <- pp[[paste0(which, ".range")]] %||% pp[[which]]$continuous_range
      pos <- minor_positions(pp[[which]], range)
      if (!length(pos)) next
      f <- (pos - range[1]) / diff(range)
      u <- grid::unit; zero <- u(rep(0, length(f)), "npc"); tip <- u(rep(len, length(f)), "pt")
      grobs <- c(grobs, list(if (which == "y")
        grid::segmentsGrob(x0 = zero, x1 = zero + tip, y0 = u(f, "npc"), y1 = u(f, "npc"), gp = gp)
      else grid::segmentsGrob(x0 = u(f, "npc"), x1 = u(f, "npc"), y0 = zero, y1 = zero + tip, gp = gp)))
    }
    if (length(grobs)) gt <- gtable::gtable_add_grob(gt, grid::gTree(children = do.call(grid::gList, grobs)),
                                                     t = cell$t, l = cell$l, b = cell$b, r = cell$r, clip = "off",
                                                     z = Inf, name = paste0("aui-minor-", i))
  }
  gt
}
