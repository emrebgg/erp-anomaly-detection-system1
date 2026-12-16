// Minimal, dependency-light XLSX (SpreadsheetML) writer for report exports.
//
// It covers exactly what the report exports use: worksheets with column widths,
// header rows, inline strings, numbers, booleans, hyperlinks, fonts, solid fills,
// wrap/vertical alignment, a frozen header row, an auto filter and a tab colour.
// Zipping is done with fflate, which the app already ships. This replaces
// exceljs, whose unmaintained Node-only dependencies (archiver, unzipper, glob)
// carried open security advisories.
import { strToU8, zipSync } from 'fflate'

export interface Font { bold?: boolean; size?: number; color?: { argb: string } }
export interface Fill { type: 'pattern'; pattern: 'solid'; fgColor: { argb: string } }
export interface Alignment { wrapText?: boolean; vertical?: 'top' | 'middle' | 'bottom' }
export interface Hyperlink { text: string; hyperlink: string }
export type CellValue = string | number | boolean | Date | Hyperlink | null | undefined
export interface Column { header?: string; key?: string; width?: number }

interface Style { font?: Font; fill?: Fill; alignment?: Alignment }

const MAX_CELL_TEXT = 32767
// XML 1.0 forbids most C0 control characters; drop them instead of producing a corrupt file.
// eslint-disable-next-line no-control-regex
const INVALID_XML = /[\u0000-\u0008\u000B\u000C\u000E-\u001F￾￿]/g

export function escapeXml(value: string): string {
  return value.replace(INVALID_XML, '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')
}

export function columnName(index: number): string {
  let n = index + 1
  let name = ''
  while (n > 0) {
    const r = (n - 1) % 26
    name = String.fromCharCode(65 + r) + name
    n = Math.floor((n - 1) / 26)
  }
  return name
}

export function toCellValue(value: unknown): CellValue {
  if (value === null || value === undefined) return null
  if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean' || value instanceof Date) return value
  if (typeof value === 'bigint') return value.toString()
  if (typeof value === 'object' && 'hyperlink' in value && 'text' in value) return value as Hyperlink
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

export class Cell implements Style {
  font?: Font
  fill?: Fill
  alignment?: Alignment
  constructor(public value: CellValue = null) {}
}

export class Row implements Style {
  font?: Font
  fill?: Fill
  alignment?: Alignment
  height?: number
  readonly cells: Cell[] = []
  constructor(private readonly sheet: Worksheet) {}

  getCell(ref: number | string): Cell {
    const index = typeof ref === 'number' ? ref - 1 : this.sheet.columnIndex(ref)
    if (index < 0) throw new Error(`Unknown column: ${String(ref)}`)
    while (this.cells.length <= index) this.cells.push(new Cell())
    return this.cells[index]
  }
}

export class Worksheet {
  readonly rows: Row[] = []
  views: { state: 'frozen'; ySplit: number }[] = []
  autoFilter?: { from: { row: number; column: number }; to: { row: number; column: number } }
  readonly tabColor?: string
  private cols: Column[] = []

  constructor(readonly name: string, options?: { properties?: { tabColor?: { argb: string } } }) {
    this.tabColor = options?.properties?.tabColor?.argb
  }

  get columns(): Column[] {
    return this.cols
  }

  set columns(columns: Column[]) {
    this.cols = columns
    if (columns.some((c) => c.header !== undefined)) {
      const header = this.getRow(1)
      columns.forEach((c, i) => (header.getCell(i + 1).value = c.header ?? null))
    }
  }

  get columnCount(): number {
    return Math.max(this.cols.length, ...this.rows.map((r) => r.cells.length), 0)
  }

  columnIndex(key: string): number {
    return this.cols.findIndex((c) => c.key === key)
  }

  getRow(number: number): Row {
    while (this.rows.length < number) this.rows.push(new Row(this))
    return this.rows[number - 1]
  }

  addRow(values: readonly unknown[] | Record<string, unknown>): Row {
    const row = this.getRow(this.rows.length + 1)
    if (Array.isArray(values)) values.forEach((v, i) => (row.getCell(i + 1).value = toCellValue(v)))
    else {
      const record = values as Record<string, unknown>
      this.cols.forEach((c, i) => {
        if (c.key !== undefined && c.key in record) row.getCell(i + 1).value = toCellValue(record[c.key])
      })
    }
    return row
  }
}

class StyleTable {
  private fonts = ['<font><sz val="11"/><name val="Calibri"/><family val="2"/></font>']
  private fills = ['<fill><patternFill patternType="none"/></fill>', '<fill><patternFill patternType="gray125"/></fill>']
  private xfs = ['<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>']
  private index = new Map<string, number>()

  private intern(list: string[], xml: string): number {
    const at = list.indexOf(xml)
    if (at >= 0) return at
    list.push(xml)
    return list.length - 1
  }

  id(style: Style, hyperlink: boolean): number {
    const font: Font = { ...style.font, ...(hyperlink ? { color: { argb: 'FF0563C1' } } : {}) }
    const hasFont = font.bold || font.size || font.color || hyperlink
    const fontId = hasFont
      ? this.intern(this.fonts, `<font>${font.bold ? '<b/>' : ''}${hyperlink ? '<u/>' : ''}<sz val="${font.size ?? 11}"/>${font.color ? `<color rgb="${escapeXml(font.color.argb)}"/>` : ''}<name val="Calibri"/><family val="2"/></font>`)
      : 0
    const fillId = style.fill
      ? this.intern(this.fills, `<fill><patternFill patternType="solid"><fgColor rgb="${escapeXml(style.fill.fgColor.argb)}"/><bgColor indexed="64"/></patternFill></fill>`)
      : 0
    const a = style.alignment
    const align = a && (a.wrapText || a.vertical) ? `<alignment${a.vertical ? ` vertical="${a.vertical === 'middle' ? 'center' : a.vertical}"` : ''}${a.wrapText ? ' wrapText="1"' : ''}/>` : ''
    const xml = `<xf numFmtId="0" fontId="${fontId}" fillId="${fillId}" borderId="0" xfId="0"${fontId ? ' applyFont="1"' : ''}${fillId ? ' applyFill="1"' : ''}${align ? ` applyAlignment="1">${align}</xf>` : '/>'}`
    let id = this.index.get(xml)
    if (id === undefined) {
      id = this.intern(this.xfs, xml)
      this.index.set(xml, id)
    }
    return id
  }

  xml(): string {
    return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="${this.fonts.length}">${this.fonts.join('')}</fonts><fills count="${this.fills.length}">${this.fills.join('')}</fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="${this.xfs.length}">${this.xfs.join('')}</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>`
  }
}

function isHyperlink(value: CellValue): value is Hyperlink {
  return typeof value === 'object' && value !== null && !(value instanceof Date) && 'hyperlink' in value
}

function inlineString(ref: string, style: number, text: string): string {
  const clipped = text.length > MAX_CELL_TEXT ? text.slice(0, MAX_CELL_TEXT) : text
  return `<c r="${ref}"${style ? ` s="${style}"` : ''} t="inlineStr"><is><t xml:space="preserve">${escapeXml(clipped)}</t></is></c>`
}

function cellXml(ref: string, style: number, value: CellValue): string {
  const s = style ? ` s="${style}"` : ''
  if (value === null || value === undefined) return style ? `<c r="${ref}"${s}/>` : ''
  if (typeof value === 'number') return Number.isFinite(value) ? `<c r="${ref}"${s}><v>${value}</v></c>` : style ? `<c r="${ref}"${s}/>` : ''
  if (typeof value === 'boolean') return `<c r="${ref}"${s} t="b"><v>${value ? 1 : 0}</v></c>`
  if (value instanceof Date) return inlineString(ref, style, Number.isNaN(value.getTime()) ? '' : value.toISOString())
  if (isHyperlink(value)) return inlineString(ref, style, value.text)
  return inlineString(ref, style, String(value))
}

function sheetXml(ws: Worksheet, styles: StyleTable): { xml: string; links: string[] } {
  const links: { ref: string; target: string }[] = []
  const rows = ws.rows
    .map((row, r) => {
      const cells = row.cells
        .map((cell, c) => {
          const ref = `${columnName(c)}${r + 1}`
          const link = isHyperlink(cell.value)
          if (link) links.push({ ref, target: (cell.value as Hyperlink).hyperlink })
          const style = styles.id({
            font: cell.font ?? row.font,
            fill: cell.fill ?? row.fill,
            alignment: cell.alignment ?? row.alignment,
          }, link)
          return cellXml(ref, style, cell.value)
        })
        .join('')
      const height = row.height ? ` ht="${row.height}" customHeight="1"` : ''
      return cells || height ? `<row r="${r + 1}"${height}>${cells}</row>` : ''
    })
    .join('')
  const frozen = ws.views.find((v) => v.state === 'frozen' && v.ySplit > 0)
  const view = frozen
    ? `<sheetViews><sheetView workbookViewId="0"><pane ySplit="${frozen.ySplit}" topLeftCell="A${frozen.ySplit + 1}" activePane="bottomLeft" state="frozen"/><selection pane="bottomLeft"/></sheetView></sheetViews>`
    : '<sheetViews><sheetView workbookViewId="0"/></sheetViews>'
  const cols = ws.columns.some((c) => c.width)
    ? `<cols>${ws.columns.map((c, i) => (c.width ? `<col min="${i + 1}" max="${i + 1}" width="${c.width}" customWidth="1"/>` : '')).join('')}</cols>`
    : ''
  const f = ws.autoFilter
  const filter = f ? `<autoFilter ref="${columnName(f.from.column - 1)}${f.from.row}:${columnName(Math.max(f.to.column, f.from.column) - 1)}${f.to.row}"/>` : ''
  const hyperlinks = links.length ? `<hyperlinks>${links.map((l, i) => `<hyperlink ref="${l.ref}" r:id="rId${i + 1}"/>`).join('')}</hyperlinks>` : ''
  const tab = ws.tabColor ? `<sheetPr><tabColor rgb="${escapeXml(ws.tabColor)}"/></sheetPr>` : ''
  const xml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">${tab}${view}<sheetFormatPr defaultRowHeight="15"/>${cols}<sheetData>${rows}</sheetData>${filter}${hyperlinks}</worksheet>`
  return { xml, links: links.map((l) => l.target) }
}

export class Workbook {
  creator = 'Cerno'
  title = ''
  created = new Date()
  readonly worksheets: Worksheet[] = []

  addWorksheet(name: string, options?: { properties?: { tabColor?: { argb: string } } }): Worksheet {
    if (this.getWorksheet(name)) throw new Error(`Worksheet name already exists: ${name}`)
    const ws = new Worksheet(name, options)
    this.worksheets.push(ws)
    return ws
  }

  getWorksheet(name: string): Worksheet | undefined {
    const wanted = name.toLowerCase()
    return this.worksheets.find((w) => w.name.toLowerCase() === wanted)
  }

  writeBuffer(): Uint8Array {
    const styles = new StyleTable()
    const files: Record<string, Uint8Array> = {}
    const sheets = this.worksheets.length ? this.worksheets : [new Worksheet('Sayfa1')]
    const filterNames: string[] = []
    sheets.forEach((ws, i) => {
      const { xml, links } = sheetXml(ws, styles)
      files[`xl/worksheets/sheet${i + 1}.xml`] = strToU8(xml)
      if (links.length)
        files[`xl/worksheets/_rels/sheet${i + 1}.xml.rels`] = strToU8(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">${links.map((t, j) => `<Relationship Id="rId${j + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="${escapeXml(t)}" TargetMode="External"/>`).join('')}</Relationships>`)
      const f = ws.autoFilter
      if (f) {
        const sheet = `'${ws.name.replace(/'/g, "''")}'`
        filterNames.push(`<definedName name="_xlnm._FilterDatabase" localSheetId="${i}" hidden="1">${escapeXml(`${sheet}!$${columnName(f.from.column - 1)}$${f.from.row}:$${columnName(Math.max(f.to.column, f.from.column) - 1)}$${f.to.row}`)}</definedName>`)
      }
    })
    files['xl/styles.xml'] = strToU8(styles.xml())
    files['xl/workbook.xml'] = strToU8(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><bookViews><workbookView/></bookViews><sheets>${sheets.map((ws, i) => `<sheet name="${escapeXml(ws.name)}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`).join('')}</sheets>${filterNames.length ? `<definedNames>${filterNames.join('')}</definedNames>` : ''}</workbook>`)
    files['xl/_rels/workbook.xml.rels'] = strToU8(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">${sheets.map((_, i) => `<Relationship Id="rId${i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet${i + 1}.xml"/>`).join('')}<Relationship Id="rId${sheets.length + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>`)
    const created = Number.isNaN(this.created.getTime()) ? new Date() : this.created
    const stamp = created.toISOString().replace(/\.\d{3}Z$/, 'Z')
    files['docProps/core.xml'] = strToU8(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><dc:title>${escapeXml(this.title)}</dc:title><dc:creator>${escapeXml(this.creator)}</dc:creator><dcterms:created xsi:type="dcterms:W3CDTF">${stamp}</dcterms:created><dcterms:modified xsi:type="dcterms:W3CDTF">${stamp}</dcterms:modified></cp:coreProperties>`)
    files['_rels/.rels'] = strToU8(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>`)
    files['[Content_Types].xml'] = strToU8(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>${sheets.map((_, i) => `<Override PartName="/xl/worksheets/sheet${i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>`).join('')}<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/><Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>`)
    // [Content_Types].xml first, as Office writes it; fflate keeps insertion order.
    const ordered: Record<string, Uint8Array> = { '[Content_Types].xml': files['[Content_Types].xml'] }
    for (const [k, v] of Object.entries(files)) if (k !== '[Content_Types].xml') ordered[k] = v
    return zipSync(ordered, { level: 6, mtime: created.getFullYear() >= 1980 ? created : new Date() })
  }
}
