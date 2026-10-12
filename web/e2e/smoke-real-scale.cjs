// Read-only browser integration against the real SALT and BPI source artifacts.
const { chromium } = require('playwright-core')
const base = process.argv[2] ?? 'http://127.0.0.1:8000'

async function json(path) {
  const result = await fetch(base + path)
  if (!result.ok) throw new Error(`${path}: ${result.status()} ${await result.text()}`)
  return result.json()
}

async function main() {
  const meta = await json('/api/sales-real/meta')
  if (!meta.source_integrity_verified || meta.real_precision !== null || meta.real_recall !== null) throw new Error('SALT truth/provenance contract failed')
  const sample = await json('/api/sales-real/review-sample')
  const blind = await json(`/api/sales-real/review-sample/${sample.items[0].document_id}/evidence`)
  if (!blind.blinded_review || ['score', 'components', 'findings', 'candidate', 'channels', 'stratum'].some((field) => field in blind)) throw new Error('Blind packet contains candidate information')
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1050 }, locale: 'tr-TR' })
  const errors = [], writes = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('request', (request) => { if (!['GET', 'HEAD'].includes(request.method())) writes.push(request.url()) })
  try {
    await page.goto(base + '/gercek-satis', { waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: 'Gerçek satış · sipariş akışları' }).waitFor()
    await page.getByRole('button', { name: /^Sipariş / }).first().click()
    await page.getByText('Model ve ilişki bileşenleri', { exact: true }).waitFor({ timeout: 60000 })
    await page.getByRole('combobox', { name: 'Kör örnek siparişi' }).click()
    await page.getByRole('option').first().click()
    await page.getByText('Kör kaynak kanıtı', { exact: true }).waitFor()
    await page.screenshot({ path: '../outputs/browser_smoke_real_sales.png', fullPage: true })
    await page.goto(base + '/gercek-veri', { waitUntil: 'domcontentloaded' })
    const report = await json('/api/real-data/sequence-report')
    if (report.real_precision !== null || report.queue_comparison.new_only < 1) throw new Error('Sequence complement not exposed')
    await page.getByText('Ek süreç dedektörleri', { exact: true }).waitFor({ timeout: 60000 })
    const section = page.getByText('Ek süreç adayları', { exact: true }).locator('xpath=ancestor::*[@data-slot="card"][1]')
    await section.getByRole('button', { name: /^Belge / }).first().click()
    await page.getByRole('link', { name: 'Kaynak olay izini JSON indir', exact: true }).waitFor({ timeout: 60000 })
    if (errors.length || writes.length) throw new Error(`Errors: ${errors.join('; ')} Writes: ${writes.join('; ')}`)
    console.log(`real scale browser smoke passed: ${meta.population.orders} orders / ${meta.population.items} items; blind sample and BPI complement; no writes`)
  } finally {
    await browser.close()
  }
}

main().catch((error) => { console.error(error); process.exitCode = 1 })
