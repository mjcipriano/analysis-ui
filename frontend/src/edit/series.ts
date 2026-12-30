/** Per-data-set looks (the `series_styles` option) and the right-hand axis options. */
import type { GraphSeries, SeriesStyle } from '../types'

/** options that name data sets or describe their right-hand axis: they belong to one graph, not to a look */
export const SERIES_DATA_OPTIONS = ['series_styles', 'y2_label', 'y2_min', 'y2_max', 'y2_scale']

/** what "the same look" means between data sets (never the axis or whether it is hidden) */
export const LOOK_KEYS: (keyof SeriesStyle)[] = ['color', 'shape', 'size', 'line_style', 'line_width', 'pattern', 'fill']

export type SeriesStyles = Record<string, SeriesStyle>

export const stylesOf = (options: Record<string, any>): SeriesStyles =>
  options.series_styles && typeof options.series_styles === 'object' ? options.series_styles : {}

/** `series_styles` with one data set changed; a key set to undefined (or '') is removed. */
export function patchSeries(options: Record<string, any>, name: string, patch: Partial<SeriesStyle>): SeriesStyles {
  const all = { ...stylesOf(options) }
  const next: Record<string, any> = { ...all[name], ...patch }
  for (const k of Object.keys(next)) if (next[k] === undefined || next[k] === null || next[k] === '' || (k === 'hidden' && !next[k])) delete next[k]
  if (Object.keys(next).length) all[name] = next
  else delete all[name]
  return all
}

/** Options that put one data set back to how the graph draws it by itself. */
export function resetSeries(options: Record<string, any>, name: string): Record<string, any> {
  const series_styles = { ...stylesOf(options) }
  delete series_styles[name]
  const group_colors = { ...(options.group_colors ?? {}) }
  delete group_colors[name]
  return { series_styles, ...(options.group_colors ? { group_colors } : {}) }
}

/** Choosing a palette gives every data set its palette colour again. */
export function withoutSeriesColors(options: Record<string, any>): Record<string, any> {
  const all = stylesOf(options)
  if (!Object.values(all).some((s) => s?.color)) return options
  const next: SeriesStyles = {}
  for (const [name, style] of Object.entries(all)) {
    const { color: _color, ...rest } = style
    if (Object.keys(rest).length) next[name] = rest
  }
  return { ...options, series_styles: next }
}

/** The individual looks of a graph's data sets in drawing order, for "Copy this graph's look". */
export function looksByOrder(options: Record<string, any>, series: GraphSeries[] | undefined): SeriesStyle[] {
  const styles = stylesOf(options)
  return (series ?? []).map((s) => {
    const own: Record<string, any> = { ...styles[s.name] }
    if (!own.color && options.group_colors?.[s.name]) own.color = options.group_colors[s.name]
    return Object.fromEntries(LOOK_KEYS.filter((k) => own[k] !== undefined).map((k) => [k, own[k]])) as SeriesStyle
  })
}

/** Lay looks over the data sets of another graph: the first look on its first data set, and so on. */
export function applyLooks(options: Record<string, any>, series: GraphSeries[] | undefined, looks: SeriesStyle[]): Record<string, any> {
  let out = options
  series?.forEach((s, i) => {
    if (looks[i] && Object.keys(looks[i]).length) out = { ...out, series_styles: patchSeries(out, s.name, looks[i]) }
  })
  return out
}
