import { useEffect, useRef, useState } from 'react'
import { textWidthPt, type PictureFrame } from '../figure'
import type { ImageAnnotation, ImagePanel } from '../types'

export type ImageTool = null | ImageAnnotation['kind']

export interface AnnoStyle { color: string; width: number; size: number; headSize: number }

interface Props {
  panel: ImagePanel
  /** where the picture is on the page and which part of it is visible (from the composed preview) */
  frame: PictureFrame
  /** screen pixels per point of the page */
  ptPx: number
  tool: ImageTool
  selected: number | null
  onSelect: (i: number | null) => void
  onChange: (patch: Partial<ImagePanel>) => void
  onToolDone: () => void
  /** look of a newly drawn annotation */
  style: AnnoStyle
}

type Pt = { x: number; y: number }
type Live = Pick<ImagePanel, 'annotations' | 'markers' | 'lanes'>
const clamp = (v: number) => Math.min(1, Math.max(0, v))
const round = (v: number) => Math.round(v * 10000) / 10000

/**
 * The handles for everything drawn on the picture of an image panel: arrows, arrowheads, lines, text,
 * rectangles and ellipses, plus the positions of molecular-weight markers and the bounds of the lane labels.
 * The server draws them; this layer (the same interaction model as the annotation layer of a graph) places,
 * selects, moves, resizes and deletes them. It covers the picture's frame; stored positions are fractions of
 * the whole image, so they are converted through the visible part of the picture.
 */
export function ImageAnnoLayer({ panel, frame, ptPx, tool, selected, onSelect, onChange, onToolDone, style }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  const [local, setLocal] = useState<Partial<Live> | null>(null)       // live copy while dragging
  const [editing, setEditing] = useState<number | null>(null)
  const [draft, setDraft] = useState<{ a: Pt; b: Pt } | null>(null)
  const [guide, setGuide] = useState<'markers' | 'lanes' | null>(null)
  const items = panel.annotations ?? []
  const live: Live = { annotations: items, markers: panel.markers, lanes: panel.lanes, ...local }
  const list = live.annotations ?? []

  // image fraction <-> fraction of the frame
  const fx = (u: number) => (u * panel.origWidth - frame.sx) / frame.sw
  const fy = (v: number) => (v * panel.origHeight - frame.sy) / frame.sh
  const pct = (v: number) => `${v * 100}%`
  const at = (e: { clientX: number; clientY: number }): Pt => {
    const r = ref.current!.getBoundingClientRect()
    return {
      x: round(clamp((frame.sx + ((e.clientX - r.left) / r.width) * frame.sw) / panel.origWidth)),
      y: round(clamp((frame.sy + ((e.clientY - r.top) / r.height) * frame.sh) / panel.origHeight)),
    }
  }

  useEffect(() => {
    if (editing !== null) return
    const key = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return
      if (selected !== null && (e.key === 'Delete' || e.key === 'Backspace')) { e.preventDefault(); onChange({ annotations: items.filter((_, i) => i !== selected) }); onSelect(null) }
      if (e.key === 'Escape') { if (tool) onToolDone(); else onSelect(null) }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [selected, editing, items, tool])   // eslint-disable-line react-hooks/exhaustive-deps

  /** Drag helper: `apply` gets the pointer position and its movement since the start (image fractions). */
  const drag = (e: React.MouseEvent, apply: (p: Pt, d: Pt) => Partial<Live>, what: 'markers' | 'lanes' | null = null) => {
    if (tool) return
    e.preventDefault(); e.stopPropagation()
    const start = at(e)
    let latest: Partial<Live> | null = null
    setGuide(what)
    const move = (ev: MouseEvent) => { const p = at(ev); latest = apply(p, { x: p.x - start.x, y: p.y - start.y }); setLocal(latest) }
    const up = () => {
      window.removeEventListener('mousemove', move); window.removeEventListener('mouseup', up)
      if (latest) onChange(latest)
      setLocal(null); setGuide(null)
    }
    window.addEventListener('mousemove', move); window.addEventListener('mouseup', up)
  }
  const dragAnno = (e: React.MouseEvent, i: number, apply: (a: ImageAnnotation, p: Pt, d: Pt) => ImageAnnotation) => {
    if (tool) return
    onSelect(i)
    const original = items[i]
    drag(e, (p, d) => ({ annotations: items.map((a, j) => (j === i ? apply(original, p, d) : a)) }))
  }
  /** move a whole annotation without pushing any of its points off the image */
  const shift = (a: ImageAnnotation, d: Pt): ImageAnnotation => {
    if (a.kind === 'text') return { ...a, x: round(clamp(a.x + d.x)), y: round(clamp(a.y + d.y)) }
    const dx = Math.min(Math.max(d.x, -Math.min(a.x, a.x2)), 1 - Math.max(a.x, a.x2))
    const dy = Math.min(Math.max(d.y, -Math.min(a.y, a.y2)), 1 - Math.max(a.y, a.y2))
    return { ...a, x: round(a.x + dx), y: round(a.y + dy), x2: round(a.x2 + dx), y2: round(a.y2 + dy) }
  }

  const make = (kind: Exclude<ImageTool, null | 'text'>, a: Pt, b: Pt): ImageAnnotation =>
    kind === 'arrowhead' ? { kind, x: a.x, y: a.y, x2: b.x, y2: b.y, color: style.color, size: style.headSize }
      : { kind, x: a.x, y: a.y, x2: b.x, y2: b.y, color: style.color, width: style.width }

  const onLayerDown = (e: React.MouseEvent) => {
    if (e.button !== 0) return
    if (!tool) { onSelect(null); return }
    e.preventDefault(); e.stopPropagation()
    const s = at(e)
    if (tool === 'text') {
      onChange({ annotations: [...items, { kind: 'text', x: s.x, y: s.y, text: 'Text', size: style.size, color: style.color, bold: true, align: 'center' }] })
      onSelect(items.length); setEditing(items.length); onToolDone()
      return
    }
    const kind = tool
    const x0 = e.clientX, y0 = e.clientY
    setDraft({ a: s, b: s })
    const move = (ev: MouseEvent) => setDraft({ a: s, b: at(ev) })
    const up = (ev: MouseEvent) => {
      window.removeEventListener('mousemove', move); window.removeEventListener('mouseup', up)
      setDraft(null)
      const p = at(ev)
      const far = Math.hypot(ev.clientX - x0, ev.clientY - y0) > 5
      if (far) onChange({ annotations: [...items, make(kind, s, p)] })
      else if (kind === 'arrowhead') {       // a click: the tip goes here, pointing down and to the right
        const r = ref.current!.getBoundingClientRect()
        const back = { x: round(clamp(s.x - (30 / r.width) * frame.sw / panel.origWidth)), y: round(clamp(s.y - (30 / r.height) * frame.sh / panel.origHeight)) }
        onChange({ annotations: [...items, make(kind, back, s)] })
      }
      if (far || kind === 'arrowhead') onSelect(items.length)
      onToolDone()
    }
    window.addEventListener('mousemove', move); window.addEventListener('mouseup', up)
  }

  const shape = (kind: string, a: Pt, b: Pt, props: Record<string, any>, key?: number | string) => {
    if (kind === 'rect') return <rect key={key} x={pct(fx(Math.min(a.x, b.x)))} y={pct(fy(Math.min(a.y, b.y)))} width={pct(Math.abs(fx(b.x) - fx(a.x)))} height={pct(Math.abs(fy(b.y) - fy(a.y)))} fill="none" {...props} />
    if (kind === 'ellipse') return <ellipse key={key} cx={pct(fx((a.x + b.x) / 2))} cy={pct(fy((a.y + b.y) / 2))} rx={pct(Math.abs(fx(b.x) - fx(a.x)) / 2)} ry={pct(Math.abs(fy(b.y) - fy(a.y)) / 2)} fill="none" {...props} />
    return <line key={key} x1={pct(fx(a.x))} y1={pct(fy(a.y))} x2={pct(fx(b.x))} y2={pct(fy(b.y))} {...props} />
  }

  const m = live.markers, l = live.lanes
  const laneX = l && l.labels.length ? l.labels.map((_, i) => l.left + (i + 0.5) * (l.right - l.left) / l.labels.length) : []
  return (
    <div ref={ref} className={`anno-layer image-anno ${tool ? 'placing' : ''}`} data-testid="image-anno-layer" onMouseDown={onLayerDown}>
      <svg className="anno-svg" width="100%" height="100%" style={{ overflow: 'visible' }}>
        {list.map((a, i) => a.kind === 'text' ? null : (
          <g key={i}>
            {(selected === i || (local && local.annotations)) && shape(a.kind, a, { x: a.x2, y: a.y2 }, { className: 'anno-guide' })}
            {!tool && shape(a.kind, a, { x: a.x2, y: a.y2 }, {
              className: 'anno-hit', 'data-anno': i, stroke: 'transparent', strokeWidth: 12, pointerEvents: 'stroke',
              onMouseDown: (e: React.MouseEvent) => dragAnno(e, i, (o, _p, d) => shift(o, d)),
            })}
          </g>
        ))}
        {draft && tool && tool !== 'text' && shape(tool, draft.a, draft.b, { className: 'anno-guide draft' })}
        {guide === 'markers' && m && m.labels.map((it, i) => <line key={i} x1="0%" x2="100%" y1={pct(fy(it.y))} y2={pct(fy(it.y))} className="anno-guide thin" />)}
        {guide === 'lanes' && l && <>
          {[l.left, l.right].map((u, i) => <line key={i} y1="0%" y2="100%" x1={pct(fx(u))} x2={pct(fx(u))} className="anno-guide" />)}
          {laneX.map((u, i) => <line key={`c${i}`} y1="0%" y2="8%" x1={pct(fx(u))} x2={pct(fx(u))} className="anno-guide thin" />)}
        </>}
      </svg>
      {list.map((a, i) => {
        if (a.kind === 'text') {
          if (editing === i) {
            return (
              <input key={i} className="anno-edit" autoFocus defaultValue={a.text} style={{ left: pct(fx(a.x)), top: pct(fy(a.y)) }}
                onMouseDown={(e) => e.stopPropagation()} onFocus={(e) => e.currentTarget.select()}
                onBlur={(e) => {
                  const text = e.currentTarget.value.trim()
                  onChange({ annotations: text ? items.map((x, j) => (j === i ? { ...x, text } as ImageAnnotation : x)) : items.filter((_, j) => j !== i) })
                  if (!text) onSelect(null)
                  setEditing(null)
                }}
                onKeyDown={(e) => { if (e.key === 'Enter') e.currentTarget.blur(); if (e.key === 'Escape') setEditing(null) }} />
            )
          }
          const w = Math.max(24, textWidthPt(a.text, a.size) * 1.08 * ptPx + 10), h = Math.max(16, a.size * 1.5 * ptPx)
          return (
            <div key={i} className={`anno-handle text ${selected === i ? 'selected' : ''} ${local ? 'dragging' : ''}`} data-anno={i}
              style={{ left: pct(fx(a.x)), top: pct(fy(a.y)), width: w, height: h, marginTop: -h / 2, marginLeft: a.align === 'left' ? -5 : a.align === 'right' ? -w + 5 : -w / 2 }}
              title="Drag to move · double-click to edit · Delete to remove"
              onMouseDown={(e) => dragAnno(e, i, (o, _p, d) => shift(o, d))}
              onDoubleClick={(e) => { e.stopPropagation(); setEditing(i) }} />
          )
        }
        if (selected !== i || tool) return null
        const dot = (x: number, y: number, title: string, apply: (o: ImageAnnotation, p: Pt) => ImageAnnotation, key: string) => (
          <div key={key} className="anno-handle dot selected" data-handle={key} style={{ left: pct(fx(x)), top: pct(fy(y)) }} title={title}
            onMouseDown={(e) => dragAnno(e, i, (o, p) => apply(o, p))} />
        )
        if (a.kind === 'rect' || a.kind === 'ellipse') {
          return (
            <div key={i}>
              {dot(a.x, a.y, 'Drag to resize', (o, p) => ({ ...o, x: p.x, y: p.y }), 'c1')}
              {dot(a.x2, a.y, 'Drag to resize', (o, p) => ({ ...o, x2: p.x, y: p.y } as ImageAnnotation), 'c2')}
              {dot(a.x, a.y2, 'Drag to resize', (o, p) => ({ ...o, x: p.x, y2: p.y } as ImageAnnotation), 'c3')}
              {dot(a.x2, a.y2, 'Drag to resize', (o, p) => ({ ...o, x2: p.x, y2: p.y } as ImageAnnotation), 'c4')}
            </div>
          )
        }
        return (
          <div key={i}>
            {dot(a.x, a.y, a.kind === 'arrowhead' ? 'Drag to aim the arrowhead' : 'Drag the start', (o, p) => ({ ...o, x: p.x, y: p.y }), 'start')}
            {dot(a.x2, a.y2, a.kind === 'line' ? 'Drag the end' : 'Drag the tip', (o, p) => ({ ...o, x2: p.x, y2: p.y } as ImageAnnotation), 'tip')}
          </div>
        )
      })}
      {!tool && m && m.labels.map((it, i) => (
        <div key={`m${i}`} className="anno-handle marker" data-marker={i} style={{ left: m.side === 'left' ? '0%' : '100%', top: pct(fy(it.y)) }}
          title={`Drag to the ${it.text} ${m.unit} band`}
          onMouseDown={(e) => drag(e, (p) => ({ markers: { ...panel.markers!, labels: panel.markers!.labels.map((x, j) => (j === i ? { ...x, y: p.y } : x)) } }), 'markers')} />
      ))}
      {!tool && l && l.labels.length > 0 && (['left', 'right'] as const).map((side) => (
        <div key={side} className="anno-handle lane" data-lane={side} style={{ left: pct(fx(l[side])), top: '0%' }}
          title={`Drag to the ${side} edge of the ${side === 'left' ? 'first' : 'last'} lane`}
          onMouseDown={(e) => drag(e, (p) => {
            const o = panel.lanes!
            return { lanes: side === 'left' ? { ...o, left: Math.min(p.x, o.right - 0.02) } : { ...o, right: Math.max(p.x, o.left + 0.02) } }
          }, 'lanes')} />
      ))}
    </div>
  )
}
