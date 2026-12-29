/** Changes to the structure of a table with data sets, and pasting into it. All functions return a new sheet. */
import { inferType, isBlank, parseCell, uniqueName } from './data'
import { dataSets, groupNoun, isSetBased, isSummary, isValueColumn, nameColumns, newSetColumns, nextSetName, parseHeader, replicateCount, valueColumn } from './tables'
import type { Cell, ColRole, Column, Sheet } from './types'

// ---------------------------------------------------------------- data sets and subcolumns
/** Insert the subcolumns of one new data set (at the end, or before the data set at position `at`). */
export function addDataSet(sheet: Sheet, name?: string, at?: number): Sheet {
  const set = name ? uniqueName(name, [...dataSets(sheet).map((d) => d.name), ...sheet.columns.map((c) => c.name)]) : nextSetName(sheet)
  const cols = newSetColumns(sheet, set, sheet.nrows, replicateCount(sheet))
  const sets = dataSets(sheet)
  const columns = sheet.columns.slice()
  const index = at !== undefined && at < sets.length ? sets[at].cols[0] : columns.length
  columns.splice(index, 0, ...cols)
  return nameColumns({ ...sheet, columns })
}

export function removeDataSet(sheet: Sheet, name: string): Sheet {
  const sets = dataSets(sheet)
  const d = sets.find((x) => x.name === name)
  if (!d || sets.length < 2) return sheet
  return nameColumns({ ...sheet, columns: sheet.columns.filter((_, i) => !d.cols.includes(i)) })
}

export function renameDataSet(sheet: Sheet, from: string, to: string): Sheet {
  const d = dataSets(sheet).find((x) => x.name === from)
  const want = to.trim()
  if (!d || !want || want === from) return sheet
  const taken = [...dataSets(sheet).map((x) => x.name), ...sheet.columns.filter((c) => !isValueColumn(c)).map((c) => c.name)].filter((n) => n !== from)
  const name = uniqueName(want, taken)
  return nameColumns({ ...sheet, columns: sheet.columns.map((c, i) => (!d.cols.includes(i) ? c : isSetBased(sheet) ? { ...c, set: name } : { ...c, name })) })
}

export function moveDataSet(sheet: Sheet, name: string, delta: number): Sheet {
  const sets = dataSets(sheet)
  const i = sets.findIndex((x) => x.name === name)
  const j = i + delta
  if (i < 0 || j < 0 || j >= sets.length) return sheet
  const order = sets.slice()
  ;[order[i], order[j]] = [order[j], order[i]]
  const fixed = sheet.columns.filter((c) => !isValueColumn(c))
  return nameColumns({ ...sheet, columns: [...fixed, ...order.flatMap((d) => d.cols.map((c) => sheet.columns[c]))] })
}

/** One more replicate (or subgroup) subcolumn in a data set. */
export function addSubcolumn(sheet: Sheet, set: string): Sheet {
  const d = dataSets(sheet).find((x) => x.name === set)
  if (!d || !isSetBased(sheet) || isSummary(sheet)) return sheet
  const columns = sheet.columns.slice()
  columns.splice(d.cols[d.cols.length - 1] + 1, 0, valueColumn(set, sheet.nrows, { set, role: 'y', sub: d.cols.length }))
  return nameColumns({ ...sheet, columns })
}

export function removeSubcolumn(sheet: Sheet, index: number): Sheet {
  const col = sheet.columns[index]
  const d = dataSets(sheet).find((x) => x.cols.includes(index))
  if (!col || !d || d.cols.length < 2 || isSummary(sheet)) return sheet
  return nameColumns({ ...sheet, columns: sheet.columns.filter((_, i) => i !== index) })
}

/** The values that reducing to `n` subcolumns per data set would remove. */
export function replicatesLost(sheet: Sheet, n: number): number {
  return dataSets(sheet).reduce((t, d) => t + d.cols.slice(n).reduce((m, c) => m + sheet.columns[c].values.filter((v) => !isBlank(v)).length, 0), 0)
}

export function setReplicates(sheet: Sheet, n: number): Sheet {
  if (!isSetBased(sheet) || isSummary(sheet) || n < 1) return sheet
  let out = sheet
  for (const name of dataSets(sheet).map((d) => d.name)) {
    for (;;) {
      const d = dataSets(out).find((x) => x.name === name)!
      if (d.cols.length === n) break
      out = d.cols.length < n ? addSubcolumn(out, name) : removeSubcolumn(out, d.cols[d.cols.length - 1])
    }
  }
  return out
}

export function setSubName(sheet: Sheet, index: number, name: string): Sheet {
  const col = sheet.columns[index]
  if (!col?.set) return sheet
  const siblings = sheet.columns.filter((c, i) => i !== index && c.set === col.set).map((c) => c.subName || '')
  const subName = name.trim() ? uniqueName(name.trim(), siblings) : undefined
  return nameColumns({ ...sheet, columns: sheet.columns.map((c, i) => (i === index ? { ...c, subName } : c)) })
}

/** Name of the X column, the row factor (grouped) or the row-title column. */
export function renameFixedColumn(sheet: Sheet, index: number, to: string): Sheet {
  const col = sheet.columns[index]
  if (!col || !to.trim()) return sheet
  const name = uniqueName(to.trim(), sheet.columns.filter((_, i) => i !== index).map((c) => c.name))
  const out = { ...sheet, columns: sheet.columns.map((c, i) => (i === index ? { ...c, name } : c)) }
  if (sheet.kind === 'grouped' && col.role === 'title') out.rowFactor = name
  return nameColumns(out)
}

export function setFactorName(sheet: Sheet, which: 'row' | 'col', name: string): Sheet {
  if (!name.trim()) return sheet
  if (which === 'col') return { ...sheet, colFactor: name.trim() }
  const i = sheet.columns.findIndex((c) => c.role === 'title')
  return i < 0 ? { ...sheet, rowFactor: name.trim() } : renameFixedColumn(sheet, i, name)
}

// ---------------------------------------------------------------- pasting
const STAT_ROLE: Record<string, ColRole> = { mean: 'mean', sd: 'sd', 'std dev': 'sd', 'standard deviation': 'sd', sem: 'sem', se: 'sem', n: 'n', count: 'n' }
const statOf = (v: Cell): ColRole | undefined => (typeof v === 'string' ? STAT_ROLE[v.trim().toLowerCase()] : undefined)
const isText = (v: Cell) => typeof v === 'string'

function writeCells(sheet: Sheet, cells: { col: number; row: number; value: Cell }[]): Sheet {
  if (!cells.length) return sheet
  const nrows = Math.max(sheet.nrows, ...cells.map((c) => c.row + 1))
  const byCol = new Map<number, { row: number; value: Cell }[]>()
  for (const c of cells) (byCol.get(c.col) ?? byCol.set(c.col, []).get(c.col)!).push(c)
  const columns = sheet.columns.map((c, i) => {
    const list = byCol.get(i)
    if (!list && nrows === sheet.nrows) return c
    const values = c.values.slice()
    while (values.length < nrows) values.push(null)
    for (const e of list ?? []) values[e.row] = c.type !== 'continuous' && c.typeLocked && e.value !== null ? String(e.value) : e.value
    const next = { ...c, values }
    if (list && !c.typeLocked) next.type = inferType(values)
    return next
  })
  return { ...sheet, columns, nrows }
}

/** A block of summaries laid out as "Group | Mean | SD | N" rows, or with the statistics as rows. */
function pasteSummaryBlock(sheet: Sheet, block: Cell[][]): Sheet | null {
  if (block.length < 2) return null
  const head = block[0]
  const firstCol = block.map((r) => r[0] ?? null)
  let groups: string[] = []
  let stats: Partial<Record<ColRole, Cell>>[] = []
  if (head.some((v) => statOf(v) === 'mean') && head.some((v) => ['sd', 'sem'].includes(statOf(v) ?? ''))) {
    const rows = block.slice(1).filter((r) => r.some((v) => v !== null))
    groups = rows.map((r, i) => (statOf(head[0]) ? `Group ${i + 1}` : String(r[0] ?? `Group ${i + 1}`)))
    stats = rows.map((r) => Object.fromEntries(head.map((h, i) => [statOf(h) ?? `-${i}`, r[i] ?? null])))
  } else if (firstCol.some((v) => statOf(v) === 'mean') && firstCol.some((v) => ['sd', 'sem'].includes(statOf(v) ?? ''))) {
    const named = !statOf(firstCol[0])
    const width = Math.max(...block.map((r) => r.length))
    groups = Array.from({ length: width - 1 }, (_, i) => (named ? String(head[i + 1] ?? `Group ${i + 1}`) : `Group ${i + 1}`))
    stats = groups.map((_, i) => Object.fromEntries(block.map((r) => [statOf(r[0]) ?? '-', r[i + 1] ?? null])))
  } else return null
  const entry = stats.some((s) => 'sem' in s) ? 'mean_sem_n' : 'mean_sd_n'
  const err = entry === 'mean_sem_n' ? 'sem' : 'sd'
  const columns: Column[] = []
  const taken: string[] = []
  groups.forEach((g, i) => {
    const set = uniqueName(g, taken)
    taken.push(set)
    for (const col of newSetColumns({ kind: 'column', entry }, set, 1, 1)) {
      columns.push({ ...col, values: [stats[i][col.role === 'sd' || col.role === 'sem' ? err : col.role!] ?? null] })
    }
  })
  return nameColumns({ ...sheet, entry, columns, nrows: 1 })
}

export interface Pasted { sheet: Sheet; note?: string }

/** Paste a spreadsheet block (rows of texts) with its top-left corner at (col, row) of a table that has a kind. */
export function pasteIntoTable(sheet: Sheet, col: number, row: number, text: string[][]): Pasted | null {
  let block: Cell[][] = text.map((r) => r.map((t) => parseCell(String(t ?? ''))))
  while (block.length && block[block.length - 1].every((v) => v === null)) block.pop()
  if (!block.length) return null
  if (sheet.kind === 'column' && isSummary(sheet)) {
    const made = pasteSummaryBlock(sheet, block)
    if (made) return { sheet: made, note: `Pasted ${dataSets(made).length} groups as mean, ${made.entry === 'mean_sem_n' ? 'SEM' : 'SD'} and N.` }
  }
  const width = () => Math.max(...block.map((r) => r.length))
  const emptyFrom = (c: number) => sheet.columns.slice(c, c + width()).every((x) => x.values.every(isBlank))

  // header rows: text above numbers, pasted at the top of empty columns
  let header: Cell[] | null = null
  let stats: Cell[] | null = null
  const looksHeader = (r: Cell[]) => r.some(isText) && r.every((v) => v === null || isText(v))
  if (row === 0 && block.length > 1 && emptyFrom(col) && looksHeader(block[0]) && block.slice(1).some((r) => r.some((v) => typeof v === 'number'))) {
    header = block[0]
    block = block.slice(1)
    if (block.length > 1 && looksHeader(block[0]) && block[0].every((v) => v === null || statOf(v) || /^(rep|replicate)\s*\d+$/i.test(String(v)))) {
      stats = block[0]
      block = block.slice(1)
    }
  }
  const textFirst = () => block.some((r) => isText(r[0])) && block.every((r) => r[0] === null || isText(r[0]))

  let out = sheet
  const wasEmpty = sheet.columns.every((c) => c.values.every(isBlank))
  // row titles pasted onto the first value column: they belong in the title column to its left
  if (col > 0 && out.columns[col - 1]?.role === 'title' && textFirst() && emptyFrom(col - 1)) col -= 1
  // a column table: a first column of names (subjects) becomes the row titles
  if (out.kind === 'column' && !isSummary(out) && col === 0 && width() > 1 && textFirst() && !out.columns.some((c) => c.role === 'title') && emptyFrom(0)) {
    const title: Column = { ...valueColumn('Subject', out.nrows), type: 'nominal', role: 'title' }
    out = { ...out, columns: [title, ...out.columns] }
  }

  const nrows = Math.max(out.nrows, row + block.length)
  if (nrows > out.nrows) out = { ...out, nrows, columns: out.columns.map((c) => ({ ...c, values: [...c.values, ...new Array(nrows - c.values.length).fill(null)] })) }

  const cells: { col: number; row: number; value: Cell }[] = []
  const put = (target: number, source: number) => block.forEach((r, i) => { if (source < r.length) cells.push({ col: target, row: row + i, value: r[source] }) })

  // leading X / title columns of the block
  let src = 0
  while (src < width() && out.columns[col] && !isValueColumn(out.columns[col])) {
    const h = header?.[src]
    if (isText(h ?? null) && String(h).trim()) out = renameFixedColumn(out, col, String(h))
    put(col, src)
    col++
    src++
  }

  const first = Math.max(0, dataSets(out).findIndex((d) => d.cols.includes(col)))
  const atStart = dataSets(out)[first]?.cols[0] === col || col >= out.columns.length

  if (header && isSetBased(out) && atStart) {
    // one run of header cells = one data set; blank header cells continue the run
    const runs: { name: string; cols: { src: number; role?: ColRole }[] }[] = []
    for (let i = src; i < width(); i++) {
      const raw = isText(header[i] ?? null) ? String(header[i]).trim() : ''
      const parsed = raw ? parseHeader(raw) : null
      const role = statOf(stats?.[i] ?? null) ?? parsed?.role
      if (!runs.length || (parsed && parsed.set !== runs[runs.length - 1].name)) runs.push({ name: parsed?.set ?? '', cols: [] })
      runs[runs.length - 1].cols.push({ src: i, role })
    }
    const reps = Math.max(replicateCount(out), ...(isSummary(out) ? [1] : runs.map((r) => r.cols.length)))
    if (isSummary(out)) {
      const roles = runs.flatMap((r) => r.cols.map((c) => c.role))
      if (roles.includes('sem') && out.entry === 'mean_sd_n') out = switchErrorColumns(out, 'mean_sem_n')
      else if (roles.includes('sd') && out.entry === 'mean_sem_n') out = switchErrorColumns(out, 'mean_sd_n')
    }
    const single = runs.length === 1 && dataSets(out).length === 1
    runs.forEach((run, k) => {
      let sets = dataSets(out)
      if (first + k >= sets.length) { out = addDataSet(out); sets = dataSets(out) }
      if (run.name) out = renameDataSet(out, sets[first + k].name, run.name)
    })
    if (!isSummary(out)) out = setReplicates(out, reps)
    runs.forEach((run, k) => {
      const d = dataSets(out)[first + k]
      run.cols.forEach((c, j) => {
        const byRole = c.role && d.cols.find((x) => out.columns[x].role === (c.role === 'sem' || c.role === 'sd' ? (out.entry === 'mean_sem_n' ? 'sem' : 'sd') : c.role))
        const target = byRole ?? d.cols[j]
        if (target !== undefined) put(target, c.src)
      })
    })
    // a single Y data set with a named column: that name is also what was measured
    if (out.kind === 'xy' && single && runs[0].name && (out.yTitle ?? 'Y') === 'Y') out = { ...out, yTitle: runs[0].name }
  } else {
    for (let i = src; i < width(); i++) {
      const target = col + (i - src)
      while (target >= out.columns.length) out = addDataSet(out)
      const h = header?.[i]
      if (isText(h ?? null) && String(h).trim()) {
        const d = dataSets(out).find((x) => x.cols.includes(target))
        if (d) out = renameDataSet(out, d.name, parseHeader(String(h)).set)
      }
      put(target, i)
    }
  }
  let note: string | undefined
  if (sheet.kind === 'column' && isSummary(sheet) && (row > 0 || block.length > 1)) {
    note = `A table of means has one row per ${groupNoun(sheet)}: only the first pasted row was used.`
    return { sheet: nameColumns(writeCells(out, cells.filter((c) => c.row === 0))), note }
  }
  let filled = nameColumns(writeCells(out, cells))
  // names pasted into a new table say which groups there are: drop the unused placeholder ones
  if (wasEmpty && header) {
    for (const d of dataSets(filled).slice().reverse()) {
      if (dataSets(filled).length > 1 && /^(Group [A-Z]+|Data set [A-Z]+|Outcome \d+)$/.test(d.name) && d.cols.every((c) => filled.columns[c].values.every(isBlank))) {
        filled = isSetBased(filled) ? removeDataSet(filled, d.name) : { ...filled, columns: filled.columns.filter((_, i) => !d.cols.includes(i)) }
      } else break
    }
  }
  return { sheet: filled, note }
}

/** Replace the SD columns by SEM columns (or back) without converting the numbers. */
export function switchErrorColumns(sheet: Sheet, entry: 'mean_sd_n' | 'mean_sem_n'): Sheet {
  const role: ColRole = entry === 'mean_sem_n' ? 'sem' : 'sd'
  return nameColumns({ ...sheet, entry, columns: sheet.columns.map((c) => (c.role === 'sd' || c.role === 'sem' ? { ...c, role } : c)) })
}
