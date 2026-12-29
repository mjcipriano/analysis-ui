/** "Connect to Claude": add this installation to Claude Desktop, so that Claude — signed in with the user's own
 * account, no API key — can work in the app. */
import { useEffect, useState } from 'react'
import { api, ClaudeStatus } from '../api'
import { download } from '../format'
import { useStore } from '../store'
import { Icon, Modal, Spinner } from './ui'

const EXAMPLES = [
  'Open Analysis UI, load the “Treatment groups” example, compare the groups and make a graph of them.',
  'Look at my table in Analysis UI, tell me which test fits these data, and run it.',
  'Give all my graphs the same style, combine them into one figure and show it to me.',
]

const PLACE: Record<string, string> = {
  standard: 'Claude Desktop settings file',
  store: 'Private copy of the Windows app package',
  'claude-data': 'Windows app data folder',
  local: 'Windows app data folder',
}

export function ClaudeConnect() {
  const open = useStore((s) => s.ui.claudeConnect)
  const setUi = useStore((s) => s.setUi)
  const toast = useStore((s) => s.toast)
  const [status, setStatus] = useState<ClaudeStatus | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const run = async (call: () => ReturnType<typeof api.claudeStatus>, done?: (s: ClaudeStatus) => void) => {
    setBusy(true); setError('')
    try {
      const res = await call()
      if (res.status === 'ok') { setStatus(res); done?.(res) } else setError(res.message)
    } catch { setError('The app did not answer. Is it still running?') }
    setBusy(false)
  }
  useEffect(() => { if (open) run(api.claudeStatus) }, [open])   // eslint-disable-line react-hooks/exhaustive-deps
  if (!open) return null

  const copy = (text: string) => navigator.clipboard.writeText(text).then(() => toast('Copied.'), () => toast('Could not copy. Select the text and copy it.', 'error'))
  const add = () => run(api.claudeAdd, (s) => toast(s.written?.length ? 'Added. Now restart Claude Desktop.' : 'It was already set up.'))
  const remove = () => run(api.claudeRemove, () => toast('Removed. Restart Claude Desktop to finish.'))
  const extension = async () => {
    setError('')
    try {
      const res = await fetch('/api/claude/extension')
      if (!res.ok) { setError((await res.json()).message ?? 'The file could not be made.'); return }
      download(await res.blob(), 'analysis-ui.mcpb')
    } catch { setError('The file could not be made.') }
  }

  const s = status
  const mac = s?.platform === 'mac'
  const elsewhere = !!s && s.connected && !s.current
  const broken = s?.targets.filter((t) => t.error) ?? []
  const state = !s ? null
    : s.current ? { kind: 'ok', text: 'Claude Desktop is set up to use this copy of Analysis UI. If you have not restarted it since connecting, do that now.' }
      : elsewhere ? { kind: 'warn', text: 'Claude Desktop is set up, but it would start a different copy of Analysis UI (or only some of its settings files are up to date). Press Reconnect.' }
        : s.claude_found ? { kind: 'info', text: 'Claude Desktop was found. It is not connected yet.' }
          : { kind: 'warn', text: 'Claude Desktop was not found on this computer. Install it from claude.com/download, sign in, open it once, then come back here.' }

  return (
    <Modal title="Connect to Claude" onClose={() => setUi({ claudeConnect: false })} width={640}>
      <div className="claude-connect">
        <p>Let <b>Claude Desktop</b> work in this app with <b>your own Claude account</b> — no API key. You chat in Claude
          Desktop; the tables, analyses and graphs Claude makes appear here, and you can keep editing them.</p>

        {!s && !error && <p className="muted"><Spinner size={12} /> Looking for Claude Desktop…</p>}
        {state && <div className={`cc-state ${state.kind}`} data-testid="claude-state"><Icon name={state.kind === 'ok' ? 'check' : state.kind === 'warn' ? 'warn' : 'info'} size={16} /><span>{state.text}</span></div>}
        {s?.problem && <div className="cc-state warn"><Icon name="warn" size={16} /><span>{s.problem}</span></div>}
        {s?.warning && <div className="cc-state warn"><Icon name="warn" size={16} /><span>{s.warning}</span></div>}
        {broken.map((t) => <div key={t.path} className="cc-state warn"><Icon name="warn" size={16} /><span>{t.error}</span></div>)}
        {error && <div className="cc-state error" role="alert"><Icon name="warn" size={16} /><span>{error}</span></div>}

        <div className="cc-actions">
          <button className="btn primary" disabled={busy || !s || !!s.problem} onClick={add}>
            <Icon name="link" /> {s?.current ? 'Add again' : elsewhere ? 'Reconnect' : 'Add to Claude Desktop'}
          </button>
          {s?.targets.some((t) => t.entry) && <button className="btn" disabled={busy} onClick={remove}><Icon name="trash" /> Remove</button>}
          <button className="btn ghost" disabled={busy} onClick={() => run(api.claudeStatus)}><Icon name="refresh" /> Check again</button>
        </div>

        <h3>Then</h3>
        <ol>
          <li><b>Quit Claude Desktop completely and open it again.</b> {mac ? 'Press ⌘Q.' : s?.platform === 'windows' ? 'Closing its window is not enough: right-click the Claude icon next to the clock and choose Quit.' : 'Closing its window may not be enough.'}</li>
          <li>Ask Claude, for example:
            <ul className="cc-examples">
              {EXAMPLES.map((t) => <li key={t}><span>{t}</span><button className="icon-btn small" title="Copy" onClick={() => copy(t)}><Icon name="copy" size={13} /></button></li>)}
            </ul>
          </li>
          <li>The first time Claude uses one of the app’s tools it asks you to allow it.</li>
        </ol>
        <p className="small muted">What Claude reads from the app — table values, results, pictures of graphs — becomes part of your
          conversation with Claude and is sent to Anthropic. Do not use it with data you may not share that way.
          The <b>Assistant</b> panel inside this app is separate and still uses an API key.</p>

        <details>
          <summary>Other ways to connect</summary>
          <p><b>As a desktop extension</b> (use this <i>or</i> the button above, not both): save the file, then drag it onto the
            Extensions page in Claude Desktop’s settings (or double-click it) and choose Install. The file only works on
            this computer.</p>
          <button className="btn" disabled={!s || !!s.problem} onClick={extension}><Icon name="download" /> Download analysis-ui.mcpb</button>
          <p><b>Claude Code</b>: run this once in a terminal.</p>
          {s && <div className="cc-code"><code data-testid="claude-code-line">{s.claude_code}</code><button className="icon-btn small" title="Copy" onClick={() => copy(s.claude_code)}><Icon name="copy" size={13} /></button></div>}
          {s && s.targets.length > 0 && (
            <>
              <p><b>What “Add” changes</b>: one entry named <code>analysis-ui</code>. Other entries are kept, and the file is
                copied to a backup next to it first.</p>
              <ul className="cc-files">
                {s.targets.map((t) => (
                  <li key={t.path}>
                    <span className="muted">{PLACE[t.kind] ?? t.kind}</span> <code>{t.path}</code>
                    <span className="muted">{t.error ? ' — cannot be read' : t.entry ? (t.current ? ' — connected to this app' : ` — connected to ${t.entry.command}`) : t.exists ? ' — not connected' : ' — will be created'}</span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </details>
      </div>
    </Modal>
  )
}
