import { modelSelected, type GenerationEntry, type GenerationValue } from '@/lib/generation'

export function GenerationSummary({ value }: { value: GenerationValue }) {
  const g = value.generation
  if (!g) return null
  const reasons = new Map<string, number>()
  const labels: Record<string, string> = { time_limit: 'Model için ayrılan çalışma süresine ulaşıldı.', request_limit: 'Bu incelemedeki model isteği sınırına ulaşıldı.', provider_unavailable: 'Yerel modele erişilemedi.', model_changed: 'İnceleme sırasında model sürümü değişti.', entry_payload_limit: 'Bulgunun içeriği modelin veri sınırını aştı.' }
  for (const batch of g.batches) if (batch.status !== 'selected') {
    const reason = labels[batch.failure_code || ''] || 'Model seçimi doğrulanamadı.'
    reasons.set(reason, (reasons.get(reason) || 0) + batch.finding_ids.length)
  }
  return <div className="rounded-lg border bg-muted/20 p-3 text-sm leading-7" data-testid="generation-summary"><p>
    <strong>{g.model_findings} / {g.eligible_findings}</strong> uygun bulguda yerel model seçimi alındı.
    {g.template_findings > 0 && <> {g.template_findings} bulgunun gerekçesi hesaplanan olgu ve kaynaklarla hazırlandı.</>}
  </p>{reasons.size > 0 && <details className="mt-2 text-xs"><summary className="cursor-pointer font-medium">Model olmadan hazırlanan bulgular</summary><ul className="mt-2 list-disc pl-5">{[...reasons].map(([reason, count]) => <li key={reason}>{count} bulgu: {reason}</li>)}</ul></details>}</div>
}

export function GenerationOrigin({ value, entry }: { value: GenerationValue; entry: GenerationEntry }) {
  if (!value.generation) return null
  const role = value.llm_role === 'follow_up_selection_only' ? 'belge önceliği' : 'dayanak/belge seçimi'
  return <p className="text-xs leading-6 text-muted-foreground">{modelSelected(value, entry)
    ? `Bu bulguda yerel modelin ${role} kullanıldı.`
    : 'Bu bulgu hesaplanan olgu ve kaynaklarla hazırlandı.'}</p>
}
