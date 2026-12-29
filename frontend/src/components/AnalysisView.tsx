import { useState } from 'react'
import { download, safeName } from '../format'
import { graphForAnalysis } from '../graphFor'
import { useAnalysisRunner } from '../runner'
import { useStore } from '../store'
import { analysisView, type ViewColumn } from '../tables'
import { unsupported } from '../wiring'
import type { AnalysisItem } from '../types'
import { runExport } from './ExportAll'
import { GuideView } from './Help'
import { OptionsForm } from './OptionsForm'
import { ResultsView, resultsToHtml } from './ResultsView'
import { EditableText, Icon, MenuButton, Spinner } from './ui'

export function AnalysisView({ item }: { item: AnalysisItem }) {
  const def = useStore((s) => s.catalog?.analyses.find((a) => a.id === item.analysisId))
  const sheet = useStore((s) => s.sheets.find((x) => x.id === item.sheetId))
  const { setOptions, renameItem, deleteItem, duplicateItem, resetOptions, select } = useStore.getState()
  const { rerun } = useAnalysisRunner(item, def, sheet)
  const [tab, setTab] = useState<'results' | 'guide'>('results')

  if (!def) return <div className="empty-state"><h3>Unknown analysis</h3><p>“{item.analysisId}” is not available in this version.</p></div>

  // outlier analysis: the values it flagged, as cells of the data table
  const flagged: { col: number; row: number }[] = []
  if (item.analysisId === 'outliers' && sheet && item.results && item.status === 'ok') {
    const table = item.results.elements.find((e: any) => e.type === 'table' && e.title === 'Outliers found') as any
    const view = analysisView(sheet, def.id)
    for (const r of table?.rows ?? []) {
      const name = item.options.layout === 'long' ? item.options.dep : r.group
      const source = view.columns.find((c) => c.name === name) as ViewColumn | undefined
      let row = Number(r.row) - 1
      if (!source || row < 0 || Number(source.values[row]) !== Number(r.value)) continue
      // in a table with a layout the row of the view is not the row of the grid
      let col = sheet.columns.findIndex((c) => c.id === source.id)
      const at = source.src?.[row]
      if (at) [col, row] = at
      if (col >= 0) flagged.push({ col, row })
    }
  }
  const excludeFlagged = () => {
    const st = useStore.getState()
    st.toggleExcluded(item.sheetId, flagged)
    st.toast(`${flagged.length} value${flagged.length === 1 ? '' : 's'} excluded. Report exclusions and the rule used in your methods.`)
  }
  const found = graphForAnalysis(item, sheet)
  const graphDef = found && useStore.getState().catalog?.graphs.find((g) => g.id === found.type)
  // no button for a graph that could not be drawn from this table
  const suggestion = graphDef && !unsupported(graphDef, sheet) ? found : null
  const makeGraph = () => {
    if (!suggestion) return
    const st = useStore.getState()
    const id = st.addGraph(item.sheetId, suggestion.type, suggestion.options)
    if (id) { st.select({ kind: 'graph', id }); st.toast(`Graph created: ${suggestion.why}.`) }
  }
  const exportResults = (format: string) => {
    if (!item.results) return
    runExport('/api/export/results', { title: item.name, items: [{ name: item.name, subtitle: sheet ? `Data: ${sheet.name}` : undefined, results: item.results }], format, name: item.name }, `${safeName(item.name)}.${format}`)
  }
  const exportHtml = () => {
    if (!item.results) return
    download(new Blob([resultsToHtml(item.name, item.results)], { type: 'text/html' }), `${safeName(item.name)}.html`)
  }

  return (
    <div className="split">
      <aside className="panel left">
        <div className="panel-head">
          <div>
            <div className="panel-title">{def.name}</div>
            <div className="panel-sub">
              <span className={`engine-badge ${def.engine}`}>{def.engine === 'r' ? 'R' : 'Python'}</span>
              {sheet && <button className="link" onClick={() => select({ kind: 'sheet', id: sheet.id })}>{sheet.name}</button>}
            </div>
          </div>
          <button className="icon-btn" title="Reset options to defaults" onClick={() => resetOptions(item.id)}><Icon name="refresh" /></button>
        </div>
        {def.description && <div className="panel-desc">{def.description}</div>}
        <OptionsForm schema={def.options} values={item.options} sheet={sheet && analysisView(sheet, def.id)} scope={`a:${def.id}`}
          onChange={(patch) => setOptions(item.id, patch)} openSections={['Data', 'Options', 'Model', 'Test']} />
      </aside>
      <section className="content">
        <div className="content-head">
          <EditableText className="content-title" value={item.name} onCommit={(v) => renameItem(item.id, v)} />
          {def.guide && (
            <div className="segmented view-tabs">
              <button className={tab === 'results' ? 'on' : ''} onClick={() => setTab('results')}>Results</button>
              <button className={tab === 'guide' ? 'on' : ''} onClick={() => setTab('guide')} title="When to use this analysis, its assumptions, and how to read the results">Guide</button>
            </div>
          )}
          <div className="content-actions">
            {item.status === 'running' && <span className="status"><Spinner /> Calculating…</span>}
            {flagged.length > 0 && (
              <button className="btn" title="Leave the flagged values out of every analysis and graph of this table. They stay in the table, greyed out, and can be included again." onClick={excludeFlagged}>
                <Icon name="x" /> Exclude {flagged.length} flagged value{flagged.length === 1 ? '' : 's'}</button>
            )}
            {suggestion && (
              <button className="btn" title={`Create a graph of these data: ${suggestion.why}`} onClick={makeGraph}><Icon name="graph" /> Graph these results</button>
            )}
            <MenuButton className="btn" items={[
              { label: 'Export to Word (.docx)', icon: 'download', disabled: !item.results, hint: 'editable tables', onClick: () => exportResults('docx') },
              { label: 'Export to Excel (.xlsx)', icon: 'download', disabled: !item.results, hint: 'real numbers', onClick: () => exportResults('xlsx') },
              { label: 'Export as Markdown', icon: 'download', disabled: !item.results, onClick: () => exportResults('md') },
              { label: 'Save report as HTML', icon: 'download', onClick: exportHtml, disabled: !item.results },
              { label: 'Print…', icon: 'results', disabled: !item.results, onClick: () => {
                const w = window.open('', '_blank')
                if (w && item.results) { w.document.write(resultsToHtml(item.name, item.results)); w.document.close(); w.focus(); w.print() }
              } },
              { divider: true },
              { label: 'Recalculate', icon: 'refresh', onClick: rerun },
              { label: 'Duplicate', icon: 'copy', onClick: () => duplicateItem(item.id) },
              { label: 'Delete', icon: 'trash', danger: true, onClick: () => deleteItem(item.id) },
            ]}><Icon name="more" /></MenuButton>
          </div>
        </div>
        <div className={`content-body ${item.status === 'running' ? 'stale' : ''}`}>
          {tab === 'guide' && def.guide && (
            <div className="guide-wrap">
              <GuideView guide={def.guide} name={def.name} engine={def.engine}
                onAnalysis={(id) => { if (sheet) useStore.getState().addAnalysis(sheet.id, id) }} />
            </div>
          )}
          {tab === 'results' && <>
          {!sheet && <div className="empty-state"><h3>The data table for this analysis was deleted.</h3></div>}
          {sheet && item.status === 'incomplete' && (
            <div className="empty-state wide">
              <Icon name="sliders" size={28} />
              <h3>Choose your data</h3>
              <p>Pick columns on the left to see results: <b>{item.message}</b></p>
              {def.guide && (
                <div className="need-box">
                  <p>{def.guide.summary}</p>
                  {def.guide.data && <p><b>What it needs:</b> {def.guide.data}</p>}
                  <button className="link" onClick={() => setTab('guide')}>Read the full guide</button>
                </div>
              )}
            </div>
          )}
          {sheet && item.status === 'error' && (
            <div className="error-box">
              <Icon name="warn" size={18} />
              <div>
                <div className="error-title">This analysis could not be completed</div>
                {(item.message ?? '').split('\n').map((l, i) => <p key={i}>{l}</p>)}
              </div>
            </div>
          )}
          {sheet && item.results && item.status !== 'incomplete' && item.status !== 'error' && (
            <ResultsView results={item.results} sheetId={item.sheetId} />
          )}
          {sheet && !item.results && (item.status === 'idle' || item.status === 'running') && (
            <div className="empty-state"><Spinner size={22} /><p>Calculating…</p></div>
          )}
          </>}
        </div>
      </section>
    </div>
  )
}
