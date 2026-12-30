import { useEffect, useRef, useState } from 'react'
import { loadPlotly } from '../plotlyImage'
import { Spinner } from './ui'

/**
 * An interactive Plotly figure drawn at its natural size (inches × 96 px)
 * and scaled to the zoom level. `onSvg` receives a static SVG of the figure
 * (used for thumbnails) each time it has been redrawn.
 */
export function PlotlyView({ figure, width, height, scale, onSvg, onDrawn }: {
  figure: any; width: number; height: number; scale: number; onSvg?: (svg: string) => void
  /** the Plotly graph element, after each time it was (re)drawn; null when it goes away */
  onDrawn?: (gd: any) => void
}) {
  const ref = useRef<HTMLDivElement>(null)
  const [ready, setReady] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const cb = useRef(onSvg)
  cb.current = onSvg
  const drawn = useRef(onDrawn)
  drawn.current = onDrawn
  const [zoomed, setZoomed] = useState(false)
  const [reset, setReset] = useState(0)
  const wired = useRef(false)

  useEffect(() => {
    let cancelled = false
    loadPlotly().then(async (Plotly) => {
      if (cancelled || !ref.current) return
      try {
        // a copy: zooming writes the new ranges into the layout it was given
        const layout = { ...structuredClone(figure.layout ?? {}), width, height, autosize: false }
        await Plotly.react(ref.current, figure.data ?? [], layout, { displaylogo: false, ...(figure.config ?? {}), responsive: false })
        if (cancelled) return
        const gd: any = ref.current
        if (!wired.current) {
          wired.current = true
          gd.on('plotly_afterplot', () => drawn.current?.(gd))
          gd.on('plotly_relayout', (e: any) => {
            const keys = Object.keys(e ?? {})
            if (keys.some((k) => /axis\d*\.range/.test(k))) setZoomed(true)
            else if (keys.some((k) => /axis\d*\.autorange/.test(k))) setZoomed(false)
          })
          // a click on the legend opens the data set's settings instead of hiding it
          gd.on('plotly_legendclick', () => false)
          gd.on('plotly_legenddoubleclick', () => false)
        }
        setZoomed(false)
        drawn.current?.(gd)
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
  }, [figure, width, height, reset])

  useEffect(() => () => {
    const el = ref.current
    wired.current = false
    drawn.current?.(null)
    if (el) loadPlotly().then((P) => { try { P.purge(el) } catch { /* already gone */ } })
  }, [])

  return (
    <div className="plotly-wrap" style={{ width: width * scale, height: height * scale }}>
      <div ref={ref} className="plotly-host" style={{ width, height, transform: `scale(${scale})`, transformOrigin: '0 0' }} />
      {zoomed && <button className="btn reset-zoom" onClick={() => setReset((n) => n + 1)} title="You dragged on the graph, which zooms in. This (or a double click) shows everything again.">Reset zoom</button>}
      {!ready && !error && <div className="plotly-loading"><Spinner size={20} /></div>}
      {error && <div className="plotly-loading muted">{error}</div>}
    </div>
  )
}
