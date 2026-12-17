import { describe, expect, it } from 'vitest'
import { strFromU8, unzipSync } from 'fflate'
import { Workbook, columnName, escapeXml } from './xlsxWriter'

function build() {
  const wb = new Workbook()
  wb.title = 'Rapor & <özet>'
  wb.created = new Date('2026-12-16T10:00:00Z')
  const ws = wb.addWorksheet('Bulgular', { properties: { tabColor: { argb: 'FF8A6A35' } } })
  ws.columns = [{ header: 'Bulgu', key: 'id', width: 16 }, { header: 'Tutar', key: 'amount', width: 12 }, { header: 'Bağlantı', key: 'url', width: 40 }]
  const row = ws.addRow({ id: 'F-1 <x>\u0001', amount: 12.5 })
  row.alignment = { wrapText: true, vertical: 'top' }
  row.getCell('url').value = { text: 'mevzuat', hyperlink: 'https://example.org/?a=1&b=2' }
  row.getCell('amount').fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'FFFCEBE9' } }
  ws.addRow({ id: 'F-2', amount: Number.NaN, url: { nested: true } as never })
  const header = ws.getRow(1)
  header.font = { bold: true, size: 10 }
  ws.views = [{ state: 'frozen', ySplit: 1 }]
  ws.autoFilter = { from: { row: 1, column: 1 }, to: { row: 1, column: ws.columnCount } }
  return unzipSync(wb.writeBuffer())
}

describe('xlsxWriter', () => {
  it('names columns like Excel', () => {
    expect([0, 25, 26, 51, 701, 702].map(columnName)).toEqual(['A', 'Z', 'AA', 'AZ', 'ZZ', 'AAA'])
  })

  it('escapes markup and drops XML-invalid control characters', () => {
    expect(escapeXml('a<b>&"c"\u0001')).toBe('a&lt;b&gt;&amp;&quot;c&quot;')
  })

  it('writes a complete package with styles, frozen header, filter and hyperlink', () => {
    const files = build()
    expect(Object.keys(files)[0]).toBe('[Content_Types].xml')
    for (const part of ['xl/workbook.xml', 'xl/styles.xml', 'xl/worksheets/sheet1.xml', 'xl/worksheets/_rels/sheet1.xml.rels', 'docProps/core.xml', '_rels/.rels'])
      expect(files[part], part).toBeDefined()
    const sheet = strFromU8(files['xl/worksheets/sheet1.xml'])
    expect(sheet).toContain('<tabColor rgb="FF8A6A35"/>')
    expect(sheet).toContain('state="frozen"')
    expect(sheet).toContain('<autoFilter ref="A1:C1"/>')
    expect(sheet).toContain('<col min="3" max="3" width="40" customWidth="1"/>')
    expect(sheet).toContain('F-1 &lt;x&gt;</t>')
    expect(sheet).toContain('<v>12.5</v>')
    expect(sheet).toContain('<hyperlink ref="C2" r:id="rId1"/>')
    expect(sheet).toContain('{&quot;nested&quot;:true}')
    expect(sheet).not.toContain('NaN')
    expect(strFromU8(files['xl/worksheets/_rels/sheet1.xml.rels'])).toContain('Target="https://example.org/?a=1&amp;b=2" TargetMode="External"')
    const styles = strFromU8(files['xl/styles.xml'])
    expect(styles).toContain('<fgColor rgb="FFFCEBE9"/>')
    expect(styles).toContain('wrapText="1"')
    expect(strFromU8(files['xl/workbook.xml'])).toContain('_xlnm._FilterDatabase')
    expect(strFromU8(files['docProps/core.xml'])).toContain('<dc:title>Rapor &amp; &lt;özet&gt;</dc:title>')
  })

  it('rejects duplicate sheet names case-insensitively', () => {
    const wb = new Workbook()
    wb.addWorksheet('Özet')
    expect(() => wb.addWorksheet('özet')).toThrow()
    expect(wb.getWorksheet('ÖZET')).toBeDefined()
  })
})
