let plotlyPromise: Promise<any> | null = null

/** Plotly.js is large, so it is loaded only when it is first needed. */
export const loadPlotly = () => (plotlyPromise ??= import('plotly.js-dist-min').then((m) => m.default ?? m))

/** A static image (data URL) of a figure, for the server's exports and figure layouts. */
export async function plotlyImage(args: { figure: any; format: 'svg' | 'png' | 'jpg'; width: number; height: number; scale?: number }): Promise<string> {
  const Plotly = await loadPlotly()
  const layout = { ...(args.figure.layout ?? {}), width: args.width, height: args.height, autosize: false }
  return Plotly.toImage({ data: args.figure.data ?? [], layout }, { format: args.format === 'jpg' ? 'jpeg' : args.format, width: args.width, height: args.height, scale: args.scale ?? 1 })
}
