/**
 * Undo / redo for changes to a graph's settings. Each graph has its own history (like the free elements of
 * a figure), so that Ctrl+Z on a graph never touches the data and Ctrl+Z on a table never touches a graph.
 * A step stores only the options that changed: what follows the data on its own (renamed columns, for
 * instance) is left alone when a step is undone. The history lives as long as the page.
 */
import type { GraphItem } from '../types'

interface Step {
  keys: string[]
  before: Record<string, any>
  after: Record<string, any>
  type?: { before: string; after: string; names: [string, string] }
  tag: string
  at: number
}

const MAX = 60
/** edits of the same setting in quick succession (a colour being dragged, typing) are one step */
const MERGE_MS = 900

const histories = new Map<string, { past: Step[]; future: Step[] }>()
const historyOf = (id: string) => { let h = histories.get(id); if (!h) { h = { past: [], future: [] }; histories.set(id, h) } return h }

const same = (a: unknown, b: unknown) => a === b || JSON.stringify(a) === JSON.stringify(b)
const isMap = (v: unknown): v is Record<string, any> => !!v && typeof v === 'object' && !Array.isArray(v)

/** Which settings changed, down to the single property of one data set: edits with the same tag merge. */
function tagOf(a: any, b: any, path: string, out: string[]) {
  if (same(a, b)) return
  if (isMap(a ?? {}) && isMap(b ?? {}) && (isMap(a) || isMap(b))) {
    for (const k of new Set([...Object.keys(a ?? {}), ...Object.keys(b ?? {})])) tagOf(a?.[k], b?.[k], `${path}.${k}`, out)
  } else out.push(path)
}

export function recordGraphEdit(before: GraphItem, after: GraphItem) {
  const keys = [...new Set([...Object.keys(before.options), ...Object.keys(after.options)])].filter((k) => !same(before.options[k], after.options[k]))
  const typed = before.graphType !== after.graphType
  if (!keys.length && !typed) return
  const paths: string[] = []
  for (const k of keys) tagOf(before.options[k], after.options[k], k, paths)
  const tag = typed ? `type:${after.graphType}` : paths.sort().join('|')
  const h = historyOf(before.id)
  const now = Date.now()
  const pick = (o: Record<string, any>) => Object.fromEntries(keys.map((k) => [k, o[k]]))
  const last = h.past[h.past.length - 1]
  if (!typed && !h.future.length && last && !last.type && last.tag === tag && now - last.at < MERGE_MS) {
    last.after = pick(after.options); last.at = now
    return
  }
  h.past = [...h.past.slice(-(MAX - 1)), {
    keys, before: pick(before.options), after: pick(after.options), tag, at: now,
    type: typed ? { before: before.graphType, after: after.graphType, names: [before.name, after.name] } : undefined,
  }]
  h.future = []
}

function apply(item: GraphItem, step: Step, side: 'before' | 'after'): GraphItem {
  const options = { ...item.options }
  for (const k of step.keys) {
    const v = step[side][k]
    if (v === undefined) delete options[k]
    else options[k] = v
  }
  if (!step.type) return { ...item, options }
  return { ...item, options, graphType: step.type[side], name: step.type.names[side === 'before' ? 0 : 1] }
}

/** The graph one step back (or forward), or null when there is nothing to undo (redo). */
export function stepGraph(item: GraphItem, direction: 'undo' | 'redo'): GraphItem | null {
  const h = historyOf(item.id)
  const from = direction === 'undo' ? h.past : h.future
  const step = direction === 'undo' ? from.pop() : from.shift()
  if (!step) return null
  step.at = 0                                        // a later edit must not merge into a replayed step
  if (direction === 'undo') h.future.unshift(step)
  else h.past.push(step)
  return apply(item, step, direction === 'undo' ? 'before' : 'after')
}

export const canUndoGraph = (id: string) => historyOf(id).past.length > 0
export const canRedoGraph = (id: string) => historyOf(id).future.length > 0
