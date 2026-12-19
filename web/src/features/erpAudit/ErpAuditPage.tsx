import { useEffect, useMemo, useState } from 'react'
import { AlertTriangle, BookOpen, ChevronLeft, ChevronRight, Download, FileSearch, Play, Printer, Search, Sparkles, Upload, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge, Card, CardHeader, Disclaimer, Input, NativeSelect, Notice, SectionTitle, Skeleton, Stat, Textarea } from '@/components/ui/primitives'
import { errorMessage } from '@/lib/api/client'
import {
  ERP_BASE,
  useAlertDetail,
  useAuditBenchmark,
  useAuditRun,
  useExplainAlert,
  useLatestAudit,
  useStartAudit,
  useTriageAlert,
  useTriageImport,
  type AlertDetail,
  type AuditAlert,
  type AuditFinding,
  type AuditRun,
  type AuditType,
  type Benchmark,
  type MatcherV2Run,
  type MatcherV3Run,
  type RealDataRun,
  type RealDuplicateRun,
  type Rates,
  type ReviewSignal,
  type ReviewSignals,
  type SignalType,
  type TriageStatus,
} from '@/lib/api/erpAudit'
import type { Tone } from '@/lib/labels'
import { cn } from '@/lib/cn'
import { useHotkeys } from '@/lib/hotkeys'
import { PageHeader } from '@/components/shell/PageSkeleton'
import { usePrefs } from '@/stores/prefs'

const SEEDS = [901, 902, 903, 904, 905, 906]
/** Used blind ledgers of the review-signal test, with injected signal labels (demo). */
const SIGNAL_SEEDS = [921, 922, 923, 924, 925, 926]
/** Used blind ledgers of the supplier-signal test (941–946), with injected labels (demo). */
const SUPPLIER_SEEDS = [941, 942, 943, 944, 945, 946]
/** Used ledgers of the internal-control signal test (1401–1406), with audit trail and injected labels (demo). */
const CONTROL_SEEDS = [1401, 1402, 1403, 1404, 1405, 1406]
/** Sample ledgers shown in user mode. */
const USER_SEEDS = [...SEEDS, CONTROL_SEEDS[0]]
const TYPES: AuditType[] = [
  'duplicate_invoice',
  'overpayment',
  'payment_before_acceptance',
  'split_purchase',
  'limit_22d',
  'missing_documents',
  'research_before_approval',
]
const TYPE_META: Record<AuditType, { label: string; hint: string; tone: Tone }> = {
  duplicate_invoice: { label: 'Mükerrer fatura', hint: 'Aynı belge iki kez kaydedilmiş olabilir', tone: 'serious' },
  overpayment: { label: 'Fazla ödeme', hint: 'Ödenen toplam fatura tutarını aşıyor', tone: 'critical' },
  payment_before_acceptance: { label: 'Kabulden önce ödeme', hint: 'Kesin ödeme tarihinde kabul kaydı yok', tone: 'warning' },
  split_purchase: { label: 'Bölünmüş alım', hint: 'Aynı ihtiyaç 22/d limitinin altında parçalanmış', tone: 'warning' },
  limit_22d: { label: '22/d limit aşımı', hint: 'Tutar işlem tarihindeki limiti aşıyor', tone: 'warning' },
  missing_documents: { label: 'Eksik 22/d belgesi', hint: 'Tam denilen dosyada onay veya fiyat araştırması yok', tone: 'info' },
  research_before_approval: { label: 'Onaydan önce fiyat araştırması', hint: 'Fiyat araştırması onay belgesinden önce tarihli', tone: 'info' },
}
const TYPE_SHORT: Record<AuditType, string> = {
  duplicate_invoice: 'Mükerrer',
  overpayment: 'Fazla ödeme',
  payment_before_acceptance: 'Kabulsüz ödeme',
  split_purchase: 'Bölünmüş',
  limit_22d: '22/d',
  missing_documents: 'Belge',
  research_before_approval: 'Belge sırası',
}

const PROMPT_LABEL: Record<string, string> = {
  v3: 'V3',
  erp_roles_1: 'V3 + taraf rolleri',
  erp_roles_2: 'V3 + taraf rolleri + kısa özet',
}

const HELD_REASON: Partial<Record<AuditType, string>> = {
  split_purchase:
    'bölünme adayında aynı ihtiyacın toplamı işlem tarihindeki 22/d limitini aşmıyor ya da o tarih için doğrulanmış limit yok (motorda düşük öncelikli sinyal)',
  missing_documents: 'eksik belge adayında belge aktarımının tam olmadığı bildirilmiş, bu yüzden eksik referans belgenin yokluğu sayılmaz',
  research_before_approval: 'belge sırası adayında onay ve fiyat araştırması aynı gün, saat olmadan sıra belirlenemez',
}

type TriageKey = 'open' | TriageStatus
const TRIAGE_KEYS: TriageKey[] = ['open', 'reviewed', 'false_alarm', 'escalated']
const TRIAGE: Record<TriageKey, { label: string; tone: Tone; hint: string }> = {
  open: { label: 'Açık', tone: 'neutral', hint: 'Henüz karar verilmedi' },
  reviewed: { label: 'İncelendi', tone: 'good', hint: 'Belgelerle bakıldı, bulgu yerinde' },
  false_alarm: { label: 'Yanlış alarm', tone: 'neutral', hint: 'Belgeler uyarıyı açıklıyor' },
  escalated: { label: 'Devredildi', tone: 'serious', hint: 'Yetkili birime iletildi' },
}
const triageOf = (a: Pick<AuditAlert, 'triage'>): TriageKey => a.triage?.status ?? 'open'

const FAILURE_SHORT: Record<string, string> = {
  prose_number: 'pakette olmayan sayı',
  prose_verdict: 'kesin hüküm',
  prose_citations: 'pakette olmayan kimlik',
  prose_conditional: 'koşulsuz ifade',
  prose_text: 'biçim kuralı',
  prose_shape: 'alan sözleşmesi',
  prose_json: 'geçersiz JSON',
}

const FAILURE: Record<string, string> = {
  provider_unavailable: 'Yerel model (Ollama) çalışmıyor; açıklama üretilemedi.',
  provider_error: 'Yerel model hata verdi; yeniden deneyin.',
  model_mismatch: 'Beklenen yerel model (gemma4:12b) bulunamadı.',
  incomplete_generation: 'Model yanıtı tamamlanmadı.',
  response_size: 'Model yanıtı izin verilen boyutu aştı.',
  response_shape: 'Model yanıtı beklenen biçimde değildi.',
  prose_json: 'Yanıt geçerli JSON değildi.',
  prose_shape: 'Yanıt alanları sözleşmeye uymadı.',
  prose_text: 'Metin biçim kurallarına uymadı (bağlantı, biçim karakteri veya eksik cümle).',
  prose_citations: 'Olgu veya kaynak kimliği pakette olmayan bir değere bağlandı.',
  prose_verdict: 'Taslak kesin hukuki hüküm içerdi; reddedildi.',
  prose_number: 'Taslakta pakette bulunmayan bir sayı geçti; uydurma rakam riskine karşı reddedildi.',
  prose_conditional: 'Hüküm bağlantısı zorunlu koşullu ifadeyle başlamadı.',
  no_verified_retrieval: 'İşlem tarihinde bu bulguya bağlı doğrulanmış hüküm yok; model çağrılmadı.',
  unsupported_operation: 'İşlem türü belirlenemedi; mevzuat paketi kurulmadı.',
  missing_transaction_dates: 'İşlem tarihi yok; hükmün yürürlüğü kontrol edilemedi.',
  mixed_source_versions: 'Tarihler farklı hüküm sürümlerine düşüyor; tek metin varsayılmadı.',
  packet_limit: 'Kanıt paketi model sınırını aştı; kırpılarak gönderilmedi.',
}

const money2 = new Intl.NumberFormat('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const whole = new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 0 })
/** Amount with its own currency code; never assumes TRY. */
function money(v: number | null | undefined, currency?: string | null) {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—'
  if (currency === 'TRY') return `₺${whole.format(v)}`
  return currency ? `${whole.format(v)} ${currency}` : whole.format(v)
}
const int = new Intl.NumberFormat('tr-TR')
const pct = new Intl.NumberFormat('tr-TR', { style: 'percent', maximumFractionDigits: 1, minimumFractionDigits: 1 })
const p = (v: number | null | undefined) => (v === null || v === undefined ? '—' : pct.format(v))
const day = (iso: string) => (iso ? iso.split('-').reverse().join('.') : '—')

function methodText(a: Pick<AuditAlert, 'method' | 'probability'>) {
  if (a.method === 'near_duplicate_model')
    return `Model · ${a.probability !== null && a.probability > 0.999 ? '%99,9 üstü' : p(a.probability)}`
  if (a.method === 'exact_number') return 'Birebir numara'
  if (a.method === 'exact_number_cross_year') return 'Birebir numara · yıl sonu'
  return 'Kural'
}

/* ------------------------------------------------------------------ controls */

function Controls({ busy, onStart }: { busy: boolean; onStart: (input: { seed: number; file?: File }) => void }) {
  const mode = usePrefs((s) => s.mode)
  const [source, setSource] = useState<'sample' | 'upload'>('sample')
  const [seed, setSeed] = useState(SEEDS[0])
  const [file, setFile] = useState<File | null>(null)
  const effectiveSeed = mode === 'user' && !USER_SEEDS.includes(seed) ? SEEDS[0] : seed
  const ready = source === 'sample' || !!file
  return (
    <Card>
      <CardHeader
        title="Denetlenecek defter"
        description="Bir kurumun bir yıllık sipariş, fatura, kabul ve ödeme kayıtları tek seferde taranır."
      />
      <div className="grid gap-4 px-5 py-4 md:grid-cols-[1fr_auto] md:items-end">
        <fieldset className="grid gap-3">
          <legend className="sr-only">Defter kaynağı</legend>
          <label className="flex items-start gap-2 text-sm">
            <input type="radio" name="erp-source" className="mt-1" checked={source === 'sample'} onChange={() => setSource('sample')} />
            <span>
              <span className="font-semibold text-ink">Örnek hastane defteri</span>
              <span className="block text-muted">
                {mode === 'user'
                  ? 'Hazır bir örnek kamu hastanesi defteriyle deneyin; içinde bilinen sorunlar vardır.'
                  : 'Kilitli test defterlerinden biri; sonuç aşağıdaki test ölçümüyle aynıdır. "İşaretli" defterlere inceleme işareti türleri de enjekte edilmiştir (921–926 kör testinin defterleri); "tedarikçi örüntüsü" örneklerinde limit altı yığılma, yoğunlaşma ve kabulsüz ödeme alan tedarikçi vardır (941–946).'}
              </span>
            </span>
          </label>
          {source === 'sample' && (
            <div className="ml-6 flex flex-wrap items-center gap-2">
              <NativeSelect
                aria-label="Örnek defter"
                value={String(effectiveSeed)}
                onChange={(v) => setSeed(Number(v))}
                className="w-64"
                options={
                  mode === 'user'
                    ? [
                        ...SEEDS.map((s, i) => [String(s), `Örnek defter ${i + 1}`] as [string, string]),
                        [String(CONTROL_SEEDS[0]), `Örnek defter ${SEEDS.length + 1} · kullanıcı kayıtlı`] as [string, string],
                      ]
                    : [
                        ...SEEDS.map((s, i) => [String(s), `Hastane ${i + 1} · defter ${s}`] as [string, string]),
                        ...SIGNAL_SEEDS.map((s, i) => [String(s), `İşaretli hastane ${i + 1} · defter ${s}`] as [string, string]),
                        ...SUPPLIER_SEEDS.map((s, i) => [String(s), `Tedarikçi örüntüsü ${i + 1} · defter ${s}`] as [string, string]),
                        ...CONTROL_SEEDS.map((s, i) => [String(s), `İşlem izli hastane ${i + 1} · defter ${s}`] as [string, string]),
                      ]
                }
              />
              {mode === 'admin' && (
                <a className="inline-flex items-center gap-1 text-sm font-semibold text-brass-strong underline-offset-2 hover:underline" href={`${ERP_BASE}/sample.json?seed=${effectiveSeed}`}>
                  <Download className="size-3.5" aria-hidden /> Defteri indir (JSON)
                </a>
              )}
              <a className="inline-flex items-center gap-1 text-sm font-semibold text-brass-strong underline-offset-2 hover:underline" href={`${ERP_BASE}/sample.xlsx?seed=${effectiveSeed}`}>
                <Download className="size-3.5" aria-hidden /> Excel
              </a>
            </div>
          )}
          <label className="flex items-start gap-2 text-sm">
            <input type="radio" name="erp-source" className="mt-1" checked={source === 'upload'} onChange={() => setSource('upload')} />
            <span>
              <span className="font-semibold text-ink">Kendi defterimi yükle</span>
              <span className="block text-muted">
                {mode === 'user'
                  ? 'Excel şablonunu indirip kendi kayıtlarınızla doldurun ve yükleyin (en fazla 60.000 fatura).'
                  : 'Excel (.xlsx) veya JSON: Kullanim, Siparisler, Faturalar, Kabuller, Odemeler sayfaları (örnek defterle aynı alanlar; en fazla 60.000 fatura, 64 MB).'}{' '}
                <a className="inline-flex items-center gap-1 text-sm font-semibold text-brass-strong underline-offset-2 hover:underline" href={`${ERP_BASE}/sample.xlsx?seed=${SEEDS[0]}&empty=true`}>
                  Boş Excel şablonu
                </a>
              </span>
            </span>
          </label>
          {source === 'upload' && (
            <input
              type="file"
              accept="application/json,.json,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,.xlsx"
              aria-label="Defter dosyası"
              className="ml-6 text-sm file:mr-3 file:rounded-md file:border file:border-line file:bg-surface-2 file:px-3 file:py-1.5 file:text-sm"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
          )}
        </fieldset>
        <Button variant="primary" disabled={!ready || busy} onClick={() => onStart(source === 'sample' ? { seed: effectiveSeed } : { seed: effectiveSeed, file: file! })}>
          {source === 'sample' ? <Play className="size-4" aria-hidden /> : <Upload className="size-4" aria-hidden />}
          Defteri tara
        </Button>
      </div>
    </Card>
  )
}

/* ------------------------------------------------------------------ results */

function Summary({ run, filter, onFilter }: { run: AuditRun; filter: AuditType | null; onFilter: (t: AuditType | null) => void }) {
  const mode = usePrefs((s) => s.mode)
  const alerts = run.alerts ?? []
  const currency = run.currency ?? null
  const risk = currency ? alerts.reduce((s, a) => s + a.risk_amount, 0) : null
  const by = run.confirmed_by
  const held = Object.values(run.held ?? {}).reduce((s, n) => s + n, 0)
  const heldNotes = Object.entries(run.held_by_type ?? {})
    .filter(([, n]) => n)
    .map(([type, n]) => `${int.format(n ?? 0)} ${HELD_REASON[type as AuditType] ?? 'aday motorca teyit edilmedi'}`)
  return (
    <div className="grid gap-4">
      <Card className="grid grid-cols-2 gap-5 px-5 py-4 lg:grid-cols-5">
        <Stat label="Fatura" value={int.format(run.ledger.invoices)} hint={`${int.format(run.ledger.payments)} ödeme · ${int.format(run.ledger.orders)} sipariş`} />
        <Stat
          label="Uyarı"
          value={int.format(alerts.length)}
          hint={by ? `${int.format(by.engine)} kural motoru teyitli · ${int.format(by.model)} model adayı${by.rule ? ` · ${int.format(by.rule)} ERP kuralı adayı` : ''}` : undefined}
        />
        <Stat
          label="Risk altındaki tutar"
          className="min-w-0"
          value={<span className="block whitespace-nowrap text-lg">{money(risk, currency)}</span>}
          hint={currency ? 'Uyarıların toplamı; kayıp değildir' : `Para birimleri farklı (${(run.currencies ?? []).join(', ')}); toplanmadı`}
        />
        {run.score ? (
          <>
            <Stat label="İsabet" value={p(run.score.overall.precision)} hint={`${run.score.overall.fp} yanlış uyarı`} tone="good" />
            <Stat label="Yakalama" value={p(run.score.overall.recall)} hint={`${run.score.overall.fn} kaçırılan`} tone="good" />
          </>
        ) : (
          <Stat label="Süre" value={`${(run.seconds ?? 0).toLocaleString('tr-TR')} sn`} hint="Etiket yok; isabet ölçülmedi" />
        )}
      </Card>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4 2xl:grid-cols-7" role="group" aria-label="Uyarı türüne göre süz">
        {TYPES.map((t) => {
          const row = run.by_type?.[t]
          const active = filter === t
          const score = run.score?.per_type[t]
          return (
            <button
              key={t}
              type="button"
              aria-pressed={active}
              onClick={() => onFilter(active ? null : t)}
              className={cn(
                'rounded-lg border bg-surface px-3 py-2.5 text-left transition-colors hover:border-brass/60',
                active ? 'border-brass ring-1 ring-brass' : 'border-line',
              )}
            >
              <span className="flex items-center justify-between gap-2">
                <span className="text-sm font-semibold text-ink">{TYPE_META[t].label}</span>
                <span className="tnum text-lg font-bold text-ink">{row?.alerts ?? 0}</span>
              </span>
              <span className="block text-xs text-muted">{TYPE_META[t].hint}</span>
              <span className="tnum mt-1 block text-xs font-semibold text-ink-2">{money(row?.risk_amount, currency)}</span>
              {score && (
                <span className="tnum block text-xs text-muted">
                  isabet {p(score.precision)} · yakalama {p(score.recall)}
                </span>
              )}
            </button>
          )
        })}
      </div>
      {mode === 'admin' && held > 0 && (
        <p className="text-xs text-muted">
          {int.format(held)} aday uyarıya yükseltilmedi
          {heldNotes.length ? `: ${heldNotes.join('; ')}.` : '.'} Bunlar uyarı listesinde yer almaz.
        </p>
      )}
      {mode === 'admin' && (run.held_items?.length ?? 0) > 0 && (
        <details className="rounded-lg border border-line bg-surface px-4 py-3 text-sm">
          <summary className="cursor-pointer font-semibold text-ink">Tutulan adaylar ({int.format(run.held_items?.length ?? 0)})</summary>
          <ul className="mt-3 grid gap-3">
            {run.held_items?.map((h) => (
              <li key={h.id} className="grid gap-0.5 border-t border-line pt-3 first:border-t-0 first:pt-0">
                <span className="font-semibold text-ink">
                  {h.title} · {[...h.invoices, ...h.orders].join(', ')} · {money(h.risk_amount, h.currency)}
                </span>
                <span className="text-xs text-muted">{h.reason}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  )
}

/** Whole seconds since `active` turned true; 0 while idle. */
function useElapsed(active: boolean) {
  const [seconds, setSeconds] = useState(0)
  useEffect(() => {
    if (!active) {
      setSeconds(0)
      return
    }
    const timer = setInterval(() => setSeconds((n) => n + 1), 1000)
    return () => clearInterval(timer)
  }, [active])
  return seconds
}

const alertRowId = (id: string) => `erp-alert-${id}`
const DETAIL_ID = 'erp-alert-detail'

/** Position in the filtered list with previous/next, so an auditor can work through alerts without the list. */
function AlertPager({ at, total, onStep }: { at: number; total: number; onStep: (by: 1 | -1) => void }) {
  return (
    <nav aria-label="Uyarılar arasında gezin" className="flex items-center justify-between gap-3 border-b border-line px-5 py-2">
      <span className="tnum text-xs text-muted">
        Uyarı {int.format(at + 1)} / {int.format(total)}
        <span className="hidden sm:inline"> · klavyede j ve k</span>
      </span>
      <span className="flex items-center gap-1">
        <Button size="sm" variant="ghost" disabled={at <= 0} onClick={() => onStep(-1)} icon={<ChevronLeft />}>
          Önceki
        </Button>
        <Button size="sm" variant="ghost" disabled={at < 0 || at >= total - 1} onClick={() => onStep(1)}>
          Sonraki <ChevronRight />
        </Button>
      </span>
    </nav>
  )
}

function AlertList({
  alerts,
  selected,
  onSelect,
  onClear,
}: {
  alerts: AuditAlert[]
  selected: string | null
  onSelect: (id: string) => void
  onClear?: () => void
}) {
  if (!alerts.length)
    return (
      <div className="grid justify-items-start gap-2 px-5 py-6 text-sm text-muted">
        <p>Bu süzgeçte uyarı yok.</p>
        {onClear && (
          <Button size="sm" variant="secondary" onClick={onClear}>
            Bütün süzgeçleri temizle
          </Button>
        )}
      </div>
    )
  // Arrow keys move between alerts like a list box; Tab still leaves the list.
  const onKeyDown = (e: React.KeyboardEvent<HTMLUListElement>) => {
    const at = alerts.findIndex((a) => a.id === selected)
    const keys: Record<string, number> = { ArrowDown: Math.min(at + 1, alerts.length - 1), ArrowUp: Math.max(at - 1, 0), Home: 0, End: alerts.length - 1 }
    const next = keys[e.key]
    if (next === undefined || next === at) return
    e.preventDefault()
    onSelect(alerts[next].id)
    document.getElementById(alertRowId(alerts[next].id))?.focus()
  }
  return (
    <ul className="divide-y divide-line" aria-label="Uyarılar" onKeyDown={onKeyDown}>
      {alerts.map((a) => (
        <li key={a.id}>
          <button
            type="button"
            id={alertRowId(a.id)}
            onClick={() => onSelect(a.id)}
            aria-current={selected === a.id}
            className={cn('grid w-full gap-1 px-5 py-3 text-left hover:bg-surface-2', selected === a.id && 'bg-brass/10')}
          >
            <span className="flex flex-wrap items-center gap-2">
              <Badge tone={TYPE_META[a.type].tone} dot>
                {TYPE_META[a.type].label}
              </Badge>
              <span className="tnum text-sm font-semibold text-ink">{money(a.risk_amount, a.currency)}</span>
              <span className="text-xs text-muted">{day(a.date)}</span>
              {a.triage && (
                <Badge tone={TRIAGE[a.triage.status].tone} className={a.triage.status === 'false_alarm' ? 'line-through' : undefined}>
                  {TRIAGE[a.triage.status].label}
                </Badge>
              )}
              {a.explanation === 'llm_draft' && (a.lint > 0 ? <Badge tone="warning">Gerekçe · {a.lint} metin uyarısı</Badge> : <Badge tone="good">Gerekçe var</Badge>)}
              {!!a.text_warnings && (
                <Badge tone="warning" title="Ek metin denetimi uyarısı">
                  <AlertTriangle className="size-3" aria-hidden /> {a.text_warnings}
                  <span className="sr-only"> metin uyarısı</span>
                </Badge>
              )}
            </span>
            <span className="flex flex-wrap items-center gap-x-3 text-xs text-muted">
              <span>{a.supplier_id}</span>
              <span>{methodText(a)}</span>
              <span>{a.sources.join(' · ') || 'Hüküm yok'}</span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  )
}

const COLUMNS: Record<string, [string, string][]> = {
  invoices: [['invoice_no', 'Belge no'], ['date', 'Tarih'], ['amount', 'Tutar'], ['currency', 'Para'], ['order_id', 'Sipariş'], ['status', 'Durum']],
  payments: [['date', 'Tarih'], ['amount', 'Tutar'], ['currency', 'Para'], ['bank_reference', 'Banka işlem no'], ['kind', 'Tür'], ['status', 'Durum']],
  orders: [
    ['date', 'Tarih'],
    ['amount', 'Tutar'],
    ['currency', 'Para'],
    ['method', 'Yöntem'],
    ['need_id', 'İhtiyaç'],
    ['supplier_id', 'Tedarikçi'],
    ['approval_date', 'Onay'],
    ['market_research_date', 'Fiyat araşt.'],
  ],
  receipts: [['date', 'Tarih'], ['order_id', 'Sipariş'], ['accepted', 'Kabul']],
}
const TABLE_LABEL: Record<string, string> = { invoices: 'Faturalar', payments: 'Ödemeler', orders: 'Siparişler', receipts: 'Kabuller' }
const VALUE_TEXT: Record<string, string> = {
  issued: 'Düzenlendi', cancelled: 'İptal', credit: 'Alacak', completed: 'Tamamlandı', reversed: 'Ters kayıt', pending: 'Bekliyor',
  settlement: 'Kesin ödeme', advance: 'Avans', unknown: 'Bilinmiyor', direct_22d: '22/d', open: 'Açık ihale', true: 'Evet', false: 'Hayır',
}

function cell(key: string, value: unknown) {
  if (value === undefined || value === null || value === '') return '—'
  if (key === 'date') return day(String(value))
  if (key === 'amount') return Number.isFinite(Number(value)) ? money2.format(Number(value)) : String(value)
  return VALUE_TEXT[String(value)] ?? String(value)
}

function Records({ records }: { records: AlertDetail['records'] }) {
  const tables = ['invoices', 'payments', 'orders', 'receipts'].filter((t) => records.some((r) => r.table === t))
  return (
    <div className="grid gap-3">
      {tables.map((t) => (
        <div key={t} className="overflow-x-auto" tabIndex={0} role="region" aria-label={TABLE_LABEL[t]}>
          <p className="eyebrow mb-1">{TABLE_LABEL[t]}</p>
          <table className="w-full min-w-[28rem] text-left text-xs">
            <thead className="text-muted">
              <tr>
                <th className="py-1 pr-3 font-semibold">Kanıt</th>
                <th className="py-1 pr-3 font-semibold">Kayıt</th>
                {COLUMNS[t].map(([, label]) => (
                  <th key={label} className="py-1 pr-3 font-semibold">
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="tnum text-ink-2">
              {records
                .filter((r) => r.table === t)
                .map((r) => (
                  <tr key={r.id} className="border-t border-line">
                    <td className="py-1 pr-3 font-semibold text-ink">{r.id}</td>
                    <td className="py-1 pr-3">{String(r.record.id)}</td>
                    {COLUMNS[t].map(([k]) => (
                      <td key={k} className="py-1 pr-3">
                        {cell(k, r.record[k])}
                      </td>
                    ))}
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      ))}
    </div>
  )
}

function Sources({ detail }: { detail: AlertDetail }) {
  const { legal } = detail
  if (!legal.sources.length)
    return (
      <Notice tone="warning" title="Mevzuat paketi kurulmadı">
        {FAILURE[legal.abstention_reason ?? ''] ?? legal.abstention_reason}
        {legal.abstention_reason === 'no_verified_retrieval' && (
          <span className="mt-1 block">
            Defterin kurum bağlamında kamu ihale, bütçe ve mal kabul kapsamı "Kapsamda" değilse veya "Kapsam belgesi" ile "Mal kabul dayanağı" boşsa
            hüküm bağlanmaz; Excel şablonunun Kullanim sayfasından doldurun.
          </span>
        )}
      </Notice>
    )
  return (
    <div className="grid gap-3">
      {legal.sources.map((s) => {
        const resolution = s.resolutions[0]
        return (
          <article key={s.source_id} className="rounded-lg border border-line bg-surface-2/60 px-4 py-3">
            <header className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="text-sm font-bold text-ink">
                  {s.law} · m.{s.article}
                </p>
                <p className="text-xs text-muted">{s.title}</p>
              </div>
              <Badge tone="good" dot>
                İşlem tarihinde yürürlükte
              </Badge>
            </header>
            <p className="mt-2 text-sm text-ink-2">{s.finding_connection}</p>
            {s.excerpts.slice(0, 3).map((e) => (
              <blockquote key={e.id} className="mt-2 border-l-2 border-brass/60 pl-3 text-sm italic text-ink-2">
                {e.text}
              </blockquote>
            ))}
            <p className="mt-2 text-xs text-muted">
              Sürüm {s.version_id}
              {resolution?.effective_from && ` · yürürlük ${day(resolution.effective_from)}`}
              {resolution?.verified_through && ` · resmî metinle ${day(resolution.verified_through)} tarihine kadar doğrulandı`} ·{' '}
              <a
                className="underline underline-offset-2"
                href={s.url}
                target="_blank"
                rel="noreferrer"
                aria-label={`${s.law} m.${s.article} resmî kaynak (yeni sekmede açılır)`}
              >
                resmî kaynak
              </a>
            </p>
            <p className="mt-1 text-xs text-muted">Sınır: {s.mapping_limit}</p>
          </article>
        )
      })}
      {legal.rejected.length > 0 && (
        <p className="text-xs text-muted">
          Kapsama uyan ama bu bulguya bağlanmayan {legal.rejected.length} hüküm modele verilmedi: {legal.rejected.map((r) => r.source_id).join(', ')}.
        </p>
      )}
    </div>
  )
}

function Explanation({ rid, detail }: { rid: string; detail: AlertDetail }) {
  const explain = useExplainAlert(rid, detail.alert.id)
  const waited = useElapsed(explain.isPending)
  const e = detail.explanation
  const sources = new Map(detail.legal.sources.map((s) => [s.source_id, `${s.law.split(' ')[0]} m.${s.article.split(' ')[0]}`]))
  const facts = new Map(detail.facts.map((f) => [f.id, f.label]))
  const questions = new Map(detail.legal.questions.map((q) => [q.id, q.text]))
  return (
    <section aria-labelledby="erp-explain" className="grid gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 id="erp-explain" className="text-sm font-bold text-ink">
          Mevzuata dayalı gerekçe
        </h3>
        <Button variant={e?.status === 'llm_draft' ? 'secondary' : 'primary'} disabled={explain.isPending || !detail.legal.sources.length} onClick={() => explain.mutate()}>
          <Sparkles className="size-4" aria-hidden />
          {explain.isPending ? 'Yerel model yazıyor…' : e ? 'Yeniden üret' : 'Gerekçe üret (yerel model)'}
        </Button>
      </div>
      {explain.isPending && (
        <p role="status" className="text-sm text-muted">
          Yerel model çalışıyor ({waited} sn). İlk çağrıda model belleğe yüklenir; bu bir dakikayı bulabilir.
        </p>
      )}
      {explain.isPending && <Skeleton className="h-24" />}
      {explain.isError && <Notice tone="critical">{errorMessage(explain.error)}</Notice>}
      {!e && !explain.isPending && (
        <p className="text-sm text-muted">
          Model yalnız yukarıdaki olgular, kayıtlar ve işlem tarihinde geçerli hükümlerle beslenir. Her cümlesi olgu ve kaynak kimliğine bağlanmak
          zorundadır; kesin hüküm, pakette olmayan sayı veya kaynak içeren taslak reddedilir.
        </p>
      )}
      {e?.status === 'llm_draft' && e.output && (
        <div className="grid gap-3 rounded-lg border border-line px-4 py-3">
          <p className="text-sm text-ink">{e.output.case_summary}</p>
          {e.output.connections.map((c, i) => (
            <div key={i} className="grid gap-1 border-t border-line pt-2">
              <p className="text-sm text-ink-2">{c.explanation}</p>
              <p className="flex flex-wrap gap-1.5 text-xs">
                {c.source_ids.map((s) => (
                  <Badge key={s} tone="brass">
                    <BookOpen className="size-3" aria-hidden /> {sources.get(s) ?? s}
                  </Badge>
                ))}
                {c.fact_ids.map((f) => (
                  <Badge key={f} tone="neutral" title={facts.get(f)}>
                    {f}
                    <span className="sr-only">: {facts.get(f)}</span>
                  </Badge>
                ))}
              </p>
            </div>
          ))}
          <div className="border-t border-line pt-2">
            <p className="eyebrow">İncelenecek sorular</p>
            <ul className="mt-1 list-disc pl-5 text-sm text-ink-2">
              {e.output.question_ids.map((q) => (
                <li key={q}>{questions.get(q) ?? q}</li>
              ))}
            </ul>
          </div>
          {e.lint && e.lint.length > 0 && (
            <Notice tone="warning" title="Metin uyarısı: okurken dikkat">
              <ul className="list-disc pl-5">
                {e.lint.map((w, i) => (
                  <li key={i}>{w.message}</li>
                ))}
              </ul>
            </Notice>
          )}
          <p className="text-xs text-muted">
            Denetimden geçti: şema, olgu/kaynak bağları, sayılar, koşullu dil, kesin hüküm yasağı · {e.model_identity?.model}
            {e.prompt ? ` · istem ${PROMPT_LABEL[e.prompt] ?? e.prompt}` : ''}
            {e.lint ? ` · ek metin kontrolü (taraf rolleri, çekincesiz ağır ifade, kayıt numaraları): ${e.lint.length ? `${e.lint.length} uyarı` : 'temiz'}` : ''}
          </p>
          {e.text_audit && e.text_audit.warnings.length > 0 && (
            <Notice tone="warning" title="Ek metin denetimi: taslağı okurken dikkat">
              <ul className="grid gap-1">
                {e.text_audit.warnings.map((w, i) => (
                  <li key={i}>
                    {w.message} <span className="text-muted">“{w.excerpt}”</span>
                  </li>
                ))}
              </ul>
              <p className="mt-1 text-xs text-muted">Taslak silinmedi; uyarılar yüzey sezgisidir, hukuki değerlendirme değildir.</p>
            </Notice>
          )}
          {e.text_audit && e.text_audit.warnings.length === 0 && (
            <p className="text-xs text-muted">Ek metin denetimi (taraf rolü, kesin hüküm, binlik ayraçlı sayı): uyarı yok. Bu, hukuki doğruluk anlamına gelmez.</p>
          )}
        </div>
      )}
      {e && e.status !== 'llm_draft' && (
        <Notice tone={e.status === 'rejected' ? 'warning' : 'info'} title={e.status === 'rejected' ? 'Taslak denetimden geçmedi' : 'Açıklama üretilmedi'}>
          {FAILURE[e.failure_code ?? ''] ?? e.failure_code}
        </Notice>
      )}
    </section>
  )
}

function TriagePanel({ rid, detail }: { rid: string; detail: AlertDetail }) {
  const save = useTriageAlert(rid, detail.alert.id)
  const current: TriageKey = detail.triage?.status ?? 'open'
  const saved = detail.triage?.note ?? ''
  const [note, setNote] = useState(saved)
  const dirty = note.trim() !== saved
  const choose = (s: TriageKey) => save.mutate({ status: s === 'open' ? null : s, note: s === 'open' ? '' : note })
  return (
    <section aria-label="İnceleme durumu" className="grid gap-2 rounded-lg border border-line bg-surface-2/40 px-4 py-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="eyebrow">Denetçi kararı</p>
        {detail.triage && <span className="text-xs text-muted">Son değişiklik {detail.triage.updated.slice(0, 16).replace('T', ' ')}</span>}
      </div>
      <div className="flex flex-wrap gap-2" role="group" aria-label="Uyarının inceleme durumu">
        {TRIAGE_KEYS.map((s) => (
          <Button
            key={s}
            size="sm"
            variant={current === s ? 'primary' : 'secondary'}
            aria-pressed={current === s}
            title={TRIAGE[s].hint}
            disabled={save.isPending}
            onClick={() => current !== s && choose(s)}
          >
            {TRIAGE[s].label}
          </Button>
        ))}
      </div>
      <label className="sr-only" htmlFor={`triage-note-${detail.alert.id}`}>
        Karar notu
      </label>
      <Textarea
        id={`triage-note-${detail.alert.id}`}
        className="min-h-16 text-sm"
        maxLength={1000}
        value={note}
        onChange={(e) => setNote(e.target.value)}
        placeholder="Not: hangi belgeye bakıldı, neden yanlış alarm, kime devredildi…"
      />
      {dirty && (
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant="secondary" disabled={save.isPending} onClick={() => choose(current === 'open' ? 'reviewed' : current)}>
            {current === 'open' ? 'Notla birlikte "İncelendi" olarak kaydet' : 'Notu kaydet'}
          </Button>
          <span className="text-xs text-muted">Kaydedilmemiş not</span>
        </div>
      )}
      {save.isError && <Notice tone="critical">{errorMessage(save.error)}</Notice>}
      <p className="text-xs text-muted">
        Karar bu bilgisayarda saklanır. Aynı defter yeniden tarandığında geri gelir ve CSV raporuna yazılır. "Açık"a dönmek kararı ve notu siler.
      </p>
    </section>
  )
}

function SupplierCard({
  alerts,
  currency,
  active,
  onPick,
}: {
  alerts: AuditAlert[]
  currency: string | null
  active: string | null
  onPick: (supplier: string | null) => void
}) {
  const rows = useMemo(() => {
    const by = new Map<string, { id: string; alerts: number; open: number; risk: number; types: Set<AuditType> }>()
    for (const a of alerts) {
      const row = by.get(a.supplier_id) ?? { id: a.supplier_id, alerts: 0, open: 0, risk: 0, types: new Set<AuditType>() }
      row.alerts += 1
      row.open += triageOf(a) === 'open' ? 1 : 0
      row.risk += a.risk_amount
      row.types.add(a.type)
      by.set(a.supplier_id, row)
    }
    return [...by.values()].sort((x, y) => (currency ? y.risk - x.risk : 0) || y.alerts - x.alerts || x.id.localeCompare(y.id))
  }, [alerts, currency])
  if (rows.length < 2) return null
  const top = rows.slice(0, 8)
  const max = Math.max(...top.map((r) => (currency ? r.risk : r.alerts)), 1)
  const rest = rows.length - top.length
  return (
    <Card>
      <CardHeader
        title="Tedarikçi bazlı risk"
        description={`${int.format(rows.length)} tedarikçide uyarı var${currency ? '; risk tutarına göre sıralı' : '; para birimleri farklı, uyarı sayısına göre sıralı'}. Satıra tıklayınca liste o tedarikçiye süzülür.`}
      />
      <div className="overflow-x-auto px-5 pb-4">
        <table className="w-full min-w-[34rem] text-left text-sm">
          <thead className="text-xs text-muted">
            <tr>
              <th className="py-1 pr-3 font-semibold">Tedarikçi</th>
              <th className="py-1 pr-3 font-semibold">Uyarı</th>
              <th className="py-1 pr-3 font-semibold">Açık</th>
              <th className="py-1 pr-3 font-semibold">Türler</th>
              <th className="w-1/3 py-1 font-semibold">{currency ? 'Risk tutarı' : 'Uyarı payı'}</th>
            </tr>
          </thead>
          <tbody>
            {top.map((r) => {
              const on = active === r.id
              const share = (currency ? r.risk : r.alerts) / max
              return (
                <tr key={r.id} className={cn('border-t border-line', on && 'bg-brass/10')}>
                  <td className="py-1.5 pr-3">
                    <button
                      type="button"
                      className="whitespace-nowrap font-semibold text-ink underline-offset-2 hover:underline"
                      aria-pressed={on}
                      onClick={() => onPick(on ? null : r.id)}
                    >
                      {r.id}
                    </button>
                  </td>
                  <td className="tnum py-1.5 pr-3 text-ink">{r.alerts}</td>
                  <td className="tnum py-1.5 pr-3 text-ink-2">{r.open}</td>
                  <td className="py-1.5 pr-3">
                    <span className="text-xs text-ink-2">
                      {TYPES.filter((t) => r.types.has(t))
                        .map((t) => TYPE_SHORT[t])
                        .join(' · ')}
                    </span>
                  </td>
                  <td className="py-1.5">
                    <span className="flex items-center gap-2">
                      <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-2" aria-hidden>
                        <span className="block h-full rounded-full bg-brass" style={{ width: `${Math.max(2, share * 100)}%` }} />
                      </span>
                      <span className="tnum w-28 text-right text-xs font-semibold text-ink">{currency ? money(r.risk, currency) : int.format(r.alerts)}</span>
                    </span>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
        {rest > 0 && <p className="mt-2 text-xs text-muted">Listede olmayan {int.format(rest)} tedarikçi daha var; aramayla bulunabilir.</p>}
      </div>
    </Card>
  )
}

type Range = { from: string; to: string; min: string }
const NO_RANGE: Range = { from: '', to: '', min: '' }
const SEARCH_ID = 'erp-alert-search'
const FILTER_LABEL = 'text-[0.6875rem] font-semibold text-muted'

function ListToolbar({
  run,
  status,
  onStatus,
  query,
  onQuery,
  supplier,
  onSupplier,
  range,
  onRange,
}: {
  run: AuditRun
  status: TriageKey | 'all'
  onStatus: (s: TriageKey | 'all') => void
  query: string
  onQuery: (q: string) => void
  supplier: string | null
  onSupplier: (s: string | null) => void
  range: Range
  onRange: (r: Range) => void
}) {
  const counts = run.triage?.counts
  const options: [string, string][] = [
    ['all', `Bütün durumlar (${int.format(run.alerts?.length ?? 0)})`],
    ...TRIAGE_KEYS.map((k): [string, string] => [k, `${TRIAGE[k].label}${counts ? ` (${int.format(counts[k])})` : ''}`]),
  ]
  return (
    <div className="grid gap-2 border-b border-line px-5 pb-3">
      <div className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)] gap-2">
        <label className="grid gap-1">
          <span className={FILTER_LABEL}>Durum</span>
          <NativeSelect aria-label="İnceleme durumuna göre süz" value={status} onChange={(v) => onStatus(v as TriageKey | 'all')} options={options} className="h-9 text-sm" />
        </label>
        <label className="grid gap-1">
          <span className={FILTER_LABEL}>Ara</span>
          <span className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-muted" aria-hidden />
            <Input
              id={SEARCH_ID}
              aria-label="Tedarikçi, kayıt veya uyarı numarası ara"
              title="Kısayol: /"
              className="h-9 pl-8 text-sm"
              value={query}
              onChange={(e) => onQuery(e.target.value)}
              placeholder="TED-…, I901-…, E000…"
            />
          </span>
        </label>
      </div>
      <div className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,1fr)] gap-2">
        <label className="grid gap-1">
          <span className={FILTER_LABEL}>Başlangıç</span>
          <Input
            type="date"
            aria-label="Bu tarihten itibaren"
            className="h-9 text-sm"
            value={range.from}
            max={range.to || undefined}
            onChange={(e) => onRange({ ...range, from: e.target.value })}
          />
        </label>
        <label className="grid gap-1">
          <span className={FILTER_LABEL}>Bitiş</span>
          <Input
            type="date"
            aria-label="Bu tarihe kadar"
            className="h-9 text-sm"
            value={range.to}
            min={range.from || undefined}
            onChange={(e) => onRange({ ...range, to: e.target.value })}
          />
        </label>
        <label className="grid gap-1">
          <span className={FILTER_LABEL}>En az tutar</span>
          <Input
            type="number"
            inputMode="decimal"
            min={0}
            step={1000}
            aria-label="En düşük risk tutarı"
            placeholder="0"
            className="h-9 text-sm"
            value={range.min}
            onChange={(e) => onRange({ ...range, min: e.target.value })}
          />
        </label>
      </div>
      {(range.from || range.to || range.min) && (
        <button type="button" className="inline-flex w-fit items-center gap-0.5 text-xs font-semibold text-ink-2 hover:text-ink" onClick={() => onRange(NO_RANGE)}>
          <X className="size-3" aria-hidden /> tarih ve tutar süzgecini kaldır
        </button>
      )}
      {supplier && (
        <span className="flex items-center gap-2 text-xs text-muted">
          Tedarikçi: <Badge tone="brass">{supplier}</Badge>
          <button type="button" className="inline-flex items-center gap-0.5 font-semibold text-ink-2 hover:text-ink" onClick={() => onSupplier(null)}>
            <X className="size-3" aria-hidden /> kaldır
          </button>
        </span>
      )}
    </div>
  )
}

const LINT_SHORT: Record<string, string> = {
  supplier_called_buyer: 'tedarikçiye "alıcı" denmiş',
  buyer_called_supplier: 'alıcıya "tedarikçi" denmiş',
  unhedged_severe_claim: 'çekincesiz ağır ifade',
  unknown_record: 'uyarıda olmayan kayıt numarası',
}

function TriageBackupCard() {
  const [file, setFile] = useState<File | null>(null)
  const preview = useTriageImport()
  const apply = useTriageImport()
  const p = preview.data?.preview
  const r = apply.data?.result
  return (
    <Card>
      <CardHeader
        title="Denetçi kararlarının yedeği"
        description="Kararlar bu bilgisayarda tutulur. Başka bir bilgisayara taşımak veya saklamak için dışa aktarın. İçe aktarma yalnız eksik kararları ekler; var olan bir kararın üzerine yazmaz."
        actions={
          <a
            className="inline-flex items-center gap-1 text-sm font-semibold text-brass-strong underline-offset-2 hover:underline"
            href={`${ERP_BASE}/triage/export`}
          >
            <Download className="size-3.5" aria-hidden /> Dışa aktar
          </a>
        }
      />
      <div className="grid gap-3 px-5 pb-4">
        <div className="flex flex-wrap items-center gap-2">
          <label className="sr-only" htmlFor="triage-import">
            Karar yedeği dosyası
          </label>
          <input
            id="triage-import"
            type="file"
            accept="application/json,.json"
            className="text-sm"
            onChange={(e) => {
              const f = e.target.files?.[0] ?? null
              setFile(f)
              apply.reset()
              if (f) preview.mutate({ file: f, apply: false })
              else preview.reset()
            }}
          />
        </div>
        {preview.isError && <Notice tone="critical">{errorMessage(preview.error)}</Notice>}
        {p && !r && (
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <span className="text-ink-2">
              {int.format(p.total)} karar · eklenecek <strong className="text-ink">{int.format(p.new)}</strong> · zaten aynı {int.format(p.existing)} · burada farklı
              karar olduğu için korunacak {int.format(p.conflicts)}
            </span>
            <Button size="sm" variant="primary" disabled={!file || !p.new || apply.isPending} onClick={() => file && apply.mutate({ file, apply: true })}>
              {p.new ? `${int.format(p.new)} kararı ekle` : 'Eklenecek karar yok'}
            </Button>
          </div>
        )}
        {apply.isError && <Notice tone="critical">{errorMessage(apply.error)}</Notice>}
        {r && (
          <Notice tone="good" title={`${int.format(r.added)} karar eklendi`}>
            {int.format(r.kept_existing)} karar bu bilgisayardaki farklı kararla çakıştığı için olduğu gibi bırakıldı; hiçbir kararın üzerine yazılmadı.
          </Notice>
        )}
      </div>
    </Card>
  )
}

function AuditFindingCard({ finding }: { finding: AuditFinding }) {
  const rationaleText = finding.rationale_status === 'accepted' ? 'yerel model gerekçesi aşağıda' : 'henüz yazılmadı'
  return (
    <section aria-label="Denetim bulgusu" className="grid gap-3 rounded-lg border border-line bg-surface-2/40 px-4 py-3">
      <p className="eyebrow">Denetim bulgusu</p>
      <dl className="grid gap-2 text-sm">
        <div className="grid grid-cols-[5.5rem_1fr] gap-2">
          <dt className="font-semibold text-muted">Tespit</dt>
          <dd className="text-ink-2">{finding.condition}</dd>
        </div>
        <div className="grid grid-cols-[5.5rem_1fr] gap-2 border-t border-line pt-2">
          <dt className="font-semibold text-muted">Kriter</dt>
          <dd className="text-ink-2">
            {finding.criteria.length > 0 ? (
              <ul className="grid gap-1">
                {finding.criteria.map((c) => (
                  <li key={`${c.source_id}:${c.version_id}`}>
                    {c.law} m.{c.article} · {c.title}
                  </li>
                ))}
              </ul>
            ) : (
              (finding.criteria_note ?? '—')
            )}
          </dd>
        </div>
        <div className="grid grid-cols-[5.5rem_1fr] gap-2 border-t border-line pt-2">
          <dt className="font-semibold text-muted">Etki</dt>
          <dd className="tnum font-semibold text-ink">
            {finding.effect.label}: {money(finding.effect.amount, finding.effect.currency)}
          </dd>
        </div>
        <div className="grid grid-cols-[5.5rem_1fr] gap-2 border-t border-line pt-2">
          <dt className="font-semibold text-muted">Neden</dt>
          <dd className="text-ink-2">{finding.cause}</dd>
        </div>
        <div className="grid grid-cols-[5.5rem_1fr] gap-2 border-t border-line pt-2">
          <dt className="font-semibold text-muted">Öneri</dt>
          <dd className="text-ink-2">{finding.recommendation}</dd>
        </div>
      </dl>
      <p className="border-t border-line pt-2 text-xs text-muted">
        Bulgu taslağıdır; hukuki karar değildir. Gerekçe: {rationaleText}
      </p>
    </section>
  )
}

function Detail({ rid, aid, triage }: { rid: string; aid: string; triage: boolean }) {
  const mode = usePrefs((s) => s.mode)
  const q = useAlertDetail(rid, aid)
  if (q.isLoading) return <Skeleton className="h-96" />
  if (q.isError || !q.data) return <Notice tone="critical">{errorMessage(q.error)}</Notice>
  const d = q.data
  const originLabel =
    mode === 'user'
      ? d.finding.origin === 'engine'
        ? 'Kural teyit etti'
        : d.finding.origin === 'rule_candidate'
          ? 'Kural adayı'
          : 'Olasılık tahmini'
      : d.finding.origin === 'engine'
        ? 'Kural motoru teyit etti'
        : d.finding.origin === 'rule_candidate'
          ? 'ERP kuralı adayı · motor yıl bazlı bakar'
          : 'Model adayı · motorda karşılığı yok'
  return (
    <div className="grid gap-5 px-5 py-4">
      <header className="grid gap-1">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={TYPE_META[d.alert.type].tone} dot>
            {TYPE_META[d.alert.type].label}
          </Badge>
          {mode === 'admin' && <Badge tone="neutral">{methodText(d.alert)}</Badge>}
          <Badge tone={d.finding.origin === 'engine' ? 'good' : 'info'}>{originLabel}</Badge>
          <Badge tone="info">Hukuki hüküm verilmedi</Badge>
        </div>
        <h3 className="text-base font-bold text-ink">{d.finding.title}</h3>
        <p className="text-sm text-ink-2">{d.finding.observation}</p>
      </header>
      {d.audit_finding && <AuditFindingCard finding={d.audit_finding} />}
      {triage && <TriagePanel key={`${rid}:${d.alert.id}:${d.triage?.updated ?? ''}`} rid={rid} detail={d} />}
      <section className="grid gap-2" aria-label="Hesaplanan olgular">
        <p className="eyebrow">Hesaplanan olgular</p>
        <dl className="grid gap-1.5">
          {d.facts.map((f) => (
            <div key={f.id} className="grid grid-cols-[2.5rem_1fr] gap-2 text-sm sm:grid-cols-[2.5rem_1fr_auto]">
              <dt className="font-semibold text-muted">{f.id}</dt>
              <dd className="text-ink-2">{f.label}</dd>
              <dd className="tnum col-start-2 font-semibold text-ink sm:col-start-3">{f.value}</dd>
            </div>
          ))}
        </dl>
      </section>
      <section className="grid gap-2" aria-label="Kaynak kayıtlar">
        <p className="eyebrow">Kaynak kayıtlar</p>
        <Records records={d.records} />
      </section>
      <section className="grid gap-2" aria-label="Mevzuat dayanağı">
        <p className="eyebrow">İşlem tarihinde geçerli mevzuat dayanağı</p>
        <Sources detail={d} />
      </section>
      <Explanation key={`${rid}:${d.alert.id}`} rid={rid} detail={d} />
      <section className="grid gap-1 text-sm">
        <p className="eyebrow">Kesinleşmeden önce</p>
        <ul className="list-disc pl-5 text-ink-2">
          {d.finding.missing_information.map((m) => (
            <li key={m}>{m}</li>
          ))}
        </ul>
        {d.finding.alternative_explanations.map((m) => (
          <p key={m} className="text-muted">
            Başka açıklama: {m}
          </p>
        ))}
      </section>
    </div>
  )
}

const ENGINE_STATUS: Record<string, string> = {
  insufficient_evidence: 'Motor: kanıt yetersiz, belge gerekli',
  no_engine_control: 'Motorda kontrol yok',
  no_engine_finding: 'Motor bulgu üretmedi',
  review_candidate: 'Motor: inceleme adayı (hüküm değil)',
  control_standard: 'İç kontrol standardı (Standart 9)',
  sources_unavailable: 'Kaynak yüklenemedi',
  subcase_limit: 'Kayıt sınırı aşıldı',
  invalid_records: 'Kayıtlar doğrulanamadı',
}

const CONTROL_SIGNAL_LABELS: Partial<Record<SignalType, string>> = {
  sod_order_receipt: 'Siparişi açan kişi teslim alımı da kaydetmiş',
  sod_invoice_payment: 'Faturayı kaydeden kişi ödemeyi de yapmış',
  price_change_after_receipt: 'Teslim veya faturadan sonra sipariş fiyatı değişmiş',
}

const isControlSignal = (t: SignalType): boolean => t in CONTROL_SIGNAL_LABELS

const TEMPORAL_CONTROL_TEXT: Record<string, string> = {
  in_force_no_repeal_found: 'İşlem tarihinde yürürlükte; kaldırıldığına dair düzenleme bulunamadı (doğrulama 19.12.2026)',
  not_in_force_on_date: 'İşlem tarihinde yürürlükte değil',
}

function safeExternalUrl(url: string | undefined): string | null {
  if (!url) return null
  return url.startsWith('https://') || url.startsWith('http://') ? url : null
}

function recordList(ids: string[]) {
  return ids.length > 6 ? `${ids.slice(0, 6).join(' · ')} … (${ids.length} kayıt)` : ids.join(' · ')
}

function signalDetail(s: ReviewSignal): string | null {
  const d = s.detail
  const pct = (v: unknown) => `%${(Number(v) * 100).toLocaleString('tr-TR', { maximumFractionDigits: 1 })}`
  if (s.type === 'near_limit_cluster' && Array.isArray(d.ratios)) {
    return `${d.orders} sipariş · ${d.days} gün içinde · limitin ${d.ratios.map(pct).join(', ')}'i`
  }
  if (s.type === 'supplier_concentration') return `22/d harcamasının ${pct(d.share)}'i · ${d.orders} sipariş · ${d.suppliers} tedarikçi arasında`
  if (s.type === 'ghost_supplier') return `${d.payments} ödeme · ${d.invoices} fatura · hiç kabul kaydı yok · ilk ödeme ${day(String(d.first_payment))}`
  if (isControlSignal(s.type)) {
    const parts: string[] = []
    const user = typeof d.user === 'string' ? d.user : typeof d.changed_by === 'string' ? d.changed_by : null
    if (user) parts.push(`Kullanıcı: ${user}`)
    if (s.type === 'sod_order_receipt') {
      parts.push(`Sipariş: ${day(String(d.order_created ?? ''))} · Teslim: ${day(s.date)}`)
    } else if (s.type === 'sod_invoice_payment') {
      parts.push(`Fatura kaydı: ${day(String(d.invoice_recorded ?? ''))} · Ödeme: ${day(s.date)}`)
    } else if (s.type === 'price_change_after_receipt') {
      const firstReceipt = typeof d.first_receipt === 'string' ? day(d.first_receipt) : '—'
      const firstInvoice = typeof d.first_invoice === 'string' ? day(d.first_invoice) : '—'
      parts.push(`Fiyat değişikliği: ${day(String(d.change_date ?? s.date))} · İlk teslim: ${firstReceipt} · İlk fatura: ${firstInvoice}`)
      if (d.same_user_as_receipt) parts.push('Teslimi kaydeden aynı kişi')
    }
    return parts.join(' · ')
  }
  return null
}

function plainSignalStatus(status: string): string {
  if (status === 'insufficient_evidence') return 'Belge gerekli'
  if (status === 'review_candidate') return 'İncelenmeli'
  if (status === 'control_standard') return 'İç kontrol standardı'
  if (status === 'sources_unavailable') return 'Kaynak yüklenemedi'
  return 'Bilgi amaçlı'
}

function SignalsCard({ block, currency, rid }: { block: ReviewSignals; currency: string | null; rid: string }) {
  const mode = usePrefs((s) => s.mode)
  const [type, setType] = useState<SignalType | null>(null)
  const [all, setAll] = useState(false)
  const items = block.items.filter((s) => !type || s.type === type)
  const shown = all ? items : items.slice(0, 10)
  const kinds = Object.keys(block.types) as SignalType[]
  const baseKinds = kinds.filter((k) => !isControlSignal(k))
  const controlKinds = kinds.filter((k) => isControlSignal(k))
  const signalLabel = (k: SignalType) => block.types[k] ?? CONTROL_SIGNAL_LABELS[k] ?? k
  return (
    <Card>
      <CardHeader
        title="İnceleme işaretleri"
        actions={
          <a
            className="inline-flex items-center gap-1 text-sm font-semibold text-brass-strong underline-offset-2 hover:underline"
            href={`${ERP_BASE}/runs/${rid}/signals.csv`}
            aria-label="İnceleme işaretlerini CSV olarak indir"
          >
            <Download className="size-3.5" aria-hidden /> İşaretler (CSV)
          </a>
        }
        description="Uyarı listesinden ayrı tutulur ve yerel modele gönderilmez. Bu türlerin hiçbiri korpustaki bir kuralı tek başına çiğnemez: limitin hemen altında kalmak, büyük tedarikçi payı veya başka sistemde tutulan kabul meşru olabilir. Motorda kontrolü olan türlerde kural motoru kayıtları yeniden okur ve hangi belgenin eksik olduğunu yazar; hüküm vermez, mevzuat uydurulmaz."
      />
      <div className="grid gap-2 px-5" role="group" aria-label="İnceleme işareti türüne göre süz">
        <div className="flex flex-wrap gap-2">
          {baseKinds.map((k) => (
            <Button key={k} size="sm" variant={type === k ? 'primary' : 'secondary'} aria-pressed={type === k} onClick={() => setType(type === k ? null : k)}>
              {signalLabel(k)} · {block.by_type[k] ?? 0}
            </Button>
          ))}
        </div>
        {controlKinds.length > 0 && (
          <div className="grid gap-1.5 pt-1">
            <p className="eyebrow">İç kontrol (görevler ayrılığı ve fiyat değişikliği)</p>
            <div className="flex flex-wrap gap-2">
              {controlKinds.map((k) => (
                <Button key={k} size="sm" variant={type === k ? 'primary' : 'secondary'} aria-pressed={type === k} onClick={() => setType(type === k ? null : k)}>
                  {signalLabel(k)} · {block.by_type[k] ?? 0}
                </Button>
              ))}
            </div>
          </div>
        )}
      </div>
      {block.score && (
        <p className="tnum px-5 pt-2 text-xs text-muted">
          Enjekte etiketlerle:{' '}
          {kinds
            .filter((k) => block.score![k])
            .map((k) => {
              const r = block.score![k]!
              return `${signalLabel(k)} ${r.tp} doğru / ${r.fp} yanlış / ${r.fn} kaçırılan${r.overlap_existing_labels ? ` (${r.overlap_existing_labels} mevcut uyarıyla çakışan)` : ''}`
            })
            .join(' · ')}
          . Etiketler sentetiktir.
        </p>
      )}
      {!items.length ? (
        <p className="px-5 py-4 text-sm text-muted">Bu türde işaret yok.</p>
      ) : (
        <div className="overflow-x-auto px-5 py-3">
          <table className="w-full min-w-[44rem] text-left text-sm">
            <thead className="text-xs text-muted">
              <tr>
                <th className="py-1 pr-3 font-semibold">Tür</th>
                <th className="py-1 pr-3 font-semibold">Tarih</th>
                <th className="py-1 pr-3 font-semibold">Tedarikçi</th>
                <th className="py-1 pr-3 text-right font-semibold">Tutar</th>
                <th className="py-1 pr-3 font-semibold">Kayıtlar</th>
                <th className="py-1 font-semibold">Motor ve eksik belge</th>
              </tr>
            </thead>
            <tbody className="tnum align-top">
              {shown.map((s) => (
                <tr key={s.id} className="border-t border-line">
                  <td className="py-1.5 pr-3 font-semibold text-ink">{s.title}</td>
                  <td className="py-1.5 pr-3">{day(s.date)}</td>
                  <td className="py-1.5 pr-3">{s.supplier_id}</td>
                  <td className="py-1.5 pr-3 text-right">{money(s.amount, currency ?? s.currency)}</td>
                  <td className="py-1.5 pr-3 text-xs text-muted">
                    {recordList([...s.invoices, ...s.orders, ...s.payments])}
                    {signalDetail(s) && <span className="block">{signalDetail(s)}</span>}
                    {s.type === 'invoice_before_order' && (
                      <span className="block">
                        fatura {day(String(s.detail.invoice_date))} · sipariş {day(String(s.detail.order_date))}
                      </span>
                    )}
                    {s.type === 'shared_bank_reference' && <span className="block">banka işlem no {String(s.detail.bank_reference)}</span>}
                  </td>
                  <td className="py-1.5 text-xs text-ink-2">
                    {mode === 'user' ? (
                      plainSignalStatus(s.engine.status)
                    ) : (
                      <>
                        {s.type === 'near_limit_cluster' && s.engine.status === 'no_engine_finding'
                          ? 'Motor: her sipariş limitin altında, limit bulgusu yok'
                          : (ENGINE_STATUS[s.engine.status] ?? s.engine.status)}
                        {s.sources.length > 0 && (
                          <span className="block text-muted">
                            {s.engine.status === 'control_standard' ? 'Sabitlenmiş uyum standardı' : 'Motorun bağladığı kaynak'}: {s.sources.join(', ')} (hüküm değil)
                          </span>
                        )}
                        {(s.engine.missing_information ?? []).slice(0, 1).map((m) => (
                          <span key={m} className="block text-muted">
                            Gerekli: {m}
                          </span>
                        ))}
                        {s.engine.status === 'no_engine_control' && s.engine.note && (
                          <span className="block text-muted">{s.engine.note}</span>
                        )}
                      </>
                    )}
                    {s.engine.status === 'control_standard' && (
                      <details className="mt-1">
                        <summary className="cursor-pointer font-semibold text-brass-strong hover:underline">
                          Standart 9 metni
                        </summary>
                        <div className="mt-1.5 grid gap-1.5 rounded border border-line bg-surface-2/60 p-2">
                          {(s.engine.sources ?? []).map((src) => (
                            <div key={src.source_id} className="grid gap-1">
                              {src.excerpts.map((ex) => {
                                const url = safeExternalUrl(ex.document_url)
                                return (
                                  <blockquote key={ex.id} className="border-l-2 border-brass/60 pl-2 italic text-ink-2">
                                    “{ex.text}”
                                    {ex.page !== undefined && (
                                      <span className="ml-1 not-italic text-muted">
                                        {url ? (
                                          <a className="underline underline-offset-2" href={url} target="_blank" rel="noreferrer">
                                            (s. {ex.page})
                                          </a>
                                        ) : (
                                          `(s. ${ex.page})`
                                        )}
                                      </span>
                                    )}
                                  </blockquote>
                                )
                              })}
                              <p className="text-muted">{src.instrument}</p>
                              <p className="text-muted">
                                {TEMPORAL_CONTROL_TEXT[src.temporal_status] ?? src.temporal_basis ?? src.temporal_status}
                              </p>
                            </div>
                          ))}
                          {!(s.engine.sources?.length) && (
                            <p className="text-muted">
                              Kaynak alıntıları bu yanıtta bulunamadı{s.sources.length ? ` (${s.sources.join(', ')})` : ''}.
                            </p>
                          )}
                          {s.engine.note && <p className="text-muted">{s.engine.note}</p>}
                        </div>
                      </details>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {items.length > 10 && (
            <Button size="sm" variant="ghost" className="mt-2" onClick={() => setAll(!all)}>
              {all ? 'İlk 10 işareti göster' : `Bütün işaretleri göster (${items.length})`}
            </Button>
          )}
        </div>
      )}
    </Card>
  )
}


/* ------------------------------------------------------------------ benchmark */

function Row({ label, r, note }: { label: string; r: Rates; note?: string }) {
  return (
    <tr className="border-t border-line">
      <td className="py-1.5 pr-3 text-ink">
        {label}
        {note && <span className="block text-xs text-muted">{note}</span>}
      </td>
      <td className="tnum py-1.5 pr-3">{p(r.precision)}</td>
      <td className="tnum py-1.5 pr-3">{p(r.recall)}</td>
      <td className="tnum py-1.5 pr-3 text-muted">
        {r.tp} / {r.fp} / {r.fn}
      </td>
    </tr>
  )
}

const REAL_TYPES = ['overpayment', 'payment_before_acceptance'] as const

function RealDataCard({ r, latest }: { r: RealDataRun; latest: boolean }) {
  const pba = r.sample.by_type.payment_before_acceptance ?? {}
  const pbaReal = (pba.gercek_anomali ?? 0) + (pba.belge_eksikligi ?? 0)
  const pbaAll = Object.values(pba).reduce((s, n) => s + n, 0)
  const over = Object.values(r.sample.by_type.overpayment ?? {}).reduce((s, n) => s + n, 0)
  return (
    <Card>
      <CardHeader
        title={`Gerçek veri (${r.version}): BPI 2019 SAP satın alma logu`}
        description={`${int.format(r.orders)} sipariş kalemi · ${int.format(r.invoices)} fatura · tohum ${r.seeds[0]}–${r.seeds[r.seeds.length - 1]} · ön kayıt ${r.protocol}`}
        actions={<Badge tone={latest ? 'good' : 'neutral'}>Gerçek arka plan</Badge>}
      />
      <div className="overflow-x-auto px-5 py-4">
        <table className="w-full min-w-[30rem] text-left text-sm">
          <thead className="text-xs text-muted">
            <tr>
              <th className="py-1 pr-3 font-semibold">Anomali türü</th>
              <th className="py-1 pr-3 font-semibold">Bulunan / eklenen</th>
              <th className="py-1 pr-3 font-semibold">Yakalama [%95 GA]</th>
              <th className="py-1 pr-3 font-semibold">Eklemeden doğan yanlış uyarı</th>
              <th className="py-1 pr-3 font-semibold">Logun kendi uyarısı</th>
            </tr>
          </thead>
          <tbody>
            {REAL_TYPES.map((t) => {
              const x = r.per_type[t]
              return x ? (
                <tr key={t} className="border-t border-line">
                  <td className="py-1.5 pr-3 text-ink">{TYPE_META[t].label}</td>
                  <td className="tnum py-1.5 pr-3">
                    {int.format(x.tp)} / {int.format(x.injected)}
                  </td>
                  <td className="tnum py-1.5 pr-3">
                    {p(x.recall)}
                    {x.recall_ci95 && <span className="text-muted"> [{p(x.recall_ci95[0])}–{p(x.recall_ci95[1])}]</span>}
                  </td>
                  <td className="tnum py-1.5 pr-3">{int.format(x.new_false_alerts)}</td>
                  <td className="tnum py-1.5 pr-3 text-muted">{int.format(x.natural_alerts_unlabelled)}</td>
                </tr>
              ) : null
            })}
          </tbody>
        </table>
        <p className="mt-3 text-xs text-muted">
          Arka plan gerçek bir şirketin SAP logudur (4TU, CC BY 4.0); bilinen ödeme anomalileri bu loga eklendi ve sistem değiştirilmeden tek
          koşuda tarandı. Logun kendi {int.format(r.sample.population)} uyarısından rastgele {r.sample.n} tanesi (tohum {r.sample.seed}) ham
          olay iziyle okundu: kabulden önce ödeme uyarılarının{' '}
          <span className="tnum font-semibold text-ink-2">
            {pbaReal}/{pbaAll}
          </span>{' '}
          tanesi gerçek 3 yollu eşleme sapması; {over} fazla ödeme uyarısı doğrulanamadı (logda ödeme tutarı yok). Okuyan: Claude, insan denetçi
          değil. Mükerrer fatura ve 22/d türleri bu logda ölçülemez (fatura numarası ve alım yöntemi yok). Bilinen bedel:{' '}
          {int.format(r.unrecorded_invoice_clearings)} ödeme, logda kaydı olmayan tedarikçi faturasına bağlandı.
        </p>
      </div>
    </Card>
  )
}

function RealDuplicateCard({ r }: { r: RealDuplicateRun }) {
  const model = Object.values(r.sample.by_method.near_duplicate_model ?? {}).reduce((s, n) => s + n, 0)
  return (
    <Card>
      <CardHeader
        title="Gerçek veri: mükerrer fatura, Fulton County (ABD) ödeme defteri"
        description={`${int.format(r.invoices)} fatura kaydı · tohum ${r.seeds[0]}–${r.seeds[r.seeds.length - 1]} · ön kayıt ${r.protocol}`}
        actions={<Badge tone="warning">Zayıf yan</Badge>}
      />
      <div className="px-5 py-4">
        <div className="grid gap-4 sm:grid-cols-3">
          <Stat label="Bulunan / eklenen mükerrer" value={`${int.format(r.tp)} / ${int.format(r.injected)}`} hint={`Yakalama ${p(r.recall)}${r.recall_ci95 ? ` [${p(r.recall_ci95[0])}–${p(r.recall_ci95[1])}]` : ''}`} />
          <Stat label="Eklemeden doğan yanlış uyarı" value={int.format(r.new_false_alerts)} hint={`Enjeksiyon isabeti ${p(r.precision_injection)}`} />
          <Stat label="Defterin kendi mükerrer uyarısı" value={int.format(r.natural_alerts_unlabelled)} hint="Gerçek numaralarda aşırı uyarı" />
        </div>
        <p className="mt-3 text-xs text-muted">
          Gerçek bir ilçe yönetiminin 2022–2026 satıcı ödemeleri (CC BY 4.0) üzerine, sentetik üretecin dağılımıyla mükerrer faturalar eklendi.
          Yalnız birebir numara kuralı eklenenlerin {p(r.exact_rule_recall)} kadarını bulur. Kaçırılanların bir kısmında (59'un 25'i) numara bir dönem taşıyor
          (ör. 05-2025): bir rakamı değişince başka ayın geçerli faturası oluyor. Defterin kendi uyarılarından {r.sample.n} tanesi okundu
          (tohum {r.sample.seed}, okuyan Claude); öğrenen modelin {model} uyarısının çoğu ardışık veya ilgisiz numaralı, aynı tutarlı tekrarlayan
          faturalardı. Bu türde gerçek veride yüksek doğruluk iddiası yapılmaz; düzeltme yukarıdaki eşleştirici v2 kartında.
        </p>
      </div>
    </Card>
  )
}

const LEDGER_NAME: Record<MatcherV2Run['source'], string> = { fulton: 'Fulton County (GA)', montgomery: 'Montgomery County (MD)' }

const V3_LEDGER: Record<MatcherV3Run['source'], string> = {
  college_station: 'College Station (TX) · yeni',
  fulton: 'Fulton County (GA) · tasarım verisi',
  montgomery: 'Montgomery County (MD) · tasarım verisi',
}

function MatcherV3Card({ runs }: { runs: MatcherV3Run[] }) {
  const share = (s: MatcherV3Run['v2']) =>
    s.sample_n < 20 ? `${s.sample_n} uyarı` : `${p(s.likely_duplicate_share)} (n=${s.sample_n})`
  return (
    <Card>
      <CardHeader
        title="Eşleştirici v3 denemesi: daha az ama daha isabetli uyarı (varsayılan değil)"
        description="v2 ile aynı parçalar · ön kayıt matcher_v3/protocol.md · sentetik kör test 1101–1106"
        actions={<Badge tone="warning">Ölçüt çoğunda tutmadı</Badge>}
      />
      <div className="overflow-x-auto px-5 py-4">
        <table className="w-full min-w-[36rem] text-left text-sm">
          <thead className="text-xs text-muted">
            <tr>
              <th className="py-1 pr-3 font-semibold">Defter</th>
              <th className="py-1 pr-3 font-semibold">Eklenen mükerrer yakalama</th>
              <th className="py-1 pr-3 font-semibold">Model uyarısı / 1.000 fatura</th>
              <th className="py-1 pr-3 font-semibold">Örnekte olası mükerrer</th>
            </tr>
          </thead>
          <tbody>
            {runs.map((r) => (
              <tr key={r.source} className="border-t border-line">
                <td className="py-1.5 pr-3 text-ink">
                  {V3_LEDGER[r.source]}
                  <div className="text-xs text-muted">
                    {int.format(r.invoices)} fatura{r.seeds.length ? ` · tohum ${r.seeds[0]}–${r.seeds[r.seeds.length - 1]}` : ' · yalnız okuma'}
                  </div>
                </td>
                <td className="tnum py-1.5 pr-3">
                  {r.v3.recall == null || r.v2.recall == null ? '—' : (
                    <>
                      {p(r.v2.recall)} → <span className="font-semibold text-ink">{p(r.v3.recall)}</span>
                    </>
                  )}
                </td>
                <td className="tnum py-1.5 pr-3">
                  {r.v2.model_alerts_per_1000_invoices.toLocaleString('tr-TR')} → <span className="font-semibold text-ink">{r.v3.model_alerts_per_1000_invoices.toLocaleString('tr-TR')}</span>
                </td>
                <td className="tnum py-1.5 pr-3">
                  {share(r.v2)} → <span className="font-semibold text-ink">{share(r.v3)}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-3 text-xs text-muted">
          v3, v2'nin iki sızıntısını kapatır: aynı rakamlı numaralarda harf kısmı da uyuşmalı (CHARLES-2022 / FRANKS-2022 artık uyarı
          değil) ve sıkı numaralı toplu seride rakam yer değiştirmesi sayılmaz. Uyarılar daha isabetli oldu ama ön kayıtlı ölçütlerin çoğu
          tutmadı: sentetik kör testte mükerrer yakalama %74,3 (v2 de bu tohumlarda aynı), College Station'da %78,3 (ölçüt %80),
          Montgomery okumasında olası mükerrer %35 (ölçüt %50). Bu yüzden uygulama v2 ile çalışmaya devam ediyor. College Station'da kalan
          6 uyarının 6'sı aynı iç numaranın aynı tutarla, yıl sonunu aşarak iki ayrı çekle ödenmesi; birebir numara kuralı artık bunları
          yıl sınırına takılmadan "ERP kuralı adayı" olarak gösteriyor (ön kayıt cross_year_v1: yıl sonu enjeksiyonunda 90/90, yeni yanlış 0). Okumayı yazılı ölçütle Claude yaptı, insan
          denetçi değil.
        </p>
      </div>
    </Card>
  )
}

function MatcherV2Card({ runs }: { runs: MatcherV2Run[] }) {
  const passed = runs.every((r) => r.gate_on.recall >= 0.8 && r.gate_on.precision_injection >= 0.95 && r.model_alert_reduction >= 0.8)
  return (
    <Card>
      <CardHeader
        title="Eşleştirici v2: numara ilişkisi kapısı, iki gerçek ödeme defteri"
        description="Aynı parçalar kapı kapalı (v1) ve açık (v2) tarandı · ön kayıt matcher_v2/protocol.md"
        actions={<Badge tone="warning">{passed ? 'Ölçüt tuttu · isabet düşük' : 'Ölçüt tutmadı'}</Badge>}
      />
      <div className="overflow-x-auto px-5 py-4">
        <table className="w-full min-w-[36rem] text-left text-sm">
          <thead className="text-xs text-muted">
            <tr>
              <th className="py-1 pr-3 font-semibold">Defter</th>
              <th className="py-1 pr-3 font-semibold">Eklenen mükerrer yakalama</th>
              <th className="py-1 pr-3 font-semibold">Eklemeden yanlış uyarı</th>
              <th className="py-1 pr-3 font-semibold">Defterin kendi model uyarısı</th>
              <th className="py-1 pr-3 font-semibold">Örnekte yanlış alarm</th>
            </tr>
          </thead>
          <tbody>
            {runs.map((r) => (
              <tr key={r.source} className="border-t border-line">
                <td className="py-1.5 pr-3 text-ink">
                  {LEDGER_NAME[r.source]}
                  <div className="text-xs text-muted">
                    {int.format(r.invoices)} fatura · tohum {r.seeds[0]}–{r.seeds[r.seeds.length - 1]}
                  </div>
                </td>
                <td className="tnum py-1.5 pr-3">
                  {p(r.gate_off.recall)} → <span className="font-semibold text-ink">{p(r.gate_on.recall)}</span>
                  <div className="text-xs text-muted">
                    {int.format(r.gate_on.tp)} / {int.format(r.gate_on.injected)}
                  </div>
                </td>
                <td className="tnum py-1.5 pr-3">
                  {r.gate_off.new_false_alerts} → <span className="font-semibold text-ink">{r.gate_on.new_false_alerts}</span>
                </td>
                <td className="tnum py-1.5 pr-3">
                  {int.format(r.gate_off.natural_model_alerts)} → <span className="font-semibold text-ink">{int.format(r.gate_on.natural_model_alerts)}</span>
                  <div className="text-xs text-muted">%{Math.round(r.model_alert_reduction * 100)} az</div>
                </td>
                <td className="tnum py-1.5 pr-3">
                  {p(r.sample.false_alarm_share)}
                  <div className="text-xs text-muted">
                    n={r.sample.n}, tohum {r.sample.seed}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-3 text-xs text-muted">
          v1'in gerçek defterdeki hatası ardışık veya ilgisiz numaralı, aynı tutarlı tekrarlayan faturaları mükerrer saymasıydı. v2'de öğrenen
          modelin adayı ancak numaralar ilişkiliyse (aynı metin, baştaki sıfır, önek/sonek, iki komşu rakamın yer değiştirmesi) uyarı olur;
          birebir numara kuralı, model ve eşik değişmedi. Tek rakamı değişmiş numaralar artık model yolundan yakalanmaz: gerçek defterde ardışık
          seri numarasından ayırt edilemez. Kapı yalnız Fulton bulgusuna göre tasarlandı; Montgomery'den tasarım öncesi yalnız alan adları ve 12 örnek satır görüldü, defter
          bir kez tarandı. Örneği okuyan Claude, insan denetçi değil. Ön kayıtlı ölçüt cömert: koşu sonrası satır satır okumada kalan model
          uyarılarının yalnız ~%10–16'sı olası mükerrer (çoğu aynı yıllı farklı kişi adı, ay etiketi farklı aylık fatura veya toplu ödeme
          serisinde tesadüfi yer değiştirme). Doğru iddia: aşırı uyarı %96 azaldı; mükerrer fatura için gerçek veride yüksek isabet hâlâ yok.
        </p>
      </div>
    </Card>
  )
}

function OverviewCard({ b }: { b: Benchmark }) {
  const blind = b.fresh_runs?.[0] ?? b.fresh
  const bpi = b.real_data_runs?.[0]
  const v3 = b.matcher_v3_runs ?? []
  const v2 = b.matcher_v2_runs ?? []
  const recalls = [
    ...v3.filter((r) => r.v2.recall !== null).map((r) => ({ name: SOURCE_NAME[r.source], recall: r.v2.recall as number })),
    ...v2.filter((r) => !v3.some((x) => x.source === r.source && x.v2.recall !== null)).map((r) => ({ name: SOURCE_NAME[r.source], recall: r.gate_on.recall })),
  ]
  const shares = v3.map((r) => ({ name: SOURCE_NAME[r.source], share: r.v2.likely_duplicate_share, n: r.v2.sample_n }))
  const real = (t: AuditType): { text: string; tone: Tone } => {
    if (t === 'overpayment' || t === 'payment_before_acceptance') {
      const r = bpi?.per_type[t]
      return r
        ? { text: `${int.format(r.tp)}/${int.format(r.injected)} yakalandı (${p(r.recall)}), ${int.format(r.new_false_alerts)} yanlış uyarı · BPI 2019 SAP logu`, tone: 'good' }
        : { text: '—', tone: 'neutral' }
    }
    if (t === 'duplicate_invoice')
      return {
        text:
          `Eklenen mükerrerleri yakalama ${recalls.map((r) => `${r.name} ${p(r.recall)}`).join(' · ')}. ` +
          `Ama defterin kendi model uyarılarından okunan örnekte olası mükerrer payı yalnız ${shares.map((s) => `${s.name} ${p(s.share)}`).join(' · ')}: isabet düşük.`,
        tone: 'warning',
      }
    return { text: 'Ölçülemedi: açık gerçek defterlerde alım yöntemi, 22/d belgesi ve onay tarihi alanı yok.', tone: 'neutral' }
  }
  return (
    <Card>
      <CardHeader
        title="Özet: güncel sistem ne kadar doğru?"
        description={`Her anomali türü için iki ölçüm: önceden kayıtlı sentetik kör test${blind ? ` (${blind.version}, defterler ${blind.seeds[0]}–${blind.seeds[blind.seeds.length - 1]})` : ''} ve bilinen anomalilerin eklendiği gerçek defterler.`}
        actions={<Badge tone="info">Sunum özeti</Badge>}
      />
      <div className="overflow-x-auto px-5 py-4">
        <table className="w-full min-w-[40rem] text-left text-sm">
          <thead className="text-xs text-muted">
            <tr>
              <th className="py-1 pr-3 font-semibold">Anomali türü</th>
              <th className="py-1 pr-3 font-semibold">Sentetik kör test · isabet / yakalama</th>
              <th className="py-1 pr-3 font-semibold">Gerçek veri</th>
            </tr>
          </thead>
          <tbody>
            {TYPES.map((t) => {
              const r = blind?.per_type[t]
              const g = real(t)
              return (
                <tr key={t} className="border-t border-line align-top">
                  <td className="py-2 pr-3 font-semibold text-ink">{TYPE_META[t].label}</td>
                  <td className="tnum py-2 pr-3">{r ? `${p(r.precision)} / ${p(r.recall)}` : '—'}</td>
                  <td className="py-2 pr-3">
                    <Badge tone={g.tone}>{g.tone === 'good' ? 'Doğrulandı' : g.tone === 'warning' ? 'Kısmen' : 'Ölçülmedi'}</Badge>
                    <span className="ml-2 text-xs text-ink-2">{g.text}</span>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
        <ul className="mt-4 grid gap-1.5 text-xs text-ink-2">
          <li>
            <b className="text-ink">Yöntem.</b> Her ölçümün kuralı, tohumu ve başarı ölçütü koşudan önce git'e kaydedildi; sonuç görüldükten sonra
            ayar yapılmadı. Tutmayan değişiklik varsayılan olmadı (eşleştirici v3).
          </li>
          <li>
            <b className="text-ink">Gerçek veri nasıl ölçüldü.</b> Gerçek bir defterin üzerine bilinen anomaliler eklendi; sistem değiştirilmeden tarandı.
            Eklenenler yakalama oranını, defterin kendi uyarılarından okunan rastgele örnek isabeti verir (okuyan Claude, insan denetçi değil).
          </li>
          <li>
            <b className="text-ink">Ne iddia edilmez.</b> Uyarılar inceleme adayıdır, hukuki hüküm değildir. Kural türlerindeki %100 kuralın doğru
            kodlandığını gösterir; mükerrer fatura için gerçek veride yüksek isabet henüz yok.
          </li>
        </ul>
      </div>
    </Card>
  )
}

const SOURCE_NAME: Record<string, string> = { fulton: 'Fulton', montgomery: 'Montgomery', college_station: 'College Station' }

function FreshBlindCard({ f, latest }: { f: NonNullable<Benchmark['fresh']>; latest: boolean }) {
  return (
    <Card>
      <CardHeader
        title={
          latest
            ? `Önceden kayıtlı kör test (${f.version}): 6 yeni hastane-yılı`
            : `Önceki kör test (${f.version}): ${Object.keys(f.per_type).length} tür`
        }
        description={`${int.format(f.invoices)} fatura · defterler ${f.seeds[0]}–${f.seeds[f.seeds.length - 1]} · tek koşu`}
        actions={<Badge tone="good">Kör</Badge>}
      />
      <div className="overflow-x-auto px-5 py-4">
        <table className="w-full min-w-[30rem] text-left text-sm">
          <thead className="text-xs text-muted">
            <tr>
              <th className="py-1 pr-3 font-semibold">Anomali türü</th>
              <th className="py-1 pr-3 font-semibold">İsabet</th>
              <th className="py-1 pr-3 font-semibold">Yakalama</th>
              <th className="py-1 pr-3 font-semibold">DP / YP / KÇ</th>
            </tr>
          </thead>
          <tbody>
            {TYPES.map((t) => {
              const r = f.per_type[t]
              return r ? <Row key={t} label={TYPE_META[t].label} r={r} /> : null
            })}
            <tr className="border-t-2 border-line font-semibold">
              <td className="py-1.5 pr-3 text-ink">Toplam</td>
              <td className="tnum py-1.5 pr-3">{p(f.overall.precision)}</td>
              <td className="tnum py-1.5 pr-3">{p(f.overall.recall)}</td>
              <td className="tnum py-1.5 pr-3 text-muted">
                {f.overall.tp} / {f.overall.fp} / {f.overall.fn}
              </td>
            </tr>
          </tbody>
        </table>
        <p className="mt-3 text-xs text-muted">
          Model, eşik, kod ve mevzuat eki özetleri koşudan önce git'e kaydedildi
          {f.frozen_commit ? ` (commit ${f.frozen_commit.slice(0, 7)})` : ''}; bu defterler daha önce hiç üretilmedi ve sonuçtan sonra
          hiçbir şey değiştirilmedi. Yalnız birebir numara kuralı mükerrerlerin {p(f.duplicate_exact_rule_only.recall)} kadarını bulur.
          Etiketler üretecin enjeksiyon kaydıdır; sonuç sentetik veride ölçülür.
        </p>
      </div>
    </Card>
  )
}

function BenchmarkCard({ b }: { b: Benchmark }) {
  const invoices = b.ledgers.reduce((s, l) => s + l.invoices, 0)
  return (
    <Card>
      <CardHeader
        title="Geliştirme sürecindeki kilitli test: defterler 901–906 (kör değil)"
        description={`${int.format(invoices)} fatura · model ve eşik yalnız 8 ayrı eğitim defterinde seçildi.`}
      />
      <div className="overflow-x-auto px-5 py-4">
        <table className="w-full min-w-[30rem] text-left text-sm">
          <thead className="text-xs text-muted">
            <tr>
              <th className="py-1 pr-3 font-semibold">Anomali türü</th>
              <th className="py-1 pr-3 font-semibold">İsabet</th>
              <th className="py-1 pr-3 font-semibold">Yakalama</th>
              <th className="py-1 pr-3 font-semibold">DP / YP / KÇ</th>
            </tr>
          </thead>
          <tbody>
            {TYPES.map((t) => {
              const r = b.per_type[t]
              return r ? <Row key={t} label={TYPE_META[t].label} r={r} /> : null
            })}
            <tr className="border-t-2 border-line font-semibold">
              <td className="py-1.5 pr-3 text-ink">Toplam</td>
              <td className="tnum py-1.5 pr-3">{p(b.overall.precision)}</td>
              <td className="tnum py-1.5 pr-3">{p(b.overall.recall)}</td>
              <td className="tnum py-1.5 pr-3 text-muted">
                {b.overall.tp} / {b.overall.fp} / {b.overall.fn}
              </td>
            </tr>
            <tr>
              <td colSpan={4} className="pt-4 text-xs font-semibold uppercase tracking-wide text-muted">
                Karşılaştırma
              </td>
            </tr>
            <Row label="Mükerrer fatura · yalnız birebir numara kuralı" r={b.duplicate_exact_rule_only} note="Öğrenen eşleştirici olmadan" />
            <Row label="Bölünmüş alım · motorun 7 günlük sezgisi" r={b.split_engine_heuristic_only} note="Tarihli 22/d limiti süzgeci olmadan" />
          </tbody>
        </table>
        <p className="mt-4 text-xs text-muted">
          Gösterilen sürüm v3; test etiketleri önceki koşularda görüldü, üç koşu da raporda. v2: üretecin yalnız mükerrerlerde siparişi boş bıraktığı
          ipucu modelden çıkarıldı. v3: Ocak 2025 için 2024 22/d limiti resmî KİK tablosundan eklendi ve üretecin etiketleri tarihteki limite
          bağlandı (önce bütün yıl 800.366 TL varsayılmıştı). İlk koşu: isabet {p(b.post_test_change.first_run_overall.precision)}, yakalama{' '}
          {p(b.post_test_change.first_run_overall.recall)}; v2: {p(b.post_test_change.v2_overall.precision)} /{' '}
          {p(b.post_test_change.v2_overall.recall)}.
        </p>
        {(b.llm_runs ?? (b.llm ? [b.llm] : [])).map((llm) => (
          <p key={llm.seeds.join('-')} className="mt-3 text-xs text-muted">
            <span className="font-semibold text-ink-2">Mevzuat gerekçesi denetimi ({llm.seeds.join(', ')}):</span> her türün ilk {llm.per_group} uyarısı
            (önceden sabit seçim) yerel modelle ({llm.models.join(', ')}) yazdırıldı;{' '}
            <span className="tnum font-semibold text-ink-2">
              {llm.accepted}/{llm.attempts}
            </span>{' '}
            taslak V3 denetiminden geçti
            {llm.accepted < llm.attempts &&
              ` · reddedilenler: ${Object.entries(
                Object.values(llm.groups).reduce<Record<string, number>>((all, g) => {
                  for (const [code, n] of Object.entries(g.failures)) all[code] = (all[code] ?? 0) + n
                  return all
                }, {}),
              )
                .map(([code, n]) => `${n} × ${FAILURE_SHORT[code] ?? code}`)
                .join(', ')}`}
            {llm.lint &&
              ` · ek metin kontrolü: ${llm.lint.drafts_with_warnings} kabul edilmiş taslakta uyarı${
                Object.keys(llm.lint.codes).length
                  ? ` (${Object.entries(llm.lint.codes)
                      .map(([code, n]) => `${n} × ${LINT_SHORT[code] ?? code}`)
                      .join(', ')})`
                  : ''
              }`}
            . Denetim biçim ve dayanağı sınar;
            hukuki doğruluk ayrıca uzman incelemesi ister.
          </p>
        ))}
        {(b.prompt_comparisons ?? (b.prompt_comparison ? [b.prompt_comparison] : [])).map((c) => (
          <p key={c.protocol} className="mt-3 text-xs text-muted">
            <span className="font-semibold text-ink-2">
              İstem karşılaştırması ({c.runs[0].seeds.join(', ')}, önceden kayıtlı
              {c.lint_rule === 'window' ? ', eski rol kontrolüyle' : ', düzeltilmiş rol kontrolüyle'}):
            </span>{' '}
            {c.runs
              .map(
                (r) =>
                  `${PROMPT_LABEL[r.prompt] ?? r.prompt}: ${r.accepted}/${r.attempts} geçti, ${r.role_warnings} rol uyarısı, ${r.other_warnings} diğer uyarı`,
              )
              .join(' · ')}
            .{' '}
            {c.criteria_met ? 'Önceden yazılan ölçütler tuttu.' : 'Önceden yazılan ölçütler tutmadı.'}
            {c.confounded &&
              ` Sonuçsuz: ${c.runs.map((r) => r.provider_failures ?? 0).reduce((s, n) => s + n, 0)} deneme modele ulaşamadı (model yükleniyordu); fark istemden değil altyapıdan geliyor. Varsayılan istem değiştirilmedi.`}
            {c.lint_rule === 'window' &&
              ' Okumada V3 + taraf rolleri istemindeki 38 uyarının hepsi eski kontrolün yanlış alarmıydı; gerçek rol hatası V3’te 12, yeni istemde 0.'}
          </p>
        ))}
        <Disclaimer className="mt-3">
          Defterler ve etiketler geliştirici üretecinden gelir (sentetik kamu hastanesi, 2025); kurum verisi veya uzman etiketi değildir. Kural
          türlerinin yüksek isabeti kuralın doğru kodlandığını gösterir. Ocak 2025 alımları için 2024 22/d limiti, resmî KİK karşılaştırma tablosundan
          yalnız ERP denetimine özel, özeti sabitlenmiş bir ek olarak okunur. Hukuki ve anlamsal doğruluk ölçülmedi.
        </Disclaimer>
      </div>
    </Card>
  )
}

function TrustCard({ b }: { b: Benchmark }) {
  const set = usePrefs((s) => s.set)
  const fresh = b.fresh_runs?.[0]
  const real = b.real_data_runs?.[0]
  const realRows = [real?.per_type.overpayment, real?.per_type.payment_before_acceptance].filter(
    (x): x is NonNullable<typeof x> => !!x,
  )
  const realTp = realRows.reduce((s, x) => s + x.tp, 0)
  const realInjected = realRows.reduce((s, x) => s + x.injected, 0)
  return (
    <Card className="mt-4">
      <CardHeader title="Sistem ne kadar güvenilir?" />
      <div className="grid gap-4 px-5 py-4">
        <ul className="grid list-disc gap-2 pl-5 text-sm text-ink-2">
          {fresh && (
            <li>
              Daha önce hiç görülmemiş {int.format(fresh.seeds.length)} örnek defterde uyarıların {p(fresh.overall.precision)} kadarı doğru,
              sorunların {p(fresh.overall.recall)} kadarı bulundu.
            </li>
          )}
          {realRows.length > 0 && (
            <li>
              Gerçek bir şirketin SAP kayıtlarına eklenen {int.format(realTp)}/{int.format(realInjected)} fazla ödeme ve kabulden önce ödeme bulundu.
            </li>
          )}
          <li>Mükerrer faturada gerçek veride isabet henüz düşük; bu uyarıları dikkatle inceleyin.</li>
        </ul>
        <div>
          <Button variant="ghost" size="sm" onClick={() => set({ mode: 'admin' })}>
            Ayrıntılı ölçümler (yönetici modu)
          </Button>
        </div>
      </div>
    </Card>
  )
}

/* ------------------------------------------------------------------ page */

export default function ErpAuditPage() {
  const mode = usePrefs((s) => s.mode)
  const latest = useLatestAudit()
  const [rid, setRid] = useState<string | null>(null)
  const [filter, setFilter] = useState<AuditType | null>(null)
  const [status, setStatus] = useState<TriageKey | 'all'>('all')
  const [supplier, setSupplier] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  const [range, setRange] = useState<Range>(NO_RANGE)
  const [picked, setSelected] = useState<string | null>(null)
  const start = useStartAudit((run) => {
    setRid(run.id)
    setSelected(null)
    setFilter(null)
    setStatus('all')
    setSupplier(null)
    setQuery('')
    setRange(NO_RANGE)
  })
  useEffect(() => {
    if (!rid && latest.isFetchedAfterMount && latest.data?.run) setRid(latest.data.run.id)
  }, [rid, latest.isFetchedAfterMount, latest.data])
  const run = useAuditRun(rid)
  const bench = useAuditBenchmark()
  const data = run.data
  const typed = useMemo(() => (data?.alerts ?? []).filter((a) => !filter || a.type === filter), [data?.alerts, filter])
  const alerts = useMemo(() => {
    const q = query.trim().toLocaleUpperCase('tr-TR')
    const min = Number(range.min)
    return typed.filter(
      (a) =>
        (!range.from || a.date >= range.from) &&
        (!range.to || a.date <= range.to) &&
        (!range.min || !Number.isFinite(min) || a.risk_amount >= min) &&
        (status === 'all' || triageOf(a) === status) &&
        (!supplier || a.supplier_id === supplier) &&
        (!q || a.id.includes(q) || a.supplier_id.toLocaleUpperCase('tr-TR').includes(q) || a.records.some((r) => r.includes(q))),
    )
  }, [typed, status, supplier, query, range])
  const ranged = !!(range.from || range.to || range.min)
  const narrowed = status !== 'all' || !!supplier || !!query.trim() || ranged
  const printNarrowed = !!filter || status !== 'all' || !!supplier || ranged
  const printUrl = useMemo(() => {
    const qs = new URLSearchParams()
    if (filter) qs.append('type', filter)
    if (status !== 'all') qs.append('status', status)
    if (supplier) qs.append('supplier', supplier)
    if (range.from) qs.append('date_from', range.from)
    if (range.to) qs.append('date_to', range.to)
    if (range.min && Number.isFinite(Number(range.min))) qs.append('min_amount', String(Number(range.min)))
    const s = qs.toString()
    return `${ERP_BASE}/runs/${data?.id ?? ''}/report.html${s ? `?${s}` : ''}`
  }, [filter, status, supplier, range, data?.id])
  // Selection follows the filter: an alert hidden by the filter is never shown.
  const selected = data?.state === 'done' ? (alerts.some((a) => a.id === picked) ? picked : (alerts[0]?.id ?? null)) : null
  const at = selected ? alerts.findIndex((a) => a.id === selected) : -1
  const clearFilters = () => {
    setFilter(null)
    setStatus('all')
    setSupplier(null)
    setQuery('')
    setRange(NO_RANGE)
  }
  /** Pick an alert; on one-column layouts also bring its detail into view, since it sits below the list. */
  const choose = (id: string, reveal = false) => {
    setSelected(id)
    if (reveal && !matchMedia('(min-width: 80rem)').matches)
      requestAnimationFrame(() => document.getElementById(DETAIL_ID)?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
  }
  const step = (by: 1 | -1) => {
    const next = alerts[at + by]
    if (!next) return
    setSelected(next.id)
    document.getElementById(alertRowId(next.id))?.scrollIntoView({ block: 'nearest' })
  }
  useHotkeys(
    {
      j: () => step(1),
      k: () => step(-1),
      '/': (e) => {
        e.preventDefault()
        document.getElementById(SEARCH_ID)?.focus()
      },
    },
    [alerts, at],
    data?.state === 'done',
  )

  return (
    <div className="mx-auto grid w-full max-w-7xl gap-6 px-4 py-6 md:px-8 [&>header]:mb-0">
      <PageHeader
        title="ERP satın alma denetimi"
        lead={
          mode === 'user'
            ? 'Bir yıllık satın alma defterini yükleyin; sistem yedi tür riski bulur ve her uyarıyı kayıtları ve mevzuat dayanağıyla gösterir. Sonuçlar inceleme adayıdır, hukuki karar değildir.'
            : 'Defterdeki her kayıt taranır. Kural adaylarını kural motoru kendi kayıtları üzerinde teyit eder; benzer numaralı mükerrer faturalar model adayıdır. Her uyarı, aynı kurum ve tarih kapısından geçen mevzuat hükmüne bağlanır. Sonuç inceleme adayıdır, hukuki karar değildir.'
        }
        eyebrow={
          <span className="inline-flex items-center gap-1">
            <FileSearch className="size-3.5" aria-hidden /> Mükerrer fatura · fazla ödeme · kabulsüz ödeme · bölünmüş alım · 22/d limiti · eksik 22/d belgesi · belge sırası
          </span>
        }
      />
      <h2 className="sr-only">Defter taraması</h2>
      <Controls busy={start.isPending || data?.state === 'running'} onStart={(input) => start.mutate(input)} />
      {start.isError && <Notice tone="critical">{errorMessage(start.error)}</Notice>}
      {data?.state === 'running' && (
        <Card className="px-5 py-4">
          <p className="text-sm font-semibold text-ink">Defter taranıyor ve adaylar motorla teyit ediliyor…</p>
          <div className="mt-2 h-2 overflow-hidden rounded-full bg-surface-2" role="progressbar" aria-label="Defter tarama ilerlemesi" aria-valuemin={0} aria-valuemax={data.progress[1] || 1} aria-valuenow={data.progress[0]}>
            <div className="h-full bg-brass transition-[width]" style={{ width: `${data.progress[1] ? (100 * data.progress[0]) / data.progress[1] : 5}%` }} />
          </div>
          <p className="mt-1 text-xs text-muted">
            {int.format(data.progress[0])} / {int.format(data.progress[1])} aday
          </p>
        </Card>
      )}
      {data?.state === 'failed' && <Notice tone="critical" title="Tarama tamamlanamadı">{data.error}</Notice>}
      {run.isError && data?.state === 'done' && (
        <Notice tone="warning" title="Sunucuyla bağlantı koptu">
          Aşağıdaki sonuç son alınan sonuçtur. {errorMessage(run.error)}
        </Notice>
      )}
      {run.isError && data?.state !== 'done' && (
        <Notice tone="critical" title="Tarama durumu alınamadı">
          {errorMessage(run.error)} Uygulama yeniden başlatıldıysa taramayı yeniden başlatın.
        </Notice>
      )}
      {data?.state === 'done' && (
        <>
          {data.score && (
            <Notice tone="good" title={`Bu defterde ${int.format(data.score.overall.tp)} gerçek anomali yakalandı, ${data.score.overall.fp} yanlış uyarı`}>
              Sonuç, defterle gelen enjeksiyon etiketleriyle karşılaştırıldı ({(data.seconds ?? 0).toLocaleString('tr-TR')} sn). Etiketsiz kendi defterinizde
              isabet ölçülmez; kural uyarıları yine motor teyitli, bütün uyarılar tarih kapılı kaynaklıdır.
            </Notice>
          )}
          <Summary run={data} filter={filter} onFilter={setFilter} />
          <SupplierCard alerts={typed} currency={data.currency ?? null} active={supplier} onPick={setSupplier} />
          <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
            <Card className="max-h-[32rem] overflow-y-auto xl:sticky xl:top-20 xl:max-h-[calc(100vh-6rem)]">
              {/* Title, report links and filters stay pinned while the alerts scroll under them. */}
              <div className="sticky top-0 z-10 bg-surface">
              <CardHeader
                title={filter ? TYPE_META[filter].label : 'Bütün uyarılar'}
                description={narrowed ? `${int.format(alerts.length)} / ${int.format(typed.length)} uyarı gösteriliyor` : 'Risk tutarına göre sıralı'}
                actions={
                  <span className="flex flex-wrap items-center gap-3">
                    <a
                      className="inline-flex items-center gap-1 text-sm font-semibold text-brass-strong underline-offset-2 hover:underline"
                      href={printUrl}
                      target="_blank"
                      rel="noopener"
                      aria-label={`Yazdır: denetim raporunu yeni sekmede aç${printNarrowed ? ' (geçerli tür, durum, tedarikçi, tarih ve tutar süzgeciyle)' : ''}`}
                    >
                      <Printer className="size-3.5" aria-hidden /> Yazdır
                    </a>
                    <a
                      className="inline-flex items-center gap-1 text-sm font-semibold text-brass-strong underline-offset-2 hover:underline"
                      href={`${ERP_BASE}/runs/${data.id}/report.csv`}
                      aria-label="CSV: bütün uyarıları, kaynaklarını ve üretilen gerekçeleri indir"
                    >
                      <Download className="size-3.5" aria-hidden /> CSV
                    </a>
                  </span>
                }
              />
              <ListToolbar
                run={data}
                status={status}
                onStatus={setStatus}
                query={query}
                onQuery={setQuery}
                supplier={supplier}
                onSupplier={setSupplier}
                range={range}
                onRange={setRange}
              />
              </div>
              <AlertList alerts={alerts} selected={selected} onSelect={(id) => choose(id, true)} onClear={narrowed || filter ? clearFilters : undefined} />
            </Card>
            <Card id={DETAIL_ID} className="scroll-mt-20">
              {selected ? (
                <>
                  <AlertPager at={at} total={alerts.length} onStep={step} />
                  <Detail rid={data.id} aid={selected} triage={!!data.triage?.enabled} />
                </>
              ) : (
                <p className="px-5 py-6 text-sm text-muted">Bir uyarı seçin.</p>
              )}
            </Card>
          </div>
          {data.signals && <SignalsCard block={data.signals} currency={data.currency ?? null} rid={data.id} />}
          {data.triage?.enabled && <TriageBackupCard />}
        </>
      )}
      {!data && !latest.isLoading && (
        <Notice tone="brass" title="Başlamak için bir defter seçip taramayı başlatın">
          Örnek defter, 2025 yılı için 2.200'ü aşkın fatura ve ödeme içeren sentetik bir kamu hastanesidir; içine bilinen anomaliler yerleştirilmiştir.
        </Notice>
      )}
      {bench.data && mode === 'user' && <TrustCard b={bench.data} />}
      {bench.data && mode === 'admin' && (
        <>
          <SectionTitle
            className="mt-4 border-t border-line pt-8"
            title="Ölçüm kayıtları"
            description="Sistemin gerçek SAP logunda, önceden kayıtlı kör testlerde ve geliştirme sürecindeki kilitli testte ölçülen başarımı. Kendi taramanızın sonucundan bağımsızdır."
          />
          <OverviewCard b={bench.data} />
          {bench.data.real_data_runs?.[0] && <RealDataCard r={bench.data.real_data_runs[0]} latest />}
          {!!bench.data.matcher_v2_runs?.length && <MatcherV2Card runs={bench.data.matcher_v2_runs} />}
          {bench.data.fresh_runs?.[0] && <FreshBlindCard f={bench.data.fresh_runs[0]} latest />}
          <details className="rounded-lg border border-line bg-surface p-4">
            <summary className="cursor-pointer text-sm font-semibold text-ink">
              Geliştirme geçmişi: önceki koşular ve varsayılan olmayan denemeler
            </summary>
            <p className="mt-2 text-xs text-muted">
              Sırayla: eşleştirici v3 denemesi (ölçüt tutmadı), v2'den önceki Fulton ölçümü, önceki kör testler, ilk BPI koşusu ve geliştirme
              sürecindeki kilitli test. Hepsi yayımlandığı gibi duruyor.
            </p>
            <div className="mt-4 grid gap-4">
              {!!bench.data.matcher_v3_runs?.length && <MatcherV3Card runs={bench.data.matcher_v3_runs} />}
              {bench.data.real_duplicate_run && <RealDuplicateCard r={bench.data.real_duplicate_run} />}
              {(bench.data.fresh_runs ?? []).slice(1).map((f) => (
                <FreshBlindCard key={f.version} f={f} latest={false} />
              ))}
              {(bench.data.real_data_runs ?? []).slice(1).map((r) => (
                <RealDataCard key={r.version} r={r} latest={false} />
              ))}
              <BenchmarkCard b={bench.data} />
            </div>
          </details>
        </>
      )}
    </div>
  )
}
