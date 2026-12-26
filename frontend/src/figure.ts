/** Figure layouts: panels of any kind (graph, image, text, blank), the request sent to the backend,
 *  journal size presets and colour-vision filters. */
import { uid } from './format'
import { layoutCells, layoutRows } from './layoutCells'
import { graphSpec, wireForItem } from './runner'
import type { Catalog, GraphItem, ImageAnnotation, ImagePanel, LaneLabels, LayoutItem, LayoutPanel, MarkerLabels, Sheet, TextPanel } from './types'

export const MM = 25.4
export const IMAGE_ACCEPT = '.png,.jpg,.jpeg,.tif,.tiff,.gif,.webp,.bmp,.svg,.pdf,image/png,image/jpeg,image/tiff,image/gif,image/webp,image/svg+xml,application/pdf'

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
    ...(img.pdf ? { pdf: { page: img.page ?? 1, pages: img.pages ?? 1 } } : {}),
  }
}

/** Swap the file of an image panel for a newly imported one (`img`: the reply of the image import) and keep
 *  everything else: fit, crop, border, scale bar, caption, annotations and labels. Mirrors
 *  `figures.replace_image` of the backend. */
export function replaceImage(p: ImagePanel, img: any): { panel: ImagePanel; notes: string[] } {
  const nw = img.original_width || img.width, nh = img.original_height || img.height
  const notes: string[] = []
  const sameShape = Math.abs(nw / nh - p.origWidth / p.origHeight) <= 0.01 * (p.origWidth / p.origHeight)
  const samePixels = nw === p.origWidth && nh === p.origHeight
  const marked = !!p.annotations?.length || !!p.markers?.labels.length || !!p.lanes?.labels.length
  if (!sameShape && marked) notes.push(`The new image has a different shape (${nw} × ${nh} px instead of ${p.origWidth} × ${p.origHeight} px): annotations and labels kept their relative positions — check them.`)
  let scaleBar = p.scaleBar
  const cal = img.calibration as { pixels_per_unit: number; unit: string } | null
  if (cal?.pixels_per_unit) {
    scaleBar = { ...scaleBar, pixelsPerUnit: cal.pixels_per_unit, unit: cal.unit || scaleBar.unit }
    notes.push(`The scale-bar calibration was read from the new file (${cal.pixels_per_unit} px per ${cal.unit || 'unit'}).`)
  } else if (!samePixels && scaleBar.pixelsPerUnit > 0) notes.push('The new image has a different pixel size: check the scale-bar calibration.')
  const { pdf: _pdf, preview: _preview, ...rest } = p
  return {
    panel: {
      ...rest, name: String(img.name || p.name), src: img.src, ...(img.preview ? { preview: img.preview } : {}),
      width: img.width, height: img.height, origWidth: nw, origHeight: nh, vector: !!img.vector, scaleBar, notes: img.notes ?? [],
      ...(img.pdf ? { pdf: { page: img.page ?? 1, pages: img.pages ?? 1 } } : {}),
    },
    notes,
  }
}

/** What "Match image settings" copies from one image panel to another: how the picture is fitted and
 *  cropped, border and background, the look of the scale bar and of the caption, and the panel-letter colour.
 *  Not copied: the picture, its name, the caption text, annotations and blot labels. The calibration
 *  (pixels per unit) belongs to the file, so it is copied only when both files have the same pixel size
 *  — which is the case for the channels of one acquisition — and the target has none of its own. */
export function matchImageSettings(from: ImagePanel, to: ImagePanel): { panel: ImagePanel; calibration: 'kept' | 'copied' | 'missing' } {
  const samePixels = from.origWidth === to.origWidth && from.origHeight === to.origHeight
  let ppu = to.scaleBar.pixelsPerUnit, calibration: 'kept' | 'copied' | 'missing' = 'kept'
  if (!(ppu > 0)) {
    if (samePixels && from.scaleBar.pixelsPerUnit > 0) { ppu = from.scaleBar.pixelsPerUnit; calibration = 'copied' }
    else calibration = 'missing'
  }
  const unit = calibration === 'kept' && to.scaleBar.pixelsPerUnit > 0 && to.scaleBar.unit !== from.scaleBar.unit ? to.scaleBar.unit : from.scaleBar.unit
  return {
    panel: {
      ...to, fit: from.fit, zoom: from.zoom, offsetX: from.offsetX, offsetY: from.offsetY, border: from.border, background: from.background,
      labelColor: from.labelColor,
      // a bar in another unit than the target's calibration would be wrong: then the target keeps its own length too
      scaleBar: { ...from.scaleBar, pixelsPerUnit: ppu, unit, length: unit === from.scaleBar.unit ? from.scaleBar.length : to.scaleBar.length },
      caption: { ...from.caption, text: to.caption.text },
    },
    calibration,
  }
}

export const newMarkers = (): MarkerLabels => ({ side: 'left', labels: [], unit: 'kDa', size: 7, color: '#111111', tick: true })
export const newLanes = (): LaneLabels => ({ labels: [], left: 0.05, right: 0.95, rotation: 0, size: 7, color: '#111111' })

/** Split a typed list ("250, 150, 100" — commas, semicolons or new lines) into its entries. */
export function splitList(text: string): string[] {
  return text.split(/[,;\n]/).map((t) => t.trim()).filter((t) => t !== '')
}

/** New marker labels for a typed list: a label that keeps its place in the list keeps its position;
 *  positions of a first list are spread evenly from top to bottom. */
export function markerList(texts: string[], old: MarkerLabels['labels']): MarkerLabels['labels'] {
  const fresh = old.length === 0
  return texts.map((text, i) => {
    if (i < old.length) return { text, y: old[i].y }
    if (fresh) return { text, y: Math.round((0.08 + (texts.length > 1 ? (0.84 * i) / (texts.length - 1) : 0.42)) * 1000) / 1000 }
    const last = old[old.length - 1].y
    return { text, y: Math.round(Math.min(0.98, last + (i - old.length + 1) * Math.max(0.02, (0.98 - last) / (texts.length - old.length + 1))) * 1000) / 1000 }
  })
}

let measure: CanvasRenderingContext2D | null | undefined
/** Approximate width of a line of text in points (the exports use Liberation Sans / Arial). */
export function textWidthPt(text: string, size: number): number {
  if (measure === undefined) measure = typeof document === 'undefined' ? null : document.createElement('canvas').getContext('2d')
  if (!measure) return text.length * size * 0.55
  measure.font = '100px "Liberation Sans", Arial, Helvetica, sans-serif'
  return measure.measureText(text).width * size / 100
}

/** Room the marker column and the lane row take from the cell, in inches (left, right, top): an estimate of
 *  `figures.label_insets` of the backend, used only for warnings — the preview shows the real geometry. */
export function labelInsets(p: ImagePanel): { left: number; right: number; top: number } {
  let left = 0, right = 0, top = 0
  const m = p.markers
  if (m && m.labels.some((l) => l.text.trim())) {
    const widest = Math.max(...m.labels.map((l) => textWidthPt(l.text, m.size)), textWidthPt(m.unit, m.size))
    const col = (widest + 2 + (m.tick ? 4 : 0) + 1) / 72
    if (m.side === 'left') left = col; else right = col
    top = m.unit.trim() ? (m.size * 1.3 + 3) / 72 : m.size * 0.45 / 72
  }
  const l = p.lanes
  if (l && l.labels.some((t) => t.trim())) {
    const widest = Math.max(...l.labels.map((t) => textWidthPt(t, l.size)))
    const tall = l.rotation === 0 ? l.size * 1.2 : l.rotation === 90 ? widest + 1 : (widest + l.size * 0.9) * Math.SQRT1_2 + 1
    top = Math.max(top, (tall + 3) / 72)
  }
  return { left, right, top }
}

/** The annotations of an image panel as the backend wants them. */
function annotationSpec(a: ImageAnnotation): Record<string, any> {
  return a.kind === 'text'
    ? { kind: a.kind, x: a.x, y: a.y, text: a.text, size: a.size, color: a.color, bold: a.bold, align: a.align }
    : a.kind === 'arrowhead'
      ? { kind: a.kind, x: a.x, y: a.y, x2: a.x2, y2: a.y2, color: a.color, size: a.size }
      : { kind: a.kind, x: a.x, y: a.y, x2: a.x2, y2: a.y2, color: a.color, width: a.width }
}

export function newTextPanel(): TextPanel {
  return { id: uid('pt'), kind: 'text', title: '', body: '', size: 8, align: 'left', valign: 'top' }
}

/** Where the picture goes in a cell (inches) — the same arithmetic as the backend (figures.image_frame),
 *  after the room for marker and lane labels has been taken off. */
export function imageFrame(p: ImagePanel, cellW: number, cellH: number) {
  const inset = labelInsets(p)
  const w = Math.max(0.2, cellW - inset.left - inset.right), h = Math.max(0.2, cellH - inset.top)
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
  /** rectangles of the panels on the page in inches */
  rects: { x: number; y: number; w: number; h: number }[]
  rows: number
  heightIn: number
  /** panels that are skipped or not fully drawn, with the reason */
  problems: { id: string; text: string }[]
}

/** The backend request for a layout. `preview` sends the small copies of large images. */
export function buildLayout(l: LayoutItem, s: { items: any[]; sheets: Sheet[]; catalog: Catalog | null }, mode: 'preview' | 'full' | 'key' = 'full'): BuiltLayout {
  if (l.canvas) return buildCanvas(l, mode)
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
        ...(p.annotations?.length ? { annotations: p.annotations.map(annotationSpec) } : {}),
        ...(p.markers?.labels.some((m) => m.text.trim()) ? { markers: { side: p.markers.side, labels: p.markers.labels, unit: p.markers.unit, size: p.markers.size, color: p.markers.color, tick: p.markers.tick } } : {}),
        ...(p.lanes?.labels.some((t) => t.trim()) ? { lanes: { labels: p.lanes.labels, left: p.lanes.left, right: p.lanes.right, rotation: p.lanes.rotation, size: p.lanes.size, color: p.lanes.color } } : {}),
      },
    }
  })
  // Free elements are drawn by the app itself on top of the preview (so that dragging them is immediate);
  // the server draws them in every export.
  const elements = mode === 'full' ? elementSpec(l) : undefined
  const spec = { panels: out, cols, width: l.width, panel_height: l.panelHeight, gap: l.gap, labels: l.labels, label_size: l.labelSize, title: l.title ?? '', ...(elements ? { elements } : {}) }
  const heightIn = rows * l.panelHeight + (rows - 1) * l.gap + (l.title ? 16 * 1.6 / 72 : 0)
  const top = l.title ? 16 * 1.6 / 72 : 0
  const rects = cells.map((c, i) => ({ x: c.col * (cw + l.gap), y: top + c.row * (l.panelHeight + l.gap), w: sizes[i].w, h: sizes[i].h }))
  return { spec, panels, sizes, rects, rows, heightIn, problems }
}

/** The elements of a layout as the backend wants them (without the app's own bookkeeping). */
function elementSpec(l: LayoutItem): Record<string, any>[] | undefined {
  return l.elements?.length ? l.elements.map(({ id: _id, locked: _l, group: _g, ...e }) => { const { preview: _p, ...rest } = e as any; return rest }) : undefined
}

export const CANVAS_MIN_MM = 20, CANVAS_MAX_MM = 1000
/** The page colour of a schematic canvas: a colour, or null for a transparent page. */
export function canvasBackground(l: LayoutItem): string | null {
  const b = l.canvas?.background ?? ''
  return b === 'transparent' ? null : /^#[0-9A-Fa-f]{6}$/.test(b) ? b.toUpperCase() : '#FFFFFF'
}
/** A schematic: a figure without panels — one free page of a chosen size for text, icons, shapes and images. */
function buildCanvas(l: LayoutItem, mode: 'preview' | 'full' | 'key'): BuiltLayout {
  const heightIn = Math.min(Math.max(l.canvas!.height || 4, CANVAS_MIN_MM / MM), CANVAS_MAX_MM / MM)
  const bg = canvasBackground(l)
  const elements = mode === 'full' ? elementSpec(l) : undefined
  const spec = { panels: [], width: l.width, canvas: { height: heightIn }, labels: 'none', ...(bg ? { background: bg } : { transparent: true }), ...(elements ? { elements } : {}) }
  return { spec, panels: [], sizes: [], rects: [], rows: 0, heightIn, problems: [] }
}
/** What a new schematic canvas stores (for `addLayout`): sizes in millimetres. */
export function canvasPatch(widthMm: number, heightMm: number, background = ''): Pick<LayoutItem, 'width' | 'canvas' | 'graphIds' | 'panels' | 'labels'> {
  const clamp = (v: number) => Math.min(Math.max(v, CANVAS_MIN_MM), CANVAS_MAX_MM)
  return { graphIds: [], panels: [], labels: 'none', width: Math.round(clamp(widthMm) / MM * 10000) / 10000, canvas: { height: Math.round(clamp(heightMm) / MM * 10000) / 10000, ...(background ? { background } : {}) } }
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

/** Where the picture of every image panel is on the composed page, read from the preview itself
 *  (the n-th `data-role="image"` element belongs to the n-th image panel): the frame as fractions of the
 *  page and the visible part of the picture in reference pixels. */
export interface PictureFrame { x: number; y: number; w: number; h: number; sx: number; sy: number; sw: number; sh: number }
export function pictureFrames(svg: string | undefined): PictureFrame[] {
  if (!svg) return []
  const page = /<svg[^>]*\bviewBox="0 0 ([\d.]+) ([\d.]+)"/.exec(svg)
  if (!page) return []
  const W = Number(page[1]), H = Number(page[2])
  const out: PictureFrame[] = []
  const re = /<svg data-role="image" x="([-\d.]+)" y="([-\d.]+)" width="([\d.]+)" height="([\d.]+)" viewBox="([-\d.]+) ([-\d.]+) ([\d.]+) ([\d.]+)"/g
  for (let m = re.exec(svg); m; m = re.exec(svg)) {
    const v = m.slice(1).map(Number)
    out.push({ x: v[0] / W, y: v[1] / H, w: v[2] / W, h: v[3] / H, sx: v[4], sy: v[5], sw: v[6], sh: v[7] })
  }
  return out
}
