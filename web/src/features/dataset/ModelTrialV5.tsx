import { useQuery } from '@tanstack/react-query'
import { libraryApi } from '@/lib/api/library'
import { saveJson } from '@/lib/download'
import { fmt } from '@/lib/format'
import { Badge, Card, Notice } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { modelName, percent, sourceKinds } from './performanceView'

export function ModelTrialV5() {
  const query = useQuery({
    queryKey: ['model-trial-v5'],
    queryFn: ({ signal }) => libraryApi.modelTrialV5(signal),
    retry: 0,
  })
  if (query.isPending) return null
  if (query.isError)
    return (
      <Notice tone="warning" title="V5 model deneyi kanıtı açılamadı">
        Güncel V5 karşılaştırması şu anda doğrulanamadı.
      </Notice>
    )
  const data = query.data
  const improved = data.datasets.filter(
    (d) => Number(d.evaluation.f1) > Number(d.baseline.f1) + 1e-10,
  ).length
  const realCount = data.datasets.filter((d) => d.source_kind === 'real_public').length
  return (
    <Card
      id="model-deneyi-v5"
      role="region"
      aria-label="Güncel V5 model portföyü ve gerçek veri sonuçları"
      className="scroll-mt-24 space-y-4 overflow-hidden p-4 sm:p-6"
    >
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="eyebrow">Güncel V5 portföyü · 7 etiketli kaynak ({realCount} gerçek)</p>
          <h2 className="mt-2 text-lg font-bold text-ink">
            GBDT portföyü ve gerçek ödeme verileri karşılaştırması
          </h2>
        </div>
        <Button size="sm" variant="ghost" onClick={() => saveJson(data, 'model-gelistirme-v5.json')}>
          V5 kanıtını indir
        </Button>
      </header>
      <p className="text-sm leading-relaxed text-ink-2">
        LightGBM, XGBoost, HistGradientBoosting, Extra Trees ve karmadan oluşan V5 portföyü; beş mevcut ERP/ihale
        kaynağına ek olarak iki gerçek ödeme kaynağında (ULB/Worldline kart ve IEEE-CIS e-ticaret) kronolojik ve
        sızıntısız olarak ölçüldü.
      </p>
      <div className="flex flex-wrap gap-4 text-sm">
        <span>
          <strong>{improved} / {data.datasets.length}</strong> kaynakta F1 taban modeli geçti
        </span>
        <span>
          Ortak %80 hedefi:{' '}
          <strong>
            {data.datasets.filter((d) => d.evaluation.target_precision_recall_80_met).length} /{' '}
            {data.datasets.length}
          </strong>
        </span>
      </div>
      <Notice tone="info" title="Ölçüm kapsamı ve akademik sınır">
        Bu tablo sabitlenmiş eğitim/doğrulama ayrımından çıkan dondurulmuş değerlendirme sonuçlarıdır; bağımsız
        kör kurum testi veya hukuk/anlam doğruluğu yerine geçmez.
      </Notice>
      <div className="overflow-x-auto" tabIndex={0}>
        <table
          className="w-full min-w-[920px] text-left text-xs"
          aria-label="V5 model ve gerçek veri değerlendirme tablosu"
        >
          <thead>
            <tr className="border-b border-line text-muted">
              <th className="py-3 pr-3">Kaynak / seçilen model</th>
              <th>Taban F1 (IF)</th>
              <th>V5 F1</th>
              <th>Kesinlik</th>
              <th>Yakalama</th>
              <th>AP</th>
              <th>TP / FP / FN / TN</th>
            </tr>
          </thead>
          <tbody>
            {data.datasets.map((d) => (
              <tr key={d.dataset_id} className="border-b border-line">
                <th className="max-w-72 py-4 pr-3 font-normal">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-bold text-ink">{d.source_name}</span>
                    <Badge tone={d.source_kind === 'real_public' ? 'good' : 'neutral'}>
                      {sourceKinds[d.source_kind] ?? d.source_kind}
                    </Badge>
                  </div>
                  <span className="mt-1 block text-muted">{modelName(d.selected_model)}</span>
                </th>
                <td className="tnum px-2 text-muted">{percent(d.baseline.f1)}</td>
                <td className="tnum px-2 font-bold text-ink">{percent(d.evaluation.f1)}</td>
                <td className="tnum px-2">{percent(d.evaluation.precision)}</td>
                <td className="tnum px-2">{percent(d.evaluation.recall)}</td>
                <td className="tnum px-2">{percent(d.evaluation.average_precision)}</td>
                <td className="tnum whitespace-nowrap px-2 text-muted">
                  {fmt.num(d.evaluation.tp)} / {fmt.num(d.evaluation.fp)} / {fmt.num(d.evaluation.fn)} /{' '}
                  {fmt.num(d.evaluation.tn)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  )
}
