export type ColType = 'continuous' | 'nominal' | 'ordinal'
export type Cell = number | string | null
export type Engine = 'matplotlib' | 'ggplot2' | 'plotly'

/** The layout of a data table. Tables without a kind (imported files, older projects) are "general" tables:
 *  analyses and graphs see their columns exactly as they are. */
export type TableKind = 'xy' | 'column' | 'grouped' | 'contingency' | 'survival' | 'parts' | 'variables' | 'nested'
/** What the value cells hold: individual values, or a mean, an error and n that were calculated elsewhere. */
export type EntryFormat = 'replicates' | 'mean_sd_n' | 'mean_sem_n'
/** What a column of a structured table holds. Plain value columns (e.g. one group of a column table) have no role. */
export type ColRole = 'x' | 'title' | 'y' | 'mean' | 'sd' | 'sem' | 'n'

export interface TableSpec {
  kind: TableKind
  entry?: EntryFormat
  /** column tables: each row is one subject (or matched set) */
  paired?: boolean
  /** grouped tables: names of the two factors (rows and column groups) */
  rowFactor?: string
  colFactor?: string
  /** XY tables: name of the measured quantity */
  yTitle?: string
}

export interface Column {
  /** structure of a table with a kind: see tables.ts */
  role?: ColRole
  /** name of the data set (group) this subcolumn belongs to */
  set?: string
  /** position of the subcolumn within its data set */
  sub?: number
  /** nested tables: name of the subgroup (e.g. the animal) */
  subName?: string
  id: string
  name: string
  type: ColType
  values: Cell[]
  /** explicit level order for nominal / ordinal columns */
  levels?: string[]
  /** true once the user picked the type by hand (stops auto-detection) */
  typeLocked?: boolean
  /** rows whose value is kept in the table but left out of analyses and graphs */
  excluded?: number[]
}

export interface Sheet extends Partial<TableSpec> {
  id: string
  name: string
  columns: Column[]
  nrows: number
  /** bumped on every data change; analyses re-run when it differs */
  version: number
}

export interface OptionDef {
  type: 'variable' | 'variables' | 'choice' | 'bool' | 'number' | 'integer' | 'text' | 'level' | 'color' | 'group_colors' | 'annotations' | 'series_styles'
  name: string
  label: string
  default: any
  section?: string
  visible?: Record<string, any>
  help?: string
  /** longer teaching text shown in the info popover */
  info?: string
  /** explanation of each choice value */
  choice_help?: Record<string, string>
  permitted?: ColType[]
  required?: boolean
  min?: number | null
  max?: number | null
  step?: number | null
  nullable?: boolean
  placeholder?: string
  multiline?: boolean
  choices?: { value: string; label: string }[]
  sources?: string[]
}

export interface AnalysisDef {
  id: string
  name: string
  category: string
  engine: 'python' | 'r'
  description: string
  keywords: string
  options: OptionDef[]
  guide?: Guide | null
  available: boolean
  unavailable_reason: string | null
}

export interface GraphDef {
  id: string
  name: string
  category: string
  description: string
  render_type: string
  icon: string
  options: OptionDef[]
  guide?: Guide | null
}

export interface Palette { id: string; label: string; colors: string[]; sequential?: boolean }
export interface Theme { id: string; label: string; bg: string; panel_bg: string; text: string; axis: string; grid_color: string; grid: string; frame: string }

export interface Catalog {
  version: string
  engines: { python: boolean; r: boolean; r_version: string | null; r_hint?: string; plotly?: { available: boolean; export: boolean } }
  analysis_categories: string[]
  analyses: AnalysisDef[]
  graph_categories: string[]
  graphs: GraphDef[]
  palettes: Palette[]
  colormaps: Palette[]
  themes: Theme[]
  stylesets: StyleSet[]
  glossary: GlossaryTerm[]
  chooser: Chooser
  figure_guide?: { title: string; summary: string; topics: { id: string; title: string; text?: string[]; points?: string[] }[] }
  ai: { configured: boolean; base_url: string; model: string; has_key: boolean }
  transforms: { id: string; label: string; group: string }[]
  import_extensions: string[]
  image_extensions?: string[]
  /** set by the desktop application */
  desktop?: { native: boolean; save_dialog: boolean; zoom?: boolean } | null
}

export type ResultElement =
  | { type: 'heading'; text: string }
  | { type: 'text'; title?: string | null; content: string; kind: 'note' | 'summary' | 'warning' }
  | { type: 'table'; title: string; columns: { key: string; label: string; format: string }[]; rows: Record<string, any>[]; footnotes: string[] }
  | { type: 'plot'; title: string; svg: string }
  | { type: 'graph'; label: string; graph: { type: string; options: Record<string, any> } }

export interface Results { elements: ResultElement[]; warnings: string[] }

export type RunStatus = 'idle' | 'running' | 'ok' | 'error' | 'incomplete'

export interface AnalysisItem {
  id: string
  kind: 'analysis'
  sheetId: string
  analysisId: string
  name: string
  options: Record<string, any>
  status: RunStatus
  results?: Results
  message?: string
  /** signature of (options, data version) of the last finished run */
  ranKey?: string
}

/** How one data set of a graph looks. Every key is optional: absent = as the graph type, theme and palette draw it. */
export interface SeriesStyle {
  color?: string
  /** one of the `point_shape` choices */
  shape?: string
  size?: number
  line_style?: 'solid' | 'dashed' | 'dotted'
  line_width?: number
  pattern?: 'none' | 'diagonal' | 'back_diagonal' | 'cross' | 'horizontal' | 'vertical' | 'dots'
  fill?: 'solid' | 'open'
  axis?: 'left' | 'right'
  hidden?: boolean
}

export interface GraphSeries { name: string; color: string; axis?: 'left' | 'right'; hidden?: boolean }

/** What the server says about a drawn graph. */
export interface GraphMeta {
  groups: { name: string; color: string }[]
  warnings: string[]
  /** the data sets of the graph, in drawing order */
  series?: GraphSeries[]
  /** the titles as drawn (automatic ones filled in) */
  texts?: { title?: string; x_label?: string; y_label?: string; y2_label?: string }
  /** the SeriesStyle keys this graph type honours */
  series_features?: (keyof SeriesStyle)[]
}

export interface GraphItem {
  id: string
  kind: 'graph'
  sheetId: string
  graphType: string
  engine: Engine
  name: string
  options: Record<string, any>
  status: RunStatus
  /** the interactive figure (Plotly engine) */
  figure?: any
  svg?: string
  meta?: GraphMeta
  message?: string
  ranKey?: string
}

export type Selection =
  | { kind: 'welcome' }
  | { kind: 'sheet'; id: string }
  | { kind: 'analysis'; id: string }
  | { kind: 'graph'; id: string }
  | { kind: 'layout'; id: string }
  | { kind: 'plate'; id: string }
  | { kind: 'board' }

export interface WireColumn { name: string; type: ColType; values: Cell[]; levels?: string[]; /** [row, original value] of values left out of the statistics */ excluded?: [number, number][] }
export interface WireSheet {
  name: string
  columns: WireColumn[]
  /** set for tables that should be created with a layout (examples, the assistant) */
  table?: TableSpec & { columns?: { role?: ColRole; set?: string; subName?: string }[] }
}

export type Annotation =
  | { kind: 'text'; x: number; y: number; text: string; size?: number | null; color?: string; bold?: boolean; italic?: boolean; angle?: number; align?: 'left' | 'center' | 'right' }
  | { kind: 'arrow' | 'line'; x: number; y: number; x2: number; y2: number; color?: string; width?: number }

export type Corner = 'top-left' | 'top-right' | 'bottom-left' | 'bottom-right'

export interface ScaleBar {
  show: boolean
  /** length in real units, e.g. 50 (µm) */
  length: number
  unit: string
  /** calibration: pixels of the ORIGINAL image file per unit; 0 = not calibrated yet */
  pixelsPerUnit: number
  position: Corner
  color: string
  /** pt */
  thickness: number
  label: boolean
  labelSize: number
}

/** One panel of a figure layout. Graph panels point at a graph of the project; the other kinds live in the layout. */
export type LayoutPanel =
  | { id: string; kind: 'graph'; graphId: string }
  | ImagePanel
  | TextPanel
  | { id: string; kind: 'blank' }

/** Something drawn on the picture of an image panel. All positions are fractions of the WHOLE image
 *  (0,0 = its top-left corner, 1,1 = its bottom-right corner), so they stay on the same feature when the
 *  panel is resized, cropped or zoomed. Line widths and sizes are points on the page. */
export type ImageAnnotation =
  /** arrow: from (x, y) to the tip (x2, y2); arrowhead: only the tip at (x2, y2), aimed away from (x, y) */
  | { kind: 'arrow' | 'line'; x: number; y: number; x2: number; y2: number; color: string; width: number }
  | { kind: 'arrowhead'; x: number; y: number; x2: number; y2: number; color: string; size: number }
  /** outline of a region of interest; (x, y) and (x2, y2) are opposite corners */
  | { kind: 'rect' | 'ellipse'; x: number; y: number; x2: number; y2: number; color: string; width: number }
  /** (x, y) is the middle of the text's height at its left / centre / right */
  | { kind: 'text'; x: number; y: number; text: string; size: number; color: string; bold: boolean; align: 'left' | 'center' | 'right' }

/** Molecular-weight markers beside a blot or gel: `y` is the fraction of the image height of each band. */
export interface MarkerLabels {
  side: 'left' | 'right'
  labels: { text: string; y: number }[]
  unit: string
  size: number
  color: string
  tick: boolean
}

/** Lane labels above a blot or gel, evenly spaced between two bounds (fractions of the image width). */
export interface LaneLabels {
  labels: string[]
  left: number
  right: number
  rotation: 0 | 45 | 90
  size: number
  color: string
}

/** Display settings of a pixel image; the stored file is never changed (see backend adjust.py). `black` and
 *  `white` are the display range as fractions of the full scale of the file (16-bit: 1 = 65535). */
export interface ImageAdjust { black?: number; white?: number; brightness?: number; contrast?: number; gamma?: number; invert?: boolean; grayscale?: boolean; color?: string }
/** One single-channel picture of a colour composite. */
export interface ImageChannel { id: string; name: string; src: string; preview?: string; color: string; black?: number; white?: number; gamma?: number; visible?: boolean; bitDepth?: number; valueRange?: [number, number] }
/** What the picture of an image panel or free image can carry besides the file. */
export interface ImageProcessing { adjust?: ImageAdjust; channels?: ImageChannel[]; bitDepth?: number; valueRange?: [number, number]; importRange?: [number, number] }

export interface ImagePanel extends ImageProcessing {
  id: string
  /** which frame of a multi-frame TIFF is shown */
  frames?: { page: number; pages: number }
  kind: 'image'
  name: string
  /** the stored image as a data URL (PNG, JPEG, SVG or a one-page PDF; rasters at most 4000 px on the long side) */
  src: string
  /** a smaller copy used for the on-screen preview of large images */
  preview?: string
  width: number
  height: number
  /** pixel size of the file as imported (before any downscaling); calibration refers to these pixels */
  origWidth: number
  origHeight: number
  vector: boolean
  fit: 'contain' | 'cover'
  zoom: number
  offsetX: number
  offsetY: number
  border: boolean
  /** '' = none */
  background: string
  scaleBar: ScaleBar
  caption: { text: string; position: Corner; color: string; size: number }
  /** colour of the panel letter on this panel ('' = the figure's label colour) */
  labelColor?: string
  notes?: string[]
  annotations?: ImageAnnotation[]
  markers?: MarkerLabels
  lanes?: LaneLabels
  /** a PDF page: which page of how many the file had */
  pdf?: { page: number; pages: number }
}

export interface TextPanel {
  id: string
  kind: 'text'
  title: string
  body: string
  size: number
  align: 'left' | 'center' | 'right'
  valign: 'top' | 'middle'
}

/** Free elements of a figure, drawn above all panels (see backend/analysis_ui/elements.py: the stored form is
 *  the wire form). x, y, x2, y2, w and h are fractions of the figure WIDTH from the top-left corner of the page;
 *  sizes of text and lines are points; rotation is in degrees, clockwise. */
interface ElementBase { id: string; x: number; y: number; rotation?: number; opacity?: number; locked?: boolean; group?: string }
export interface TextElement extends ElementBase {
  kind: 'text'; text: string; font: string; size: number; bold: boolean; italic: boolean; underline: boolean; color: string
  align: 'left' | 'center' | 'right'; background: string; border: string; border_width?: number; padding?: number; line_spacing: number
  /** width of the text block (fraction of the figure width): the text wraps to it. Absent = lines break only at Enter. */
  w?: number
}
export interface IconElement extends ElementBase { kind: 'icon'; icon: string; w: number; flip_h?: boolean; flip_v?: boolean; colors?: Record<string, string> }
export type LineEnd = 'none' | 'triangle' | 'open' | 'tbar' | 'circle'
export type Dash = 'solid' | 'dashed' | 'dotted'
export type AttachSide = 'auto' | 'top' | 'bottom' | 'left' | 'right' | 'center'
/** What one end of a connector holds on to: another element, or a panel of the figure. */
export interface Attach { element?: string; panel?: string; side: AttachSide }
export interface LineElement extends ElementBase {
  kind: 'shape'; shape: 'line' | 'arrow' | 'curve'; x2: number; y2: number; head: LineEnd; tail: LineEnd; head_size?: number; bend: number
  stroke: string; width: number; dash: Dash
  from?: Attach; to?: Attach; gap?: number
}
export interface BoxElement extends ElementBase {
  kind: 'shape'; shape: 'rect' | 'roundrect' | 'ellipse' | 'bracket' | 'brace' | 'path'; w: number; h: number; flip_h?: boolean; radius?: number
  stroke: string; width: number; dash: Dash; fill: string; fill_opacity?: number
  /** `path` only: polygon, curve or freehand drawing, points as fractions of the box */
  points?: [number, number][]; smooth?: boolean; closed?: boolean; head?: LineEnd; tail?: LineEnd; head_size?: number
}
export interface FreeImageElement extends ElementBase, ImageProcessing { kind: 'image'; name: string; src: string; preview?: string; px: number; py: number; w: number; flip_h?: boolean; flip_v?: boolean }
export type FigElement = TextElement | IconElement | LineElement | BoxElement | FreeImageElement

export interface IconDef { id: string; name: string; keywords: string; viewBox: string; colors: Record<string, string>; svg: string }
export interface IconCategory { id: string; name: string; icons: IconDef[] }

/** Graphs, images and text arranged on one page with panel labels. */
export interface LayoutItem {
  id: string
  name: string
  /** the graphs of the figure, in order (kept in step with `panels`) */
  graphIds: string[]
  /** all panels in order; absent in graph-only figures made before image panels existed (see layoutPanels()) */
  panels?: LayoutPanel[]
  cols: number
  width: number
  panelHeight: number
  gap: number
  labels: 'A' | 'a' | '1' | 'none'
  labelSize: number
  /** arrangement of the panels, see layoutCells() */
  template?: string
  title?: string
  /** free text, icons, shapes and small images above the panels, bottom first */
  elements?: FigElement[]
  /** a schematic: a free canvas without panels. `height` in inches (the width is `width`);
   *  `background`: '' or absent = white, 'transparent', or a colour (#RRGGBB) */
  canvas?: { height: number; background?: string }
  status: RunStatus
  svg?: string
  message?: string
  ranKey?: string
}

/** A named bundle of look-and-feel options that makes graphs look alike. */
export interface StyleSet { id: string; label: string; description?: string; options: Record<string, any>; builtin?: boolean }

export interface AiConfig { base_url: string; api_key: string; model: string; importWithAi: boolean }

/** Teaching content for an analysis or a graph type (backend/analysis_ui/help). */
export interface Guide {
  summary: string
  when?: string[]
  data?: string
  assumptions?: { text: string; check: string }[]
  alternatives?: { analysis: string; when: string }[]
  interpret?: string[]
  report?: string
  pitfalls?: string[]
  details?: string
  references?: string[]
  sample?: string
  tips?: string[]
  avoid?: string[]
}
export interface GlossaryTerm { term: string; aliases?: string[]; short: string; long: string; see?: string[] }
export interface ChooserOption { label: string; hint?: string; next?: string; results?: { analysis: string; why: string }[] }
export interface Chooser { start: string; nodes: Record<string, { question: string; help?: string; options: ChooserOption[] }> }
