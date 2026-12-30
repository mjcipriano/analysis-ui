/**
 * Bring-your-own-key assistant. The key and server address are kept in this
 * browser's local storage and sent only to the local Analysis UI server,
 * which forwards the request to the OpenAI-compatible endpoint.
 */
import { api } from './api'
import { executeAction } from './agent'
import { useStore } from './store'
import type { AiConfig, OptionDef } from './types'

const KEY = 'analysis-ui-ai'
export const DEFAULT_AI: AiConfig = { base_url: 'https://api.openai.com/v1', api_key: '', model: 'gpt-4o-mini', importWithAi: true }

export function loadAiConfig(): AiConfig {
  try { return { ...DEFAULT_AI, ...JSON.parse(localStorage.getItem(KEY) || '{}') } } catch { return { ...DEFAULT_AI } }
}
export function saveAiConfig(c: AiConfig) {
  try { localStorage.setItem(KEY, JSON.stringify(c)) } catch { /* private mode: keep for this page only */ }
  window.dispatchEvent(new Event('aui-ai-config'))
}
/** True when a key is set here, or the server was started with one. */
export function aiReady(): boolean {
  const c = loadAiConfig()
  const server = useStore.getState().catalog?.ai
  return !!c.api_key || !!server?.has_key || (!!c.base_url && !/api\.openai\.com/.test(c.base_url))
}
/** What to send to the server: empty fields fall back to the server's own settings. */
export function requestConfig() {
  const c = loadAiConfig()
  const server = useStore.getState().catalog?.ai
  const useServer = !c.api_key && server?.configured
  return useServer ? {} : { base_url: c.base_url, api_key: c.api_key, model: c.model }
}

export interface ChatMessage { role: 'system' | 'user' | 'assistant' | 'tool'; content: string; tool_calls?: any[]; tool_call_id?: string; name?: string }
export interface Step { kind: 'tool'; name: string; args: any; ok: boolean; summary: string }

const obj = (properties: Record<string, any>, required: string[] = []) => ({ type: 'object', properties, required })
const str = (description: string) => ({ type: 'string', description })

const TOOLS = [
  { name: 'get_table', description: 'Read rows of a data table.', parameters: obj({ table: str('table name or id'), max_rows: { type: 'integer' } }, ['table']) },
  { name: 'create_table', description: 'Create a new data table from columns of values. Give “kind” so that the table has the layout that suits the experiment: column = one column per group (paired: true when a row is one subject); grouped = first column row labels (one factor), then “Group – replicate 1”, “Group – replicate 2” … (the other factor); xy = first column X, then “Set – replicate 1” …; contingency = row labels, then one column of counts per outcome; survival = time, then one column of 1 (event) / 0 (censored) codes per group; parts = category, count; variables = one column per variable; nested = “Group – Animal 1”, “Group – Animal 2” …. Column, grouped and xy tables of means use entry mean_sd_n or mean_sem_n with columns “Group – Mean”, “Group – SD” (or SEM), “Group – N”. Omit kind for a general table.', parameters: obj({ name: str('table name'), kind: { type: 'string', enum: ['column', 'grouped', 'xy', 'contingency', 'survival', 'parts', 'variables', 'nested'] }, entry: { type: 'string', enum: ['replicates', 'mean_sd_n', 'mean_sem_n'] }, paired: { type: 'boolean', description: 'column tables: each row is one subject' }, row_factor: str('grouped tables: name of the row factor'), column_factor: str('grouped tables: name of the column factor'), y_title: str('xy tables: what Y is'), columns: { type: 'array', items: obj({ name: str('column name'), type: { type: 'string', enum: ['continuous', 'nominal', 'ordinal'] }, values: { type: 'array', items: {} } }, ['name', 'values']) } }, ['name', 'columns']) },
  { name: 'update_table', description: 'Rename a table or its columns, change column types (continuous = numbers, nominal = categories, ordinal = ordered categories), delete or add columns, or set cells.', parameters: obj({ table: str('table name or id'), name: str('new table name'), rename: { type: 'object', description: '{old column name: new name}' }, types: { type: 'object', description: '{column: continuous|nominal|ordinal}' }, delete_columns: { type: 'array', items: { type: 'string' } }, add_columns: { type: 'array', items: obj({ name: str('column name'), values: { type: 'array', items: {} } }, ['name', 'values']) }, set_cells: { type: 'array', items: obj({ column: str('column name'), row: { type: 'integer', description: '0-based' }, value: {} }, ['column', 'row']) } }, ['table']) },
  { name: 'describe', description: 'Get the full list of options (names, types, choices, defaults) of one analysis or graph type. Call this before add_analysis / add_graph / set_options when you need options beyond the data columns.', parameters: obj({ kind: { type: 'string', enum: ['analysis', 'graph'] }, id: str('analysis id or graph type id') }, ['kind', 'id']) },
  { name: 'add_analysis', description: 'Run a statistical analysis on a table. Unspecified options are filled automatically from the table. Returns the result tables and conclusion as text.', parameters: obj({ table: str('table name or id'), analysis: str('analysis id'), options: { type: 'object', description: 'option values by option name' }, name: str('optional title') }, ['table', 'analysis']) },
  { name: 'add_graph', description: 'Create a graph of a table. Unspecified options are filled automatically.', parameters: obj({ table: str('table name or id'), graph_type: str('graph type id'), options: { type: 'object' }, engine: { type: 'string', enum: ['matplotlib', 'ggplot2', 'plotly'] }, style: str('style id to apply'), name: str('optional title') }, ['table', 'graph_type']) },
  { name: 'set_options', description: 'Change options of an existing analysis or graph (a partial patch) and get the updated result.', parameters: obj({ item: str('analysis/graph name or id'), options: { type: 'object' }, engine: { type: 'string', enum: ['matplotlib', 'ggplot2', 'plotly'] }, name: str('new title') }, ['item']) },
  { name: 'get_item', description: 'Get the current results (analysis) or status (graph) of an item, with the options that differ from the defaults.', parameters: obj({ item: str('name or id') }, ['item']) },
  { name: 'exclude_values', description: 'Leave values out of every analysis and graph of a table without deleting them (for example outliers). They stay visible in the table, greyed out. Set include to true to put them back.', parameters: obj({ table: str('table name or id'), cells: { type: 'array', items: { type: 'object', properties: { column: { type: 'string' }, row: { type: 'integer', description: '0-based row' } }, required: ['column', 'row'] } }, include: { type: 'boolean' } }, ['table', 'cells']) },
  { name: 'graph_from_analysis', description: 'Create the graph that matches an analysis: same columns and, where a graph can reproduce it, the same test for the significance brackets.', parameters: obj({ item: str('analysis name or id') }, ['item']) },
  { name: 'create_schematic', description: 'Create an empty schematic canvas (a figure with no panels) to draw on with add_figure_elements. Sizes in millimetres; typical journal widths are 89 (one column) and 183 (two columns). With `template` it starts from a ready, editable drawing (change its words and icons afterwards).', parameters: obj({ width_mm: { type: 'number' }, height_mm: { type: 'number' }, name: str('optional name'), background: str('"white" (default), "transparent" or #RRGGBB'), template: str('optional: "timeline", "animal_study", "cell_assay", "signalling" or "bispecific"') }, []) },
  { name: 'search_icons', description: 'Search the built-in library of biology icons (cells, antibodies and bispecific formats, molecules, signalling, lab equipment, organisms, organs, clinical …). Returns icon ids with their colour slots and height/width ratio.', parameters: obj({ query: str('words to look for, e.g. "macrophage" or "bispecific"'), category: str('optional category name'), limit: { type: 'integer' } }, ['query']) },
  { name: 'get_figure', description: 'Get a figure layout\'s page size in element units and its free elements (text, icons, shapes) with their indices.', parameters: obj({ layout: str('figure name or id') }, ['layout']) },
  { name: 'add_figure_elements', description: 'Draw on a figure: add free text, icons, arrows and shapes above its panels, e.g. to build a schematic on a blank panel. Positions and sizes (x, y, x2, y2, w, h) are fractions of the figure WIDTH from the top-left corner; y runs from 0 to page.height (see get_figure). text: {kind:\'text\', x, y, text, size (pt), font, bold, italic, color, align, w (wrap width), rotation}; ^{…} and _{…} give super/subscript. icon: {kind:\'icon\', icon (id from search_icons), x, y (top-left), w, rotation, flip_h, colors: {slot: \'#RRGGBB\'}}. Lines: {kind:\'shape\', shape:\'arrow\'|\'line\'|\'curve\', x, y (tail), x2, y2 (tip), head: \'triangle\'|\'open\'|\'tbar\' (inhibition)|\'circle\'|\'none\', tail, bend, stroke, width, dash}. Boxes: {kind:\'shape\', shape:\'rect\'|\'roundrect\'|\'ellipse\'|\'bracket\'|\'brace\', x, y, w, h, stroke, fill, fill_opacity, rotation}. Own shapes: {kind:\'shape\', shape:\'path\', points:[[x,y],…], smooth, closed, fill, head, tail}. Give any element an id (e.g. \'tumour\') to attach arrows to it: a line with from:{element:\'tumour\'} and/or to:{element:…} (or {panel:\'B\'}), optionally side:\'top\'|\'bottom\'|\'left\'|\'right\', needs no coordinates for that end and follows the object.', parameters: obj({ layout: str('figure name or id'), elements: { type: 'array', items: { type: 'object' } } }, ['layout', 'elements']) },
  { name: 'set_image_display', description: 'Change how a microscopy or blot image of a figure is displayed (the file is not changed). black/white are in the units of the file (0–255 or 0–65535); brightness -1…1, contrast and gamma 0.1…10 (1 = none; gamma is non-linear and must be disclosed). Returns a note of what is applied, for the methods.', parameters: obj({ layout: str('figure name or id'), image: str('panel letter, image name or element index'), settings: { type: 'object', properties: { black: { type: 'number' }, white: { type: 'number' }, brightness: { type: 'number' }, contrast: { type: 'number' }, gamma: { type: 'number' }, invert: { type: 'boolean' }, grayscale: { type: 'boolean' }, color: str('#RRGGBB pseudo-colour, "" for none') } }, channels: { type: 'array', items: { type: 'object' } }, reset: { type: 'boolean' } }, ['layout', 'image']) },
  { name: 'update_figure_elements', description: 'Change or remove free elements of a figure by index (from get_figure).', parameters: obj({ layout: str('figure name or id'), updates: { type: 'array', items: { type: 'object', properties: { index: { type: 'integer' }, set: { type: 'object' } }, required: ['index', 'set'] } }, remove: { type: 'array', items: { type: 'integer' } } }, ['layout']) },
  { name: 'delete_item', description: 'Delete an analysis or graph.', parameters: obj({ item: str('name or id') }, ['item']) },
  { name: 'apply_style', description: 'Apply a style set (look and feel) to graphs so that they look alike.', parameters: obj({ style: str('style id'), graphs: { type: 'array', items: { type: 'string' }, description: 'graph names or ids; omit for all graphs' }, set_default: { type: 'boolean', description: 'also use for new graphs' } }, ['style']) },
  { name: 'create_layout', description: 'Combine graphs into one multi-panel figure with panel labels.', parameters: obj({ graphs: { type: 'array', items: { type: 'string' } }, template: { type: 'string', enum: ['grid', 'row', 'column', '1+2', '2+1', '1|2', '2|1', '1+3', '3+1', 'hero+grid'] }, name: str('figure name'), title: str('title printed on the figure') }, ['graphs']) },
].map((f) => ({ type: 'function', function: f }))

function describeSchema(schema: OptionDef[]): string {
  const style = new Set(['Titles & labels', 'Colors & theme', 'Axes', 'Legend', 'Fonts', 'Size', 'Annotations'])
  const line = (o: OptionDef) => {
    let t: string = o.type
    if (o.type === 'choice') t = `one of ${o.choices?.map((c) => `"${c.value}" (${c.label})`).join(', ')}`
    if (o.type === 'variable') t = `column name (${o.permitted?.join('/')})${o.required ? ', required' : ', optional'}`
    if (o.type === 'variables') t = `list of column names (${o.permitted?.join('/')})${o.min ? `, at least ${o.min}` : ''}`
    if (o.type === 'number' || o.type === 'integer') t = `${o.type}${o.min != null ? ` ≥ ${o.min}` : ''}${o.max != null ? ` ≤ ${o.max}` : ''}${o.nullable ? ' or null (auto)' : ''}`
    const vis = o.visible ? ` [only when ${Object.entries(o.visible).map(([k, v]) => `${k}=${Array.isArray(v) ? v.join('|') : v}`).join(', ')}]` : ''
    return `- ${o.name}: ${o.label} — ${t}; default ${JSON.stringify(o.default)}${vis}`
  }
  const own = schema.filter((o) => !style.has(o.section ?? ''))
  const look = schema.filter((o) => style.has(o.section ?? '') && !['group_colors', 'annotations'].includes(o.type))
  const perSeries = schema.some((o) => o.type === 'series_styles')
  return own.map(line).join('\n') + (look.length ? `\nLook-and-feel options (all optional): ${look.filter((o) => o.type !== 'series_styles').map((o) => o.name + (o.type === 'choice' ? `{${o.choices?.map((c) => c.value).join('|')}}` : '')).join(', ')}` : '')
    + (perSeries ? '\nOne data set at a time: series_styles {"<data set name>": {color "#RRGGBB", shape, size, line_style "solid"|"dashed"|"dotted", line_width, pattern "none"|"diagonal"|"back_diagonal"|"cross"|"horizontal"|"vertical"|"dots", fill "solid"|"open", axis "left"|"right", hidden}}; send the whole object, it replaces the old one' : '')
}

async function runTool(name: string, args: any): Promise<any> {
  const catalog = useStore.getState().catalog!
  if (name === 'describe') {
    const def = args.kind === 'graph' ? catalog.graphs.find((g) => g.id === args.id) : catalog.analyses.find((a) => a.id === args.id)
    if (!def) throw new Error(`Unknown ${args.kind} “${args.id}”.`)
    return `${def.name}: ${def.description}\nOptions:\n${describeSchema(def.options)}`
  }
  return executeAction(name, args)
}

function systemPrompt(): string {
  const s = useStore.getState()
  const c = s.catalog!
  return `You are the assistant inside Analysis UI, a point-and-click statistics and graphing program. \
You operate the program for the user with the tools: you create and tidy data tables, run analyses, make and restyle graphs, and combine graphs into figures. \
Everything you create stays editable by the user afterwards, so prefer doing the task over explaining how to do it. \
Be concise: after acting, say in one or two sentences what you did and the key result (with the P value or estimate when relevant). \
Never invent data values or results; read them with the tools. If the request is ambiguous about which columns to use, pick the sensible reading and say what you assumed. \
Tables have a kind (column, grouped, xy, contingency, survival, parts, variables, nested) or none. For a table with a kind, get_state lists the columns that analyses and graphs see (a grouped table gives its row factor, column factor and Value) and add_analysis / add_graph fill the options from the kind, so usually give no data options. Data layout: a table can have one column per group ("wide": set layout="wide" and columns=[…]) or a values column plus a grouping column ("long": layout="long", dep, group); most analyses and graphs accept both. \
Call describe before using options you are not sure about. Option values must use the exact names and choice values from describe.

Analyses (id — name):
${c.analyses.filter((a) => a.available).map((a) => `${a.id} — ${a.name}`).join('\n')}

Graph types (id — name):
${c.graphs.map((g) => `${g.id} — ${g.name}`).join('\n')}

Style sets: ${s.allStyles().map((x) => `${x.id} (${x.label})`).join(', ')}
R engine available: ${c.engines.r ? 'yes' : 'no'}.`
}

async function stateMessage(): Promise<string> {
  const st = await executeAction('get_state')
  return `Current project state (JSON): ${JSON.stringify(st)}`
}

/**
 * One user turn: lets the model call tools until it answers in text.
 * `history` holds the earlier user/assistant turns (no system message).
 */
export async function runAssistant(history: ChatMessage[], userText: string, onStep: (s: Step) => void, signal: AbortSignal): Promise<{ reply: string; messages: ChatMessage[] }> {
  const turn: ChatMessage[] = [{ role: 'user', content: userText }]
  for (let i = 0; i < 16; i++) {
    const messages = [{ role: 'system', content: systemPrompt() }, { role: 'system', content: await stateMessage() }, ...history, ...turn]
    const res = await api.aiChat(requestConfig(), messages, TOOLS, signal)
    if (res.status !== 'ok') throw new Error(res.message)
    const msg = res.message
    const calls: any[] = msg.tool_calls ?? []
    if (!calls.length) {
      turn.push({ role: 'assistant', content: msg.content || '' })
      return { reply: msg.content || 'Done.', messages: [...history, ...turn] }
    }
    turn.push({ role: 'assistant', content: msg.content || '', tool_calls: calls })
    for (const call of calls) {
      const name = call.function?.name ?? ''
      let args: any = {}
      let out: any
      let ok = true
      try {
        args = call.function?.arguments ? JSON.parse(call.function.arguments) : {}
        out = await runTool(name, args)
      } catch (e: any) {
        ok = false
        out = { error: e?.message ?? String(e) }
      }
      const text = typeof out === 'string' ? out : JSON.stringify(out)
      onStep({ kind: 'tool', name, args, ok, summary: ok ? String(out?.name ?? out?.id ?? '') : String(out.error).slice(0, 90) + (String(out.error).length > 90 ? '…' : '') })
      turn.push({ role: 'tool', tool_call_id: call.id, content: text.length > 12000 ? text.slice(0, 12000) + '…(truncated)' : text })
      if (signal.aborted) throw new Error('Stopped.')
    }
  }
  turn.push({ role: 'assistant', content: 'I stopped after many steps; tell me how to continue.' })
  return { reply: 'I stopped after many steps; tell me how to continue.', messages: [...history, ...turn] }
}
