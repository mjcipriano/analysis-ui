/** Zoom of the desktop application's own window: Ctrl/⌘ with +, − and 0, and a small control that shows
 * whenever the window is zoomed. The embedded web view has these browser shortcuts switched off (and a page
 * cannot change its own zoom), so the app asks its launcher (POST /api/desktop/zoom). In a browser this does
 * nothing: the browser has its own zoom. */
import { useEffect, useState } from 'react'
import { useStore } from '../store'
import type { MenuEntry } from './ui'

type Action = 'get' | 'in' | 'out' | 'reset'
const EVENT = 'aui-zoom'
const mac = /Mac/i.test(navigator.platform)
const mod = mac ? '⌘' : 'Ctrl'

export async function zoomWindow(action: Action): Promise<void> {
  try {
    const res = await fetch('/api/desktop/zoom', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action }) })
    const out = await res.json()
    if (out.status === 'ok') window.dispatchEvent(new CustomEvent(EVENT, { detail: out.zoom }))
    else if (out.status === 'error') window.dispatchEvent(new CustomEvent('aui-toast', { detail: { text: out.message, kind: 'error' } }))
  } catch { /* the app is closing */ }
}

/** Entries for the File menu; none where the app cannot zoom its window. */
export function zoomMenuEntries(desktop: { zoom?: boolean } | null | undefined): MenuEntry[] {
  if (!desktop?.zoom) return []
  return [
    { divider: true },
    { label: 'Zoom in', icon: 'zoom', hint: `${mod} +`, onClick: () => zoomWindow('in') },
    { label: 'Zoom out', icon: 'zoom', hint: `${mod} −`, onClick: () => zoomWindow('out') },
    { label: 'Actual size', icon: 'fit', hint: `${mod} 0`, onClick: () => zoomWindow('reset') },
  ]
}

function shortcut(e: KeyboardEvent): Action | null {
  if (!(e.ctrlKey || e.metaKey) || e.altKey) return null          // AltGr is Ctrl+Alt on Windows
  if (e.key === '0' || e.code === 'Numpad0') return 'reset'
  if (e.key === '+' || e.key === '=' || e.code === 'NumpadAdd') return 'in'
  if (e.key === '-' || e.key === '_' || e.code === 'NumpadSubtract') return 'out'
  return null
}

export function ZoomControl() {
  const available = useStore((s) => !!s.catalog?.desktop?.zoom)
  const [zoom, setZoom] = useState(1)

  useEffect(() => {
    if (!available) return
    const key = (e: KeyboardEvent) => {
      const action = shortcut(e)
      if (!action) return
      e.preventDefault()
      zoomWindow(action)
    }
    const changed = (e: Event) => setZoom(Number((e as CustomEvent).detail) || 1)
    // Ctrl+wheel zooms without the app: the change of the window's size in CSS pixels shows it
    let timer: number | undefined
    const resized = () => { window.clearTimeout(timer); timer = window.setTimeout(() => zoomWindow('get'), 200) }
    window.addEventListener('keydown', key, true)
    window.addEventListener(EVENT, changed)
    window.addEventListener('resize', resized)
    zoomWindow('get')
    return () => {
      window.clearTimeout(timer)
      window.removeEventListener('keydown', key, true)
      window.removeEventListener(EVENT, changed)
      window.removeEventListener('resize', resized)
    }
  }, [available])

  if (!available || Math.abs(zoom - 1) < 0.005) return null
  return (
    <div className="zoom-control" role="group" aria-label="Zoom of the window" data-testid="zoom-control"
      style={{ position: 'fixed', left: 8, bottom: 8, zIndex: 3500, display: 'flex', alignItems: 'center', gap: 4, padding: 5,
        background: 'var(--surface)', color: 'var(--text)', border: '1px solid var(--border-strong)', borderRadius: 9, boxShadow: 'var(--shadow-lg)', whiteSpace: 'nowrap' }}>
      <span style={{ fontSize: 12, padding: '0 4px' }}>Zoom <b data-testid="zoom-level">{Math.round(zoom * 100)}%</b></span>
      <button className="btn small" onClick={() => zoomWindow('out')} title={`Zoom out (${mod} −)`} aria-label="Zoom out">−</button>
      <button className="btn small" onClick={() => zoomWindow('in')} title={`Zoom in (${mod} +)`} aria-label="Zoom in">+</button>
      <button className="btn small primary" data-testid="zoom-reset" onClick={() => zoomWindow('reset')} title={`Back to actual size (${mod} 0)`}>Actual size</button>
    </div>
  )
}
