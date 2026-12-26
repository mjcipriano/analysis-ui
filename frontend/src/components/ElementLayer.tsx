import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react'
import {
  boxPath, commitElements, copyElements, dashArray, deleteElements, duplicateElements, elementBounds, elementBox, elementPivot, elementsOf, ensureFont, genericFamily, groupElements,
  hasClipboard, isBox, isLine, lineGeometry, moved, newShape, newText, pasteElements, patchElements, redoElements, reorderElements, rotatePoint, rotation, snapMove, textLayout,
  undoElements, unionBounds, useFonts, withGroup, iconMarkup, type Bounds, type Box, type ElementStyle, type ElementTool, type IconLibrary, type Pt,
} from '../elements'
import type { BoxElement, FigElement, LineElement, TextElement } from '../types'

export interface LayerHandle {
  /** a press on the page outside every element: starts a selection rectangle */
  paperDown: (e: React.MouseEvent) => void
  /** client coordinates → units of the page width */
  pointAt: (clientX: number, clientY: number) => Pt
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
  style: ElementStyle
  lib: IconLibrary | null
}

const r5 = (v: number) => Math.round(v * 100000) / 100000

/** One element drawn as SVG in page points — the same drawing the server makes for exports. */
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
        {e.kind === 'image' ? <image href={e.preview ?? e.src} width={w0} height={h0} preserveAspectRatio="none" />
          : def ? <g dangerouslySetInnerHTML={{ __html: iconMarkup(def, e.colors) }} /> : <rect width={w0} height={h0} fill="#eee" stroke="#bbb" strokeDasharray="3 3" />}
        <rect width={w0} height={h0} fill="transparent" pointerEvents="all" />
      </g>
    )
  }
  const dash = dashArray(e.dash, e.width)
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
export const ElementLayer = forwardRef<LayerHandle, Props>(function ElementLayer({ layoutId, elements, W, H, ptPx, tool, setTool, selected, onSelect, editing, setEditing, snap, panelRects, style, lib }, ref) {
  const svg = useRef<SVGSVGElement>(null)
  const [live, setLive] = useState<FigElement[] | null>(null)
  const [guides, setGuides] = useState<{ gx: number[]; gy: number[] }>({ gx: [], gy: [] })
  const [marquee, setMarquee] = useState<Bounds | null>(null)
  const [draft, setDraft] = useState<FigElement | null>(null)
  const { version } = useFonts()
  void version                                    // text is measured again once a font file has loaded
  const U = W, px = 1 / ptPx                      // px: one screen pixel in points
  const list = live ?? elements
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
      setLive(null); setGuides({ gx: [], gy: [] })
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
    const movers = elements.filter((x) => ids.includes(x.id) && !x.locked)
    if (!movers.length) { ev.stopPropagation(); return }
    const start = toPt(ev), b0 = unionBounds(movers.map(bounds)), lines = snapLines(ids)
    track(ev, (p, me) => {
      let dx = p.x - start.x, dy = p.y - start.y
      if (me.shiftKey) { if (Math.abs(dx) > Math.abs(dy)) dy = 0; else dx = 0 }
      if (snap && !me.altKey) {
        const s = snapMove({ x0: b0.x0 + dx, y0: b0.y0 + dy, x1: b0.x1 + dx, y1: b0.y1 + dy }, lines.xs, lines.ys, 5 * px)
        dx += s.dx; dy += s.dy
        setGuides({ gx: s.gx, gy: s.gy })
      } else setGuides({ gx: [], gy: [] })
      return elements.map((x) => (movers.includes(x) ? moved(x, dx / U, dy / U) : x))
    })
  }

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
  const turn = (ev: React.MouseEvent, el: FigElement) => {
    const c = elementPivot(el, U, lib)
    track(ev, (p, me) => {
      let a = Math.atan2(p.y - c.y, p.x - c.x) * 180 / Math.PI + 90
      if (me.shiftKey) a = Math.round(a / 15) * 15
      return replace(el, { rotation: Math.round((((a % 360) + 360) % 360) * 10) / 10 })
    })
  }
  const dragEnd = (ev: React.MouseEvent, el: LineElement, which: 0 | 1) => {
    const lines = snapLines([el.id])
    track(ev, (p, me) => {
      const other = which ? { x: el.x * U, y: el.y * U } : { x: el.x2 * U, y: el.y2 * U }
      let q = p
      if (me.shiftKey) {
        const d = Math.hypot(p.x - other.x, p.y - other.y), a = Math.round(Math.atan2(p.y - other.y, p.x - other.x) / (Math.PI / 12)) * (Math.PI / 12)
        q = { x: other.x + d * Math.cos(a), y: other.y + d * Math.sin(a) }
      } else if (snap && !me.altKey) {
        const s = snapMove({ x0: p.x, y0: p.y, x1: p.x, y1: p.y }, lines.xs, lines.ys, 5 * px)
        q = { x: p.x + s.dx, y: p.y + s.dy }
        setGuides({ gx: s.gx, gy: s.gy })
      }
      return replace(el, which ? { x2: r5(q.x / U), y2: r5(q.y / U) } : { x: r5(q.x / U), y: r5(q.y / U) })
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

  const select = (b: Bounds) => elements.filter((e) => { const eb = bounds(e); return eb.x1 >= b.x0 && eb.x0 <= b.x1 && eb.y1 >= b.y0 && eb.y0 <= b.y1 })
  useImperativeHandle(ref, () => ({
    pointAt: (clientX, clientY) => { const p = toPt({ clientX, clientY }); return { x: p.x / U, y: p.y / U } },
    paperDown: (ev) => {
      if (ev.button !== 0 || tool || !svg.current) return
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
      return newShape(kind, { x: s.x / U, y: s.y / U }, { x: q.x / U, y: q.y / U }, style)
    }
    const move = (me: MouseEvent) => setDraft(make(toPt(me), me.shiftKey))
    const up = (me: MouseEvent) => {
      window.removeEventListener('mousemove', move); window.removeEventListener('mouseup', up)
      setDraft(null)
      const p = toPt(me)
      // a plain click gives a shape of a default size
      const el = Math.hypot(p.x - s.x, p.y - s.y) < 4 * px ? make(liney ? { x: s.x + 60, y: s.y } : kind === 'bracket' || kind === 'brace' ? { x: s.x + 10, y: s.y + 60 } : { x: s.x + 60, y: s.y + 40 }, false) : make(p, me.shiftKey)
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
      if (mod && k === 'z') { e.preventDefault(); if (e.shiftKey) redoElements(layoutId); else undoElements(layoutId); return }
      if (mod && k === 'y') { e.preventDefault(); redoElements(layoutId); return }
      if (mod && k === 'v') { if (hasClipboard()) { e.preventDefault(); onSelect(pasteElements(layoutId)) } return }
      if (mod && k === 'a') { if (elements.length) { e.preventDefault(); onSelect(elements.map((x) => x.id)) } return }
      if (e.key === 'Escape') { if (tool) setTool(null); else if (selected.length) onSelect([]); return }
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
      if (d && free.length) { e.preventDefault(); patchElements(layoutId, free, (x) => moved(x, d[0], d[1]), 'nudge') }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [layoutId, elements, selected, tool])   // eslint-disable-line react-hooks/exhaustive-deps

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
    const b = elementBox(e, U, lib), c = elementPivot(e, U, lib), rot = rotation(e)
    const pad = 2 * px, x0 = b.x - pad, y0 = b.y - pad, w = b.w + 2 * pad, h = b.h + 2 * pad
    const corners = e.kind === 'text' ? [] : isBox(e) ? [[-1, -1], [0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0]] : [[-1, -1], [1, -1], [1, 1], [-1, 1]]
    const cur = (hx: number, hy: number) => (hx && hy ? (hx * hy > 0 ? 'nwse-resize' : 'nesw-resize') : hx ? 'ew-resize' : 'ns-resize')
    return (
      <g key={e.id} transform={rot ? `rotate(${rot} ${c.x} ${c.y})` : undefined}>
        <rect className={`el-outline ${e.locked ? 'locked' : ''}`} x={x0} y={y0} width={w} height={h} strokeWidth={px} />
        {single && !e.locked && !tool && editing !== e.id && <>
          {corners.map(([hx, hy]) => handle(`r${hx}${hy}`, { x: b.x + b.w / 2 + hx * b.w / 2, y: b.y + b.h / 2 + hy * b.h / 2 }, cur(hx, hy), (ev) => resize(ev, e, hx, hy)))}
          <line className="el-outline" x1={b.x + b.w / 2} y1={y0} x2={b.x + b.w / 2} y2={y0 - 16 * px} strokeWidth={px} />
          <circle className="el-handle rotate" data-handle="rotate" cx={b.x + b.w / 2} cy={y0 - 16 * px} r={hs * 0.6} strokeWidth={px * 1.2} style={{ cursor: 'grab' }} onMouseDown={(ev) => turn(ev, e)}><title>Drag to turn (Shift: steps of 15°)</title></circle>
        </>}
      </g>
    )
  })

  const edited = editing ? elements.find((e): e is TextElement => e.id === editing && e.kind === 'text') : undefined
  return (
    <>
      <svg ref={svg} className={`el-layer ${tool ? 'drawing' : ''}`} viewBox={`0 0 ${W} ${H}`} data-testid="element-layer">
        {list.map((e) => (
          <g key={e.id} className={`el ${e.locked ? 'locked' : ''}`} data-el={e.id} data-kind={e.kind === 'shape' ? e.shape : e.kind} style={{ opacity: editing === e.id ? 0.15 : undefined }}
            onMouseDown={(ev) => downOn(ev, e)} onDoubleClick={(ev) => { if (e.kind === 'text' && !e.locked && !tool) { ev.stopPropagation(); onSelect([e.id]); setEditing(e.id) } }}>
            <ElementShape e={e} U={U} lib={lib} hit={10 * px} />
          </g>
        ))}
        {draft && <g opacity={0.7}><ElementShape e={draft} U={U} lib={lib} hit={0} /></g>}
        {tool && <rect className="el-draw" x={0} y={0} width={W} height={H} fill="transparent" onMouseDown={drawDown} />}
        {decorations}
        {guides.gx.map((x) => <line key={`gx${x}`} className="el-guide" x1={x} y1={0} x2={x} y2={H} strokeWidth={px} />)}
        {guides.gy.map((y) => <line key={`gy${y}`} className="el-guide" x1={0} y1={y} x2={W} y2={y} strokeWidth={px} />)}
        {marquee && <rect className="el-marquee" x={marquee.x0} y={marquee.y0} width={marquee.x1 - marquee.x0} height={marquee.y1 - marquee.y0} strokeWidth={px} />}
      </svg>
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
  const width = Math.max(L.box.w + el.size * 2.5, el.size * 6)
  const left = el.align === 'center' ? L.pivot.x - width / 2 : el.align === 'right' ? L.box.x + L.box.w - width : L.box.x
  const finish = () => { if (!done.current) { done.current = true; onDone(text) } }
  return (
    <textarea ref={ref} className="el-edit" data-testid="element-edit" value={text} spellCheck={false} rows={text.split('\n').length}
      style={{ left: left * ptPx, top: L.box.y * ptPx, width: width * ptPx, fontSize: el.size * ptPx, lineHeight: el.line_spacing || 1.2, fontFamily: `"${el.font}", ${genericFamily(el.font)}`,
        fontWeight: el.bold ? 700 : 400, fontStyle: el.italic ? 'italic' : 'normal', color: el.color, textAlign: el.align }}
      onChange={(e) => setText(e.target.value)} onBlur={finish} onMouseDown={(e) => e.stopPropagation()} onDoubleClick={(e) => e.stopPropagation()}
      onKeyDown={(e) => { if (e.key === 'Escape' || (e.key === 'Enter' && (e.metaKey || e.ctrlKey))) { e.preventDefault(); finish() } }} />
  )
}
