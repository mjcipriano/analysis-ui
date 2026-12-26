import type { AnalysisItem } from './types'

type Suggestion = { type: string; options: Record<string, any>; why: string }

const pick = (o: Record<string, any>, keys: string[]) => Object.fromEntries(keys.filter((k) => o[k] != null && o[k] !== '').map((k) => [k, o[k]]))
/** XY graphs take one or more Y series */
const xy = (o: Record<string, any>) => ({ ...pick(o, ['x', 'group']), ...(o.y && o.y.length ? { y: Array.isArray(o.y) ? o.y : [o.y] } : {}) })
const groupsOf = (o: Record<string, any>) => pick(o, ['layout', 'columns', 'dep', 'group'])

/** Significance-bracket settings that reproduce an analysis's follow-up comparisons on a graph. */
function comparisons(o: Record<string, any>, test: string) {
  if (o.compare === 'none') return {}
  const control = o.compare === 'control'
  return { stat_test: control && test === 'tukey' ? 'dunnett' : test, stat_comparisons: control ? 'control' : 'all', ...(control && o.control ? { stat_control: o.control } : {}) }
}

/** The graph that shows what an analysis tested, set up with the same columns and the same test. */
export function graphForAnalysis(a: AnalysisItem): Suggestion | null {
  const o = a.options
  switch (a.analysisId) {
    case 'ttest_unpaired':
      return { type: 'column_bar', options: { ...groupsOf(o), stat_test: o.test === 'student' ? 't' : 'welch' }, why: 'bars with the same t test' }
    case 'mann_whitney':
      return { type: 'box', options: { ...groupsOf(o), stat_test: 'mannwhitney' }, why: 'box plot with the Mann–Whitney test' }
    case 'ks_two_sample':
      return { type: 'box', options: groupsOf(o), why: 'box plot of the two groups' }
    case 'ttest_paired':
      return { type: 'before_after', options: { ...groupsOf(o), ...pick(o, ['subject']), stat_test: 'paired_t' }, why: 'paired lines with the paired t test' }
    case 'wilcoxon_paired':
      return { type: 'before_after', options: { ...groupsOf(o), ...pick(o, ['subject']), stat_test: 'wilcoxon' }, why: 'paired lines with the Wilcoxon test' }
    case 'anova_oneway': {
      // follow-ups that use the ANOVA's pooled SD: t tests on the graph with the same correction
      const pooled: Record<string, string> = { bonferroni: 'bonferroni', sidak: 'sidak', holm_sidak: 'holm_sidak', lsd: 'none' }
      let extra: Record<string, any> = {}
      if (o.variant && o.variant !== 'ordinary') extra = comparisons(o, 'games_howell')
      else if (o.posthoc in pooled) extra = { ...comparisons(o, 'anova_t'), ...(o.compare === 'none' ? {} : { stat_adjust: pooled[o.posthoc] }) }
      else if (o.posthoc === 'games_howell') extra = comparisons(o, 'games_howell')
      else if (o.posthoc === 'dunnett') extra = comparisons({ ...o, compare: o.compare === 'none' ? 'none' : 'control' }, 'tukey')
      else if (o.posthoc === 'tukey' || !o.posthoc) extra = comparisons(o, 'tukey')
      const has = 'stat_test' in extra
      return { type: 'column_bar', options: { ...groupsOf(o), ...extra }, why: has ? 'bars with the same multiple-comparison test' : 'bars (add brackets under Significance)' }
    }
    case 'kruskal_wallis':
      return { type: 'box', options: { ...groupsOf(o), ...comparisons(o, 'dunn') }, why: 'box plot with Dunn’s test' }
    case 'anova_rm_oneway': case 'friedman':
      return { type: 'before_after', options: { ...groupsOf(o), ...pick(o, ['subject']) }, why: 'one line per subject' }
    case 'descriptives': case 'normality': case 'outliers': case 'one_sample':
      return { type: 'column_scatter', options: groupsOf(o), why: 'every value, by group' }
    case 'estimation_stats':
      return { type: 'estimation_plot', options: { ...groupsOf(o), ...pick(o, ['subject', 'control']) }, why: 'estimation plot of the same data' }
    case 'enrichment':
      return o.set_a && o.set_b ? { type: 'venn', options: { sets: [o.set_a, o.set_b] }, why: 'Venn diagram of the two lists' } : null
    case 'frequency':
      return { type: 'histogram', options: groupsOf(o), why: 'histogram' }
    case 'anova_factorial': {
      const f = (o.factors ?? []) as string[]
      if (!o.dep || !f.length) return null
      return f.length === 1 ? { type: 'column_bar', options: { layout: 'long', dep: o.dep, group: f[0] }, why: 'bars by group' }
        : { type: 'grouped_bar', options: { layout: 'long', dep: o.dep, x: f[0], group: f[1] }, why: 'bars grouped by both factors' }
    }
    case 'linear_regression': case 'deming':
      return { type: 'xy_regression', options: { ...xy(o), fit: 'linear' }, why: 'scatter with the fitted line' }
    case 'nonlinear_regression': case 'interpolate_standard_curve':
      return { type: 'xy', options: { ...xy(o), fit: o.model ?? '4pl', ...(String(o.model ?? '4pl').match(/^(4pl|3pl|5pl)$/) ? { x_scale: 'log10' } : {}) }, why: 'points with the same fitted model' }
    case 'auc':
      return { type: 'xy_line', options: xy(o), why: 'the curves whose area was measured' }
    case 'correlation': {
      const v = (o.variables ?? []) as string[]
      if (v.length < 2) return null
      return v.length === 2 ? { type: 'xy_regression', options: { x: v[0], y: [v[1]], fit: 'linear' }, why: 'scatter of the two variables' }
        : { type: 'corr_matrix', options: { columns: v, method: o.method ?? 'pearson' }, why: 'correlation matrix' }
    }
    case 'kaplan_meier':
      return { type: 'survival', options: pick(o, ['time', 'event', 'event_value', 'group']), why: 'Kaplan–Meier curves' }
    case 'roc':
      return { type: 'roc', options: pick(o, ['outcome', 'positive', 'predictors']), why: 'ROC curves' }
    case 'bland_altman':
      return { type: 'bland_altman', options: pick(o, ['method_a', 'method_b']), why: 'Bland–Altman plot' }
    case 'contingency':
      return o.rows && o.cols ? { type: 'count_bar', options: { x: o.rows, group: o.cols }, why: 'counts by category' } : null
    default:
      return null
  }
}
