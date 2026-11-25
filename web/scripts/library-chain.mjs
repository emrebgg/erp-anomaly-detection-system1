// A genuine foreign operational record: learned signal -> official context ->
// actual written local-model response -> visible, downloadable evidence.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { gunzipSync } from 'node:zlib'
import { chromium } from 'playwright'

const base = process.env.BASE, storage = process.env.TEST_STORAGE_PATH
assert(base && storage && process.env.OUTPUT)
assert(['localhost', '127.0.0.1'].includes(new URL(base).hostname) && !['8780', '8786'].includes(new URL(base).port))
const output = resolve(process.env.OUTPUT)
await mkdir(output, { recursive: true })
const get = async (path) => { const r = await fetch(base + path); assert.equal(r.status, 200, path); return r.json() }
assert.equal(resolve((await get('/api/operator/health')).storage_path).toLowerCase(), resolve(storage).toLowerCase())
const before = await get('/api/operator/cases'), catalog = await get('/api/operator/dataset-library')
const job = await get('/api/operator/dataset-library/runs/' + catalog.current_run_id)
assert.equal(job.status, 'completed')
const prefix = `/api/operator/dataset-library/runs/${job.run_id}/datasets/eu_cartels`
const report = (await get(prefix + '/export')).analysis
const bytes = Buffer.from(await (await fetch(base + '/api/operator/dataset-library/datasets/eu_cartels/input')).arrayBuffer())
assert.equal(createHash('sha256').update(bytes).digest('hex'), report.input_sha256)
const cases = JSON.parse(gunzipSync(bytes)).cases, byId = new Map(cases.map((c) => [c.id, c]))
assert.equal(cases.length, 18807)
assert.equal(cases.reduce((n, c) => n + c.events.length, 0), 32460)
assert.equal(report.counts['origin:rule'], 3)
assert.equal(report.coverage.process.state, 'described_only')
assert.equal(report.coverage.process.calibrated_edges, 0)
for (const c of cases) for (const e of c.events) {
  const field = e.id.slice(c.id.length + 1), raw = c.records[0].values[field]
  assert.equal(new Date(Date.UTC(1970, 0, 1) + raw * 86400000).toISOString().slice(0, 10), e.timestamp)
  assert.equal(e.record_id, c.records[0].id)
}
const row = report.rows.find((r) => r.findings.some((f) => f.origin === 'machine_learning') && byId.get(r.case_id).values.tender_year >= 2013)
assert(row)
const detail = await get(prefix + '/case?' + new URLSearchParams({ case_id: row.case_id }))
assert.equal(detail.rag.state, 'conditional_context')
assert.equal(detail.rag.applicability_proven, false)
assert.equal(detail.rag.scope_basis.historical_applicability_verified, false)
assert(detail.rag.matches.some((m) => m.article === '101(3)'))
assert(detail.rag.matches.every((m) => m.excerpt.verified && m.document_sha256))
const chronology = report.rows.find((r) => r.findings.some((f) => f.control === 'publication_chronology') && !r.findings.some((f) => f.origin === 'machine_learning'))
assert(chronology)
assert.equal((await get(prefix + '/case?' + new URLSearchParams({ case_id: chronology.case_id }))).rag.state, 'scope_abstention')

const browser = await chromium.launch({ channel: 'msedge', headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
const errors = [], external = []
page.on('pageerror', (e) => errors.push(e.message))
await page.route('**/*', async (route) => {
  const u = route.request().url()
  if (/^https?:/.test(u) && new URL(u).origin !== base) { external.push(u); await route.abort() }
  else await route.continue()
})
await page.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
try {
  await page.goto(base + '/veri-kutuphanesi')
  await page.getByRole('combobox', { name: 'Sonucu incelenecek veri seti' }).selectOption('eu_cartels')
  const flow = page.getByRole('region', { name: 'Kaynak süreç akışı' })
  await flow.waitFor()
  await flow.scrollIntoViewIfNeeded()
  await page.screenshot({ path: join(output, 'real-source-process.png') })
  await page.getByPlaceholder('Kaydı veya bulguyu ara').fill(row.case_id)
  const article = page.getByRole('article', { name: 'Veri kütüphanesi kayıt kanıtı' })
  await article.getByText('Kaynak kayıt · ' + row.case_id, { exact: true }).waitFor()
  await article.getByText('3 parça · koşullu bağlam', { exact: true }).waitFor()
  const pending = page.waitForResponse((r) => r.url().endsWith('/datasets/eu_cartels/explain') && r.request().method() === 'POST', { timeout: 300000 })
  await article.getByRole('button', { name: 'Yerel modelle açıkla', exact: true }).click()
  const response = await pending, a = await response.json()
  await writeFile(join(output, 'eu-cartels-written-model.json'), JSON.stringify(a, null, 2))
  assert.equal(response.status(), 200)
  assert.equal(a.state, 'accepted', a.failure_code)
  assert.equal(a.generation_method, 'grounded_written_draft_v2')
  assert.equal(a.binding_validation, true)
  assert.equal(a.semantic_validation, false)
  assert.equal(a.legal_validation, false)
  assert.equal(a.analysis_sha256, report.analysis_sha256)
  assert(a.model_identity.model_digest && a.response.done)
  assert.equal(a.response.model, a.request.model)
  assert(Buffer.byteLength(JSON.stringify(a.request)) <= 28 * 1024)
  const raw = JSON.parse(a.response.message.content).drafts
  for (const d of a.draft) {
    const f = row.findings.find((f) => f.id === d.finding_id)
    assert.equal(d.text, raw.find((v) => v.finding_id === d.finding_id).reasoning)
    assert.notEqual(d.text, f.explanation)
    assert(d.evidence_ids.length && d.evidence_ids.every((id) => detail.case.records.some((r) => r.id === id)))
    assert(d.source_ids.length && d.source_ids.every((id) => detail.rag.matches[Number(id)]))
    assert(d.legal_context && d.missing_information)
  }
  await article.getByText('Gerçek model yazdı · kaynak bağları doğrulandı', { exact: true }).waitFor()
  await article.screenshot({ path: join(output, 'real-source-law-written-draft.png') })
  await article.getByRole('region', { name: 'Gerçek yerel model açıklaması' }).screenshot({ path: join(output, 'actual-written-explanation.png') })
  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({ width, height: 1000 })
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1))
  }
  await page.setViewportSize({ width: 390, height: 844 })
  await article.screenshot({ path: join(output, 'real-source-mobile.png') })
  await writeFile(join(output, 'case-evidence.json'), JSON.stringify(detail, null, 2))
  await page.getByRole('combobox', { name: 'Sonucu incelenecek veri seti' }).selectOption('tr_procurement')
  await page.getByPlaceholder('Kaydı veya bulguyu ara').fill('')
  const mapping = page.getByRole('region', { name: 'Kanıtın özgün kayıt bağlantısı' })
  await mapping.waitFor()
  assert((await mapping.innerText()).includes('O1 → orders / o'))
  await mapping.getByText('O1 → orders / o', { exact: true }).click()
  assert((await mapping.innerText()).includes('medical_22f_reason'))
  await mapping.screenshot({ path: join(output, 'original-record-mapping.png') })
  const budget = (await get(`/api/operator/dataset-library/runs/${job.run_id}/datasets/tr_budget/export`)).analysis
  const budgetRow = budget.rows.find((r) => r.status === 'review_candidate')
  assert(budgetRow)
  const facts = budgetRow.findings[0].facts
  const amount = (suffix) => Number(facts.find((f) => f.id.endsWith(suffix)).value.split(' ')[0])
  assert.equal(amount(':F5'), amount(':F4') / 10)
  assert.notEqual(amount(':F5'), amount(':F6'))
  await page.getByRole('combobox', { name: 'Sonucu incelenecek veri seti' }).selectOption('tr_budget')
  await page.getByPlaceholder('Kaydı veya bulguyu ara').fill(budgetRow.case_id)
  await article.getByText('Kaynak kayıt · ' + budgetRow.case_id, { exact: true }).waitFor()
  const budgetPending = page.waitForResponse((r) => r.url().endsWith('/datasets/tr_budget/explain') && r.request().method() === 'POST', { timeout: 300000 })
  await article.getByRole('button', { name: 'Yerel modelle açıkla', exact: true }).click()
  const budgetResponse = await budgetPending, budgetDraft = await budgetResponse.json()
  await writeFile(join(output, 'budget-written-model.json'), JSON.stringify(budgetDraft, null, 2))
  assert.equal(budgetResponse.status(), 200)
  assert.equal(budgetDraft.state, 'accepted', budgetDraft.failure_code)
  assert.equal(budgetDraft.quantitative_restatement_allowed, false)
  for (const d of budgetDraft.draft) for (const key of ['text', 'legal_context', 'missing_information']) assert(!/\p{Nd}/u.test(d[key]))
  await article.getByText(/Bu taslak nitel değerlendirmedir/).waitFor()
  await article.getByRole('region', { name: 'Gerçek yerel model açıklaması' }).screenshot({ path: join(output, 'budget-qualitative-draft.png') })
  assert.deepEqual(errors, []); assert.deepEqual(external, [])
  assert.equal((await get('/api/operator/cases')).total, before.total)
  await writeFile(join(output, 'acceptance.json'), JSON.stringify({ run_id: job.run_id, dataset: 'eu_cartels',
    case_id: row.case_id, source_case: byId.get(row.case_id), process: report.coverage.process,
    analysis_sha256: report.analysis_sha256, explanation_sha256: a.explanation_sha256,
    actual_written_response: true, historical_applicability_verified: false,
    actual_budget_guard: true, budget_explanation_sha256: budgetDraft.explanation_sha256,
    legal_validation: false, semantic_validation: false, errors, external, user_records_created: 0 }, null, 2))
  console.log('Real source events, learned signal, official conditional law, genuine written model response and responsive evidence passed')
} finally { await browser.close() }
