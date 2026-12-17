import { describe, expect, it } from 'vitest'
import type { AuditAlert } from '@/lib/api/erpAudit'
import {
  NO_FILTERS,
  activeFilterCount,
  filterAlerts,
  parseAmount,
  readReview,
  setReview,
  supplierRisk,
} from './review'

const alert = (
  id: string,
  supplier: string,
  date: string,
  amount: number,
  type: AuditAlert['type'] = 'overpayment',
  currency = 'TRY',
): AuditAlert => ({
  id,
  type,
  title: '',
  lint: 0,
  date,
  supplier_id: supplier,
  risk_amount: amount,
  currency,
  confirmed_by: 'engine',
  method: 'rule',
  probability: null,
  records: [],
  legal_ready: true,
  sources: [],
  explanation: null,
})
const A = [
  alert('E1', 'TED-1', '2025-01-10', 1000),
  alert('E2', 'TED-1', '2025-03-01', 250000.5, 'split_purchase'),
  alert('E3', 'TED-2', '2025-06-30', 900000),
]

describe('erp audit review helpers', () => {
  it('parses Turkish and plain amounts', () => {
    expect(parseAmount('1.250.000,50')).toBe(1250000.5)
    expect(parseAmount('250.000')).toBe(250000)
    expect(parseAmount('1250000.5')).toBe(1250000.5)
    expect(parseAmount('')).toBeNull()
    expect(parseAmount('abc')).toBeNull()
  })
  it('filters by date range, amount, supplier and review state', () => {
    const ids = (f: Partial<typeof NO_FILTERS>, r = {}) =>
      filterAlerts(A, { ...NO_FILTERS, ...f }, r).map((a) => a.id)
    expect(ids({ from: '2025-02-01', to: '2025-06-30' })).toEqual(['E2', 'E3'])
    expect(ids({ minAmount: '250.000' })).toEqual(['E2', 'E3'])
    expect(ids({ supplier: 'TED-1' })).toEqual(['E1', 'E2'])
    expect(ids({ review: 'open' }, { E1: 'reviewed' })).toEqual(['E2', 'E3'])
    expect(ids({ review: 'false_alarm' }, { E3: 'false_alarm' })).toEqual(['E3'])
    expect(activeFilterCount({ ...NO_FILTERS, supplier: 'TED-1', minAmount: 'x' })).toBe(1)
  })
  it('aggregates supplier risk and never sums mixed currencies', () => {
    const rows = supplierRisk(A, { E3: 'false_alarm' })
    expect(rows.map((r) => [r.supplier, r.alerts, r.risk, r.open])).toEqual([
      ['TED-2', 1, 900000, 0],
      ['TED-1', 2, 251000.5, 2],
    ])
    expect(
      supplierRisk([...A, alert('E4', 'TED-3', '2025-01-01', 5, 'overpayment', 'EUR')], {})[0].risk,
    ).toBeNull()
  })
  it('keeps only well-formed stored review entries', () => {
    expect(readReview('{"E1":"reviewed","E2":"bogus","E3":5}')).toEqual({ E1: 'reviewed' })
    expect(readReview('[1]')).toEqual({})
    expect(readReview('{broken')).toEqual({})
    expect(setReview(setReview({}, 'E1', 'escalated'), 'E1', null)).toEqual({})
  })
})
