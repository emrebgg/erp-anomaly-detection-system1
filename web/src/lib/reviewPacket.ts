import type { AnalysisResult, CaseFull, Row } from './api/types'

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
  let p: Packet
  try {
    p = JSON.parse(await file.text())
  } catch {
    throw new Error('Dosya okunamadı: geçerli bir JSON değil.')
  }
  if (!p || p.format !== PACKET_FORMAT || !['records_only', 'reasoning_review'].includes(p.mode) || !p.evidence || !p.review)
    throw new Error('Dosya bu değerlendirme biçiminde değil.')
  const expected = await sha256({ mode: p.mode, evidence: p.evidence, ...(p.analysis ? { analysis: p.analysis } : {}) })
  return { packet: p, verified: p.integrity?.protected_sha256 === expected }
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
