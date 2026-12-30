/* Plate reader data: types, store actions and geometry helpers. */
import { uid } from './format'
import { uniqueName } from './data'
import { useStore } from './store'
import type { WireSheet } from './types'

export type WellRole = 'blank' | 'positive' | 'negative' | 'standard' | 'sample' | 'exclude'

export const ROLES: { id: WellRole; label: string; color: string; hint: string }[] = [
  { id: 'blank', label: 'Blank', color: '#94a3b8', hint: 'No cells or analyte: the background that is subtracted' },
  { id: 'negative', label: 'Negative ctrl', color: '#2563eb', hint: 'Vehicle or untreated: 0 % effect' },
  { id: 'positive', label: 'Positive ctrl', color: '#dc2626', hint: 'Full effect (for example a kill control): 100 % effect' },
  { id: 'standard', label: 'Standard', color: '#d97706', hint: 'Known concentration, for a standard curve' },
  { id: 'sample', label: 'Sample', color: '#059669', hint: 'A compound or unknown; replicates share name and concentration' },
  { id: 'exclude', label: 'Exclude', color: '#475569', hint: 'Leave the well out of every calculation' },
]
const SAMPLE_COLORS = ['#059669', '#7c3aed', '#0891b2', '#be185d', '#65a30d', '#c2410c', '#4338ca', '#0f766e']

export interface WellMark { role: WellRole; name?: string; conc?: number | null; unit?: string }
export interface PlateRead { name: string; format: number; values: (number | null)[][] }
export interface PlateSettings {
  read: number
  reference_read: number | null
  reference: 'subtract' | 'ratio'
  blank: 'mean' | 'median' | 'none'
  normalise: 'none' | 'percent_effect' | 'percent_of_negative' | 'fold'
  cv_limit: number
}
export interface PlateDoc {
  id: string
  name: string
  format: number
  reads: PlateRead[]
  wells: Record<string, WellMark>
  settings: PlateSettings
}
/** A layout kept for reuse on other plates. */
export interface SavedPlateLayout { id: string; name: string; format: number; wells: Record<string, WellMark> }

export const FORMATS: Record<number, [number, number]> = { 24: [4, 6], 48: [6, 8], 96: [8, 12], 384: [16, 24], 1536: [32, 48] }
export const DEFAULT_SETTINGS: PlateSettings = { read: 0, reference_read: null, reference: 'subtract', blank: 'mean', normalise: 'none', cv_limit: 20 }

export const rowLabel = (r: number) => (r < 26 ? String.fromCharCode(65 + r) : 'A' + String.fromCharCode(65 + r - 26))
export const wellId = (r: number, c: number) => `${rowLabel(r)}${c + 1}`

export function sampleColor(name: string, names: string[]): string {
  return SAMPLE_COLORS[Math.max(0, names.indexOf(name)) % SAMPLE_COLORS.length]
}

export function wellPosition(id: string): [number, number] | null {
  const m = /^([A-Z]{1,2})(\d+)$/.exec(id)
  if (!m) return null
  const r = m[1].length === 1 ? m[1].charCodeAt(0) - 65 : 26 + m[1].charCodeAt(1) - 65
  return [r, Number(m[2]) - 1]
}

/** The marks that fit on a plate of this format. */
export function fitWells(wells: Record<string, WellMark>, format: number): Record<string, WellMark> {
  const [nr, nc] = FORMATS[format] ?? FORMATS[96]
  return Object.fromEntries(Object.entries(wells).filter(([id]) => {
    const p = wellPosition(id)
    return p && p[0] < nr && p[1] < nc
  }))
}

export interface Series { start: number; factor: number; direction: 'right' | 'left' | 'down' | 'up' }

/** Mark the selected wells. With a series, the concentration is diluted step by step across the selection. */
export function markWells(wells: Record<string, WellMark>, selected: string[], mark: WellMark | null, series?: Series): Record<string, WellMark> {
  const out = { ...wells }
  const at = selected.map((id) => ({ id, p: wellPosition(id)! }))
  const rows = at.map((a) => a.p[0]), cols = at.map((a) => a.p[1])
  const r0 = Math.min(...rows), r1 = Math.max(...rows), c0 = Math.min(...cols), c1 = Math.max(...cols)
  for (const { id, p: [r, c] } of at) {
    if (!mark) { delete out[id]; continue }
    let conc = mark.conc ?? null
    if (series) {
      const step = { right: c - c0, left: c1 - c, down: r - r0, up: r1 - r }[series.direction]
      conc = Number((series.start / series.factor ** step).toPrecision(12))
    }
    out[id] = { ...mark, conc }
  }
  return out
}

/* ------------------------------------------------------------------ store */
export function addPlate(init: Partial<PlateDoc> = {}): string {
  const id = uid('pl')
  useStore.setState((s) => {
    const plate: PlateDoc = {
      format: 96, reads: [], wells: {}, ...init, id,
      settings: { ...DEFAULT_SETTINGS, ...(init.settings ?? {}) },
      name: uniqueName(init.name || 'Plate 1', s.plates.map((p) => p.name)),
    }
    return { plates: [...s.plates, plate], selection: { kind: 'plate', id } }
  })
  return id
}

export function patchPlate(id: string, patch: Partial<PlateDoc>) {
  useStore.setState((s) => ({ plates: s.plates.map((p) => (p.id === id ? { ...p, ...patch } : p)) }))
}

export function deletePlate(id: string) {
  useStore.setState((s) => ({
    plates: s.plates.filter((p) => p.id !== id),
    selection: s.selection.kind === 'plate' && s.selection.id === id
      ? (s.sheets.length ? { kind: 'sheet', id: s.sheets[0].id } : { kind: 'welcome' }) : s.selection,
  }))
}

export function savePlateLayout(name: string, format: number, wells: Record<string, WellMark>) {
  useStore.setState((s) => ({
    plateLayouts: [...s.plateLayouts.filter((l) => l.name !== name), { id: uid('ly'), name, format, wells }],
  }))
}

export function deletePlateLayout(id: string) {
  useStore.setState((s) => ({ plateLayouts: s.plateLayouts.filter((l) => l.id !== id) }))
}

/* ----------------------------------------------------------------- server */
export interface Group { role: WellRole; name: string; conc: number | null; unit: string; wells: string[]; n: number; mean: number | null; sd: number | null; cv: number | null }
interface ControlStats { n: number; mean: number | null; sd: number | null; cv: number | null }
export interface PlateResult {
  format: number
  value_label: string
  normalise: string
  blank: { method: string; value: number | null; n: number }
  wells: Record<string, { raw: number; corrected: number; normalised: number | null }>
  groups: Group[]
  qc: {
    positive: ControlStats; negative: ControlStats
    zprime: number | null; zprime_robust: number | null; signal_window: number | null
    signal_background: number | null; signal_noise: number | null; verdict: string | null
  }
  tables: {
    dose_response?: WireSheet
    standard_curve?: WireSheet & { x: string; y: string; label: string; unknowns: number }
    summary?: WireSheet
    wells: WireSheet
    grid: WireSheet & { row: string; values: string[]; label: string }
  }
  warnings: string[]
}
export interface PlateExample { id: string; name: string; description: string; format: number; reads: PlateRead[]; layout: { format: number; wells: Record<string, WellMark> }; settings: Partial<PlateSettings> }
type Parsed = { status: 'ok'; format: number; reads: PlateRead[]; warnings: string[] } | { status: 'error'; message: string }

export const plateApi = {
  parseText: async (text: string): Promise<Parsed> =>
    (await fetch('/api/plate/parse-text', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) })).json(),
  parseFile: async (file: File): Promise<Parsed> => {
    const body = new FormData()
    body.append('file', file)
    return (await fetch('/api/plate/parse-file', { method: 'POST', body })).json()
  },
  analyze: async (plate: PlateDoc, signal?: AbortSignal): Promise<{ status: 'ok'; result: PlateResult } | { status: 'error'; message: string }> =>
    (await fetch('/api/plate/analyze', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, signal,
      body: JSON.stringify({ reads: plate.reads, layout: { format: plate.format, wells: plate.wells }, settings: plate.settings }),
    })).json(),
  examples: async (): Promise<PlateExample[]> => (await fetch('/api/plate/examples')).json(),
  guide: async (): Promise<{ summary: string; sections: { title: string; text: string }[] }> => (await fetch('/api/plate/guide')).json(),
}
