/**
 * "Brightness and colour" of one picture (an image panel or a free image): display range, brightness,
 * contrast, gamma, invert, grayscale, pseudo-colour, and merging single-channel files into one colour
 * composite. Only settings are stored — the file in the project is never changed — and the server applies
 * them for the preview and for every export.
 */
import { useEffect, useRef, useState } from 'react'
import { api, type ImageStats } from '../api'
import { depthOf, processingSpec } from '../figure'
import { uid } from '../format'
import { useStore } from '../store'
import type { ImageAdjust, ImageChannel, ImageProcessing } from '../types'
import { Icon, Spinner } from './ui'

export interface Adjustable extends ImageProcessing { name: string; src: string; preview?: string }
export type AdjustPatch = Partial<Adjustable>
/** the colours offered, with the names used in the written note */
export const PSEUDO: [string, string][] = [['#00FF00', 'Green'], ['#FF00FF', 'Magenta'], ['#00FFFF', 'Cyan'], ['#FFFF00', 'Yellow'], ['#FF0000', 'Red'], ['#0000FF', 'Blue'], ['#FFFFFF', 'Grey']]
const MAX_CHANNELS = 7
const FILES = '.tif,.tiff,.png,.jpg,.jpeg,.bmp,.gif,.webp'

/** The usual colour of a channel, from its name; else the next colour that is still free. */
function channelColor(name: string, used: string[]): string {
  const n = name.toLowerCase()
  const guess = /dapi|hoechst|nucle/.test(n) ? '#0000FF' : /gfp|fitc|488|egfp/.test(n) ? '#00FF00' : /rfp|mcherry|tritc|555|561|594|texas/.test(n) ? '#FF00FF' : /cy5|647|633/.test(n) ? '#00FFFF' : ''
  return guess && !used.includes(guess) ? guess : PSEUDO.map((p) => p[0]).find((c) => !used.includes(c)) ?? '#FFFFFF'
}

const statsCache = new Map<string, Promise<ImageStats | null>>()
const statsKey = (s: string) => `${s.length}:${s.slice(40, 120)}:${s.slice(Math.floor(s.length / 2), Math.floor(s.length / 2) + 80)}:${s.slice(-80)}`
function useStats(src: string): ImageStats | null | undefined {
  const [value, set] = useState<ImageStats | null | undefined>(undefined)
  useEffect(() => {
    let alive = true
    const key = statsKey(src)
    let found = statsCache.get(key)
    if (!found) {
      found = api.renderImage({ src }, 16, true).then((r) => (r.status === 'ok' ? r.image.stats ?? null : null)).catch(() => null)
      statsCache.set(key, found)
      if (statsCache.size > 60) statsCache.delete(statsCache.keys().next().value!)
    }
    set(undefined)
    found.then((v) => { if (alive) set(v) })
    return () => { alive = false }
  }, [src])
  return value
}

function Slide({ label, value, min, max, step, onChange, show, parse, limit, testid }: { label: string; value: number; min: number; max: number; step: number; onChange: (v: number) => void; show?: number; parse?: (shown: number) => number; limit?: number; testid?: string }) {
  const shown = show ?? value
  const [text, setText] = useState<string | null>(null)        // what is being typed
  return (
    <div className="field">
      <div className="field-label">{label}</div>
      <div className="number-field">
        <input type="range" min={min} max={max} step={step} value={value} aria-label={`${label} slider`} onChange={(e) => onChange(Number(e.target.value))} />
        <input type="number" step="any" value={text ?? String(Math.round(shown * 1000) / 1000)} aria-label={label} data-testid={testid} onBlur={() => setText(null)}
          onChange={(e) => { setText(e.target.value); const v = Number(e.target.value); if (e.target.value === '' || !Number.isFinite(v)) return; const f = parse ? parse(v) : v; if (f >= min && f <= (limit ?? max)) onChange(f) }} />
      </div>
    </div>
  )
}

const shownCache = new Map<string, string>()
/** What a free image looks like on the screen: the file itself, or — with display settings, channels or more
 *  than 8 bits — the picture the server makes of it (the same as in the exports). */
export function useShownImage(image: ImageProcessing & { src: string; preview?: string }): string {
  const plain = image.preview ?? image.src
  const needed = !!image.channels?.length || !!image.adjust || (image.bitDepth ?? 8) > 8
  const key = needed ? JSON.stringify([statsKey(plain), processingSpec(image, (c) => statsKey(c.preview ?? c.src))]) : ''
  const [made, setMade] = useState<{ key: string; src: string } | null>(null)
  useEffect(() => {
    if (!key || shownCache.has(key)) return
    let alive = true
    const t = window.setTimeout(() => {
      api.renderImage({ src: plain, ...processingSpec(image, (c) => c.preview ?? c.src) }, 1200).then((r) => {
        if (r.status !== 'ok') return
        shownCache.set(key, r.image.src)
        if (shownCache.size > 30) shownCache.delete(shownCache.keys().next().value!)
        if (alive) setMade({ key, src: r.image.src })
      }).catch(() => undefined)
    }, 120)
    return () => { alive = false; window.clearTimeout(t) }
  }, [key])          // eslint-disable-line react-hooks/exhaustive-deps
  // while the next version is being made, the last one stays
  return needed ? shownCache.get(key) ?? made?.src ?? plain : plain
}

/** Histogram of the file with the display range and the resulting transfer curve. */
function Histogram({ stats, black, white, gamma }: { stats: ImageStats; black: number; white: number; gamma: number }) {
  const top = Math.max(1, ...stats.histogram.map((v) => Math.log1p(v)))
  const at = (v: number) => Math.min(200, 200 * v / (stats.range?.[1] || 1))          // the axis ends at the brightest value
  const curve = Array.from({ length: 33 }, (_, i) => { const x = black + (white - black) * i / 32; return `${at(x)},${50 - 48 * (i / 32) ** gamma}` }).join(' ')
  return (
    <svg className="histogram" viewBox="0 0 200 52" preserveAspectRatio="none" data-testid="histogram" role="img" aria-label="Histogram of pixel intensities with the display range">
      {stats.histogram.map((v, i) => <rect key={i} x={i * 200 / 64} y={50 - 48 * Math.log1p(v) / top} width={200 / 64 - 0.4} height={48 * Math.log1p(v) / top} />)}
      <polyline points={`0,50 ${curve} 200,2`} />
      <line x1={at(black)} x2={at(black)} y1={0} y2={52} /><line x1={at(white)} x2={at(white)} y1={0} y2={52} />
    </svg>
  )
}

/** Black and white point of one file, in the file's own units. */
function Levels({ src, bitDepth, valueRange, black, white, gamma, onChange, testid }: { src: string; bitDepth?: number; valueRange?: [number, number]; black?: number; white?: number; gamma: number
  onChange: (p: { black?: number; white?: number }) => void; testid: string }) {
  const stats = useStats(src)
  const deep = (bitDepth ?? stats?.bit_depth ?? 8) > 8
  const full = deep ? 65535 : 255
  const [lo, hi] = valueRange ?? [0, full]
  // a 16-bit file without a chosen range is shown from its own darkest to its own brightest value
  const b = black ?? (deep && white === undefined && stats ? stats.min : 0)
  const w = white ?? (deep && black === undefined && stats ? stats.max : 1)
  const toFile = (f: number) => lo + f * (hi - lo), fromFile = (v: number) => (v - lo) / ((hi - lo) || 1)
  const step = 1 / full
  // 16-bit data rarely fill their scale: the sliders cover what is there (the number boxes take any value)
  const reach = deep ? Math.min(1, Math.max((stats?.range?.[1] ?? 1) * 1.25, w, b)) : 1
  const set = (nb: number, nw: number) => onChange({ black: Math.max(0, Math.min(nb, 1 - step)), white: Math.min(1, Math.max(nw, step)) })
  return <>
    {stats === undefined ? <div className="field-help"><Spinner /> Reading the intensities…</div> : stats && <Histogram stats={stats} black={b} white={w} gamma={gamma} />}
    <Slide label="Black (value shown as black)" value={b} min={0} max={reach} limit={1} step={step} show={toFile(b)} parse={fromFile} testid={`${testid}-black`} onChange={(v) => set(Math.min(v, w - step), w)} />
    <Slide label="White (value shown at full)" value={w} min={0} max={reach} limit={1} step={step} show={toFile(w)} parse={fromFile} testid={`${testid}-white`} onChange={(v) => set(b, Math.max(v, b + step))} />
    <div className="add-row">
      <button className="btn small" data-testid={`${testid}-auto`} disabled={!stats} title="Stretch the range so that 0.35 % of the pixels are saturated at each end" onClick={() => stats && set(stats.auto[0], stats.auto[1])}>Auto</button>
      <button className="btn small" disabled={!stats} title="From the darkest to the brightest pixel of this image: nothing is clipped" onClick={() => stats && set(stats.min, stats.max)}>Min–max</button>
      <button className="btn small" title="The whole scale of the file: 0 to the largest value it can hold" onClick={() => set(0, 1)}>Full range</button>
    </div>
    {stats && <div className="field-help">{deep ? `${bitDepth ?? 16}-bit file` : '8-bit file'}; its values run from {Math.round(toFile(stats.min))} to {Math.round(toFile(stats.max))}.
      {(w < stats.max - step || b > stats.min + step) && ' Some pixels are clipped to black or white.'}</div>}
  </>
}

/** The note of what was applied, as it goes into the methods text. */
function Disclosure({ image }: { image: Adjustable }) {
  const [note, setNote] = useState<{ text: string; linear: boolean } | null>(null)
  const toast = useStore((s) => s.toast)
  // the settings only: of the files the first bytes are enough (they say the bit depth)
  const spec = JSON.stringify({ kind: 'image', image: { name: image.name, src: image.src.slice(0, 64), ...processingSpec(image, (c) => c.src.slice(0, 64)) } })
  useEffect(() => {
    let alive = true
    const t = window.setTimeout(() => {
      api.figureNotes([{ name: 'Figure', layout: { panels: [JSON.parse(spec)], labels: 'none' } }])
        .then((r) => { if (alive) setNote(r.status === 'ok' ? r.notes[0]?.images[0] ?? null : null) }).catch(() => undefined)
    }, 350)
    return () => { alive = false; window.clearTimeout(t) }
  }, [spec])
  if (!note) return <div className="field-help" data-testid="adjust-note">Nothing is applied to this image: it is shown as it was recorded.</div>
  return (
    <div className={`disclosure ${note.linear ? '' : 'warn'}`} data-testid="adjust-note">
      <b>Applied to this image</b>
      <p>{note.text}.</p>
      {!note.linear && <p><Icon name="warn" size={12} /> Gamma is a non-linear change: most journals require you to state it in the figure legend.</p>}
      <button className="link" onClick={() => { navigator.clipboard?.writeText(`${note.text}.`).then(() => toast('The note was copied.'), () => toast('The note could not be copied.', 'error')) }}>Copy</button>
      <span className="muted small"> — it is also part of “Methods paragraph…”.</span>
    </div>
  )
}

export function ImageAdjustSection({ image, pixels, vector, onChange }: { image: Adjustable; pixels: { w: number; h: number }; vector?: boolean; onChange: (p: AdjustPatch) => void }) {
  const toast = useStore((s) => s.toast)
  const files = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const latest = useRef(image)
  latest.current = image
  const a: ImageAdjust = image.adjust ?? {}
  const setA = (p: Partial<ImageAdjust>) => {
    const next: Record<string, any> = { ...(latest.current.adjust ?? {}), ...p }
    for (const [k, v] of Object.entries(next)) if (v === undefined || v === '' || v === false || (k === 'brightness' && v === 0) || ((k === 'contrast' || k === 'gamma') && v === 1)) delete next[k]
    onChange({ adjust: Object.keys(next).length ? (next as ImageAdjust) : undefined })
  }
  const channels = image.channels
  const setChannel = (id: string, p: Partial<ImageChannel>) => onChange({ channels: (latest.current.channels ?? []).map((c) => (c.id === id ? { ...c, ...p } : c)) })
  /** A channel as the picture itself again (the composite is given up). */
  const single = (c: ImageChannel) => {
    const adjust: ImageAdjust = { ...(c.black !== undefined ? { black: c.black } : {}), ...(c.white !== undefined ? { white: c.white } : {}), ...(c.gamma !== undefined && c.gamma !== 1 ? { gamma: c.gamma } : {}), ...(c.color !== '#FFFFFF' ? { color: c.color } : {}) }
    onChange({ channels: undefined, src: c.src, preview: c.preview, bitDepth: c.bitDepth, valueRange: c.valueRange, importRange: undefined, adjust: Object.keys(adjust).length ? adjust : undefined })
  }
  const addChannels = async (list: File[]) => {
    setBusy(true)
    try {
      const now = latest.current
      const next: ImageChannel[] = now.channels?.length ? [...now.channels] : [{
        id: uid('ch'), name: now.name, src: now.src, preview: now.preview, color: a.color || channelColor(now.name, []),
        ...(a.black !== undefined ? { black: a.black } : {}), ...(a.white !== undefined ? { white: a.white } : {}), ...(a.gamma !== undefined ? { gamma: a.gamma } : {}),
        ...(now.bitDepth ? { bitDepth: now.bitDepth } : {}), ...(now.valueRange ? { valueRange: now.valueRange } : {}),
      }]
      const before = next.length
      for (const file of list) {
        // a file with several frames (a channel stack) gives one channel per frame
        for (let page = 1, pages = 1; page <= pages && next.length < MAX_CHANNELS; page++) {
          const res = await api.importImage(file, page)
          if (res.status !== 'ok') { toast(res.message, 'error'); break }
          const img = res.image
          if (img.vector || img.pdf) { toast(`“${file.name}” is a vector file: channels must be pixel images.`, 'error'); break }
          if (img.width !== pixels.w || img.height !== pixels.h) { toast(`“${file.name}” is ${img.width} × ${img.height} px but this image is ${pixels.w} × ${pixels.h} px. The channels of a composite must have the same size.`, 'error'); break }
          pages = img.pages ?? 1
          if (next.some((c) => c.src === img.src)) continue          // already a channel (e.g. the frame shown so far)
          const name = pages > 1 ? `${img.name || file.name} (${page})` : String(img.name || file.name)
          const depth = depthOf(img)
          next.push({ id: uid('ch'), name, src: img.src, preview: img.preview || undefined, color: channelColor(name, next.map((c) => c.color)),
            ...(img.levels ? { black: img.levels.black, white: img.levels.white } : {}), ...(depth.bitDepth ? { bitDepth: depth.bitDepth } : {}), ...(depth.valueRange ? { valueRange: depth.valueRange } : {}) })
        }
      }
      if (next.length > before) onChange({ channels: next, adjust: undefined })
    } catch (e: any) { toast(e?.message ?? 'The channel could not be added.', 'error') }
    finally { setBusy(false) }
  }
  if (vector) return <div className="field-help">Brightness and colour can be set for pixel images (PNG, TIFF, JPEG …), not for vector or PDF files.</div>
  const src = image.preview ?? image.src
  return (
    <div className="adjust" data-testid="image-adjust">
      <div className="sub-head">Brightness and colour</div>
      {!channels?.length && <>
        <Levels src={src} bitDepth={image.bitDepth} valueRange={image.valueRange} black={a.black} white={a.white} gamma={a.gamma ?? 1} onChange={(p) => setA(p)} testid="adjust" />
        <Slide label="Brightness (%)" value={Math.round((a.brightness ?? 0) * 100)} min={-100} max={100} step={1} testid="adjust-brightness" onChange={(v) => setA({ brightness: v / 100 })} />
        <Slide label="Contrast (×)" value={a.contrast ?? 1} min={0.1} max={4} step={0.05} testid="adjust-contrast" onChange={(v) => setA({ contrast: v })} />
        <Slide label="Gamma (1 = linear)" value={a.gamma ?? 1} min={0.2} max={3} step={0.05} testid="adjust-gamma" onChange={(v) => setA({ gamma: v })} />
        <label className="field check"><input type="checkbox" checked={!!a.invert} data-testid="adjust-invert" onChange={(e) => setA({ invert: e.target.checked })} /><span>Invert (dark bands on white, as for blots and faint fluorescence)</span></label>
        <label className="field check"><input type="checkbox" checked={!!a.grayscale} data-testid="adjust-grayscale" onChange={(e) => setA({ grayscale: e.target.checked })} /><span>Grayscale</span></label>
        <div className="field">
          <div className="field-label">Pseudo-colour</div>
          <div className="color-row wrap" data-testid="adjust-color">
            <button className={`btn small ${a.color ? '' : 'on'}`} onClick={() => setA({ color: '' })}>None</button>
            {PSEUDO.map(([c, n]) => <button key={c} className={`swatch ${a.color === c ? 'on' : ''}`} style={{ background: c }} title={n} aria-label={n} data-color={c} onClick={() => setA({ color: c })} />)}
          </div>
        </div>
        <div className="field"><button className="btn small" data-testid="adjust-reset" disabled={!image.adjust} onClick={() => onChange({ adjust: undefined })}>Reset all</button></div>
      </>}
      {channels?.map((c, i) => (
        <details key={c.id} className="channel" open={channels.length <= 2 || i === 0} data-testid="channel">
          <summary><span className="channel-dot" style={{ background: c.color }} /><span className="channel-name">{c.name}</span>{c.visible === false && <span className="muted small">hidden</span>}</summary>
          <label className="field check"><input type="checkbox" checked={c.visible !== false} data-testid="channel-visible" disabled={c.visible !== false && channels.filter((x) => x.visible !== false).length < 2} onChange={(e) => setChannel(c.id, { visible: e.target.checked })} /><span>Show this channel</span></label>
          <div className="field"><div className="field-label">Name</div><input type="text" value={c.name} aria-label="Channel name" onChange={(e) => setChannel(c.id, { name: e.target.value })} /></div>
          <div className="field">
            <div className="field-label">Colour</div>
            <div className="color-row wrap">
              {PSEUDO.map(([col, n]) => <button key={col} className={`swatch ${c.color === col ? 'on' : ''}`} style={{ background: col }} title={n} aria-label={n} data-color={col} onClick={() => setChannel(c.id, { color: col })} />)}
              <input type="color" value={c.color} aria-label="Channel colour" onChange={(e) => setChannel(c.id, { color: e.target.value.toUpperCase() })} />
            </div>
          </div>
          <Levels src={c.preview ?? c.src} bitDepth={c.bitDepth} valueRange={c.valueRange} black={c.black} white={c.white} gamma={c.gamma ?? 1} onChange={(p) => setChannel(c.id, p)} testid={`channel-${i}`} />
          <Slide label="Gamma (1 = linear)" value={c.gamma ?? 1} min={0.2} max={3} step={0.05} onChange={(v) => setChannel(c.id, { gamma: v })} />
          <div className="add-row">
            <button className="btn small" title="Show this channel on its own again; the other files leave the figure" onClick={() => single(c)}>Keep only this</button>
            <button className="btn small" data-testid="channel-remove" onClick={() => { const rest = channels.filter((x) => x.id !== c.id); if (rest.length === 1) single(rest[0]); else onChange({ channels: rest }) }}><Icon name="trash" size={12} /> Remove</button>
          </div>
        </details>
      ))}
      <div className="field">
        <button className="btn small" data-testid="add-channel" disabled={busy || (channels?.length ?? 1) >= MAX_CHANNELS} onClick={() => files.current?.click()}>
          {busy ? <Spinner /> : <Icon name="layers" size={13} />} {channels?.length ? 'Add another channel…' : 'Merge channels…'}</button>
        <input ref={files} type="file" accept={FILES} multiple hidden data-testid="channel-input" onChange={(e) => { const list = [...(e.target.files ?? [])]; e.target.value = ''; if (list.length) addChannels(list) }} />
        {!channels?.length && <div className="field-help">Choose the single-channel files of the same field (for example the DAPI and the GFP image). This image becomes the first channel; each gets its own colour and range, and they are added into one colour picture.</div>}
      </div>
      <Disclosure image={image} />
    </div>
  )
}
