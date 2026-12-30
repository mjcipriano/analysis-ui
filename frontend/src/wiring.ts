/**
 * How the kind of a data table meets analyses and graphs: which suit it, which
 * cannot work from it, and which columns go where. The columns are always those
 * of the analysis view (tables.ts).
 */
import { autofill, defaultsOf, levelsOf, referencedColumns } from './data'
import { analysisView, countProblem, dataSets, errorName, isSummary, isWideView, replicateCount, TABLE_KINDS, titleColumn, xColumn } from './tables'
import type { AnalysisItem, Catalog, GraphItem, OptionDef, Sheet, TableKind } from './types'
import { drugRoles } from './drugRoles'

export interface Def { id: string; name: string; category?: string; options: OptionDef[] }
type Item = AnalysisItem | GraphItem

const usesData = (def: Def) => def.options.some((o) => o.type === 'variable' || o.type === 'variables')

/**
 * What can be computed from a table of means, by kind of table. The server reads
 * summaries for the analyses and graph types with a "summary" layout; on XY
 * tables, regression and area under the curve also work with the means as Y.
 * A comparison along one factor is left out of grouped and XY tables, which
 * hold a mean for every combination of two.
 */
const FROM_MEANS: Partial<Record<TableKind, string[]>> = {
  column: ['ttest_unpaired', 'anova_oneway', 'descriptives', 'column_bar', 'column_scatter'],
  grouped: ['anova_factorial', 'multiple_ttests', 'descriptives', 'grouped_bar', 'grouped_points', 'interaction_line'],
  xy: ['linear_regression', 'nonlinear_regression', 'auc', 'multiple_ttests', 'descriptives', 'xy', 'xy_line', 'xy_regression', 'dose_response', 'bubble'],
}

/** Distinct values of one column of the analysis view. */
const levelCount = (sheet: Sheet, id: string) => new Set((analysisView(sheet).columns.find((c) => c.id === id)?.values ?? []).filter((v) => v !== null && v !== '')).size

/** Why this analysis or graph cannot work from this table (null = it can). */
export function unsupported(def: Def, sheet: Sheet | undefined): string | null {
  if (!sheet?.kind || !usesData(def)) return null
  if (isSummary(sheet)) {
    const err = errorName(sheet)
    if (!FROM_MEANS[sheet.kind]?.includes(def.id)) {
      return `${def.name} cannot be computed from this table, which holds only the mean, ${err} and N${sheet.kind === 'column' ? ' of each group' : ' for every combination'}. To use it, enter the replicate values in a table of individual values.`
    }
    if (def.id === 'ttest_unpaired' && levelCount(sheet, 'v:group') > 2) return `${def.name} compares exactly two groups. With more, use one-way ANOVA.`
  }
  // tests that need a second group, row or data set (nothing is refused while the table is still empty)
  if (sheet.kind === 'grouped' || sheet.kind === 'xy') {
    const groups = dataSets(sheet).filter((d) => d.cols.some((c) => sheet.columns[c].values.some((v) => v !== null && v !== ''))).length
    if (def.id === 'multiple_ttests' && groups && groups !== 2) {
      return `${def.name} compares exactly two ${sheet.kind === 'xy' ? 'data sets' : 'column groups'}; this table has ${groups}.${groups > 2 ? ' Use two-way ANOVA.' : ''}`
    }
    if (def.id === 'anova_factorial' && sheet.kind === 'grouped' && (groups === 1 || levelCount(sheet, 'v:row') === 1)) {
      return `${def.name} needs at least two rows and two column groups.`
    }
  }
  if (sheet.kind === 'parts' && ['binomial', 'proportions_ci', 'count_bar'].includes(def.id)) {
    const problem = countProblem(sheet)
    if (problem) return `${def.name} cannot use this table: ${problem}.`
  }
  return null
}

const PAIRED = { analyses: ['ttest_paired', 'wilcoxon_paired', 'anova_rm_oneway', 'friedman', 'descriptives', 'normality', 'estimation_stats'], graphs: ['before_after', 'estimation_plot', 'column_bar', 'column_scatter', 'box', 'violin'] }

/** The analyses or graph types that suit a table, best first (none for general tables). */
export function recommendedFor<T extends Def>(sheet: Sheet, what: 'analyses' | 'graphs', defs: T[]): T[] {
  if (!sheet.kind) return []
  const list = sheet.paired ? PAIRED[what] : TABLE_KINDS[sheet.kind].recommend[what]
  const out = list.map((id) => defs.find((d) => d.id === id)).filter((d): d is T => !!d && !unsupported(d, sheet))
  // simple logistic regression only when the Y values are yes / no
  if (sheet.kind === 'xy' && !isTwoValued(sheet)) return out.filter((d) => d.id !== 'logistic_regression')
  // with three or more groups the ANOVA comes before the t test
  if (sheet.kind === 'column' && !sheet.paired && dataSets(sheet).filter((d) => d.cols.some((c) => sheet.columns[c].values.some((v) => v !== null && v !== ''))).length > 2) {
    const first = ['anova_oneway', 'kruskal_wallis']
    return [...out.filter((d) => first.includes(d.id)), ...out.filter((d) => !first.includes(d.id))]
  }
  return out
}

function isTwoValued(sheet: Sheet): boolean {
  const seen = new Set<unknown>()
  for (const d of dataSets(sheet)) for (const c of d.cols) for (const v of sheet.columns[c].values) if (v !== null && v !== '') seen.add(v)
  return seen.size === 2
}

/** Restrict a table to the columns picked in the grid (only meaningful when the view is the table itself). */
export function subset(sheet: Sheet, only?: string[]): Sheet {
  if (!only?.length || !isWideView(sheet)) return sheet
  return { ...sheet, columns: sheet.columns.filter((c) => only.includes(c.name) || (sheet.kind && c.role === 'title')) }
}

/** Starting options for a new analysis or graph on a table. */
export function autofillFor(def: Def, table: Sheet, only?: string[]): Record<string, any> {
  const sheet = subset(table, only)
  const twoGroups = def.category === 'Compare two groups'
  const view = analysisView(sheet, def.id)
  const values = drugRoles(def.id, view, autofill(def.options, view, { twoGroups }))
  if (!sheet.kind) return values

  const byName = new Map(def.options.map((o) => [o.name, o]))
  const set = (name: string, value: any) => {
    const o = byName.get(name)
    if (!o || (o.type === 'choice' && !o.choices?.some((c) => c.value === value))) return
    values[name] = value
  }
  const has = (name: string) => view.columns.some((c) => c.name === name)
  const colById = (id: string) => view.columns.find((c) => c.id === id)?.name
  if (sheet.kind === 'variables') {
    // regression: the outcome is usually the last column, everything else a candidate predictor
    if (def.id === 'multiple_regression' || def.id === 'logistic_regression') {
      const filled = view.columns.filter((c) => c.values.some((v) => v !== null && v !== ''))
      const isId = (c: typeof filled[number]) => c.type !== 'continuous' && levelsOf(c).length === c.values.filter((v) => v !== null && v !== '').length
      const binary = (c: typeof filled[number]) => new Set(c.values.filter((v) => v !== null && v !== '')).size === 2
      const last = (test: (c: typeof filled[number]) => boolean) => [...filled].reverse().find(test)
      const outcome = def.id === 'logistic_regression' ? last(binary) : last((c) => c.type === 'continuous')
      if (outcome) {
        const rest = filled.filter((c) => c !== outcome && !isId(c))
        set('dep', outcome.name)
        set('covariates', rest.filter((c) => c.type === 'continuous').slice(0, 5).map((c) => c.name))
        set('factors', rest.filter((c) => c.type !== 'continuous').slice(0, 3).map((c) => c.name))
      }
    }
    return values
  }
  const sets = dataSets(sheet).map((d) => d.name)

  if (isSummary(sheet)) {
    const err = errorName(sheet)
    set('layout', 'summary')
    set('mean', 'Mean')
    set('error', err)          // analyses; graph types keep the column in error_col (error = kind of bar)
    set('error_col', err)
    set('error_type', err.toLowerCase())
    set('n', 'N')
    set('columns', [])
    set('variables', [])
  }

  if (sheet.kind === 'column') {
    if (isSummary(sheet)) { set('group', 'Group'); set('dep', null); set('x', null) }
    else if (def.id === 'roc') {
      const levels = view.columns[0] ? levelsOf(view.columns[0]) : []
      set('outcome', 'Group'); set('predictors', ['Value']); set('positive', levels[1] ?? '')
    } else if (byName.has('layout')) set('layout', 'wide')
  } else if (sheet.kind === 'grouped') {
    const row = colById('v:row')!, col = colById('v:col')!
    const value = colById('v:value') ?? colById('v:mean')!
    if (!isSummary(sheet)) { set('layout', 'long'); set('layout', 'stacked') }
    set('dep', isSummary(sheet) ? null : value)
    set('x', row)
    set('group', col)
    set('factors', [row, col])
    set('covariates', [])
    set('random', [])          // nothing in the table identifies subjects
    set('by', row)
    set('facet', null)
    // older form of the multiple t tests: one test per variable
    if (def.id === 'multiple_ttests' && byName.has('variables') && !byName.has('by')) set('variables', [value])
  } else if (sheet.kind === 'xy') {
    const x = colById('v:x')!
    const y = isSummary(sheet) ? 'Mean' : colById('v:y')!
    const many = has('Series') && sets.length > 1
    set('x', x)
    set('y', byName.get('y')?.type === 'variables' ? [y] : y)
    // a table of means always has the Series column; graphs of summaries are told about it even for one data set
    set('group', many || (isSummary(sheet) && byName.has('mean')) ? 'Series' : null)
    // one t test per X value, comparing two data sets
    if (def.id === 'multiple_ttests') {
      if (!isSummary(sheet)) { set('layout', 'stacked'); set('dep', y) }
      set('by', x); set('group', 'Series'); set('variables', [])
    }
    if (isSummary(sheet) && byName.has('mean') && byName.has('x') && (sheet.yTitle ?? 'Y') !== 'Y') set('y_label', sheet.yTitle)
    if (def.id === 'correlation') set('variables', [x, y])
    if (def.id === 'logistic_regression') { set('dep', y); set('covariates', [x]); set('factors', []) }
    if (!isSummary(sheet) && replicateCount(sheet) > 1 && ['xy', 'xy_line', 'xy_regression'].includes(def.id)) set('xy_mode', 'both')
  } else if (sheet.kind === 'survival') {
    set('time', 'Time'); set('event', 'Event'); set('group', 'Group'); set('event_value', '1')
    set('factors', sets.length > 1 ? ['Group'] : []); set('covariates', [])
    if (def.options.some((o) => o.name === 'time')) {
      const time = xColumn(sheet)?.name
      if (time && time !== 'Time') set('x_label', time)
    }
  } else if (sheet.kind === 'contingency') {
    const rows = titleColumn(sheet)?.name ?? null
    const outcomes = view.columns.filter((c) => c.role !== 'title' && c.type === 'continuous' && c.values.some((v) => v !== null && v !== '')).map((c) => c.name)
    if (def.id === 'count_bar') { set('x', colById('v:row')); set('group', colById('v:col')) }
    else {
      set('data_form', 'counts'); set('labels', rows); set('count_cols', outcomes)
      set('layout', 'wide'); set('label', rows); set('columns', outcomes)
      // the cells are counts: nothing to show but the bars themselves
      set('show_points', false); set('y_label', 'Number of subjects')
    }
  } else if (sheet.kind === 'parts') {
    const label = view.columns[0]?.name ?? null
    if (def.id === 'binomial' || def.id === 'proportions_ci') { set('data_form', 'raw'); set('variable', label) }
    else if (def.id === 'count_bar') { set('x', label); set('group', null) }
    else if (byName.has('pie_data')) {
      set('pie_data', 'values'); set('label', label)
      set('value', view.columns.find((c) => c.role !== 'title' && c.type === 'continuous')?.name ?? null)
    }
  } else if (sheet.kind === 'nested') {
    set('layout', 'long'); set('dep', 'Value'); set('group', 'Group'); set('nested', 'Subgroup'); set('replicate', 'Subgroup')
    set('factors', ['Group']); set('random', ['Subgroup']); set('covariates', [])
    if (def.id === 'mixed_model') set('nested_in', null)
  }
  return values
}

/** Options that say which data an item uses (as opposed to how it looks or which test it runs). */
const isDataRole = (o: OptionDef) => o.type === 'variable' || o.type === 'variables' || o.type === 'level' || ['layout', 'data_form', 'pie_data', 'error_type'].includes(o.name)

/** Give an item's data roles afresh for a (converted) table, keeping everything else. */
export function refill<T extends Item>(item: T, def: Def, sheet: Sheet): T {
  const fresh = autofillFor(def, sheet)
  const options = { ...item.options }
  for (const o of def.options) if (isDataRole(o)) options[o.name] = fresh[o.name]
  return { ...item, options }
}

/** Titles, colours and sizes carry over to another graph type. */
const pickStyle = (options: Record<string, any>, schema: OptionDef[]) =>
  Object.fromEntries(schema.filter((o) => !isDataRole(o) && o.name in options && ['Titles & labels', 'Colors & theme', 'Legend', 'Fonts', 'Size'].includes(o.section ?? '')).map((o) => [o.name, options[o.name]]))

export const defOf = (catalog: Catalog | null, item: Item): Def | undefined =>
  item.kind === 'analysis' ? catalog?.analyses.find((a) => a.id === item.analysisId) : catalog?.graphs.find((g) => g.id === item.graphType)

/**
 * After a change to a table with a kind, follow the columns of its analysis
 * view: renamed columns are renamed in the options, removed ones dropped.
 */
export function syncItems(items: Item[], catalog: Catalog | null, before: Sheet, after: Sheet): Item[] {
  if (!catalog) return items
  // another kind of table: an item whose columns are all still there keeps them, the others get their roles afresh
  if (before.kind !== after.kind) {
    return items.map((it) => {
      const def = it.sheetId === after.id ? defOf(catalog, it) : undefined
      if (!def) return it
      // bars of a table of counts, once each subject has a row of its own, are bars that count rows
      const counted = it.kind === 'graph' && it.graphType === 'grouped_bar' && before.kind === 'contingency' && after.kind === 'variables'
        && analysisView(after).columns.some((c) => c.name === 'Outcome')
      const countBar = counted ? catalog.graphs.find((g) => g.id === 'count_bar') : undefined
      if (countBar) {
        const base = refill({ ...it, graphType: 'count_bar', options: { ...defaultsOf(countBar.options), ...pickStyle(it.options, countBar.options) } } as GraphItem, countBar, after)
        return { ...base, options: { ...base.options, x: titleColumn(before)?.name, group: 'Outcome' } }
      }
      const names = new Set(analysisView(after, def.id).columns.map((c) => c.name))
      const used = referencedColumns(def.options, it.options)
      return used?.length && !unsupported(def, after) && used.every((n) => names.has(n)) ? it : refill(it, def, after)
    })
  }
  if (!after.kind) return items
  let changedAny = false
  const out = items.map((it) => {
    if (it.sheetId !== after.id) return it
    const def = defOf(catalog, it)
    if (!def) return it
    const oldView = analysisView(before, def.id), newView = analysisView(after, def.id)
    const now = new Map(newView.columns.map((c) => [c.id, c.name]))
    const moved = new Map<string, string | null>()
    for (const c of oldView.columns) if (now.get(c.id) !== c.name) moved.set(c.name, now.get(c.id) ?? null)
    const options = { ...it.options }
    let changed = false
    for (const o of def.options) {
      const v = options[o.name]
      if (o.type === 'variable' && typeof v === 'string' && moved.has(v)) { options[o.name] = moved.get(v); changed = true }
      if (o.type === 'variables' && Array.isArray(v) && v.some((n: string) => moved.has(n))) {
        options[o.name] = v.map((n: string) => (moved.has(n) ? moved.get(n) : n)).filter(Boolean)
        changed = true
      }
      if (o.name === 'error_type' && before.entry !== after.entry && isSummary(after)) { options[o.name] = errorName(after).toLowerCase(); changed = true }
    }
    // a second data set: the values now have to be told apart
    const series = (s: Sheet) => s.columns.some((c) => c.id === 'v:series')
    if (after.kind === 'xy' && !series(oldView) && series(newView) && def.options.some((o) => o.name === 'group') && !options.group) {
      options.group = 'Series'
      changed = true
    }
    if (changed) changedAny = true
    return changed ? { ...it, options } : it
  })
  return changedAny ? out : items
}
