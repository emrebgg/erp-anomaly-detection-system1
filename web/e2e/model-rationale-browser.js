// Run with playwright-cli run-code --filename against an isolated fake-provider app.
// All case names and the single human grade are synthetic UI-test annotations.
// eslint-disable-next-line no-unused-expressions -- Playwright CLI invokes this function.
async (page) => {
  const check = (value, message) => { if (!value) throw Error(message) }
  const base = 'http://127.0.0.1:8794'
  const output = 'output/playwright/model-rationale-v110-controlled'
  const errors = []
  let modelCalls = 0
  page.setDefaultTimeout(120000)
  page.on('dialog', dialog => dialog.accept())
  page.on('pageerror', error => errors.push(error.message))
  page.on('request', request => { if (request.method() === 'POST' && request.url().endsWith('/api/operator/model-rationales')) modelCalls++ })
  await page.goto(base+'/satin-alma-inceleme?example=approval_sequence')
  await page.getByRole('button', { name:'İncelemeyi başlat', exact:true }).click()
  await page.getByTestId('model-rationale-panel').waitFor()
  const title = 'SENTETIK eşzamanlı kayıt ve LLM taslağı'
  await page.getByRole('textbox', { name:'İnceleme adı', exact:true }).fill(title)
  let releaseSave, captureSave, oldCase
  const heldSave = new Promise(resolve => { releaseSave = resolve })
  const captured = new Promise(resolve => { captureSave = resolve })
  let first = true
  await page.route('**/api/operator/cases', async route => {
    if (route.request().method() !== 'POST' || !first) return route.continue()
    first = false
    const response = await route.fetch()
    oldCase = (await response.json()).case
    captureSave()
    await heldSave
    await route.fulfill({ response })
  })
  await page.getByRole('button', { name:'İncelemeyi kaydet', exact:true }).click()
  await captured
  const produced = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/api/operator/model-rationales'))
  await page.getByRole('button', { name:'Kaynaklı gerekçe taslağı yaz', exact:true }).click()
  const response = await produced
  check(response.status() === 200, 'Draft request failed')
  const next = await response.json()
  const attempt = next.model_rationales.attempts.at(-1)
  if (attempt.mode !== 'llm_draft') {
    releaseSave()
    await page.getByRole('button', { name:'İstek, yanıt ve atıf kaydını indir', exact:true }).waitFor()
    await downloadJSON('İstek, yanıt ve atıf kaydını indir','rejected-model-receipt.json')
    throw Error('Controlled draft was rejected: '+attempt.failure_code)
  }
  check(attempt.telemetry.model_digest === 'a'.repeat(64), 'This UI regression must use the controlled provider')
  await page.getByText(attempt.body.case_summary, { exact:true }).waitFor()
  const oldResponse = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/api/operator/cases'))
  releaseSave()
  await oldResponse
  await page.getByRole('button', { name:'İncelemeyi kaydet', exact:true }).waitFor({ state:'visible' })
  await page.waitForFunction(() => ![...document.querySelectorAll('button')].some(b => b.textContent.includes('Kaydediliyor')))
  check(await page.getByRole('textbox', { name:'İnceleme adı', exact:true }).inputValue() === title, 'Typed title was lost')
  check(await page.getByRole('link', { name:'Dosyayı aç', exact:true }).count() === 0, 'Old save falsely marked the new draft saved')
  check(!oldCase.snapshot.result.model_rationales, 'Earlier snapshot was mutated')
  const savedResponse = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/api/operator/cases'))
  await page.getByRole('button', { name:'İncelemeyi kaydet', exact:true }).click()
  const saved = (await (await savedResponse).json()).case
  check(saved.id !== oldCase.id && saved.snapshot.result.model_rationales.bundle_sha256 === next.model_rationales.bundle_sha256, 'New draft was not saved separately')
  await page.getByRole('link', { name:'Dosyayı aç', exact:true }).click()
  await page.getByText(attempt.body.case_summary, { exact:true }).waitFor()
  const report = await page.request.get(base+'/api/operator/cases/'+saved.id+'/report')
  check(report.ok() && (await report.text()).includes('metnin anlamı ve hukuki yeterliliği bağımsız doğrulanmadı'), 'Report lost draft provenance')
  await page.screenshot({ path:output+'/saved-desktop.png', fullPage:true })
  await page.setViewportSize({ width:390, height:844 })
  check(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth+1), 'Mobile layout overflows')
  await page.screenshot({ path:output+'/saved-mobile.png', fullPage:true })
  await page.setViewportSize({ width:1440, height:1000 })
  async function downloadJSON(button, file) {
    const waiting = page.waitForEvent('download')
    await page.getByRole('button', { name:button, exact:true }).click()
    const download = await waiting
    await download.saveAs(output+'/'+file)
    const stream = await download.createReadStream()
    stream.setEncoding('utf8')
    let text = ''
    for await (const chunk of stream) text += chunk
    return JSON.parse(text)
  }
  const receipt = await downloadJSON('İstek, yanıt ve atıf kaydını indir','raw-model-receipt.json')
  check(receipt.model_rationales.bundle_sha256 === next.model_rationales.bundle_sha256, 'Receipt changed')
  await page.getByText('İnsan değerlendirmesi için dosya hazırla', { exact:true }).click()
  const blind = await downloadJSON('Değerlendirme dosyasını indir','blind-review.json')
  check(!blind.analysis && !JSON.stringify(blind).includes('model_rationales'), 'Blind export leaks model prose')
  await page.getByRole('combobox', { name:'Değerlendirme dosyasının içeriği', exact:true }).selectOption('reasoning_review')
  const full = await downloadJSON('Değerlendirme dosyasını indir','full-review.json')
  check(full.analysis.result.model_rationales.bundle_sha256 === next.model_rationales.bundle_sha256, 'Full export lost model prose')
  check(full.review.case_assessment.model_draft === null, 'Human draft grade must start blank')
  await page.getByRole('button', { name:'Bu sonucu değerlendir', exact:true }).click()
  await page.getByRole('combobox', { name:'Modelin yazdığı gerekçe taslağının değerlendirmesi', exact:true }).selectOption('partially_correct')
  const graded = await downloadJSON('Görüş dosyasını indir','synthetic-human-grade.json')
  check(graded.review.case_assessment.model_draft === 'partially_correct' && graded.expert_validated === false, 'Human grade was lost or promoted')
  check(graded.review.case_assessment.model_selection === null, 'Prose generation was mistaken for model selection')
  await page.screenshot({ path:output+'/human-grade.png', fullPage:true })
  check(errors.length === 0, 'Browser errors: '+errors.join('; '))
  check(modelCalls === 1, 'Saving or exports unexpectedly called the model')
  return { passed:true, model_requests:modelCalls, actual_model_calls:0, provider:'controlled-test-provider', mode:attempt.mode, telemetry:attempt.telemetry,
    saved_case_id:saved.id, prior_snapshot_preserved:true, delayed_save_guard:true, typed_title_preserved:true,
    saved_reopened_reported:true, raw_receipt:true, blind_and_full_exports:true, separate_human_grade:true,
    mobile_390_no_overflow:true, browser_errors:errors.length, independent_legal_validation:false }
}
