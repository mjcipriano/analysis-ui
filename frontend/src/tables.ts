/**
 * Data table kinds. A sheet with a `kind` is still a flat list of columns; the
 * columns carry what they are (role, data set, subcolumn) and `analysisView`
 * derives the columns that analyses and graphs see. Sheets without a kind are
 * "general" tables and are used exactly as they are.
 */
import { columnLetter, isBlank, newColumn, uniqueName } from './data'
import { uid } from './format'
import type { Cell, ColRole, ColType, Column, EntryFormat, Sheet, TableKind, TableSpec, WireSheet } from './types'

// ---------------------------------------------------------------- basics
export const isSummary = (s: Pick<Sheet, 'entry'> | undefined) => !!s?.entry && s.entry !== 'replicates'
export const errorName = (s: Pick<Sheet, 'entry'>) => (s.entry === 'mean_sem_n' ? 'SEM' : 'SD')
/** Tables whose columns are grouped into data sets with subcolumns. */
export const isSetBased = (s: Pick<Sheet, 'kind' | 'entry'> | undefined) =>
  !!s?.kind && (isSummary(s) || s.kind === 'xy' || s.kind === 'grouped' || s.kind === 'nested')
/** Does this kind of table offer mean/error/n entry? */
export const allowsSummary = (kind: TableKind) => kind === 'xy' || kind === 'column' || kind === 'grouped'

export const isValueColumn = (c: Column) => c.role !== 'x' && c.role !== 'title'

export interface DataSet { name: string; cols: number[] }
/** The data sets (groups) of a table, in table order, with the indexes of their subcolumns. */
export function dataSets(sheet: Sheet): DataSet[] {
  const out: DataSet[] = []
  sheet.columns.forEach((c, i) => {
    if (!isValueColumn(c)) return
    const name = c.set ?? c.name
    const hit = isSetBased(sheet) ? out.find((d) => d.name === name) : undefined
    if (hit) hit.cols.push(i)
    else out.push({ name, cols: [i] })
  })
  return out
}
export const titleColumn = (s: Sheet) => s.columns.find((c) => c.role === 'title')
export const xColumn = (s: Sheet) => s.columns.find((c) => c.role === 'x')
/** Number of replicate (or subgroup) subcolumns: the largest of all data sets. */
export const replicateCount = (s: Sheet) => Math.max(1, ...dataSets(s).map((d) => d.cols.length))

export const groupNoun = (s: Pick<Sheet, 'kind'>) =>
  s.kind === 'xy' ? 'data set' : s.kind === 'contingency' ? 'outcome' : s.kind === 'variables' || !s.kind ? 'column' : 'group'
export const rowTitle = (s: Sheet) => titleColumn(s)?.name ?? 'Row'

const setLetterName = (kind: TableKind | undefined, i: number) =>
  kind === 'xy' ? `Data set ${columnLetter(i)}` : kind === 'contingency' ? `Outcome ${i + 1}` : `Group ${columnLetter(i)}`

export function nextSetName(sheet: Sheet, extra: string[] = []): string {
  const taken = [...dataSets(sheet).map((d) => d.name), ...sheet.columns.map((c) => c.name), ...extra]
  for (let i = dataSets(sheet).length; ; i++) {
    const n = setLetterName(sheet.kind, i)
    if (!taken.includes(n)) return n
  }
}

const SUMMARY_LABEL: Partial<Record<ColRole, string>> = { mean: 'Mean', sd: 'SD', sem: 'SEM', n: 'N' }

/** Label of a subcolumn within its data set. */
export function subLabel(sheet: Sheet, col: Column): string {
  if (col.role && SUMMARY_LABEL[col.role]) return SUMMARY_LABEL[col.role]!
  if (sheet.kind === 'nested') return col.subName || String((col.sub ?? 0) + 1)
  return String((col.sub ?? 0) + 1)
}

/** Give every subcolumn of a set-based table a readable, unique name ("Control – replicate 1"). */
export function nameColumns(sheet: Sheet): Sheet {
  if (!isSetBased(sheet)) return sheet
  const count = new Map<string, number>()
  for (const c of sheet.columns) if (isValueColumn(c) && c.set) count.set(c.set, (count.get(c.set) ?? 0) + 1)
  const seen = new Map<string, number>()
  const taken: string[] = sheet.columns.filter((c) => !isValueColumn(c)).map((c) => c.name)
  let changed = false
  const columns = sheet.columns.map((c) => {
    if (!isValueColumn(c) || !c.set) return c
    const sub = seen.get(c.set) ?? 0
    seen.set(c.set, sub + 1)
    let want = c.set
    if (c.role && SUMMARY_LABEL[c.role]) want = `${c.set} – ${SUMMARY_LABEL[c.role]}`
    else if (sheet.kind === 'nested') want = `${c.set} – ${c.subName || `subgroup ${sub + 1}`}`
    else if (count.get(c.set)! > 1) want = `${c.set} – replicate ${sub + 1}`
    const name = uniqueName(want, taken)
    taken.push(name)
    if (name === c.name && c.sub === sub) return c
    changed = true
    return { ...c, name, sub }
  })
  return changed ? { ...sheet, columns } : sheet
}

// ---------------------------------------------------------------- creating
export interface NewTable extends TableSpec {
  name?: string
  /** replicate (or subgroup) subcolumns per data set */
  replicates?: number
  /** data set names */
  sets?: string[]
}

export function valueColumn(name: string, nrows: number, extra: Partial<Column> = {}): Column {
  return { ...newColumn(name, nrows), typeLocked: true, ...extra }
}
const textColumn = (name: string, nrows: number): Column => ({ ...newColumn(name, nrows, 'nominal'), typeLocked: true, role: 'title' })

/** The subcolumns of one new data set. */
export function newSetColumns(spec: Pick<Sheet, 'kind' | 'entry'>, set: string, nrows: number, replicates: number): Column[] {
  if (isSummary(spec)) {
    const err: ColRole = spec.entry === 'mean_sem_n' ? 'sem' : 'sd'
    return (['mean', err, 'n'] as ColRole[]).map((role) => valueColumn(`${set} – ${SUMMARY_LABEL[role]}`, nrows, { set, role }))
  }
  if (!isSetBased(spec)) return [valueColumn(set, nrows)]
  return Array.from({ length: Math.max(1, replicates) }, (_, i) => valueColumn(set, nrows, { set, sub: i, role: 'y' }))
}

export const DEFAULT_REPLICATES: Partial<Record<TableKind, number>> = { grouped: 3, nested: 3, xy: 1 }

export function createSheet(t: NewTable): Sheet {
  const kind = t.kind
  const entry: EntryFormat | undefined = allowsSummary(kind) ? t.entry ?? 'replicates' : kind === 'nested' ? 'replicates' : undefined
  const reps = t.replicates ?? DEFAULT_REPLICATES[kind] ?? 1
  const summaryRows = kind === 'column' && entry !== 'replicates'
  const nrows = summaryRows ? 1 : kind === 'contingency' ? 6 : kind === 'parts' || kind === 'grouped' || kind === 'nested' ? 12 : 20
  const sheet: Sheet = { id: uid('s'), name: t.name?.trim() || TABLE_KINDS[kind].newName, columns: [], nrows, version: 1, kind }
  if (entry) sheet.entry = entry
  if (kind === 'column') sheet.paired = !!t.paired && entry === 'replicates'
  const sets = (n: number) => (t.sets?.length ? t.sets : Array.from({ length: n }, (_, i) => setLetterName(kind, i)))
  const add = (names: string[]) => names.forEach((s) => sheet.columns.push(...newSetColumns(sheet, s, nrows, reps)))
  if (kind === 'column') add(sets(3))
  else if (kind === 'grouped') {
    sheet.rowFactor = t.rowFactor || 'Row factor'
    sheet.colFactor = t.colFactor || 'Column factor'
    sheet.columns.push(textColumn(sheet.rowFactor, nrows))
    add(sets(2))
  } else if (kind === 'xy') {
    sheet.yTitle = t.yTitle || 'Y'
    sheet.columns.push(valueColumn('X', nrows, { role: 'x' }))
    add(sets(1))
  } else if (kind === 'contingency') {
    sheet.columns.push(textColumn('Group', nrows))
    add(sets(2))
  } else if (kind === 'survival') {
    sheet.columns.push(valueColumn('Time', nrows, { role: 'x' }))
    add(sets(2))
  } else if (kind === 'parts') {
    sheet.columns.push(textColumn('Category', nrows), valueColumn('Count', nrows))
  } else if (kind === 'nested') add(sets(2))
  else sheet.columns = Array.from({ length: 4 }, (_, i) => newColumn(columnLetter(i), nrows))
  return nameColumns(sheet)
}

/** "Control – replicate 2" → the data set and what the subcolumn holds. */
export function parseHeader(header: string): { set: string; role?: ColRole; sub?: string } {
  const m = /^(.*\S)\s+[–—-]\s+([^–—]+)$/.exec(header.trim())
  if (!m) return { set: header.trim() }
  const tail = m[2].trim()
  const low = tail.toLowerCase()
  const role = ({ mean: 'mean', sd: 'sd', sem: 'sem', se: 'sem', n: 'n' } as Record<string, ColRole>)[low]
  if (role) return { set: m[1], role }
  const rep = /^(replicate|rep\.?|subgroup)\s*(\d+)$/.exec(low)
  return { set: m[1], sub: rep ? undefined : tail }
}

const numericLike = (v: Cell) => isBlank(v) || typeof v === 'number'

/**
 * Turn a plain table (from an example, a file or the assistant) into a table of
 * the given kind. Columns keep their values; what each one is comes from
 * `spec.columns` when given, otherwise from its position and its header
 * ("Set – replicate 1", "Set – Mean").
 */
export function structureSheet(sheet: Sheet, spec: NonNullable<WireSheet['table']>): Sheet {
  const kind = spec.kind
  if (!TABLE_KINDS[kind]) throw new Error(`Unknown table kind “${kind}”.`)
  let entry: EntryFormat | undefined = allowsSummary(kind) ? spec.entry ?? 'replicates' : kind === 'nested' ? 'replicates' : undefined
  const out: Sheet = { ...sheet, kind }
  delete out.entry
  if (kind === 'column') out.paired = !!spec.paired && entry === 'replicates'
  if (kind === 'grouped') { out.colFactor = spec.colFactor || 'Column factor' }
  if (kind === 'xy') out.yTitle = spec.yTitle || 'Y'
  const info = spec.columns ?? []
  const first = sheet.columns[0]
  const columns: Column[] = sheet.columns.map((c) => ({ ...c, role: undefined, set: undefined, sub: undefined, subName: undefined }))
  const asText = (c: Column, role: ColRole): Column => ({ ...c, role, type: 'nominal', typeLocked: true, values: c.values.map((v) => (isBlank(v) ? null : String(v))) })
  const asNumber = (c: Column, extra: Partial<Column> = {}): Column => ({ ...c, type: 'continuous', typeLocked: true, ...extra })
  if (kind === 'variables') return { ...out, columns: columns.map((c) => c) }
  columns.forEach((c, i) => {
    const given = info[i]
    const isTitle = given?.role === 'title' || (!given?.role && i === 0 && (kind === 'grouped' || kind === 'contingency' || kind === 'parts'
      || (kind === 'column' && first && !first.values.every(numericLike))))
    const isX = given?.role === 'x' || (!given?.role && i === 0 && (kind === 'xy' || kind === 'survival'))
    if (isTitle) columns[i] = asText(c, 'title')
    else if (isX) columns[i] = asNumber(c, { role: 'x' })
  })
  if (kind === 'nested') {
    // a leading text column (row labels) is not data
    if (first && !info.length && !first.values.every(numericLike)) columns.shift()
  }
  if (isSetBased({ kind, entry })) {
    let current = ''
    columns.forEach((c, i) => {
      if (c.role) return
      const given = info[i]
      const parsed = parseHeader(c.name)
      const set = given?.set ?? parsed.set
      current = set
      const role = given?.role ?? (isSummary({ entry }) ? parsed.role : 'y')
      columns[i] = asNumber(c, { set: current, role: role ?? 'y', subName: kind === 'nested' ? given?.subName ?? parsed.sub : undefined })
    })
    if (isSummary({ entry })) {
      if (!columns.some((c) => c.role === 'mean')) throw new Error('A table of means needs columns named like “Group – Mean”, “Group – SD” (or SEM) and “Group – N”.')
      if (columns.some((c) => c.role === 'sem')) entry = 'mean_sem_n'
      else if (columns.some((c) => c.role === 'sd')) entry = 'mean_sd_n'
    }
  } else {
    columns.forEach((c, i) => { if (!c.role) columns[i] = asNumber(c) })
  }
  if (entry) out.entry = entry
  if (kind === 'grouped') out.rowFactor = spec.rowFactor || columns.find((c) => c.role === 'title')?.name || 'Row factor'
  out.columns = columns.map((c) => (c.role === 'title' && kind === 'grouped' ? { ...c, name: out.rowFactor! } : c))
  if (kind === 'column' && entry !== 'replicates') {          // one row of means per group
    out.nrows = 1
    out.columns = out.columns.map((c) => ({ ...c, values: c.values.slice(0, 1) }))
  }
  return nameColumns(out)
}

// ---------------------------------------------------------------- the analysis view
export interface ViewColumn extends Column {
  /** for every row of the view: the [column, row] of the table it came from */
  src?: ([number, number] | null)[]
}

type C = { v: Cell; x: boolean; at: [number, number] | null }
const EMPTY: C = { v: null, x: false, at: null }
const cellOf = (sheet: Sheet, col: number, row: number): C => {
  const c = sheet.columns[col]
  return c ? { v: c.values[row] ?? null, x: !!c.excluded?.includes(row) && !isBlank(c.values[row]), at: [col, row] } : EMPTY
}
const fixed = (v: Cell): C => ({ v, x: false, at: null })

function viewColumn(id: string, name: string, type: ColType, cells: C[], levels?: string[]): ViewColumn {
  const excluded = cells.map((c, i) => (c.x ? i : -1)).filter((i) => i >= 0)
  const col: ViewColumn = { id, name, type, typeLocked: true, values: cells.map((c) => c.v), src: cells.map((c) => c.at) }
  if (excluded.length) col.excluded = excluded
  if (levels) col.levels = levels
  return col
}

const numberType = (cells: C[]): ColType => (cells.every((c) => numericLike(c.v)) ? 'continuous' : 'nominal')

interface Spec { id: string; name: string; type: ColType | 'auto'; levels?: string[] }
function longSheet(sheet: Sheet, specs: Spec[], rows: C[][]): Sheet {
  const taken: string[] = []
  const columns = specs.map((s, j) => {
    const cells = rows.map((r) => r[j])
    const name = uniqueName(s.name, taken)
    taken.push(name)
    return viewColumn(s.id, name, s.type === 'auto' ? numberType(cells) : s.type, cells, s.levels)
  })
  return { ...sheet, columns, nrows: rows.length }
}

const unique = (xs: string[]) => [...new Set(xs)]
const hasValue = (...cs: C[]) => cs.some((c) => !isBlank(c.v))

/** Row labels of a table with row titles ("Row 3" for an untitled row). */
function titleOf(sheet: Sheet, row: number): C {
  const i = sheet.columns.findIndex((c) => c.role === 'title')
  const v = i >= 0 ? sheet.columns[i].values[row] : null
  return fixed(isBlank(v) ? `Row ${row + 1}` : String(v))
}

function summaryView(sheet: Sheet): Sheet {
  const sets = dataSets(sheet)
  const err = sheet.entry === 'mean_sem_n' ? 'sem' : 'sd'
  const get = (d: DataSet, role: ColRole, r: number) => {
    const i = d.cols.find((c) => sheet.columns[c].role === role)
    return i === undefined ? EMPTY : cellOf(sheet, i, r)
  }
  const stats = (d: DataSet, r: number) => [get(d, 'mean', r), get(d, err, r), get(d, 'n', r)]
  const statSpecs: Spec[] = [{ id: 'v:mean', name: 'Mean', type: 'auto' }, { id: 'v:err', name: errorName(sheet), type: 'auto' }, { id: 'v:n', name: 'N', type: 'auto' }]
  const rows: C[][] = []
  if (sheet.kind === 'column') {
    for (const d of sets) { const s = stats(d, 0); if (hasValue(...s)) rows.push([fixed(d.name), ...s]) }
    return longSheet(sheet, [{ id: 'v:group', name: 'Group', type: 'nominal', levels: sets.map((d) => d.name) }, ...statSpecs], rows)
  }
  const xi = sheet.columns.findIndex((c) => c.role === 'x')
  for (let r = 0; r < sheet.nrows; r++) {
    for (const d of sets) {
      const s = stats(d, r)
      if (!hasValue(...s)) continue
      if (sheet.kind === 'xy') rows.push([cellOf(sheet, xi, r), fixed(d.name), ...s])
      else rows.push([titleOf(sheet, r), fixed(d.name), ...s])
    }
  }
  const setSpec: Spec = { id: 'v:series', name: 'Series', type: 'nominal', levels: sets.map((d) => d.name) }
  if (sheet.kind === 'xy') return longSheet(sheet, [{ id: 'v:x', name: xColumn(sheet)?.name ?? 'X', type: 'auto' }, setSpec, ...statSpecs], rows)
  return longSheet(sheet, [
    { id: 'v:row', name: sheet.rowFactor || 'Row factor', type: 'nominal', levels: unique(rows.map((r) => String(r[0].v))) },
    { ...setSpec, id: 'v:col', name: sheet.colFactor || 'Column factor' },
    ...statSpecs,
  ], rows)
}

function deriveView(sheet: Sheet): Sheet {
  if (!sheet.kind || sheet.kind === 'variables' || sheet.kind === 'contingency' || sheet.kind === 'parts' && !isSummary(sheet)) return sheet
  if (isSummary(sheet)) return summaryView(sheet)
  if (sheet.kind === 'column') {
    return sheet.columns.some((c) => c.role === 'title') ? { ...sheet, columns: sheet.columns.filter((c) => c.role !== 'title') } : sheet
  }
  const sets = dataSets(sheet)
  const rows: C[][] = []
  if (sheet.kind === 'grouped') {
    for (let r = 0; r < sheet.nrows; r++) {
      for (const d of sets) for (const c of d.cols) {
        const v = cellOf(sheet, c, r)
        if (hasValue(v)) rows.push([titleOf(sheet, r), fixed(d.name), v])
      }
    }
    return longSheet(sheet, [
      { id: 'v:row', name: sheet.rowFactor || 'Row factor', type: 'nominal', levels: unique(rows.map((r) => String(r[0].v))) },
      { id: 'v:col', name: sheet.colFactor || 'Column factor', type: 'nominal', levels: sets.map((d) => d.name) },
      { id: 'v:value', name: 'Value', type: 'auto' },
    ], rows)
  }
  if (sheet.kind === 'xy') {
    const xi = sheet.columns.findIndex((c) => c.role === 'x')
    const xName = sheet.columns[xi]?.name ?? 'X'
    const yName = sheet.yTitle || 'Y'
    const single = sets.length === 1 && sets[0].cols.length === 1
    for (const d of sets) {
      for (let r = 0; r < sheet.nrows; r++) {
        for (const c of d.cols) {
          const x = cellOf(sheet, xi, r), y = cellOf(sheet, c, r)
          if (single ? hasValue(x, y) : hasValue(y)) rows.push(single ? [x, y] : [x, y, fixed(d.name)])
        }
      }
    }
    const xy: Spec[] = [{ id: 'v:x', name: xName, type: 'auto' }, { id: 'v:y', name: yName, type: 'auto' }]
    return longSheet(sheet, single ? xy : [...xy, { id: 'v:series', name: 'Series', type: 'nominal', levels: sets.map((d) => d.name) }], rows)
  }
  if (sheet.kind === 'survival') {
    const ti = sheet.columns.findIndex((c) => c.role === 'x')
    for (let r = 0; r < sheet.nrows; r++) {
      for (const d of sets) for (const c of d.cols) {
        const code = cellOf(sheet, c, r)
        if (hasValue(code)) rows.push([cellOf(sheet, ti, r), code, fixed(d.name)])
      }
    }
    return longSheet(sheet, [{ id: 'v:time', name: 'Time', type: 'auto' }, { id: 'v:event', name: 'Event', type: 'auto' },
      { id: 'v:group', name: 'Group', type: 'nominal', levels: sets.map((d) => d.name) }], rows)
  }
  if (sheet.kind === 'nested') {
    const subs: string[] = []
    for (const d of sets) {
      d.cols.forEach((c, k) => {
        const label = sheet.columns[c].subName || String(k + 1)
        for (let r = 0; r < sheet.nrows; r++) {
          const v = cellOf(sheet, c, r)
          if (hasValue(v)) { rows.push([fixed(d.name), fixed(label), v]); subs.push(label) }
        }
      })
    }
    return longSheet(sheet, [{ id: 'v:group', name: 'Group', type: 'nominal', levels: sets.map((d) => d.name) },
      { id: 'v:sub', name: 'Subgroup', type: 'nominal', levels: unique(subs) }, { id: 'v:value', name: 'Value', type: 'auto' }], rows)
  }
  return sheet
}

/** Largest number of rows made when counts are written out one row per observation. */
export const MAX_EXPANDED = 200_000

/** Analyses and graphs that need another shape of the same table (for this kind of table). */
function specialView(sheet: Sheet, use: string): Sheet | null {
  // ROC curves need an outcome column and a value column
  if (use === 'roc' && sheet.kind === 'column' && !isSummary(sheet)) {
    const rows: C[][] = []
    // two groups: by convention the first column holds the controls and the second the patients
    const sets = dataSets(sheet).filter((d) => sheet.columns[d.cols[0]].values.some((v) => !isBlank(v))).slice(0, 2)
    for (const d of sets) for (let r = 0; r < sheet.nrows; r++) { const v = cellOf(sheet, d.cols[0], r); if (hasValue(v)) rows.push([fixed(d.name), v]) }
    return longSheet(sheet, [{ id: 'v:group', name: 'Group', type: 'nominal', levels: sets.map((d) => d.name) }, { id: 'v:value', name: 'Value', type: 'auto' }], rows)
  }
  // analyses that count rows: write each count out as that many rows
  const parts = sheet.kind === 'parts' && (use === 'binomial' || use === 'proportions_ci' || use === 'count_bar')
  const table = sheet.kind === 'contingency' && use === 'count_bar'
  if (!parts && !table) return null
  const sets = dataSets(sheet)
  const ti = sheet.columns.findIndex((c) => c.role === 'title')
  const rows: C[][] = []
  const labels: string[] = []
  for (let r = 0; r < sheet.nrows; r++) {
    const label = titleOf(sheet, r)
    for (const d of sets) {
      const c = cellOf(sheet, d.cols[0], r)
      const count = !c.x && typeof c.v === 'number' && Number.isInteger(c.v) && c.v > 0 ? c.v : 0
      if (count && !labels.includes(String(label.v))) labels.push(String(label.v))
      for (let k = 0; k < count && rows.length < MAX_EXPANDED; k++) rows.push(parts ? [label] : [label, fixed(d.name)])
    }
  }
  const first: Spec = { id: 'v:row', name: sheet.columns[ti]?.name ?? 'Category', type: 'nominal', levels: labels }
  return longSheet(sheet, parts ? [first] : [first, { id: 'v:col', name: 'Outcome', type: 'nominal', levels: sets.map((d) => d.name) }], rows)
}

/** Why counts cannot be written out (fractions, or too many), if so. */
export function countProblem(sheet: Sheet): string | null {
  let total = 0
  for (const d of dataSets(sheet)) {
    const c = sheet.columns[d.cols[0]]
    for (let r = 0; r < sheet.nrows; r++) {
      const v = c?.values[r]
      if (typeof v !== 'number' || c.excluded?.includes(r)) continue
      if (!Number.isInteger(v) || v < 0) return 'it needs whole counts, and this table has fractions or negative numbers'
      total += v
    }
  }
  return total > MAX_EXPANDED ? `the counts add up to more than ${MAX_EXPANDED.toLocaleString()}` : null
}

const cache = new WeakMap<Sheet, Map<string, Sheet>>()
/**
 * The columns that analyses and graphs see and that are sent to the server.
 * `use` is the id of the analysis or graph type (a few need another shape).
 */
export function analysisView(sheet: Sheet, use = ''): Sheet {
  if (!sheet.kind) return sheet
  let m = cache.get(sheet)
  if (!m) cache.set(sheet, (m = new Map()))
  const special = ['roc', 'binomial', 'proportions_ci', 'count_bar'].includes(use) ? use : ''
  let v = m.get(special)
  if (!v) m.set(special, (v = (special && specialView(sheet, special)) || deriveView(sheet)))
  return v
}

/** Is the view just the table's own columns (so that picking columns in the grid means something)? */
export const isWideView = (s: Sheet) => !s.kind || s.kind === 'variables' || s.kind === 'contingency' || s.kind === 'parts' || (s.kind === 'column' && !isSummary(s))

// ---------------------------------------------------------------- what each kind is
export interface KindInfo {
  id: TableKind
  label: string
  newName: string
  short: string
  holds: string
  analyses: string
  graphs: string
  /** example dataset */
  sample: string
  hint: string
  /** recommended analyses and graph types, best first */
  recommend: { analyses: string[]; graphs: string[] }
}

export const TABLE_KINDS: Record<TableKind, KindInfo> = {
  column: {
    id: 'column', label: 'Column', newName: 'Column table',
    short: 'One thing defines the groups; each group gets its own column.',
    holds: 'One column per group (control, drug A, drug B …). Each row is one value; groups may have different numbers of values. If rows are matched, one row is one subject.',
    analyses: 't tests, one-way ANOVA, rank tests, ROC curves', graphs: 'Bar with points, box, violin, before–after',
    sample: 'treatment_groups',
    hint: 'Each column is one group. Type or paste the individual values under its name; a pasted header row names the groups. Leave cells empty where there is no value.',
    recommend: {
      analyses: ['ttest_unpaired', 'anova_oneway', 'mann_whitney', 'kruskal_wallis', 'ttest_paired', 'wilcoxon_paired', 'anova_rm_oneway', 'friedman', 'descriptives', 'normality', 'outliers', 'one_sample', 'estimation_stats', 'roc'],
      graphs: ['column_bar', 'column_scatter', 'box', 'violin', 'before_after', 'raincloud', 'estimation_plot', 'roc'],
    },
  },
  grouped: {
    id: 'grouped', label: 'Grouped', newName: 'Grouped table',
    short: 'Two things define the groups: one in the rows, one in the columns.',
    holds: 'Rows are the levels of one factor (week 0, 2, 4), column groups the levels of the other (control, drug). Replicate values sit side by side in subcolumns.',
    analyses: 'Two-way ANOVA, multiple t tests', graphs: 'Grouped bars, grouped points, interaction lines',
    sample: 'table_grouped',
    hint: 'Name each row in the first column (one factor) and each column group in its header (the other factor). Put replicate values side by side in the numbered subcolumns.',
    recommend: {
      analyses: ['anova_factorial', 'multiple_ttests', 'descriptives'],
      graphs: ['grouped_bar', 'grouped_points', 'interaction_line', 'grouped_box', 'grouped_violin'],
    },
  },
  xy: {
    id: 'xy', label: 'XY', newName: 'XY table',
    short: 'Every row pairs an X number (dose, time, concentration) with measured Y values.',
    holds: 'An X column and one or more Y data sets. Each data set can have replicate subcolumns for the same X.',
    analyses: 'Curve fitting (dose–response), linear and logistic regression, area under the curve', graphs: 'Scatter with fitted curve, XY lines, dose–response',
    sample: 'table_xy',
    hint: 'Put X (dose, time, concentration …) in the first column and the measured values beside it, one data set per column group. Replicates for the same X go in subcolumns of the same row.',
    recommend: {
      analyses: ['nonlinear_regression', 'linear_regression', 'interpolate_standard_curve', 'correlation', 'logistic_regression', 'auc', 'deming'],
      graphs: ['dose_response', 'xy', 'xy_regression', 'xy_line'],
    },
  },
  contingency: {
    id: 'contingency', label: 'Contingency', newName: 'Contingency table',
    short: 'Counts of subjects, cross-classified by group and outcome.',
    holds: 'Each row is a group, each column an outcome, each cell the exact number of subjects (not a percentage). No replicates.',
    analyses: 'Chi-square and Fisher’s exact test, relative risk, odds ratio', graphs: 'Grouped or stacked bars of the counts, heat map',
    sample: 'table_contingency',
    hint: 'Name each group in the first column and each outcome in the column headers, then type how many subjects fall in each cell. Use exact counts, not percentages.',
    recommend: { analyses: ['contingency'], graphs: ['grouped_bar', 'count_bar', 'heatmap'] },
  },
  survival: {
    id: 'survival', label: 'Survival', newName: 'Survival table',
    short: 'Time until an event, with some subjects still event-free at the end.',
    holds: 'One row per subject: the elapsed time, then 1 (the event happened) or 0 (censored: still event-free when last seen) in the column of the subject’s group.',
    analyses: 'Kaplan–Meier curves, log-rank test, Cox regression', graphs: 'Survival curves',
    sample: 'table_survival',
    hint: 'One row per subject: type the elapsed time, then 1 (event) or 0 (censored) in the column of that subject’s group. Leave the other group columns empty.',
    recommend: { analyses: ['kaplan_meier', 'cox_regression'], graphs: ['survival'] },
  },
  parts: {
    id: 'parts', label: 'Parts of a whole', newName: 'Parts of a whole',
    short: 'One set of counts or fractions that add up to a total.',
    holds: 'A category name and its count or fraction on each row.',
    analyses: 'Test of proportions (binomial, chi-square goodness of fit), confidence interval of a proportion', graphs: 'Pie, donut',
    sample: 'table_parts',
    hint: 'One category per row: its name, then its count or fraction of the total.',
    recommend: { analyses: ['binomial', 'proportions_ci'], graphs: ['pie', 'donut', 'count_bar'] },
  },
  variables: {
    id: 'variables', label: 'Multiple variables', newName: 'Variables table',
    short: 'A tidy table: one row per observation, one column per variable.',
    holds: 'Numbers and categories side by side (age, sex, treatment, blood pressure …), one row per subject.',
    analyses: 'Correlation, multiple and logistic regression, multifactor ANOVA, PCA', graphs: 'Correlation matrix, XY scatter, heat map',
    sample: 'regression',
    hint: 'One row per subject, one column per variable. Name the columns, then type or paste; text columns are treated as categories.',
    recommend: {
      analyses: ['correlation', 'multiple_regression', 'anova_factorial', 'linear_regression', 'logistic_regression', 'mixed_model', 'pca', 'descriptives'],
      graphs: ['corr_matrix', 'xy_regression', 'xy', 'heatmap', 'box', 'grouped_bar'],
    },
  },
  nested: {
    id: 'nested', label: 'Nested', newName: 'Nested table',
    short: 'Several measurements from each animal, dish or experiment within each group.',
    holds: 'Column groups are the treatments; each subcolumn is one subgroup (an animal, a culture) and its rows are repeated measurements of it.',
    analyses: 'Nested t test, nested one-way ANOVA', graphs: 'SuperPlot (all values with subgroup means)',
    sample: 'table_nested',
    hint: 'Each column group is a treatment and each subcolumn one subgroup (animal, dish, experiment). Type its repeated measurements down the subcolumn.',
    recommend: { analyses: ['nested_anova', 'mixed_model', 'descriptives'], graphs: ['superplot', 'column_scatter', 'box'] },
  },
}
export const KIND_ORDER: TableKind[] = ['column', 'grouped', 'xy', 'contingency', 'survival', 'parts', 'variables', 'nested']

export const ENTRY_LABEL: Record<EntryFormat, string> = {
  replicates: 'Individual values (replicates)',
  mean_sd_n: 'Mean, SD and N already calculated',
  mean_sem_n: 'Mean, SEM and N already calculated',
}

export function kindLabel(sheet: Sheet): string {
  if (!sheet.kind) return 'General'
  const bits = [TABLE_KINDS[sheet.kind].label]
  if (isSummary(sheet)) bits.push(`mean, ${errorName(sheet)}, N`)
  if (sheet.paired) bits.push('matched rows')
  return bits.join(' · ')
}
