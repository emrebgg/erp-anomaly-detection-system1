// Real original BPI scan -> original event evidence -> actual local model -> saved receipt.
import assert from 'node:assert/strict'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'

const base = process.env.BASE, output = resolve(process.env.OUTPUT), storage = process.env.TEST_STORAGE_PATH
assert(base && storage && process.env.OUTPUT)
assert(['localhost', '127.0.0.1'].includes(new URL(base).hostname))
await mkdir(output, { recursive: true })
const get = async (path) => { const r = await fetch(base + path); assert.equal(r.status, 200, path); return r.json() }
assert.equal(resolve((await get('/api/operator/health')).storage_path).toLowerCase(), resolve(storage).toLowerCase())
const before = await get('/api/operator/cases')
let info = await get('/api/operator/dataset-full'), job
if (info.current_job_id) job = await get('/api/operator/dataset-full/' + info.current_job_id)
if (job?.status !== 'completed' && job?.status !== 'running') {
  const r = await fetch(base + '/api/operator/dataset-full/analyze', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' })
  assert.equal(r.status, 202); job = await r.json()
}
const end = Date.now() + 180000
while (job.status === 'running' && Date.now() < end) {
  await new Promise((r) => setTimeout(r, 1500)); job = await get('/api/operator/dataset-full/' + job.job_id)
}
assert.equal(job.status, 'completed')
const result = job.result, candidate = result.rows.find((r) => r.status === 'review_candidate')
assert.deepEqual(result.counts, { cases: 251734, events: 1595923, purchase_documents: 76349, candidates: 79, no_signal: 210125, excluded: 41530, findings: 79 })
assert.equal(result.input_sha256, 'af63bc687fc4152f2123b05c3af7772b37ef3fce2d3f67f812666c9e356baae7')
const source = result.cases.find((c) => c.case_id === candidate.case_id)
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', acceptDownloads: true })
const errors = [], external = []
page.on('pageerror', (e) => errors.push(e.message))
await page.route('**/*', async (route) => {
  const u = route.request().url()
  if (/^https?:/.test(u) && new URL(u).origin !== base) { external.push(u); await route.abort() } else await route.continue()
})
await page.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
try {
  await page.goto(base + '/tam-veri-analizi')
  const section = page.getByRole('region', { name: 'BPI yerel model açıklaması' })
  await section.waitFor()
  assert((await page.locator('body').innerText()).includes(candidate.case_id))
  const waiting = page.waitForResponse((r) => r.url().endsWith('/explain') && r.request().method() === 'POST', { timeout: 360000 })
  await section.getByRole('button', { name: /Model açıklaması yaz|Model açıklamasını yeniden yaz/ }).click()
  const response = await waiting; assert.equal(response.status(), 200)
  const receipt = await response.json()
  await writeFile(join(output, 'actual-model-receipt.json'), JSON.stringify(receipt, null, 2))
  assert.equal(receipt.state, 'accepted', receipt.failure_code)
  assert.equal(receipt.legal_scope, 'scope_abstention'); assert.deepEqual(receipt.legal_sources, [])
  assert.equal(receipt.legal_validation, false); assert.equal(receipt.semantic_validation, false)
  assert.equal(receipt.response.done, true); assert.notEqual(receipt.response.done_reason, 'length')
  assert.equal(receipt.response.model, receipt.request.model)
  assert.equal(receipt.responses.length, receipt.attempt_count)
  const raw = JSON.parse(receipt.response.message.content)
  const events = new Set(source.events.map((e) => e.event_id))
  for (const d of receipt.draft) {
    const actual = raw.drafts.find((r) => r.finding_id === d.finding_id)
    assert.equal(d.text, actual.reasoning); assert.equal(d.legal_context, actual.legal_context); assert.equal(d.missing_information, actual.missing_information)
    assert(d.evidence_ids.length && d.evidence_ids.every((id) => events.has(id)))
    assert(candidate.findings.some((f) => f.id === d.finding_id))
    await section.getByText(d.text, { exact: true }).waitFor()
  }
  const saved = await get(`/api/operator/dataset-full/${job.job_id}/explanations`)
  assert.equal(saved.persistence.state, 'saved')
  assert.deepEqual(saved.attempts.at(-1), receipt)
  const downloadPromise = page.waitForEvent('download')
  await section.getByRole('button', { name: 'Model yanıtlarını indir' }).click()
  const download = await downloadPromise, file = join(output, 'downloaded-model-evidence.json')
  await download.saveAs(file)
  assert.deepEqual(JSON.parse(await readFile(file, 'utf8')).explanations, saved.attempts)
  const widths = []
  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({ width, height: 1000 }); await section.scrollIntoViewIfNeeded()
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `overflow ${width}`)
    widths.push(width)
  }
  await page.screenshot({ path: join(output, 'actual-bpi-written-draft.png') })
  assert.deepEqual(await get('/api/operator/cases'), before)
  assert.deepEqual(errors, []); assert.deepEqual(external, [])
  const summary = { run_id: job.job_id, counts: result.counts, input_sha256: result.input_sha256, engine_sha256: result.engine_sha256, analysis_sha256: result.analysis_sha256, case_id: candidate.case_id, explanation_sha256: receipt.explanation_sha256, actual_generation_posts: receipt.attempt_count, legal_scope: receipt.legal_scope, legal_accuracy_measured: false, widths, errors, external, user_cases_unchanged: true }
  await writeFile(join(output, 'acceptance.json'), JSON.stringify(summary, null, 2))
  await writeFile(join(output, 'full-source-report.json'), JSON.stringify(result, null, 2))
  console.log(JSON.stringify(summary))
} finally { await browser.close() }
