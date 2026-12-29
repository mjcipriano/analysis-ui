import { plotlyImage } from './plotlyImage'
import { useEffect, useMemo, useState } from 'react'
import { api } from './api'
import { cleanOptions, missingInputs, referencedColumns, toWire } from './data'
import { useStore } from './store'
import { analysisView } from './tables'
import { unsupported } from './wiring'
import type { AnalysisDef, AnalysisItem, GraphDef, GraphItem, Sheet } from './types'

const DEBOUNCE_MS = 280

/** The columns an analysis or graph type needs, taken from the analysis view of its table. */
function wireFor(def: AnalysisDef | GraphDef, options: Record<string, any>, table: Sheet) {
  const sheet = analysisView(table, def.id)
  return toWire(sheet, referencedColumns(def.options, options))
}

/** Keeps an analysis up to date with its options and data while it is on screen. */
export function useAnalysisRunner(item: AnalysisItem, def: AnalysisDef | undefined, sheet: Sheet | undefined) {
  const patchItem = useStore((s) => s.patchItem)
  const [nonce, setNonce] = useState(0)
  const key = useMemo(() => JSON.stringify([item.analysisId, item.options, sheet?.id, sheet?.version, nonce]), [item.analysisId, item.options, sheet?.id, sheet?.version, nonce])

  useEffect(() => {
    if (!def || !sheet || item.ranKey === key) return
    if (!def.available) {
      patchItem(item.id, { status: 'error', message: `This analysis is unavailable: ${def.unavailable_reason ?? 'engine missing'}.`, ranKey: key })
      return
    }
    const no = unsupported(def, sheet)
    if (no) {
      patchItem(item.id, { status: 'error', message: no, ranKey: key })
      return
    }
    const view = analysisView(sheet, def.id)
    const missing = missingInputs(def.options, item.options, view)
    if (missing.length) {
      patchItem(item.id, { status: 'incomplete', message: missing.join(' · '), ranKey: key })
      return
    }
    const ctrl = new AbortController()
    const timer = window.setTimeout(async () => {
      patchItem(item.id, { status: 'running' })
      try {
        const res = await api.runAnalysis(def.id, cleanOptions(def.options, item.options, view), wireFor(def, item.options, sheet), ctrl.signal)
        if (ctrl.signal.aborted) return
        if (res.status === 'ok') patchItem(item.id, { status: 'ok', results: res.results, message: undefined, ranKey: key })
        else patchItem(item.id, { status: 'error', message: res.message, ranKey: key })
      } catch (e: any) {
        if (ctrl.signal.aborted) return
        patchItem(item.id, { status: 'error', message: e?.message ?? 'The request failed.', ranKey: key })
      }
    }, DEBOUNCE_MS)
    return () => { window.clearTimeout(timer); ctrl.abort() }
  }, [key, item.ranKey, def, sheet, item.id])   // eslint-disable-line react-hooks/exhaustive-deps

  return { rerun: () => setNonce((n) => n + 1) }
}

export function graphSpec(item: GraphItem) {
  return { type: item.graphType, engine: item.engine, options: item.options }
}

/** Keeps a graph preview up to date while it is on screen. */
export function useGraphRunner(item: GraphItem, def: GraphDef | undefined, sheet: Sheet | undefined) {
  const patchItem = useStore((s) => s.patchItem)
  const [nonce, setNonce] = useState(0)
  const key = useMemo(() => JSON.stringify([item.graphType, item.engine, item.options, sheet?.id, sheet?.version, nonce]), [item.graphType, item.engine, item.options, sheet?.id, sheet?.version, nonce])

  useEffect(() => {
    if (!def || !sheet || item.ranKey === key) return
    const no = unsupported(def, sheet)
    if (no) {
      patchItem(item.id, { status: 'error', message: no, ranKey: key })
      return
    }
    const view = analysisView(sheet, def.id)
    const missing = missingInputs(def.options, item.options, view)
    if (missing.length) {
      patchItem(item.id, { status: 'incomplete', message: missing.join(' · '), ranKey: key })
      return
    }
    const ctrl = new AbortController()
    const timer = window.setTimeout(async () => {
      patchItem(item.id, { status: 'running' })
      try {
        const res = await api.renderGraph({ ...graphSpec(item), options: cleanOptions(def.options, item.options, view) }, wireFor(def, item.options, sheet), ctrl.signal)
        if (ctrl.signal.aborted) return
        if (res.status === 'ok') patchItem(item.id, res.figure ? { status: 'ok', figure: res.figure, meta: res.meta, message: undefined, ranKey: key } : { status: 'ok', svg: res.svg, figure: undefined, meta: res.meta, message: undefined, ranKey: key })
        else patchItem(item.id, { status: 'error', message: res.message, ranKey: key })
      } catch (e: any) {
        if (ctrl.signal.aborted) return
        patchItem(item.id, { status: 'error', message: e?.message ?? 'The request failed.', ranKey: key })
      }
    }, DEBOUNCE_MS)
    return () => { window.clearTimeout(timer); ctrl.abort() }
  }, [key, item.ranKey, def, sheet, item.id])   // eslint-disable-line react-hooks/exhaustive-deps

  return { rerun: () => setNonce((n) => n + 1) }
}

export const wireForItem = wireFor

// ---------------------------------------------------------------------------
// Running items that are not on screen (assistant, MCP bridge, graph board).
// The keys match the ones the hooks compute, so a result produced here is
// recognised as up to date when the item is opened later.

const inflight = new Map<string, Promise<void>>()

export function runItemNow(id: string): Promise<void> {
  const existing = inflight.get(id)
  if (existing) return existing
  const p = (async () => {
    const s = useStore.getState()
    const item = s.items.find((i) => i.id === id)
    if (!item) return
    const sheet = s.sheets.find((x) => x.id === item.sheetId)
    if (item.kind === 'analysis') {
      const def = s.catalog?.analyses.find((a) => a.id === item.analysisId)
      if (!def || !sheet) return
      const key = JSON.stringify([item.analysisId, item.options, sheet.id, sheet.version, 0])
      if (item.ranKey === key && item.status !== 'running') return
      const view = analysisView(sheet, def.id)
      const missing = missingInputs(def.options, item.options, view)
      if (!def.available) return s.patchItem(id, { status: 'error', message: `This analysis is unavailable: ${def.unavailable_reason ?? 'engine missing'}.`, ranKey: key })
      const no = unsupported(def, sheet)
      if (no) return s.patchItem(id, { status: 'error', message: no, ranKey: key })
      if (missing.length) return s.patchItem(id, { status: 'incomplete', message: missing.join(' · '), ranKey: key })
      s.patchItem(id, { status: 'running' })
      try {
        const res = await api.runAnalysis(def.id, cleanOptions(def.options, item.options, view), wireFor(def, item.options, sheet))
        if (res.status === 'ok') useStore.getState().patchItem(id, { status: 'ok', results: res.results, message: undefined, ranKey: key })
        else useStore.getState().patchItem(id, { status: 'error', message: res.message, ranKey: key })
      } catch (e: any) {
        useStore.getState().patchItem(id, { status: 'error', message: e?.message ?? 'The request failed.', ranKey: key })
      }
    } else {
      const def = s.catalog?.graphs.find((g) => g.id === item.graphType)
      if (!def || !sheet) return
      const key = JSON.stringify([item.graphType, item.engine, item.options, sheet.id, sheet.version, 0])
      if (item.ranKey === key && item.status !== 'running') return
      const no = unsupported(def, sheet)
      if (no) return s.patchItem(id, { status: 'error', message: no, ranKey: key })
      const view = analysisView(sheet, def.id)
      const missing = missingInputs(def.options, item.options, view)
      if (missing.length) return s.patchItem(id, { status: 'incomplete', message: missing.join(' · '), ranKey: key })
      s.patchItem(id, { status: 'running' })
      try {
        const res = await api.renderGraph({ ...graphSpec(item), options: cleanOptions(def.options, item.options, view) }, wireFor(def, item.options, sheet))
        if (res.status === 'ok' && res.figure) {
          // off-screen (board, assistant): the interactive figure plus a static picture for thumbnails
          useStore.getState().patchItem(id, { status: 'ok', figure: res.figure, meta: res.meta, message: undefined, ranKey: key })
          try {
            const layout = (res.figure as any).layout ?? {}
            const url = await plotlyImage({ figure: res.figure, format: 'svg', width: layout.width ?? 480, height: layout.height ?? 384 })
            useStore.getState().patchItem(id, { svg: decodeURIComponent(url.slice(url.indexOf(',') + 1)) })
          } catch { /* the thumbnail appears once the graph is opened */ }
        } else if (res.status === 'ok') useStore.getState().patchItem(id, { status: 'ok', svg: res.svg, figure: undefined, meta: res.meta, message: undefined, ranKey: key })
        else useStore.getState().patchItem(id, { status: 'error', message: res.message, ranKey: key })
      } catch (e: any) {
        useStore.getState().patchItem(id, { status: 'error', message: e?.message ?? 'The request failed.', ranKey: key })
      }
    }
  })().finally(() => inflight.delete(id))
  inflight.set(id, p)
  return p
}
