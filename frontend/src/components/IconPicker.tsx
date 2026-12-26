import { useEffect, useMemo, useRef, useState } from 'react'
import { iconMarkup, recentIcons, searchIcons, type IconLibrary } from '../elements'
import type { IconDef } from '../types'
import { Icon, Spinner } from './ui'

export const ICON_DRAG = 'application/x-aui-icon'

/** A small inline drawing of an icon. */
export function IconThumb({ icon, colors, size = 44 }: { icon: IconDef; colors?: Record<string, string>; size?: number }) {
  return <svg viewBox={icon.viewBox} width={size} height={size} preserveAspectRatio="xMidYMid meet" aria-hidden="true" dangerouslySetInnerHTML={{ __html: iconMarkup(icon, colors) }} />
}

const PAGE = 120

/**
 * The icon library: search, categories, recently used. It floats beside the figure (it is not a dialog), so an
 * icon can be clicked to place it in the middle of the figure or dragged onto the spot where it should go.
 */
export function IconPicker({ lib, replacing, onPick, onClose }: { lib: IconLibrary | null; replacing?: string; onPick: (icon: IconDef) => void; onClose: () => void }) {
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState<string | null>(null)       // null = all, 'recent'
  const [limit, setLimit] = useState(PAGE)
  const [tick, setTick] = useState(0)
  const input = useRef<HTMLInputElement>(null)
  const grid = useRef<HTMLDivElement>(null)
  useEffect(() => { input.current?.focus() }, [])
  useEffect(() => { setLimit(PAGE); if (grid.current) grid.current.scrollTop = 0 }, [query, category])
  const recent = useMemo(() => (lib ? recentIcons().map((id) => lib.byId.get(id)).filter((i): i is NonNullable<typeof i> => !!i) : []), [lib, tick])
  const found = useMemo(() => {
    if (!lib) return []
    if (category === 'recent' && !query.trim()) return recent
    return searchIcons(lib, query, query.trim() || category === 'recent' ? null : category)
  }, [lib, query, category, recent])
  const total = lib ? lib.byId.size : 0
  const pick = (icon: IconDef) => { onPick(icon); setTick((t) => t + 1) }
  // the panel can be moved out of the way by its title bar
  const [pos, setPos] = useState<{ x: number; y: number } | null>(null)
  const box = useRef<HTMLDivElement>(null)
  const startMove = (e: React.MouseEvent) => {
    if ((e.target as HTMLElement).closest('button') || !box.current) return
    e.preventDefault()
    const r = box.current.getBoundingClientRect(), dx = e.clientX - r.left, dy = e.clientY - r.top
    const move = (ev: MouseEvent) => setPos({ x: Math.max(0, Math.min(window.innerWidth - 80, ev.clientX - dx)), y: Math.max(0, Math.min(window.innerHeight - 40, ev.clientY - dy)) })
    const up = () => { window.removeEventListener('mousemove', move); window.removeEventListener('mouseup', up) }
    window.addEventListener('mousemove', move); window.addEventListener('mouseup', up)
  }
  return (
    <div className="icon-picker" ref={box} data-testid="icon-picker" style={pos ? { left: pos.x, top: pos.y } : undefined} onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); onClose() } }}>
      <div className="icon-picker-head" onMouseDown={startMove} title="Drag to move this panel">
        <b>{replacing ? `Replace “${replacing}”` : 'Icons'}</b>
        <span className="muted small">{lib ? `${total} icons` : ''}</span>
        <span style={{ flex: 1 }} />
        <button className="icon-btn small" onClick={onClose} title="Close" aria-label="Close icons"><Icon name="x" size={13} /></button>
      </div>
      <div className="icon-picker-search">
        <Icon name="search" size={14} />
        <input ref={input} type="text" value={query} placeholder="Search — e.g. mito, neuron, pipette, T cell" aria-label="Search icons" data-testid="icon-search" onChange={(e) => setQuery(e.target.value)} />
        {query && <button className="icon-btn small" onClick={() => setQuery('')} aria-label="Clear search"><Icon name="x" size={12} /></button>}
      </div>
      <div className="icon-tabs" data-testid="icon-tabs">
        <button className={category === null ? 'on' : ''} onClick={() => setCategory(null)}>All</button>
        {recent.length > 0 && <button className={category === 'recent' ? 'on' : ''} onClick={() => setCategory('recent')}>Recent</button>}
        {lib?.categories.map((c) => <button key={c.id} className={category === c.id ? 'on' : ''} data-category={c.id} onClick={() => setCategory(c.id)}>{c.name} <span className="muted">{c.icons.length}</span></button>)}
      </div>
      <div className="icon-grid" ref={grid} data-testid="icon-grid" onScroll={(e) => { const el = e.currentTarget; if (el.scrollTop + el.clientHeight > el.scrollHeight - 200 && limit < found.length) setLimit(limit + PAGE) }}>
        {!lib && <div className="icon-empty"><Spinner size={18} /></div>}
        {lib && !found.length && <div className="icon-empty muted">{query.trim() ? `No icon matches “${query.trim()}”. Try a shorter or more general word.` : 'No icons here yet.'}</div>}
        {found.slice(0, limit).map((icon) => (
          <button key={icon.id} className="icon-cell" data-icon={icon.id} title={`${icon.name}${replacing ? ' — click to use' : ' — click to place, or drag onto the figure'}`} draggable={!replacing}
            onDragStart={(e) => { e.dataTransfer.setData(ICON_DRAG, icon.id); e.dataTransfer.setData('text/plain', icon.name); e.dataTransfer.effectAllowed = 'copy' }} onClick={() => pick(icon)}>
            <IconThumb icon={icon} />
            <span>{icon.name}</span>
          </button>
        ))}
      </div>
      <div className="icon-picker-foot muted small">{replacing ? 'The new icon keeps the position, size and the colours of slots with the same name.' : 'Click to place in the middle of the figure, or drag an icon to its place. Colours can be changed after placing.'}</div>
    </div>
  )
}
