import type { Catalog, FigElement, IconDef, Results, WireColumn, WireSheet } from './types'
import { download } from './format'

/* Exports and figure layouts may need this window to draw an interactive graph while the request is still open
   (the server asks over the event stream, the answer is another request). A browser allows only about six
   connections to one server, so at most two such requests run at once: the answer always has a free one. */
let active = 0
const waiting: (() => void)[] = []
async function fetchGated(url: string, init: RequestInit): Promise<Response> {
  while (active >= 2) await new Promise<void>((go) => waiting.push(go))
  active++
  try {
    const res = await fetch(url, init)
    // read the whole answer before letting the next one start: until then the connection is in use
    return new Response(await res.blob(), { status: res.status, statusText: res.statusText, headers: res.headers })
  } finally {
    active--
    waiting.shift()?.()
  }
}

async function post<T>(url: string, body: unknown, signal?: AbortSignal, send: typeof fetchGated = fetch): Promise<T> {
  const res = await send(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
  if (!res.ok && res.headers.get('content-type')?.includes('json') !== true) {
    throw new Error(`The server returned an error (${res.status}).`)
  }
  return res.json()
}

export type Reply<T> = ({ status: 'ok' } & T) | { status: 'error'; message: string }

export interface ImageStats { histogram: number[]; range: [number, number]; min: number; max: number; auto: [number, number]; bit_depth: number }
export interface FigureTemplate { id: string; name: string; description: string; width_mm: number; height_mm: number; elements: FigElement[]; preview?: string }

/** "Connect to Claude": where Claude Desktop's settings are and whether they start this installation. */
export interface ClaudeStatus {
  platform: 'windows' | 'mac' | 'linux'
  claude_found: boolean
  connected: boolean
  current: boolean
  targets: { path: string; kind: string; live: boolean; exists: boolean; current: boolean; error: string | null; entry: { command: string; args: string[] } | null }[]
  command: { command: string; args: string[]; env?: Record<string, string> }
  problem: string | null
  warning: string | null
  claude_code: string
  written?: string[]
  backups?: string[]
}

/** POST a JSON body and download the file the server answers with. */
export async function exportFile(url: string, body: unknown, fallbackName: string): Promise<void> {
  const res = await fetchGated(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  if (!res.ok) {
    let msg = res.status === 404 ? 'This export is not available on this server.' : `Export failed (${res.status}).`
    try { msg = (await res.json()).message ?? msg } catch { /* keep default */ }
    throw new Error(msg)
  }
  const cd = res.headers.get('content-disposition') ?? ''
  const m = /filename\*=UTF-8''([^;]+)/i.exec(cd) ?? /filename="?([^";]+)"?/i.exec(cd)
  const name = m ? decodeURIComponent(m[1]) : fallbackName
  const blob = await res.blob()
  download(blob, name)
}

export const api = {
  catalog: async (): Promise<Catalog> => (await fetch('/api/catalog')).json(),

  claudeStatus: async (): Promise<Reply<ClaudeStatus>> => (await fetch('/api/claude/status', { cache: 'no-store' })).json(),
  claudeAdd: () => post<Reply<ClaudeStatus>>('/api/claude/add', {}),
  claudeRemove: () => post<Reply<ClaudeStatus>>('/api/claude/remove', {}),

  runAnalysis: (analysis: string, options: object, columns: WireColumn[], signal?: AbortSignal) =>
    post<Reply<{ results: Results }>>('/api/analyses/run', { analysis, options, data: { columns } }, signal),

  renderGraph: (graph: object, columns: WireColumn[], signal?: AbortSignal) =>
    post<Reply<{ svg?: string; figure?: any; meta: any }>>('/api/graphs/render', { graph, data: { columns } }, signal),

  exportGraph: async (graph: object, columns: WireColumn[], format: string, dpi: number, editable_text: boolean): Promise<Blob> => {
    const res = await fetchGated('/api/graphs/export', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ graph, data: { columns }, format, dpi, editable_text }),
    })
    if (!res.ok) {
      let msg = `Export failed (${res.status}).`
      try { msg = (await res.json()).message ?? msg } catch { /* keep default */ }
      throw new Error(msg)
    }
    return res.blob()
  },

  renderLayout: (layout: object, signal?: AbortSignal) =>
    post<Reply<{ svg: string }>>('/api/layouts/render', { layout }, signal, fetchGated),

  exportLayout: async (layout: object, format: string, dpi: number): Promise<Blob> => {
    const res = await fetchGated('/api/layouts/export', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ layout, format, dpi }),
    })
    if (!res.ok) {
      let msg = `Export failed (${res.status}).`
      try { msg = (await res.json()).message ?? msg } catch { /* keep default */ }
      throw new Error(msg)
    }
    return res.blob()
  },

  /** One picture as it will be drawn (display settings or colour composite applied), with its intensity distribution. */
  renderImage: (image: object, maxSide = 1200, stats = false) =>
    post<Reply<{ image: { src: string; width: number; height: number; stats?: ImageStats | null; channels?: (ImageStats | null)[] } }>>('/api/images/render', { image, max_side: maxSide, stats }),

  /** What was applied to the images of figures, with a draft sentence for the methods. */
  figureNotes: (figures: { name: string; layout: object }[]) =>
    post<Reply<{ notes: { name: string; images: { panel: string; text: string; linear: boolean }[] }[]; paragraph: string }>>('/api/layouts/notes', { figures }),

  figureTemplates: async (previews = true): Promise<Reply<{ templates: FigureTemplate[] }>> => (await fetch(`/api/figure-templates?previews=${previews ? 1 : 0}`)).json(),

  /** Clean an SVG file and turn it into a recolourable icon (nothing of the file itself is kept). */
  importIcon: async (file: File, name = ''): Promise<Reply<{ icon: IconDef; notes: string[] }>> => {
    const form = new FormData()
    form.append('file', file)
    form.append('name', name)
    const res = await fetch('/api/icons/import', { method: 'POST', body: form })
    if (!res.ok && res.headers.get('content-type')?.includes('json') !== true) throw new Error(`The server returned an error (${res.status}).`)
    return res.json()
  },

  checkLayout: (layout: object, maxHeightMm: number | null, signal?: AbortSignal) =>
    post<Reply<{ report: any }>>('/api/layouts/check', { layout, max_height_mm: maxHeightMm }, signal),

  /** Prepare an image file for an image panel (PNG/JPEG/SVG data URL, downscaled when very large; one page of a PDF). */
  importImage: async (file: File, page = 1): Promise<Reply<{ image: any }>> => {
    const form = new FormData()
    form.append('file', file)
    form.append('page', String(page))
    const res = await fetch('/api/layouts/image', { method: 'POST', body: form })
    if (!res.ok && res.headers.get('content-type')?.includes('json') !== true) throw new Error(`The server returned an error (${res.status}).`)
    return res.json()
  },

  aiChat: (config: object, messages: object[], tools?: object[], signal?: AbortSignal) =>
    post<Reply<{ message: any; model?: string }>>('/api/ai/chat', { config, messages, tools }, signal),

  aiImportFile: async (file: File, config: object, hint: string): Promise<Reply<{ sheets: any[]; summary: string }>> => {
    const form = new FormData()
    form.append('file', file)
    form.append('config', JSON.stringify(config))
    form.append('hint', hint)
    return (await fetch('/api/ai/import/file', { method: 'POST', body: form })).json()
  },

  aiImportText: (text: string, config: object, hint: string) =>
    post<Reply<{ sheets: any[]; summary: string }>>('/api/ai/import/text', { text, config, hint }),

  importFile: async (file: File): Promise<Reply<{ sheets: WireSheet[] }>> => {
    const form = new FormData()
    form.append('file', file)
    return (await fetch('/api/import/file', { method: 'POST', body: form })).json()
  },

  importText: (text: string, name = 'Pasted data') =>
    post<Reply<{ sheets: WireSheet[] }>>('/api/import/text', { text, name }),

  transform: (body: object) => post<Reply<{ columns: WireColumn[] }>>('/api/transform', body),

  samples: async (): Promise<{ id: string; name: string; description: string; hint: string; table?: WireSheet['table'] }[]> =>
    (await fetch('/api/samples')).json(),

  sample: async (id: string): Promise<Reply<{ sheets: WireSheet[] }>> => {
    const res = await (await fetch(`/api/samples/${id}`)).json()
    // an example may say what kind of data table it is
    if (res.status === 'ok' && res.sample?.table && res.sheets?.[0]) res.sheets[0].table = res.sample.table
    return res
  },
}
