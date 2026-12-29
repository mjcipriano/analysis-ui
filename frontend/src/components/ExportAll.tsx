import { useState } from 'react'
import { exportFile } from '../api'
import { toWire } from '../data'
import { safeName } from '../format'
import { buildLayout } from '../figure'
import { graphSpec, wireForItem } from '../runner'
import { useStore } from '../store'
import type { GraphItem, Sheet } from '../types'
import { Icon, Modal, Spinner } from './ui'

/** Download with a toast on failure; returns true when it worked. */
export async function runExport(url: string, body: unknown, name: string): Promise<boolean> {
  const { toast } = useStore.getState()
  try { await exportFile(url, body, name); return true }
  catch (e: any) { toast(e?.message ?? 'Export failed.', 'error'); return false }
}

export const DATA_FORMATS: { id: string; label: string; hint: string }[] = [
  { id: 'xlsx', label: 'Excel workbook (.xlsx)', hint: 'Real numbers, one sheet per table' },
  { id: 'csv', label: 'CSV (.csv)', hint: 'Opens anywhere' },
  { id: 'pzfx', label: 'GraphPad Prism (.pzfx)', hint: 'Continue in Prism' },
  { id: 'sav', label: 'SPSS (.sav)', hint: '' },
  { id: 'dta', label: 'Stata (.dta)', hint: '' },
  { id: 'rds', label: 'R data frame (.rds)', hint: 'readRDS() — factors keep their order' },
  { id: 'parquet', label: 'Parquet', hint: 'Python / R / DuckDB' },
]

/** A data table as sent to the data export: its columns as shown, plus what kind of table they form. */
function exportTable(sheet: Sheet) {
  const table = sheet.kind && {
    kind: sheet.kind, entry: sheet.entry, yTitle: sheet.yTitle, rowFactor: sheet.rowFactor, colFactor: sheet.colFactor,
    columns: sheet.columns.map((c) => ({ role: c.role, set: c.set })),
  }
  return { name: sheet.name, columns: toWire(sheet), ...(table ? { table } : {}) }
}

export function exportSheet(sheet: Sheet, format: string) {
  return runExport('/api/export/data', { tables: [exportTable(sheet)], format, name: sheet.name }, `${safeName(sheet.name)}.${format}`)
}

export function graphPanel(g: GraphItem) {
  const s = useStore.getState()
  const def = s.catalog?.graphs.find((d) => d.id === g.graphType)
  const sheet = s.sheets.find((x) => x.id === g.sheetId)
  return { graph: graphSpec(g), data: { columns: def && sheet ? wireForItem(def, g.options, sheet) : [] } }
}

export function layoutBody(layoutId: string) {
  const s = useStore.getState()
  return buildLayout(s.layouts.find((x) => x.id === layoutId)!, s, 'full').spec
}

/** "Export everything": data, results, graphs and figures in one zip, ready for a paper or a slide deck. */
export function ExportAll({ onClose }: { onClose: () => void }) {
  const s = useStore()
  const [image, setImage] = useState('png')
  const [dpi, setDpi] = useState(300)
  const [dataFormat, setDataFormat] = useState('xlsx')
  const [pptx, setPptx] = useState(true)
  const [docx, setDocx] = useState(true)
  const [busy, setBusy] = useState(false)
  const analyses = s.items.filter((i) => i.kind === 'analysis' && i.results)
  const graphs = s.items.filter((i): i is GraphItem => i.kind === 'graph')
  const pending = s.items.filter((i) => i.kind === 'analysis' && !i.results).length
  const go = async () => {
    setBusy(true)
    const ok = await runExport('/api/export/bundle', {
      name: s.name,
      tables: s.sheets.map(exportTable),
      results: analyses.map((a: any) => ({ name: a.name, results: a.results })),
      graphs: graphs.map((g) => ({ name: g.name, ...graphPanel(g) })),
      layouts: s.layouts.map((l) => ({ name: l.name, layout: layoutBody(l.id) })),
      options: { image_format: image, dpi, data_format: dataFormat, include: { pptx, docx } },
    }, `${safeName(s.name)}.zip`)
    setBusy(false)
    if (ok) onClose()
  }
  const raster = image === 'png' || image === 'tiff'
  return (
    <Modal title="Export everything" onClose={onClose} width={560}
      footer={<><button className="btn" onClick={onClose}>Cancel</button><button className="btn primary" disabled={busy || (!s.sheets.length && !s.layouts.length)} onClick={go}>{busy ? <Spinner /> : <Icon name="download" />} Download zip</button></>}>
      <p className="muted">One zip with your data, every result sheet, every graph and every figure layout — in formats you can keep editing elsewhere.</p>
      <div className="bundle-counts">
        <span><b>{s.sheets.length}</b> data table{s.sheets.length === 1 ? '' : 's'}</span>
        <span><b>{analyses.length}</b> result sheet{analyses.length === 1 ? '' : 's'}</span>
        <span><b>{graphs.length}</b> graph{graphs.length === 1 ? '' : 's'}</span>
        <span><b>{s.layouts.length}</b> figure{s.layouts.length === 1 ? '' : 's'}</span>
      </div>
      {pending > 0 && <div className="res-text warning"><Icon name="warn" size={15} /><div><p>{pending} analys{pending === 1 ? 'is has' : 'es have'} not been opened yet and will be left out. Open {pending === 1 ? 'it' : 'them'} once so the results are calculated.</p></div></div>}
      <div className="form-grid" style={{ marginTop: 14 }}>
        <label>Graphs as</label>
        <div className="segmented">{['png', 'pdf', 'svg', 'tiff', 'eps'].map((f) => <button key={f} className={image === f ? 'on' : ''} onClick={() => setImage(f)}>{f.toUpperCase()}</button>)}</div>
        {raster && <><label>Resolution</label><div className="segmented">{[300, 600, 1200].map((d) => <button key={d} className={dpi === d ? 'on' : ''} onClick={() => setDpi(d)}>{d} dpi</button>)}</div></>}
        <label>Data as</label>
        <div className="segmented"><button className={dataFormat === 'xlsx' ? 'on' : ''} onClick={() => setDataFormat('xlsx')}>Excel</button><button className={dataFormat === 'csv' ? 'on' : ''} onClick={() => setDataFormat('csv')}>CSV</button></div>
        <label>Also include</label>
        <div>
          <label className="field check"><input type="checkbox" checked={docx} onChange={(e) => setDocx(e.target.checked)} /><span>Results as a Word document and an Excel workbook</span></label>
          <label className="field check" style={{ marginTop: 6 }}><input type="checkbox" checked={pptx} onChange={(e) => setPptx(e.target.checked)} /><span>A PowerPoint deck with one slide per graph and figure</span></label>
        </div>
      </div>
    </Modal>
  )
}
