// Full original XES -> live progress -> all candidates -> source evidence.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'

const base = process.env.BASE, storage = process.env.TEST_STORAGE_PATH
assert(base && storage && process.env.OUTPUT, 'Set isolated BASE, TEST_STORAGE_PATH and OUTPUT.')
const origin = new URL(base)
assert(['localhost', '127.0.0.1'].includes(origin.hostname) && !['8780', '8786'].includes(origin.port))
const output = resolve(process.env.OUTPUT)
await mkdir(output, { recursive: true })
const health = await (await fetch(base + '/api/operator/health')).json()
assert.equal(resolve(health.storage_path).toLowerCase(), resolve(storage).toLowerCase())
const before = await (await fetch(base + '/api/operator/cases')).json()
const browser = await chromium.launch({ channel: process.platform === 'win32' ? 'msedge' : undefined, headless: true })
const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', acceptDownloads: true })
await context.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
const page = await context.newPage(), checks = [], errors = [], external = []
page.on('pageerror', (e) => errors.push(e.message))
await context.route('**/*', async (route) => {
  const url = route.request().url()
  if (/^https?:/.test(url) && new URL(url).origin !== origin.origin) { external.push(url); await route.abort() }
  else await route.continue()
})
const check = (name) => { checks.push(name); console.log(name) }
const canonical = (value) => Array.isArray(value) ? '[' + value.map(canonical).join(',') + ']'
  : value && typeof value === 'object' ? '{' + Object.keys(value).sort().map((key) => JSON.stringify(key) + ':' + canonical(value[key])).join(',') + '}'
    : JSON.stringify(value)
async function start() {
  const pending = page.waitForResponse((r) => r.url().endsWith('/dataset-full/analyze') && r.request().method() === 'POST')
  await page.getByRole('button', { name: /^(Tam veri setini tara|Tam taramayı yeniden çalıştır)$/ }).click()
  const response = await pending
  assert.equal(response.status(), 202)
  return response.json()
}
async function finished(identity) {
  await page.getByRole('heading', { name: 'Tam tarama tamamlandı', exact: true }).waitFor({ timeout: 180000 })
  const job = await (await fetch(`${base}/api/operator/dataset-full/${identity}`)).json()
  assert.equal(job.status, 'completed')
  return job.result
}
try {
  await page.goto(base + '/arastirma')
  await page.getByRole('link', { name: 'Tam veri setini tara', exact: true }).click()
  await page.getByText('Sonuç görmek için tam taramayı başlatın', { exact: true }).waitFor()
  await page.screenshot({ path: join(output, '01-tam-kaynak.png'), fullPage: true })
  const first = await start()
  await page.waitForFunction(() => document.querySelector('progress')?.value > 0)
  await page.screenshot({ path: join(output, '02-gercek-ilerleme.png') })
  await page.getByRole('link', { name: 'Veri seti ve bulgular', exact: true }).click()
  await page.goto(base + '/tam-veri-analizi')
  const current = await (await fetch(base + '/api/operator/dataset-full')).json()
  assert.equal(current.current_job_id, first.job_id)
  check('Full-source launch, real nonzero progress, navigation and reconnect to same run')
  const result = await finished(first.job_id)
  assert.deepEqual(result.counts, { cases: 251734, events: 1595923, purchase_documents: 76349, candidates: 79, no_signal: 210125, excluded: 41530, findings: 79 })
  assert.equal(result.input_sha256, 'af63bc687fc4152f2123b05c3af7772b37ef3fce2d3f67f812666c9e356baae7')
  assert.deepEqual(result.controls.map((c) => c.flagged), [51, 14, 3, 11, 0, 0])
  assert.equal(result.rows.filter((r) => r.status === 'review_candidate').length, 79)
  for (const row of result.rows) {
    const source = result.cases.find((c) => c.case_id === row.case_id)
    assert(source)
    for (const finding of row.findings) for (const id of finding.evidence_ids) assert(source.events.some((e) => e.event_id === id))
  }
  await page.getByRole('button').filter({ hasText: '2000013508_00001' }).click()
  const article = page.getByRole('article', { name: 'Seçili kalemin kanıtları' })
  await article.getByRole('heading', { name: 'Neden inceleme adayı?', exact: true }).waitFor()
  assert((await article.innerText()).includes('2000013508_00001:11'))
  assert((await article.innerText()).includes('2000013508_00001:12'))
  await article.scrollIntoViewIfNeeded()
  await page.screenshot({ path: join(output, '03-dayanak-ve-gerekce.png') })
  await page.screenshot({ path: join(output, '03-tam-sonuc.png'), fullPage: true })
  check('All 251734 cases/1595923 events counted; 79 candidates and source-linked numerical explanations')
  const downloaded = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Tam taramayı kanıtlarıyla indir', exact: true }).click()
  const file = await downloaded, path = join(output, file.suggestedFilename())
  await file.saveAs(path)
  const report = JSON.parse(await readFile(path, 'utf8'))
  assert.equal(report.run_id, first.job_id)
  assert.equal(report.analysis_sha256, result.analysis_sha256)
  assert.deepEqual(report.analysis_hash_excludes, ['analysis_sha256', 'executed_at', 'duration_seconds', 'run_id'])
  const hashed = Object.fromEntries(Object.entries(report).filter(([key]) => !report.analysis_hash_excludes.includes(key)))
  assert.equal(createHash('sha256').update(canonical(hashed)).digest('hex'), report.analysis_sha256)
  assert.equal(report.cases.length, 103)
  check('Downloaded report contains all candidates/full histories; browser JSON independently reproduces analysis hash')
  await page.getByRole('button', { name: /^İşaret yok/ }).click()
  assert.equal(await page.locator('[aria-label="Tam veri kalemleri"] button').count(), 12)
  await page.getByRole('button', { name: /^Kapsam dışı/ }).click()
  assert.equal(await page.locator('[aria-label="Tam veri kalemleri"] button').count(), 12)
  await page.getByRole('button', { name: /^İnceleme adayı/ }).click()
  await page.getByRole('button', { name: /Mal kabulden önce fatura kapatma/ }).first().click()
  assert.equal(await page.locator('[aria-label="Tam veri kalemleri"] button').count(), 14)
  await page.getByRole('button', { name: 'Bütün kontroller', exact: true }).click()
  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({ width, height: 1000 })
    const sizes = await page.evaluate(() => ({ body: document.body.scrollWidth, doc: document.documentElement.scrollWidth, width: innerWidth }))
    assert(sizes.body <= width + 1 && sizes.doc <= width + 1, JSON.stringify(sizes))
  }
  await page.setViewportSize({ width: 390, height: 844 })
  await page.screenshot({ path: join(output, '04-mobil.png'), fullPage: true })
  await page.evaluate(() => document.documentElement.classList.add('dark'))
  await page.screenshot({ path: join(output, '05-koyu.png'), fullPage: true })
  await page.evaluate(() => document.documentElement.classList.remove('dark'))
  await page.setViewportSize({ width: 1440, height: 1000 })
  check('Status/control filters, explicit example counts, 320/390/768/1440 layouts and dark theme')
  await page.reload()
  await page.getByRole('heading', { name: 'Tam tarama tamamlandı', exact: true }).waitFor()
  await page.route(`**/api/operator/dataset-full/${first.job_id}`, (route) => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Test: durum alınamıyor' }) }))
  await page.reload()
  await page.getByText('Tarama durumuna ulaşılamadı', { exact: true }).waitFor()
  assert(await page.getByRole('button', { name: 'Tam veri setini tara', exact: true }).isEnabled())
  await page.unroute(`**/api/operator/dataset-full/${first.job_id}`)
  await page.route('**/api/operator/dataset-full/analyze', async (route) => {
    const response = await route.fetch()
    await page.getByRole('heading', { name: 'Tarama başlatılıyor…', exact: true }).waitFor()
    assert.equal(await page.getByRole('button', { name: 'Taramayı durdur', exact: true }).count(), 0)
    assert.equal(await page.locator('progress').getAttribute('value'), null)
    await route.fulfill({ response })
  })
  const cancelled = await start()
  await page.unroute('**/api/operator/dataset-full/analyze')
  await page.getByRole('button', { name: 'Taramayı durdur', exact: true }).click()
  await page.getByText('Tarama durduruldu', { exact: true }).waitFor()
  assert.equal(await page.getByRole('heading', { name: 'Tam tarama tamamlandı', exact: true }).count(), 0)
  assert.notEqual(cancelled.job_id, first.job_id)
  await page.route('**/api/operator/dataset-full/analyze', (route) => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Test: tarama başlatılamıyor' }) }))
  await page.getByRole('button', { name: 'Tam veri setini tara', exact: true }).click()
  await page.getByText('Tarama başlatılamadı', { exact: true }).waitFor()
  assert.equal(await page.getByRole('heading', { name: 'Tam tarama tamamlandı', exact: true }).count(), 0)
  await page.unroute('**/api/operator/dataset-full/analyze')
  const retry = await start(), again = await finished(retry.job_id)
  assert.notEqual(retry.job_id, first.job_id)
  assert.equal(again.analysis_sha256, result.analysis_sha256)
  check('Reload/status errors recover; delayed start shows no old progress; cancellation/failure hide stale results; retry repeats hash')
  assert.equal((await (await fetch(base + '/api/operator/cases')).json()).total, before.total)
  assert.deepEqual(errors, [])
  assert.deepEqual(external, [])
  await writeFile(join(output, 'acceptance.json'), JSON.stringify({ checks, counts: result.counts, engine_sha256: result.engine_sha256, analysis_sha256: result.analysis_sha256, duration_seconds: result.duration_seconds, errors, external, user_records_created: 0 }, null, 2))
} catch (error) {
  await page.screenshot({ path: join(output, 'failure.png'), fullPage: true }).catch(() => {})
  await writeFile(join(output, 'failure.txt'), String(error) + '\n' + await page.locator('body').innerText().catch(() => ''))
  throw error
} finally { await browser.close() }
