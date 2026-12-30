/* The plate reader page: import a read, mark the wells by dragging, check the controls, make data tables. */
import { useEffect, useMemo, useRef, useState } from 'react'
import { useStore } from '../store'
import { download, safeName } from '../format'
import {
  DEFAULT_SETTINGS, FORMATS, ROLES, addPlate, deletePlateLayout, fitWells, markWells, patchPlate, plateApi, rowLabel,
  sampleColor, savePlateLayout, wellId,
} from '../plates'
import type { PlateDoc, PlateExample, PlateResult, PlateSettings, Series, WellMark, WellRole } from '../plates'
import { EditableText, Icon, MenuButton, Modal, Spinner } from './ui'
import type { MenuEntry } from './ui'

type View = 'layout' | 'raw' | 'corrected' | 'normalised'
type Cell = [number, number]

const show = (v: number | null | undefined, digits = 3) =>
  v === null || v === undefined || !Number.isFinite(v) ? '–' : Math.abs(v) >= 10000 ? v.toExponential(1) : String(Number(v.toPrecision(digits)))

/** Single-hue ramp for signals, blue–white–red around zero for percent effect. */
function heat(t: number, diverging: boolean): { background: string; color: string } {
  const stops = diverging ? [[33, 102, 172], [247, 247, 247], [178, 24, 43]] : [[240, 244, 255], [129, 140, 248], [30, 27, 75]]
  const x = Math.min(Math.max(t, 0), 1) * 2
  const i = x >= 1 ? 1 : 0
  const [r, g, b] = stops[i].map((v, k) => Math.round(v + (stops[i + 1][k] - v) * (x - i)))
  return { background: `rgb(${r},${g},${b})`, color: 0.299 * r + 0.587 * g + 0.114 * b > 140 ? '#0f172a' : '#fff' }
}

export function PlateView({ plate }: { plate: PlateDoc }) {
  const layouts = useStore((s) => s.plateLayouts)
  const { toast, addWireSheets, addGraph, addAnalysis, setOptions } = useStore.getState()
  const [result, setResult] = useState<PlateResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [view, setView] = useState<View>('layout')
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [help, setHelp] = useState(false)
  const [replace, setReplace] = useState(false)
  const file = useRef<HTMLInputElement>(null)
  const layoutFile = useRef<HTMLInputElement>(null)

  const [name, setName] = useState('Compound A')
  const [conc, setConc] = useState('')
  const [unit, setUnit] = useState('µM')
  const [useSeries, setUseSeries] = useState(false)
  const [start, setStart] = useState('10')
  const [factor, setFactor] = useState('3')
  const [direction, setDirection] = useState<Series['direction']>('right')

  useEffect(() => { setSelected(new Set()) }, [plate.id, plate.format])
  const key = JSON.stringify([plate.reads, plate.wells, plate.format, plate.settings])
  useEffect(() => {
    if (!plate.reads.length) { setResult(null); setError(null); return }
    const abort = new AbortController()
    const timer = window.setTimeout(async () => {
      setBusy(true)
      try {
        const res = await plateApi.analyze(plate, abort.signal)
        if (res.status === 'ok') { setResult(res.result); setError(null) } else { setError(res.message) }
        setBusy(false)
      } catch (e) {
        if (!abort.signal.aborted) { setError('The server could not be reached.'); setBusy(false) }
      }
    }, 150)
    return () => { window.clearTimeout(timer); abort.abort() }
  }, [key])   // eslint-disable-line react-hooks/exhaustive-deps

  const set = (patch: Partial<PlateSettings>) => patchPlate(plate.id, { settings: { ...plate.settings, ...patch } })

  /* ---------------------------------------------------------- importing */
  const load = async (job: ReturnType<typeof plateApi.parseText>, title?: string) => {
    setBusy(true)
    try {
      const res = await job
      if (res.status !== 'ok') { toast(res.message, 'error'); return }
      const format = Math.max(res.format, plate.reads.length ? res.format : plate.format > res.format && Object.keys(plate.wells).length ? plate.format : res.format)
      patchPlate(plate.id, {
        reads: res.reads, format, wells: fitWells(plate.wells, format),
        settings: { ...plate.settings, read: 0, reference_read: null },
        ...(title && !plate.reads.length && /^Plate \d+$/.test(plate.name) ? { name: title } : {}),
      })
      setReplace(false)
      res.warnings.forEach((w) => toast(w))
      toast(`Read ${res.reads.length} plate read${res.reads.length > 1 ? 's' : ''} of a ${format}-well plate.`)
    } catch {
      toast('The file could not be read.', 'error')
    } finally { setBusy(false) }
  }
  const loadFile = (f: File) => load(plateApi.parseFile(f), f.name.replace(/\.[^.]+$/, ''))

  useEffect(() => {
    const onPaste = (e: ClipboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || document.querySelector('.modal-backdrop')) return
      const text = e.clipboardData?.getData('text/plain') ?? ''
      if (text.trim().split(/\r?\n/).length < 2 && !text.includes('\t')) return
      e.preventDefault()
      load(plateApi.parseText(text))
    }
    window.addEventListener('paste', onPaste)
    return () => window.removeEventListener('paste', onPaste)
  })

  const openExample = (ex: PlateExample) => {
    const doc = { name: ex.name, format: ex.format, reads: ex.reads, wells: ex.layout.wells, settings: { ...DEFAULT_SETTINGS, ...ex.settings } }
    if (!plate.reads.length && !Object.keys(plate.wells).length) patchPlate(plate.id, doc)
    else addPlate(doc)
  }

  /* ------------------------------------------------------------ marking */
  const names = useMemo(() => [...new Set(Object.values(plate.wells).filter((w) => w.role === 'sample').map((w) => w.name ?? ''))], [plate.wells])
  const apply = (role: WellRole | null) => {
    if (!selected.size) { toast('First drag across the wells to mark.'); return }
    let mark: WellMark | null = null
    let series: Series | undefined
    if (role) {
      mark = { role }
      if (role === 'sample' || role === 'standard') {
        mark.name = role === 'sample' ? name.trim() || 'Sample' : 'Standard'
        const c = conc.trim() === '' ? null : Number(conc.replace(',', '.'))
        if (c !== null && !(Number.isFinite(c) && c >= 0)) { toast('The concentration must be a number of 0 or more.', 'error'); return }
        mark.conc = c
        mark.unit = unit.trim()
        if (useSeries) {
          const s = Number(start.replace(',', '.')), f = Number(factor.replace(',', '.'))
          if (!(s > 0 && f > 0)) { toast('A dilution series needs a start concentration and a factor above zero.', 'error'); return }
          series = { start: s, factor: f, direction }
        }
        if (role === 'standard' && !useSeries && c === null) { toast('Give the concentration of this standard, or switch on the dilution series.', 'error'); return }
      }
    }
    patchPlate(plate.id, { wells: markWells(plate.wells, [...selected], mark, series) })
  }

  /* ------------------------------------------------------------ layouts */
  const applyLayout = (l: { format: number; wells: Record<string, WellMark> }) => {
    const format = plate.reads.length ? plate.format : l.format
    const wells = fitWells(l.wells, format)
    patchPlate(plate.id, { format, wells })
    const lost = Object.keys(l.wells).length - Object.keys(wells).length
    if (lost) toast(`${lost} well(s) of the layout do not fit on a ${format}-well plate.`)
    else if (l.format !== format) toast(`This layout was made for a ${l.format}-well plate; check where the wells landed.`)
  }
  const importLayout = async (f: File) => {
    try {
      const l = JSON.parse(await f.text())
      if (!FORMATS[l.format] || typeof l.wells !== 'object' || !l.wells) throw new Error()
      const wells: Record<string, WellMark> = {}
      for (const [id, m] of Object.entries<any>(l.wells)) {
        if (!ROLES.some((r) => r.id === m?.role)) throw new Error()
        wells[id] = { role: m.role, name: String(m.name ?? ''), conc: typeof m.conc === 'number' ? m.conc : null, unit: String(m.unit ?? '') }
      }
      applyLayout({ format: l.format, wells })
    } catch { toast('This is not a plate layout file.', 'error') }
  }
  const hasMarks = Object.keys(plate.wells).length > 0
  const layoutMenu: MenuEntry[] = [
    { label: 'Save this layout…', icon: 'save', disabled: !hasMarks, onClick: () => { const n = prompt('Name of the layout', plate.name)?.trim(); if (n) { savePlateLayout(n, plate.format, plate.wells); toast(`Layout “${n}” saved in this browser.`) } } },
    { label: 'Export layout to a file', icon: 'download', disabled: !hasMarks, onClick: () => download(new Blob([JSON.stringify({ format: plate.format, wells: plate.wells }, null, 1)], { type: 'application/json' }), `${safeName(plate.name)}.layout.json`) },
    { label: 'Import layout from a file…', icon: 'upload', onClick: () => layoutFile.current?.click() },
    { label: 'Clear all marks', icon: 'x', disabled: !hasMarks, onClick: () => patchPlate(plate.id, { wells: {} }) },
    ...(layouts.length ? [{ divider: true } as MenuEntry] : []),
    ...layouts.map((l): MenuEntry => ({ label: `Use “${l.name}”`, icon: 'layers', hint: `${l.format} wells`, onClick: () => applyLayout(l) })),
    ...(layouts.length ? [{ divider: true } as MenuEntry, ...layouts.map((l): MenuEntry => ({ label: `Delete saved “${l.name}”`, icon: 'trash', danger: true, onClick: () => deletePlateLayout(l.id) }))] : []),
  ]

  /* ------------------------------------------------------------- tables */
  const lastSheet = () => useStore.getState().sheets.slice(-1)[0]
  const makeDoseResponse = () => {
    addWireSheets([result!.tables.dose_response!])
    const sheet = lastSheet()
    const analysis = addAnalysis(sheet.id, 'nonlinear_regression')
    addGraph(sheet.id, 'dose_response')
    toast(`Dose–response table ready${analysis ? ', with a curve fit and a graph in the sidebar' : ''}.`)
  }
  const makeStandardCurve = () => {
    const t = result!.tables.standard_curve!
    addWireSheets([t])
    const id = addAnalysis(lastSheet().id, 'interpolate_standard_curve')
    if (id) setOptions(id, { x: t.x, y: t.y, label: t.label })
    toast('Standard-curve table ready; the unknowns are interpolated in the result.')
  }
  const makeHeatmap = () => {
    const g = result!.tables.grid
    addWireSheets([g])
    addGraph(lastSheet().id, 'heatmap', { columns: g.values, label: g.row, show_values: plate.format <= 96, value_digits: result!.normalise === 'percent_effect' ? 0 : 2, colormap: result!.normalise === 'percent_effect' ? 'rdbu' : 'viridis', title: plate.name })
  }
  const makeTable = (t: PlateResult['tables']['wells']) => { addWireSheets([t]); toast(`Table “${t.name}” added.`) }

  const drop = {
    onDragOver: (e: React.DragEvent) => { if (e.dataTransfer.types.includes('Files')) { e.preventDefault(); e.stopPropagation() } },
    onDrop: (e: React.DragEvent) => { if (!e.dataTransfer.files.length) return; e.preventDefault(); e.stopPropagation(); loadFile(e.dataTransfer.files[0]) },
  }
  const role = (r: WellRole) => ROLES.find((x) => x.id === r)!
  const views: [View, string][] = [['layout', 'Layout'], ['raw', 'Raw'], ['corrected', 'Blank-corrected'], ...(result && result.normalise !== 'none' ? [['normalised', result.value_label] as [View, string]] : [])]
  const shownView: View = view === 'normalised' && (!result || result.normalise === 'none') ? 'corrected' : view

  return (
    <div className="plate-view" {...drop}>
      <div className="plate-bar">
        <Icon name="grid" />
        <EditableText className="plate-title" value={plate.name} onCommit={(v) => patchPlate(plate.id, { name: v })} />
        {busy && <Spinner />}
        <div className="plate-bar-actions">
          <label className="plate-inline">Plate
            <select value={plate.format} onChange={(e) => { const f = Number(e.target.value); patchPlate(plate.id, { format: f, wells: fitWells(plate.wells, f) }) }}>
              {Object.keys(FORMATS).map((f) => <option key={f} value={f}>{f} wells</option>)}
            </select>
          </label>
          {plate.reads.length > 0 && <button className="btn" onClick={() => setReplace(true)}><Icon name="upload" size={14} /> Import another read</button>}
          <MenuButton className="btn" items={layoutMenu}><Icon name="layers" size={14} /> Layout <Icon name="down" size={12} /></MenuButton>
          <ExampleMenu onPick={openExample} />
          <button className="btn ghost" onClick={() => setHelp(true)}><Icon name="info" size={14} /> How this works</button>
        </div>
        <input ref={file} type="file" hidden accept=".csv,.tsv,.txt,.xlsx,.xls" onChange={(e) => { if (e.target.files?.[0]) loadFile(e.target.files[0]); e.target.value = '' }} />
        <input ref={layoutFile} type="file" hidden accept=".json" onChange={(e) => { if (e.target.files?.[0]) importLayout(e.target.files[0]); e.target.value = '' }} />
      </div>

      {!plate.reads.length
        ? <div className="plate-body"><div className="plate-main"><ImportPanel onFile={() => file.current?.click()} onText={(t) => load(plateApi.parseText(t))} onExample={openExample} /></div></div>
        : (
          <div className="plate-body">
            <div className="plate-main">
              <div className="plate-tools">
                <div className="segmented">{views.map(([v, label]) => <button key={v} className={shownView === v ? 'on' : ''} onClick={() => setView(v)}>{label}</button>)}</div>
                <span className="muted">{selected.size ? `${selected.size} well${selected.size > 1 ? 's' : ''} selected` : 'Drag across wells, row letters or column numbers to select'}</span>
                {selected.size > 0 && <button className="link" onClick={() => setSelected(new Set())}>Clear selection</button>}
              </div>
              <Grid plate={plate} result={result} view={shownView} names={names} selected={selected} onSelect={setSelected} />
              <div className="plate-mark">
                <div className="plate-roles">
                  <span className="field-label">Mark the selected wells as</span>
                  {ROLES.map((r) => (
                    <button key={r.id} className="btn small" title={r.hint} disabled={!selected.size} onClick={() => apply(r.id)}>
                      <span className="plate-swatch" style={{ background: r.color }} />{r.label}
                    </button>
                  ))}
                  <button className="btn small ghost" disabled={!selected.size} onClick={() => apply(null)}>Erase</button>
                </div>
                <div className="plate-fields">
                  <label>Sample name<input type="text" value={name} onChange={(e) => setName(e.target.value)} /></label>
                  <label>Concentration<input type="text" inputMode="decimal" value={conc} disabled={useSeries} placeholder={useSeries ? 'from series' : 'none'} onChange={(e) => setConc(e.target.value)} /></label>
                  <label>Unit<input type="text" value={unit} onChange={(e) => setUnit(e.target.value)} /></label>
                  <label className="field check"><input type="checkbox" checked={useSeries} onChange={(e) => setUseSeries(e.target.checked)} /> Dilution series</label>
                  {useSeries && <>
                    <label>Highest (first)<input type="text" inputMode="decimal" value={start} onChange={(e) => setStart(e.target.value)} /></label>
                    <label>Dilution factor<input type="text" inputMode="decimal" value={factor} onChange={(e) => setFactor(e.target.value)} /></label>
                    <label>Direction<select value={direction} onChange={(e) => setDirection(e.target.value as Series['direction'])}><option value="right">left → right</option><option value="left">right → left</option><option value="down">top → bottom</option><option value="up">bottom → top</option></select></label>
                  </>}
                </div>
                <div className="field-help">Names, concentrations and the series apply to samples and standards. Wells with the same role, name and concentration are replicates.</div>
              </div>
              {result && result.groups.length > 0 && <Groups result={result} />}
            </div>

            <aside className="plate-side">
              <h3>Calculation</h3>
              {plate.reads.length > 1 && <>
                <label>Read<select value={plate.settings.read} onChange={(e) => set({ read: Number(e.target.value) })}>{plate.reads.map((r, i) => <option key={i} value={i}>{r.name}</option>)}</select></label>
                <label>Reference read<select value={plate.settings.reference_read ?? ''} onChange={(e) => set({ reference_read: e.target.value === '' ? null : Number(e.target.value) })}><option value="">None</option>{plate.reads.map((r, i) => i !== plate.settings.read && <option key={i} value={i}>{r.name}</option>)}</select></label>
                {plate.settings.reference_read !== null && <label>Use the reference by<select value={plate.settings.reference} onChange={(e) => set({ reference: e.target.value as PlateSettings['reference'] })}><option value="subtract">subtracting it</option><option value="ratio">dividing by it (ratio)</option></select></label>}
              </>}
              <label>Blank subtraction<select value={plate.settings.blank} onChange={(e) => set({ blank: e.target.value as PlateSettings['blank'] })}><option value="mean">Mean of the blanks</option><option value="median">Median of the blanks</option><option value="none">None</option></select></label>
              <label>Normalization<select value={plate.settings.normalise} onChange={(e) => set({ normalise: e.target.value as PlateSettings['normalise'] })}><option value="none">None</option><option value="percent_effect">% effect (negative 0, positive 100)</option><option value="percent_of_negative">% of negative control</option><option value="fold">Fold of negative control</option></select></label>
              <label>Flag replicate CV above (%)<input type="number" min={1} value={plate.settings.cv_limit} onChange={(e) => set({ cv_limit: Number(e.target.value) || 20 })} /></label>

              {error && <div className="plate-note error"><Icon name="warn" size={14} /> {error}</div>}
              {result && !error && <>
                <h3>Quality control</h3>
                <Quality result={result} />
                {result.warnings.map((w, i) => <div key={i} className="plate-note"><Icon name="warn" size={14} /> {w}</div>)}
                <h3>Make data tables</h3>
                <div className="plate-outputs">
                  <button className="btn primary" disabled={!result.tables.dose_response} title={result.tables.dose_response ? '' : 'Mark samples with concentrations first'} onClick={makeDoseResponse}>Dose–response</button>
                  <button className="btn primary" disabled={!result.tables.standard_curve} title={result.tables.standard_curve ? '' : 'Mark standards with concentrations first'} onClick={makeStandardCurve}>Standard curve</button>
                  <button className="btn" disabled={!result.tables.summary} onClick={() => makeTable(result.tables.summary!)}>Replicate summary</button>
                  <button className="btn" onClick={() => makeTable(result.tables.wells)}>Well list</button>
                  <button className="btn" onClick={makeHeatmap}>Heat map graph</button>
                </div>
              </>}
            </aside>
          </div>
        )}
      {replace && (
        <Modal title="Import another read" onClose={() => setReplace(false)} width={680}>
          <p className="muted">The reads of this plate are replaced; the marked wells stay.</p>
          <ImportPanel onFile={() => file.current?.click()} onText={(t) => load(plateApi.parseText(t))} />
        </Modal>
      )}
      {help && <PlateHelp onClose={() => setHelp(false)} />}
    </div>
  )
}

function ExampleMenu({ onPick }: { onPick: (e: PlateExample) => void }) {
  const examples = useExamples()
  return (
    <MenuButton className="btn" items={examples.map((e) => ({ label: e.name, icon: 'sparkle', onClick: () => onPick(e) }))}>
      <Icon name="sparkle" size={14} /> Examples <Icon name="down" size={12} />
    </MenuButton>
  )
}

function useExamples(): PlateExample[] {
  const [examples, setExamples] = useState<PlateExample[]>([])
  useEffect(() => { plateApi.examples().then(setExamples).catch(() => {}) }, [])
  return examples
}

function ImportPanel({ onFile, onText, onExample }: { onFile: () => void; onText: (t: string) => void; onExample?: (e: PlateExample) => void }) {
  const [text, setText] = useState('')
  const examples = useExamples()
  return (
    <div className="plate-import">
      <p>Paste what the plate reader exported (copy it from a spreadsheet), drop a file here, or choose one. Grids with row letters, several reads in one file, and lists with one well per line are recognized.</p>
      <textarea className="paste-area" rows={9} value={text} onChange={(e) => setText(e.target.value)} placeholder={'\t1\t2\t3\t4\nA\t0.052\t0.981\t0.874\t0.455\nB\t0.049\t1.004\t0.853\t0.471\n…'} />
      <div className="plate-import-actions">
        <button className="btn primary" disabled={!text.trim()} onClick={() => onText(text)}>Read pasted text</button>
        <button className="btn" onClick={onFile}><Icon name="upload" size={14} /> Choose a file (CSV, TSV, XLSX)…</button>
      </div>
      {onExample && <div className="plate-examples">
        <span className="field-label">Or start from an example</span>
        {examples.map((e) => <button key={e.id} className="plate-example" onClick={() => onExample(e)}><b>{e.name}</b><span>{e.description}</span></button>)}
      </div>}
    </div>
  )
}

function Grid({ plate, result, view, names, selected, onSelect }: {
  plate: PlateDoc; result: PlateResult | null; view: View; names: string[]; selected: Set<string>; onSelect: (s: Set<string>) => void
}) {
  const [nr, nc] = FORMATS[plate.format]
  const drag = useRef<{ from: Cell; kind: 'well' | 'row' | 'col'; base: Set<string> } | null>(null)
  const anchor = useRef<Cell>([0, 0])
  useEffect(() => {
    const up = () => { drag.current = null }
    window.addEventListener('mouseup', up)
    return () => window.removeEventListener('mouseup', up)
  }, [])

  const rect = (a: Cell, b: Cell, base: Set<string>) => {
    const out = new Set(base)
    for (let r = Math.min(a[0], b[0]); r <= Math.max(a[0], b[0]); r++) {
      for (let c = Math.min(a[1], b[1]); c <= Math.max(a[1], b[1]); c++) out.add(wellId(r, c))
    }
    return out
  }
  const end = (kind: 'well' | 'row' | 'col', r: number, c: number): Cell => (kind === 'row' ? [r, nc - 1] : kind === 'col' ? [nr - 1, c] : [r, c])
  const begin = (e: React.MouseEvent, kind: 'well' | 'row' | 'col', r: number, c: number) => {
    if (e.button !== 0) return
    e.preventDefault()
    ;(document.activeElement as HTMLElement | null)?.blur()
    const extend = e.shiftKey
    const from: Cell = extend ? anchor.current : kind === 'row' ? [r, 0] : kind === 'col' ? [0, c] : [r, c]
    if (!extend) anchor.current = from
    const base = e.ctrlKey || e.metaKey ? new Set(selected) : new Set<string>()
    // Ctrl/⌘ on a single selected well takes it away again
    if ((e.ctrlKey || e.metaKey) && kind === 'well' && selected.has(wellId(r, c))) { base.delete(wellId(r, c)); onSelect(base); return }
    drag.current = { from, kind, base }
    onSelect(rect(from, end(kind, r, c), base))
  }
  const over = (kind: 'well' | 'row' | 'col', r: number, c: number) => {
    const d = drag.current
    if (d && d.kind === kind) onSelect(rect(d.from, end(kind, r, c), d.base))
  }

  const read = plate.reads[plate.settings.read] ?? plate.reads[0]
  const valueOf = (r: number, c: number): number | null => {
    if (view === 'raw') return read?.values[r]?.[c] ?? null
    const w = result?.wells[wellId(r, c)]
    return w ? (view === 'normalised' ? w.normalised : w.corrected) : null
  }
  const values: number[] = []
  if (view !== 'layout') for (let r = 0; r < nr; r++) for (let c = 0; c < nc; c++) { const v = valueOf(r, c); if (v !== null) values.push(v) }
  const lo = values.length ? Math.min(...values) : 0, hi = values.length ? Math.max(...values) : 1
  const diverging = view === 'normalised' && result?.normalise === 'percent_effect'
  const reach = Math.max(Math.abs(lo), Math.abs(hi), 100)
  const scale = (v: number) => (diverging ? 0.5 + v / (2 * reach) : hi > lo ? (v - lo) / (hi - lo) : 0.5)
  const size = plate.format <= 96 ? 'large' : plate.format <= 384 ? 'medium' : 'small'

  return (
    <div className="plate-scroll">
      <div className={`plate-grid ${size}`} style={{ gridTemplateColumns: `var(--head) repeat(${nc}, var(--well))` }} role="grid" aria-label={`${plate.format}-well plate`}>
        <button className="plate-head" title="Select the whole plate" onClick={() => onSelect(rect([0, 0], [nr - 1, nc - 1], new Set()))} />
        {Array.from({ length: nc }, (_, c) => <div key={c} className="plate-head" onMouseDown={(e) => begin(e, 'col', 0, c)} onMouseEnter={() => over('col', 0, c)}>{c + 1}</div>)}
        {Array.from({ length: nr }, (_, r) => [
          <div key={`h${r}`} className="plate-head" onMouseDown={(e) => begin(e, 'row', r, 0)} onMouseEnter={() => over('row', r, 0)}>{rowLabel(r)}</div>,
          ...Array.from({ length: nc }, (_, c) => {
            const id = wellId(r, c)
            const mark = plate.wells[id]
            const v = view === 'layout' ? read?.values[r]?.[c] ?? null : valueOf(r, c)
            const color = !mark ? undefined : mark.role === 'sample' ? sampleColor(mark.name ?? '', names) : ROLES.find((x) => x.id === mark.role)!.color
            const style: React.CSSProperties = view === 'layout'
              ? (color ? { background: color, color: '#fff' } : {})
              : v === null ? {} : { ...heat(scale(v), diverging), boxShadow: color ? `inset 0 -3px 0 ${color}` : undefined }
            const label = mark ? `${ROLES.find((x) => x.id === mark.role)!.label}${mark.name && mark.role === 'sample' ? ` · ${mark.name}` : ''}${mark.conc != null ? ` · ${show(mark.conc, 4)} ${mark.unit ?? ''}` : ''}` : 'not marked'
            const text = size !== 'large' ? ''
              : view !== 'layout' ? show(v)
              : !mark ? '' : mark.role === 'sample' ? (mark.conc != null ? show(mark.conc) : mark.name ?? '') : mark.role === 'standard' ? show(mark.conc) : { blank: 'blk', negative: 'neg', positive: 'pos', exclude: '✕' }[mark.role]
            return (
              <div key={id} data-well={id} role="gridcell" aria-selected={selected.has(id)} className={`plate-well ${selected.has(id) ? 'selected' : ''} ${mark?.role === 'exclude' ? 'excluded' : ''} ${v === null ? 'empty' : ''}`}
                style={style} title={`${id} — ${label}${v !== null ? `\n${view === 'layout' || view === 'raw' ? 'reading' : view === 'corrected' ? 'blank-corrected' : result?.value_label}: ${show(v, 5)}` : '\nno reading'}`}
                onMouseDown={(e) => begin(e, 'well', r, c)} onMouseEnter={() => over('well', r, c)}>{text}</div>
            )
          }),
        ])}
      </div>
      {view !== 'layout' && values.length > 0 && (
        <div className="plate-scale">
          <span>{show(diverging ? -reach : lo)}</span>
          <span className="plate-ramp" style={{ background: `linear-gradient(90deg, ${[0, 0.5, 1].map((t) => heat(t, diverging).background).join(',')})` }} />
          <span>{show(diverging ? reach : hi)}</span>
        </div>
      )}
      {view === 'layout' && names.length > 0 && (
        <div className="plate-legend">{names.map((n) => <span key={n}><span className="plate-swatch" style={{ background: sampleColor(n, names) }} />{n || '(no name)'}</span>)}</div>
      )}
    </div>
  )
}

function Quality({ result }: { result: PlateResult }) {
  const q = result.qc
  const level = q.zprime === null ? '' : q.zprime >= 0.5 ? 'good' : q.zprime > 0 ? 'fair' : 'poor'
  return (
    <div className="plate-qc">
      <div className={`plate-zprime ${level}`}><span>Z′</span><b>{q.zprime === null ? '–' : q.zprime.toFixed(2)}</b></div>
      <div className="field-help">{q.verdict ?? 'Mark at least two positive and two negative control wells to get Z′.'}</div>
      <table>
        <tbody>
          <tr><td>Robust Z′</td><td>{q.zprime_robust === null ? '–' : q.zprime_robust.toFixed(2)}</td></tr>
          <tr><td>Signal window</td><td>{show(q.signal_window)}</td></tr>
          <tr><td>Signal / background</td><td>{show(q.signal_background)}</td></tr>
          <tr><td>Signal / noise</td><td>{show(q.signal_noise)}</td></tr>
          <tr><td>Negative: mean (CV %)</td><td>{show(q.negative.mean)} ({show(q.negative.cv, 2)})</td></tr>
          <tr><td>Positive: mean (CV %)</td><td>{show(q.positive.mean)} ({show(q.positive.cv, 2)})</td></tr>
          <tr><td>Blank subtracted</td><td>{result.blank.value === null ? 'none' : `${show(result.blank.value)} (${result.blank.n} wells)`}</td></tr>
        </tbody>
      </table>
    </div>
  )
}

function Groups({ result }: { result: PlateResult }) {
  const [all, setAll] = useState(false)
  const rows = all ? result.groups : result.groups.slice(0, 12)
  return (
    <div className="plate-groups">
      <h3>Replicates</h3>
      <table>
        <thead><tr><th>Wells marked as</th><th>Concentration</th><th>n</th><th>Mean signal</th><th>SD</th><th>CV %</th></tr></thead>
        <tbody>
          {rows.map((g, i) => (
            <tr key={i}>
              <td>{g.role === 'sample' ? g.name : ROLES.find((r) => r.id === g.role)!.label}</td>
              <td>{g.conc === null ? '' : `${show(g.conc, 4)} ${g.unit}`}</td>
              <td>{g.n}</td><td>{show(g.mean, 4)}</td><td>{show(g.sd)}</td><td>{show(g.cv)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {result.groups.length > 12 && <button className="link" onClick={() => setAll(!all)}>{all ? 'Show fewer' : `Show all ${result.groups.length}`}</button>}
    </div>
  )
}

function PlateHelp({ onClose }: { onClose: () => void }) {
  const [guide, setGuide] = useState<{ summary: string; sections: { title: string; text: string }[] } | null>(null)
  useEffect(() => { plateApi.guide().then(setGuide).catch(() => {}) }, [])
  return (
    <Modal title="Reading a plate" onClose={onClose} width={640}>
      {!guide ? <Spinner /> : <>
        <p>{guide.summary}</p>
        {guide.sections.map((s) => <section key={s.title}><h3>{s.title}</h3><p>{s.text}</p></section>)}
      </>}
    </Modal>
  )
}
