// Browser acceptance for human-review files. Uses actual isolated saved cases.
import assert from 'node:assert/strict'
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'
import { createServer } from 'vite'

const base = process.env.BASE, storage = process.env.TEST_STORAGE_PATH
assert(base && storage && process.env.OUTPUT)
const url = new URL(base)
assert(['127.0.0.1', 'localhost'].includes(url.hostname) && url.port !== '8780')
const out = resolve(process.env.OUTPUT); await mkdir(out, { recursive: true })
const health = await (await fetch(base + '/api/operator/health')).json()
assert.equal(resolve(health.storage_path).toLowerCase(), resolve(storage).toLowerCase())
let cases = []
if (process.env.EVALUATION_CASES) cases = JSON.parse(await readFile(resolve(process.env.EVALUATION_CASES), 'utf8'))
else {
  const input = await (await fetch(base + '/api/operator/budgets/example')).json()
  for (let i = 0; i < 2; i++) {
    const payload = structuredClone(input)
    payload.scopes[0].spending[0].amount = i ? '4000000.00' : '3000000.00'
    const reviewed = await fetch(base + '/api/operator/budgets/review', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) })
    assert.equal(reviewed.status, 200)
    const r = await reviewed.json()
    const saved = await fetch(base + '/api/operator/cases', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ session_id: r.review_session_id, expected_analysis_sha256: r.analysis_sha256, expected_budget_sha256: r.budget_review.review_sha256, title: `QA · Görüş kimliği ${i + 1}`, actor: 'Sentetik prova' }) })
    assert.equal(saved.status, 200); cases.push((await saved.json()).case)
  }
}
await writeFile(join(out, 'synthetic-cases.json'), JSON.stringify(cases, null, 2))
assert(cases.length >= 2)
const server = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
const { makePacket, inspectPacket } = await server.ssrLoadModule('/src/lib/reviewPacket.ts')
const packets = []
try {
  for (const stored of cases.slice(0, 2)) {
    const response = await fetch(base + '/api/operator/cases/' + stored.id)
    assert.equal(response.status, 200)
    const packet = await makePacket(await response.json(), 'reasoning_review')
    assert.equal((await inspectPacket(packet)).verified, true)
    packets.push(packet)
  }
} finally { await server.close() }
assert.equal(packets[0].evidence.case_reference.analysis_sha256, packets[1].evidence.case_reference.analysis_sha256)
assert.notEqual(packets[0].evidence.case_reference.snapshot_sha256, packets[1].evidence.case_reference.snapshot_sha256)
const browser = await chromium.launch({ channel: process.platform === 'win32' ? 'msedge' : undefined, headless: true })
const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, acceptDownloads: true, locale: 'tr-TR' })
await ctx.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
const page = await ctx.newPage(); page.setDefaultTimeout(30000)
const errors = [], external = [], checks = []
page.on('pageerror', e => errors.push(e.message))
await ctx.route('**/*', async route => {
  const u = route.request().url()
  if (/^https?:/.test(u) && new URL(u).origin !== url.origin) { external.push(u); await route.abort() }
  else await route.continue()
})
const file = p => ({ name: 'sentetik-gorus.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(p)) })
try {
  await page.goto(base + '/degerlendirme')
  await page.locator('main input[type=file]').setInputFiles(file({ format: 'procurement_local_review_packet_v1', mode: 'reasoning_review', evidence: {}, review: { reviewer: { name: null, qualification: null, reviewed_on: null }, case_assessment: {}, findings: [] } }))
  await page.getByText('Dosya açılamadı', { exact: true }).waitFor()
  await page.getByText(/alanları eksik veya geçersiz/).waitFor()
  assert.equal(await page.getByText('Çalışma alanı açılamadı.', { exact: true }).count(), 0)
  checks.push('malformed_file_rejected_without_renderer_failure')
  await page.locator('main input[type=file]').setInputFiles(file(packets[0]))
  await page.getByRole('textbox', { name: 'Ad soyad', exact: true }).fill('DEMO · Gerçek uzman görüşü değildir')
  await page.getByRole('textbox', { name: 'Görev / uzmanlık', exact: true }).fill('Sentetik tarayıcı provası')
  await page.locator('#rv-d').fill(new Date().toISOString().slice(0, 10))
  await page.locator('#case-op').selectOption('uncertain')
  await page.locator('#case-lg').selectOption('uncertain')
  await page.locator('#case-notes').fill('Bu bir prova görüşüdür; bilimsel doğruluk ölçümü değildir.')
  const observation = packets[0].analysis.result.budget_review.entries[0].observation
  await page.getByText('Otomatik bulgu, dayanaklar ve model metni', { exact: true }).first().click()
  await page.getByText(observation, { exact: false }).first().waitFor()
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Taslak olarak indir', exact: true }).click()
  const savedPath = join(out, 'draft-review.json'); await (await download).saveAs(savedPath)
  const saved = JSON.parse(await readFile(savedPath, 'utf8'))
  assert.equal(saved.review.case_assessment.notes, 'Bu bir prova görüşüdür; bilimsel doğruluk ölçümü değildir.')
  let persisted = false
  for (let attempt = 0; attempt < 30 && !persisted; attempt++) {
    persisted = await page.evaluate(expected => new Promise(resolve => {
    const opening = indexedDB.open('keyval-store')
    opening.onerror = () => resolve(false)
    opening.onsuccess = () => {
      const db = opening.result
      if (!db.objectStoreNames.contains('keyval')) { db.close(); resolve(false); return }
      const reading = db.transaction('keyval').objectStore('keyval').get('masa.eval.current')
      reading.onsuccess = () => { const value = reading.result?.packet?.review?.case_assessment?.notes; db.close(); resolve(value === expected) }
      reading.onerror = () => { db.close(); resolve(false) }
    }
    }), saved.review.case_assessment.notes)
    if (!persisted) await page.waitForTimeout(100)
  }
  assert(persisted, 'The autosaved review must be committed before testing reload recovery.')
  console.log('Persisted review before reload')
  await page.reload()
  await page.getByRole('textbox', { name: 'Ad soyad', exact: true }).waitFor()
  assert.equal(await page.locator('#case-notes').inputValue(), saved.review.case_assessment.notes)
  console.log('Restored review after reload')
  checks.push('domain_explanation_review_edit_download_and_reload')
  await page.getByRole('button', { name: 'Dosyayı kapat', exact: true }).click()
  const full = structuredClone(packets[0])
  // Obtain a genuine blind packet rather than hiding fields by editing JSON.
  const ssr = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
  let hidden
  try {
    const m = await ssr.ssrLoadModule('/src/lib/reviewPacket.ts')
    const stored = await (await fetch(base + '/api/operator/cases/' + cases[0].id)).json()
    hidden = await m.makePacket(stored, 'records_only')
  } finally { await ssr.close() }
  await page.locator('main input[type=file]').setInputFiles(file(hidden))
  await page.getByRole('textbox', { name: 'Ad soyad', exact: true }).waitFor()
  assert.equal(await page.getByText('Otomatik bulgu, dayanaklar ve model metni', { exact: true }).count(), 0)
  assert.equal(await page.locator('[id$="-op"]').count(), 1)
  checks.push('blind_packet_hides_automatic_findings')
  await page.goto(base + '/degerlendirme/karsilastir')
  const first = structuredClone(full), second = structuredClone(full)
  first.review.reviewer.name = 'DEMO A'; second.review.reviewer.name = 'DEMO B'
  first.review.case_assessment.grounded_explanation = 'correct'
  second.review.case_assessment.grounded_explanation = 'incorrect'
  await page.locator('main input[type=file]').nth(0).setInputFiles(file(first))
  await page.locator('main input[type=file]').nth(1).setInputFiles(file(second))
  const comparisonDownload = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Karşılaştırmayı indir', exact: true }).click()
  const cp = join(out, 'same-case-comparison.json'); await (await comparisonDownload).saveAs(cp)
  const comparison = JSON.parse(await readFile(cp, 'utf8'))
  assert.deepEqual(comparison.agreement, { n: 1, same: 0, pct: 0 })
  await page.getByRole('columnheader', { name: 'Model taslağı', exact: true }).waitFor()
  checks.push('same_snapshot_ratings_and_model_draft_column')
  await page.locator('main input[type=file]').nth(1).setInputFiles(file(hidden))
  await page.getByText('Değerlendirme kapsamları farklı', { exact: true }).waitFor()
  assert.equal(await page.getByRole('button', { name: 'Karşılaştırmayı indir', exact: true }).count(), 0)
  checks.push('blind_and_reasoning_review_scopes_not_compared')
  await page.locator('main input[type=file]').nth(1).setInputFiles(file(packets[1]))
  await page.getByText('Dosyalar aynı incelemeye ait değil', { exact: true }).waitFor()
  assert.equal(await page.getByRole('button', { name: 'Karşılaştırmayı indir', exact: true }).count(), 0)
  checks.push('different_budget_records_with_same_base_hash_not_compared')
  const tampered = structuredClone(second); tampered.evidence.records[0].fields.changed = true
  await page.locator('main input[type=file]').nth(1).setInputFiles(file(tampered))
  await page.getByText('Dosya bütünlüğü doğrulanamadı', { exact: true }).waitFor()
  assert.equal(await page.getByRole('button', { name: 'Karşılaştırmayı indir', exact: true }).count(), 0)
  await page.setViewportSize({ width: 390, height: 844 })
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false)
  await page.screenshot({ path: join(out, 'comparison-mobile.png'), fullPage: true })
  checks.push('unverified_content_blocked_and_mobile_fits')
  assert.deepEqual(errors, []); assert.deepEqual(external, [])
  await writeFile(join(out, 'result.json'), JSON.stringify({ passed: true, synthetic_reviews: true, checks, page_errors: errors, external_requests: external }, null, 2))
  console.log('PASS: ' + checks.join(', '))
} catch (e) {
  await page.screenshot({ path: join(out, 'failure.png'), fullPage: true })
  await writeFile(join(out, 'failure.txt'), String(e) + '\n' + await page.locator('body').innerText())
  throw e
} finally { await browser.close() }
