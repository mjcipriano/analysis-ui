import type { Catalog, Results, WireColumn, WireSheet } from './types'

async function post<T>(url: string, body: unknown, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, {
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

/** POST a JSON body and download the file the server answers with. */
export async function exportFile(url: string, body: unknown, fallbackName: string): Promise<void> {
  const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  if (!res.ok) {
    let msg = res.status === 404 ? 'This export is not available on this server.' : `Export failed (${res.status}).`
    try { msg = (await res.json()).message ?? msg } catch { /* keep default */ }
    throw new Error(msg)
  }
  const cd = res.headers.get('content-disposition') ?? ''
  const m = /filename\*=UTF-8''([^;]+)/i.exec(cd) ?? /filename="?([^";]+)"?/i.exec(cd)
  const name = m ? decodeURIComponent(m[1]) : fallbackName
  const blob = await res.blob()
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = name
  document.body.appendChild(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(a.href), 2000)
}

export const api = {
  catalog: async (): Promise<Catalog> => (await fetch('/api/catalog')).json(),

  runAnalysis: (analysis: string, options: object, columns: WireColumn[], signal?: AbortSignal) =>
    post<Reply<{ results: Results }>>('/api/analyses/run', { analysis, options, data: { columns } }, signal),

  renderGraph: (graph: object, columns: WireColumn[], signal?: AbortSignal) =>
    post<Reply<{ svg?: string; figure?: any; meta: any }>>('/api/graphs/render', { graph, data: { columns } }, signal),

  exportGraph: async (graph: object, columns: WireColumn[], format: string, dpi: number, editable_text: boolean): Promise<Blob> => {
    const res = await fetch('/api/graphs/export', {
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
    post<Reply<{ svg: string }>>('/api/layouts/render', { layout }, signal),

  exportLayout: async (layout: object, format: string, dpi: number): Promise<Blob> => {
    const res = await fetch('/api/layouts/export', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ layout, format, dpi }),
    })
    if (!res.ok) {
      let msg = `Export failed (${res.status}).`
      try { msg = (await res.json()).message ?? msg } catch { /* keep default */ }
      throw new Error(msg)
    }
    return res.blob()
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

  samples: async (): Promise<{ id: string; name: string; description: string; hint: string }[]> =>
    (await fetch('/api/samples')).json(),

  sample: async (id: string): Promise<Reply<{ sheets: WireSheet[] }>> => (await fetch(`/api/samples/${id}`)).json(),
}
