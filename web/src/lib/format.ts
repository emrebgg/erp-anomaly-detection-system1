const integer = new Intl.NumberFormat('tr-TR')
const amount = new Intl.NumberFormat('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const compact = new Intl.NumberFormat('tr-TR', { notation: 'compact', maximumFractionDigits: 1 })
const dateTime = new Intl.DateTimeFormat('tr-TR', { dateStyle: 'medium', timeStyle: 'short' })
const dateOnly = new Intl.DateTimeFormat('tr-TR', { dateStyle: 'medium' })
const monthName = new Intl.DateTimeFormat('tr-TR', { month: 'short', year: '2-digit' })

const DASH = '–'

export function formatInteger(value: number | null | undefined): string {
  return value == null ? DASH : integer.format(value)
}

export function formatAmount(value: number | null | undefined): string {
  return value == null ? DASH : amount.format(value)
}

export function formatCompact(value: number | null | undefined): string {
  return value == null ? DASH : Math.abs(value) < 10000 ? integer.format(Math.round(value)) : compact.format(value)
}

export function formatPercent(value: number | null | undefined, digits = 1): string {
  return value == null ? DASH : `%${(value * 100).toLocaleString('tr-TR', { minimumFractionDigits: digits, maximumFractionDigits: digits })}`
}

/** Scores are uncalibrated; three decimals are enough to rank and compare with a threshold. */
export function formatScore(value: number | null | undefined): string {
  return value == null ? DASH : value.toLocaleString('tr-TR', { minimumFractionDigits: 3, maximumFractionDigits: 3 })
}

export function formatNumber(value: number | null | undefined): string {
  if (value == null) return DASH
  return Number.isInteger(value) ? integer.format(value) : value.toLocaleString('tr-TR', { maximumFractionDigits: 3 })
}

function parse(value: string): Date {
  return new Date(value.replace(' ', 'T'))
}

export function formatDateTime(value: string | null | undefined): string {
  return value ? dateTime.format(parse(value)) : DASH
}

export function formatDate(value: string | null | undefined): string {
  return value ? dateOnly.format(parse(value)) : DASH
}

export function formatMonth(value: string): string {
  return monthName.format(parse(`${value}-01`))
}
