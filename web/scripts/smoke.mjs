import { chromium } from 'playwright'
import { mkdir } from 'node:fs/promises'
import { join } from 'node:path'

const BASE = process.env.BASE || 'http://127.0.0.1:8780'
const output = process.env.OUTPUT
if (output) await mkdir(output, { recursive: true })
const results = []
const check = async (name, fn) => {
  try {
    await fn()
    results.push(['✓', name])
  } catch (e) {
    results.push(['✗', name, e.message.split('\n')[0]])
  }
}

const browser = await chromium.launch({
  channel: process.env.PLAYWRIGHT_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined),
  headless: !process.env.HEADED,
  slowMo: Number(process.env.SLOWMO || 0),
})
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true })
await ctx.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
const page = await ctx.newPage()
const errors = []
page.on('pageerror', (e) => errors.push(e.message))

await check('Başlangıç ekranı açılıyor', async () => {
  await page.goto(BASE + '/')
  await page.getByRole('heading', { level: 1 }).waitFor()
})
await check('Komut paleti açılıyor', async () => {
  await page.keyboard.press('Control+k')
  await page.getByPlaceholder('Ekran, işlem veya kayıtlı inceleme ara…').waitFor()
  await page.keyboard.press('Escape')
})
await check('Örnekle dene → inceleme sonuçları', async () => {
  await page.goto(BASE + '/satin-alma-inceleme?example=line_signals')
  await page.getByText('Satın alma incelemesi sonuçları').waitFor({ timeout: 60000 })
})
for (const [label, ext] of [['PDF', '.pdf'], ['Word', '.docx'], ['Excel', '.xlsx']]) {
  await check(`${label} dışa aktarma`, async () => {
    const dl = page.waitForEvent('download', { timeout: 90000 })
    await page.getByRole('toolbar', { name: 'İnceleme işlemleri' }).getByRole('button', { name: label, exact: true }).click()
    const d = await dl
    if (!d.suggestedFilename().endsWith(ext)) throw new Error(d.suggestedFilename())
    if (output) await d.saveAs(join(output, `report${ext}`))
  })
}
let caseUrl = ''
await check('İncelemeyi kaydet (Ctrl+S)', async () => {
  await page.keyboard.press('Control+s')
  await page.getByRole('dialog').getByRole('textbox', { name: 'İnceleme adı' }).fill(`Duman testi ${new Date().toISOString()}`)
  await page.getByRole('dialog').getByRole('button', { name: 'Kaydet', exact: true }).click()
  await page.getByRole('button', { name: 'Kaydı aç' }).click()
  await page.getByText('İşlem geçmişi').waitFor()
  caseUrl = page.url()
})
await check('Durum değiştirme (Belge iste)', async () => {
  await page.getByRole('button', { name: 'Belge iste' }).click()
  await page.getByText('Durum: Belge bekleniyor').first().waitFor()
})
for (const path of ['/ihale-inceleme', '/sozlesme-inceleme', '/odeme-mutabakat', '/yillik-alim-siniri']) {
  await check(`Modül örneği ${path}`, async () => {
    await page.goto(BASE + path + '?example=1')
    await page.getByText('sonuçları').first().waitFor({ timeout: 60000 })
  })
}
for (const path of ['/dosyalar', '/mevzuat', '/yardim', '/tercihler', '/degerlendirme', '/degerlendirme/karsilastir']) {
  await check(`Ekran ${path}`, async () => {
    await page.goto(BASE + path)
    await page.getByRole('heading', { level: 1 }).waitFor()
  })
}
await check('Sayfa hataları yok', async () => {
  if (errors.length) throw new Error(errors.join(' | '))
})

await browser.close()
for (const r of results) console.log(r.join('  '))
if (caseUrl) console.log('Test kaydı:', caseUrl)
process.exit(results.some((r) => r[0] === '✗') ? 1 : 0)
