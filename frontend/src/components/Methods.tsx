import { useEffect, useMemo, useState } from 'react'
import { api } from '../api'
import { defaultsOf, isVisible } from '../data'
import { notesSpec } from '../figure'
import { useStore } from '../store'
import type { AnalysisItem, GraphItem, OptionDef } from '../types'
import { Icon, Modal } from './ui'

const SKIP = new Set(['layout', 'show_plot', 'show_descriptives', 'descriptives', 'resid_plots'])

const clean = (label: string) => label.replace(/\s*\((recommended|default)[^)]*\)/i, '').replace(/^(Yes|No)\s*[–-]\s*/, '').trim()
const lower = (t: string) => (/^[A-Z][a-z]/.test(t) && !/^(Tukey|Dunnett|Dunn|Welch|Student|Bonferroni|Holm|Šidák|Sidak|Games|Fisher|Brown|Greenhouse|Huynh|Pearson|Spearman|Kendall|Mann|Wilcoxon|Kaplan|Cox|Benjamini|Geisser|Satterthwaite|Kenward|Grubbs|Hodges|Wald|Wilson|Clopper|Michaelis|Hill|Gompertz|Type)/.test(t) ? t[0].toLowerCase() + t.slice(1) : t)

/** Phrases for the settings that define what was computed. */
function settings(schema: OptionDef[], options: Record<string, any>): string[] {
  const defaults = defaultsOf(schema)
  const out: string[] = []
  const noComparisons = options.compare === 'none' || options.posthoc === 'none'
  for (const o of schema) {
    if (!isVisible(o, options) || SKIP.has(o.name) || ['Output', 'Titles & labels', 'Colors & theme', 'Axes', 'Legend', 'Fonts', 'Size', 'Annotations'].includes(o.section ?? '')) continue
    const v = options[o.name]
    if (o.type === 'choice') {
      const label = o.choices?.find((c) => c.value === v)?.label
      if (!label || v === 'none') continue
      const text = lower(clean(label))
      // the choices that name the method are stated as they are; other choices only when changed, with their label
      if (/^(test|variant|method|model|sphericity|estimation|family|ss_type|ci_method|weighting)$/.test(o.name)) out.push(text)
      else if (o.name === 'posthoc' || o.name === 'posthoc_method') { if (!noComparisons) out.push(`multiple comparisons: ${text}`) }
      else if (o.name === 'compare') { if (v === 'control') out.push(`each group compared with ${options.control ? `“${options.control}”` : 'the control'}`) }
      else if (o.name === 'tails') { if (v !== defaults[o.name]) out.push(text) }
      else if (v !== defaults[o.name]) out.push(`${lower(o.label.replace(/\?$/, ''))}: ${text}`)
    } else if ((o.type === 'number' || o.type === 'integer') && v != null && v !== defaults[o.name] && o.name !== 'alpha') out.push(`${lower(o.label)}: ${v}`)
    else if (o.type === 'bool' && v !== defaults[o.name] && o.section !== 'Assumption checks') out.push(`${lower(o.label.replace(/\?$/, ''))}: ${v ? 'yes' : 'no'}`)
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
      parts.push(`${sheet ? `“${sheet.name}”` : 'Data'} were analyzed with ${lower(def.name)}${set.length ? ` (${set.join('; ')})` : ''}.`)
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
    if (analyses.length || graphs.length) parts.push(`Analyses were performed with Analysis UI ${c.version}${sw ? `, which uses ${sw}` : ''}${engines.length ? `; graphs were drawn with ${engines.join(' and ')}` : ''}.`)
    return parts.join(' ')
  }, [s.items, s.sheets, s.catalog])
  // how the pictures of the figures are displayed (journals ask for this)
  const [images, setImages] = useState('')
  useEffect(() => {
    const figures = s.layouts.flatMap((l) => { const layout = notesSpec(l); return layout ? [{ name: l.name, layout }] : [] })
    if (!figures.length) { setImages(''); return }
    let alive = true
    api.figureNotes(figures).then((r) => { if (alive && r.status === 'ok') setImages(r.paragraph) }).catch(() => { if (alive) setImages('[The image display settings could not be read: check them in each figure.]') })
    return () => { alive = false }
  }, [s.layouts])
  const full = [text, images].filter(Boolean).join('\n\n')
  const copy = async () => { try { await navigator.clipboard.writeText(full); s.toast('Methods text copied.') } catch { s.toast('Copying is not allowed by the browser here.', 'error') } }
  return (
    <Modal title="Methods paragraph (draft)" onClose={onClose} width={680}
      footer={<><button className="btn" onClick={onClose}>Close</button><button className="btn primary" onClick={copy}><Icon name="copy" /> Copy</button></>}>
      <p className="muted">Assembled from the analyses and graphs in this project. It lists what was run and with which settings; add your design (what n is, how groups were assigned, why values were excluded) and check every sentence before using it.</p>
      <textarea className="methods-text" readOnly rows={11} value={full} onFocus={(e) => e.currentTarget.select()} />
      {!full && <p className="muted small">Run an analysis first.</p>}
    </Modal>
  )
}
