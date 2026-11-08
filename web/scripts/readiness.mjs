// Uses only an explicitly selected, isolated local store. Never targets the user's 8780 service.
import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'

const base = process.env.BASE
const storage = process.env.TEST_STORAGE_PATH
assert(base && storage, 'Set BASE and TEST_STORAGE_PATH to the isolated test service.')
const url = new URL(base)
assert(
  ['127.0.0.1', 'localhost'].includes(url.hostname) && url.port !== '8780',
  'Use an isolated local test port.',
)
const out = resolve(process.env.OUTPUT || '../output/playwright/cerno-readiness')
const layoutOnly = process.argv.includes('--layout')
await mkdir(out, { recursive: true })
const browser = await chromium.launch({
  channel: process.env.PLAYWRIGHT_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined),
  headless: true,
})
const ctx = await browser.newContext({
  viewport: { width: 1440, height: 1000 },
  locale: 'tr-TR',
  acceptDownloads: true,
})
await ctx.addInitScript(() =>
  localStorage.setItem(
    'masa.prefs',
    JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 }),
  ),
)
const page = await ctx.newPage()
page.setDefaultTimeout(20000)
const errors = [],
  external = [],
  checks = []
let savedId
page.on('pageerror', (e) => errors.push(e.message))
await ctx.route('**/*', async (route) => {
  const target = route.request().url()
  if (/^https?:/.test(target) && new URL(target).origin !== url.origin) {
    external.push(target)
    await route.abort()
  } else await route.continue()
})
const json = async (path) => {
  const response = await ctx.request.get(base + path)
  assert.equal(response.status(), 200, path)
  return response.json()
}
const upload = async (name, buffer, mimeType = 'application/json') => {
  const pending = page.waitForResponse(
    (r) => r.url().endsWith('/api/procurement-legal/import-preview') && r.request().method() === 'POST',
  )
  await page.locator('main input[type=file]').first().setInputFiles({ name, mimeType, buffer })
  const response = await pending
  assert.equal(response.status(), 200, await response.text())
  return response.json()
}

try {
  const health = await json('/api/operator/health')
  assert.equal(
    resolve(health.storage_path).toLowerCase(),
    resolve(storage).toLowerCase(),
    'Test store must match the explicitly selected directory.',
  )
  if (!layoutOnly) {
    const initial = await json('/api/operator/cases')
    await page.goto(base + '/satin-alma-inceleme')
    const template = await ctx.request.get(base + '/api/procurement-legal/templates/example')
    assert.equal(template.status(), 200)
    await upload(
      'real-template.xlsx',
      await template.body(),
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    const reviewed = page.waitForResponse(
      (r) => r.url().endsWith('/api/procurement-legal/review') && r.request().method() === 'POST',
    )
    await page
      .locator('main')
      .getByRole('button', { name: /^İncelemeyi başlat/ })
      .click()
    assert.equal((await reviewed).status(), 200)
    await page.getByText('Satın alma incelemesi sonuçları', { exact: true }).waitFor()
    checks.push('real_excel_import_and_review')

    await page.keyboard.press('Control+s')
    const dialog = page.getByRole('dialog')
    await dialog.getByRole('textbox', { name: 'İnceleme adı' }).fill('Son kullanıcı hazırlık testi')
    const saved = page.waitForResponse(
      (r) => r.url().endsWith('/api/operator/cases') && r.request().method() === 'POST',
    )
    await dialog.getByRole('button', { name: 'Kaydet', exact: true }).click()
    const savedResponse = await saved
    assert.equal(savedResponse.status(), 200)
    const id = (await savedResponse.json()).case.id
    savedId = id
    await page.getByText('İnceleme bu bilgisayara kaydedildi.', { exact: true }).waitFor()
    await page.goto(base + '/dosyalar/' + id)
    const notes = 'Onay belgesi istendi. <script>window.bad=1</script>'
    const noteSaved = page.waitForResponse(
      (r) => r.url().endsWith('/api/operator/cases/' + id) && r.request().method() === 'PATCH',
    )
    await page.getByRole('textbox', { name: 'Notlar', exact: true }).fill(notes)
    await page.getByRole('heading', { level: 1 }).click()
    assert.equal((await noteSaved).status(), 200)
    await page.reload()
    assert.equal(await page.getByRole('textbox', { name: 'Notlar', exact: true }).inputValue(), notes)
    assert.equal(await page.evaluate(() => window.bad), undefined)
    checks.push('save_notes_reload_and_safe_text')

    await page.goto(base + '/yardim')
    const download = page.waitForEvent('download')
    await page.getByRole('button', { name: 'Yedek indir', exact: true }).click()
    const backup = await download
    const backupPath = join(out, 'test-backup.json.gz')
    await backup.saveAs(backupPath)
    const record = await json('/api/operator/cases/' + id)
    assert.equal(
      (
        await ctx.request.delete(base + '/api/operator/cases/' + id + '?expected_revision=' + record.revision)
      ).status(),
      204,
    )
    await page.locator('main input[type=file][accept*=".gz"]').setInputFiles(backupPath)
    await page
      .getByRole('dialog', { name: 'Yedek önizlemesi' })
      .getByRole('button', { name: '1 yeni kaydı ekle', exact: true })
      .click()
    await page.getByText('1 kayıt eklendi', { exact: true }).waitFor()
    const restored = await json('/api/operator/cases/' + id)
    assert.equal(restored.notes, notes)
    assert.equal(restored.origin, 'backup')
    assert.equal((await json('/api/operator/cases')).total, initial.total + 1)
    await page
      .locator('main input[type=file][accept*=".gz"]')
      .setInputFiles({ name: 'broken.gz', mimeType: 'application/gzip', buffer: Buffer.from('broken') })
    await page.getByText('Yedek dosyası okunamadı', { exact: true }).waitFor()
    checks.push('backup_restore_preserves_notes_and_rejects_corruption')

    await page.goto(base + '/satin-alma-inceleme')
    const examples = await json('/api/procurement-legal/examples')
    const input = structuredClone(examples.items.find((e) => e.id === 'line_signals').payload)
    input.context.institution_type = 'unknown'
    input.context.data_origin = 'user_supplied'
    const preview = await upload('scope-warning.json', Buffer.from(JSON.stringify(input)))
    assert(preview.warnings.length > 0)
    await page.getByText(/Aktarım uyarıları/).click()
    await page.getByText(/Ülke veya kurum kapsamı bilinmiyor/).waitFor()
    assert.equal(await page.getByText('Çalışma alanı açılamadı.', { exact: true }).count(), 0)
    checks.push('structured_import_warning_does_not_crash')

    let releaseReview, startedReview
    const gate = new Promise((resolve) => {
      releaseReview = resolve
    })
    const started = new Promise((resolve) => {
      startedReview = resolve
    })
    await page.route('**/api/procurement-legal/review', async (route) => {
      startedReview()
      await gate
      await route.continue()
    })
    await page
      .locator('main')
      .getByRole('button', { name: /^İncelemeyi başlat/ })
      .click()
    await started
    await page.getByLabel('Tutar', { exact: true }).first().fill('999.50')
    releaseReview()
    await page.getByText('Kayıtlar inceleme sırasında değişti', { exact: true }).waitFor()
    assert.equal(await page.getByText('Satın alma incelemesi sonuçları', { exact: true }).count(), 0)
    await page.unroute('**/api/procurement-legal/review')
    await page.waitForTimeout(1000) // Persist the input draft after its 800 ms debounce.
    let warned = false
    page.once('dialog', async (d) => {
      warned = d.type() === 'beforeunload'
      await d.accept()
    })
    await page.reload()
    assert.equal(warned, true)
    await page.getByRole('button', { name: 'Taslağı geri yükle', exact: true }).click()
    assert.equal(await page.getByLabel('Tutar', { exact: true }).first().inputValue(), '999.50')
    checks.push('stale_review_rejected_and_unreviewed_draft_restored')

    const navigation = page.getByRole('navigation', { name: 'Ana gezinme', exact: true })
    await page.getByRole('tab').nth(1).click()
    await navigation.locator('a[href="/ihale-inceleme"]').click()
    assert.equal(await page.getByRole('tab', { name: /İhaleler/ }).getAttribute('aria-selected'), 'true')
    checks.push('module_switch_resets_only_local_screen_state')
  }

  page.on('dialog', (d) => d.accept())
  const routes = [
    '/',
    '/satin-alma-inceleme',
    '/ihale-inceleme',
    '/sozlesme-inceleme',
    '/odeme-mutabakat',
    '/yillik-alim-siniri',
    '/dosyalar',
    '/degerlendirme',
    '/degerlendirme/karsilastir',
    '/mevzuat',
    '/yardim',
    '/tercihler',
  ]
  for (const route of routes) {
    await page.goto(base + route)
    await page.locator('main h1').waitFor()
    await page.evaluate(() => document.fonts.ready)
    await page.waitForFunction(() => !document.querySelector('main .skeleton'))
    for (const width of [320, 390, 768, 1440]) {
      await page.setViewportSize({ width, height: 900 })
      await page.waitForTimeout(200)
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1)
      if (overflow)
        await page.screenshot({
          path: join(out, `overflow-${route.replaceAll('/', '_')}-${width}.png`),
          fullPage: true,
        })
      assert.equal(overflow, false, `${route} at ${width}px`)
    }
  }
  await page.goto(base)
  await page.getByRole('heading', { level: 1 }).waitFor()
  await page.screenshot({ path: join(out, 'desktop.png'), fullPage: true })
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByRole('button', { name: 'Menüyü aç', exact: true }).click()
  await page.getByRole('dialog').waitFor()
  await page.keyboard.press('Escape')
  await page.getByRole('dialog').waitFor({ state: 'hidden' })
  await page.screenshot({ path: join(out, 'mobile.png'), fullPage: true })
  checks.push('12_pages_at_4_widths_and_mobile_keyboard_menu')
  assert.deepEqual(errors, [])
  assert.deepEqual(external, [])
  await writeFile(
    join(out, 'result.json'),
    JSON.stringify(
      { passed: true, checks, pageErrors: errors, externalRequests: external, savedId },
      null,
      2,
    ),
  )
  console.log('PASS:', checks.join(', '))
} catch (error) {
  await page.screenshot({ path: join(out, 'failure.png'), fullPage: true })
  await writeFile(join(out, 'failure.txt'), String(error) + '\n' + (await page.locator('body').innerText()))
  throw error
} finally {
  await browser.close()
}
