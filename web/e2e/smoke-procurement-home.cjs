// Real published data and Edge; mocked responses only exercise rejected boundaries.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright-core')
const base = (process.argv[2] || 'http://127.0.0.1:8775').replace(/\/$/, '')
async function main() {
  const output = path.resolve(__dirname, '../../output/playwright/procurement-home')
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  const page = await context.newPage(); page.setDefaultTimeout(45000)
  const errors = []; page.on('pageerror', e => errors.push(e.message))
  try {
    const overviewResponse = await context.request.get(`${base}/api/procurement-legal/workspace`)
    assert.equal(overviewResponse.status(), 200); const overview = await overviewResponse.json()
    const current = overview.model_results.find(r => r.version === 'payables_model_v3')
    assert.equal(current.availability, 'verified')
    await page.goto(`${base}/`); await page.getByTestId('procurement-home').waitFor()
    assert.equal(new URL(page.url()).pathname, '/')
    assert.equal(await page.getByTestId('home-model-results').locator('tbody tr').count(), 6)
    for (const s of overview.datasets.model_sources) {
      assert.equal(s.availability, 'report_verified')
      assert.ok((await page.getByTestId(`home-data-${s.id}`).innerText()).includes(s.records.toLocaleString('tr-TR')))
    }
    assert.ok((await page.getByTestId('home-data-bpi').innerText()).includes('251.734'))
    await page.screenshot({ path: path.join(output, 'home-desktop.png'), fullPage: true })
    await page.getByRole('link', { name: 'SynB2B kayıtlarını aç', exact: true }).click()
    const results = page.getByTestId('model-browser-results')
    await results.waitFor(); assert.equal(await page.getByTestId('model-browser-row').count(), 20)
    assert.equal(await page.getByLabel('Model kayıt görünümü', { exact: true }).inputValue(), 'all')
    assert.ok((await results.innerText()).includes('500.000'))
    await page.getByRole('button', { name: 'Sonraki sayfa', exact: true }).click()
    await page.waitForURL(/page=2/); await results.waitFor()
    await page.getByLabel('Sayfaya git', { exact: true }).fill('25000')
    await page.getByRole('button', { name: 'Git', exact: true }).click()
    await page.waitForURL(/page=25000/); await results.waitFor()
    assert.equal(await page.getByRole('button', { name: 'Sonraki sayfa', exact: true }).isDisabled(), true)
    assert.equal(await page.getByTestId('model-browser-row').count(), 20)
    await page.getByLabel('Model veri kaynağı', { exact: true }).selectOption('finrca')
    await results.waitFor(); assert.ok((await results.innerText()).includes('11.250'))
    assert.equal(new URL(page.url()).searchParams.has('page'), false)
    await page.getByLabel('Model kayıt görünümü', { exact: true }).selectOption('without_alarm')
    await results.waitFor(); assert.equal(await page.getByTestId('model-browser-row').count(), 20)
    assert.ok((await page.getByTestId('model-browser-row').first().innerText()).includes('Hedef alarm yok'))
    await page.getByLabel('Kayıt kimliğinde ara', { exact: true }).fill('NO_RECORD_EXISTS_9238')
    await page.getByRole('button', { name: 'Ara', exact: true }).click()
    await page.getByText('Bu filtreyle kayıt bulunamadı. Aramayı veya model sınıfını değiştirin.', { exact: true }).waitFor()
    await page.getByRole('button', { name: 'Filtreleri sıfırla', exact: true }).click(); await results.waitFor()
    await page.getByLabel('Sayfadaki kayıt sayısı', { exact: true }).selectOption('50')
    await results.waitFor(); assert.equal(await page.getByTestId('model-browser-row').count(), 50)
    await page.screenshot({ path: path.join(output, 'model-browser-desktop.png'), fullPage: false })
    await page.getByRole('link', { name: 'İncelemeye aktar', exact: true }).first().click()
    await page.getByText('Modelden aktarılan kayıt', { exact: true }).waitFor()
    await page.getByText('Kurum ve mevzuat kapsamı', { exact: true }).click()
    assert.equal(await page.getByLabel('İşlemin ülke kapsamı', { exact: true }).inputValue(), 'unknown')
    await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).click()
    await page.getByTestId('procurement-results').waitFor()
    // Corrupt legal provenance and cross-source counts must not appear as verified.
    for (const kind of ['legal', 'counts']) {
      const corrupt = structuredClone(overview)
      if (kind === 'legal') corrupt.model_results[0].legal_validation = true
      else corrupt.datasets.model_sources[0].records++
      await page.route('**/api/procurement-legal/workspace', route => route.fulfill({ json: corrupt }))
      await page.goto(`${base}/`); await page.getByText('Veri ve deney özeti doğrulanamadı.', { exact: true }).waitFor()
      assert.equal(await page.getByTestId('procurement-home').count(), 0)
      await page.unroute('**/api/procurement-legal/workspace')
    }
    const real = await context.request.get(`${base}/api/procurement-legal/model-cases?source=synb2b&view=all&limit=20`)
    assert.equal(real.status(), 200); const clean = await real.json()
    for (const kind of ['source', 'answers', 'page']) {
      const corrupt = structuredClone(clean)
      if (kind === 'source') corrupt.source = 'finrca'
      if (kind === 'answers') corrupt.rows[0].actual_class = 'normal'
      if (kind === 'page') corrupt.page = 2
      await page.route('**/api/procurement-legal/model-cases?*', route => route.fulfill({ json: corrupt }))
      await page.goto(`${base}/veri-kaynaklari?source=synb2b&view=all`)
      await page.getByText('Kayıt listesi seçilen kaynak ve filtrelerle eşleşmedi. Listeyi yenileyin.', { exact: true }).waitFor()
      assert.equal(await results.count(), 0)
      await page.unroute('**/api/procurement-legal/model-cases?*')
    }
    await page.setViewportSize({ width: 390, height: 844 })
    await page.goto(`${base}/`); await page.getByTestId('procurement-home').waitFor()
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false)
    await page.screenshot({ path: path.join(output, 'home-mobile.png'), fullPage: true })
    await page.getByRole('link', { name: 'FinRCA kayıtlarını aç', exact: true }).click(); await results.waitFor()
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false)
    await page.screenshot({ path: path.join(output, 'model-browser-mobile.png'), fullPage: false })
    assert.deepEqual(errors, [])
    const summary = { passed: true, real_api: true, browser: 'msedge', published_models: 3, result_rows: 6,
      synb2b_test_records: 500000, finrca_test_cases: 11250, bpi_cases: 251734,
      all_predictions_browsable: true, last_page_25000: true, filters: true, literal_search: true,
      limit_50: true, source_switch_resets_page: true, model_handoff: true,
      invalid_home_provenance_hidden: true, invalid_source_page_answers_hidden: true,
      mobile_width: 390, horizontal_overflow: false, page_errors: errors }
    fs.writeFileSync(path.join(output, 'result.json'), JSON.stringify(summary, null, 2)); console.log(JSON.stringify(summary, null, 2))
  } finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exit(1) })
