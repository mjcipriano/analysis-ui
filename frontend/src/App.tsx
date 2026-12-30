import { useEffect, useRef, useState } from 'react'
import { startAgentBridge } from './agent'
import { loadAiConfig } from './ai'
import { AnalysisView } from './components/AnalysisView'
import { ClaudeConnect } from './components/ClaudeConnect'
import { AiImport, AiSettings, Assistant, useAiReady } from './components/Assistant'
import { Board } from './components/Board'
import { CommandPalette } from './components/CommandPalette'
import { ExportAll } from './components/ExportAll'
import { ZoomControl, zoomMenuEntries } from './components/ZoomControl'
import { NewSchematicHost } from './components/NewSchematic'
import { PlateView } from './components/PlateView'
import { addPlate } from './plates'
import { MethodsDialog } from './components/Methods'
import { GraphView } from './components/GraphView'
import { HelpCenter } from './components/Help'
import { LayoutView } from './components/LayoutView'
import { addImagesToLayout, isImageFile } from './figureImport'
import { notesSpec } from './figure'
import { AnalysisPicker, GraphGallery } from './components/Pickers'
import { SheetView } from './components/SheetView'
import { NewTableDialog, TableTypeDialog } from './components/TableDialogs'
import { Sidebar } from './components/Sidebar'
import { EditableText, Icon, Menu, MenuButton, Spinner } from './components/ui'
import { importFiles, importText, PasteDialog, Welcome } from './components/Welcome'
import { download, safeName } from './format'
import { projectSnapshot, useStore } from './store'
import type { Sheet } from './types'
import { pendingFiles } from './desktop'

let bridgeStarted = false

export default function App() {
  const catalog = useStore((s) => s.catalog)
  const catalogError = useStore((s) => s.catalogError)
  const selection = useStore((s) => s.selection)
  const sheets = useStore((s) => s.sheets)
  const items = useStore((s) => s.items)
  const layouts = useStore((s) => s.layouts)
  const plates = useStore((s) => s.plates)
  const name = useStore((s) => s.name)
  const dark = useStore((s) => s.dark)
  const toasts = useStore((s) => s.toasts)
  const ui = useStore((s) => s.ui)
  const agentBusy = useStore((s) => s.agentBusy)
  const { loadCatalog, setDark, setProjectName, newProject, select, dismissToast, setUi } = useStore.getState()
  const [analyzeFor, setAnalyzeFor] = useState<{ sheet: Sheet; only?: string[] } | null>(null)
  const [graphFor, setGraphFor] = useState<{ sheet: Sheet; only?: string[] } | null>(null)
  const [paste, setPaste] = useState(false)
  const [exportAll, setExportAll] = useState(false)
  const [methods, setMethods] = useState(false)
  const [dataMenu, setDataMenu] = useState<{ x: number; y: number } | null>(null)
  const [dragging, setDragging] = useState(false)
  const file = useRef<HTMLInputElement>(null)
  const aiOn = useAiReady()

  useEffect(() => { loadCatalog() }, [])   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (catalog && !bridgeStarted) { bridgeStarted = true; startAgentBridge() } }, [catalog])
  // Desktop application: open the files it was started with (or given later), and show its messages
  useEffect(() => {
    if (!catalog?.desktop) return
    const open = async () => { const files = await pendingFiles(); if (files.length) importFiles(files) }
    const note = (e: Event) => { const d = (e as CustomEvent).detail; useStore.getState().toast(d.text, d.kind) }
    open()
    window.addEventListener('focus', open)
    window.addEventListener('aui-desktop-open', open)
    window.addEventListener('aui-toast', note)
    return () => { window.removeEventListener('focus', open); window.removeEventListener('aui-desktop-open', open); window.removeEventListener('aui-toast', note) }
  }, [catalog])   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { document.documentElement.dataset.theme = dark ? 'dark' : 'light' }, [dark])
  useEffect(() => { document.title = `${name} — Analysis UI` }, [name])

  // Global shortcuts and "paste anywhere to create a table"
  useEffect(() => {
    const typing = (t: EventTarget | null) => { const tag = (t as HTMLElement)?.tagName; return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || (t as HTMLElement)?.isContentEditable }
    const key = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setUi({ palette: !useStore.getState().ui.palette }) }
      if (e.key === 'F1') { e.preventDefault(); setUi({ help: useStore.getState().ui.help ? null : { tab: 'start' } }) }
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'j') { e.preventDefault(); setUi({ assistant: !useStore.getState().ui.assistant }) }
    }
    const onPaste = (e: ClipboardEvent) => {
      const st = useStore.getState()
      if (typing(e.target) || st.selection.kind === 'sheet' || st.selection.kind === 'plate' || document.querySelector('.modal-backdrop')) return
      const text = e.clipboardData?.getData('text/plain') ?? ''
      if (text.trim().split(/\r?\n/).length < 2 && !text.includes('\t')) return
      e.preventDefault()
      importText(text)
    }
    window.addEventListener('keydown', key)
    window.addEventListener('paste', onPaste)
    return () => { window.removeEventListener('keydown', key); window.removeEventListener('paste', onPaste) }
  }, [])   // eslint-disable-line react-hooks/exhaustive-deps

  const saveProject = () => {
    download(new Blob([JSON.stringify(projectSnapshot(true))], { type: 'application/json' }), `${safeName(name)}.aui.json`)
  }

  if (catalogError) {
    return (
      <div className="boot">
        <Icon name="warn" size={30} />
        <h2>{catalogError}</h2>
        <p>Start it with <code>analysis-ui</code> (or <code>./run.sh</code>) and reload this page.</p>
        <button className="btn primary" onClick={loadCatalog}>Try again</button>
      </div>
    )
  }
  if (!catalog) return <div className="boot"><Spinner size={26} /><p>Starting the R and Python engines…</p></div>

  const sheet = selection.kind === 'sheet' ? sheets.find((s) => s.id === selection.id) : undefined
  const item = selection.kind === 'analysis' || selection.kind === 'graph' ? items.find((i) => i.id === selection.id) : undefined
  const layout = selection.kind === 'layout' ? layouts.find((l) => l.id === selection.id) : undefined
  const board = selection.kind === 'board'
  const plate = selection.kind === 'plate' ? plates.find((p) => p.id === selection.id) : undefined
  const showWelcome = selection.kind === 'welcome' || (!sheet && !item && !layout && !board && !plate)
  const mac = /Mac/i.test(navigator.platform)

  return (
    <div className={`app ${dragging ? 'dragging' : ''}`}
      onDragOver={(e) => { if (e.dataTransfer.types.includes('Files')) { e.preventDefault(); setDragging(true) } }}
      onDragLeave={(e) => { if (e.currentTarget === e.target) setDragging(false) }}
      onDrop={(e) => {
        if (!e.dataTransfer.files.length) return
        e.preventDefault(); setDragging(false)
        // on a figure layout, image files become image panels; anything else is data to import
        const files = [...e.dataTransfer.files]
        const images = layout ? files.filter(isImageFile) : []
        if (layout && images.length) addImagesToLayout(layout.id, images)
        const rest = files.filter((f) => !images.includes(f))
        if (rest.length) { const dt = new DataTransfer(); rest.forEach((f) => dt.items.add(f)); importFiles(dt.files) }
      }}>
      <header className="topbar">
        <button className="brand" onClick={() => select({ kind: 'welcome' })} title="Home">
          <svg width="22" height="22" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="#4F46E5" /><rect x="6" y="17" width="4.500" height="9" rx="1" fill="#fff" opacity=".75" /><rect x="13.750" y="10" width="4.500" height="16" rx="1" fill="#fff" /><rect x="21.500" y="14" width="4.500" height="12" rx="1" fill="#fff" opacity=".75" /><path d="M8 11.500 16 5.500l8 4" fill="none" stroke="#FDE68A" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" /></svg>
          <span>Analysis UI</span>
        </button>
        <EditableText className="project-name" value={name} onCommit={setProjectName} />
        <button className="search-pill" onClick={() => setUi({ palette: true })}>
          <Icon name="search" size={14} /><span>Search or run anything…</span><kbd>{mac ? '⌘' : 'Ctrl'} K</kbd>
        </button>
        <div className="topbar-actions">
          {agentBusy && <span className="agent-pill" title="An AI agent is operating the app"><span className="pulse" /> AI working</span>}
          <MenuButton className="btn ghost" items={[
            { label: 'New project', icon: 'plus', onClick: () => { if ((!sheets.length && !plates.length) || confirm('Start a new project? Unsaved work in the current project will be lost.')) newProject() } },
            { label: 'Open project or data file…', icon: 'folder', onClick: () => file.current?.click() },
            { label: 'Save project', icon: 'save', onClick: saveProject, disabled: !sheets.length && !plates.length, hint: '.aui.json' },
            { label: 'Export everything…', icon: 'download', onClick: () => setExportAll(true), disabled: !sheets.length && !layouts.length, hint: 'zip' },
            { label: 'Methods paragraph…', icon: 'results', onClick: () => setMethods(true), disabled: !items.length && !layouts.some((l) => notesSpec(l)), hint: 'draft' },
            { divider: true },
            { label: 'AI settings (API key)…', icon: 'sliders', onClick: () => setUi({ aiSettings: true }) },
            { label: 'Connect to Claude…', icon: 'link', hint: 'your account', onClick: () => setUi({ claudeConnect: true }) },
            ...zoomMenuEntries(catalog.desktop),
          ]}><Icon name="folder" /> File <Icon name="down" size={12} /></MenuButton>
          <button className="btn ghost" onClick={() => file.current?.click()} title={aiOn && loadAiConfig().importWithAi ? 'Import a file (AI helps structure it)' : 'Import a file'}><Icon name="upload" /> Import</button>
          <button className={`btn ${ui.assistant ? 'accent-soft' : 'ghost'}`} onClick={() => setUi({ assistant: !ui.assistant })} title={`Assistant (${mac ? '⌘' : 'Ctrl'}+J)`}><Icon name="sparkle" /> Assistant</button>
          <button className="btn ghost" onClick={() => setUi({ help: { tab: 'start' } })} title="Help, guides and glossary (F1)"><Icon name="info" /> Help</button>
          <span className="engines" title={`Python ready · ${catalog.engines.r ? `R ${catalog.engines.r_version} ready` : `R not found — R analyses and ggplot2 graphs are disabled${catalog.engines.r_hint ? `. ${catalog.engines.r_hint}` : ''}`}`}>
            <span className="engine-pill ok">Python</span>
            <span className={`engine-pill ${catalog.engines.r ? 'ok' : 'off'}`}>R</span>
          </span>
          <button className="icon-btn" title={dark ? 'Light mode' : 'Dark mode'} onClick={() => setDark(!dark)}><Icon name={dark ? 'sun' : 'moon'} /></button>
        </div>
        <input ref={file} type="file" hidden multiple accept={[...catalog.import_extensions, '.aui', '.json'].join(',')}
          onChange={(e) => { if (e.target.files) importFiles(e.target.files); e.target.value = '' }} />
      </header>
      <div className="workspace">
        <Sidebar onAnalyze={(s) => setAnalyzeFor({ sheet: s })} onGraph={(s) => setGraphFor({ sheet: s })} onNewData={(e) => { const r = e.currentTarget.getBoundingClientRect(); setDataMenu({ x: r.left, y: r.bottom + 4 }) }} />
        <main className="main">
          {showWelcome && <Welcome />}
          {!showWelcome && sheet && <SheetView key={sheet.id} sheet={sheet} onAnalyze={(only) => setAnalyzeFor({ sheet, only })} onGraph={(only) => setGraphFor({ sheet, only })} />}
          {!showWelcome && item?.kind === 'analysis' && <AnalysisView key={item.id} item={item} />}
          {!showWelcome && item?.kind === 'graph' && <GraphView key={item.id} item={item} />}
          {!showWelcome && layout && <LayoutView key={layout.id} layout={layout} />}
          {!showWelcome && board && <Board />}
          {!showWelcome && plate && <PlateView key={plate.id} plate={plate} />}
        </main>
        <Assistant />
      </div>
      {dataMenu && <Menu at={dataMenu} onClose={() => setDataMenu(null)} items={[
        { label: 'New data table…', icon: 'table', hint: 'choose a type', onClick: () => setUi({ newTable: {} }) },
        { label: 'Which table do I need?', icon: 'wand', onClick: () => setUi({ newTable: { tab: 'guide' } }) },
        { label: 'Import file…', icon: 'upload', onClick: () => file.current?.click() },
        { label: 'Paste data…', icon: 'paste', onClick: () => setPaste(true) },
        { label: 'Read a plate…', icon: 'grid', hint: '96 / 384 wells', onClick: () => { addPlate() } },
        { label: 'Example data…', icon: 'sparkle', onClick: () => select({ kind: 'welcome' }) },
      ]} />}
      {analyzeFor && <AnalysisPicker sheet={analyzeFor.sheet} only={analyzeFor.only} onClose={() => setAnalyzeFor(null)} />}
      {graphFor && <GraphGallery sheet={graphFor.sheet} only={graphFor.only} onClose={() => setGraphFor(null)} />}
      {paste && <PasteDialog onClose={() => setPaste(false)} />}
      {ui.aiSettings && <AiSettings onClose={() => setUi({ aiSettings: false })} />}
      <ClaudeConnect />
      <ZoomControl />
      {exportAll && <ExportAll onClose={() => setExportAll(false)} />}
      <NewSchematicHost />
      {methods && <MethodsDialog onClose={() => setMethods(false)} />}
      <AiImport />
      <HelpCenter />
      <NewTableDialog />
      <TableTypeDialog />
      <CommandPalette onImport={() => file.current?.click()} />
      {dragging && <div className="drop-overlay"><Icon name="upload" size={34} /><div>{layout ? 'Drop images to add them to this figure (data files are imported as tables)' : 'Drop files to import'}</div>{aiOn && loadAiConfig().importWithAi && <span>AI will work out where the tables are</span>}</div>}
      <div className="toasts">
        {toasts.map((t) => (
          <div key={t.id} className={`toast ${t.kind}`} onClick={() => dismissToast(t.id)}>
            <Icon name={t.kind === 'error' ? 'warn' : 'check'} size={15} /> <span>{t.text}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
