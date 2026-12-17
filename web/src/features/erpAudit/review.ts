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
