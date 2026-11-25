// Six actual downloads: a records-only file must contain no computed results.
import assert from 'node:assert/strict'
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'
import { chromium } from 'playwright'
const base = process.env.BASE, out = resolve(process.env.OUTPUT), storage = process.env.TEST_STORAGE_PATH
assert(base && storage && process.env.OUTPUT && ['127.0.0.1','localhost'].includes(new URL(base).hostname) && ['8788','8791'].includes(new URL(base).port))
await mkdir(out, { recursive: true })
const get = async (p) => { const r = await fetch(base + p); assert.equal(r.status, 200); return r.json() }
assert.equal(resolve((await get('/api/operator/health')).storage_path).toLowerCase(), resolve(storage).toLowerCase())
const c = (await get('/api/operator/cases')).items[0]; assert(c)
const original = await get('/api/operator/cases/' + c.id)
await writeFile(join(out, 'original-case.json'), JSON.stringify(original))
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const page = await browser.newPage({ acceptDownloads: true, viewport: { width: 1440, height: 1000 } })
await page.addInitScript(() => localStorage.setItem('masa.prefs', JSON.stringify({ state: { whatsNewSeen: '2.0', tourDone: true }, version: 1 })))
const files = [], errors = []
page.on('pageerror', (e) => errors.push(e.message))
try {
  await page.goto(base + '/dosyalar/' + c.id)
  await page.getByRole('textbox', { name: 'Notlar', exact: true }).waitFor()
  for (const [format, label] of [['json', 'JSON'], ['pdf', 'PDF'], ['docx', 'Word'], ['xlsx', 'Excel'], ['csv', 'CSV'], ['md', 'Markdown']]) {
    await page.keyboard.press('Control+e')
    const dialog = page.getByRole('dialog', { name: 'Dışa aktar', exact: true })
    await dialog.getByRole('button', { name: new RegExp('^' + label) }).click()
    const toggle = dialog.getByRole('switch', { name: /Yalnız kayıtlar/ })
    if (await toggle.getAttribute('aria-checked') !== 'true') await toggle.click()
    assert.equal(await dialog.getByText('Tek tıkla:', { exact: true }).count(), 0)
    const pending = page.waitForEvent('download', { timeout: 60000 })
    await dialog.getByRole('button', { name: 'İndir', exact: true }).click()
    const download = await pending, path = join(out, 'records-only.' + format)
    await download.saveAs(path); files.push({ format, file: path, bytes: (await readFile(path)).length })
  }
  const raw = JSON.parse(await readFile(join(out, 'records-only.json'), 'utf8'))
  assert.deepEqual(Object.keys(raw).sort(), ['input', 'title'])
  assert(!('result' in raw))
  assert.deepEqual(errors, [])
  await writeFile(join(out, 'browser-acceptance.json'), JSON.stringify({ files, errors, only_source_input_in_json: true, quick_exports_hidden: true }, null, 2))
  console.log('PASS: records-only downloads in JSON/PDF/Word/Excel/CSV/Markdown')
} catch (e) {
  await writeFile(join(out, 'failure-state.txt'), await page.locator('body').innerText())
  await page.screenshot({ path: join(out, 'failure.png') })
  throw e
} finally { await browser.close() }
