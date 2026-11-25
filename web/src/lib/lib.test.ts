import { describe, expect, it } from 'vitest'
import { parseTsv, matchHeader, toCsv } from './tsv'
import { checkCell, validateTables } from './validate'
import { coerce, serialiseRow, nest, flatten, INVOICES, PAYMENTS, ORDERS, TENDERS, NOTICES, blankRow } from './schema'
import { fmt } from './format'
import { MODULES } from './modules'

describe('tsv', () => {
  it('parses tabs, quotes and CRLF', () => {
    expect(parseTsv('a\tb\r\n"x\ty"\t"q""q"\n')).toEqual([
      ['a', 'b'],
      ['x\ty', 'q"q'],
    ])
  })
  it('ignores blank lines', () => {
    expect(parseTsv('a\n\n\t\nb')).toEqual([['a'], ['b']])
  })
  it('matches Turkish headers to column keys', () => {
    expect(matchHeader(['Kayıt no', 'Tutar', 'bilinmeyen'], INVOICES.cols)).toEqual(['id', 'amount', null])
    expect(matchHeader(['foo', 'bar'], INVOICES.cols)).toBeNull()
  })
  it('writes Excel-friendly CSV', () => {
    const csv = toCsv([['a;b', 'c"d'], [1, null]])
    expect(csv.startsWith('﻿')).toBe(true)
    expect(csv).toContain('"a;b";"c""d"')
  })
  it('keeps source text inert while preserving signed numeric values', () => {
    const csv = toCsv([['=1+1', '+SUM(A1:A2)', '@SUM(A1)', '-SUM(A1)', '\t=1+1', '-12.50', -12.5, '+2e3']])
    expect(csv).toBe("\uFEFF'=1+1;'+SUM(A1:A2);'@SUM(A1);'-SUM(A1);'\t=1+1;-12.50;-12.5;+2e3")
  })
})

describe('coerce', () => {
  const money = INVOICES.cols.find((c) => c.key === 'amount')!
  const date = INVOICES.cols.find((c) => c.key === 'date')!
  const status = INVOICES.cols.find((c) => c.key === 'status')!
  it('normalises Turkish numbers', () => {
    expect(coerce(money, '1.234,50')).toBe('1234.50')
    expect(coerce(money, '12,5 ₺')).toBe('12.5')
    expect(coerce(money, '')).toBe('')
  })
  it('normalises dd.mm.yyyy dates', () => {
    expect(coerce(date, '5.10.2026')).toBe('2026-10-05')
  })
  it('maps enum labels back to keys', () => {
    expect(coerce(status, 'Alacak notu')).toBe('credit')
  })
  it('keeps optional references null', () => {
    const ref = INVOICES.cols.find((c) => c.key === 'order_id')!
    expect(coerce(ref, '  ')).toBeNull()
  })
})

describe('validation', () => {
  it('requires explicit states', () => {
    const status = PAYMENTS.cols.find((c) => c.key === 'status')!
    expect(checkCell(status, '')).toMatch(/açıkça/)
    expect(checkCell(status, 'completed')).toBeNull()
  })
  it('rejects invalid calendar dates', () => {
    const date = INVOICES.cols.find((c) => c.key === 'date')!
    expect(checkCell(date, '2026-02-30')).not.toBeNull()
    expect(checkCell(date, '2026-02-28')).toBeNull()
  })
  it('flags missing references, duplicates and future dates', () => {
    const tables = {
      orders: [{ ...blankRow(ORDERS, 0), id: 'O1', buyer_id: 'b', supplier_id: 's', date: '2026-01-01', amount: '10', currency: 'TRY', status: 'active' }],
      invoices: [
        { id: 'I1', buyer_id: 'b', supplier_id: 's', invoice_no: null, date: '2026-01-02', amount: '10', currency: 'TRY', order_id: 'NOPE', status: 'issued' },
        { id: 'I1', buyer_id: 'b', supplier_id: 's', invoice_no: null, date: '2027-01-02', amount: '10', currency: 'TRY', order_id: null, status: 'issued' },
      ],
    }
    const issues = validateTables([ORDERS, INVOICES], tables, '2026-12-31')
    expect(issues.some((i) => i.key === 'order_id' && /NOPE/.test(i.message))).toBe(true)
    expect(issues.some((i) => i.key === 'id' && /tekrar/.test(i.message))).toBe(true)
    expect(issues.some((i) => i.key === 'date' && /sonra/.test(i.message))).toBe(true)
  })
})

describe('serialisation', () => {
  it('drops UI-only keys and coerces types', () => {
    const r = serialiseRow(TENDERS, { id: 'T1', __parent: 'x', __k: 1, participant_count: '3', notifications_complete: 'evet' } as any)
    expect(r).not.toHaveProperty('__parent')
    expect(r.participant_count).toBe(3)
    expect(r.notifications_complete).toBe(true)
  })
  it('round-trips nested module tables', () => {
    const input = [{ id: 'T1', procedure: 'open', notices: [{ recipient_id: 'A', notice_date: '2026-01-01', reference: '' }] }]
    const flat = flatten(TENDERS, [NOTICES], input as any)
    expect(flat.notices[0].__parent).toBe('T1')
    const back = nest(TENDERS, [NOTICES], flat)
    expect((back[0].notices as any[])[0]).toEqual({ recipient_id: 'A', notice_date: '2026-01-01', reference: '' })
  })
  it('builds a procurement request with completeness flags', () => {
    const st: any = { tables: { invoices: [], payments: [] }, context: { audit_date: '2026-01-01' }, flags: { payments_complete: true }, note: 'n', provider: 'template' }
    const body: any = MODULES.procurement.build(st)
    expect(body.payments_complete).toBe(true)
    expect(body.receipts_complete).toBe(false)
    expect(body.exception_note).toBe('n')
    expect(body.orders).toEqual([])
  })
})

describe('format', () => {
  it('slugifies Turkish titles', () => {
    expect(fmt.slug('Şehir Hastanesi · Ödeme İncelemesi')).toBe('sehir-hastanesi-odeme-i-ncelemesi'.replace('i-ncelemesi', 'incelemesi'))
  })
  it('formats durations', () => {
    expect(fmt.duration(65_000)).toBe('1 dk 05 sn')
  })
})
