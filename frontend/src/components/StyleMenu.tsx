import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { useStore } from '../store'
import { Icon } from './ui'

/**
 * Style sets: named bundles of look-and-feel options. Applying one to several
 * graphs (or making it the project default) makes figures look the same.
 * `graphIds` are the graphs the menu acts on.
 */
export function StyleMenu({ graphIds, sourceId, label = 'Style' }: { graphIds: string[]; sourceId?: string; label?: string }) {
  const catalog = useStore((s) => s.catalog)
  const user = useStore((s) => s.styles)
  const defaultStyle = useStore((s) => s.defaultStyle)
  const total = useStore((s) => s.items.filter((i) => i.kind === 'graph').length)
  const { applyStyle, saveStyle, deleteStyle, setDefaultStyle, toast } = useStore.getState()
  const [at, setAt] = useState<{ x: number; y: number } | null>(null)
  const [naming, setNaming] = useState(false)
  const [name, setName] = useState('')
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!at) return
    const down = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) { setAt(null); setNaming(false) } }
    const t = setTimeout(() => window.addEventListener('mousedown', down), 0)
    return () => { clearTimeout(t); window.removeEventListener('mousedown', down) }
  }, [at])
  const builtins = catalog?.stylesets ?? []
  const apply = (id: string, all = false) => {
    const n = applyStyle(id, all ? undefined : graphIds)
    toast(`Style applied to ${n} graph${n === 1 ? '' : 's'}.`)
    setAt(null)
  }
  const row = (st: { id: string; label: string; description?: string }, mine: boolean) => (
    <div key={st.id} className="style-row">
      <button className="style-apply" onClick={() => apply(st.id)} title={st.description}>
        <b>{st.label}{defaultStyle === st.id && <span className="tag">default</span>}</b>
        {st.description && <span>{st.description}</span>}
      </button>
      {total > graphIds.length && <button className="link" title="Apply to every graph in the project" onClick={() => apply(st.id, true)}>all</button>}
      <button className="link" title="Use for every new graph" onClick={() => { setDefaultStyle(defaultStyle === st.id ? null : st.id); toast(defaultStyle === st.id ? 'New graphs use the standard look again.' : `New graphs will use “${st.label}”.`) }}>{defaultStyle === st.id ? 'unset' : 'default'}</button>
      {mine && <button className="icon-btn small" title="Delete style" onClick={() => deleteStyle(st.id)}><Icon name="trash" size={12} /></button>}
    </div>
  )
  return (
    <>
      <button className="btn" title="Apply a style set so that graphs look the same" disabled={!graphIds.length}
        onClick={(e) => { const r = e.currentTarget.getBoundingClientRect(); setAt({ x: r.left, y: r.bottom + 4 }) }}>
        <Icon name="wand" /> {label} <Icon name="down" size={12} />
      </button>
      {at && createPortal(
        <div ref={ref} className="menu style-menu" style={{ left: Math.min(at.x, window.innerWidth - 400), top: Math.min(at.y, window.innerHeight - 520) }}>
          <div className="menu-title">Apply to {graphIds.length === 1 ? 'this graph' : `${graphIds.length} graphs`}</div>
          {user.length > 0 && <div className="menu-group">My styles</div>}
          {user.map((s) => row(s, true))}
          <div className="menu-group">Built-in</div>
          {builtins.map((s) => row(s, false))}
          {sourceId && (
            <div className="style-save">
              {naming ? (
                <form onSubmit={(e) => { e.preventDefault(); const st = saveStyle(name, sourceId); if (st) toast(`Saved style “${st.label}”.`); setNaming(false); setName('') }}>
                  <input autoFocus value={name} onChange={(e) => setName(e.target.value)} placeholder="Style name, e.g. Lab house style" />
                  <button className="btn primary" disabled={!name.trim()}>Save</button>
                </form>
              ) : <button className="menu-item" onClick={() => setNaming(true)}><span className="menu-icon"><Icon name="plus" size={14} /></span><span className="menu-label">Save this graph’s look as a style…</span></button>}
            </div>
          )}
        </div>, document.body)}
    </>
  )
}
