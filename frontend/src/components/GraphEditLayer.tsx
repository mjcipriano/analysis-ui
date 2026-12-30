/**
 * "Edit on the graph": point at a part of the drawing to see that it can be changed, click (double-click,
 * right-click, or Tab to it and press Enter) to change it right there.
 */
import { useCallback, useEffect, useMemo, useRef, useState, type RefObject } from 'react'
import { defaultsOf, isVisible } from '../data'
import { withoutSeriesColors } from '../edit/series'
import { hitTest, readScene, TEXT_ROLES, toNatural, type Box, type Role, type Scene, type Shape, type Target } from '../edit/scene'
import type { GraphDef, GraphItem, Sheet } from '../types'
import { OptionFields, PopFooter, Popover, SeriesPopoverBody, TextEdit, type Anchor } from './EditPopovers'
import type { SeriesInfo } from './SeriesControls'

export type DrawingRef = RefObject<{ svg: SVGSVGElement | null; plotly: any }>

interface Open {
  kind: 'text' | 'axis' | 'series' | 'legend' | 'bracket' | 'graph'
  role: Role | null
  series?: string
  anchor: Anchor
  /** natural-pixel box of the part, for in-place text */
  box?: Box
  keyboard?: boolean
}

interface Props {
  paper: RefObject<HTMLDivElement>
  drawing: DrawingRef
  /** changes whenever the drawing on screen changed */
  drawn: number
  item: GraphItem
  def: GraphDef
  sheet?: Sheet
  width: number
  height: number
  scale: number
  /** an annotation tool is in use */
  disabled: boolean
  dataSets?: SeriesInfo
  onChange: (patch: Record<string, any>) => void
  onMore: (option: string) => void
}

const AXIS_OF: Partial<Record<Role, string>> = { x_axis: 'x', y_axis: 'y', y2_axis: 'y2' }
const axisNames = (a: string) => [`${a}_label`, `${a}_min`, `${a}_max`, `${a}_scale`, `${a}_tick_step`, `${a}_break`, `${a}_break_from`, `${a}_break_to`,
  `${a}_break_style`, ...(a === 'x' ? ['x_tick_angle'] : [])]
const QUICK = ['title', 'theme', 'palette', 'colormap', 'font_size', 'width', 'height', 'grid', 'legend_position']
const LEGEND = ['legend_position', 'legend_title', 'legend_size']
const SIGNIFICANCE = ['stat_test', 'stat_comparisons', 'stat_control', 'stat_custom', 'stat_adjust', 'stat_label', 'stat_hide_ns']
const LABELS: Partial<Record<Role, string>> = {
  title: 'Title', subtitle: 'Subtitle', caption: 'Caption', x_label: 'X axis title', y_label: 'Y axis title', y2_label: 'Right axis title',
  x_axis: 'X axis', y_axis: 'Y axis', y2_axis: 'Right Y axis', legend: 'Legend', legend_title: 'Legend', bracket: 'Significance labels', plot: 'Graph settings',
}

function hintFor(t: Target, movable: boolean): string {
  switch (t.role) {
    case 'series': return `${t.series}: click to change colour, symbol, line…${t.inLegend && movable ? ' · drag to move the legend' : ''}`
    case 'legend': case 'legend_title': return `Legend: click for position and title${movable ? ' · drag to move' : ''}`
    case 'x_axis': case 'y_axis': case 'y2_axis': return `${LABELS[t.role]}: click for range, scale and ticks`
    case 'bracket': return 'Click to change the significance labels'
    case 'plot': return ''
    default: return `Click to edit the ${LABELS[t.role]!.toLowerCase()}`
  }
}

/** Where a dropped legend goes: a corner inside the plotting area, or the side of the figure. */
function legendPlace(x: number, y: number, panel: Box): { value: string; label: string } {
  if (x > panel.x + panel.w) return { value: 'right', label: 'Right' }
  if (x < panel.x) return { value: 'left', label: 'Left' }
  if (y < panel.y) return { value: 'top', label: 'Top' }
  if (y > panel.y + panel.h) return { value: 'bottom', label: 'Bottom' }
  const v = y < panel.y + panel.h / 2 ? 't' : 'b', h = x < panel.x + panel.w / 2 ? 'l' : 'r'
  return { value: `inside_${v}${h}`, label: `Inside, ${v === 't' ? 'top' : 'bottom'} ${h === 'l' ? 'left' : 'right'}` }
}

function offered(t: Target, p: Props): boolean {
  const can = (names: string[]) => names.some((n) => p.def.options.some((o) => o.name === n && isVisible(o, p.item.options)))
  if (AXIS_OF[t.role]) return can(axisNames(AXIS_OF[t.role]!))
  if (TEXT_ROLES.includes(t.role)) return can([t.role])
  if (t.role === 'legend' || t.role === 'legend_title') return can(['legend_position', 'legend_title'])
  if (t.role === 'bracket') return can(['stat_test'])
  return true
}

export function GraphEditLayer(props: Props) {
  const { paper, drawing, drawn, item, def, sheet, width, height, scale, dataSets, onChange, onMore } = props
  const [open, setOpen] = useState<Open | null>(null)
  const [hover, setHover] = useState<{ target: Target; x: number; y: number } | null>(null)
  const [drag, setDrag] = useState<{ x: number; y: number; w: number; h: number; label: string } | null>(null)
  const [targets, setTargets] = useState<Target[]>([])
  const cache = useRef<{ key: string; scene: Scene } | null>(null)
  const latest = useRef(props)
  latest.current = props
  const schema = def.options
  const has = useCallback((name: string) => schema.some((o) => o.name === name && isVisible(o, item.options)), [schema, item.options])
  const movable = has('legend_position')

  const metaKey = useMemo(() => JSON.stringify(item.meta ?? null), [item.meta])
  const sceneKey = `${drawn}|${scale}|${width}x${height}|${item.ranKey ?? ''}|${metaKey}`
  const keyRef = useRef(sceneKey)
  keyRef.current = sceneKey
  const getScene = useCallback((): Scene | null => {
    const p = latest.current
    if (!p.paper.current || !p.drawing.current) return null
    if (cache.current?.key !== keyRef.current) {
      try {
        const scene = readScene({ paper: p.paper.current, width: p.width, height: p.height, meta: p.item.meta, options: p.item.options }, p.drawing.current)
        // only offer what this graph has settings for (a pie has no axes)
        cache.current = { key: keyRef.current, scene: { ...scene, targets: scene.targets.filter((t) => offered(t, p)) } }
      } catch (e) {
        console.warn('Could not read the parts of the graph', e)
        return null
      }
    }
    return cache.current!.scene
  }, [])

  // the keyboard route needs the parts listed after every redraw
  useEffect(() => {
    setHover(null)
    const t = window.setTimeout(() => setTargets(getScene()?.targets ?? []), 60)
    return () => window.clearTimeout(t)
  }, [sceneKey, getScene])
  useEffect(() => setOpen(null), [item.graphType, item.engine])

  const openTarget = useCallback((t: Target | null, client: { x: number; y: number }, keyboard = false) => {
    const p = latest.current
    const sch = p.def.options
    const can = (name: string) => sch.some((o) => o.name === name && isVisible(o, p.item.options))
    const role = t?.role ?? 'plot'
    const edge = p.paper.current?.getBoundingClientRect()
    const base: Open = { kind: 'graph', role, anchor: { ...client, avoid: edge && { left: edge.left, right: edge.right } }, keyboard }
    if (t && TEXT_ROLES.includes(role) && can(role)) {
      const n = toNatural(p.paper.current!, p.width)
      base.kind = 'text'
      base.box = t.box
      base.anchor = { x: n.rect.left + t.box.x * n.scale, y: n.rect.top + t.box.y * n.scale, w: t.box.w * n.scale, h: t.box.h * n.scale }
    } else if (AXIS_OF[role] && axisNames(AXIS_OF[role]!).some(can)) {
      base.kind = 'axis'
    } else if (role === 'series') {
      if (p.dataSets?.series.some((s) => s.name === t!.series)) { base.kind = 'series'; base.series = t!.series }
      else if (t!.inLegend && can('legend_position')) base.kind = 'legend'
    } else if ((role === 'legend' || role === 'legend_title') && (can('legend_position') || can('legend_title'))) {
      base.kind = 'legend'
    } else if (role === 'bracket' && can('stat_test')) {
      base.kind = 'bracket'
    }
    setHover(null)
    setOpen(base)
  }, [])

  // ---- mouse: listen on the graph paper, under whatever draws or annotates
  useEffect(() => {
    const el = paper.current
    if (!el) return
    const skip = (e: Event) => latest.current.disabled || !!(e.target as HTMLElement).closest?.('.anno-handle, .anno-edit, .modebar, .notifier-note, .reset-zoom')
    const at = (e: MouseEvent) => {
      const p = latest.current
      const scene = getScene()
      if (!scene) return null
      const q = toNatural(el, p.width).point(e.clientX, e.clientY)
      return { scene, ...q, target: hitTest(scene, q.x, q.y, { x: e.clientX, y: e.clientY }) }
    }
    let frame = 0
    let pressed = false
    const move = (e: MouseEvent) => {
      if (pressed) return
      cancelAnimationFrame(frame)
      if (skip(e) || e.buttons) { setHover(null); el.classList.remove('can-edit'); return }
      frame = requestAnimationFrame(() => {
        const hit = at(e)
        el.classList.toggle('can-edit', !!hit?.target && hit.target.role !== 'plot')
        setHover(hit?.target ? { target: hit.target, x: hit.x, y: hit.y } : null)
      })
    }
    const leave = () => { cancelAnimationFrame(frame); setHover(null); el.classList.remove('can-edit') }
    let cleanup = () => {}
    const down = (e: MouseEvent) => {
      if (e.button !== 0 || skip(e)) return
      const start = at(e)
      if (!start) return
      const target = start.target
      const legend = !!target && (target.role === 'legend' || target.role === 'legend_title' || !!target.inLegend)
        && latest.current.def.options.some((o) => o.name === 'legend_position')
      if (legend) e.preventDefault()                 // no text selection while dragging the legend
      pressed = true
      cancelAnimationFrame(frame)
      const x0 = e.clientX, y0 = e.clientY
      let moved = false
      let place: { value: string; label: string } | null = null
      const dragTo = (ev: MouseEvent) => {
        if (Math.hypot(ev.clientX - x0, ev.clientY - y0) > 5) moved = true
        if (!moved || !legend || !start.scene.panel) return
        const q = toNatural(el, latest.current.width).point(ev.clientX, ev.clientY)
        const box = start.scene.targets.find((t) => t.role === 'legend')?.box ?? target!.box
        place = legendPlace(q.x, q.y, start.scene.panel)
        setHover(null)
        setDrag({ x: q.x, y: q.y, w: box.w, h: box.h, label: place.label })
      }
      const up = (ev: MouseEvent) => {
        cleanup()
        if (ev.button !== 0) return
        if (moved) {
          if (legend && place) latest.current.onChange({ legend_position: place.value })
        } else openTarget(target, { x: ev.clientX, y: ev.clientY })
      }
      cleanup = () => {
        pressed = false
        setDrag(null)
        window.removeEventListener('mousemove', dragTo, true)
        window.removeEventListener('mouseup', up, true)
      }
      window.addEventListener('mousemove', dragTo, true)
      window.addEventListener('mouseup', up, true)
    }
    const menu = (e: MouseEvent) => {
      if (skip(e)) return
      const hit = at(e)
      if (!hit) return
      e.preventDefault()
      openTarget(hit.target, { x: e.clientX, y: e.clientY })
    }
    el.addEventListener('mousemove', move)
    el.addEventListener('mouseleave', leave)
    el.addEventListener('mousedown', down, true)
    el.addEventListener('contextmenu', menu)
    return () => {
      cancelAnimationFrame(frame); cleanup()
      el.removeEventListener('mousemove', move)
      el.removeEventListener('mouseleave', leave)
      el.removeEventListener('mousedown', down, true)
      el.removeEventListener('contextmenu', menu)
    }
  }, [paper, getScene, openTarget])

  const close = (byKey = false) => {
    if (byKey && open?.keyboard) document.querySelector<HTMLElement>(`[data-hotspot="${CSS.escape(`${open.role}:${open.series ?? ''}`)}"]`)?.focus()
    setOpen(null)
  }
  const more = (option: string) => { setOpen(null); onMore(option) }
  const defaults = useMemo(() => defaultsOf(schema), [schema])
  // Reset puts settings back; it never deletes words the user typed
  const settings = (names: string[]) => names.filter((n) => !['title', 'legend_title', 'x_label', 'y_label', 'y2_label'].includes(n))
  const reset = (names: string[]) => onChange(Object.fromEntries(names.filter((n) => schema.some((o) => o.name === n)).map((n) => [n, defaults[n]])))
  const changed = (names: string[]) => names.some((n) => n in defaults && JSON.stringify(item.options[n]) !== JSON.stringify(defaults[n]))

  // ---- what Tab reaches: one stop per part
  const stops = useMemo(() => {
    const order: Role[] = ['title', 'subtitle', 'series', 'legend', 'y_label', 'y_axis', 'x_label', 'x_axis', 'y2_label', 'y2_axis', 'bracket', 'caption', 'plot']
    const seen = new Set<string>()
    const out: { key: string; label: string; target: Target }[] = []
    for (const role of order) {
      // the legend entry stands for its data set when there is one
      for (const t of targets.filter((x) => x.role === role).sort((a, b) => Number(!!b.inLegend) - Number(!!a.inLegend))) {
        const key = `${role}:${t.series ?? ''}`
        if (seen.has(key)) continue
        seen.add(key)
        const label = role === 'series' ? `Edit data set ${t.series}` : role === 'plot' ? 'Graph settings' : `Edit ${LABELS[role]!.toLowerCase()}${TEXT_ROLES.includes(role) && t.text ? ` “${t.text}”` : ''}`
        out.push({ key, label, target: t })
      }
    }
    // a drawing with no plotting area still has its general settings
    if (!seen.has('plot:')) out.push({ key: 'plot:', label: 'Graph settings', target: { role: 'plot', box: { x: 0, y: 0, w: width, h: height } } })
    return out
  }, [targets, width, height])

  const pct = (b: Box) => ({ left: `${(b.x / width) * 100}%`, top: `${(b.y / height) * 100}%`, width: `${(b.w / width) * 100}%`, height: `${(b.h / height) * 100}%` })

  // only while pointing: a lasting highlight would look like part of the style being chosen
  const shownTarget = open ? null : hover?.target
  const outline = () => {
    if (!shownTarget || shownTarget.role === 'plot') return null
    if (shownTarget.role === 'series' && shownTarget.shapes) {
      // every mark of the data set
      const all = targets.filter((t) => t.role === 'series' && t.series === shownTarget.series)
      // a band behind a curve has no useful rectangle: the curve and its points show the data set
      const band = (s: Shape) => s.kind === 'area' && s.box.w > width * 0.35
      const shapes = all.map((t) => t.shapes ?? [{ kind: 'box' as const, box: t.box }])
      const only = shapes.every((list) => list.every(band))
      return shapes.flatMap((list, j) => list.filter((s) => only || !band(s)).map((s, i) => (s.kind === 'line'
        ? s.points.map((run, k) => <polyline key={`${j}-${i}-${k}`} className="edit-line" points={run.map((p) => p.join(',')).join(' ')} />)
        : s.box.w <= 14 && s.box.h <= 14
          ? <circle key={`${j}-${i}`} className="edit-dot" cx={s.box.x + s.box.w / 2} cy={s.box.y + s.box.h / 2} r={Math.max(s.box.w, s.box.h) / 2 + 3} />
          : <rect key={`${j}-${i}`} className="edit-box" x={s.box.x - 2} y={s.box.y - 2} width={s.box.w + 4} height={s.box.h + 4} rx={3} />)))
    }
    const b = shownTarget.box
    return <rect className="edit-box" x={b.x - 2} y={b.y - 2} width={b.w + 4} height={b.h + 4} rx={3} />
  }

  const hint = hover ? hintFor(hover.target, movable) : ''
  const series = open?.kind === 'series' && dataSets?.series.some((s) => s.name === open.series) ? open.series! : null
  const axis = open?.kind === 'axis' ? AXIS_OF[open.role!]! : null
  const textRole = open?.kind === 'text' ? open.role! : null
  const textValue = textRole ? String(item.meta?.texts?.[textRole as 'title'] ?? item.options[textRole] ?? '') || (targets.find((t) => t.role === textRole)?.text ?? '') : ''
  const axisLabel = textRole === 'x_label' || textRole === 'y_label' || textRole === 'y2_label'
  const hidden = dataSets?.series.filter((s) => dataSets.styles[s.name]?.hidden) ?? []

  return (
    <div className="edit-layer">
      <svg className="edit-outline" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" aria-hidden>
        {outline()}
        {drag && <rect className="edit-ghost" x={drag.x - drag.w / 2} y={drag.y - drag.h / 2} width={drag.w} height={drag.h} rx={4} />}
      </svg>
      {stops.map((s) => (
        <button key={s.key} className="hotspot" data-hotspot={s.key} aria-label={s.label} aria-haspopup="dialog" style={pct(s.target.box)}
          onClick={(e) => {
            const r = e.currentTarget.getBoundingClientRect()
            openTarget(s.target, { x: r.left + Math.min(r.width, 40), y: r.top + Math.min(r.height / 2, 40) }, true)
          }} />
      ))}
      {hint && !open && !drag && (
        // the interactive engine shows values at the pointer: there the hint keeps to a corner
        <div className={`edit-hint ${item.engine === 'plotly' ? 'corner' : ''}`} role="tooltip" style={item.engine === 'plotly' ? undefined : {
          left: hover!.x * scale > width * scale - 230 ? undefined : hover!.x * scale + 12,
          right: hover!.x * scale > width * scale - 230 ? Math.max(4, (width - hover!.x) * scale + 12) : undefined,
          top: hover!.y * scale > height * scale - 40 ? hover!.y * scale - 30 : hover!.y * scale + 16,
        }}>{hint}</div>
      )}
      {drag && <div className="edit-hint drop" style={{ left: 8, top: 8 }}>Legend: {drag.label}</div>}

      {textRole && (
        <TextEdit key={textRole} anchor={open!.anchor} label={LABELS[textRole]!} initial={textValue}
          fontSize={Math.max(13, Math.min(22, Math.min(open!.box!.h, open!.box!.w) * scale * 0.8))}
          choices={axisLabel ? [...(item.options[textRole] ? [{ label: 'Automatic', value: '' }] : []), { label: 'Hide', value: ' ' }] : [{ label: 'Remove', value: '' }]}
          onCommit={(v) => onChange({ [textRole]: v })} onClose={close} onMore={() => more(textRole)} />
      )}

      {open && series && (
        <Popover anchor={open.anchor} label={`Data set ${series}`} focusFirst={open.keyboard} onClose={close}
          title={<><i className="series-dot" style={{ background: dataSets!.styles[series]?.color ?? dataSets!.series.find((s) => s.name === series)?.color }} />{series}</>}>
          <SeriesPopoverBody info={dataSets!} name={series} onPick={(name) => setOpen({ ...open, series: name })}
            onLegend={movable ? () => setOpen({ ...open, kind: 'legend', role: 'legend', series: undefined }) : undefined} onMore={() => more('series_styles')} />
        </Popover>
      )}

      {open && axis && (
        <Popover anchor={open.anchor} label={LABELS[open.role!]!} title={LABELS[open.role!]} focusFirst={open.keyboard} onClose={close}>
          <OptionFields names={axisNames(axis)} def={schema} values={item.options} sheet={sheet} onChange={onChange} />
          {!has(`${axis}_min`) && !has(`${axis}_scale`) && <p className="muted small">This axis lists categories, so it has no range or scale.</p>}
          <PopFooter onMore={() => more(has(`${axis}_min`) ? `${axis}_min` : `${axis}_label`)} onReset={() => reset(settings(axisNames(axis)))} canReset={changed(settings(axisNames(axis)))} />
        </Popover>
      )}

      {open?.kind === 'legend' && (
        <Popover anchor={open.anchor} label="Legend" title="Legend" focusFirst={open.keyboard} onClose={close}>
          <OptionFields names={LEGEND} def={schema} values={item.options} sheet={sheet} onChange={onChange} />
          {movable && <p className="muted small">You can also drag the legend to where you want it.</p>}
          {!!dataSets?.series.length && (
            <div className="edit-series-links">
              {dataSets.series.map((s) => (
                <button key={s.name} className="btn mini-series" onClick={() => setOpen({ ...open, kind: 'series', role: 'series', series: s.name })}>
                  <i className="series-dot" style={{ background: dataSets.styles[s.name]?.color ?? s.color }} />{s.name}
                </button>
              ))}
            </div>
          )}
          <PopFooter onMore={() => more('legend_position')} onReset={() => reset(settings(LEGEND))} canReset={changed(settings(LEGEND))} />
        </Popover>
      )}

      {open?.kind === 'bracket' && (
        <Popover anchor={open.anchor} label="Significance labels" title="Significance labels" focusFirst={open.keyboard} onClose={close}>
          <OptionFields names={SIGNIFICANCE} def={schema} values={item.options} sheet={sheet} onChange={onChange} />
          <PopFooter onMore={() => more('stat_test')} onReset={() => reset(['stat_label', 'stat_hide_ns'])} canReset={changed(['stat_label', 'stat_hide_ns'])} />
        </Popover>
      )}

      {open?.kind === 'graph' && (
        <Popover anchor={open.anchor} label="Graph settings" title="Graph" focusFirst={open.keyboard} onClose={close}>
          <OptionFields names={QUICK} def={schema} values={item.options} sheet={sheet}
            onChange={(patch) => onChange('palette' in patch ? { ...patch, group_colors: {}, ...clearedColors(item.options) } : patch)} />
          {hidden.length > 0 && (
            <div className="edit-hidden">
              {hidden.map((s) => <div key={s.name}><span>{s.name} is hidden</span><button className="link" onClick={() => dataSets!.onPatch(s.name, { hidden: undefined })}>Show</button></div>)}
            </div>
          )}
          <PopFooter onMore={() => more('theme')} onReset={() => reset(settings(QUICK))} canReset={changed(settings(QUICK))} />
        </Popover>
      )}
    </div>
  )
}

/** Picking a palette replaces the colours given to single data sets. */
function clearedColors(options: Record<string, any>) {
  const next = withoutSeriesColors(options)
  return next === options ? {} : { series_styles: next.series_styles }
}
