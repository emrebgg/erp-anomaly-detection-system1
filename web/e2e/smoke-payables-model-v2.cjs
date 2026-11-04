// Desktop-only actual Edge validation of V2, error changes and System 2 handoff.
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
  const output = path.resolve(__dirname, '../../output/playwright/payables-model-v2')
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
  page.setDefaultTimeout(60000)
  context.request.setTimeout?.(60000)
  try {
    const response = await context.request.get(`${base}/api/payables-model-v2/report`)
    assert.equal(response.status(), 200)
    const report = await response.json()
    assert.equal(report.version, 'payables_model_v2')
    assert.equal(report.fit_count, 21)
    assert.equal(report.unique_test_records, 511250)
    assert.equal(report.system2_used, false)
    for (const source of ['synb2b', 'finrca']) {
      assert.equal(report.worlds.filter(w => w.kind === source).length, 5)
      assert.equal(report.paired_deltas_vs_v1[source].repeat_typed_recall.worlds, 5)
    }
    for (const outcome of ['gained', 'lost', 'gained_type', 'lost_type']) {
      const result = await context.request.get(`${base}/api/payables-model-v2/cases?source=synb2b&outcome=${outcome}&limit=8`)
      assert.equal(result.status(), 200)
      for (const row of (await result.json()).rows) {
        if (outcome === 'gained') assert(row.alarm && !row.previous_alarm)
        if (outcome === 'lost') assert(!row.alarm && row.previous_alarm)
        if (outcome === 'gained_type') assert(row.predicted_class === row.actual_class && row.previous_class !== row.actual_class)
        if (outcome === 'lost_type') assert(row.predicted_class !== row.actual_class && row.previous_class === row.actual_class)
      }
    }
    const cases = await (await context.request.get(`${base}/api/payables-model-v2/cases?source=finrca&outcome=tp&limit=1`)).json()
    const row = cases.rows[0]
    assert(row)
    const packetResponse = await context.request.get(`${base}/api/payables-model-v2/system2-packet/${row.cohort}/${row.case_id}`, { timeout: 60000 })
    assert.equal(packetResponse.status(), 200)
    const packet = await packetResponse.json()
    noAnswers(packet)
    assert.equal(packet.system1.predicted_class, row.predicted_class)
    assert.equal(packet.system1.selected_profile, report.selected_profile)
    assert.equal(packet.system2_used, false)
    assert(packet.numeric_explanation.additivity_error < 1e-7)
    assert(packet.records.length > 0)
    assert.equal(packet.retrieval.complete_required_evidence_verified, false)
    await page.goto(base)
    await page.getByTestId('scoped-model-v2-results').waitFor()
    await page.getByText('System 1 · kaynak modelleri ve fatura tekrarı', { exact: true }).waitFor()
    const familyResponse = page.waitForResponse(r => r.url().includes('/api/payables-model-v2/cases?source=synb2b&family=invoice_repeat&outcome=alarms'))
    await page.getByLabel('Tahmin edilen aile', { exact: true }).selectOption('invoice_repeat')
    const familyRows = (await (await familyResponse).json()).rows
    assert(familyRows.every(r => r.predicted_class === 'invoice_repeat'))
    if (familyRows.length) await page.getByText(familyRows[0].case_id, { exact: true }).first().waitFor()
    else await page.getByText('Bu filtrede kayıt yok.', { exact: true }).waitFor()
    await page.evaluate(() => window.scrollTo(0, 0))
    await page.screenshot({ path: path.join(output, 'desktop-synb2b.png') })
    const gainedResponse = page.waitForResponse(r => r.url().includes('/api/payables-model-v2/cases?source=synb2b&family=invoice_repeat&outcome=gained_type'))
    await page.getByLabel('V2 inceleme sonucu', { exact: true }).selectOption('gained_type')
    const gainedRows = (await (await gainedResponse).json()).rows
    assert(gainedRows.length > 0)
    assert(gainedRows.every(r => r.predicted_class === r.actual_class && r.previous_class !== r.actual_class))
    await page.getByText(gainedRows[0].case_id, { exact: true }).first().waitFor()
    const switched = page.waitForResponse(r => r.url().includes('/api/payables-model-v2/cases?source=finrca&family=all&outcome=alarms'))
    await page.getByLabel('V2 veri kaynağı', { exact: true }).selectOption('finrca')
    const rows = (await (await switched).json()).rows
    await page.getByText(rows[0].case_id, { exact: true }).first().waitFor()
    await page.getByRole('button', { name: /System 2 paketini aç$/ }).first().click()
    await page.getByTestId('scoped-model-v2-packet').waitFor()
    await page.getByText('Kaynak kayıtları aç', { exact: true }).click()
    await page.getByText('Modelin sayısal katkıları', { exact: true }).click()
    const methodText = report.selected_profile === 'specialist_hgb' ? 'Eğitim medyanından sabit özellik sırasıyla yol katkıları · SHAP değildir; sıraya bağlıdır' : 'Gerçek modelden TreeSHAP katkıları'
    await page.getByText(methodText, { exact: true }).waitFor()
    await page.getByTestId('scoped-model-v2-packet').scrollIntoViewIfNeeded()
    await page.screenshot({ path: path.join(output, 'desktop-evidence.png') })
    await page.getByRole('button', { name: 'Paketi kapat', exact: true }).click()
    await page.evaluate(() => window.scrollTo(0, 0))
    await page.screenshot({ path: path.join(output, 'desktop-finrca.png') })
    await page.route('**/api/payables-model-v2/report', route => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ...report, version: 'wrong' }) }))
    await page.goto(base)
    await page.getByText('System 1 V2 raporu doğrulanamadı.', { exact: true }).waitFor()
    assert.equal(await page.getByTestId('scoped-model-v2-results').count(), 0)
    assert.deepEqual(writes, [])
    assert.deepEqual(errors, [])
    const result = { actual_edge: true, desktop_width: 1440, mobile_work: false, predicted_family_filter: true, paired_gain_loss_filters: true, corrected_family_filter_in_ui: true,
      source_switch: true, native_contribution_reconstruction: true, method: packet.numeric_explanation.method,
      system2_packet_contains_no_answers: true, system2_not_executed: true, invalid_report_hidden: true, api_writes: 0, page_errors: errors }
    fs.writeFileSync(path.join(output, 'verification.json'), JSON.stringify(result, null, 2))
    console.log(JSON.stringify(result))
  } finally { await browser.close() }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
