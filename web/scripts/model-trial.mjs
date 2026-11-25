import assert from 'node:assert/strict'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'

const base = process.env.BASE, storage = process.env.TEST_STORAGE_PATH, output = process.env.OUTPUT
assert(base && storage && output && ['127.0.0.1', 'localhost'].includes(new URL(base).hostname))
await mkdir(output, { recursive: true })
const get = async (path) => { const r = await fetch(base + path); assert.equal(r.status, 200, path); return r.json() }
assert.equal(resolve((await get('/api/operator/health')).storage_path).toLowerCase(), resolve(storage).toLowerCase())
const before = await get('/api/operator/dataset-library/performance')
const cases = (await get('/api/operator/cases')).total
const trial = await get('/api/operator/dataset-library/performance/trial')
assert.equal(trial.independent_blind_test, false); assert.equal(trial.live_models_changed, false)
assert.equal(trial.selection_uses_evaluation_labels, false); assert.equal(trial.datasets.length, 5)
let candidateCount = 0
for (const d of trial.datasets) {
  candidateCount += Object.keys(d.candidates).length
  for (const scope of ['baseline', 'expanded']) {
    assert(d.candidates[d.selected[scope]])
    const m = d.evaluation[scope], { tp, fp, fn, tn } = m
    const rates = { accuracy: (tp + tn) / (tp + fp + fn + tn), precision: tp / (tp + fp), recall: tp / (tp + fn), f1: 2 * tp / (2 * tp + fp + fn), balanced_accuracy: (tp / (tp + fn) + tn / (tn + fp)) / 2 }
    for (const [key, value] of Object.entries(rates)) assert(Math.abs(value - Number(m[key])) < 1e-10)
  }
  if (process.env.COMPARE_ACTIVE === '1') {
    const live = before.datasets.find((s) => s.source.id === d.dataset_id)
    assert(live?.metrics)
    for (const k of ['tp', 'fp', 'fn', 'tn']) assert.equal(d.evaluation.baseline[k], live.metrics[k], d.dataset_id + '/' + k)
  }
}
assert.equal(candidateCount, 70)
const browser = await chromium.launch({ channel: 'msedge', headless: true })
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', acceptDownloads: true })
  await context.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
  const page = await context.newPage(), errors = [], posts = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('request', (r) => { if (r.method() === 'POST') posts.push(r.url()) })
  await page.goto(base + '/model-basarimi')
  await page.getByRole('link', { name: 'Yeni modelleri karşılaştır', exact: true }).click()
  assert(page.url().endsWith('#model-deneyi'))
  const region = page.getByRole('region', { name: 'Yeni modellerin geliştirme deneyi' })
  await region.waitFor()
  const table = region.getByRole('table', { name: 'Model geliştirme değerlendirme karşılaştırması' })
  assert.equal(await table.getByRole('row').count(), 6)
  await region.scrollIntoViewIfNeeded(); await page.screenshot({ path: join(output, 'trial-overview.png') })
  for (const d of trial.datasets) {
    const row = table.getByRole('row').filter({ hasText: d.source_name })
    const text = await row.innerText()
    for (const m of Object.values(d.evaluation)) for (const k of ['precision', 'recall', 'f1']) assert(text.includes('%' + (Number(m[k]) * 100).toLocaleString('tr-TR', { maximumFractionDigits: 2 })))
  }
  await region.locator('summary').click()
  assert.equal(await region.getByRole('table').count(), 6)
  for (const d of trial.datasets) assert.equal(await region.getByRole('table', { name: d.source_name + ' deney doğrulama adayları', exact: true }).getByRole('row').count(), Object.keys(d.candidates).length + 1)
  const downloading = page.waitForEvent('download')
  await region.getByRole('button', { name: 'Deney kanıtını indir', exact: true }).click()
  await (await downloading).saveAs(join(output, 'model-trial.json'))
  assert.deepEqual(JSON.parse(await readFile(join(output, 'model-trial.json'), 'utf8')), trial)
  for (const width of [375, 768, 1440, 1920]) {
    await page.setViewportSize({ width, height: 1000 })
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'overflow/' + width)
  }
  await region.locator('summary').click()
  await page.setViewportSize({ width: 375, height: 1000 })
  await region.getByRole('heading', { name: 'Yeni modeller daha iyi sonuç verdi mi?', exact: true }).scrollIntoViewIfNeeded()
  await page.screenshot({ path: join(output, 'trial-mobile.png') })
  await page.route('**/api/operator/dataset-library/performance/trial', (r) => r.fulfill({ status: 503, json: { detail: 'Model deneyi kanıtı doğrulanamadı.' } }))
  await page.reload(); await page.getByText('Model deneyi kanıtı açılamadı', { exact: true }).waitFor()
  assert.equal(await region.count(), 0)
  await page.unroute('**/api/operator/dataset-library/performance/trial')
  await page.reload(); await region.waitFor()
  assert.deepEqual(errors, []); assert.deepEqual(posts, [])
  assert.deepEqual(await get('/api/operator/dataset-library/performance'), before)
  assert.equal((await get('/api/operator/cases')).total, cases)
  await writeFile(join(output, 'acceptance.json'), JSON.stringify({ passed: true, measured_sources: 5, candidate_recipe_fits: candidateCount, independent_rate_checks: 50, live_baseline_compared: process.env.COMPARE_ACTIVE === '1', six_visible_tables: true, download_identical: true, integrity_failure_hides_stale_artifact: true, widths: [375, 768, 1440, 1920], active_reports_and_receipts_unchanged: true, saved_cases_unchanged: true, errors, posts }, null, 2))
  console.log('PASS: frozen trial metrics, all candidates, download, responsive and integrity states')
} finally { await browser.close() }
