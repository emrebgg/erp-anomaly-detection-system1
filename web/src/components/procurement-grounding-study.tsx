import { Download } from 'lucide-react'
import type { ApiState } from '@/hooks/use-api'
import { isGroundingStudy } from '@/lib/procurement-grounding'
import { Badge } from '@/components/ui/badge'

export function ProcurementGroundingStudy({ state }: { state: ApiState<unknown> }) {
  const data = !state.loading && !state.error && isGroundingStudy(state.data) ? state.data : undefined
  return <section className="rounded-xl border p-5 sm:p-6" aria-labelledby="grounding-study-title" data-testid="grounding-study">
    <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 id="grounding-study-title" className="text-base font-semibold">Ölçü ve belge bilgisi açıklamayı değiştiriyor mu?</h2><p className="mt-2 max-w-3xl text-xs leading-relaxed text-muted-foreground">Aynı yeni sentetik vakalarda, eski olgu paketiyle zenginleştirilmiş paket karşılaştırılır. Ayrı bir kolda model yalnız izinli sunumu seçer.</p></div><Badge variant="outline">Sentetik · Uzman puanı yok</Badge></div>
    {!data ? <p className="mt-4 text-sm text-muted-foreground">{state.loading ? 'Açıklama deneyi doğrulanıyor…' : 'Deney dosyaları bu sürümde doğrulanamadı.'}</p> : <div className="mt-5 space-y-4">
      {data.archived === true ? <p role="note" className="rounded-lg border p-3 text-sm">Arşiv deneyi; kayıtlı eski motor ve kaynaklarla yeniden doğrulandı. Yeni 5018 dayanağının veya güncel motorun hukuki doğruluğunu ölçmez.</p> : null}
      <div className="grid gap-3 sm:grid-cols-3">{[[data.cases, 'Farklı sentetik girdi'], [data.actual_attempts, 'Benzersiz model çağrısı'], [data.deduplicated_reuses, 'Aynı isteğin tekrar kullanımı']].map(([n, label]) => <div key={label} className="rounded-lg bg-muted/50 p-4"><p className="text-2xl font-semibold tabular-nums">{n}</p><p className="mt-1 text-xs text-muted-foreground">{label}</p></div>)}</div>
      <div className="overflow-x-auto"><table className="w-full min-w-[530px] text-left text-sm"><thead><tr className="border-b text-xs text-muted-foreground"><th className="py-2 pr-4">Görev</th><th className="py-2 pr-4">Benzersiz çağrı</th><th className="py-2">Kendi sözleşmesini geçen</th></tr></thead><tbody>{([['schema_base', 'Mevcut paket · serbest metin'], ['schema_typed', 'Ölçü ve belge ekli · serbest metin'], ['bounded', 'Yalnız kanıt atomu ve sunum seçimi']] as const).map(([key, title]) => <tr key={key} className="border-b"><td className="py-3 pr-4">{title}</td><td className="py-3 pr-4 tabular-nums">{data.arms[key].unique_requests}</td><td className="py-3 tabular-nums">{data.arms[key].contract_pass_unique} / {data.arms[key].unique_requests}</td></tr>)}</tbody></table></div>
      <p className="text-xs leading-relaxed text-muted-foreground">İlk iki satır aynı metin görevi ve doğrulayıcıyla karşılaştırılır. Son satır farklı, daha sınırlı bir görevdir; oranlar ortak anlam veya hukuk doğruluğu ölçüsü değildir. Bulgusuz {data.no_call_cases} vaka/kol için çağrı yapılmadı. Tekrarlanan istek yeni gözlem sayılmadı.</p>
      <p className="text-xs leading-relaxed text-muted-foreground">Model çağrılmadan aynı içerik sınırı korunabiliyor: {data.typed_template.claims} açıklamanın {data.typed_template.typed_supported_claims} tanesinde tanımlı ölçü/belge ilişkisi var; {data.typed_template.unclassified_claims} tanesinde ilk hesaplanan gözlem aktarılıyor. Sunum seçiminin insan okunabilirliğine katkısı ölçülmedi.</p>
      <a href="/api/procurement-grounding/study/report" className="inline-flex items-center gap-2 text-sm underline underline-offset-4 print:hidden"><Download className="size-4" />Kanıta bağlı açıklama deneyini indir</a>
    </div>}
  </section>
}
