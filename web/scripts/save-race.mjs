// Reproduces a model response arriving between save submission and save acknowledgement.
// Both the model generation and save use the real isolated local service.
import assert from 'node:assert/strict'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'
const base = process.env.BASE
const target = new URL(base)
assert(['localhost', '127.0.0.1'].includes(target.hostname) && target.port !== '8780')
assert(process.env.TEST_STORAGE_PATH && process.env.MODEL_FIXTURE)
const out = resolve(process.env.OUTPUT)
await mkdir(out, { recursive: true })
const browser = await chromium.launch({ channel: process.platform === 'win32' ? 'msedge' : undefined, headless: true })
const ctx = await browser.newContext()
await ctx.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
const page = await ctx.newPage(); page.setDefaultTimeout(60000)
const errors = []; page.on('pageerror', e => errors.push(e.message))
let releaseSave
const saveGate = new Promise(r => { releaseSave = r })
let modelRoute, modelStarted
const started = new Promise(r => { modelStarted = r })
const bounded = (p, label) => Promise.race([p, new Promise((_, reject) => { const t = setTimeout(() => reject(new Error(label + ' timed out')), 60000); t.unref() })])
try {
  const health = await (await ctx.request.get(base + '/api/operator/health')).json()
  assert.equal(resolve(health.storage_path).toLowerCase(), resolve(process.env.TEST_STORAGE_PATH).toLowerCase())
  const fixture = JSON.parse(await readFile(resolve(process.env.MODEL_FIXTURE), 'utf8'))
  const finding = fixture.model_rationales.attempts.find(a => a.mode === 'llm_draft').finding_id
  const ready = page.waitForResponse(r => r.url().endsWith('/api/procurement-legal/review') && r.request().method() === 'POST')
  await page.goto(base + '/satin-alma-inceleme?example=line_signals&bulgu=' + encodeURIComponent(finding))
  const reviewed = await (await ready).json()
  console.log('review ready')
  await page.getByText('Satın alma incelemesi sonuçları', { exact: true }).waitFor()
  await ctx.route('**/api/operator/model-rationales', route => { modelRoute = route; modelStarted() })
  await page.getByRole('button', { name: 'Kaynaklı gerekçe taslağı yaz', exact: true }).first().click()
  await bounded(started, 'model interception')
  console.log('model response held')
  let stored, saveStarted
  const savedServer = new Promise(r => { saveStarted = r })
  await ctx.route('**/api/operator/cases', async route => {
    if (route.request().method() !== 'POST') return route.continue()
    const response = await route.fetch()
    assert.equal(response.status(), 200)
    stored = await response.json(); saveStarted()
    await saveGate
    await route.fulfill({ response })
  })
  await page.keyboard.press('Control+s')
  await page.getByRole('dialog').getByRole('textbox', { name: 'İnceleme adı' }).fill('SCALE-SAVE-RACE')
  await page.getByRole('dialog').getByRole('button', { name: 'Kaydet', exact: true }).click()
  await bounded(savedServer, 'server save')
  console.log('saved old snapshot; acknowledgement held')
  assert.equal(fixture.analysis_sha256, reviewed.analysis_sha256)
  const response = await modelRoute.fetch()
  assert.equal(response.status(), 200)
  const updated = await response.json()
  assert.notEqual(updated.review_session_id, reviewed.review_session_id)
  const accepted = updated.model_rationales.attempts.find(a => a.mode === 'llm_draft')
  assert(accepted)
  await modelRoute.fulfill({ response })
  console.log('real model response delivered')
  const text = accepted.body.case_summary
  await page.getByText(text, { exact: false }).first().waitFor()
  releaseSave()
  await page.getByText('Önceki inceleme kaydedildi.', { exact: true }).waitFor()
  assert.equal(stored.case.snapshot.result.model_rationales, undefined)
  await page.getByText(text, { exact: false }).first().waitFor()
  await page.screenshot({ path: join(out, 'save-race.png') })
  assert.deepEqual(errors, [])
  await writeFile(join(out, 'result.json'), JSON.stringify({ passed: true, real_model_response: true, actual_server_save: true, changed_result_remains_unsaved: true, page_errors: errors }, null, 2))
  console.log('PASS: an earlier saved result never marks a newer model explanation as saved.')
} finally { releaseSave(); await browser.close() }
