import { useEffect, useMemo, useState } from 'react'
import { CircleCheck, Download, Play, Square, Upload } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge, Card, CardHeader, NativeSelect, Notice, Stat } from '@/components/ui/primitives'
import { errorMessage } from '@/lib/api/client'
import {
  streamBase,
  useStartStream,
  useStopStream,
  useStream,
  useStreamLatest,
  type StreamAlert,
  type StreamMissed,
  type StreamStatus,
} from '@/lib/api/focus'
import { cn } from '@/lib/cn'
import { f } from './focus'
import { CaseView } from './FocusPage'

const SPEEDS: [string, string][] = [
  ['600', '1 saniyede 10 dakikalık işlem'],
  ['3600', '1 saniyede 1 saatlik işlem'],
  ['60', '1 saniyede 1 dakikalık işlem'],
  ['0', 'Beklemeden (yalnız hesaplama süresi)'],
]

const stateText: Record<StreamStatus['state'], string> = {
  starting: 'Hazırlanıyor',
  running: 'Akıyor',
  done: 'Tamamlandı',
  stopped: 'Durduruldu',
  failed: 'Hata',
}

/** Time in the source is seconds since its first transaction, not a calendar clock. */
function clock(seconds: number | null) {
  if (seconds === null) return '—'
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  return `${h} sa ${String(m).padStart(2, '0')} dk`
}

const pctOrDash = (v: number | null | undefined) => (v === null || v === undefined ? '—' : f.pct(v))

type Fraud = { case_id: string; seconds: number; amount: number; tier: 'high' | 'review' | 'none' }

function FraudStrip({ status, onPick }: { status: StreamStatus; onPick: (id: string) => void }) {
  const frauds: Fraud[] = useMemo(
    () =>
      [
        ...status.alerts.filter((a) => a.label === 1 && !a.seen_in_training).map((a) => ({ ...a, tier: a.tier as Fraud['tier'] })),
        ...status.missed.map((m) => ({ ...m, tier: 'none' as const })),
      ].sort((a, b) => a.seconds - b.seconds),
    [status.alerts, status.missed],
  )
  if (!status.labelled) return null
  return (
    <div>
      <h3 className="text-sm font-bold text-ink">Akışta görülen sahtecilikler</h3>
      <p className="mt-0.5 text-xs text-muted">Her nokta, banka tarafından doğrulanmış bir sahtecilik işlemidir; geldiği anda eklenir.</p>
      {frauds.length === 0 ? (
        <p className="mt-3 text-sm text-muted">Henüz sahtecilik işlemi gelmedi.</p>
      ) : (
        <ul className="mt-3 flex flex-wrap gap-1.5" aria-label="Akışta görülen sahtecilik işlemleri">
          {frauds.map((c) => (
            <li key={c.case_id}>
              <button
                type="button"
                onClick={() => onPick(c.case_id)}
                title={`${c.case_id} · ${f.money(c.amount)} · ${c.tier === 'none' ? 'kaçırıldı' : c.tier === 'high' ? 'yüksek güvenli uyarı' : 'inceleme kuyruğu'}`}
                aria-label={`${c.case_id}, ${c.tier === 'none' ? 'kaçırıldı' : 'yakalandı'}`}
                className={cn(
                  'block size-4 rounded-full outline-offset-2 transition-transform hover:scale-125',
                  c.tier === 'high' && 'bg-good',
                  c.tier === 'review' && 'border-2 border-good bg-good-soft',
                  c.tier === 'none' && 'bg-critical',
                )}
              />
            </li>
          ))}
        </ul>
      )}
      <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-xs text-ink-2">
        <span className="inline-flex items-center gap-2"><span className="size-3 rounded-full bg-good" /> yüksek güvenle yakalandı</span>
        <span className="inline-flex items-center gap-2"><span className="size-3 rounded-full border-2 border-good bg-good-soft" /> inceleme kuyruğunda yakalandı</span>
        <span className="inline-flex items-center gap-2"><span className="size-3 rounded-full bg-critical" /> kaçırıldı</span>
      </div>
    </div>
  )
}

type FeedFilter = 'alerts' | 'missed'

function Feed({
  status,
  selected,
  onSelect,
}: {
  status: StreamStatus
  selected: string | null
  onSelect: (id: string) => void
}) {
  const [filter, setFilter] = useState<FeedFilter>('alerts')
  const rows: (StreamAlert | (StreamMissed & { tier: 'none'; label: 1 }))[] =
    filter === 'alerts' ? [...status.alerts].reverse() : [...status.missed].reverse().map((m) => ({ ...m, tier: 'none' as const, label: 1 as const }))
  return (
    <div className="flex max-h-[24rem] min-h-0 flex-col rounded-lg border border-line">
      <div role="tablist" aria-label="Akış listesi" className="flex gap-1 border-b border-line p-2">
        {(
          [
            ['alerts', 'Uyarılar', status.alerts_total],
            ...(status.labelled ? ([['missed', 'Kaçırılan sahtecilik', status.missed.length]] as const) : []),
          ] as [FeedFilter, string, number][]
        ).map(([key, label, count]) => (
          <button
            key={key}
            role="tab"
            aria-selected={filter === key}
            onClick={() => setFilter(key)}
            className={cn(
              'rounded-md px-2.5 py-1.5 text-[0.8125rem] font-semibold transition-colors',
              filter === key ? 'bg-brass-soft text-brass-strong' : 'text-ink-2 hover:bg-surface-2',
            )}
          >
            {label} <span className="tnum font-normal text-muted">{count}</span>
          </button>
        ))}
      </div>
      {rows.length === 0 ? (
        <p className="p-4 text-sm text-muted">{filter === 'alerts' ? 'Henüz uyarı yok.' : 'Kaçırılan sahtecilik yok.'}</p>
      ) : (
        <ul className="min-h-0 flex-1 overflow-y-auto" aria-live="polite" aria-relevant="additions">
          {rows.map((a) => (
            <li key={a.case_id}>
              <button
                type="button"
                onClick={() => onSelect(a.case_id)}
                disabled={'seen_in_training' in a && a.seen_in_training}
                title={'seen_in_training' in a && a.seen_in_training ? 'Modelin eğitim satırı: kanıt paketi üretilmez' : undefined}
                aria-current={selected === a.case_id || undefined}
                className={cn(
                  'grid w-full grid-cols-[1fr_auto] items-center gap-x-3 border-b border-line px-3.5 py-2 text-left transition-colors last:border-0 hover:bg-surface-2 disabled:cursor-not-allowed disabled:opacity-60',
                  selected === a.case_id && 'bg-brass-soft hover:bg-brass-soft',
                )}
              >
                <span className="min-w-0">
                  <span className="block font-mono text-[0.8125rem] text-ink">{a.case_id}</span>
                  <span className="tnum block text-xs text-muted">
                    {clock(a.seconds)} · {f.money(a.amount)} · skor {f.prob(a.probability)}
                  </span>
                </span>
                <span className="text-right">
                  <Badge tone={a.tier === 'high' ? 'critical' : a.tier === 'review' ? 'warning' : 'neutral'} className="h-5 px-2 text-[0.6875rem]">
                    {a.tier === 'none' ? 'Kaçırıldı' : a.tier === 'high' ? 'Yüksek' : 'İnceleme'}
                  </Badge>
                  {'seen_in_training' in a && a.seen_in_training ? (
                    <span className="mt-0.5 block text-[0.6875rem] text-muted">eğitim satırı</span>
                  ) : (
                    a.label !== null && (
                      <span className={cn('mt-0.5 block text-[0.6875rem]', a.label ? 'text-critical' : 'text-muted')}>
                        {a.label ? 'gerçek sahtecilik' : 'meşru işlem'}
                      </span>
                    )
                  )}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function Result({ status }: { status: StreamStatus }) {
  const s = status.summary
  if (!s) return null
  const review = s.tiers.review
  const high = s.tiers.high
  const check = s.locked_test_check
  return (
    <div className="space-y-3">
      {check && (
        <Notice tone={check.equal ? 'good' : 'critical'} title={check.equal ? 'Canlı akış, kilitli test sonucunu birebir üretti' : 'Canlı akış kilitli testten farklı'}>
          {f.int(s.transactions)} işlemin her biri yalnız kendi geçmişiyle puanlandı. Toplu değerlendirmedeki skorlarla en büyük fark{' '}
          <span className="tnum font-mono">
            {check.max_abs_log_odds_difference === 0 ? '0 (bit düzeyinde aynı)' : check.max_abs_log_odds_difference.toExponential(1).replace('.', ',')}
          </span>
          , kademe uyuşmazlığı{' '}
          <span className="tnum">{check.tier_mismatches}</span>.
        </Notice>
      )}
      {status.labelled && (
        <p className="text-sm text-ink-2">
          Sonuç: tüm uyarılarda kesinlik <strong className="tnum">{pctOrDash(review.precision)}</strong>, yakalama{' '}
          <strong className="tnum">{pctOrDash(review.recall)}</strong>; yalnız yüksek güvenli uyarılarda kesinlik{' '}
          <strong className="tnum">{pctOrDash(high.precision)}</strong>, yakalama <strong className="tnum">{pctOrDash(high.recall)}</strong>
          {s.average_precision !== undefined && (
            <>
              ; ortalama kesinlik (AP) <strong className="tnum">{s.average_precision.toFixed(3).replace('.', ',')}</strong>
            </>
          )}
          . İşlem başına hesaplama {s.ms_per_transaction.toFixed(2).replace('.', ',')} ms.
        </p>
      )}
    </div>
  )
}

export function LiveStream() {
  const latest = useStreamLatest()
  const [sid, setSid] = useState<string | null>(null)
  const [mode, setMode] = useState<'replay' | 'upload'>('replay')
  const [speed, setSpeed] = useState('600')
  const [file, setFile] = useState<File | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const start = useStartStream((s) => {
    setSid(s.id)
    setSelected(null)
  })
  const stream = useStream(sid)
  const stop = useStopStream(sid)

  useEffect(() => {
    if (!sid && latest.data?.live) setSid(latest.data.live.id)
  }, [latest.data, sid])

  const status = stream.data
  const running = status?.state === 'running' || status?.state === 'starting'
  const review = status?.tiers.review
  const high = status?.tiers.high
  const progress = status && status.total ? status.processed / status.total : 0

  return (
    <Card>
      <CardHeader
        as="h2"
        title="Canlı işlem akışı"
        description="Model, eğitimde hiç görmediği işlemleri zaman sırasıyla tek tek alır ve her birini yalnız o ana kadar gelen işlemlerle puanlar. Uyarılar geldiği anda listeye düşer; her birinin kanıtını ve yerel modelin gerekçesini açabilirsiniz."
      />
      <div className="flex flex-wrap items-end gap-4 border-b border-line px-5 pb-4">
        <div role="radiogroup" aria-label="Akış kaynağı" className="flex rounded-md border border-line-strong p-0.5">
          {(
            [
              ['replay', 'Test dönemini oynat'],
              ['upload', 'Kendi dosyamı yükle'],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              role="radio"
              aria-checked={mode === key}
              disabled={running}
              onClick={() => setMode(key)}
              className={cn(
                'rounded px-3 py-1.5 text-[0.8125rem] font-semibold transition-colors disabled:opacity-50',
                mode === key ? 'bg-brass-soft text-brass-strong' : 'text-ink-2 hover:bg-surface-2',
              )}
            >
              {label}
            </button>
          ))}
        </div>
        <label className="flex flex-col gap-1 text-xs font-semibold text-muted">
          Akış hızı
          <NativeSelect value={speed} onChange={setSpeed} options={SPEEDS} disabled={running} className="h-9 text-sm" />
        </label>
        {mode === 'upload' && (
          <label className="flex flex-col gap-1 text-xs font-semibold text-muted">
            CSV dosyası
            <input
              type="file"
              accept=".csv,text/csv"
              disabled={running}
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="text-sm text-ink-2 file:mr-3 file:rounded-md file:border file:border-line-strong file:bg-surface file:px-3 file:py-1.5 file:text-[0.8125rem] file:font-semibold file:text-ink"
            />
          </label>
        )}
        <div className="ml-auto flex gap-2">
          {running ? (
            <Button variant="secondary" icon={<Square />} loading={stop.isPending} onClick={() => stop.mutate()}>
              Durdur
            </Button>
          ) : (
            <Button
              variant="primary"
              icon={mode === 'upload' ? <Upload /> : <Play />}
              loading={start.isPending}
              disabled={mode === 'upload' && !file}
              onClick={() => start.mutate({ speed: Number(speed), file: mode === 'upload' ? file ?? undefined : undefined })}
            >
              Akışı başlat
            </Button>
          )}
        </div>
        {mode === 'upload' && (
          <p className="basis-full text-xs text-muted">
            Beklenen sütunlar: <code className="font-mono">Time, V1…V28, Amount</code>; isteğe bağlı <code className="font-mono">Class</code> (yalnız
            ölçüm için) ve <code className="font-mono">tx_id</code>. Dosyanın ilk işleminden önceki geliştirme verisi geçmiş olarak kullanılır.
            Örnek:{' '}
            <a className="inline-flex items-center gap-1 text-brass underline-offset-2 hover:underline" href="/api/focus/stream/sample.csv?limit=5000" download>
              <Download className="size-3" /> ilk 5.000 test işlemi
            </a>{' '}
            ·{' '}
            <a className="inline-flex items-center gap-1 text-brass underline-offset-2 hover:underline" href="/api/focus/stream/sample.csv" download>
              <Download className="size-3" /> tüm test dönemi (56.962 işlem, ~35 MB)
            </a>
          </p>
        )}
      </div>

      {start.isError && (
        <div className="px-5 pt-4">
          <Notice tone="critical">{errorMessage(start.error)}</Notice>
        </div>
      )}

      {!status ? (
        <p className="px-5 py-5 text-sm text-muted">
          Başlatınca, kilitli test dönemindeki {f.int(56962)} işlem gerçek zaman sırasıyla modele akar. Varsayılan hızda yaklaşık 46 saniye sürer.
        </p>
      ) : (
        <div className="space-y-6 px-5 py-5">
          <div>
            <div className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
              <span className="font-semibold text-ink">
                {status.source}{' '}
                <Badge tone={status.state === 'failed' ? 'critical' : status.state === 'done' ? 'good' : running ? 'brass' : 'neutral'} className="ml-1 align-middle">
                  {stateText[status.state]}
                </Badge>
              </span>
              <span className="tnum text-muted">
                {f.int(status.processed)} / {f.int(status.total)} işlem · veri saati: başlangıçtan {clock(status.clock)}
              </span>
            </div>
            <div
              className="mt-2 h-2 overflow-hidden rounded-full bg-surface-2"
              role="progressbar"
              aria-valuemin={0}
              aria-valuemax={status.total}
              aria-valuenow={status.processed}
              aria-label="İşlenen işlem"
            >
              <div className="h-full rounded-full bg-brass transition-[width] duration-200" style={{ width: `${progress * 100}%` }} />
            </div>
          </div>

          {status.state === 'failed' && <Notice tone="critical">{status.error}</Notice>}
          {status.excluded_training_rows > 0 && (
            <Notice tone="warning">
              Dosyadaki {f.int(status.excluded_training_rows)} işlem modelin eğitim verisinin kendisi; puanlandı ama başarı sayaçlarına katılmadı.
            </Notice>
          )}

          <div className="grid grid-cols-2 gap-x-6 gap-y-5 sm:grid-cols-3 lg:grid-cols-6">
            <Stat label="İşlenen işlem" value={f.int(status.processed)} hint={`${f.int(status.history_rows)} geçmiş işlemle başladı`} />
            <Stat label="Uyarı" value={f.int(status.alerts_total)} hint={`${high?.flagged ?? 0} yüksek güvenli`} />
            {status.labelled && review && high ? (
              <>
                <Stat label="Yakalanan sahtecilik" tone="good" value={`${review.tp} / ${status.frauds_seen}`} hint={`${high.tp} tanesi yüksek güvenle`} />
                <Stat label="Yanlış alarm" value={f.int(review.fp)} hint={`${f.int(review.fp + review.tn)} meşru işlem içinde`} />
                <Stat label="Kesinlik" value={pctOrDash(review.precision)} hint={`yüksek güvenli: ${pctOrDash(high.precision)}`} />
                <Stat label="Yakalama oranı" value={pctOrDash(review.recall)} hint={`yüksek güvenli: ${pctOrDash(high.recall)}`} />
              </>
            ) : (
              <Stat label="İşlem başına süre" value={`${status.ms_per_transaction.toFixed(2).replace('.', ',')} ms`} hint="özellik + üç model" />
            )}
          </div>

          <Result status={status} />

          <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
            <FraudStrip status={status} onPick={setSelected} />
            <Feed status={status} selected={selected} onSelect={setSelected} />
          </div>

          {status.labelled && (
            <p className="inline-flex items-start gap-1.5 text-xs text-muted">
              <CircleCheck className="mt-0.5 size-3.5 shrink-0" />
              Banka etiketi burada işlemle birlikte gösterilir; yalnız sayaçlar içindir. Model, eşikler ve gerekçe etiketi görmez. Gerçek bir bankada
              doğrulama günler sonra gelir.
            </p>
          )}
        </div>
      )}

      {status && selected && (
        <div className="border-t border-line bg-surface-2/40 p-4">
          <CaseView key={selected} id={selected} base={streamBase(status.id)} />
        </div>
      )}
    </Card>
  )
}
