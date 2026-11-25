import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'

const base = process.env.BASE, storage = process.env.TEST_STORAGE_PATH, output = process.env.OUTPUT
assert(base && storage && output && ['8788', '8791'].includes(new URL(base).port))
await mkdir(output, { recursive: true })
const get = async (p) => { const r = await fetch(base + p); assert.equal(r.status, 200); return r.json() }
const post = async (p, data) => {
  const r = await fetch(base + p, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) })
  assert.equal(r.status, 200, await r.clone().text()); return r.json()
}
assert.equal(resolve((await get('/api/operator/health')).storage_path).toLowerCase(), resolve(storage).toLowerCase())
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const context = await browser.newContext()
await context.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
const page = await context.newPage(), checks = [], errors = [], fullFetches = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('request', (r) => { if (/\/api\/operator\/cases\/[^/]+$/.test(r.url()) && r.method() === 'GET') fullFetches.push(r.url()) })
let release = () => {}, budgetId
try {
  for (const [module, plural, route] of [
    ['procurement', null, '/satin-alma-inceleme'], ['tender', 'tenders', '/ihale-inceleme'],
    ['contract', 'contracts', '/sozlesme-inceleme'], ['payment', 'payments', '/odeme-mutabakat'], ['budget', 'budgets', '/yillik-alim-siniri'],
  ]) {
    const path = plural ? '/api/operator/' + plural : '/api/procurement-legal'
    const input = plural ? await get(path + '/example') : (await get(path + '/examples')).items.find((e) => e.id === 'line_signals').payload
    const original = await post(path + '/review', { ...input, provider: 'template' })
    const key = plural ? module + '_review' : null
    const expected = key ? original[key].input : input
    const body = { session_id: original.review_session_id, expected_analysis_sha256: original.analysis_sha256, title: module + ' saved source test' }
    if (key) body['expected_' + module + '_sha256'] = original[key].review_sha256
    const saved = (await post('/api/operator/cases', body)).case
    const exported = await get('/api/operator/cases/' + saved.id + '/input')
    assert.deepEqual(plural ? exported[module + '_input'] : exported.input, expected)
    const pending = page.waitForResponse((r) => r.url().endsWith(path + '/review') && r.request().method() === 'POST')
    await page.goto(base + route + '?saved=' + saved.id)
    const response = await pending; assert.equal(response.status(), 200)
    const current = await response.json()
    if (key) assert.deepEqual(current[key].input, original[key].input)
    else assert.equal(current.case_sha256, original.case_sha256)
    checks.push({ module, original_input_restored: true, case_id: saved.id })
    if (module === 'budget') budgetId = saved.id
  }
  assert.deepEqual(fullFetches, [], 'The input endpoint must supply each module without a full-snapshot fetch')
  // Supersede a delayed saved-case load with a current example.
  let started
  const held = new Promise((r) => { started = r }), gate = new Promise((r) => { release = r })
  await page.route('**/api/operator/cases/' + budgetId + '/input', async (route) => {
    const response = await route.fetch(); started(); await gate; await route.fulfill({ response })
  })
  let staleReviews = 0
  page.on('request', (r) => { if (r.method() === 'POST' && r.url().endsWith('/budgets/review')) staleReviews++ })
  await page.goto(base + '/yillik-alim-siniri?saved=' + budgetId); await held
  await page.getByRole('button', { name: 'Örnekle dene', exact: true }).and(page.locator('[aria-haspopup="menu"]')).click()
  await page.getByRole('menuitem', { name: 'Yıllık sınır örneğiyle dene', exact: true }).click()
  const badge = page.getByText('Örnek veri · sentetik · Yıllık sınır örneği', { exact: true })
  await badge.waitFor(); release()
  await page.waitForTimeout(200)
  assert.equal(await badge.count(), 1); assert.equal(staleReviews, 0)
  assert.deepEqual(errors, [])
  await page.screenshot({ path: join(output, 'saved-source-preserved.png') })
  await writeFile(join(output, 'acceptance.json'), JSON.stringify({ checks, delayed_saved_source_rejected: true, fullFetches, errors }, null, 2))
  console.log('PASS: all five saved inputs restored; late saved input rejected')
} finally { release(); await browser.close() }
