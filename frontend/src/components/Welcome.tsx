import { openNewSchematic } from './NewSchematic'
import { useEffect, useRef, useState } from 'react'
import { aiReady, loadAiConfig } from '../ai'
import { api } from '../api'
import { forgetRecent, listRecent, openRecent, useStore, type RecentProject } from '../store'
import { Icon, Modal, Spinner } from './ui'

const useAi = () => aiReady() && loadAiConfig().importWithAi

/** Pasted text becomes a table (through the AI import preview when that is switched on). */
export async function importText(text: string) {
  const { addWireSheets, toast, setUi } = useStore.getState()
  if (useAi()) { setUi({ aiImport: { text } }); return }
  try {
    const res = await api.importText(text)
    if (res.status === 'ok') { addWireSheets(res.sheets); toast('Table created from the pasted data.') } else toast(res.message, 'error')
  } catch { toast('Could not read the pasted data.', 'error') }
}

export async function importFiles(files: FileList | File[]) {
  const { addWireSheets, toast, loadProject, setUi } = useStore.getState()
  const forAi: File[] = []
  for (const file of Array.from(files)) {
    if (/\.aui(\.json)?$/i.test(file.name)) {
      try {
        const p = JSON.parse(await file.text())
        if (p.format !== 'analysis-ui-project') throw new Error('not a project')
        loadProject(p)
        toast(`Opened “${p.name}”.`)
      } catch { toast(`“${file.name}” is not a valid Analysis UI project.`, 'error') }
      continue
    }
    // spreadsheets and text files can be messy: let the AI find the tables (with a preview)
    if (useAi() && /\.(csv|tsv|txt|tab|xlsx|xlsm|xls)$/i.test(file.name)) { forAi.push(file); continue }
    try {
      const res = await api.importFile(file)
      if (res.status === 'ok') { addWireSheets(res.sheets); toast(`Imported ${file.name}.`) }
      else toast(res.message, 'error')
    } catch { toast(`Could not import ${file.name}.`, 'error') }
  }
  if (forAi.length) setUi({ aiImport: { files: forAi } })
}

export function PasteDialog({ onClose }: { onClose: () => void }) {
  const { addWireSheets, toast } = useStore.getState()
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const go = async () => {
    if (useAi()) { useStore.getState().setUi({ aiImport: { text } }); onClose(); return }
    setBusy(true)
    try {
      const res = await api.importText(text)
      if (res.status === 'ok') { addWireSheets(res.sheets); onClose() } else toast(res.message, 'error')
    } finally { setBusy(false) }
  }
  return (
    <Modal title="Paste data" onClose={onClose} width={640}
      footer={<><button className="btn" onClick={onClose}>Cancel</button><button className="btn primary" disabled={!text.trim() || busy} onClick={go}>{busy && <Spinner />} Create table</button></>}>
      <p className="muted">Copy cells from Excel, Google Sheets or a CSV file and paste them here. The first row is used as column names when it contains text.</p>
      <textarea className="paste-area" autoFocus rows={12} value={text} onChange={(e) => setText(e.target.value)}
        placeholder={'Control\tDrug A\tDrug B\n98.2\t84.1\t70.3\n101.5\t90.7\t68.9\n…'} />
    </Modal>
  )
}

const HINT_ICON: Record<string, string> = { column: 'graph', paired: 'layers', grouped: 'graph', xy: 'sliders', survival: 'results', contingency: 'table', roc: 'results', volcano: 'sparkle', multivariate: 'layers', agreement: 'results', forest: 'results', waterfall: 'graph' }

/** One-click guided examples: load data, run the analysis and draw the graph a scientist would want. */
const TASKS: { id: string; title: string; text: string; sample: string; analysis: string; graph: string }[] = [
  { id: 'groups', title: 'Compare groups', text: 'Control vs. treatments: one-way ANOVA with multiple comparisons and a bar graph with significance stars.', sample: 'treatment_groups', analysis: 'anova_oneway', graph: 'column_bar' },
  { id: 'paired', title: 'Before and after', text: 'The same subjects measured twice: paired t test and a before–after plot.', sample: 'paired_bp', analysis: 'ttest_paired', graph: 'before_after' },
  { id: 'dose', title: 'Dose–response and EC50', text: 'Fit a four-parameter curve to triplicates and read the EC50 with its confidence interval.', sample: 'dose_response', analysis: 'nonlinear_regression', graph: 'dose_response' },
  { id: 'survival', title: 'Survival', text: 'Kaplan–Meier curves with censoring, log-rank test and hazard ratio.', sample: 'survival', analysis: 'kaplan_meier', graph: 'survival' },
  { id: 'relate', title: 'Relate two measurements', text: 'Correlation and linear regression with a fitted line and confidence band.', sample: 'regression', analysis: 'linear_regression', graph: 'xy_regression' },
  { id: 'twoway', title: 'Two factors at once', text: 'Treatment × sex: two-way ANOVA with interaction and a grouped bar graph.', sample: 'two_way', analysis: 'anova_factorial', graph: 'grouped_bar' },
  { id: 'counts', title: 'Counts and proportions', text: 'Responders by treatment: chi-square, Fisher’s exact test, relative risk and odds ratio.', sample: 'contingency', analysis: 'contingency', graph: 'count_bar' },
  { id: 'roc', title: 'Evaluate a diagnostic marker', text: 'ROC curves, area under the curve and the best cut-off for two biomarkers.', sample: 'diagnostic', analysis: 'roc', graph: 'roc' },
]

export function Welcome() {
  const { addWireSheets, addAnalysis, addGraph, select, toast, setUi } = useStore.getState()
  const catalog = useStore((s) => s.catalog)
  const hasProject = useStore((s) => s.sheets.length > 0)
  const [samples, setSamples] = useState<{ id: string; name: string; description: string; hint: string }[]>([])
  const [loading, setLoading] = useState<string | null>(null)
  const [paste, setPaste] = useState(false)
  const [showAll, setShowAll] = useState(false)
  const file = useRef<HTMLInputElement>(null)
  useEffect(() => { api.samples().then(setSamples).catch(() => {}) }, [])
  const [recent, setRecent] = useState<RecentProject[]>([])
  useEffect(() => { listRecent().then(setRecent) }, [])
  const ago = (t: number) => { const m = Math.round((Date.now() - t) / 60000); return m < 1 ? 'just now' : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : new Date(t).toLocaleDateString() }
  const open = async (id: string) => {
    setLoading(id)
    try {
      const res = await api.sample(id)
      if (res.status === 'ok') addWireSheets(res.sheets); else toast(res.message, 'error')
    } finally { setLoading(null) }
  }
  const runTask = async (t: typeof TASKS[number]) => {
    setLoading(t.id)
    try {
      const res = await api.sample(t.sample)
      if (res.status !== 'ok') { toast(res.message, 'error'); return }
      addWireSheets(res.sheets)
      const sheet = useStore.getState().sheets.slice(-1)[0]
      const graphId = addGraph(sheet.id, t.graph)
      const analysisId = addAnalysis(sheet.id, t.analysis)
      if (analysisId) select({ kind: 'analysis', id: analysisId })
      toast(`Example ready: the data, the analysis${graphId ? ' and a graph' : ''} are in the sidebar — change anything and it updates.`)
    } finally { setLoading(null) }
  }
  const ai = aiReady()
  const n = catalog ? { a: catalog.analyses.length, g: catalog.graphs.length } : null
  return (
    <div className="welcome">
      <div className="welcome-inner">
        <section className="hero">
          <div className="hero-text">
            <h1>Statistics and publication-ready figures, without the guesswork</h1>
            <p className="welcome-sub">
              Paste your data, pick an analysis, get a results sheet you can read and a graph you can publish.
              {n && <> {n.a} analyses and {n.g} graph types, computed by <b>R</b> and <b>Python</b> — and every step explains itself.</>}
            </p>
            <div className="hero-actions">
              <button className="btn primary big" onClick={() => setUi({ newTable: {} })}><Icon name="table" /> New data table</button>
              <button className="btn big" onClick={() => file.current?.click()}><Icon name="upload" /> Import a file</button>
              <button className="btn big" onClick={() => setPaste(true)}><Icon name="paste" /> Paste data</button>
            </div>
            <p className="hero-hint">Or drop a file anywhere, or press Ctrl/⌘+V with copied spreadsheet cells. CSV, Excel, SPSS, Stata, SAS, R, JSON, Parquet.</p>
          </div>
          <div className="hero-steps">
            {[
              { n: 1, icon: 'table', title: 'Add your data', text: 'Pick a table type that matches your experiment, or paste and import what you already have.' },
              { n: 2, icon: 'results', title: 'Analyze', text: 'Choose a test, or answer a few questions to find the right one. Results start with a plain-language conclusion.' },
              { n: 3, icon: 'graph', title: 'Graph', text: 'Pick a graph, restyle everything, and export for a paper or a slide. Results and graphs update when the data change.' },
            ].map((st) => (
              <div key={st.n} className="hero-step">
                <span className="hero-step-n">{st.n}</span>
                <div><b><Icon name={st.icon} size={14} /> {st.title}</b><span>{st.text}</span></div>
              </div>
            ))}
          </div>
        </section>
        <input ref={file} type="file" hidden multiple accept={[...(catalog?.import_extensions ?? []), '.aui', '.json'].join(',')}
          onChange={(e) => { if (e.target.files) importFiles(e.target.files); e.target.value = '' }} />

        {recent.length > 0 && (
          <>
            <h2>Continue where you left off <span>Projects are kept in this browser; save a project file (File menu) to move or back one up.</span></h2>
            <div className="recents">
              {recent.slice(0, 8).map((r) => (
                <div key={r.id} className="recent" role="button" tabIndex={0}
                  onClick={async () => { if (!(await openRecent(r.id))) { toast('That project is no longer stored in this browser.', 'error'); setRecent(await listRecent()) } }}
                  onKeyDown={(e) => { if (e.key === 'Enter') openRecent(r.id) }}>
                  <Icon name="folder" size={18} />
                  <span className="recent-text"><b>{r.name}</b><span>{r.tables} table{r.tables === 1 ? '' : 's'} · {r.analyses} analys{r.analyses === 1 ? 'is' : 'es'} · {r.graphs} graph{r.graphs === 1 ? '' : 's'} · {ago(r.savedAt)}</span></span>
                  <button className="icon-btn small" title="Remove from this list (deletes the browser copy)" onClick={async (e) => { e.stopPropagation(); await forgetRecent(r.id); setRecent(await listRecent()) }}><Icon name="x" size={13} /></button>
                </div>
              ))}
            </div>
          </>
        )}

        <h2>What would you like to do? <span>Click one to see it working on example data — then swap in your own.</span></h2>
        <div className="tasks">
          {TASKS.map((t) => (
            <button key={t.id} className="task" disabled={!!loading} onClick={() => runTask(t)}>
              <span className="task-thumb">{loading === t.id ? <Spinner size={20} /> : <img src={`/thumbs/${t.graph}.png`} alt="" loading="lazy" />}</span>
              <span className="task-text"><b>{t.title}</b><span>{t.text}</span></span>
            </button>
          ))}
        </div>

        <button className="choose-banner" onClick={() => setUi({ newTable: { tab: 'guide' } })}>
          <Icon name="table" size={20} />
          <span><b>Not sure how to lay out your data?</b><span>A few questions lead to the right table type, with a worked example.</span></span>
          <Icon name="chevron" size={16} />
        </button>

        <button className="choose-banner" onClick={() => setUi({ help: { tab: 'choose' } })}>
          <Icon name="wand" size={20} />
          <span><b>Not sure which statistical test to use?</b><span>Answer a few plain-language questions and get a recommendation, with a guide that explains the test, its assumptions and how to read the results.</span></span>
          <Icon name="chevron" size={16} />
        </button>

        <h2>Make a figure <span>Combine graphs with images, text and icons, or draw a schematic from scratch.</span></h2>
        <div className="features figure-cards">
          <button className="feature" onClick={() => openNewSchematic()}>
            <Icon name="sparkle" size={18} /><b>Draw a schematic</b><span>A blank canvas with {'>'}800 recolourable biology icons — cells, antibodies and bispecific formats, signalling, lab equipment, organisms — plus arrows and text in any font.</span>
          </button>
          <button className="feature" onClick={() => { const id = useStore.getState().addLayout([]); select({ kind: 'layout', id }) }}>
            <Icon name="layers" size={18} /><b>Build a multi-panel figure</b><span>Arrange graphs, micrographs and blots on a journal-sized page with panel letters, scale bars, lane labels and annotations.</span>
          </button>
          <button className="feature" onClick={() => setUi({ help: { tab: 'start' } })}>
            <Icon name="download" size={18} /><b>Export for the journal — or keep editing</b><span>TIFF, PDF, SVG and EPS at print resolution, or PowerPoint with every panel, label and icon as a separate object. Check figure warns about tiny text and low-resolution images.</span>
          </button>
        </div>

        <h2>Also built in</h2>
        <div className="features">
          <button className="feature" onClick={() => setUi({ help: { tab: 'start' } })}>
            <Icon name="info" size={18} /><b>Help that teaches</b><span>A guide for every analysis, an ⓘ on every option, and a glossary behind every table header. Press F1.</span>
          </button>
          <button className="feature" onClick={() => setUi({ help: { tab: 'graphs' } })}>
            <Icon name="graph" size={18} /><b>Three graph engines</b><span>Draw any graph with matplotlib, ggplot2 or as an interactive chart — same data, same settings, one click to switch.</span>
          </button>
          <button className="feature" onClick={() => (hasProject ? select({ kind: 'board' }) : setUi({ help: { tab: 'graphs' } }))}>
            <Icon name="layers" size={18} /><b>Consistent figures</b><span>Style sets (Nature, Science, slides …) restyle every graph at once; combine graphs into multi-panel figures.</span>
          </button>
          <button className="feature" onClick={() => setUi(ai ? { assistant: true } : { aiSettings: true })}>
            <Icon name="sparkle" size={18} /><b>{ai ? 'AI assistant' : 'AI with your own key'}</b><span>{ai ? 'Describe what you want, or drop in a messy spreadsheet and let AI find the tables. Everything stays editable.' : 'Connect any OpenAI-compatible model to structure messy files and run analyses by request. Optional.'}</span>
          </button>
        </div>

        <h2>Example datasets <button className="link" onClick={() => setShowAll(!showAll)}>{showAll ? 'hide' : `show all ${samples.length}`}</button></h2>
        {showAll && (
          <div className="samples">
            {samples.map((s) => (
              <button key={s.id} className="sample" onClick={() => open(s.id)} disabled={!!loading}>
                <span className="sample-icon">{loading === s.id ? <Spinner /> : <Icon name={HINT_ICON[s.hint] ?? 'table'} size={18} />}</span>
                <span><b>{s.name}</b><span>{s.description}</span></span>
              </button>
            ))}
          </div>
        )}
      </div>
      {paste && <PasteDialog onClose={() => setPaste(false)} />}
    </div>
  )
}
