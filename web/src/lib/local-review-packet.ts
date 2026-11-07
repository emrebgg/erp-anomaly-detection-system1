import { isCaseInput, isReviewResult, type ReviewResult } from '@/lib/procurement-legal'
import { isLegalReasoning } from '@/lib/procurement-reasoning'
import { getTenderReview, isTenderInput } from '@/lib/tender-review'
import { getContractReview, isContractInput } from '@/lib/contract-review'
import { getPaymentReview, isPaymentInput } from '@/lib/payment-review'
import { getBudgetReview, isBudgetInput } from '@/lib/budget-review'
import { contentDigest } from '@/lib/procurement-expert-packet'
import { parseExpertJSON, istanbulToday, MAX_LOCAL_REVIEW_BYTES } from '@/lib/procurement-expert-review'
import { isCaseDetail, uuid, type CaseDetail } from '@/lib/local-workspace'
import { modelSelected, type GenerationValue } from '@/lib/generation'
import { verifyDraftDigests } from '@/lib/model-rationales'
import { verifyRagDigests } from '@/lib/rag-rationales'
import { getProcessReview, verifyProcessDigest } from '@/lib/process-review'
import {verifyProcessRag} from '@/lib/process-rag'

type Row = Record<string, unknown>
export type ReviewMode = 'records_only' | 'reasoning_review'
export type Domain = 'main' | 'tender' | 'contract' | 'payment' | 'budget' | 'process'
export const DOMAINS: Record<Domain, string> = { main: 'Satın alma kayıtları', tender: 'İhale bildirimi', contract: 'Sözleşme uygulaması', payment: 'Banka / ERP mutabakatı', budget: 'Yıllık alım sınırı', process:'Süreç ve ML incelemesi' }
export const SIGNALS = { supported: 'Destekleniyor', not_supported: 'Desteklenmiyor', uncertain: 'Belirsiz', out_of_scope: 'Kapsam dışında' } as const
export const GRADES = { correct: 'Doğru', partially_correct: 'Kısmen doğru', incorrect: 'Yanlış', not_assessed: 'Değerlendirilmedi', not_available: 'Bu çıktı yok' } as const
export const MAX_REVIEW_BYTES = MAX_LOCAL_REVIEW_BYTES
export type Assessment = { record_ids: string[]; source_ids: string[]; operational_signal: keyof typeof SIGNALS | null; legal_relevance: keyof typeof SIGNALS | null;
  grounded_explanation: keyof typeof GRADES | null; model_selection: keyof typeof GRADES | null; model_draft?: keyof typeof GRADES | null; missing_information: string[]; external_references: string[]; notes: string | null }
export type Target = { id: string; domain: Domain; original_id: string; title: string; status: string;
  model_selection_available: boolean; model_role: 'legal_basis_and_follow_up' | 'follow_up_only' | 'presentation_only' | 'none' }
type Reference = { id: string; domain: Domain; title: string; material: Row }
type RecordEntry = { id: string; domain: Domain; table: string; original_id: string; fields: Row }
type Inputs = { main: Row; tender?: Row; contract?: Row; payment?: Row; budget?: Row; process?:Row }
type Evidence = { case_reference: { saved_case_id: string; case_sha256: string; analysis_sha256: string; engine_sha256: string; snapshot_sha256: string; source_app_version: string };
  context: Row; submitted_inputs: Inputs; records: RecordEntry[]; reference_materials: Reference[]; data_completeness_independently_verified: false }
type Analysis = { result: ReviewResult; result_content_sha256: string; targets: Target[] }
export type LocalReviewPacket = { format: 'procurement_local_review_packet_v1'; generated_at: string; mode: ReviewMode; model_outputs_hidden: boolean;
  expert_validated: false; reviewer_identity_verified: false; selection_is_independent: false; source_authenticated: false;
  legal_accuracy: null; real_precision: null; real_recall: null; export_calls_llm: false; server_persisted: false;
  evidence: Evidence; analysis?: Analysis; integrity: { algorithm: 'SHA-256'; serialization: 'ECMAScript JSON.stringify UTF-8'; protected_sha256: string; authenticates_author: false };
  review: { reviewer: { name: string | null; qualification: string | null; reviewed_on: string | null }; case_assessment: Assessment; findings: (Assessment & { target_id: string })[]; adjudication: null } }

const object = (v: unknown): v is Row => !!v && typeof v === 'object' && !Array.isArray(v)
const exact = (v: Row, keys: string[]) => Object.keys(v).length === keys.length && keys.every(k => Object.hasOwn(v, k))
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b)
const hash = (v: unknown): v is string => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v)
const text = (v: unknown, max: number): v is string => typeof v === 'string' && v.length <= max
const nullable = (v: unknown, max: number) => v === null || text(v, max)
const blank = (): Assessment => ({ record_ids: [], source_ids: [], operational_signal: null, legal_relevance: null,
  grounded_explanation: null, model_selection: null, missing_information: [], external_references: [], notes: null })
function fail(message: string): never { throw new Error(message) }
const asRow = (v: unknown): Row => v as Row

function validResult(v: unknown): v is ReviewResult {
  return isReviewResult(v) && (!('legal_reasoning' in v) || isLegalReasoning(v.legal_reasoning, v))
    && (!('tender_review' in v) || !!getTenderReview(v)) && (!('contract_review' in v) || !!getContractReview(v))
    && (!('payment_review' in v) || !!getPaymentReview(v)) && (!('budget_review' in v) || !!getBudgetReview(v))
}
function modules(result: ReviewResult): [Domain, Row][] {
  return ([['tender', getTenderReview(result)], ['contract', getContractReview(result)], ['payment', getPaymentReview(result)], ['budget', getBudgetReview(result)]] as const)
    .filter((row): row is typeof row & readonly [Domain, NonNullable<typeof row[1]>] => !!row[1]).map(([key, value]) => [key, asRow(value)])
}
function records(inputs: Inputs): RecordEntry[] {
  const output: RecordEntry[] = []
  function walk(value: Row, domain: Domain, prefix: string) {
    for (const [table, rows] of Object.entries(value)) if (Array.isArray(rows)) rows.forEach((row, index) => {
      if (!object(row)) return
      const id = `${prefix}:${table}:${index+1}`
      output.push({ id, domain, table, original_id: String(row.id ?? row.recipient_id ?? index+1), fields: Object.fromEntries(Object.entries(row).filter(([,v]) => !Array.isArray(v))) })
      walk(row, domain, id)
    })
  }
  for (const [domain, input] of Object.entries(inputs)) walk(input, domain as Domain, domain)
  return output
}
function targets(result: ReviewResult): Target[] {
  const rawDossier = asRow(result).legal_reasoning
  const dossier = isLegalReasoning(rawDossier, result) ? rawDossier : undefined
  const output: Target[] = result.findings.map(f => {
    const entry = dossier?.entries.find(e => e.finding_id === f.id)
    const selected = !!entry?.selection && !!dossier && modelSelected(dossier as unknown as GenerationValue, { finding_id: f.id, selection_origin: entry.selection_origin as 'llm' | undefined })
    const legacy = !selected && result.explanation.mode === 'llm_draft' && result.explanation.claims.some(c => c.finding_id === f.id)
    return { id: `main:${f.id}`, domain: 'main', original_id: f.id, title: f.title, status: f.status,
      model_selection_available: selected || legacy, model_role: selected ? 'legal_basis_and_follow_up' : legacy ? 'presentation_only' : 'none' }
  })
  for (const [domain, value] of modules(result)) for (const raw of value.entries as Row[]) {
    const selected = !!raw.selection && modelSelected(value as unknown as GenerationValue, { finding_id: String(raw.finding_id), selection_origin: raw.selection_origin as 'llm' | undefined })
    output.push({ id: `${domain}:${raw.finding_id}`, domain, original_id: String(raw.finding_id), title: String(raw.title ?? DOMAINS[domain]), status: String(raw.status),
      model_selection_available: selected, model_role: selected ? domain === 'payment' ? 'follow_up_only' : 'legal_basis_and_follow_up' : 'none' })
  }
  for(const finding of getProcessReview(result)?.findings??[])output.push({id:`process:${finding.id}`,domain:'process',original_id:finding.id,title:finding.title,status:finding.status,model_selection_available:false,model_role:'none'})
  return output
}
function references(result: ReviewResult): Reference[] {
  const base: Reference[] = result.sources.map(source => ({ id: `main:${source.id}`, domain: 'main', title: `${source.law} · ${source.article}`, material: asRow(source) }))
  for (const [domain, value] of modules(result)) if (object(value.source)) base.push({ id: `${domain}:source`, domain, title: DOMAINS[domain]+' · kaynak paketi', material: value.source })
  return base
}
function submittedInputs(data: CaseDetail): Inputs {
  const inputs: Inputs = { main: asRow(data.snapshot.input) }
  for (const [domain, value] of modules(data.snapshot.result)) inputs[domain] = asRow(value.input)
  const reference=getProcessReview(data.snapshot.result)?.input.reference
  if(reference)inputs.process=asRow(reference)
  return inputs
}
async function protectedDigest(packet: Pick<LocalReviewPacket, 'mode' | 'evidence' | 'analysis'>) {
  return contentDigest({ mode: packet.mode, evidence: packet.evidence, ...(packet.analysis ? { analysis: packet.analysis } : {}) })
}
export async function makeLocalReviewPacket(data: CaseDetail, mode: ReviewMode): Promise<LocalReviewPacket> {
  if (!isCaseDetail(data) || !['records_only', 'reasoning_review'].includes(mode)) fail('Kayıtlı inceleme doğrulanamadı.')
  const frozen = structuredClone(data); const result = frozen.snapshot.result; const inputs = submittedInputs(frozen)
  if (result.model_rationales && !await verifyDraftDigests(result.model_rationales, result)) fail('Model taslağının olgu, kaynak veya yanıt kaydı tutarsız.')
  if (result.rag_rationales) await verifyRagDigests(result.rag_rationales, result)
  if (result.process_review) await verifyProcessDigest(result)
  if (result.process_rag_rationales) await verifyProcessRag(result)
  const evidence: Evidence = { case_reference: { saved_case_id: frozen.id, case_sha256: result.case_sha256, analysis_sha256: result.analysis_sha256,
    engine_sha256: result.engine_sha256, snapshot_sha256: frozen.snapshot_sha256, source_app_version: frozen.snapshot.app_version }, context: asRow(result.context),
    submitted_inputs: inputs, records: records(inputs), reference_materials: references(result), data_completeness_independently_verified: false }
  const analysis = mode === 'reasoning_review' ? { result, result_content_sha256: await contentDigest(result), targets: targets(result) } : undefined
  const packet: LocalReviewPacket = { format: 'procurement_local_review_packet_v1', generated_at: new Date().toISOString(), mode, model_outputs_hidden: mode === 'records_only',
    expert_validated: false, reviewer_identity_verified: false, selection_is_independent: false, source_authenticated: false, legal_accuracy: null, real_precision: null, real_recall: null,
    export_calls_llm: false, server_persisted: false, evidence, ...(analysis ? { analysis } : {}),
    integrity: { algorithm: 'SHA-256', serialization: 'ECMAScript JSON.stringify UTF-8', protected_sha256: '', authenticates_author: false },
    review: { reviewer: { name: null, qualification: null, reviewed_on: null }, case_assessment: blank(), findings: analysis ? analysis.targets.map(t => ({ target_id: t.id, ...blank() })) : [], adjudication: null } }
  if (assessmentAvailability(packet).draft) packet.review.case_assessment.model_draft = null
  for (const assessment of packet.review.findings) if (assessmentAvailability(packet, assessment.target_id).draft) assessment.model_draft = null
  packet.integrity.protected_sha256 = await protectedDigest(packet)
  localReviewJSON(packet) // Refuse packets this viewer cannot read; never silently truncate records.
  return packet
}
export function localReviewJSON(packet: LocalReviewPacket): string {
  const result = JSON.stringify(packet, null, 2)
  if (new TextEncoder().encode(result).byteLength > MAX_REVIEW_BYTES) fail('Değerlendirme dosyası 8 MiB sınırını aşıyor. Yalnız kayıtları içeren paketi veya tam yıllık/ilişkili grupları ayrı incelemeyi kullanın.')
  parseExpertJSON(result, MAX_REVIEW_BYTES) // The viewer's depth/value limits apply to exports as well.
  return result
}
export function assessmentAvailability(packet: LocalReviewPacket, targetId = 'case') {
  const entries = targetId === 'case' ? packet.analysis?.targets ?? [] : packet.analysis?.targets.filter(t => t.id === targetId) ?? []
  const draft = (packet.analysis?.result.model_rationales?.attempts.some(a => a.mode === 'llm_draft' && (targetId === 'case' || `${a.section}:${a.finding_id}` === targetId)) ?? false)
    || (packet.analysis?.result.rag_rationales?.attempts.some(a => a.status === 'llm_draft' && (targetId === 'case' || `main:${a.finding_id}` === targetId)) ?? false)
    || (packet.analysis?.result.process_rag_rationales?.attempts.some(a => a.status === 'llm_draft' && (targetId === 'case' || `process:${a.finding_id}` === targetId)) ?? false)
  return { explanation: entries.length > 0, model: entries.some(t => t.model_selection_available), draft, roles: [...new Set(entries.filter(t => t.model_selection_available).map(t => t.model_role))] }
}
function validInputs(value: unknown): value is Inputs {
  return object(value) && Object.keys(value).every(k => Object.hasOwn(DOMAINS, k)) && isCaseInput(value.main)
    && (!('tender' in value) || isTenderInput(value.tender)) && (!('contract' in value) || isContractInput(value.contract))
    && (!('payment' in value) || isPaymentInput(value.payment)) && (!('budget' in value) || isBudgetInput(value.budget))
    && (!('process' in value) || object(value.process) && isCaseInput({...value.process,model_case:value.process.model_case===null?undefined:value.process.model_case}))
}
function validateAssessment(value: unknown, packet: LocalReviewPacket, targetId: string) {
  const draftAvailable = assessmentAvailability(packet, targetId).draft
  const keys = ['record_ids','source_ids','operational_signal','legal_relevance','grounded_explanation','model_selection','missing_information','external_references','notes', ...(targetId === 'case' ? [] : ['target_id']), ...(draftAvailable ? ['model_draft'] : [])]
  if (!object(value) || !exact(value, keys)) fail('Görüş alanları geçersiz.')
  const list = (v: unknown, allowed: Set<string>) => Array.isArray(v) && v.length <= allowed.size && new Set(v).size === v.length && v.every(id => typeof id === 'string' && allowed.has(id))
  const choice = (v: unknown, choices: object) => v === null || typeof v === 'string' && Object.hasOwn(choices, v)
  if (!list(value.record_ids, new Set(packet.evidence.records.map(r => r.id))) || !list(value.source_ids, new Set(packet.evidence.reference_materials.map(s => s.id)))
    || !choice(value.operational_signal, SIGNALS) || !choice(value.legal_relevance, SIGNALS) || !choice(value.grounded_explanation, GRADES) || !choice(value.model_selection, GRADES)
    || draftAvailable && !choice(value.model_draft, GRADES)
    || !nullable(value.notes, 4000) || !Array.isArray(value.missing_information) || value.missing_information.length > 20 || value.missing_information.some(v => !text(v,400) || !v.trim())
    || !Array.isArray(value.external_references) || value.external_references.length > 20 || value.external_references.some(v => !text(v,500) || !v.trim())) fail('Görüş değerleri veya kayıt/kaynak atıfları geçersiz.')
  const availability = assessmentAvailability(packet, targetId)
  for (const [key, available] of [['grounded_explanation', availability.explanation], ['model_selection', availability.model], ['model_draft', availability.draft]] as const) {
    if (key === 'model_draft' && !available) continue
    if (!available && ![null, 'not_assessed', 'not_available'].includes(value[key] as null | string)) fail('Bu bölümde bulunmayan otomatik açıklama veya model seçimi puanlanamaz.')
    if (available && value[key] === 'not_available') fail('Bu bölümdeki mevcut çıktı yok olarak işaretlenemez; değerlendirilmedi seçeneğini kullanın.')
  }
}
export async function validateLocalReviewPacket(value: unknown, expectedCase?: CaseDetail): Promise<LocalReviewPacket> {
  // The shared parser rejects decoded duplicate keys, excessive depth and non-finite numbers.
  if (!object(value) || !['records_only','reasoning_review'].includes(String(value.mode))) fail('Dosya bu değerlendirme biçiminde değil.')
  const mode = value.mode as ReviewMode
  if (!exact(value, ['format','generated_at','mode','model_outputs_hidden','expert_validated','reviewer_identity_verified','selection_is_independent','source_authenticated','legal_accuracy','real_precision','real_recall','export_calls_llm','server_persisted','evidence',...(mode === 'reasoning_review' ? ['analysis'] : []),'integrity','review'])
    || value.format !== 'procurement_local_review_packet_v1' || value.model_outputs_hidden !== (mode === 'records_only') || typeof value.generated_at !== 'string' || !Number.isFinite(Date.parse(value.generated_at))
    || ['expert_validated','reviewer_identity_verified','selection_is_independent','source_authenticated','export_calls_llm','server_persisted'].some(k => value[k] !== false)
    || ['legal_accuracy','real_precision','real_recall'].some(k => value[k] !== null)) fail('Paketin biçimi veya doğrulama beyanları değişmiş.')
  const evidence = value.evidence
  if (!object(evidence) || !exact(evidence,['case_reference','context','submitted_inputs','records','reference_materials','data_completeness_independently_verified']) || evidence.data_completeness_independently_verified !== false
    || !object(evidence.case_reference) || !exact(evidence.case_reference,['saved_case_id','case_sha256','analysis_sha256','engine_sha256','snapshot_sha256','source_app_version'])
    || !uuid(evidence.case_reference.saved_case_id) || !['case_sha256','analysis_sha256','engine_sha256','snapshot_sha256'].every(k => object(evidence.case_reference) && hash(evidence.case_reference[k]))
    || !text(evidence.case_reference.source_app_version,80) || !validInputs(evidence.submitted_inputs) || !same(evidence.context,evidence.submitted_inputs.main.context)
    || !same(evidence.records,records(evidence.submitted_inputs)) || !Array.isArray(evidence.reference_materials) || evidence.reference_materials.length > 100
    || !evidence.reference_materials.every(r => object(r) && exact(r,['id','domain','title','material']) && typeof r.domain === 'string' && Object.hasOwn(DOMAINS,r.domain) && text(r.id,200) && text(r.title,1000) && object(r.material))
    || new Set(evidence.reference_materials.map(r => asRow(r).id)).size !== evidence.reference_materials.length) fail('Kaynak kayıtları, girdiler veya referanslar tutarsız.')
  if (mode === 'reasoning_review') {
    const a = value.analysis
    if (!object(a) || !exact(a,['result','result_content_sha256','targets']) || !validResult(a.result) || a.result_content_sha256 !== await contentDigest(a.result)
      || a.result.case_sha256 !== evidence.case_reference.case_sha256 || a.result.analysis_sha256 !== evidence.case_reference.analysis_sha256 || a.result.engine_sha256 !== evidence.case_reference.engine_sha256
      || !same(evidence.context,a.result.context) || !same(evidence.reference_materials,references(a.result)) || !same(a.targets,targets(a.result))) fail('Otomatik sonuç, gerekçe veya model kapsamı tutarsız.')
    if (a.result.model_rationales && !await verifyDraftDigests(a.result.model_rationales, a.result)) fail('Model taslağının olgu, kaynak veya yanıt kaydı tutarsız.')
    if (a.result.rag_rationales) await verifyRagDigests(a.result.rag_rationales, a.result)
    if (a.result.process_review) await verifyProcessDigest(a.result)
    if (a.result.process_rag_rationales) await verifyProcessRag(a.result)
    const expected = { main: evidence.submitted_inputs.main } as Inputs
    for (const [domain, v] of modules(a.result)) expected[domain] = asRow(v.input)
    const reference=getProcessReview(a.result)?.input.reference
    if(reference)expected.process=asRow(reference)
    if (!same(evidence.submitted_inputs,expected)) fail('Alan incelemesinin girdileri değiştirilmiş.')
  }
  const integrity = value.integrity
  if (!object(integrity) || !exact(integrity,['algorithm','serialization','protected_sha256','authenticates_author']) || integrity.algorithm !== 'SHA-256' || integrity.serialization !== 'ECMAScript JSON.stringify UTF-8'
    || integrity.authenticates_author !== false || !hash(integrity.protected_sha256) || integrity.protected_sha256 !== await protectedDigest(value as unknown as LocalReviewPacket)) fail('Dosya içi bütünlük denetimi geçmedi.')
  const packet = value as unknown as LocalReviewPacket
  if (expectedCase) {
    const original = await makeLocalReviewPacket(expectedCase,mode)
    if (!same(original.evidence,packet.evidence) || !same(original.analysis,packet.analysis)) fail('Paket bu kayıtlı incelemeyle eşleşmiyor; yeniden özetlenen değişiklikler de kabul edilmez.')
  }
  const review = value.review
  if (!object(review) || !exact(review,['reviewer','case_assessment','findings','adjudication']) || review.adjudication !== null || !object(review.reviewer) || !exact(review.reviewer,['name','qualification','reviewed_on'])
    || !nullable(review.reviewer.name,120) || !nullable(review.reviewer.qualification,400) || !nullable(review.reviewer.reviewed_on,10)) fail('İncelemeci alanları geçersiz.')
  const day = review.reviewer.reviewed_on
  if (day !== null && (typeof day !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(day) || !Number.isFinite(Date.parse(day)) || new Date(day).toISOString().slice(0,10) !== day || day > istanbulToday())) fail('Değerlendirme tarihi geçerli bir gün olmalı ve gelecek tarih olmamalı.')
  validateAssessment(review.case_assessment,packet,'case')
  const expectedIds = packet.analysis?.targets.map(t => t.id) ?? []
  if (!Array.isArray(review.findings) || !same(review.findings.map(r => object(r) ? r.target_id : null),expectedIds)) fail('Değerlendirme bölümleri eksik, yinelenmiş veya başka incelemeye ait.')
  review.findings.forEach(r => validateAssessment(r,packet,String(asRow(r).target_id)))
  localReviewJSON(packet)
  return structuredClone(packet)
}
export async function readLocalReviewPacket(file: File, expectedCase?: CaseDetail) {
  if (file.size > MAX_REVIEW_BYTES) fail('Değerlendirme dosyası en fazla 8 MiB olabilir.')
  return validateLocalReviewPacket(parseExpertJSON(await file.text(), MAX_REVIEW_BYTES),expectedCase)
}
export function localReviewProgress(packet: LocalReviewPacket) {
  const reviewer = Object.values(packet.review.reviewer).every(v => typeof v === 'string' && !!v.trim())
  const sections = [['case',packet.review.case_assessment], ...packet.review.findings.map(f => [f.target_id,f] as const)] as const
  const complete = sections.filter(([id,a]) => {
    const available = assessmentAvailability(packet,String(id)); const assessment = a as Assessment
    return reviewer && assessment.operational_signal !== null && assessment.legal_relevance !== null && !!assessment.notes?.trim()
      && (!['supported','not_supported'].includes(assessment.operational_signal) || assessment.record_ids.length > 0)
      && (assessment.legal_relevance !== 'supported' || assessment.source_ids.length > 0 || assessment.external_references.length > 0)
      && (!available.explanation || assessment.grounded_explanation !== null) && (!available.model || assessment.model_selection !== null)
      && (!available.draft || assessment.model_draft != null)
  }).length
  return { completed: complete, total: sections.length, fields_complete: complete === sections.length }
}

export { getReviewSession, keepReviewSession } from '@/lib/local-review-session'
