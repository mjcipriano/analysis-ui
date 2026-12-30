import { useState } from 'react'
import type { GraphSeries, OptionDef, SeriesStyle } from '../types'
import { NumberField } from './OptionsForm'
import { Icon } from './ui'

/** Everything needed to edit the looks of a graph's data sets. */
export interface SeriesInfo {
  series: GraphSeries[]
  /** the SeriesStyle keys the graph type honours */
  features: string[]
  styles: Record<string, SeriesStyle>
  /** colours of the current palette */
  swatches: string[]
  /** other graphs of the same table that can take this look */
  others: number
  onPatch: (name: string, patch: Partial<SeriesStyle>) => void
  onReset: (name: string) => void
  onApplyAll: (name: string) => void
  isCustom: (name: string) => boolean
}

const PATTERNS: { value: NonNullable<SeriesStyle['pattern']>; label: string; d: string }[] = [
  { value: 'none', label: 'No pattern', d: '' },
  { value: 'diagonal', label: 'Diagonal lines', d: 'M-2 6L6-2M0 16L16 0M10 18L18 10' },
  { value: 'back_diagonal', label: 'Back diagonal lines', d: 'M-2 10L6 18M0 0L16 16M10-2L18 6' },
  { value: 'cross', label: 'Crossed lines', d: 'M0 16L16 0M0 0L16 16' },
  { value: 'horizontal', label: 'Horizontal lines', d: 'M0 4H16M0 8H16M0 12H16' },
  { value: 'vertical', label: 'Vertical lines', d: 'M4 0V16M8 0V16M12 0V16' },
  { value: 'dots', label: 'Dots', d: 'M4 4h0M12 4h0M8 8h0M4 12h0M12 12h0' },
]

const sizeDef = (name: string, label: string, min: number, max: number): OptionDef =>
  ({ type: 'number', name, label, default: null, nullable: true, min, max, step: 0.25 })

/** the marker shapes a single data set can have */
const SHAPES = [['circle', 'Circle'], ['square', 'Square'], ['triangle', 'Triangle'], ['diamond', 'Diamond'],
  ['circle_open', 'Open circle'], ['square_open', 'Open square'], ['triangle_open', 'Open triangle']]

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return <div className="series-row"><span className="series-label">{label}</span><div className="series-control">{children}</div></div>
}

export function SeriesControls({ info, name }: { info: SeriesInfo; name: string }) {
  const style: SeriesStyle = info.styles[name] ?? {}
  const current = style.color ?? info.series.find((s) => s.name === name)?.color ?? '#888888'
  const has = (f: keyof SeriesStyle) => info.features.includes(f)
  const patch = (p: Partial<SeriesStyle>) => info.onPatch(name, p)
  return (
    <div className="series-controls">
      {has('color') && (
        <Row label="Colour">
          <div className="swatches" role="group" aria-label="Palette colours">
            {info.swatches.slice(0, 10).map((c) => (
              <button key={c} className={`swatch ${current.toLowerCase() === c.toLowerCase() ? 'on' : ''}`} style={{ background: c }}
                aria-label={`Colour ${c}`} aria-pressed={current.toLowerCase() === c.toLowerCase()} title={c} onClick={() => patch({ color: c })} />
            ))}
            <input type="color" aria-label="Any colour" title="Any colour" value={/^#[0-9a-f]{6}$/i.test(current) ? current : '#888888'} onChange={(e) => patch({ color: e.target.value })} />
            {style.color && <button className="link" onClick={() => patch({ color: undefined })}>auto</button>}
          </div>
        </Row>
      )}
      {has('shape') && (
        <Row label="Symbol">
          <select aria-label="Symbol" value={style.shape ?? ''} onChange={(e) => patch({ shape: e.target.value || undefined })}>
            <option value="">As the graph</option>
            {SHAPES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </Row>
      )}
      {has('size') && <Row label="Symbol size"><NumberField def={sizeDef('size', 'Symbol size', 0.5, 30)} value={style.size ?? null} onChange={(v) => patch({ size: v ?? undefined })} /></Row>}
      {has('fill') && (
        <Row label="Fill">
          <select aria-label="Fill" value={style.fill ?? ''} onChange={(e) => patch({ fill: (e.target.value || undefined) as SeriesStyle['fill'] })}>
            <option value="">As the graph</option><option value="solid">Solid</option><option value="open">Open (outline only)</option>
          </select>
        </Row>
      )}
      {has('line_style') && (
        <Row label="Line">
          <select aria-label="Line style" value={style.line_style ?? ''} onChange={(e) => patch({ line_style: (e.target.value || undefined) as SeriesStyle['line_style'] })}>
            <option value="">As the graph</option><option value="solid">Solid</option><option value="dashed">Dashed</option><option value="dotted">Dotted</option>
          </select>
        </Row>
      )}
      {has('line_width') && <Row label="Line width (pt)"><NumberField def={sizeDef('line_width', 'Line width', 0.1, 12)} value={style.line_width ?? null} onChange={(v) => patch({ line_width: v ?? undefined })} /></Row>}
      {has('pattern') && (
        <Row label="Pattern">
          <div className="patterns" role="group" aria-label="Fill pattern">
            {PATTERNS.map((p) => {
              const on = (style.pattern ?? 'none') === p.value
              return (
                <button key={p.value} className={`pattern ${on ? 'on' : ''}`} title={p.label} aria-label={p.label} aria-pressed={on}
                  onClick={() => patch({ pattern: p.value === 'none' ? undefined : p.value })}>
                  <svg width="18" height="18" viewBox="0 0 16 16"><rect width="16" height="16" fill={current} opacity="0.55" /><path d={p.d} stroke="#111" strokeWidth={p.value === 'dots' ? 2.4 : 1.2} strokeLinecap="round" fill="none" /></svg>
                </button>
              )
            })}
          </div>
        </Row>
      )}
      {has('axis') && (
        <Row label="Y axis">
          <div className="segmented">
            <button className={(style.axis ?? 'left') === 'left' ? 'on' : ''} aria-pressed={(style.axis ?? 'left') === 'left'} onClick={() => patch({ axis: undefined })}>Left</button>
            <button className={style.axis === 'right' ? 'on' : ''} aria-pressed={style.axis === 'right'} onClick={() => patch({ axis: 'right' })}>Right</button>
          </div>
        </Row>
      )}
      {has('hidden') && (
        <label className="field check"><input type="checkbox" checked={!!style.hidden} onChange={(e) => patch({ hidden: e.target.checked || undefined })} /><span>Hide this data set</span></label>
      )}
      <div className="series-actions">
        {info.others > 0 && <button className="link" title="Give the data set of this name the same colour, symbol, line and pattern in the other graphs of this table" onClick={() => info.onApplyAll(name)}>Apply to all graphs of this table</button>}
        <span className="grow" />
        <button className="link" disabled={!info.isCustom(name)} onClick={() => info.onReset(name)}>Reset</button>
      </div>
    </div>
  )
}

let lastOpen: string | null = null

/** The "Data sets" section of the options panel: the same controls as clicking a data set on the graph. */
export function SeriesSections({ info }: { info: SeriesInfo }) {
  const [open, setOpen] = useState<string | null>(lastOpen ?? (info.series.length === 1 ? info.series[0].name : null))
  const toggle = (n: string) => { lastOpen = open === n ? null : n; setOpen(lastOpen) }
  return (
    <div className="series-list" data-opt="series_styles">
      {info.series.map((s) => (
        <div key={s.name} className="series-item" data-series={s.name}>
          <button className="series-head" aria-expanded={open === s.name} onClick={() => toggle(s.name)}>
            <Icon name="chevron" size={12} className={open === s.name ? 'rot90' : ''} />
            <i className="series-dot" style={{ background: info.styles[s.name]?.color ?? s.color }} />
            <span className="series-name">{s.name}</span>
            {info.styles[s.name]?.hidden && <span className="muted small">hidden</span>}
            {info.styles[s.name]?.axis === 'right' && <span className="muted small">right axis</span>}
          </button>
          {open === s.name && <SeriesControls info={info} name={s.name} />}
        </div>
      ))}
    </div>
  )
}
