import type { AnalysisItem, Sheet } from './types'
import { analysisView, errorName, isSummary, titleColumn } from './tables'

type Suggestion = { type: string; options: Record<string, any>; why: string }

const pick = (o: Record<string, any>, keys: string[]) => Object.fromEntries(keys.filter((k) => o[k] != null && o[k] !== '').map((k) => [k, o[k]]))
/** XY graphs take one or more Y series */
const xy = (o: Record<string, any>) => ({ ...pick(o, ['x', 'group']), ...(o.y && o.y.length ? { y: Array.isArray(o.y) ? o.y : [o.y] } : {}) })
/** The summary columns of an analysis, as graph types name them. */
const summaryOf = (o: Record<string, any>) => ({ ...pick(o, ['layout', 'mean', 'error_type', 'n']), ...(o.error ? { error_col: o.error } : {}) })
const groupsOf = (o: Record<string, any>) => (o.layout === 'summary' ? { ...summaryOf(o), ...pick(o, ['group']) } : pick(o, ['layout', 'columns', 'dep', 'group']))
/** XY graph of an analysis of a table of means: the graph draws the means with their error bars. */
const summaryXY = (a: AnalysisItem, sheet: Sheet, extra: Record<string, any>) => {
  const view = analysisView(sheet)
  const err = errorName(sheet)
  return { layout: 'summary', x: a.options.x, group: 'Series', mean: 'Mean', error_col: err, error_type: err.toLowerCase(), n: view.columns.some((c) => c.name === 'N') ? 'N' : undefined, ...extra }
}

/** XY-graph options that draw the same curve as a curve-fit analysis (same model, equation and settings). */
function curveOf(o: Record<string, any>) {
  const model = String(o.model ?? '4pl')
  const own = model === 'custom'
  const same: Record<string, any> = own || o.start || o.bounds
    ? { fit_equation: own ? o.equation : undefined, fit_constraints: o.constraints, fit_start: o.start, fit_bounds: o.bounds, fit_weighting: o.weighting === 'none' ? undefined : o.weighting }
    : {}
  return { fit: model, ...Object.fromEntries(Object.entries(same).filter(([, v]) => v)), ...(model.match(/^(4pl|3pl|5pl|competitive_ki|ki_enzyme)$/) ? { x_scale: 'log10' } : {}) }
}

/** The curves of a global fit: the same model, sharing and known values. */
function globalCurveOf(o: Record<string, any>) {
  const shared = o.sharing === 'choose' ? o.shared : o.sharing ?? 'auto'
  const extra = { fit_shared: shared, fit_constraints: o.constraints, fit_values: o.values, fit_weighting: o.weighting === 'none' ? undefined : o.weighting }
  return { ...curveOf(o), fit_global: true, ...Object.fromEntries(Object.entries(extra).filter(([, v]) => v)) }
}

/** Significance-bracket settings that reproduce an analysis's follow-up comparisons on a graph. */
function comparisons(o: Record<string, any>, test: string) {
  if (o.compare === 'none') return {}
  const control = o.compare === 'control'
  return { stat_test: control && test === 'tukey' ? 'dunnett' : test, stat_comparisons: control ? 'control' : 'all', ...(control && o.control ? { stat_control: o.control } : {}) }
}

/** The graph that shows what an analysis tested, set up with the same columns and the same test. */
export function graphForAnalysis(a: AnalysisItem, sheet?: Sheet): Suggestion | null {
  const o = a.options
  // tables with a layout of their own
  if (sheet?.kind === 'parts' && (a.analysisId === 'binomial' || a.analysisId === 'proportions_ci')) {
    const value = sheet.columns.find((c) => c.role !== 'title' && c.type === 'continuous')?.name
    return value ? { type: 'pie', options: { pie_data: 'values', label: titleColumn(sheet)?.name, value }, why: 'the parts of the whole' } : null
  }
  // comparisons at every X value: the curves themselves
  if (sheet?.kind === 'xy' && a.analysisId === 'multiple_ttests' && o.by) {
    return { type: 'xy_line', options: isSummary(sheet) ? summaryXY(a, sheet, { x: o.by }) : { x: o.by, y: [o.dep], group: o.group, xy_mode: 'summary' }, why: 'both data sets along X' }
  }
  // summaries split by a second variable
  if (sheet && isSummary(sheet) && a.analysisId === 'descriptives' && o.x) {
    return sheet.kind === 'grouped' ? { type: 'grouped_bar', options: { ...summaryOf(o), x: o.x, group: o.group }, why: 'bars grouped by both factors' }
      : { type: 'xy_line', options: summaryXY(a, sheet, {}), why: 'means with error bars' }
  }
  if (sheet?.kind === 'xy' && isSummary(sheet)) {
    if (a.analysisId === 'linear_regression') return { type: 'xy_regression', options: summaryXY(a, sheet, { fit: 'linear' }), why: 'means with error bars and the fitted line' }
    if (a.analysisId === 'nonlinear_regression') return { type: 'xy', options: summaryXY(a, sheet, curveOf(o)), why: 'means with error bars and the same fitted model' }
    if (a.analysisId === 'global_curve_fit') return { type: 'xy', options: summaryXY(a, sheet, globalCurveOf(o)), why: 'means with error bars and the globally fitted curves' }
    if (a.analysisId === 'auc') return { type: 'xy_line', options: summaryXY(a, sheet, {}), why: 'the curves whose area was measured' }
  }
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
      const data = o.layout === 'summary' ? summaryOf(o) : o.dep ? { layout: 'long', dep: o.dep } : null
      if (!data || !f.length) return null
      return f.length === 1 ? { type: 'column_bar', options: { ...data, group: f[0] }, why: 'bars by group' }
        : { type: 'grouped_bar', options: { ...data, x: f[0], group: f[1] }, why: 'bars grouped by both factors' }
    }
    case 'linear_regression': case 'deming':
      return { type: 'xy_regression', options: { ...xy(o), fit: 'linear' }, why: 'scatter with the fitted line' }
    case 'nonlinear_regression': case 'interpolate_standard_curve':
      return { type: 'xy', options: { ...xy(o), ...curveOf(o) }, why: 'points with the same fitted model' }
    case 'global_curve_fit':
      return { type: 'xy', options: { ...xy(o), ...globalCurveOf(o) }, why: 'points with the globally fitted curves' }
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
      if (o.data_form === 'counts') {
        return o.count_cols?.length ? { type: 'grouped_bar', options: { layout: 'wide', label: o.labels, columns: o.count_cols, show_points: false, y_label: 'Number of subjects' }, why: 'the counts by group and outcome' } : null
      }
      return o.rows && o.cols ? { type: 'count_bar', options: { x: o.rows, group: o.cols }, why: 'counts by category' } : null
    case 'multiple_ttests':
      if (!o.by || !o.group) return null
      return { type: 'grouped_bar', options: o.layout === 'summary' ? { ...summaryOf(o), x: o.by, group: o.group } : { layout: 'long', dep: o.dep, x: o.by, group: o.group }, why: 'bars of both groups at each level' }
    case 'nested_anova':
      return o.dep && o.group && o.nested ? { type: 'superplot', options: { dep: o.dep, group: o.group, replicate: o.nested }, why: 'every value with the subgroup means' } : null
    default:
      return null
  }
}
