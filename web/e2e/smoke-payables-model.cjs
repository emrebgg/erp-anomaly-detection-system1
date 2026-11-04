// Actual local System 1 predictions, native evidence and a label-free System 2 packet.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')
const base = (process.argv[2] || 'http://127.0.0.1:8768').replace(/\/$/, '')
const forbidden = new Set(['actual_y', 'actual_type', 'actual_class', 'evaluation', 'failure_type', 'fraud_injected', 'fraud_topology', 'expected_answer', 'expected_resolution', 'causal_edges', 'mutation_log', 'ground_truth', 'scenario_variant'])
function noAnswers(value) {
  if (Array.isArray(value)) return value.forEach(noAnswers)
  if (value && typeof value === 'object') {
    for (const [key, item] of Object.entries(value)) { assert.equal(forbidden.has(key), false, key); noAnswers(item) }
  }
}

async function main() {
  const output = path.resolve(__dirname, '../../output/playwright/payables-model')
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', serviceWorkers: 'block' })
  const writes = [], errors = []
  await context.route('**/*', route => {
    if (route.request().method() !== 'GET') { writes.push(route.request().method()); return route.abort() }
    return route.continue()
  })
  const page = await context.newPage()
  page.on('pageerror', error => errors.push(error.message))
  page.setDefaultTimeout(90000)
  try {
    const response = await context.request.get(`${base}/api/payables-model/report`)
    assert.equal(response.status(), 200)
    const report = await response.json()
    assert.equal(report.version, 'payables_model_v1')
    assert.equal(report.model_predicts_family, true)
    assert.equal(report.system2_used, false)
    assert.equal(report.fit_count, 9)
    assert.equal(report.unique_test_records, 204500)
    const casesResponse = await context.request.get(`${base}/api/payables-model/cases?source=finrca&outcome=tp&limit=1`)
    assert.equal(casesResponse.status(), 200)
    const row = (await casesResponse.json()).rows[0]
    assert(row && row.alarm)
    const url = `${base}/api/payables-model/system2-packet/${row.cohort}/${row.case_id}`
    const packetResponse = await context.request.get(url, { timeout: 90000 })
    assert.equal(packetResponse.status(), 200)
    const packet = await packetResponse.json()
    noAnswers(packet)
    assert.equal(packet.system1.predicted_class, row.predicted_class)
    assert.equal(packet.system2_used, false)
    assert(packet.records.length > 0)
    assert(packet.numeric_explanation.additivity_error < 1e-7)
    assert.equal(packet.retrieval.complete_required_evidence_verified, false)
    await page.goto(base)
    await page.getByTestId('scoped-model-results').waitFor()
    await page.getByText('System 1 · kapsama özel yeni model', { exact: true }).waitFor()
    const source = page.getByLabel('Yeni model veri kaynağı', { exact: true })
    await source.selectOption('finrca')
    await page.getByRole('button', { name: /System 2 paketini aç$/ }).first().waitFor()
    await page.getByRole('button', { name: /System 2 paketini aç$/ }).first().click()
    await page.getByTestId('scoped-model-packet').waitFor()
    await page.getByText('Kaynak kayıtları aç', { exact: true }).click()
    await page.getByTestId('scoped-model-packet').locator('pre').first().waitFor()
    await page.getByRole('button', { name: 'Paketi kapat', exact: true }).click()
    const familyResponse = page.waitForResponse(r => r.url().includes('/api/payables-model/cases?source=finrca&family=invoice_repeat&outcome=alarms'))
    await page.getByLabel('Tahmin edilen aile', { exact: true }).selectOption('invoice_repeat')
    const familyRows = (await (await familyResponse).json()).rows
    assert(familyRows.length > 0)
    assert(familyRows.every(r => r.predicted_class === 'invoice_repeat'))
    await page.getByText(familyRows[0].case_id, { exact: true }).waitFor()
    await page.evaluate(() => window.scrollTo(0, 0))
    await page.screenshot({ path: path.join(output, 'desktop.png') })
    await page.setViewportSize({ width: 390, height: 844 })
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true)
    const sourceResponse = page.waitForResponse(r => r.url().includes('/api/payables-model/cases?source=synb2b&family=all&outcome=alarms'))
    await source.selectOption('synb2b')
    await sourceResponse
    await page.getByText('Ölçülmedi', { exact: true }).first().waitFor()
    const missedResponse = page.waitForResponse(r => r.url().includes('/api/payables-model/cases?source=synb2b&family=all&outcome=fn'))
    await page.getByLabel('Yeni model inceleme sonucu', { exact: true }).selectOption('fn')
    const missedRows = (await (await missedResponse).json()).rows
    assert(missedRows.length > 0)
    assert(missedRows.every(r => !r.alarm && ['invoice_repeat', 'account_matching'].includes(r.actual_class)))
    await page.getByText(missedRows[0].case_id, { exact: true }).waitFor()
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true)
    await page.evaluate(() => window.scrollTo(0, 0))
    await page.screenshot({ path: path.join(output, 'mobile.png'), fullPage: true })
    await page.goto(`${base}/mevzuat`)
    await page.getByText(/Gerçek veri veya uzman erişimi bu sentetik araştırmanın önkoşulu değildir/).waitFor()
    await page.route('**/api/payables-model/report', route => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ...report, version: 'wrong' }) }))
    await page.goto(base)
    await page.getByText('Kapsama özel yeni model raporu doğrulanamadı.', { exact: true }).waitFor()
    assert.equal(await page.getByTestId('scoped-model-results').count(), 0)
    assert.deepEqual(writes, [])
    assert.deepEqual(errors, [])
    const result = { actual_edge: true, desktop: true, mobile_width: 390, mobile_overflow: false,
      predicted_family_filter: true, false_negative_filter: true, source_switch: true, native_multiclass_shap_verified: true,
      system2_packet_contains_no_answers: true, system2_not_executed: true,
      invalid_report_hidden: true, api_writes: 0, page_errors: errors }
    fs.writeFileSync(path.join(output, 'verification.json'), JSON.stringify(result, null, 2))
    console.log(JSON.stringify(result))
  } finally { await browser.close() }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
