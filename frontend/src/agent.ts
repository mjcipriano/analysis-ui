/**
 * The action vocabulary used to drive the app (docs/agent-actions.md). Both
 * the built-in assistant and the MCP bridge call executeAction().
 */
import { api } from './api'
import { defaultsOf, inferType, isBlank, levelsOf, sheetFromWire, toWire, uniqueName } from './data'
import { addSchematic, templateElements } from './components/NewSchematic'
import { commitElements } from './elements'
import { layoutPanels, notesSpec, panelLetters } from './figure'
import { fmtCell, uid } from './format'
import { graphForAnalysis } from './graphFor'
import { plotlyImage } from './plotlyImage'
import { graphSpec, runItemNow, wireForItem } from './runner'
import { useStore } from './store'
import { allowsSummary, analysisView, createSheet, dataSets, isSetBased, isValueColumn, KIND_ORDER, structureSheet } from './tables'
import { removeDataSet, renameDataSet } from './tableOps'
import { unsupported } from './wiring'
import type { AnalysisItem, Cell, ColRole, ColType, EntryFormat, GraphItem, LayoutItem, Results, Sheet, TableKind, WireColumn, WireSheet } from './types'

const S = () => useStore.getState()

class ActionError extends Error {}
const fail = (msg: string): never => { throw new ActionError(msg) }

function findSheet(ref: unknown): Sheet {
  const s = S()
  const r = String(ref ?? '').trim()
  if (!r && s.sheets.length === 1) return s.sheets[0]
  const hit = s.sheets.find((x) => x.id === r) ?? s.sheets.find((x) => x.name.toLowerCase() === r.toLowerCase())
  return hit ?? fail(r ? `There is no table “${r}”. Tables: ${s.sheets.map((x) => x.name).join(', ') || '(none)'}.` : 'Say which table to use.')
}

function findItem(ref: unknown) {
  const s = S()
  const r = String(ref ?? '').trim()
  const hit = s.items.find((x) => x.id === r) ?? s.items.find((x) => x.name.toLowerCase() === r.toLowerCase())
  return hit ?? fail(`There is no analysis or graph “${r}”.`)
}

function findLayout(ref: unknown): LayoutItem {
  const s = S()
  const r = String(ref ?? '').trim()
  const hit = s.layouts.find((x) => x.id === r) ?? s.layouts.find((x) => x.name.toLowerCase() === r.toLowerCase())
  return hit ?? fail(`There is no figure layout “${r}”.`)
}

function normalizeColumns(cols: any): WireColumn[] {
  if (!Array.isArray(cols) || !cols.length) fail('“columns” must be a non-empty list of {name, values}.')
  return cols.map((c: any, i: number) => {
    const values: Cell[] = (Array.isArray(c?.values) ? c.values : []).map((v: any) =>
      v === null || v === undefined || v === '' ? null : typeof v === 'number' ? v : typeof v === 'boolean' ? (v ? 'TRUE' : 'FALSE')
        : (String(v).trim() !== '' && Number.isFinite(Number(v)) && c?.type !== 'nominal' && c?.type !== 'ordinal' ? Number(v) : String(v)))
    const type: ColType = ['continuous', 'nominal', 'ordinal'].includes(c?.type) ? c.type : inferType(values)
    return { name: String(c?.name ?? `Column ${i + 1}`), type, values: type === 'continuous' ? values : values.map((v) => (v === null ? null : String(v))) }
  })
}

const ROLES: ColRole[] = ['x', 'title', 'y', 'mean', 'sd', 'sem', 'n']
const ENTRIES: EntryFormat[] = ['replicates', 'mean_sd_n', 'mean_sem_n']

/** create_table with a kind: the table the arguments describe (checked), as a sheet to add or make. */
function tableSpec(args: Record<string, any>): NonNullable<WireSheet['table']> {
  const kind = String(args.kind) as TableKind
  if (!KIND_ORDER.includes(kind)) fail(`“kind” must be one of ${KIND_ORDER.join(', ')}.`)
  const entry = (args.entry ?? 'replicates') as EntryFormat
  if (!ENTRIES.includes(entry)) fail(`“entry” must be one of ${ENTRIES.join(', ')}.`)
  if (entry !== 'replicates' && !allowsSummary(kind)) fail('Only column, grouped and xy tables take mean, SD or SEM, and N.')
  return { kind, entry, paired: !!args.paired, rowFactor: args.row_factor ? String(args.row_factor) : undefined,
    colFactor: args.column_factor ? String(args.column_factor) : undefined, yTitle: args.y_title ? String(args.y_title) : undefined }
}

function createKindTable(args: Record<string, any>) {
  const spec = tableSpec(args)
  const name = String(args.name || '')
  if (args.columns === undefined) {
    const id = S().addTable({ ...spec, name, replicates: Number(args.replicates) || undefined, sets: Array.isArray(args.data_sets) ? args.data_sets.map(String) : undefined })
    return S().sheets.find((x) => x.id === id)!
  }
  const columns = normalizeColumns(args.columns)
  if (spec.kind === 'column' && spec.entry !== 'replicates' && columns.some((c) => c.values.slice(1).some((v) => !isBlank(v)))) {
    fail('A column table of means has one row: give each “Group – Mean”, “Group – SD” and “Group – N” column a single value.')
  }
  const info = (args.columns as any[]).map((c) => {
    if (c?.role !== undefined && !ROLES.includes(c.role)) fail(`Column “${c.name}”: role must be one of ${ROLES.join(', ')}.`)
    return { role: c?.role as ColRole | undefined, set: c?.set !== undefined ? String(c.set) : undefined, subName: c?.subgroup !== undefined ? String(c.subgroup) : undefined }
  })
  const table = { ...spec, ...(info.some((i) => i.role || i.set || i.subName) ? { columns: info } : {}) }
  let made: Sheet
  try { made = structureSheet(sheetFromWire({ name: name || 'Data', columns }), table) }
  catch (e: any) { return fail(e?.message ?? 'These columns do not fit that kind of table.') }
  const text = made!.columns.find((c) => isValueColumn(c) && spec.kind !== 'variables' && c.values.some((v) => typeof v === 'string' && v !== ''))
  if (text) fail(`Column “${text.name}” has text, but in a ${spec.kind} table it holds numbers. ${spec.kind === 'survival' ? 'A survival table has a time column, then one column of 1 (event) / 0 (censored) codes per group.' : 'See the layout of each kind in the tool description.'}`)
  S().addWireSheets([{ name: name || 'Data', columns, table }])
  return S().sheets[S().sheets.length - 1]
}

function tableInfo(sh: Sheet) {
  const rows = sh.columns.reduce((n, c) => Math.max(n, c.values.reduce<number>((m, v, i) => (isBlank(v) ? m : i + 1), 0)), 0)
  // for a table with a kind: the columns that analyses and graphs see
  const view = analysisView(sh)
  return {
    id: sh.id, name: sh.name, rows,
    ...(sh.kind ? {
      kind: sh.kind, ...(sh.entry ? { entry: sh.entry } : {}), ...(sh.paired ? { paired: true } : {}),
      ...(sh.kind === 'grouped' ? { row_factor: sh.rowFactor, column_factor: sh.colFactor } : {}),
      ...(sh.kind === 'xy' ? { y_title: sh.yTitle } : {}),
      ...(isSetBased(sh) ? { data_sets: dataSets(sh).map((d) => d.name) } : {}),
    } : {}),
    columns: view.columns.filter((c) => c.values.some((v) => !isBlank(v))).map((c) => {
      const out: any = { name: c.name, type: c.type }
      if (c.type !== 'continuous') { const l = levelsOf(c); if (l.length <= 12) out.levels = l; else out.n_levels = l.length }
      return out
    }),
  }
}

/** Result tables and conclusions as compact plain text (for language models). */
export function resultsToText(results: Results | undefined, limit = 6000): string {
  if (!results) return ''
  const out: string[] = []
  for (const el of results.elements) {
    if (el.type === 'heading') out.push(`\n## ${el.text}`)
    else if (el.type === 'text') out.push(`${el.kind === 'summary' ? 'CONCLUSION: ' : el.kind === 'warning' ? 'WARNING: ' : ''}${el.title ? el.title + ': ' : ''}${el.content}`)
    else if (el.type === 'plot') out.push(`[plot: ${el.title}]`)
    else if (el.type === 'table') {
      out.push(`\n${el.title}`)
      out.push(el.columns.map((c) => c.label).join(' | '))
      for (const r of el.rows.slice(0, 40)) out.push(el.columns.map((c) => fmtCell(r[c.key], c.format)).join(' | '))
      if (el.rows.length > 40) out.push(`… ${el.rows.length - 40} more rows`)
      for (const f of el.footnotes) out.push(`  note: ${f}`)
    }
  }
  for (const w of results.warnings ?? []) out.push(`WARNING: ${w}`)
  const text = out.join('\n').trim()
  return text.length > limit ? text.slice(0, limit) + '\n… (truncated)' : text
}

async function settle(id: string) {
  await runItemNow(id)
  const it = S().items.find((x) => x.id === id)
  if (!it) return fail('The item disappeared.')
  const out: any = { id: it.id, name: it.name, kind: it.kind, status: it.status === 'running' || it.status === 'idle' ? 'ok' : it.status }
  if (it.message) out.message = it.message
  if (it.kind === 'analysis') {
    out.analysis = it.analysisId
    if (it.status === 'ok') out.results = resultsToText(it.results)
  } else {
    out.graph_type = it.graphType; out.engine = it.engine
    if (it.meta?.warnings?.length) out.warnings = it.meta.warnings
  }
  return out
}

function checkOptions(schema: { name: string }[], options: any, what: string) {
  if (options == null) return {}
  if (typeof options !== 'object' || Array.isArray(options)) fail('“options” must be an object.')
  const known = new Set(schema.map((o) => o.name))
  const unknown = Object.keys(options).filter((k) => !known.has(k))
  if (unknown.length) fail(`Unknown option(s) for ${what}: ${unknown.join(', ')}. Valid options: ${[...known].join(', ')}.`)
  return options as Record<string, any>
}

// ---- free elements of a figure (text, icons, shapes) ------------------------------------------------------
type IconSet = { categories: { id: string; name: string; icons: any[] }[]; ids: Map<string, any> }
let iconLib: Promise<IconSet> | null = null
/** The built-in icons, and the ones the user imported into this project. */
async function iconLibrary(): Promise<IconSet> {
  iconLib ??= fetch('/api/icons').then((r) => r.json()).then((d) => {
    const categories = d.categories ?? []
    return { categories, ids: new Map<string, any>(categories.flatMap((c: any) => c.icons.map((i: any) => [i.id, i]))) }
  }).catch((e) => { iconLib = null; throw e })
  const base = await iconLib, mine = S().icons
  if (!mine.length) return base
  return { categories: [{ id: 'my_icons', name: 'My icons', icons: mine }, ...base.categories], ids: new Map([...base.ids, ...mine.map((i) => [i.id, i] as [string, any])]) }
}

const COLOR = /^#[0-9a-fA-F]{6}$/
const ELEMENT_KEYS: Record<string, string[]> = {
  text: ['id', 'x', 'y', 'w', 'text', 'font', 'size', 'bold', 'italic', 'underline', 'color', 'align', 'rotation', 'background', 'border', 'opacity', 'line_spacing'],
  icon: ['id', 'x', 'y', 'w', 'icon', 'rotation', 'flip_h', 'flip_v', 'opacity', 'colors'],
  line: ['id', 'x', 'y', 'x2', 'y2', 'shape', 'head', 'tail', 'bend', 'stroke', 'width', 'dash', 'opacity', 'head_size', 'from', 'to', 'gap'],
  box: ['id', 'x', 'y', 'w', 'h', 'shape', 'rotation', 'stroke', 'width', 'dash', 'fill', 'fill_opacity', 'radius', 'opacity', 'flip_h'],
  path: ['id', 'x', 'y', 'w', 'h', 'shape', 'points', 'smooth', 'closed', 'head', 'tail', 'head_size', 'rotation', 'stroke', 'width', 'dash', 'fill', 'fill_opacity', 'opacity'],
}
/** An element without its editor-only fields and without embedded image data. */
function wireElement(e: any) {
  const { locked, group, preview, src, channels, bitDepth, valueRange, importRange, ...rest } = e
  return rest
}
/** `from` / `to` of an attached line as given (ids and panels are checked once all elements are there). */
function attachment(v: any, where: string) {
  const at = typeof v === 'string' ? { element: v } : v
  if (!at || typeof at !== 'object' || (at.element === undefined) === (at.panel === undefined)) fail(`${where} must be {"element": id} or {"panel": letter or number}, optionally with "side".`)
  const sides = ['auto', 'top', 'bottom', 'left', 'right', 'center']
  if (at.side !== undefined && !sides.includes(at.side)) fail(`${where}: side must be one of ${sides.join(', ')}.`)
  return { ...(at.element !== undefined ? { element: String(at.element) } : { panel: String(at.panel) }), ...(at.side ? { side: at.side } : {}) }
}
/** Connectors must hold on to something that exists and can be held on to. */
function checkAttachments(list: any[], l: LayoutItem) {
  const ids = new Map(list.map((e) => [e.id, e]))
  if (ids.size !== list.length) fail('Two elements have the same id.')
  const panels = l.canvas ? [] : layoutPanels(l), letters = panelLetters(panels, l.labels)
  for (const e of list) for (const key of ['from', 'to']) {
    const at = e[key]
    if (!at) continue
    if (at.element !== undefined) {
      const t = ids.get(at.element)
      if (!t) fail(`A connector is attached to “${at.element}”, but no element has this id.`)
      if (t === e || (t.kind === 'shape' && ['line', 'arrow', 'curve'].includes(t.shape))) fail(`A connector cannot be attached to a line (“${at.element}”).`)
    } else {
      const ref = String(at.panel)
      const p = panels.find((x) => x.id === ref) ?? panels.find((_, i) => letters[i] === ref) ?? panels[Number(ref) - 1]
      if (!p) fail(`There is no panel “${ref}” in this figure.`)
      at.panel = p!.id
    }
  }
}
function normalizeElement(raw: any, where: string, lib: { ids: Map<string, any> }): any {
  if (!raw || typeof raw !== 'object') fail(`${where}: an element is an object with a “kind”.`)
  const kind = String(raw.kind ?? '')
  const lines = ['line', 'arrow', 'curve'], boxes = ['rect', 'roundrect', 'ellipse', 'bracket', 'brace']
  const family = kind === 'text' ? 'text' : kind === 'icon' ? 'icon' : kind === 'shape' ? (lines.includes(raw.shape) ? 'line' : boxes.includes(raw.shape) ? 'box' : raw.shape === 'path' ? 'path' : '') : ''
  if (kind === 'image') fail(`${where}: images cannot be added through this action.`)
  if (!family) fail(`${where}: kind must be "text", "icon" or "shape" (shape: ${[...lines, ...boxes, 'path'].join(', ')}).`)
  const allowed = ELEMENT_KEYS[family]
  const unknown = Object.keys(raw).filter((k) => k !== 'kind' && !allowed.includes(k))
  if (unknown.length) fail(`${where}: unknown field(s) ${unknown.join(', ')}. Valid for this element: ${allowed.join(', ')}.`)
  const num = (k: string, lo: number, hi: number, dflt?: number) => {
    if (raw[k] === undefined || raw[k] === null) { if (dflt === undefined) fail(`${where}: “${k}” is required.`); return dflt as number }
    const v = Number(raw[k])
    if (!Number.isFinite(v) || v < lo || v > hi) fail(`${where}: “${k}” must be a number between ${lo} and ${hi}.`)
    return +v.toFixed(5)
  }
  const col = (k: string, dflt: string, empty = false) => {
    const v = raw[k] === undefined || raw[k] === null ? dflt : String(raw[k])
    if (!(COLOR.test(v) || (empty && v === ''))) fail(`${where}: “${k}” must be a colour like #1F77B4${empty ? ' or an empty string for none' : ''}.`)
    return v
  }
  const pick = <T extends string>(k: string, choices: readonly T[], dflt: T): T => { const v = (raw[k] ?? dflt) as T; if (!choices.includes(v)) fail(`${where}: “${k}” must be one of ${choices.join(', ')}.`); return v }
  if (raw.id !== undefined && !/^[A-Za-z0-9_-]{1,40}$/.test(String(raw.id))) fail(`${where}: “id” may hold letters, digits, _ and - (at most 40).`)
  // an attached end is placed from its target, so its coordinates may be left out
  const free = (k: string, lo: number, hi: number, attached: any) => (attached && raw[k] === undefined ? 0 : num(k, lo, hi))
  const whole = family === 'path' && raw.w === undefined && raw.h === undefined          // points given in figure units
  const base = { id: raw.id !== undefined ? String(raw.id) : uid('el'), x: whole ? 0 : free('x', -1, 3, family === 'line' && raw.from), y: whole ? 0 : free('y', -1, 6, family === 'line' && raw.from),
    ...(raw.opacity !== undefined ? { opacity: num('opacity', 0, 1) } : {}) }
  if (family === 'text') {
    const text = String(raw.text ?? '')
    if (!text.trim()) fail(`${where}: “text” is required.`)
    return { ...base, kind: 'text', text: text.slice(0, 4000), font: String(raw.font ?? ''), size: num('size', 3, 96, 9), bold: !!raw.bold, italic: !!raw.italic, underline: !!raw.underline,
      color: col('color', '#111111'), align: pick('align', ['left', 'center', 'right'] as const, 'left'), background: col('background', '', true), border: col('border', '', true),
      line_spacing: num('line_spacing', 0.8, 3, 1.2), ...(raw.rotation ? { rotation: num('rotation', -360, 360) } : {}), ...(raw.w ? { w: num('w', 0.02, 3) } : {}) }
  }
  if (family === 'icon') {
    const icon = lib.ids.get(String(raw.icon)) ?? fail(`${where}: unknown icon “${raw.icon}”. Use search_icons to find icon ids.`)
    const colors: Record<string, string> = {}
    for (const [slot, v] of Object.entries(raw.colors ?? {})) {
      if (!(slot in icon.colors)) fail(`${where}: icon ${icon.id} has no colour slot “${slot}”; its slots are ${Object.keys(icon.colors).join(', ')}.`)
      if (!COLOR.test(String(v))) fail(`${where}: colour for “${slot}” must look like #1F77B4.`)
      colors[slot] = String(v)
    }
    return { ...base, kind: 'icon', icon: icon.id, w: num('w', 0.005, 3, 0.1), ...(raw.rotation ? { rotation: num('rotation', -360, 360) } : {}), ...(raw.flip_h ? { flip_h: true } : {}), ...(raw.flip_v ? { flip_v: true } : {}), ...(Object.keys(colors).length ? { colors } : {}) }
  }
  const stroke = { stroke: col('stroke', '#111111'), width: num('width', 0.1, 20, 1.25), dash: pick('dash', ['solid', 'dashed', 'dotted'] as const, 'solid') }
  if (family === 'line') {
    const ends = ['none', 'triangle', 'open', 'tbar', 'circle'] as const
    return { ...base, kind: 'shape', shape: raw.shape, x2: free('x2', -1, 3, raw.to), y2: free('y2', -1, 6, raw.to), head: pick('head', ends, raw.shape === 'line' ? 'none' : 'triangle'), tail: pick('tail', ends, 'none'), bend: num('bend', -2, 2, raw.shape === 'curve' ? 0.2 : 0), ...stroke,
      ...(raw.head_size ? { head_size: num('head_size', 0, 60) } : {}), ...(raw.from ? { from: attachment(raw.from, `${where}: “from”`) } : {}), ...(raw.to ? { to: attachment(raw.to, `${where}: “to”`) } : {}), ...(raw.gap !== undefined ? { gap: num('gap', 0, 40) } : {}) }
  }
  if (family === 'path') {
    const ends = ['none', 'triangle', 'open', 'tbar', 'circle'] as const
    const pts: [number, number][] = Array.isArray(raw.points) && raw.points.length >= 2 && raw.points.length <= 2000
      ? raw.points.map((p: any) => (Array.isArray(p) && p.length === 2 && p.every((v) => Number.isFinite(Number(v)) && Math.abs(Number(v)) <= 20) ? [Number(p[0]), Number(p[1])] : fail(`${where}: each point is [x, y].`)))
      : fail(`${where}: “points” must be a list of 2 to 2000 [x, y] points.`)
    let box = { x: base.x, y: base.y, w: 0, h: 0 }, points = pts
    if (whole) {
      const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]), x = Math.min(...xs), y = Math.min(...ys)
      box = { x: +x.toFixed(5), y: +y.toFixed(5), w: +Math.max(0.002, Math.max(...xs) - x).toFixed(5), h: +Math.max(0.002, Math.max(...ys) - y).toFixed(5) }
      points = pts.map((p) => [+((p[0] - box.x) / box.w).toFixed(5), +((p[1] - box.y) / box.h).toFixed(5)])
    } else box = { ...box, w: num('w', 0.002, 3), h: num('h', 0.002, 6) }
    const closed = !!raw.closed && points.length > 2
    return { ...base, ...box, kind: 'shape', shape: 'path', points, smooth: !!raw.smooth, closed, head: pick('head', ends, 'none'), tail: pick('tail', ends, 'none'), ...stroke, fill: col('fill', '', true),
      ...(raw.head_size ? { head_size: num('head_size', 0, 60) } : {}), ...(raw.fill_opacity !== undefined ? { fill_opacity: num('fill_opacity', 0, 1) } : {}), ...(raw.rotation ? { rotation: num('rotation', -360, 360) } : {}) }
  }
  return { ...base, kind: 'shape', shape: raw.shape, w: num('w', 0.002, 3), h: num('h', 0.002, 6), ...stroke, fill: col('fill', '', true), ...(raw.fill_opacity !== undefined ? { fill_opacity: num('fill_opacity', 0, 1) } : {}),
    ...(raw.rotation ? { rotation: num('rotation', -360, 360) } : {}), ...(raw.shape === 'roundrect' ? { radius: num('radius', 0, 60, 6) } : {}), ...(raw.flip_h ? { flip_h: true } : {}) }
}
/** Position and look of a free image (its display settings are set by set_image_display). */
function updateImage(old: any, set: Record<string, any>, where: string) {
  const limits: Record<string, [number, number]> = { x: [-1, 3], y: [-1, 6], w: [0.005, 3], rotation: [-360, 360], opacity: [0, 1] }
  const out = { ...old }
  for (const [k, v] of Object.entries(set)) {
    if (k === 'flip_h' || k === 'flip_v') out[k] = !!v
    else if (limits[k]) { const n = Number(v); if (!Number.isFinite(n) || n < limits[k][0] || n > limits[k][1]) fail(`${where}: “${k}” must be between ${limits[k][0]} and ${limits[k][1]}.`); out[k] = n }
    else fail(`${where}: unknown field ${k} for an image. Valid: ${[...Object.keys(limits), 'flip_h', 'flip_v'].join(', ')} (brightness and colour: set_image_display).`)
  }
  return out
}
function figureInfo(l: LayoutItem) {
  // page height in the unit elements use (fractions of the figure width), read from the composed preview
  const m = /viewBox="0 0 ([\d.]+) ([\d.]+)"/.exec(l.svg ?? '')
  const canvas = (l as any).canvas?.height
  const height = canvas && l.width ? +(Number(canvas) / l.width).toFixed(4) : m ? +(Number(m[2]) / Number(m[1])).toFixed(4) : null
  return {
    id: l.id, name: l.name, width_in: l.width,
    panels: l.canvas ? [] : layoutPanels(l).map((p, i, all) => ({ number: i + 1, label: panelLetters(all, l.labels)[i], kind: p.kind, ...(p.kind === 'image' ? { name: p.name } : {}) })),
    page: { width: 1, height, note: 'x, y, x2, y2, w and h of elements are fractions of the figure WIDTH measured from the top-left corner; y runs from 0 to page.height.' + (height === null ? ' The height is not known until the figure has been drawn once.' : '') },
    elements: (l.elements ?? []).map((e, index) => ({ index, ...wireElement(e) })),
  }
}

export async function executeAction(action: string, args: Record<string, any> = {}): Promise<any> {
  const s = S()
  if (!s.catalog) fail('The app is still starting.')
  const catalog = s.catalog!
  switch (action) {
    case 'get_state':
      return {
        project: s.name,
        tables: s.sheets.map(tableInfo),
        analyses: s.items.filter((i): i is AnalysisItem => i.kind === 'analysis').map((i) => ({ id: i.id, name: i.name, analysis: i.analysisId, table: s.sheets.find((x) => x.id === i.sheetId)?.name, status: i.status, ...(i.message ? { message: i.message } : {}) })),
        graphs: s.items.filter((i): i is GraphItem => i.kind === 'graph').map((i) => ({ id: i.id, name: i.name, graph_type: i.graphType, engine: i.engine, table: s.sheets.find((x) => x.id === i.sheetId)?.name, status: i.status, ...(i.message ? { message: i.message } : {}) })),
        layouts: s.layouts.map((l) => ({ id: l.id, name: l.name, template: l.template ?? 'grid', graphs: l.graphIds.map((g) => s.items.find((i) => i.id === g)?.name).filter(Boolean) })),
        styles: s.allStyles().map((x) => ({ id: x.id, label: x.label, builtin: !!x.builtin })),
        default_style: s.defaultStyle,
        selection: s.selection,
      }
    case 'get_table': {
      const sh = findSheet(args.table)
      const info = tableInfo(sh)
      const max = Math.max(1, Math.min(Number(args.max_rows) || 50, 2000))
      // the rows as they are in the grid; a table with a kind also says which columns analyses see
      const cols = sh.columns.filter((c) => c.values.some((v) => !isBlank(v)))
      const { columns: seen, ...about } = info
      return { ...about, total_rows: info.rows, columns: cols.map((c) => ({ name: c.name, type: c.type })), rows: Array.from({ length: Math.min(info.rows, max) }, (_, i) => cols.map((c) => c.values[i] ?? null)),
        ...(sh.kind ? { analysis_columns: seen.map((c) => c.name) } : {}) }
    }
    case 'create_table': {
      if (args.kind) { const sh = createKindTable(args); return { id: sh.id, name: sh.name, kind: sh.kind, ...(sh.entry ? { entry: sh.entry } : {}) } }
      const columns = normalizeColumns(args.columns)
      s.addWireSheets([{ name: String(args.name || 'Data'), columns }])
      const sh = S().sheets[S().sheets.length - 1]
      return { id: sh.id, name: sh.name }
    }
    case 'import_text': {
      const res = await api.importText(String(args.text ?? ''), String(args.name || 'Pasted data'))
      if (res.status !== 'ok') return fail(res.message)
      const before = S().sheets.length
      S().addWireSheets(res.sheets)
      return { tables: S().sheets.slice(before).map((x) => ({ id: x.id, name: x.name })) }
    }
    case 'load_sample': {
      const res = await api.sample(String(args.sample ?? ''))
      if (res.status !== 'ok') return fail((res as any).message ?? 'Unknown sample.')
      const before = S().sheets.length
      S().addWireSheets(res.sheets)
      return { tables: S().sheets.slice(before).map((x) => ({ id: x.id, name: x.name })) }
    }
    case 'update_table': {
      const sh = findSheet(args.table)
      const now = () => S().sheets.find((x) => x.id === sh.id)!
      // in a table with data sets, a data set name stands for its subcolumns
      const setOf = (name: string) => (isSetBased(sh) ? dataSets(now()).find((d) => d.name === name || d.cols.some((c) => now().columns[c].name === name))?.name : undefined)
      const idx = (name: string) => {
        let i = now().columns.findIndex((c) => c.name === name)
        const d = i < 0 && isSetBased(sh) ? dataSets(now()).find((x) => x.name === name && x.cols.length === 1) : undefined
        if (d) i = d.cols[0]
        return i < 0 ? fail(`Table “${sh.name}” has no column “${name}”. Columns: ${now().columns.map((c) => c.name).join(', ')}.`) : i
      }
      if (args.name) s.renameSheet(sh.id, String(args.name))
      for (const [from, to] of Object.entries(args.rename ?? {})) {
        const set = setOf(from)
        if (set !== undefined) S().updateSheet(sh.id, (x) => renameDataSet(x, set, String(to)))
        else S().renameColumn(sh.id, idx(from), String(to))
      }
      for (const [col, type] of Object.entries(args.types ?? {})) {
        if (!['continuous', 'nominal', 'ordinal'].includes(String(type))) fail(`Unknown column type “${type}”.`)
        if (sh.kind && sh.kind !== 'variables') fail(`The column types of a ${sh.kind} table are fixed by its layout.`)
        S().setColumnType(sh.id, idx(col), type as ColType)
      }
      if (Array.isArray(args.delete_columns) && args.delete_columns.length) {
        const whole = args.delete_columns.filter((c: string) => isSetBased(sh) && dataSets(now()).some((d) => d.name === c))
        for (const set of whole) S().updateSheet(sh.id, (x) => removeDataSet(x, set))
        const rest = args.delete_columns.filter((c: string) => !whole.includes(c))
        if (rest.length) S().deleteColumns(sh.id, rest.map((c: string) => idx(c)))
      }
      if (Array.isArray(args.add_columns) && args.add_columns.length) {
        if (isSetBased(sh)) fail(`“${sh.name}” has data sets with subcolumns; columns cannot be added one by one. Create a new table with create_table instead.`)
        S().addWireColumns(sh.id, normalizeColumns(args.add_columns))
      }
      if (Array.isArray(args.set_cells) && args.set_cells.length) {
        S().editCells(sh.id, args.set_cells.map((c: any) => ({ col: idx(String(c.column)), row: Math.max(0, Number(c.row) || 0), value: c.value === '' || c.value === undefined ? null : c.value })))
      }
      return tableInfo(S().sheets.find((x) => x.id === sh.id)!)
    }
    case 'exclude_values': {
      // leave values out of every analysis and graph without deleting them (include: true puts them back)
      const sh = findSheet(args.table)
      if (!Array.isArray(args.cells) || !args.cells.length) fail('“cells” must be a non-empty list of {column, row} (row is 0-based).')
      const include = args.include === true
      const cells: { col: number; row: number }[] = []
      for (const c of args.cells) {
        const col = sh.columns.findIndex((x) => x.name === String(c?.column))
        if (col < 0) fail(`Table “${sh.name}” has no column “${c?.column}”.`)
        const row = Number(c?.row)
        if (!Number.isInteger(row) || row < 0) fail('“row” must be a 0-based row number.')
        const v = sh.columns[col].values[row]
        if (v === null || v === undefined || v === '') fail(`Row ${row} of “${c.column}” is empty.`)
        // the store toggles; only pass the cells whose state must change
        if (!!sh.columns[col].excluded?.includes(row) === include) cells.push({ col, row })
      }
      if (cells.length) s.toggleExcluded(sh.id, cells)
      const now = S().sheets.find((x) => x.id === sh.id)!
      return { table: now.name, changed: cells.length, excluded: now.columns.flatMap((c) => (c.excluded ?? []).map((row) => ({ column: c.name, row, value: c.values[row] }))) }
    }
    case 'graph_from_analysis': {
      const it = findItem(args.item)
      if (it.kind !== 'analysis') fail('“item” must be an analysis.')
      const sug = graphForAnalysis(it as AnalysisItem, s.sheets.find((x) => x.id === it.sheetId)) ?? fail(`There is no matching graph for ${(it as AnalysisItem).analysisId}; use add_graph instead.`)
      const blocked = unsupported(catalog.graphs.find((g) => g.id === sug.type)!, s.sheets.find((x) => x.id === it.sheetId))
      if (blocked) fail(blocked)
      const id = s.addGraph(it.sheetId, sug.type, sug.options) ?? fail('Could not create the graph.')
      return { ...(await settle(id)), note: `Created from “${it.name}”: ${sug.why}.` }
    }
    case 'delete_table': { const sh = findSheet(args.table); s.deleteSheet(sh.id); return { deleted: sh.name } }
    case 'add_analysis': {
      const sh = findSheet(args.table)
      const def = catalog.analyses.find((a) => a.id === args.analysis) ?? fail(`Unknown analysis “${args.analysis}”. Use the catalog to find valid ids.`)
      const options = checkOptions(def.options, args.options, `analysis ${def.id}`)
      const no = unsupported(def, sh)
      if (no) fail(no)
      const id = s.addAnalysis(sh.id, def.id) ?? fail('Could not create the analysis.')
      if (Object.keys(options).length) S().setOptions(id, options)
      if (args.name) S().renameItem(id, String(args.name))
      return settle(id)
    }
    case 'add_graph': {
      const sh = findSheet(args.table)
      const def = catalog.graphs.find((g) => g.id === args.graph_type) ?? fail(`Unknown graph type “${args.graph_type}”. Use the catalog to find valid ids.`)
      const options = checkOptions(def.options, args.options, `graph type ${def.id}`)
      const no = unsupported(def, sh)
      if (no) fail(no)
      const id = s.addGraph(sh.id, def.id) ?? fail('Could not create the graph.')
      if (args.engine) {
        if (!['matplotlib', 'ggplot2', 'plotly'].includes(args.engine)) fail('engine must be "matplotlib", "ggplot2" or "plotly".')
        if (args.engine === 'ggplot2' && !catalog.engines.r) fail('R is not installed, so the ggplot2 engine is unavailable.')
        S().patchItem(id, { engine: args.engine })
      }
      if (args.style) { if (!S().applyStyle(String(args.style), [id])) fail(`Unknown style “${args.style}”.`) }
      if (Object.keys(options).length) S().setOptions(id, options)
      if (args.name) S().renameItem(id, String(args.name))
      return settle(id)
    }
    case 'set_options': {
      const it = findItem(args.item)
      const schema = it.kind === 'analysis' ? catalog.analyses.find((a) => a.id === it.analysisId)?.options : catalog.graphs.find((g) => g.id === it.graphType)?.options
      const options = checkOptions(schema ?? [], args.options, it.name)
      if (Object.keys(options).length) s.setOptions(it.id, options)
      if (args.engine && it.kind === 'graph') S().patchItem(it.id, { engine: args.engine })
      if (args.name) S().renameItem(it.id, String(args.name))
      S().select({ kind: it.kind, id: it.id })
      return settle(it.id)
    }
    case 'get_item': {
      const it = findItem(args.item)
      const out = await settle(it.id)
      const schema = it.kind === 'analysis' ? catalog.analyses.find((a) => a.id === it.analysisId)?.options : catalog.graphs.find((g) => g.id === it.graphType)?.options
      const defaults = defaultsOf(schema ?? [])
      // only what differs from the defaults keeps the answer short
      out.options = Object.fromEntries(Object.entries(S().items.find((x) => x.id === it.id)!.options).filter(([k, v]) => JSON.stringify(v) !== JSON.stringify(defaults[k])))
      return out
    }
    case 'delete_item': { const it = findItem(args.item); s.deleteItem(it.id); return { deleted: it.name } }
    case 'list_styles':
      return { styles: s.allStyles().map((x) => ({ id: x.id, label: x.label, description: x.description ?? '', builtin: !!x.builtin })), default_style: s.defaultStyle }
    case 'apply_style': {
      const ids = Array.isArray(args.graphs) && args.graphs.length ? args.graphs.map((g: string) => findItem(g).id) : undefined
      const style = s.allStyles().find((x) => x.id === args.style || x.label.toLowerCase() === String(args.style).toLowerCase()) ?? fail(`Unknown style “${args.style}”. Styles: ${s.allStyles().map((x) => x.id).join(', ')}.`)
      const n = s.applyStyle(style.id, ids)
      if (args.set_default) S().setDefaultStyle(style.id)
      return { applied: n, style: style.id }
    }
    case 'save_style': {
      const it = findItem(args.from_graph)
      const st = s.saveStyle(String(args.name || 'My style'), it.id) ?? fail('Styles can only be saved from a graph.')
      return { id: st.id, label: st.label }
    }
    case 'create_layout':
    case 'update_layout': {
      const patch: Partial<LayoutItem> = {}
      if (Array.isArray(args.graphs)) patch.graphIds = args.graphs.map((g: string) => { const it = findItem(g); return it.kind === 'graph' ? it.id : fail(`“${it.name}” is not a graph.`) })
      if (args.template) patch.template = String(args.template)
      if (args.title !== undefined) patch.title = String(args.title)
      if (args.width) patch.width = Number(args.width)
      if (args.panel_height) patch.panelHeight = Number(args.panel_height)
      if (args.cols) patch.cols = Number(args.cols)
      if (['A', 'a', '1', 'none'].includes(args.labels)) patch.labels = args.labels
      let id: string
      if (action === 'create_layout') {
        if (!patch.graphIds?.length && !(Number(args.blank_panels) > 0)) fail('“graphs” must list at least one graph (or give blank_panels for an empty canvas to draw on).')
        id = s.addLayout(patch.graphIds ?? [], patch)
      } else {
        id = findLayout(args.layout).id
        s.patchLayout(id, patch)
      }
      if (Number(args.blank_panels) > 0) {
        // empty cells to draw a schematic on with add_figure_elements
        const cur = S().layouts.find((x) => x.id === id)!
        const n = Math.min(Math.floor(Number(args.blank_panels)), 12)
        S().patchLayout(id, { panels: [...layoutPanels(cur), ...Array.from({ length: n }, () => ({ id: uid('pb'), kind: 'blank' as const }))] })
      }
      if (args.name) S().patchLayout(id, { name: uniqueName(String(args.name), S().layouts.filter((l) => l.id !== id).map((l) => l.name)) })
      S().select({ kind: 'layout', id })
      const l = S().layouts.find((x) => x.id === id)!
      return { id, name: l.name, status: 'ok', panels: l.graphIds.length, template: l.template ?? 'grid' }
    }
    case 'create_schematic': {
      // a free canvas with no panels, to draw on with add_figure_elements; optionally from a template
      let template: any
      if (args.template) {
        const res = await api.figureTemplates(false)
        const list = res.status === 'ok' ? res.templates : fail(res.message)
        template = list.find((t) => t.id === args.template) ?? fail(`Unknown template “${args.template}”. Templates: ${list.map((t) => t.id).join(', ')}.`)
      }
      const w = Number(args.width_mm) || template?.width_mm || 183, h = Number(args.height_mm) || template?.height_mm || 100
      if (w < 20 || w > 500 || h < 20 || h > 500) fail('width_mm and height_mm must be between 20 and 500.')
      const bg = args.background === undefined || args.background === null || args.background === 'white' ? '' : String(args.background)
      if (!(bg === '' || bg === 'transparent' || COLOR.test(bg))) fail('background must be "white", "transparent" or a colour like #F8FAFC.')
      const id = addSchematic(w, h, bg, args.name ? String(args.name) : template?.name)
      if (template) S().patchLayout(id, { elements: templateElements(template) })
      S().select({ kind: 'layout', id })
      const l = S().layouts.find((x) => x.id === id)!
      return { id, name: l.name, width_mm: w, height_mm: h, page: { width: 1, height: +(h / w).toFixed(4) }, note: 'Element positions and sizes are fractions of the figure WIDTH from the top-left corner; y runs from 0 to page.height.' }
    }
    case 'search_icons': {
      const lib = await iconLibrary()
      const q = String(args.query ?? '').trim().toLowerCase()
      const words = q.split(/[^a-z0-9+]+/).filter(Boolean)
      const cat = args.category ? String(args.category).toLowerCase() : ''
      const scored: { score: number; icon: any; category: string }[] = []
      for (const c of lib.categories) {
        if (cat && !c.name.toLowerCase().includes(cat) && c.id !== cat) continue
        for (const icon of c.icons) {
          const name = icon.name.toLowerCase()
          const tokens = `${name} ${icon.id.replace(/_/g, ' ')} ${String(icon.keywords).toLowerCase()} ${c.name.toLowerCase()}`.split(/[^a-z0-9+]+/).filter(Boolean)
          // every query word must start a word of the icon (a one-letter word must match exactly: "t cell")
          const hit = (w: string) => tokens.some((t) => (w.length === 1 ? t === w : t.startsWith(w)))
          if (words.length && !words.every(hit)) continue
          const nameTokens = name.split(/[^a-z0-9+]+/)
          const inName = words.filter((w) => nameTokens.some((t: string) => (w.length === 1 ? t === w : t.startsWith(w)))).length
          scored.push({ score: !q ? 0 : (name === q ? 100 : 0) + (name.startsWith(q) ? 40 : 0) + (name.includes(q) ? 20 : 0) + inName * 5 - name.length / 100, icon, category: c.name })
        }
      }
      scored.sort((a, b) => b.score - a.score)
      const limit = Math.min(Math.max(Number(args.limit) || 20, 1), 60)
      return {
        total: scored.length, categories: lib.categories.map((c) => ({ name: c.name, icons: c.icons.length })),
        icons: scored.slice(0, limit).map(({ icon, category }) => { const [, , w, h] = icon.viewBox.split(/\s+/).map(Number); return { id: icon.id, name: icon.name, category, colors: icon.colors, height_per_width: +(h / w).toFixed(3) } }),
      }
    }
    case 'get_figure': {
      const l = findLayout(args.layout)
      return figureInfo(l)
    }
    case 'add_figure_elements': {
      const l = findLayout(args.layout)
      if (!Array.isArray(args.elements) || !args.elements.length) fail('“elements” must be a non-empty list.')
      const lib = await iconLibrary()
      const added = args.elements.map((e: any, i: number) => normalizeElement(e, `elements[${i}]`, lib))
      const all = [...(l.elements ?? []), ...added]
      if (all.length > 400) fail('A figure can hold at most 400 free elements.')
      checkAttachments(all, l)
      commitElements(l.id, all)
      S().select({ kind: 'layout', id: l.id })
      return { ...figureInfo(S().layouts.find((x) => x.id === l.id)!), added: added.length, first_index: all.length - added.length }
    }
    case 'update_figure_elements': {
      const l = findLayout(args.layout)
      const lib = await iconLibrary()
      let els = [...(l.elements ?? [])]
      const at = (i: any) => { const n = Number(i); if (!Number.isInteger(n) || n < 0 || n >= els.length) fail(`There is no element with index ${i}; the figure has ${els.length}.`); return n }
      for (const u of Array.isArray(args.updates) ? args.updates : []) {
        const i = at(u?.index)
        if (!u.set || typeof u.set !== 'object') fail('Each update needs {index, set: {…}}.')
        const old = els[i] as any
        if (old.kind === 'image') { els[i] = updateImage(old, u.set, `updates[index ${i}]`); continue }
        const merged: any = { ...wireElement(old), ...u.set }
        // new points without a box are in figure units; moving an end of an attached line lets go of it
        if (old.shape === 'path' && u.set.points && u.set.w === undefined && u.set.h === undefined) for (const k of ['x', 'y', 'w', 'h']) delete merged[k]
        if (u.set.x !== undefined || u.set.y !== undefined) { if (u.set.from === undefined) delete merged.from }
        if (u.set.x2 !== undefined || u.set.y2 !== undefined) { if (u.set.to === undefined) delete merged.to }
        const { id, locked, group } = old
        els[i] = { ...normalizeElement(merged, `updates[index ${i}]`, lib), id, ...(locked ? { locked } : {}), ...(group ? { group } : {}) }
      }
      const drop = new Set((Array.isArray(args.remove) ? args.remove : []).map(at))
      els = els.filter((_, i) => !drop.has(i))
      // connectors let go of what was removed
      const kept = new Set(els.map((e) => e.id))
      els = els.map((e: any) => { const o = { ...e }; for (const k of ['from', 'to']) if (o[k]?.element !== undefined && !kept.has(o[k].element)) delete o[k]; return o })
      checkAttachments(els, l)
      commitElements(l.id, els)
      return figureInfo(S().layouts.find((x) => x.id === l.id)!)
    }
    case 'set_image_display': {
      // brightness, levels, colour … of an image panel or a free image (non-destructive)
      const l = findLayout(args.layout)
      const panels = l.canvas ? [] : layoutPanels(l), letters = panelLetters(panels, l.labels)
      const ref = String(args.image ?? '')
      const byName = (x: any) => x.kind === 'image' && (x.id === ref || x.name.toLowerCase() === ref.toLowerCase())
      const panel: any = panels.find(byName) ?? panels.find((p, i) => p.kind === 'image' && (letters[i] === ref || String(i + 1) === ref))
      const element: any = panel ? undefined : (l.elements ?? []).find(byName) ?? (l.elements ?? []).find((e, i) => e.kind === 'image' && String(i) === ref)
      const image: any = panel ?? element ?? fail(`There is no image “${ref}” in this figure. Images: ${[...panels, ...(l.elements ?? [])].filter((x: any) => x.kind === 'image').map((x: any) => x.name).join(', ') || 'none'}.`)
      if (image.vector) fail('Display settings apply to pixel images, not to vector or PDF files.')
      const units = (bits?: number, range?: [number, number]) => { const [lo, hi] = range ?? [0, (bits ?? 8) > 8 ? 65535 : 255]; return (v: any, name: string) => { const n = Number(v); if (!Number.isFinite(n)) fail(`“${name}” must be a number.`); return Math.min(1, Math.max(0, (n - lo) / ((hi - lo) || 1))) } }
      const within = (v: any, name: string, lo: number, hi: number) => { const n = Number(v); if (!Number.isFinite(n) || n < lo || n > hi) fail(`“${name}” must be between ${lo} and ${hi}.`); return n }
      const colour = (v: any) => (v === '' || v === null ? '' : COLOR.test(String(v)) ? String(v).toUpperCase() : fail('A colour looks like #00FF00 (or "" for none).'))
      const next: any = { ...image }
      if (args.reset) { delete next.adjust }
      const set = args.settings ?? {}
      const unknown = Object.keys(set).filter((k) => !['black', 'white', 'brightness', 'contrast', 'gamma', 'invert', 'grayscale', 'color'].includes(k))
      if (unknown.length) fail(`Unknown setting(s) ${unknown.join(', ')}.`)
      if (Object.keys(set).length) {
        if (next.channels?.length) fail('This image is a colour composite: set its channels with “channels”.')
        const level = units(image.bitDepth, image.valueRange), a: any = { ...(next.adjust ?? {}) }
        if (set.black !== undefined) a.black = level(set.black, 'black')
        if (set.white !== undefined) a.white = level(set.white, 'white')
        if (set.brightness !== undefined) a.brightness = within(set.brightness, 'brightness', -1, 1)
        if (set.contrast !== undefined) a.contrast = within(set.contrast, 'contrast', 0.1, 10)
        if (set.gamma !== undefined) a.gamma = within(set.gamma, 'gamma', 0.1, 10)
        if (set.invert !== undefined) a.invert = !!set.invert
        if (set.grayscale !== undefined) a.grayscale = !!set.grayscale
        if (set.color !== undefined) a.color = colour(set.color)
        next.adjust = a
      }
      if (Array.isArray(args.channels) && args.channels.length) {
        if (!next.channels?.length) fail('This image has no channels. Channels are added by the user in the app (“Merge channels”).')
        const list = next.channels.map((c: any) => ({ ...c }))
        for (const u of args.channels) {
          const c = list[Number(u?.index)] ?? fail(`There is no channel with index ${u?.index}; the image has ${list.length}.`)
          const level = units(c.bitDepth, c.valueRange)
          if (u.black !== undefined) c.black = level(u.black, 'black')
          if (u.white !== undefined) c.white = level(u.white, 'white')
          if (u.gamma !== undefined) c.gamma = within(u.gamma, 'gamma', 0.1, 10)
          if (u.color !== undefined) c.color = colour(u.color) || '#FFFFFF'
          if (u.visible !== undefined) c.visible = !!u.visible
        }
        next.channels = list
      }
      if (panel) s.patchLayout(l.id, { panels: panels.map((p) => (p.id === panel.id ? next : p)) })
      else commitElements(l.id, (l.elements ?? []).map((e) => (e.id === element.id ? next : e)))
      S().select({ kind: 'layout', id: l.id })
      const spec = notesSpec(S().layouts.find((x) => x.id === l.id)!)
      const notes = spec ? await api.figureNotes([{ name: l.name, layout: spec }]) : null
      return {
        image: image.name, bit_depth: image.bitDepth ?? 8,
        ...(next.channels?.length ? { channels: next.channels.map((c: any, i: number) => ({ index: i, name: c.name, color: c.color, visible: c.visible !== false, bit_depth: c.bitDepth ?? 8 })) } : {}),
        applied: notes?.status === 'ok' ? notes.paragraph : '',
      }
    }
    case 'get_graph_export': {
      const it = findItem(args.item)
      if (it.kind !== 'graph') return fail(`“${it.name}” is an analysis, not a graph.`)
      const def = catalog.graphs.find((g) => g.id === it.graphType)!
      const sh = s.sheets.find((x) => x.id === it.sheetId) ?? fail('The table of this graph was deleted.')
      return { graph: graphSpec(it), columns: wireForItem(def, it.options, sh) }
    }
    case 'get_layout_export': {
      // image, text and blank panels added in the app are included (images as data URLs)
      const { buildLayout } = await import('./figure')
      return { layout: buildLayout(findLayout(args.layout), S(), 'full').spec }
    }
    case 'select': {
      const r = String(args.id ?? '')
      const sh = s.sheets.find((x) => x.id === r || x.name.toLowerCase() === r.toLowerCase())
      if (sh) { s.select({ kind: 'sheet', id: sh.id }); return { selected: sh.name } }
      const l = s.layouts.find((x) => x.id === r || x.name.toLowerCase() === r.toLowerCase())
      if (l) { s.select({ kind: 'layout', id: l.id }); return { selected: l.name } }
      const it = findItem(r)
      s.select({ kind: it.kind, id: it.id })
      return { selected: it.name }
    }
    default:
      return fail(`Unknown action “${action}”.`)
  }
}

/** Listen for actions sent by external agents (the MCP server) and run them. */
export function startAgentBridge() {
  let es: EventSource | null = null
  let quiet: number | undefined
  const connect = () => {
    es = new EventSource('/api/agent/events')
    es.onmessage = async (ev) => {
      let msg: { id: string; action: string; args: Record<string, any> }
      try { msg = JSON.parse(ev.data) } catch { return }
      const reply = (body: unknown) => fetch('/api/agent/result', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).catch(() => {})
      if (msg.action === 'render_plotly') {
        // not an agent action: the server borrows this window to make a static image of an interactive graph.
        // Handled on its own, also while an action of this window is waiting for that very export.
        try { reply({ id: msg.id, ok: true, result: { url: await plotlyImage(msg.args as any) } }) }
        catch (e: any) { reply({ id: msg.id, ok: false, error: e?.message ?? String(e) }) }
        return
      }
      useStore.setState({ agentBusy: true })
      window.clearTimeout(quiet)
      let body: any
      try { body = { id: msg.id, ok: true, result: await executeAction(msg.action, msg.args ?? {}) } }
      catch (e: any) { body = { id: msg.id, ok: false, error: e?.message ?? String(e) } }
      quiet = window.setTimeout(() => useStore.setState({ agentBusy: false }), 2500)
      reply(body)
    }
    es.onerror = () => { es?.close(); window.setTimeout(connect, 3000) }
  }
  connect()
}

export { toWire }
