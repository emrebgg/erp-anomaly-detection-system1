// Rehearses the professor meeting with real local APIs, Ollama, UI actions and exports.
import assert from 'node:assert/strict'
import { mkdir, writeFile, readFile } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { chromium } from 'playwright'

const base = process.env.BASE, storage = process.env.TEST_STORAGE_PATH
assert(base && storage && process.env.OUTPUT)
const origin = new URL(base)
assert(['localhost', '127.0.0.1'].includes(origin.hostname) && origin.port !== '8780')
const out = resolve(process.env.OUTPUT)
for (const folder of ['', 'ornekler', 'raporlar', 'ekranlar', 'kanitlar']) await mkdir(join(out, folder), { recursive: true })
const get = async path => { const r = await fetch(base + path); assert.equal(r.status, 200); return r.json() }
const health = await get('/api/operator/health')
assert.equal(resolve(health.storage_path).toLowerCase(), resolve(storage).toLowerCase())
assert.equal((await get('/api/operator/model-status')).state, 'available')
const examples = (await get('/api/procurement-legal/examples')).items
const processExample = await get('/api/operator/process-example')
const inputs = {
  '01-miktar-fiyat-farki.json': examples.find(x => x.id === 'line_signals').payload,
  '02-eslesen-kayitlar.json': examples.find(x => x.id === 'line_consistent').payload,
  '03-surec-kaydi.json': processExample.target,
  '04-gecmis-kayitlar.json': processExample.options.reference,
  '05-yillik-alim.json': await get('/api/operator/budgets/example'),
}
for (const [name, value] of Object.entries(inputs)) await writeFile(join(out, 'ornekler', name), JSON.stringify(value, null, 2))
const browser = await chromium.launch({ channel: process.platform === 'win32' ? 'msedge' : undefined, headless: true })
const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR', acceptDownloads: true })
const page = await ctx.newPage(); page.setDefaultTimeout(30000)
const errors = [], external = [], checks = [], stored = []
page.on('pageerror', e => errors.push(e.message))
await ctx.route('**/*', async route => {
  const url = route.request().url()
  if (/^https?:/.test(url) && new URL(url).origin !== origin.origin) { external.push(url); await route.abort() }
  else await route.continue()
})
const pendingPost = path => {
  const pending = page.waitForResponse(r => r.url().endsWith(path) && r.request().method() === 'POST', { timeout: 240000 })
  pending.catch(() => {})
  return pending
}
const response = async pending => { const r = await pending; assert.equal(r.status(), 200, await r.text()); return r.json() }
const screenshot = name => page.screenshot({ path: join(out, 'ekranlar', name + '.png') })
const record = (check, data = {}) => { checks.push({ check, passed: true, ...data }); console.log(JSON.stringify(checks.at(-1))) }
async function save(title) {
  await page.keyboard.press('Control+s')
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('textbox', { name: 'İnceleme adı', exact: true }).fill(title)
  await dialog.locator('#save-actor').fill('Sentetik toplantı provası')
  const pending = pendingPost('/api/operator/cases')
  await dialog.getByRole('button', { name: 'Kaydet', exact: true }).click()
  const value = await response(pending)
  await page.getByText('İnceleme bu bilgisayara kaydedildi.', { exact: true }).waitFor()
  stored.push({ title, id: value.case.id })
  return value.case
}
async function upload(name) {
  const pending = pendingPost('/api/procurement-legal/import-preview')
  await page.locator('main input[type=file]').first().setInputFiles(join(out, 'ornekler', name))
  await response(pending)
  const review = pendingPost('/api/procurement-legal/review')
  await page.locator('main').getByRole('button', { name: /^İncelemeyi başlat/ }).click()
  const value = await response(review)
  await page.getByText('Satın alma incelemesi sonuçları', { exact: true }).waitFor()
  return value
}
try {
  let mainCase, draft
  if (!process.env.RESUME_MODEL_CASE) {
  await page.goto(base + '/')
  await page.getByRole('button', { name: 'Başlayalım', exact: true }).click()
  await page.getByRole('button', { name: 'Turu geç', exact: true }).click()
  await screenshot('01-baslangic')
  await page.getByRole('link', { name: 'Yardım ve yedek', exact: true }).click()
  await page.locator('main').getByText('Model hazır', { exact: true }).first().waitFor()
  await screenshot('02-model-hazir')
  record('fresh_onboarding_and_model_readiness_screen')
  await page.getByRole('link', { name: 'Başlangıç', exact: true }).first().click()
  let pending = pendingPost('/api/procurement-legal/review')
  await page.locator('main').getByRole('button', { name: 'Örnekle dene', exact: true }).first().click()
  const baseline = await response(pending)
  await page.getByText('Satın alma incelemesi sonuçları', { exact: true }).waitFor()
  assert.deepEqual(baseline.findings.map(f => f.control).sort(), ['line_acceptance', 'line_price', 'line_quantity'])
  record('template_three_document_line_findings', { findings: baseline.findings.map(f => ({ id: f.id, title: f.title })) })
  await screenshot('03-uc-bulgu')
  await page.getByRole('button', { name: 'Verileri düzenle', exact: true }).click()
  await page.locator('#provider').click()
  pending = pendingPost('/api/procurement-legal/review')
  await page.locator('main').getByRole('button', { name: /^Değişikliklerle yeniden incele/ }).click()
  let result = await response(pending)
  assert.deepEqual(result.findings, baseline.findings)
  assert.equal(result.legal_reasoning.mode, 'llm_selection')
  await writeFile(join(out, 'kanitlar', 'model-selection.json'), JSON.stringify(result, null, 2))
  record('real_model_selection_preserves_computed_findings', { attempts: result.legal_reasoning.attempts })
  const f = result.findings.find(f => f.control === 'line_acceptance')
  await page.getByRole('option').filter({ hasText: f.title }).click()
  const references = page.getByRole('button', { name: 'Eşleme sınırı, tarih doğrulaması ve kaynak alıntıları', exact: true })
  if (await references.count()) await references.first().click()
  await screenshot('04-kaynak-ve-olgular')
  pending = pendingPost('/api/operator/model-rationales')
  await page.getByRole('button', { name: 'Kaynaklı gerekçe taslağı yaz', exact: true }).first().click()
  result = await response(pending)
  draft = result.model_rationales.attempts.at(-1)
  assert.equal(draft.mode, 'llm_draft')
  await writeFile(join(out, 'kanitlar', 'model-draft.json'), JSON.stringify(result, null, 2))
  await page.getByText(draft.body.case_summary, { exact: false }).first().waitFor()
  pending = pendingPost('/api/operator/rag-rationales')
  await page.getByRole('button', { name: 'Açıklama yaz', exact: true }).click()
  result = await response(pending)
  await writeFile(join(out, 'kanitlar', 'rag-result.json'), JSON.stringify(result, null, 2))
  const ragAttempt = result.rag_rationales.attempts.at(-1)
  assert(['llm_draft', 'rejected'].includes(ragAttempt.status))
  assert.equal(ragAttempt.attempts, 1)
  assert.deepEqual(result.findings, baseline.findings)
  if (ragAttempt.status === 'rejected') {
    assert(ragAttempt.failure_code)
    assert.equal(ragAttempt.output, null)
    await page.getByText(draft.body.case_summary, { exact: false }).first().waitFor()
  }
  record('real_rag_generation_and_safe_validation', { status: ragAttempt.status, failure_code: ragAttempt.failure_code, findings_unchanged: true })
  mainCase = await save('01 · Miktar ve fiyat farkı · Model açıklamalı')
  await writeFile(join(out, 'kanitlar', 'model-case.json'), JSON.stringify(mainCase, null, 2))
  await page.goto(base + '/dosyalar/' + mainCase.id + '?bulgu=' + encodeURIComponent(f.id))
  await page.getByText(draft.body.case_summary, { exact: false }).first().waitFor()
  const statusPatch = page.waitForResponse(r => r.request().method() === 'PATCH' && r.url().endsWith('/api/operator/cases/' + mainCase.id))
  await page.getByRole('button', { name: 'İncelemeye al', exact: true }).click()
  assert.equal((await statusPatch).status(), 200)
  const note = 'Sentetik toplantı örneği. Asıl kabul ve ödeme belgeleri incelenmelidir.'
  const patch = page.waitForResponse(r => r.request().method() === 'PATCH' && r.url().endsWith('/api/operator/cases/' + mainCase.id))
  await page.getByRole('textbox', { name: 'Notlar', exact: true }).fill(note)
  await page.getByRole('heading', { level: 1 }).click()
  assert.equal((await patch).status(), 200)
  await screenshot('05-kayitli-aciklama')
  } else {
    const previous = JSON.parse(await readFile(process.env.RESUME_MODEL_CASE, 'utf8'))
    mainCase = await get('/api/operator/cases/' + previous.id)
    draft = mainCase.snapshot.result.model_rationales.attempts.find(a => a.mode === 'llm_draft')
    assert(draft)
    await ctx.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
    await page.goto(base + '/dosyalar/' + mainCase.id + '?bulgu=A3')
    await page.getByText(draft.body.case_summary, { exact: false }).first().waitFor()
    stored.push({ title: mainCase.title, id: mainCase.id })
    record('resumed_actual_model_case_for_export_followup_regression', { case_id: mainCase.id })
  }
  for (const [label, ext] of [['PDF rapor', 'pdf'], ['Word rapor', 'docx'], ['Excel çalışma kitabı', 'xlsx'], ['Yönetici özeti · PDF', 'ozet.pdf']]) {
    await page.locator('main').getByRole('button', { name: 'Dışa aktar', exact: true }).click()
    const downloading = page.waitForEvent('download')
    downloading.catch(() => {})
    await page.getByRole('menuitem', { name: label, exact: true }).click()
    await (await downloading).saveAs(join(out, 'raporlar', '01-inceleme.' + ext))
  }
  for (const [label, name] of [['Yalnız kayıtlar ve kaynaklar', '01-kor-ilk-gorus.json'], ['Otomatik sonuç dahil', '02-aciklamali-gorus.json']]) {
    await page.getByRole('button', { name: 'Diğer işlemler', exact: true }).click()
    await page.getByRole('menuitem', { name: 'İnsan değerlendirmesi için dosya hazırla', exact: true }).click()
    const downloading = page.waitForEvent('download')
    downloading.catch(() => {})
    await page.getByRole('dialog').getByRole('button').filter({ hasText: label }).click()
    await (await downloading).saveAs(join(out, 'raporlar', name))
  }
  record('saved_real_draft_and_rag_reopen_with_four_reports_and_two_packets')
  await page.goto(base + '/degerlendirme')
  await page.locator('main input[type=file]').setInputFiles(join(out, 'raporlar', '02-aciklamali-gorus.json'))
  await page.getByText('Otomatik bulgu, dayanaklar ve model metni', { exact: true }).last().click()
  await page.getByText(draft.body.case_summary, { exact: false }).first().waitFor()
  await screenshot('06-insan-degerlendirmesi')
  record('actual_model_text_visible_to_human_reviewer')
  await page.goto(base + '/satin-alma-inceleme?new=1')
  const balanced = await upload('02-eslesen-kayitlar.json')
  assert(!balanced.findings.some(f => ['line_quantity', 'line_price', 'line_acceptance'].includes(f.control)))
  await save('02 · Eşleşen belgeler · Kontrol karşılaştırması')
  await screenshot('07-eslesen-belgeler')
  record('matching_document_control_has_no_quantity_price_acceptance_signal')
  await page.goto(base + '/satin-alma-inceleme?new=1')
  await upload('03-surec-kaydi.json')
  await page.getByRole('tab', { name: 'Süreç ve ML', exact: true }).click()
  await page.getByRole('button', { name: 'Bu örneğin geçmişini kullan', exact: true }).click()
  const pending = pendingPost('/api/operator/process-review')
  await page.getByRole('button', { name: 'Süreci incele', exact: true }).click()
  const processResult = await response(pending), learning = processResult.process_review.learning
  assert.equal(learning.method, 'isolation_forest_with_held_out_calibration')
  assert(learning.models.some(m => m.state === 'fitted'))
  assert(learning.scores.some(s => s.flag))
  const processCase = await save('03 · Süreç ve ML · Ayrı öğrenme ve kalibrasyon')
  await writeFile(join(out, 'kanitlar', 'process-case.json'), JSON.stringify(processCase, null, 2))
  await screenshot('08-surec-ve-ml')
  record('actual_process_learning_and_held_out_calibration', { models: learning.models.map(m => ({ state: m.state, train: m.train_process_ids.length, calibration: m.calibration_process_ids.length })), scores: learning.scores.map(s => ({ process_id: s.process_id, score: s.score, threshold: s.threshold, flag: s.flag })) })
  await page.setViewportSize({ width: 390, height: 844 })
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false)
  await screenshot('09-mobil')
  assert.deepEqual(errors, []); assert.deepEqual(external, [])
  await writeFile(join(out, 'kanitlar', 'rehearsal.json'), JSON.stringify({ passed: true, synthetic: true, resumed_model_case: !!process.env.RESUME_MODEL_CASE, real_model_calls: !process.env.RESUME_MODEL_CASE, legal_semantic_validation: false, app_url: base, cases: stored, checks, page_errors: errors, external_requests: external }, null, 2))
  console.log('PASS: meeting rehearsal' + (process.env.RESUME_MODEL_CASE ? ' from saved actual model case' : ' including actual model calls'))
} catch (e) {
  await screenshot('hata')
  await writeFile(join(out, 'kanitlar', 'failure.txt'), String(e) + '\n' + await page.locator('body').innerText())
  throw e
} finally { await browser.close() }
