import { useEffect, useRef, useState } from 'react'
import { Spinner } from './ui'

let plotlyPromise: Promise<any> | null = null
/** Plotly.js is large, so it is loaded only when an interactive graph is first shown. */
const loadPlotly = () => (plotlyPromise ??= import('plotly.js-dist-min').then((m) => m.default ?? m))

/**
 * An interactive Plotly figure drawn at its natural size (inches × 96 px)
 * and scaled to the zoom level. `onSvg` receives a static SVG of the figure
 * (used for thumbnails) each time it has been redrawn.
 */
export function PlotlyView({ figure, width, height, scale, onSvg }: { figure: any; width: number; height: number; scale: number; onSvg?: (svg: string) => void }) {
  const ref = useRef<HTMLDivElement>(null)
  const [ready, setReady] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const cb = useRef(onSvg)
  cb.current = onSvg

  useEffect(() => {
    let cancelled = false
    loadPlotly().then(async (Plotly) => {
      if (cancelled || !ref.current) return
      try {
        const layout = { ...(figure.layout ?? {}), width, height, autosize: false }
        await Plotly.react(ref.current, figure.data ?? [], layout, { displaylogo: false, ...(figure.config ?? {}), responsive: false })
        if (cancelled) return
        setReady(true); setError(null)
        if (cb.current) {
          const url: string = await Plotly.toImage(ref.current, { format: 'svg', width, height })
          const comma = url.indexOf(',')
          if (!cancelled && comma > 0) cb.current?.(decodeURIComponent(url.slice(comma + 1)))
        }
      } catch (e: any) {
        if (!cancelled) setError(e?.message ?? 'The interactive graph could not be drawn.')
      }
    }).catch(() => { if (!cancelled) setError('The interactive graph library could not be loaded.') })
    return () => { cancelled = true }
  }, [figure, width, height])

  useEffect(() => () => { const el = ref.current; if (el) loadPlotly().then((P) => { try { P.purge(el) } catch { /* already gone */ } }) }, [])

  return (
    <div className="plotly-wrap" style={{ width: width * scale, height: height * scale }}>
      <div ref={ref} className="plotly-host" style={{ width, height, transform: `scale(${scale})`, transformOrigin: '0 0' }} />
      {!ready && !error && <div className="plotly-loading"><Spinner size={20} /></div>}
      {error && <div className="plotly-loading muted">{error}</div>}
    </div>
  )
}
