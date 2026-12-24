import { useMemo } from 'react'
import { defaultsOf, isVisible } from '../data'
import { useStore } from '../store'
import type { AnalysisItem, GraphItem, OptionDef } from '../types'
import { Icon, Modal } from './ui'

const SKIP = new Set(['layout', 'show_plot', 'show_descriptives', 'descriptives', 'resid_plots'])

/** "Label: choice" phrases for the settings that define what was computed. */
function settings(schema: OptionDef[], options: Record<string, any>): string[] {
  const defaults = defaultsOf(schema)
  const out: string[] = []
  for (const o of schema) {
    if (!isVisible(o, options) || SKIP.has(o.name) || ['Output', 'Titles & labels', 'Colors & theme', 'Axes', 'Legend', 'Fonts', 'Size', 'Annotations'].includes(o.section ?? '')) continue
    const v = options[o.name]
    if (o.type === 'choice') {
      const label = o.choices?.find((c) => c.value === v)?.label
      // the main method choices are always stated; other choices only when changed
      const key = /^(test|variant|method|model|posthoc|posthoc_method|compare|tails|ss_type|sphericity|estimation|family|ties|weighting|ci_method)$/.test(o.name)
      if (label && v !== 'none' && (key || v !== defaults[o.name])) out.push(`${o.label.toLowerCase()}: ${label}`)
    } else if ((o.type === 'number' || o.type === 'integer') && v != null && v !== defaults[o.name] && o.name !== 'alpha') out.push(`${o.label.toLowerCase()}: ${v}`)
    else if (o.type === 'bool' && v !== defaults[o.name] && o.section !== 'Assumption checks') out.push(`${o.label.toLowerCase()}: ${v ? 'yes' : 'no'}`)
  }
  return out
}

const CENTER: Record<string, string> = { mean: 'mean', median: 'median', geomean: 'geometric mean' }
const ERROR: Record<string, string> = { sd: 'SD', sem: 'SEM', ci95: '95% confidence interval', iqr: 'interquartile range', range: 'range' }

/** A draft "Statistical analysis" paragraph assembled from what the project actually did. */
export function MethodsDialog({ onClose }: { onClose: () => void }) {
  const s = useStore()
  const text = useMemo(() => {
    const c = s.catalog!
    const parts: string[] = []
    const analyses = s.items.filter((i): i is AnalysisItem => i.kind === 'analysis')
    for (const a of analyses) {
      const def = c.analyses.find((d) => d.id === a.analysisId)
      if (!def) continue
      const sheet = s.sheets.find((x) => x.id === a.sheetId)
      const set = settings(def.options, a.options)
      parts.push(`${sheet ? `“${sheet.name}”` : 'Data'} ${analyses.length > 1 ? 'were' : 'were'} analyzed with ${def.name.replace(/^([A-Z])(?=[a-z])/, (m) => m.toLowerCase())}${set.length ? ` (${set.join('; ')})` : ''}.`)
    }
    const alphas = [...new Set(analyses.map((a) => a.options.alpha).filter((x) => typeof x === 'number'))]
    if (alphas.length === 1) parts.push(`P values below ${alphas[0]} were considered statistically significant.`)
    const excluded = s.sheets.reduce((n, sh) => n + sh.columns.reduce((m, col) => m + (col.excluded?.length ?? 0), 0), 0)
    if (excluded) parts.push(`${excluded} value${excluded === 1 ? ' was' : 's were'} excluded from the analyses [state the reason and whether the criterion was set in advance].`)
    const graphs = s.items.filter((i): i is GraphItem => i.kind === 'graph')
    const summaries = [...new Set(graphs.filter((g) => g.options.center && g.options.error && g.options.error !== 'none' && g.options.show_summary !== false)
      .map((g) => `${CENTER[g.options.center] ?? g.options.center} ± ${ERROR[g.options.error] ?? g.options.error}`))]
    if (summaries.length) parts.push(`Graphs show ${summaries.join(' or ')}${graphs.some((g) => g.options.show_points !== false) ? ' with individual values' : ''}.`)
    const engines = [...new Set(graphs.map((g) => (g.engine === 'ggplot2' ? 'ggplot2' : g.engine === 'plotly' ? 'Plotly' : 'matplotlib')))]
    const usedR = analyses.some((a) => c.analyses.find((d) => d.id === a.analysisId)?.engine === 'r') || engines.includes('ggplot2')
    const usedPy = analyses.some((a) => c.analyses.find((d) => d.id === a.analysisId)?.engine === 'python') || engines.some((e) => e !== 'ggplot2')
    const sw = [usedR && `R ${c.engines.r_version ?? ''}`.trim(), usedPy && 'Python (SciPy, statsmodels)'].filter(Boolean).join(' and ')
    parts.push(`Analyses were performed with Analysis UI ${c.version}${sw ? `, which uses ${sw}` : ''}${engines.length ? `; graphs were drawn with ${engines.join(' and ')}` : ''}.`)
    return parts.join(' ')
  }, [s.items, s.sheets, s.catalog])
  const copy = async () => { try { await navigator.clipboard.writeText(text); s.toast('Methods text copied.') } catch { s.toast('Copying is not allowed by the browser here.', 'error') } }
  return (
    <Modal title="Methods paragraph (draft)" onClose={onClose} width={680}
      footer={<><button className="btn" onClick={onClose}>Close</button><button className="btn primary" onClick={copy}><Icon name="copy" /> Copy</button></>}>
      <p className="muted">Assembled from the analyses and graphs in this project. It lists what was run and with which settings; add your design (what n is, how groups were assigned, why values were excluded) and check every sentence before using it.</p>
      <textarea className="methods-text" readOnly rows={11} value={text} onFocus={(e) => e.currentTarget.select()} />
      {!s.items.length && <p className="muted small">Run an analysis first.</p>}
    </Modal>
  )
}
