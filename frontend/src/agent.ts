/**
 * The action vocabulary used to drive the app (docs/agent-actions.md). Both
 * the built-in assistant and the MCP bridge call executeAction().
 */
import { api } from './api'
import { defaultsOf, inferType, isBlank, levelsOf, toWire, uniqueName } from './data'
import { fmtCell } from './format'
import { graphForAnalysis } from './graphFor'
import { graphSpec, runItemNow, wireForItem } from './runner'
import { useStore } from './store'
import type { AnalysisItem, Cell, ColType, GraphItem, LayoutItem, Results, Sheet, WireColumn } from './types'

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

function tableInfo(sh: Sheet) {
  const rows = sh.columns.reduce((n, c) => Math.max(n, c.values.reduce<number>((m, v, i) => (isBlank(v) ? m : i + 1), 0)), 0)
  return {
    id: sh.id, name: sh.name, rows,
    columns: sh.columns.filter((c) => c.values.some((v) => !isBlank(v))).map((c) => {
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

function layoutSpec(l: LayoutItem) {
  const s = S()
  // imported lazily to avoid a cycle with the view
  const graphs = l.graphIds.map((id) => s.items.find((i) => i.id === id)).filter((g): g is GraphItem => !!g && g.kind === 'graph')
  return { graphs, l }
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
      const cols = sh.columns.filter((c) => info.columns.some((x) => x.name === c.name))
      return { id: sh.id, name: sh.name, total_rows: info.rows, columns: info.columns.map((c) => ({ name: c.name, type: c.type })), rows: Array.from({ length: Math.min(info.rows, max) }, (_, i) => cols.map((c) => c.values[i] ?? null)) }
    }
    case 'create_table': {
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
      const idx = (name: string) => { const i = S().sheets.find((x) => x.id === sh.id)!.columns.findIndex((c) => c.name === name); return i < 0 ? fail(`Table “${sh.name}” has no column “${name}”.`) : i }
      if (args.name) s.renameSheet(sh.id, String(args.name))
      for (const [from, to] of Object.entries(args.rename ?? {})) S().renameColumn(sh.id, idx(from), String(to))
      for (const [col, type] of Object.entries(args.types ?? {})) {
        if (!['continuous', 'nominal', 'ordinal'].includes(String(type))) fail(`Unknown column type “${type}”.`)
        S().setColumnType(sh.id, idx(col), type as ColType)
      }
      if (Array.isArray(args.delete_columns) && args.delete_columns.length) S().deleteColumns(sh.id, args.delete_columns.map((c: string) => idx(c)))
      if (Array.isArray(args.add_columns) && args.add_columns.length) S().addWireColumns(sh.id, normalizeColumns(args.add_columns))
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
      const sug = graphForAnalysis(it as AnalysisItem) ?? fail(`There is no matching graph for ${(it as AnalysisItem).analysisId}; use add_graph instead.`)
      const id = s.addGraph(it.sheetId, sug.type, sug.options) ?? fail('Could not create the graph.')
      return { ...(await settle(id)), note: `Created from “${it.name}”: ${sug.why}.` }
    }
    case 'delete_table': { const sh = findSheet(args.table); s.deleteSheet(sh.id); return { deleted: sh.name } }
    case 'add_analysis': {
      const sh = findSheet(args.table)
      const def = catalog.analyses.find((a) => a.id === args.analysis) ?? fail(`Unknown analysis “${args.analysis}”. Use the catalog to find valid ids.`)
      const options = checkOptions(def.options, args.options, `analysis ${def.id}`)
      const id = s.addAnalysis(sh.id, def.id) ?? fail('Could not create the analysis.')
      if (Object.keys(options).length) S().setOptions(id, options)
      if (args.name) S().renameItem(id, String(args.name))
      return settle(id)
    }
    case 'add_graph': {
      const sh = findSheet(args.table)
      const def = catalog.graphs.find((g) => g.id === args.graph_type) ?? fail(`Unknown graph type “${args.graph_type}”. Use the catalog to find valid ids.`)
      const options = checkOptions(def.options, args.options, `graph type ${def.id}`)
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
        if (!patch.graphIds?.length) fail('“graphs” must list at least one graph.')
        id = s.addLayout(patch.graphIds, patch)
      } else {
        id = findLayout(args.layout).id
        s.patchLayout(id, patch)
      }
      if (args.name) S().patchLayout(id, { name: uniqueName(String(args.name), S().layouts.filter((l) => l.id !== id).map((l) => l.name)) })
      S().select({ kind: 'layout', id })
      const l = S().layouts.find((x) => x.id === id)!
      return { id, name: l.name, status: 'ok', panels: l.graphIds.length, template: l.template ?? 'grid' }
    }
    case 'get_graph_export': {
      const it = findItem(args.item)
      if (it.kind !== 'graph') return fail(`“${it.name}” is an analysis, not a graph.`)
      const def = catalog.graphs.find((g) => g.id === it.graphType)!
      const sh = s.sheets.find((x) => x.id === it.sheetId) ?? fail('The table of this graph was deleted.')
      return { graph: graphSpec(it), columns: wireForItem(def.options, it.options, sh) }
    }
    case 'get_layout_export': {
      const { graphs, l } = layoutSpec(findLayout(args.layout))
      const { layoutCells } = await import('./layoutCells')
      const { cols, cells } = layoutCells(l.template, graphs.length, l.cols)
      return {
        layout: {
          panels: graphs.map((g, i) => {
            const def = catalog.graphs.find((d) => d.id === g.graphType)
            const sh = s.sheets.find((x) => x.id === g.sheetId)
            return { graph: graphSpec(g), data: { columns: def && sh ? wireForItem(def.options, g.options, sh) : [] }, cell: cells[i] }
          }),
          cols, width: l.width, panel_height: l.panelHeight, gap: l.gap, labels: l.labels, label_size: l.labelSize, title: l.title ?? '',
        },
      }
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
      useStore.setState({ agentBusy: true })
      window.clearTimeout(quiet)
      let body: any
      try { body = { id: msg.id, ok: true, result: await executeAction(msg.action, msg.args ?? {}) } }
      catch (e: any) { body = { id: msg.id, ok: false, error: e?.message ?? String(e) } }
      quiet = window.setTimeout(() => useStore.setState({ agentBusy: false }), 2500)
      fetch('/api/agent/result', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).catch(() => {})
    }
    es.onerror = () => { es?.close(); window.setTimeout(connect, 3000) }
  }
  connect()
}

export { toWire }
