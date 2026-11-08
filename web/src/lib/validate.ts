import type { Row } from './api/types'
import type { Col, TableDef } from './schema'

export interface CellIssue {
  table: string
  row: number
  key: string
  message: string
}

const DATE = /^\d{4}-\d{2}-\d{2}$/
const DEC = /^\d{1,16}(\.\d{1,6})?$/
const IDENT = /^\S(?:[^\r\n]*\S)?$/

export function validDate(s: string) {
  if (!DATE.test(s)) return false
  const d = new Date(s + 'T00:00:00Z')
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === s
}

export function checkCell(c: Col, v: unknown): string | null {
  const s = v === null || v === undefined ? '' : String(v).trim()
  const empty = s === ''
  switch (c.type) {
    case 'id':
    case 'reqref':
      if (empty) return 'Zorunlu alan.'
      if (!IDENT.test(s) || s.length > 120) return 'Geçersiz kimlik (en fazla 120 karakter).'
      return null
    case 'ref':
      if (!empty && (!IDENT.test(s) || s.length > 120)) return 'Geçersiz kimlik.'
      return null
    case 'date':
      if (empty) return 'Tarih zorunlu.'
      return validDate(s) ? null : 'Tarih YYYY-AA-GG biçiminde olmalı.'
    case 'optdate':
      return empty || validDate(s) ? null : 'Tarih YYYY-AA-GG biçiminde olmalı.'
    case 'money':
    case 'qty':
      if (empty) return 'Zorunlu sayı.'
      if (!DEC.test(s)) return 'Sayı biçimi geçersiz (ondalık için nokta).'
      return Number(s) > 0 ? null : 'Sıfırdan büyük olmalı.'
    case 'money0':
    case 'price':
      if (empty) return 'Zorunlu sayı.'
      return DEC.test(s) ? null : 'Sayı biçimi geçersiz.'
    case 'optmoney':
      return empty || DEC.test(s) ? null : 'Sayı biçimi geçersiz.'
    case 'int':
    case 'optint': {
      if (empty) return c.type === 'int' ? 'Zorunlu tam sayı.' : null
      const n = Number(s)
      if (!Number.isInteger(n)) return 'Tam sayı olmalı.'
      if (c.min !== undefined && n < c.min) return `En az ${c.min}.`
      if (c.max !== undefined && n > c.max) return `En fazla ${c.max}.`
      return null
    }
    case 'currency':
      return /^[A-Z]{3}$/.test(s.toUpperCase()) ? null : 'Üç harfli para birimi (ör. TRY).'
    case 'enum':
      if (empty) return c.explicit ? 'Durumu açıkça seçin; eksik değer tahmin edilmez.' : null
      return c.options && !(s in c.options) ? 'Listede olmayan değer.' : null
    case 'text':
      return c.max && s.length > c.max ? `En fazla ${c.max} karakter.` : null
    default:
      return null
  }
}

export function validateTables(defs: TableDef[], tables: Record<string, Row[]>, auditDate?: string): CellIssue[] {
  const issues: CellIssue[] = []
  const ids: Record<string, Set<string>> = {}
  for (const d of defs) ids[d.key] = new Set((tables[d.key] ?? []).map((r) => String(r.id ?? '')))
  for (const d of defs) {
    const rows = tables[d.key] ?? []
    if (rows.length > d.max) issues.push({ table: d.key, row: -1, key: '', message: `${d.label}: en fazla ${d.max} satır.` })
    const seen = new Set<string>()
    rows.forEach((r, i) => {
      for (const c of d.cols) {
        const v = r[c.key]
        const msg = checkCell(c, v)
        if (msg) {
          issues.push({ table: d.key, row: i, key: c.key, message: msg })
          continue
        }
        const s = v === null || v === undefined ? '' : String(v).trim()
        if (c.refTable && s && ids[c.refTable] && !ids[c.refTable].has(s))
          issues.push({ table: d.key, row: i, key: c.key, message: `Bu kimlikte bir kayıt yok (${s}).` })
        if (auditDate && (c.type === 'date' || c.type === 'optdate') && s && s > auditDate)
          issues.push({ table: d.key, row: i, key: c.key, message: 'İnceleme tarihinden sonra olamaz.' })
      }
      if (d.cols.some((c) => c.key === 'id')) {
        const key = `${String(r.__parent ?? '')}|${String(r.id ?? '')}`
        if (seen.has(key)) issues.push({ table: d.key, row: i, key: 'id', message: 'Kimlik tekrar ediyor.' })
        else seen.add(key)
      }
    })
  }
  return issues
}
