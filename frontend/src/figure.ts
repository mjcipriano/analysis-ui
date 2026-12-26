/** Figure layouts: panels of any kind (graph, image, text, blank), the request sent to the backend,
 *  journal size presets and colour-vision filters. */
import { uid } from './format'
import { layoutCells, layoutRows } from './layoutCells'
import { graphSpec, wireForItem } from './runner'
import type { Catalog, GraphItem, ImagePanel, LayoutItem, LayoutPanel, Sheet, TextPanel } from './types'

export const MM = 25.4
export const IMAGE_ACCEPT = '.png,.jpg,.jpeg,.tif,.tiff,.gif,.webp,.bmp,.svg,image/png,image/jpeg,image/tiff,image/gif,image/webp,image/svg+xml'

/** Typical figure widths. Journals change these: always check the current author guidelines. */
export const JOURNAL_WIDTHS: { group: string; items: { label: string; mm: number }[] }[] = [
  { group: 'Nature-style', items: [{ label: 'Single column', mm: 89 }, { label: '1.5 column', mm: 120 }, { label: 'Double column', mm: 183 }] },
  { group: 'Cell', items: [{ label: 'Single column', mm: 85 }, { label: '1.5 column', mm: 114 }, { label: 'Double column', mm: 174 }] },
  { group: 'Science', items: [{ label: 'Single column', mm: 57 }, { label: 'Double column', mm: 121 }, { label: 'Triple column', mm: 184 }] },
]
/** Printable page height of a Nature-style page (figure plus legend must fit). */
export const MAX_HEIGHT_MM = 247

/** All panels of a layout, in order. `graphIds` stays the source of truth for which graphs are in the
 *  figure (the agent API and graph deletion edit it), so the two are reconciled here: graph panels that are
 *  no longer listed disappear, the listed order is kept, and new graphs are appended. */
export function layoutPanels(l: LayoutItem): LayoutPanel[] {
  if (!l.panels) return l.graphIds.map((g) => ({ id: g, kind: 'graph' as const, graphId: g }))
  const wanted = [...l.graphIds]
  const current = l.panels.filter((p) => p.kind !== 'graph' || wanted.includes(p.graphId))
  const inPanels = current.filter((p): p is Extract<LayoutPanel, { kind: 'graph' }> => p.kind === 'graph').map((p) => p.graphId)
  const order = [...wanted.filter((g) => inPanels.includes(g)), ...wanted.filter((g) => !inPanels.includes(g))]
  let k = 0
  const out: LayoutPanel[] = current.map((p) => {
    if (p.kind !== 'graph') return p
    const g = order[k++]
    return g === p.graphId ? p : { id: g, kind: 'graph' as const, graphId: g }
  })
  for (; k < order.length; k++) out.push({ id: order[k], kind: 'graph', graphId: order[k] })
  return out
}

/** The patch that stores a new panel list (and keeps `graphIds` in step). */
export function panelsPatch(panels: LayoutPanel[]): Pick<LayoutItem, 'panels' | 'graphIds'> {
  return { panels, graphIds: panels.filter((p): p is Extract<LayoutPanel, { kind: 'graph' }> => p.kind === 'graph').map((p) => p.graphId) }
}

export function newImagePanel(img: any): ImagePanel {
  const cal = img.calibration as { pixels_per_unit: number; unit: string } | null
  return {
    id: uid('pi'), kind: 'image', name: String(img.name || 'Image'), src: img.src, preview: img.preview || undefined,
    width: img.width, height: img.height, origWidth: img.original_width || img.width, origHeight: img.original_height || img.height,
    vector: !!img.vector, fit: 'contain', zoom: 1, offsetX: 0, offsetY: 0, border: false, background: '',
    scaleBar: { show: false, length: 50, unit: cal?.unit ?? 'µm', pixelsPerUnit: cal?.pixels_per_unit ?? 0, position: 'bottom-right', color: '#FFFFFF', thickness: 2, label: true, labelSize: 7 },
    caption: { text: '', position: 'bottom-left', color: '#FFFFFF', size: 8 },
    labelColor: '', notes: img.notes ?? [],
  }
}

export function newTextPanel(): TextPanel {
  return { id: uid('pt'), kind: 'text', title: '', body: '', size: 8, align: 'left', valign: 'top' }
}

/** Where the picture goes in a cell (inches) — the same arithmetic as the backend (figures.image_frame). */
export function imageFrame(p: ImagePanel, w: number, h: number) {
  const cover = p.fit === 'cover'
  const s0 = cover ? Math.max(w / p.origWidth, h / p.origHeight) : Math.min(w / p.origWidth, h / p.origHeight)
  const fw = cover ? w : p.origWidth * s0, fh = cover ? h : p.origHeight * s0
  const s = s0 * Math.min(Math.max(p.zoom || 1, 1), 20)
  const visW = Math.min(p.origWidth, fw / s)
  return { fw, fh, s, visiblePx: visW, margin: Math.max(4, 0.04 * Math.min(fw, fh) * 72) / 72 }
}

/** Why the scale bar of an image panel cannot be drawn in a cell of this size (null = fine). */
export function scaleBarProblem(p: ImagePanel, w: number, h: number): string | null {
  const b = p.scaleBar
  if (!b.show) return null
  if (!(b.pixelsPerUnit > 0)) return 'Enter the calibration (pixels per unit) to draw the scale bar.'
  if (!(b.length > 0)) return 'Enter a length above 0.'
  const f = imageFrame(p, w, h)
  if (b.length * b.pixelsPerUnit * f.s > f.fw - 2 * f.margin) return `A ${b.length} ${b.unit} bar is ${Math.round(b.length * b.pixelsPerUnit)} px — wider than the visible part of the image (${Math.round(f.visiblePx)} px). Shorten it or check the calibration.`
  return null
}

export interface BuiltLayout {
  /** request body for /api/layouts/* */
  spec: Record<string, any>
  panels: LayoutPanel[]
  /** rectangles of the panels in inches (w, h) */
  sizes: { w: number; h: number }[]
  rows: number
  heightIn: number
  /** panels that are skipped or not fully drawn, with the reason */
  problems: { id: string; text: string }[]
}

/** The backend request for a layout. `preview` sends the small copies of large images. */
export function buildLayout(l: LayoutItem, s: { items: any[]; sheets: Sheet[]; catalog: Catalog | null }, mode: 'preview' | 'full' | 'key' = 'full'): BuiltLayout {
  const all = layoutPanels(l)
  const panels = all.filter((p) => p.kind !== 'graph' || s.items.some((i) => i.id === p.graphId && i.kind === 'graph'))
  const { cols, cells } = layoutCells(l.template, panels.length, l.cols)
  const rows = layoutRows(cells)
  const cw = (l.width - l.gap * (cols - 1)) / cols
  const sizes = cells.map((c) => ({ w: c.colspan * cw + (c.colspan - 1) * l.gap, h: c.rowspan * l.panelHeight + (c.rowspan - 1) * l.gap }))
  const problems: BuiltLayout['problems'] = []
  const out = panels.map((p, i) => {
    const cell = cells[i]
    if (p.kind === 'graph') {
      const g = s.items.find((x) => x.id === p.graphId) as GraphItem
      if (mode === 'key') return { cell, key: [g.id, g.graphType, g.engine, g.options, s.sheets.find((x) => x.id === g.sheetId)?.version] }
      const def = s.catalog?.graphs.find((d) => d.id === g.graphType)
      const sheet = s.sheets.find((x) => x.id === g.sheetId)
      return { graph: graphSpec(g), data: { columns: def && sheet ? wireForItem(def.options, g.options, sheet) : [] }, cell }
    }
    if (p.kind === 'blank') return { kind: 'blank', cell }
    if (p.kind === 'text') return { kind: 'text', cell, text: { title: p.title, body: p.body, size: p.size, align: p.align, valign: p.valign } }
    const bar = p.scaleBar
    const problem = scaleBarProblem(p, sizes[i].w, sizes[i].h)
    if (problem) problems.push({ id: p.id, text: problem })
    return {
      kind: 'image', cell, ...(p.labelColor ? { label_color: p.labelColor } : {}),
      image: {
        src: mode === 'key' ? p.id : mode === 'preview' ? p.preview ?? p.src : p.src,
        px_width: p.origWidth, px_height: p.origHeight,
        fit: p.fit, zoom: p.zoom, offset_x: p.offsetX, offset_y: p.offsetY, border: p.border, background: p.background || 'none',
        ...(bar.show && !problem ? { scale_bar: { length: bar.length, unit: bar.unit, pixels_per_unit: bar.pixelsPerUnit, position: bar.position, color: bar.color, thickness: bar.thickness, label: bar.label, label_size: bar.labelSize } } : {}),
        ...(p.caption.text.trim() ? { caption: { text: p.caption.text, position: p.caption.position, color: p.caption.color, size: p.caption.size } } : {}),
      },
    }
  })
  const spec = { panels: out, cols, width: l.width, panel_height: l.panelHeight, gap: l.gap, labels: l.labels, label_size: l.labelSize, title: l.title ?? '' }
  const heightIn = rows * l.panelHeight + (rows - 1) * l.gap + (l.title ? 16 * 1.6 / 72 : 0)
  return { spec, panels, sizes, rows, heightIn, problems }
}

/** Panel letters as the backend assigns them: text and blank panels do not use one up. */
export function panelLetters(panels: LayoutPanel[], style: LayoutItem['labels']): string[] {
  let n = 0
  return panels.map((p) => {
    if (p.kind === 'text' || p.kind === 'blank') return ''
    const i = n++
    return style === 'A' ? String.fromCharCode(65 + (i % 26)) : style === 'a' ? String.fromCharCode(97 + (i % 26)) : style === '1' ? String(i + 1) : ''
  })
}

/** Colour-vision-deficiency simulations (Machado, Oliveira & Fernandes 2009, severity 1.0; applied in linear RGB). */
export const CVD: { id: string; label: string; matrix?: string }[] = [
  { id: 'none', label: 'Normal' },
  { id: 'deuteranopia', label: 'Deuteranopia', matrix: '0.367322 0.860646 -0.227968 0 0  0.280085 0.672501 0.047413 0 0  -0.011820 0.042940 0.968881 0 0  0 0 0 1 0' },
  { id: 'protanopia', label: 'Protanopia', matrix: '0.152286 1.052583 -0.204868 0 0  0.114503 0.786281 0.099216 0 0  -0.003882 -0.048116 1.051998 0 0  0 0 0 1 0' },
  { id: 'tritanopia', label: 'Tritanopia', matrix: '1.255528 -0.076749 -0.178779 0 0  -0.078411 0.930809 0.147602 0 0  0.004733 0.691367 0.303900 0 0  0 0 0 1 0' },
  { id: 'grey', label: 'Greyscale', matrix: '0.2126 0.7152 0.0722 0 0  0.2126 0.7152 0.0722 0 0  0.2126 0.7152 0.0722 0 0  0 0 0 1 0' },
]
