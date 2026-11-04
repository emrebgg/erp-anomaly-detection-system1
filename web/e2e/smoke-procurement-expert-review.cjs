// Human entries below are explicitly fabricated UI-test annotations, not expert labels.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { createHash } = require('node:crypto')
const { chromium } = require('playwright-core')
const base = (process.argv[2] || 'http://127.0.0.1:8775').replace(/\/$/, '')
const digest = value => createHash('sha256').update(JSON.stringify(value)).digest('hex')

async function main() {
  const output = path.resolve(__dirname, '../../output/playwright/procurement-expert-review')
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'tr-TR' })
  const page = await context.newPage(); page.setDefaultTimeout(45000)
  const errors = [], postCalls = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('request', r => { if (r.method() === 'POST' && r.url().includes('/api/')) postCalls.push({ url: r.url(), body: r.postDataJSON() }) })
  const form = page.getByTestId('human-review-form')
  async function run() {
    const responseWait = page.waitForResponse(r => r.url().endsWith('/api/procurement-legal/review') && r.request().method() === 'POST')
    await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).click()
    const response = await responseWait; assert.equal(response.status(), 200)
    const result = await response.json(); await page.getByTestId('procurement-results').waitFor(); return result
  }
  async function openExpert() {
    await page.getByText('Uzman değerlendirmesi için paket hazırla', { exact: true }).click()
    await page.getByRole('button', { name: 'İnsan görüşü yaz / yükle', exact: true }).click()
    await page.getByTestId('expert-review-workspace').waitFor()
  }
  async function save(name, button = 'Değerlendirmeli paketi indir') {
    const pending = page.waitForEvent('download'); await page.getByRole('button', { name: button, exact: true }).click()
    const download = await pending; const location = path.join(output, name); await download.saveAs(location)
    return { packet: JSON.parse(fs.readFileSync(location, 'utf8')), location }
  }
  async function upload(value, name = 'human-review.json') {
    const buffer = Buffer.isBuffer(value) ? value : Buffer.from(typeof value === 'string' ? value : JSON.stringify(value))
    await page.getByLabel('Doldurulan uzman paketi', { exact: true }).setInputFiles({ name, mimeType: 'application/json', buffer })
  }
  try {
    await page.goto(`${base}/satin-alma-inceleme?example=public_signals`)
    await page.getByRole('button', { name: 'İncelemeyi başlat', exact: true }).waitFor()
    const result = await run(); assert.ok(result.findings.length > 1); await openExpert()
    await page.getByRole('button', { name: 'İnsan değerlendirmesine başla', exact: true }).click(); await form.waitFor()
    assert.equal(await form.getByLabel('Değerlendiren kişi', { exact: true }).inputValue(), '')
    assert.equal(await form.getByLabel('İşlem / anomali işareti', { exact: true }).inputValue(), '')
    assert.equal(await form.getByLabel('LLM gerekçesinin doğruluğu', { exact: true }).count(), 0)
    await form.getByText('Bu pakette LLM taslağı yok. Hesaplanan gözlem, LLM gerekçesi olarak puanlanmaz.', { exact: true }).waitFor()
    await form.getByLabel('Değerlendiren kişi', { exact: true }).fill('Arayüz testi incelemecisi')
    await form.getByLabel('Uzmanlık / görev', { exact: true }).fill('Deneme kaydı; uzman kimliği doğrulanmadı')
    await form.getByLabel('Değerlendirme tarihi', { exact: true }).fill('2026-11-01')
    await form.getByLabel('İncelenen konu', { exact: true }).fill('Belge kimliği · yalnız arayüz testi')
    await form.getByLabel('İşlem / anomali işareti', { exact: true }).selectOption('supported')
    await form.getByLabel('Mevzuat ile olay arasındaki ilişki', { exact: true }).selectOption('supported')
    await form.getByLabel('Değerlendirme gerekçesi', { exact: true }).fill('Bu not yalnız yazma ve geri yükleme akışını sınar; gerçek uzman değerlendirmesi değildir.')
    await form.getByText('Dayanak kayıtlarını seç · 0', { exact: true }).click()
    await form.getByLabel('Dayanak I1', { exact: true }).check()
    await form.getByText('İlişkilendirilen mevzuatı seç · 0', { exact: true }).click()
    await form.getByLabel('Mevzuat TR-213-230', { exact: true }).check()
    await form.getByLabel('Ek belge veya bilgi ihtiyacı', { exact: true }).fill('Asıl fatura kimliği ve aktarım günlüğü')
    await form.getByRole('button', { name: 'Belge ihtiyacını ekle', exact: true }).click()
    assert.ok((await form.getByTestId('human-review-progress').innerText()).startsWith(`1/${result.findings.length+1}`))
    await form.getByLabel('Değerlendirilen bölüm', { exact: true }).selectOption(result.findings[0].id)
    assert.equal(await form.getByLabel('Değerlendirme gerekçesi', { exact: true }).inputValue(), '', 'No model text may prefill human notes')
    await form.getByLabel('İşlem / anomali işareti', { exact: true }).selectOption('uncertain')
    await form.getByLabel('Mevzuat ile olay arasındaki ilişki', { exact: true }).selectOption('uncertain')
    await form.getByLabel('Değerlendirme gerekçesi', { exact: true }).fill('Yalnız test: asıl belge olmadan karar verilemez.')
    await form.getByLabel('Değerlendirilen bölüm', { exact: true }).selectOption('case')
    await page.getByRole('button', { name: 'Paket hazırla', exact: true }).click()
    await page.getByRole('button', { name: 'İnsan görüşü yaz / yükle', exact: true }).click()
    assert.equal(await form.getByLabel('Değerlendiren kişi', { exact: true }).inputValue(), 'Arayüz testi incelemecisi')
    assert.ok((await form.getByLabel('Değerlendirme gerekçesi', { exact: true }).inputValue()).includes('gerçek uzman değerlendirmesi değildir'))
    const annotated = await save('human-review-annotated.json')
    assert.equal(annotated.packet.integrity.evidence_sha256, digest(annotated.packet.evidence))
    assert.equal(annotated.packet.integrity.analysis_snapshot_sha256, digest(annotated.packet.analysis))
    assert.equal(annotated.packet.expert_validated, false); assert.equal(annotated.packet.reviewer_identity_verified, false)
    assert.equal(annotated.packet.legal_accuracy, null); assert.equal(annotated.packet.real_precision, null)
    assert.deepEqual(annotated.packet.review.case_assessment.record_ids, ['I1'])
    assert.deepEqual(annotated.packet.review.case_assessment.cited_source_ids, ['TR-213-230'])
    assert.deepEqual(annotated.packet.review.case_assessment.additional_evidence, ['Asıl fatura kimliği ve aktarım günlüğü'])
    const restored = structuredClone(annotated.packet)
    restored.review.reviewer.name = 'Geri yüklenen test incelemecisi'
    restored.review.case_assessment.notes = '<img src=x onerror="window.expertPayloadExecuted=true"> İnsan notu · yalnız test'
    await upload(restored, 'restored-review.json')
    await form.getByText('Yüklenen dosya: restored-review.json', { exact: true }).waitFor()
    assert.equal(await form.getByLabel('Değerlendiren kişi', { exact: true }).inputValue(), restored.review.reviewer.name)
    assert.equal(await form.getByLabel('Değerlendirme gerekçesi', { exact: true }).inputValue(), restored.review.case_assessment.notes)
    assert.equal(await page.locator('img[src="x"]').count(), 0); assert.equal(await page.evaluate(() => window.expertPayloadExecuted), undefined)
    for (const kind of ['case', 'rehashed_evidence', 'promotion', 'unknown_record', 'llm_rating']) {
      const bad = structuredClone(restored)
      if (kind === 'case') bad.evidence.case_reference.case_sha256 = 'a'.repeat(64)
      if (kind === 'rehashed_evidence') { bad.evidence.records[0].fields.amount = '99999.00'; bad.integrity.evidence_sha256 = digest(bad.evidence) }
      if (kind === 'promotion') bad.expert_validated = true
      if (kind === 'unknown_record') bad.review.case_assessment.record_ids = ['I99999']
      if (kind === 'llm_rating') bad.review.case_assessment.llm_reasoning = 'correct'
      await upload(bad, `rejected-${kind}.json`)
      await page.getByRole('alert').filter({ hasText: 'Açık taslağınız korundu.' }).waitFor()
      assert.equal(await form.getByLabel('Değerlendiren kişi', { exact: true }).inputValue(), restored.review.reviewer.name)
      await form.getByText('Yüklenen dosya: restored-review.json', { exact: true }).waitFor()
    }
    await upload(JSON.stringify(restored).replace('"review":', '"review":null,"review":'), 'duplicate.json')
    await page.getByRole('alert').filter({ hasText: 'yinelenen alan adları' }).waitFor()
    await upload(Buffer.from([255, 254, 0]), 'invalid-utf8.json')
    await page.getByRole('alert').filter({ hasText: 'UTF-8' }).waitFor()
    await upload(restored, 'restored-review.json')
    await form.getByText('Yüklenen dosya: restored-review.json', { exact: true }).waitFor()
    await page.screenshot({ path: path.join(output, 'human-review-desktop.png'), fullPage: true })
    // A records-only export stays records-only after adding/reloading human notes.
    await page.getByRole('button', { name: 'Paket hazırla', exact: true }).click()
    const blind = await save('records-only.json', 'Uzman paketini indir')
    assert.equal(blind.packet.analysis, undefined)
    await page.getByRole('button', { name: 'İnsan görüşü yaz / yükle', exact: true }).click()
    await upload(blind.packet, 'records-only.json')
    await form.getByText('Yüklenen dosya: records-only.json', { exact: true }).waitFor()
    assert.equal(await form.getByLabel('Değerlendirilen bölüm', { exact: true }).locator('option').count(), 1)
    assert.equal(await form.getByLabel('Değerlendiren kişi', { exact: true }).inputValue(), '')
    await form.getByLabel('Değerlendirme gerekçesi', { exact: true }).fill('Yalnız kayıt paketindeki test notu.')
    const blindAnnotated = await save('records-only-annotated.json')
    assert.equal(blindAnnotated.packet.analysis, undefined); assert.deepEqual(blindAnnotated.packet.review.findings, [])
    assert.equal(blindAnnotated.packet.model_outputs_hidden, true)
    assert.equal(blindAnnotated.packet.integrity.evidence_sha256, blind.packet.integrity.evidence_sha256)
    assert.equal(postCalls.length, 1, 'Writing, importing and exporting must not call an API or LLM')
    await page.setViewportSize({ width: 390, height: 844 })
    const findingBox = await page.getByTestId('procurement-finding').boundingBox()
    const lawTab = page.getByRole('tab', { name: 'Mevzuat', exact: true })
    const lawBox = await lawTab.boundingBox()
    assert.ok(lawBox.x >= findingBox.x && lawBox.x + lawBox.width <= findingBox.x + findingBox.width + 1, 'Law tab must fit inside the mobile card')
    await lawTab.click(); await page.getByRole('tab', { name: 'Değerlendirme', exact: true }).click()
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth+1), false)
    await page.screenshot({ path: path.join(output, 'human-review-mobile.png'), fullPage: true })
    // Changing analysis removes old annotations. Wrong-case imports cannot restore them.
    await page.getByRole('button', { name: 'Verileri düzenle', exact: true }).click()
    await page.locator('#procurement-example').selectOption('consistent')
    await run(); await openExpert()
    assert.equal(await form.count(), 0)
    await upload(annotated.packet, 'wrong-case.json')
    await page.getByRole('alert').filter({ hasText: 'başka bir vakaya ait' }).waitFor()
    assert.equal(await form.count(), 0)
    // A reviewer can flag a missed signal in a case with no automatic findings.
    await page.getByRole('button', { name: 'İnsan değerlendirmesine başla', exact: true }).click()
    await form.waitFor()
    assert.equal(await form.getByLabel('Değerlendirilen bölüm', { exact: true }).locator('option').count(), 1)
    await form.getByLabel('İşlem / anomali işareti', { exact: true }).selectOption('supported')
    await form.getByLabel('Değerlendirme gerekçesi', { exact: true }).fill('Yalnız arayüz testi: otomatik işaret yokken insan görüşü de girilebiliyor.')
    const noSignal = await save('no-signal-human-opinion.json')
    assert.deepEqual(noSignal.packet.analysis.findings, [])
    assert.equal(noSignal.packet.review.case_assessment.operational_signal, 'supported')
    assert.equal(noSignal.packet.expert_validated, false)
    assert.equal(postCalls.length, 2); assert.ok(postCalls.every(p => p.body.provider === 'template'))
    assert.deepEqual(errors, [])
    const summary = { passed: true, real_api: true, browser: 'msedge', blank_annotations: true, separate_assessments: true,
      reference_selection: true, human_roundtrip: true, hashes_unchanged_by_notes: true, wrong_case_rejected: true,
      rehashed_tampering_rejected: true, promotion_rejected: true, duplicate_keys_rejected: true, invalid_utf8_rejected: true,
      invalid_upload_preserves_draft: true, tab_switch_preserves_draft: true, records_only_preserved: true,
      no_extra_api_or_model_calls: true, new_analysis_clears_review: true, no_signal_case_review: true, mobile_width: 390, horizontal_overflow: false,
      mobile_law_tab_visible: true, annotations_are_simulated_ui_test_only: true, expert_legal_validation: false, page_errors: errors }
    fs.writeFileSync(path.join(output, 'result.json'), JSON.stringify(summary, null, 2)); console.log(JSON.stringify(summary))
  } catch (e) {
    await page.screenshot({ path: path.join(output, 'failure.png'), fullPage: true }).catch(() => {})
    fs.writeFileSync(path.join(output, 'result.json'), JSON.stringify({ passed: false, error: String(e), page_errors: errors }, null, 2)); throw e
  } finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
