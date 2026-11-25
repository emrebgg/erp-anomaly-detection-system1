import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { chromium } from 'playwright'

const { BASE, TEST_STORAGE_PATH, RUN_ID, OUTPUT } = process.env
assert(BASE && TEST_STORAGE_PATH && RUN_ID && OUTPUT)
const write = process.env.PHASE === 'isolated-write'
await mkdir(OUTPUT, { recursive: true })
const root = `/api/operator/invoice-dossiers/runs/${RUN_ID}`
const get = async path => { const r = await fetch(BASE + path); assert.equal(r.status, 200, path); return r.json() }
assert.equal(resolve((await get('/api/operator/health')).storage_path).toLowerCase(), resolve(TEST_STORAGE_PATH).toLowerCase())
const before = await get(root), state = await get(root + '/evaluation')
assert.equal(state.sample.actual_size, 40)
assert.equal(state.sample.entries.filter(e => e.has_draft).length, 40)
assert.equal(state.audit_stale, false)
assert.equal(state.audit.dossiers_checked, 1571)
assert.equal(state.audit.actual_model_texts_checked, 43)
assert.equal(state.audit.unavailable_dossiers, 0)
assert.equal(state.sample.target_labels_hidden, true)
assert(state.sample.entries.every(e => !('outcome' in e)))
const browser = await chromium.launch({ channel: 'msedge', headless: true })
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', acceptDownloads: true })
  await context.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
  const page = await context.newPage(), errors = [], mutations = [], layouts = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('request', r => { if (r.method() === 'POST') mutations.push(r.url()) })
  await page.goto(`${BASE}/arastirmaci-kontrolu?tarama=${RUN_ID}`)
  await page.getByRole('heading', { name: 'Araştırmacı kontrolü', exact: true }).waitFor()
  await page.getByRole('heading', { name: '40 sabit kontrol örneği', exact: true }).waitFor()
  await page.getByRole('heading', { name: 'Araştırmacı değerlendirmesi', exact: true }).waitFor()
  assert.equal(await page.getByRole('navigation', { name: 'Kontrol örnekleri' }).getByRole('button').count(), 40)
  assert.equal(await page.locator('[aria-label="Kapsam kontrol matrisi"] h3').count(), 6)
  await page.getByRole('heading', { name: 'Otomatik kontrolün gerçek kapsamı' }).waitFor()
  await page.getByText('Hedef etiketleri bu görünümde gizli', { exact: true }).waitFor()
  for (const width of [375, 768, 1440, 1920]) {
    await page.setViewportSize({ width, height: 1000 })
    const scroll = await page.evaluate(() => document.documentElement.scrollWidth)
    assert(scroll <= width, `${width}: ${scroll}`); layouts.push({ width, scroll })
  }
  await page.setViewportSize({ width: 1440, height: 1000 })
  await page.screenshot({ path: join(OUTPUT, '01-researcher-overview.png') })
  await page.getByRole('heading', { name: 'Kontrol sonuçları', exact: true }).scrollIntoViewIfNeeded()
  await page.screenshot({ path: join(OUTPUT, '02-real-checks.png') })
  let negativeId
  for (const entry of state.sample.entries) {
    const detail = await get(root + '/evaluation/record?' + new URLSearchParams({ record_id: entry.record_id }))
    assert(!('source_label' in detail.inference)); assert(!('source_label' in detail)); assert(!('outcome' in detail))
    assert.equal(detail.drafts.length, 1)
    if (!detail.inference.predicted && !negativeId) negativeId = entry.record_id
  }
  assert(negativeId)
  await page.getByRole('navigation', { name: 'Kontrol örnekleri' }).getByRole('button').filter({ hasText: negativeId }).click()
  await page.getByText('Modelin eşik altı kararı', { exact: true }).waitFor()
  const downloadEvent = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Araştırmacı paketini indir', exact: true }).click()
  await (await downloadEvent).saveAs(join(OUTPUT, 'researcher-bundle.zip'))
  await page.reload()
  await page.getByRole('heading', { name: 'Araştırmacı değerlendirmesi', exact: true }).waitFor()
  assert.equal(mutations.length, 0, 'GET, navigation and download must not generate or approve anything')
  if (write) {
    assert(resolve(TEST_STORAGE_PATH).toLowerCase().includes('researcher-evaluation-v1'), 'write only in isolated test profile')
    const id = page.getByLabel('İnceleyen', { exact: true }), notes = page.getByLabel('İnceleme notları', { exact: true })
    await id.fill('Akış testi — uzman değil'); await notes.fill('Kalıcı saklama testi; bütün ölçütler bekliyor.')
    let response = page.waitForResponse(r => r.url().endsWith('/evaluation/review') && r.request().method() === 'POST')
    await page.getByRole('button', { name: 'Araştırmacı formunu kaydet', exact: true }).click()
    assert.equal((await response).status(), 200)
    await page.reload(); await page.getByLabel('İnceleyen', { exact: true }).waitFor()
    assert.equal(await page.getByLabel('İnceleyen', { exact: true }).inputValue(), 'Akış testi — uzman değil')
    // Leave this isolated profile pending and blank; history records the flow test.
    await page.getByLabel('İnceleyen', { exact: true }).fill(''); await page.getByLabel('İnceleme notları', { exact: true }).fill('')
    response = page.waitForResponse(r => r.url().endsWith('/evaluation/review') && r.request().method() === 'POST')
    await page.getByRole('button', { name: 'Araştırmacı formunu kaydet', exact: true }).click(); assert.equal((await response).status(),200)
    response = page.waitForResponse(r => r.url().endsWith('/evaluation/reveal') && r.request().method() === 'POST')
    await page.getByRole('button', { name: 'Hedef etiketlerini aç ve kaydet', exact: true }).click(); assert.equal((await response).status(),200)
    await page.getByText('Hedef etiketleri açıldı', { exact: true }).waitFor()
    await page.reload(); await page.getByText('Hedef etiketleri açıldı', { exact: true }).waitFor()
    const opened = await get(root + '/evaluation')
    assert.equal(opened.sample.target_labels_hidden, false)
    assert.deepEqual(Object.fromEntries(['tp','fp','fn','tn'].map(k => [k,opened.sample.entries.filter(e => e.outcome===k).length])), { tp:10,fp:10,fn:10,tn:10 })
  }
  const after = await get(root)
  assert.equal(after.llm_accepted, before.llm_accepted); assert.equal(after.human_complete, 0)
  assert.deepEqual(after.scan, before.scan); assert.deepEqual(errors, [])
  await writeFile(join(OUTPUT, 'browser-proof.json'), JSON.stringify({ passed:true, phase:write?'isolated-write':'source-read',
    run_id:RUN_ID, sample_size:40, actual_sample_drafts:40, labels_hidden_initially:true, reload_does_not_generate:true,
    raw_bundle_downloaded:true, researcher_form_save_reload:write, explicit_reveal_persists:write, layouts, page_errors:errors,
    llm_accepted:after.llm_accepted, human_complete:after.human_complete }, null, 2))
  console.log(JSON.stringify({ passed:true, layouts, real_drafts:after.llm_accepted, source_unchanged:!write }))
} finally { await browser.close() }
