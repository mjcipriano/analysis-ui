import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { isVisible } from '../data'
import type { OptionDef, Sheet } from '../types'
import { Field } from './OptionsForm'
import { SeriesControls, type SeriesInfo } from './SeriesControls'
import { Icon } from './ui'

export interface Anchor {
  x: number; y: number; w?: number; h?: number
  /** left and right edge of the graph: the popover stays clear of it when the window has room */
  avoid?: { left: number; right: number }
}

/**
 * A small floating editor next to what was clicked. Escape and a click elsewhere close it.
 * `over` centres it on the anchor box instead (text edited in place).
 */
export function Popover({ anchor, over, title, label, onClose, children, focusFirst }: {
  anchor: Anchor; over?: boolean; title?: ReactNode; label: string; onClose: (byKey: boolean) => void; children: ReactNode; focusFirst?: boolean
}) {
  const ref = useRef<HTMLDivElement>(null)
  const [pos, setPos] = useState<{ left: number; top: number } | null>(null)
  const close = useRef(onClose)
  close.current = onClose
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const place = () => {
      const w = el.offsetWidth, h = el.offsetHeight
      let left: number, top: number
      if (over) {
        left = anchor.x + (anchor.w ?? 0) / 2 - w / 2
        top = anchor.y + (anchor.h ?? 0) / 2 - 17
      } else {
        // next to the graph, so that the change is seen as it is made; else beside the click (never under the
        // pointer, so that a double click does not land on the popover)
        const a = anchor.avoid
        if (a && a.right + 8 + w <= window.innerWidth - 4) left = a.right + 8
        else if (a && anchor.x + 18 <= window.innerWidth - w - 8) left = window.innerWidth - w - 8
        else {
          left = anchor.x + 18
          if (left + w > window.innerWidth - 8) left = anchor.x - w - 18
        }
        top = anchor.y - 24
      }
      setPos({ left: Math.max(8, Math.min(left, window.innerWidth - w - 8)), top: Math.max(8, Math.min(top, window.innerHeight - h - 8)) })
    }
    place()
    const ro = new ResizeObserver(place)
    ro.observe(el)
    return () => ro.disconnect()
  }, [anchor.x, anchor.y, anchor.w, anchor.h, anchor.avoid?.right, over])
  const placed = !!pos
  useEffect(() => {
    if (!placed || over) return
    const el = ref.current
    if (!el || el.contains(document.activeElement)) return
    const first = focusFirst ? el.querySelector<HTMLElement>('.edit-pop-body :is(input, select, textarea, button)') : null
    ;(first ?? el).focus({ preventScroll: true })
  }, [placed, over, focusFirst])
  useEffect(() => {
    // an explanation (ⓘ) or menu opened from in here floats outside: it is still part of this editor
    const floating = '.popover:not(.edit-pop), .menu, .help-pop'
    const down = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node) && !(e.target as Element).closest?.(floating)) close.current(false) }
    const key = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || document.querySelector(floating)) return      // that one closes first
      e.preventDefault(); e.stopPropagation(); close.current(true)
    }
    window.addEventListener('mousedown', down, true)
    window.addEventListener('keydown', key, true)
    return () => { window.removeEventListener('mousedown', down, true); window.removeEventListener('keydown', key, true) }
  }, [])
  return createPortal(
    <div ref={ref} className={`popover edit-pop ${over ? 'over' : ''}`} role="dialog" aria-label={label} tabIndex={-1}
      style={{ left: pos?.left ?? 0, top: pos?.top ?? 0, opacity: pos ? 1 : 0 }}>
      {title && (
        <div className="edit-pop-head">
          <div className="edit-pop-title">{title}</div>
          <button className="icon-btn small" aria-label="Close" onClick={() => close.current(true)}><Icon name="x" size={12} /></button>
        </div>
      )}
      <div className="edit-pop-body">{children}</div>
    </div>,
    document.body,
  )
}

/** A title or label typed where it is. Enter and clicking elsewhere keep the text, Escape drops it. */
export function TextEdit({ anchor, label, initial, fontSize, choices, onCommit, onClose, onMore }: {
  anchor: Anchor; label: string; initial: string; fontSize: number
  choices: { label: string; value: string }[]
  onCommit: (value: string) => void; onClose: () => void; onMore: () => void
}) {
  const [draft, setDraft] = useState(initial)
  const latest = useRef(initial)
  const done = useRef(false)
  const commit = useRef(onCommit)
  commit.current = onCommit
  const finish = (value: string | null) => {
    done.current = true
    if (value !== null && value !== initial) commit.current(value)
    onClose()
  }
  // closed from outside (a click elsewhere): keep what was typed
  useEffect(() => {
    done.current = false
    return () => { if (!done.current && latest.current !== initial) commit.current(latest.current) }
  }, [])   // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <Popover anchor={anchor} over label={label} onClose={(byKey) => { if (byKey) done.current = true; onClose() }}>
      <input className="edit-text" autoFocus aria-label={label} value={draft} placeholder={label} style={{ fontSize }}
        onFocus={(e) => e.currentTarget.select()}
        onChange={(e) => { latest.current = e.target.value; setDraft(e.target.value) }}
        onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); finish(draft) } }} />
      <div className="edit-text-actions" onMouseDown={(e) => e.preventDefault()}>
        {choices.map((c) => <button key={c.label} className="link" onClick={() => finish(c.value)}>{c.label}</button>)}
        <span className="grow" />
        <span className="muted small">Enter ✓ · Esc ✕</span>
        <button className="link" onClick={() => { finish(draft); onMore() }}>More…</button>
      </div>
    </Popover>
  )
}

/** The named options of a graph, as in the options panel. */
export function OptionFields({ names, def, values, sheet, onChange }: {
  names: string[]; def: OptionDef[]; values: Record<string, any>; sheet?: Sheet; onChange: (patch: Record<string, any>) => void
}) {
  const fields = names.flatMap((n) => def.filter((o) => o.name === n && isVisible(o, values)))
  return (
    <div className="options edit-fields">
      {fields.map((o) => <Field key={o.name} def={o} value={values[o.name]} values={values} schema={def} sheet={sheet} onChange={(v) => onChange({ [o.name]: v })} />)}
    </div>
  )
}

export function PopFooter({ onReset, canReset, onMore }: { onReset?: () => void; canReset?: boolean; onMore: () => void }) {
  return (
    <div className="edit-pop-foot">
      <button className="link" onClick={onMore}>All settings…</button>
      <span className="grow" />
      {onReset && <button className="link" disabled={canReset === false} onClick={onReset}>Reset</button>}
    </div>
  )
}

export function SeriesPopoverBody({ info, name, onPick, onLegend, onMore }: {
  info: SeriesInfo; name: string; onPick: (name: string) => void; onLegend?: () => void; onMore: () => void
}) {
  return (
    <>
      {info.series.length > 1 && (
        <select className="series-pick" aria-label="Data set" value={name} onChange={(e) => onPick(e.target.value)}>
          {info.series.map((s) => <option key={s.name} value={s.name}>{s.name}</option>)}
        </select>
      )}
      <SeriesControls info={info} name={name} />
      <div className="edit-pop-foot">
        <button className="link" onClick={onMore}>All settings…</button>
        <span className="grow" />
        {onLegend && <button className="link" onClick={onLegend}>Legend…</button>}
      </div>
    </>
  )
}
