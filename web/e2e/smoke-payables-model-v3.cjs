// Actual desktop Edge: immutable results, paired changes and answer-free handoff.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')
const base = (process.argv[2] || 'http://127.0.0.1:8768').replace(/\/$/, '')
const forbidden = new Set(['actual_y', 'actual_type', 'actual_class', 'evaluation', 'failure_type', 'fraud_injected', 'fraud_topology', 'expected_answer', 'expected_resolution', 'causal_edges', 'mutation_log', 'ground_truth', 'scenario_variant'])
function noAnswers(value) {
  if (Array.isArray(value)) return value.forEach(noAnswers)
  if (value && typeof value === 'object') for (const [key, item] of Object.entries(value)) { assert(!forbidden.has(key), key); noAnswers(item) }
}
async function main() {
  const output = path.resolve(__dirname, '../../output/playwright/payables-model-v3')
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', serviceWorkers: 'block' })
  const writes = [], errors = []
  await context.route('**/*', route => {
    if (route.request().method() !== 'GET') { writes.push(route.request().method()); return route.abort() }
    return route.continue()
  })
  const page = await context.newPage()
  page.setDefaultTimeout(60000)
  page.on('pageerror', e => errors.push(e.message))
  try {
    const result = await context.request.get(`${base}/api/payables-model-v3/report`, { timeout: 60000 })
    assert.equal(result.status(), 200)
    const report = await result.json()
    assert.equal(report.version, 'payables_model_v3')
    assert.equal(report.new_fit_count, 6)
    assert.equal(report.unique_reused_models, 12)
    assert.equal(report.unique_test_records, 511250)
    assert.equal(report.system2_used, false)
    assert.equal(report.promoted, false)
    for (const learner of ['catboost', 'hgb']) {
      for (const interval of Object.values(report.feature_ablations[learner])) assert.equal(interval.worlds, 5)
    }
    for (const outcome of ['gained', 'lost', 'gained_type', 'lost_type']) {
      const response = await context.request.get(`${base}/api/payables-model-v3/cases?source=synb2b&outcome=${outcome}&limit=8`, { timeout: 60000 })
      assert.equal(response.status(), 200)
      for (const row of (await response.json()).rows) {
        if (outcome === 'gained') assert(row.alarm && !row.previous_alarm)
        if (outcome === 'lost') assert(!row.alarm && row.previous_alarm)
        if (outcome === 'gained_type') assert(row.predicted_class === row.actual_class && row.previous_class !== row.actual_class)
        if (outcome === 'lost_type') assert(row.predicted_class !== row.actual_class && row.previous_class === row.actual_class)
      }
    }
    const packetMethods = []
    for (const source of ['synb2b', 'finrca']) {
      const listing = await (await context.request.get(`${base}/api/payables-model-v3/cases?source=${source}&outcome=tp&limit=1`, { timeout: 60000 })).json()
      const row = listing.rows[0]
      assert(row)
      const response = await context.request.get(`${base}/api/payables-model-v3/system2-packet/${row.cohort}/${row.case_id}`, { timeout: 60000 })
      assert.equal(response.status(), 200)
      const packet = await response.json()
      noAnswers(packet)
      assert.equal(packet.system2_used, false)
      assert.equal(packet.system1.predicted_class, row.predicted_class)
      assert(packet.numeric_explanation.additivity_error < 1e-7)
      assert.equal(packet.retrieval.complete_required_evidence_verified, false)
      assert(packet.records.length > 0)
      assert.equal(Object.keys(packet.sequence_signals).length, source === 'synb2b' ? 16 : 0)
      packetMethods.push(packet.numeric_explanation.method)
    }
    const loaded = page.waitForResponse(r => r.url().includes('/api/payables-model-v3/cases?source=synb2b&family=all&outcome=alarms'))
    await page.goto(base)
    await page.getByTestId('scoped-model-v3-results').waitFor()
    const firstRows = (await (await loaded).json()).rows
    if (firstRows.length) await page.getByText(firstRows[0].case_id, { exact: true }).first().waitFor()
    assert.equal(await page.getByTestId('scoped-model-v2-results').count(), 0)
    await page.screenshot({ path: path.join(output, 'desktop-synb2b.png') })
    const filterResponse = page.waitForResponse(r => r.url().includes('/api/payables-model-v3/cases?source=synb2b&family=invoice_repeat&outcome=alarms'))
    await page.getByLabel('V3 tahmin edilen aile', { exact: true }).selectOption('invoice_repeat')
    const filtered = (await (await filterResponse).json()).rows
    assert(filtered.every(row => row.predicted_class === 'invoice_repeat'))
    if (filtered.length) {
      await page.getByText(filtered[0].case_id, { exact: true }).first().waitFor()
      await page.getByRole('button', { name: `${filtered[0].case_id} V3 kanıtını aç`, exact: true }).click()
      await page.getByTestId('scoped-model-v3-packet').waitFor()
      await page.getByText('Kaynak kayıtları aç', { exact: true }).click()
      await page.getByText('Modelin sayısal katkıları', { exact: true }).click()
      await page.getByTestId('scoped-model-v3-packet').scrollIntoViewIfNeeded()
      await page.evaluate(() => window.scrollBy(0, -180))
      await page.screenshot({ path: path.join(output, 'desktop-evidence.png') })
      const download = page.waitForEvent('download')
      await page.getByRole('button', { name: 'Kanıt paketini indir', exact: true }).click()
      const downloaded = await download
      const file = path.join(output, 'downloaded-packet.json')
      await downloaded.saveAs(file)
      noAnswers(JSON.parse(fs.readFileSync(file, 'utf8')))
    }
    const changed = page.waitForResponse(r => r.url().includes('/api/payables-model-v3/cases?source=finrca&family=all&outcome=alarms'))
    await page.getByLabel('V3 veri kaynağı', { exact: true }).selectOption('finrca')
    const finRows = (await (await changed).json()).rows
    assert(finRows.length > 0)
    assert(finRows.every(row => row.predicted_class === row.previous_class))
    await page.getByText(finRows[0].case_id, { exact: true }).first().waitFor()
    await page.getByText('Seçilen: Korunan V2 finans modeli', { exact: true }).waitFor()
    await page.evaluate(() => window.scrollTo(0, 0))
    await page.screenshot({ path: path.join(output, 'desktop-finrca.png') })
    const history = page.waitForResponse(r => r.url().endsWith('/api/payables-model-v2/report'))
    await page.getByText('Önceki System 1 deneyi · V2', { exact: true }).click()
    assert.equal((await history).status(), 200)
    await page.getByTestId('scoped-model-v2-results').waitFor()
    await page.route('**/api/payables-model-v3/report', route => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ...report, version: 'untrusted' }) }))
    await page.reload()
    await page.getByText('V3 deney sonucu doğrulanamadı.', { exact: true }).waitFor()
    assert.equal(await page.getByTestId('scoped-model-v3-results').count(), 0)
    assert.equal(writes.length, 0)
    assert.deepEqual(errors, [])
    const validation = { passed: true, actual_edge: true, desktop_width: 1440, mobile_work: false,
      api_writes: writes.length, page_errors: errors, predicted_family_filter: true,
      paired_gain_loss_filters: true, source_switch: true, financial_predictions_unchanged: true,
      historical_v2_available: true, invalid_report_hidden: true, packet_methods: packetMethods,
      system2_packet_contains_no_answers: true, system2_not_executed: true, native_contribution_reconstruction: true }
    fs.writeFileSync(path.join(output, 'validation.json'), JSON.stringify(validation, null, 2))
    console.log(JSON.stringify(validation, null, 2))
  } finally { await browser.close() }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
