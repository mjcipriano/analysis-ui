import { useEffect, useState, useSyncExternalStore } from 'react'
import { api, type FigureTemplate } from '../api'
import { svgUrl, uid } from '../format'
import type { FigElement } from '../types'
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

/** The elements of a template with ids (and groups) of their own; connectors keep pointing at their targets. */
export function templateElements(t: FigureTemplate): FigElement[] {
  const ids = new Map(t.elements.map((e) => [e.id, uid('el')])), groups = new Map<string, string>()
  return t.elements.map((e) => {
    const out: any = JSON.parse(JSON.stringify(e))
    out.id = ids.get(e.id)
    if (e.group) { if (!groups.has(e.group)) groups.set(e.group, uid('g')); out.group = groups.get(e.group) }
    for (const key of ['from', 'to']) if (out[key]?.element !== undefined) out[key].element = ids.get(out[key].element) ?? out[key].element
    return out as FigElement
  })
}

/** Loaded once; a failed request is tried again the next time the dialog opens. */
let templateList: FigureTemplate[] | null = null
function useTemplates(): FigureTemplate[] | null | 'failed' {
  const [list, setList] = useState<FigureTemplate[] | null | 'failed'>(templateList)
  useEffect(() => {
    if (templateList) return
    let alive = true
    api.figureTemplates().then((r) => { if (r.status !== 'ok') throw new Error(r.message); templateList = r.templates; if (alive) setList(r.templates) }).catch(() => { if (alive) setList('failed') })
    return () => { alive = false }
  }, [])
  return list
}

function Dialog() {
  const templates = useTemplates()
  const [picked, setPicked] = useState<FigureTemplate | null>(null)
  const [name, setName] = useState('')
  const [width, setWidth] = useState('183')
  const [height, setHeight] = useState('100')
  const [bg, setBg] = useState<'white' | 'transparent' | 'custom'>('white')
  const [color, setColor] = useState('#F3F4F6')
  const w = Number(width), h = Number(height)
  const ok = (v: number) => Number.isFinite(v) && v >= CANVAS_MIN_MM && v <= CANVAS_MAX_MM
  const presets = JOURNAL_WIDTHS.flatMap((g) => g.items.map((i) => ({ ...i, group: g.group })))
  const preset = presets.find((i) => i.mm === w)
  const choose = (t: FigureTemplate | null) => {
    setPicked(t)
    setWidth(String(t ? t.width_mm : 183)); setHeight(String(t ? t.height_mm : 100))
  }
  const create = () => {
    if (!ok(w) || !ok(h)) return
    const id = addSchematic(w, h, bg === 'white' ? '' : bg === 'transparent' ? 'transparent' : color, name || picked?.name)
    if (picked) useStore.getState().patchLayout(id, { elements: templateElements(picked) })
    setOpen(false)
  }
  return (
    <Modal title="New schematic" onClose={() => setOpen(false)} width={700}
      footer={<><button className="btn" onClick={() => setOpen(false)}>Cancel</button><button className="btn primary" data-testid="schematic-create" disabled={!ok(w) || !ok(h)} onClick={create}><Icon name="plus" /> Create</button></>}>
      <p className="muted" style={{ marginTop: 0 }}>A free canvas for a pathway, a workflow or a graphical abstract: place icons, text, arrows, shapes and images anywhere. It is exported like every other figure.</p>
      <div className="field">
        <div className="field-label">Start from</div>
        <div className="template-cards" data-testid="figure-templates">
          <button className={`template-card ${picked ? '' : 'on'}`} data-template="" onClick={() => choose(null)}>
            <div className="template-preview" /><b>Empty canvas</b><span>Build the drawing yourself.</span>
          </button>
          {Array.isArray(templates) && templates.map((t) => (
            <button key={t.id} className={`template-card ${picked?.id === t.id ? 'on' : ''}`} data-template={t.id} onClick={() => choose(t)}>
              <div className="template-preview">{t.preview && <img src={svgUrl(t.preview)} alt="" />}</div><b>{t.name}</b><span>{t.description}</span>
            </button>
          ))}
        </div>
        {templates === null && <div className="field-help">Loading the templates…</div>}
        {templates === 'failed' && <div className="field-help">The templates could not be loaded. An empty canvas can still be made.</div>}
        {picked && <div className="field-help">A template is only a starting point: every icon, word and arrow in it can be changed, moved or deleted.</div>}
      </div>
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
