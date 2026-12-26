/** Free elements of a figure (text, icons, shapes, small images above the panels): geometry, the icon
 *  library, fonts, editing actions with their own undo history, and the clipboard. The geometry mirrors
 *  backend/analysis_ui/elements.py, which draws the same elements in every export. */
import { useSyncExternalStore } from 'react'
import { uid } from './format'
import { useStore } from './store'
import type { BoxElement, FigElement, IconCategory, IconDef, IconElement, LineElement, TextElement } from './types'

export type Pt = { x: number; y: number }
export interface Box { x: number; y: number; w: number; h: number }
export interface Bounds { x0: number; y0: number; x1: number; y1: number }

export const SYMBOLS = ['α', 'β', 'γ', 'δ', 'ε', 'θ', 'κ', 'λ', 'µ', 'π', 'σ', 'τ', 'φ', 'ω', 'Δ', 'Σ', 'Ω', '°', '±', '×', '÷', '·', '≤', '≥', '≈', '≠', '→', '←', '↔', '↑', '↓', '′', '″', '∞', 'Å', '‰']
export const LINE_SHAPES = ['line', 'arrow', 'curve']
export const isLine = (e: FigElement): e is LineElement => e.kind === 'shape' && LINE_SHAPES.includes(e.shape)
export const isBox = (e: FigElement): e is BoxElement => e.kind === 'shape' && !LINE_SHAPES.includes(e.shape)
const r5 = (v: number) => Math.round(v * 100000) / 100000

// ------------------------------------------------------------------ icon library
export interface IconLibrary { categories: IconCategory[]; byId: Map<string, IconDef & { category: string; w: number; h: number }> }
let library: IconLibrary | null = null
let libraryLoading = false
const libListeners = new Set<() => void>()
function loadLibrary() {
  if (library || libraryLoading) return
  libraryLoading = true
  fetch('/api/icons').then((r) => r.json()).then((d) => {
    const byId = new Map()
    for (const c of d.categories as IconCategory[]) for (const i of c.icons) { const [, , w, h] = i.viewBox.split(' ').map(Number); byId.set(i.id, { ...i, category: c.name, w, h }) }
    library = { categories: d.categories, byId }
  }).catch(() => { library = { categories: [], byId: new Map() } }).finally(() => { libraryLoading = false; libListeners.forEach((f) => f()) })
}
/** The icon library (null until it has loaded). */
export function useIconLibrary(): IconLibrary | null {
  loadLibrary()
  return useSyncExternalStore((f) => { libListeners.add(f); return () => libListeners.delete(f) }, () => library)
}
/** The shapes of an icon with its colours filled in. The markup comes from the server, which validates every icon
 *  (shape elements and a fixed set of attributes only) and re-writes it, so it is safe to insert. */
export function iconMarkup(icon: IconDef, colors?: Record<string, string>): string {
  return icon.svg.replace(/\{\{([a-z0-9_]+)\}\}/g, (_m, slot) => { const c = colors?.[slot]; return c && /^#[0-9A-Fa-f]{6}$/.test(c) ? c : icon.colors[slot] ?? '#888888' })
}

const RECENT_KEY = 'aui-recent-icons'
export function recentIcons(): string[] { try { return JSON.parse(localStorage.getItem(RECENT_KEY) ?? '[]') } catch { return [] } }
export function rememberIcon(id: string) { try { localStorage.setItem(RECENT_KEY, JSON.stringify([id, ...recentIcons().filter((x) => x !== id)].slice(0, 24))) } catch { /* private mode */ } }

/** Search by name, keywords and category: every word must be found; small typos and letters in order still match. */
export function searchIcons(lib: IconLibrary, query: string, category: string | null): IconDef[] {
  const pool = lib.categories.filter((c) => !category || c.id === category)
  const words = query.toLowerCase().split(/\s+/).filter(Boolean)
  if (!words.length) return pool.flatMap((c) => c.icons)
  const subseq = (needle: string, hay: string) => { let i = 0; for (const ch of hay) if (ch === needle[i]) i++; return i === needle.length }
  const near = (a: string, b: string) => {            // at most one typo: a wrong, missing, extra or swapped letter
    if (Math.abs(a.length - b.length) > 1) return false
    let i = 0, j = 0, edits = 0
    while (i < a.length && j < b.length) {
      if (a[i] === b[j]) { i++; j++; continue }
      if (++edits > 1) return false
      if (a.length === b.length && a[i + 1] === b[j] && a[i] === b[j + 1]) { i += 2; j += 2 }       // two letters swapped
      else if (a.length > b.length) i++; else if (a.length < b.length) j++; else { i++; j++ }
    }
    return edits + (a.length - i) + (b.length - j) <= 1
  }
  const scored: { icon: IconDef; score: number }[] = []
  for (const c of pool) for (const icon of c.icons) {
    const name = icon.name.toLowerCase(), keys = `${icon.keywords} ${icon.id.replace(/_/g, ' ')} ${c.name}`.toLowerCase()
    const nameTokens = name.split(/[^a-z0-9µα-ω]+/).filter(Boolean)
    const tokens = `${name} ${keys}`.split(/[^a-z0-9µα-ω]+/).filter(Boolean)
    let score = 0
    for (const w of words) {
      const s = name.startsWith(w) ? 100 : tokens.some((t) => t.startsWith(w)) && name.includes(w) ? 80 : name.includes(w) ? 70 : tokens.some((t) => t.startsWith(w)) ? 50 : keys.includes(w) ? 40
        : w.length >= 4 && nameTokens.some((t) => near(w, t.slice(0, Math.max(w.length, Math.min(t.length, w.length + 1))))) ? 30
          : w.length >= 4 && tokens.some((t) => near(w, t.slice(0, Math.max(w.length, Math.min(t.length, w.length + 1))))) ? 20 : w.length >= 3 && tokens.some((t) => t[0] === w[0] && subseq(w, t)) ? 10 : 0
      if (!s) { score = 0; break }
      score += s
    }
    if (score) scored.push({ icon, score })
  }
  return scored.sort((a, b) => b.score - a.score).map((s) => s.icon)
}

// ------------------------------------------------------------------------- fonts
export interface FontChoice { id: string; label: string }
let fontList: FontChoice[] | null = null
let fontVersion = 0
const fontListeners = new Set<() => void>()
const fontState = new Map<string, 'loading' | 'ready'>()
const bumpFonts = () => { fontVersion++; fontListeners.forEach((f) => f()) }
/** Font families for text elements (the ones installed on the server, as for graphs); a number that changes
 *  whenever a font file has loaded, so that text is measured again. */
export function useFonts(): { fonts: FontChoice[]; version: number } {
  if (!fontList) { fontList = []; fetch('/api/fonts').then((r) => r.json()).then((d) => { fontList = d.fonts ?? []; bumpFonts() }).catch(() => { /* keep the empty list */ }) }
  const version = useSyncExternalStore((f) => { fontListeners.add(f); return () => fontListeners.delete(f) }, () => fontVersion)
  return { fonts: fontList ?? [], version }
}
/** Load the server's own font files for a family, so that the preview looks like the exports. */
export function ensureFont(family: string) {
  if (!family || fontState.has(family) || typeof FontFace === 'undefined') return
  fontState.set(family, 'loading')
  const faces = [[false, false], [true, false], [false, true], [true, true]].map(([bold, italic]) =>
    new FontFace(family, `url(/api/fonts/file?family=${encodeURIComponent(family)}&bold=${bold}&italic=${italic})`, { weight: bold ? '700' : '400', style: italic ? 'italic' : 'normal' }).load()
      .then((f) => { (document as any).fonts.add(f) }).catch(() => { /* the browser's own font is used */ }))
  Promise.all(faces).then(() => { fontState.set(family, 'ready'); bumpFonts() })
}
export const genericFamily = (font: string) => (/mono|courier/i.test(font) ? 'monospace' : /serif/i.test(font) && !/sans/i.test(font) ? 'serif' : 'sans-serif')

let canvas: CanvasRenderingContext2D | null | undefined
function measure(text: string, font: string, size: number, bold: boolean, italic: boolean): number {
  if (canvas === undefined) canvas = typeof document === 'undefined' ? null : document.createElement('canvas').getContext('2d')
  if (!canvas) return text.length * size * 0.55
  canvas.font = `${italic ? 'italic ' : ''}${bold ? '700' : '400'} 200px "${font}", ${genericFamily(font)}`
  return canvas.measureText(text).width * size / 200
}

// ---------------------------------------------------------------------- geometry
export interface Run { text: string; script: number; size: number; dx: number; dy: number; w: number }
export interface TextLayout { lines: { runs: Run[]; w: number; x: number; baseline: number }[]; box: Box; pivot: Pt; x: number }
const MARK = /([\^_])\{([^{}]*)\}/g
export function parseMarkup(line: string): [string, number][] {
  const out: [string, number][] = []
  let pos = 0
  for (const m of line.matchAll(MARK)) {
    if (m.index! > pos) out.push([line.slice(pos, m.index), 0])
    if (m[2]) out.push([m[2], m[1] === '^' ? 1 : -1])
    pos = m.index! + m[0].length
  }
  if (pos < line.length) out.push([line.slice(pos), 0])
  return out
}
/** Where every run of a text element goes, in points on the page (`U` = points per unit = the page width). */
export function textLayout(e: TextElement, U: number): TextLayout {
  const size = e.size, lead = size * (e.line_spacing || 1.2)
  const pad = e.background || e.border ? e.padding ?? 3 : 0
  const x = e.x * U, y = e.y * U
  let widest = 0
  const lines = (e.text || ' ').split('\n').map((raw, i) => {
    let cursor = 0
    const runs = parseMarkup(raw).map(([text, script]) => {
      const sz = size * (script ? 0.65 : 1), w = measure(text, e.font, sz, e.bold, e.italic)
      const run = { text, script, size: sz, dx: cursor, w, dy: script > 0 ? -0.36 * size : script < 0 ? 0.14 * size : 0 }
      cursor += w
      return run
    })
    widest = Math.max(widest, cursor)
    return { runs, w: cursor, x: 0, baseline: y + i * lead + (lead - size) / 2 + 0.8 * size }
  })
  const off = (w: number) => (e.align === 'center' ? w / 2 : e.align === 'right' ? w : 0)
  for (const ln of lines) ln.x = x - off(ln.w)
  const height = lines.length * lead
  return { lines, x, box: { x: x - off(widest) - pad, y: y - pad, w: widest + 2 * pad, h: height + 2 * pad }, pivot: { x, y: y + height / 2 } }
}

export type LineEndPart = { kind: 'polygon' | 'polyline'; points: Pt[] } | { kind: 'circle'; cx: number; cy: number; r: number }
/** The parts of a line, arrow or curve in points: the stroke (shortened under filled heads) and its ends. */
export function lineGeometry(e: LineElement, U: number) {
  const p0 = { x: e.x * U, y: e.y * U }, p1 = { x: e.x2 * U, y: e.y2 * U }
  const dx = p1.x - p0.x, dy = p1.y - p0.y, length = Math.hypot(dx, dy)
  const mid = { x: (p0.x + p1.x) / 2, y: (p0.y + p1.y) / 2 }
  const n = length > 1e-6 ? { x: -dy / length, y: dx / length } : { x: 0, y: -1 }
  const bend = e.bend || 0
  const ctrl = Math.abs(bend) > 1e-6 && length > 1e-6 ? { x: mid.x + n.x * 2 * bend * length, y: mid.y + n.y * 2 * bend * length } : null
  const hs = e.head_size && e.head_size > 0 ? e.head_size : 3 * e.width + 4
  const unit = (a: Pt, b: Pt) => { const d = Math.hypot(b.x - a.x, b.y - a.y); return d > 1e-9 ? { x: (b.x - a.x) / d, y: (b.y - a.y) / d } : { x: 1, y: 0 } }
  const ends: LineEndPart[] = [], trims: number[] = []
  for (const [style, tip, other] of [[e.head, p1, ctrl ?? p0], [e.tail, p0, ctrl ?? p1]] as const) {
    const u = unit(other, tip)
    let trim = 0
    const b = { x: tip.x - u.x * hs, y: tip.y - u.y * hs }
    if (style === 'triangle') { ends.push({ kind: 'polygon', points: [tip, { x: b.x - u.y * hs * 0.4, y: b.y + u.x * hs * 0.4 }, { x: b.x + u.y * hs * 0.4, y: b.y - u.x * hs * 0.4 }] }); trim = hs * 0.9 }
    else if (style === 'open') ends.push({ kind: 'polyline', points: [{ x: b.x - u.y * hs * 0.45, y: b.y + u.x * hs * 0.45 }, tip, { x: b.x + u.y * hs * 0.45, y: b.y - u.x * hs * 0.45 }] })
    else if (style === 'tbar') ends.push({ kind: 'polyline', points: [{ x: tip.x - u.y * hs * 0.6, y: tip.y + u.x * hs * 0.6 }, { x: tip.x + u.y * hs * 0.6, y: tip.y - u.x * hs * 0.6 }] })
    else if (style === 'circle') { const r = hs * 0.38; ends.push({ kind: 'circle', cx: tip.x - u.x * r, cy: tip.y - u.y * r, r }); trim = r }
    trims.push(trim)
  }
  const reach = ctrl ? (length + Math.hypot(ctrl.x - p0.x, ctrl.y - p0.y) + Math.hypot(p1.x - ctrl.x, p1.y - ctrl.y)) / 2 : length
  const t1 = reach > 1e-6 ? 1 - Math.min(trims[0] / reach, 0.45) : 1, t0 = reach > 1e-6 ? Math.min(trims[1] / reach, 0.45) : 0
  /** the middle of the drawn line (where the bend handle sits) */
  const apex = { x: mid.x + n.x * bend * length, y: mid.y + n.y * bend * length }
  let d: string, full: string
  if (!ctrl) {
    d = `M${p0.x + dx * t0} ${p0.y + dy * t0}L${p0.x + dx * t1} ${p0.y + dy * t1}`
    full = `M${p0.x} ${p0.y}L${p1.x} ${p1.y}`
  } else {
    const at = (t: number) => ({ x: (1 - t) ** 2 * p0.x + 2 * t * (1 - t) * ctrl.x + t * t * p1.x, y: (1 - t) ** 2 * p0.y + 2 * t * (1 - t) * ctrl.y + t * t * p1.y })
    const k = (a: number, c: number, b: number) => a * (1 - t0) * (1 - t1) + c * (t0 * (1 - t1) + t1 * (1 - t0)) + b * t0 * t1
    const a = at(t0), b = at(t1)
    d = `M${a.x} ${a.y}Q${k(p0.x, ctrl.x, p1.x)} ${k(p0.y, ctrl.y, p1.y)} ${b.x} ${b.y}`
    full = `M${p0.x} ${p0.y}Q${ctrl.x} ${ctrl.y} ${p1.x} ${p1.y}`
  }
  return { p0, p1, ctrl, apex, n, length, d, full, ends, hs }
}

export function dashArray(dash: string, width: number): string | undefined {
  return dash === 'dashed' ? `${4 * width} ${3 * width}` : dash === 'dotted' ? `${width} ${2 * width}` : undefined
}

/** Path of a bracket or brace in its own box (0, 0, w, h), opening to the right. */
export function boxPath(shape: string, w: number, h: number): string {
  if (shape === 'bracket') return `M${w} 0H0V${h}H${w}`
  const m = w / 2, q = Math.min(w / 2, h / 4)
  return `M${w} 0Q${m} 0 ${m} ${q}L${m} ${h / 2 - q}Q${m} ${h / 2} 0 ${h / 2}Q${m} ${h / 2} ${m} ${h / 2 + q}L${m} ${h - q}Q${m} ${h} ${w} ${h}`
}

/** The unrotated box of an element in points (a line: the box around its end points). */
export function elementBox(e: FigElement, U: number, lib: IconLibrary | null): Box {
  if (e.kind === 'text') return textLayout(e, U).box
  if (e.kind === 'icon') { const d = lib?.byId.get(e.icon); return { x: e.x * U, y: e.y * U, w: e.w * U, h: e.w * U * (d ? d.h / d.w : 1) } }
  if (e.kind === 'image') return { x: e.x * U, y: e.y * U, w: e.w * U, h: e.w * U * (e.py / e.px) }
  if (isLine(e)) { const g = lineGeometry(e, U); const xs = [g.p0.x, g.p1.x, g.apex.x], ys = [g.p0.y, g.p1.y, g.apex.y]; return { x: Math.min(...xs), y: Math.min(...ys), w: Math.max(...xs) - Math.min(...xs), h: Math.max(...ys) - Math.min(...ys) } }
  return { x: e.x * U, y: e.y * U, w: e.w * U, h: e.h * U }
}
/** The point an element turns about. */
export function elementPivot(e: FigElement, U: number, lib: IconLibrary | null): Pt {
  if (e.kind === 'text') return textLayout(e, U).pivot
  const b = elementBox(e, U, lib)
  return { x: b.x + b.w / 2, y: b.y + b.h / 2 }
}
export const rotation = (e: FigElement) => (isLine(e) ? 0 : e.rotation ?? 0)
export function rotatePoint(p: Pt, c: Pt, deg: number): Pt {
  const t = deg * Math.PI / 180, dx = p.x - c.x, dy = p.y - c.y
  return { x: c.x + dx * Math.cos(t) - dy * Math.sin(t), y: c.y + dx * Math.sin(t) + dy * Math.cos(t) }
}
/** The upright box that holds an element as drawn (turned), in points. */
export function elementBounds(e: FigElement, U: number, lib: IconLibrary | null): Bounds {
  const b = elementBox(e, U, lib), rot = rotation(e)
  if (!rot) return { x0: b.x, y0: b.y, x1: b.x + b.w, y1: b.y + b.h }
  const c = elementPivot(e, U, lib)
  const pts = [{ x: b.x, y: b.y }, { x: b.x + b.w, y: b.y }, { x: b.x + b.w, y: b.y + b.h }, { x: b.x, y: b.y + b.h }].map((p) => rotatePoint(p, c, rot))
  return { x0: Math.min(...pts.map((p) => p.x)), y0: Math.min(...pts.map((p) => p.y)), x1: Math.max(...pts.map((p) => p.x)), y1: Math.max(...pts.map((p) => p.y)) }
}
export function unionBounds(list: Bounds[]): Bounds {
  return { x0: Math.min(...list.map((b) => b.x0)), y0: Math.min(...list.map((b) => b.y0)), x1: Math.max(...list.map((b) => b.x1)), y1: Math.max(...list.map((b) => b.y1)) }
}
/** Move an element by (dx, dy) in units of the page width. */
export function moved<T extends FigElement>(e: T, dx: number, dy: number): T {
  const out: any = { ...e, x: r5(e.x + dx), y: r5(e.y + dy) }
  if (isLine(e)) { out.x2 = r5(e.x2 + dx); out.y2 = r5(e.y2 + dy) }
  return out
}

/** Snap a moving box to lines: returns the correction and the lines that were hit. */
export function snapMove(b: Bounds, xs: number[], ys: number[], tol: number): { dx: number; dy: number; gx: number[]; gy: number[] } {
  const best = (own: number[], lines: number[]) => {
    let d = 0, dist = tol + 1e-9, hit: number[] = []
    for (const o of own) for (const l of lines) {
      const delta = l - o
      if (Math.abs(delta) < dist - 1e-6) { dist = Math.abs(delta); d = delta; hit = [l] } else if (Math.abs(delta - d) < 1e-6 && Math.abs(delta) <= tol && !hit.includes(l)) hit.push(l)
    }
    return { d, hit }
  }
  const x = best([b.x0, (b.x0 + b.x1) / 2, b.x1], xs), y = best([b.y0, (b.y0 + b.y1) / 2, b.y1], ys)
  return { dx: x.d, dy: y.d, gx: x.hit, gy: y.hit }
}

// --------------------------------------------------------------- new elements
export interface ElementStyle { font: string; size: number; color: string; stroke: string; width: number; fill: string }
export const DEFAULT_STYLE: ElementStyle = { font: '', size: 9, color: '#111111', stroke: '#111111', width: 1.25, fill: '' }
export type ElementTool = null | 'text' | 'line' | 'arrow' | 'inhibit' | 'curve' | 'rect' | 'roundrect' | 'ellipse' | 'bracket' | 'brace'
export const TOOL_LIST: [Exclude<ElementTool, null>, string, string][] = [
  ['text', 'Text', 'Click where the text goes (or double-click empty space any time)'],
  ['arrow', 'Arrow', 'Drag from the tail to the tip'], ['inhibit', 'Inhibit ⊣', 'Drag towards the target: the line ends in a T-bar'],
  ['curve', 'Curved', 'Drag from the tail to the tip, then drag the middle handle to bend it'], ['line', 'Line', 'Drag from one end to the other'],
  ['rect', 'Box', 'Drag from corner to corner'], ['roundrect', 'Rounded', 'Drag from corner to corner'], ['ellipse', 'Ellipse', 'Drag from corner to corner'],
  ['bracket', 'Bracket', 'Drag from corner to corner; flip or turn it afterwards'], ['brace', 'Brace', 'Drag from corner to corner; flip or turn it afterwards'],
]
export function newText(x: number, y: number, st: ElementStyle, text = 'Text'): TextElement {
  return { id: uid('el'), kind: 'text', x: r5(x), y: r5(y), text, font: st.font, size: st.size, bold: false, italic: false, underline: false, color: st.color, align: 'left', background: '', border: '', line_spacing: 1.2 }
}
export function newShape(tool: Exclude<ElementTool, null | 'text'>, a: Pt, b: Pt, st: ElementStyle): FigElement {
  const base = { id: uid('el'), kind: 'shape' as const, stroke: st.stroke, width: st.width, dash: 'solid' as const }
  if (tool === 'line' || tool === 'arrow' || tool === 'curve' || tool === 'inhibit') {
    return { ...base, shape: tool === 'inhibit' ? 'arrow' : tool, x: r5(a.x), y: r5(a.y), x2: r5(b.x), y2: r5(b.y), head: tool === 'line' ? 'none' : tool === 'inhibit' ? 'tbar' : 'triangle', tail: 'none', bend: tool === 'curve' ? 0.2 : 0 }
  }
  return { ...base, shape: tool, x: r5(Math.min(a.x, b.x)), y: r5(Math.min(a.y, b.y)), w: r5(Math.abs(b.x - a.x)), h: r5(Math.abs(b.y - a.y)), fill: tool === 'bracket' || tool === 'brace' ? '' : st.fill, ...(tool === 'roundrect' ? { radius: 6 } : {}) }
}
export function newIcon(icon: IconDef & { w: number; h: number }, cx: number, cy: number, w = 0.09): IconElement {
  const width = icon.w >= icon.h ? w : w * icon.w / icon.h          // the longer side gets the default size
  return { id: uid('el'), kind: 'icon', icon: icon.id, x: r5(cx - width / 2), y: r5(cy - width * icon.h / icon.w / 2), w: r5(width) }
}
export function elementName(e: FigElement, lib: IconLibrary | null): string {
  if (e.kind === 'text') return e.text.replace(MARK, '$2').split('\n')[0].slice(0, 28) || 'Text'
  if (e.kind === 'icon') return lib?.byId.get(e.icon)?.name ?? e.icon
  if (e.kind === 'image') return e.name || 'Image'
  if (isLine(e)) return e.head === 'tbar' ? 'Inhibition arrow' : e.bend ? 'Curved arrow' : e.head !== 'none' || e.tail !== 'none' ? 'Arrow' : 'Line'
  return ({ rect: 'Rectangle', roundrect: 'Rounded rectangle', ellipse: 'Ellipse', bracket: 'Bracket', brace: 'Brace' } as Record<string, string>)[e.shape]
}

// ------------------------------------------------- editing: store, undo, clipboard
const layoutOf = (id: string) => useStore.getState().layouts.find((l) => l.id === id)
export const elementsOf = (layoutId: string): FigElement[] => layoutOf(layoutId)?.elements ?? []

/** Figure layouts are outside the app's undo history (which covers data tables), so the free elements keep
 *  their own: one history per figure, for this session. */
interface History { past: FigElement[][]; future: FigElement[][]; tag?: string; at: number }
const histories = new Map<string, History>()
const historyOf = (id: string) => { let h = histories.get(id); if (!h) { h = { past: [], future: [], at: 0 }; histories.set(id, h) } return h }
/** Store a new element list. Edits with the same `tag` within a second (a slider being dragged, typing) are one undo step. */
export function commitElements(layoutId: string, next: FigElement[], tag?: string) {
  const l = layoutOf(layoutId)
  if (!l) return
  const h = historyOf(layoutId), now = Date.now()
  if (!(tag && h.tag === tag && now - h.at < 1000 && h.past.length)) h.past = [...h.past.slice(-79), l.elements ?? []]
  h.future = []; h.tag = tag; h.at = now
  useStore.getState().patchLayout(layoutId, { elements: next })
}
export function undoElements(layoutId: string): boolean {
  const l = layoutOf(layoutId), h = historyOf(layoutId)
  if (!l || !h.past.length) return false
  h.future = [l.elements ?? [], ...h.future]; h.tag = undefined
  useStore.getState().patchLayout(layoutId, { elements: h.past.pop()! })
  return true
}
export function redoElements(layoutId: string): boolean {
  const l = layoutOf(layoutId), h = historyOf(layoutId)
  if (!l || !h.future.length) return false
  h.past = [...h.past, l.elements ?? []]; h.tag = undefined
  useStore.getState().patchLayout(layoutId, { elements: h.future.shift()! })
  return true
}
export const canUndo = (layoutId: string) => historyOf(layoutId).past.length > 0
export const canRedo = (layoutId: string) => historyOf(layoutId).future.length > 0

export function patchElements(layoutId: string, ids: string[], patch: (e: FigElement) => FigElement, tag?: string) {
  commitElements(layoutId, elementsOf(layoutId).map((e) => (ids.includes(e.id) ? patch(e) : e)), tag)
}
export function deleteElements(layoutId: string, ids: string[]) { commitElements(layoutId, elementsOf(layoutId).filter((e) => !ids.includes(e.id))) }

/** Copies with new ids; groups stay together but separate from their originals. */
function copies(list: FigElement[], dx: number, dy: number): FigElement[] {
  const groups = new Map<string, string>()
  return list.map((e) => {
    const c = moved({ ...e, id: uid('el'), locked: undefined } as FigElement, dx, dy)
    if (e.group) { if (!groups.has(e.group)) groups.set(e.group, uid('grp')); c.group = groups.get(e.group) }
    return c
  })
}
export function duplicateElements(layoutId: string, ids: string[]): string[] {
  const all = elementsOf(layoutId), fresh = copies(all.filter((e) => ids.includes(e.id)), 0.02, 0.02)
  if (fresh.length) commitElements(layoutId, [...all, ...fresh])
  return fresh.map((e) => e.id)
}
let clipboard: { from: string; items: FigElement[]; pastes: number } | null = null
export function copyElements(layoutId: string, ids: string[]): number {
  const items = elementsOf(layoutId).filter((e) => ids.includes(e.id))
  if (items.length) clipboard = { from: layoutId, items, pastes: 0 }
  return items.length
}
export const hasClipboard = () => !!clipboard?.items.length
/** Paste into a figure: at the same place in another figure, a little offset in the figure they came from. */
export function pasteElements(layoutId: string): string[] {
  if (!clipboard?.items.length) return []
  const step = clipboard.from === layoutId ? 0.02 * ++clipboard.pastes : 0
  const fresh = copies(clipboard.items, step, step)
  commitElements(layoutId, [...elementsOf(layoutId), ...fresh])
  return fresh.map((e) => e.id)
}

export function reorderElements(layoutId: string, ids: string[], how: 'front' | 'back' | 'forward' | 'backward') {
  const all = [...elementsOf(layoutId)]
  const on = (e: FigElement) => ids.includes(e.id)
  let next: FigElement[]
  if (how === 'front') next = [...all.filter((e) => !on(e)), ...all.filter(on)]
  else if (how === 'back') next = [...all.filter(on), ...all.filter((e) => !on(e))]
  else {
    next = all
    const order = how === 'forward' ? [...all.keys()].reverse() : [...all.keys()]
    const step = how === 'forward' ? 1 : -1
    for (const i of order) { const j = i + step; if (on(next[i]) && j >= 0 && j < next.length && !on(next[j])) [next[i], next[j]] = [next[j], next[i]] }
  }
  commitElements(layoutId, next)
}
export function groupElements(layoutId: string, ids: string[], group: boolean) {
  const g = group ? uid('grp') : undefined
  patchElements(layoutId, ids, (e) => { const { group: _old, ...rest } = e; return (g ? { ...rest, group: g } : rest) as FigElement })
}
/** The ids to select when `id` is clicked: its whole group. */
export function withGroup(all: FigElement[], id: string): string[] {
  const g = all.find((e) => e.id === id)?.group
  return g ? all.filter((e) => e.group === g).map((e) => e.id) : [id]
}

export type AlignHow = 'left' | 'center' | 'right' | 'top' | 'middle' | 'bottom'
export function alignElements(layoutId: string, ids: string[], how: AlignHow, U: number, lib: IconLibrary | null) {
  const all = elementsOf(layoutId), sel = all.filter((e) => ids.includes(e.id) && !e.locked)
  if (sel.length < 2) return
  const bs = new Map(sel.map((e) => [e.id, elementBounds(e, U, lib)])), u = unionBounds([...bs.values()])
  commitElements(layoutId, all.map((e) => {
    const b = bs.get(e.id)
    if (!b) return e
    const dx = how === 'left' ? u.x0 - b.x0 : how === 'right' ? u.x1 - b.x1 : how === 'center' ? (u.x0 + u.x1 - b.x0 - b.x1) / 2 : 0
    const dy = how === 'top' ? u.y0 - b.y0 : how === 'bottom' ? u.y1 - b.y1 : how === 'middle' ? (u.y0 + u.y1 - b.y0 - b.y1) / 2 : 0
    return moved(e, dx / U, dy / U)
  }))
}
/** Equal gaps between the elements, from the first to the last one. */
export function distributeElements(layoutId: string, ids: string[], axis: 'h' | 'v', U: number, lib: IconLibrary | null) {
  const all = elementsOf(layoutId), sel = all.filter((e) => ids.includes(e.id) && !e.locked)
  if (sel.length < 3) return
  const lo = axis === 'h' ? 'x0' : 'y0', hi = axis === 'h' ? 'x1' : 'y1'
  const items = sel.map((e) => ({ id: e.id, b: elementBounds(e, U, lib) })).sort((a, b) => (a.b[lo] + a.b[hi]) - (b.b[lo] + b.b[hi]))
  const total = items.reduce((s, i) => s + i.b[hi] - i.b[lo], 0)
  const gap = (items[items.length - 1].b[hi] - items[0].b[lo] - total) / (items.length - 1)
  const shift = new Map<string, number>()
  let at = items[0].b[lo]
  for (const i of items) { shift.set(i.id, at - i.b[lo]); at += i.b[hi] - i.b[lo] + gap }
  commitElements(layoutId, all.map((e) => { const d = shift.get(e.id); return d === undefined ? e : moved(e, axis === 'h' ? d / U : 0, axis === 'v' ? d / U : 0) }))
}
