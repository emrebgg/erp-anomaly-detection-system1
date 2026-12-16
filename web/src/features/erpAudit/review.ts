import type { AuditAlert, AuditType } from '@/lib/api/erpAudit'

/** Reviewer's local decision on an alert; kept in this browser only, never sent anywhere except a printed report. */
export type ReviewStatus = 'reviewed' | 'false_alarm' | 'escalated'
export type ReviewMap = Record<string, ReviewStatus>

export const REVIEW_META: Record<ReviewStatus, { label: string; tone: 'good' | 'neutral' | 'warning' }> = {
  reviewed: { label: 'İncelendi', tone: 'good' },
  false_alarm: { label: 'Yanlış alarm', tone: 'neutral' },
  escalated: { label: 'Devredildi', tone: 'warning' },
}
const STATUSES = new Set<string>(Object.keys(REVIEW_META))

export const reviewStorageKey = (ledgerKey: string) => `erp-audit-review:${ledgerKey}`

/** Tolerant parse: anything malformed is dropped rather than trusted. */
export function readReview(raw: string | null): ReviewMap {
  if (!raw) return {}
  try {
    const value: unknown = JSON.parse(raw)
    if (!value || typeof value !== 'object' || Array.isArray(value)) return {}
    return Object.fromEntries(
      Object.entries(value as Record<string, unknown>).filter(
        (e): e is [string, ReviewStatus] =>
          typeof e[1] === 'string' && STATUSES.has(e[1]) && e[0].length <= 64,
      ),
    )
  } catch {
    return {}
  }
}

export function setReview(map: ReviewMap, id: string, status: ReviewStatus | null): ReviewMap {
  const next = { ...map }
  if (status) next[id] = status
  else delete next[id]
  return next
}

export type ReviewFilter = 'all' | 'open' | ReviewStatus
export interface AlertFilters {
  type: AuditType | null
  supplier: string | null
  from: string
  to: string
  minAmount: string
  review: ReviewFilter
}
export const NO_FILTERS: AlertFilters = {
  type: null,
  supplier: null,
  from: '',
  to: '',
  minAmount: '',
  review: 'all',
}

/** Parses a Turkish or plain amount ("1.250.000,50", "1250000.5"); empty or invalid means no lower bound. */
export function parseAmount(text: string): number | null {
  const t = text.trim().replace(/\s/g, '')
  if (!t) return null
  const normal = t.includes(',')
    ? t.replace(/\./g, '').replace(',', '.')
    : /^\d{1,3}(\.\d{3})+$/.test(t)
      ? t.replace(/\./g, '')
      : t
  const n = Number(normal)
  return Number.isFinite(n) && n >= 0 ? n : null
}

export function filterAlerts(alerts: AuditAlert[], f: AlertFilters, review: ReviewMap): AuditAlert[] {
  const min = parseAmount(f.minAmount)
  return alerts.filter(
    (a) =>
      (!f.type || a.type === f.type) &&
      (!f.supplier || a.supplier_id === f.supplier) &&
      (!f.from || a.date >= f.from) &&
      (!f.to || a.date <= f.to) &&
      (min === null || a.risk_amount >= min) &&
      (f.review === 'all' || (f.review === 'open' ? !review[a.id] : review[a.id] === f.review)),
  )
}

export function activeFilterCount(f: AlertFilters): number {
  return [
    f.type,
    f.supplier,
    f.from,
    f.to,
    parseAmount(f.minAmount) !== null ? 'x' : '',
    f.review !== 'all' ? 'x' : '',
  ].filter(Boolean).length
}

export interface SupplierRisk {
  supplier: string
  alerts: number
  risk: number | null
  types: AuditType[]
  open: number
}

/** Alerts grouped by supplier, riskiest first. Amounts are summed only within one currency. */
export function supplierRisk(alerts: AuditAlert[], review: ReviewMap): SupplierRisk[] {
  const single = new Set(alerts.map((a) => a.currency)).size <= 1
  const rows = new Map<string, SupplierRisk>()
  for (const a of alerts) {
    const row = rows.get(a.supplier_id) ?? {
      supplier: a.supplier_id,
      alerts: 0,
      risk: single ? 0 : null,
      types: [],
      open: 0,
    }
    row.alerts += 1
    if (row.risk !== null) row.risk = Math.round((row.risk + a.risk_amount) * 100) / 100
    if (!row.types.includes(a.type)) row.types.push(a.type)
    if (!review[a.id] || review[a.id] === 'escalated') row.open += 1
    rows.set(a.supplier_id, row)
  }
  return [...rows.values()].sort(
    (x, y) => (y.risk ?? 0) - (x.risk ?? 0) || y.alerts - x.alerts || x.supplier.localeCompare(y.supplier),
  )
}
