const dateFmt = new Intl.DateTimeFormat('tr-TR', { day: '2-digit', month: 'short', year: 'numeric' })
const dateLong = new Intl.DateTimeFormat('tr-TR', { day: 'numeric', month: 'long', year: 'numeric' })
const dateTimeFmt = new Intl.DateTimeFormat('tr-TR', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
})
const timeFmt = new Intl.DateTimeFormat('tr-TR', { hour: '2-digit', minute: '2-digit' })
const numFmt = new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 2 })
const rel = new Intl.RelativeTimeFormat('tr-TR', { numeric: 'auto' })

function toDate(v: string | number | Date) {
  if (v instanceof Date) return v
  if (typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v)) return new Date(v + 'T00:00:00')
  return new Date(v)
}

export const fmt = {
  sourceLocator: (value: unknown): string | null => {
    if (typeof value === 'string') return value || null
    if (!value || typeof value !== 'object' || Array.isArray(value)) return null
    const locator = value as Record<string, unknown>
    const labels: Record<string, string> = {
      legacy_word_fragment: 'Word metin parçası', html_text_fragment: 'HTML metin parçası',
      paragraph: 'Paragraf kaydı', pdf_page_fragment: 'PDF metin parçası',
      pdf_page_glyph_fragment: 'PDF metin parçası', gib_fragment: 'GİB metin parçası',
    }
    const label = typeof locator.kind === 'string' ? labels[locator.kind] ?? 'Kaynak metin parçası' : 'Kaynak metin parçası'
    if (Number.isInteger(locator.page) && Number(locator.page) > 0) return `${label} · sayfa ${locator.page}`
    if (locator.kind === 'paragraph' && Number.isInteger(locator.index) && Number(locator.index) >= 0) return `${label} ${locator.index}`
    return label
  },
  date: (v?: string | null) => (v ? dateFmt.format(toDate(v)) : '—'),
  dateLong: (v?: string | Date | null) => (v ? dateLong.format(toDate(v)) : '—'),
  dateTime: (v?: string | null) => (v ? (/^\d{4}-\d{2}-\d{2}$/.test(v) ? dateFmt : dateTimeFmt).format(toDate(v)) : '—'),
  time: (v?: string | number | Date | null) => (v ? timeFmt.format(toDate(v)) : '—'),
  num: (v?: number | string | null) => (v === null || v === undefined || v === '' ? '—' : numFmt.format(Number(v))),
  money: (v?: number | string | null, cur = 'TRY') => {
    if (v === null || v === undefined || v === '') return '—'
    const n = Number(v)
    if (!Number.isFinite(n)) return String(v)
    try {
      return new Intl.NumberFormat('tr-TR', { style: 'currency', currency: cur, maximumFractionDigits: 2 }).format(n)
    } catch {
      return `${numFmt.format(n)} ${cur}`
    }
  },
  bytes: (n: number) =>
    n < 1024 ? `${n} B` : n < 1048576 ? `${(n / 1024).toFixed(0)} KB` : `${(n / 1048576).toFixed(1)} MB`,
  relative: (v?: string | null) => {
    if (!v) return '—'
    const diff = (toDate(v).getTime() - Date.now()) / 1000
    const abs = Math.abs(diff)
    if (abs < 45) return 'az önce'
    if (abs < 3600) return rel.format(Math.round(diff / 60), 'minute')
    if (abs < 86400) return rel.format(Math.round(diff / 3600), 'hour')
    if (abs < 86400 * 30) return rel.format(Math.round(diff / 86400), 'day')
    return dateFmt.format(toDate(v))
  },
  duration: (ms: number) => {
    const s = Math.max(0, Math.floor(ms / 1000))
    return s < 60 ? `${s} sn` : `${Math.floor(s / 60)} dk ${String(s % 60).padStart(2, '0')} sn`
  },
  today: () => {
    const d = new Date()
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
  },
  slug: (s: string) =>
    s
      .toLocaleLowerCase('tr-TR')
      .replace(/ğ/g, 'g')
      .replace(/ü/g, 'u')
      .replace(/ş/g, 's')
      .replace(/ı/g, 'i')
      .replace(/ö/g, 'o')
      .replace(/ç/g, 'c')
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-|-$/g, '')
      .slice(0, 60) || 'inceleme',
  plural: (n: number, word: string) => `${numFmt.format(n)} ${word}`,
}
