/**
 * "New data table" (the kinds of table, and a few questions that lead to one)
 * and "Table type" (what a table is, and what it can be turned into).
 */
import { useMemo, useState } from 'react'
import { api } from '../api'
import { conversionsFor, type Conversion } from '../convert'
import { useStore } from '../store'
import { allowsSummary, DEFAULT_REPLICATES, ENTRY_LABEL, isSummary, KIND_ORDER, kindLabel, TABLE_KINDS } from '../tables'
import type { EntryFormat, Sheet, TableKind } from '../types'
import { Icon, Modal, Spinner } from './ui'

// ---------------------------------------------------------------- small pictures of each layout
interface Mini { head: { text: string; span?: number }[]; sub?: string[]; rows: (string | number)[][]; titles?: number }
const MINI: Record<TableKind, Mini> = {
  column: { head: [{ text: 'Control' }, { text: 'Drug A' }, { text: 'Drug B' }], rows: [[98, 84, 70], [102, 91, 69], [95, 88, 74]] },
  grouped: { head: [{ text: '' }, { text: 'Control', span: 2 }, { text: 'Drug', span: 2 }], rows: [['Week 0', 21, 22, 21, 23], ['Week 4', 25, 26, 22, 23], ['Week 8', 29, 31, 23, 24]], titles: 1 },
  xy: { head: [{ text: 'Dose' }, { text: 'Response', span: 3 }], rows: [[0.1, 4, 5, 4], [1, 31, 33, 29], [10, 82, 80, 85]], titles: 1 },
  contingency: { head: [{ text: '' }, { text: 'Responder' }, { text: 'No response' }], rows: [['Placebo', 8, 22], ['Drug', 19, 11]], titles: 1 },
  survival: { head: [{ text: 'Days' }, { text: 'Control' }, { text: 'Drug' }], rows: [[5, 1, ''], [21, '', 1], [30, 0, ''], [44, '', 0]], titles: 1 },
  parts: { head: [{ text: 'Phase' }, { text: 'Cells' }], rows: [['G1', 520], ['S', 210], ['G2/M', 170]], titles: 1 },
  variables: { head: [{ text: 'Age' }, { text: 'Sex' }, { text: 'BMI' }, { text: 'BP' }], rows: [[44, 'F', 24.5, 128], [32, 'M', 29.6, 119], [57, 'F', 23.4, 141]] },
  nested: { head: [{ text: 'Control', span: 2 }, { text: 'Drug', span: 2 }], sub: ['M1', 'M2', 'M3', 'M4'], rows: [[12, 15, 21, 24], [13, 14, 22, 26], [11, 16, 20, 25]] },
}

const PAIRED_MINI: Mini = { head: [{ text: 'Patient' }, { text: 'Before' }, { text: 'After' }], rows: [['P1', 140, 131], ['P2', 152, 139], ['P3', 138, 135]], titles: 1 }

/** The picture for a recommendation: matched rows and tables of means look different from the plain layout. */
function miniFor(p: { kind: TableKind; entry?: EntryFormat; paired?: boolean }): Mini {
  if (p.paired) return PAIRED_MINI
  if (!p.entry || p.entry === 'replicates') return MINI[p.kind]
  const err = p.entry === 'mean_sem_n' ? 'SEM' : 'SD'
  const sets = p.kind === 'xy' ? ['Response'] : ['Control', 'Drug']
  const first = p.kind === 'column' ? [] : [{ text: p.kind === 'xy' ? 'Dose' : '' }]
  const labels = p.kind === 'xy' ? [0.1, 1, 10] : p.kind === 'grouped' ? ['Week 0', 'Week 4'] : ['']
  const sub = ['Mean', err, 'N']
  return {
    head: [...first, ...sets.map((text) => ({ text, span: 3 }))],
    sub: [...first.map(() => ''), ...sets.flatMap(() => sub)],
    rows: labels.map((l, i) => [...first.map(() => l), ...sets.flatMap((_, j) => [21 + 9 * i + 4 * j, 2 + i, 6])]),
    titles: first.length,
  }
}

function MiniTable({ data }: { data: Mini }) {
  return (
    <table className="mini-table" aria-hidden>
      <thead>
        <tr>{data.head.map((h, i) => <th key={i} colSpan={h.span}>{h.text}</th>)}</tr>
        {data.sub && <tr>{data.sub.map((h, i) => <th key={i}>{h}</th>)}</tr>}
      </thead>
      <tbody>{data.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className={j < (data.titles ?? 0) ? 'title' : ''}>{v}</td>)}</tr>)}</tbody>
    </table>
  )
}

async function openSample(id: string) {
  const { addWireSheets, toast } = useStore.getState()
  try {
    const res = await api.sample(id)
    if (res.status === 'ok') { addWireSheets(res.sheets); return true }
    toast(res.message, 'error')
  } catch { toast('Could not load the example.', 'error') }
  return false
}

// ---------------------------------------------------------------- "Which table do I need?"
interface Pick { kind: TableKind; entry?: EntryFormat; paired?: boolean; why: string; example: string }
interface Option { label: string; hint?: string; next?: string; pick?: Pick }
interface Question { question: string; options: Option[] }

/** The last question for the layouts that also take means. */
function entryQuestion(base: Pick): Question {
  return {
    question: 'Do you have the individual values, or only the mean and error?',
    options: [
      { label: 'The individual values', hint: 'Best: every analysis and graph works, and the points can be shown', pick: { ...base, entry: 'replicates' } },
      { label: 'Only mean, SD and N', hint: 'e.g. copied from a report or another lab', pick: { ...base, entry: 'mean_sd_n', why: `${base.why} Enter the mean, SD and N; tests and bar or XY graphs are computed from them. Rank tests and graphs of single points need the individual values.` } },
      { label: 'Only mean, SEM and N', pick: { ...base, entry: 'mean_sem_n', why: `${base.why} Enter the mean, SEM and N; tests and bar or XY graphs are computed from them. Rank tests and graphs of single points need the individual values.` } },
    ],
  }
}

const COLUMN: Pick = { kind: 'column', why: 'One thing defines your groups and each subject gives one value, so each group gets its own column.', example: 'Body weight of mice given vehicle, drug A or drug B: three columns, one weight per cell. Next: one-way ANOVA.' }
const GROUPED: Pick = { kind: 'grouped', why: 'Two things define your groups: one goes in the rows, the other in the column headers, with replicates side by side.', example: 'Tumour size at weeks 0, 4 and 8 (rows) in control and drug groups (columns), three mice each (subcolumns). Next: two-way ANOVA.' }
const XY: Pick = { kind: 'xy', why: 'The thing that varies is itself a number, so it goes in an X column and the measurements beside it.', example: 'Cell viability at ten drug concentrations, in triplicate. Next: a dose–response curve and EC50.' }

export const QUESTIONS: Record<string, Question> = {
  measured: {
    question: 'What did you measure or record?',
    options: [
      { label: 'A number for each sample', hint: 'Weight, expression level, response, time taken to finish a task …', next: 'define' },
      { label: 'How many fell into each category', hint: 'Responders and non-responders, genotypes, cell-cycle phases …', next: 'counts' },
      { label: 'The time until something happened', hint: 'Death, relapse, tumour onset; some had not had it when you stopped', pick: { kind: 'survival', why: 'Time-to-event data need both the time and whether the event happened, so that subjects still event-free are used correctly (censoring).', example: 'Days to relapse in two treatment arms: time in the first column, 1 (relapsed) or 0 (still well) in the arm’s column. Next: Kaplan–Meier curves and the log-rank test.' } },
      { label: 'Several different things on each subject', hint: 'Age, sex, BMI and blood pressure of every patient …', pick: { kind: 'variables', why: 'One row per subject and one column per variable keeps everything that belongs together on one line.', example: 'Columns Age, Sex, BMI, Blood pressure for 200 patients. Next: correlation or multiple regression.' } },
    ],
  },
  define: {
    question: 'How many things define your groups?',
    options: [
      { label: 'One', hint: 'Treatment, or genotype, or time point', next: 'repeated' },
      { label: 'Two', hint: 'Treatment and time; genotype and sex', next: 'entry-grouped' },
      { label: 'The thing that varies is a number', hint: 'Dose, concentration or time, and you want a curve or a trend', next: 'entry-xy' },
    ],
  },
  repeated: {
    question: 'Were the same subjects measured more than once?',
    options: [
      { label: 'No — different subjects in each group', hint: 'One value per animal, patient or culture', next: 'entry-column' },
      { label: 'Yes — each subject appears in every group', hint: 'Before and after; every donor’s cells given every treatment', pick: { kind: 'column', entry: 'replicates', paired: true, why: 'The values of one subject belong together: keep them on the same row so that paired and repeated-measures tests can use the pairing.', example: 'Blood pressure of 15 patients before and after treatment: two columns, one row per patient. Next: paired t test.' } },
      { label: 'Several values from each animal or dish', hint: 'Many cells per mouse, several wells per culture', pick: { kind: 'nested', why: 'Measurements from the same animal are not independent. A nested table keeps them together, so the animals (not the cells) are counted as the replicates.', example: 'Size of 20 cells from each of 3 control and 3 treated mice: two groups, three subcolumns each. Next: nested t test.' } },
    ],
  },
  counts: {
    question: 'What is your question about the counts?',
    options: [
      { label: 'Does the outcome differ between groups?', hint: 'Treatment × responded or not', pick: { kind: 'contingency', why: 'Subjects are counted by group and by outcome, one cell for each combination.', example: '8 of 30 responded on placebo and 19 of 30 on drug: rows Placebo and Drug, columns Responder and No response. Next: Fisher’s exact test.' } },
      { label: 'What share of one total is each category?', hint: 'Cell-cycle phases; offspring of a genetic cross', pick: { kind: 'parts', why: 'One set of counts that add up to the total needs only a name and a number per category.', example: 'Cells in G1, S and G2/M. Next: a donut chart, or a test against expected proportions.' } },
    ],
  },
  'entry-column': entryQuestion(COLUMN),
  'entry-grouped': entryQuestion(GROUPED),
  'entry-xy': entryQuestion(XY),
}

export function TableGuide({ onCreate, onSample }: { onCreate: (p: Pick) => void; onSample: (kind: TableKind) => void }) {
  const [path, setPath] = useState<{ node: string; pick: number }[]>([])
  let node = 'measured'
  let result: Pick | undefined
  const crumbs: string[] = []
  for (const step of path) {
    const o = QUESTIONS[step.node].options[step.pick]
    crumbs.push(o.label)
    if (o.pick) result = o.pick
    else node = o.next!
  }
  const q = QUESTIONS[node]
  const info = result && TABLE_KINDS[result.kind]
  return (
    <div className="chooser table-guide">
      {crumbs.length > 0 && (
        <div className="chooser-crumbs">
          {crumbs.map((c, i) => <button key={i} onClick={() => setPath(path.slice(0, i))}>{c}</button>)}
          <button className="link" onClick={() => setPath([])}>Start over</button>
        </div>
      )}
      {!result && (
        <>
          <h2>{q.question}</h2>
          <div className="chooser-options">
            {q.options.map((o, i) => (
              <button key={i} onClick={() => setPath([...path, { node, pick: i }])}>
                <b>{o.label}</b>{o.hint && <span>{o.hint}</span>}<Icon name="chevron" size={14} />
              </button>
            ))}
          </div>
        </>
      )}
      {result && info && (
        <div className="table-recommendation">
          <h2>Use a {info.label.toLowerCase()} table</h2>
          {result.entry && result.entry !== 'replicates' && <p><span className="tag">{ENTRY_LABEL[result.entry]}</span></p>}
          {result.paired && <p><span className="tag">Rows are matched (same subject)</span></p>}
          <p>{result.why}</p>
          <div className="table-worked">
            <MiniTable data={miniFor(result)} />
            <div><b>Worked example</b><p>{result.example}</p><p className="muted small">Analyses: {info.analyses}. Graphs: {info.graphs}.</p></div>
          </div>
          <div className="guide-actions">
            <button className="btn primary" onClick={() => onCreate(result!)}><Icon name="table" /> Create this table</button>
            <button className="btn" onClick={() => onSample(result!.kind)}><Icon name="sparkle" /> Show me with example data</button>
          </div>
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------- new data table
export function NewTableDialog() {
  const open = useStore((s) => s.ui.newTable)
  const setUi = useStore((s) => s.setUi)
  if (!open) return null
  return <NewTable start={open} onClose={() => setUi({ newTable: null })} />
}

function NewTable({ start, onClose }: { start: { tab?: 'types' | 'guide'; kind?: TableKind }; onClose: () => void }) {
  const { addTable, addBlankSheet } = useStore.getState()
  const [tab, setTab] = useState(start.tab ?? 'types')
  const [kind, setKind] = useState<TableKind>(start.kind ?? 'column')
  const [entry, setEntry] = useState<EntryFormat>('replicates')
  const [paired, setPaired] = useState(false)
  const [reps, setReps] = useState<Partial<Record<TableKind, number>>>({ ...DEFAULT_REPLICATES })
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const info = TABLE_KINDS[kind]
  const summary = allowsSummary(kind) && entry !== 'replicates'
  const stepper = !summary && (kind === 'xy' || kind === 'grouped' || kind === 'nested')
  const create = () => { addTable({ kind, entry, paired, replicates: reps[kind], name }); onClose() }
  const sample = async (k: TableKind) => {
    setBusy(true)
    if (await openSample(TABLE_KINDS[k].sample)) onClose()
    setBusy(false)
  }
  return (
    <Modal title="New data table" onClose={onClose} width={1060}>
      <div className="tabs">
        <button className={tab === 'types' ? 'on' : ''} onClick={() => setTab('types')}>Choose a table type</button>
        <button className={tab === 'guide' ? 'on' : ''} onClick={() => setTab('guide')}>Which table do I need?</button>
      </div>
      {tab === 'guide' && <TableGuide onSample={sample} onCreate={(p) => { addTable({ kind: p.kind, entry: p.entry, paired: p.paired }); onClose() }} />}
      {tab === 'types' && (
        <div className="new-table">
          <div className="kind-cards">
            {KIND_ORDER.map((k) => (
              <button key={k} className={`kind-card ${k === kind ? 'on' : ''}`} aria-pressed={k === kind} data-kind={k} onClick={() => { setKind(k); setEntry('replicates') }}>
                <b>{TABLE_KINDS[k].label}</b>
                <MiniTable data={MINI[k]} />
                <span>{TABLE_KINDS[k].short}</span>
              </button>
            ))}
          </div>
          <aside className="kind-detail">
            <h3>{info.label} table</h3>
            <p>{info.holds}</p>
            <dl>
              <dt>Analyses</dt><dd>{info.analyses}</dd>
              <dt>Graphs</dt><dd>{info.graphs}</dd>
            </dl>
            {allowsSummary(kind) && (
              <fieldset>
                <legend>What will you type in?</legend>
                {(['replicates', 'mean_sd_n', 'mean_sem_n'] as EntryFormat[]).map((e) => (
                  <label key={e} className="field check"><input type="radio" name="entry" checked={entry === e} onChange={() => setEntry(e)} /><span>{ENTRY_LABEL[e]}</span></label>
                ))}
              </fieldset>
            )}
            {kind === 'column' && !summary && (
              <label className="field check"><input type="checkbox" checked={paired} onChange={(e) => setPaired(e.target.checked)} /><span>Rows are matched (same subject)</span></label>
            )}
            {stepper && (
              <label className="table-field">
                <span>{kind === 'nested' ? 'Subgroups per group' : 'Replicates'}</span>
                <input type="number" min={1} max={50} value={reps[kind] ?? 1} style={{ width: 70 }} onChange={(e) => setReps({ ...reps, [kind]: Math.max(1, Math.min(50, Math.round(Number(e.target.value)) || 1)) })} />
              </label>
            )}
            <label className="table-field"><span>Name</span><input value={name} placeholder={info.newName} onChange={(e) => setName(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') create() }} /></label>
            <div className="kind-actions">
              <button className="btn primary" onClick={create}><Icon name="table" /> Create table</button>
              <button className="btn" disabled={busy} onClick={() => sample(kind)}>{busy ? <Spinner /> : <Icon name="sparkle" />} Example dataset</button>
            </div>
            <p className="muted small">Not sure? <button className="link" onClick={() => setTab('guide')}>Answer a few questions</button>. You can change the type later, or start with
              {' '}<button className="link" onClick={() => { addBlankSheet(); onClose() }}>an empty grid</button> without one.</p>
          </aside>
        </div>
      )}
    </Modal>
  )
}

// ---------------------------------------------------------------- table type: what is this / change
export function TableTypeDialog() {
  const id = useStore((s) => s.ui.tableType)
  const sheet = useStore((s) => s.sheets.find((x) => x.id === id))
  const setUi = useStore((s) => s.setUi)
  if (!sheet) return null
  return <TableType sheet={sheet} onClose={() => setUi({ tableType: null })} />
}

function ConversionCard({ sheet, c, open, onToggle, onDone, users }: { sheet: Sheet; c: Conversion; open: boolean; onToggle: () => void; onDone: () => void; users: number }) {
  const [values, setValues] = useState<Record<string, string>>(() => Object.fromEntries((c.fields ?? []).map((f) => [f.name, f.value])))
  const lost = c.loses(values)
  const apply = (copy: boolean) => {
    const st = useStore.getState()
    try {
      const out = c.run(values)
      if (copy) { st.addSheet({ ...out, name: `${sheet.name} (${TABLE_KINDS[c.to].label.toLowerCase()}${c.entry ? `, ${c.entry === 'mean_sem_n' ? 'mean and SEM' : 'mean and SD'}` : ''})` }); st.toast('A converted copy was created; the original is unchanged.') }
      else { st.updateSheet(sheet.id, () => out); st.toast('Table type changed. Ctrl+Z undoes it.') }
      onDone()
    } catch (e: any) { st.toast(e?.message ?? 'This table cannot be converted that way.', 'error') }
  }
  return (
    <div className={`conversion ${open ? 'open' : ''}`} data-conversion={c.id}>
      <button className="conversion-head" onClick={onToggle} aria-expanded={open}>
        <Icon name="chevron" size={13} className={open ? 'rot90' : ''} />
        <b>{c.title}</b>
        <span className={`tag ${lost ? 'copy' : ''}`}>{lost ? 'as a copy' : 'keeps everything'}</span>
      </button>
      {open && (
        <div className="conversion-body">
          <p>{c.does}</p>
          {c.fields && (
            <div className="form-grid">
              {c.fields.map((f) => (
                <label key={f.name} style={{ display: 'contents' }}>
                  <span>{f.label}</span>
                  <select value={values[f.name] ?? ''} onChange={(e) => setValues({ ...values, [f.name]: e.target.value })}>
                    {f.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                  </select>
                </label>
              ))}
            </div>
          )}
          {lost
            ? <p className="conversion-warn"><Icon name="warn" size={14} /> Something would be lost — {lost}. So a converted <b>copy</b> is made and “{sheet.name}” stays as it is, with its analyses and graphs.</p>
            : <p className="muted small">{users ? `The ${users} analys${users === 1 ? 'is or graph' : 'es and graphs'} of this table will use the new layout; their data columns are chosen again.` : 'No value is lost.'}</p>}
          <div className="guide-actions">
            {!lost && <button className="btn primary" onClick={() => apply(false)}>Change this table</button>}
            <button className={`btn ${lost ? 'primary' : ''}`} onClick={() => apply(true)}>Make a converted copy</button>
          </div>
        </div>
      )}
    </div>
  )
}

function TableType({ sheet, onClose }: { sheet: Sheet; onClose: () => void }) {
  const users = useStore((s) => s.items.filter((i) => i.sheetId === sheet.id).length)
  const setUi = useStore((s) => s.setUi)
  const list = useMemo(() => conversionsFor(sheet), [sheet])
  const [open, setOpen] = useState<string | null>(null)
  const info = sheet.kind ? TABLE_KINDS[sheet.kind] : null
  return (
    <Modal title={<>Table type <span className="muted">— “{sheet.name}”</span></>} onClose={onClose} width={720}>
      <div className="table-type">
        <h3>This is a {kindLabel(sheet).toLowerCase()} table</h3>
        {info ? (
          <div className="table-worked">
            <MiniTable data={miniFor({ kind: sheet.kind!, entry: sheet.entry, paired: sheet.paired })} />
            <div>
              <p>{info.holds}</p>
              <p className="small muted">Suits: {info.analyses}. Graphs: {info.graphs}.</p>
              {isSummary(sheet) && <p className="small muted">This table holds means and errors calculated elsewhere, so only analyses and graphs that work from summaries are offered.</p>}
              {sheet.paired && <p className="small muted">Rows are matched: paired and repeated-measures tests are offered first.</p>}
            </div>
          </div>
        ) : (
          <p>A general table: its columns are used exactly as they are, and you choose for each analysis which columns play which role. Imported files and projects made before table types start like this.
            Giving it a type adds a layout, guidance and the right defaults.</p>
        )}
        <h3>Change the type</h3>
        {!list.length && <p className="muted">{sheet.columns.some((c) => c.values.some((v) => v !== null && v !== '')) ? 'This table cannot be converted without typing it in again.' : 'The table is empty — create a new table of the type you need instead.'}</p>}
        {list.map((c) => <ConversionCard key={c.id} sheet={sheet} c={c} users={users} open={open === c.id} onToggle={() => setOpen(open === c.id ? null : c.id)} onDone={onClose} />)}
        <p className="muted small">
          <button className="link" onClick={() => { onClose(); setUi({ newTable: { tab: 'guide' } }) }}>Which table do I need?</button>
          {' · '}<button className="link" onClick={() => { onClose(); setUi({ newTable: {} }) }}>All table types</button>
        </p>
      </div>
    </Modal>
  )
}
