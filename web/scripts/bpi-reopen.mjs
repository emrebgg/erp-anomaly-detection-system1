import assert from 'node:assert/strict'
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'

const base = process.env.BASE, output = resolve(process.env.OUTPUT), storage = process.env.TEST_STORAGE_PATH
assert(base && storage && process.env.EXPECTED && process.env.OUTPUT)
const expected = JSON.parse(await readFile(resolve(process.env.EXPECTED), 'utf8'))
await mkdir(output, { recursive: true })
const get = async (path) => { const r = await fetch(base + path); assert.equal(r.status, 200); return r.json() }
assert.equal(resolve((await get('/api/operator/health')).storage_path).toLowerCase(), resolve(storage).toLowerCase())
const info = await get('/api/operator/dataset-full'), prefix = '/api/operator/dataset-full/' + info.current_job_id
assert.equal(info.persistence.state, 'restored')
const job = await get(prefix), saved = await get(prefix + '/explanations')
assert.equal(job.status, 'completed'); assert.equal(job.result.analysis_sha256, expected.analysis_sha256)
assert.deepEqual(saved.attempts.at(-1), expected)
const catalog = await get('/api/operator/dataset-library')
assert.equal(catalog.persistence.state, 'restored')
const library = await get('/api/operator/dataset-library/runs/' + catalog.current_run_id)
assert.equal(library.dataset_ids.length, Number(process.env.LIBRARY_DATASETS))
const libraryReceipts = []
if (process.env.EXPECTED_LIBRARY) {
  for (const [dataset, filename] of [['eu_cartels', 'eu-cartels-written-model.json'], ['tr_budget', 'budget-written-model.json']]) {
    const original = JSON.parse(await readFile(join(resolve(process.env.EXPECTED_LIBRARY), filename), 'utf8'))
    const restored = await get(`/api/operator/dataset-library/runs/${library.run_id}/datasets/${dataset}/export`)
    assert.deepEqual(restored.explanations.at(-1), original)
    libraryReceipts.push({ dataset, whole_response_identical: true, explanation_sha256: original.explanation_sha256 })
  }
}
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
const posts = [], errors = []
page.on('request', (r) => { if (r.method() === 'POST') posts.push(r.url()) })
page.on('pageerror', (e) => errors.push(e.message))
await page.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
try {
  await page.goto(base + '/tam-veri-analizi')
  const panel = page.getByRole('region', { name: 'BPI yerel model açıklaması' })
  await panel.getByText(expected.draft[0].text, { exact: true }).waitFor()
  await panel.getByText(/Saklanan özgün BPI taraması/).waitFor()
  await panel.scrollIntoViewIfNeeded(); await page.screenshot({ path: join(output, 'bpi-restored-model.png') })
  assert.deepEqual(posts, []); assert.deepEqual(errors, [])
  const proof = { run_id: job.job_id, counts: job.result.counts, whole_latest_model_receipt_identical: true, explanation_sha256: expected.explanation_sha256, model_receipts_preserved: saved.attempts.length, actual_posts_preserved: saved.attempts.reduce((n, a) => n + a.attempt_count, 0), new_generation_on_reopen: false, browser_posts: posts, browser_errors: errors, library: { run_id: library.run_id, datasets: library.dataset_ids.length, inputs: library.processed, model_receipts: libraryReceipts } }
  await writeFile(join(output, 'bpi-reopen.json'), JSON.stringify(proof, null, 2)); console.log(JSON.stringify(proof))
} finally { await browser.close() }
