// GET-only evaluation of the pinned publisher-labelled SAP simulation.
const { chromium } = require('playwright-core')
const base = process.argv[2] ?? 'http://127.0.0.1:8000'

async function json(path) {
  const response = await fetch(base + path)
  if (!response.ok) throw new Error(`${path}: ${response.status} ${await response.text()}`)
  return response.json()
}

async function main() {
  const report = await json('/api/labeled-erp/report')
  if (report.evaluation_kind !== 'external_publisher_labels_synthetic_sap' || report.real_company_precision !== null || report.real_company_recall !== null) {
    throw new Error('Simulation labels must not claim real-company accuracy')
  }
  const diagnostics = await json('/api/labeled-erp/diagnostics')
  if (diagnostics.parent_analysis_id !== report.analysis_id) throw new Error('Diagnostics parent study mismatch')
  for (const table of report.tables) {
    const metrics = table.model_metrics[table.selected_model]
    if (metrics.tp + metrics.fn !== table.test_positives || metrics.tp + metrics.fp + metrics.fn + metrics.tn !== table.test_rows) {
      throw new Error('Incomplete labelled test denominator')
    }
    const diagnostic = diagnostics.tables.find(item => item.table === table.table)
    if (!diagnostic || diagnostic.false_positive_rows !== metrics.fp || diagnostic.false_negative_rows !== metrics.fn) {
      throw new Error('Post-test error counts differ from frozen decisions')
    }
    for (const outcome of ['tp', 'fp', 'fn', 'tn']) {
      const rows = await json(`/api/labeled-erp/examples?table=${table.table}&outcome=${outcome}&page_size=2`)
      if (rows.total !== metrics[outcome]) throw new Error(`Outcome ${outcome} count differs`)
      if (!rows.items.length) continue
      const row = rows.items[0]
      const evidence = await json(`/api/labeled-erp/evidence/${table.table}/${encodeURIComponent(row.row_id)}`)
      if (evidence.truth.label !== row.label || evidence.prediction.predicted !== row.predicted || evidence.prediction.score !== row.score) {
        throw new Error('Source-label/prediction evidence mismatch')
      }
      if (Object.keys(evidence.features).some(key => /fraud|label|prozess|^_/.test(key.toLowerCase()))) {
        throw new Error('Label/template field leaks into features')
      }
    }
  }
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  const errors = [], writes = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('request', request => { if (!['GET', 'HEAD'].includes(request.method())) writes.push(request.method() + ' ' + request.url()) })
  try {
    await page.goto(base + '/etiketli-erp', { waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Etiketli SAP deneyi', exact: true }).waitFor({ timeout: 60000 })
    await page.getByText('Özellik örtüşmesi denetimi', { exact: true }).first().waitFor({ timeout: 60000 })
    await page.getByText('Aynı özellik vektöründe zıt etiketler', { exact: true }).first().waitFor({ timeout: 30000 })
    await page.screenshot({ path: '../outputs/browser_smoke_labeled_overview.png' })
    await page.getByRole('combobox', { name: 'Sonuç türü' }).click()
    await page.getByRole('option', { name: 'Bulunan pozitifler (TP)', exact: true }).click()
    const row = (await json('/api/labeled-erp/examples?table=accounting&outcome=tp&page_size=1')).items[0]
    if (!row) throw new Error('No accounting true positive for source evidence demonstration')
    await page.getByRole('button', { name: row.row_id, exact: true }).click()
    await page.getByText('Model özellikleri', { exact: true }).waitFor({ timeout: 30000 })
    await page.getByText('Kaynak satırın ham alanları', { exact: true }).click()
    await page.getByText('Fraud (2. Label)', { exact: true }).waitFor()
    await page.screenshot({ path: '../outputs/browser_smoke_labeled_sap.png', fullPage: true })
    await page.getByRole('combobox', { name: 'SAP tablosu' }).click()
    await page.getByRole('option', { name: 'Değişiklik · CDHDR/CDPOS', exact: true }).click()
    const changes = (await json('/api/labeled-erp/examples?table=changes&outcome=tp&page_size=1')).items[0]
    if (changes) {
      await page.getByRole('button', { name: changes.row_id, exact: true }).click()
      await page.getByText('Model özellikleri', { exact: true }).waitFor({ timeout: 30000 })
    }
    await page.setViewportSize({ width: 390, height: 844 })
    await page.goto(base + '/etiketli-erp', { waitUntil: 'domcontentloaded' })
    await page.getByText('Özellik örtüşmesi denetimi', { exact: true }).first().waitFor({ timeout: 30000 })
    await page.getByText('Aynı özellik vektöründe zıt etiketler', { exact: true }).last().waitFor({ timeout: 30000 })
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2)
    if (overflow) throw new Error('Mobile page overflows horizontally')
    await page.screenshot({ path: '../outputs/browser_smoke_labeled_mobile.png' })
    if (errors.length || writes.length) throw new Error(`Page errors ${errors.join('; ')}; writes ${writes.join('; ')}`)
    console.log('Labelled SAP smoke passed: all held-out confusion counts, row truth/evidence, both tables, GET-only UI')
  } finally {
    await browser.close()
  }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
