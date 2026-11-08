// Portable-runtime acceptance: restore three synthetic meeting cases and replay saved results.
import assert from 'node:assert/strict'
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import { gunzipSync } from 'node:zlib'
import { join, resolve } from 'node:path'
import { chromium } from 'playwright'

const base = process.env.BASE, storage = process.env.TEST_STORAGE_PATH
assert(base && storage && process.env.BACKUP && process.env.OUTPUT)
const origin = new URL(base)
assert(['localhost', '127.0.0.1'].includes(origin.hostname) && origin.port !== '8780')
const get = async path => { const r = await fetch(base + path); assert.equal(r.status, 200); return r.json() }
assert.equal(resolve((await get('/api/operator/health')).storage_path).toLowerCase(), resolve(storage).toLowerCase())
const out = resolve(process.env.OUTPUT); await mkdir(out, { recursive: true })
const backup = JSON.parse(gunzipSync(await readFile(process.env.BACKUP)))
assert.equal(backup.cases.length, 3)
const main = backup.cases.find(c => c.case.title.startsWith('01')).case
const processCase = backup.cases.find(c => c.case.title.startsWith('03')).case
const browser = await chromium.launch({ channel: process.platform === 'win32' ? 'msedge' : undefined, headless: true })
const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, acceptDownloads: true })
await ctx.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
const page = await ctx.newPage(); page.setDefaultTimeout(30000)
const errors = [], external = [], checks = []
page.on('pageerror', e => errors.push(e.message))
await ctx.route('**/*', async route => {
  const url = route.request().url()
  if (/^https?:/.test(url) && new URL(url).origin !== origin.origin) { external.push(url); await route.abort() }
  else await route.continue()
})
const pendingPost = path => {
  const p = page.waitForResponse(r => r.url().endsWith(path) && r.request().method() === 'POST', { timeout: 240000 })
  p.catch(() => {}); return p
}
const response = async p => { const r = await p; assert.equal(r.status(), 200, await r.text()); return r.json() }
try {
  const before = await get('/api/operator/cases')
  if (!before.total) {
    await page.goto(base + '/yardim')
    await page.locator('#yedek input[type=file]').setInputFiles(process.env.BACKUP)
    const restored = pendingPost('/api/operator/backup/restore')
    await page.getByRole('dialog').getByRole('button', { name: '3 yeni kaydı ekle', exact: true }).click()
    assert.equal((await response(restored)).added, 3)
  }
  assert.equal((await get('/api/operator/cases')).total, 3)
  checks.push('portable_runtime_ui_restore_three_synthetic_cases')
  const stored = await get('/api/operator/cases/' + main.id)
  const draft = stored.snapshot.result.model_rationales.attempts.find(a => a.mode === 'llm_draft')
  await page.goto(base + '/dosyalar/' + main.id + '?bulgu=A3')
  await page.getByText(draft.body.case_summary, { exact: false }).first().waitFor()
  await page.getByRole('button', { name: 'Eşleme sınırı, tarih doğrulaması ve kaynak alıntıları', exact: true }).first().click()
  await page.screenshot({ path: join(out, 'portable-model-case.png'), fullPage: true })
  for (const label of ['PDF rapor', 'Yönetici özeti · PDF']) {
    await page.locator('main').getByRole('button', { name: 'Dışa aktar', exact: true }).click()
    const downloading = page.waitForEvent('download'); downloading.catch(() => {})
    await page.getByRole('menuitem', { name: label, exact: true }).click()
    await (await downloading).saveAs(join(out, label === 'PDF rapor' ? 'portable-full.pdf' : 'portable-summary.pdf'))
  }
  await page.getByRole('button', { name: 'Diğer işlemler', exact: true }).click()
  await page.getByRole('menuitem', { name: 'İnsan değerlendirmesi için dosya hazırla', exact: true }).click()
  const packetDownload = page.waitForEvent('download'); packetDownload.catch(() => {})
  await page.getByRole('dialog').getByRole('button').filter({ hasText: 'Otomatik sonuç dahil' }).click()
  const packetPath = join(out, 'packet-after-pdfs.json'); await (await packetDownload).saveAs(packetPath)
  const packet = JSON.parse(await readFile(packetPath, 'utf8'))
  assert.deepEqual(packet.analysis.result, stored.snapshot.result)
  assert.deepEqual((await get('/api/operator/cases/' + main.id)).snapshot.result, stored.snapshot.result)
  checks.push('pdf_exports_preserve_live_cached_and_persisted_analysis_and_packet')
  await page.goto(base + '/dosyalar/' + processCase.id)
  await page.getByText('Sıra, bekleme ve geçmişe göre sapma', { exact: true }).waitFor()
  const review = pendingPost('/api/procurement-legal/review')
  await page.getByRole('button', { name: 'Yeniden incele', exact: true }).click()
  await response(review)
  await page.getByRole('tab', { name: 'Süreç ve ML', exact: true }).click()
  await page.getByText('Kayıttaki geçmiş', { exact: false }).first().waitFor()
  const processPending = pendingPost('/api/operator/process-review')
  await page.getByRole('button', { name: 'Süreci incele', exact: true }).click()
  const result = await response(processPending), learning = result.process_review.learning
  const fitted = learning.models.find(m => m.state === 'fitted')
  assert.equal(fitted.train_process_ids.length, 30); assert.equal(fitted.calibration_process_ids.length, 20)
  assert.equal(learning.scores.filter(s => s.flag).length, 1)
  checks.push('restored_process_case_reanalysis_preserves_history_and_held_out_calibration')
  await page.screenshot({ path: join(out, 'portable-process.png'), fullPage: true })
  assert.deepEqual(errors, []); assert.deepEqual(external, [])
  await writeFile(join(out, 'result.json'), JSON.stringify({ passed: true, checks, page_errors: errors, external_requests: external, scores: learning.scores }, null, 2))
  console.log('PASS: ' + checks.join(', '))
} catch (e) {
  await page.screenshot({ path: join(out, 'failure.png') })
  await writeFile(join(out, 'failure.txt'), String(e) + '\n' + await page.locator('body').innerText())
  throw e
} finally { await browser.close() }
