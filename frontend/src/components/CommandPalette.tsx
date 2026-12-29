import { useEffect, useMemo, useRef, useState } from 'react'
import { openNewSchematic } from './NewSchematic'
import { createPortal } from 'react-dom'
import { useStore } from '../store'
import { Icon } from './ui'
import { recommendedFor, unsupported } from '../wiring'

interface Cmd { id: string; label: string; hint?: string; icon: string; group: string; run: () => void; disabled?: boolean }

/** Ctrl/⌘+K: find and run anything — analyses, graph types, navigation, actions. */
export function CommandPalette({ onImport }: { onImport: () => void }) {
  const open = useStore((s) => s.ui.palette)
  const setUi = useStore((s) => s.setUi)
  const [q, setQ] = useState('')
  const [active, setActive] = useState(0)
  const list = useRef<HTMLDivElement>(null)
  const s = useStore()

  const sheet = useMemo(() => {
    if (s.selection.kind === 'sheet') return s.sheets.find((x) => x.id === (s.selection as any).id)
    if (s.selection.kind === 'analysis' || s.selection.kind === 'graph') return s.sheets.find((x) => x.id === s.items.find((i) => i.id === (s.selection as any).id)?.sheetId)
    return s.sheets[0]
  }, [s.selection, s.sheets, s.items])

  const commands = useMemo<Cmd[]>(() => {
    if (!open || !s.catalog) return []
    const out: Cmd[] = []
    const close = () => setUi({ palette: false })
    const add = (c: Omit<Cmd, 'run'> & { run: () => void }) => out.push({ ...c, run: () => { close(); c.run() } })
    add({ id: 'new', label: 'New data table…', hint: 'choose a type', icon: 'table', group: 'Actions', run: () => setUi({ newTable: {} }) })
    add({ id: 'which-table', label: 'Which table do I need?', hint: 'guide', icon: 'wand', group: 'Actions', run: () => setUi({ newTable: { tab: 'guide' } }) })
    add({ id: 'blank', label: 'New empty grid (no table type)', icon: 'table', group: 'Actions', run: s.addBlankSheet })
    if (sheet) add({ id: 'table-type', label: `Table type of “${sheet.name}”: change / what is this?`, icon: 'table', group: 'Actions', run: () => { s.select({ kind: 'sheet', id: sheet.id }); setUi({ tableType: sheet.id }) } })
    add({ id: 'import', label: 'Import a file…', icon: 'upload', group: 'Actions', run: onImport })
    add({ id: 'assistant', label: 'Ask the assistant', hint: 'AI', icon: 'sparkle', group: 'Actions', run: () => setUi({ assistant: true }) })
    add({ id: 'ai', label: 'AI settings (API key)…', icon: 'sliders', group: 'Actions', run: () => setUi({ aiSettings: true }) })
    add({ id: 'claude', label: 'Connect to Claude (use your Claude account)…', icon: 'link', group: 'Actions', run: () => setUi({ claudeConnect: true }) })
    add({ id: 'board', label: 'Show all graphs', icon: 'layers', group: 'Actions', run: () => s.select({ kind: 'board' }) })
    add({ id: 'figure', label: 'New multi-panel figure', icon: 'layers', group: 'Actions', disabled: !s.items.some((i) => i.kind === 'graph'), run: () => { s.addLayout() } })
    add({ id: 'schematic', label: 'New schematic (free canvas)', icon: 'edit', group: 'Actions', run: () => { openNewSchematic() } })
    add({ id: 'help', label: 'Help: getting started', icon: 'info', group: 'Actions', run: () => setUi({ help: { tab: 'start' } }) })
    add({ id: 'choose', label: 'Which analysis should I use?', hint: 'guide', icon: 'wand', group: 'Actions', run: () => setUi({ help: { tab: 'choose' } }) })
    for (const t of s.catalog.glossary ?? []) add({ id: `t:${t.term}`, label: `What is “${t.term}”?`, hint: 'glossary', icon: 'info', group: 'Glossary', run: () => setUi({ help: { tab: 'glossary', id: t.term } }) })
    add({ id: 'dark', label: s.dark ? 'Switch to light mode' : 'Switch to dark mode', icon: s.dark ? 'sun' : 'moon', group: 'Actions', run: () => s.setDark(!s.dark) })
    for (const st of s.allStyles()) add({ id: `st:${st.id}`, label: `Style all graphs: ${st.label}`, icon: 'wand', group: 'Styles', disabled: !s.items.some((i) => i.kind === 'graph'), run: () => { const n = s.applyStyle(st.id); s.toast(`Style applied to ${n} graph${n === 1 ? '' : 's'}.`) } })
    for (const sh of s.sheets) add({ id: `s:${sh.id}`, label: sh.name, hint: 'table', icon: 'table', group: 'Go to', run: () => s.select({ kind: 'sheet', id: sh.id }) })
    for (const it of s.items) add({ id: `i:${it.id}`, label: it.name, hint: it.kind === 'graph' ? 'graph' : 'results', icon: it.kind === 'graph' ? 'graph' : 'results', group: 'Go to', run: () => s.select({ kind: it.kind, id: it.id }) })
    for (const l of s.layouts) add({ id: `l:${l.id}`, label: l.name, hint: 'figure', icon: 'layers', group: 'Go to', run: () => s.select({ kind: 'layout', id: l.id }) })
    if (sheet) {
      // what suits the table's type comes first
      const lead = <T extends { id: string; name: string; options: any[] }>(list: T[], what: 'analyses' | 'graphs') => { const first = recommendedFor(sheet, what, list); return [...first, ...list.filter((d) => !first.includes(d))] }
      for (const a of lead(s.catalog.analyses, 'analyses')) add({ id: `a:${a.id}`, label: a.name, hint: a.category, icon: 'results', group: `Analyze “${sheet.name}”`, disabled: !a.available || !!unsupported(a, sheet), run: () => { s.addAnalysis(sheet.id, a.id) } })
      for (const g of lead(s.catalog.graphs, 'graphs')) add({ id: `g:${g.id}`, label: g.name, hint: g.category, icon: 'graph', group: `Graph “${sheet.name}”`, disabled: !!unsupported(g, sheet), run: () => { s.addGraph(sheet.id, g.id) } })
    }
    return out
  }, [open, s.catalog, s.sheets, s.items, s.layouts, s.dark, sheet])   // eslint-disable-line react-hooks/exhaustive-deps

  const shown = useMemo(() => {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean)
    const hit = commands.filter((c) => words.every((w) => `${c.label} ${c.hint ?? ''} ${c.group}`.toLowerCase().includes(w)))
    return (q ? hit : hit.filter((c) => !c.group.startsWith('Graph') && !c.group.startsWith('Analyze') && c.group !== 'Styles' && c.group !== 'Glossary')).slice(0, 60)
  }, [commands, q])

  useEffect(() => { setActive(0) }, [q, open])
  useEffect(() => { if (open) setQ('') }, [open])
  useEffect(() => { list.current?.querySelector('.cmd.active')?.scrollIntoView({ block: 'nearest' }) }, [active])
  if (!open) return null
  const go = (c?: Cmd) => { if (c && !c.disabled) c.run() }
  let group = ''
  return createPortal(
    <div className="modal-backdrop palette-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) setUi({ palette: false }) }}>
      <div className="palette">
        <div className="palette-input">
          <Icon name="search" size={16} />
          <input autoFocus value={q} placeholder="Search analyses, graph types, tables, actions…" onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => Math.min(a + 1, shown.length - 1)) }
              if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)) }
              if (e.key === 'Enter') go(shown[active])
              if (e.key === 'Escape') setUi({ palette: false })
            }} />
          <kbd>esc</kbd>
        </div>
        <div className="palette-list" ref={list}>
          {shown.map((c, i) => {
            const head = c.group !== group ? (group = c.group) : null
            return (
              <div key={c.id}>
                {head && <div className="palette-group">{head}</div>}
                <button className={`cmd ${i === active ? 'active' : ''}`} disabled={c.disabled} onMouseEnter={() => setActive(i)} onClick={() => go(c)}>
                  <Icon name={c.icon} size={15} /><span className="cmd-label">{c.label}</span>{c.hint && <span className="cmd-hint">{c.hint}</span>}
                </button>
              </div>
            )
          })}
          {!shown.length && <div className="muted pad">Nothing matches “{q}”.</div>}
        </div>
      </div>
    </div>, document.body)
}
