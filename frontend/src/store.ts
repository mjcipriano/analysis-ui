import { create } from 'zustand'
import { api } from './api'
import { blankSheet, defaultsOf, inferType, isBlank, migrateOptions, newColumn, sheetFromWire, uniqueName, columnLetter } from './data'
import { uid } from './format'
import type { Engine, SeriesStyle } from './types'
import type { AnalysisItem, Catalog, Cell, ColType, Column, GraphItem, IconDef, LayoutItem, Selection, Sheet, TableKind, StyleSet, WireColumn, WireSheet } from './types'
import { setDesktop } from './desktop'
import type { PlateDoc, SavedPlateLayout } from './plates'
import { createSheet, dataSets, isSetBased, isValueColumn, nameColumns, nextSetName, structureSheet, valueColumn, analysisView, isSummary, type NewTable } from './tables'
import { addDataSet, pasteIntoTable } from './tableOps'
import { autofillFor, defOf, refill, syncItems } from './wiring'
import { recordGraphEdit, stepGraph } from './edit/history'
import { applyLooks, looksByOrder, SERIES_DATA_OPTIONS, withoutSeriesColors } from './edit/series'

export type Item = AnalysisItem | GraphItem

/** A "My icons" entry of a project file that has the expected shape (its drawing is checked by the server, and the
 *  app shows it only as a picture, which cannot run anything). */
const isStoredIcon = (i: any): i is IconDef => !!i && typeof i.id === 'string' && /^my_[0-9a-f]{8,32}$/.test(i.id) && typeof i.name === 'string' && typeof i.svg === 'string'
  && typeof i.viewBox === 'string' && /^0 0 [\d.]+ [\d.]+$/.test(i.viewBox) && !!i.colors && Object.values(i.colors).every((c) => typeof c === 'string' && /^#[0-9A-Fa-f]{6}$/.test(c))

interface Toast { id: string; text: string; kind: 'info' | 'error' }

interface Project {
  projectId?: string
  name: string
  sheets: Sheet[]
  items: Item[]
  layouts?: LayoutItem[]
  /** plate reader pages: the reads and how the wells are marked */
  plates?: PlateDoc[]
  styles?: StyleSet[]
  defaultStyle?: string | null
  /** "My icons": drawings imported from SVG files (cleaned by the server) and kept in the project */
  icons?: IconDef[]
}

interface State extends Project {
  layouts: LayoutItem[]
  plates: PlateDoc[]
  /** saved plate layouts, shared by all projects in this browser */
  plateLayouts: SavedPlateLayout[]
  /** user-defined style sets (built-in ones come from the catalog) */
  styles: StyleSet[]
  /** style applied to every new graph */
  defaultStyle: string | null
  /** items picked with Ctrl/Shift-click for bulk actions */
  multi: string[]
  /** true while an external agent (MCP) or the assistant is driving the app */
  agentBusy: boolean
  /** which overlay is open */
  ui: { assistant: boolean; aiSettings: boolean; claudeConnect: boolean; palette: boolean; newTable: { tab?: 'types' | 'guide'; kind?: TableKind } | null; tableType: string | null; aiImport: { files?: File[]; text?: string } | null; help: { tab: 'start' | 'tables' | 'choose' | 'analyses' | 'graphs' | 'figures' | 'glossary' | 'keys'; id?: string } | null }
  setUi: (patch: Partial<State['ui']>) => void
  allStyles: () => StyleSet[]
  applyStyle: (styleId: string, graphIds?: string[]) => number
  saveStyle: (name: string, graphId: string) => StyleSet | null
  deleteStyle: (id: string) => void
  setDefaultStyle: (id: string | null) => void
  setMulti: (ids: string[]) => void
  deleteItems: (ids: string[]) => void
  icons: IconDef[]
  addIcon: (icon: IconDef) => void
  removeIcon: (id: string) => void
  addLayout: (graphIds?: string[], patch?: Partial<LayoutItem>) => string
  patchLayout: (id: string, patch: Partial<LayoutItem>) => void
  deleteLayout: (id: string) => void
  catalog: Catalog | null
  catalogError: string | null
  selection: Selection
  toasts: Toast[]
  dark: boolean
  defaultEngine: Engine
  styleClipboard: { options: Record<string, any>; engine: string; series: SeriesStyle[] } | null
  past: Sheet[][]
  future: Sheet[][]

  loadCatalog: () => Promise<void>
  select: (s: Selection) => void
  toast: (text: string, kind?: 'info' | 'error') => void
  dismissToast: (id: string) => void
  setDark: (dark: boolean) => void
  /** identifies the project in this browser's list of recent projects */
  projectId: string
  setProjectName: (name: string) => void
  newProject: () => void
  loadProject: (p: Project) => void

  addBlankSheet: () => void
  addWireSheets: (sheets: WireSheet[]) => void
  /** a new, empty table of a given kind */
  addTable: (spec: NewTable) => string
  /** add a finished sheet (e.g. a converted copy); it gets its own ids */
  addSheet: (sheet: Sheet) => string
  /** change a table's structure; analyses and graphs follow renamed and removed columns */
  updateSheet: (sheetId: string, fn: (s: Sheet) => Sheet | null) => void
  /** paste a block of texts into a table that has a kind; returns a note for the user */
  pasteTable: (sheetId: string, col: number, row: number, block: string[][]) => string | undefined
  renameSheet: (id: string, name: string) => void
  deleteSheet: (id: string) => void
  duplicateSheet: (id: string) => void

  editCells: (sheetId: string, edits: { col: number; row: number; value: Cell }[]) => void
  pasteBlock: (sheetId: string, col: number, row: number, block: Cell[][]) => void
  addColumn: (sheetId: string, at?: number) => void
  addWireColumns: (sheetId: string, cols: WireColumn[]) => void
  deleteColumns: (sheetId: string, indexes: number[]) => void
  renameColumn: (sheetId: string, index: number, name: string) => void
  setColumnType: (sheetId: string, index: number, type: ColType) => void
  setColumnLevels: (sheetId: string, index: number, levels: string[]) => void
  moveColumn: (sheetId: string, from: number, to: number) => void
  /** exclude (or include again) values without deleting them */
  toggleExcluded: (sheetId: string, cells: { col: number; row: number }[]) => void
  clearExcluded: (sheetId: string) => void
  /** copy an analysis or graph onto another table (columns are matched by name) */
  applyItemToSheet: (id: string, sheetId: string) => void
  addRows: (sheetId: string, count: number, at?: number) => void
  deleteRows: (sheetId: string, rows: number[]) => void
  sortRows: (sheetId: string, col: number, descending: boolean) => void
  undo: () => void
  redo: () => void

  addAnalysis: (sheetId: string, analysisId: string, only?: string[]) => string | null
  addGraph: (sheetId: string, graphType: string, options?: Record<string, any>, only?: string[]) => string | null
  patchItem: (id: string, patch: Partial<AnalysisItem> | Partial<GraphItem>) => void
  setOptions: (id: string, patch: Record<string, any>) => void
  resetOptions: (id: string) => void
  renameItem: (id: string, name: string) => void
  deleteItem: (id: string) => void
  duplicateItem: (id: string) => void
  changeGraphType: (id: string, graphType: string) => void
  copyStyle: (id: string) => void
  pasteStyle: (id: string) => void
  /** undo / redo of the settings of one graph */
  undoGraph: (id: string) => void
  redoGraph: (id: string) => void
}

const MAX_UNDO = 40

/** Add new tables. They also join the earlier and later undo states, so that undoing an edit elsewhere never
 *  removes a table as a side effect (creating a table is not itself an undo step). */
function withAdded(state: State, added: Sheet[]): Pick<State, 'sheets' | 'past' | 'future'> {
  const join = (snapshot: Sheet[]) => [...snapshot, ...added]
  return { sheets: join(state.sheets), past: state.past.map(join), future: state.future.map(join) }
}

function withSheet(state: State, sheetId: string, fn: (s: Sheet) => Sheet | null, remember = true): Partial<State> {
  const idx = state.sheets.findIndex((s) => s.id === sheetId)
  if (idx < 0) return {}
  const next = fn(state.sheets[idx])
  if (!next) return {}
  const sheets = state.sheets.slice()
  sheets[idx] = { ...next, version: state.sheets[idx].version + 1 }
  return remember ? { sheets, past: [...state.past.slice(-MAX_UNDO + 1), state.sheets], future: [] } : { sheets }
}

/** withSheet, plus: analyses and graphs of a table with a kind follow its columns. */
function withStructure(state: State, sheetId: string, fn: (s: Sheet) => Sheet | null): Partial<State> {
  const before = state.sheets.find((s) => s.id === sheetId)
  const patch = withSheet(state, sheetId, fn)
  const after = patch.sheets?.find((s) => s.id === sheetId)
  if (!before || !after) return patch
  return { ...patch, items: syncItems(state.items, state.catalog, before, after) }
}

/** After undo / redo, let the items of tables with a kind follow the restored columns. */
function followSheets(state: State, sheets: Sheet[]): Item[] {
  return sheets.reduce((items, after) => {
    const before = state.sheets.find((x) => x.id === after.id)
    return before && (before.kind || after.kind) ? syncItems(items, state.catalog, before, after) : items
  }, state.items)
}

/** Re-detect the type of columns that were edited (unless the user fixed it). */
function retype(col: Column): Column {
  if (col.typeLocked) return col
  const t = inferType(col.values)
  if (t === col.type) return col
  // only switch automatically between "number" and "text"; keep ordinal as chosen
  if (col.type === 'ordinal' && t === 'nominal') return col
  return { ...col, type: t }
}

/** Replace a column name inside every option that refers to columns. */
function renameInOptions(items: Item[], catalog: Catalog | null, sheetId: string, from: string, to: string | null): Item[] {
  if (!catalog) return items
  return items.map((it) => {
    if (it.sheetId !== sheetId) return it
    const schema = it.kind === 'analysis'
      ? catalog.analyses.find((a) => a.id === it.analysisId)?.options
      : catalog.graphs.find((g) => g.id === it.graphType)?.options
    if (!schema) return it
    let changed = false
    const options = { ...it.options }
    for (const o of schema) {
      const v = options[o.name]
      if (o.type === 'variable' && v === from) { options[o.name] = to; changed = true }
      if (o.type === 'variables' && Array.isArray(v) && v.includes(from)) {
        options[o.name] = to ? v.map((n: string) => (n === from ? to : n)) : v.filter((n: string) => n !== from)
        changed = true
      }
    }
    return changed ? ({ ...it, options } as Item) : it
  })
}

const NOT_STYLE = new Set(['title', 'subtitle', 'caption', 'x_label', 'y_label', 'legend_title', 'group_colors', 'annotations',
  'x_min', 'x_max', 'y_min', 'y_max', 'x_tick_step', 'y_tick_step', 'hlines', 'vlines', 'x_scale', 'y_scale', 'flip', ...SERIES_DATA_OPTIONS])
const DATA_SECTIONS = new Set(['Data', 'Significance', 'Panels', 'Thresholds', 'Curve fit', 'Annotations', 'Inset'])
// axis breaks, insets and axis limits describe one data set, not a look: a style set must not copy them to other graphs
const DATA_NAME = /^(x|y)_break|^inset|^effect_(min|max)$/

/** Options that describe how a graph looks (not what it shows). */
export function isStyleOption(o: { name: string; type: string; section?: string }): boolean {
  return !(DATA_SECTIONS.has(o.section ?? '') || o.type === 'variable' || o.type === 'variables' || o.type === 'level' || NOT_STYLE.has(o.name) || DATA_NAME.test(o.name))
}

/** Lay a style's options over a graph's options (only options this graph type has). */
export function mergeStyle(options: Record<string, any>, style: Record<string, any>, schema: { name: string; type: string; choices?: { value: string }[]; section?: string }[]): Record<string, any> {
  const out = { ...options }
  for (const o of schema) {
    if (!(o.name in style) || !isStyleOption(o)) continue
    const v = style[o.name]
    if (o.type === 'choice' && !o.choices?.some((c) => c.value === v)) continue
    out[o.name] = v
  }
  if ('palette' in style) { out.group_colors = {}; return withoutSeriesColors(out) }
  return out
}

/** Note what a change did to graphs, so that it can be undone on each of them. */
function remembered(before: Item[], after: Item[]): Item[] {
  after.forEach((it, i) => {
    const was = before[i]?.id === it.id ? before[i] : before.find((x) => x.id === it.id)
    if (was && was !== it && was.kind === 'graph' && it.kind === 'graph') recordGraphEdit(was, it)
  })
  return after
}

export const useStore = create<State>((set, get) => ({
  name: 'Untitled project',
  sheets: [],
  items: [],
  layouts: [],
  plates: [],
  plateLayouts: [],
  styles: [],
  defaultStyle: null,
  multi: [],
  agentBusy: false,
  ui: { assistant: false, aiSettings: false, claudeConnect: false, palette: false, newTable: null, tableType: null, aiImport: null, help: null },
  setUi: (patch) => set((s) => ({ ui: { ...s.ui, ...patch } })),
  catalog: null,
  catalogError: null,
  selection: { kind: 'welcome' },
  toasts: [],
  dark: false,
  defaultEngine: 'matplotlib',
  styleClipboard: null,
  past: [],
  future: [],

  loadCatalog: async () => {
    try {
      const catalog = await api.catalog()
      setDesktop(catalog.desktop)
      set({ catalog, catalogError: null })
    } catch (e) {
      set({ catalogError: 'Could not reach the Analysis UI server. Is it running?' })
    }
  },

  select: (selection) => set({ selection }),

  toast: (text, kind = 'info') => {
    const id = uid('t')
    set((s) => ({ toasts: [...s.toasts, { id, text, kind }] }))
    setTimeout(() => get().dismissToast(id), kind === 'error' ? 7000 : 3500)
  },
  dismissToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
  setDark: (dark) => set({ dark }),
  setProjectName: (name) => set({ name }),
  projectId: uid('p'),
  icons: [],
  addIcon: (icon) => set((s) => ({ icons: [...s.icons.filter((i) => i.id !== icon.id), icon] })),
  removeIcon: (id) => set((s) => ({ icons: s.icons.filter((i) => i.id !== id) })),
  newProject: () => set({ icons: [], projectId: uid('p'), name: 'Untitled project', sheets: [], items: [], layouts: [], plates: [], multi: [], defaultStyle: null, selection: { kind: 'welcome' }, past: [], future: [] }),
  loadProject: (p) => set({
    projectId: (p as any).projectId || uid('p'),
    name: p.name || 'Untitled project',
    sheets: p.sheets ?? [],
    items: (p.items ?? []).map((it) => ({ ...it, status: it.status === 'running' ? 'idle' : it.status })),
    layouts: (p.layouts ?? []).map((l) => ({ ...l, status: l.status === 'running' ? 'idle' : l.status })),
    plates: Array.isArray(p.plates) ? p.plates : [],
    styles: [...get().styles.filter((x) => !(p.styles ?? []).some((y) => y.id === x.id)), ...(p.styles ?? [])],
    icons: (Array.isArray(p.icons) ? p.icons : []).filter(isStoredIcon),
    defaultStyle: p.defaultStyle ?? null, multi: [],
    selection: p.sheets?.length ? { kind: 'sheet', id: p.sheets[0].id } : p.plates?.length ? { kind: 'plate', id: p.plates[0].id } : { kind: 'welcome' },
    past: [], future: [],
  }),

  addBlankSheet: () => set((s) => {
    const sheet = blankSheet(uniqueName('Data 1', s.sheets.map((x) => x.name)))
    return { ...withAdded(s, [sheet]), selection: { kind: 'sheet', id: sheet.id } }
  }),

  addWireSheets: (wire) => set((s) => {
    const taken = s.sheets.map((x) => x.name)
    const added = wire.map((w) => {
      let sheet = sheetFromWire(w, taken)
      if (w.table) {
        try { sheet = structureSheet(sheet, w.table) } catch { /* shown as a general table */ }
      }
      taken.push(sheet.name)
      return sheet
    })
    if (!added.length) return {}
    return { ...withAdded(s, added), selection: { kind: 'sheet', id: added[0].id } }
  }),

  addTable: (spec) => {
    const made = createSheet(spec)
    const sheet = { ...made, name: uniqueName(made.name, get().sheets.map((x) => x.name)) }
    set((s) => ({ ...withAdded(s, [sheet]), selection: { kind: 'sheet', id: sheet.id } }))
    return sheet.id
  },
  addSheet: (from) => {
    const sheet: Sheet = { ...from, id: uid('s'), version: 1, name: uniqueName(from.name, get().sheets.map((x) => x.name)), columns: from.columns.map((c) => ({ ...c, id: uid('c') })) }
    set((s) => ({ ...withAdded(s, [sheet]), selection: { kind: 'sheet', id: sheet.id } }))
    return sheet.id
  },
  updateSheet: (sheetId, fn) => set((s) => withStructure(s, sheetId, fn)),
  pasteTable: (sheetId, col, row, block) => {
    let note: string | undefined
    set((s) => withStructure(s, sheetId, (sheet) => {
      const res = pasteIntoTable(sheet, col, row, block)
      note = res?.note
      return res?.sheet ?? null
    }))
    return note
  },

  renameSheet: (id, name) => set((s) => ({
    sheets: s.sheets.map((x) => (x.id === id ? { ...x, name: uniqueName(name, s.sheets.filter((y) => y.id !== id).map((y) => y.name)) } : x)),
  })),

  deleteSheet: (id) => set((s) => {
    const sheets = s.sheets.filter((x) => x.id !== id)
    const items = s.items.filter((it) => it.sheetId !== id)
    const gone = new Set(s.items.filter((it) => it.sheetId === id).map((it) => it.id))
    return { sheets, items, layouts: s.layouts.map((l) => ({ ...l, graphIds: l.graphIds.filter((g) => !gone.has(g)) })), selection: sheets.length ? { kind: 'sheet', id: sheets[0].id } : { kind: 'welcome' } }
  }),

  duplicateSheet: (id) => set((s) => {
    const src = s.sheets.find((x) => x.id === id)
    if (!src) return {}
    const copy: Sheet = {
      ...src, id: uid('s'), name: uniqueName(`${src.name} copy`, s.sheets.map((x) => x.name)),
      columns: src.columns.map((c) => ({ ...c, id: uid('c'), values: c.values.slice() })),
    }
    return { ...withAdded(s, [copy]), selection: { kind: 'sheet', id: copy.id } }
  }),

  editCells: (sheetId, edits) => set((s) => withSheet(s, sheetId, (sheet) => {
    if (!edits.length) return null
    const maxRow = Math.max(...edits.map((e) => e.row))
    const nrows = Math.max(sheet.nrows, maxRow + 1)
    const touched = new Set(edits.map((e) => e.col))
    const columns = sheet.columns.map((c, ci) => {
      if (!touched.has(ci) && nrows === sheet.nrows) return c
      const values = c.values.slice()
      while (values.length < nrows) values.push(null)
      for (const e of edits) if (e.col === ci) values[e.row] = e.value
      return touched.has(ci) ? retype({ ...c, values }) : { ...c, values }
    })
    return { ...sheet, columns, nrows }
  })),

  pasteBlock: (sheetId, col, row, block) => set((s) => withSheet(s, sheetId, (sheet) => {
    if (!block.length) return null
    const width = Math.max(...block.map((r) => r.length))
    const nrows = Math.max(sheet.nrows, row + block.length)
    let columns = sheet.columns.slice()
    while (columns.length < col + width) {
      columns.push(newColumn(uniqueName(columnLetter(columns.length), columns.map((c) => c.name)), nrows))
    }
    columns = columns.map((c, ci) => {
      const values = c.values.slice()
      while (values.length < nrows) values.push(null)
      if (ci < col || ci >= col + width) return { ...c, values }
      block.forEach((r, ri) => { if (ci - col < r.length) values[row + ri] = r[ci - col] })
      return retype({ ...c, values })
    })
    return { ...sheet, columns, nrows }
  })),

  addColumn: (sheetId, at) => set((s) => withStructure(s, sheetId, (sheet) => {
    // in a table with a kind a new column is a new data set
    if (isSetBased(sheet)) {
      const before = at === undefined ? -1 : dataSets(sheet).findIndex((d) => d.cols[0] >= at)
      return addDataSet(sheet, undefined, before < 0 ? undefined : before)
    }
    if (sheet.kind && sheet.kind !== 'variables') {
      const columns = sheet.columns.slice()
      const first = columns.findIndex(isValueColumn)
      columns.splice(at === undefined ? columns.length : Math.max(at, first), 0, valueColumn(nextSetName(sheet), sheet.nrows))
      return { ...sheet, columns }
    }
    const col = newColumn(uniqueName(columnLetter(sheet.columns.length), sheet.columns.map((c) => c.name)), sheet.nrows)
    const columns = sheet.columns.slice()
    columns.splice(at ?? columns.length, 0, col)
    return { ...sheet, columns }
  })),

  addWireColumns: (sheetId, cols) => set((s) => withSheet(s, sheetId, (sheet) => {
    const nrows = Math.max(sheet.nrows, ...cols.map((c) => c.values.length))
    const names = sheet.columns.map((c) => c.name)
    const pad = (v: Cell[]) => { const out = v.slice(); while (out.length < nrows) out.push(null); return out }
    const added: Column[] = cols.map((c) => {
      const name = uniqueName(c.name, names)
      names.push(name)
      return { id: uid('c'), name, type: c.type, values: pad(c.values), levels: c.levels }
    })
    return { ...sheet, nrows, columns: [...sheet.columns.map((c) => ({ ...c, values: pad(c.values) })), ...added] }
  })),

  deleteColumns: (sheetId, indexes) => set((s) => {
    const sheet = s.sheets.find((x) => x.id === sheetId)
    if (!sheet) return {}
    if (sheet.kind && sheet.kind !== 'variables') {
      // the X, time and row-title columns are part of the layout; one value column must stay
      const gone = indexes.filter((i) => sheet.columns[i] && (isValueColumn(sheet.columns[i]) || sheet.columns[i].role === 'title' && sheet.kind === 'column'))
      if (!gone.length || sheet.columns.filter(isValueColumn).length <= gone.filter((i) => isValueColumn(sheet.columns[i])).length) return {}
      return withStructure(s, sheetId, (sh) => nameColumns({ ...sh, columns: sh.columns.filter((_, i) => !gone.includes(i)) }))
    }
    let items = s.items
    for (const i of indexes) if (sheet.columns[i]) items = renameInOptions(items, s.catalog, sheetId, sheet.columns[i].name, null)
    return { ...withSheet(s, sheetId, (sh) => ({ ...sh, columns: sh.columns.filter((_, i) => !indexes.includes(i)) })), items }
  }),

  renameColumn: (sheetId, index, name) => set((s) => {
    const sheet = s.sheets.find((x) => x.id === sheetId)
    const col = sheet?.columns[index]
    if (!sheet || !col) return {}
    const next = uniqueName(name, sheet.columns.filter((_, i) => i !== index).map((c) => c.name))
    if (next === col.name) return {}
    if (sheet.kind) return withStructure(s, sheetId, (sh) => ({ ...sh, columns: sh.columns.map((c, i) => (i === index ? { ...c, name: next } : c)) }))
    return {
      ...withSheet(s, sheetId, (sh) => ({ ...sh, columns: sh.columns.map((c, i) => (i === index ? { ...c, name: next } : c)) })),
      items: renameInOptions(s.items, s.catalog, sheetId, col.name, next),
    }
  }),

  setColumnType: (sheetId, index, type) => set((s) => withSheet(s, sheetId, (sheet) => ({
    ...sheet,
    columns: sheet.columns.map((c, i) => {
      if (i !== index) return c
      // numbers typed as text become real numbers again when switching to continuous
      const values = type === 'continuous'
        ? c.values.map((v) => (typeof v === 'string' && v.trim() !== '' && Number.isFinite(Number(v)) ? Number(v) : v))
        : c.values
      return { ...c, type, values, typeLocked: true }
    }),
  }))),

  setColumnLevels: (sheetId, index, levels) => set((s) => withSheet(s, sheetId, (sheet) => ({
    ...sheet, columns: sheet.columns.map((c, i) => (i === index ? { ...c, levels } : c)),
  }))),

  moveColumn: (sheetId, from, to) => set((s) => withSheet(s, sheetId, (sheet) => {
    if (from === to) return null
    // data sets are moved as a whole (tableOps); the X and title columns stay in front
    if (isSetBased(sheet) || (sheet.kind && sheet.kind !== 'variables' && (!isValueColumn(sheet.columns[from]) || !isValueColumn(sheet.columns[to])))) return null
    const columns = sheet.columns.slice()
    const [c] = columns.splice(from, 1)
    columns.splice(to, 0, c)
    return { ...sheet, columns }
  })),

  addRows: (sheetId, count, at) => set((s) => withSheet(s, sheetId, (sheet) => ({
    ...sheet, nrows: sheet.nrows + count,
    columns: sheet.columns.map((c) => {
      const values = c.values.slice()
      values.splice(at ?? values.length, 0, ...new Array(count).fill(null))
      const excluded = at === undefined ? c.excluded : c.excluded?.map((r) => (r >= at ? r + count : r))
      return { ...c, values, excluded }
    }),
  }), at !== undefined)),

  deleteRows: (sheetId, rows) => set((s) => withSheet(s, sheetId, (sheet) => {
    const drop = new Set(rows)
    return {
      ...sheet, nrows: Math.max(1, sheet.nrows - drop.size),
      columns: sheet.columns.map((c) => {
        const values = c.values.filter((_, i) => !drop.has(i))
        if (!values.length) values.push(null)
        const excluded = c.excluded?.filter((r) => !drop.has(r)).map((r) => r - rows.filter((d) => d < r).length)
        return { ...c, values, excluded: excluded?.length ? excluded : undefined }
      }),
    }
  })),

  sortRows: (sheetId, col, descending) => set((s) => withSheet(s, sheetId, (sheet) => {
    const key = sheet.columns[col]
    if (!key) return null
    const order = Array.from({ length: sheet.nrows }, (_, i) => i)
    order.sort((a, b) => {
      const x = key.values[a], y = key.values[b]
      if (isBlank(x) && isBlank(y)) return a - b
      if (isBlank(x)) return 1
      if (isBlank(y)) return -1
      const cmp = typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y), undefined, { numeric: true })
      return (descending ? -cmp : cmp) || a - b
    })
    return {
      ...sheet,
      columns: sheet.columns.map((c) => {
        const was = new Set(c.excluded ?? [])
        const excluded = was.size ? order.map((old, i) => (was.has(old) ? i : -1)).filter((i) => i >= 0) : undefined
        return { ...c, values: order.map((i) => c.values[i] ?? null), excluded: excluded?.length ? excluded : undefined }
      }),
    }
  })),

  toggleExcluded: (sheetId, cells) => set((s) => withSheet(s, sheetId, (sheet) => {
    const filled = cells.filter((c) => !isBlank(sheet.columns[c.col]?.values[c.row]))
    if (!filled.length) return null
    // if every chosen value is already excluded, include them again; otherwise exclude them all
    const allOut = filled.every((c) => sheet.columns[c.col].excluded?.includes(c.row))
    return {
      ...sheet,
      columns: sheet.columns.map((col, ci) => {
        const rows = filled.filter((c) => c.col === ci).map((c) => c.row)
        if (!rows.length) return col
        const set = new Set(col.excluded ?? [])
        rows.forEach((r) => (allOut ? set.delete(r) : set.add(r)))
        return { ...col, excluded: set.size ? [...set].sort((a, b) => a - b) : undefined }
      }),
    }
  })),
  clearExcluded: (sheetId) => set((s) => withSheet(s, sheetId, (sheet) => ({ ...sheet, columns: sheet.columns.map((c) => ({ ...c, excluded: undefined })) }))),

  applyItemToSheet: (id, sheetId) => set((s) => {
    const it = s.items.find((x) => x.id === id)
    const sheet = s.sheets.find((x) => x.id === sheetId)
    if (!it || !sheet) return {}
    const schema = it.kind === 'analysis' ? s.catalog?.analyses.find((a) => a.id === it.analysisId)?.options : s.catalog?.graphs.find((g) => g.id === it.graphType)?.options
    const names = new Set(sheet.columns.map((c) => c.name))
    let options = JSON.parse(JSON.stringify(it.options))
    const def = defOf(s.catalog, it)
    const columns = def ? new Set(analysisView(sheet, def.id).columns.map((c) => c.name)) : names
    for (const o of schema ?? []) {
      if (o.type === 'variable' && options[o.name] && !columns.has(options[o.name])) options[o.name] = null
      if (o.type === 'variables' && Array.isArray(options[o.name])) options[o.name] = options[o.name].filter((n: string) => columns.has(n))
    }
    // a table with another layout: give the roles that no longer fit afresh
    if (def && sheet.kind) {
      const stale = isSummary(sheet) || def.options.some((o) => (o.type === 'variable' && o.required && !options[o.name]) || (o.type === 'variables' && (options[o.name]?.length ?? 0) < (o.min ?? 0)))
      if (stale) options = refill({ ...it, options } as Item, def, sheet).options
    }
    const copy = { ...it, id: uid(it.kind === 'analysis' ? 'a' : 'g'), sheetId, options, status: 'idle', results: undefined, svg: undefined, figure: undefined, meta: undefined, ranKey: undefined, message: undefined,
      name: uniqueName(`${it.name} — ${sheet.name}`, s.items.map((i) => i.name)) } as unknown as Item
    return { items: [...s.items, copy], selection: { kind: copy.kind, id: copy.id } as Selection }
  }),

  undo: () => set((s) => {
    if (!s.past.length) return {}
    const prev = s.past[s.past.length - 1]
    // bump versions so dependent results refresh
    const sheets = prev.map((p) => ({ ...p, version: (s.sheets.find((x) => x.id === p.id)?.version ?? p.version) + 1 }))
    return { sheets, items: followSheets(s, sheets), past: s.past.slice(0, -1), future: [s.sheets, ...s.future].slice(0, MAX_UNDO) }
  }),
  redo: () => set((s) => {
    if (!s.future.length) return {}
    const next = s.future[0]
    const sheets = next.map((p) => ({ ...p, version: (s.sheets.find((x) => x.id === p.id)?.version ?? p.version) + 1 }))
    return { sheets, items: followSheets(s, sheets), future: s.future.slice(1), past: [...s.past, s.sheets] }
  }),

  addAnalysis: (sheetId, analysisId, only) => {
   let created: string | null = null
   set((s) => {
    const def = s.catalog?.analyses.find((a) => a.id === analysisId)
    const sheet = s.sheets.find((x) => x.id === sheetId)
    if (!def) return {}
    // "only": restrict the automatic column assignment to the columns the user selected
    const options = sheet ? autofillFor(def, sheet, only) : defaultsOf(def.options)
    const item: AnalysisItem = {
      id: uid('a'), kind: 'analysis', sheetId, analysisId, options, status: 'idle',
      name: uniqueName(def.name, s.items.map((i) => i.name)),
    }
    created = item.id
    return { items: [...s.items, item], selection: { kind: 'analysis', id: item.id } }
   })
   return created
  },

  addGraph: (sheetId, graphType, given, only) => {
   let created: string | null = null
   set((s) => {
    const def = s.catalog?.graphs.find((g) => g.id === graphType)
    const sheet = s.sheets.find((x) => x.id === sheetId)
    if (!def) return {}
    let options: Record<string, any>
    if (given && Object.keys(given).length) {
      options = { ...defaultsOf(def.options) }
      for (const [k, v] of Object.entries(given)) if (v !== null && v !== undefined && def.options.some((o) => o.name === k)) options[k] = v
    } else {
      options = sheet ? autofillFor(def, sheet, only) : defaultsOf(def.options)
    }
    const item: GraphItem = {
      id: uid('g'), kind: 'graph', sheetId, graphType, engine: s.defaultEngine, options, status: 'idle',
      name: uniqueName(def.name, s.items.map((i) => i.name)),
    }
    // new graphs take the project's default style so that figures look alike
    const style = s.defaultStyle ? get().allStyles().find((x) => x.id === s.defaultStyle) : undefined
    if (style) item.options = mergeStyle(item.options, style.options, def.options)
    created = item.id
    return { items: [...s.items, item], selection: { kind: 'graph', id: item.id } }
   })
   return created
  },

  patchItem: (id, patch) => set((s) => {
    const next: Partial<State> = { items: s.items.map((it) => (it.id === id ? ({ ...it, ...patch } as Item) : it)) }
    if ('engine' in patch && patch.engine) next.defaultEngine = patch.engine as any
    return next
  }),

  setOptions: (id, patch) => set((s) => ({
    items: remembered(s.items, s.items.map((it) => (it.id === id ? ({ ...it, options: { ...it.options, ...patch } } as Item) : it))),
  })),
  undoGraph: (id) => set((s) => {
    const it = s.items.find((x) => x.id === id)
    const next = it?.kind === 'graph' ? stepGraph(it, 'undo') : null
    return next ? { items: s.items.map((x) => (x.id === id ? next : x)) } : {}
  }),
  redoGraph: (id) => set((s) => {
    const it = s.items.find((x) => x.id === id)
    const next = it?.kind === 'graph' ? stepGraph(it, 'redo') : null
    return next ? { items: s.items.map((x) => (x.id === id ? next : x)) } : {}
  }),

  resetOptions: (id) => set((s) => ({
    items: remembered(s.items, s.items.map((it) => {
      if (it.id !== id) return it
      const sheet = s.sheets.find((x) => x.id === it.sheetId)
      const schema = it.kind === 'analysis'
        ? s.catalog?.analyses.find((a) => a.id === it.analysisId)?.options
        : s.catalog?.graphs.find((g) => g.id === it.graphType)?.options
      if (!schema) return it
      // keep the data roles, reset everything else
      const fresh = defaultsOf(schema)
      for (const o of schema) if (o.type === 'variable' || o.type === 'variables' || o.name === 'layout') fresh[o.name] = it.options[o.name]
      return { ...it, options: sheet ? fresh : fresh } as Item
    })),
  })),

  renameItem: (id, name) => set((s) => ({ items: s.items.map((it) => (it.id === id ? ({ ...it, name: name.trim() || it.name } as Item) : it)) })),

  addLayout: (graphIds, patch) => {
    const s = get()
    const ids = graphIds ?? s.items.filter((i) => i.kind === 'graph').slice(0, 4).map((i) => i.id)
    const layout: LayoutItem = {
      id: uid('l'), name: uniqueName('Figure 1', s.layouts.map((l) => l.name)), graphIds: ids,
      cols: ids.length === 1 ? 1 : 2, width: 7, panelHeight: 2.8, gap: 0.15, labels: 'A', labelSize: 14, status: 'idle',
      template: 'grid', title: '', ...patch,
    }
    set({ layouts: [...s.layouts, layout], selection: { kind: 'layout', id: layout.id } })
    return layout.id
  },

  allStyles: () => [...(get().catalog?.stylesets ?? []).map((x) => ({ ...x, builtin: true })), ...get().styles],
  applyStyle: (styleId, graphIds) => {
    const s = get()
    const style = s.allStyles().find((x) => x.id === styleId || x.label.toLowerCase() === styleId.toLowerCase())
    if (!style) return 0
    let n = 0
    const before = s.items
    set({
      items: remembered(before, s.items.map((it) => {
        if (it.kind !== 'graph' || (graphIds && !graphIds.includes(it.id))) return it
        const def = s.catalog?.graphs.find((g) => g.id === it.graphType)
        if (!def) return it
        n++
        return { ...it, options: mergeStyle(it.options, style.options, def.options) }
      })),
    })
    return n
  },
  saveStyle: (name, graphId) => {
    const s = get()
    const it = s.items.find((x) => x.id === graphId)
    const def = it?.kind === 'graph' ? s.catalog?.graphs.find((g) => g.id === it.graphType) : undefined
    if (!it || !def) return null
    const options: Record<string, any> = {}
    for (const o of def.options) if (isStyleOption(o)) options[o.name] = it.options[o.name]
    const style: StyleSet = { id: uid('st'), label: name.trim() || 'My style', options }
    set({ styles: [...s.styles, style] })
    return style
  },
  deleteStyle: (id) => set((s) => ({ styles: s.styles.filter((x) => x.id !== id), defaultStyle: s.defaultStyle === id ? null : s.defaultStyle })),
  setDefaultStyle: (id) => set({ defaultStyle: id }),
  setMulti: (multi) => set({ multi }),
  deleteItems: (ids) => set((s) => {
    const gone = new Set(ids)
    const sel = s.selection
    const selGone = (sel.kind === 'analysis' || sel.kind === 'graph') && gone.has(sel.id)
    return {
      items: s.items.filter((x) => !gone.has(x.id)), multi: [],
      layouts: s.layouts.map((l) => ({ ...l, graphIds: l.graphIds.filter((g) => !gone.has(g)) })),
      selection: selGone ? (s.sheets.length ? { kind: 'sheet', id: s.sheets[0].id } : { kind: 'welcome' }) : sel,
    }
  }),
  patchLayout: (id, patch) => set((s) => ({ layouts: s.layouts.map((l) => (l.id === id ? { ...l, ...patch } : l)) })),
  deleteLayout: (id) => set((s) => ({
    layouts: s.layouts.filter((l) => l.id !== id),
    selection: s.selection.kind === 'layout' && s.selection.id === id ? (s.sheets.length ? { kind: 'sheet', id: s.sheets[0].id } : { kind: 'welcome' }) : s.selection,
  })),

  deleteItem: (id) => set((s) => {
    const it = s.items.find((x) => x.id === id)
    const selected = (s.selection.kind === 'analysis' || s.selection.kind === 'graph') && s.selection.id === id
    return {
      items: s.items.filter((x) => x.id !== id),
      layouts: s.layouts.map((l) => (l.graphIds.includes(id) ? { ...l, graphIds: l.graphIds.filter((g) => g !== id) } : l)),
      selection: selected && it ? (s.sheets.some((x) => x.id === it.sheetId) ? { kind: 'sheet', id: it.sheetId } : { kind: 'welcome' }) : s.selection,
    }
  }),

  duplicateItem: (id) => set((s) => {
    const it = s.items.find((x) => x.id === id)
    if (!it) return {}
    const copy = { ...it, id: uid(it.kind === 'analysis' ? 'a' : 'g'), name: uniqueName(`${it.name} copy`, s.items.map((i) => i.name)), options: JSON.parse(JSON.stringify(it.options)) } as Item
    const idx = s.items.findIndex((x) => x.id === id)
    const items = s.items.slice()
    items.splice(idx + 1, 0, copy)
    return { items, selection: { kind: copy.kind, id: copy.id } as Selection }
  }),

  changeGraphType: (id, graphType) => set((s) => {
    const it = s.items.find((x) => x.id === id)
    const next = s.catalog?.graphs.find((g) => g.id === graphType)
    if (!it || it.kind !== 'graph' || !next) return {}
    const prev = s.catalog?.graphs.find((g) => g.id === it.graphType)
    let options = prev ? migrateOptions(it.options, next.options, prev.options) : defaultsOf(next.options)
    const sheet = s.sheets.find((x) => x.id === it.sheetId)
    if (sheet?.kind) {
      // another graph of the same data may need other roles (e.g. labels and values for a pie)
      const fresh = autofillFor(next, sheet)
      const columns = new Set(analysisView(sheet, next.id).columns.map((c) => c.name))
      for (const o of next.options) {
        const v = options[o.name]
        const empty = o.type === 'variable' ? !v || !columns.has(v) : o.type === 'variables' ? !v?.length || !v.every((n: string) => columns.has(n)) : false
        if (empty || (['layout', 'pie_data', 'error_type'].includes(o.name) && (isSummary(sheet) || o.name === 'pie_data'))) options = { ...options, [o.name]: fresh[o.name] }
      }
    }
    const autoNamed = prev && it.name.startsWith(prev.name)
    return {
      items: remembered(s.items, s.items.map((x) => (x.id === id ? ({ ...it, graphType, options, name: autoNamed ? uniqueName(next.name, s.items.filter((i) => i.id !== id).map((i) => i.name)) : it.name } as Item) : x))),
    }
  }),

  copyStyle: (id) => {
    const s = get()
    const it = s.items.find((x) => x.id === id)
    const def = it?.kind === 'graph' ? s.catalog?.graphs.find((g) => g.id === it.graphType) : undefined
    if (!it || it.kind !== 'graph' || !def) return
    const options: Record<string, any> = {}
    const skip = new Set(['title', 'subtitle', 'caption', 'x_label', 'y_label', 'legend_title', 'group_colors',
      'x_min', 'x_max', 'y_min', 'y_max', 'x_tick_step', 'y_tick_step', 'hlines', 'vlines', ...SERIES_DATA_OPTIONS])
    for (const o of def.options) {
      if (o.section === 'Data' || o.section === 'Significance' || o.type === 'variable' || o.type === 'variables' || skip.has(o.name)) continue
      options[o.name] = it.options[o.name]
    }
    // individual looks of data sets travel by their order, never by name
    set({ styleClipboard: { options, engine: it.engine, series: looksByOrder(it.options, it.meta?.series) } })
    s.toast('Style copied — open another graph and choose “Paste style”.')
  },

  pasteStyle: (id) => set((s) => {
    const clip = s.styleClipboard
    const it = s.items.find((x) => x.id === id)
    const def = it?.kind === 'graph' ? s.catalog?.graphs.find((g) => g.id === it.graphType) : undefined
    if (!clip || !it || it.kind !== 'graph' || !def) return {}
    let options = { ...it.options }
    for (const o of def.options) {
      const v = clip.options[o.name]
      if (v === undefined) continue
      if (o.type === 'choice' && !o.choices?.some((c) => c.value === v)) continue
      options[o.name] = v
    }
    if (def.options.some((o) => o.name === 'series_styles')) {
      if ('palette' in clip.options) options = withoutSeriesColors(options)
      options = applyLooks(options, it.meta?.series, clip.series)
    }
    return { items: remembered(s.items, s.items.map((x) => (x.id === id ? ({ ...it, options, engine: clip.engine } as Item) : x))) }
  }),
}))

// ---------------------------------------------------------------- persistence
const DB = 'analysis-ui'
const STORE = 'kv'

function idb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1)
    req.onupgradeneeded = () => req.result.createObjectStore(STORE)
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
  })
}

async function idbSet(key: string, value: unknown) {
  const db = await idb()
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite')
    tx.objectStore(STORE).put(value, key)
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error)
  })
  db.close()
}

async function idbGet<T>(key: string): Promise<T | undefined> {
  const db = await idb()
  const out = await new Promise<T | undefined>((resolve, reject) => {
    const req = db.transaction(STORE).objectStore(STORE).get(key)
    req.onsuccess = () => resolve(req.result as T | undefined)
    req.onerror = () => reject(req.error)
  })
  db.close()
  return out
}

async function idbDel(key: string) {
  const db = await idb()
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite')
    tx.objectStore(STORE).delete(key)
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error)
  })
  db.close()
}

// ---- recent projects: every project worked on in this browser is kept (without computed output) so that
// starting a new one or opening a file never loses the previous one
export interface RecentProject { id: string; name: string; savedAt: number; tables: number; analyses: number; graphs: number }
const MAX_RECENT = 12

export async function listRecent(): Promise<RecentProject[]> {
  try { return (await idbGet<RecentProject[]>('recent')) ?? [] } catch { return [] }
}

async function rememberProject() {
  const s = useStore.getState()
  if (!s.sheets.some((sh) => sh.columns.some((c) => c.values.some((v) => v !== null && v !== '')))) return     // nothing worth keeping yet
  const entry: RecentProject = { id: s.projectId, name: s.name, savedAt: Date.now(), tables: s.sheets.length,
    analyses: s.items.filter((i) => i.kind === 'analysis').length, graphs: s.items.filter((i) => i.kind === 'graph').length }
  const list = [entry, ...(await listRecent()).filter((r) => r.id !== entry.id)]
  await idbSet(`project:${entry.id}`, projectSnapshot(false))
  for (const old of list.slice(MAX_RECENT)) await idbDel(`project:${old.id}`)
  await idbSet('recent', list.slice(0, MAX_RECENT))
}

export async function openRecent(id: string): Promise<boolean> {
  const p = await idbGet<any>(`project:${id}`)
  if (!p) return false
  useStore.getState().loadProject(p)
  return true
}

export async function forgetRecent(id: string) {
  await idbDel(`project:${id}`)
  await idbSet('recent', (await listRecent()).filter((r) => r.id !== id))
}

export function projectSnapshot(includeOutputs = true): Project & { format: string; version: number } {
  const s = useStore.getState()
  return {
    format: 'analysis-ui-project', version: 1, projectId: s.projectId, name: s.name, sheets: s.sheets,
    layouts: s.layouts.map((l) => (includeOutputs ? l : { ...l, svg: undefined, ranKey: undefined, status: 'idle' as const })),
    plates: s.plates, styles: s.styles, defaultStyle: s.defaultStyle, icons: s.icons,
    items: includeOutputs ? s.items : s.items.map((it) => {
      const { ...rest } = it as any
      delete rest.results; delete rest.svg; delete rest.figure; delete rest.meta; delete rest.ranKey
      return { ...rest, status: 'idle' }
    }),
  }
}

export async function restoreSession() {
  try {
    const saved = await idbGet<any>('session')
    if (saved?.sheets?.length || saved?.layouts?.length || saved?.plates?.length) {       // a figure of images alone is a project too
      useStore.getState().loadProject(saved)
      if (saved.selection) useStore.setState({ selection: saved.selection })
    }
    // the style library is shared by all projects in this browser
    const lib = await idbGet<StyleSet[]>('styles')
    if (lib?.length) useStore.setState((st) => ({ styles: [...lib.filter((x) => !st.styles.some((y) => y.id === x.id)), ...st.styles] }))
    const plateLayouts = await idbGet<SavedPlateLayout[]>('plateLayouts')
    if (plateLayouts?.length) useStore.setState({ plateLayouts })
    const prefs = await idbGet<any>('prefs')
    if (prefs) useStore.setState({ dark: !!prefs.dark, defaultEngine: prefs.defaultEngine ?? 'matplotlib' })
    else if (window.matchMedia?.('(prefers-color-scheme: dark)').matches) useStore.setState({ dark: true })
  } catch { /* a fresh start is fine */ }
  let timer: number | undefined
  useStore.subscribe((s, prev) => {
    if (s.dark !== prev.dark || s.defaultEngine !== prev.defaultEngine) {
      idbSet('prefs', { dark: s.dark, defaultEngine: s.defaultEngine }).catch(() => {})
    }
    if (s.styles !== prev.styles) idbSet('styles', s.styles).catch(() => {})
    if (s.plateLayouts !== prev.plateLayouts) idbSet('plateLayouts', s.plateLayouts).catch(() => {})
    if (s.sheets === prev.sheets && s.items === prev.items && s.layouts === prev.layouts && s.plates === prev.plates && s.name === prev.name && s.selection === prev.selection && s.styles === prev.styles && s.defaultStyle === prev.defaultStyle && s.icons === prev.icons) return
    window.clearTimeout(timer)
    timer = window.setTimeout(() => {
      idbSet('session', { ...projectSnapshot(true), selection: useStore.getState().selection }).catch(() => {})
      rememberProject().catch(() => {})
    }, 800)
  })
}

// Handy for debugging and automated UI tests.
;(window as any).__aui = useStore
