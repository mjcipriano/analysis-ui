import { useRef } from 'react'
import { flushSync } from 'react-dom'
import {
  alignElements, canRedo, canUndo, isPath, matchSize, resolveConnectors, panelTargetsOf, fitPath, commitElements, deleteElements, distributeElements, duplicateElements, elementName, elementsOf, flipElements, groupElements, isBox, isLine, patchElements,
  redoElements, reorderElements, SYMBOLS, textLayout, TOOL_LIST, undoElements, useFonts, withGroup, type AlignHow, type ElementStyle, type ElementTool, type IconLibrary,
} from '../elements'
import { SIDES } from '../shapes'
import type { BoxElement, Dash, FigElement, FreeImageElement, IconElement, LayoutItem, LineElement, LineEnd, TextElement } from '../types'
import { IconThumb } from './IconPicker'
import { ImageAdjustSection } from './ImageAdjust'
import { Icon } from './ui'

interface Props {
  layout: LayoutItem
  /** page width in points */
  U: number
  lib: IconLibrary | null
  selected: string[]; onSelect: (ids: string[]) => void
  tool: ElementTool; setTool: (t: ElementTool) => void
  snap: boolean; setSnap: (v: boolean) => void
  setStyle: (patch: Partial<ElementStyle>) => void
  /** open the icon library: to add an icon, or to replace the given icon element */
  openIcons: (replace?: string) => void
  iconsOpen: boolean
  onAddImage: () => void
  onEditText: (id: string) => void
  /** colours of the figure's graphs, for quick recolouring */
  palette: string[]
  /** the path whose points are being edited on the figure */
  editPoints: string | null; setEditPoints: (id: string | null) => void
  /** letters of the panels, by panel id (to say what a connector is attached to) */
  panelNames: Record<string, string>
}

const GREYS = ['#111111', '#555555', '#999999', '#CCCCCC', '#FFFFFF']

function Num({ label, value, min, max, step, onChange }: { label: string; value: number; min: number; max: number; step: number; onChange: (v: number) => void }) {
  return (
    <div className="field">
      <div className="field-label">{label}</div>
      <div className="number-field">
        <input type="range" min={min} max={max} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} />
        <input type="number" min={min} max={max} step={step} value={value} aria-label={label} onChange={(e) => { const v = Number(e.target.value); if (e.target.value !== '' && Number.isFinite(v) && v >= min && v <= max) onChange(v) }} />
      </div>
    </div>
  )
}

function Color({ label, value, onChange, none, swatches, testid }: { label: string; value: string; onChange: (v: string) => void; none?: string; swatches: string[]; testid?: string }) {
  return (
    <div className="field">
      <div className="field-label">{label}</div>
      <div className="color-row wrap" data-testid={testid}>
        <input type="color" value={value || '#FFFFFF'} aria-label={label} onChange={(e) => onChange(e.target.value.toUpperCase())} />
        {swatches.map((c) => <button key={c} className={`swatch ${value === c ? 'on' : ''}`} style={{ background: c }} title={c} data-color={c} onClick={() => onChange(c)} />)}
        {none !== undefined && <button className={`btn small ${value === '' ? 'on' : ''}`} onClick={() => onChange('')}>{none}</button>}
      </div>
    </div>
  )
}

const Seg = <T extends string>({ value, options, onChange, wide }: { value: T; options: [T, string][]; onChange: (v: T) => void; wide?: boolean }) => (
  <div className={`segmented ${wide ? 'wide' : ''}`}>{options.map(([id, text]) => <button key={id} className={value === id ? 'on' : ''} onClick={() => onChange(id)}>{text}</button>)}</div>
)
const ENDS: [LineEnd, string][] = [['none', 'None'], ['triangle', 'Arrow ▶'], ['open', 'Open >'], ['tbar', 'T-bar ⊣'], ['circle', 'Ball ●']]
const DASHES: [Dash, string][] = [['solid', 'Solid'], ['dashed', 'Dashed'], ['dotted', 'Dotted']]

export function ElementPanel({ layout, U, lib, selected, onSelect, tool, setTool, snap, setSnap, setStyle, openIcons, iconsOpen, onAddImage, onEditText, palette, editPoints, setEditPoints, panelNames }: Props) {
  const all = layout.elements ?? []
  const sel = all.filter((e) => selected.includes(e.id))
  const one = sel.length === 1 ? sel[0] : null
  const id = layout.id
  const textRef = useRef<HTMLTextAreaElement>(null)
  /** change the selected elements; edits of one field in quick succession are one undo step */
  const patch = (p: Record<string, any>, tag: string) => patchElements(id, selected, (e) => ({ ...e, ...p } as FigElement), `${tag}:${selected.join(',')}`)
  const swatches = [...new Set([...palette.slice(0, 8), ...GREYS])]
  const grouped = sel.length > 1 && !!sel[0].group && sel.every((e) => e.group === sel[0].group)
  const locked = sel.length > 0 && sel.every((e) => e.locked)
  const common = (e: FigElement) => <>
    {!isLine(e) && <Num label="Rotation (°)" value={e.rotation ?? 0} min={0} max={359} step={1} onChange={(v) => patch({ rotation: v }, 'rot')} />}
    <Num label="Opacity" value={e.opacity ?? 1} min={0.05} max={1} step={0.05} onChange={(v) => patch({ opacity: v }, 'op')} />
  </>

  const insert = (before: string, after = '') => {
    const t = one as TextElement, ta = textRef.current
    const a = ta ? ta.selectionStart : t.text.length, b = ta ? ta.selectionEnd : t.text.length
    // the new text is shown at once, so that the caret can be put where typing should continue
    flushSync(() => patch({ text: t.text.slice(0, a) + before + t.text.slice(a, b) + after + t.text.slice(b) }, 'text'))
    if (ta) { ta.focus(); const pos = after ? (a === b ? a + before.length : b + before.length + after.length) : a + before.length; ta.setSelectionRange(pos, pos) }
  }
  const { fonts } = useFonts()

  const textProps = (e: TextElement) => <>
    <div className="field">
      <textarea ref={textRef} rows={Math.min(6, Math.max(2, e.text.split('\n').length))} value={e.text} aria-label="Element text" data-testid="el-text" onChange={(ev) => patch({ text: ev.target.value }, 'text')} />
      <div className="symbol-row" data-testid="symbol-palette" onMouseDown={(ev) => ev.preventDefault()}>
        <button className="sym wide" title="Superscript: wraps the selection in ^{ }" onClick={() => insert('^{', '}')}>x<sup>2</sup></button>
        <button className="sym wide" title="Subscript: wraps the selection in _{ }" onClick={() => insert('_{', '}')}>x<sub>2</sub></button>
        {SYMBOLS.map((s) => <button key={s} className="sym" onClick={() => insert(s)}>{s}</button>)}
      </div>
      <div className="field-help">Enter starts a new line. <code>^{'{'}2{'}'}</code> is a superscript and <code>_{'{'}2{'}'}</code> a subscript. Double-click the text on the figure to type in place.</div>
    </div>
    <div className="field"><div className="field-label">Font</div>
      <select value={e.font} aria-label="Font" data-testid="el-font" onChange={(ev) => { patch({ font: ev.target.value }, 'font'); setStyle({ font: ev.target.value }) }}>
        {!fonts.some((f) => f.id === e.font) && <option value={e.font}>{e.font || 'Default'}</option>}
        {fonts.map((f) => <option key={f.id} value={f.id}>{f.label}</option>)}
      </select></div>
    <Num label="Size (pt)" value={e.size} min={4} max={72} step={0.5} onChange={(v) => { patch({ size: v }, 'size'); setStyle({ size: v }) }} />
    <div className="field"><div className="tool-strip">
      <button className={`btn small ${e.bold ? 'on' : ''}`} title="Bold" data-testid="el-bold" onClick={() => patch({ bold: !e.bold }, 'b')}><b>B</b></button>
      <button className={`btn small ${e.italic ? 'on' : ''}`} title="Italic" data-testid="el-italic" onClick={() => patch({ italic: !e.italic }, 'i')}><i>I</i></button>
      <button className={`btn small ${e.underline ? 'on' : ''}`} title="Underline" onClick={() => patch({ underline: !e.underline }, 'u')}><u>U</u></button>
      <span style={{ flex: 1 }} />
      <Seg value={e.align} options={[['left', 'Left'], ['center', 'Centre'], ['right', 'Right']]} onChange={(v) => patch({ align: v }, 'align')} />
    </div></div>
    <div className="field"><div className="field-label">Width</div>
      <Seg value={e.w ? 'wrap' : 'auto'} options={[['auto', 'As typed'], ['wrap', 'Wrap to a width']]} wide
        onChange={(v) => {
          if (v === 'auto') { patch({ w: undefined }, 'wrap'); return }
          // as wide as the text is now, but no further than the right edge of the page (a pasted paragraph runs off it)
          const now = (textLayout(e, U).box.w - (e.background || e.border ? 2 * (e.padding ?? 3) : 0)) / U
          const room = e.align === 'left' ? 0.98 - e.x : e.align === 'center' ? 2 * Math.min(e.x, 1 - e.x) - 0.04 : e.x - 0.02
          patch({ w: Math.round(Math.max(0.05, Math.min(now, Math.max(0.1, room))) * 1000) / 1000 }, 'wrap')
        }} />
      <div className="field-help">{e.w ? 'Lines are broken at spaces to fit the width — the same breaks in the preview and in every export. Drag the handle at the left or right edge of the text on the figure to change the width.'
        : 'Lines break only where you press Enter. Drag the handle at the left or right edge of the text on the figure (or choose “Wrap to a width”) to make it a paragraph that wraps.'}</div>
    </div>
    {!!e.w && <Num label="Text width (% of the page width)" value={Math.round(e.w * 1000) / 10} min={2} max={100} step={0.5} onChange={(v) => patch({ w: v / 100 }, 'w')} />}
    <Color label="Colour" value={e.color} swatches={swatches} onChange={(v) => { patch({ color: v }, 'color'); setStyle({ color: v }) }} />
    <Num label="Line spacing" value={e.line_spacing || 1.2} min={0.8} max={3} step={0.05} onChange={(v) => patch({ line_spacing: v }, 'ls')} />
    <Color label="Background" value={e.background} none="None" swatches={['#FFFFFF', '#F3F4F6', '#FFF7D6']} onChange={(v) => patch({ background: v }, 'bg')} />
    <Color label="Border" value={e.border} none="None" swatches={['#111111', '#999999']} onChange={(v) => patch({ border: v }, 'border')} />
    {common(e)}
  </>

  const iconProps = (e: IconElement) => {
    const def = lib?.byId.get(e.icon)
    if (!def) return <div className="field-help">This icon ({e.icon}) is not in the icon library of this server.</div>
    const colors = { ...def.colors, ...(e.colors ?? {}) }
    const setSlot = (slot: string, v: string) => patch({ colors: { ...(e.colors ?? {}), [slot]: v } }, `slot-${slot}`)
    const textColor = (all.find((x): x is TextElement => x.kind === 'text')?.color) ?? '#111111'
    const icons = all.filter((x) => x.kind === 'icon')
    return <>
      <div className="icon-head"><IconThumb icon={def} colors={colors} size={40} /><div><b>{def.name}</b><div className="muted small">{def.category}</div></div><span style={{ flex: 1 }} />
        <button className="btn small" data-testid="icon-replace" onClick={() => openIcons(e.id)} title="Choose another icon; position, size and matching colours are kept">Replace…</button></div>
      {Object.keys(def.colors).map((slot) => <Color key={slot} label={/^color\d+$/.test(slot) ? `Colour ${slot.slice(5)}` : `${slot[0].toUpperCase()}${slot.slice(1)} colour`} value={colors[slot]} swatches={swatches} testid={`slot-${slot}`} onChange={(v) => setSlot(slot, v)} />)}
      <div className="field"><div className="add-row">
        {'outline' in def.colors && <button className="btn small" data-testid="icon-match-outline" title={`Use the colour of the figure's text (${textColor}) for the outline`} onClick={() => setSlot('outline', textColor)}>Outline = text colour</button>}
        <button className="btn small" data-testid="icon-reset" disabled={!e.colors || !Object.keys(e.colors).length} onClick={() => patch({ colors: {} }, 'reset')}>Reset colours</button>
        <button className="btn small" data-testid="icon-apply-all" disabled={icons.length < 2} title="Give every icon of this figure these colours, slot by slot (fill → fill, outline → outline, …)"
          onClick={() => commitElements(id, elementsOf(id).map((x) => { if (x.kind !== 'icon' || x.id === e.id) return x; const d = lib?.byId.get(x.icon); if (!d) return x; const next = { ...(x.colors ?? {}) }; for (const s of Object.keys(d.colors)) if (colors[s]) next[s] = colors[s]; return { ...x, colors: next } }))}>Apply to all icons</button>
      </div></div>
      <Num label="Width (% of the page width)" value={Math.round(e.w * 1000) / 10} min={1} max={100} step={0.5} onChange={(v) => patch({ w: v / 100 }, 'w')} />
      <div className="field"><div className="add-row">
        <button className={`btn small ${e.flip_h ? 'on' : ''}`} onClick={() => patch({ flip_h: !e.flip_h }, 'fh')}>Flip ↔</button>
        <button className={`btn small ${e.flip_v ? 'on' : ''}`} onClick={() => patch({ flip_v: !e.flip_v }, 'fv')}>Flip ↕</button>
      </div></div>
      {common(e)}
    </>
  }

  const stroke = (e: LineElement | BoxElement) => <>
    <Color label="Line colour" value={e.stroke} swatches={swatches} onChange={(v) => { patch({ stroke: v }, 'stroke'); setStyle({ stroke: v }) }} />
    <Num label="Line width (pt)" value={e.width} min={0.25} max={12} step={0.25} onChange={(v) => { patch({ width: v }, 'width'); setStyle({ width: v }) }} />
    <div className="field"><div className="field-label">Line style</div><Seg value={e.dash} options={DASHES} onChange={(v) => patch({ dash: v }, 'dash')} /></div>
  </>
  /** what an end of a line holds on to, with the side it leaves from and a way to let go */
  const attached = (e: LineElement, key: 'from' | 'to') => {
    const at = e[key]
    if (!at) return null
    const target = at.element !== undefined ? all.find((x) => x.id === at.element) : undefined
    const name = at.element !== undefined ? (target ? elementName(target, lib) : 'a removed element') : `panel ${panelNames[String(at.panel)] || at.panel}`
    const detach = () => {
      // the end stays where it is drawn now
      const now = resolveConnectors(elementsOf(id), U, lib, panelTargetsOf(id)).find((x) => x.id === e.id) as LineElement
      const { [key]: _gone, ...rest } = e
      commitElements(id, elementsOf(id).map((x) => (x.id === e.id ? { ...rest, ...(key === 'from' ? { x: now.x, y: now.y } : { x2: now.x2, y2: now.y2 }) } as FigElement : x)))
    }
    return (
      <div className="field" data-testid={`attach-${key}`}>
        <div className="field-label">{key === 'from' ? 'Start' : 'End'} is attached to <b>{name}</b></div>
        <div className="add-row">
          <select value={at.side ?? 'auto'} aria-label={`Side of the ${key === 'from' ? 'start' : 'end'}`} onChange={(ev) => patch({ [key]: { ...at, side: ev.target.value } }, `side-${key}`)}>
            {SIDES.map((s) => <option key={s} value={s}>{s === 'auto' ? 'Nearest point (automatic)' : s === 'center' ? 'Centre' : `${s[0].toUpperCase()}${s.slice(1)} side`}</option>)}
          </select>
          <button className="btn small" data-testid={`detach-${key}`} onClick={detach}>Detach</button>
        </div>
      </div>
    )
  }
  const lineProps = (e: LineElement) => <>
    {attached(e, 'from')}{attached(e, 'to')}
    {(e.from || e.to) ? <Num label="Space between the line and the object (pt)" value={e.gap ?? 2} min={0} max={20} step={0.5} onChange={(v) => patch({ gap: v }, 'gap')} />
      : <div className="field-help">Drag an end of the line onto an icon, shape, text or panel to attach it: it then follows the object when that is moved or resized.</div>}
    <div className="pair">
      <div className="field"><div className="field-label">Start</div><select value={e.tail} aria-label="Start of the line" onChange={(ev) => patch({ tail: ev.target.value }, 'tail')}>{ENDS.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></div>
      <div className="field"><div className="field-label">End</div><select value={e.head} aria-label="End of the line" data-testid="el-head" onChange={(ev) => patch({ head: ev.target.value }, 'head')}>{ENDS.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></div>
    </div>
    <div className="field-help">T-bar = inhibition, Ball = binding / interaction. Arrow at both ends = double-headed.</div>
    {stroke(e)}
    <Num label="Head size (pt; 0 = automatic)" value={e.head_size ?? 0} min={0} max={40} step={0.5} onChange={(v) => patch({ head_size: v }, 'hs')} />
    <Num label="Bend" value={e.bend} min={-1} max={1} step={0.02} onChange={(v) => patch({ bend: v }, 'bend')} />
    <div className="field"><button className="btn small" onClick={() => patch({ x: e.x2, y: e.y2, x2: e.x, y2: e.y, bend: -e.bend, from: e.to, to: e.from }, 'rev')}>Reverse direction</button></div>
    {common(e)}
  </>
  const boxProps = (e: BoxElement) => <>
    {isPath(e) && <>
      <div className="field"><div className="add-row">
        <button className={`btn small ${editPoints === e.id ? 'on' : ''}`} data-testid="edit-points" disabled={!!e.locked} title="Drag the points on the figure (Enter)" onClick={() => { setTool(null); setEditPoints(editPoints === e.id ? null : e.id) }}>Edit points</button>
        <button className={`btn small ${e.smooth ? 'on' : ''}`} data-testid="path-smooth" title="A smooth curve through the points, or straight edges" onClick={() => patch(fitPath({ ...e, smooth: !e.smooth }) as any, 'smooth')}>Smooth</button>
        <button className={`btn small ${e.closed ? 'on' : ''}`} data-testid="path-closed" disabled={(e.points?.length ?? 0) < 3} title="Join the last point to the first: a closed shape can be filled" onClick={() => patch(fitPath({ ...e, closed: !e.closed }) as any, 'closed')}>Closed</button>
      </div>
        <div className="field-help">{editPoints === e.id ? 'Drag a point; drag a small circle between two points to add one; double-click a point to remove it. Esc finishes.' : `${e.points?.length ?? 0} points. Double-click the shape on the figure to edit them.`}</div>
      </div>
      {!e.closed && <div className="pair">
        <div className="field"><div className="field-label">Start</div><select value={e.tail ?? 'none'} aria-label="Start of the path" onChange={(ev) => patch({ tail: ev.target.value }, 'tail')}>{ENDS.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></div>
        <div className="field"><div className="field-label">End</div><select value={e.head ?? 'none'} aria-label="End of the path" data-testid="path-head" onChange={(ev) => patch({ head: ev.target.value }, 'head')}>{ENDS.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></div>
      </div>}
    </>}
    {stroke(e)}
    {(e.shape === 'rect' || e.shape === 'roundrect' || e.shape === 'ellipse' || (e.shape === 'path' && e.closed)) && <>
      <Color label="Fill" value={e.fill} none="None" swatches={swatches} onChange={(v) => { patch({ fill: v }, 'fill'); setStyle({ fill: v }) }} />
      {e.fill && <Num label="Fill opacity" value={e.fill_opacity ?? 1} min={0} max={1} step={0.05} onChange={(v) => patch({ fill_opacity: v }, 'fo')} />}
    </>}
    {e.shape === 'roundrect' && <Num label="Corner radius (pt)" value={e.radius ?? 6} min={0} max={60} step={1} onChange={(v) => patch({ radius: v }, 'radius')} />}
    {(e.shape === 'bracket' || e.shape === 'brace') && <div className="field"><button className={`btn small ${e.flip_h ? 'on' : ''}`} onClick={() => patch({ flip_h: !e.flip_h }, 'fh')}>Flip ↔</button></div>}
    {common(e)}
  </>
  const imageProps = (e: FreeImageElement) => <>
    <div className="field"><div className="field-label">Name</div><input type="text" value={e.name} onChange={(ev) => patch({ name: ev.target.value }, 'name')} /></div>
    <Num label="Width (% of the page width)" value={Math.round(e.w * 1000) / 10} min={1} max={100} step={0.5} onChange={(v) => patch({ w: v / 100 }, 'w')} />
    <div className="field"><div className="add-row">
      <button className={`btn small ${e.flip_h ? 'on' : ''}`} onClick={() => patch({ flip_h: !e.flip_h }, 'fh')}>Flip ↔</button>
      <button className={`btn small ${e.flip_v ? 'on' : ''}`} onClick={() => patch({ flip_v: !e.flip_v }, 'fv')}>Flip ↕</button>
    </div></div>
    {common(e)}
    <ImageAdjustSection key={e.id} image={e} pixels={{ w: e.px, h: e.py }} vector={/^data:(image\/svg|application\/pdf)/.test(e.src)} onChange={(p) => patch(p, 'adjust')} />
  </>

  const aligns: [AlignHow, string, string][] = [['left', '⇤', 'Align left edges'], ['center', '↔', 'Align centres (horizontally)'], ['right', '⇥', 'Align right edges'], ['top', '⤒', 'Align top edges'], ['middle', '↕', 'Align middles (vertically)'], ['bottom', '⤓', 'Align bottom edges']]
  return (
    <div className="opt-section" data-testid="element-panel"><div className="opt-section-head" style={{ cursor: 'default' }}><span>Free elements: text, icons, shapes</span></div><div className="opt-section-body">
      <div className="tool-row five" data-testid="element-tools">
        {TOOL_LIST.map(([t, label, hint]) => <button key={t} className={`btn small ${tool === t ? 'on' : ''}`} data-tool={t} title={hint} onClick={() => setTool(tool === t ? null : t)}>{label}</button>)}
      </div>
      <div className="add-row">
        <button className={`btn small ${iconsOpen ? 'on' : ''}`} data-testid="open-icons" onClick={() => openIcons()} title="Biology icon library: cells, organelles, molecules, lab equipment, organisms …"><Icon name="sparkle" size={13} /> Icons…</button>
        <button className="btn small" data-testid="add-free-image" onClick={onAddImage} title="A small free-floating image, e.g. a logo"><Icon name="image" size={13} /> Image…</button>
        <span style={{ flex: 1 }} />
        <button className="icon-btn small" data-testid="el-undo" disabled={!canUndo(id)} title="Undo (Ctrl/Cmd+Z)" aria-label="Undo" onClick={() => undoElements(id)}><Icon name="undo" size={13} /></button>
        <button className="icon-btn small" data-testid="el-redo" disabled={!canRedo(id)} title="Redo (Ctrl/Cmd+Shift+Z)" aria-label="Redo" onClick={() => redoElements(id)}><Icon name="redo" size={13} /></button>
      </div>
      <div className="field-help">{tool ? `${TOOL_LIST.find((t) => t[0] === tool)![2]}. Esc cancels.`
        : 'Drawn on top of the panels, anywhere on the page. Click to select (Shift-click or drag a rectangle for several), drag to move (Shift: straight; Alt/Option: drag a copy), arrow keys nudge, Delete removes. Double-click empty space to add text; right-click for a menu.'}</div>
      <label className="field check"><input type="checkbox" checked={snap} data-testid="el-snap" onChange={(e) => setSnap(e.target.checked)} /><span>Snap to panels and other elements (hold Ctrl/Cmd to switch off while dragging)</span></label>

      {sel.length > 0 && <div className="anno-item" data-testid="el-props">
        <div className="anno-item-row"><b>{one ? elementName(one, lib) : `${sel.length} elements`}</b><span style={{ flex: 1 }} />
          <button className="btn small" data-testid="el-delete" onClick={() => { deleteElements(id, selected); onSelect([]) }}><Icon name="trash" size={12} /> Delete</button></div>
        <div className="tool-strip" data-testid="el-arrange">
          <button className="btn small" title="Duplicate (Ctrl/Cmd+D)" data-act="duplicate" onClick={() => onSelect(duplicateElements(id, selected))}><Icon name="copy" size={12} /></button>
          <button className="btn small" title="Bring to front" data-act="front" onClick={() => reorderElements(id, selected, 'front')}>⤒</button>
          <button className="btn small" title="Bring forward ( ] )" data-act="forward" onClick={() => reorderElements(id, selected, 'forward')}>↑</button>
          <button className="btn small" title="Send backward ( [ )" data-act="backward" onClick={() => reorderElements(id, selected, 'backward')}>↓</button>
          <button className="btn small" title="Send to back" data-act="back" onClick={() => reorderElements(id, selected, 'back')}>⤓</button>
          <button className={`btn small ${locked ? 'on' : ''}`} title="Lock: a locked element cannot be moved, resized or deleted with the keyboard" data-act="lock" onClick={() => patch({ locked: !locked }, 'lock')}>{locked ? 'Unlock' : 'Lock'}</button>
          {sel.length > 1 && <button className={`btn small ${grouped ? 'on' : ''}`} data-act="group" title={grouped ? 'Ungroup (Ctrl/Cmd+Shift+G)' : 'Group: the elements are selected and moved together (Ctrl/Cmd+G)'} onClick={() => groupElements(id, selected, !grouped)}>{grouped ? 'Ungroup' : 'Group'}</button>}
        </div>
        {sel.length > 1 && <div className="tool-strip" data-testid="el-flip">
          <button className="btn small" data-act="flip-h" title="Mirror the selection left ↔ right, about its middle" onClick={() => flipElements(id, selected, 'h', U, lib)}>Flip ↔</button>
          <button className="btn small" data-act="flip-v" title="Mirror the selection top ↕ bottom, about its middle" onClick={() => flipElements(id, selected, 'v', U, lib)}>Flip ↕</button>
          <span className="muted small" style={{ alignSelf: 'center' }}>Drag a corner of the selection to scale it (Shift: text sizes too), its round handle to turn it.</span>
        </div>}
        {sel.length > 1 && <div className="tool-strip" data-testid="el-align">
          {aligns.map(([how, glyph, title]) => <button key={how} className="btn small" title={title} data-align={how} onClick={() => alignElements(id, selected, how, U, lib)}>{glyph}</button>)}
          <button className="btn small" disabled={sel.length < 3} title="Distribute horizontally: equal gaps" data-align="dist-h" onClick={() => distributeElements(id, selected, 'h', U, lib)}>⇹ H</button>
          <button className="btn small" disabled={sel.length < 3} title="Distribute vertically: equal gaps" data-align="dist-v" onClick={() => distributeElements(id, selected, 'v', U, lib)}>⇳ V</button>
        </div>}
        {sel.length > 1 && <div className="tool-strip" data-testid="el-size">
          <span className="muted small" style={{ alignSelf: 'center' }}>Same</span>
          <button className="btn small" data-act="same-width" title="Make all selected as wide as the widest of them" onClick={() => matchSize(id, selected, 'width', U, lib)}>width</button>
          <button className="btn small" data-act="same-height" title="Make all selected as tall as the tallest of them" onClick={() => matchSize(id, selected, 'height', U, lib)}>height</button>
        </div>}
        {one?.kind === 'text' && textProps(one)}
        {one?.kind === 'icon' && iconProps(one)}
        {one?.kind === 'image' && imageProps(one)}
        {one && isLine(one) && lineProps(one)}
        {one && isBox(one) && boxProps(one)}
        {!one && <div className="field-help">Select a single element to change its text, colours or line style.</div>}
      </div>}

      {all.length > 0 && <details className="el-list" data-testid="el-list">
        <summary>All elements ({all.length}) — top first</summary>
        {[...all].reverse().map((e) => (
          <div key={e.id} className={`el-list-row ${selected.includes(e.id) ? 'on' : ''}`} onClick={(ev) => onSelect(ev.shiftKey ? [...new Set([...selected, ...withGroup(all, e.id)])] : withGroup(all, e.id))} onDoubleClick={() => { if (e.kind === 'text') onEditText(e.id) }}>
            <span className="el-list-kind">{e.kind === 'shape' ? (isLine(e) ? 'line' : e.shape) : e.kind}</span>
            <span className="el-list-name">{elementName(e, lib)}</span>
            {e.group && <span className="muted small" title="In a group">grp</span>}
            {e.locked && <span className="muted small" title="Locked">locked</span>}
          </div>
        ))}
      </details>}
    </div></div>
  )
}
