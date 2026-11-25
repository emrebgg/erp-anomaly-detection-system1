export function parseTsv(text: string): string[][] {
  const rows: string[][] = []
  let row: string[] = []
  let cell = ''
  let quoted = false
  const t = text.replace(/\r\n?/g, '\n')
  for (let i = 0; i < t.length; i++) {
    const ch = t[i]
    if (quoted) {
      if (ch === '"' && t[i + 1] === '"') {
        cell += '"'
        i++
      } else if (ch === '"') quoted = false
      else cell += ch
    } else if (ch === '"' && cell === '') quoted = true
    else if (ch === '\t') {
      row.push(cell)
      cell = ''
    } else if (ch === '\n') {
      row.push(cell)
      rows.push(row)
      row = []
      cell = ''
    } else cell += ch
  }
  if (cell !== '' || row.length) {
    row.push(cell)
    rows.push(row)
  }
  return rows.filter((r) => r.some((c) => c.trim() !== ''))
}

const norm = (s: string) =>
  s
    .toLocaleLowerCase('tr-TR')
    .normalize('NFKD')
    .replace(/[^a-z0-9çğıöşü_]/g, '')

export function matchHeader(header: string[], cols: { key: string; label: string }[]): (string | null)[] | null {
  const mapped = header.map((h) => {
    const n = norm(h)
    const c = cols.find((c) => norm(c.label) === n || norm(c.key) === n)
    return c ? c.key : null
  })
  return mapped.filter(Boolean).length >= Math.max(1, Math.ceil(header.length / 2)) ? mapped : null
}

export function toCsv(rows: (string | number | boolean | null | undefined)[][]): string {
  const esc = (v: unknown) => {
    let s = v === null || v === undefined ? '' : String(v)
    // Spreadsheet applications must read source text as text, never execute
    // a formula from a user-entered title, identifier or imported record.
    if (typeof v === 'string' && /^\s*[=+@-]/.test(s) && !/^[+-]?\d+(?:[.,]\d+)?(?:[eE][+-]?\d+)?$/.test(s)) s = "'" + s
    return /[";\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
  }
  return '\uFEFF' + rows.map((r) => r.map(esc).join(';')).join('\r\n')
}
