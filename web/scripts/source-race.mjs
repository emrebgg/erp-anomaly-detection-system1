// Delay genuine responses while the user chooses a newer data source.
import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'

const base = process.env.BASE, folder = process.env.TEST_STORAGE_PATH, out = resolve(process.env.OUTPUT)
assert(base && folder && process.env.OUTPUT && ['8788', '8791'].includes(new URL(base).port))
await mkdir(out, { recursive: true })
const health = await (await fetch(base + '/api/operator/health')).json()
assert.equal(resolve(health.storage_path).toLowerCase(), resolve(folder).toLowerCase())
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const context = await browser.newContext()
await context.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
const page = await context.newPage(), errors = [], reviews = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('request', (r) => { if (r.method() === 'POST' && r.url().endsWith('/review')) reviews.push(r.url()) })
let release = () => {}
try {
  let started
  const held = new Promise((r) => { started = r }), gate = new Promise((r) => { release = r })
  await page.route('**/api/operator/payments/example?kind=overallocated', async (route) => {
    const response = await route.fetch(); started(); await gate; await route.fulfill({ response })
  })
  await page.goto(base + '/odeme-mutabakat')
  const choose = async (name) => {
    await page.getByRole('button', { name: 'Örnekle dene', exact: true }).and(page.locator('[aria-haspopup="menu"]')).click()
    await page.getByRole('menuitem', { name, exact: true }).click()
  }
  await choose('Tutar farkı örneği'); await held
  await choose('Belgeli toplu ödeme örneği')
  await page.getByText('Örnek veri · sentetik · Belgeli toplu ödeme örneği', { exact: true }).waitFor()
  const completed = page.waitForResponse((r) => r.url().endsWith('/payments/example?kind=overallocated'))
  release(); await completed
  await page.waitForTimeout(150)
  assert.equal(await page.getByText('Örnek veri · sentetik · Belgeli toplu ödeme örneği', { exact: true }).count(), 1, 'Late example must not replace the newer selected source')
  await page.screenshot({ path: join(out, 'newer-source-preserved.png') })
  // A failed deep-link example must not launch a review of stale/empty data.
  await page.route('**/api/operator/payments/example?kind=balanced', (route) => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Kaynak yanıt hatası provası' }) }))
  await page.goto(base + '/odeme-mutabakat?example=balanced')
  // Approve replacing the existing unsaved example if this navigation retained it.
  const dialog = page.getByRole('dialog')
  if (await dialog.count()) await dialog.getByRole('button', { name: 'Yine de aç', exact: true }).click()
  await page.getByText('Örnek yüklenemedi', { exact: true }).waitFor()
  await page.waitForTimeout(200)
  assert.deepEqual(reviews, [], 'A failed example load must not automatically review other input')
  // A genuine import preview must not overwrite edits made while it loads.
  await page.goto(base + '/satin-alma-inceleme')
  const examples = await (await fetch(base + '/api/procurement-legal/examples')).json()
  const input = examples.items.find((e) => e.id === 'line_signals').payload
  let importStarted, importRelease, firstImport = true
  const importHeld = new Promise((r) => { importStarted = r }), importGate = new Promise((r) => { importRelease = r })
  release = importRelease
  await page.route('**/api/procurement-legal/import-preview', async (route) => {
    if (!firstImport) return route.continue()
    firstImport = false
    const response = await route.fetch(); importStarted(); await importGate; await route.fulfill({ response })
  })
  await page.locator('main input[type=file]').first().setInputFiles({ name: 'delayed.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(input)) })
  await importHeld
  await page.getByLabel('İnceleme / işlem tarihi', { exact: true }).fill('2026-10-30')
  importRelease()
  await page.getByText('Kayıtlar yükleme sırasında değişti', { exact: true }).waitFor()
  assert.equal(await page.getByLabel('İnceleme / işlem tarihi', { exact: true }).inputValue(), '2026-10-30')
  assert.equal(await page.getByText('Dosya okundu', { exact: true }).count(), 0)
  const imported = page.waitForResponse((r) => r.url().endsWith('/import-preview'))
  await page.locator('main input[type=file]').first().setInputFiles({ name: 'current.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(input)) })
  assert.equal((await imported).status(), 200)
  await page.getByText('Dosya okundu', { exact: true }).waitFor()
  assert.equal(await page.getByLabel('İnceleme / işlem tarihi', { exact: true }).inputValue(), input.context.audit_date)
  assert.deepEqual(errors, [])
  await writeFile(join(out, 'acceptance.json'), JSON.stringify({ real_response_delay: true, newest_source_preserved: true, failed_example_no_review: true, edits_during_import_preserved: true, subsequent_import_works: true, reviews, errors }, null, 2))
  console.log('PASS: newer source preserved; failed example never analyzed')
} finally { release(); await browser.close() }
