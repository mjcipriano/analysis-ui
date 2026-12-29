/**
 * Changing the kind of a table. A conversion that keeps every value can be done
 * in place; one that would lose information says what, and is only ever made as
 * a copy.
 */
import { inferType, isBlank, levelsOf, uniqueName } from './data'
import { uid } from './format'
import { allowsSummary, analysisView, countProblem, createSheet, dataSets, errorName, isSummary, nameColumns, newSetColumns, parseHeader, structureSheet, TABLE_KINDS, titleColumn, xColumn } from './tables'
import { switchErrorColumns } from './tableOps'
import type { Cell, Column, EntryFormat, Sheet, TableKind } from './types'

export interface Field { name: string; label: string; options: { value: string; label: string }[]; value: string; optional?: boolean }
export interface Conversion {
  id: string
  to: TableKind
  entry?: EntryFormat
  title: string
  /** what happens to the data */
  does: string
  fields?: Field[]
  /** what would be lost (the converted table then has to be a copy), or null */
  loses: (values: Record<string, string>) => string | null
  run: (values: Record<string, string>) => Sheet
}

interface C { v: Cell; x: boolean }
const EMPTY: C = { v: null, x: false }
const read = (c: Column | undefined, r: number): C => (c ? { v: c.values[r] ?? null, x: !!c.excluded?.includes(r) && !isBlank(c.values[r]) } : EMPTY)
const fill = (col: Column, cells: C[], nrows: number): Column => {
  const values = Array.from({ length: nrows }, (_, i) => cells[i]?.v ?? null)
  const excluded = cells.map((c, i) => (c?.x ? i : -1)).filter((i) => i >= 0)
  const out: Column = { ...col, values }
  if (excluded.length) out.excluded = excluded
  else delete out.excluded
  if (!col.typeLocked) out.type = inferType(values)
  return out
}
const plain = (name: string, cells: C[], nrows: number, text = false, levels?: string[]): Column => {
  const col: Column = { id: uid('c'), name, type: 'continuous', values: [] }
  if (text) { col.type = 'nominal'; col.typeLocked = true }
  const out = fill(col, text ? cells.map((c) => ({ ...c, v: isBlank(c.v) ? null : String(c.v) })) : cells, nrows)
  if (levels) out.levels = levels
  return out
}
const lastFilled = (s: Sheet) => s.columns.reduce((n, c) => Math.max(n, c.values.reduce<number>((m, v, i) => (isBlank(v) ? m : i + 1), 0)), 0)
const hasData = (c: Column) => c.values.some((v) => !isBlank(v))
const range = (n: number) => Array.from({ length: n }, (_, i) => i)

/** A table of one row per observation made of the given columns of cells. */
function tidy(sheet: Sheet, specs: { name: string; cells: C[]; text?: boolean; levels?: string[] }[]): Sheet {
  const n = Math.max(0, ...specs.map((s) => s.cells.length))
  const nrows = n + 10
  const taken: string[] = []
  const columns = specs.map((s) => {
    const name = uniqueName(s.name, taken)
    taken.push(name)
    return plain(name, s.cells, nrows, s.text, s.levels)
  })
  const out: Sheet = { id: sheet.id, name: sheet.name, version: sheet.version, nrows, columns, kind: 'variables' }
  return out
}

/** A contingency or parts table as one row per subject (null when the counts cannot be written out). */
function expandCounts(sheet: Sheet): Sheet | null {
  if ((sheet.kind !== 'contingency' && sheet.kind !== 'parts') || countProblem(sheet) || sheet.columns.some((c) => c.excluded?.length)) return null
  const view = analysisView(sheet, 'count_bar')
  if (!view.nrows) return null
  const out = tidy(sheet, view.columns.map((c) => ({ name: c.name, text: true, levels: c.levels, cells: c.values.map((v) => ({ v, x: false })) })))
  // remember what was counted, for the way back
  if (sheet.kind === 'parts') out.yTitle = sheet.columns[dataSets(sheet)[0]?.cols[0]]?.name
  return out
}

// ---------------------------------------------------------------- to one-row-per-observation
export function toVariables(sheet: Sheet): Sheet {
  if (isSummary(sheet)) {
    const v = analysisView(sheet)
    return tidy(sheet, v.columns.map((c) => ({ name: c.name, text: c.type !== 'continuous', levels: c.levels, cells: range(v.nrows).map((r) => read(c, r)) })))
  }
  const sets = dataSets(sheet)
  const n = sheet.nrows
  const setNames = sets.map((d) => d.name)
  if (sheet.kind === 'column') {
    const title = titleColumn(sheet)
    const g: C[] = [], v: C[] = [], id: C[] = []
    for (const d of sets) for (let r = 0; r < n; r++) {
      const cell = read(sheet.columns[d.cols[0]], r)
      if (isBlank(cell.v)) continue
      g.push({ v: d.name, x: false }); v.push(cell); id.push(title ? read(title, r) : { v: r + 1, x: false })
    }
    const specs = [{ name: 'Group', cells: g, text: true, levels: setNames }, { name: 'Value', cells: v }]
    return tidy(sheet, sheet.paired || title ? [...specs, { name: title?.name ?? 'Row', cells: id, text: !!title }] : specs)
  }
  if (sheet.kind === 'grouped' || sheet.kind === 'xy' || sheet.kind === 'nested') {
    const title = titleColumn(sheet), x = xColumn(sheet)
    const a: C[] = [], g: C[] = [], sub: C[] = [], v: C[] = [], rep: C[] = []
    const rows: string[] = []
    const used = new Set<number>()
    for (const d of sets) d.cols.forEach((c, k) => {
      for (let r = 0; r < n; r++) {
        const cell = read(sheet.columns[c], r)
        if (isBlank(cell.v)) continue
        used.add(r)
        if (sheet.kind === 'grouped') {
          const label = String(isBlank(title?.values[r]) ? `Row ${r + 1}` : title!.values[r])
          a.push({ v: label, x: false }); rows[r] = label
        } else if (sheet.kind === 'xy') a.push(read(x, r))
        g.push({ v: d.name, x: false }); v.push(cell)
        sub.push({ v: sheet.columns[c].subName || String(k + 1), x: false })
        rep.push({ v: sheet.kind === 'nested' ? r + 1 : k + 1, x: false })
      }
    })
    const reps = sets.some((d) => d.cols.length > 1)
    if (sheet.kind === 'grouped') {
      const specs = [{ name: sheet.rowFactor || 'Row factor', cells: a, text: true, levels: [...new Set(rows.filter(Boolean))] },
        { name: sheet.colFactor || 'Column factor', cells: g, text: true, levels: setNames }, { name: 'Value', cells: v }]
      return tidy(sheet, reps ? [...specs, { name: 'Replicate', cells: rep }] : specs)
    }
    if (sheet.kind === 'nested') {
      return tidy(sheet, [{ name: 'Group', cells: g, text: true, levels: setNames }, { name: 'Subgroup', cells: sub, text: true },
        { name: 'Value', cells: v }, { name: 'Replicate', cells: rep }])
    }
    // XY: keep the X values that have no Y yet
    for (let r = 0; r < n; r++) {
      if (!used.has(r) && !isBlank(x?.values[r])) { a.push(read(x, r)); g.push(EMPTY); v.push(EMPTY); rep.push(EMPTY) }
    }
    const specs: { name: string; cells: C[]; text?: boolean; levels?: string[] }[] = [{ name: x?.name ?? 'X', cells: a }, { name: sheet.yTitle || 'Y', cells: v }]
    if (sets.length > 1 || !/^Data set [A-Z]+$/.test(setNames[0])) specs.push({ name: 'Series', cells: g, text: true, levels: setNames })
    if (reps) specs.push({ name: 'Replicate', cells: rep })
    return tidy(sheet, specs)
  }
  if (sheet.kind === 'survival') {
    const x = xColumn(sheet)
    const t: C[] = [], e: C[] = [], g: C[] = []
    for (let r = 0; r < n; r++) {
      let any = false
      for (const d of sets) {
        const cell = read(sheet.columns[d.cols[0]], r)
        if (isBlank(cell.v)) continue
        any = true
        t.push(read(x, r)); e.push(cell); g.push({ v: d.name, x: false })
      }
      if (!any && !isBlank(x?.values[r])) { t.push(read(x, r)); e.push(EMPTY); g.push(EMPTY) }
    }
    return tidy(sheet, [{ name: x?.name ?? 'Time', cells: t }, { name: 'Event', cells: e }, { name: 'Group', cells: g, text: true, levels: setNames }])
  }
  // counts that can be written out become one row per subject
  const subjects = expandCounts(sheet)
  if (subjects) return subjects
  if (sheet.kind === 'contingency') {
    const title = titleColumn(sheet)
    const a: C[] = [], g: C[] = [], v: C[] = []
    const rows: string[] = []
    for (let r = 0; r < n; r++) for (const d of sets) {
      const cell = read(sheet.columns[d.cols[0]], r)
      if (isBlank(cell.v)) continue
      const label = String(isBlank(title?.values[r]) ? `Row ${r + 1}` : title!.values[r])
      rows.push(label)
      a.push({ v: label, x: false }); g.push({ v: d.name, x: false }); v.push(cell)
    }
    return tidy(sheet, [{ name: title?.name ?? 'Group', cells: a, text: true, levels: [...new Set(rows)] }, { name: 'Outcome', cells: g, text: true, levels: setNames }, { name: 'Count', cells: v }])
  }
  // parts and general tables already have one row per observation
  return { ...sheet, kind: 'variables', columns: sheet.columns.map((c) => ({ ...c, role: undefined })) }
}

// ---------------------------------------------------------------- from one-row-per-observation
const byName = (s: Sheet, name: string) => s.columns.find((c) => c.name === name)
const isNum = (c: Column) => c.type === 'continuous'

/** Names of columns with data that the conversion would leave behind. */
function leftOut(s: Sheet, used: string[]): string | null {
  const other = s.columns.filter((c) => hasData(c) && !used.includes(c.name)).map((c) => c.name)
  if (!other.length) return null
  return `the column${other.length === 1 ? '' : 's'} ${other.slice(0, 6).join(', ')}${other.length > 6 ? ' …' : ''} ${other.length === 1 ? 'is' : 'are'} left out`
}

interface Rec { row: number; key: string; set: string; slot: number; cells: C[] }
/**
 * Lay long rows out as table rows × data sets × subcolumns. Rows with the same
 * key share a table row; `slot` is the replicate number, or -1 to take the next
 * free subcolumn.
 */
function pivot(records: Rec[], sets: string[]) {
  const rowKeys: string[] = []
  const rowOf = new Map<string, number>()
  const seen = new Map<string, number>()
  const count = new Map<string, number>()
  const grid: { row: number; set: number; slot: number; cells: C[] }[] = []
  for (const r of records) {
    let slot = r.slot
    let key = r.key
    if (slot < 0) {
      slot = count.get(`${key}\u0000${r.set}`) ?? 0
      count.set(`${key}\u0000${r.set}`, slot + 1)
    } else {
      // a second value for the same place goes to a further row with the same label
      const at = `${key}\u0000${r.set}\u0000${slot}`
      const k = seen.get(at) ?? 0
      seen.set(at, k + 1)
      key = `${key}\u0000${k}`
    }
    let row = rowOf.get(key)
    if (row === undefined) { row = rowKeys.length; rowKeys.push(key.split('\u0000')[0]); rowOf.set(key, row) }
    grid.push({ row, set: sets.indexOf(r.set), slot, cells: r.cells })
  }
  return { rowKeys, grid, reps: Math.max(1, ...grid.map((g) => g.slot + 1)) }
}

function setTable(sheet: Sheet, kind: TableKind, sets: string[], reps: number, nrows: number, extra: Partial<Sheet> = {}) {
  const base: Sheet = { id: sheet.id, name: sheet.name, version: sheet.version, nrows, columns: [], kind, entry: 'replicates', ...extra }
  const cols = sets.map((s) => newSetColumns(base, s, nrows, reps))
  return { base, cols }
}

const levelsOrNumbers = (c: Column) => levelsOf({ ...c, levels: c.levels })

function toColumn(s: Sheet, f: Record<string, string>): Sheet {
  const group = byName(s, f.group)!, value = byName(s, f.value)!, id = f.row ? byName(s, f.row) : undefined
  const sets = levelsOrNumbers(group)
  const values = new Map<string, C[]>(sets.map((g) => [g, []]))
  const ids: C[] = []
  const rowOf = new Map<string, number>()
  for (let r = 0; r < s.nrows; r++) {
    const g = group.values[r]
    if (isBlank(g) || isBlank(value.values[r])) continue
    const list = values.get(String(g))!
    if (id) {
      const key = String(id.values[r] ?? `#${r}`)
      if (!rowOf.has(key)) { rowOf.set(key, rowOf.size); ids[rowOf.size - 1] = read(id, r) }
      list[rowOf.get(key)!] = read(value, r)
    } else list.push(read(value, r))
  }
  const nrows = Math.max(1, ...[...values.values()].map((l) => l.length)) + 10
  const taken: string[] = []
  const columns = sets.map((g) => {
    const name = uniqueName(g, taken)
    taken.push(name)
    return { ...plain(name, values.get(g)!, nrows), type: 'continuous' as const, typeLocked: true }
  })
  // row numbers made by an earlier conversion are not worth a column; subject names are
  if (id && !(id.name === 'Row' && isNum(id))) columns.unshift({ ...plain(id.name, ids, nrows, true), role: 'title' } as any)
  return { id: s.id, name: s.name, version: s.version, nrows, columns, kind: 'column', entry: 'replicates', paired: !!id }
}

function toGrouped(s: Sheet, f: Record<string, string>): Sheet {
  const a = byName(s, f.rowFactor)!, b = byName(s, f.colFactor)!, v = byName(s, f.value)!, rep = f.rep ? byName(s, f.rep) : undefined
  const sets = levelsOrNumbers(b)
  const order = levelsOrNumbers(a)
  const records: Rec[] = []
  for (let r = 0; r < s.nrows; r++) {
    if (isBlank(a.values[r]) || isBlank(b.values[r]) || isBlank(v.values[r])) continue
    records.push({ row: r, key: String(a.values[r]), set: String(b.values[r]), slot: rep && !isBlank(rep.values[r]) ? Number(rep.values[r]) - 1 : -1, cells: [read(v, r)] })
  }
  records.sort((x, y) => order.indexOf(x.key) - order.indexOf(y.key) || x.row - y.row)
  const p = pivot(records, sets)
  const nrows = p.rowKeys.length + 6
  const { base, cols } = setTable(s, 'grouped', sets, p.reps, nrows, { rowFactor: a.name, colFactor: b.name })
  const title = { ...plain(a.name, p.rowKeys.map((k) => ({ v: k, x: false })), nrows, true), role: 'title' as const }
  const data = cols.map((list, i) => list.map((col, k) => {
    const cells: C[] = []
    for (const g of p.grid) if (g.set === i && g.slot === k) cells[g.row] = g.cells[0]
    return fill(col, cells, nrows)
  }))
  return nameColumns({ ...base, columns: [title, ...data.flat()] })
}

function toXY(s: Sheet, f: Record<string, string>): Sheet {
  const x = byName(s, f.x)!, y = byName(s, f.y)!, series = f.series ? byName(s, f.series) : undefined, rep = f.rep ? byName(s, f.rep) : undefined
  const sets = series ? levelsOrNumbers(series) : ['Data set A']
  const records: Rec[] = []
  const xOnly: C[] = []
  for (let r = 0; r < s.nrows; r++) {
    if (isBlank(y.values[r]) || (series && isBlank(series.values[r]))) { if (!isBlank(x.values[r])) xOnly.push(read(x, r)); continue }
    records.push({ row: r, key: isBlank(x.values[r]) ? `#${r}` : String(x.values[r]), set: series ? String(series.values[r]) : sets[0], slot: rep && !isBlank(rep.values[r]) ? Number(rep.values[r]) - 1 : -1, cells: [read(x, r), read(y, r)] })
  }
  const p = pivot(records, sets)
  const extra = xOnly.filter((c) => !p.rowKeys.includes(String(c.v)))
  const nrows = p.rowKeys.length + extra.length + 10
  const { base, cols } = setTable(s, 'xy', sets, p.reps, nrows, { yTitle: y.name })
  const xs: C[] = []
  for (const g of p.grid) xs[g.row] = g.cells[0]
  const xCol = { ...plain(x.name, [...p.rowKeys.map((_, i) => xs[i]), ...extra], nrows), typeLocked: true, role: 'x' as const }
  const data = cols.map((list, i) => list.map((col, k) => {
    const cells: C[] = []
    for (const g of p.grid) if (g.set === i && g.slot === k) cells[g.row] = g.cells[1]
    return fill(col, cells, nrows)
  }))
  return nameColumns({ ...base, columns: [xCol, ...data.flat()] })
}

function toNested(s: Sheet, f: Record<string, string>): Sheet {
  const g = byName(s, f.group)!, sub = byName(s, f.subgroup)!, v = byName(s, f.value)!
  const sets = levelsOrNumbers(g)
  const cells = new Map<string, Map<string, C[]>>(sets.map((x) => [x, new Map()]))
  for (let r = 0; r < s.nrows; r++) {
    if (isBlank(g.values[r]) || isBlank(sub.values[r]) || isBlank(v.values[r])) continue
    const m = cells.get(String(g.values[r]))!
    const key = String(sub.values[r])
    ;(m.get(key) ?? m.set(key, []).get(key)!).push(read(v, r))
  }
  const nrows = Math.max(1, ...[...cells.values()].flatMap((m) => [...m.values()].map((l) => l.length))) + 6
  const columns: Column[] = []
  for (const set of sets) {
    ;[...cells.get(set)!.entries()].forEach(([name, list], k) => {
      columns.push(fill({ id: uid('c'), name: set, type: 'continuous', typeLocked: true, values: [], set, sub: k, role: 'y', subName: name === String(k + 1) ? undefined : name }, list, nrows))
    })
  }
  return nameColumns({ id: s.id, name: s.name, version: s.version, nrows, columns, kind: 'nested', entry: 'replicates' })
}

function toSurvival(s: Sheet, f: Record<string, string>): Sheet {
  const t = byName(s, f.time)!, e = byName(s, f.event)!, g = f.group ? byName(s, f.group) : undefined
  const sets = g ? levelsOrNumbers(g) : ['All subjects']
  const times: C[] = []
  const codes: C[][] = sets.map(() => [])
  for (let r = 0; r < s.nrows; r++) {
    if (isBlank(t.values[r]) && isBlank(e.values[r])) continue
    const set = g ? sets.indexOf(String(g.values[r] ?? '')) : 0
    const row = times.length
    times.push(read(t, r))
    if (set >= 0) codes[set][row] = read(e, r)
  }
  const nrows = times.length + 10
  return {
    id: s.id, name: s.name, version: s.version, nrows, kind: 'survival',
    columns: [{ ...plain(t.name, times, nrows), typeLocked: true, role: 'x' },
      ...sets.map((name, i) => ({ ...plain(uniqueName(name, [t.name]), codes[i], nrows), typeLocked: true }))],
  }
}

function toContingency(s: Sheet, f: Record<string, string>): Sheet {
  const a = byName(s, f.rows)!, b = byName(s, f.cols)!, n = f.count ? byName(s, f.count) : undefined
  const rows = levelsOrNumbers(a), cols = levelsOrNumbers(b)
  const tab = rows.map(() => cols.map(() => 0))
  for (let r = 0; r < s.nrows; r++) {
    const i = rows.indexOf(String(a.values[r] ?? '')), j = cols.indexOf(String(b.values[r] ?? ''))
    if (i < 0 || j < 0) continue
    const w = n ? (typeof n.values[r] === 'number' && !n.excluded?.includes(r) ? (n.values[r] as number) : 0) : 1
    tab[i][j] += w
  }
  const nrows = rows.length + 4
  return {
    id: s.id, name: s.name, version: s.version, nrows, kind: 'contingency',
    columns: [{ ...plain(a.name, rows.map((v) => ({ v, x: false })), nrows, true), role: 'title' },
      ...cols.map((c, j) => ({ ...plain(uniqueName(c, [a.name]), tab.map((t) => ({ v: t[j], x: false })), nrows), typeLocked: true }))],
  }
}

function toParts(s: Sheet, f: Record<string, string>): Sheet {
  const c = byName(s, f.category)!, v = f.value ? byName(s, f.value) : undefined
  const levels = levelsOrNumbers(c)
  let labels: C[], values: C[]
  if (v) {
    const keep = range(s.nrows).filter((r) => !isBlank(c.values[r]) || !isBlank(v.values[r]))
    labels = keep.map((r) => read(c, r)); values = keep.map((r) => read(v, r))
  } else {
    labels = levels.map((l) => ({ v: l, x: false }))
    values = levels.map((l) => ({ v: c.values.filter((x) => String(x ?? '') === l).length, x: false }))
  }
  const nrows = labels.length + 6
  return {
    id: s.id, name: s.name, version: s.version, nrows, kind: 'parts',
    columns: [{ ...plain(c.name, labels, nrows, true), role: 'title' }, { ...plain(v?.name ?? uniqueName(s.yTitle || 'Count', [c.name]), values, nrows), typeLocked: true }],
  }
}

// ---------------------------------------------------------------- summaries
const stats = (xs: number[]) => {
  const n = xs.length
  if (!n) return { mean: null, sd: null, sem: null, n: null }
  const mean = xs.reduce((a, b) => a + b, 0) / n
  const sd = n > 1 ? Math.sqrt(xs.reduce((a, b) => a + (b - mean) ** 2, 0) / (n - 1)) : null
  return { mean, sd, sem: sd === null ? null : sd / Math.sqrt(n), n }
}

/** The same table with the replicates replaced by their mean, SD or SEM and N (excluded values left out). */
export function summarize(sheet: Sheet, entry: EntryFormat): Sheet {
  const sets = dataSets(sheet)
  const err = entry === 'mean_sem_n' ? 'sem' : 'sd'
  const column = sheet.kind === 'column'
  const nrows = column ? 1 : sheet.nrows
  const fixed = column ? [] : sheet.columns.filter((c) => c.role === 'title' || c.role === 'x')
  const base: Sheet = { ...sheet, entry, paired: column ? false : sheet.paired, nrows, columns: [] }
  const data = sets.flatMap((d) => {
    const cols = newSetColumns(base, d.name, nrows, 1)
    const per = range(nrows).map((row) => {
      const xs: number[] = []
      for (const c of d.cols) {
        const col = sheet.columns[c]
        const rows = column ? range(sheet.nrows) : [row]
        for (const r of rows) if (typeof col.values[r] === 'number' && !col.excluded?.includes(r)) xs.push(col.values[r] as number)
      }
      return stats(xs)
    })
    return cols.map((c) => ({ ...c, values: per.map((s) => (s as any)[c.role === 'mean' ? 'mean' : c.role === 'n' ? 'n' : err] as Cell) }))
  })
  return nameColumns({ ...base, columns: [...fixed, ...data] })
}

/** SD ↔ SEM using n; `complete` is false when some error has no usable n. */
export function convertError(sheet: Sheet, entry: 'mean_sd_n' | 'mean_sem_n'): { sheet: Sheet; complete: boolean } {
  const toSem = entry === 'mean_sem_n'
  let complete = true
  const columns = sheet.columns.map((c) => {
    if (c.role !== 'sd' && c.role !== 'sem') return c
    const n = sheet.columns.find((x) => x.set === c.set && x.role === 'n')
    return {
      ...c,
      values: c.values.map((v, r) => {
        if (typeof v !== 'number') return v
        const k = n?.values[r]
        if (typeof k !== 'number' || k <= 0) { complete = false; return null }
        return +(toSem ? v / Math.sqrt(k) : v * Math.sqrt(k)).toPrecision(12)
      }),
    }
  })
  return { sheet: switchErrorColumns({ ...sheet, columns }, entry), complete }
}

/** Nested → column table: one value (the mean) per subgroup, the independent units. */
function subgroupMeans(sheet: Sheet): Sheet {
  const sets = dataSets(sheet)
  const per = sets.map((d) => d.cols.map((c) => {
    const col = sheet.columns[c]
    return stats(col.values.filter((v, r) => typeof v === 'number' && !col.excluded?.includes(r)) as number[]).mean
  }).filter((v): v is number => v !== null))
  const out = createSheet({ kind: 'column', name: sheet.name, sets: sets.map((d) => d.name) })
  const nrows = Math.max(1, ...per.map((p) => p.length)) + 10
  return { ...out, id: sheet.id, version: sheet.version, nrows, columns: out.columns.map((c, i) => ({ ...c, values: range(nrows).map((r) => per[i][r] ?? null) })) }
}

// ---------------------------------------------------------------- what can this table become?
const opts = (cols: Column[]) => cols.map((c) => ({ value: c.name, label: c.name }))
function field(name: string, label: string, cols: Column[], want?: Column, optional = false): Field {
  return { name, label, options: optional ? [{ value: '', label: '(none)' }, ...opts(cols)] : opts(cols), value: want?.name ?? (optional ? '' : cols[0]?.name ?? ''), optional }
}
const distinct = (values: Record<string, string>, keys: string[]) => {
  const v = keys.map((k) => values[k]).filter(Boolean)
  if (v.length !== new Set(v).size) throw new Error('Each role needs a different column.')
}

/** Tidy and general tables: the structured kinds they can be turned into. */
function fromLong(s: Sheet): Conversion[] {
  const cols = s.columns.filter(hasData)
  if (!cols.length) return []
  const num = cols.filter(isNum), cat = cols.filter((c) => !isNum(c))
  const helper = (re: RegExp) => cols.find((c) => re.test(c.name))
  const rep = helper(/^replicate$/i), rowId = helper(/^(row|subject|patient|id|animal)$/i)
  const measures = num.filter((c) => c !== rep && c !== rowId)
  const values = measures.length ? measures : num
  const factors = cat.filter((c) => c !== rowId && c !== rep)
  const fewNumbers = num.filter((c) => c !== rep && c !== rowId && new Set(c.values.filter((v) => !isBlank(v))).size <= 12)
  const grouping = factors.length ? factors : fewNumbers
  const out: Conversion[] = []
  const long = (id: string, to: TableKind, title: string, does: string, fields: Field[], run: (f: Record<string, string>) => Sheet, loses?: (f: Record<string, string>) => string | null) =>
    out.push({
      id, to, title, does, fields,
      run: (f) => { distinct(f, fields.filter((x) => x.name !== 'row' && x.name !== 'rep').map((x) => x.name)); return run(f) },
      loses: loses ?? ((f) => leftOut(s, fields.map((x) => f[x.name]))),
    })

  // every column is a group already
  const text = cols.filter((c) => !isNum(c))
  if (text.length === 0 || (text.length === 1 && text[0] === s.columns[0])) {
    out.push({
      id: 'wide-column', to: 'column', title: 'Column table: each column is a group', does: 'The columns stay as they are.',
      loses: () => null, run: () => ({ ...structureSheet(s, { kind: 'column' }), nrows: s.nrows }),
    })
  }
  if (grouping.length && values.length) {
    long('long-column', 'column', 'Column table: one column per group', 'The values are split into one column for each group.',
      [field('group', 'Groups', grouping, grouping[0]), field('value', 'Values', values, values.find((c) => c !== grouping[0])), field('row', 'Matched rows (subject)', cols, rowId, true)],
      (f) => toColumn(s, f), (f) => leftOut(s, [f.group, f.value, f.row]))
  }
  if (grouping.length >= 2 && values.length) {
    long('long-grouped', 'grouped', 'Grouped table: two factors', 'One factor becomes the rows, the other the column groups; repeated combinations become replicate subcolumns.',
      [field('rowFactor', 'Row factor', grouping, grouping[0]), field('colFactor', 'Column factor', grouping, grouping[1]),
        field('value', 'Values', values, values.find((c) => !grouping.slice(0, 2).includes(c))), field('rep', 'Replicate number', num, rep, true)],
      (f) => toGrouped(s, f))
  }
  if (num.length >= 2) {
    const x = measures[0] ?? num[0]
    long('long-xy', 'xy', 'XY table', 'X goes in the first column; the Y values of each series become a data set, repeated X values become replicate subcolumns.',
      [field('x', 'X', num, x), field('y', 'Y', num, measures.find((c) => c !== x) ?? num.find((c) => c !== x)), field('series', 'Data sets (series)', cat, cat.find((c) => c !== rowId), true), field('rep', 'Replicate number', num, rep, true)],
      (f) => toXY(s, f))
  }
  if (num.length >= 1 && cols.length >= 2) {
    const time = num.find((c) => /time|month|day|week|year|surviv|follow|duration/i.test(c.name)) ?? num[0]
    const event = cols.find((c) => c !== time && /event|status|censor|dead|death/i.test(c.name)) ?? num.find((c) => c !== time) ?? cols.find((c) => c !== time)
    const looksSurvival = !!event && event.values.every((v) => isBlank(v) || v === 0 || v === 1)
    if (looksSurvival) {
      long('long-survival', 'survival', 'Survival table', 'One row per subject: the time, then the event code in the column of the subject’s group.',
        [field('time', 'Time', num, time), field('event', 'Event (1) or censored (0)', cols, event), field('group', 'Groups', cat, cat.find((c) => c !== event && c !== rowId), true)],
        (f) => toSurvival(s, f))
    }
  }
  if (grouping.length >= 2) {
    const count = helper(/^(count|n|freq(uency)?)$/i)
    long('long-contingency', 'contingency', 'Contingency table of counts', count ? 'The counts are laid out as groups × outcomes.' : 'The rows are counted: how many fall in each combination.',
      [field('rows', 'Rows (groups)', grouping, grouping[0]), field('cols', 'Columns (outcome)', grouping, grouping[1]), field('count', 'Count column', num, count && isNum(count) ? count : undefined, true)],
      (f) => toContingency(s, f), (f) => leftOut(s, [f.rows, f.cols, f.count]))
  }
  if (cat.length >= 1) {
    const value = values.length === 1 && cat.length === 1 ? values[0] : undefined
    long('long-parts', 'parts', 'Parts of a whole', value ? 'A category and its count on each row.' : 'The rows are counted per category.',
      [field('category', 'Category', cat, cat[0]), field('value', 'Counts or fractions', num, value, true)],
      (f) => toParts(s, f), (f) => leftOut(s, [f.category, f.value]))
  }
  // a replicate column with names ("Rep 1", "Rep 2") is a subgroup, not just a count of rows
  const nestable = rep && !isNum(rep) ? [...grouping, rep] : grouping
  if (nestable.length >= 2 && values.length) {
    const sub = nestable.find((c) => /sub|animal|mouse|donor|dish|well|culture|replicate|experiment/i.test(c.name)) ?? nestable[1]
    long('long-nested', 'nested', 'Nested table', 'Each group gets a subcolumn per subgroup (animal, dish …) with its measurements down the rows.',
      [field('group', 'Group (treatment)', nestable, nestable.find((c) => c !== sub)), field('subgroup', 'Subgroup', cols, sub), field('value', 'Values', values, values.find((c) => c !== sub))],
      // a replicate number only counts the measurements of one subgroup, which the rows of the table do too
      (f) => toNested(s, f), (f) => leftOut(s, [f.group, f.subgroup, f.value, rep && isNum(rep) ? rep.name : '']))
  }
  return out
}

/** Headers like "Control – replicate 1" (an exported table) say what the subcolumns are. */
function fromHeaders(s: Sheet): Conversion[] {
  const cols = s.columns.filter(hasData)
  const parsed = cols.map((c) => parseHeader(c.name))
  const reps = parsed.filter((p, i) => p.set !== cols[i].name).length
  if (reps < 2) return []
  const summary = parsed.some((p) => p.role === 'mean')
  const nested = !summary && cols.some((c) => / [–—-] subgroup \d+$/i.test(c.name))
  const textFirst = !!cols[0] && !isNum(cols[0])
  const kind: TableKind = nested ? 'nested' : textFirst ? 'grouped' : summary && cols.length === reps ? 'column' : 'xy'
  return [{
    id: 'headers', to: kind, title: `${TABLE_KINDS[kind].label} table, read from the column names`,
    does: 'Names like “Control – replicate 1” become data sets with subcolumns.',
    loses: () => null,
    run: () => structureSheet({ ...s, columns: s.columns.filter(hasData) }, { kind, entry: summary ? 'mean_sd_n' : 'replicates' }),
  }]
}

export function conversionsFor(s: Sheet): Conversion[] {
  const out: Conversion[] = []
  const add = (c: Omit<Conversion, 'loses'> & { loses?: Conversion['loses'] }) => out.push({ loses: () => null, ...c })
  if (!s.kind || s.kind === 'variables') {
    if (!s.kind && s.columns.some(hasData)) add({ id: 'variables', to: 'variables', title: 'Multiple variables table', does: 'The columns stay as they are.', run: () => toVariables(s) })
    return [...out, ...fromHeaders(s), ...fromLong(s)]
  }
  if (!lastFilled(s)) return out
  const err = errorName(s)
  if (allowsSummary(s.kind)) {
    if (!isSummary(s)) {
      for (const entry of ['mean_sd_n', 'mean_sem_n'] as const) {
        add({
          id: entry, to: s.kind, entry, title: `${TABLE_KINDS[s.kind].label} table of mean, ${entry === 'mean_sem_n' ? 'SEM' : 'SD'} and N`,
          does: 'The mean, error and n of the replicates are calculated (excluded values are left out).',
          loses: () => 'the individual values are replaced by their summary, and fewer analyses and graphs work from summaries',
          run: () => summarize(s, entry),
        })
      }
    } else {
      const entry = s.entry === 'mean_sd_n' ? 'mean_sem_n' : 'mean_sd_n'
      add({
        id: entry, to: s.kind, entry, title: `Enter ${entry === 'mean_sem_n' ? 'SEM' : 'SD'} instead of ${err}`,
        does: entry === 'mean_sem_n' ? 'SEM = SD / √N is calculated for every entry.' : 'SD = SEM × √N is calculated for every entry.',
        loses: () => (convertError(s, entry).complete ? null : `entries without N lose their ${err}`),
        run: () => convertError(s, entry).sheet,
      })
    }
  }
  if (s.kind === 'nested') {
    add({
      id: 'subgroup-means', to: 'column', title: 'Column table of subgroup means', does: 'One value per subgroup (animal, dish …): their mean.',
      loses: () => 'the individual measurements within each subgroup are replaced by their mean', run: () => subgroupMeans(s),
    })
  }
  if (s.kind === 'contingency' && dataSets(s).filter((d) => hasData(s.columns[d.cols[0]])).length === 1) {
    add({
      id: 'parts', to: 'parts', title: 'Parts of a whole', does: 'The single column of counts stays as it is.',
      run: () => ({ ...s, kind: 'parts', columns: s.columns.filter((c) => c.role === 'title' || hasData(c)) }),
    })
  }
  const counts = s.kind === 'contingency' || s.kind === 'parts'
  const subjects = counts && !!expandCounts(s)
  add({
    id: 'variables', to: 'variables', title: 'Multiple variables table (one row per observation)',
    does: isSummary(s) ? 'One row per group with its mean, error and n.'
      : subjects ? 'Each counted subject becomes a row, with columns saying which categories it belongs to.'
        : counts ? 'The counts stay in a column of their own.' : 'Each value becomes a row, with columns saying which group it belongs to.',
    loses: () => (counts && !subjects && s.kind === 'contingency' ? 'these counts cannot be written out one row per subject, so the analyses of this table could not read them' : null),
    run: () => toVariables(s),
  })
  return out
}
