/** Geometry of paths (polygons, curves, freehand drawings) and of attached connectors. All in points on the
 *  page unless said otherwise. It mirrors backend/analysis_ui/elements.py (path_segments, path_geometry,
 *  attach), which draws the same things in every export. */
import type { Attach, AttachSide, LineEnd } from './types'

export type Pt = { x: number; y: number }
export type Segment = { c: 'M' | 'L' | 'C' | 'Z'; p: Pt[] }
export type EndPart = { kind: 'polygon' | 'polyline'; points: Pt[] } | { kind: 'circle'; cx: number; cy: number; r: number }

export function rotatePoint(p: Pt, c: Pt, deg: number): Pt {
  if (!deg) return p
  const t = deg * Math.PI / 180, dx = p.x - c.x, dy = p.y - c.y
  return { x: c.x + dx * Math.cos(t) - dy * Math.sin(t), y: c.y + dx * Math.sin(t) + dy * Math.cos(t) }
}

/** Move, lines and (for a smooth path) Catmull-Rom curves through the points. */
export function pathSegments(points: Pt[], smooth: boolean, closed: boolean): Segment[] {
  const n = points.length
  const out: Segment[] = [{ c: 'M', p: [points[0]] }]
  for (let i = 0; i < (closed ? n : n - 1); i++) {
    const a = points[i], b = points[(i + 1) % n]
    if (!smooth) { if (!(closed && i === n - 1)) out.push({ c: 'L', p: [b] }); continue }
    const before = closed || i > 0 ? points[(i - 1 + n) % n] : a
    const after = closed || i + 2 < n ? points[(i + 2) % n] : b
    out.push({ c: 'C', p: [{ x: a.x + (b.x - before.x) / 6, y: a.y + (b.y - before.y) / 6 }, { x: b.x - (after.x - a.x) / 6, y: b.y - (after.y - a.y) / 6 }, b] })
  }
  if (closed) out.push({ c: 'Z', p: [] })
  return out
}
export const pathData = (segments: Segment[]) => segments.map((s) => s.c + s.p.map((p) => `${p.x} ${p.y}`).join(' ')).join('')

export function endShape(style: LineEnd, tip: Pt, u: Pt, hs: number): { part: EndPart | null; trim: number } {
  const b = { x: tip.x - u.x * hs, y: tip.y - u.y * hs }
  if (style === 'triangle') return { part: { kind: 'polygon', points: [tip, { x: b.x - u.y * hs * 0.4, y: b.y + u.x * hs * 0.4 }, { x: b.x + u.y * hs * 0.4, y: b.y - u.x * hs * 0.4 }] }, trim: hs * 0.9 }
  if (style === 'open') return { part: { kind: 'polyline', points: [{ x: b.x - u.y * hs * 0.45, y: b.y + u.x * hs * 0.45 }, tip, { x: b.x + u.y * hs * 0.45, y: b.y - u.x * hs * 0.45 }] }, trim: 0 }
  if (style === 'tbar') return { part: { kind: 'polyline', points: [{ x: tip.x - u.y * hs * 0.6, y: tip.y + u.x * hs * 0.6 }, { x: tip.x + u.y * hs * 0.6, y: tip.y - u.x * hs * 0.6 }] }, trim: 0 }
  if (style === 'circle') { const r = hs * 0.38; return { part: { kind: 'circle', cx: tip.x - u.x * r, cy: tip.y - u.y * r, r }, trim: r } }
  return { part: null, trim: 0 }
}

/** The stroke of a path (shortened under filled arrow heads) and its ends, before the element's turn. */
export function pathGeometry(points: Pt[], smooth: boolean, closed: boolean, head: LineEnd, tail: LineEnd, hs: number) {
  const full = pathSegments(points, smooth, closed)
  const segments = full.map((s) => ({ c: s.c, p: [...s.p] }))
  const ends: EndPart[] = []
  if (!closed && segments.length >= 2) {
    for (const [style, last] of [[head, true], [tail, false]] as const) {
      if (style === 'none') continue
      const seg = last ? segments[segments.length - 1] : segments[1]
      const start = last ? segments[segments.length - 2].p.slice(-1)[0] : segments[0].p[0]
      const tip = last ? seg.p[seg.p.length - 1] : segments[0].p[0]
      // the direction into the tip: from the nearest control point (or point) that is not the tip itself
      const near = last ? [...seg.p.slice(0, -1).reverse(), start] : seg.p
      let u = { x: 1, y: 0 }
      for (const q of near) { const d = Math.hypot(tip.x - q.x, tip.y - q.y); if (d > 1e-6) { u = { x: (tip.x - q.x) / d, y: (tip.y - q.y) / d }; break } }
      const { part, trim } = endShape(style, tip, u, hs)
      if (part) ends.push(part)
      const other = last ? start : seg.p[seg.p.length - 1]
      const cut = Math.min(trim, 0.45 * Math.hypot(other.x - tip.x, other.y - tip.y))
      if (!(cut > 0)) continue
      const shift = (q: Pt) => ({ x: q.x - u.x * cut, y: q.y - u.y * cut })
      const back = shift(tip)
      if (last) seg.p = seg.c === 'L' ? [back] : [seg.p[0], shift(seg.p[1]), back]
      else { segments[0].p = [back]; if (seg.c === 'C') seg.p = [shift(seg.p[0]), seg.p[1], seg.p[2]] }
    }
  }
  return { d: pathData(segments), full: pathData(full), ends }
}

/** Fewer points for a freehand stroke (Ramer–Douglas–Peucker): every dropped point is within `tol` of the line. */
export function simplify(points: Pt[], tol: number): Pt[] {
  if (points.length < 3) return points
  const keep = new Uint8Array(points.length)
  keep[0] = keep[points.length - 1] = 1
  const stack: [number, number][] = [[0, points.length - 1]]
  while (stack.length) {
    const [i, j] = stack.pop()!
    const a = points[i], b = points[j], dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy)
    let worst = 0, at = -1
    for (let k = i + 1; k < j; k++) {
      const p = points[k]
      const t = len > 0 ? Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / (len * len))) : 0
      const d = Math.hypot(p.x - a.x - t * dx, p.y - a.y - t * dy)
      if (d > worst) { worst = d; at = k }
    }
    if (worst > tol && at > 0) { keep[at] = 1; stack.push([i, at], [at, j]) }
  }
  return points.filter((_, i) => keep[i])
}
/** Remove the jitter of a hand-drawn stroke (a light moving average; the ends stay). */
export function relax(points: Pt[], passes = 2): Pt[] {
  let out = points
  for (let k = 0; k < passes; k++) out = out.map((p, i) => (i === 0 || i === out.length - 1 ? p : { x: (out[i - 1].x + 2 * p.x + out[i + 1].x) / 4, y: (out[i - 1].y + 2 * p.y + out[i + 1].y) / 4 }))
  return out
}

// ------------------------------------------------------------------ connectors
export interface Target { c: Pt; w: number; h: number; rot: number; ellipse: boolean }
export const SIDES: AttachSide[] = ['top', 'bottom', 'left', 'right']

export function sidePoint(t: Target, side: AttachSide, gap: number): Pt {
  const d = side === 'top' ? { x: 0, y: -t.h / 2 - gap } : side === 'bottom' ? { x: 0, y: t.h / 2 + gap } : side === 'left' ? { x: -t.w / 2 - gap, y: 0 } : side === 'right' ? { x: t.w / 2 + gap, y: 0 } : { x: 0, y: 0 }
  return rotatePoint({ x: t.c.x + d.x, y: t.c.y + d.y }, t.c, t.rot)
}
/** Where the line from the middle of the target towards `toward` leaves its outline, plus the gap. */
export function outlinePoint(t: Target, toward: Pt, gap: number): Pt {
  const l = rotatePoint(toward, t.c, -t.rot)
  const dx = l.x - t.c.x, dy = l.y - t.c.y, d = Math.hypot(dx, dy)
  const hw = Math.max(t.w / 2, 0.01), hh = Math.max(t.h / 2, 0.01)
  if (d < 1e-6) return { ...t.c }
  const k = (t.ellipse ? 1 / Math.hypot(dx / hw, dy / hh) : Math.min(Math.abs(dx) > 1e-9 ? hw / Math.abs(dx) : Infinity, Math.abs(dy) > 1e-9 ? hh / Math.abs(dy) : Infinity)) + gap / d
  return rotatePoint({ x: t.c.x + dx * k, y: t.c.y + dy * k }, t.c, t.rot)
}
/** The two ends of a connector once they sit on their targets (`a`, `b`: the stored end points). */
export function attachEnds(a: Pt, b: Pt, bend: number, from: { t: Target; at: Attach } | null, to: { t: Target; at: Attach } | null, gap: number): [Pt, Pt] {
  const ends = [from, to].map((e) => e && { t: e.t, at: { ...e.at, side: e.at.side || 'auto' } })          // no side given: automatic
  const refs = [a, b].map((p, i) => { const e = ends[i]; return !e ? p : e.at.side === 'auto' ? e.t.c : sidePoint(e.t, e.at.side, e.at.side === 'center' ? 0 : gap) })
  let toward = [refs[1], refs[0]]
  if (Math.abs(bend) > 1e-6) {
    const [p, q] = refs
    if (Math.hypot(q.x - p.x, q.y - p.y) > 1e-6) {
      const ctrl = { x: (p.x + q.x) / 2 - (q.y - p.y) * 2 * bend, y: (p.y + q.y) / 2 + (q.x - p.x) * 2 * bend }
      toward = [ctrl, ctrl]
    }
  }
  const out = ends.map((e, i) => (e && e.at.side === 'auto' ? outlinePoint(e.t, toward[i], gap) : refs[i]))
  return [out[0], out[1]]
}
/** Whether a point is on a target (with a margin), used when a line end is dropped. */
export function onTarget(t: Target, p: Pt, margin: number): boolean {
  const l = rotatePoint(p, t.c, -t.rot), dx = l.x - t.c.x, dy = l.y - t.c.y
  if (t.ellipse) return Math.hypot(dx / (t.w / 2 + margin), dy / (t.h / 2 + margin)) <= 1
  return Math.abs(dx) <= t.w / 2 + margin && Math.abs(dy) <= t.h / 2 + margin
}
