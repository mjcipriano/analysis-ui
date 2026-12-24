import { useEffect, useRef } from 'react'
import { svgUrl } from '../format'
import { runItemNow } from '../runner'
import { useStore } from '../store'
import type { GraphItem } from '../types'
import { StyleMenu } from './StyleMenu'
import { Icon, MenuButton, Spinner } from './ui'

/** All graphs of the project side by side: pick several and restyle, combine or delete them together. */
export function Board() {
  const graphs = useStore((s) => s.items).filter((i): i is GraphItem => i.kind === 'graph')
  const sheets = useStore((s) => s.sheets)
  const multi = useStore((s) => s.multi)
  const r = useStore((s) => !!s.catalog?.engines.r)
  const { setMulti, select, addLayout, deleteItems, patchItem, duplicateItem } = useStore.getState()
  const last = useRef<string | null>(null)
  const chosen = multi.filter((id) => graphs.some((g) => g.id === id))

  // keep every preview up to date (two at a time); runItemNow returns at once for graphs that are current
  const items = useStore((s) => s.items)
  useEffect(() => {
    let cancelled = false
    const todo = items.filter((g) => g.kind === 'graph' && g.status !== 'running').map((g) => g.id)
    const worker = async () => { while (!cancelled && todo.length) await runItemNow(todo.shift()!) }
    worker(); worker()
    return () => { cancelled = true }
  }, [items])

  const click = (e: React.MouseEvent, id: string) => {
    if (e.shiftKey && last.current) {
      const a = graphs.findIndex((g) => g.id === last.current), b = graphs.findIndex((g) => g.id === id)
      const range = graphs.slice(Math.min(a, b), Math.max(a, b) + 1).map((g) => g.id)
      setMulti([...new Set([...chosen, ...range])])
    } else if (e.metaKey || e.ctrlKey || chosen.length) {
      setMulti(chosen.includes(id) ? chosen.filter((x) => x !== id) : [...chosen, id])
    } else {
      setMulti([id])
    }
    last.current = id
  }
  const target = chosen.length ? chosen : graphs.map((g) => g.id)
  return (
    <div className="board">
      <div className="content-head">
        <span className="content-title">All graphs</span>
        <span className="muted small">{chosen.length ? `${chosen.length} selected` : `${graphs.length} graphs — click to select, double-click to open`}</span>
        <div className="content-actions">
          {graphs.length > 0 && <button className="btn ghost" onClick={() => setMulti(chosen.length === graphs.length ? [] : graphs.map((g) => g.id))}>{chosen.length === graphs.length ? 'Select none' : 'Select all'}</button>}
          <StyleMenu graphIds={target} label={chosen.length ? 'Style selected' : 'Style all'} />
          <MenuButton className="btn" items={[
            { label: 'Draw with Matplotlib', onClick: () => target.forEach((id) => patchItem(id, { engine: 'matplotlib' })) },
            { label: 'Draw with ggplot2', disabled: !r, onClick: () => target.forEach((id) => patchItem(id, { engine: 'ggplot2' })) },
            { label: 'Draw interactive (Plotly)', onClick: () => target.forEach((id) => patchItem(id, { engine: 'plotly' })) },
          ]}>Engine <Icon name="down" size={12} /></MenuButton>
          <button className="btn accent" disabled={!graphs.length} onClick={() => { addLayout(target.slice(0, 24)); setMulti([]) }}><Icon name="layers" /> Make figure{chosen.length ? ` (${chosen.length})` : ''}</button>
          <MenuButton className="btn" items={[
            { label: 'Duplicate selected', icon: 'copy', disabled: !chosen.length, onClick: () => chosen.forEach((id) => duplicateItem(id)) },
            { label: `Delete selected${chosen.length ? ` (${chosen.length})` : ''}`, icon: 'trash', danger: true, disabled: !chosen.length, onClick: () => { if (confirm(`Delete ${chosen.length} graph${chosen.length === 1 ? '' : 's'}?`)) deleteItems(chosen) } },
          ]}><Icon name="more" /></MenuButton>
        </div>
      </div>
      <div className="board-grid" onClick={(e) => { if (e.target === e.currentTarget) setMulti([]) }}>
        {graphs.map((g) => (
          <div key={g.id} className={`board-card ${chosen.includes(g.id) ? 'selected' : ''}`} onClick={(e) => click(e, g.id)}
            onDoubleClick={() => { setMulti([]); select({ kind: 'graph', id: g.id }) }}>
            <div className="board-check">{chosen.includes(g.id) && <Icon name="check" size={13} />}</div>
            <div className="board-thumb">
              {g.svg ? <img src={svgUrl(g.svg)} alt={g.name} draggable={false} />
                : g.status === 'error' || g.status === 'incomplete' ? <span className="muted small"><Icon name="warn" size={16} /><br />{g.status === 'incomplete' ? 'Needs data' : 'Could not be drawn'}</span>
                  : <Spinner size={18} />}
            </div>
            <div className="board-name" title={g.name}>{g.name}</div>
            <div className="board-meta">{sheets.find((s) => s.id === g.sheetId)?.name} · {g.engine === 'ggplot2' ? 'ggplot2' : g.engine === 'plotly' ? 'interactive' : 'matplotlib'}</div>
          </div>
        ))}
        {!graphs.length && <div className="empty-state"><Icon name="graph" size={28} /><h3>No graphs yet</h3><p>Open a data table and click <b>Graph</b>.</p></div>}
      </div>
    </div>
  )
}
