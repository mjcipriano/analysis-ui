import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { aiReady, ChatMessage, DEFAULT_AI, loadAiConfig, requestConfig, runAssistant, saveAiConfig, Step } from '../ai'
import { useStore } from '../store'
import type { AiConfig } from '../types'
import { Icon, Modal, Spinner } from './ui'

/** Re-render when the AI settings change. */
export function useAiReady(): boolean {
  const [, bump] = useState(0)
  const catalog = useStore((s) => s.catalog)
  useEffect(() => {
    const f = () => bump((n) => n + 1)
    window.addEventListener('aui-ai-config', f)
    return () => window.removeEventListener('aui-ai-config', f)
  }, [])
  return !!catalog && aiReady()
}

const PRESETS: { label: string; base_url: string; model: string }[] = [
  { label: 'OpenAI', base_url: 'https://api.openai.com/v1', model: 'gpt-4o-mini' },
  { label: 'OpenRouter', base_url: 'https://openrouter.ai/api/v1', model: 'openai/gpt-4o-mini' },
  { label: 'Groq', base_url: 'https://api.groq.com/openai/v1', model: 'llama-3.3-70b-versatile' },
  { label: 'Ollama (local)', base_url: 'http://localhost:11434/v1', model: 'llama3.1' },
  { label: 'LM Studio (local)', base_url: 'http://localhost:1234/v1', model: 'local-model' },
]

export function AiSettings({ onClose }: { onClose: () => void }) {
  const server = useStore((s) => s.catalog?.ai)
  const [cfg, setCfg] = useState<AiConfig>(loadAiConfig())
  const [test, setTest] = useState<{ state: 'idle' | 'busy' | 'ok' | 'error'; text?: string }>({ state: 'idle' })
  const set = (p: Partial<AiConfig>) => { setCfg((c) => ({ ...c, ...p })); setTest({ state: 'idle' }) }
  const run = async () => {
    setTest({ state: 'busy' })
    try {
      const res = await api.aiChat({ base_url: cfg.base_url, api_key: cfg.api_key, model: cfg.model }, [{ role: 'user', content: 'Reply with the single word: ready' }])
      setTest(res.status === 'ok' ? { state: 'ok', text: `Connected — ${res.model ?? cfg.model} answered.` } : { state: 'error', text: res.message })
    } catch (e: any) { setTest({ state: 'error', text: e?.message ?? 'Request failed.' }) }
  }
  return (
    <Modal title="AI settings — bring your own key" onClose={onClose} width={580}
      footer={<>
        <button className="btn" onClick={run} disabled={test.state === 'busy'}>{test.state === 'busy' ? <Spinner /> : <Icon name="refresh" />} Test connection</button>
        <span style={{ flex: 1 }} />
        <button className="btn" onClick={onClose}>Cancel</button>
        <button className="btn primary" onClick={() => { saveAiConfig(cfg); onClose() }}>Save</button>
      </>}>
      <p className="muted">Works with any OpenAI-compatible server. Your key is stored only in this browser and is sent to the
        Analysis UI server on your computer, which passes it to the address below.</p>
      <div className="preset-row">
        {PRESETS.map((p) => <button key={p.label} className={`chip-btn ${cfg.base_url === p.base_url ? 'on' : ''}`} onClick={() => set({ base_url: p.base_url, model: p.model })}>{p.label}</button>)}
      </div>
      <div className="form-grid">
        <label>Server address</label>
        <input value={cfg.base_url} onChange={(e) => set({ base_url: e.target.value })} placeholder={DEFAULT_AI.base_url} spellCheck={false} />
        <label>API key</label>
        <input type="password" value={cfg.api_key} onChange={(e) => set({ api_key: e.target.value })} placeholder={server?.has_key ? 'using the key set on the server' : 'sk-…  (leave empty for local servers)'} autoComplete="off" />
        <label>Model</label>
        <input value={cfg.model} onChange={(e) => set({ model: e.target.value })} placeholder={DEFAULT_AI.model} spellCheck={false} />
        <label>Importing</label>
        <label className="field check"><input type="checkbox" checked={cfg.importWithAi} onChange={(e) => set({ importWithAi: e.target.checked })} />
          <span>Let AI structure files and pasted data on import (you confirm before anything is created)</span></label>
      </div>
      {test.text && <div className={`res-text ${test.state === 'ok' ? 'summary' : 'warning'}`} style={{ marginTop: 14 }}><div><p>{test.text}</p></div></div>}
      {server?.configured && <p className="muted small" style={{ marginTop: 12 }}>This server also has its own AI settings ({server.model} at {server.base_url}); they are used when no key is entered here.</p>}
    </Modal>
  )
}

interface Bubble { role: 'user' | 'assistant' | 'error'; text: string; steps?: Step[] }

const SUGGESTIONS = [
  'Compare the groups with the right test and make a graph',
  'Run a one-way ANOVA with Dunnett’s test against the first group',
  'Make all graphs look like a Nature figure and combine them into one figure',
  'Clean up this table: fix the column names and types',
]

const TOOL_LABEL: Record<string, string> = {
  get_table: 'Read table', create_table: 'Created table', update_table: 'Edited table', describe: 'Looked up options', add_analysis: 'Ran analysis',
  add_graph: 'Made graph', set_options: 'Changed options', get_item: 'Read results', delete_item: 'Deleted', apply_style: 'Applied style', create_layout: 'Built figure',
}

export function Assistant() {
  const open = useStore((s) => s.ui.assistant)
  const setUi = useStore((s) => s.setUi)
  const ready = useAiReady()
  const [bubbles, setBubbles] = useState<Bubble[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [live, setLive] = useState<Step[]>([])
  const history = useRef<ChatMessage[]>([])
  const ctrl = useRef<AbortController | null>(null)
  const scroller = useRef<HTMLDivElement>(null)
  useEffect(() => { scroller.current?.scrollTo({ top: 1e9, behavior: 'smooth' }) }, [bubbles, live, busy])
  if (!open) return null

  const send = async (text: string) => {
    const q = text.trim()
    if (!q || busy) return
    setInput('')
    setBubbles((b) => [...b, { role: 'user', text: q }])
    setBusy(true); setLive([])
    useStore.setState({ agentBusy: true })
    ctrl.current = new AbortController()
    const steps: Step[] = []
    try {
      const out = await runAssistant(history.current, q, (st) => { steps.push(st); setLive([...steps]) }, ctrl.current.signal)
      history.current = out.messages.slice(-40)
      setBubbles((b) => [...b, { role: 'assistant', text: out.reply, steps }])
    } catch (e: any) {
      setBubbles((b) => [...b, { role: 'error', text: ctrl.current?.signal.aborted ? 'Stopped.' : (e?.message ?? 'Something went wrong.'), steps }])
    } finally {
      setBusy(false); setLive([])
      useStore.setState({ agentBusy: false })
    }
  }
  const stepRow = (st: Step, i: number) => (
    <div key={i} className={`ai-step ${st.ok ? '' : 'bad'}`} title={JSON.stringify(st.args)}>
      <Icon name={st.ok ? 'check' : 'warn'} size={12} /> {TOOL_LABEL[st.name] ?? st.name}{st.summary ? `: ${st.summary}` : st.args?.analysis ? `: ${st.args.analysis}` : st.args?.graph_type ? `: ${st.args.graph_type}` : ''}
    </div>
  )
  return (
    <aside className="assistant">
      <div className="assistant-head">
        <Icon name="sparkle" size={16} /><b>Assistant</b>
        <span style={{ flex: 1 }} />
        {bubbles.length > 0 && <button className="icon-btn small" title="New conversation" onClick={() => { history.current = []; setBubbles([]) }}><Icon name="refresh" size={13} /></button>}
        <button className="icon-btn small" title="Connect to Claude (use your Claude account)" onClick={() => setUi({ claudeConnect: true })}><Icon name="link" size={13} /></button>
        <button className="icon-btn small" title="AI settings" onClick={() => setUi({ aiSettings: true })}><Icon name="sliders" size={13} /></button>
        <button className="icon-btn small" title="Close" onClick={() => setUi({ assistant: false })}><Icon name="x" size={13} /></button>
      </div>
      <div className="assistant-body" ref={scroller}>
        {!ready && (
          <div className="ai-empty">
            <Icon name="sparkle" size={26} />
            <h3>Connect an AI model</h3>
            <p>Add an API key for any OpenAI-compatible server (OpenAI, OpenRouter, Groq, a local Ollama …). The assistant can then tidy data, run analyses, and build and restyle graphs for you — and everything it makes stays editable.</p>
            <button className="btn primary" onClick={() => setUi({ aiSettings: true })}>Set up AI</button>
            <p className="small">Have a Claude account and no API key? <button className="link" onClick={() => setUi({ claudeConnect: true })}>Connect Claude Desktop</button> and chat there instead.</p>
          </div>
        )}
        {ready && !bubbles.length && (
          <div className="ai-empty">
            <Icon name="sparkle" size={26} />
            <h3>What would you like to do?</h3>
            <div className="ai-suggestions">{SUGGESTIONS.map((t) => <button key={t} onClick={() => send(t)}>{t}</button>)}</div>
            <p className="small">Rather use your Claude account? <button className="link" onClick={() => setUi({ claudeConnect: true })}>Connect Claude Desktop</button></p>
          </div>
        )}
        {bubbles.map((b, i) => (
          <div key={i} className={`ai-bubble ${b.role}`}>
            {b.steps && b.steps.length > 0 && <div className="ai-steps">{b.steps.map(stepRow)}</div>}
            {b.text.split('\n').map((l, j) => <p key={j}>{l}</p>)}
          </div>
        ))}
        {busy && <div className="ai-bubble assistant"><div className="ai-steps">{live.map(stepRow)}</div><p className="muted"><Spinner size={11} /> Working…</p></div>}
      </div>
      <form className="assistant-input" onSubmit={(e) => { e.preventDefault(); send(input) }}>
        <textarea rows={2} value={input} disabled={!ready} placeholder={ready ? 'Ask for an analysis, a graph, a change…' : 'Set up AI to start'} onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(input) } }} />
        {busy ? <button type="button" className="btn" onClick={() => ctrl.current?.abort()}>Stop</button>
          : <button className="btn primary" disabled={!ready || !input.trim()}><Icon name="sparkle" size={14} /> Send</button>}
      </form>
    </aside>
  )
}

/** Import a file or pasted text by letting the model decide how the cells form tables. */
export function AiImport() {
  const job = useStore((s) => s.ui.aiImport)
  const setUi = useStore((s) => s.setUi)
  const catalog = useStore((s) => s.catalog)
  const { addWireSheets, addAnalysis, addGraph, toast } = useStore.getState()
  const [index, setIndex] = useState(0)
  const [hint, setHint] = useState('')
  const [state, setState] = useState<{ kind: 'busy' } | { kind: 'error'; text: string } | { kind: 'ready'; sheets: any[]; summary: string }>({ kind: 'busy' })
  const [extras, setExtras] = useState(true)
  const file = job?.files?.[index]
  const label = file ? file.name : 'pasted data'

  const plan = async (h = hint) => {
    if (!job) return
    setState({ kind: 'busy' })
    try {
      const res = file ? await api.aiImportFile(file, requestConfig(), h) : await api.aiImportText(job.text ?? '', requestConfig(), h)
      setState(res.status === 'ok' ? { kind: 'ready', sheets: res.sheets, summary: res.summary } : { kind: 'error', text: res.message })
    } catch (e: any) { setState({ kind: 'error', text: e?.message ?? 'The request failed.' }) }
  }
  useEffect(() => { if (job) plan('') }, [job, index])   // eslint-disable-line react-hooks/exhaustive-deps
  if (!job) return null

  const next = () => { if (job.files && index + 1 < job.files.length) { setIndex(index + 1); setHint('') } else { setIndex(0); setHint(''); setUi({ aiImport: null }) } }
  const plain = async () => {
    try {
      const res = file ? await api.importFile(file) : await api.importText(job.text ?? '')
      if (res.status === 'ok') { addWireSheets(res.sheets); toast(`Imported ${label}.`) } else toast(res.message, 'error')
    } catch { toast(`Could not import ${label}.`, 'error') }
    next()
  }
  const create = () => {
    if (state.kind !== 'ready') return
    const before = useStore.getState().sheets.length
    addWireSheets(state.sheets.map((s) => ({ name: s.name, columns: s.columns })))
    const made = useStore.getState().sheets.slice(before)
    if (extras) {
      made.forEach((sh, i) => {
        const t = state.sheets[i]
        if (t?.suggest_analysis && catalog?.analyses.some((a) => a.id === t.suggest_analysis && a.available)) addAnalysis(sh.id, t.suggest_analysis)
        if (t?.suggest_graph && catalog?.graphs.some((g) => g.id === t.suggest_graph)) addGraph(sh.id, t.suggest_graph)
      })
    }
    if (made[0]) useStore.getState().select({ kind: 'sheet', id: made[0].id })
    toast(`${made.length} table${made.length === 1 ? '' : 's'} created from ${label}.`)
    next()
  }
  const suggested = state.kind === 'ready' && state.sheets.some((s) => s.suggest_analysis || s.suggest_graph)
  return (
    <Modal title={<>Import with AI <span className="muted">— {label}</span></>} onClose={() => { setIndex(0); setUi({ aiImport: null }) }} width={860}
      footer={<>
        <button className="btn" onClick={plain}>Import as is instead</button>
        <span style={{ flex: 1 }} />
        {suggested && <label className="field check"><input type="checkbox" checked={extras} onChange={(e) => setExtras(e.target.checked)} /><span>Also create the suggested analysis and graph</span></label>}
        <button className="btn primary" disabled={state.kind !== 'ready'} onClick={create}><Icon name="check" /> Create {state.kind === 'ready' ? `${state.sheets.length} table${state.sheets.length === 1 ? '' : 's'}` : 'tables'}</button>
      </>}>
      {state.kind === 'busy' && <div className="empty-state" style={{ margin: '40px auto' }}><Spinner size={24} /><p>Reading the file and working out where the data tables are…</p></div>}
      {state.kind === 'error' && <div className="error-box" style={{ margin: '10px 0 16px' }}><Icon name="warn" size={18} /><div><div className="error-title">AI import did not work</div><p>{state.text}</p></div></div>}
      {state.kind === 'ready' && (
        <>
          {state.summary && <div className="res-text summary"><Icon name="sparkle" size={15} /><div><p>{state.summary}</p></div></div>}
          {state.sheets.map((t, i) => {
            const n = Math.max(0, ...t.columns.map((c: any) => c.values.length))
            return (
              <div key={i} className="ai-table">
                <div className="ai-table-head"><b>{t.name}</b><span className="muted small">{n} rows × {t.columns.length} columns</span>
                  {t.suggest_analysis && <span className="tag">analysis: {catalog?.analyses.find((a) => a.id === t.suggest_analysis)?.name ?? t.suggest_analysis}</span>}
                  {t.suggest_graph && <span className="tag">graph: {catalog?.graphs.find((g) => g.id === t.suggest_graph)?.name ?? t.suggest_graph}</span>}</div>
                {t.note && <div className="muted small">{t.note}</div>}
                <div className="res-table-scroll">
                  <table className="res-table preview">
                    <thead><tr>{t.columns.map((c: any) => <th key={c.name}>{c.name}<span className={`type-glyph ${c.type}`}>{c.type === 'continuous' ? '123' : c.type === 'ordinal' ? '1‹2' : 'abc'}</span></th>)}</tr></thead>
                    <tbody>{Array.from({ length: Math.min(n, 6) }, (_, r) => <tr key={r}>{t.columns.map((c: any) => <td key={c.name} className={typeof c.values[r] === 'number' ? 'num' : ''}>{c.values[r] ?? ''}</td>)}</tr>)}
                      {n > 6 && <tr><td colSpan={t.columns.length} className="muted">… {n - 6} more rows</td></tr>}</tbody>
                  </table>
                </div>
              </div>
            )
          })}
        </>
      )}
      {state.kind !== 'busy' && (
        <form className="ai-hint" onSubmit={(e) => { e.preventDefault(); plan() }}>
          <input value={hint} onChange={(e) => setHint(e.target.value)} placeholder="Not right? Tell the AI what to change, e.g. “rows are time points, each column is an animal”" />
          <button className="btn" disabled={!hint.trim()}>Try again</button>
        </form>
      )}
    </Modal>
  )
}
