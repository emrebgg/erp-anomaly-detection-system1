import { modelSelected } from '@/lib/generation'
import { GenerationSummary } from '@/components/generation-summary'
import { Badge } from '@/components/ui/badge'
import { LegalReferenceView } from '@/components/procurement-legal-sources'
import { REASONING_STATES, type LegalReasoning, type ReasoningEntry } from '@/lib/procurement-reasoning'
import type { Finding, ReviewResult } from '@/lib/procurement-legal'

export function ReasoningSummary({ entry }: { entry: ReasoningEntry }) {
  return <div className="rounded-lg border bg-muted/20 p-4 text-sm" data-testid="legal-reasoning-summary"><p className="font-semibold">{REASONING_STATES[entry.state]}</p><p className="mt-2 leading-relaxed text-muted-foreground">{entry.unmapped_reason || 'Mevzuat sekmesinde olgu, hüküm, koşullu değerlendirme ve eksik unsurlar birlikte gösterilir. Kesin hukuki sonuç belirlenmedi.'}</p></div>
}

export function ProcurementReasoning({ dossier, entry, finding, result }: { dossier: LegalReasoning; entry: ReasoningEntry; finding: Finding; result: ReviewResult }) {
  const llm = modelSelected(dossier, entry) && entry.selection
  const chosen = entry.selection
  return <div className="space-y-5" data-testid="legal-reasoning-dossier">
    <div className="space-y-2"><h3 className="font-semibold">Mevzuata dayalı gerekçelendirme</h3><Badge variant="outline">{REASONING_STATES[entry.state]}</Badge><p className="text-xs leading-6 text-muted-foreground">Olgu hesapları, resmî hüküm metni ve eksik koşullar ayrıdır. Bu değerlendirme kesin aykırılık veya uygunluk kararı değildir.</p></div>
    <GenerationSummary value={dossier} /><div className="rounded-lg bg-muted/30 p-4 text-sm"><p className="font-medium">{llm ? 'Yerel model dayanak ve belge önceliği seçti' : dossier.generation ? 'Bu bulgu hesaplanan olgu ve kaynaklarla hazırlandı' : dossier.mode === 'fallback' ? 'Model seçimi kabul edilmedi; kanıta bağlı gerekçe gösteriliyor' : dossier.mode === 'no_eligible_basis' ? 'Uygun mevzuat dayanağı olmadığı için model çağrılmadı' : 'Model çağrılmadan hazırlanan gerekçe'}</p><p className="mt-2 text-xs leading-6 text-muted-foreground">Model yalnız doğrulanan seçeneklerden dayanak, belge sorusu ve alternatif açıklama seçebilir. Yeni hüküm, olgu veya kesin hukuki sonuç ekleyemez. Seçim denetimi, hukuki doğruluk doğrulaması değildir.</p>{llm && chosen && <p className="mt-2 text-xs">{chosen.stance === 'abstain' ? 'Model değerlendirmede çekimser kaldı; eksik unsurlar korunuyor.' : 'Modelin önceliklendirdiği dayanaklar aşağıda işaretli.'}</p>}</div>
    {entry.unmapped_reason && <p className="rounded-lg border border-dashed p-4 text-sm leading-7">{entry.unmapped_reason}</p>}
    {entry.arguments.map(argument => {
      const source = result.sources.find(s => s.id === argument.source_id)
      const reference = finding.legal_references.find(r => r.source_id === argument.source_id)
      return <section key={argument.id} className="space-y-4 rounded-xl border p-4 sm:p-5"><div className="flex flex-wrap items-start justify-between gap-2"><h4 className="max-w-2xl text-sm font-semibold leading-6">{argument.law} · m. {argument.article}</h4><Badge variant="outline">{REASONING_STATES[argument.state]}</Badge></div>{llm && chosen?.argument_ids.includes(argument.id) && <p className="text-xs font-medium text-teal-800 dark:text-teal-300">Yerel modelin önceliklendirdiği dayanak</p>}<dl className="space-y-4 text-sm leading-7"><div><dt className="font-semibold">Hükmün koşulu · kaynak özeti</dt><dd className="mt-1 text-muted-foreground">{argument.norm_paraphrase}</dd></div><div><dt className="font-semibold">Bu bulguyla neden ilgili?</dt><dd className="mt-1 text-muted-foreground">{argument.rule_connection}</dd></div><div><dt className="font-semibold">Koşullu uygulama ve sınır</dt><dd className="mt-1">{argument.conditional_application}</dd></div></dl><p className="border-t pt-3 text-xs leading-6 text-muted-foreground">{argument.mapping_limit}</p>{source && reference && <details className="border-t pt-3"><summary className="cursor-pointer text-sm font-medium">Resmî metin, tarih ve kapsam dayanağı</summary><div className="mt-4"><LegalReferenceView source={source} reference={reference} /></div></details>}</section>
    })}
    <section className="space-y-3"><h4 className="text-sm font-semibold">Sonucu değiştirebilecek eksik unsurlar</h4><ul className="list-disc space-y-2 pl-5 text-sm leading-7 text-muted-foreground">{entry.questions.map(q => <li key={q.id}>{q.text}{llm && chosen?.question_ids.includes(q.id) && <span className="ml-2 text-xs font-medium text-teal-800 dark:text-teal-300">Model önceliği</span>}</li>)}</ul></section>
    <section className="space-y-3"><h4 className="text-sm font-semibold">Aykırılık yorumunu değiştirebilecek açıklamalar</h4><ul className="list-disc space-y-2 pl-5 text-sm leading-7 text-muted-foreground">{entry.counterpoints.map(c => <li key={c.id}>{c.text}{llm && chosen?.counterpoint_ids.includes(c.id) && <span className="ml-2 text-xs font-medium text-teal-800 dark:text-teal-300">Model önceliği</span>}</li>)}</ul></section>
  </div>
}
