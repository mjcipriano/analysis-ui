/** Parts of the table view that belong to tables with a kind: the bar under the header, the column editor and the transform. */
import type { Rectangle } from '@glideapps/glide-data-grid'
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { api } from '../api'
import { useStore } from '../store'
import { dataSets, groupNoun, isSetBased, isSummary, isValueColumn, kindLabel, replicateCount, subLabel, TABLE_KINDS, xColumn } from '../tables'
import { addDataSet, addSubcolumn, moveDataSet, removeDataSet, removeSubcolumn, renameDataSet, renameFixedColumn, replicatesLost, setFactorName, setReplicates, setSubName } from '../tableOps'
import type { Sheet } from '../types'
import { Icon, Modal, Spinner } from './ui'

export const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

/** A text field that commits on Enter or when it loses focus. */
function CommitInput({ value, onCommit, label, width }: { value: string; onCommit: (v: string) => void; label: string; width?: number }) {
  const [draft, setDraft] = useState(value)
  useEffect(() => setDraft(value), [value])
  const commit = () => { if (draft.trim() && draft.trim() !== value) onCommit(draft.trim()); else setDraft(value) }
  return (
    <label className="table-field">
      <span>{label}</span>
      <input value={draft} style={{ width: width ?? 130 }} aria-label={label} onChange={(e) => setDraft(e.target.value)} onBlur={commit}
        onKeyDown={(e) => { if (e.key === 'Enter') e.currentTarget.blur(); if (e.key === 'Escape') setDraft(value) }} />
    </label>
  )
}

export function TableBar({ sheet }: { sheet: Sheet }) {
  const { updateSheet, setUi } = useStore.getState()
  const update = (fn: (s: Sheet) => Sheet) => updateSheet(sheet.id, fn)
  const reps = replicateCount(sheet)
  const stepper = isSetBased(sheet) && !isSummary(sheet)
  const repNoun = sheet.kind === 'nested' ? 'Subgroups per group' : 'Replicates'
  const change = (n: number) => {
    const lost = replicatesLost(sheet, n)
    if (lost && !confirm(`Remove the last subcolumn of every ${groupNoun(sheet)}? ${lost} value${lost === 1 ? '' : 's'} will be removed (Ctrl+Z brings them back).`)) return
    update((s) => setReplicates(s, n))
  }
  return (
    <div className="table-bar">
      <button className="type-chip" title="What this kind of table is, and how to change it" onClick={() => setUi({ tableType: sheet.id })}>
        <Icon name="table" size={13} /> Table type: <b>{kindLabel(sheet)}</b> <span>change / what is this?</span>
      </button>
      {sheet.kind === 'grouped' && <>
        <CommitInput label="Rows are" value={sheet.rowFactor ?? 'Row factor'} onCommit={(v) => update((s) => setFactorName(s, 'row', v))} />
        <CommitInput label="Columns are" value={sheet.colFactor ?? 'Column factor'} onCommit={(v) => update((s) => setFactorName(s, 'col', v))} />
      </>}
      {sheet.kind === 'xy' && <CommitInput label="Y is" value={sheet.yTitle ?? 'Y'} onCommit={(v) => update((s) => ({ ...s, yTitle: v }))} />}
      {stepper && (
        <span className="table-field stepper">
          <span>{repNoun}</span>
          <button className="icon-btn small" aria-label={`Fewer: ${repNoun}`} disabled={reps <= 1} onClick={() => change(reps - 1)}>−</button>
          <b>{reps}</b>
          <button className="icon-btn small" aria-label={`More: ${repNoun}`} disabled={reps >= 50} onClick={() => change(reps + 1)}>+</button>
        </span>
      )}
      {sheet.kind === 'column' && !isSummary(sheet) && (
        <label className="field check table-field" title="One row is one subject (or matched set): paired and repeated-measures tests are offered first">
          <input type="checkbox" checked={!!sheet.paired} onChange={(e) => update((s) => ({ ...s, paired: e.target.checked }))} />
          <span>Rows are matched (same subject)</span>
        </label>
      )}
    </div>
  )
}

/** Column editor of a table with a kind. */
export function TablePopover({ sheet, index, bounds, onClose, onTransform }: {
  sheet: Sheet; index: number; bounds: Rectangle; onClose: () => void; onTransform: (index: number) => void
}) {
  const { updateSheet, sortRows, addColumn, deleteColumns } = useStore.getState()
  const col = sheet.columns[index]
  const ref = useRef<HTMLDivElement>(null)
  const set = col && isValueColumn(col) ? col.set ?? col.name : undefined
  const initial = set ?? col?.name ?? ''
  const [name, setName] = useState(initial)
  const [sub, setSub] = useState(col?.subName ?? '')
  const update = (fn: (s: Sheet) => Sheet) => updateSheet(sheet.id, fn)
  const commit = () => {
    if (!col) return
    if (name.trim() && name.trim() !== initial) update((s) => (set !== undefined ? renameDataSet(s, set, name) : renameFixedColumn(s, index, name)))
    if (sheet.kind === 'nested' && sub.trim() !== (col.subName ?? '')) update((s) => setSubName(s, index, sub))
  }
  useEffect(() => {
    const down = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) { commit(); onClose() } }
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    const t = setTimeout(() => window.addEventListener('mousedown', down), 0)
    window.addEventListener('keydown', key)
    return () => { clearTimeout(t); window.removeEventListener('mousedown', down); window.removeEventListener('keydown', key) }
  })
  if (!col) return null
  const noun = groupNoun(sheet)
  const sets = dataSets(sheet)
  const at = set !== undefined ? sets.findIndex((d) => d.name === set) : -1
  const subcolumns = isSetBased(sheet) && !isSummary(sheet) && set !== undefined
  const subNoun = sheet.kind === 'nested' ? 'subgroup' : 'replicate subcolumn'
  const title = set !== undefined ? `${capital(noun)} name`
    : col.role === 'x' ? (sheet.kind === 'survival' ? 'Name of the time column' : 'Name of X')
      : sheet.kind === 'grouped' ? 'Row factor name' : 'Name of this column'
  const item = (label: string, icon: string, run: () => void, extra = '', disabled = false) => (
    <button className={`menu-item ${extra}`} disabled={disabled} onClick={() => { commit(); onClose(); run() }}><Icon name={icon} size={14} /> {label}</button>
  )
  const left = Math.max(8, Math.min(bounds.x, window.innerWidth - 300))
  const top = Math.max(8, Math.min(bounds.y + bounds.height + 4, window.innerHeight - 470))
  return createPortal(
    <div ref={ref} className="popover column-popover" style={{ left, top }}>
      <label className="pop-label">{title}</label>
      <input autoFocus value={name} onChange={(e) => setName(e.target.value)} onFocus={(e) => e.currentTarget.select()}
        onKeyDown={(e) => { if (e.key === 'Enter') { commit(); onClose() } }} />
      {sheet.kind === 'nested' && set !== undefined && (
        <>
          <label className="pop-label">Name of this subgroup <span className="muted">(e.g. the animal)</span></label>
          <input value={sub} placeholder={subLabel(sheet, col)} onChange={(e) => setSub(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { commit(); onClose() } }} />
        </>
      )}
      <div className="pop-actions">
        {!(sheet.kind === 'column' && isSummary(sheet)) && <>
          {item('Sort rows ascending', 'sort', () => sortRows(sheet.id, index, false))}
          {item('Sort rows descending', 'sort', () => sortRows(sheet.id, index, true))}
        </>}
        {col.type === 'continuous' && !isSummary(sheet) && sheet.kind !== 'contingency' && sheet.kind !== 'parts' && item('Transform…', 'function', () => onTransform(index))}
        {set !== undefined && sheet.kind !== 'parts' && <>
          {subcolumns && item(`Add a ${subNoun} here`, 'plus', () => update((s) => addSubcolumn(s, set)))}
          {subcolumns && item(`Delete this ${subNoun}`, 'x', () => update((s) => removeSubcolumn(s, index)), '', (sets[at]?.cols.length ?? 0) < 2)}
          {item('Move left', 'chevron', () => update((s) => moveDataSet(s, set, -1)), 'flip', at <= 0)}
          {item('Move right', 'chevron', () => update((s) => moveDataSet(s, set, 1)), '', at >= sets.length - 1)}
          {isSetBased(sheet) ? item(`Add a ${noun}`, 'plus', () => update((s) => addDataSet(s))) : item(`Insert a ${noun} to the right`, 'plus', () => addColumn(sheet.id, index + 1))}
          {item(`Delete this ${noun}`, 'trash', () => (isSetBased(sheet) ? update((s) => removeDataSet(s, set)) : deleteColumns(sheet.id, [index])), 'danger', sets.length < 2)}
        </>}
        {col.role === 'title' && sheet.kind === 'column' && item('Remove the row titles', 'trash', () => deleteColumns(sheet.id, [index]), 'danger')}
      </div>
    </div>,
    document.body,
  )
}

const ELEMENTWISE = ['log10', 'ln', 'log2', 'exp10', 'sqrt', 'square', 'reciprocal', 'abs']
const PER_SET = ['zscore', 'norm_minmax', 'norm_max', 'norm_mean', 'norm_sum', 'rank']

/**
 * Transforming a table with a layout makes a transformed copy of the same
 * layout. Normalisations treat all replicates of a data set as one column.
 */
export function TableTransform({ sheet, initial, onClose }: { sheet: Sheet; initial?: number; onClose: () => void }) {
  const catalog = useStore((s) => s.catalog)!
  const { addSheet, toast } = useStore.getState()
  const x = sheet.kind === 'xy' || sheet.kind === 'survival' ? xColumn(sheet) : undefined
  const sets = dataSets(sheet)
  // survival event codes are not measurements
  const targets = [
    ...(x ? [{ key: '#x', label: `${x.name} (X)`, cols: [sheet.columns.indexOf(x)] }] : []),
    ...(sheet.kind === 'survival' ? [] : sets.map((d) => ({ key: d.name, label: d.name, cols: d.cols }))),
  ]
  const start = targets.find((t) => initial !== undefined && t.cols.includes(initial))
  const [chosen, setChosen] = useState<string[]>(start ? [start.key] : targets.filter((t) => t.key !== '#x').map((t) => t.key))
  const [op, setOp] = useState('log10')
  const [busy, setBusy] = useState(false)
  const ops = catalog.transforms.filter((t) => ELEMENTWISE.includes(t.id) || PER_SET.includes(t.id))
  const label = ops.find((t) => t.id === op)?.label ?? op
  const run = async () => {
    setBusy(true)
    try {
      const picked = targets.filter((t) => chosen.includes(t.key))
      // one long column per target, so that a normalisation sees all replicates together
      const long = picked.map((t) => t.cols.flatMap((c) => sheet.columns[c].values.map((v) => (typeof v === 'number' ? v : null))))
      const n = Math.max(...long.map((l) => l.length))
      const data = { columns: long.map((values, i) => ({ name: `c${i}`, type: 'continuous', values: [...values, ...new Array(n - values.length).fill(null)] })) }
      const res = await api.transform({ data, op, columns: data.columns.map((c) => c.name), formula: '', name: '' })
      if (res.status !== 'ok') { toast(res.message, 'error'); return }
      const columns = sheet.columns.slice()
      picked.forEach((t, i) => t.cols.forEach((c, k) => {
        const from = k * sheet.nrows
        columns[c] = { ...columns[c], values: res.columns[i].values.slice(from, from + sheet.nrows) }
      }))
      const wrap = (name: string) => label.replace(/Y/, name)
      let out: Sheet = { ...sheet, columns, name: `${sheet.name} (${label.split(':')[0]})` }
      if (chosen.includes('#x') && x) {
        const i = sheet.columns.indexOf(x)
        if (ELEMENTWISE.includes(op)) out = renameFixedColumn(out, i, wrap(x.name))
      }
      if (sheet.kind === 'xy' && ELEMENTWISE.includes(op) && chosen.some((k) => k !== '#x')) out = { ...out, yTitle: wrap(sheet.yTitle ?? 'Y') }
      addSheet(out)
      toast('A transformed copy was created; the original is unchanged.')
      onClose()
    } finally { setBusy(false) }
  }
  return (
    <Modal title={<>Transform <span className="muted">“{sheet.name}”</span></>} onClose={onClose} width={560}
      footer={<><button className="btn" onClick={onClose}>Cancel</button><button className="btn primary" disabled={busy || !chosen.length} onClick={run}>{busy && <Spinner />} Create transformed copy</button></>}>
      <div className="form-grid">
        <label>Operation</label>
        <select value={op} onChange={(e) => setOp(e.target.value)}>{ops.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}</select>
        <label>Apply to</label>
        <div className="checklist">
          {targets.map((t) => (
            <label key={t.key} className="field check"><input type="checkbox" checked={chosen.includes(t.key)} onChange={() => setChosen((c) => (c.includes(t.key) ? c.filter((k) => k !== t.key) : [...c, t.key]))} /><span>{t.label}</span></label>
          ))}
        </div>
        <div />
        <div className="muted small">You get a new {TABLE_KINDS[sheet.kind!].label.toLowerCase()} table with the same layout; this one stays as it is.
          {PER_SET.includes(op) ? ` All replicates of a ${groupNoun(sheet)} are treated together.` : ''}</div>
      </div>
    </Modal>
  )
}
