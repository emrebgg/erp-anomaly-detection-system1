export type ApiIssue = { field?: string; sheet?: string; row?: number | string; message: string }

export function formatImportIssue(issue: ApiIssue | string): string {
  if (typeof issue === 'string') return issue
  const location = [issue.sheet, issue.row, issue.field].filter((value) => value !== undefined && value !== null && value !== '').join(' · ')
  return location ? `${location}: ${issue.message}` : issue.message
}

export class ApiError extends Error {
  status: number
  issues: ApiIssue[]
  endpoint: string
  method: string
  at: string
  constructor(status: number, message: string, endpoint: string, method: string, issues: ApiIssue[] = []) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.issues = issues
    this.endpoint = endpoint
    this.method = method
    this.at = new Date().toISOString()
  }
  get kind():
    | 'offline'
    | 'conflict'
    | 'expired'
    | 'too_large'
    | 'busy'
    | 'invalid'
    | 'not_found'
    | 'forbidden'
    | 'server'
    | 'aborted' {
    if (this.status === 0) return 'offline'
    if (this.status === -1) return 'aborted'
    if (this.status === 409) return 'conflict'
    if (this.status === 410) return 'expired'
    if (this.status === 413) return 'too_large'
    if (this.status === 429) return 'busy'
    if (this.status === 422 || this.status === 400) return 'invalid'
    if (this.status === 404) return 'not_found'
    if (this.status === 403) return 'forbidden'
    return 'server'
  }
  diagnostics(): string {
    return [
      `Uç nokta: ${this.method} ${this.endpoint}`,
      `Durum: ${this.status}`,
      `İleti: ${this.message}`,
      ...this.issues.map((i) => `- ${[i.sheet, i.row, i.field].filter(Boolean).join(' · ')}: ${i.message}`),
      `Zaman: ${this.at}`,
      `Tarayıcı: ${navigator.userAgent}`,
    ].join('\n')
  }
}

const FALLBACK: Record<number, string> = {
  403: 'Bu işlem uygulamanın kendi penceresinden yapılmalıdır.',
  404: 'İstenen kayıt bulunamadı.',
  409: 'Kayıt başka bir pencerede değişti. Güncel hâlini yükleyin.',
  410: 'İnceleme oturumunun süresi doldu. İncelemeyi yeniden çalıştırın.',
  413: 'Dosya veya istek boyutu sınırı aşıldı.',
  429: 'Yerel model şu anda başka bir isteği işliyor. Biraz sonra yeniden deneyin.',
  500: 'İşlem tamamlanamadı. Kayıtlı çalışmanızı koruyarak yeniden deneyin.',
  503: 'Yerel kayıt deposu veya kaynaklar şu anda kullanılamıyor.',
}

function parseIssues(raw: unknown): ApiIssue[] {
  if (!Array.isArray(raw)) return []
  return raw
    .map((i) => (typeof i === 'string' ? { message: i } : (i as ApiIssue)))
    .filter((i) => i && typeof i.message === 'string')
}

async function toError(res: Response, endpoint: string, method: string): Promise<ApiError> {
  let message = FALLBACK[res.status] ?? `İstek başarısız (${res.status}).`
  let issues: ApiIssue[] = []
  try {
    const body = await res.json()
    const detail = body?.detail
    if (typeof detail === 'string') message = detail
    else if (Array.isArray(detail)) {
      issues = detail.flatMap((issue: unknown) => {
        if (!issue || typeof issue !== 'object') return []
        const value = issue as { loc?: unknown; msg?: unknown }
        if (typeof value.msg !== 'string') return []
        const field = Array.isArray(value.loc) ? value.loc.filter((p) => p !== 'body').join('.') : undefined
        return [{ field, message: value.msg }]
      })
      message = 'Veri alanları geçersiz. Belirtilen alanları kontrol edin.'
    }
    else if (detail && typeof detail === 'object') {
      if (typeof detail.message === 'string') message = detail.message
      issues = parseIssues(detail.issues)
    }
    if (!issues.length) issues = parseIssues(body?.issues)
  } catch {
  }
  return new ApiError(res.status, message, endpoint, method, issues)
}

export function downloadFilename(disposition: string): string | null {
  const extended = /(?:^|;)\s*filename\*=UTF-8'[^']*'([^;]+)/i.exec(disposition)
  const regular = /(?:^|;)\s*filename=(?:"((?:[^"\\]|\\.)*)"|([^;]+))/i.exec(disposition)
  const fallback = regular ? (regular[1] ?? regular[2]).trim().replace(/\\(["\\])/g, '$1') : null
  if (extended) {
    try { return decodeURIComponent(extended[1].trim().replace(/^"|"$/g, '')) }
    catch { /* An invalid optional filename must not discard the downloaded file. */ }
  }
  return fallback
}

export type RequestOptions = { signal?: AbortSignal; query?: Record<string, string | number | undefined | null> }

function withQuery(path: string, query?: RequestOptions['query']) {
  if (!query) return path
  const qs = new URLSearchParams()
  for (const [k, v] of Object.entries(query)) if (v !== undefined && v !== null && v !== '') qs.set(k, String(v))
  const s = qs.toString()
  return s ? `${path}?${s}` : path
}

async function send(method: string, path: string, body?: BodyInit | null, headers?: HeadersInit, opts: RequestOptions = {}) {
  const url = withQuery(path, opts.query)
  let res: Response
  try {
    res = await fetch(url, { method, body, headers, signal: opts.signal, credentials: 'same-origin' })
  } catch (e) {
    if ((e as Error)?.name === 'AbortError') throw new ApiError(-1, 'İşlem iptal edildi.', url, method)
    throw new ApiError(0, 'Uygulama sunucusuna ulaşılamıyor. Baslat.cmd dosyasını çalıştırın.', url, method)
  }
  if (!res.ok) throw await toError(res, url, method)
  return res
}

export const api = {
  async get<T>(path: string, opts?: RequestOptions): Promise<T> {
    const res = await send('GET', path, null, undefined, opts)
    return res.json() as Promise<T>
  },
  async post<T>(path: string, body: unknown, opts?: RequestOptions): Promise<T> {
    const res = await send('POST', path, JSON.stringify(body), { 'Content-Type': 'application/json' }, opts)
    return res.json() as Promise<T>
  },
  async patch<T>(path: string, body: unknown, opts?: RequestOptions): Promise<T> {
    const res = await send('PATCH', path, JSON.stringify(body), { 'Content-Type': 'application/json' }, opts)
    return res.json() as Promise<T>
  },
  async del(path: string, opts?: RequestOptions): Promise<void> {
    await send('DELETE', path, null, undefined, opts)
  },
  async upload<T>(path: string, file: File | Blob, opts?: RequestOptions): Promise<T> {
    const form = new FormData()
    form.append('file', file, file instanceof File ? file.name : 'dosya')
    const res = await send('POST', path, form, undefined, opts)
    return res.json() as Promise<T>
  },
  async blob(path: string, opts?: RequestOptions): Promise<{ blob: Blob; filename: string | null }> {
    const res = await send('GET', path, null, undefined, opts)
    const cd = res.headers.get('Content-Disposition') ?? ''
    return { blob: await res.blob(), filename: downloadFilename(cd) }
  },
}

export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) return e.message
  if (e instanceof Error) return e.message
  return 'Beklenmeyen bir hata oluştu.'
}
