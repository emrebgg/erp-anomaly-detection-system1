import { useQuery } from '@tanstack/react-query'
import { libraryApi } from '@/lib/api/library'
import { saveJson } from '@/lib/download'
import { fmt } from '@/lib/format'
import { Card, Notice } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { modelName, percent, sourceKinds } from './performanceView'

const method = (key: string) => modelName(key.split('/')[1])
export function ModelTrial() {
  const query = useQuery({
    queryKey: ['model-trial-v4'],
    queryFn: ({ signal }) => libraryApi.modelTrial(signal),
    retry: 0,
  })
  if (query.isPending) return null
  if (query.isError)
    return (
      <Notice tone="warning" title="Model deneyi kanıtı açılamadı">
        Geliştirme karşılaştırması şu anda doğrulanamadı. Aktif çalışma sonuçları yukarıdadır.
      </Notice>
    )
  const data = query.data
  const improved = data.datasets.filter(
    (d) => Number(d.evaluation.expanded.f1) > Number(d.evaluation.baseline.f1) + 1e-10,
  ).length
  const regressed = data.datasets.filter(
    (d) => Number(d.evaluation.expanded.f1) < Number(d.evaluation.baseline.f1) - 1e-10,
  ).length
  return (
    <Card
      id="model-deneyi"
      role="region"
      aria-label="Yeni modellerin geliştirme deneyi"
      className="scroll-mt-24 space-y-4 overflow-hidden p-4 sm:p-6"
    >
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="eyebrow">Ayrı geliştirme deneyi · V4</p>
          <h2 className="mt-2 text-lg font-bold text-ink">Yeni modeller daha iyi sonuç verdi mi?</h2>
        </div>
        <Button size="sm" variant="ghost" onClick={() => saveJson(data, 'model-gelistirme-v4.json')}>
          Deney kanıtını indir
        </Button>
      </header>
      <p className="text-sm leading-relaxed text-ink-2">
        Beş kaynakta sınıf ağırlığı ve model kapasitesi karşılaştırıldı. Mevcut dört modele altı sabit aday
        eklendi. Model ve eşik doğrulamada seçildi; bütün seçimler dondurulduktan sonra ayrı değerlendirme
        açıldı.
      </p>
      <div className="flex flex-wrap gap-4 text-sm">
        <span>
          <strong>{improved}</strong> kaynakta F1 yükseldi
        </span>
        <span>
          <strong>{regressed}</strong> kaynakta F1 geriledi
        </span>
        <span>
          <strong>{data.datasets.length - improved - regressed}</strong> kaynakta aynı kaldı
        </span>
        <span>
          Deneyde ortak %80:{' '}
          <strong>
            {data.datasets.filter((d) => d.evaluation.expanded.target_precision_recall_80_met).length} /{' '}
            {data.datasets.length}
          </strong>
        </span>
      </div>
      <Notice tone="info" title="Deney sonucu; aktif model değişmedi">
        Bu kaynakların önceki değerlendirmeleri geliştirmede görüldü. Karşılaştırma yeni bağımsız kör test
        değildir. Farklı kaynaklar tek başarı oranına toplanmaz; her iyileşme ve gerileme ayrı görünür.
      </Notice>
      <p className="text-xs text-muted">
        Bu bölüm sürümle gelen kaydedilmiş deney kanıtıdır. Kaynak girdisi bu kurulumda bulunmasa da önceki
        deneyin sonucu görülebilir; burada yeni eğitim başlatılmaz.
      </p>
      <div className="overflow-x-auto" tabIndex={0}>
        <table
          className="w-full min-w-[850px] text-left text-xs"
          aria-label="Model geliştirme değerlendirme karşılaştırması"
        >
          <thead>
            <tr className="border-b border-line text-muted">
              <th className="py-3 pr-3">Kaynak / seçilen aday</th>
              <th>Önceki F1</th>
              <th>Deney F1</th>
              <th>Önceki kesinlik</th>
              <th>Deney kesinlik</th>
              <th>Önceki yakalama</th>
              <th>Deney yakalama</th>
            </tr>
          </thead>
          <tbody>
            {data.datasets.map((d) => (
              <tr key={d.dataset_id} className="border-b border-line">
                <th className="max-w-64 py-4 pr-3 font-normal">
                  <span className="font-bold text-ink">{d.source_name}</span>
                  <span className="mt-1 block text-muted">{sourceKinds[d.source_kind] ?? d.source_kind}</span>
                  <span className="mt-1 block text-muted">{method(d.selected.expanded)}</span>
                </th>
                {[
                  d.evaluation.baseline.f1,
                  d.evaluation.expanded.f1,
                  d.evaluation.baseline.precision,
                  d.evaluation.expanded.precision,
                  d.evaluation.baseline.recall,
                  d.evaluation.expanded.recall,
                ].map((n, i) => (
                  <td key={i} className="tnum px-2">
                    {percent(n)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <details className="rounded-lg border border-line p-3">
        <summary className="cursor-pointer text-xs font-bold">
          Her kaynağın adayları, desteği ve hata sayıları
        </summary>
        <div className="mt-4 space-y-5">
          {data.datasets.map((d) => (
            <section key={d.dataset_id} className="space-y-2">
              <h3 className="text-sm font-bold">{d.source_name}</h3>
              <p className="text-xs text-muted">
                Önceki: {method(d.selected.baseline)} · Deney: {method(d.selected.expanded)}.{' '}
                {fmt.num(d.evaluation.expanded.labeled_scored_cases)} etiketli değerlendirme,{' '}
                {d.partition_group_counts.evaluation} grup. {fmt.num(d.evaluation.expanded.positive_support)}{' '}
                hedef / {fmt.num(d.evaluation.expanded.negative_support)} normal.
              </p>
              {(d.evaluation.expanded.positive_support! < 20 || d.partition_group_counts.evaluation < 5) && (
                <p className="text-xs font-semibold text-warning">
                  Sınıf veya bağımsız grup desteği sınırlı; yüksek oran güçlü genelleme kanıtı değildir.
                </p>
              )}
              <p className="text-xs">
                Deney TP: {fmt.num(d.evaluation.expanded.tp)} · FP: {fmt.num(d.evaluation.expanded.fp)} · FN:{' '}
                {fmt.num(d.evaluation.expanded.fn)} · TN: {fmt.num(d.evaluation.expanded.tn)}. Genel doğruluk{' '}
                {percent(d.evaluation.expanded.accuracy)}; dengeli doğruluk{' '}
                {percent(d.evaluation.expanded.balanced_accuracy)}.
              </p>
              <p className="text-xs text-muted">
                Aşağıdaki aday oranları seçimde kullanılan doğrulama bölümüdür; ayrı değerlendirme sonuçları
                değildir.
              </p>
              <div className="overflow-x-auto" tabIndex={0}>
                <table
                  className="w-full min-w-[650px] text-left text-xs"
                  aria-label={`${d.source_name} deney doğrulama adayları`}
                >
                  <thead>
                    <tr className="text-muted">
                      <th className="py-2">Aday / referans</th>
                      <th>Kesinlik</th>
                      <th>Yakalama</th>
                      <th>F1</th>
                      <th>Sıralama</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(d.candidates).map(([key, c]) => (
                      <tr key={key} className="border-t border-line">
                        <th className="py-2 pr-2 font-normal">
                          {method(key)}
                          {key === d.selected.expanded ? ' · Seçildi' : ''}
                          <span className="block text-muted">
                            {key.startsWith('group_oof_v3/') ? 'Grup dışı referans' : 'Öğrenme içi referans'}
                          </span>
                        </th>
                        {[c.precision, c.recall, c.f1, c.average_precision].map((n, i) => (
                          <td key={i} className="tnum px-2">
                            {percent(n)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          ))}
        </div>
      </details>
      <p className="break-all text-xs text-muted">Dondurulmuş seçim özeti: {data.frozen_selection_sha256}</p>
    </Card>
  )
}
