import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { api, exportFile } from '../api'
import { download, safeName, svgUrl, uid } from '../format'
import { buildLayout, CANVAS_MAX_MM, CANVAS_MIN_MM, canvasBackground, CVD, depthOf, IMAGE_ACCEPT, JOURNAL_WIDTHS, layoutPanels, markerList, matchImageSettings, MAX_HEIGHT_MM, MM, newLanes, newMarkers, newTextPanel, panelLetters, panelsPatch, pictureFrames, splitList } from '../figure'
import { addImagesToLayout, replaceImageInLayout, useImagesImporting } from '../figureImport'
import { ImageAdjustSection } from './ImageAdjust'
import { layoutCells, layoutRows, TEMPLATES } from '../layoutCells'
import { useStore } from '../store'
import type { Corner, FigElement, GraphItem, IconDef, ImageAnnotation, ImagePanel, LayoutItem, LayoutPanel, TextPanel } from '../types'
import { commitElements, DEFAULT_STYLE, defaultIconSize, drawnCentre, elementsOf, freeSpot, newIcon, newText, patchElements, rememberIcon, setPanelTargets, useFonts, useIconLibrary, type ElementStyle, type ElementTool } from '../elements'
import { ElementLayer, type LayerHandle } from './ElementLayer'
import { ElementPanel } from './ElementPanel'
import { ICON_DRAG, IconPicker } from './IconPicker'
import { openNewSchematic } from './NewSchematic'
import { ImageAnnoLayer, type AnnoStyle, type ImageTool } from './ImageAnnoLayer'
import { StyleMenu } from './StyleMenu'
import { EditableText, Icon, MenuButton, Modal, Spinner } from './ui'

/** The request body for the backend (with the small preview copies of large images) and a key that
 *  changes whenever the picture would. */
function useLayoutSpec(layout: LayoutItem) {
  const items = useStore((s) => s.items)
  const sheets = useStore((s) => s.sheets)
  const catalog = useStore((s) => s.catalog)
  const icons = useStore((s) => s.icons)
  return useMemo(() => {
    const state = { items, sheets, catalog, icons }
    const built = buildLayout(layout, state, 'preview')
    const key = JSON.stringify(buildLayout(layout, state, 'key').spec)
    return { ...built, key, count: built.panels.length }
  }, [layout.graphIds, layout.panels, layout.template, layout.title, layout.cols, layout.width, layout.panelHeight, layout.gap, layout.labels, layout.labelSize, layout.canvas, items, sheets, catalog, icons])
}

function ExportLayout({ layout, onClose }: { layout: LayoutItem; onClose: () => void }) {
  const toast = useStore((s) => s.toast)
  const [format, setFormat] = useState('png')
  const [dpi, setDpi] = useState(300)
  const [busy, setBusy] = useState(false)
  const go = async () => {
    setBusy(true)
    try {
      const spec = buildLayout(layout, useStore.getState(), 'full').spec        // full-resolution images
      if (format === 'pptx') await exportFile('/api/export/layout', { layout: spec, format, dpi, name: layout.name }, `${safeName(layout.name)}.pptx`)
      else download(await api.exportLayout(spec, format, dpi), `${safeName(layout.name)}.${format}`)
      onClose()
    }
    catch (e: any) { toast(e?.message ?? 'Export failed.', 'error') }
    finally { setBusy(false) }
  }
  const formats = [['png', 'PNG', 'Slides, documents, web'], ['pdf', 'PDF', 'Vector — journals and print'], ['svg', 'SVG', 'Vector — edit in Illustrator / Inkscape'], ['tiff', 'TIFF', 'Journal submission'],
    ['pptx', 'PowerPoint', 'Each panel, label, scale bar, annotation, text, shape and icon is a separate object you can move']]
  return (
    <Modal title="Export figure" onClose={onClose} width={520}
      footer={<><button className="btn" onClick={onClose}>Cancel</button><button className="btn primary" disabled={busy} onClick={go}>{busy ? <Spinner /> : <Icon name="download" />} Export</button></>}>
      <div className="export-formats">
        {formats.map(([id, label, hint]) => (
          <button key={id} className={`export-format ${format === id ? 'on' : ''}`} onClick={() => setFormat(id)}><b>{label}</b><span>{hint}</span></button>
        ))}
      </div>
      {format !== 'svg' && format !== 'pdf' && (
        <div className="form-grid">
          <label>Resolution</label>
          <div className="segmented">{[150, 300, 600].map((d) => <button key={d} className={dpi === d ? 'on' : ''} onClick={() => setDpi(d)}>{d} dpi</button>)}</div>
        </div>
      )}
    </Modal>
  )
}

function Num({ label, value, min, max, step, onChange }: { label: string; value: number; min: number; max: number; step: number; onChange: (v: number) => void }) {
  return (
    <div className="field">
      <div className="field-label">{label}</div>
      <div className="number-field">
        <input type="range" min={min} max={max} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} />
        <input type="number" min={min} max={max} step={step} value={value} onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v) && v >= min && v <= max) onChange(v) }} />
      </div>
    </div>
  )
}


const CORNERS: [Corner, string][] = [['top-left', 'Top left'], ['top-right', 'Top right'], ['bottom-left', 'Bottom left'], ['bottom-right', 'Bottom right']]

function Color({ label, value, onChange, allowNone, swatches = ['#FFFFFF', '#000000', '#FFE600'] }: { label: string; value: string; onChange: (v: string) => void; allowNone?: string; swatches?: string[] }) {
  return (
    <div className="field">
      <div className="field-label">{label}</div>
      <div className="color-row">
        <input type="color" value={value || '#FFFFFF'} onChange={(e) => onChange(e.target.value.toUpperCase())} aria-label={label} />
        {swatches.map((c) => <button key={c} className={`swatch ${value === c ? 'on' : ''}`} style={{ background: c }} title={c} onClick={() => onChange(c)} />)}
        {allowNone !== undefined && <button className={`btn small ${value === '' ? 'on' : ''}`} onClick={() => onChange('')}>{allowNone}</button>}
      </div>
    </div>
  )
}

function CornerSelect({ label, value, onChange }: { label: string; value: Corner; onChange: (v: Corner) => void }) {
  return (
    <div className="field">
      <div className="field-label">{label}</div>
      <select value={value} onChange={(e) => onChange(e.target.value as Corner)}>{CORNERS.map(([id, text]) => <option key={id} value={id}>{text}</option>)}</select>
    </div>
  )
}

/** A number box that also accepts intermediate typing (empty, "0.") without snapping back. */
function Free({ label, value, onChange, min = 0, help }: { label: string; value: number; onChange: (v: number) => void; min?: number; help?: string }) {
  const [text, setText] = useState(String(value))
  useEffect(() => { if (Number(text) !== value) setText(String(value)) }, [value])   // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="field">
      <div className="field-label">{label}</div>
      <input type="number" min={min} step="any" value={text} aria-label={label}
        onChange={(e) => { setText(e.target.value); const v = Number(e.target.value); if (e.target.value !== '' && Number.isFinite(v) && v >= min) onChange(v) }} />
      {help && <div className="field-help">{help}</div>}
    </div>
  )
}

/** A comma-separated list typed freely: the text is kept as typed, the parsed list is what is stored. */
function ListInput({ label, value, onChange, placeholder, help, parse, testid }: { label: string; value: string[]; onChange: (v: string[]) => void; placeholder: string; help?: string; parse: (t: string) => string[]; testid?: string }) {
  const [text, setText] = useState(value.join(', '))
  useEffect(() => { if (parse(text).join('\u0001') !== value.join('\u0001')) setText(value.join(', ')) }, [value])   // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="field">
      <div className="field-label">{label}</div>
      <input type="text" value={text} placeholder={placeholder} aria-label={label} data-testid={testid} onChange={(e) => { setText(e.target.value); onChange(parse(e.target.value)) }} />
      {help && <div className="field-help">{help}</div>}
    </div>
  )
}

/** lane labels: an empty entry ("Ctrl,,KO") leaves a lane without a label */
const laneList = (t: string) => { const out = t.split(/[,;\n]/).map((x) => x.trim()); while (out.length && !out[out.length - 1]) out.pop(); return out }

const TOOLS: [Exclude<ImageTool, null>, string, string][] = [
  ['arrow', 'Arrow', 'Drag from the tail to the tip'], ['arrowhead', 'Arrowhead', 'Click where the tip goes, or drag towards the tip to aim it'],
  ['line', 'Line', 'Drag from one end to the other'], ['text', 'Text', 'Click where the text goes'],
  ['rect', 'Box', 'Drag from corner to corner'], ['ellipse', 'Ellipse', 'Drag from corner to corner of its bounding box'],
]

interface AnnoProps {
  tool: ImageTool; setTool: (t: ImageTool) => void
  selected: number | null; setSelected: (i: number | null) => void
  /** remember the look of the last edited annotation for the next one */
  setStyle: (patch: Partial<AnnoStyle>) => void
}

function AnnotationEditor({ panel, set, tool, setTool, selected, setSelected, setStyle }: AnnoProps & { panel: ImagePanel; set: (patch: Partial<ImagePanel>) => void }) {
  const list = panel.annotations ?? []
  const a = selected !== null ? list[selected] : undefined
  const patch = (p: Partial<ImageAnnotation>, remember?: Partial<AnnoStyle>) => {
    set({ annotations: list.map((x, i) => (i === selected ? ({ ...x, ...p } as ImageAnnotation) : x)) })
    if (remember) setStyle(remember)
  }
  const names: Record<string, string> = { arrow: 'Arrow', arrowhead: 'Arrowhead', line: 'Line', text: 'Text', rect: 'Box', ellipse: 'Ellipse' }
  return <>
    <div className="sub-head">Annotations on the image</div>
    <div className="tool-row" data-testid="anno-tools">
      {TOOLS.map(([id, label, hint]) => <button key={id} className={`btn small ${tool === id ? 'on' : ''}`} data-tool={id} title={hint} onClick={() => setTool(tool === id ? null : id)}>{label}</button>)}
    </div>
    <div className="field-help">{tool ? `${TOOLS.find((t) => t[0] === tool)![2]} — on the image. Esc cancels.`
      : 'Choose a tool, then draw on the image. Click an annotation to select it; drag it to move it, drag its handles to resize or re-aim it; Delete removes it.'}</div>
    {a && <div className="anno-item" data-testid="anno-props">
      <div className="anno-item-row"><b>{names[a.kind]}</b><span style={{ flex: 1 }} />
        <button className="btn small" onClick={() => { set({ annotations: list.filter((_, i) => i !== selected) }); setSelected(null) }}><Icon name="trash" size={12} /> Delete</button></div>
      {a.kind === 'text' && <div className="field"><input type="text" value={a.text} aria-label="Annotation text" onChange={(e) => patch({ text: e.target.value })} /></div>}
      <Color label="Colour" value={a.color} onChange={(v) => patch({ color: v }, { color: v })} swatches={['#FFFFFF', '#000000', '#FFE600', '#FF2D2D']} />
      {a.kind === 'text' && <>
        <Num label="Size (pt)" value={a.size} min={4} max={36} step={0.5} onChange={(v) => patch({ size: v }, { size: v })} />
        <div className="field"><div className="segmented">{(['left', 'center', 'right'] as const).map((al) => <button key={al} className={a.align === al ? 'on' : ''} onClick={() => patch({ align: al })}>{al[0].toUpperCase() + al.slice(1)}</button>)}</div></div>
        <label className="field check"><input type="checkbox" checked={a.bold} onChange={(e) => patch({ bold: e.target.checked })} /><span>Bold</span></label>
      </>}
      {a.kind === 'arrowhead' && <Num label="Size (pt)" value={a.size} min={3} max={40} step={0.5} onChange={(v) => patch({ size: v }, { headSize: v })} />}
      {a.kind !== 'text' && a.kind !== 'arrowhead' && <Num label="Line width (pt)" value={a.width} min={0.25} max={8} step={0.25} onChange={(v) => patch({ width: v }, { width: v })} />}
    </div>}
    {list.length > 0 && <div className="field-help">{list.length} annotation{list.length === 1 ? '' : 's'} on this image. They are attached to the image itself, so they stay on the same spot when you crop, zoom or resize the panel; what falls outside the visible part is cut off.
      {' '}<button className="link" onClick={() => { set({ annotations: [] }); setSelected(null) }}>Remove all</button></div>}
  </>
}

function BlotLabels({ panel, set }: { panel: ImagePanel; set: (patch: Partial<ImagePanel>) => void }) {
  const m = panel.markers ?? newMarkers(), l = panel.lanes ?? newLanes()
  const setM = (patch: Partial<typeof m>) => set({ markers: { ...m, ...patch } })
  const setL = (patch: Partial<typeof l>) => set({ lanes: { ...l, ...patch } })
  const dark = ['#111111', '#000000', '#FFFFFF']
  return <>
    <div className="sub-head">Blot / gel labels</div>
    <ListInput label="Molecular-weight markers" value={m.labels.map((x) => x.text)} placeholder="250, 150, 100, 75, 50, 37" parse={splitList} testid="marker-list"
      onChange={(v) => setM({ labels: markerList(v, m.labels) })}
      help="Type the sizes from top to bottom, separated by commas. Then drag the handle of each label, at the edge of the image, onto its band." />
    {m.labels.length > 0 && <>
      <div className="pair">
        <div className="field"><div className="field-label">Unit</div><input type="text" value={m.unit} aria-label="Marker unit" placeholder="none" onChange={(e) => setM({ unit: e.target.value })} /></div>
        <div className="field"><div className="field-label">Side</div><div className="segmented wide">{(['left', 'right'] as const).map((sd) => <button key={sd} className={m.side === sd ? 'on' : ''} onClick={() => setM({ side: sd })}>{sd[0].toUpperCase() + sd.slice(1)}</button>)}</div></div>
      </div>
      <label className="field check"><input type="checkbox" checked={m.tick} onChange={(e) => setM({ tick: e.target.checked })} /><span>Tick marks</span></label>
      <Num label="Marker size (pt)" value={m.size} min={4} max={24} step={0.5} onChange={(v) => setM({ size: v })} />
      <Color label="Marker colour" value={m.color} onChange={(v) => setM({ color: v })} swatches={dark} />
    </>}
    <ListInput label="Lane labels" value={l.labels} placeholder="Ctrl, KO, Rescue" parse={laneList} testid="lane-list"
      onChange={(v) => setL({ labels: v })}
      help="One label per lane, separated by commas, spaced evenly between the two bounds. Drag the two handles on the top edge of the image to the outer edges of the first and last lane." />
    {l.labels.length > 0 && <>
      <Num label="Left bound (fraction of the image width)" value={l.left} min={0} max={1} step={0.005} onChange={(v) => setL({ left: Math.min(v, l.right - 0.02) })} />
      <Num label="Right bound" value={l.right} min={0} max={1} step={0.005} onChange={(v) => setL({ right: Math.max(v, l.left + 0.02) })} />
      <div className="field"><div className="field-label">Rotation</div><div className="segmented">{([0, 45, 90] as const).map((r) => <button key={r} className={l.rotation === r ? 'on' : ''} onClick={() => setL({ rotation: r })}>{r}°</button>)}</div></div>
      <Num label="Lane label size (pt)" value={l.size} min={4} max={24} step={0.5} onChange={(v) => setL({ size: v })} />
      <Color label="Lane label colour" value={l.color} onChange={(v) => setL({ color: v })} swatches={dark} />
    </>}
    {(m.labels.length > 0 || l.labels.length > 0) && <div className="field-help">These labels are drawn outside the image, inside the panel: the image is made a little smaller to leave room. Labels of bands or lanes that are cropped away are left out.</div>}
  </>
}

/** Copy the look of one image panel to others, so that a row of channels is uniform. */
function MatchSettings({ source, others, onApply, onClose }: { source: ImagePanel; others: ImagePanel[]; onApply: (ids: string[]) => void; onClose: () => void }) {
  const differs = (p: ImagePanel) => p.origWidth !== source.origWidth || p.origHeight !== source.origHeight
  // images of the same pixel size are most likely the other channels of the same field: those are pre-selected
  const [on, setOn] = useState<string[]>(() => { const same = others.filter((p) => !differs(p)); return (same.length ? same : others).map((p) => p.id) })
  return (
    <Modal title="Match image settings" onClose={onClose} width={520}
      footer={<><button className="btn" onClick={onClose}>Cancel</button><button className="btn primary" data-testid="match-apply" disabled={!on.length} onClick={() => onApply(on)}>Apply to {on.length} panel{on.length === 1 ? '' : 's'}</button></>}>
      <p style={{ marginTop: 0 }}>Copy the settings of <b>{source.name}</b> to:</p>
      <div className="match-list">
        {others.map((p) => (
          <label key={p.id} className="field check"><input type="checkbox" checked={on.includes(p.id)} onChange={(e) => setOn(e.target.checked ? [...on, p.id] : on.filter((x) => x !== p.id))} />
            <span>{p.name} <span className="muted small">{p.vector ? 'vector' : `${p.origWidth} × ${p.origHeight} px`}{differs(p) ? ' — different pixel size' : ''}</span></span></label>
        ))}
      </div>
      <div className="field-help">
        <b>Copied:</b> fit, zoom and position of the crop, border, background, panel-letter colour, the scale bar (shown or hidden, length, unit, position, colour, thickness, label) and the style of the caption.<br />
        <b>Not copied:</b> the image, its name, the caption text, annotations and blot labels.<br />
        <b>Calibration</b> (pixels per unit) belongs to each file and is never overwritten. A panel without one receives it only when its image has exactly the same pixel size as “{source.name}”
        {' '}({source.vector ? 'vector' : `${source.origWidth} × ${source.origHeight} px`}) — as the channels of one acquisition do. Otherwise the same number would draw a bar of the wrong length, so that panel shows no bar until you enter its own calibration.
      </div>
    </Modal>
  )
}

function ImageEditor({ panel, size, problem, set, anno, others, onReplace, onMatch }: { panel: ImagePanel; size: { w: number; h: number }; problem?: string; set: (patch: Partial<ImagePanel>) => void
  anno: AnnoProps; others: ImagePanel[]; onReplace: (file: File, page: number) => void; onMatch: () => void }) {
  const replaceInput = useRef<HTMLInputElement>(null)
  const [page, setPage] = useState(panel.pdf?.page ?? panel.frames?.page ?? 1)
  useEffect(() => { setPage(panel.pdf?.page ?? panel.frames?.page ?? 1) }, [panel.id, panel.pdf?.page, panel.frames?.page])
  const bar = panel.scaleBar
  const setBar = (patch: Partial<ImagePanel['scaleBar']>) => set({ scaleBar: { ...bar, ...patch } })
  const setCap = (patch: Partial<ImagePanel['caption']>) => set({ caption: { ...panel.caption, ...patch } })
  const cropped = panel.fit === 'cover' || panel.zoom > 1
  const downscaled = panel.width !== panel.origWidth
  return (
    <div className="opt-section"><div className="opt-section-head" style={{ cursor: 'default' }}><span>Image panel</span></div><div className="opt-section-body">
      <div className="field">
        <div className="field-label">Name</div>
        <input type="text" value={panel.name} onChange={(e) => set({ name: e.target.value })} />
        <div className="field-help">{panel.pdf ? `PDF page ${panel.pdf.page} of ${panel.pdf.pages} (vector)` : panel.vector ? 'Vector (SVG)' : `${panel.width} × ${panel.height} px`}{downscaled ? ` — reduced from ${panel.origWidth} × ${panel.origHeight} px` : ''} · cell {(size.w * MM).toFixed(0)} × {(size.h * MM).toFixed(0)} mm</div>
        {(panel.notes ?? []).map((n, i) => <div key={i} className="field-help">{n}</div>)}
      </div>
      <div className="field">
        <div className="add-row">
          <button className="btn small" data-testid="replace-image" onClick={() => replaceInput.current?.click()} title="Swap the file and keep the crop, scale bar, annotations and labels"><Icon name="refresh" size={13} /> Replace image…</button>
          <button className="btn small" data-testid="match-settings" disabled={!others.length} onClick={onMatch} title={others.length ? 'Copy fit, zoom, border and scale-bar style to other image panels' : 'Needs another image panel in this figure'}><Icon name="copy" size={13} /> Match image settings…</button>
        </div>
        <input ref={replaceInput} type="file" accept={IMAGE_ACCEPT} hidden data-testid="replace-input" onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) onReplace(f, page) }} />
        {panel.frames && <div className="pdf-page">
          <span>TIFF frame</span>
          <input type="number" min={1} max={panel.frames.pages} step={1} value={page} aria-label="TIFF frame" onChange={(e) => setPage(Math.max(1, Math.round(Number(e.target.value)) || 1))} />
          <span className="muted small">of {panel.frames.pages} — to show another frame, set the number and choose the file again with “Replace image”. “Merge channels” with this file adds every frame as a channel.</span>
        </div>}
        {panel.pdf && panel.pdf.pages > 1 && <div className="pdf-page">
          <span>PDF page</span>
          <input type="number" min={1} max={panel.pdf.pages} step={1} value={page} aria-label="PDF page" onChange={(e) => setPage(Math.max(1, Math.round(Number(e.target.value)) || 1))} />
          <span className="muted small">of {panel.pdf.pages} — to show another page, set the number and choose the PDF again with “Replace image”.</span>
        </div>}
      </div>
      <div className="field">
        <div className="field-label">Fit</div>
        <div className="segmented wide">
          <button className={panel.fit === 'contain' ? 'on' : ''} onClick={() => set({ fit: 'contain' })} title="Show the whole image inside the panel">Whole image</button>
          <button className={panel.fit === 'cover' ? 'on' : ''} onClick={() => set({ fit: 'cover' })} title="Fill the panel; the overhang is cropped">Fill panel</button>
        </div>
      </div>
      <Num label="Zoom (crop)" value={panel.zoom} min={1} max={8} step={0.05} onChange={(v) => set({ zoom: v })} />
      {cropped && <>
        <Num label="Horizontal position" value={panel.offsetX} min={-1} max={1} step={0.02} onChange={(v) => set({ offsetX: v })} />
        <Num label="Vertical position" value={panel.offsetY} min={-1} max={1} step={0.02} onChange={(v) => set({ offsetY: v })} />
      </>}
      <label className="field check"><input type="checkbox" checked={panel.border} onChange={(e) => set({ border: e.target.checked })} /><span>Border</span></label>
      <Color label="Background (behind the image)" value={panel.background} onChange={(v) => set({ background: v })} allowNone="None" />
      <Color label="Panel letter colour" value={panel.labelColor ?? ''} onChange={(v) => set({ labelColor: v })} allowNone="Auto" />
      <div className="field-help">The panel letter is drawn on the image. Auto picks white on a dark image and the normal label colour on a light one.</div>

      <ImageAdjustSection key={panel.id} image={panel} pixels={{ w: panel.width, h: panel.height }} vector={panel.vector || !!panel.pdf} onChange={(p) => set(p as Partial<ImagePanel>)} />

      <div className="sub-head">Scale bar</div>
      <label className="field check"><input type="checkbox" checked={bar.show} onChange={(e) => setBar({ show: e.target.checked })} /><span>Show a scale bar</span></label>
      {bar.show && <>
        <div className="pair">
          <Free label="Length" value={bar.length} onChange={(v) => setBar({ length: v })} />
          <div className="field"><div className="field-label">Unit</div><input type="text" value={bar.unit} aria-label="Unit" onChange={(e) => setBar({ unit: e.target.value })} /></div>
        </div>
        <Free label={`Calibration (pixels per ${bar.unit || 'unit'})`} value={bar.pixelsPerUnit} onChange={(v) => setBar({ pixelsPerUnit: v })}
          help={`Pixels of the original file (${panel.origWidth} px wide) per ${bar.unit || 'unit'} — from the microscope software or Fiji (Analyze → Set Scale).${downscaled ? ' The reduction of the stored copy is accounted for.' : ''}`} />
        {problem && <div className="res-text warning small"><Icon name="warn" size={14} /><div><p>{problem}</p></div></div>}
        <CornerSelect label="Position" value={bar.position} onChange={(v) => setBar({ position: v })} />
        <Color label="Colour" value={bar.color} onChange={(v) => setBar({ color: v })} />
        <Num label="Thickness (pt)" value={bar.thickness} min={0.5} max={8} step={0.25} onChange={(v) => setBar({ thickness: v })} />
        <label className="field check"><input type="checkbox" checked={bar.label} onChange={(e) => setBar({ label: e.target.checked })} /><span>Label ({bar.length} {bar.unit})</span></label>
        {bar.label && <Num label="Label size (pt)" value={bar.labelSize} min={4} max={24} step={0.5} onChange={(v) => setBar({ labelSize: v })} />}
      </>}

      <div className="sub-head">Caption on the image</div>
      <div className="field"><input type="text" value={panel.caption.text} placeholder="e.g. DAPI, Merge" aria-label="Caption" onChange={(e) => setCap({ text: e.target.value })} /></div>
      {panel.caption.text.trim() && <>
        <CornerSelect label="Position" value={panel.caption.position} onChange={(v) => setCap({ position: v })} />
        <Color label="Colour" value={panel.caption.color} onChange={(v) => setCap({ color: v })} />
        <Num label="Size (pt)" value={panel.caption.size} min={4} max={24} step={0.5} onChange={(v) => setCap({ size: v })} />
      </>}
      <AnnotationEditor panel={panel} set={set} {...anno} />
      <BlotLabels panel={panel} set={set} />
    </div></div>
  )
}

function TextEditor({ panel, set }: { panel: TextPanel; set: (patch: Partial<TextPanel>) => void }) {
  return (
    <div className="opt-section"><div className="opt-section-head" style={{ cursor: 'default' }}><span>Text panel</span></div><div className="opt-section-body">
      <div className="field"><div className="field-label">Heading</div><input type="text" value={panel.title} placeholder="optional" aria-label="Heading" onChange={(e) => set({ title: e.target.value })} /></div>
      <div className="field"><div className="field-label">Text</div><textarea rows={5} value={panel.body} aria-label="Text" placeholder="A legend, key or note. Lines wrap to the panel width." onChange={(e) => set({ body: e.target.value })} /></div>
      <Num label="Font size (pt)" value={panel.size} min={4} max={24} step={0.5} onChange={(v) => set({ size: v })} />
      <div className="field">
        <div className="field-label">Alignment</div>
        <div className="segmented">{(['left', 'center', 'right'] as const).map((a) => <button key={a} className={panel.align === a ? 'on' : ''} onClick={() => set({ align: a })}>{a[0].toUpperCase() + a.slice(1)}</button>)}</div>
      </div>
      <div className="field">
        <div className="field-label">Vertical</div>
        <div className="segmented">{(['top', 'middle'] as const).map((a) => <button key={a} className={panel.valign === a ? 'on' : ''} onClick={() => set({ valign: a })}>{a[0].toUpperCase() + a.slice(1)}</button>)}</div>
      </div>
      <div className="field-help">Text panels get no panel letter. The text is real text in SVG and PDF and an editable text box in PowerPoint.</div>
    </div></div>
  )
}

interface CheckState { status: 'idle' | 'running' | 'done' | 'error'; report?: any; message?: string; key?: string }

function FigureCheck({ layout, specKey, heightIn, cvd, setCvd }: { layout: LayoutItem; specKey: string; heightIn: number; cvd: string; setCvd: (v: string) => void }) {
  const [check, setCheck] = useState<CheckState>({ status: 'idle' })
  const run = async () => {
    setCheck({ status: 'running' })
    try {
      const res = await api.checkLayout(buildLayout(layout, useStore.getState(), 'full').spec, MAX_HEIGHT_MM)
      if (res.status === 'ok') setCheck({ status: 'done', report: res.report, key: specKey })
      else setCheck({ status: 'error', message: res.message })
    } catch (e: any) { setCheck({ status: 'error', message: e?.message ?? 'The check failed.' }) }
  }
  const stale = check.status === 'done' && check.key !== specKey
  const icon = (level: string) => (level === 'warn' ? 'warn' : level === 'ok' ? 'check' : 'info')
  return (
    <div className="opt-section"><div className="opt-section-head" style={{ cursor: 'default' }}><span>Check figure</span></div><div className="opt-section-body">
      <div className="field-help" style={{ marginTop: 0 }}>Checks the figure at its final size of {(layout.width * MM).toFixed(0)} × {(heightIn * MM).toFixed(0)} mm, before you submit it.</div>
      <button className="btn" data-testid="check-figure" disabled={check.status === 'running'} onClick={run} style={{ margin: '8px 0' }}>{check.status === 'running' ? <Spinner /> : <Icon name="check" />} {check.status === 'done' ? 'Check again' : 'Check figure'}</button>
      {check.status === 'error' && <div className="res-text warning small"><Icon name="warn" size={14} /><div><p>{check.message}</p></div></div>}
      {check.status === 'done' && (
        <div className={`check-list ${stale ? 'stale' : ''}`} data-testid="check-results">
          {stale && <div className="field-help">The figure changed since this check.</div>}
          {check.report.findings.map((f: any, i: number) => (
            <div key={i} className={`check-item ${f.level}`}><Icon name={icon(f.level)} size={14} /><span>{f.text}</span></div>
          ))}
          {check.report.panels.length > 0 && <table className="check-table">
            <thead><tr><th>Panel</th><th>Size (mm)</th><th>Text (pt)</th><th>Image</th></tr></thead>
            <tbody>
              {check.report.panels.map((p: any) => (
                <tr key={p.panel}>
                  <td>{p.label || `#${p.panel}`} <span className="muted">{p.kind}</span></td>
                  <td>{p.width_mm} × {p.height_mm}</td>
                  <td>{p.min_pt === undefined ? '–' : p.min_pt === p.max_pt ? `${p.min_pt}` : `${p.min_pt}–${p.max_pt}`}</td>
                  <td>{p.kind !== 'image' ? '–' : p.vector ? 'vector' : `${p.dpi} dpi`}</td>
                </tr>
              ))}
            </tbody>
          </table>}
          {check.report.elements?.length > 0 && (
            <table className="check-table" data-testid="check-elements">
              <thead><tr><th>Free element</th><th>Text</th><th>Image</th><th>On the page</th></tr></thead>
              <tbody>
                {check.report.elements.map((r: any) => (
                  <tr key={r.n}>
                    <td>{r.label} <span className="muted">{r.kind}</span></td>
                    <td>{r.size_pt === undefined ? '–' : `${r.size_pt} pt · ${r.font}`}</td>
                    <td>{r.kind !== 'image' ? '–' : r.vector ? 'vector' : `${r.dpi} dpi`}</td>
                    <td>{r.outside === 'all' ? 'outside' : r.outside === 'part' ? 'partly' : 'yes'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
      <details className="check-about">
        <summary>What is and is not checked</summary>
        <ul>
          <li><b>Text size</b>: the smallest text actually drawn in each graph panel (measured from the rendered graph), plus captions, scale-bar labels, text panels and panel letters. Text inside image files is not seen.</li>
          <li><b>Consistent styling</b>: font family and the sizes of axis titles, tick labels, legends and graph titles across graph panels. Colours, line widths and symbol sizes are not compared.</li>
          <li><b>Image resolution</b>: pixels of the stored image per inch at print size (after cropping), against 300 dpi. An image that was enlarged before import still passes; vector images are skipped.</li>
          <li><b>Page height</b>: against {MAX_HEIGHT_MM} mm (a Nature-style page). Limits differ between journals — check the current author guidelines.</li>
          <li><b>Free elements</b> (text, icons, shapes and images placed on the page): the size of every free text (super- and subscripts, which are 65 % of it, are not counted), the font families used in the whole figure (more than two are flagged), elements that are partly or completely outside the page, and the resolution of free raster images at their size on the page.</li>
          <li>Not checked: whether free text, icons or shapes overlap or hide the content of a panel or each other — look at the preview.</li>
          <li>Not checked: colour mode (RGB/CMYK), file size, line weights, whether colours are distinguishable (use the preview below), and image-integrity rules.</li>
        </ul>
      </details>
      <div className="field" style={{ marginTop: 10 }}>
        <div className="field-label">Colour-vision preview</div>
        <select value={cvd} aria-label="Colour-vision preview" onChange={(e) => setCvd(e.target.value)}>{CVD.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}</select>
        <div className="field-help">Simulates how the preview looks with a colour-vision deficiency (Machado et al. 2009, full severity) or in greyscale. Preview only — exports are not changed.</div>
      </div>
    </div></div>
  )
}

/** Page settings of a schematic canvas: size in millimetres and the page colour. */
function CanvasPage({ layout, set }: { layout: LayoutItem; set: (patch: Partial<LayoutItem>) => void }) {
  const c = layout.canvas!
  const wMm = layout.width * MM, hMm = c.height * MM
  const preset = JOURNAL_WIDTHS.flatMap((g) => g.items.map((i) => ({ ...i, group: g.group }))).find((i) => Math.abs(i.mm - wMm) < 0.06)
  const inch = (mm: number) => Math.round(mm / MM * 10000) / 10000
  const bg = c.background ?? ''
  const mode = bg === 'transparent' ? 'transparent' : /^#[0-9A-Fa-f]{6}$/.test(bg) && bg.toUpperCase() !== '#FFFFFF' ? 'custom' : 'white'
  return (
    <div className="opt-section" data-testid="canvas-page"><div className="opt-section-head" style={{ cursor: 'default' }}><span>Canvas</span></div><div className="opt-section-body">
      <div className="field">
        <div className="field-label">Journal width</div>
        <select value={preset ? `${preset.group}|${preset.mm}` : ''} aria-label="Journal width" onChange={(e) => { const mm = Number(e.target.value.split('|')[1]); if (mm) set({ width: inch(mm) }) }}>
          <option value="">Custom</option>
          {JOURNAL_WIDTHS.map((g) => <optgroup key={g.group} label={g.group}>{g.items.map((i) => <option key={i.mm} value={`${g.group}|${i.mm}`}>{i.label} — {i.mm} mm</option>)}</optgroup>)}
        </select>
      </div>
      <div className="pair">
        <Free label="Width (mm)" value={Math.round(wMm * 10) / 10} min={CANVAS_MIN_MM} onChange={(v) => set({ width: inch(Math.min(v, CANVAS_MAX_MM)) })} />
        <Free label="Height (mm)" value={Math.round(hMm * 10) / 10} min={CANVAS_MIN_MM} onChange={(v) => set({ canvas: { ...c, height: inch(Math.min(v, CANVAS_MAX_MM)) } })} />
      </div>
      <div className="field-help">Elements keep their place relative to the top-left corner and their size relative to the width: a wider canvas enlarges the drawing, a taller one adds room below.</div>
      <div className={`size-line ${hMm > MAX_HEIGHT_MM ? 'warn' : ''}`} data-testid="page-size">
        <b>{wMm.toFixed(1)} × {hMm.toFixed(1)} mm</b> ({layout.width.toFixed(2)} × {c.height.toFixed(2)} in)
        {hMm > MAX_HEIGHT_MM && <div><Icon name="warn" size={13} /> Taller than {MAX_HEIGHT_MM} mm, the usual maximum for a full page (Nature-style).</div>}
      </div>
      <div className="field">
        <div className="field-label">Background</div>
        <div className="segmented" data-testid="canvas-background">
          <button className={mode === 'white' ? 'on' : ''} onClick={() => set({ canvas: { ...c, background: '' } })}>White</button>
          <button className={mode === 'transparent' ? 'on' : ''} onClick={() => set({ canvas: { ...c, background: 'transparent' } })}>Transparent</button>
          <button className={mode === 'custom' ? 'on' : ''} onClick={() => set({ canvas: { ...c, background: mode === 'custom' ? bg : '#F3F4F6' } })}>Colour</button>
        </div>
        {mode === 'custom' && <div className="color-row" style={{ marginTop: 6 }}><input type="color" value={bg} aria-label="Background colour" onChange={(e) => set({ canvas: { ...c, background: e.target.value.toUpperCase() } })} /><span className="muted small">{bg}</span></div>}
        {mode === 'transparent' && <div className="field-help">The chequered pattern is only shown here. PNG, SVG, PDF and PowerPoint exports have no background; TIFF has no transparency and gets a white page.</div>}
      </div>
    </div></div>
  )
}

export function LayoutView({ layout }: { layout: LayoutItem }) {
  const graphs = useStore((s) => s.items).filter((i): i is GraphItem => i.kind === 'graph')
  const { patchLayout, deleteLayout, select } = useStore.getState()
  const { spec, key, count, panels, sizes, rects, heightIn: hIn, problems } = useLayoutSpec(layout)
  const [exporting, setExporting] = useState(false)
  const [picked, setPicked] = useState<string | null>(null)
  const importing = useImagesImporting()
  const [cvd, setCvd] = useState('none')
  const [tool, setTool] = useState<ImageTool>(null)
  const [annoSel, setAnnoSel] = useState<number | null>(null)
  const [annoStyle, setAnnoStyle] = useState<Partial<AnnoStyle>>({})
  const [autoColor, setAutoColor] = useState<Record<string, string>>({})
  const [matching, setMatching] = useState(false)
  const toast = useStore((s) => s.toast)
  const stage = useRef<HTMLDivElement>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const [box, setBox] = useState({ w: 800, h: 600 })
  const drag = useRef<number | null>(null)
  // free elements (text, icons, shapes) above the panels
  const lib = useIconLibrary()
  const { fonts } = useFonts()
  const catalog = useStore((s) => s.catalog)
  const layer = useRef<LayerHandle>(null)
  const freeImageInput = useRef<HTMLInputElement>(null)
  const [elTool, setElToolRaw] = useState<ElementTool>(null)
  const [elSelRaw, setElSelRaw] = useState<string[]>([])
  const [elEditing, setElEditing] = useState<string | null>(null)
  const [snap, setSnap] = useState(true)
  const [editPoints, setEditPoints] = useState<string | null>(null)
  const [elStyle, setElStyle] = useState<ElementStyle>(DEFAULT_STYLE)
  const [iconsOpen, setIconsOpen] = useState<null | { replace?: string }>(null)
  const paper = useRef<HTMLDivElement>(null)
  const isCanvas = !!layout.canvas
  /** there is a page to draw on: at least one panel, or a schematic canvas */
  const ready = count > 0 || isCanvas
  const [hints, setHints] = useState(() => { try { return localStorage.getItem('aui-figure-hints') !== 'off' } catch { return true } })
  const toggleHints = () => { const on = !hints; setHints(on); try { localStorage.setItem('aui-figure-hints', on ? 'on' : 'off') } catch { /* private mode */ } }

  useLayoutEffect(() => {
    const el = stage.current
    if (!el) return
    const ro = new ResizeObserver(() => setBox({ w: el.clientWidth, h: el.clientHeight }))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  useEffect(() => {
    if (layout.ranKey === key) return
    if (!ready) { patchLayout(layout.id, { status: 'incomplete', ranKey: key }); return }
    const ctrl = new AbortController()
    const t = window.setTimeout(async () => {
      patchLayout(layout.id, { status: 'running' })
      try {
        const res = await api.renderLayout(spec, ctrl.signal)
        if (ctrl.signal.aborted) return
        if (res.status === 'ok') patchLayout(layout.id, { status: 'ok', svg: res.svg, message: undefined, ranKey: key })
        else patchLayout(layout.id, { status: 'error', message: res.message, ranKey: key })
      } catch (e: any) {
        if (!ctrl.signal.aborted) patchLayout(layout.id, { status: 'error', message: e?.message ?? 'The request failed.', ranKey: key })
      }
    }, 300)
    return () => { window.clearTimeout(t); ctrl.abort() }
  }, [key, layout.ranKey, layout.id])   // eslint-disable-line react-hooks/exhaustive-deps

  const natW = layout.width * 96, natH = hIn * 96
  const scale = Math.max(0.15, Math.min((box.w - 56) / natW, (box.h - 56) / natH, 2))
  const set = (patch: Partial<LayoutItem>) => patchLayout(layout.id, patch)
  /** always read the latest layout: image imports finish asynchronously */
  const current = () => { const l = useStore.getState().layouts.find((x) => x.id === layout.id) ?? layout; return layoutPanels(l) }
  const setPanels = (next: LayoutPanel[]) => set(panelsPatch(next))
  const patchPanel = (id: string, patch: Partial<ImagePanel> | Partial<TextPanel>) => setPanels(current().map((p) => (p.id === id ? ({ ...p, ...patch } as LayoutPanel) : p)))
  const remove = (id: string) => { setPanels(current().filter((p) => p.id !== id)); if (picked === id) pick(null) }
  const move = (from: number, to: number) => {
    const next = [...panels]
    if (to < 0 || to >= next.length || from === to) return
    const [m] = next.splice(from, 1); next.splice(to, 0, m); setPanels(next)
  }
  const addGraph = (id: string) => setPanels([...current(), { id, kind: 'graph', graphId: id }])
  const addFiles = async (files: File[]) => { const ids = await addImagesToLayout(layout.id, files); if (ids.length) pick(ids[ids.length - 1]) }
  const letters = panelLetters(panels, layout.labels)
  const chosenGraphs = panels.filter((p): p is Extract<LayoutPanel, { kind: 'graph' }> => p.kind === 'graph').map((p) => p.graphId)
  const available = graphs.filter((g) => !chosenGraphs.includes(g.id))
  const pickedPanel = panels.find((p) => p.id === picked)
  const pickedIndex = panels.findIndex((p) => p.id === picked)
  const imagePanels = panels.filter((p): p is ImagePanel => p.kind === 'image')
  /** where each picture is on the page, read from the composed preview (only while it matches the panel list) */
  const frames = useMemo(() => { const f = pictureFrames(layout.svg); return f.length === imagePanels.length ? f : [] }, [layout.svg, imagePanels.length])
  const pick = (id: string | null) => { if (id) setElToolRaw(null); if (id !== picked) { setTool(null); setAnnoSel(null); setAnnoStyle((st) => ({ ...st, color: undefined })) } setPicked(id) }
  // a new annotation is white on a dark picture and black on a light one, until a colour is chosen
  useEffect(() => {
    const p = pickedPanel
    if (!p || p.kind !== 'image' || autoColor[p.id]) return
    const src = p.preview ?? (p.pdf ? '' : p.src)
    if (!src) return
    let alive = true
    const im = new Image()
    im.onload = () => {
      try {
        const c = document.createElement('canvas'); c.width = c.height = 24
        const g = c.getContext('2d')!
        g.fillStyle = '#fff'; g.fillRect(0, 0, 24, 24); g.drawImage(im, 0, 0, 24, 24)
        const d = g.getImageData(0, 0, 24, 24).data
        let sum = 0
        for (let i = 0; i < d.length; i += 4) sum += 0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2]
        if (alive) setAutoColor((m) => ({ ...m, [p.id]: sum / (d.length / 4) < 128 ? '#FFFFFF' : '#000000' }))
      } catch { /* keep the default */ }
    }
    im.src = src
    return () => { alive = false }
  }, [pickedPanel?.id, (pickedPanel as ImagePanel | undefined)?.src])   // eslint-disable-line react-hooks/exhaustive-deps
  const newStyle = (id: string): AnnoStyle => ({ color: annoStyle.color ?? autoColor[id] ?? '#FFFFFF', width: annoStyle.width ?? 1.5, size: annoStyle.size ?? 8, headSize: annoStyle.headSize ?? 8 })
  const applyMatch = (ids: string[]) => {
    const from = pickedPanel
    if (!from || from.kind !== 'image') return
    const missing: string[] = []
    let copied = 0
    setPanels(current().map((p) => {
      if (p.kind !== 'image' || !ids.includes(p.id)) return p
      const r = matchImageSettings(from, p)
      if (r.calibration === 'copied') copied++
      if (r.calibration === 'missing' && from.scaleBar.show) missing.push(p.name)
      return r.panel
    }))
    setMatching(false)
    toast(`Settings of “${from.name}” copied to ${ids.length} panel${ids.length === 1 ? '' : 's'}.`
      + (copied ? ` The calibration was copied to ${copied} panel${copied === 1 ? '' : 's'} with the same pixel size.` : '')
      + (missing.length ? ` No scale bar is drawn on ${missing.join(', ')} until you enter ${missing.length === 1 ? 'its' : 'their'} calibration: the pixel size differs from “${from.name}”, so its calibration does not apply.` : ''))
  }
  const wMm = layout.width * MM, hMm = hIn * MM
  const preset = JOURNAL_WIDTHS.flatMap((g) => g.items.map((i) => ({ ...i, group: g.group }))).find((i) => Math.abs(i.mm - wMm) < 0.06)
  const title = (p: LayoutPanel) => (p.kind === 'graph' ? graphs.find((g) => g.id === p.graphId)?.name ?? 'Graph' : p.kind === 'image' ? p.name : p.kind === 'text' ? p.title || p.body.split('\n')[0] || 'Text' : 'Blank space')
  const filter = CVD.find((c) => c.id === cvd)?.matrix ? `url(#cvd-${cvd})` : undefined

  const elements = layout.elements ?? []
  const elSel = elSelRaw.filter((id) => elements.some((e) => e.id === id))
  const setElSel = (ids: string[]) => { setElSelRaw(ids); if (ids.length) { setAnnoSel(null); setTool(null) } }
  const setElTool = (t: ElementTool) => { setElToolRaw(t); if (t) { setTool(null); setElSelRaw([]) } }
  const newStyleEl: ElementStyle = { ...elStyle, font: elStyle.font || fonts[0]?.id || 'Liberation Sans' }
  const pageH = hIn / layout.width                       // page height in units of its width
  const addElement = (e: FigElement) => { commitElements(layout.id, [...elementsOf(layout.id), e]); setElSel([e.id]) }
  /** The middle of the part of the page that can be seen right now (not scrolled away, not under the icon
   *  library), in units of the page width. */
  const visibleCentre = (): { x: number; y: number } => {
    const el = paper.current, st = stage.current
    if (!el || !st) return { x: 0.5, y: pageH / 2 }
    const r = el.getBoundingClientRect(), sr = st.getBoundingClientRect()
    let x0 = Math.max(r.left, sr.left, 0), x1 = Math.min(r.right, sr.right, window.innerWidth)
    const y0 = Math.max(r.top, sr.top, 0), y1 = Math.min(r.bottom, sr.bottom, window.innerHeight)
    const pk = document.querySelector('.icon-picker')?.getBoundingClientRect()
    if (pk && pk.bottom > y0 && pk.top < y1 && pk.right > x0 && pk.left < x1) {       // the library covers a part: use the wider strip beside it
      if (x1 - pk.right >= pk.left - x0) { if (x1 - pk.right > 40) x0 = pk.right } else if (pk.left - x0 > 40) x1 = pk.left
    }
    if (x1 <= x0 || y1 <= y0 || r.width <= 0) return { x: 0.5, y: pageH / 2 }
    return { x: ((x0 + x1) / 2 - r.left) / r.width, y: ((y0 + y1) / 2 - r.top) / r.width }
  }
  const placeIcon = (icon: IconDef, at?: { x: number; y: number }) => {
    const def = lib?.byId.get(icon.id)
    if (!def) return
    const size = defaultIconSize(pageH)
    let spot = at
    if (!spot) {          // a click: the middle of what is visible, stepping aside from what is already there
      const U = layout.width * 72, long = Math.max(def.w, def.h)
      const taken = elementsOf(layout.id).map((e) => { const c = drawnCentre(e, U, lib); return { x: c.x / U, y: c.y / U } })
      spot = freeSpot(visibleCentre(), { w: size * def.w / long, h: size * def.h / long }, pageH, taken)
    }
    addElement(newIcon(def, spot.x, spot.y, size))
    rememberIcon(icon.id)
  }
  const pickIcon = (icon: IconDef) => {
    const target = iconsOpen?.replace
    if (!target) { placeIcon(icon); return }
    const def = lib?.byId.get(icon.id)
    // the icon keeps its place, width and the colours of slots that the new icon has too
    patchElements(layout.id, [target], (e) => (e.kind !== 'icon' || !def ? e : { ...e, icon: icon.id, colors: Object.fromEntries(Object.entries(e.colors ?? {}).filter(([slot]) => slot in def.colors)) }))
    rememberIcon(icon.id)
    setIconsOpen(null)
  }
  // what connectors can hold on to among the panels: the pictures of image panels, else the panel's cell
  const panelTargets = useMemo(() => {
    let image = 0
    return new Map(panels.map((p, i) => {
      const f = p.kind === 'image' ? frames[image++] : undefined, r = rects[i]
      return [p.id, f ? { x: f.x * layout.width * 72, y: f.y * hIn * 72, w: f.w * layout.width * 72, h: f.h * hIn * 72 } : { x: (r?.x ?? 0) * 72, y: (r?.y ?? 0) * 72, w: (r?.w ?? 0) * 72, h: (r?.h ?? 0) * 72 }] as const
    }))
  }, [panels, frames, rects, layout.width, hIn])
  setPanelTargets(layout.id, panelTargets)
  const panelNames = Object.fromEntries(panels.map((p, i) => [p.id, letters[i] || String(i + 1)]))

  const addFreeImage = async (file: File) => {
    try {
      const res = await api.importImage(file)
      if (res.status !== 'ok') { toast(res.message, 'error'); return }
      const img = res.image, w = Math.min(0.15, pageH * 0.6 * img.width / img.height)
      addElement({ id: uid('el'), kind: 'image', name: String(img.name || 'Image'), src: img.src, ...(img.preview ? { preview: img.preview } : {}), px: img.width, py: img.height, ...depthOf(img), ...(img.levels ? { adjust: { black: img.levels.black, white: img.levels.white } } : {}),
        x: 0.5 - w / 2, y: Math.max(0, pageH / 2 - w * img.height / img.width / 2), w })
    } catch (e: any) { toast(e?.message ?? `“${file.name}” could not be added.`, 'error') }
  }
  const figurePalette = useMemo(() => {
    const out: string[] = []
    for (const g of graphs) {
      if (!chosenGraphs.includes(g.id)) continue
      const pal = catalog?.palettes.find((p) => p.id === (g.options.palette ?? 'vivid'))
      for (const c of pal?.colors ?? []) { const up = c.toUpperCase(); if (/^#[0-9A-F]{6}$/.test(up) && !out.includes(up)) out.push(up) }
    }
    return out
  }, [graphs.map((g) => `${g.id}:${g.options.palette}`).join('|'), chosenGraphs.join('|'), catalog])   // eslint-disable-line react-hooks/exhaustive-deps
  const onPaperDown = (e: React.MouseEvent) => {
    const t = e.target as HTMLElement
    if (t.closest('.el-edit')) return
    if (elEditing) return                                  // the click finishes typing (blur)
    if (!t.closest('.panel-frame')) paper.current?.focus({ preventScroll: true })
    layer.current?.paperDown(e)
  }
  const onPaperDoubleClick = (e: React.MouseEvent) => {
    const t = e.target as HTMLElement
    if (elTool || tool || t.closest('.panel-frame') || t.closest('.el') || t.closest('.el-edit') || !layer.current) return
    const p = layer.current.pointAt(e.clientX, e.clientY)
    const el = newText(p.x, p.y - newStyleEl.size * 0.6 / (layout.width * 72), newStyleEl)
    addElement(el); setElEditing(el.id)
  }

  return (
    <div className="split graph-split">
      <section className="content">
        <div className="content-head">
          <EditableText className="content-title" value={layout.name} onCommit={(v) => set({ name: v })} />
          <span className="muted small" data-testid="figure-size">{wMm.toFixed(0)} × {hMm.toFixed(0)} mm · {layout.width.toFixed(2)} × {hIn.toFixed(2)} in</span>
          <div className="content-actions">
            {(layout.status === 'running' || importing > 0) && <span className="status"><Spinner /> {importing > 0 ? 'Adding image…' : 'Composing…'}</span>}
            {!isCanvas && <StyleMenu graphIds={chosenGraphs} label="Style panels" />}
            <button className="btn primary" disabled={!ready} onClick={() => setExporting(true)}><Icon name="download" /> Export</button>
            <MenuButton className="btn" items={[{ label: 'New schematic (free canvas)…', icon: 'plus', onClick: () => openNewSchematic() }, { divider: true },
              { label: 'Delete', icon: 'trash', danger: true, onClick: () => deleteLayout(layout.id) }]}><Icon name="more" /></MenuButton>
          </div>
        </div>
        <div className="graph-stage" ref={stage}>
          {!ready && (
            <div className="empty-state"><Icon name="layers" size={28} /><h3>Build a multi-panel figure</h3>
              <p>Add graphs, images (micrographs, blots, gels, schematics) and text on the right — or drop image files here.</p>
              <p><button className="btn" data-testid="empty-new-schematic" onClick={() => openNewSchematic()}><Icon name="plus" size={13} /> New schematic (free canvas)…</button></p></div>
          )}
          {ready && layout.status === 'error' && (
            <div className="error-box"><Icon name="warn" size={18} /><div><div className="error-title">This figure could not be composed</div><p>{layout.message}</p></div></div>
          )}
          {ready && layout.svg && layout.status !== 'error' && (
            <div ref={paper} tabIndex={0} className={`graph-paper figure-paper ${layout.status === 'running' ? 'stale' : ''} ${isCanvas && canvasBackground(layout) === null ? 'checker' : ''}`} style={{ width: natW * scale, height: natH * scale, filter }} data-testid="figure-paper"
              onMouseDown={onPaperDown} onDoubleClick={onPaperDoubleClick} onContextMenu={(e) => { const t = e.target as HTMLElement; if (!t.closest('.panel-frame.on') && !t.closest('.el-edit')) layer.current?.paperMenu(e) }}
              onDragOver={(e) => { if (e.dataTransfer.types.includes(ICON_DRAG)) { e.preventDefault(); e.dataTransfer.dropEffect = 'copy' } }}
              onDrop={(e) => { const id = e.dataTransfer.getData(ICON_DRAG); const icon = id && lib?.byId.get(id); if (icon && layer.current) { e.preventDefault(); e.stopPropagation(); placeIcon(icon, layer.current.pointAt(e.clientX, e.clientY)) } }}>
              <img src={svgUrl(layout.svg)} alt={layout.name} draggable={false} style={{ width: '100%', height: '100%' }} />
              {imagePanels.map((p, i) => {
                const f = frames[i]
                if (!f) return null
                const on = p.id === picked
                return (
                  <div key={p.id} className={`panel-frame ${on ? 'on' : ''}`} data-panel={p.id} title={on ? undefined : `${p.name} — click to edit`}
                    style={{ left: `${f.x * 100}%`, top: `${f.y * 100}%`, width: `${f.w * 100}%`, height: `${f.h * 100}%` }} onMouseDown={on ? undefined : () => pick(p.id)}>
                    {on && <ImageAnnoLayer panel={p} frame={f} ptPx={scale * 96 / 72} tool={tool} selected={annoSel} onSelect={setAnnoSel} onToolDone={() => setTool(null)}
                      onChange={(patch) => patchPanel(p.id, patch)} style={newStyle(p.id)} />}
                  </div>
                )
              })}
              <ElementLayer ref={layer} layoutId={layout.id} elements={elements} W={layout.width * 72} H={hIn * 72} ptPx={scale * 96 / 72} tool={elTool} setTool={setElTool}
                selected={elSel} onSelect={setElSel} editing={elEditing} setEditing={setElEditing} snap={snap} style={newStyleEl} lib={lib}
                panelRects={rects.map((r) => ({ x: r.x * 72, y: r.y * 72, w: r.w * 72, h: r.h * 72 }))} panels={panelTargets} editPoints={editPoints} setEditPoints={setEditPoints} />
            </div>
          )}
          {ready && !layout.svg && layout.status !== 'error' && <div className="empty-state"><Spinner size={22} /><p>Composing…</p></div>}
          <svg width="0" height="0" style={{ position: 'absolute' }} aria-hidden="true">
            {CVD.filter((c) => c.matrix).map((c) => <filter key={c.id} id={`cvd-${c.id}`} colorInterpolationFilters={c.id === 'grey' ? 'sRGB' : 'linearRGB'}><feColorMatrix type="matrix" values={c.matrix} /></filter>)}
          </svg>
        </div>
        {ready && <div className={`figure-hints ${hints ? '' : 'closed'}`} data-testid="figure-hints">
            <button className="link" onClick={toggleHints} title={hints ? 'Hide the shortcuts' : 'Show the shortcuts for working on the figure'}>{hints ? 'Shortcuts ▾' : 'Shortcuts ▸'}</button>
            {hints && <span>
              <b>Drag</b> move · <b>Shift</b>-drag straight · <b>Alt/⌥</b>-drag copy · <b>Ctrl/⌘</b> while dragging: no snapping · <b>Arrows</b> nudge (Shift ×10) · <b>Tab</b> next element · <b>Esc</b> deselect ·
              {' '}<b>Ctrl/⌘ Z / Y</b> undo, redo · <b>Ctrl/⌘ D</b> duplicate · <b>Ctrl/⌘ G</b> group · <b>[ ]</b> order · <b>Del</b> remove · <b>Double-click</b> text / empty space · <b>Enter</b> edit the points of a drawn shape · drop a line end on an object to attach it (<b>Alt/⌥</b>: not) · <b>Right-click</b> menu ·
              {' '}several selected: drag a corner to scale (Shift: text sizes too), the round handle to turn
            </span>}
          </div>}
      </section>
      <aside className="panel right">
        <div className="panel-head"><div><div className="panel-title">{isCanvas ? 'Schematic' : 'Figure layout'}</div><div className="panel-sub">{isCanvas ? 'A free canvas for text, icons, shapes and images' : 'Graphs, images and text on one page with panel labels'}</div></div>
          <button className="btn ghost small" data-testid="figure-help" title="How to make a clear figure: templates, arrows, drawing, microscopy images" onClick={() => useStore.getState().setUi({ help: { tab: 'figures' } })}><Icon name="info" size={13} /> Guide</button></div>
        <div className="options">
          {!isCanvas && <div className="opt-section plain"><div className="opt-section-body">
            <div className="field">
              <div className="field-label">Panels (drag or use the arrows to reorder)</div>
              <div className="layout-list">
                {panels.map((p, i) => (
                  <div key={p.id} className={`layout-row ${picked === p.id ? 'on' : ''}`} data-kind={p.kind} draggable onDragStart={() => { drag.current = i }} onDragOver={(e) => e.preventDefault()}
                    onDrop={(e) => { if (e.dataTransfer.files.length) return; const from = drag.current; drag.current = null; if (from !== null) move(from, i) }}
                    onClick={() => pick(p.kind === 'image' || p.kind === 'text' ? p.id : null)}>
                    <span className={`layout-badge ${letters[i] ? '' : 'quiet'}`}>{letters[i] || (p.kind === 'text' ? 'T' : p.kind === 'blank' ? '' : '•')}</span>
                    {p.kind === 'graph'
                      ? <button className="link layout-name" onClick={(e) => { e.stopPropagation(); select({ kind: 'graph', id: p.graphId }) }} title="Open this graph">{title(p)}</button>
                      : <span className="layout-name" title={p.kind === 'blank' ? 'An empty cell' : 'Click to edit'}>{title(p)}</span>}
                    <span className="layout-kind">{p.kind}</span>
                    <button className="icon-btn small" disabled={i === 0} onClick={(e) => { e.stopPropagation(); move(i, i - 1) }} title="Move up" aria-label="Move up"><Icon name="chevronUp" size={12} /></button>
                    <button className="icon-btn small" disabled={i === panels.length - 1} onClick={(e) => { e.stopPropagation(); move(i, i + 1) }} title="Move down" aria-label="Move down"><Icon name="chevronDown" size={12} /></button>
                    <button className="icon-btn small" onClick={(e) => { e.stopPropagation(); remove(p.id) }} title="Remove from figure" aria-label="Remove from figure"><Icon name="x" size={12} /></button>
                  </div>
                ))}
                {!panels.length && <div className="muted small">No panels yet.</div>}
              </div>
            </div>
            {available.length > 0 && (
              <div className="field">
                <div className="field-label">Add a graph</div>
                <select value="" onChange={(e) => { if (e.target.value) addGraph(e.target.value) }}>
                  <option value="">Choose…</option>
                  {available.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}
                </select>
              </div>
            )}
            <div className="field">
              <div className="add-row">
                <button className="btn small" onClick={() => fileInput.current?.click()} title="PNG, JPEG, TIFF, GIF, WebP, BMP, SVG or PDF"><Icon name="upload" size={13} /> Add image</button>
                <button className="btn small" onClick={() => { const p = newTextPanel(); setPanels([...current(), p]); pick(p.id) }}><Icon name="plus" size={13} /> Add text</button>
                <button className="btn small" onClick={() => setPanels([...current(), { id: uid('pb'), kind: 'blank' }])} title="An empty cell that leaves a gap"><Icon name="plus" size={13} /> Add blank</button>
              </div>
              <input ref={fileInput} type="file" accept={IMAGE_ACCEPT} multiple hidden data-testid="image-input" onChange={(e) => { const files = [...(e.target.files ?? [])]; e.target.value = ''; if (files.length) addFiles(files) }} />
              <div className="field-help">Images are stored inside the project. Very large images are reduced to 4000 px on the long side. A PDF file gives one page (the first; another page can be chosen in the panel's settings).</div>
            </div>
          </div></div>}
          {ready && <ElementPanel layout={layout} U={layout.width * 72} lib={lib} selected={elSel} onSelect={setElSel} tool={elTool} setTool={setElTool} snap={snap} setSnap={setSnap}
            setStyle={(patch) => setElStyle((st) => ({ ...st, ...patch }))} openIcons={(replace) => setIconsOpen(iconsOpen && !replace ? null : { replace })} iconsOpen={!!iconsOpen}
            onAddImage={() => freeImageInput.current?.click()} onEditText={(id) => { setElSel([id]); setElEditing(id) }} palette={figurePalette}
            editPoints={editPoints} setEditPoints={setEditPoints} panelNames={panelNames} />}
          <input ref={freeImageInput} type="file" accept={IMAGE_ACCEPT} hidden data-testid="free-image-input" onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) addFreeImage(f) }} />
          {pickedPanel?.kind === 'image' && <ImageEditor key={pickedPanel.id} panel={pickedPanel} size={sizes[pickedIndex]} problem={problems.find((x) => x.id === pickedPanel.id)?.text} set={(patch) => patchPanel(pickedPanel.id, patch)}
            anno={{ tool, setTool, selected: annoSel, setSelected: setAnnoSel, setStyle: (patch) => setAnnoStyle((st) => ({ ...st, ...patch })) }}
            others={imagePanels.filter((p) => p.id !== pickedPanel.id)} onMatch={() => setMatching(true)}
            onReplace={(file, page) => { replaceImageInLayout(layout.id, pickedPanel.id, file, page) }} />}
          {pickedPanel?.kind === 'text' && <TextEditor panel={pickedPanel} set={(patch) => patchPanel(pickedPanel.id, patch)} />}
          {isCanvas && <CanvasPage layout={layout} set={set} />}
          {!isCanvas && <><div className="opt-section"><div className="opt-section-head" style={{ cursor: 'default' }}><span>Arrangement</span></div><div className="opt-section-body">
            <div className="template-grid">
              {TEMPLATES.map((t) => {
                const n = Math.max(count, t.id === 'grid' || t.id === 'row' || t.id === 'column' ? 2 : 3)
                const { cols: tc, cells } = layoutCells(t.id, Math.min(n, 6), layout.cols)
                const tr = layoutRows(cells)
                return (
                  <button key={t.id} className={`template ${(layout.template ?? 'grid') === t.id ? 'on' : ''}`} title={t.hint} onClick={() => set({ template: t.id })}>
                    <svg viewBox={`0 0 ${tc * 10} ${tr * 8}`} preserveAspectRatio="xMidYMid meet">
                      {cells.map((c, i) => <rect key={i} x={c.col * 10 + 0.800} y={c.row * 8 + 0.800} width={c.colspan * 10 - 1.600} height={c.rowspan * 8 - 1.600} rx="1.200" />)}
                    </svg>
                    <span>{t.label}</span>
                  </button>
                )
              })}
            </div>
            {(layout.template ?? 'grid') === 'grid' || layout.template === 'hero+grid' ? <Num label="Columns" value={layout.cols} min={1} max={6} step={1} onChange={(v) => set({ cols: v })} /> : null}
            <div className="field">
              <div className="field-label">Figure title</div>
              <input type="text" value={layout.title ?? ''} placeholder="none" onChange={(e) => set({ title: e.target.value })} />
            </div>
            <div className="field-help">Panels fill the cells of the arrangement in list order; any kind of panel can go in any cell. Add a blank panel to leave a gap.</div>
          </div></div>
          <div className="opt-section"><div className="opt-section-head" style={{ cursor: 'default' }}><span>Page</span></div><div className="opt-section-body">
            <div className="field">
              <div className="field-label">Journal width</div>
              <select value={preset ? `${preset.group}|${preset.mm}` : ''} aria-label="Journal width" onChange={(e) => { const mm = Number(e.target.value.split('|')[1]); if (mm) set({ width: Math.round(mm / MM * 10000) / 10000 }) }}>
                <option value="">Custom</option>
                {JOURNAL_WIDTHS.map((g) => <optgroup key={g.group} label={g.group}>{g.items.map((i) => <option key={i.mm} value={`${g.group}|${i.mm}`}>{i.label} — {i.mm} mm</option>)}</optgroup>)}
              </select>
              <div className="field-help">Typical values. Journals differ and change their rules — check the current author guidelines of your journal.</div>
            </div>
            <Num label={`Page width (inches) — ${wMm.toFixed(1)} mm`} value={Math.round(layout.width * 100) / 100} min={2} max={20} step={0.05} onChange={(v) => set({ width: v })} />
            <Num label={`Panel height (inches) — ${(layout.panelHeight * MM).toFixed(1)} mm`} value={layout.panelHeight} min={0.8} max={10} step={0.1} onChange={(v) => set({ panelHeight: v })} />
            <Num label="Gap between panels (inches)" value={layout.gap} min={0} max={1} step={0.05} onChange={(v) => set({ gap: v })} />
            <div className={`size-line ${hMm > MAX_HEIGHT_MM ? 'warn' : ''}`} data-testid="page-size">
              <b>{wMm.toFixed(1)} × {hMm.toFixed(1)} mm</b> ({layout.width.toFixed(2)} × {hIn.toFixed(2)} in)
              {hMm > MAX_HEIGHT_MM && <div><Icon name="warn" size={13} /> Taller than {MAX_HEIGHT_MM} mm, the usual maximum for a full page (Nature-style). Reduce the panel height or split the figure.</div>}
            </div>
            <div className="field">
              <div className="field-label">Panel labels</div>
              <div className="segmented">
                {(['A', 'a', '1', 'none'] as const).map((l) => <button key={l} className={layout.labels === l ? 'on' : ''} onClick={() => set({ labels: l })}>{l === 'none' ? 'None' : l === 'A' ? 'A, B, C' : l === 'a' ? 'a, b, c' : '1, 2, 3'}</button>)}
              </div>
            </div>
            <Num label="Label size (pt)" value={layout.labelSize} min={6} max={36} step={1} onChange={(v) => set({ labelSize: v })} />
            <div className="field-help">Each graph is redrawn at the size of its panel, so text stays the same size in every panel. Style the graphs themselves in their own Format panels.</div>
          </div></div></>}
          {ready && <FigureCheck layout={layout} specKey={key} heightIn={hIn} cvd={cvd} setCvd={setCvd} />}
        </div>
      </aside>
      {iconsOpen && <IconPicker lib={lib} replacing={iconsOpen.replace ? (() => { const e = elements.find((x) => x.id === iconsOpen.replace); return e?.kind === 'icon' ? lib?.byId.get(e.icon)?.name ?? e.icon : undefined })() : undefined}
        onPick={pickIcon} onClose={() => { setIconsOpen(null); paper.current?.focus({ preventScroll: true }) }} />}
      {exporting && <ExportLayout layout={layout} onClose={() => setExporting(false)} />}
      {matching && pickedPanel?.kind === 'image' && <MatchSettings source={pickedPanel} others={imagePanels.filter((p) => p.id !== pickedPanel.id)} onApply={applyMatch} onClose={() => setMatching(false)} />}
    </div>
  )
}
