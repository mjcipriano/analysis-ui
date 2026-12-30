import { useRef, useState } from 'react'
import { useStore, Item } from '../store'
import type { Sheet } from '../types'
import { openNewSchematic } from './NewSchematic'
import { addPlate, deletePlate, patchPlate } from '../plates'
import { Icon, Menu, MenuButton, MenuEntry, Spinner } from './ui'

function Row({ active, picked, icon, label, sub, status, onClick, menu, onRename }: {
  active: boolean; picked?: boolean; icon: string; label: string; sub?: string; status?: string
  onClick: (e: React.MouseEvent) => void; menu: MenuEntry[]; onRename?: (v: string) => void
}) {
  const [at, setAt] = useState<{ x: number; y: number } | null>(null)
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(label)
  const commit = () => { setEditing(false); if (draft.trim() && draft !== label) onRename?.(draft.trim()) }
  return (
    <div className={`nav-row ${active ? 'active' : ''} ${picked ? 'picked' : ''}`} onClick={onClick}
      onDoubleClick={() => { if (onRename) { setDraft(label); setEditing(true) } }}
      onContextMenu={(e) => { e.preventDefault(); setAt({ x: e.clientX, y: e.clientY }) }}>
      <Icon name={icon} size={15} />
      {editing
        ? <input autoFocus className="nav-edit" value={draft} onChange={(e) => setDraft(e.target.value)} onBlur={commit} onClick={(e) => e.stopPropagation()}
            onFocus={(e) => e.currentTarget.select()} onKeyDown={(e) => { if (e.key === 'Enter') commit(); if (e.key === 'Escape') setEditing(false) }} />
        : <span className="nav-label" title={label}>{label}{sub && <span className="nav-sub">{sub}</span>}</span>}
      {status === 'running' && <Spinner size={11} />}
      {status === 'error' && <span className="dot error" title="Needs attention" />}
      {menu.length > 0 && <button className="icon-btn small nav-more" onClick={(e) => { e.stopPropagation(); const r = e.currentTarget.getBoundingClientRect(); setAt({ x: r.left, y: r.bottom + 2 }) }}><Icon name="more" size={14} /></button>}
      {at && menu.length > 0 && <Menu at={at} onClose={() => setAt(null)} items={menu} />}
    </div>
  )
}

export function Sidebar({ onAnalyze, onGraph, onNewData }: { onAnalyze: (s: Sheet) => void; onGraph: (s: Sheet) => void; onNewData: (e: React.MouseEvent) => void }) {
  const sheets = useStore((s) => s.sheets)
  const items = useStore((s) => s.items)
  const layouts = useStore((s) => s.layouts)
  const plates = useStore((s) => s.plates)
  const selection = useStore((s) => s.selection)
  const multi = useStore((s) => s.multi)
  const { addLayout, patchLayout, deleteLayout, setMulti, deleteItems } = useStore.getState()
  const { select, renameSheet, deleteSheet, duplicateSheet, renameItem, deleteItem, duplicateItem } = useStore.getState()
  const anchor = useRef<string | null>(null)
  const activeSheet = (() => {
    if (selection.kind === 'sheet') return sheets.find((s) => s.id === selection.id)
    if (selection.kind === 'analysis' || selection.kind === 'graph') {
      const it = items.find((i) => i.id === selection.id)
      return sheets.find((s) => s.id === it?.sheetId)
    }
    return sheets[0]
  })()
  const many = sheets.length > 1
  const sheetName = (it: Item) => (many ? sheets.find((s) => s.id === it.sheetId)?.name : undefined)
  const analyses = items.filter((i) => i.kind === 'analysis')
  const graphs = items.filter((i) => i.kind === 'graph')

  /** Plain click opens; Ctrl/⌘-click and Shift-click build a multi-selection for bulk actions. */
  const clickItem = (e: React.MouseEvent, it: Item, list: Item[]) => {
    if (e.metaKey || e.ctrlKey) {
      setMulti(multi.includes(it.id) ? multi.filter((x) => x !== it.id) : [...multi, it.id])
      anchor.current = it.id
    } else if (e.shiftKey && anchor.current && list.some((x) => x.id === anchor.current)) {
      const a = list.findIndex((x) => x.id === anchor.current), b = list.findIndex((x) => x.id === it.id)
      setMulti([...new Set([...multi, ...list.slice(Math.min(a, b), Math.max(a, b) + 1).map((x) => x.id)])])
    } else {
      setMulti([])
      anchor.current = it.id
      select({ kind: it.kind, id: it.id })
    }
  }
  const itemMenu = (it: Item): MenuEntry[] => {
    if (multi.length > 1 && multi.includes(it.id)) {
      const pickedGraphs = multi.filter((id) => graphs.some((g) => g.id === id))
      return [
        { label: `Make a figure from ${pickedGraphs.length} graphs`, icon: 'layers', disabled: pickedGraphs.length < 1, onClick: () => { addLayout(pickedGraphs); setMulti([]) } },
        { label: 'Clear selection', icon: 'x', onClick: () => setMulti([]) },
        { divider: true },
        { label: `Delete ${multi.length} items`, icon: 'trash', danger: true, onClick: () => { if (confirm(`Delete ${multi.length} items?`)) deleteItems(multi) } },
      ]
    }
    const others = sheets.filter((s) => s.id !== it.sheetId).slice(0, 8)
    return [
      { label: 'Duplicate', icon: 'copy', onClick: () => duplicateItem(it.id) },
      ...others.map((s) => ({ label: `Use on “${s.name}”`, icon: 'table', hint: 'same settings', onClick: () => useStore.getState().applyItemToSheet(it.id, s.id) })),
      ...(it.kind === 'graph' ? [{ label: 'Make a figure with this graph', icon: 'layers', onClick: () => { addLayout([it.id]) } }] : []),
      { divider: true },
      { label: 'Delete', icon: 'trash', danger: true, onClick: () => deleteItem(it.id) },
    ]
  }
  return (
    <nav className="sidebar">
      <div className="nav-section">
        <div className="nav-head"><span>Data tables</span><button className="icon-btn small" title="New data table" onClick={onNewData}><Icon name="plus" size={14} /></button></div>
        {sheets.map((s) => (
          <Row key={s.id} icon="table" label={s.name} active={selection.kind === 'sheet' && selection.id === s.id}
            onClick={() => { setMulti([]); select({ kind: 'sheet', id: s.id }) }} onRename={(v) => renameSheet(s.id, v)}
            menu={[
              { label: 'Analyze…', icon: 'results', onClick: () => onAnalyze(s) },
              { label: 'New graph…', icon: 'graph', onClick: () => onGraph(s) },
              { label: 'Duplicate', icon: 'copy', onClick: () => duplicateSheet(s.id) },
              { divider: true },
              { label: 'Delete', icon: 'trash', danger: true, onClick: () => { if (confirm(`Delete “${s.name}” and its analyses and graphs?`)) deleteSheet(s.id) } },
            ]} />
        ))}
        {!sheets.length && <div className="nav-empty">No data yet</div>}
      </div>
      <div className="nav-section">
        <div className="nav-head"><span>Plates</span><button className="icon-btn small" title="Read a plate (plate-reader export)" onClick={() => { setMulti([]); addPlate() }}><Icon name="plus" size={14} /></button></div>
        {plates.map((p) => (
          <Row key={p.id} icon="grid" label={p.name} active={selection.kind === 'plate' && selection.id === p.id}
            onClick={() => { setMulti([]); select({ kind: 'plate', id: p.id }) }} onRename={(v) => patchPlate(p.id, { name: v })}
            menu={[{ label: 'Delete', icon: 'trash', danger: true, onClick: () => { if (confirm(`Delete “${p.name}”? Data tables made from it stay.`)) deletePlate(p.id) } }]} />
        ))}
        {!plates.length && <div className="nav-empty">Click + to import a plate read</div>}
      </div>
      <div className="nav-section">
        <div className="nav-head"><span>Results</span>
          <button className="icon-btn small" title="New analysis" disabled={!activeSheet} onClick={() => activeSheet && onAnalyze(activeSheet)}><Icon name="plus" size={14} /></button></div>
        {analyses.map((it) => (
          <Row key={it.id} icon="results" label={it.name} sub={sheetName(it)} status={it.status} picked={multi.includes(it.id)}
            active={selection.kind === 'analysis' && selection.id === it.id}
            onClick={(e) => clickItem(e, it, analyses)} onRename={(v) => renameItem(it.id, v)} menu={itemMenu(it)} />
        ))}
        {!analyses.length && <div className="nav-empty">{sheets.length ? 'Click + to analyze your data' : 'No analyses yet'}</div>}
      </div>
      <div className="nav-section">
        <div className="nav-head"><span>Graphs</span>
          <button className="icon-btn small" title="New graph" disabled={!activeSheet} onClick={() => activeSheet && onGraph(activeSheet)}><Icon name="plus" size={14} /></button></div>
        {graphs.length > 1 && (
          <Row icon="layers" label="All graphs" sub={`${graphs.length}`} active={selection.kind === 'board'} onClick={() => select({ kind: 'board' })} menu={[]} />
        )}
        {graphs.map((it) => (
          <Row key={it.id} icon="graph" label={it.name} sub={sheetName(it)} status={it.status} picked={multi.includes(it.id)}
            active={selection.kind === 'graph' && selection.id === it.id}
            onClick={(e) => clickItem(e, it, graphs)} onRename={(v) => renameItem(it.id, v)} menu={itemMenu(it)} />
        ))}
        {!graphs.length && <div className="nav-empty">{sheets.length ? 'Click + to make a graph' : 'No graphs yet'}</div>}
      </div>
      <div className="nav-section">
        <div className="nav-head"><span>Figure layouts</span>
          <MenuButton className="icon-btn small" title="New figure: a multi-panel figure, or a schematic on a free canvas" items={[
            { label: 'New multi-panel figure', icon: 'layers', hint: 'graphs, images, text', onClick: () => { addLayout() } },
            { label: 'New schematic…', icon: 'edit', hint: 'free canvas', onClick: () => openNewSchematic() },
          ]}><Icon name="plus" size={14} /></MenuButton></div>
        {layouts.map((l) => (
          <Row key={l.id} icon={l.canvas ? 'edit' : 'layers'} label={l.name} status={l.status} active={selection.kind === 'layout' && selection.id === l.id}
            onClick={() => select({ kind: 'layout', id: l.id })} onRename={(v) => patchLayout(l.id, { name: v })}
            menu={[{ label: 'Delete', icon: 'trash', danger: true, onClick: () => deleteLayout(l.id) }]} />
        ))}
        {!layouts.length && <div className="nav-empty">{graphs.length ? 'Click + to combine graphs or draw a schematic' : 'Click + to start a figure or a schematic'}</div>}
      </div>
      {multi.length > 1 && <div className="nav-multi">{multi.length} selected · right-click for actions</div>}
    </nav>
  )
}
