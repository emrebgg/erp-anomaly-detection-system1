import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { chromium } from 'playwright'

const base = process.env.BASE, output = resolve(process.env.OUTPUT)
assert(base && process.env.TEST_STORAGE_PATH && !['8780', '8786'].includes(new URL(base).port))
await mkdir(output, { recursive: true })
const get = async (path) => { const r = await fetch(base + path); assert.equal(r.status, 200, path); return r.json() }
const health = await get('/api/operator/health')
assert.equal(resolve(health.storage_path).toLowerCase(), resolve(process.env.TEST_STORAGE_PATH).toLowerCase())
const catalog = await get('/api/operator/dataset-library')
const job = await get('/api/operator/dataset-library/runs/' + catalog.current_run_id)
assert.equal(job.status, 'completed')
const checks = []
for (const r of job.datasets.filter((r) => r.model.labels_used_for_training)) {
  const m = r.evaluation, b = r.model.baseline.evaluation
  assert.equal(r.model.evaluation_labels_used_for_selection, false)
  assert.equal(r.model.source_group_overlap, 0)
  assert.equal(r.model.split_ids_sha256, r.model.baseline.split_ids_sha256)
  for (const v of [m, b]) {
    const near = (actual, expected) => expected == null ? assert.equal(actual, null) : assert(Math.abs(Number(actual) - expected) < 1e-10)
    near(v.precision, v.tp + v.fp ? v.tp / (v.tp + v.fp) : null)
    near(v.recall, v.tp + v.fn ? v.tp / (v.tp + v.fn) : null)
    near(v.f1, 2 * v.tp + v.fp + v.fn ? 2 * v.tp / (2 * v.tp + v.fp + v.fn) : null)
  }
  checks.push({ dataset: r.dataset_id, model: r.model.method, evaluation: m, baseline: b, analysis_sha256: r.analysis_sha256 })
}
assert(checks.length >= 4)
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
const errors = []; page.on('pageerror', (e) => errors.push(e.message))
await page.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
try {
  await page.goto(base + '/veri-kutuphanesi')
  await page.getByRole('combobox', { name: 'Sonucu incelenecek veri seti' }).selectOption('synb2b')
  const quality = page.getByRole('region', { name: 'Ayrı değerlendirme performansı' })
  await quality.waitFor()
  const cells = await quality.getByRole('row').last().getByRole('cell').allTextContents()
  const m = checks.find((c) => c.dataset === 'synb2b').evaluation
  for (const [i, key] of ['precision', 'recall', 'f1', 'average_precision', 'false_positive_rate'].entries()) {
    assert(Math.abs(Number(cells[i].replace('%', '').replaceAll('.', '').replace(',', '.')) - Number(m[key]) * 100) <= .51, key)
  }
  await quality.scrollIntoViewIfNeeded()
  await page.screenshot({ path: join(output, 'quality-screen.png') })
  const pending = page.waitForResponse((r) => r.url().includes('/datasets/synb2b/explain') && r.request().method() === 'POST', { timeout: 180000 })
  await page.getByRole('button', { name: 'Yerel modelle açıkla', exact: true }).click()
  const response = await pending, attempt = await response.json()
  assert.equal(response.status(), 200)
  assert.equal(attempt.state, 'accepted', attempt.failure_code)
  assert(attempt.request && attempt.response && attempt.model_identity.model_digest)
  assert.equal(attempt.analysis_sha256, checks.find((c) => c.dataset === 'synb2b').analysis_sha256)
  await page.getByText('Gerçek model yazdı · kaynak bağları doğrulandı', { exact: true }).waitFor()
  await page.screenshot({ path: join(output, 'supervised-model-screen.png') })
  await writeFile(join(output, 'synb2b-model.json'), JSON.stringify(attempt, null, 2))
  assert.deepEqual(errors, [])
  await writeFile(join(output, 'quality-acceptance.json'), JSON.stringify({ checks, errors, actual_supervised_model_explanation: true }, null, 2))
  console.log('Held-out metrics, same-partition baselines, visible quality table and actual supervised-case local model passed')
} finally { await browser.close() }
