import type { AnalysisResult, Argument, Fact, ModuleKey, Row, TextItem, ModuleCheck, SourceCard } from './api/types'
import { MODULES, moduleReview } from './modules'
import { findingStatus, legalState } from './labels'

export interface EvidenceView {
  id: string
  table: string
  record: Row
}

export interface FindingView {
  id: string
  title: string
  control: string
  status: string
  legalState: string | null
  observation: string
  statement?: string
  sourceNote?: string
  facts: Fact[]
  evidence: EvidenceView[]
  arguments: Argument[]
  questions: TextItem[]
  counterpoints: TextItem[]
  missing: string[]
  alternatives: string[]
  unmappedReason?: string | null
  section: 'main' | 'tender' | 'contract' | 'budget' | 'payment'
  raw: unknown
}

export interface CheckView {
  id: string
  title: string
  status: string
  detail: string
  date?: string
}

function evidenceMap(r: AnalysisResult, extra?: { id: string; table?: string; record?: Row }[]) {
  const m = new Map<string, EvidenceView>()
  for (const e of r.evidence ?? []) m.set(e.id, { id: e.id, table: e.table, record: e.record })
  for (const e of extra ?? []) m.set(e.id, { id: e.id, table: e.table ?? 'kayıt', record: (e.record ?? (e as unknown as Row)) as Row })
  return m
}

export function findingViews(r: AnalysisResult | null, module: ModuleKey): FindingView[] {
  if (!r) return []
  const cfg = MODULES[module]
  if (module === 'procurement') {
    const facts = new Map((r.facts ?? []).map((f) => [f.id, f]))
    const ev = evidenceMap(r)
    const entries = new Map((r.legal_reasoning?.entries ?? []).map((e) => [e.finding_id, e]))
    const claims = new Map((r.explanation?.claims ?? []).map((c) => [c.finding_id, c]))
    return (r.findings ?? []).map((f) => {
      const e = entries.get(f.id)
      const fs = f.fact_ids.map((id) => facts.get(id)).filter(Boolean) as Fact[]
      const evIds = e?.evidence_ids ?? [...new Set(fs.flatMap((x) => x.evidence_ids))]
      const c = claims.get(f.id)
      return {
        id: f.id,
        title: f.title,
        control: f.control,
        status: f.status,
        legalState: e?.state ?? null,
        observation: f.observation,
        statement: c?.statement,
        sourceNote: c?.source_note,
        facts: fs,
        evidence: evIds.map((id) => ev.get(id)).filter(Boolean) as EvidenceView[],
        arguments: e?.arguments ?? [],
        questions: e?.questions ?? [],
        counterpoints: e?.counterpoints ?? f.alternative_explanations.map((t, i) => ({ id: `${f.id}:alt${i}`, text: t })),
        missing: f.missing_information ?? [],
        alternatives: f.alternative_explanations ?? [],
        unmappedReason: e?.unmapped_reason,
        section: 'main',
        raw: f,
      }
    })
  }
  const rv = moduleReview(r, cfg.reviewKey)
  if (!rv) return []
  const ev = evidenceMap(r, rv.evidence)
  return (rv.entries ?? []).map((e) => ({
    id: e.finding_id,
    title: e.title,
    control: e.control,
    status: e.status,
    legalState: (e.state ?? e.legal_state ?? null) as string | null,
    observation: e.observation,
    facts: e.facts ?? [],
    evidence: (e.evidence_ids ?? []).map((id) => ev.get(id) ?? { id, table: 'kayıt', record: { id } }),
    arguments: e.arguments ?? [],
    questions: e.questions ?? [],
    counterpoints: e.counterpoints ?? [],
    missing: e.missing_information ?? [],
    alternatives: [],
    unmappedReason: (e.unmapped_reason as string | undefined) ?? null,
    section: (cfg.section ?? 'payment') as FindingView['section'],
    raw: e,
  }))
}

export function checkViews(r: AnalysisResult | null, module: ModuleKey): CheckView[] {
  if (!r) return []
  if (module === 'procurement')
    return (r.controls ?? []).map((c) => ({
      id: c.id,
      title: c.title,
      status: c.status,
      detail:
        `${c.evaluated} kayıt değerlendirildi` +
        (c.excluded ? ` · ${c.excluded} kapsam dışı` : '') +
        (c.limitations?.length ? ` · ${c.limitations.join(' ')}` : ''),
    }))
  const rv = moduleReview(r, MODULES[module].reviewKey)
  return (rv?.checks ?? []).map((c: ModuleCheck) => ({
    id: c.id,
    title: c.title,
    status: c.status,
    detail: String(c.reason ?? c.observation ?? (c.missing_information ?? []).join(' ') ?? ''),
    date: c.date,
  }))
}

export function limitationsOf(r: AnalysisResult | null, module: ModuleKey): string[] {
  if (!r || module === 'procurement') return []
  return moduleReview(r, MODULES[module].reviewKey)?.limitations ?? []
}

export function summary(views: FindingView[], checks: CheckView[]) {
  const by = (s: string) => views.filter((v) => v.status === s).length
  const legal = (s: string) => views.filter((v) => v.legalState === s).length
  return {
    total: views.length,
    candidates: by('review_candidate'),
    insufficient: by('insufficient_evidence'),
    conditional: legal('conditional_concern'),
    checks: checks.length,
    quiet: checks.filter((c) => c.status === 'no_signal').length,
  }
}

export type DiffKind = 'new' | 'changed' | 'same'
export function diffFindings(prev: FindingView[], cur: FindingView[]) {
  const before = new Map(prev.map((f) => [f.id, f]))
  const kinds = new Map<string, DiffKind>()
  for (const f of cur) {
    const p = before.get(f.id)
    kinds.set(f.id, !p ? 'new' : p.observation !== f.observation || p.status !== f.status || p.legalState !== f.legalState ? 'changed' : 'same')
  }
  const resolved = prev.filter((p) => !cur.some((c) => c.id === p.id))
  return { kinds, resolved }
}

export function statusLabel(s: string) {
  return findingStatus[s]?.label ?? s
}
export function legalLabel(s: string | null) {
  return s ? (legalState[s]?.label ?? s) : '—'
}

export function sourceById(r: AnalysisResult | null, id: string): SourceCard | undefined {
  return r?.sources?.find((s) => s.id === id)
}

export function latestModelRationale(r: AnalysisResult | null, section: string, findingId: string, argumentId: string) {
  const list = r?.model_rationales?.attempts ?? []
  let latest: Record<string, any> | null = null
  for (let i = list.length - 1; i >= 0; i--) {
    const a = list[i]
    if (a.section === section && a.finding_id === findingId && a.argument_id === argumentId) {
      latest ??= a
      if (a.mode === 'llm_draft') return a
    }
  }
  return latest
}

export function latestRag(r: AnalysisResult | null, findingId: string, process = false) {
  const list = (process ? r?.process_rag_rationales : r?.rag_rationales)?.attempts ?? []
  let latest: Record<string, any> | null = null
  for (let i = list.length - 1; i >= 0; i--) if (list[i].finding_id === findingId) {
    latest ??= list[i]
    if (list[i].status === 'llm_draft') return list[i]
  }
  return latest
}

export function rationaleText(a: Record<string, any> | null, argument?: { law: string; article: string }): string | null {
  if (!a) return null
  if ((a.mode && a.mode !== 'llm_draft') || (a.status && a.status !== 'llm_draft')) return null
  const o = a.output ?? a.body
  if (typeof o === 'string') return o
  if (o && typeof o === 'object') {
    const parts: string[] = []
    for (const k of ['case_summary', 'rule_application', 'uncertainty', 'summary', 'rationale', 'explanation', 'text', 'body', 'statement', 'factual_explanation', 'legal_explanation']) {
      if (typeof o[k] === 'string') parts.push(o[k])
    }
    if (Array.isArray(o.paragraphs)) parts.push(...o.paragraphs.filter((p: unknown) => typeof p === 'string'))
    if (Array.isArray(o.claims)) parts.push(...o.claims.map((c: any) => c?.text ?? c?.statement).filter(Boolean))
    if (Array.isArray(o.connections)) {
      parts.push(...o.connections.map((c: any) => c?.explanation).filter((text: unknown) => typeof text === 'string'))
      const used = new Set(o.connections.flatMap((c: any) => c?.source_ids ?? []))
      const sources = (a.packet?.sources ?? []).filter((s: any) => used.has(s.source_id))
      if (sources.length) parts.push('Kaynaklar: ' + sources.map((s: any) => [s.law || s.title || s.source_id, s.article, s.url].filter(Boolean).join(' · ')).join('\n'))
    }
    if (parts.length) return parts.join('\n\n').replaceAll('[[DAYANAK]]', argument ? `${argument.law} · ${argument.article}` : 'seçili mevzuat dayanağı')
    return null
  }
  return null
}
