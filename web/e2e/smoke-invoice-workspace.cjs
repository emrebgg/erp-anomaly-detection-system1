// Actual GET-only workspace checks. The separate live form is never submitted here.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')
const args = process.argv.slice(2)
const base = (args.find((arg) => !arg.startsWith('--')) ?? 'http://127.0.0.1:8000').replace(/\/$/, '')
const version = args.find((arg) => arg.startsWith('--version='))?.split('=')[1] ?? 'v3'
const screenshotDir = path.resolve(__dirname, '../../outputs/playwright/invoice-workspace')
async function getJson(endpoint) {
  const response = await fetch(new URL(endpoint, base), { signal: AbortSignal.timeout(120_000) })
  assert.equal(response.status, 200, endpoint)
  return response.json()
}
async function main() {
  const reportPath = `/api/invoice-benchmark/report?version=${version}`
  const report = await getJson(reportPath)
  assert.equal(report.version, version)
  assert.equal(report.replications.length, 5)
  assert.equal(report.replications.reduce((sum, item) => sum + item.rows, 0), 500_000)
  const t2 = await getJson(`/api/invoice-benchmark/cases?version=${version}&topology=T2_invoice_cycling&outcome=tp&page_size=1`)
  assert.ok(t2.total > 0)
  const selected = t2.items[0]
  const missedT2 = await getJson(`/api/invoice-benchmark/cases?version=${version}&topology=T2_invoice_cycling&outcome=fn&page_size=1`)
  const evidence = await getJson(`/api/invoice-benchmark/cases/${encodeURIComponent(selected.transaction_id)}?version=${version}`)
  assert.equal(evidence.event.label, 1)
  assert.equal(evidence.event.outcome, 'tp')
  assert.equal(evidence.pair_reference.causal_earlier, true)
  assert.ok(evidence.pair_reference.age_days > 0)
  assert.equal(evidence.pair_reference.buyer_id, selected.buyer_id)
  assert.equal(evidence.pair_reference.supplier_id, selected.supplier_id)
  if (version === 'v3') {
    assert.equal(report.test_metrics.records, 500_000)
    assert.match(selected.transaction_id, /^202610162[1-5]:TX/)
    assert.equal(evidence.pair_reference.network_seed, selected.network_seed)
    assert.equal(evidence.event.supplier_bank_account, evidence.pair_reference.supplier_bank_account)
    for (const outcome of ['tp', 'fp', 'fn', 'tn']) {
      const cases = await getJson(`/api/invoice-benchmark/cases?version=v3&outcome=${outcome}&page_size=1`)
      assert.equal(cases.total, report.test_metrics[outcome])
    }
  }
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', serviceWorkers: 'block' })
  const diagnostics = { pageErrors: [], nonGetRequests: [], ledgerRequestsOnPrimary: 0 }
  await context.route('**/*', (route) => {
    if (route.request().method() !== 'GET') {
      diagnostics.nonGetRequests.push(route.request().method() + ' ' + route.request().url())
      return route.abort('blockedbyclient')
    }
    return route.continue()
  })
  const page = await context.newPage()
  page.setDefaultTimeout(45_000)
  page.on('pageerror', (error) => diagnostics.pageErrors.push(error.message))
  page.on('request', (request) => { if (new URL(request.url()).pathname === '/api/meta') diagnostics.ledgerRequestsOnPrimary++ })
  const mainNav = page.getByRole('navigation', { name: 'Ana menü', exact: true })
  try {
    await page.goto(`${base}/?version=${version}`, { waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Fatura anomalileri', exact: true }).waitFor()
    await page.getByText('500.000 sentetik işlem', { exact: true }).waitFor()
    assert.equal(await mainNav.getByRole('link').count(), 3)
    assert.equal(await mainNav.getByRole('button', { name: 'Diğer çalışmalar', exact: true }).getAttribute('aria-expanded'), 'false')
    assert.equal(await page.getByRole('button', { name: 'Denetçi adı', exact: true }).count(), 0)
    if (args.includes('--screenshots')) {
      fs.mkdirSync(screenshotDir, { recursive: true })
      await page.screenshot({ path: path.join(screenshotDir, `overview-${version}-desktop.png`) })
    }
    await page.getByRole('link', { name: 'İşlemleri incele', exact: true }).click()
    await page.getByRole('heading', { name: 'İşlem inceleme', exact: true }).waitFor()
    await page.getByRole('combobox', { name: 'Yayıncı senaryosu' }).click()
    await page.getByRole('option', { name: 'T2 · Yakın tutarlı tekrar faturalar', exact: true }).click()
    await page.getByRole('combobox', { name: 'Model sonucu' }).click()
    await page.getByRole('option', { name: 'Doğru alarm · TP', exact: true }).click()
    const row = page.getByRole('row', { name: new RegExp(selected.transaction_id) })
    await row.waitFor()
    await row.getByRole('button').click()
    await page.getByRole('heading', { name: 'Daha önceki benzer fatura · kaynak ilişkisi', exact: true }).waitFor()
    await page.getByRole('combobox', { name: 'Model sonucu' }).click()
    await page.getByRole('option', { name: 'Kaçırılan pozitif · FN', exact: true }).click()
    if (missedT2.total) await page.getByRole('row', { name: /\bFN\b/ }).first().waitFor()
    else await page.getByText('Bu filtrede kayıt yok.', { exact: true }).waitFor()
    await mainNav.getByRole('link', { name: 'Fatura denemesi', exact: true }).click()
    await page.getByRole('heading', { name: 'Fatura denemesi', exact: true }).waitFor()
    await page.getByRole('button', { name: 'Kontrolleri çalıştır', exact: true }).waitFor()
    assert.equal(diagnostics.ledgerRequestsOnPrimary, 0)

    await mainNav.getByRole('button', { name: 'Diğer çalışmalar', exact: true }).click()
    assert.equal(await mainNav.getByRole('link').count(), 20)
    await mainNav.getByRole('link', { name: 'Etiketli faturalar', exact: true }).click()
    await page.getByRole('heading', { name: 'Etiketli fatura deneyi', exact: true }).waitFor()
    await page.getByText('Dondurulmuş test sonucu · history_catboost_d6', { exact: true }).waitFor()
    await mainNav.getByRole('link', { name: 'Sonuçlar', exact: true }).click()
    await page.getByText('500.000 sentetik işlem', { exact: true }).waitFor()
    assert.equal(await mainNav.getByRole('link').count(), 3)
    // Explicit version keeps comparison testing independent of the current deployed default.
    await page.goto(`${base}/?version=${version}`, { waitUntil: 'domcontentloaded' })
    await page.getByText('500.000 sentetik işlem', { exact: true }).waitFor()
    await page.setViewportSize({ width: 390, height: 844 })
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2))
    if (args.includes('--screenshots')) await page.screenshot({ path: path.join(screenshotDir, `overview-${version}-mobile.png`) })
    await page.route('**' + reportPath, (route) => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'controlled workspace report failure' }) }))
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.getByText(/controlled workspace report failure/).waitFor()
    assert.equal(await page.getByText('500.000 sentetik işlem', { exact: true }).count(), 0)
    await page.unroute('**' + reportPath)
    await page.route('**' + reportPath, (route) => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ...report, version: 'wrong' }) }))
    await page.reload({ waitUntil: 'domcontentloaded' })
    await page.getByText('Rapor seçilen model sürümüyle uyuşmuyor.', { exact: true }).waitFor()
    assert.equal(await page.getByText('500.000 sentetik işlem', { exact: true }).count(), 0)
    await page.unroute('**' + reportPath)
    await page.route('**/api/expert-review/mode', (route) => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ review_only: true }) }))
    await page.goto(`${base}/`, { waitUntil: 'domcontentloaded' })
    await page.waitForURL('**/uzman-incelemesi')
    await mainNav.getByRole('link', { name: 'Uzman doğrulaması', exact: true }).waitFor()
    assert.equal(await mainNav.getByRole('link').count(), 1)
    assert.equal(await mainNav.getByRole('button', { name: 'Diğer çalışmalar', exact: true }).count(), 0)
    assert.deepEqual(diagnostics.pageErrors, [])
    assert.deepEqual(diagnostics.nonGetRequests, [])
  } finally { await browser.close() }
  return { ok: true, version, analysis_id: report.analysis_id, simple_navigation: true, archive_access: true,
    source_evidence: true, fresh_test_cases: version === 'v3', mobile_width: 390, version_and_integrity_failure_handling: true, expert_mode_preserved: true, ...diagnostics }
}
main().then((result) => process.stdout.write(JSON.stringify(result) + '\n')).catch((error) => { process.stderr.write(String(error.stack ?? error) + '\n'); process.exitCode = 1 })
