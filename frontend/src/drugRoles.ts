/* Which column is which, for the drug-discovery analyses and graphs: their roles (dose of drug A, concentration,
   subject repeated over time, event times …) are recognised by the column names, which the shape of the data alone
   cannot tell. Only what a header clearly says is filled in; everything else keeps the general guess. */
import { isBlank } from './data'
import type { Column, Sheet } from './types'

const IDS = ['drug_synergy', 'synergy_map', 'synergy_surface', 'pk_nca', 'spider', 'swimmer']
const SUBJECT = /^(subject|patient|animal|participant|mouse|rat|id)\b|(subject|patient|animal)\s*id/i

export function drugRoles(id: string, sheet: Sheet, values: Record<string, any>): Record<string, any> {
  if (!IDS.includes(id)) return values
  const cols = sheet.columns.filter((c) => c.values.some((v) => !isBlank(v)))
  const used = new Set<string>()
  const find = (re: RegExp, ok: (c: Column) => boolean = () => true) => {
    const c = cols.find((x) => !used.has(x.name) && ok(x) && re.test(x.name))
    if (c) used.add(c.name)
    return c?.name
  }
  const numeric = (c: Column) => c.type === 'continuous'
  const out = { ...values }
  const put = (name: string, column: string | undefined) => { if (column) out[name] = column }

  if (id === 'drug_synergy' || id === 'synergy_map' || id === 'synergy_surface') {
    const response = find(/inhib|viab|response|effect|signal|%/i, numeric)
    if (!response) return values
    out.layout = 'long'
    put('response', response)
    put('replicate', find(/^rep|replicate/i))
    const doses = cols.filter((c) => numeric(c) && !used.has(c.name))
    put('dose_a', find(/(drug|dose|conc\w*)\s*a\b|^a\b/i, numeric) ?? doses[0]?.name)
    put('dose_b', find(/(drug|dose|conc\w*)\s*b\b|^b\b/i, numeric) ?? doses.find((c) => c.name !== out.dose_a)?.name)
    if (/viab|surviv/i.test(response)) out.response_type = 'viability'
    return out
  }
  if (id === 'pk_nca') {
    const conc = find(/conc|[nµμu]g\/m?l\b|\b[nµμu]M\b/i)
    const time = find(/time|\bhour|\bmin\b/i, numeric)
    if (!conc || !time) return values              // one column per subject: the general guess is right
    out.layout = 'long'
    out.conc = conc
    out.time = time
    out.subject = find(SUBJECT) ?? null
    out.dose_column = find(/^dose/i, numeric) ?? null
    out.group = find(/group|arm|formulation|treatment|cohort|dose level/i) ?? null
    const unit = (name: string | null) => /\(([^)]*)\)\s*$/.exec(name ?? '')?.[1].trim()
    const c = unit(conc), d = unit(out.dose_column), t = unit(time)
    if (c && ['ng/mL', 'µg/mL', 'mg/L', 'µg/L', 'pg/mL', 'nM', 'µM'].includes(c)) out.conc_unit = c
    if (d && ['mg', 'µg', 'ng', 'g', 'mg/kg', 'µg/kg'].includes(d)) out.dose_unit = d
    if (t && ['h', 'min', 'day'].includes(t)) out.time_unit = t
    return out
  }
  if (id === 'spider') {
    const subject = find(SUBJECT)
    if (!subject) return values
    out.layout = 'long'
    out.subject = subject
    put('time', find(/time|week|day|month|cycle|visit/i, numeric))
    put('value', find(/change|%|value|size|diameter|volume|level/i, numeric))
    put('group', find(/group|arm|cohort|treatment|dose/i))
    out.status = find(/status|ongoing/i) ?? null
    return out
  }
  // swimmer
  const subject = find(SUBJECT)
  if (!subject) return values
  out.subject = subject
  out.ongoing = find(/ongoing|continuing/i) ?? null
  out.start = find(/^start\b|^entry\b/i, numeric) ?? null
  put('end', find(/week|month|day|duration|time on|^end\b/i, numeric))
  out.events = cols.filter((c) => numeric(c) && !used.has(c.name)
    && /response|progress|event|death|adverse|toxic|relapse|remission|recurr|dose (change|reduction)|interrupt/i.test(c.name))
    .slice(0, 6).map((c) => c.name)
  out.events.forEach((n: string) => used.add(n))
  put('group', find(/group|arm|cohort|treatment|dose|histology|type/i))
  return out
}
