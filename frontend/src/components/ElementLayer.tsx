import { forwardRef, useEffect, useImperativeHandle, useMemo, useRef, useState } from 'react'
import {
  attachAt, detachFrom, fitPath, headSize, isPath, newFreehand, newPath, pathParts, pathPoints, PATH_TOOLS, resolveConnectors,
  boxPath, canRedo, canUndo, commitElements, copiesOf, copyElements, dashArray, deleteElements, duplicateElements, elementBounds, elementBox, elementPivot, elementsOf, ensureFont, flipElements, genericFamily, groupElements,
  hasClipboard, isBox, isLine, lineGeometry, moved, newShape, newText, pasteElements, patchElements, redoElements, reorderElements, rotateElement, rotatePoint, rotation, scaleElement, snapMove, textLayout,
  undoElements, unionBounds, useFonts, withGroup, wrapWidth, iconMarkup, type Bounds, type Box, type ElementStyle, type ElementTool, type IconLibrary, type Pt,
} from '../elements'
import { useShownImage } from './ImageAdjust'
import { pathData, pathSegments, SIDES, sidePoint, type Target } from '../shapes'
import type { BoxElement, FigElement, FreeImageElement, LineElement, TextElement } from '../types'
import { Menu, type MenuEntry } from './ui'

export interface LayerHandle {
  /** a press on the page outside every element: starts a selection rectangle */
  paperDown: (e: React.MouseEvent) => void
  /** client coordinates → units of the page width */
  pointAt: (clientX: number, clientY: number) => Pt
  /** a right-click on the page outside every element */
  paperMenu: (e: React.MouseEvent) => void
}

interface Props {
  layoutId: string
  elements: FigElement[]
  /** page size in points */
  W: number; H: number
  /** screen pixels per point */
  ptPx: number
  tool: ElementTool; setTool: (t: ElementTool) => void
  selected: string[]; onSelect: (ids: string[]) => void
  editing: string | null; setEditing: (id: string | null) => void
  snap: boolean
  /** panel rectangles in points (snap targets) */
  panelRects: Box[]
  /** what connectors can hold on to among the panels: their pictures in points, by panel id */
  panels: Map<string, Box>
  /** the path whose points are being edited */
  editPoints: string | null; setEditPoints: (id: string | null) => void
  style: ElementStyle
  lib: IconLibrary | null
}

const r5 = (v: number) => Math.round(v * 100000) / 100000

/** One element drawn as SVG in page points — the same drawing the server makes for exports. */
function FreeImage({ e, w, h }: { e: FreeImageElement; w: number; h: number }) {
  return <image href={useShownImage(e)} width={w} height={h} preserveAspectRatio="none" />
}

export function ElementShape({ e, U, lib, hit }: { e: FigElement; U: number; lib: IconLibrary | null; hit: number }) {
  const op = e.opacity !== undefined && e.opacity < 1 ? e.opacity : undefined
  if (e.kind === 'text') {
    const L = textLayout(e, U)
    return (
      <g transform={e.rotation ? `rotate(${e.rotation} ${L.pivot.x} ${L.pivot.y})` : undefined} opacity={op}>
        <rect x={L.box.x} y={L.box.y} width={L.box.w} height={L.box.h} fill={e.background || 'transparent'} stroke={e.border || 'none'} strokeWidth={e.border ? e.border_width ?? 0.75 : 0} pointerEvents="all" />
        <text fontFamily={`"${e.font}", ${genericFamily(e.font)}`} fontSize={e.size} fontWeight={e.bold ? 700 : 400} fontStyle={e.italic ? 'italic' : 'normal'} textDecoration={e.underline ? 'underline' : undefined}
          fill={e.color} textAnchor={e.align === 'center' ? 'middle' : e.align === 'right' ? 'end' : 'start'} xmlSpace="preserve" style={{ whiteSpace: 'pre', userSelect: 'none' }}>
          {L.lines.map((ln, i) => {
            let level = 0
            return <tspan key={i} x={L.x} y={ln.baseline}>{ln.runs.map((r, j) => { const dy = r.dy - level; level = r.dy; return <tspan key={j} dy={dy || undefined} fontSize={r.script ? r.size : undefined}>{r.text}</tspan> })}</tspan>
          })}
        </text>
      </g>
    )
  }
  if (e.kind === 'icon' || e.kind === 'image') {
    const b = elementBox(e, U, lib), def = e.kind === 'icon' ? lib?.byId.get(e.icon) : undefined
    const w0 = def ? def.w : b.w, h0 = def ? def.h : b.h
    const t = `translate(${b.x + b.w / 2} ${b.y + b.h / 2})${e.rotation ? ` rotate(${e.rotation})` : ''} scale(${(b.w / w0) * (e.flip_h ? -1 : 1)} ${(b.h / h0) * (e.flip_v ? -1 : 1)}) translate(${-w0 / 2} ${-h0 / 2})`
    return (
      <g transform={t} opacity={op}>
        {e.kind === 'image' ? <FreeImage e={e} w={w0} h={h0} />
          : def ? <g dangerouslySetInnerHTML={{ __html: iconMarkup(def, e.colors) }} /> : <rect width={w0} height={h0} fill="#eee" stroke="#bbb" strokeDasharray="3 3" />}
        <rect width={w0} height={h0} fill="transparent" pointerEvents="all" />
      </g>
    )
  }
  const dash = dashArray(e.dash, e.width)
  if (isPath(e)) {
    const g = pathParts(e, U), cx = (e.x + e.w / 2) * U, cy = (e.y + e.h / 2) * U
    const fill = e.closed && e.fill ? e.fill : 'none'
    return (
      <g transform={e.rotation ? `rotate(${e.rotation} ${cx} ${cy})` : undefined} opacity={op}>
        <path d={g.d} fill={fill} fillOpacity={fill !== 'none' && (e.fill_opacity ?? 1) < 1 ? e.fill_opacity : undefined} stroke={e.stroke} strokeWidth={e.width} strokeDasharray={dash}
          strokeLinejoin="round" strokeLinecap={dash ? undefined : 'round'} />
        {g.ends.map((end, i) => end.kind === 'circle' ? <circle key={i} cx={end.cx} cy={end.cy} r={end.r} fill={e.stroke} />
          : end.kind === 'polygon' ? <polygon key={i} points={end.points.map((p) => `${p.x},${p.y}`).join(' ')} fill={e.stroke} />
            : <polyline key={i} points={end.points.map((p) => `${p.x},${p.y}`).join(' ')} fill="none" stroke={e.stroke} strokeWidth={e.width} strokeLinecap="round" strokeLinejoin="round" />)}
        <path d={g.full} fill="none" stroke="transparent" strokeWidth={Math.max(hit, e.width + hit / 2)} pointerEvents="stroke" />
        {fill !== 'none' && <path d={g.full} fill="transparent" stroke="none" />}
      </g>
    )
  }
  if (isLine(e)) {
    const g = lineGeometry(e, U)
    return (
      <g opacity={op}>
        <path d={g.d} fill="none" stroke={e.stroke} strokeWidth={e.width} strokeDasharray={dash} />
        {g.ends.map((end, i) => end.kind === 'circle' ? <circle key={i} cx={end.cx} cy={end.cy} r={end.r} fill={e.stroke} />
          : end.kind === 'polygon' ? <polygon key={i} points={end.points.map((p) => `${p.x},${p.y}`).join(' ')} fill={e.stroke} />
            : <polyline key={i} points={end.points.map((p) => `${p.x},${p.y}`).join(' ')} fill="none" stroke={e.stroke} strokeWidth={e.width} strokeLinecap="round" strokeLinejoin="round" />)}
        <path d={g.full} fill="none" stroke="transparent" strokeWidth={Math.max(hit, e.width + hit / 2)} pointerEvents="stroke" />
      </g>
    )
  }
  const x = e.x * U, y = e.y * U, w = e.w * U, h = e.h * U, cx = x + w / 2, cy = y + h / 2
  const paint = { fill: e.fill || 'none', fillOpacity: e.fill && (e.fill_opacity ?? 1) < 1 ? e.fill_opacity : undefined, stroke: e.stroke, strokeWidth: e.width, strokeDasharray: dash }
  const wide = { fill: 'none', stroke: 'transparent', strokeWidth: Math.max(hit, e.width + hit / 2), pointerEvents: 'stroke' as const }
  return (
    <g transform={e.rotation ? `rotate(${e.rotation} ${cx} ${cy})` : undefined} opacity={op}>
      {e.shape === 'ellipse' ? <><ellipse cx={cx} cy={cy} rx={w / 2} ry={h / 2} {...paint} /><ellipse cx={cx} cy={cy} rx={w / 2} ry={h / 2} {...wide} /></>
        : e.shape === 'rect' || e.shape === 'roundrect' ? <>
          <rect x={x} y={y} width={w} height={h} rx={e.shape === 'roundrect' ? Math.min(e.radius ?? 6, w / 2, h / 2) : undefined} {...paint} /><rect x={x} y={y} width={w} height={h} {...wide} /></>
          : <g transform={`translate(${x} ${y})${e.flip_h ? ` translate(${w} 0) scale(-1 1)` : ''}`}>
            <path d={boxPath(e.shape, w, h)} {...paint} fill="none" strokeLinecap="round" strokeLinejoin="round" /><path d={boxPath(e.shape, w, h)} {...wide} /></g>}
    </g>
  )
}

/**
 * The free elements of a figure, drawn above the composed preview, with everything needed to edit them in
 * place: tools to draw, selection (click, Shift-click, rectangle), moving with snapping and guide lines,
 * resize and rotate handles, and the keyboard (arrows, Delete, copy / paste / duplicate, undo / redo, group).
 */
export const ElementLayer = forwardRef<LayerHandle, Props>(function ElementLayer({ layoutId, elements: stored, W, H, ptPx, tool, setTool, selected, onSelect, editing, setEditing, snap, panelRects, panels, editPoints, setEditPoints, style, lib }, ref) {
  const svg = useRef<SVGSVGElement>(null)
  // attached lines are shown (and edited) where they really are, on their targets
  const elements = useMemo(() => resolveConnectors(stored, W, lib, panels), [stored, W, lib, panels])
  const [hover, setHover] = useState<Target | null>(null)          // the thing a line end is about to stick to
  // a polygon or curve being clicked out; it belongs to the tool it was started with
  const [clicked, setPoly] = useState<{ tool: ElementTool; pts: Pt[]; at: Pt | null }>({ tool: null, pts: [], at: null })
  const poly = clicked.tool === tool ? clicked : { tool, pts: [] as Pt[], at: null }
  const [stroke, setStroke] = useState<Pt[] | null>(null)          // a freehand stroke being drawn
  const [live, setLive] = useState<FigElement[] | null>(null)
  const [guides, setGuides] = useState<{ gx: number[]; gy: number[] }>({ gx: [], gy: [] })
  const [marquee, setMarquee] = useState<Bounds | null>(null)
  const [draft, setDraft] = useState<FigElement | null>(null)
  const [menu, setMenu] = useState<{ x: number; y: number; ids: string[]; at: Pt } | null>(null)
  const { version } = useFonts()
  void version                                    // text is measured again once a font file has loaded
  const U = W, px = 1 / ptPx                      // px: one screen pixel in points
  const list = useMemo(() => (live ? resolveConnectors(live, W, lib, panels) : elements), [live, elements, W, lib, panels])
  const fontsUsed = [...new Set(list.filter((e): e is TextElement => e.kind === 'text').map((e) => e.font))].join('|')
  useEffect(() => { fontsUsed.split('|').forEach(ensureFont) }, [fontsUsed])

  const toPt = (e: { clientX: number; clientY: number }): Pt => {
    const r = svg.current!.getBoundingClientRect()
    return { x: (e.clientX - r.left) / r.width * W, y: (e.clientY - r.top) / r.height * H }
  }
  const bounds = (e: FigElement) => elementBounds(e, U, lib)
  const snapLines = (skip: string[]) => {
    const others = elements.filter((e) => !skip.includes(e.id)).map(bounds)
    return {
      xs: [0, W / 2, W, ...panelRects.flatMap((r) => [r.x, r.x + r.w / 2, r.x + r.w]), ...others.flatMap((b) => [b.x0, (b.x0 + b.x1) / 2, b.x1])],
      ys: [0, H / 2, H, ...panelRects.flatMap((r) => [r.y, r.y + r.h / 2, r.y + r.h]), ...others.flatMap((b) => [b.y0, (b.y0 + b.y1) / 2, b.y1])],
    }
  }

  /** Follow the pointer until the button is released; `onMove` returns the element list to show, which is stored at the end. */
  const track = (e: React.MouseEvent, onMove: (p: Pt, ev: MouseEvent) => FigElement[] | null, done?: (active: boolean, ev: MouseEvent) => void) => {
    e.preventDefault(); e.stopPropagation()
    const x0 = e.clientX, y0 = e.clientY
    let latest: FigElement[] | null = null, active = false
    const move = (ev: MouseEvent) => {
      if (!active && Math.hypot(ev.clientX - x0, ev.clientY - y0) < 3) return
      active = true
      latest = onMove(toPt(ev), ev)
      if (latest) setLive(latest)
    }
    const up = (ev: MouseEvent) => {
      window.removeEventListener('mousemove', move); window.removeEventListener('mouseup', up)
      if (latest) commitElements(layoutId, latest)
      setLive(null); setGuides({ gx: [], gy: [] }); setHover(null)
      done?.(active, ev)
    }
    window.addEventListener('mousemove', move); window.addEventListener('mouseup', up)
  }

  const downOn = (ev: React.MouseEvent, el: FigElement) => {
    if (ev.button !== 0 || tool) return
    if (editing) { ev.stopPropagation(); (document.activeElement as HTMLElement | null)?.blur(); return }      // the click only finishes typing
    const group = withGroup(elements, el.id)
    if (ev.shiftKey) {
      ev.preventDefault(); ev.stopPropagation()
      onSelect(selected.includes(el.id) ? selected.filter((x) => !group.includes(x)) : [...new Set([...selected, ...group])])
      return
    }
    const ids = selected.includes(el.id) ? selected : group
    if (ids !== selected) onSelect(ids)
    focusPaper()
    // Alt / Option held when the drag starts: copies are dragged and the originals stay where they are
    const copying = ev.altKey
    const originals = elements.filter((x) => ids.includes(x.id) && (copying || !x.locked))
    if (!originals.length) { ev.stopPropagation(); return }
    const movers = copying ? copiesOf(originals, 0, 0) : originals
    const base = copying ? [...elements, ...movers] : elements
    const start = toPt(ev), b0 = unionBounds(originals.map(bounds)), lines = snapLines(copying ? [] : ids)
    track(ev, (p, me) => {
      let dx = p.x - start.x, dy = p.y - start.y
      if (me.shiftKey) { if (Math.abs(dx) > Math.abs(dy)) dy = 0; else dx = 0 }       // straight across or straight down
      if (snap && !me.ctrlKey && !me.metaKey) {
        const s = snapMove({ x0: b0.x0 + dx, y0: b0.y0 + dy, x1: b0.x1 + dx, y1: b0.y1 + dy }, lines.xs, lines.ys, 5 * px)
        if (!me.shiftKey || dx !== 0) dx += s.dx
        if (!me.shiftKey || dy !== 0) dy += s.dy
        setGuides({ gx: me.shiftKey && dx === 0 ? [] : s.gx, gy: me.shiftKey && dy === 0 ? [] : s.gy })
      } else setGuides({ gx: [], gy: [] })
      const ids2 = movers.map((x) => x.id)
      return base.map((x) => (movers.includes(x) ? moved(detachFrom(x, ids2), dx / U, dy / U) : x))
    }, (active) => { if (active && copying) onSelect(movers.map((x) => x.id)) })
  }
  const focusPaper = () => { (svg.current?.parentElement as HTMLElement | null)?.focus({ preventScroll: true }) }

  const replace = (el: FigElement, patch: Partial<FigElement>) => elements.map((x) => (x.id === el.id ? ({ ...x, ...patch } as FigElement) : x))
  const resize = (ev: React.MouseEvent, el: FigElement, hx: number, hy: number) => {
    const b = elementBox(el, U, lib), rot = rotation(el), c0 = { x: b.x + b.w / 2, y: b.y + b.h / 2 }
    const A = rotatePoint({ x: c0.x - hx * b.w / 2, y: c0.y - hy * b.h / 2 }, c0, rot)          // the corner that stays put
    const keep = el.kind !== 'shape', min = 4 * px
    track(ev, (p, me) => {
      const v = rotatePoint(p, A, -rot)
      let w = hx ? Math.max(min, (v.x - A.x) * hx) : b.w, h = hy ? Math.max(min, (v.y - A.y) * hy) : b.h
      if (keep || (me.shiftKey && hx && hy)) { const k = hx && hy ? Math.max(w / b.w, h / b.h) : hx ? w / b.w : h / b.h; w = b.w * k; h = b.h * k }
      const c = rotatePoint({ x: A.x + hx * w / 2, y: A.y + hy * h / 2 }, A, rot)
      return replace(el, { x: r5((c.x - w / 2) / U), y: r5((c.y - h / 2) / U), w: r5(w / U), ...(isBox(el) ? { h: r5(h / U) } : {}) } as Partial<FigElement>)
    })
  }
  /** The left or right handle of a text: sets the width it wraps to; the opposite edge stays where it is. */
  const resizeText = (ev: React.MouseEvent, el: TextElement, hx: number) => {
    const rot = el.rotation ?? 0, pad = el.background || el.border ? el.padding ?? 3 : 0
    const edge = (t: TextElement) => { const L = textLayout(t, U); return rotatePoint({ x: hx > 0 ? L.box.x + pad : L.box.x + L.box.w - pad, y: L.box.y + pad }, L.pivot, rot) }
    const A = edge(el)                                    // the top corner of the edge that stays put, as drawn
    track(ev, (p) => {
      const v = rotatePoint(p, A, -rot)
      const w = Math.max(el.size * 1.5, (v.x - A.x) * hx), left = hx > 0 ? A.x : A.x - w
      const x = el.align === 'center' ? left + w / 2 : el.align === 'right' ? left + w : left
      const next: TextElement = { ...el, w: r5(w / U), x: r5(x / U), y: r5(A.y / U) }
      const got = edge(next)                              // the lines were broken again: keep the fixed corner where it was
      return replace(el, moved(next, (A.x - got.x) / U, (A.y - got.y) / U))
    })
  }
  const members = () => elements.filter((x) => selected.includes(x.id) && !x.locked)
  /** A corner handle of a selection of several elements: all of them are scaled about the opposite corner. */
  const groupResize = (ev: React.MouseEvent, hx: number, hy: number) => {
    const ms = members()
    if (!ms.length) return
    const b0 = unionBounds(ms.map(bounds)), bw = b0.x1 - b0.x0, bh = b0.y1 - b0.y0
    const A = { x: hx > 0 ? b0.x0 : b0.x1, y: hy > 0 ? b0.y0 : b0.y1 }
    track(ev, (p, me) => {
      const k = Math.max(0.05, bw > 1e-6 ? (p.x - A.x) * hx / bw : 0, bh > 1e-6 ? (p.y - A.y) * hy / bh : 0)
      const ids = ms.map((x) => x.id)
      return elements.map((x) => (ms.includes(x) ? scaleElement(detachFrom(x, ids), A, k, U, lib, me.shiftKey) : x))
    })
  }
  /** The turn handle of a selection of several elements: all of them turn about the middle of the selection. */
  const groupTurn = (ev: React.MouseEvent) => {
    const ms = members()
    if (!ms.length) return
    const b0 = unionBounds(ms.map(bounds)), C = { x: (b0.x0 + b0.x1) / 2, y: (b0.y0 + b0.y1) / 2 }
    const angle = (p: Pt) => Math.atan2(p.y - C.y, p.x - C.x) * 180 / Math.PI
    const a0 = angle(toPt(ev))
    track(ev, (p, me) => {
      let d = angle(p) - a0
      if (me.shiftKey) d = Math.round(d / 15) * 15
      const ids = ms.map((x) => x.id)
      return elements.map((x) => (ms.includes(x) ? rotateElement(detachFrom(x, ids), C, d, U, lib) : x))
    })
  }
  const turn = (ev: React.MouseEvent, el: FigElement) => {
    const c = elementPivot(el, U, lib)
    track(ev, (p, me) => {
      let a = Math.atan2(p.y - c.y, p.x - c.x) * 180 / Math.PI + 90
      if (me.shiftKey) a = Math.round(a / 15) * 15
      return replace(el, { rotation: Math.round((((a % 360) + 360) % 360) * 10) / 10 })
    })
  }
  const attachable = (p: Pt, me: MouseEvent | React.MouseEvent, except: string[]) => (me.ctrlKey || me.metaKey || me.altKey ? null : attachAt(elements, p, U, lib, panels, except, 10 * px))
  const dragEnd = (ev: React.MouseEvent, el: LineElement, which: 0 | 1) => {
    const lines = snapLines([el.id])
    const key = which ? 'to' : 'from', otherKey = which ? 'from' : 'to'
    track(ev, (p, me) => {
      const other = which ? { x: el.x * U, y: el.y * U } : { x: el.x2 * U, y: el.y2 * U }
      let q = p
      if (me.shiftKey) {
        const d = Math.hypot(p.x - other.x, p.y - other.y), a = Math.round(Math.atan2(p.y - other.y, p.x - other.x) / (Math.PI / 12)) * (Math.PI / 12)
        q = { x: other.x + d * Math.cos(a), y: other.y + d * Math.sin(a) }
      } else if (snap && !me.ctrlKey && !me.metaKey) {
        const s = snapMove({ x0: p.x, y0: p.y, x1: p.x, y1: p.y }, lines.xs, lines.ys, 5 * px)
        q = { x: p.x + s.dx, y: p.y + s.dy }
        setGuides({ gx: s.gx, gy: s.gy })
      }
      // dropped on an object, the end sticks to it (Alt or Ctrl: no); not to the one the other end holds
      let hit = me.shiftKey ? null : attachable(p, me, [el.id])
      const taken = el[otherKey]
      if (hit && taken && hit.at.element === taken.element && hit.at.panel === taken.panel) hit = null
      setHover(hit?.t ?? null)
      const next: any = { ...el, ...(which ? { x2: r5(q.x / U), y2: r5(q.y / U) } : { x: r5(q.x / U), y: r5(q.y / U) }) }
      if (hit) next[key] = hit.at
      else delete next[key]
      return elements.map((x) => (x.id === el.id ? (next as FigElement) : x))
    })
  }
  const dragBend = (ev: React.MouseEvent, el: LineElement) => {
    const g = lineGeometry(el, U), mid = { x: (g.p0.x + g.p1.x) / 2, y: (g.p0.y + g.p1.y) / 2 }
    if (g.length < 1e-6) return
    track(ev, (p) => {
      let bend = ((p.x - mid.x) * g.n.x + (p.y - mid.y) * g.n.y) / g.length
      if (Math.abs(bend) < 0.02) bend = 0
      return replace(el, { bend: Math.round(Math.max(-3, Math.min(3, bend)) * 1000) / 1000 })
    })
  }

  /** Drag a point of a path (or, from the middle of an edge, a new one). */
  const dragPoint = (ev: React.MouseEvent, el: BoxElement, index: number, insert = false) => {
    const c = { x: (el.x + el.w / 2) * U, y: (el.y + el.h / 2) * U }, rot = el.rotation ?? 0
    const pts = [...(el.points ?? [])]
    track(ev, (p) => {
      const q = rotatePoint(p, c, -rot)
      const point: [number, number] = [(q.x / U - el.x) / el.w, (q.y / U - el.y) / el.h]
      const next = [...pts]
      if (insert) next.splice(index, 0, point)
      else next[index] = point
      return replace(el, fitPath({ ...el, points: next }) as Partial<FigElement>)
    })
  }
  const removePoint = (el: BoxElement, index: number) => {
    const pts = (el.points ?? []).filter((_, i) => i !== index)
    if (pts.length < 2) return
    commitElements(layoutId, replace(el, fitPath({ ...el, points: pts, closed: el.closed && pts.length > 2 }) as Partial<FigElement>))
  }
  /** Store the path clicked out so far. */
  const finishPoly = (pts: Pt[], closed: boolean) => {
    setPoly({ tool: null, pts: [], at: null })
    if (pts.length >= 2) {
      const el = newPath(pts.map((p) => ({ x: p.x / U, y: p.y / U })), tool === 'spline', closed, style)
      commitElements(layoutId, [...elementsOf(layoutId), el])
      onSelect([el.id])
    }
    setTool(null)
  }
  useEffect(() => { setPoly((p) => (p.tool === tool ? p : { tool: null, pts: [], at: null })); setStroke(null); setHover(null) }, [tool])
  useEffect(() => { if (editPoints && (selected.length !== 1 || selected[0] !== editPoints || tool)) setEditPoints(null) }, [selected, tool, editPoints])   // eslint-disable-line react-hooks/exhaustive-deps

  const select = (b: Bounds) => elements.filter((e) => { const eb = bounds(e); return eb.x1 >= b.x0 && eb.x0 <= b.x1 && eb.y1 >= b.y0 && eb.y0 <= b.y1 })
  const openMenu = (ev: React.MouseEvent, ids: string[]) => {
    ev.preventDefault(); ev.stopPropagation()
    if (editing) (document.activeElement as HTMLElement | null)?.blur()
    const p = toPt(ev)
    setMenu({ x: ev.clientX, y: ev.clientY, ids, at: { x: p.x / U, y: p.y / U } })
  }
  useImperativeHandle(ref, () => ({
    paperMenu: (ev) => { if (!tool && svg.current) { onSelect([]); openMenu(ev, []) } },
    pointAt: (clientX, clientY) => { const p = toPt({ clientX, clientY }); return { x: p.x / U, y: p.y / U } },
    paperDown: (ev) => {
      if (ev.button !== 0 || tool || !svg.current) return
      focusPaper()
      const start = toPt(ev)
      let box: Bounds | null = null
      const move = (me: MouseEvent) => {
        const p = toPt(me)
        if (!box && Math.hypot(p.x - start.x, p.y - start.y) < 3 * px) return
        box = { x0: Math.min(start.x, p.x), y0: Math.min(start.y, p.y), x1: Math.max(start.x, p.x), y1: Math.max(start.y, p.y) }
        setMarquee(box)
      }
      const up = (me: MouseEvent) => {
        window.removeEventListener('mousemove', move); window.removeEventListener('mouseup', up)
        setMarquee(null)
        const hit = box ? [...new Set(select(box).flatMap((e) => withGroup(elements, e.id)))] : []
        onSelect(me.shiftKey ? [...new Set([...selected, ...hit])] : hit)
      }
      window.addEventListener('mousemove', move); window.addEventListener('mouseup', up)
    },
  }))

  const drawDown = (ev: React.MouseEvent) => {
    if (ev.button !== 0 || !tool) return
    ev.preventDefault(); ev.stopPropagation()
    if (editing) (document.activeElement as HTMLElement | null)?.blur()
    const s = toPt(ev)
    if (tool === 'polygon' || tool === 'spline') {
      const n = poly.pts.length, near = (a: Pt, b: Pt, d: number) => Math.hypot(a.x - b.x, a.y - b.y) < d * px
      if (n >= 3 && near(s, poly.pts[0], 9)) finishPoly(poly.pts, true)
      else if (!n || !near(s, poly.pts[n - 1], 4)) setPoly({ tool, pts: [...poly.pts, s], at: s })      // a double-click adds its point once
      return
    }
    if (tool === 'pen') {
      const pts: Pt[] = [s]
      setStroke(pts)
      const move = (me: MouseEvent) => { const p = toPt(me); const last = pts[pts.length - 1]; if (Math.hypot(p.x - last.x, p.y - last.y) >= 1.2 * px) { pts.push(p); setStroke([...pts]) } }
      const up = () => {
        window.removeEventListener('mousemove', move); window.removeEventListener('mouseup', up)
        setStroke(null)
        const el = newFreehand(pts.map((p) => ({ x: p.x / U, y: p.y / U })), 1.6 * px / U, style)
        if (el) { commitElements(layoutId, [...elementsOf(layoutId), el]); onSelect([el.id]) }          // the pen stays on for the next stroke
      }
      window.addEventListener('mousemove', move); window.addEventListener('mouseup', up)
      return
    }
    if (tool === 'text') {
      const t = newText(s.x / U, s.y / U, style)
      commitElements(layoutId, [...elementsOf(layoutId), t])
      onSelect([t.id]); setEditing(t.id); setTool(null)
      return
    }
    const kind = tool, liney = kind === 'line' || kind === 'arrow' || kind === 'curve' || kind === 'inhibit'
    const make = (p: Pt, shift: boolean) => {
      let q = p
      if (shift && liney) { const d = Math.hypot(p.x - s.x, p.y - s.y), a = Math.round(Math.atan2(p.y - s.y, p.x - s.x) / (Math.PI / 12)) * (Math.PI / 12); q = { x: s.x + d * Math.cos(a), y: s.y + d * Math.sin(a) } }
      else if (shift) { const d = Math.max(Math.abs(p.x - s.x), Math.abs(p.y - s.y)); q = { x: s.x + d * Math.sign(p.x - s.x || 1), y: s.y + d * Math.sign(p.y - s.y || 1) } }
      return newShape(kind as Exclude<ElementTool, null | 'text' | 'pen' | 'polygon' | 'spline'>, { x: s.x / U, y: s.y / U }, { x: q.x / U, y: q.y / U }, style)
    }
    // an arrow drawn from one object to another stays attached to both
    const startHit = liney ? attachable(s, ev, []) : null
    const joined = (p: Pt, me: MouseEvent) => {
      const el: any = make(p, me.shiftKey)
      const end = liney && !me.shiftKey ? attachable(p, me, []) : null
      const same = startHit && end && startHit.at.element === end.at.element && startHit.at.panel === end.at.panel
      if (startHit && !same) el.from = startHit.at
      if (end && !same) el.to = end.at
      setHover(same ? null : end?.t ?? null)
      return el as FigElement
    }
    const move = (me: MouseEvent) => setDraft(joined(toPt(me), me))
    const up = (me: MouseEvent) => {
      window.removeEventListener('mousemove', move); window.removeEventListener('mouseup', up)
      setDraft(null)
      const p = toPt(me)
      // a plain click gives a shape of a default size
      const el = Math.hypot(p.x - s.x, p.y - s.y) < 4 * px ? make(liney ? { x: s.x + 60, y: s.y } : kind === 'bracket' || kind === 'brace' ? { x: s.x + 10, y: s.y + 60 } : { x: s.x + 60, y: s.y + 40 }, false) : joined(p, me)
      setHover(null)
      commitElements(layoutId, [...elementsOf(layoutId), el])
      onSelect([el.id]); setTool(null)
    }
    window.addEventListener('mousemove', move); window.addEventListener('mouseup', up)
  }

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null
      if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable)) return
      if (document.querySelector('.modal-backdrop')) return
      const mod = e.metaKey || e.ctrlKey, k = e.key.toLowerCase()
      // undo and redo belong to the elements while the figure is shown and they have a history
      if (mod && k === 'z') { if (e.shiftKey ? canRedo(layoutId) : canUndo(layoutId)) { e.preventDefault(); if (e.shiftKey) redoElements(layoutId); else undoElements(layoutId) } return }
      if (mod && k === 'y') { if (canRedo(layoutId)) { e.preventDefault(); redoElements(layoutId) } return }
      if (e.key === 'Tab' && !mod && !e.altKey && elements.length) {
        // Tab walks through the elements (bottom to top; Shift: the other way) while the figure, not a control, has the focus
        const ae = document.activeElement, paper = svg.current?.parentElement
        if (ae && ae !== document.body && !(paper && paper.contains(ae))) return
        e.preventDefault()
        const stops = elements.filter((x, i) => !x.group || elements.findIndex((y) => y.group === x.group) === i)
        const at = stops.findIndex((x) => selected.includes(x.id) || (x.group && elements.some((y) => y.group === x.group && selected.includes(y.id))))
        const next = stops[(at < 0 ? (e.shiftKey ? stops.length - 1 : 0) : at + (e.shiftKey ? -1 : 1) + stops.length) % stops.length]
        onSelect(withGroup(elements, next.id)); focusPaper()
        return
      }
      if (mod && k === 'v') { if (hasClipboard()) { e.preventDefault(); onSelect(pasteElements(layoutId)) } return }
      if (mod && k === 'a') { if (elements.length) { e.preventDefault(); onSelect(elements.map((x) => x.id)) } return }
      if (poly.pts.length && (e.key === 'Enter' || e.key === 'Backspace' || e.key === 'Delete')) {
        e.preventDefault()
        if (e.key === 'Enter') finishPoly(poly.pts, tool === 'polygon')
        else setPoly({ tool, pts: poly.pts.slice(0, -1), at: poly.at })
        return
      }
      if (e.key === 'Escape') { if (editPoints) setEditPoints(null); else if (tool) setTool(null); else if (selected.length) onSelect([]); return }
      if (e.key === 'Enter' && !mod && selected.length === 1) { const one = elements.find((x) => x.id === selected[0]); if (one && isPath(one) && !one.locked) { e.preventDefault(); setEditPoints(editPoints ? null : one.id); return } }
      if (!selected.length) return
      const free = elements.filter((x) => selected.includes(x.id) && !x.locked).map((x) => x.id)
      if (mod && k === 'c') { copyElements(layoutId, selected); return }
      if (mod && k === 'x') { e.preventDefault(); copyElements(layoutId, selected); deleteElements(layoutId, free); onSelect([]); return }
      if (mod && k === 'd') { e.preventDefault(); onSelect(duplicateElements(layoutId, selected)); return }
      if (mod && k === 'g') { e.preventDefault(); groupElements(layoutId, selected, !e.shiftKey); return }
      if (mod) return
      if (e.key === 'Delete' || e.key === 'Backspace') { e.preventDefault(); deleteElements(layoutId, free); onSelect([]); return }
      if (e.key === ']') { reorderElements(layoutId, selected, 'forward'); return }
      if (e.key === '[') { reorderElements(layoutId, selected, 'backward'); return }
      const step = (e.shiftKey ? 10 : 1) / U
      const d = e.key === 'ArrowLeft' ? [-step, 0] : e.key === 'ArrowRight' ? [step, 0] : e.key === 'ArrowUp' ? [0, -step] : e.key === 'ArrowDown' ? [0, step] : null
      if (d && free.length) { e.preventDefault(); patchElements(layoutId, free, (x) => moved(detachFrom(x, free), d[0], d[1]), 'nudge') }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [layoutId, elements, selected, tool, poly, editPoints])   // eslint-disable-line react-hooks/exhaustive-deps

  const hs = 8 * px                                   // handle size
  const handle = (key: string, p: Pt, cursor: string, down: (ev: React.MouseEvent) => void, round = false) => round
    ? <circle key={key} className="el-handle" data-handle={key} cx={p.x} cy={p.y} r={hs * 0.6} strokeWidth={px * 1.2} style={{ cursor }} onMouseDown={down} />
    : <rect key={key} className="el-handle" data-handle={key} x={p.x - hs / 2} y={p.y - hs / 2} width={hs} height={hs} strokeWidth={px * 1.2} style={{ cursor }} onMouseDown={down} />
  const single = selected.length === 1
  const decorations = list.filter((e) => selected.includes(e.id)).map((e) => {
    if (isLine(e)) {
      const g = lineGeometry(e, U)
      return (
        <g key={e.id}>
          <path d={g.full} className="el-outline" strokeWidth={px} />
          {single && !e.locked && !tool && <>
            {handle('p0', g.p0, 'move', (ev) => dragEnd(ev, e, 0), true)}
            {handle('p1', g.p1, 'move', (ev) => dragEnd(ev, e, 1), true)}
            <rect className="el-handle bend" data-handle="bend" x={g.apex.x - hs / 2} y={g.apex.y - hs / 2} width={hs} height={hs} strokeWidth={px * 1.2} transform={`rotate(45 ${g.apex.x} ${g.apex.y})`} style={{ cursor: 'grab' }} onMouseDown={(ev) => dragBend(ev, e)}><title>Drag to bend the line</title></rect>
          </>}
        </g>
      )
    }
    if (isPath(e) && editPoints === e.id && !e.locked && !tool) {
      const c = { x: (e.x + e.w / 2) * U, y: (e.y + e.h / 2) * U }
      const pts = pathPoints(e, U), at = pts.map((p) => rotatePoint(p, c, e.rotation ?? 0))
      const mids = pts.length <= 60 ? pathSegments(pts, !!e.smooth, !!e.closed).slice(1).filter((s) => s.c !== 'Z') : []
      const middle = mids.map((s, i) => {
        const a = pts[i], b = pts[(i + 1) % pts.length]
        const m = s.c === 'C' ? { x: (a.x + 3 * s.p[0].x + 3 * s.p[1].x + b.x) / 8, y: (a.y + 3 * s.p[0].y + 3 * s.p[1].y + b.y) / 8 } : { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }
        return rotatePoint(m, c, e.rotation ?? 0)
      })
      if (e.closed && !e.smooth && pts.length <= 60) middle.push(rotatePoint({ x: (pts[pts.length - 1].x + pts[0].x) / 2, y: (pts[pts.length - 1].y + pts[0].y) / 2 }, c, e.rotation ?? 0))
      return (
        <g key={e.id} data-testid="el-points">
          {middle.map((p, i) => <circle key={`m${i}`} className="el-handle mid" data-handle={`m${i}`} cx={p.x} cy={p.y} r={hs * 0.35} strokeWidth={px} style={{ cursor: 'copy' }} onMouseDown={(ev) => dragPoint(ev, e, i + 1, true)}><title>Drag to add a point here</title></circle>)}
          {at.map((p, i) => <circle key={`v${i}`} className="el-handle" data-handle={`v${i}`} cx={p.x} cy={p.y} r={hs * 0.55} strokeWidth={px * 1.2} style={{ cursor: 'move' }} onMouseDown={(ev) => dragPoint(ev, e, i)}
            onDoubleClick={(ev) => { ev.stopPropagation(); removePoint(e, i) }}><title>Drag to move the point, double-click to remove it</title></circle>)}
        </g>
      )
    }
    const b = elementBox(e, U, lib), c = elementPivot(e, U, lib), rot = rotation(e)
    const pad = 2 * px, x0 = b.x - pad, y0 = b.y - pad, w = b.w + 2 * pad, h = b.h + 2 * pad
    const corners = e.kind === 'text' ? [[-1, 0], [1, 0]] : isBox(e) ? [[-1, -1], [0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0]] : [[-1, -1], [1, -1], [1, 1], [-1, 1]]
    const cur = (hx: number, hy: number) => (hx && hy ? (hx * hy > 0 ? 'nwse-resize' : 'nesw-resize') : hx ? 'ew-resize' : 'ns-resize')
    return (
      <g key={e.id} transform={rot ? `rotate(${rot} ${c.x} ${c.y})` : undefined}>
        <rect className={`el-outline ${e.locked ? 'locked' : ''}`} x={x0} y={y0} width={w} height={h} strokeWidth={px} />
        {single && !e.locked && !tool && editing !== e.id && <>
          {corners.map(([hx, hy]) => handle(`r${hx}${hy}`, { x: b.x + b.w / 2 + hx * b.w / 2, y: b.y + b.h / 2 + hy * b.h / 2 }, cur(hx, hy), (ev) => (e.kind === 'text' ? resizeText(ev, e, hx) : resize(ev, e, hx, hy))))}
          <line className="el-outline" x1={b.x + b.w / 2} y1={y0} x2={b.x + b.w / 2} y2={y0 - 16 * px} strokeWidth={px} />
          <circle className="el-handle rotate" data-handle="rotate" cx={b.x + b.w / 2} cy={y0 - 16 * px} r={hs * 0.6} strokeWidth={px * 1.2} style={{ cursor: 'grab' }} onMouseDown={(ev) => turn(ev, e)}><title>Drag to turn (Shift: steps of 15°)</title></circle>
        </>}
      </g>
    )
  })

  // several elements selected: one box around them, with corner handles that scale and a handle that turns them all
  const free = list.filter((e) => selected.includes(e.id) && !e.locked)
  let groupBox: JSX.Element | null = null
  if (selected.length > 1 && free.length && !tool && !editing) {
    const g = unionBounds(free.map(bounds)), pad = 5 * px
    const x0 = g.x0 - pad, y0 = g.y0 - pad, x1 = g.x1 + pad, y1 = g.y1 + pad, mx = (x0 + x1) / 2
    groupBox = (
      <g data-testid="el-group-box">
        <rect className="el-outline group" x={x0} y={y0} width={x1 - x0} height={y1 - y0} strokeWidth={px} strokeDasharray={`${4 * px} ${3 * px}`} />
        {[[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([hx, hy]) => (
          <rect key={`g${hx}${hy}`} className="el-handle" data-handle={`g${hx}${hy}`} x={(hx < 0 ? x0 : x1) - hs / 2} y={(hy < 0 ? y0 : y1) - hs / 2} width={hs} height={hs} strokeWidth={px * 1.2}
            style={{ cursor: hx * hy > 0 ? 'nwse-resize' : 'nesw-resize' }} onMouseDown={(ev) => groupResize(ev, hx, hy)}><title>Drag to scale the selection (Shift: text sizes too)</title></rect>
        ))}
        <line className="el-outline" x1={mx} y1={y0} x2={mx} y2={y0 - 16 * px} strokeWidth={px} />
        <circle className="el-handle rotate" data-handle="group-rotate" cx={mx} cy={y0 - 16 * px} r={hs * 0.6} strokeWidth={px * 1.2} style={{ cursor: 'grab' }} onMouseDown={groupTurn}><title>Drag to turn the selection about its middle (Shift: steps of 15°)</title></circle>
      </g>
    )
  }

  const menuItems = (): MenuEntry[] => {
    if (!menu) return []
    const ids = menu.ids, sel = elements.filter((e) => ids.includes(e.id))
    const paste: MenuEntry = { label: 'Paste', icon: 'copy', hint: 'Ctrl/⌘ V', disabled: !hasClipboard(), onClick: () => onSelect(pasteElements(layoutId)) }
    if (!sel.length) return [
      { label: 'Add text here', icon: 'plus', onClick: () => { const t = newText(menu.at.x, menu.at.y, style); commitElements(layoutId, [...elementsOf(layoutId), t]); onSelect([t.id]); setEditing(t.id) } },
      paste,
      { label: 'Select all', hint: 'Ctrl/⌘ A', disabled: !elements.length, onClick: () => onSelect(elements.map((e) => e.id)) },
    ]
    const unlocked = sel.filter((e) => !e.locked).map((e) => e.id), locked = sel.every((e) => e.locked)
    const grouped = sel.length > 1 && !!sel[0].group && sel.every((e) => e.group === sel[0].group)
    const one = sel.length === 1 ? sel[0] : null
    return [
      ...(one?.kind === 'text' && !one.locked ? [{ label: 'Edit text', icon: 'edit', hint: 'double-click', onClick: () => { onSelect([one.id]); setEditing(one.id) } }] : []),
      { label: 'Duplicate', icon: 'copy', hint: 'Ctrl/⌘ D', onClick: () => onSelect(duplicateElements(layoutId, ids)) },
      { label: 'Copy', hint: 'Ctrl/⌘ C', onClick: () => { copyElements(layoutId, ids) } },
      { label: 'Cut', hint: 'Ctrl/⌘ X', disabled: !unlocked.length, onClick: () => { copyElements(layoutId, ids); deleteElements(layoutId, unlocked); onSelect([]) } },
      paste,
      { divider: true },
      { label: 'Bring to front', onClick: () => reorderElements(layoutId, ids, 'front') },
      { label: 'Bring forward', hint: ']', onClick: () => reorderElements(layoutId, ids, 'forward') },
      { label: 'Send backward', hint: '[', onClick: () => reorderElements(layoutId, ids, 'backward') },
      { label: 'Send to back', onClick: () => reorderElements(layoutId, ids, 'back') },
      { divider: true },
      { label: 'Flip horizontally', disabled: !unlocked.length, onClick: () => flipElements(layoutId, ids, 'h', U, lib) },
      { label: 'Flip vertically', disabled: !unlocked.length, onClick: () => flipElements(layoutId, ids, 'v', U, lib) },
      ...(sel.length > 1 ? [{ label: grouped ? 'Ungroup' : 'Group', hint: grouped ? 'Ctrl/⌘ Shift G' : 'Ctrl/⌘ G', onClick: () => groupElements(layoutId, ids, !grouped) }] : []),
      { label: locked ? 'Unlock' : 'Lock', onClick: () => patchElements(layoutId, ids, (e) => ({ ...e, locked: !locked } as FigElement)) },
      { divider: true },
      { label: 'Delete', icon: 'trash', danger: true, hint: 'Del', disabled: !unlocked.length, onClick: () => { deleteElements(layoutId, unlocked); onSelect([]) } },
    ]
  }

  const edited = editing ? elements.find((e): e is TextElement => e.id === editing && e.kind === 'text') : undefined
  return (
    <>
      <svg ref={svg} className={`el-layer ${tool ? 'drawing' : ''}`} viewBox={`0 0 ${W} ${H}`} data-testid="element-layer">
        {list.map((e) => (
          <g key={e.id} className={`el ${e.locked ? 'locked' : ''}`} data-el={e.id} data-kind={e.kind === 'shape' ? e.shape : e.kind} style={{ opacity: editing === e.id ? 0.15 : undefined }}
            onMouseDown={(ev) => downOn(ev, e)} onContextMenu={(ev) => { if (tool) return; const ids = selected.includes(e.id) ? selected : withGroup(elements, e.id); if (ids !== selected) onSelect(ids); openMenu(ev, ids) }}
            onDoubleClick={(ev) => { if (e.kind === 'text' && !e.locked && !tool) { ev.stopPropagation(); onSelect([e.id]); setEditing(e.id) } else if (isPath(e) && !e.locked && !tool) { ev.stopPropagation(); onSelect([e.id]); setEditPoints(e.id) } }}>
            <ElementShape e={e} U={U} lib={lib} hit={10 * px} />
          </g>
        ))}
        {draft && <g opacity={0.7}><ElementShape e={resolveConnectors([...elements, draft], U, lib, panels).slice(-1)[0]} U={U} lib={lib} hit={0} /></g>}
        {tool && <rect className="el-draw" x={0} y={0} width={W} height={H} fill="transparent" onMouseDown={drawDown}
          onMouseMove={(ev) => { if (poly.pts.length) setPoly({ tool, pts: poly.pts, at: toPt(ev) }); else if ((tool === 'line' || tool === 'arrow' || tool === 'curve' || tool === 'inhibit') && !draft) setHover(attachable(toPt(ev), ev, [])?.t ?? null) }}
          onDoubleClick={(ev) => { ev.stopPropagation(); if (poly.pts.length >= 2) finishPoly(poly.pts, tool === 'polygon') }} />}
        {stroke && <polyline points={stroke.map((p) => `${p.x},${p.y}`).join(' ')} fill="none" stroke={style.stroke} strokeWidth={style.width} strokeLinecap="round" strokeLinejoin="round" pointerEvents="none" />}
        {poly.pts.length > 0 && <g pointerEvents="none" data-testid="el-poly-draft">
          <path d={pathData(pathSegments(poly.at ? [...poly.pts, poly.at] : poly.pts, tool === 'spline', false))} fill="none" stroke={style.stroke} strokeWidth={style.width} />
          {poly.pts.map((p, i) => <circle key={i} className="el-handle" style={{ pointerEvents: 'none' }} cx={p.x} cy={p.y} r={(i === 0 ? 5 : 3) * px} strokeWidth={px} />)}
        </g>}
        {hover && <g pointerEvents="none" data-testid="el-attach">
          <rect className="el-attach" x={hover.c.x - hover.w / 2} y={hover.c.y - hover.h / 2} width={hover.w} height={hover.h} transform={hover.rot ? `rotate(${hover.rot} ${hover.c.x} ${hover.c.y})` : undefined} strokeWidth={1.5 * px} />
          {SIDES.map((s) => { const p = sidePoint(hover, s, 0); return <circle key={s} className="el-attach-dot" cx={p.x} cy={p.y} r={3.5 * px} strokeWidth={px} /> })}
        </g>}
        {decorations}
        {groupBox}
        {guides.gx.map((x) => <line key={`gx${x}`} className="el-guide" x1={x} y1={0} x2={x} y2={H} strokeWidth={px} />)}
        {guides.gy.map((y) => <line key={`gy${y}`} className="el-guide" x1={0} y1={y} x2={W} y2={y} strokeWidth={px} />)}
        {marquee && <rect className="el-marquee" x={marquee.x0} y={marquee.y0} width={marquee.x1 - marquee.x0} height={marquee.y1 - marquee.y0} strokeWidth={px} />}
      </svg>
      {menu && <Menu at={{ x: menu.x, y: menu.y }} items={menuItems()} onClose={() => setMenu(null)} />}
      {edited && <TextEdit key={edited.id} el={edited} U={U} ptPx={ptPx} onDone={(text) => {
        setEditing(null)
        if (!text.trim()) { deleteElements(layoutId, [edited.id]); onSelect([]) }
        else if (text !== edited.text) patchElements(layoutId, [edited.id], (x) => ({ ...x, text } as FigElement))
      }} />}
    </>
  )
})

/** Typing a text element in place. Enter makes a new line; Esc or a click elsewhere finishes. */
function TextEdit({ el, U, ptPx, onDone }: { el: TextElement; U: number; ptPx: number; onDone: (text: string) => void }) {
  const [text, setText] = useState(el.text)
  const ref = useRef<HTMLTextAreaElement>(null)
  const done = useRef(false)
  useEffect(() => { ref.current?.focus(); ref.current?.select() }, [])
  const L = textLayout({ ...el, text: text || ' ' }, U)
  const wraps = wrapWidth(el, U) !== null
  const width = wraps ? L.box.w : Math.max(L.box.w + el.size * 2.5, el.size * 6)
  const left = el.align === 'center' ? L.pivot.x - width / 2 : el.align === 'right' ? L.box.x + L.box.w - width : L.box.x
  const finish = () => { if (!done.current) { done.current = true; onDone(text) } }
  return (
    <textarea ref={ref} className="el-edit" data-testid="element-edit" value={text} spellCheck={false} rows={wraps ? L.lines.length : text.split('\n').length}
      style={{ whiteSpace: wraps ? 'pre-wrap' : undefined, left: left * ptPx, top: L.box.y * ptPx, width: width * ptPx, fontSize: el.size * ptPx, lineHeight: el.line_spacing || 1.2, fontFamily: `"${el.font}", ${genericFamily(el.font)}`,
        fontWeight: el.bold ? 700 : 400, fontStyle: el.italic ? 'italic' : 'normal', color: el.color, textAlign: el.align }}
      onChange={(e) => setText(e.target.value)} onBlur={finish} onMouseDown={(e) => e.stopPropagation()} onDoubleClick={(e) => e.stopPropagation()}
      onKeyDown={(e) => { if (e.key === 'Escape' || (e.key === 'Enter' && (e.metaKey || e.ctrlKey))) { e.preventDefault(); finish() } }} />
  )
}
