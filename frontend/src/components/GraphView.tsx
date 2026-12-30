import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { api, exportFile } from '../api'
import { download, safeName } from '../format'
import { graphSpec, useGraphRunner, wireForItem } from '../runner'
import { analysisView } from '../tables'
import { useStore } from '../store'
import type { GraphDef, GraphItem, Palette, Sheet } from '../types'
import { AnnotationLayer, AnnotationTool } from './AnnotationLayer'
import { GraphEditLayer } from './GraphEditLayer'
import { InlineSvg } from './InlineSvg'
import type { SeriesInfo } from './SeriesControls'
import { canRedoGraph, canUndoGraph } from '../edit/history'
import { patchSeries, resetSeries, stylesOf, withoutSeriesColors, LOOK_KEYS } from '../edit/series'
import { GuideView } from './Help'
import { OptionsForm } from './OptionsForm'
import { PlotlyView } from './PlotlyView'
import { StyleMenu } from './StyleMenu'
import { EditableText, Icon, MenuButton, Modal, Spinner } from './ui'

const FORMATS = [
  { id: 'png', label: 'PNG', hint: 'Slides, documents and the web', group: 'Image' },
  { id: 'tiff', label: 'TIFF', hint: 'High-resolution raster for journals', group: 'Image' },
  { id: 'pdf', label: 'PDF', hint: 'Vector — journals and print', group: 'Vector' },
  { id: 'svg', label: 'SVG', hint: 'Vector — edit in Illustrator / Inkscape / Figma', group: 'Vector' },
  { id: 'eps', label: 'EPS', hint: 'Vector — required by some journals', group: 'Vector' },
  { id: 'pptx', label: 'PowerPoint', hint: 'A slide with the picture and, where possible, a native chart you can restyle', group: 'Editable in Office' },
  { id: 'xlsx', label: 'Excel', hint: 'The plotted numbers with a live Excel chart', group: 'Editable in Office' },
  { id: 'jpg', label: 'JPEG', hint: 'Small files; not ideal for line art', group: 'Image' },
]

function ExportDialog({ item, def, sheet, onClose }: { item: GraphItem; def: GraphDef; sheet: Sheet; onClose: () => void }) {
  const toast = useStore((s) => s.toast)
  const [format, setFormat] = useState('png')
  const [dpi, setDpi] = useState(300)
  const [editable, setEditable] = useState(true)
  const [transparent, setTransparent] = useState(!!item.options.transparent)
  const [native, setNative] = useState(true)
  const [slide, setSlide] = useState('16:9')
  const [busy, setBusy] = useState(false)
  const raster = ['png', 'tiff', 'jpg'].includes(format)
  const office = format === 'pptx' || format === 'xlsx'
  const w = Number(item.options.width ?? 5), h = Number(item.options.height ?? 4)
  const go = async () => {
    setBusy(true)
    try {
      const spec = graphSpec({ ...item, options: { ...item.options, transparent: transparent && format !== 'jpg' && !office } })
      const columns = wireForItem(def, item.options, sheet)
      if (office) {
        await exportFile('/api/export/graph', { graph: spec, data: { columns }, format, dpi, name: item.name, options: { native_chart: native, slide } }, `${safeName(item.name)}.${format}`)
      } else {
        const blob = await api.exportGraph(spec, columns, format, dpi, editable)
        download(blob, `${safeName(item.name)}.${format}`)
      }
      onClose()
    } catch (e: any) {
      toast(e?.message ?? 'Export failed.', 'error')
    } finally {
      setBusy(false)
    }
  }
  const groups = ['Image', 'Vector', 'Editable in Office']
  return (
    <Modal title="Export graph" onClose={onClose} width={640}
      footer={<>
        <button className="btn" onClick={onClose}>Cancel</button>
        <button className="btn primary" disabled={busy} onClick={go}>{busy ? <Spinner /> : <Icon name="download" />} Export</button>
      </>}>
      {groups.map((g) => (
        <div key={g}>
          <div className="picker-group">{g}</div>
          <div className="export-formats">
            {FORMATS.filter((f) => f.group === g).map((f) => (
              <button key={f.id} className={`export-format ${format === f.id ? 'on' : ''}`} onClick={() => setFormat(f.id)}>
                <b>{f.label}</b><span>{f.hint}</span>
              </button>
            ))}
          </div>
        </div>
      ))}
      <div className="form-grid">
        {(raster || format === 'pptx') && (
          <>
            <label>Resolution</label>
            <div className="segmented">
              {[150, 300, 600, 1200].map((d) => <button key={d} className={dpi === d ? 'on' : ''} onClick={() => setDpi(d)}>{d} dpi</button>)}
            </div>
          </>
        )}
        {raster && (
          <>
            <label>Pixel size</label>
            <div className="muted">{Math.round(w * dpi)} × {Math.round(h * dpi)} px &nbsp;({w} × {h} in)</div>
          </>
        )}
        {(format === 'svg' || format === 'pdf') && (
          <>
            <label>Text</label>
            <label className="field check"><input type="checkbox" checked={editable} onChange={(e) => setEditable(e.target.checked)} />
              <span>Keep text as editable text (needs the font where you open the file); untick to convert text to outlines</span></label>
          </>
        )}
        {format === 'pptx' && (
          <>
            <label>Slide</label>
            <div className="segmented">{['16:9', '4:3'].map((r) => <button key={r} className={slide === r ? 'on' : ''} onClick={() => setSlide(r)}>{r}</button>)}</div>
            <label>Native chart</label>
            <label className="field check"><input type="checkbox" checked={native} onChange={(e) => setNative(e.target.checked)} />
              <span>Add a second slide with an editable PowerPoint chart (bar, line, scatter and pie graphs)</span></label>
          </>
        )}
        {!office && format !== 'jpg' && format !== 'eps' && (
          <>
            <label>Background</label>
            <label className="field check"><input type="checkbox" checked={transparent} onChange={(e) => setTransparent(e.target.checked)} />
              <span>Transparent</span></label>
          </>
        )}
      </div>
    </Modal>
  )
}

function PalettePicker({ palettes, value, onPick }: { palettes: Palette[]; value: string; onPick: (id: string) => void }) {
  const [at, setAt] = useState<{ x: number; y: number } | null>(null)
  const ref = useRef<HTMLDivElement>(null)
  const current = palettes.find((p) => p.id === value) ?? palettes[0]
  useEffect(() => {
    if (!at) return
    const down = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setAt(null) }
    const t = setTimeout(() => window.addEventListener('mousedown', down), 0)
    return () => { clearTimeout(t); window.removeEventListener('mousedown', down) }
  }, [at])
  const strip = (p: Palette) => <span className="pal-strip">{p.colors.slice(0, 8).map((c, i) => <i key={i} style={{ background: c }} />)}</span>
  return (
    <>
      <button className="btn" title="Color palette" onClick={(e) => { const r = e.currentTarget.getBoundingClientRect(); setAt({ x: r.left, y: r.bottom + 4 }) }}>
        {current && strip(current)} <Icon name="down" size={12} />
      </button>
      {at && createPortal(
        <div ref={ref} className="menu palette-menu" style={{ left: Math.min(at.x, window.innerWidth - 300), top: at.y }}>
          {palettes.map((p) => (
            <button key={p.id} className={`menu-item ${p.id === value ? 'on' : ''}`} onClick={() => { onPick(p.id); setAt(null) }}>
              {strip(p)}<span className="menu-label">{p.label}</span>
            </button>
          ))}
        </div>, document.body)}
    </>
  )
}

export function GraphView({ item }: { item: GraphItem }) {
  const catalog = useStore((s) => s.catalog)
  const def = catalog?.graphs.find((g) => g.id === item.graphType)
  const sheet = useStore((s) => s.sheets.find((x) => x.id === item.sheetId))
  const hasClip = useStore((s) => !!s.styleClipboard)
  const { setOptions, patchItem, renameItem, deleteItem, duplicateItem, changeGraphType, copyStyle, pasteStyle, resetOptions, toast, select } = useStore.getState()
  const { rerun } = useGraphRunner(item, def, sheet)
  const [exporting, setExporting] = useState(false)
  const [zoom, setZoom] = useState<number | 'fit'>('fit')
  const stage = useRef<HTMLDivElement>(null)
  const [box, setBox] = useState({ w: 800, h: 600 })
  const [focus, setFocus] = useState<{ name: string; nonce: number } | null>(null)
  const [tool, setTool] = useState<AnnotationTool>(null)
  const [about, setAbout] = useState(false)
  const paper = useRef<HTMLDivElement>(null)
  const drawing = useRef<{ svg: SVGSVGElement | null; plotly: any }>({ svg: null, plotly: null })
  const [drawn, setDrawn] = useState(0)
  const onSvgDrawn = useCallback((svg: SVGSVGElement | null) => { drawing.current.svg = svg; setDrawn((n) => n + 1) }, [])
  const onPlotlyDrawn = useCallback((gd: any) => { drawing.current.plotly = gd; setDrawn((n) => n + 1) }, [])
  const { undoGraph, redoGraph } = useStore.getState()
  const catalogPalette = catalog?.palettes.find((p) => p.id === item.options.palette) ?? catalog?.palettes[0]
  const others = useStore((s) => s.items.filter((i) => i.kind === 'graph' && i.sheetId === item.sheetId && i.id !== item.id).length)

  // Ctrl/Cmd+Z and Y (or Shift+Z) on a graph undo changes to the graph, not to the data
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const k = e.key.toLowerCase()
      if (!(e.ctrlKey || e.metaKey) || (k !== 'z' && k !== 'y')) return
      const t = e.target as HTMLInputElement
      // text boxes keep their own undo
      if (t?.tagName === 'TEXTAREA' || (t?.tagName === 'INPUT' && !['checkbox', 'radio', 'color', 'range', 'button'].includes(t.type)) || document.querySelector('.modal-backdrop')) return
      e.preventDefault()
      if (k === 'y' || e.shiftKey) redoGraph(item.id)
      else undoGraph(item.id)
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [item.id])   // eslint-disable-line react-hooks/exhaustive-deps

  useLayoutEffect(() => {
    const el = stage.current
    if (!el) return
    const ro = new ResizeObserver(() => setBox({ w: el.clientWidth, h: el.clientHeight }))
    ro.observe(el)
    setBox({ w: el.clientWidth, h: el.clientHeight })
    return () => ro.disconnect()
  }, [])

  const related = useMemo(() => {
    if (!def || !catalog) return []
    const data = (g: GraphDef) => g.options.filter((o) => o.section === 'Data').map((o) => o.name).join(',')
    return catalog.graphs.filter((g) => data(g) === data(def))
  }, [def, catalog])

  if (!def || !catalog) return <div className="empty-state"><h3>Unknown graph type</h3></div>

  const wIn = Number(item.options.width ?? 5), hIn = Number(item.options.height ?? 4)
  const natW = wIn * 96, natH = hIn * 96
  const fit = Math.min((box.w - 64) / natW, (box.h - 64) / natH)
  const scale = zoom === 'fit' ? Math.max(0.2, Math.min(fit, 2.2)) : zoom
  const has = (name: string) => def.options.some((o) => o.name === name)
  const geometrySections = [...new Set(def.options.map((o) => o.section ?? ''))].filter((s) => !['Data', 'Titles & labels', 'Colors & theme', 'Axes', 'Legend', 'Fonts', 'Size', 'Significance', ''].includes(s))

  /** show one setting in the options panel */
  const showOption = (name: string) => { if (has(name)) setFocus({ name, nonce: Date.now() }) }

  const dataSets: SeriesInfo | undefined = (() => {
    if (!has('series_styles') || !item.meta?.series) return undefined
    const styles = stylesOf(item.options)
    // hidden data sets stay listed even if the drawing leaves them out, so that they can be shown again
    const listed = [...item.meta.series]
    for (const [name, st] of Object.entries(styles)) if (st.hidden && !listed.some((s) => s.name === name)) listed.push({ name, color: st.color ?? '#999999' })
    const change = (patch: Record<string, any>) => setOptions(item.id, patch)
    return {
      series: listed,
      features: (item.meta.series_features ?? []) as string[],
      styles,
      swatches: catalogPalette?.colors ?? [],
      others,
      // read the store, not the render: two quick changes must both count
      onPatch: (name, patch) => {
        const now = useStore.getState().items.find((i) => i.id === item.id)
        if (now) change({ series_styles: patchSeries(now.options, name, patch) })
      },
      onReset: (name) => change(resetSeries(item.options, name)),
      isCustom: (name) => !!styles[name] || !!item.options.group_colors?.[name],
      onApplyAll: (name) => {
        const own: Record<string, any> = { ...styles[name], color: styles[name]?.color ?? listed.find((s) => s.name === name)?.color }
        const look = Object.fromEntries(LOOK_KEYS.map((k) => [k, own[k]]))
        const state = useStore.getState()
        const rest = state.items.filter((i) => i.kind === 'graph' && i.sheetId === item.sheetId && i.id !== item.id
          && catalog.graphs.find((g) => g.id === i.graphType)?.options.some((o) => o.name === 'series_styles'))
        rest.forEach((g) => state.setOptions(g.id, { series_styles: patchSeries(g.options, name, look) }))
        toast(rest.length ? `“${name}” now looks the same in ${rest.length} other graph${rest.length === 1 ? '' : 's'} of this table.` : 'No other graph of this table has settings for single data sets.')
      },
    }
  })()

  const shown = !!(item.engine === 'plotly' ? item.figure : item.svg) && item.status !== 'incomplete' && item.status !== 'error'
  const analysis = sheet && analysisView(sheet, def.id)

  const copyImage = async () => {
    if (!sheet) return
    try {
      const blob = await api.exportGraph(graphSpec(item), wireForItem(def, item.options, sheet), 'png', 300, false)
      await navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })])
      toast('Graph copied to the clipboard (300 dpi PNG).')
    } catch (e: any) {
      toast('Could not copy the image — use Export instead.', 'error')
    }
  }

  return (
    <div className="split graph-split">
      <section className="content">
        <div className="content-head">
          <EditableText className="content-title" value={item.name} onCommit={(v) => renameItem(item.id, v)} />
          <div className="content-actions">
            {item.status === 'running' && <span className="status"><Spinner /> Drawing…</span>}
            <button className="icon-btn" title="Undo a change to this graph (Ctrl+Z)" aria-label="Undo" disabled={!canUndoGraph(item.id)} onClick={() => undoGraph(item.id)}><Icon name="undo" /></button>
            <button className="icon-btn" title="Redo (Ctrl+Shift+Z)" aria-label="Redo" disabled={!canRedoGraph(item.id)} onClick={() => redoGraph(item.id)}><Icon name="redo" /></button>
            <StyleMenu graphIds={[item.id]} sourceId={item.id} />
            <button className="btn primary" onClick={() => setExporting(true)} disabled={!sheet}><Icon name="download" /> Export</button>
            <MenuButton className="btn" items={[
              { label: 'Copy image to clipboard', icon: 'image', onClick: copyImage },
              { label: 'Copy this graph’s look', icon: 'wand', onClick: () => copyStyle(item.id) },
              { label: 'Paste look', icon: 'paste', disabled: !hasClip, onClick: () => pasteStyle(item.id) },
              { label: 'Show all graphs', icon: 'layers', onClick: () => select({ kind: 'board' }) },
              { label: 'Redraw', icon: 'refresh', onClick: rerun },
              { label: 'Reset appearance to defaults', icon: 'refresh', onClick: () => resetOptions(item.id) },
              { divider: true },
              { label: 'Duplicate', icon: 'copy', onClick: () => duplicateItem(item.id) },
              { label: 'Delete', icon: 'trash', danger: true, onClick: () => deleteItem(item.id) },
            ]}><Icon name="more" /></MenuButton>
          </div>
        </div>
        <div className="graph-toolbar">
          <div className="tool">
            <span className="tool-label">Graph</span>
            <select value={item.graphType} onChange={(e) => changeGraphType(item.id, e.target.value)}>
              {related.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}
            </select>
          </div>
          <div className="tool">
            <span className="tool-label">Engine</span>
            <div className="segmented">
              <button className={item.engine === 'matplotlib' ? 'on' : ''} onClick={() => patchItem(item.id, { engine: 'matplotlib' })} title="Python · matplotlib">Matplotlib</button>
              <button className={item.engine === 'ggplot2' ? 'on' : ''} disabled={!catalog.engines.r}
                title={catalog.engines.r ? 'R · ggplot2' : 'R is not installed'} onClick={() => patchItem(item.id, { engine: 'ggplot2' })}>ggplot2</button>
              <button className={item.engine === 'plotly' ? 'on' : ''} disabled={!catalog.engines.plotly?.available}
                title={catalog.engines.plotly?.available ? 'Interactive: point at marks to read values, drag to zoom (double-click to zoom back out)' : 'Plotly is not installed'}
                onClick={() => patchItem(item.id, { engine: 'plotly' })}>Interactive</button>
            </div>
          </div>
          <div className="tool">
            <span className="tool-label">Theme</span>
            <select value={item.options.theme} onChange={(e) => setOptions(item.id, { theme: e.target.value })}>
              {catalog.themes.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
            </select>
          </div>
          {has('palette') && (
            <div className="tool">
              <span className="tool-label">Colors</span>
              <PalettePicker palettes={catalog.palettes} value={item.options.palette} onPick={(id) => setOptions(item.id, { palette: id, group_colors: {}, ...(has('series_styles') ? { series_styles: withoutSeriesColors(item.options).series_styles ?? {} } : {}) })} />
            </div>
          )}
          {has('colormap') && (
            <div className="tool">
              <span className="tool-label">Colors</span>
              <PalettePicker palettes={catalog.colormaps} value={item.options.colormap} onPick={(id) => setOptions(item.id, { colormap: id })} />
            </div>
          )}
          {has('annotations') && (
            <div className="tool">
              <span className="tool-label">Annotate</span>
              <div className="segmented">
                <button className={tool === 'text' ? 'on' : ''} title="Click on the graph to add text" onClick={() => setTool(tool === 'text' ? null : 'text')}>T Text</button>
                <button className={tool === 'arrow' ? 'on' : ''} title="Drag on the graph to draw an arrow" onClick={() => setTool(tool === 'arrow' ? null : 'arrow')}>↗ Arrow</button>
              </div>
            </div>
          )}
          <div className="tool grow" />
          <div className="tool">
            <div className="segmented">
              <button onClick={() => setZoom(Math.max(0.2, +(scale - 0.2).toFixed(2)))} title="Zoom out">−</button>
              <button className={zoom === 'fit' ? 'on' : ''} onClick={() => setZoom('fit')} title="Fit to window">{Math.round(scale * 100)}%</button>
              <button onClick={() => setZoom(Math.min(4, +(scale + 0.2).toFixed(2)))} title="Zoom in">+</button>
            </div>
          </div>
        </div>
        <div className="graph-stage" ref={stage}>
          {!sheet && <div className="empty-state"><h3>The data table for this graph was deleted.</h3></div>}
          {sheet && item.status === 'incomplete' && (
            <div className="empty-state">
              <Icon name="sliders" size={28} />
              <h3>Choose your data</h3>
              <p>Pick columns in the <b>Data</b> section on the right: <b>{item.message}</b></p>
            </div>
          )}
          {sheet && item.status === 'error' && (
            <div className="error-box">
              <Icon name="warn" size={18} />
              <div>
                <div className="error-title">This graph could not be drawn</div>
                {(item.message ?? '').split('\n').map((l, i) => <p key={i}>{l}</p>)}
              </div>
            </div>
          )}
          {sheet && shown && (
            <div ref={paper} key={item.engine === 'plotly' ? 'interactive' : 'static'}
              className={`graph-paper ${item.engine === 'plotly' ? 'interactive' : ''} ${item.status === 'running' ? 'stale' : ''} ${item.engine !== 'plotly' && item.options.transparent ? 'checker' : ''} ${tool ? 'placing' : ''}`}
              style={{ width: natW * scale, height: natH * scale }}>
              {item.engine === 'plotly'
                ? <PlotlyView figure={item.figure} width={natW} height={natH} scale={scale} onSvg={(svg) => patchItem(item.id, { svg })} onDrawn={onPlotlyDrawn} />
                : <InlineSvg svg={item.svg!} label={item.name} onDrawn={onSvgDrawn} />}
              {has('annotations') && (
                <AnnotationLayer items={Array.isArray(item.options.annotations) ? item.options.annotations : []} tool={tool}
                  onChange={(next) => setOptions(item.id, { annotations: next })} onToolDone={() => setTool(null)} />
              )}
              <GraphEditLayer paper={paper} drawing={drawing} drawn={drawn} item={item} def={def} sheet={analysis}
                width={natW} height={natH} scale={scale} disabled={!!tool} dataSets={dataSets}
                onChange={(patch) => setOptions(item.id, patch)} onMore={showOption} />
            </div>
          )}
          {sheet && !(item.engine === 'plotly' ? item.figure : item.svg) && (item.status === 'idle' || item.status === 'running') && <div className="empty-state"><Spinner size={22} /><p>Drawing…</p></div>}
        </div>
        {item.meta?.warnings?.length ? (
          <div className="graph-warnings"><Icon name="warn" size={14} /> {item.meta.warnings.join(' ')}</div>
        ) : null}
      </section>
      <aside className="panel right">
        <div className="panel-head">
          <div>
            <div className="panel-title">Format graph {def.guide && <button className="info-btn" title="About this graph type: when to use it and how to make it read well" onClick={() => setAbout(true)}>i</button>}</div>
            <div className="panel-sub">
              {def.name}{sheet && <> · <button className="link" onClick={() => select({ kind: 'sheet', id: sheet.id })}>{sheet.name}</button></>}
            </div>
          </div>
        </div>
        <OptionsForm schema={def.options} values={item.options} sheet={analysis} scope={`g:${def.render_type}`} searchable
          groups={item.meta?.groups} onChange={(patch) => setOptions(item.id, patch)} focus={focus} dataSets={dataSets}
          openSections={['Data', 'Data sets', 'Titles & labels', ...geometrySections.slice(0, 1)]} />
      </aside>
      {about && def.guide && <Modal title={`About: ${def.name}`} onClose={() => setAbout(false)} width={640}><GuideView guide={def.guide} /></Modal>}
      {exporting && sheet && <ExportDialog item={item} def={def} sheet={sheet} onClose={() => setExporting(false)} />}
    </div>
  )
}
