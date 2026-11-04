import { Section } from '@/components/primitives'
import { useApi } from '@/hooks/use-api'
import { PROCUREMENT_VERSION } from '@/lib/procurement-legal'

type Report = { version: string; kind: string; cases: number; archived?: boolean; current_version?: string; current_compatible?: boolean; expert_validated: false; independent_holdout: false; real_hospital_performance: false; legal_validation: false; operational_controls: { checks: number; passed: number }; legal_reference_policy: { checks: number; passed: number }; llm_reasoning: { measured: false; legal_accuracy: null } }
const counts = (v: Report['operational_controls']) => v && Number.isInteger(v.checks) && Number.isInteger(v.passed) && v.passed >= 0 && v.passed <= v.checks

export function ProcurementEvaluation() {
  const state = useApi<Report>('/api/procurement-legal/evaluation')
  const r = state.data
  const valid = r && (r.version === PROCUREMENT_VERSION || r.version === 'procurement_legal_v4' && r.archived === true && r.current_compatible === false && r.current_version === PROCUREMENT_VERSION) && r.kind === 'developer_synthetic_regression'
    && r.expert_validated === false && r.independent_holdout === false && r.real_hospital_performance === false
    && r.legal_validation === false && r.llm_reasoning?.measured === false && r.llm_reasoning.legal_accuracy === null
    && counts(r.operational_controls) && counts(r.legal_reference_policy)
  return <Section title="Sabit senaryo değerlendirmesi" description="Geliştiricinin hazırladığı sentetik karşılaştırmalar; gerçek hastane başarı oranı değildir.">
    {state.loading ? <p className="text-sm text-muted-foreground">Sürümle eşleşen değerlendirme kaydı yükleniyor…</p> : state.error || !valid ? <p className="text-sm text-muted-foreground">Bu sürüm için doğrulanmış değerlendirme raporu gösterilemiyor.</p> : <>
      {r.archived === true ? <p role="note" className="mb-3 rounded-md border p-3 text-sm">Arşiv motoru v4 değerlendirmesi. Bu sayılar yeni v5 motorunun veya güncellenen 5018 dayanağının başarısı değildir.</p> : null}
      <div className="grid gap-3 sm:grid-cols-3" data-testid="procurement-evaluation"><p className="rounded-md border p-3 text-sm"><strong className="block text-lg">{r.cases}</strong>Sabit satın alma senaryosu</p><p className="rounded-md border p-3 text-sm"><strong className="block text-lg">{r.operational_controls.passed}/{r.operational_controls.checks}</strong>Beklenen kontrol sonucu</p><p className="rounded-md border p-3 text-sm"><strong className="block text-lg">{r.legal_reference_policy.passed}/{r.legal_reference_policy.checks}</strong>Kaynak, tarih ve kapsam kontrolü</p></div>
      <p className="mt-3 text-xs leading-relaxed text-muted-foreground">Bu set geliştirme sırasında kullanıldı; bağımsız sınama değildir. LLM gerekçelerinin hukuki doğruluğu henüz uzmanlarca puanlanmadı. Mevcut anomali modelinin performans raporları ayrı tutulur.</p>
    </>}
  </Section>
}
