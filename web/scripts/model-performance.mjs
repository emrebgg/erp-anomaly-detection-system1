// Real frozen reports -> independent rate calculation -> visible UI and original records.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'

const base = process.env.BASE, storage = process.env.TEST_STORAGE_PATH, output = process.env.OUTPUT
assert(base && storage && output && ['127.0.0.1', 'localhost'].includes(new URL(base).hostname))
await mkdir(output, { recursive: true })
const get = async (path) => { const r = await fetch(base + path); assert.equal(r.status, 200, path); return r.json() }
assert.equal(resolve((await get('/api/operator/health')).storage_path).toLowerCase(), resolve(storage).toLowerCase())
const before = (await get('/api/operator/cases')).total
const view = await get('/api/operator/dataset-library/performance')
assert.equal(view.state, 'completed'); assert.equal(view.datasets.length, 19)
assert.equal(view.semantic_accuracy, null); assert.equal(view.legal_accuracy, null)
const measured = view.datasets.filter((d) => d.measurement_state === 'measured')
assert.equal(measured.length, Number(process.env.EXPECTED_MEASURED ?? 7))
const fullInfo = await get('/api/operator/dataset-full')
const fullJob = fullInfo.current_job_id ? await get('/api/operator/dataset-full/' + fullInfo.current_job_id) : null
const canonical = (v) => Array.isArray(v) ? '[' + v.map(canonical).join(',') + ']'
  : v && typeof v === 'object' ? '{' + Object.keys(v).sort().map((k) => JSON.stringify(k) + ':' + canonical(v[k])).join(',') + '}' : JSON.stringify(v)
const checks = [], analyses = {}
for (const d of measured) {
  const prefix = `/api/operator/dataset-library/runs/${view.run_id}/datasets/${d.source.id}`
  const exported = await get(prefix + '/export')
  const report = exported.analysis; analyses[d.source.id] = report
  assert.equal(d.llm.calls, exported.explanations.reduce((n, a) => n + a.attempt_count, 0))
  assert.equal(d.llm.accepted, exported.explanations.filter((a) => a.state === 'accepted').length)
  assert.equal(d.llm.semantic_accuracy, null); assert.equal(d.llm.legal_accuracy, null)
  assert.equal(d.analysis_sha256, report.analysis_sha256)
  const { analysis_sha256, ...body } = report
  assert.equal(createHash('sha256').update(canonical(body)).digest('hex'), analysis_sha256)
  const { tp, fp, tn, fn } = report.evaluation, p = tp + fn, n = tn + fp
  const rates = { accuracy: (tp + tn) / (p + n), precision: tp / (tp + fp), recall: tp / p,
    balanced_accuracy: (tp / p + tn / n) / 2, f1: 2 * tp / (2 * tp + fp + fn),
    false_positive_rate: fp / n, false_negative_rate: fn / p, no_alarm_accuracy: n / (p + n) }
  for (const [key, value] of Object.entries(rates)) {
    if (Number.isNaN(value)) assert.equal(d.metrics[key], null)
    else assert(Math.abs(Number(d.metrics[key]) - value) < 1e-10, d.source.id + '/' + key)
  }
  for (const outcome of ['tp', 'fp', 'tn', 'fn']) {
    const result = await get('/api/operator/dataset-library/performance/cases?' + new URLSearchParams({ run_id: view.run_id, dataset: d.source.id, outcome }))
    assert.equal(result.total, report.evaluation[outcome]); assert.equal(result.labels_used_to_change_predictions, false)
    for (const r of result.rows) {
      assert.equal(r.outcome, outcome)
      assert.equal(r.label, outcome === 'tp' || outcome === 'fn')
      assert.equal(r.predicted, outcome === 'tp' || outcome === 'fp')
    }
  }
  checks.push({ dataset: d.source.id, counts_and_rates_verified: true, outcomes_verified: 4, analysis_sha256 })
}
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', timezoneId: 'Europe/Istanbul', acceptDownloads: true })
await context.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
const page = await context.newPage(), errors = [], posts = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('request', (r) => { if (r.method() === 'POST') posts.push(r.url()) })
const table = page.getByRole('table', { name: 'Veri seti bazında model başarımı' })
const article = page.getByRole('article', { name: 'Seçili kaynağın başarım ayrıntısı' })
try {
  await page.goto(base + '/arastirma')
  await page.locator('main').getByRole('link', { name: 'Model başarımını gör', exact: true }).click()
  await page.getByRole('heading', { name: 'Model başarımı', exact: true }).waitFor()
  await table.waitFor(); assert.equal(await table.getByRole('row').count(), measured.length + 1)
  await page.screenshot({ path: join(output, '01-performance-overview.png') })
  const syn = measured.find((d) => d.source.id === 'synb2b') ?? measured[0]
  await table.getByRole('button', { name: syn.source.name, exact: true }).click()
  await article.getByRole('heading', { name: syn.source.name, exact: true }).waitFor()
  const metricCards = article.getByRole('region', { name: 'Seçili modelin değerlendirme oranları' })
  for (const key of ['precision', 'recall', 'accuracy', 'balanced_accuracy']) {
    const expected = '%' + Number(Number(syn.metrics[key]) * 100).toLocaleString('tr-TR', { maximumFractionDigits: 2 })
    assert((await metricCards.innerText()).includes(expected), key)
  }
  const cases = article.getByRole('region', { name: 'Etiket ve model kararının kayıtları' })
  await cases.getByRole('link', { name: 'Kaydı aç', exact: true }).first().waitFor()
  const href = await cases.getByRole('link', { name: 'Kaydı aç', exact: true }).first().getAttribute('href')
  const id = new URL(href, base).searchParams.get('kayit')
  await cases.getByRole('link', { name: 'Kaydı aç', exact: true }).first().click()
  await page.getByRole('article', { name: 'Veri kütüphanesi kayıt kanıtı' }).getByText('Kaynak kayıt · ' + id, { exact: true }).waitFor()
  const detail = await get(`/api/operator/dataset-library/runs/${view.run_id}/datasets/${syn.source.id}/case?case_id=` + encodeURIComponent(id))
  assert.equal(detail.row.model_scored, true)
  if (syn.metrics.fn) assert.equal(detail.row.findings.filter((f) => f.origin === 'machine_learning').length, 0)
  await page.goto(base + '/model-basarimi?kaynak=' + syn.source.id)
  await article.getByRole('heading', { name: syn.source.name, exact: true }).waitFor()
  await article.locator('summary').filter({ hasText: 'Denenen modeller' }).click()
  const candidates = article.getByRole('table', { name: 'Doğrulama bölümündeki model adayları' })
  assert.equal(await candidates.getByRole('row').count(), Object.keys(syn.model.candidates).length + 1)
  const stages = article.getByRole('region', { name: 'Başlık kapsamındaki adımların ölçüm durumu' })
  assert.equal(await stages.getByRole('heading', { level: 4 }).count(), 6)
  for (const model of syn.llm.models) assert((await stages.innerText()).includes(model))
  if (syn.llm.calls) assert((await stages.innerText()).includes(`${syn.llm.calls} çağrı denemesi`))
  const bpi = page.getByRole('region', { name: 'Tam BPI taramasının ölçüm durumu' })
  if (fullJob?.status === 'completed') {
    for (const k of ['cases', 'events', 'candidates']) assert((await bpi.innerText()).includes(fullJob.result.counts[k].toLocaleString('tr-TR')))
  }
  assert((await bpi.innerText()).includes('Aday sayısı doğruluk oranı değildir.'))
  await article.getByRole('region', { name: 'Karar karşılaştırması' }).scrollIntoViewIfNeeded()
  await page.screenshot({ path: join(output, '02-confusion-and-records.png') })
  for (const [label, file] of [['JSON', 'performance.json'], ['CSV', 'performance.csv']]) {
    const downloading = page.waitForEvent('download')
    await page.getByRole('button', { name: label, exact: true }).click()
    await (await downloading).saveAs(join(output, file))
  }
  assert.equal(JSON.parse(await readFile(join(output, 'performance.json'), 'utf8')).run_id, view.run_id)
  const csv = await readFile(join(output, 'performance.csv'), 'utf8')
  assert(csv.includes('Genel doğruluk (%)'))
  assert(csv.includes((Number(syn.metrics.accuracy) * 100).toLocaleString('tr-TR', { maximumFractionDigits: 6, useGrouping: false })))
  await page.getByRole('button', { name: 'Tüm 19 kaynağı göster', exact: true }).click()
  assert.equal(await table.getByRole('row').count(), 20)
  assert.equal(await table.getByText(/Ölçülmedi ·/).count(), 19 - measured.length)
  const erp = measured.find((d) => d.source.id === 'erpsim')
  if (erp) {
    await table.getByRole('button', { name: erp.source.name, exact: true }).click()
    await article.getByText('Değerlendirme desteği sınırlı', { exact: true }).waitFor()
    assert(Number(erp.metrics.positive_support) < 20, 'Limited-support warning must match the rare positive class')
  }
  for (const width of [375, 768, 1440, 1920]) {
    await page.setViewportSize({ width, height: 1000 })
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'overflow/' + width)
  }
  await page.setViewportSize({ width: 375, height: 1000 })
  await page.getByRole('heading', { name: 'Model başarımı', exact: true }).scrollIntoViewIfNeeded()
  await page.screenshot({ path: join(output, '03-mobile.png') })
  await page.setViewportSize({ width: 1440, height: 1000 })
  // A real stale-engine response must hide cached ratios.
  await page.route('**/api/operator/dataset-library/performance', (route) => route.fulfill({ status: 409, contentType: 'application/json', body: JSON.stringify({ detail: 'Analiz motoru değişti.' }) }))
  await page.getByRole('button', { name: 'Yenile', exact: true }).click()
  await page.getByText('Başarım sonuçları gösterilemedi', { exact: true }).waitFor()
  assert.equal(await table.count(), 0)
  await page.unroute('**/api/operator/dataset-library/performance')
  await page.reload(); await table.waitFor()
  const empty = structuredClone(view)
  empty.state = 'not_run'; empty.run_id = null
  for (const d of empty.datasets) { d.metrics = d.baseline = null; d.model = {}; d.coverage = {}; d.measurement_state = 'not_analyzed'; d.reason = 'Bu kaynak için tamamlanmış analiz yok.' }
  await page.route('**/api/operator/dataset-library/performance', (route) => route.fulfill({ json: empty }))
  await page.reload()
  await page.getByText('Tamamlanmış çoklu analiz yok', { exact: true }).waitFor()
  assert.equal(await page.getByRole('region', { name: 'Seçili modelin değerlendirme oranları' }).count(), 0)
  await page.unroute('**/api/operator/dataset-library/performance')
  await page.reload(); await table.waitFor()
  const running = structuredClone(empty)
  running.state = 'running'; running.processed = 123; running.total = 456
  await page.route('**/api/operator/dataset-library/performance', (route) => route.fulfill({ json: running }))
  await page.reload()
  await page.getByText('Analiz sürüyor', { exact: true }).waitFor()
  assert.equal(await page.getByRole('region', { name: 'Seçili modelin değerlendirme oranları' }).count(), 0)
  await page.unroute('**/api/operator/dataset-library/performance')
  await page.reload(); await table.waitFor()
  assert.deepEqual(errors, []); assert.deepEqual(posts, [])
  for (const d of measured) assert.equal((await get(`/api/operator/dataset-library/runs/${view.run_id}/datasets/${d.source.id}/export`)).analysis.analysis_sha256, analyses[d.source.id].analysis_sha256)
  const identity = (v) => v.datasets.map((d) => [d.source.id, d.analysis_sha256, d.llm])
  assert.deepEqual(identity(await get('/api/operator/dataset-library/performance')), identity(view))
  assert.equal((await get('/api/operator/cases')).total, before)
  await writeFile(join(output, 'acceptance.json'), JSON.stringify({ run_id: view.run_id, checks, all_sources: 19, widths: [375, 768, 1440, 1920], source_record_deep_link: id, validation_candidates_separate: true, six_stages_and_actual_llm_visible: true, csv_turkish_decimals_verified: true, stale_empty_running_states_passed: true, unchanged_analysis_hashes: true, model_and_analysis_posts: posts, errors, saved_cases_unchanged: true }, null, 2))
  console.log('PASS: real performance, error records, candidate comparison, exports and responsive states')
} finally { await browser.close() }
