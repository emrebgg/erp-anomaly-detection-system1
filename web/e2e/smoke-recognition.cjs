// Read-only real-artifact check: known controlled failures and actual source facts.
const { chromium } = require('playwright-core')
const base = process.argv[2] ?? 'http://127.0.0.1:8000'

async function json(path) {
  const response = await fetch(base + path)
  if (!response.ok) throw new Error(`${path}: ${response.status} ${await response.text()}`)
  return response.json()
}

async function main() {
  const sales = await json('/api/sales-real/recognition-report')
  const procurement = await json('/api/real-data/recognition-report')
  for (const report of [sales, procurement]) {
    if (report.real_precision !== null || report.real_recall !== null || report.evaluation_kind !== 'controlled_record_interventions') throw new Error('Real/controlled provenance merged')
  }
  const queue = await json('/api/real-data/recognition-source-findings?status=observed_deviation&page_size=20')
  if (queue.total !== 16 || !queue.items.length) throw new Error('Verified observed-source queue changed')
  const caseId = queue.items[0].case_id
  const evidence = await json(`/api/real-data/cases/${encodeURIComponent(caseId)}/recognition`)
  if (!evidence.events.length || evidence.events_truncated || evidence.evaluation_context.trace_complete !== false || !evidence.findings.some((f) => f.evidence_status === 'observed_deviation')) throw new Error('Source finding has no complete trace evidence')
  const examples = await json('/api/sales-real/recognition-examples')
  const injected = examples.items.find((item) => item.label_kind === 'controlled_injected_deviation')
  const paired = examples.items.find((item) => item.label_kind === 'unchanged_source')
  if (!injected || !paired) throw new Error('Controlled and unchanged examples missing')
  const bad = await json(`/api/sales-real/recognition-examples/${injected.example_id}`)
  const clean = await json(`/api/sales-real/recognition-examples/${paired.example_id}`)
  if (!bad.findings.some((f) => f.evidence_status === 'observed_deviation') || clean.findings.length) throw new Error('Defined constraint recognition failed')
  const notFound = await fetch(base + '/api/sales-real/documents/99999999999999999999999999999999/recognition')
  if (notFound.status !== 404) throw new Error('Invalid numeric source key did not return 404')
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  const errors = [], writes = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('request', (request) => { if (!['GET', 'HEAD'].includes(request.method())) writes.push(request.url()) })
  try {
    await page.goto(base + '/gercek-satis', { waitUntil: 'domcontentloaded' })
    await page.getByText('Kaynak sipariş tutarlılığı bulguları', { exact: true }).waitFor({ timeout: 60000 })
    const exampleSection = page.getByText('Kontrollü örnek kayıtlar', { exact: true }).locator('xpath=ancestor::*[@data-slot="card"][1]')
    await page.getByRole('combobox', { name: 'Kontrollü örnek seçin' }).click()
    await page.getByRole('option').filter({ hasText: injected.scenario }).first().click()
    await exampleSection.getByText(bad.findings[0].title, { exact: true }).waitFor({ timeout: 30000 })
    await exampleSection.getByText('Gözlenen kaynak sapması', { exact: true }).waitFor()
    await page.getByRole('combobox', { name: 'Kontrollü örnek seçin' }).click()
    await page.getByRole('option').filter({ hasText: paired.scenario }).first().click()
    await exampleSection.getByText(/Bu kayıt için türlendirilmiş bulgu üretilmedi/).waitFor({ timeout: 30000 })
    await page.goto(base + '/gercek-veri', { waitUntil: 'domcontentloaded' })
    const sourceSection = page.getByText('Kaynak izinde türlendirilmiş bulgular', { exact: true }).locator('xpath=ancestor::*[@data-slot="card"][1]')
    await sourceSection.getByRole('button', { name: 'Tam kaynak izini aç' }).first().click({ timeout: 60000 })
    await page.getByRole('link', { name: 'Kaynak ve bulguları JSON indir', exact: true }).waitFor({ timeout: 30000 })
    await page.getByText(`Kaynak olay izi · ${evidence.source_event_count} toplam`, { exact: true }).waitFor()
    await page.getByRole('link', { name: 'Kaynak ve bulguları JSON indir', exact: true }).scrollIntoViewIfNeeded()
    await page.screenshot({ path: '../outputs/browser_recognition_detail.png' })
    await page.screenshot({ path: '../outputs/browser_recognition_source.png', fullPage: true })
    if (errors.length || writes.length) throw new Error(`Browser errors: ${errors.join('; ')}; writes: ${writes.join('; ')}`)
    console.log(`Recognition smoke passed: controlled/paired sales examples, ${queue.total} real observed cases, ${caseId} trace, no review writes`)
  } finally {
    await browser.close()
  }
}

main().catch((error) => { console.error(error); process.exitCode = 1 })
