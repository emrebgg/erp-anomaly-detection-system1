// Real source sample -> live API analysis -> numeric explanation -> original events.
import assert from 'node:assert/strict'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'

const base = process.env.BASE
const storage = process.env.TEST_STORAGE_PATH
assert(base && storage && process.env.OUTPUT, 'Set isolated BASE, TEST_STORAGE_PATH and OUTPUT.')
const origin = new URL(base)
assert(['localhost', '127.0.0.1'].includes(origin.hostname) && !['8780', '8786'].includes(origin.port))
const output = resolve(process.env.OUTPUT)
await mkdir(output, { recursive: true })
const health = await (await fetch(base + '/api/operator/health')).json()
assert.equal(resolve(health.storage_path).toLowerCase(), resolve(storage).toLowerCase())
const before = await (await fetch(base + '/api/operator/cases')).json()
const browser = await chromium.launch({
  channel: process.platform === 'win32' ? 'msedge' : undefined,
  headless: true,
})
const context = await browser.newContext({
  viewport: { width: 1440, height: 1000 },
  locale: 'tr-TR',
  acceptDownloads: true,
})
await context.addInitScript(() =>
  localStorage.setItem(
    'masa.prefs',
    JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 }),
  ),
)
const page = await context.newPage()
const errors = [],
  external = [],
  checks = []
page.on('pageerror', (e) => errors.push(e.message))
await context.route('**/*', async (route) => {
  const url = route.request().url()
  if (/^https?:/.test(url) && new URL(url).origin !== origin.origin) {
    external.push(url)
    await route.abort()
  } else await route.continue()
})
const check = (name, detail = {}) => {
  checks.push({ name, ...detail })
  console.log(name)
}
async function analyze() {
  const pending = page.waitForResponse(
    (r) => r.url().endsWith('/dataset-demo/analyze') && r.request().method() === 'POST',
  )
  await page.getByRole('button', { name: /^(Veri setini analiz et|Analizi yeniden çalıştır)$/ }).click()
  const response = await pending
  assert.equal(response.status(), 200)
  const result = await response.json()
  await page.getByRole('heading', { name: 'Analiz tamamlandı', exact: true }).waitFor()
  return result
}
async function overflow(width) {
  await page.setViewportSize({ width, height: 1000 })
  await page.waitForTimeout(100)
  const sizes = await page.evaluate(() => ({
    body: document.body.scrollWidth,
    doc: document.documentElement.scrollWidth,
    width: innerWidth,
  }))
  assert(sizes.body <= width + 1 && sizes.doc <= width + 1, JSON.stringify(sizes))
}
try {
  await page.goto(base + '/arastirma')
  await page.getByRole('link', { name: 'Veri seti ve bulgular', exact: true }).click()
  await page.getByRole('heading', { name: 'BPI Challenge 2019', exact: true }).waitFor()
  await page.getByText('Sonuç görmek için analizi başlatın', { exact: true }).waitFor()
  assert.equal(await page.getByRole('heading', { name: 'Analiz tamamlandı', exact: true }).count(), 0)
  await page.screenshot({ path: join(output, '01-kaynak-ve-analiz.png'), fullPage: true })
  check('Home entry, genuine provenance and explicit unrun state')

  let download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Veri setini indir', exact: true }).click()
  let file = await download
  const inputPath = join(output, file.suggestedFilename())
  await file.saveAs(inputPath)
  const input = JSON.parse(await readFile(inputPath, 'utf8'))
  assert.equal(input.provenance.kind, 'real_public')
  assert.equal(input.counts.cases, 87)
  assert.equal(input.counts.events, 2082)
  assert(!input.cases.some((c) => 'findings' in c || 'status' in c))
  check('Downloaded source has original events, no preloaded result labels')

  const result = await analyze()
  assert.deepEqual(result.counts, {
    cases: 87,
    events: 2082,
    candidates: 27,
    no_signal: 48,
    excluded: 12,
    findings: 27,
  })
  const temporal = result.rows.find((r) => r.findings.some((f) => f.control === 'clear_before_receipt'))
  await page.getByRole('button').filter({ hasText: temporal.case_id }).click()
  await page.getByRole('heading', { name: 'Neden inceleme adayı?', exact: true }).waitFor()
  await page.getByText('Zaman farkı (gün)', { exact: true }).waitFor()
  const evidence = page.getByRole('article', { name: 'Seçili kalemin kanıtları' })
  await evidence.getByText('Beklenen süreç', { exact: true }).waitFor()
  await evidence.getByText('Veride gözlenen', { exact: true }).waitFor()
  for (const id of temporal.findings[0].evidence_ids) assert((await evidence.innerText()).includes(id))
  const direct = evidence.locator('[aria-label="Doğrudan dayanak olayları"]')
  for (const id of temporal.findings[0].focus_event_ids) assert((await direct.innerText()).includes(id))
  await page.screenshot({ path: join(output, '02-bulgu-ve-sayisal-gerekce.png'), fullPage: true })
  await page.screenshot({ path: join(output, '02-bulgu-yakin.png') })
  check('27 live candidates with observed/expected figures and exact source event IDs')

  const late = result.rows.find((row) =>
    row.findings.some((finding) => {
      const source = input.cases.find((c) => c.case_id === row.case_id)
      const events = [...source.events].sort(
        (a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp) || a.source_order - b.source_order,
      )
      return finding.focus_event_ids.some((id) => events.findIndex((e) => e.event_id === id) >= 25)
    }),
  )
  assert(late, 'Need an original trace with evidence beyond timeline page one')
  await page.getByRole('button').filter({ hasText: late.case_id }).click()
  const lateDirect = page.locator('[aria-label="Doğrudan dayanak olayları"]')
  for (const id of late.findings[0].focus_event_ids) assert((await lateDirect.innerText()).includes(id))
  await page.getByRole('button', { name: 'Sonraki olaylar', exact: true }).click()
  const timeline = page.getByRole('region', { name: 'Olay zaman çizelgesi', exact: true })
  for (const id of late.findings[0].focus_event_ids) assert((await timeline.innerText()).includes(id))
  check('Late source evidence is shown directly even when timeline is paginated')

  await page.evaluate(() => {
    window.__datasetDisappeared = false
    window.__datasetObserver = new MutationObserver(() => {
      if (!document.getElementById('dataset-results')) window.__datasetDisappeared = true
    })
    window.__datasetObserver.observe(document.body, { subtree: true, childList: true })
  })
  const other = await context.newPage()
  await other.goto('about:blank')
  await other.bringToFront()
  await page.waitForTimeout(200)
  await page.bringToFront()
  await page.waitForTimeout(700)
  assert.equal(await page.evaluate(() => window.__datasetDisappeared), false)
  assert((await evidence.innerText()).includes(late.case_id))
  await page.evaluate(() => window.__datasetObserver.disconnect())
  await other.close()
  check('Switching tabs keeps completed analysis and selected evidence mounted')

  const again = await analyze()
  assert.notEqual(again.run_id, result.run_id)
  assert.equal(again.analysis_sha256, result.analysis_sha256)
  download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Analizi kanıtlarıyla indir', exact: true }).click()
  file = await download
  const reportPath = join(output, file.suggestedFilename())
  await file.saveAs(reportPath)
  const report = JSON.parse(await readFile(reportPath, 'utf8'))
  assert.equal(report.analysis.run_id, again.run_id)
  assert.equal(report.dataset.input_sha256, again.input_sha256)
  check('Fresh run identity, reproducible result digest, source-linked export')

  await page.getByRole('combobox', { name: 'Bulgu durumu' }).selectOption('no_signal')
  await page.getByText('Uygulanabilen kontrollerde işaret yok', { exact: true }).waitFor()
  await page.getByRole('combobox', { name: 'Bulgu durumu' }).selectOption('excluded')
  await page.getByText('Bu kalem için otomatik karar verilmedi', { exact: true }).waitFor()
  await page.getByRole('combobox', { name: 'Bulgu durumu' }).selectOption('review_candidate')
  check('Unflagged and excluded records remain visible and correctly qualified')

  for (const width of [320, 390, 768, 1440]) await overflow(width)
  await page.setViewportSize({ width: 390, height: 844 })
  await page.screenshot({ path: join(output, '03-mobil.png'), fullPage: true })
  await page.evaluate(() => document.documentElement.classList.add('dark'))
  await overflow(390)
  await page.screenshot({ path: join(output, '04-koyu-tema.png'), fullPage: true })
  await page.evaluate(() => document.documentElement.classList.remove('dark'))
  await page.setViewportSize({ width: 1440, height: 1000 })
  check('320/390/768/1440 layouts and dark theme have no page overflow')

  const category = input.cases[0]?.item_category
  assert(category)
  await page.locator('#dataset-category').selectOption(category)
  assert.equal(await page.getByRole('heading', { name: 'Analiz tamamlandı', exact: true }).count(), 0)
  const subset = await analyze()
  assert.equal(subset.counts.cases, input.cases.filter((c) => c.item_category === category).length)
  assert(subset.counts.cases < 87)
  assert.notEqual(subset.selection_sha256, again.selection_sha256)
  check('Changing input clears prior results; selected flow recomputes only selected cases')

  await page.route('**/api/operator/dataset-demo/analyze', (route) =>
    route.fulfill({
      status: 503,
      contentType: 'application/json',
      body: JSON.stringify({ detail: 'Test: analiz kullanılamıyor' }),
    }),
  )
  await page.getByRole('button', { name: 'Analizi yeniden çalıştır', exact: true }).click()
  await page.getByText('Analiz tamamlanamadı', { exact: true }).waitFor()
  assert.equal(await page.getByRole('heading', { name: 'Analiz tamamlandı', exact: true }).count(), 0)
  await page.unroute('**/api/operator/dataset-demo/analyze')
  await analyze()
  check('Failure hides previous results and real retry recovers')

  const after = await (await fetch(base + '/api/operator/cases')).json()
  assert.equal(after.total, before.total)
  assert.deepEqual(errors, [])
  assert.deepEqual(external, [])
  await writeFile(
    join(output, 'acceptance.json'),
    JSON.stringify({ checks, errors, external, counts: result.counts }, null, 2),
  )
} finally {
  await browser.close()
}
