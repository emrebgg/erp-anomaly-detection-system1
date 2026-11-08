import { describe, expect, it } from 'vitest'
import type { CaseFull } from './api/types'
import { assessmentTexts, inspectPacket, makePacket, MAX_PACKET, readPacket, type Packet } from './reviewPacket'
import { comparePackets } from './reviewComparison'

function savedCase(): CaseFull {
  const result = {
    context: { audit_date: '2026-10-31', country: 'TR', institution_type: 'public_hospital', procurement_scope: 'included', budget_scope: 'included', acceptance_scope: 'included', data_origin: 'synthetic_demo' },
    analysis_sha256: 'a'.repeat(64), case_sha256: 'b'.repeat(64), engine_sha256: 'c'.repeat(64),
    sources: [{ id: 'S1', title: 'Örnek kaynak', law: 'Örnek kanun', article: '33', summary: 'Kaynak özeti.' }],
    findings: [{ id: 'A1', title: 'Miktar farkı', control: 'line_acceptance', status: 'review_candidate', observation: 'Miktarlar farklı.', fact_ids: ['F1'], missing_information: [], alternative_explanations: [] }],
    facts: [{ id: 'F1', label: 'Miktar', value: '12', evidence_ids: ['I1'] }], evidence: [{ id: 'I1', table: 'invoices', record: { id: 'I1' } }],
    explanation: { claims: [{ finding_id: 'A1', statement: 'Hesaplanan miktarlar farklıdır.' }] },
    legal_reasoning: { mode: 'template', entries: [{ finding_id: 'A1', facts: [], evidence_ids: ['I1'], arguments: [{ id: 'ARG1', law: 'Örnek kanun', article: '33', norm_paraphrase: 'Kaynaklı koşul.', conditional_application: 'Belgeyle inceleyin.', source_excerpts: [{ text: 'Resmî metinden alıntı.' }] }], questions: [], counterpoints: [] }] },
    model_rationales: { attempts: [{ section: 'main', finding_id: 'A1', argument_id: 'ARG1', mode: 'llm_draft', body: { case_summary: 'KABUL EDİLMİŞ TASLAK', rule_application: '[[DAYANAK]] bakımından inceleyin.', uncertainty: 'Belge bekleniyor.' } }] },
  }
  return { id: '11111111-1111-4111-8111-111111111111', title: 'Sentetik test', snapshot_sha256: 'd'.repeat(64), snapshot: { input: { context: result.context, invoices: [{ id: 'I1' }] }, result, app_version: '1.20.3' } } as unknown as CaseFull
}

const packet = () => makePacket(savedCase(), 'reasoning_review')

describe('human review file boundary', () => {
  it('roundtrips full packets and preserves editable reviews without changing evidence integrity', async () => {
    const p = await packet()
    p.review.reviewer.name = 'Sentetik değerlendirici'
    p.review.case_assessment.notes = '<script>plain text</script>'
    const loaded = await readPacket(new File([JSON.stringify(p)], 'review.json'))
    expect(loaded.verified).toBe(true)
    expect(loaded.packet.review.case_assessment.notes).toBe('<script>plain text</script>')
  })
  it('keeps the blind packet free of automatic findings and model text', async () => {
    const p = await makePacket(savedCase(), 'records_only')
    expect((await inspectPacket(p)).verified).toBe(true)
    expect(p.analysis).toBeUndefined()
    expect(p.review.findings).toEqual([])
    expect(JSON.stringify(p)).not.toContain('KABUL EDİLMİŞ TASLAK')
    expect(assessmentTexts(p).size).toBe(0)
  })
  const corruptions: [string, (p: any) => void][] = [
    ['reviewer', p => { delete p.review.reviewer }],
    ['assessment', p => { p.review.case_assessment = {} }],
    ['records', p => { delete p.evidence.records }],
    ['duplicate record', p => { p.evidence.records.push(p.evidence.records[0]) }],
    ['record selection', p => { p.review.case_assessment.record_ids = ['missing'] }],
    ['source selection', p => { p.review.case_assessment.source_ids = ['missing'] }],
    ['target', p => { p.review.findings[0].target_id = 'budget:other' }],
    ['duplicate target', p => { p.analysis.targets.push(p.analysis.targets[0]) }],
    ['missing target review', p => { p.review.findings = [] }],
    ['grade', p => { p.review.case_assessment.model_draft = 'excellent' }],
    ['unavailable grade', p => { p.review.case_assessment.model_selection = 'correct' }],
    ['blind leak', p => { p.mode = 'records_only'; p.model_outputs_hidden = true }],
    ['expert claim', p => { p.expert_validated = true }],
    ['accuracy claim', p => { p.real_precision = 1 }],
    ['model bundle', p => { p.analysis.result.model_rationales.attempts = {} }],
    ['invalid calendar date', p => { p.review.reviewer.reviewed_on = 'not-a-date' }],
    ['impossible calendar date', p => { p.review.reviewer.reviewed_on = '2026-02-30' }],
    ['duplicate annotation', p => { p.review.case_assessment.record_ids = [p.evidence.records[0].id, p.evidence.records[0].id] }],
  ]
  for (const [name, corrupt] of corruptions) it(`rejects malformed ${name} before UI state changes`, async () => {
    const p = await packet(); corrupt(p)
    await expect(inspectPacket(p)).rejects.toThrow('alanları eksik veya geçersiz')
  })
  it('marks changed protected content as unverified, including the inner result digest', async () => {
    const p = await packet(); p.evidence.records[0].fields.id = 'changed'
    expect((await inspectPacket(p)).verified).toBe(false)
    const q = await packet(); q.analysis!.result_content_sha256 = '0'.repeat(64)
    expect((await inspectPacket(q)).verified).toBe(false)
  })
  it('rejects oversized files before parsing', async () => {
    await expect(readPacket(new File([' '.repeat(MAX_PACKET + 1)], 'big.json'))).rejects.toThrow('8 MiB')
  })
  it('shows the actual accepted draft, source excerpt and domain finding being graded', async () => {
    const p = await packet()
    expect(assessmentTexts(p).get('main:A1')).toContain('KABUL EDİLMİŞ TASLAK')
    expect(assessmentTexts(p).get('main:A1')).toContain('Resmî metinden alıntı.')
    expect(assessmentTexts(p).get('main:A1')).not.toContain('[[DAYANAK]]')
    const c = savedCase()
    c.snapshot.result.budget_review = { mode: 'template', input: { scopes: [{ id: 'G1' }] }, entries: [{ finding_id: 'B1', title: 'Bütçe', observation: 'Yıllık toplamın kaynaklı açıklaması.', facts: [], arguments: [] }] } as any
    expect(assessmentTexts(await makePacket(c, 'reasoning_review')).get('budget:B1')).toContain('Yıllık toplamın kaynaklı açıklaması.')
  })
  it('shows the actual ranked model selections rather than only the candidate list', async () => {
    const c = savedCase(), entry = c.snapshot.result.legal_reasoning!.entries[0]
    c.snapshot.result.legal_reasoning!.mode = 'llm_selection'
    entry.selection_origin = 'llm_selection'
    entry.selection = { argument_ids: ['ARG1'], question_ids: ['Q1'], counterpoint_ids: [] } as any
    entry.questions = [{ id: 'Q1', text: 'Modelin seçtiği belge sorusu.' }]
    const text = assessmentTexts(await makePacket(c, 'reasoning_review')).get('main:A1')
    expect(text).toContain('Modelin seçtiği dayanaklar')
    expect(text).toContain('Modelin seçtiği belge sorusu.')
  })
})

describe('comparison eligibility and agreement', () => {
  it('does not compare blind and reasoning reviews of the same snapshot', async () => {
    const a = await packet(), b = await makePacket(savedCase(), 'records_only')
    const result = comparePackets(a, b, true, true)
    expect(result.sameCase).toBe(true); expect(result.sameMode).toBe(false)
    expect(result.rows).toEqual([]); expect(result.agreement.pct).toBeNull()
  })
  it('tracks supporting record selection as well as source selection', async () => {
    const a = await packet(), b = structuredClone(a)
    b.review.case_assessment.record_ids = [b.evidence.records[0].id]
    expect(comparePackets(a, b, true, true).rows[0].basis).toBe(true)
  })
  it('counts missing available draft grades as incomplete rather than disagreement', async () => {
    const a = await packet(), b = structuredClone(a)
    for (const p of [a, b]) Object.assign(p.review.case_assessment, { operational_signal: 'supported', legal_relevance: 'not_supported', grounded_explanation: 'correct' })
    a.review.case_assessment.model_draft = 'correct'
    const row = comparePackets(a, b, true, true).rows[0]
    expect(row.missing).toBe(true); expect(row.diff).toBe(false)
  })
  it('rejects different module records even when their base analysis hashes collide', async () => {
    const a = await packet(), c = savedCase()
    c.id = '22222222-2222-4222-8222-222222222222'; c.snapshot_sha256 = 'e'.repeat(64)
    const b = await makePacket(c, 'reasoning_review')
    expect(a.evidence.case_reference.analysis_sha256).toBe(b.evidence.case_reference.analysis_sha256)
    const result = comparePackets(a, b, true, true)
    expect(result.comparable).toBe(false); expect(result.rows).toEqual([]); expect(result.agreement.pct).toBeNull()
  })
  it('requires the same saved revision and verified protected content', async () => {
    const a = await packet(), b = structuredClone(a)
    b.evidence.case_reference.snapshot_sha256 = 'e'.repeat(64)
    expect(comparePackets(a, b, true, true).comparable).toBe(false)
    expect(comparePackets(a, a, true, false).rows).toEqual([])
  })
  it('counts disagreement about the model draft and exports it as a distinct field', async () => {
    const a = await packet(), b = structuredClone(a)
    a.review.case_assessment.model_draft = 'correct'; b.review.case_assessment.model_draft = 'incorrect'
    const r = comparePackets(a, b, true, true)
    expect(r.comparable).toBe(true); expect(r.rows[0].diff).toBe(true)
    expect(r.agreement).toEqual({ n: 1, same: 0, pct: 0 })
  })
  it('does not count missing, uncertain, out-of-scope or unavailable scores as agreement', async () => {
    const a: Packet = await packet()
    a.review.case_assessment.operational_signal = 'uncertain'
    a.review.case_assessment.legal_relevance = 'out_of_scope'
    a.review.case_assessment.grounded_explanation = 'not_assessed'
    a.review.case_assessment.model_selection = 'not_available'
    expect(comparePackets(a, a, true, true).agreement).toEqual({ n: 0, same: 0, pct: null })
  })
})
