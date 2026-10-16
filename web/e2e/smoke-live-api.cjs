// Live API browser smoke against an isolated review/analysis directory.
// No reviewer verdict is written; the only mutation is a disposable CSV upload.
const { chromium } = require('playwright-core')

const base = process.argv[2] ?? 'http://127.0.0.1:5174'

async function main() {
  const fixtureResponse = await fetch(`${base}/api/files/example.csv`)
  if (!fixtureResponse.ok) throw new Error(`Could not fetch the API example CSV: ${fixtureResponse.status}`)
  const fixtureBuffer = Buffer.from(await fixtureResponse.arrayBuffer())
  if (!fixtureBuffer.length) throw new Error('The API example CSV is empty.')
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  const page = await context.newPage()
  const errors = []
  const reviewWrites = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('request', (request) => {
    if (request.url().includes('/review') && ['PUT', 'DELETE'].includes(request.method())) reviewWrites.push(request.url())
  })
  try {
    await page.goto(`${base}/arastirma/genel-bakis`, { waitUntil: 'domcontentloaded' })
    await page.getByRole('link', { name: 'Gerçek veri' }).click()
    await page.getByText('Gerçek hile precision', { exact: true }).waitFor({ timeout: 180_000 })
    await page.getByRole('button', { name: /Belge/ }).first().click()
    await page.getByRole('heading', { name: 'Olay izi' }).waitFor({ timeout: 60_000 })
    if (await page.getByText('Hile doğrulandı', { exact: false }).count()) throw new Error('Real-data page implies confirmed fraud')
    const evidenceDownload = page.locator('a[download^="gercek-veri-kanit-"]')
    await evidenceDownload.waitFor({ timeout: 30_000 })
    if (!(await evidenceDownload.getAttribute('href'))?.includes('/api/real-data/candidates/')) throw new Error('Real-data evidence download is missing its API link')

    await page.getByRole('combobox', { name: 'Bağımsız uzman örneklemi vakası' }).click()
    await page.getByRole('option').first().click()
    await page.getByText('Kör inceleme paketi · adaylık bilgisi çıkarıldı', { exact: true }).waitFor({ timeout: 60_000 })
    const blindDownload = page.locator('a[download^="kor-ornek-"]')
    const blindHref = await blindDownload.getAttribute('href')
    if (!blindHref) throw new Error('Blind expert packet download is missing')
    const blindPacket = await (await fetch(base + blindHref)).json()
    if (!blindPacket.blinded_review || !blindPacket.event_trace.length) throw new Error('Blind expert packet has no source trace')
    if (['model_scores', 'shap', 'review_flag', 'evidence', 'review_status'].some((field) => field in blindPacket)) throw new Error('Blind expert packet reveals model candidate status')

    await page.goto(`${base}/islemler`, { waitUntil: 'domcontentloaded' })
    await page.getByRole('tab', { name: 'CSV ile analiz' }).click()
    await page.locator('#ledger-file').waitFor({ timeout: 30_000 })
    const fixture = { name: 'example.csv', mimeType: 'text/csv', buffer: fixtureBuffer }
    await page.locator('#ledger-file').setInputFiles(fixture)
    await page.locator('#ledger-history-file').setInputFiles(fixture)
    const queuedResponse = page.waitForResponse((response) => response.url().endsWith('/api/upload-jobs') && response.request().method() === 'POST', { timeout: 180_000 })
    await page.getByRole('button', { name: /Fişleri analiz et/ }).click()
    const response = await queuedResponse
    if (!response.ok()) throw new Error(`Upload job rejected: ${response.status()} ${await response.text()}`)
    await page.getByText(/fiş incelendi/i).waitFor({ timeout: 180_000 })
    if (reviewWrites.length) throw new Error(`Unexpected review mutations: ${reviewWrites.join(', ')}`)
    if (errors.length) throw new Error(`Browser errors: ${errors.join(' | ')}`)
    process.stdout.write('live API browser smoke passed: real-data candidate, blind expert evidence and supplied-history upload; no review writes\n')
  } finally {
    await browser.close()
  }
}

main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
