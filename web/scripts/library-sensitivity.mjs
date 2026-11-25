import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { chromium } from 'playwright'

const base = process.env.BASE, storage = process.env.TEST_STORAGE_PATH, output = process.env.OUTPUT
assert(base && storage && output)
assert(['127.0.0.1', 'localhost'].includes(new URL(base).hostname))
await mkdir(output, { recursive: true })
const get = async (path) => { const r = await fetch(base + path); assert.equal(r.status, 200, path); return r.json() }
assert.equal(resolve((await get('/api/operator/health')).storage_path).toLowerCase(), resolve(storage).toLowerCase())
const catalog = await get('/api/operator/dataset-library')
if (process.env.REQUIRE_RESTORED === '1') assert.equal(catalog.persistence.state, 'restored')
const prefix = '/api/operator/dataset-library/runs/' + catalog.current_run_id
const job = await get(prefix)
assert.equal(job.status, 'completed')
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
const errors = [], checks = [], modelCalls = [], external = [], generationRequests = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('request', (r) => { if (r.method() === 'POST' && r.url().endsWith('/explain')) generationRequests.push(r.url()) })
await page.route('**/*', async (route) => {
  const address = route.request().url()
  if (/^https?:/.test(address) && new URL(address).origin !== new URL(base).origin) {
    external.push(address); await route.abort()
  } else await route.continue()
})
await page.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
try {
  await page.goto(base + '/veri-kutuphanesi')
  for (const summary of job.datasets.filter((d) => d.model.labels_used_for_training)) {
    const dataset = summary.dataset_id, path = prefix + '/datasets/' + dataset
    const report = (await get(path + '/export')).analysis
    const row = report.rows.find((r) => r.findings.some((f) => f.local_sensitivity?.fields.length))
    assert(row, dataset)
    await page.getByRole('combobox', { name: 'Sonucu incelenecek veri seti' }).selectOption(dataset)
    await page.getByPlaceholder('Kaydı veya bulguyu ara').fill(row.case_id)
    const record = page.getByRole('group', { name: 'Kütüphane analiz kayıtları' }).getByRole('button').filter({ has: page.getByText(row.case_id, { exact: true }) })
    await record.click()
    const article = page.getByRole('article', { name: 'Veri kütüphanesi kayıt kanıtı' })
    await article.getByText('Kaynak kayıt · ' + row.case_id, { exact: true }).waitFor()
    const panel = article.getByRole('region', { name: 'Model alan duyarlılığı' })
    await panel.getByRole('heading', { name: 'Model hangi alanlara duyarlı?' }).waitFor()
    const detail = await get(path + '/case?case_id=' + encodeURIComponent(row.case_id))
    assert.deepEqual(detail.row, row)
    if (process.env.REQUIRE_SAVED === '1' && ['synb2b', 'eu_cartels'].includes(dataset)) {
      assert.equal(detail.explanation?.state, 'accepted')
      assert.equal(detail.explanation_current, true)
      assert.equal(detail.explanation.analysis_sha256, report.analysis_sha256)
      modelCalls.push({ dataset, reused: true, explanation_sha256: detail.explanation.explanation_sha256 })
    }
    const fields = row.findings.find((f) => f.local_sensitivity)?.local_sensitivity.fields
    assert.equal(await panel.getByText('Öğrenme referansı', { exact: true }).count(), fields.length)
    await panel.scrollIntoViewIfNeeded()
    await page.screenshot({ path: join(output, dataset + '-sensitivity.png') })
    for (const width of [375, 768, 1440, 1920]) {
      await page.setViewportSize({ width, height: 1000 })
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), dataset + '/' + width)
    }
    await page.setViewportSize({ width: 1440, height: 1000 })
    if (process.env.GENERATE === '1' && ['synb2b', 'eu_cartels'].includes(dataset)) {
      const pending = page.waitForResponse((r) => r.url().endsWith('/datasets/' + dataset + '/explain') && r.request().method() === 'POST', { timeout: 300000 })
      await page.getByRole('button', { name: 'Yerel modelle açıkla', exact: true }).click()
      const response = await pending, receipt = await response.json()
      await writeFile(join(output, dataset + '-actual-model.json'), JSON.stringify(receipt, null, 2))
      assert.equal(response.status(), 200); assert.equal(receipt.state, 'accepted', receipt.failure_code)
      assert.equal(receipt.analysis_sha256, report.analysis_sha256)
      assert.equal(receipt.semantic_validation, false); assert.equal(receipt.legal_validation, false)
      const request = JSON.parse(receipt.request.messages[1].content)
      assert(request.findings.some((f) => f.local_sensitivity?.fields.length))
      assert(receipt.request.messages[0].content.includes('bağımlı alanlar sabit'))
      const raw = JSON.parse(receipt.response.message.content).drafts
      for (const draft of receipt.draft) assert.equal(draft.text, raw.find((r) => r.finding_id === draft.finding_id).reasoning)
      await article.getByText('Gerçek model yazdı · kaynak bağları doğrulandı', { exact: true }).waitFor()
      modelCalls.push({ dataset, case_id: row.case_id, explanation_sha256: receipt.explanation_sha256, attempts: receipt.attempt_count })
    }
    checks.push({ dataset, case_id: row.case_id, fields: fields.length, widths: [375, 768, 1440, 1920], analysis_sha256: report.analysis_sha256 })
    console.log(dataset + ': measured response visible')
  }
  assert.deepEqual(errors, []); assert.deepEqual(external, [])
  if (process.env.GENERATE !== '1') assert.deepEqual(generationRequests, [])
  await writeFile(join(output, 'browser-acceptance.json'), JSON.stringify({ run_id: job.run_id, checks, modelCalls, generationRequests, errors, external }, null, 2))
} finally { await browser.close() }
