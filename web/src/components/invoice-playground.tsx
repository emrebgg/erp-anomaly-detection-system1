import { useEffect, useRef, useState } from 'react'

import { Section } from '@/components/primitives'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { useApi } from '@/hooks/use-api'

type Invoice = {
  vendor: string
  invoice_number: string
  invoice_date: string
  due_date: string
  po_number: string | null
  currency: string
  line_items: { description: string; sku?: string | null; quantity: string; unit_price: string; amount: string }[]
  subtotal: string
  discount: string
  tax: string
  total: string
}
type Payload = {
  scope: 'invoice_only' | 'purchase_matching'
  as_of: string
  invoice: Invoice
  history: Invoice[]
  purchase_orders: unknown[]
  receipts: unknown[]
}
type Example = { id: string; name: string; description: string; payload: Payload }
type Examples = { items: Example[] }
type Finding = { code: string; title: string; meaning: string; evidence: Record<string, unknown> }
type Result = {
  scope: Payload['scope']; decision: 'auto_approve' | 'needs_review' | 'reject'; findings: Finding[]
  input_sha256: string; engine_sha256: string; adapter_sha256: string; system2_used: false; not_checked: string[]
  interpretation: string; history_records: number; precision: null; recall: null
}

const defaultPayload: Payload = {
  scope: 'invoice_only', as_of: '2026-10-16', history: [], purchase_orders: [], receipts: [],
  invoice: {
    vendor: 'Örnek Tedarikçi A.Ş.', invoice_number: 'DEMO-1001', invoice_date: '2026-10-01',
    due_date: '2026-10-31', po_number: null, currency: 'TRY',
    line_items: [{ description: 'Danışmanlık hizmeti', sku: null, quantity: '1', unit_price: '1000.00', amount: '1000.00' }],
    subtotal: '1000.00', discount: '0.00', tax: '0.00', total: '1000.00',
  },
}

function isPayload(value: unknown): value is Payload {
  if (!value || typeof value !== 'object') return false
  const item = value as Record<string, unknown>
  const invoice = item.invoice as Record<string, unknown> | null
  if (!invoice || typeof invoice !== 'object' || !Array.isArray(invoice.line_items)) return false
  if (!['invoice_only', 'purchase_matching'].includes(String(item.scope))) return false
  if (typeof item.as_of !== 'string' || !Array.isArray(item.history)
      || !Array.isArray(item.purchase_orders) || !Array.isArray(item.receipts)) return false
  const strings = ['vendor', 'invoice_number', 'invoice_date', 'due_date', 'currency', 'subtotal', 'discount', 'tax', 'total']
  if (strings.some((key) => typeof invoice[key] !== 'string')) return false
  if (invoice.po_number !== null && typeof invoice.po_number !== 'string') return false
  return invoice.line_items.every((line) => {
    if (!line || typeof line !== 'object') return false
    const row = line as Record<string, unknown>
    return ['description', 'quantity', 'unit_price', 'amount'].every((key) => typeof row[key] === 'string')
  })
}

function apiMessage(body: unknown, fallback: string) {
  if (!body || typeof body !== 'object') return fallback
  const detail = (body as { detail?: unknown }).detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((item) => {
    const error = item as { loc?: unknown[]; msg?: string }
    return `${(error.loc ?? []).filter((part) => part !== 'body').join('.') || 'İstek'}: ${error.msg ?? 'Geçersiz değer'}`
  }).join(' · ') || fallback
  return fallback
}

function clonePayload(payload: Payload): Payload {
  return JSON.parse(JSON.stringify(payload)) as Payload
}

function Fields({ payload, onChange }: { payload: Payload; onChange: (next: Payload) => void }) {
  const invoice = payload.invoice
  const first = invoice.line_items[0]
  const updateInvoice = (key: keyof Invoice, value: string) => onChange({ ...payload, invoice: { ...invoice, [key]: value } })
  const updateLine = (key: 'quantity' | 'unit_price' | 'amount', value: string) => {
    if (!first) return
    const lineItems = [...invoice.line_items]
    lineItems[0] = { ...first, [key]: value }
    onChange({ ...payload, invoice: { ...invoice, line_items: lineItems } })
  }
  const textField = (id: string, label: string, value: string, change: (next: string) => void) => (
    <div className="grid min-w-0 gap-1.5"><Label htmlFor={id}>{label}</Label><Input id={id} value={value} maxLength={160}
      onChange={(event) => change(event.target.value)} /></div>
  )
  return <div className="grid min-w-0 gap-3 sm:grid-cols-2">
    <div className="grid min-w-0 gap-1.5"><Label htmlFor="play-as-of">İnceleme tarihi</Label><Input id="play-as-of" type="date" value={payload.as_of} onChange={(event) => onChange({ ...payload, as_of: event.target.value })} /></div>
    <div className="grid min-w-0 gap-1.5"><Label htmlFor="play-invoice-date">Fatura tarihi</Label><Input id="play-invoice-date" type="date" value={invoice.invoice_date} onChange={(event) => updateInvoice('invoice_date', event.target.value)} /></div>
    <div className="grid min-w-0 gap-1.5"><Label htmlFor="play-due-date">Vade tarihi</Label><Input id="play-due-date" type="date" value={invoice.due_date} onChange={(event) => updateInvoice('due_date', event.target.value)} /></div>
    {textField('play-currency', 'Para birimi', invoice.currency, (value) => updateInvoice('currency', value))}
    {textField('play-vendor', 'Satıcı', invoice.vendor, (value) => updateInvoice('vendor', value))}
    {textField('play-invoice-number', 'Fatura numarası', invoice.invoice_number, (value) => updateInvoice('invoice_number', value))}
    {textField('play-total', 'Fatura genel toplamı', invoice.total, (value) => updateInvoice('total', value))}
    {textField('play-subtotal', 'Ara toplam', invoice.subtotal, (value) => updateInvoice('subtotal', value))}
    {textField('play-discount', 'İskonto tutarı', invoice.discount, (value) => updateInvoice('discount', value))}
    {textField('play-tax', 'Yazılı vergi tutarı', invoice.tax, (value) => updateInvoice('tax', value))}
    {textField('play-quantity', 'İlk kalem miktarı', first?.quantity ?? '', (value) => updateLine('quantity', value))}
    {textField('play-unit-price', 'İlk kalem birim fiyatı', first?.unit_price ?? '', (value) => updateLine('unit_price', value))}
    {textField('play-line-amount', 'İlk kalem tutarı', first?.amount ?? '', (value) => updateLine('amount', value))}
  </div>
}

export function InvoicePlayground() {
  const examplesState = useApi<Examples>('/api/invoice-controls/examples')
  const [payload, setPayload] = useState<Payload>(defaultPayload)
  const [selectedExample, setSelectedExample] = useState('__default')
  const [advanced, setAdvanced] = useState(false)
  const [draft, setDraft] = useState('')
  const [jsonError, setJsonError] = useState<string | null>(null)
  const [result, setResult] = useState<Result | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const revision = useRef(0)
  const controller = useRef<AbortController | null>(null)

  useEffect(() => () => controller.current?.abort(), [])

  const invalidate = () => {
    revision.current += 1
    controller.current?.abort()
    controller.current = null
    setLoading(false)
    setResult(null)
    setError(null)
  }
  const changePayload = (next: Payload) => {
    invalidate()
    setPayload(next)
    if (advanced) setDraft(JSON.stringify(next, null, 2))
    setJsonError(null)
  }
  const selectExample = (id: string) => {
    setSelectedExample(id)
    const found = examplesState.data?.items.find((item) => item.id === id)
    const next = found ? clonePayload(found.payload) : clonePayload(defaultPayload)
    if (found) setPayload(next)
    else setPayload({ ...next, scope: 'invoice_only' })
    if (advanced) setDraft(JSON.stringify(found ? next : { ...next, scope: 'invoice_only' }, null, 2))
    setJsonError(null)
    invalidate()
  }
  const changeDraft = (value: string) => {
    invalidate()
    setDraft(value)
    try {
      const parsed: unknown = JSON.parse(value)
      if (!isPayload(parsed)) throw new Error('JSON yapısı beklenen fatura isteğiyle eşleşmiyor.')
      setPayload(parsed)
      setJsonError(null)
    } catch (reason) {
      setJsonError(reason instanceof Error ? reason.message : 'Geçersiz JSON.')
    }
  }
  const toggleAdvanced = () => {
    if (!advanced) setDraft(JSON.stringify(payload, null, 2))
    setAdvanced((value) => !value)
    setJsonError(null)
    invalidate()
  }
  const analyze = async () => {
    if (jsonError) return
    invalidate()
    const current = ++revision.current
    const request = new AbortController()
    controller.current = request
    setLoading(true)
    try {
      const response = await fetch('/api/invoice-controls/analyze', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload), signal: request.signal,
      })
      const body: unknown = await response.json().catch(() => undefined)
      if (!response.ok) throw new Error(apiMessage(body, `İstek başarısız oldu (HTTP ${response.status}).`))
      if (current === revision.current) setResult(body as Result)
    } catch (reason) {
      if (request.signal.aborted) return
      if (current === revision.current) setError(reason instanceof Error ? reason.message : 'Kontrol yapılamadı.')
    } finally {
      if (current === revision.current) setLoading(false)
    }
  }

  const examples = examplesState.data?.items ?? []
  const selected = examples.find((item) => item.id === selectedExample)
  const decision = result?.decision === 'auto_approve' ? 'Tanımlı kontrollerde bulgu yok'
    : result?.decision === 'needs_review' ? 'İnsan incelemesi önerilir' : 'Reddetme kuralı tetiklendi'

  return <Section title="Fatura üzerinde canlı kural denemesi"
    description="Pozitif fatura alanlarında iş kurallarını deneyin. Örnekler gösterim içindir; 50 faturalık ölçüm kümesinin parçası değildir. İade/kredi belgeleri ayrı bağlam gerektirir.">
    <div className="grid min-w-0 gap-5">
      <Alert><AlertTitle>Bu deneme hile kararı vermez</AlertTitle><AlertDescription>Yalnız açıkça uygulanan kontrollerin bulgularını gösterir. Girdi bellekte işlenir ve kaydedilmez. Çıkarım, OCR, hukuk veya vergi doğrulaması yapılmaz.</AlertDescription></Alert>
      <div className="grid min-w-0 gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <div className="grid min-w-0 content-start gap-4">
          <div className="grid min-w-0 gap-1.5"><Label htmlFor="play-example">Başlangıç örneği</Label>
            <Select value={selectedExample} onValueChange={selectExample}>
              <SelectTrigger id="play-example" className="w-full min-w-0"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value="__default">Elle düzenlenebilir örnek</SelectItem>
                {examples.map((item) => <SelectItem key={item.id} value={item.id}>{item.name}</SelectItem>)}
              </SelectContent>
            </Select>
            {examplesState.loading && <p className="text-xs text-muted-foreground">Örnekler yükleniyor…</p>}
            {examplesState.error && <p className="text-xs text-muted-foreground">Örnekler yüklenemedi; boş fatura ile devam edebilirsiniz.</p>}
            {selected && <p className="text-sm text-muted-foreground">{selected.description}</p>}
          </div>
          <div className="grid min-w-0 gap-1.5"><Label htmlFor="play-scope">Kontrol kapsamı</Label>
            <Select value={payload.scope} onValueChange={(value) => changePayload(value === 'invoice_only'
              ? { ...payload, scope: 'invoice_only', purchase_orders: [], receipts: [] }
              : { ...payload, scope: 'purchase_matching' })}>
              <SelectTrigger id="play-scope" className="w-full min-w-0"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value="invoice_only">Fatura aritmetiği ve geçmiş mükerrerlik</SelectItem>
                <SelectItem value="purchase_matching">Satın alma siparişi eşleştirme</SelectItem></SelectContent>
            </Select>
          </div>
          {!advanced && <Fields payload={payload} onChange={changePayload} />}
          <div className="rounded-lg border p-3 text-sm text-muted-foreground">
            <p>Değerlendirme tarihi: <strong className="text-foreground">{payload.as_of || 'belirtilmemiş'}</strong> · geçmiş fatura: <strong className="text-foreground">{payload.history.length}</strong></p>
            <p className="mt-1">{payload.scope === 'invoice_only'
              ? 'Sipariş, sevkiyat ve mal kabul eşleştirmesi kapsam dışıdır.'
              : `Sipariş eşleştirme açık; ${payload.purchase_orders.length} PO ve ${payload.receipts.length} mal kabul girdisi kullanılır. Bu, satış siparişi/sevkiyat denetimi değildir.`}</p>
          </div>
        </div>
        <div className="grid min-w-0 content-start gap-3">
          <div className="flex min-w-0 flex-wrap items-center justify-between gap-2">
            <p className="text-sm font-medium">{advanced ? 'Gelişmiş JSON girdisi' : 'Düzenlenebilir fatura alanları'}</p>
            <Button type="button" variant="outline" disabled={advanced && Boolean(jsonError)} onClick={toggleAdvanced}>{advanced ? 'Form görünümüne dön' : 'JSON’u düzenle'}</Button>
          </div>
          {advanced && <div className="grid min-w-0 gap-1.5"><Label htmlFor="play-json">Tam istek JSON’u</Label>
            <Textarea id="play-json" value={draft} onChange={(event) => changeDraft(event.target.value)}
              aria-invalid={Boolean(jsonError)} className="min-h-72 font-mono text-xs" spellCheck={false} />
            {jsonError && <p role="alert" className="text-sm text-destructive">{jsonError} JSON geçerli olana dek analiz devre dışıdır.</p>}
          </div>}
          <Button type="button" disabled={loading || Boolean(jsonError)} onClick={analyze}>
            {loading ? 'Kontroller çalışıyor…' : 'Kontrolleri çalıştır'}
          </Button>
          {error && <Alert variant="destructive"><AlertTitle>İstek doğrulanamadı</AlertTitle><AlertDescription>{error}</AlertDescription></Alert>}
          {result && <div className="grid min-w-0 gap-3 rounded-lg border p-3 print:break-inside-avoid">
            <div><p className="text-xs uppercase tracking-wide text-muted-foreground">Kontrol sonucu · {result.scope === 'invoice_only' ? 'fatura' : 'satın alma eşleştirmesi'}</p>
              <h3 className="mt-1 text-lg font-semibold">{decision}</h3><p className="text-sm text-muted-foreground">{result.interpretation}</p>
            </div>
            <p className="text-sm">İşlenen geçmiş kayıt: {result.history_records} · System 2: kullanılmadı · Precision/recall: ölçülmedi</p>
            {result.findings.length ? <ul className="grid min-w-0 gap-2">{result.findings.map((finding, index) =>
              <li key={`${finding.code}-${index}`} className="min-w-0 rounded-md bg-muted/40 p-3">
                <p className="font-medium">{finding.title} <span className="text-xs text-muted-foreground">({finding.code})</span></p>
                <p className="mt-1 text-sm text-muted-foreground">{finding.meaning}</p>
                {Object.keys(finding.evidence ?? {}).length > 0 && <dl className="mt-2 grid min-w-0 gap-x-3 sm:grid-cols-2">{Object.entries(finding.evidence).map(([key, value]) =>
                  <div key={key} className="min-w-0 border-t py-1.5 text-xs"><dt className="text-muted-foreground">{key.replaceAll('_', ' ')}</dt><dd className="break-words font-medium">{String(value ?? '—')}</dd></div>)}</dl>}
              </li>)}</ul> : <p className="rounded-md bg-muted/40 p-3 text-sm">Tanımlı kontrollerde bulgu yok. Bu, faturanın hatasız veya hileden ari olduğunun kanıtı değildir.</p>}
            {result.not_checked.length > 0 && <div><p className="text-sm font-medium">Bu istekte kontrol edilmeyenler</p><ul className="mt-1 list-disc pl-5 text-sm text-muted-foreground">{result.not_checked.map((item) => <li key={item}>{item}</li>)}</ul></div>}
            <dl className="grid min-w-0 gap-x-4 text-xs text-muted-foreground sm:grid-cols-2"><div className="min-w-0"><dt>Girdi özeti</dt><dd className="break-all" title={result.input_sha256}>{result.input_sha256.slice(0, 16)}…</dd></div><div className="min-w-0"><dt>Kural sürümü</dt><dd className="break-all" title={result.engine_sha256}>{result.engine_sha256.slice(0, 16)}…</dd></div><div className="mt-2 min-w-0"><dt>Canlı kontrol uyarlaması</dt><dd className="break-all" title={result.adapter_sha256}>{result.adapter_sha256.slice(0, 16)}…</dd></div></dl>
          </div>}
        </div>
      </div>
    </div>
  </Section>
}
