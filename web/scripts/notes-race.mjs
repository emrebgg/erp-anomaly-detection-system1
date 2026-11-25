// Hold the first real save acknowledgement while the user keeps typing.
import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'
const base = process.env.BASE, folder = process.env.TEST_STORAGE_PATH, out = resolve(process.env.OUTPUT)
assert(base && folder && process.env.OUTPUT && ['127.0.0.1','localhost'].includes(new URL(base).hostname) && ['8788','8791'].includes(new URL(base).port))
await mkdir(out, { recursive: true })
const get = async (p) => { const r = await fetch(base + p); assert.equal(r.status, 200); return r.json() }
const post = async (p, body) => { const r = await fetch(base + p, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }); assert.equal(r.status, 200); return r.json() }
assert.equal(resolve((await get('/api/operator/health')).storage_path).toLowerCase(), resolve(folder).toLowerCase())
const example = (await get('/api/procurement-legal/examples')).items.find((e) => e.id === 'line_signals').payload
const reviewed = await post('/api/procurement-legal/review', { ...example, provider: 'template' })
const { case: stored } = await post('/api/operator/cases', { session_id: reviewed.review_session_id, expected_analysis_sha256: reviewed.analysis_sha256, title: 'Not eşzamanlı kayıt provası' })
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const context = await browser.newContext()
await context.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
const page = await context.newPage(), endpoint = `/api/operator/cases/${stored.id}`
let release, started
const gate = new Promise((r) => { release = r }), firstSaved = new Promise((r) => { started = r })
let first = true
await page.route('**' + endpoint, async (route) => {
  if (route.request().method() !== 'PATCH' || !first) return route.continue()
  first = false
  const response = await route.fetch()
  started(); await gate; await route.fulfill({ response })
})
try {
  await page.goto(base + '/dosyalar/' + stored.id)
  const notes = page.getByRole('textbox', { name: 'Notlar', exact: true })
  await notes.fill('İlk sürüm'); await page.getByRole('heading', { level: 1 }).click()
  await firstSaved
  const final = 'İlk sürüm\nKayıt sürerken yazılan yeni not'
  await notes.fill(final); release()
  await page.waitForResponse((r) => r.url().endsWith(endpoint) && r.request().method() === 'PATCH')
  await page.waitForFunction(() => document.body.innerText.includes('Kaydedildi'))
  assert.equal(await notes.inputValue(), final, 'Acknowledging an older save must not erase newer input')
  await page.waitForFunction(async (p) => (await (await fetch(p)).json()).notes.includes('Kayıt sürerken'), endpoint)
  assert.equal((await get(endpoint)).notes, final)
  await page.reload(); assert.equal(await notes.inputValue(), final)
  // A refused status update must never show a success notification.
  await page.route('**' + endpoint, async (route) => {
    if (route.request().method() === 'PATCH') return route.fulfill({ status: 409, contentType: 'application/json', body: JSON.stringify({ detail: 'Eşzamanlı durum değişikliği provası' }) })
    return route.continue()
  })
  await page.getByRole('button', { name: 'Açık', exact: true }).click()
  await page.getByRole('menuitem', { name: 'İnceleniyor', exact: true }).click()
  await page.getByText('Kayıt başka bir pencerede değişti', { exact: true }).waitFor()
  assert.equal(await page.getByText('Durum: İnceleniyor', { exact: true }).count(), 0)
  assert.equal((await get(endpoint)).status, 'open')
  await page.screenshot({ path: join(out, 'notes-preserved.png') })
  await writeFile(join(out, 'acceptance.json'), JSON.stringify({ case_id: stored.id, concurrent_text_preserved: true, final_database_notes_equal: true, reopened_notes_equal: true, rejected_status_never_reported_success: true }, null, 2))
  console.log('PASS: typing during save preserved in UI, database and reload')
} finally { release(); await browser.close() }
