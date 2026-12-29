/** The desktop application (analysis_ui.desktop): saving exports through a native "Save as" dialog — downloads
 * do not work in every embedded web view — and opening files handed over by the operating system. */

let desktop: { native: boolean; save_dialog: boolean } | null = null
/** set at load: the launcher opens its own window with ?desktop=1 (pywebview also adds window.pywebview) */
const inOwnWindow = /[?&]desktop=1\b/.test(window.location.search)

export function setDesktop(info: { native: boolean; save_dialog: boolean } | null | undefined) { desktop = info ?? null }
export const isDesktop = () => desktop !== null
const nativeSave = () => !!desktop?.save_dialog && (inOwnWindow || (window as any).pywebview !== undefined)

const notify = (text: string, kind: 'info' | 'error' = 'info') =>
  window.dispatchEvent(new CustomEvent('aui-toast', { detail: { text, kind } }))

/** Save through the native dialog. Resolves to false when an ordinary download must be used instead. */
export async function saveNative(blob: Blob, name: string): Promise<boolean> {
  if (!nativeSave()) return false
  try {
    const res = await fetch(`/api/desktop/save?name=${encodeURIComponent(name)}`, { method: 'POST', body: blob })
    const out = await res.json()
    if (out.status === 'ok') { notify(`Saved ${out.name}.`); return true }
    if (out.status === 'cancelled') return true
    if (out.status === 'error') { notify(out.message, 'error'); return true }
    return false
  } catch { return false }
}

/** The files the application was asked to open (a double-clicked project, `--open`). */
export async function pendingFiles(): Promise<File[]> {
  if (!desktop) return []
  try {
    const out = await (await fetch('/api/desktop/pending', { cache: 'no-store' })).json()
    return (out.files ?? []).map((f: { name: string; data: string }) => {
      const bin = atob(f.data)
      const bytes = new Uint8Array(bin.length)
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i)
      return new File([bytes], f.name)
    })
  } catch { return [] }
}
