import type { AnalysisResult, CaseFull, Row } from './api/types'
import { findingViews, latestModelRationale, latestRag, rationaleText } from './findings'

export const PACKET_FORMAT = 'procurement_local_review_packet_v1'
export const MAX_PACKET = 8 * 1024 * 1024

export const DOMAINS: Record<string, string> = {
  main: 'Satın alma kayıtları',
  tender: 'İhale bildirimi',
  contract: 'Sözleşme uygulaması',
  payment: 'Banka / ERP mutabakatı',
  budget: 'Yıllık alım sınırı',
  process: 'Süreç ve ML incelemesi',
}
export const SIGNALS: Record<string, string> = {
  supported: 'Destekleniyor',
  not_supported: 'Desteklenmiyor',
  uncertain: 'Belirsiz',
  out_of_scope: 'Kapsam dışında',
}
export const GRADES: Record<string, string> = {
  correct: 'Doğru',
  partially_correct: 'Kısmen doğru',
  incorrect: 'Yanlış',
  not_assessed: 'Değerlendirilmedi',
  not_available: 'Bu çıktı yok',
}

export interface Assessment {
  target_id?: string
  record_ids: string[]
  source_ids: string[]
  operational_signal: string | null
  legal_relevance: string | null
  grounded_explanation: string | null
  model_selection: string | null
  model_draft?: string | null
  missing_information: string[]
  external_references: string[]
  notes: string | null
}

export interface Target {
  id: string
  domain: string
  original_id: string
  title: string
  status: string
  model_selection_available: boolean
  model_role: string
}

export interface PacketRecord {
  id: string
  domain: string
  table: string
  original_id: string
  fields: Row
}

export interface Packet {
  format: typeof PACKET_FORMAT
  generated_at: string
  mode: 'records_only' | 'reasoning_review'
  model_outputs_hidden: boolean
  expert_validated: false
  reviewer_identity_verified: false
  selection_is_independent: false
  source_authenticated: false
  legal_accuracy: null
  real_precision: null
  real_recall: null
  export_calls_llm: false
  server_persisted: false
  evidence: {
    case_reference: {
      saved_case_id: string
      case_sha256: string
      analysis_sha256: string
      engine_sha256: string
      snapshot_sha256: string
      source_app_version: string
    }
    context: unknown
    submitted_inputs: Record<string, unknown>
    records: PacketRecord[]
    reference_materials: { id: string; domain: string; title: string; material: unknown }[]
    data_completeness_independently_verified: false
  }
  analysis?: { result: AnalysisResult; result_content_sha256: string; targets: Target[] }
  integrity: { algorithm: 'SHA-256'; serialization: string; protected_sha256: string; authenticates_author: false }
  review: {
    reviewer: { name: string | null; qualification: string | null; reviewed_on: string | null }
    case_assessment: Assessment
    findings: Assessment[]
    adjudication: null
  }
}

export const blankAssessment = (): Assessment => ({
  record_ids: [],
  source_ids: [],
  operational_signal: null,
  legal_relevance: null,
  grounded_explanation: null,
  model_selection: null,
  missing_information: [],
  external_references: [],
  notes: null,
})

async function sha256(v: unknown) {
  const data = new TextEncoder().encode(JSON.stringify(v))
  const hash = await crypto.subtle.digest('SHA-256', data)
  return [...new Uint8Array(hash)].map((b) => b.toString(16).padStart(2, '0')).join('')
}

const REVIEW_KEYS = [
  ['tender', 'tender_review'],
  ['contract', 'contract_review'],
  ['payment', 'payment_review'],
  ['budget', 'budget_review'],
] as const

function domainReviews(r: AnalysisResult) {
  return REVIEW_KEYS.filter(([, k]) => r[k]).map(([d, k]) => [d, r[k]!] as const)
}

function flattenRecords(inputs: Record<string, unknown>): PacketRecord[] {
  const out: PacketRecord[] = []
  const walk = (obj: Record<string, unknown>, domain: string, prefix: string) => {
    for (const [table, v] of Object.entries(obj)) {
      if (!Array.isArray(v)) continue
      v.forEach((row, i) => {
        if (!row || typeof row !== 'object' || Array.isArray(row)) return
        const id = `${prefix}:${table}:${i + 1}`
        const r = row as Row
        out.push({
          id,
          domain,
          table,
          original_id: String(r.id ?? r.recipient_id ?? i + 1),
          fields: Object.fromEntries(Object.entries(r).filter(([, x]) => !Array.isArray(x))),
        })
        walk(r, domain, id)
      })
    }
  }
  for (const [d, v] of Object.entries(inputs)) if (v && typeof v === 'object') walk(v as Record<string, unknown>, d, d)
  return out
}

function targetsOf(r: AnalysisResult): Target[] {
  const lr = r.legal_reasoning
  const t: Target[] = (r.findings ?? []).map((f) => {
    const e = lr?.entries.find((x) => x.finding_id === f.id)
    const sel = !!e?.selection && !!lr && lr.mode !== 'template' && !!e.selection_origin && e.selection_origin !== 'template'
    const pres = !sel && r.explanation?.mode === 'llm_draft' && r.explanation.claims.some((c) => c.finding_id === f.id)
    return {
      id: `main:${f.id}`,
      domain: 'main',
      original_id: f.id,
      title: f.title,
      status: f.status,
      model_selection_available: sel || pres,
      model_role: sel ? 'legal_basis_and_follow_up' : pres ? 'presentation_only' : 'none',
    }
  })
  for (const [d, rv] of domainReviews(r))
    for (const e of rv.entries) {
      const sel = !!e.selection && rv.mode !== 'template' && !!e.selection_origin && e.selection_origin !== 'template'
      t.push({
        id: `${d}:${e.finding_id}`,
        domain: d,
        original_id: String(e.finding_id),
        title: String(e.title ?? DOMAINS[d]),
        status: String(e.status),
        model_selection_available: sel,
        model_role: sel ? (d === 'payment' ? 'follow_up_only' : 'legal_basis_and_follow_up') : 'none',
      })
    }
  for (const f of r.process_review?.findings ?? [])
    t.push({ id: `process:${f.id}`, domain: 'process', original_id: f.id, title: f.title, status: f.status, model_selection_available: false, model_role: 'none' })
  return t
}

function materialsOf(r: AnalysisResult) {
  const m = (r.sources ?? []).map((s) => ({ id: `main:${s.id}`, domain: 'main', title: `${s.law} · ${s.article}`, material: s }))
  for (const [d, rv] of domainReviews(r)) if (rv.source && typeof rv.source === 'object') m.push({ id: `${d}:source`, domain: d, title: `${DOMAINS[d]} · kaynak paketi`, material: rv.source as any })
  return m
}

function hasDraft(p: Packet, target = 'case') {
  const r = p.analysis?.result
  if (!r) return false
  return (
    (r.model_rationales?.attempts ?? []).some((a) => a.mode === 'llm_draft' && (target === 'case' || `${a.section}:${a.finding_id}` === target)) ||
    (r.rag_rationales?.attempts ?? []).some((a) => a.status === 'llm_draft' && (target === 'case' || `main:${a.finding_id}` === target)) ||
    (r.process_rag_rationales?.attempts ?? []).some((a) => a.status === 'llm_draft' && (target === 'case' || `process:${a.finding_id}` === target))
  )
}

export function availability(p: Packet, target = 'case') {
  const ts = target === 'case' ? (p.analysis?.targets ?? []) : (p.analysis?.targets ?? []).filter((t) => t.id === target)
  return { explanation: ts.length > 0, model: ts.some((t) => t.model_selection_available), draft: hasDraft(p, target) }
}

export async function makePacket(c: CaseFull, mode: Packet['mode']): Promise<Packet> {
  const snap = structuredClone(c.snapshot)
  const r = snap.result
  const inputs: Record<string, unknown> = { main: snap.input }
  for (const [d, rv] of domainReviews(r)) inputs[d] = rv.input
  if (r.process_review?.input?.reference) inputs.process = r.process_review.input.reference
  const evidence: Packet['evidence'] = {
    case_reference: {
      saved_case_id: c.id,
      case_sha256: r.case_sha256,
      analysis_sha256: r.analysis_sha256,
      engine_sha256: r.engine_sha256 ?? '',
      snapshot_sha256: c.snapshot_sha256,
      source_app_version: snap.app_version,
    },
    context: r.context,
    submitted_inputs: inputs,
    records: flattenRecords(inputs),
    reference_materials: materialsOf(r),
    data_completeness_independently_verified: false,
  }
  const analysis = mode === 'reasoning_review' ? { result: r, result_content_sha256: await sha256(r), targets: targetsOf(r) } : undefined
  const p: Packet = {
    format: PACKET_FORMAT,
    generated_at: new Date().toISOString(),
    mode,
    model_outputs_hidden: mode === 'records_only',
    expert_validated: false,
    reviewer_identity_verified: false,
    selection_is_independent: false,
    source_authenticated: false,
    legal_accuracy: null,
    real_precision: null,
    real_recall: null,
    export_calls_llm: false,
    server_persisted: false,
    evidence,
    ...(analysis ? { analysis } : {}),
    integrity: { algorithm: 'SHA-256', serialization: 'ECMAScript JSON.stringify UTF-8', protected_sha256: '', authenticates_author: false },
    review: {
      reviewer: { name: null, qualification: null, reviewed_on: null },
      case_assessment: blankAssessment(),
      findings: analysis ? analysis.targets.map((t) => ({ target_id: t.id, ...blankAssessment() })) : [],
      adjudication: null,
    },
  }
  if (hasDraft(p)) p.review.case_assessment.model_draft = null
  for (const f of p.review.findings) if (hasDraft(p, f.target_id)) f.model_draft = null
  p.integrity.protected_sha256 = await sha256({ mode: p.mode, evidence: p.evidence, ...(p.analysis ? { analysis: p.analysis } : {}) })
  return p
}

export function packetJson(p: Packet) {
  const t = JSON.stringify(p, null, 2)
  if (new TextEncoder().encode(t).byteLength > MAX_PACKET)
    throw new Error('Değerlendirme dosyası 8 MiB sınırını aşıyor. Yalnız kayıtları içeren paketi kullanın.')
  return t
}

export async function readPacket(file: File): Promise<{ packet: Packet; verified: boolean }> {
  if (file.size > MAX_PACKET) throw new Error('Değerlendirme dosyası en fazla 8 MiB olabilir.')
  let p: unknown
  try {
    p = JSON.parse(await file.text())
  } catch {
    throw new Error('Dosya okunamadı: geçerli bir JSON değil.')
  }
  return inspectPacket(p)
}

const object = (v: unknown): v is Record<string, any> => !!v && typeof v === 'object' && !Array.isArray(v)
const text = (v: unknown, max = 4000): v is string => typeof v === 'string' && v.length <= max
const hash = (v: unknown) => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v)
const strings = (v: unknown, max = 1000) => Array.isArray(v) && v.every(x => text(x, max))
const calendarDate = (v: string) => /^\d{4}-\d{2}-\d{2}$/.test(v) && Number.isFinite(Date.parse(v)) && new Date(v + 'T00:00:00Z').toISOString().slice(0, 10) === v

/** Validate the browser file format, not the legal or semantic correctness of its contents. */
export async function inspectPacket(raw: unknown): Promise<{ packet: Packet; verified: boolean }> {
  try { return await inspectPacketFields(raw) }
  catch { throw new Error('Değerlendirme dosyasının alanları eksik veya geçersiz. Kayıtlı incelemeden yeniden dosya hazırlayın.') }
}

async function inspectPacketFields(raw: unknown): Promise<{ packet: Packet; verified: boolean }> {
  const fail = (): never => { throw new Error('Değerlendirme dosyasının alanları eksik veya geçersiz. Kayıtlı incelemeden yeniden dosya hazırlayın.') }
  if (!object(raw) || raw.format !== PACKET_FORMAT || !['records_only', 'reasoning_review'].includes(raw.mode)) fail()
  const p = raw as unknown as Packet
  if (!text(p.generated_at, 60) || !Number.isFinite(Date.parse(p.generated_at)) || p.model_outputs_hidden !== (p.mode === 'records_only')) fail()
  for (const k of ['expert_validated', 'reviewer_identity_verified', 'selection_is_independent', 'source_authenticated', 'export_calls_llm', 'server_persisted'] as const) if (p[k] !== false) fail()
  if (p.legal_accuracy !== null || p.real_precision !== null || p.real_recall !== null) fail()
  const e = p.evidence
  if (!object(e) || !object(e.case_reference) || !object(e.context) || !object(e.submitted_inputs) || e.data_completeness_independently_verified !== false) fail()
  const ref = e.case_reference
  if (!text(ref.saved_case_id, 100) || !ref.saved_case_id || !text(ref.source_app_version, 60) || !['case_sha256', 'analysis_sha256', 'snapshot_sha256'].every(k => hash(ref[k as keyof typeof ref]))) fail()
  if (ref.engine_sha256 !== '' && !hash(ref.engine_sha256)) fail()
  if (!Array.isArray(e.records) || !Array.isArray(e.reference_materials) || e.records.length > 10000 || e.reference_materials.length > 1000) fail()
  const ids = new Set<string>(), sources = new Set<string>()
  for (const r of e.records) {
    if (!object(r) || !(['id', 'domain', 'table', 'original_id'] as const).every(k => text(r[k], 1000) && r[k]) || !object(r.fields) || ids.has(r.id)) fail()
    ids.add(r.id)
  }
  for (const s of e.reference_materials) {
    if (!object(s) || !text(s.id, 1000) || !s.id || !text(s.domain, 100) || !text(s.title, 2000) || !object(s.material) || sources.has(s.id)) fail()
    sources.add(s.id)
  }
  if (p.mode === 'records_only' && p.analysis !== undefined) fail()
  const targets = new Set<string>()
  if (p.mode === 'reasoning_review') {
    const a = p.analysis
    if (!object(a) || !object(a.result) || !object(a.result.context) || !hash(a.result_content_sha256) || !Array.isArray(a.targets) || a.targets.length > 5000) fail()
    for (const t of a!.targets) {
      if (!object(t) || !(['id', 'domain', 'original_id', 'title', 'status', 'model_role'] as const).every(k => text(t[k], 2000)) || !t.id || typeof t.model_selection_available !== 'boolean' || targets.has(t.id)) fail()
      targets.add(t.id)
    }
  }
  const rv = p.review
  if (!object(rv) || !object(rv.reviewer) || !object(rv.case_assessment) || !Array.isArray(rv.findings) || rv.adjudication !== null) fail()
  const reviewer = rv.reviewer
  if (![reviewer.name, reviewer.qualification, reviewer.reviewed_on].every(v => v === null || text(v, 400))) fail()
  if (reviewer.reviewed_on !== null && !calendarDate(reviewer.reviewed_on)) fail()
  const seen = new Set<string>()
  const assessments: [string, Assessment][] = [['case', rv.case_assessment]]
  for (const a of rv.findings) {
    if (!object(a) || !text(a.target_id, 1000) || !targets.has(a.target_id) || seen.has(a.target_id)) fail()
    seen.add(a.target_id!)
    assessments.push([a.target_id!, a])
  }
  if (seen.size !== targets.size) fail()
  for (const [id, a] of assessments) {
    if (!object(a) || !strings(a.record_ids) || !strings(a.source_ids) || a.record_ids.some(v => !ids.has(v)) || a.source_ids.some(v => !sources.has(v)) || new Set(a.record_ids).size !== a.record_ids.length || new Set(a.source_ids).size !== a.source_ids.length) fail()
    if (![a.operational_signal, a.legal_relevance].every(v => v === null || Object.hasOwn(SIGNALS, v))) fail()
    if (![a.grounded_explanation, a.model_selection].every(v => v === null || Object.hasOwn(GRADES, v))) fail()
    if (a.model_draft !== undefined && a.model_draft !== null && !Object.hasOwn(GRADES, a.model_draft)) fail()
    if (!strings(a.missing_information, 400) || a.missing_information.length > 20 || !strings(a.external_references, 500) || a.external_references.length > 20 || !(a.notes === null || text(a.notes))) fail()
    const available = availability(p, id)
    for (const [field, enabled] of [['grounded_explanation', available.explanation], ['model_selection', available.model], ['model_draft', available.draft]] as const) {
      const grade = a[field]
      if (!enabled && grade != null && !['not_assessed', 'not_available'].includes(grade)) fail()
    }
  }
  if (!object(p.integrity) || p.integrity.algorithm !== 'SHA-256' || p.integrity.serialization !== 'ECMAScript JSON.stringify UTF-8' || !hash(p.integrity.protected_sha256) || p.integrity.authenticates_author !== false) fail()
  // Exercise the same display conversion before putting uploaded content into UI state.
  try { assessmentTexts(p) } catch { fail() }
  const expected = await sha256({ mode: p.mode, evidence: p.evidence, ...(p.analysis ? { analysis: p.analysis } : {}) })
  const resultMatches = !p.analysis || p.analysis.result_content_sha256 === await sha256(p.analysis.result)
  return { packet: p, verified: p.integrity.protected_sha256 === expected && resultMatches }
}

/** Human-readable material for every domain, including the accepted draft being rated. */
export function assessmentTexts(p: Packet): Map<string, string> {
  const out = new Map<string, string>()
  const r = p.analysis?.result
  if (!r) return out
  for (const module of ['procurement', 'tender', 'contract', 'payment', 'budget'] as const) {
    for (const f of findingViews(r, module)) {
      const lines = [f.statement ?? f.observation]
      for (const fact of f.facts) lines.push(`${fact.label}: ${fact.value}`)
      const selection = f.section === 'main' ? r.legal_reasoning?.entries.find(e => e.finding_id === f.id)?.selection : (f.raw as Record<string, any>)?.selection
      const target = p.analysis?.targets.find(t => t.id === `${f.section}:${f.id}`)
      if (selection && target?.model_selection_available && target.model_role !== 'presentation_only') {
        for (const [key, label, options] of [
          ['argument_ids', 'Modelin seçtiği dayanaklar', f.arguments.map(a => ({ id: a.id, text: `${a.law} · ${a.article}` }))],
          ['question_ids', 'Modelin önceliklendirdiği sorular', f.questions],
          ['counterpoint_ids', 'Modelin seçtiği karşı açıklamalar', f.counterpoints],
        ] as const) {
          if (selection[key] === undefined) continue
          if (!strings(selection[key])) throw new Error('Invalid selection list')
          const chosen = selection[key].map((id: string) => { const choice = options.find(o => o.id === id); if (!choice) throw new Error('Unknown selection'); return choice.text })
          lines.push(label, chosen.length ? chosen.join('\n') : 'Seçim yok.')
        }
      }
      for (const a of f.arguments) {
        lines.push(`${a.law} · ${a.article}`, a.norm_paraphrase ?? '', a.conditional_application ?? '')
        for (const excerpt of a.source_excerpts ?? []) if (typeof excerpt.text === 'string') lines.push(excerpt.text)
        const draft = rationaleText(latestModelRationale(r, f.section, f.id, a.id), a)
        if (draft) lines.push('Model gerekçe taslağı', draft)
      }
      if (f.section === 'main') {
        const rag = rationaleText(latestRag(r, f.id))
        if (rag) lines.push('RAG açıklaması', rag)
      }
      out.set(`${f.section}:${f.id}`, lines.filter(Boolean).join('\n\n'))
    }
  }
  for (const f of r.process_review?.findings ?? []) {
    out.set(`process:${f.id}`, [f.reason ?? f.title, rationaleText(latestRag(r, f.id, true))].filter(Boolean).join('\n\n'))
  }
  return out
}

export function progress(p: Packet) {
  const rv = p.review
  const reviewer = Object.values(rv.reviewer).every((v) => typeof v === 'string' && !!v.trim())
  const sections: [string, Assessment][] = [['case', rv.case_assessment], ...rv.findings.map((f) => [f.target_id!, f] as [string, Assessment])]
  const done = sections.filter(([id, a]) => {
    const av = availability(p, id)
    return (
      reviewer &&
      a.operational_signal !== null &&
      a.legal_relevance !== null &&
      !!a.notes?.trim() &&
      (!['supported', 'not_supported'].includes(a.operational_signal) || a.record_ids.length > 0) &&
      (a.legal_relevance !== 'supported' || a.source_ids.length > 0 || a.external_references.length > 0) &&
      (!av.explanation || a.grounded_explanation !== null) &&
      (!av.model || a.model_selection !== null) &&
      (!av.draft || a.model_draft != null)
    )
  }).length
  return { completed: done, total: sections.length, complete: done === sections.length }
}
