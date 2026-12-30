/**
 * Where the clickable parts of a drawn graph are. Every engine gets its own scanner that reads the drawing
 * that is on the screen; all of them produce the same list of targets, which the edit layer hit-tests.
 * Coordinates are pixels of the graph at its natural size (inches × 96), whatever the zoom.
 *
 *  - matplotlib draws text as shapes but groups them by role and keeps each string in a comment
 *  - ggplot2 (cairo) draws one <g> of glyphs per string: a string is recognised by its length and the
 *    repetition of its glyphs
 *  - Plotly keeps its text as text and names its groups by role
 */
import type { GraphMeta, GraphSeries } from '../types'

export type Role = 'title' | 'subtitle' | 'caption' | 'x_label' | 'y_label' | 'y2_label' | 'legend_title'
  | 'x_axis' | 'y_axis' | 'y2_axis' | 'series' | 'legend' | 'bracket' | 'plot'

export interface Box { x: number; y: number; w: number; h: number }

export type Shape =
  | { kind: 'box'; box: Box }
  | { kind: 'line'; box: Box; points: [number, number][][] }
  | { kind: 'area'; box: Box; outline: Outline }

/** The outline of a mark: the element on screen, and for a <use> the path it repeats. */
export interface Outline { el: SVGGraphicsElement; path: SVGGeometryElement; dx: number; dy: number }

export interface Target {
  role: Role
  box: Box
  /** data set name (role 'series') */
  series?: string
  /** true for the data set's entry in the legend */
  inLegend?: boolean
  /** the text as far as it is known */
  text?: string
  /** marks of a data set, for exact hit testing */
  shapes?: Shape[]
}

export interface Scene { width: number; height: number; panel: Box | null; targets: Target[] }

export interface SceneInput {
  /** the element that fills the graph paper (measurements are relative to it) */
  paper: HTMLElement
  width: number
  height: number
  meta?: GraphMeta
  options: Record<string, any>
}

export const TEXT_ROLES: Role[] = ['title', 'subtitle', 'caption', 'x_label', 'y_label', 'y2_label']

// ------------------------------------------------------------------------ geometry
export const union = (a: Box, b: Box): Box => {
  const x = Math.min(a.x, b.x), y = Math.min(a.y, b.y)
  return { x, y, w: Math.max(a.x + a.w, b.x + b.w) - x, h: Math.max(a.y + a.h, b.y + b.h) - y }
}
const unionAll = (boxes: Box[]) => boxes.slice(1).reduce(union, boxes[0])
export const inflate = (b: Box, d: number): Box => ({ x: b.x - d, y: b.y - d, w: b.w + 2 * d, h: b.h + 2 * d })
export const contains = (b: Box, x: number, y: number) => x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + b.h
const cx = (b: Box) => b.x + b.w / 2
const cy = (b: Box) => b.y + b.h / 2

/** Converts client coordinates into natural graph pixels. */
export function toNatural(paper: HTMLElement, width: number) {
  const r = paper.getBoundingClientRect()
  const s = r.width / width || 1
  return { rect: r, scale: s, point: (x: number, y: number) => ({ x: (x - r.left) / s, y: (y - r.top) / s }) }
}

function measure(input: SceneInput) {
  const t = toNatural(input.paper, input.width)
  return (el: Element): Box => {
    const r = el.getBoundingClientRect()
    const p = t.point(r.left, r.top)
    return { x: p.x, y: p.y, w: r.width / t.scale, h: r.height / t.scale }
  }
}

// ------------------------------------------------------------------------ colours
type RGB = [number, number, number]

function rgbOf(value: string | null | undefined): RGB | null {
  if (!value || value === 'none' || value === 'transparent') return null
  const hex = /^#([0-9a-f]{6})$/i.exec(value)
  if (hex) return [0, 2, 4].map((i) => parseInt(hex[1].slice(i, i + 2), 16)) as RGB
  const nums = value.match(/[\d.]+%?/g)
  if (!nums || nums.length < 3 || !value.startsWith('rgb')) return null
  if (nums.length > 3 && Number(nums[3]) === 0) return null
  return nums.slice(0, 3).map((n) => (n.endsWith('%') ? parseFloat(n) * 2.55 : parseFloat(n))) as RGB
}

const near = (a: RGB, b: RGB, tol = 4) => a.every((v, i) => Math.abs(v - b[i]) <= tol)
const colourless = (c: RGB) => Math.max(...c) - Math.min(...c) < 14

/** The data set a colour belongs to: its own colour, or a darker shade of it (outlines, medians). */
function seriesOfColour(colour: RGB | null, series: { name: string; rgb: RGB }[]): string | null {
  if (!colour) return null
  const exact = series.find((s) => near(colour, s.rgb))
  if (exact) return exact.name
  if (colourless(colour)) return null
  for (const s of series) {
    if (colourless(s.rgb)) continue
    const k = colour.reduce((n, v, i) => n + v * s.rgb[i], 0) / s.rgb.reduce((n, v) => n + v * v, 0)
    if (k > 0.35 && k < 0.85 && near(colour, s.rgb.map((v) => v * k) as RGB, 6)) return s.name
  }
  return null
}

function paint(el: Element): { fill: RGB | null; stroke: RGB | null } {
  const style = getComputedStyle(el)
  let fill = rgbOf(style.fill)
  const ref = /url\(["']?#([^"')]+)/.exec(style.fill)
  if (ref) {
    // hatched marks: the colour is the background of the pattern
    const root = el.getRootNode() as ShadowRoot | Document
    const back = root.getElementById?.(ref[1])?.querySelector('rect, path')
    fill = back ? rgbOf(getComputedStyle(back).fill) : null
  }
  if (style.fillOpacity === '0') fill = null
  const stroke = style.strokeOpacity === '0' || style.strokeWidth === '0px' ? null : rgbOf(style.stroke)
  return { fill, stroke }
}

// ------------------------------------------------------------------------ marks
function outlineOf(el: Element): Outline | null {
  if (el.localName !== 'use') {
    const path = el as SVGGeometryElement
    return typeof path.getTotalLength === 'function' ? { el: path, path, dx: 0, dy: 0 } : null
  }
  const id = (el.getAttribute('xlink:href') ?? el.getAttribute('href') ?? '').slice(1)
  const path = (el.getRootNode() as ShadowRoot | Document).getElementById?.(id) as SVGGeometryElement | null
  if (!path || typeof path.getTotalLength !== 'function') return null
  return { el: el as SVGGraphicsElement, path, dx: Number(el.getAttribute('x') ?? 0), dy: Number(el.getAttribute('y') ?? 0) }
}

/** Outline coordinates -> client coordinates, as the drawing is on screen now. */
const matrixOf = (o: Outline) => o.el.getScreenCTM()?.translate(o.dx, o.dy) ?? null

/** Points along an outline, in natural pixels, split where the path jumps. */
function samplePath(input: SceneInput, outline: Outline, box: Box): [number, number][][] {
  const el = outline.path
  const m = matrixOf(outline)
  if (!m) return []
  const t = toNatural(input.paper, input.width)
  let length = 0
  try { length = el.getTotalLength() } catch { return [] }
  const perUnit = Math.hypot(m.a, m.b) / t.scale
  const n = Math.min(600, Math.max(2, Math.ceil((length * perUnit) / 3)))
  const jump = Math.max(12, (length * perUnit) / n * 2.5, Math.min(box.w, box.h) / 2)
  const out: [number, number][][] = [[]]
  let last: [number, number] | null = null
  for (let i = 0; i <= n; i++) {
    const q = el.getPointAtLength((length * i) / n).matrixTransform(m)
    const p = t.point(q.x, q.y)
    const cur: [number, number] = [p.x, p.y]
    if (last && Math.hypot(cur[0] - last[0], cur[1] - last[1]) > jump) out.push([])
    out[out.length - 1].push(cur)
    last = cur
  }
  return out
}

function shapeOf(input: SceneInput, el: Element, box: Box, filled: boolean): Shape {
  // small marks (symbols) count as their box; anything larger by its real outline
  const outline = box.w <= 14 && box.h <= 14 ? null : outlineOf(el)
  if (!outline) return { kind: 'box', box }
  if (filled) return { kind: 'area', box, outline }
  return { kind: 'line', box, points: samplePath(input, outline, box) }
}

let canvas: CanvasRenderingContext2D | null = null

function inside(outline: Outline, client: { x: number; y: number }): boolean {
  const m = matrixOf(outline)
  if (!m) return false
  const p = new DOMPoint(client.x, client.y).matrixTransform(m.inverse())
  const d = outline.path.getAttribute('d')
  // a path kept in <defs> has no geometry of its own to ask
  if (d) return (canvas ??= document.createElement('canvas').getContext('2d'))!.isPointInPath(new Path2D(d), p.x, p.y)
  return outline.path.isPointInFill(p)
}

// ------------------------------------------------------------------------ text
interface Run {
  box: Box
  /** the string, when the drawing keeps it */
  text?: string
  /** glyph ids (ggplot2), one per character */
  glyphs?: string[]
  rotated: boolean
  /** matplotlib: inside the x axis, y axis or legend group */
  group?: 'xaxis' | 'yaxis' | 'legend'
  used?: boolean
}

const squash = (s: string) => s.replace(/\s+/g, ' ').trim()

/** Is this run the whole of `text`? */
function isText(run: Run, text: string): boolean {
  if (run.text !== undefined) return squash(run.text) === squash(text)
  const chars = [...text]
  if (!run.glyphs || run.glyphs.length !== chars.length) return false
  // the same glyph must stand for the same character throughout, and the other way round
  const byGlyph = new Map<string, string>(), byChar = new Map<string, string>()
  return run.glyphs.every((g, i) => {
    const c = chars[i]
    if ((byGlyph.get(g) ?? c) !== c || (byChar.get(`${g.split('-').slice(0, 2).join('-')}:${c}`) ?? g) !== g) return false
    byGlyph.set(g, c); byChar.set(`${g.split('-').slice(0, 2).join('-')}:${c}`, g)
    return true
  })
}

/** The runs that together spell `text` (titles may wrap over several lines). */
function findText(runs: Run[], text: string, where: (r: Run) => boolean): Run[] {
  const free = runs.filter((r) => !r.used && where(r))
  const whole = free.find((r) => isText(r, text))
  if (whole) return [whole]
  const flat = squash(text)
  if (free.some((r) => r.text !== undefined)) return free.filter((r) => r.text && squash(r.text).length > 2 && flat.includes(squash(r.text)))
  // ggplot2: consecutive lines whose lengths add up to the text
  for (let i = 0; i < free.length; i++) {
    let n = free[i].glyphs?.length ?? 0
    for (let j = i + 1; j < free.length && n < flat.length; j++) {
      n += (free[j].glyphs?.length ?? 0) + 1
      if (n === flat.length) return free.slice(i, j + 1)
    }
  }
  return []
}

// ------------------------------------------------------------------------ static SVG (matplotlib, ggplot2)
interface Drawing {
  runs: Run[]
  marks: { el: Element; box: Box; fill: RGB | null; stroke: RGB | null }[]
  panels: Box[]
}

const MATH = /^\$\\mathdefault\{(.*)\}\$$/

function isRectangle(d: string): boolean {
  if (/[CQSAT]/i.test(d)) return false
  const n = (d.match(/-?[\d.]+/g) ?? []).map(Number)
  return n.length === 8 && new Set([n[0], n[2], n[4], n[6]]).size === 2 && new Set([n[1], n[3], n[5], n[7]]).size === 2
}

function readDrawing(input: SceneInput, svg: SVGSVGElement): Drawing {
  const box = measure(input)
  const runs: Run[] = []
  const textGroups = new Set<Element>()
  const matplotlib = !!svg.querySelector('g[id^="figure_"]')

  for (const g of Array.from(svg.querySelectorAll('g'))) {
    if (g.closest('defs')) continue
    if (matplotlib) {
      if (!/^text_\d+$/.test(g.id)) continue
      const comments: string[] = []
      const walk = document.createTreeWalker(g, NodeFilter.SHOW_COMMENT)
      while (walk.nextNode()) comments.push((walk.currentNode.nodeValue ?? '').trim().replace(MATH, '$1'))
      const axis = g.closest('g[id^="matplotlib.axis_"]')
      const legend = g.closest('g[id^="legend_"]')
      textGroups.add(g)
      runs.push({
        box: box(g), text: comments.join('\n') || g.textContent?.trim() || undefined,
        rotated: /rotate\(-?(?!0\b)/.test(g.querySelector('g[transform]')?.getAttribute('transform') ?? ''),
        group: legend ? 'legend' : axis ? (axis.id.endsWith('_1') ? 'xaxis' : 'yaxis') : undefined,
      })
    } else {
      const kids = Array.from(g.children)
      if (!kids.length || !kids.every((k) => k.localName === 'use' && /#glyph-/.test(k.getAttribute('xlink:href') ?? k.getAttribute('href') ?? ''))) continue
      textGroups.add(g)
      const xs = new Set(kids.map((k) => k.getAttribute('x')))
      runs.push({
        box: box(g), rotated: kids.length > 1 && xs.size === 1,
        glyphs: kids.map((k) => (k.getAttribute('xlink:href') ?? k.getAttribute('href') ?? '').slice(1)),
      })
    }
  }

  const all: Drawing['marks'] = []
  for (const el of Array.from(svg.querySelectorAll('path, rect, circle, ellipse, polygon, polyline, line, use'))) {
    if (el.closest('defs, clipPath, pattern, marker, mask, symbol')) continue
    let p: Element | null = el.parentElement
    let inText = false
    while (p && p !== (svg as Element)) { if (textGroups.has(p)) { inText = true; break } p = p.parentElement }
    if (inText) continue
    const b = box(el)
    if (!b.w && !b.h) continue
    all.push({ el, box: b, ...paint(el) })
  }

  // the plotting area(s): matplotlib's axes background, ggplot2's panel clip
  let panels: Box[] = []
  if (matplotlib) {
    for (const axes of Array.from(svg.querySelectorAll('g[id^="axes_"]'))) {
      const back = axes.querySelector(':scope > g[id^="patch_"] > path')
      if (back && isRectangle(back.getAttribute('d') ?? '')) { const b = box(back); if (b.w > input.width * 0.2 && b.h > input.height * 0.2) panels.push(b) }
    }
  }
  if (!panels.length) {
    const view = svg.viewBox.baseVal
    const k = view && view.width ? input.width / view.width : 1
    const rects: Box[] = []
    for (const clip of Array.from(svg.querySelectorAll('clipPath > *'))) {
      try {
        const b = (clip as SVGGraphicsElement).getBBox()
        const r = { x: b.x * k, y: b.y * k, w: b.width * k, h: b.height * k }
        if (r.w > input.width * 0.2 && r.h > input.height * 0.2 && !(r.w > input.width * 0.99 && r.h > input.height * 0.99)) rects.push(r)
      } catch { /* not measurable */ }
    }
    panels = rects
  }
  return { runs, marks: all, panels }
}

/**
 * A palette repeats its colours when there are more data sets than colours. Engines draw data sets in order,
 * so the marks of one colour are dealt out in order among the data sets that share it. (A wrong guess costs
 * little: the popover has a list to pick the data set from.)
 */
function shareColours(found: { name: string; shape: Shape }[], colours: { name: string; rgb: RGB }[]) {
  const twins = (name: string) => {
    const own = colours.find((c) => c.name === name)!.rgb
    return colours.filter((c) => near(c.rgb, own, 2)).map((c) => c.name)
  }
  const count = new Map<string, number>()
  found.forEach((f) => count.set(f.name, (count.get(f.name) ?? 0) + 1))
  const seen = new Map<string, number>()
  return found.map((f) => {
    const names = twins(f.name)
    if (names.length < 2) return f
    const i = seen.get(f.name) ?? 0
    seen.set(f.name, i + 1)
    return { ...f, name: names[Math.floor((i * names.length) / count.get(f.name)!)] }
  })
}

/** Common to both static engines: give every text and mark its role. */
function sceneFromSvg(input: SceneInput, svg: SVGSVGElement): Scene {
  const { runs, marks, panels } = readDrawing(input, svg)
  const { width: W, height: H, meta, options } = input
  const panel = panels.length ? unionAll(panels) : null
  const P = panel ?? { x: W * 0.15, y: H * 0.1, w: W * 0.75, h: H * 0.75 }
  const targets: Target[] = []
  const flip = !!options.flip
  const series: GraphSeries[] = meta?.series ?? []
  const colours = series.flatMap((s) => { const rgb = rgbOf(s.color); return rgb ? [{ name: s.name, rgb }] : [] })
  const hasRight = series.some((s) => s.axis === 'right')

  const above = (r: Run) => cy(r.box) < P.y + 2
  const below = (r: Run) => cy(r.box) > P.y + P.h - 2
  const left = (r: Run) => cx(r.box) < P.x + 2
  const right = (r: Run) => cx(r.box) > P.x + P.w - 2

  const add = (role: Role, found: Run[], text?: string) => {
    if (!found.length) return false
    found.forEach((r) => { r.used = true })
    targets.push({ role, box: unionAll(found.map((r) => r.box)), text: text ?? found.map((r) => r.text).join(' ') })
    return true
  }

  // ---- legend entries: a text that names a data set, with a swatch of its colour to the left
  const legendBoxes: Box[] = []
  const usedMarks = new Set<Element>()
  for (const s of series) {
    const rgb = rgbOf(s.color)
    const swatches = (r: Run) => marks.filter((m) => {
      const own = seriesOfColour(m.fill, colours) === s.name || seriesOfColour(m.stroke, colours) === s.name || (rgb && ((m.fill && near(m.fill, rgb)) || (m.stroke && near(m.stroke, rgb))))
      return own && m.box.w < 45 && m.box.h < 30 && m.box.x + m.box.w <= r.box.x + 2 && r.box.x - (m.box.x + m.box.w) < 26
        && cy(m.box) > r.box.y - 5 && cy(m.box) < r.box.y + r.box.h + 5
    })
    for (const r of runs) {
      if (r.used || r.rotated || (r.group && r.group !== 'legend') || !isText(r, s.name)) continue
      const own = swatches(r)
      if (!own.length && r.group !== 'legend') continue
      r.used = true
      own.forEach((m) => usedMarks.add(m.el))
      const b = unionAll([r.box, ...own.map((m) => m.box)])
      legendBoxes.push(b)
      targets.push({ role: 'series', series: s.name, inLegend: true, box: b, text: s.name })
      break
    }
  }

  // ---- titles
  const texts = meta?.texts ?? {}
  const wanted = {
    title: texts.title ?? String(options.title ?? '').trim(),
    subtitle: String(options.subtitle ?? '').trim(),
    caption: String(options.caption ?? '').trim(),
    x_label: texts.x_label ?? String(options.x_label ?? '').trim(),
    y_label: texts.y_label ?? String(options.y_label ?? '').trim(),
    y2_label: texts.y2_label ?? String(options.y2_label ?? '').trim(),
  }
  const inAxisGroup = (r: Run) => r.group === 'legend'
  // the bottom of the figure carries the caption under the axis title
  if (wanted.caption) add('caption', findText(runs, wanted.caption, (r) => below(r) && !inAxisGroup(r)), wanted.caption)
  if (wanted.title) add('title', findText(runs, wanted.title, (r) => above(r) && !r.rotated), wanted.title)
  if (wanted.subtitle) add('subtitle', findText(runs, wanted.subtitle, (r) => above(r) && !r.rotated), wanted.subtitle)
  if (hasRight && wanted.y2_label) add('y2_label', findText(runs, wanted.y2_label, (r) => r.rotated && right(r)), wanted.y2_label)
  for (const role of ['x_label', 'y_label'] as const) {
    const text = wanted[role]
    if (!text.trim()) continue
    // with flip the axis titles change sides, so both places are allowed
    add(role, findText(runs, text, (r) => r.group !== 'legend' && (r.rotated ? left(r) : below(r))), text)
  }
  // ---- what the strings did not identify: place decides (needed while the server does not send the texts)
  const free = () => runs.filter((r) => !r.used && r.group !== 'legend')
  const has = (role: Role) => targets.some((t) => t.role === role)
  if (!has('title') && meta?.texts?.title !== '') {
    const top = free().filter((r) => above(r) && !r.rotated && r.box.y < H * 0.12 && Math.abs(cx(r.box) - cx(P)) < P.w * 0.6 && !/^([*]+|ns)$/.test(r.text ?? ''))
    add('title', top.slice(0, 1), wanted.title || top[0]?.text)
  }
  const sideTitle = free().filter((r) => r.rotated && left(r)).sort((a, b) => a.box.x - b.box.x)[0]
  const sideRole: Role = flip ? 'x_label' : 'y_label'
  if (!has(sideRole) && sideTitle) add(sideRole, [sideTitle], wanted[sideRole as 'x_label'] || sideTitle.text)
  const bottomRole: Role = flip ? 'y_label' : 'x_label'
  if (!has(bottomRole) && meta?.texts?.[bottomRole as 'x_label'] === undefined) {
    const low = free().filter((r) => !r.rotated && r.box.y > P.y + P.h + 14 && Math.abs(cx(r.box) - cx(P)) < P.w * 0.2).sort((a, b) => b.box.y - a.box.y)[0]
    if (low) add(bottomRole, [low], wanted[bottomRole as 'x_label'] || low.text)
  }

  // ---- legend title: just above the first entry
  if (legendBoxes.length) {
    const all = unionAll(legendBoxes)
    const head = free().filter((r) => !r.rotated && r.box.y + r.box.h <= all.y + 4 && all.y - (r.box.y + r.box.h) < 22 && r.box.x >= all.x - 8 && r.box.x < all.x + all.w)
      .sort((a, b) => b.box.y - a.box.y)[0]
    if (head) { add('legend_title', [head]); legendBoxes.push(head.box) }
  }
  const legendRuns = runs.filter((r) => r.group === 'legend')
  if (legendRuns.length) legendBoxes.push(...legendRuns.map((r) => r.box))
  legendRuns.forEach((r) => { r.used = true })
  const legend = legendBoxes.length ? inflate(unionAll(legendBoxes), 5) : null

  // ---- axes: the strip that holds the tick labels
  const outsideLegend = (r: Run) => !legend || !contains(legend, cx(r.box), cy(r.box))
  const nearX = (r: Run) => cx(r.box) > P.x - 14 && cx(r.box) < P.x + P.w + 14
  const nearY = (r: Run) => cy(r.box) > P.y - 10 && cy(r.box) < P.y + P.h + 10
  const yTicks = free().filter((r) => outsideLegend(r) && cx(r.box) < P.x && nearY(r))
  const xTicks = free().filter((r) => outsideLegend(r) && r.box.y >= P.y + P.h - 2 && r.box.y < P.y + P.h + 26 && nearX(r))
  const y2Ticks = hasRight ? free().filter((r) => outsideLegend(r) && r.box.x >= P.x + P.w - 2 && r.box.x < P.x + P.w + 30 && nearY(r)) : []
  if (panel) {
    const ax = flip ? 'y_axis' : 'x_axis', ay = flip ? 'x_axis' : 'y_axis'
    const yLeft = Math.min(P.x - 14, ...yTicks.map((r) => r.box.x))
    targets.push({ role: ay, box: { x: yLeft, y: P.y - 4, w: P.x + 5 - yLeft, h: P.h + 8 } })
    const xBottom = Math.max(P.y + P.h + 14, ...xTicks.map((r) => r.box.y + r.box.h))
    targets.push({ role: ax, box: { x: P.x, y: P.y + P.h - 5, w: P.w, h: xBottom - P.y - P.h + 5 } })
    if (hasRight) {
      const far = Math.max(P.x + P.w + 14, ...y2Ticks.map((r) => r.box.x + r.box.w))
      targets.push({ role: 'y2_axis', box: { x: P.x + P.w - 5, y: P.y - 4, w: far - P.x - P.w + 5, h: P.h + 8 } })
    }
  }
  ;[...yTicks, ...xTicks, ...y2Ticks].forEach((r) => { r.used = true })

  // ---- significance labels: short texts inside the plotting area of a graph that runs a test
  if (options.stat_test && options.stat_test !== 'none') {
    for (const r of free()) {
      if (!panel || r.rotated || !contains(inflate(P, 6), cx(r.box), cy(r.box))) continue
      const looks = r.text !== undefined ? /^([*]{1,4}|ns)$|^[pP]\s*[=<>]|^\d*\.\d+$/.test(r.text.trim()) : (r.glyphs?.length ?? 99) <= 12
      if (looks) targets.push({ role: 'bracket', box: inflate(r.box, 4), text: r.text })
    }
  }

  // ---- marks of the data sets
  if (colours.length) {
    const inside = inflate(P, 9)
    const found: { name: string; shape: Shape }[] = []
    const bySeries = new Map<string, Shape[]>()
    for (const m of marks) {
      if (usedMarks.has(m.el) || (legend && contains(legend, cx(m.box), cy(m.box)) && !(panel && contains(panel, cx(m.box), cy(m.box))))) continue
      if (m.box.w > W * 0.99 && m.box.h > H * 0.99) continue
      // axis lines and frames run along the edge of the panel
      const edge = (m.box.w < 1.5 && m.box.h > P.h * 0.9 && (Math.abs(m.box.x - P.x) < 2 || Math.abs(m.box.x - P.x - P.w) < 2))
        || (m.box.h < 1.5 && m.box.w > P.w * 0.9 && (Math.abs(m.box.y - P.y) < 2 || Math.abs(m.box.y - P.y - P.h) < 2))
      if (edge || (Math.abs(m.box.w - P.w) < 2 && Math.abs(m.box.h - P.h) < 2)) continue
      const filled = seriesOfColour(m.fill, colours)
      const name = filled ?? seriesOfColour(m.stroke, colours)
      if (!name) continue
      // black and grey also draw ticks and frames: those count only inside the plotting area
      const rgb = filled ? m.fill! : m.stroke!
      if (colourless(rgb) && !contains(inside, cx(m.box), cy(m.box))) continue
      found.push({ name, shape: shapeOf(input, m.el, m.box, !!m.fill) })
    }
    for (const { name, shape } of shareColours(found, colours)) {
      const list = bySeries.get(name) ?? []
      list.push(shape)
      bySeries.set(name, list)
    }
    for (const [name, shapes] of bySeries) {
      targets.push({ role: 'series', series: name, shapes, box: unionAll(shapes.map((s) => s.box)) })
    }
  }

  if (legend) targets.push({ role: 'legend', box: legend })
  for (const p of panels) targets.push({ role: 'plot', box: p })
  return { width: W, height: H, panel, targets }
}

// ------------------------------------------------------------------------ Plotly
const plain = (s: string) => {
  const d = new DOMParser().parseFromString(s.replace(/<br\s*\/?>/gi, ' '), 'text/html')
  return squash(d.body.textContent ?? '')
}

function sceneFromPlotly(input: SceneInput, gd: any): Scene {
  const box = measure(input)
  const { width: W, height: H, meta, options } = input
  // the plotting area(s) from the axes: the engine places them by domain, not by margins
  const layout = gd._fullLayout ?? {}
  const panels: Box[] = []
  for (const key of Object.keys(layout)) {
    const x = /^xaxis\d*$/.test(key) ? layout[key] : null
    const y = x && layout[`yaxis${(x.anchor ?? 'y').slice(1)}`]
    if (x?._length > 8 && y?._length > 8) panels.push({ x: x._offset, y: y._offset, w: x._length, h: y._length })
  }
  const panel: Box | null = panels.length ? unionAll(panels) : null
  const targets: Target[] = []
  const flip = !!options.flip
  const series: GraphSeries[] = meta?.series ?? []
  const names = new Map(series.map((s) => [squash(s.name), s.name]))
  const colours = series.flatMap((s) => { const rgb = rgbOf(s.color); return rgb ? [{ name: s.name, rgb }] : [] })
  const q = (sel: string) => Array.from(gd.querySelectorAll(sel)) as Element[]
  const textBox = (el: Element) => box(el)
  const push = (role: Role, el: Element, text?: string) => { const b = textBox(el); if (b.w > 0 && b.h > 0) targets.push({ role, box: b, text }) }

  const texts = meta?.texts ?? {}
  const unbold = (el: Element) => squash(el.getAttribute('data-unformatted') ? plain(el.getAttribute('data-unformatted')!) : el.textContent ?? '')
  q('.gtitle').forEach((el) => push('title', el, unbold(el)))
  q('.xtitle').forEach((el) => push(flip ? 'y_label' : 'x_label', el, unbold(el)))
  q('.ytitle').forEach((el) => push(flip ? 'x_label' : 'y_label', el, unbold(el)))
  q('.y2title').forEach((el) => push('y2_label', el, unbold(el)))
  // titles, subtitles, captions and shared axis titles are often placed as annotations
  const want: [Role, string][] = ([['title', texts.title ?? options.title], ['subtitle', options.subtitle], ['caption', options.caption],
    ['x_label', texts.x_label ?? options.x_label], ['y_label', texts.y_label ?? options.y_label], ['y2_label', texts.y2_label ?? options.y2_label]] as [Role, any][])
    .filter(([, t]) => String(t ?? '').trim()).map(([r, t]) => [r, squash(String(t))])
  const brackets = options.stat_test && options.stat_test !== 'none'
  for (const el of q('.annotation')) {
    const text = squash(Array.from(el.querySelectorAll('.annotation-text')).map((e) => unbold(e)).join(' '))
    if (!text) continue
    const hit = want.find(([, t]) => t === text || t.replace(/\s/g, '') === text.replace(/\s/g, ''))
    const textEl = el.querySelector('.annotation-text-g') ?? el
    if (hit && !targets.some((t) => t.role === hit[0])) push(hit[0], textEl, hit[1])
    else if (brackets && /^([*]{1,4}|ns)$|^[pP]\s*[=<>]|^\d*\.\d+$/.test(text)) push('bracket', textEl, text)
  }

  // ---- legend
  const legendEl = gd.querySelector('g.legend') as Element | null
  if (legendEl) {
    for (const row of q('g.legend g.traces')) {
      const data = (row as any).__data__?.[0]
      const trace = data?.trace
      const name = names.get(squash(plain(String(data?.label ?? '')))) ?? names.get(squash(plain(trace?.name ?? ''))) ?? names.get(squash(plain(String(trace?.legendgroup ?? ''))))
      if (name) targets.push({ role: 'series', series: name, inLegend: true, box: box(row), text: name })
    }
    const head = legendEl.querySelector('.legendtitletext')
    if (head) push('legend_title', head, unbold(head))
    targets.push({ role: 'legend', box: box(legendEl) })
  }

  // ---- axes
  if (panel) {
    const P = panel
    const ticks = (sel: string) => q(sel).map(box).filter((b) => b.w > 0)
    const xt = ticks('.xaxislayer-above .xtick text, .xaxislayer-below .xtick text')
    const yt = ticks('.yaxislayer-above .ytick text, .yaxislayer-below .ytick text')
    const y2t = ticks('.yaxislayer-above .y2tick text, .yaxislayer-below .y2tick text')
    const left = Math.min(P.x - 14, ...yt.map((b) => b.x))
    targets.push({ role: flip ? 'x_axis' : 'y_axis', box: { x: left, y: P.y - 4, w: P.x + 5 - left, h: P.h + 8 } })
    const bottom = Math.max(P.y + P.h + 14, ...xt.map((b) => b.y + b.h))
    targets.push({ role: flip ? 'y_axis' : 'x_axis', box: { x: P.x, y: P.y + P.h - 5, w: P.w, h: bottom - P.y - P.h + 5 } })
    if (series.some((s) => s.axis === 'right')) {
      const far = Math.max(P.x + P.w + 14, ...y2t.map((b) => b.x + b.w))
      targets.push({ role: 'y2_axis', box: { x: P.x + P.w - 5, y: P.y - 4, w: far - P.x - P.w + 5, h: P.h + 8 } })
    }
  }

  // ---- marks
  const bySeries = new Map<string, Shape[]>()
  const put = (name: string, shape: Shape) => { const l = bySeries.get(name) ?? []; l.push(shape); bySeries.set(name, l) }
  if (colours.length) {
    for (const group of q('.cartesianlayer .trace, .pielayer .trace, .polarlayer .trace')) {
      const data = (group as any).__data__
      const trace = data?.[0]?.trace ?? data?.trace
      const named = trace ? names.get(squash(plain(String(trace.name ?? '')))) ?? names.get(squash(plain(String(trace.legendgroup ?? '')))) : undefined
      for (const el of Array.from(group.querySelectorAll('path'))) {
        if (el.closest('.errorbars')) continue
        const b = box(el)
        if (!b.w && !b.h) continue
        const style = paint(el)
        if (!style.fill && !style.stroke) continue
        const label = (el.parentElement as any)?.__data__?.label
        const name = (label !== undefined ? names.get(squash(plain(String(label)))) : undefined)
          ?? named ?? seriesOfColour(style.fill, colours) ?? seriesOfColour(style.stroke, colours)
        if (name) put(name, shapeOf(input, el, b, !!style.fill))
      }
    }
  }
  for (const [name, shapes] of bySeries) targets.push({ role: 'series', series: name, shapes, box: unionAll(shapes.map((s) => s.box)) })
  for (const p of panels) targets.push({ role: 'plot', box: p })
  return { width: W, height: H, panel, targets }
}

/** Read the drawing that is on the screen: an inline SVG (in the shadow root of `host`) or a Plotly graph. */
export function readScene(input: SceneInput, drawing: { svg?: SVGSVGElement | null; plotly?: any }): Scene {
  if (drawing.plotly?._fullLayout) return sceneFromPlotly(input, drawing.plotly)
  if (drawing.svg) return sceneFromSvg(input, drawing.svg)
  return { width: input.width, height: input.height, panel: null, targets: [] }
}

// ------------------------------------------------------------------------ hit testing
function segmentDistance(x: number, y: number, a: [number, number], b: [number, number]) {
  const dx = b[0] - a[0], dy = b[1] - a[1]
  const k = dx || dy ? Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy))) : 0
  return Math.hypot(x - a[0] - k * dx, y - a[1] - k * dy)
}

/** How far (natural px) a point is from a mark; Infinity when not near. Lines win over filled areas. */
function distance(shape: Shape, x: number, y: number, client: { x: number; y: number }): number {
  if (!contains(inflate(shape.box, 5), x, y)) return Infinity
  if (shape.kind === 'box') return contains(shape.box, x, y) ? (shape.box.w < 16 && shape.box.h < 16 ? 0 : 3) : 3 + Math.hypot(x - cx(shape.box), y - cy(shape.box)) / 100
  if (shape.kind === 'area') return inside(shape.outline, client) ? 4 : Infinity
  let best = Infinity
  for (const run of shape.points) {
    for (let i = 1; i < run.length; i++) best = Math.min(best, segmentDistance(x, y, run[i - 1], run[i]))
    if (run.length === 1) best = Math.min(best, Math.hypot(x - run[0][0], y - run[0][1]))
  }
  return best <= 5 ? 1 + best / 10 : Infinity
}

const TEXT_HITS: Role[] = ['bracket', 'title', 'subtitle', 'caption', 'x_label', 'y_label', 'y2_label', 'legend_title']

/** What is under a point. `x`, `y` in natural pixels; `client` in window coordinates. */
export function hitTest(scene: Scene, x: number, y: number, client: { x: number; y: number }): Target | null {
  const at = (t: Target, pad = 0) => contains(inflate(t.box, pad), x, y)
  const entry = scene.targets.find((t) => t.inLegend && at(t, 2))
  if (entry) return entry
  for (const role of TEXT_HITS) {
    const t = scene.targets.find((o) => o.role === role && at(o, 3))
    if (t) return t
  }
  let best: Target | null = null, bestD = Infinity
  for (const t of scene.targets) {
    if (t.role !== 'series' || !t.shapes) continue
    for (const s of t.shapes) {
      const d = distance(s, x, y, client)
      if (d <= bestD && d < Infinity) { bestD = d; best = t }
    }
  }
  if (best) return best
  for (const role of ['legend', 'y_axis', 'x_axis', 'y2_axis', 'plot'] as Role[]) {
    const t = scene.targets.find((o) => o.role === role && at(o))
    if (t) return t
  }
  return null
}
