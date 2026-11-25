// Preserve an old genuine response as history, then write a current draft.
import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'
const base = process.env.BASE, out = resolve(process.env.OUTPUT), storage = process.env.TEST_STORAGE_PATH
assert(base && storage && process.env.OUTPUT)
const get = async (p) => { const r = await fetch(base + p); assert.equal(r.status, 200); return r.json() }
assert.equal(resolve((await get('/api/operator/health')).storage_path).toLowerCase(), resolve(storage).toLowerCase())
const catalog = await get('/api/operator/dataset-library'), prefix = `/api/operator/dataset-library/runs/${catalog.current_run_id}/datasets/eu_cartels`
const detailPath = prefix + '/case?case_id=2951732', before = await get(detailPath)
assert.equal(before.explanation_current, false)
const users = await get('/api/operator/cases')
await mkdir(out, { recursive: true })
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
await page.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
try {
  await page.goto(base + '/veri-kutuphanesi')
  await page.getByRole('combobox', { name: 'Sonucu incelenecek veri seti' }).selectOption('eu_cartels')
  await page.getByPlaceholder('Kaydı veya bulguyu ara').fill('2951732')
  const article = page.getByRole('article', { name: 'Veri kütüphanesi kayıt kanıtı' })
  await article.getByText('Önceki yazım sürümünden kalan taslak', { exact: true }).waitFor()
  await article.scrollIntoViewIfNeeded(); await page.screenshot({ path: join(out, 'historical-writer-warning.png') })
  const pending = page.waitForResponse((r) => r.url().endsWith('/datasets/eu_cartels/explain') && r.request().method() === 'POST', { timeout: 300000 })
  await article.getByRole('button', { name: 'Yerel modelle açıkla', exact: true }).click()
  const response = await pending; assert.equal(response.status(), 200)
  const receipt = await response.json(); await writeFile(join(out, 'actual-current-model.json'), JSON.stringify(receipt, null, 2))
  assert.equal(receipt.state, 'accepted', receipt.failure_code)
  await article.getByText(receipt.draft[0].text, { exact: true }).waitFor()
  assert.equal(await article.getByText('Önceki yazım sürümünden kalan taslak', { exact: true }).count(), 0)
  const after = await get(detailPath)
  assert.equal(after.explanation_current, true); assert.deepEqual(after.explanation, receipt)
  assert.equal(after.analysis_sha256, before.analysis_sha256); assert.deepEqual(await get('/api/operator/cases'), users)
  await article.getByText(receipt.draft[0].text, { exact: true }).scrollIntoViewIfNeeded()
  await page.screenshot({ path: join(out, 'current-source-bound-model.png') })
  await writeFile(join(out, 'acceptance.json'), JSON.stringify({ old_receipt_sha256: before.explanation.explanation_sha256, new_receipt_sha256: receipt.explanation_sha256, old_version_identified: true, new_version_current: true, analysis_sha256_unchanged: true, actual_generation_posts: receipt.attempt_count, user_records_unchanged: true }, null, 2))
  console.log('PASS: historical warning, actual current draft, unchanged analysis and user cases')
} finally { await browser.close() }
