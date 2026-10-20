import { Loadable } from '@/components/primitives'
import { useApi } from '@/hooks/use-api'
import { formatInteger } from '@/lib/format'

type Report = { version: string; date: string; finrca: { source: string; case_splits: Record<string, number> }; european_cartels: { source: string; raw_rows_before_publisher_filters: number; labeled_rows_before_publisher_filters: number; unlabeled_rows: number; cartel_groups: number; model_trained: boolean; unlabeled_are_negatives: boolean } }

export function DatasetReadiness() {
  const request = useApi<Report>('/api/research/dataset-readiness')
  const bad = request.data && (request.data.version !== 'dataset_readiness_20261020' || request.data.european_cartels?.model_trained !== false || request.data.european_cartels?.unlabeled_are_negatives !== false)
  return <details className="rounded-lg border p-4">
    <summary className="cursor-pointer text-sm font-medium">Yeni veri kaynakları · kullanılabilirlik kontrolü</summary>
    <Loadable state={{ ...request, data: request.error || bad ? undefined : request.data, error: bad ? new Error('Veri kaynağı denetimi beklenen kapsamla uyuşmuyor.') : request.error }}>{data => <div className="mt-4 space-y-3 text-sm">
      <p>20 Ekim 2026’da dosyalar açılarak kontrol edildi. Aşağıdaki sayılar model başarısı değildir.</p>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="rounded-lg border p-3"><strong>FinRCA · sentetik, etiketli</strong><p className="mt-2">2.250 vaka; fatura, sipariş, onay, ödeme, muhasebe ve banka kayıtları. 15 mutabakat hatası ve geçerli istisnalar. Kontrollü karşılaştırma aşağıda.</p><a className="mt-2 inline-block underline" href={data.finrca.source} target="_blank" rel="noreferrer">Kaynak ve MIT lisansı</a></div>
        <div className="rounded-lg border p-3"><strong>Avrupa satın alma kayıtları · gerçek</strong><p className="mt-2">{formatInteger(data.european_cartels.raw_rows_before_publisher_filters)} ham kayıt; {formatInteger(data.european_cartels.labeled_rows_before_publisher_filters)} etiketli satır, {data.european_cartels.cartel_groups} kartel grubu. Etiket, kartel üyesi şirketin kartel dönemi / sonrası ayrımıdır.</p><p className="mt-2">{formatInteger(data.european_cartels.unlabeled_rows)} etiketsiz satır normal kabul edilmez. Yerel dosya doğrulandı; bu kaynakta henüz model eğitilmedi, precision/recall sonucu yok.</p><a className="mt-2 inline-block underline" href={data.european_cartels.source} target="_blank" rel="noreferrer">Yayıncı veri kaydı · CC-BY-NC-3.0</a></div>
      </div>
      <p className="text-muted-foreground">Gerçek satın alma kaynağında sonraki adım, yayıncının filtrelerini, geçmiş göstergelerini ve grup ayırmasını yeniden kurmak. BPS gibi etiketsiz satın alma verileri için uzman etiketi olmadan gerçek precision/recall hesaplanamaz.</p>
    </div>}</Loadable>
  </details>
}
