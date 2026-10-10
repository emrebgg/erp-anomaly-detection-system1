// Click-through check of the built interface in the installed Microsoft Edge (no browser download).
// Start the server first (run_web.ps1), then: npm run smoke   or   node e2e/smoke.cjs http://127.0.0.1:8000
// It saves and removes one verdict and uploads the example file; restart the server to drop that upload.
const { chromium } = require('playwright-core')

const base = process.argv[2] ?? 'http://127.0.0.1:8000'

async function main() {
  const example = Buffer.from(await (await fetch(base + '/api/files/example.csv')).arrayBuffer())
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, colorScheme: 'light', locale: 'tr-TR' })
  const page = await context.newPage()
  const problems = []
  page.on('console', (message) => message.type() === 'error' && problems.push(`console: ${message.text()}`))
  page.on('pageerror', (error) => problems.push(`pageerror: ${error.message}`))
  page.on('response', (response) => response.status() >= 400 && problems.push(`http ${response.status()} ${response.url()}`))
  const step = async (name, action) => {
    await action()
    console.log(`ok  ${name}`)
  }

  await step('dashboard shows the KPI row and the top queue', async () => {
    await page.goto(base)
    await page.getByText('Genel risk özeti').waitFor()
    await page.getByText('Şüpheli işlemler').waitFor()
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
    if (overflow > 0) problems.push(`dashboard overflows horizontally by ${overflow}px`)
  })

  await step('navigation reaches every page', async () => {
    for (const [link, heading] of [['İşlemler', 'İşlemler'], ['Mevzuat', 'Mevzuat'], ['Raporlar', 'Raporlar'], ['İnceleme', 'İnceleme kuyruğu']]) {
      await page.getByRole('link', { name: link, exact: true }).click()
      await page.getByRole('heading', { level: 1, name: heading }).waitFor()
    }
  })

  await step('queue filter narrows the list', async () => {
    await page.getByRole('button', { name: 'Orta', exact: true }).click()
    await page.getByText(/^\d+ fiş$/).first().waitFor()
    const text = await page.getByText(/^\d+ fiş$/).first().textContent()
    if (!/^4 fiş$/.test(text.trim())) problems.push(`expected 4 medium-risk entries in the evaluation period, saw "${text}"`)
    await page.getByRole('button', { name: 'Şüpheli', exact: true }).click()
  })

  let entryId
  await step('opening an entry shows lines, linked entries and the explanation', async () => {
    await page.getByPlaceholder('Fiş, kullanıcı, açıklama ara').fill('ad_6000')
    await page.getByRole('link', { name: 'ad_6000' }).first().click()
    await page.getByRole('heading', { level: 1 }).waitFor()
    entryId = (await page.getByRole('heading', { level: 1 }).textContent()).replace('Fiş ', '')
    await page.getByText('Fiş satırları').waitFor()
    await page.getByText('Alarmın nedeni').waitFor()
    await page.getByText('Kullanıcı farklı').waitFor()
  })

  await step('a verdict can be saved, shown in the queue filter, and removed', async () => {
    await page.getByRole('button', { name: 'Emin değilim' }).click()
    await page.getByLabel('Not').fill('otomatik kontrol notu')
    await page.getByRole('button', { name: 'Kararı kaydet' }).click()
    await page.getByText('Son kayıt:').waitFor()
    await page.getByRole('link', { name: 'İnceleme kuyruğu' }).click()
    await page.getByRole('combobox', { name: 'Karar durumu' }).click()
    await page.getByRole('option', { name: 'Karar verilen' }).click()
    await page.getByRole('link', { name: entryId }).first().waitFor()
    await page.getByRole('link', { name: entryId }).first().click()
    await page.getByRole('button', { name: 'Kararı kaldır' }).click()
    await page.getByText('Mevcut durum:').waitFor()
    await page.getByRole('button', { name: 'Kararı kaldır' }).waitFor({ state: 'detached' })
  })

  await step('uploading the example file creates a data set and switches to it', async () => {
    await page.getByRole('link', { name: 'İşlemler', exact: true }).click()
    await page.getByRole('tab', { name: 'CSV ile analiz' }).click()
    await page.getByLabel('Fiş satırları (CSV)').setInputFiles({ name: 'ornek_fisler.csv', mimeType: 'text/csv', buffer: example })
    await page.getByRole('button', { name: 'Fişleri analiz et' }).click()
    await page.getByText(/fiş incelendi/).waitFor({ timeout: 120000 })
    await page.getByRole('button', { name: 'İnceleme kuyruğunu aç' }).click()
    await page.getByRole('heading', { level: 1, name: 'İnceleme kuyruğu' }).waitFor()
    await page.getByText(/^\d+ fiş$/).first().waitFor()
    await page.getByRole('link', { name: 'Genel bakış' }).click()
    await page.getByText('ornek_fisler.csv').first().waitFor()
  })

  await step('a bad upload is reported in place', async () => {
    await page.getByRole('link', { name: 'İşlemler', exact: true }).click()
    await page.getByRole('tab', { name: 'CSV ile analiz' }).click()
    const expected = problems.length
    await page.getByLabel('Fiş satırları (CSV)').setInputFiles({ name: 'bad.csv', mimeType: 'text/csv', buffer: Buffer.from('posting_id;amount\n1;2\n') })
    await page.getByRole('button', { name: 'Fişleri analiz et' }).click()
    await page.getByText('Eksik alanlar').waitFor()
    problems.splice(expected) // the 400 and its console line are the behaviour under test
  })

  await step('dark theme toggles', async () => {
    await page.getByRole('button', { name: 'Koyu temaya geç' }).click()
    if (!(await page.evaluate(() => document.documentElement.classList.contains('dark')))) problems.push('dark class was not applied')
  })

  await browser.close()
  if (problems.length) {
    console.log('PROBLEMS:\n' + problems.join('\n'))
    process.exit(1)
  }
  console.log('all steps passed with no console errors')
}

main().catch((error) => {
  console.error('FAILED:', error.message.split('\n')[0])
  process.exit(1)
})
