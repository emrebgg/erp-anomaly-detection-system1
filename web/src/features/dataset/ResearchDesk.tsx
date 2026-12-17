import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Card, Notice, Skeleton } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { researchApi, type ResearchEvidence, type ReviewEvidence } from '@/lib/api/research'
import { errorMessage } from '@/lib/api/client'
import { saveJson } from '@/lib/download'
import { fmt } from '@/lib/format'
import { percent, sourceKinds } from './performanceView'
import {
  readReview,
  reviewCriteria,
  reviewExport,
  reviewKey,
  type ReviewAnswer,
  type HumanReview,
} from './researchReview'

const modelLabels: Record<string, string> = {
  library: 'Mevcut kütüphane',
  past_v2: 'İşlem geçmişi · önceki',
  past_v3: 'İşlem geçmişi · çok ağlı',
}
const outcomeLabels: Record<string, string> = {
  tp: 'Bulunan hedef',
  fn: 'Kaçırılan hedef',
  fp: 'Yanlış alarm',
  tn: 'Doğru ayrılan normal',
  rule_candidate: 'Kural inceleme adayı',
}
const checkLabels: Record<string, string> = {
  past_references_strictly_earlier: 'Gösterilen eş işlemler gerçekten daha eski',
  model_score_reproduced: 'Donmuş model skoru yeniden üretildi',
  shap_additivity_verified: 'Özellik katkıları ham skorla sayısal olarak eşleşiyor',
  case_report_identity_verified: 'Kayıt ve rapor kimliği',
  finding_evidence_resolves: 'Bulgunun kaynak kimlikleri',
  displayed_source_context_complete: 'Paketin kaynak kayıtları kırpılmadı',
  all_legal_excerpts_verified: 'Mevzuat alıntılarının kaynak doğrulaması',
}
const fieldLabels: Record<string, string> = {
  pair_same_context_7d_count: 'Son 7 günde aynı hesap/vadeyle yakın tutarlı eşleşme',
  supplier_age_days_past: 'Tedarikçinin geçmiş yaşı (gün)',
  buyer_age_days: 'Alıcının geçmiş yaşı (gün)',
  buyer_history_count: 'Alıcının önceki işlem sayısı',
  log_amount: 'Tutarın logaritmik değeri',
  pair_last_amount_relative_gap: 'Önceki işleme göre tutar farkı oranı',
  edge_recency_days: 'Alıcı–tedarikçi son işleminden geçen gün',
  supplier_recency_days: 'Tedarikçinin son işleminden geçen gün',
  pair_same_context_7d_age_days: 'Aynı hesap/vadedeki yakın işlemin yaşı (gün)',
  pair_gap_median_days: 'İlişkinin geçmiş ortanca işlem aralığı (gün)',
  edge_history_count: 'Alıcı–tedarikçi geçmiş işlem sayısı',
  edge_nearamount_7d_count: 'Son 7 günde yakın tutarlı önceki işlem sayısı',
  pair_closest_7d_relative_gap: 'En yakın geçmiş işlemle tutar farkı oranı',
}
const text = (v: unknown) => (typeof v === 'string' ? v : JSON.stringify(v, null, 2))
const classes = 'w-full rounded-md border border-line bg-surface px-3 py-2 text-sm text-ink'

function ReviewForm({ value }: { value: ReviewEvidence }) {
  const key = reviewKey(value.id, value.analysis_sha256)
  const [review, setReview] = useState(() => {
    try {
      return readReview(localStorage.getItem(key))
    } catch {
      return readReview(null)
    }
  })
  const [status, setStatus] = useState('')
  const edit = (next: HumanReview) => {
    setReview(next)
    setStatus('Değişiklikler henüz saklanmadı.')
  }
  return (
    <section className="space-y-3 border-t border-line pt-4" aria-label="İnsan değerlendirme formu">
      <h3 className="font-bold">Uzman incelemesine hazırlık</h3>
      <Notice tone="info" title="Uzman onayı bekleniyor">
        Bu form insan tarafından doldurulur. Kimlik/uzmanlık uygulama tarafından doğrulanmaz; formun
        tamamlanması anlam veya hukuk doğruluğu yüzdesi üretmez.
      </Notice>
      <label className="block text-xs font-semibold">
        İnceleyen kişinin adı
        <input
          className={classes + ' mt-1'}
          value={review.reviewer}
          onChange={(e) => edit({ ...review, reviewer: e.target.value })}
        />
      </label>
      {reviewCriteria.map(([id, label]) => (
        <label key={id} className="block text-xs font-semibold">
          {label}
          <select
            aria-label={label}
            className={classes + ' mt-1'}
            value={review.answers[id]}
            onChange={(e) =>
              edit({ ...review, answers: { ...review.answers, [id]: e.target.value as ReviewAnswer } })
            }
          >
            <option value="pending">Henüz incelenmedi</option>
            <option value="supported">Kaynakla destekleniyor</option>
            <option value="contradicted">Kaynakla çelişiyor</option>
            <option value="not_assessable">Bu kanıtla değerlendirilemiyor</option>
          </select>
        </label>
      ))}
      <label className="block text-xs font-semibold">
        Notlar ve istenecek belgeler
        <textarea
          rows={3}
          className={classes + ' mt-1'}
          value={review.notes}
          onChange={(e) => edit({ ...review, notes: e.target.value })}
        />
      </label>
      <div className="flex flex-wrap gap-2">
        <Button
          size="sm"
          onClick={() => {
            try {
              localStorage.setItem(key, JSON.stringify(review))
              setStatus('Form bu tarayıcıda saklandı.')
            } catch {
              setStatus('Tarayıcıda saklanamadı; JSON kopyasını indirin.')
            }
          }}
        >
          Formu tarayıcıda sakla
        </Button>
        <Button
          size="sm"
          variant="ghost"
          onClick={() =>
            saveJson(reviewExport(value.id, value.analysis_sha256, review), 'uzman-inceleme-formu.json')
          }
        >
          İnceleme formunu indir
        </Button>
      </div>
      {status && (
        <p className="text-xs text-muted" role="status">
          {status}
        </p>
      )}
    </section>
  )
}

function EvidenceCard({ value }: { value: ReviewEvidence }) {
  const route =
    value.dataset_id === 'bpi2019_full'
      ? '/tam-veri-analizi'
      : `/veri-kutuphanesi?${new URLSearchParams({ kaynak: value.dataset_id, kayit: value.case_id })}`
  return (
    <article className="space-y-4" aria-label="İnceleme ve sunum kanıtı">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="eyebrow">
            {value.dataset_name} · {sourceKinds[value.source_kind] ?? value.source_kind}
          </p>
          <h2 className="mt-2 break-all text-xl font-bold">{value.case_id}</h2>
          <p className="mt-2 text-sm">
            {outcomeLabels[value.outcome] ?? value.outcome} · Kaynak etiketi:{' '}
            {value.source_label == null ? 'yok' : value.source_label ? 'hedef' : 'normal'} · ML kararı:{' '}
            {value.predicted == null ? 'ölçülmedi' : value.predicted ? 'işaretledi' : 'işaretlemedi'}
          </p>
        </div>
        {value.active_match ? (
          <Button asChild size="sm">
            <Link to={route}>Canlı kaynağı aç</Link>
          </Button>
        ) : (
          <span className="text-xs text-muted">Arşivlenmiş çalışma kanıtı</span>
        )}
      </div>
      {!value.findings.length && (
        <Notice tone="warning" title="Model bu kaydı işaretlemedi">
          Kaynakta hedef etiketli olan bu kayıtta tespit gerekçesi uydurulmaz. Hata analizi için özgün
          alanları inceleyin.
        </Notice>
      )}
      {value.findings.map((f) => (
        <section key={f.id} className="space-y-2 rounded-lg border border-line p-4">
          <h3 className="font-bold">{f.title}</h3>
          <p className="text-sm">{f.observation}</p>
          <p className="text-sm text-muted">{f.expected}</p>
          <p className="text-sm leading-relaxed">{f.explanation}</p>
          <dl className="grid gap-2 text-xs sm:grid-cols-2">
            {f.facts.map((fact, i) => (
              <div key={i}>
                <dt className="font-semibold">{fieldLabels[fact.label] ?? fact.label}</dt>
                <dd className="break-words">{text(fact.value)}</dd>
              </div>
            ))}
          </dl>
          <p className="break-all text-xs text-muted">Kaynak kimlikleri: {f.evidence_ids.join(' · ')}</p>
          {f.local_sensitivity && (
            <details>
              <summary className="cursor-pointer text-xs font-semibold">
                Donmuş modelin ölçülmüş duyarlılığı
              </summary>
              <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap break-all text-xs">
                {text(f.local_sensitivity)}
              </pre>
              <p className="text-xs text-muted">
                Model girdisindeki tek alan deneyi; nedensellik veya geçerli işlem değişikliği kanıtı
                değildir.
              </p>
            </details>
          )}
        </section>
      ))}
      {value.score_explanation && (
        <section
          className="space-y-3 rounded-lg border border-line p-4"
          aria-label="Yeni modelin ölçülmüş gerekçesi"
        >
          <h3 className="font-bold">Model bu kaydı hangi alanlarla işaretledi?</h3>
          <p className="text-xs text-muted">
            En büyük altı özellik katkısı gösteriliyor. Hesap ham logit skoru içindir; gerçek hile nedeni veya
            hukuki ihlal kanıtı değildir. Bütün 74 katkı kanıt paketindedir.
          </p>
          <div className="overflow-x-auto" tabIndex={0}>
            <table className="w-full min-w-[560px] text-left text-xs" aria-label="Ölçülmüş model katkıları">
              <thead>
                <tr className="text-muted">
                  <th className="py-2">Gözlenen alan</th>
                  <th>Değer</th>
                  <th>Ham skora katkı</th>
                </tr>
              </thead>
              <tbody>
                {value.score_explanation.contributions.slice(0, 6).map((c) => (
                  <tr key={c.feature} className="border-t border-line">
                    <th className="max-w-xs py-3 pr-3 font-normal">{fieldLabels[c.feature] ?? c.feature}</th>
                    <td className="px-2">{text(c.value)}</td>
                    <td className="tnum px-2">
                      {Number(c.contribution) > 0 ? '+' : ''}
                      {fmt.num(Number(c.contribution))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-muted">
            Başlangıç ham değeri {value.score_explanation.base_value}; bütün katkılar eklendiğinde{' '}
            {value.score_explanation.raw_score}. Sayısal eşitlik ve önceki işlem tarihleri denetlendi.
          </p>
        </section>
      )}
      <details className="rounded-lg border border-line p-3">
        <summary className="cursor-pointer text-sm font-semibold">
          Özgün kaynak kayıtları · {fmt.num(value.source_record_count)}
        </summary>
        {value.source_records_truncated && (
          <p className="text-xs text-warning">
            İlk 250 kaynak kaydı gösteriliyor; bütün kaynak için veri kütüphanesini açın.
          </p>
        )}
        <pre className="mt-3 max-h-80 overflow-auto whitespace-pre-wrap break-all text-xs" tabIndex={0}>
          {text(value.source_records)}
        </pre>
      </details>
      <section className="space-y-2">
        <h3 className="font-bold">Mevzuat bağlamı</h3>
        {!value.rag.matches.length && (
          <p className="text-sm text-muted">
            {value.rag.reason ?? 'Bu kayıt için uygulanabilir mevzuat dayanağı doğrulanmadı.'}
          </p>
        )}
        {value.rag.matches.map((s, i) => (
          <details key={i} className="rounded-lg border border-line p-3">
            <summary className="cursor-pointer text-xs font-semibold">
              {s.law ?? s.source_id} · {s.article}
            </summary>
            <p className="mt-2 whitespace-pre-wrap text-xs leading-relaxed">{s.excerpt?.text}</p>
            {s.source_url && (
              <a
                href={s.source_url}
                target="_blank"
                rel="noreferrer"
                className="mt-2 block text-xs text-brass underline"
              >
                Özgün mevzuat kaynağı
              </a>
            )}
          </details>
        ))}
        <p className="text-xs text-muted">
          Koşullu kaynak bağlamı; hukuki ihlal kararı değildir. İşlem tarihindeki kapsam ayrıca incelenir.
        </p>
      </section>
      <section className="space-y-2">
        <h3 className="font-bold">Kaydedilmiş gerçek LLM yanıtı</h3>
        <p className="text-xs text-muted">
          {value.llm.model ?? 'Üretim yapılmadı'} ·{' '}
          {value.llm.state === 'accepted'
            ? 'Kaynak bağı denetimi kabul edildi'
            : value.llm.state === 'failed'
              ? 'Üretim/kaynak bağı denetimi başarısız'
              : 'Çağrılmadı'}
          . Anlam/hukuk doğruluğu ölçülmedi.
        </p>
        {value.llm.draft_text && (
          <pre className="max-h-80 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-surface-2 p-3 text-xs leading-relaxed" tabIndex={0}>
            {value.llm.draft_text}
          </pre>
        )}
      </section>
      <section>
        <h3 className="mb-2 font-bold">Makine ile denetlenen bağlantılar</h3>
        <ul className="grid gap-2 text-xs sm:grid-cols-2">
          {Object.entries(value.automated_checks).map(([id, ok]) => (
            <li key={id}>
              {checkLabels[id] ?? id}: <strong>{ok ? 'Doğrulandı' : 'Doğrulanmadı / kapsam yok'}</strong>
            </li>
          ))}
        </ul>
        <p className="mt-2 text-xs text-muted">
          Bu kontroller açıklamanın anlamını veya hukuk doğruluğunu onaylamaz.
        </p>
      </section>
      <ReviewForm key={value.id + value.analysis_sha256} value={value} />
    </article>
  )
}

function FreshValidation({ data }: { data: ResearchEvidence['targeted_validation'] }) {
  return (
    <div className="space-y-5">
      <Notice tone="info" title="Dondurmadan sonra üretilmiş üç yeni ağ">
        {data.scope} {fmt.num(data.records)} işlem / {fmt.num(data.positive_support)} enjekte hedef. Model ve
        eşikler bu ağlarda ayarlanmadı.
      </Notice>
      <div className="overflow-x-auto" tabIndex={0}>
        <table
          className="w-full min-w-[800px] text-left text-xs"
          aria-label="Yeni ağların model karşılaştırması"
        >
          <thead>
            <tr className="border-b border-line text-muted">
              <th className="py-3">Yöntem</th>
              <th>Kesinlik</th>
              <th>Yakalama</th>
              <th>F1</th>
              <th>Genel doğruluk</th>
              <th>Dengeli doğruluk</th>
              <th>TP</th>
              <th>FP</th>
              <th>FN</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(data.models).map(([id, m]) => (
              <tr key={id} className="border-b border-line">
                <th className="max-w-xs py-4 pr-3 font-normal">
                  <strong>{modelLabels[id] ?? id}</strong>
                  <span className="mt-1 block text-muted">{data.feature_scope[id]}</span>
                </th>
                {[m.precision, m.recall, m.f1, m.accuracy, m.balanced_accuracy].map((n, i) => (
                  <td className="tnum px-2" key={i}>
                    {percent(n)}
                  </td>
                ))}
                {[m.tp, m.fp, m.fn].map((n, i) => (
                  <td className="tnum px-2" key={i}>
                    {fmt.num(n)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {data.networks.map((n) => (
        <details key={n.seed} className="rounded-lg border border-line p-3">
          <summary className="cursor-pointer text-sm font-semibold">
            Ağ {n.seed} · {fmt.num(n.records)} işlem
          </summary>
          <div className="mt-3 overflow-x-auto">
            <table
              className="w-full min-w-[600px] text-left text-xs"
              aria-label={`Ağ ${n.seed} anomali türleri`}
            >
              <thead>
                <tr>
                  <th>Tür / destek</th>
                  {Object.keys(data.models).map((k) => (
                    <th key={k}>{modelLabels[k]} yakalama</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {n.topologies.map((t) => (
                  <tr key={t.type} className="border-t border-line">
                    <th className="py-3 pr-3 font-normal">
                      {t.type} · {t.support}
                    </th>
                    {Object.keys(data.models).map((k) => (
                      <td className="px-2" key={k}>
                        {percent(t.models[k].recall)} · {t.models[k].tp}/{t.support}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      ))}
      <p className="break-all text-xs text-muted">Seçim mührü: {data.freeze_sha256}</p>
    </div>
  )
}

export default function ResearchDesk() {
  const [params] = useSearchParams()
  const query = useQuery({
    queryKey: ['research-desk-v5'],
    queryFn: ({ signal }) => researchApi.evidence(signal),
    retry: 0,
  })
  const [tab, setTab] = useState(
      ({ 'yeni-veri': 'validation', uzman: 'review', sunum: 'showcase' } as Record<string, string>)[
        params.get('bolum') ?? ''
      ] ?? 'errors',
    ),
    [selected, setSelected] = useState('')
  const data = query.data,
    chosen = data?.review_queue.find((c) => c.id === selected) ?? data?.review_queue[0]
  return (
    <Page wide>
      <PageHeader
        title="Doğrulama ve sunum"
        eyebrow="Hata → yöntem → yeni veri → insan incelemesi"
        lead="Neyin kaçırıldığını, yeni ağlarda neyin değiştiğini ve açıklamanın hangi kanıta dayandığını inceleyin."
        actions={
          <>
            <Button asChild size="sm" variant="secondary">
              <Link to="/canli-fatura-analizi">Yeni modeli şimdi çalıştır</Link>
            </Button>
            <Button asChild size="sm" variant="ghost">
              <Link to="/model-basarimi">Aktif model başarımı</Link>
            </Button>
            {data && !query.isError && (
              <Button size="sm" onClick={() => saveJson(data, 'arastirma-ve-uzman-kaniti-v5.json')}>
                Bütün kanıt paketini indir
              </Button>
            )}
          </>
        }
      />
      {query.isPending && <Skeleton className="h-64" />}
      {query.isError && (
        <Notice tone="critical" title="Araştırma kanıtı gösterilemedi">
          {errorMessage(query.error)} Doğrulanamayan eski içerik gösterilmedi.
        </Notice>
      )}
      {data && !query.isError && (
        <div className="space-y-5">
          <nav className="flex flex-wrap gap-2" aria-label="Araştırma adımları">
            {[
              ['errors', 'Hata analizi'],
              ['validation', 'Yeni değerlendirme'],
              ['review', 'Gerekçe incelemesi'],
              ['showcase', 'Hoca gösterimi'],
            ].map(([id, label]) => (
              <Button
                key={id}
                size="sm"
                variant={tab === id ? 'primary' : 'ghost'}
                aria-pressed={tab === id}
                onClick={() => setTab(id)}
              >
                {label}
              </Button>
            ))}
          </nav>
          <Card className="min-w-0 space-y-5 p-4 sm:p-6">
            {tab === 'errors' && (
              <section aria-label="Kaynak bazında hata analizi" className="space-y-5">
                <Notice tone="info" title="Hataların türünü inceleyin">
                  Senaryo ve şablon adları yalnız bu analizdedir; model özelliklerine verilmez. Yalnız pozitif
                  senaryo diliminde kesinlik hesaplanmaz.
                </Notice>
                {data.error_analysis.datasets.map((d) => (
                  <section key={d.id} className="space-y-3">
                    <h2 className="text-lg font-bold">{d.name}</h2>
                    <p className="text-xs text-muted">
                      {sourceKinds[d.kind] ?? d.kind} · {fmt.num(d.metrics.fp)} yanlış alarm ·{' '}
                      {fmt.num(d.metrics.fn)} kaçırılan hedef.
                    </p>
                    <div className="max-h-80 overflow-auto" tabIndex={0}>
                      <table
                        className="w-full min-w-[700px] text-left text-xs"
                        aria-label={`${d.name} hata dilimleri`}
                      >
                        <thead className="sticky top-0 bg-surface">
                          <tr className="border-b border-line text-muted">
                            <th className="py-3">Ölçüm alanı / dilim</th>
                            <th>Hedef desteği</th>
                            <th>Normal desteği</th>
                            <th>Yanlış alarm</th>
                            <th>Kaçırılan</th>
                            <th>Kesinlik</th>
                            <th>Yakalama</th>
                          </tr>
                        </thead>
                        <tbody>
                          {d.cohorts.map((c) => (
                            <tr key={c.field + c.value} className="border-b border-line">
                              <th className="py-3 pr-3 font-normal">
                                {c.field}
                                <strong className="mt-1 block">{c.value}</strong>
                              </th>
                              {[c.positive_support, c.negative_support, c.fp, c.fn].map((n, i) => (
                                <td key={i} className="tnum px-2">
                                  {fmt.num(n)}
                                </td>
                              ))}
                              <td className="tnum px-2">{percent(c.precision)}</td>
                              <td className="tnum px-2">{percent(c.recall)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </section>
                ))}
              </section>
            )}
            {tab === 'validation' && <FreshValidation data={data.targeted_validation} />}
            {tab === 'review' && chosen && (
              <>
                <label className="block text-xs font-semibold">
                  İncelenecek kayıt
                  <select
                    aria-label="İncelenecek kayıt"
                    className={classes + ' mt-2'}
                    value={chosen.id}
                    onChange={(e) => setSelected(e.target.value)}
                  >
                    {data.review_queue.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.dataset_name} · {outcomeLabels[c.outcome] ?? c.outcome} · {c.case_id}
                      </option>
                    ))}
                  </select>
                </label>
                <EvidenceCard key={chosen.id} value={chosen} />
              </>
            )}
            {tab === 'showcase' && (
              <section aria-label="Hoca gösterim akışı" className="space-y-5">
                <h2 className="text-xl font-bold">Kaynak kaydından ölçülmüş sonuca</h2>
                <ol className="space-y-3">
                  {data.showcase.steps.map((step, i) => (
                    <li key={step} className="rounded-lg border border-line p-3 text-sm">
                      <strong className="mr-3 text-brass">{i + 1}.</strong>
                      {step}
                    </li>
                  ))}
                </ol>
                <div className="flex flex-wrap gap-2">
                  {data.showcase.case_ids.map((id) => {
                    const c = data.review_queue.find((v) => v.id === id)
                    return (
                      c && (
                        <Button
                          key={id}
                          className="h-auto max-w-full whitespace-normal text-left"
                          size="sm"
                          variant="ghost"
                          onClick={() => {
                            setSelected(id)
                            setTab('review')
                          }}
                        >
                          {c.dataset_name} · {outcomeLabels[c.outcome]}
                        </Button>
                      )
                    )
                  })}
                </div>
                <Button
                  className="h-auto max-w-full whitespace-normal"
                  size="sm"
                  onClick={() => setTab('validation')}
                >
                  Yeni ağların ölçümlerini göster
                </Button>
                <Notice tone="warning" title="Sunumda sınırları da gösterin">
                  Bulunan, kaçırılan ve yanlış işaretlenen örnekler birlikte sunulur. Gerçek yerel model
                  yanıtı, uzman doğruluğu onayı değildir.
                </Notice>
              </section>
            )}
          </Card>
          <details className="rounded-lg border border-line bg-surface p-4">
            <summary className="cursor-pointer text-sm font-bold">
              Yeni dış kaynak araştırması ve kapsam sınırları
            </summary>
            <ul className="mt-3 space-y-2 text-xs text-muted">
              {data.limitations.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ul>
            {data.additional_sources.map((s) => (
              <p className="mt-3 text-xs" key={s.url}>
                <a href={s.url} target="_blank" rel="noreferrer" className="text-brass underline">
                  {s.name}
                </a>{' '}
                · {s.decision}
              </p>
            ))}
          </details>
        </div>
      )}
    </Page>
  )
}
