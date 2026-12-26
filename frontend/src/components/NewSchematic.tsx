import { useState, useSyncExternalStore } from 'react'
import { canvasPatch, CANVAS_MAX_MM, CANVAS_MIN_MM, JOURNAL_WIDTHS } from '../figure'
import { uniqueName } from '../data'
import { useStore } from '../store'
import { Icon, Modal } from './ui'

let open = false
const listeners = new Set<() => void>()
const setOpen = (v: boolean) => { open = v; listeners.forEach((f) => f()) }
/** Ask for the size of a new schematic (a figure that is one free canvas) and create it. */
export function openNewSchematic() { setOpen(true) }

/** Create a schematic canvas directly (sizes in millimetres). Returns the id of the new figure. */
export function addSchematic(widthMm: number, heightMm: number, background = '', name?: string): string {
  const s = useStore.getState()
  return s.addLayout([], { ...canvasPatch(widthMm, heightMm, background), cols: 1, name: name?.trim() || uniqueName('Schematic 1', s.layouts.map((l) => l.name)) })
}

function Dialog() {
  const [name, setName] = useState('')
  const [width, setWidth] = useState('183')
  const [height, setHeight] = useState('100')
  const [bg, setBg] = useState<'white' | 'transparent' | 'custom'>('white')
  const [color, setColor] = useState('#F3F4F6')
  const w = Number(width), h = Number(height)
  const ok = (v: number) => Number.isFinite(v) && v >= CANVAS_MIN_MM && v <= CANVAS_MAX_MM
  const presets = JOURNAL_WIDTHS.flatMap((g) => g.items.map((i) => ({ ...i, group: g.group })))
  const preset = presets.find((i) => i.mm === w)
  const create = () => {
    if (!ok(w) || !ok(h)) return
    addSchematic(w, h, bg === 'white' ? '' : bg === 'transparent' ? 'transparent' : color, name)
    setOpen(false)
  }
  return (
    <Modal title="New schematic" onClose={() => setOpen(false)} width={460}
      footer={<><button className="btn" onClick={() => setOpen(false)}>Cancel</button><button className="btn primary" data-testid="schematic-create" disabled={!ok(w) || !ok(h)} onClick={create}><Icon name="plus" /> Create</button></>}>
      <p className="muted" style={{ marginTop: 0 }}>A free canvas for a pathway, a workflow or a graphical abstract: place icons, text, arrows, shapes and images anywhere. It is exported like every other figure.</p>
      <div className="field"><div className="field-label">Name</div><input type="text" value={name} placeholder="Schematic" aria-label="Name" onChange={(e) => setName(e.target.value)} /></div>
      <div className="field">
        <div className="field-label">Width</div>
        <select value={preset ? `${preset.group}|${preset.mm}` : ''} aria-label="Journal width" data-testid="schematic-preset" onChange={(e) => { const mm = e.target.value.split('|')[1]; if (mm) setWidth(mm) }}>
          <option value="">Custom</option>
          {JOURNAL_WIDTHS.map((g) => <optgroup key={g.group} label={g.group}>{g.items.map((i) => <option key={i.mm} value={`${g.group}|${i.mm}`}>{i.label} — {i.mm} mm</option>)}</optgroup>)}
        </select>
      </div>
      <div className="pair">
        <div className="field"><div className="field-label">Width (mm)</div><input type="number" min={CANVAS_MIN_MM} max={CANVAS_MAX_MM} step="any" value={width} aria-label="Width (mm)" data-testid="schematic-width" onChange={(e) => setWidth(e.target.value)} /></div>
        <div className="field"><div className="field-label">Height (mm)</div><input type="number" min={CANVAS_MIN_MM} max={CANVAS_MAX_MM} step="any" value={height} aria-label="Height (mm)" data-testid="schematic-height" onChange={(e) => setHeight(e.target.value)} /></div>
      </div>
      {(!ok(w) || !ok(h)) && <div className="field-help">Width and height must be between {CANVAS_MIN_MM} and {CANVAS_MAX_MM} mm.</div>}
      <div className="field">
        <div className="field-label">Background</div>
        <div className="segmented" data-testid="schematic-background">
          <button className={bg === 'white' ? 'on' : ''} onClick={() => setBg('white')}>White</button>
          <button className={bg === 'transparent' ? 'on' : ''} onClick={() => setBg('transparent')}>Transparent</button>
          <button className={bg === 'custom' ? 'on' : ''} onClick={() => setBg('custom')}>Colour</button>
        </div>
        {bg === 'custom' && <div className="color-row" style={{ marginTop: 6 }}><input type="color" value={color} aria-label="Background colour" onChange={(e) => setColor(e.target.value.toUpperCase())} /><span className="muted small">{color}</span></div>}
      </div>
      <div className="field-help">Size and background can be changed later. Journal widths are typical values — check the author guidelines of your journal.</div>
    </Modal>
  )
}

/** Renders the "New schematic" dialog while it is open (mounted once, in the app shell). */
export function NewSchematicHost() {
  const on = useSyncExternalStore((f) => { listeners.add(f); return () => listeners.delete(f) }, () => open)
  return on ? <Dialog /> : null
}
