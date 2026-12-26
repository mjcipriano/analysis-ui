import { useEffect, useMemo, useRef, useState } from 'react'
import { favouriteIcons, iconMarkup, recentIcons, searchIcons, toggleFavouriteIcon, type IconLibrary } from '../elements'
import type { IconDef } from '../types'
import { Icon, Spinner } from './ui'

export const ICON_DRAG = 'application/x-aui-icon'

/** A small inline drawing of an icon. */
export function IconThumb({ icon, colors, size = 44 }: { icon: IconDef; colors?: Record<string, string>; size?: number }) {
  return <svg viewBox={icon.viewBox} width={size} height={size} preserveAspectRatio="xMidYMid meet" aria-hidden="true" dangerouslySetInnerHTML={{ __html: iconMarkup(icon, colors) }} />
}

const PAGE = 120
const SIZE_KEY = 'aui-icon-thumb'

/**
 * The icon library: search, categories, favourites, recently used. It floats beside the figure (it is not a
 * dialog), so an icon can be clicked to place it in the visible middle of the figure or dragged onto the spot
 * where it should go. Keyboard: type to search, ↓ into the grid, arrows to move, Enter to place, F to star.
 */
export function IconPicker({ lib, replacing, onPick, onClose }: { lib: IconLibrary | null; replacing?: string; onPick: (icon: IconDef) => void; onClose: () => void }) {
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState<string | null>(null)       // null = all, 'recent', 'fav'
  const [limit, setLimit] = useState(PAGE)
  const [tick, setTick] = useState(0)
  const [thumb, setThumb] = useState(() => { try { const v = Number(localStorage.getItem(SIZE_KEY)); return v >= 28 && v <= 96 ? v : 44 } catch { return 44 } })
  const [hover, setHover] = useState<string | null>(null)
  const input = useRef<HTMLInputElement>(null)
  const grid = useRef<HTMLDivElement>(null)
  useEffect(() => { input.current?.focus() }, [])
  useEffect(() => { setLimit(PAGE); if (grid.current) grid.current.scrollTop = 0 }, [query, category])
  const known = (ids: string[]) => (lib ? ids.map((id) => lib.byId.get(id)).filter((i): i is NonNullable<typeof i> => !!i) : [])
  const recent = useMemo(() => known(recentIcons()), [lib, tick])            // eslint-disable-line react-hooks/exhaustive-deps
  const favIds = useMemo(() => favouriteIcons(), [tick])
  const favs = useMemo(() => known(favIds), [lib, favIds])                  // eslint-disable-line react-hooks/exhaustive-deps
  const special = category === 'recent' || category === 'fav'
  const found = useMemo(() => {
    if (!lib) return []
    if (special && !query.trim()) return category === 'fav' ? favs : recent
    return searchIcons(lib, query, query.trim() || special ? null : category)
  }, [lib, query, category, recent, favs])                                  // eslint-disable-line react-hooks/exhaustive-deps
  const total = lib ? lib.byId.size : 0
  const pick = (icon: IconDef) => { onPick(icon); setTick((t) => t + 1) }
  const star = (id: string) => { toggleFavouriteIcon(id); setTick((t) => t + 1) }
  const setSize = (v: number) => { setThumb(v); try { localStorage.setItem(SIZE_KEY, String(v)) } catch { /* private mode */ } }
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
  /** Arrow keys in the grid: move by one cell, or by one row of the grid as it is laid out right now. */
  const gridKey = (e: React.KeyboardEvent) => {
    const cells = [...(grid.current?.querySelectorAll<HTMLElement>('.icon-cell') ?? [])]
    const at = cells.indexOf((e.target as HTMLElement).closest('.icon-cell') as HTMLElement)
    if (at < 0) return
    const cols = Math.max(1, cells.findIndex((c) => c.offsetTop > cells[0].offsetTop) < 0 ? cells.length : cells.findIndex((c) => c.offsetTop > cells[0].offsetTop))
    let to = at
    if (e.key === 'ArrowRight') to = at + 1
    else if (e.key === 'ArrowLeft') to = at - 1
    else if (e.key === 'ArrowDown') to = at + cols
    else if (e.key === 'ArrowUp') to = at - cols
    else if (e.key === 'Home') to = 0
    else if (e.key === 'End') to = cells.length - 1
    else if ((e.key === 'f' || e.key === 'F') && !e.ctrlKey && !e.metaKey && !e.altKey) { const id = cells[at].dataset.icon; if (id) { e.preventDefault(); star(id) } return }
    else return
    e.preventDefault(); e.stopPropagation()
    if (to < 0) { input.current?.focus(); return }                   // above the first row: back to the search box
    if (to >= cells.length) { if (limit < found.length) setLimit(limit + PAGE); to = cells.length - 1 }
    cells[to].focus()
    cells[to].scrollIntoView({ block: 'nearest' })
  }
  const shown = hover ? lib?.byId.get(hover) : undefined
  return (
    <div className="icon-picker" ref={box} data-testid="icon-picker" style={pos ? { left: pos.x, top: pos.y } : undefined} onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); onClose() } }}>
      <div className="icon-picker-head" onMouseDown={startMove} title="Drag to move this panel">
        <b>{replacing ? `Replace “${replacing}”` : 'Icons'}</b>
        <span className="muted small">{lib ? `${total} icons` : ''}</span>
        <span style={{ flex: 1 }} />
        <label className="icon-size" title="Size of the thumbnails" onMouseDown={(e) => e.stopPropagation()}><Icon name="search" size={11} />
          <input type="range" min={28} max={96} step={4} value={thumb} aria-label="Thumbnail size" data-testid="icon-size" onChange={(e) => setSize(Number(e.target.value))} /></label>
        <button className="icon-btn small" onClick={onClose} title="Close" aria-label="Close icons"><Icon name="x" size={13} /></button>
      </div>
      <div className="icon-picker-search">
        <Icon name="search" size={14} />
        <input ref={input} type="text" value={query} placeholder="Search — e.g. mito, neuron, pipette, T cell, BiTE" aria-label="Search icons" data-testid="icon-search" onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'ArrowDown' || (e.key === 'Enter' && found.length)) { const first = grid.current?.querySelector<HTMLElement>('.icon-cell'); if (first) { e.preventDefault(); if (e.key === 'Enter') pick(found[0]); else first.focus() } } }} />
        {query && <button className="icon-btn small" onClick={() => setQuery('')} aria-label="Clear search"><Icon name="x" size={12} /></button>}
      </div>
      <div className="icon-tabs" data-testid="icon-tabs">
        <button className={category === null ? 'on' : ''} onClick={() => setCategory(null)}>All</button>
        {(favs.length > 0 || category === 'fav') && <button className={category === 'fav' ? 'on' : ''} data-category="fav" onClick={() => setCategory('fav')}>★ Favourites <span className="muted">{favs.length}</span></button>}
        {recent.length > 0 && <button className={category === 'recent' ? 'on' : ''} data-category="recent" onClick={() => setCategory('recent')}>Recent</button>}
        {lib?.categories.map((c) => <button key={c.id} className={category === c.id ? 'on' : ''} data-category={c.id} onClick={() => setCategory(c.id)}>{c.name} <span className="muted">{c.icons.length}</span></button>)}
      </div>
      <div className="icon-grid" ref={grid} data-testid="icon-grid" style={{ gridTemplateColumns: `repeat(auto-fill, minmax(${thumb + 30}px, 1fr))` }} onKeyDown={gridKey}
        onScroll={(e) => { const el = e.currentTarget; if (el.scrollTop + el.clientHeight > el.scrollHeight - 200 && limit < found.length) setLimit(limit + PAGE) }}>
        {!lib && <div className="icon-empty"><Spinner size={18} /></div>}
        {lib && !found.length && <div className="icon-empty muted">{query.trim() ? `No icon matches “${query.trim()}”. Try a shorter or more general word.` : category === 'fav' ? 'No favourites yet: point at an icon and click its star.' : 'No icons here yet.'}</div>}
        {found.slice(0, limit).map((icon) => {
          const cat = lib?.byId.get(icon.id)?.category ?? '', fav = favIds.includes(icon.id)
          return (
            <button key={icon.id} className={`icon-cell ${fav ? 'fav' : ''}`} data-icon={icon.id} title={`${icon.name} — ${cat}${replacing ? ' · click to use' : ' · click to place, or drag onto the figure'}`} draggable={!replacing}
              onMouseEnter={() => setHover(icon.id)} onMouseLeave={() => setHover((h) => (h === icon.id ? null : h))} onFocus={() => setHover(icon.id)}
              onDragStart={(e) => { e.dataTransfer.setData(ICON_DRAG, icon.id); e.dataTransfer.setData('text/plain', icon.name); e.dataTransfer.effectAllowed = 'copy' }} onClick={() => pick(icon)}>
              <IconThumb icon={icon} size={thumb} />
              <span>{icon.name}</span>
              <span className="icon-star" role="button" aria-label={fav ? 'Remove from favourites' : 'Add to favourites'} title={fav ? 'Remove from favourites' : 'Add to favourites (F)'} data-testid="icon-star"
                onClick={(e) => { e.stopPropagation(); e.preventDefault(); star(icon.id) }}>{fav ? '★' : '☆'}</span>
            </button>
          )
        })}
      </div>
      <div className="icon-picker-foot muted small" data-testid="icon-status">
        {shown ? <><b>{shown.name}</b> — {shown.category}{favIds.includes(shown.id) ? ' · ★' : ''}</>
          : replacing ? 'The new icon keeps the position, size and the colours of slots with the same name.' : 'Click to place in the visible middle of the figure, or drag an icon to its place. ↓ from the search box, arrows to move, Enter to place, F to star.'}
      </div>
    </div>
  )
}
