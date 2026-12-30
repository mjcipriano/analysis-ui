import { ReactNode, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { api } from '../api'
import { useStore } from '../store'
import type { AnalysisDef, Catalog, GlossaryTerm, GraphDef, Guide, OptionDef } from '../types'
import { KIND_ORDER, TABLE_KINDS } from '../tables'
import { Icon, Modal } from './ui'

// ------------------------------------------------------------------ glossary
let glossaryIndex: Map<string, GlossaryTerm> | null = null
const AMBIGUOUS = new Set(['estimate', 'value', 'lower', 'upper', 'k', 'top', 'bottom', 'bias', 'summary', 'source', 'variable', 'w', 'group', 'statistic', 'difference'])
const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9%²χαβ]+/g, ' ').trim()

/** The glossary entry that explains a label such as a result-table column header. */
export function glossaryFor(label: string): GlossaryTerm | undefined {
  const terms = useStore.getState().catalog?.glossary ?? []
  if (!glossaryIndex || glossaryIndex.size === 0) {
    glossaryIndex = new Map()
    for (const t of terms) {
      glossaryIndex.set(norm(t.term), t)
      // generic labels mean different things in different tables, so they get no tooltip
      for (const a of t.aliases ?? []) if (!AMBIGUOUS.has(norm(a)) && !glossaryIndex.has(norm(a))) glossaryIndex.set(norm(a), t)
    }
  }
  const key = norm(label)
  return glossaryIndex.get(key) ?? glossaryIndex.get(key.replace(/\s*\(.*$/, '').trim())
}

/** A floating explanation anchored to an element; stays open while hovered or pinned by a click. */
function Popover({ anchor, onClose, children, width = 320 }: { anchor: DOMRect; onClose: () => void; children: ReactNode; width?: number }) {
  const ref = useRef<HTMLDivElement>(null)
  const [pos, setPos] = useState({ left: anchor.left, top: anchor.bottom + 6 })
  useLayoutEffect(() => {
    const h = ref.current?.offsetHeight ?? 0
    const left = Math.max(8, Math.min(anchor.left - 12, window.innerWidth - width - 8))
    const below = anchor.bottom + 6
    setPos({ left, top: below + h > window.innerHeight - 8 ? Math.max(8, anchor.top - h - 6) : below })
  }, [anchor, width])
  useEffect(() => {
    const down = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) onClose() }
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    const t = setTimeout(() => window.addEventListener('mousedown', down), 0)
    window.addEventListener('keydown', key)
    return () => { clearTimeout(t); window.removeEventListener('mousedown', down); window.removeEventListener('keydown', key) }
  }, [onClose])
  return createPortal(<div ref={ref} className="help-pop" style={{ ...pos, width }} role="tooltip">{children}</div>, document.body)
}

/** ⓘ next to an option: what it does, why you would change it, and what each choice means. */
export function InfoTip({ def, value }: { def: OptionDef; value?: any }) {
  const [anchor, setAnchor] = useState<DOMRect | null>(null)
  if (!def.help && !def.info && !def.choice_help) return null
  return (
    <>
      <button type="button" className="info-btn" aria-label={`About “${def.label}”`}
        onClick={(e) => { e.preventDefault(); e.stopPropagation(); setAnchor(anchor ? null : e.currentTarget.getBoundingClientRect()) }}>i</button>
      {anchor && (
        <Popover anchor={anchor} onClose={() => setAnchor(null)}>
          <div className="help-pop-title">{def.label}</div>
          {def.help && <p>{def.help}</p>}
          {def.info && <p className="help-pop-info">{def.info}</p>}
          {def.choice_help && def.choices && (
            <dl className="help-choices">
              {def.choices.filter((c) => def.choice_help![c.value]).map((c) => (
                <div key={c.value} className={value === c.value ? 'on' : ''}><dt>{c.label}</dt><dd>{def.choice_help![c.value]}</dd></div>
              ))}
            </dl>
          )}
        </Popover>
      )}
    </>
  )
}

/** A term with a dotted underline; hover or click shows its glossary entry. */
export function Term({ label, children }: { label: string; children?: ReactNode }) {
  const [anchor, setAnchor] = useState<DOMRect | null>(null)
  const t = glossaryFor(label)
  if (!t) return <>{children ?? label}</>
  return (
    <>
      <span className="term" tabIndex={0} title={t.short} onClick={(e) => { e.stopPropagation(); setAnchor(e.currentTarget.getBoundingClientRect()) }}>{children ?? label}</span>
      {anchor && (
        <Popover anchor={anchor} onClose={() => setAnchor(null)} width={360}>
          <div className="help-pop-title">{t.term}</div>
          <p>{t.short}</p>
          <p className="help-pop-info">{t.long}</p>
          <button className="link" onClick={() => { setAnchor(null); useStore.getState().setUi({ help: { tab: 'glossary', id: t.term } }) }}>Open the glossary</button>
        </Popover>
      )}
    </>
  )
}

// -------------------------------------------------------------------- guides
function Bullets({ items }: { items?: string[] }) {
  if (!items?.length) return null
  return <ul>{items.map((t, i) => <li key={i}>{t}</li>)}</ul>
}

/**
 * The teaching guide of an analysis or graph type. `onAnalysis` is called
 * when the reader clicks an alternative analysis.
 */
export function GuideView({ guide, name, engine, onAnalysis, compact }: { guide: Guide; name?: string; engine?: string; onAnalysis?: (id: string) => void; compact?: boolean }) {
  const catalog = useStore((s) => s.catalog)
  const [expert, setExpert] = useState(false)
  const nameOf = (id: string) => catalog?.analyses.find((a) => a.id === id)?.name ?? id
  return (
    <div className={`guide ${compact ? 'compact' : ''}`}>
      {name && <h2>{name}{engine && <span className={`engine-badge ${engine}`}>{engine === 'r' ? 'R' : 'Python'}</span>}</h2>}
      <p className="guide-summary">{guide.summary}</p>
      {guide.when?.length ? <section><h3>When to use it</h3><Bullets items={guide.when} /></section> : null}
      {guide.data && <section><h3>What your data should look like</h3><p>{guide.data}</p></section>}
      {guide.tips?.length ? <section><h3>Making it read well</h3><Bullets items={guide.tips} /></section> : null}
      {guide.avoid?.length ? <section><h3>When to avoid it</h3><Bullets items={guide.avoid} /></section> : null}
      {guide.assumptions?.length ? (
        <section><h3>Assumptions — and how to check them</h3>
          <div className="assumptions">{guide.assumptions.map((a, i) => <div key={i}><b>{a.text}</b><span>{a.check}</span></div>)}</div>
        </section>
      ) : null}
      {guide.interpret?.length ? <section><h3>Reading the results</h3><ol>{guide.interpret.map((t, i) => <li key={i}>{t}</li>)}</ol></section> : null}
      {guide.alternatives?.length ? (
        <section><h3>Consider instead</h3>
          <div className="alternatives">{guide.alternatives.map((a) => (
            <div key={a.analysis}>
              {onAnalysis ? <button className="link" onClick={() => onAnalysis(a.analysis)}>{nameOf(a.analysis)}</button> : <b>{nameOf(a.analysis)}</b>}
              <span> — when {a.when.replace(/^when\s+/i, '')}</span>
            </div>
          ))}</div>
        </section>
      ) : null}
      {guide.pitfalls?.length ? <section><h3>Common mistakes</h3><Bullets items={guide.pitfalls} /></section> : null}
      {guide.report && <section><h3>How to report it</h3><blockquote>{guide.report}</blockquote></section>}
      {(guide.details || guide.references?.length) && (
        <section className="guide-expert">
          <button className="opt-section-head" onClick={() => setExpert(!expert)}><Icon name="chevron" size={13} className={expert ? 'rot90' : ''} /><span>For statisticians: methods and references</span></button>
          {expert && <div>{guide.details && <p>{guide.details}</p>}{guide.references?.length ? <ul className="refs">{guide.references.map((r, i) => <li key={i}>{r}</li>)}</ul> : null}</div>}
        </section>
      )}
    </div>
  )
}

// ------------------------------------------------------------ test chooser
function activeSheet() {
  const s = useStore.getState()
  if (s.selection.kind === 'sheet') return s.sheets.find((x) => x.id === (s.selection as any).id)
  if (s.selection.kind === 'analysis' || s.selection.kind === 'graph') return s.sheets.find((x) => x.id === s.items.find((i) => i.id === (s.selection as any).id)?.sheetId)
  return s.sheets[0]
}

/** Create the analysis on the current table (or load its example data first when there is no table). */
export async function useAnalysis(def: AnalysisDef, withSample = false) {
  const s = useStore.getState()
  let sheet = withSample ? undefined : activeSheet()
  if (!sheet && def.guide?.sample) {
    const res = await api.sample(def.guide.sample)
    if (res.status === 'ok') { s.addWireSheets(res.sheets); sheet = useStore.getState().sheets.slice(-1)[0] }
  }
  if (!sheet) { s.setUi({ help: null, newTable: {} }); return }       // first make a table for it
  if (sheet) useStore.getState().addAnalysis(sheet.id, def.id)
  s.setUi({ help: null })
}

function ChooserView({ catalog, onGuide }: { catalog: Catalog; onGuide: (id: string) => void }) {
  const tree = catalog.chooser
  const [path, setPath] = useState<{ node: string; pick: number }[]>([])
  if (!tree?.nodes) return <p className="muted">The guide is not available.</p>
  let nodeId = tree.start
  let results: { analysis: string; why: string }[] | null = null
  const crumbs: { q: string; a: string }[] = []
  for (const step of path) {
    const n = tree.nodes[step.node]
    const o = n.options[step.pick]
    crumbs.push({ q: n.question, a: o.label })
    if (o.results) { results = o.results; break }
    nodeId = o.next!
  }
  const node = tree.nodes[nodeId]
  const sheet = activeSheet()
  return (
    <div className="chooser">
      {crumbs.length > 0 && (
        <div className="chooser-crumbs">
          {crumbs.map((c, i) => <button key={i} title={c.q} onClick={() => setPath(path.slice(0, i))}>{c.a}</button>)}
          <button className="link" onClick={() => setPath([])}>Start over</button>
        </div>
      )}
      {!results && (
        <>
          <h2>{node.question}</h2>
          {node.help && <p className="muted">{node.help}</p>}
          <div className="chooser-options">
            {node.options.map((o, i) => (
              <button key={i} onClick={() => setPath([...path, { node: nodeId, pick: i }])}>
                <b>{o.label}</b>{o.hint && <span>{o.hint}</span>}<Icon name="chevron" size={14} />
              </button>
            ))}
          </div>
        </>
      )}
      {results && (
        <>
          <h2>{results.length === 1 ? 'Recommended analysis' : 'Recommended analyses'}</h2>
          <div className="chooser-results">
            {results.map((r, i) => {
              const def = catalog.analyses.find((a) => a.id === r.analysis)
              if (!def) return null
              return (
                <div key={r.analysis} className={`chooser-result ${i === 0 ? 'best' : ''}`}>
                  <div className="chooser-result-head"><b>{def.name}</b>{i === 0 && <span className="tag">best fit</span>}<span className={`engine-badge ${def.engine}`}>{def.engine === 'r' ? 'R' : 'Python'}</span></div>
                  <p>{r.why}</p>
                  {def.guide?.data && <p className="muted small"><b>Data:</b> {def.guide.data}</p>}
                  <div className="chooser-result-actions">
                    <button className="btn primary" disabled={!def.available} onClick={() => useAnalysis(def)} title={def.available ? '' : def.unavailable_reason ?? ''}>
                      {sheet ? `Run on “${sheet.name}”` : def.guide?.sample ? 'Try it with example data' : 'Start with an empty table'}</button>
                    {sheet && def.guide?.sample && <button className="btn" disabled={!def.available} onClick={() => useAnalysis(def, true)}>Try with example data</button>}
                    <button className="btn ghost" onClick={() => onGuide(def.id)}>Read the guide</button>
                  </div>
                </div>
              )
            })}
          </div>
        </>
      )}
    </div>
  )
}

// -------------------------------------------------------------- help center
const TABS: { id: NonNullable<ReturnType<typeof useStore.getState>['ui']['help']>['tab']; label: string; icon: string }[] = [
  { id: 'start', label: 'Getting started', icon: 'sparkle' },
  { id: 'tables', label: 'Data tables', icon: 'table' },
  { id: 'choose', label: 'Which analysis?', icon: 'wand' },
  { id: 'analyses', label: 'Analyses', icon: 'results' },
  { id: 'graphs', label: 'Graphs', icon: 'graph' },
  { id: 'figures', label: 'Making figures', icon: 'layers' },
  { id: 'glossary', label: 'Glossary', icon: 'info' },
  { id: 'keys', label: 'Shortcuts', icon: 'sliders' },
]

function Browser<T extends AnalysisDef | GraphDef>({ items, categories, selected, onSelect, render }: {
  items: T[]; categories: string[]; selected?: string; onSelect: (id: string) => void; render: (d: T) => ReactNode
}) {
  const [q, setQ] = useState('')
  const shown = items.filter((d) => !q || `${d.name} ${d.description} ${d.category} ${d.guide?.summary ?? ''}`.toLowerCase().includes(q.toLowerCase()))
  const current = items.find((d) => d.id === selected) ?? shown[0]
  return (
    <div className="help-browser">
      <div className="help-list">
        <div className="picker-search"><Icon name="search" size={14} /><input placeholder="Search…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        {categories.map((c) => {
          const group = shown.filter((d) => d.category === c)
          if (!group.length) return null
          return (
            <div key={c}>
              <div className="picker-group">{c}</div>
              {group.map((d) => <button key={d.id} className={`picker-cat ${current?.id === d.id ? 'on' : ''}`} onClick={() => onSelect(d.id)}>{d.name}</button>)}
            </div>
          )
        })}
      </div>
      <div className="help-detail">{current ? render(current) : <p className="muted pad">Nothing matches.</p>}</div>
    </div>
  )
}

export function HelpCenter() {
  const help = useStore((s) => s.ui.help)
  const catalog = useStore((s) => s.catalog)
  const setUi = useStore((s) => s.setUi)
  const [q, setQ] = useState('')
  const glossary = useMemo(() => [...(catalog?.glossary ?? [])].sort((a, b) => a.term.localeCompare(b.term)), [catalog])
  useEffect(() => { if (help?.tab === 'glossary') setQ(help.id ?? '') }, [help?.tab, help?.id])
  if (!help || !catalog) return null
  const go = (tab: typeof help.tab, id?: string) => setUi({ help: { tab, id } })
  const mac = /Mac/i.test(navigator.platform)
  const mod = mac ? '⌘' : 'Ctrl'
  const terms = glossary.filter((t) => !q || `${t.term} ${(t.aliases ?? []).join(' ')} ${t.short}`.toLowerCase().includes(q.toLowerCase()))
  return (
    <Modal title="Help" onClose={() => setUi({ help: null })} width={1080}>
      <div className="help-center">
        <nav className="help-tabs">
          {TABS.map((t) => <button key={t.id} className={help.tab === t.id ? 'on' : ''} onClick={() => go(t.id)}><Icon name={t.icon} size={15} /> {t.label}</button>)}
        </nav>
        <div className="help-body">
          {help.tab === 'start' && (
            <div className="guide">
              <h2>Getting started</h2>
              <p className="guide-summary">Analysis UI works in three steps: put your numbers in a table, choose an analysis or a graph, then adjust its options — results and graphs update as you go.</p>
              <section><h3>1 · Enter your data</h3>
                <Bullets items={[
                  'Type into a new table, paste from Excel (Ctrl/⌘+V — a header row becomes the column names), or drop a file anywhere on the window.',
                  'Two layouts work everywhere. Either give each group its own column (Control | Drug A | Drug B), or use one column for the values and another that names the group of each row. Pick whichever matches how your data already look.',
                  'Each column is numbers, categories or ordered categories; the type is detected as you type and can be changed from the ▾ on the column header. The order of categories set there is the order used in graphs and tables.',
                  'One row should be one independent unit (animal, patient, culture). Replicate wells from the same animal are not independent — average them first or use a nested analysis.',
                ]} /></section>
              <section><h3>2 · Analyze</h3>
                <Bullets items={[
                  'Click Analyze and pick an analysis — or use “Which analysis?” if you are not sure. Columns are assigned automatically; change them on the left.',
                  'Every option has an ⓘ that explains what it does and when to change it. Every analysis has a Guide tab: when to use it, its assumptions and how to check them, how to read each result, and common mistakes.',
                  'Results start with a plain-language conclusion. Column headers with a dotted underline explain themselves when you point at them.',
                ]} /></section>
              <section><h3>3 · Graph</h3>
                <Bullets items={[
                  'Click Graph and choose a type. To change something, click it on the graph: a title, an axis, a bar or line, the legend, or empty space for the general settings. The Format panel has everything.',
                  'Switch between the matplotlib and ggplot2 engines at any time. Apply a style set (Nature, Science, slide …) to make all graphs of a project look alike, and combine graphs into multi-panel figures.',
                  'Export PNG or TIFF at up to 1200 dpi, or vector PDF/SVG.',
                ]} /></section>
              <section><h3>Good habits</h3>
                <Bullets items={[
                  'Decide the analysis before looking at the results, and report the size of an effect with its confidence interval — not only the P value.',
                  'Show the individual data points when groups are small.',
                  'A P value above 0.05 means the data are compatible with no difference; it does not show that there is none.',
                ]} /></section>
              <section><h3>Use it with your Claude account</h3>
                <p>Claude Desktop can work in this app for you — load data, run analyses, make graphs — with your own Claude account and no API key.</p>
                <button className="btn" onClick={() => setUi({ help: null, claudeConnect: true })}><Icon name="link" /> Connect to Claude…</button></section>
              <div className="guide-actions">
                <button className="btn primary" onClick={() => go('choose')}><Icon name="wand" /> Which analysis should I use?</button>
                <button className="btn" onClick={() => go('glossary')}>Open the glossary</button>
              </div>
            </div>
          )}
          {help.tab === 'tables' && (
            <div className="guide">
              <h2>Data tables</h2>
              <p className="guide-summary">The type of a table says how its numbers are laid out. It decides which analyses and graphs are offered first and fills in their columns for you.</p>
              <div className="guide-actions">
                <button className="btn primary" onClick={() => setUi({ help: null, newTable: { tab: 'guide' } })}><Icon name="wand" /> Which table do I need?</button>
                <button className="btn" onClick={() => setUi({ help: null, newTable: {} })}><Icon name="table" /> New data table</button>
              </div>
              {KIND_ORDER.map((k) => (
                <section key={k}>
                  <h3>{TABLE_KINDS[k].label}</h3>
                  <p>{TABLE_KINDS[k].holds}</p>
                  <p className="small muted">Analyses: {TABLE_KINDS[k].analyses}. Graphs: {TABLE_KINDS[k].graphs}.{' '}
                    <button className="link" onClick={() => setUi({ help: null, newTable: { kind: k } })}>Create one</button></p>
                </section>
              ))}
              <section><h3>Replicates, means, missing and excluded values</h3>
                <Bullets items={[
                  'Column, Grouped, XY and Nested tables take the individual replicate values; the app calculates mean, SD, SEM, confidence intervals or range.',
                  'Column, Grouped and XY tables can instead take a mean, an SD or SEM, and N that were calculated elsewhere. Only analyses and graphs that work from summaries are offered for them.',
                  'In a column table with matched rows, one row is one subject.',
                  'Leave missing values empty. Excluded values stay visible in the table and are left out; neither is ever counted as zero.',
                  'The type can be changed later from the “Table type” chip above the table.',
                ]} /></section>
            </div>
          )}
          {help.tab === 'choose' && <ChooserView catalog={catalog} onGuide={(id) => go('analyses', id)} />}
          {help.tab === 'analyses' && (
            <Browser items={catalog.analyses} categories={catalog.analysis_categories} selected={help.id} onSelect={(id) => go('analyses', id)}
              render={(d) => (
                <>
                  {d.guide ? <GuideView guide={d.guide} name={d.name} engine={d.engine} onAnalysis={(id) => go('analyses', id)} /> : <div className="guide"><h2>{d.name}</h2><p>{d.description}</p></div>}
                  <div className="guide-actions">
                    <button className="btn primary" disabled={!d.available} onClick={() => useAnalysis(d)}>{activeSheet() ? `Run on “${activeSheet()!.name}”` : 'Try it'}</button>
                    {d.guide?.sample && <button className="btn" disabled={!d.available} onClick={() => useAnalysis(d, true)}>Try with example data</button>}
                  </div>
                </>
              )} />
          )}
          {help.tab === 'graphs' && (
            <Browser items={catalog.graphs} categories={catalog.graph_categories} selected={help.id} onSelect={(id) => go('graphs', id)}
              render={(d) => d.guide ? <GuideView guide={d.guide} name={d.name} /> : <div className="guide"><h2>{d.name}</h2><p>{d.description}</p></div>} />
          )}
          {help.tab === 'figures' && catalog.figure_guide?.topics && (
            <div className="guide" data-testid="figure-guide">
              <h2>{catalog.figure_guide.title}</h2>
              <p className="guide-summary">{catalog.figure_guide.summary}</p>
              {catalog.figure_guide.topics.map((t) => (
                <section key={t.id} id={`figure-help-${t.id}`}><h3>{t.title}</h3>
                  {t.text?.map((p, i) => <p key={i}>{p}</p>)}
                  {t.points && <Bullets items={t.points} />}
                </section>
              ))}
            </div>
          )}
          {help.tab === 'glossary' && (
            <div className="glossary">
              <div className="picker-search"><Icon name="search" size={14} /><input autoFocus placeholder="Search terms… (P value, SEM, power, odds ratio)" value={q} onChange={(e) => setQ(e.target.value)} /></div>
              <div className="glossary-list">
                {terms.map((t) => (
                  <div key={t.term} className="glossary-term">
                    <h3>{t.term}{t.aliases?.length ? <span className="muted"> · {t.aliases.slice(0, 4).join(', ')}</span> : null}</h3>
                    <p><b>{t.short}</b></p>
                    <p>{t.long}</p>
                    {t.see?.length ? <p className="small muted">See also: {t.see.map((x, i) => <span key={x}>{i > 0 && ', '}<button className="link" onClick={() => setQ(x)}>{x}</button></span>)}</p> : null}
                  </div>
                ))}
                {!terms.length && <p className="muted">No term matches “{q}”.</p>}
              </div>
            </div>
          )}
          {help.tab === 'keys' && (
            <div className="guide">
              <h2>Keyboard and mouse</h2>
              <table className="keys"><tbody>
                {[[`${mod} + K`, 'Search and run anything: analyses, graph types, tables, styles, glossary terms'],
                  [`${mod} + J`, 'Open or close the AI assistant'],
                  ['F1', 'Open this help'],
                  [`${mod} + V`, 'Paste cells into the table — or, anywhere else, create a new table from the clipboard'],
                  [`${mod} + Z  /  ${mod} + Shift + Z`, 'Undo / redo: changes to the data on a table, changes to the graph on a graph'],
                  ['▾ on a column header, or right-click it', 'Rename a column, change its type, reorder its categories, sort, transform'],
                  ['Select columns, then Analyze / Graph', 'Use only the selected columns'],
                  [`${mod}-click or Shift-click items in the sidebar`, 'Select several results or graphs for bulk actions (right-click)'],
                  ['Click part of a graph', 'Edit it there: title, axis, data set, legend; empty space for the graph settings. Drag the legend to move it'],
                  ['Tab, then Enter, on a graph', 'The same without a mouse; Esc closes'],
                  ['Double-click a name', 'Rename a table, analysis, graph or figure'],
                  ['ⓘ next to an option', 'What the option does, when to change it, and what each choice means'],
                  ['Dotted-underlined column header', 'What that statistic means'],
                ].map(([k, v]) => <tr key={k}><td><kbd>{k}</kbd></td><td>{v}</td></tr>)}
              </tbody></table>
            </div>
          )}
        </div>
      </div>
    </Modal>
  )
}
