import { useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { CircleCheck, CircleAlert, FileSearch, FileText, Radar, RotateCw, ShieldCheck } from 'lucide-react'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Button } from '@/components/ui/button'
import { Badge, Card, CardHeader, EmptyState, Notice, Skeleton } from '@/components/ui/primitives'
import { ApiError, errorMessage } from '@/lib/api/client'
import {
  useExplain,
  useFocusCase,
  useFocusCases,
  useFocusSummary,
  type CaseDetail,
  type FocusCase,
  type FocusSummary,
  type JustificationReport,
  type Receipt,
  type Tier,
} from '@/lib/api/focus'
import type { Tone } from '@/lib/labels'
import { cn } from '@/lib/cn'
import { f, issueText, tierLabel } from './focus'
import { Waterfall } from './Waterfall'
import { LiveStream } from './LiveStream'

const tierTone: Record<Tier, Tone> = { high: 'critical', review: 'warning', none: 'neutral' }

/* ------------------------------------------------------------------ hero */

function FraudDots({ cases, onPick }: { cases: FocusCase[]; onPick: (id: string) => void }) {
  const frauds = cases.filter((c) => c.label === 1).sort((a, b) => a.seconds_from_start - b.seconds_from_start)
  const falseAlarms = cases.filter((c) => c.label === 0)
  const caughtHigh = frauds.filter((c) => c.tier === 'high').length
  const caughtReview = frauds.filter((c) => c.tier === 'review').length
  const missed = frauds.filter((c) => c.tier === 'none').length
  return (
    <div>
      <ul className="flex flex-wrap gap-1.5" aria-label="Test dönemindeki doğrulanmış sahtecilik işlemleri">
        {frauds.map((c) => (
          <li key={c.case_id}>
            <button
              type="button"
              onClick={() => onPick(c.case_id)}
              title={`${c.case_id} · ${f.money(c.amount)} · ${tierLabel[c.tier]}`}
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
      <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-sm text-ink-2">
        <span className="inline-flex items-center gap-2"><span className="size-3 rounded-full bg-good" /> {caughtHigh} yüksek güvenle yakalandı</span>
        <span className="inline-flex items-center gap-2"><span className="size-3 rounded-full border-2 border-good bg-good-soft" /> {caughtReview} inceleme kuyruğunda yakalandı</span>
        <span className="inline-flex items-center gap-2"><span className="size-3 rounded-full bg-critical" /> {missed} kaçırıldı</span>
        <span className="text-muted">Ayrıca {falseAlarms.length} meşru işlem uyarı aldı (yanlış alarm).</span>
      </div>
    </div>
  )
}

function Hero({ summary, cases, onPick }: { summary: FocusSummary; cases: FocusCase[]; onPick: (id: string) => void }) {
  const r = summary.test.review
  const frauds = summary.protocol.test.frauds
  return (
    <Card className="p-6">
      <p className="max-w-[62ch] text-lg leading-relaxed text-ink">
        Model, eğitimde hiç görmediği son dönemdeki <strong>{f.int(summary.protocol.test.transactions)}</strong> kart işlemi içinden{' '}
        <strong>{r.flagged}</strong> uyarı çıkardı. Bu uyarılar, bankanın doğruladığı <strong>{frauds}</strong> sahteciliğin{' '}
        <strong>{r.tp}</strong> tanesini yakaladı; <strong>{r.fp}</strong> uyarı meşru bir işleme gitti.
      </p>
      <div className="mt-6">
        <FraudDots cases={cases} onPick={onPick} />
      </div>
      <p className="mt-4 text-xs text-muted">Her nokta test dönemindeki bir sahtecilik işlemidir; tıklayınca kanıtı açılır.</p>
    </Card>
  )
}

/* -------------------------------------------------------------- accuracy */

function Accuracy({ summary }: { summary: FocusSummary }) {
  const t = summary.test
  const rows: { key: 'high' | 'review'; title: string; note: string }[] = [
    { key: 'high', title: 'Yüksek güvenli uyarılar', note: `Skor ${f.pct(summary.thresholds.high.probability)} ve üstü` },
    { key: 'review', title: 'Tüm uyarılar (inceleme kuyruğu dahil)', note: `Skor ${f.pct(summary.thresholds.review.probability)} ve üstü` },
  ]
  return (
    <Card>
      <CardHeader
        as="h2"
        title="Model ne kadar doğru?"
        description="Modelin hiç görmediği son dönemde ölçüldü. Eşikler geçmiş dönemden seçildi; testi gördükten sonra değişen tek kural aşağıda yazıyor."
      />
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] text-sm">
          <thead className="text-left text-xs text-muted">
            <tr className="border-b border-line">
              <th className="px-5 py-2.5 font-semibold">Uyarı kümesi</th>
              <th className="px-3 py-2.5 text-right font-semibold">Uyarı</th>
              <th className="px-3 py-2.5 text-right font-semibold">Yakalanan</th>
              <th className="px-3 py-2.5 text-right font-semibold">Yanlış alarm</th>
              <th className="px-3 py-2.5 text-right font-semibold">Kaçırılan</th>
              <th className="px-3 py-2.5 text-right font-semibold" title="Uyarıların kaçı gerçekten sahtecilik">Kesinlik</th>
              <th className="px-5 py-2.5 text-right font-semibold" title="Sahteciliklerin kaçı yakalandı">Yakalama oranı</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ key, title, note }) => {
              const c = t[key]
              const ci = t.bootstrap_95[key]
              return (
                <tr key={key} className="border-b border-line last:border-0">
                  <td className="px-5 py-3">
                    <div className="font-semibold text-ink">{title}</div>
                    <div className="text-xs text-muted">{note}</div>
                  </td>
                  <td className="tnum px-3 py-3 text-right">{c.flagged}</td>
                  <td className="tnum px-3 py-3 text-right font-semibold text-good">{c.tp}</td>
                  <td className="tnum px-3 py-3 text-right">{c.fp}</td>
                  <td className="tnum px-3 py-3 text-right text-critical">{c.fn}</td>
                  <td className="px-3 py-3 text-right">
                    <div className="tnum font-bold text-ink">{f.pct(c.precision)}</div>
                    <div className="tnum text-xs text-muted">{f.range(ci.precision)}</div>
                  </td>
                  <td className="px-5 py-3 text-right">
                    <div className="tnum font-bold text-ink">{f.pct(c.recall)}</div>
                    <div className="tnum text-xs text-muted">{f.range(ci.recall)}</div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <div className="space-y-2 border-t border-line px-5 py-3 text-xs text-muted">
        <p>
          Küçük sayılar %95 güven aralığıdır: test dönemi 10 dakikalık bloklar halinde 1.000 kez yeniden örneklendi, böylece aynı anda
          gelen saldırı dalgaları tek bir örnek sayıldı. Test döneminde yalnız {summary.protocol.test.frauds} sahtecilik olduğu için aralıklar
          geniştir.
        </p>
        {summary.protocol.test_labels_used_for_selection && summary.protocol.selection_disclosure?.review_rule && (
          <p>
            <span className="font-semibold text-ink">Açıklama: </span>
            {summary.protocol.selection_disclosure.review_rule} Bu yüzden inceleme kuyruğu sonuçları iyimser olabilir; yüksek güvenli uyarı
            eşiği bundan etkilenmedi.
          </p>
        )}
      </div>
    </Card>
  )
}

/* -------------------------------------------------------------- findings */

type Filter = 'all' | Tier
const FILTERS: { key: Filter; label: string }[] = [
  { key: 'all', label: 'Tümü' },
  { key: 'high', label: 'Yüksek güvenli' },
  { key: 'review', label: 'İnceleme' },
  { key: 'none', label: 'Kaçırılan' },
]

function CaseList({ cases, selected, onSelect }: { cases: FocusCase[]; selected: string | null; onSelect: (id: string) => void }) {
  const [filter, setFilter] = useState<Filter>('all')
  const shown = filter === 'all' ? cases : cases.filter((c) => c.tier === filter)
  return (
    <Card className="flex max-h-[26rem] min-h-0 flex-col lg:max-h-[calc(100vh-8rem)]">
      <div className="border-b border-line p-3">
        <div role="tablist" aria-label="Bulgu filtresi" className="flex flex-wrap gap-1">
          {FILTERS.map(({ key, label }) => {
            const count = key === 'all' ? cases.length : cases.filter((c) => c.tier === key).length
            return (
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
            )
          })}
        </div>
      </div>
      <ul className="min-h-0 flex-1 overflow-y-auto">
        {shown.map((c) => (
          <li key={c.case_id}>
            <button
              type="button"
              onClick={() => onSelect(c.case_id)}
              aria-current={selected === c.case_id || undefined}
              className={cn(
                'grid w-full grid-cols-[1fr_auto] items-center gap-x-3 border-b border-line px-4 py-2.5 text-left transition-colors hover:bg-surface-2',
                selected === c.case_id && 'bg-brass-soft hover:bg-brass-soft',
              )}
            >
              <span className="min-w-0">
                <span className="block font-mono text-[0.8125rem] text-ink">{c.case_id}</span>
                <span className="tnum block text-xs text-muted">
                  {f.money(c.amount)} · skor {f.prob(c.probability)}
                </span>
              </span>
              <span className="text-right">
                <Badge tone={tierTone[c.tier]} className="h-5 px-2 text-[0.6875rem]">
                  {c.tier === 'none' ? 'Kaçırıldı' : c.tier === 'high' ? 'Yüksek' : 'İnceleme'}
                </Badge>
                <span className={cn('mt-0.5 block text-[0.6875rem]', c.label ? 'text-critical' : 'text-muted')}>
                  {c.label ? 'gerçek sahtecilik' : 'meşru işlem'}
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </Card>
  )
}

function Neighbours({ detail }: { detail: CaseDetail }) {
  const n = detail.pack.neighbours
  return (
    <div>
      <div className="flex flex-wrap gap-1" aria-hidden>
        {Array.from({ length: n.k }, (_, i) => (
          <span key={i} className={cn('size-3 rounded-sm', i < n.fraud_neighbours ? 'bg-critical' : 'bg-surface-3')} />
        ))}
      </div>
      <p className="mt-2 text-sm text-ink-2">{n.text}</p>
    </div>
  )
}

function Explanation({
  detail,
  base,
  active,
  onActive,
}: {
  detail: CaseDetail
  base?: string
  active: string | null
  onActive: (id: string | null) => void
}) {
  const id = detail.pack.case_id
  const explain = useExplain(id, base)
  const receipt: Receipt | null = explain.data ?? detail.explanation
  const draft = receipt?.state === 'accepted' ? receipt.draft : receipt?.attempts.at(-1)?.draft ?? undefined
  const check = receipt?.check
  const factorLabel = Object.fromEntries(detail.pack.factors.map((x) => [x.id, x.label]))
  const evidenceLabel = (k: string) => factorLabel[k] ?? ({ E0: 'Karar', E1: 'Tutar', E2: 'Benzer işlemler' } as Record<string, string>)[k] ?? k
  return (
    <section aria-labelledby="gerekce" className="border-t border-line px-5 py-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 id="gerekce" className="text-[0.9375rem] font-bold text-ink">Yerel modelin gerekçesi</h3>
          <p className="mt-0.5 text-sm text-muted">
            Gemma 4 (12B) yalnız yukarıdaki kanıtları görür. Her iddia kanıtla otomatik karşılaştırılır.
          </p>
        </div>
        <Button
          variant={receipt ? 'secondary' : 'primary'}
          size="sm"
          loading={explain.isPending}
          icon={receipt ? <RotateCw /> : <FileText />}
          onClick={() => explain.mutate()}
        >
          {receipt ? 'Yeniden yaz' : 'Gerekçe yaz'}
        </Button>
      </div>
      {explain.isPending && <p className="mt-3 text-sm text-muted">Yerel model yazıyor; genellikle 5–15 saniye sürer.</p>}
      {explain.isError && (
        <Notice tone="critical" className="mt-3">
          {errorMessage(explain.error)}
        </Notice>
      )}
      {!receipt && !explain.isPending && (
        <p className="mt-4 text-sm text-muted">Bu işlem için henüz gerekçe yazılmadı.</p>
      )}
      {receipt && check && (
        <div
          className={cn(
            'mt-4 flex items-start gap-2.5 rounded-md border px-3.5 py-2.5 text-sm',
            receipt.state === 'accepted' ? 'border-good/30 bg-good-soft text-good' : 'border-critical/30 bg-critical-soft text-critical',
          )}
        >
          {receipt.state === 'accepted' ? <ShieldCheck className="mt-0.5 size-4 shrink-0" /> : <CircleAlert className="mt-0.5 size-4 shrink-0" />}
          <div>
            <div className="font-semibold">
              {receipt.state === 'accepted'
                ? `Kanıt denetiminden geçti: ${check.claims_supported}/${check.claims_total} iddia kanıtla eşleşiyor`
                : 'Kanıt denetiminden geçmedi; bu taslak kullanılmamalı'}
            </div>
            {receipt.repaired && <div className="text-xs">İlk taslak düzeltme turuyla onarıldı.</div>}
            {receipt.state !== 'accepted' && (
              <ul className="mt-1 list-disc pl-4 text-xs">
                {check.issues.slice(0, 6).map((issue, i) => (
                  <li key={i}>
                    {issueText[issue.code] ?? issue.code} ({issue.detail})
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
      {draft && (
        <div className={cn('mt-4 space-y-4', receipt?.state !== 'accepted' && 'opacity-70')}>
          <p className="max-w-[72ch] text-[0.9375rem] leading-relaxed text-ink">{draft.ozet}</p>
          <ol className="space-y-2">
            {draft.gerekceler.map((claim, i) => (
              <li
                key={i}
                onMouseEnter={() => onActive(claim.kanit)}
                onMouseLeave={() => onActive(null)}
                className={cn(
                  'grid grid-cols-[auto_1fr] gap-x-3 rounded-md border px-3 py-2 transition-colors',
                  active === claim.kanit ? 'border-brass/50 bg-brass-soft' : 'border-line',
                )}
              >
                <span
                  className={cn(
                    'mt-0.5 inline-flex h-6 items-center rounded px-1.5 font-mono text-xs font-semibold',
                    claim.etki === 'riski_artiriyor' && 'bg-critical-soft text-critical',
                    claim.etki === 'riski_azaltiyor' && 'bg-good-soft text-good',
                    claim.etki === 'baglam' && 'bg-surface-2 text-ink-2',
                  )}
                  title={evidenceLabel(claim.kanit)}
                >
                  {claim.kanit}
                </span>
                <span className="text-sm leading-relaxed text-ink-2">{claim.aciklama}</span>
              </li>
            ))}
          </ol>
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <h4 className="text-xs font-semibold text-muted">Meşru olabilir mi?</h4>
              <p className="mt-1 text-sm leading-relaxed text-ink-2">{draft.alternatif_aciklama}</p>
            </div>
            <div>
              <h4 className="text-xs font-semibold text-muted">Analistin isteyeceği bilgiler</h4>
              <p className="mt-1 text-sm leading-relaxed text-ink-2">{draft.onerilen_kontroller}</p>
            </div>
          </div>
          <p className="text-xs text-muted">
            {receipt?.model} · {receipt?.elapsed_seconds.toLocaleString('tr-TR')} sn. Bu metin bir inceleme önerisidir; sahtecilik kararı değildir.
          </p>
        </div>
      )}
    </section>
  )
}

export function CaseView({ id, base }: { id: string; base?: string }) {
  const q = useFocusCase(id, base)
  const [active, setActive] = useState<string | null>(null)
  if (q.isLoading) return <Skeleton className="h-[32rem]" />
  if (q.isError || !q.data) return <Notice tone="critical">{errorMessage(q.error)}</Notice>
  const { pack, label } = q.data
  const d = pack.decision
  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-line px-5 py-4">
        <div>
          <h2 className="font-mono text-base font-bold text-ink">{pack.case_id}</h2>
          <p className="tnum mt-0.5 text-sm text-muted">
            {pack.amount.value_text} · ilk işlemden {f.num(pack.time.seconds_from_start / 3600)} saat sonra
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={tierTone[d.tier]} dot>
            {d.text} · {d.probability_text}
          </Badge>
          {label === null ? (
            <Badge tone="neutral">Banka etiketi yok</Badge>
          ) : (
            <Badge tone={label ? 'critical' : 'good'}>{label ? 'Gerçekte sahtecilik' : 'Gerçekte meşru'}</Badge>
          )}
        </div>
      </div>
      <div className="px-5 py-5">
        <h3 className="text-[0.9375rem] font-bold text-ink">Skor nasıl oluştu?</h3>
        <p className="mt-0.5 mb-4 text-sm text-muted">
          Genel taban riskten başlayıp en güçlü altı etkenin katkısıyla işlemin skoruna ulaşılır. Kesikli çizgiler uyarı eşikleridir.
        </p>
        <Waterfall pack={pack} active={active} onActive={setActive} />
      </div>
      <div className="grid gap-6 border-t border-line px-5 py-5 md:grid-cols-2">
        <div>
          <h3 className="text-[0.9375rem] font-bold text-ink">Geçmişteki benzer işlemler</h3>
          <div className="mt-3">
            <Neighbours detail={q.data} />
          </div>
        </div>
        <div>
          <h3 className="text-[0.9375rem] font-bold text-ink">Tutar</h3>
          <p className="mt-3 text-sm text-ink-2">
            {pack.amount.value_text}; {pack.amount.comparison}. Meşru işlemlerin ortanca tutarı {pack.amount.legit_median_text},
            geçmiş sahteciliklerinki {pack.amount.fraud_median_text}.
          </p>
        </div>
      </div>
      <Explanation key={pack.case_id} detail={q.data} base={base} active={active} onActive={setActive} />
    </Card>
  )
}

/* --------------------------------------------------------- justification */

function JustificationTable({ reports }: { reports: JustificationReport[] }) {
  if (!reports.length)
    return (
      <Card className="p-5 text-sm text-muted">
        Gerekçe doğruluk deneyi henüz çalıştırılmadı: <code className="font-mono">python -m anomaly_focus.bench</code>
      </Card>
    )
  const arms: { key: 'free' | 'grounded' | 'verified'; title: string; note: string }[] = [
    { key: 'free', title: 'Serbest yazım', note: 'Ham değerler ve skor; kural yok' },
    { key: 'grounded', title: 'Kanıta bağlı', note: 'Kanıt paketi ve şema; ilk yanıt' },
    { key: 'verified', title: 'Kanıta bağlı + denetim', note: 'Denetim itirazlarıyla bir düzeltme turu' },
  ]
  const top = (issues: Record<string, number>) =>
    Object.entries(issues)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 2)
      .map(([code]) => issueText[code] ?? code)
      .join('; ') || '—'
  return (
    <Card>
      <CardHeader
        as="h2"
        title="Gerekçeler ne kadar doğru?"
        description="Test dönemindeki her uyarı ve her kaçırılan sahtecilik için aynı yerel modeller üç biçimde gerekçe yazdı. Hepsi aynı kanıt denetiminden geçirildi."
      />
      <div className="overflow-x-auto">
        <table className="w-full min-w-[720px] text-sm">
          <thead className="text-left text-xs text-muted">
            <tr className="border-b border-line">
              <th className="px-5 py-2.5 font-semibold">Model</th>
              <th className="px-3 py-2.5 font-semibold">Yöntem</th>
              <th className="px-3 py-2.5 text-right font-semibold">Denetimden geçen</th>
              <th className="px-3 py-2.5 text-right font-semibold">Kanıtla eşleşen iddia</th>
              <th className="px-5 py-2.5 font-semibold">En sık sorun</th>
            </tr>
          </thead>
          <tbody>
            {reports.flatMap((r) =>
              arms.map((arm, i) => {
                const a = r[arm.key]
                return (
                  <tr key={r.model + arm.key} className={cn('border-line', i === arms.length - 1 ? 'border-b-2' : 'border-b')}>
                    <td className="px-5 py-2.5 font-mono text-xs text-ink-2">{i === 0 ? r.model : ''}</td>
                    <td className="px-3 py-2.5">
                      <div className="font-semibold text-ink">{arm.title}</div>
                      <div className="text-xs text-muted">{arm.note}</div>
                    </td>
                    <td className="tnum px-3 py-2.5 text-right">
                      <span className={cn('font-bold', a.accepted_rate >= 0.9 ? 'text-good' : a.accepted_rate < 0.5 ? 'text-critical' : 'text-ink')}>
                        {f.pct(a.accepted_rate)}
                      </span>
                      <span className="text-xs text-muted"> ({a.accepted}/{r.cases})</span>
                    </td>
                    <td className="tnum px-3 py-2.5 text-right">
                      {a.claim_support_rate !== undefined ? f.pct(a.claim_support_rate) : <span className="text-muted">ölçülemez</span>}
                    </td>
                    <td className="px-5 py-2.5 text-xs text-ink-2">{top(a.drafts_with_issue)}</td>
                  </tr>
                )
              }),
            )}
          </tbody>
        </table>
      </div>
      <p className="border-t border-line px-5 py-3 text-xs text-muted">
        Denetim mekaniktir: kanıt kimliği, etki yönü, sayılar, anonim bileşenlere anlam yükleme, veride olmayan kart geçmişi, kesin hüküm ve
        kademe adı kontrol edilir. Akıcılık veya hukuki yeterlilik ölçülmez.
      </p>
    </Card>
  )
}

/* ---------------------------------------------------------------- method */

function Method({ summary }: { summary: FocusSummary }) {
  const s = summary.source
  const p = summary.protocol
  const baselines = Object.entries(summary.baselines)
  const maxAp = Math.max(...baselines.map(([, b]) => b.test_average_precision))
  const alt = summary.alternatives.review_oof_recall_85
  return (
    <Card>
      <details>
        <summary className="cursor-pointer list-none px-5 py-4 [&::-webkit-details-marker]:hidden">
          <span className="text-[0.9375rem] font-bold text-ink">Veri seti ve yöntem</span>
          <span className="block text-sm text-muted">Kaynak, ayrım, karşılaştırma modelleri ve bilinen sınırlar</span>
        </summary>
        <div className="grid gap-8 border-t border-line px-5 py-5 lg:grid-cols-2">
          <div className="space-y-3 text-sm leading-relaxed text-ink-2">
            <p>
              <strong className="text-ink">{s.name}.</strong> {f.int(s.transactions)} gerçek işlem, {f.int(s.frauds)} doğrulanmış sahtecilik.{' '}
              {s.label_meaning} Kaynak: <a className="text-brass underline-offset-2 hover:underline" href={s.url} target="_blank" rel="noreferrer">OpenML 1597</a>; {s.citation}
            </p>
            <p>
              İşlemler zamana göre sıralandı. İlk %80 ({f.int(p.development.transactions)} işlem, {p.development.frauds} sahtecilik) geliştirme,
              son %20 ({f.int(p.test.transactions)} işlem, {p.test.frauds} sahtecilik) kilitli testtir. Geliştirme dönemi beş ardışık bloğa
              bölündü; her blok yalnız kendinden önceki bloklarla eğitilen modellerle puanlandı. Eşikler bu geçmiş puanlardan seçildi.
            </p>
            <p>
              Model, CatBoost, LightGBM ve XGBoost'un log-olasılık ortalamasıdır ({p.feature_count} girdi). Yalnız geçmiş işlemlere bakan beş
              özellik eklendi: son bir saatteki en benzer işleme uzaklık, çok benzer işlem sayısı, aynı tutarın tekrarı ve işlem hacmi.
              Geliştirme dönemiyle birebir aynı olan {f.int(summary.test.without_development_duplicates.excluded_rows)} test satırının{' '}
              {summary.test.without_development_duplicates.excluded_frauds} tanesi sahtecilikti; sonuçlar bu satırlar çıkarılınca değişmiyor.
            </p>
            {alt && (
              <p>
                İnceleme eşiği için önce "geçmişte sahteciliklerin %85'ini yakala" kuralı belirlenmişti. Testte {alt.test.flagged} uyarı ve %
                {(alt.test.precision * 100).toFixed(1).replace('.', ',')} kesinlik verdi. Test sonucu görüldükten sonra kural, kaçırılan
                sahteciliği yanlış alarmdan iki kat ağır sayan F2 ölçütüyle değiştirildi. Bu tercih raporda açıkça belirtilir.
              </p>
            )}
            <ul className="list-disc space-y-1 pl-5">
              {s.limits.map((l) => (
                <li key={l}>{l}</li>
              ))}
            </ul>
          </div>
          <div>
            <h3 className="text-sm font-bold text-ink">Karşılaştırma: ortalama kesinlik (AP)</h3>
            <p className="mt-0.5 text-xs text-muted">Eşikten bağımsız sıralama kalitesi; 1 en iyisi. Test döneminde, aynı ayrımla.</p>
            <ul className="mt-4 space-y-2.5">
              {baselines.map(([name, b]) => (
                <li key={name} className="grid grid-cols-[minmax(0,12rem)_1fr_3.5rem] items-center gap-3 text-sm">
                  <span className={cn('truncate', name.startsWith('Topluluk') ? 'font-bold text-ink' : 'text-ink-2')} title={name}>
                    {name}
                  </span>
                  <span className="h-2.5 rounded-sm bg-surface-2">
                    <span
                      className={cn('block h-full rounded-sm', name.startsWith('Topluluk') ? 'bg-brass' : 'bg-line-strong')}
                      style={{ width: `${(b.test_average_precision / maxAp) * 100}%` }}
                    />
                  </span>
                  <span className="tnum text-right">{b.test_average_precision.toFixed(3).replace('.', ',')}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </details>
    </Card>
  )
}

/* ------------------------------------------------------------------ page */

const TRAIN_COMMAND = 'python -m anomaly_focus.model'

/** The server answers 503 with the training command when the focus model has not been built on this computer. */
function modelMissing(e: unknown) {
  return e instanceof ApiError && e.status === 503 && e.message.includes(TRAIN_COMMAND)
}

/** A setup step, not a failure: explain what is missing and keep the rest of the app one click away. */
function ModelMissing({ onRetry, retrying }: { onRetry: () => void; retrying: boolean }) {
  return (
    <Card className="mb-6">
      <EmptyState
        icon={<Radar />}
        title="Analiz modeli bu bilgisayarda henüz hazır değil"
        description={
          <>
            Kart ödemesi analizi, modelin bir kez eğitilmesini gerektirir. Proje klasöründe aşağıdaki komutu çalıştırın, bitince yeniden deneyin.
            <code className="mt-3 block rounded-md border border-line bg-surface-2 px-3 py-2 font-mono text-xs text-ink">{TRAIN_COMMAND}</code>
          </>
        }
        action={
          <>
            <Button variant="primary" icon={<RotateCw />} onClick={onRetry} disabled={retrying}>
              {retrying ? 'Deneniyor…' : 'Yeniden dene'}
            </Button>
            <Button asChild variant="secondary">
              <Link to="/erp-denetimi">
                <FileSearch aria-hidden /> ERP denetimine geç
              </Link>
            </Button>
          </>
        }
      />
    </Card>
  )
}

export default function FocusPage() {
  const summary = useFocusSummary()
  const cases = useFocusCases()
  const [params, setParams] = useSearchParams()
  const list = useMemo(() => cases.data?.cases ?? [], [cases.data])
  const selected = params.get('islem') ?? list[0]?.case_id ?? null
  const pick = (id: string) => {
    setParams((p) => {
      p.set('islem', id)
      return p
    }, { replace: true })
    document.getElementById('bulgular')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  return (
    <Page wide>
      <PageHeader
        title="Anomali analizi"
        lead="Gerçek ve etiketli kart ödemelerinde sahtecilik adaylarını bulur. Her uyarıyı kanıtla gösterir ve yerel bir dil modeliyle denetlenmiş bir gerekçe yazar."
      />
      {summary.isError &&
        (modelMissing(summary.error) ? (
          <ModelMissing onRetry={() => void Promise.all([summary.refetch(), cases.refetch()])} retrying={summary.isFetching} />
        ) : (
          <Notice tone="critical" className="mb-6">
            {errorMessage(summary.error)}
          </Notice>
        ))}
      {summary.isLoading || cases.isLoading ? (
        <div className="space-y-6">
          <Skeleton className="h-48" />
          <Skeleton className="h-64" />
        </div>
      ) : summary.data && cases.data ? (
        <div className="space-y-8">
          <LiveStream />
          <Hero summary={summary.data} cases={list} onPick={pick} />
          <Accuracy summary={summary.data} />
          <section id="bulgular" aria-labelledby="bulgular-baslik" className="scroll-mt-20">
            <div className="mb-3 flex flex-wrap items-end justify-between gap-3">
              <div>
                <h2 id="bulgular-baslik" className="text-lg font-bold text-ink">
                  Uyarılar ve kanıtları
                </h2>
                <p className="mt-1 max-w-2xl text-sm text-muted">
                  Bir işlem seçin: skorun hangi etkenlerden oluştuğunu, geçmişteki benzer işlemleri ve yerel modelin gerekçesini görün.
                </p>
              </div>
              <span className="inline-flex items-center gap-1.5 text-xs text-muted">
                <CircleCheck className="size-3.5" /> Gerçek etiketler yalnız değerlendirme içindir; modele ve gerekçeye verilmez.
              </span>
            </div>
            <div className="grid items-start gap-4 lg:grid-cols-[22rem_minmax(0,1fr)]">
              <div className="lg:sticky lg:top-20">
                <CaseList cases={list} selected={selected} onSelect={(id) => setParams((p) => (p.set('islem', id), p), { replace: true })} />
              </div>
              {selected ? <CaseView id={selected} /> : null}
            </div>
          </section>
          <JustificationTable reports={summary.data.justification} />
          <Method summary={summary.data} />
        </div>
      ) : null}
    </Page>
  )
}
