import { Check, CircleHelp, FileText, Scale } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { LegalReferenceView } from '@/components/procurement-legal-sources'
import { cn } from '@/lib/utils'
import { EvidenceRecords } from '@/components/procurement-records'
import type { Finding, ReviewResult, ReviewStatus } from '@/lib/procurement-legal'
import { isLegalReasoning } from '@/lib/procurement-reasoning'
import { ProcurementReasoning, ReasoningSummary } from '@/components/procurement-reasoning'

const REVIEW_STATUS: Record<ReviewStatus, string> = { review_candidate: 'İnceleme adayı', insufficient_evidence: 'Kanıt eksik', no_signal: 'İşaret yok' }
export function ReviewStatusBadge({ status }: { status: ReviewStatus }) {
  return <Badge variant="outline" className={cn('font-medium', status === 'review_candidate' && 'border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200', status === 'no_signal' && 'border-teal-200 bg-teal-50 text-teal-900 dark:border-teal-800 dark:bg-teal-950 dark:text-teal-200')}>{REVIEW_STATUS[status]}</Badge>
}

export function ProcurementFinding({ finding, result }: { finding: Finding; result: ReviewResult }) {
  const facts = result.facts.filter(f => finding.fact_ids.includes(f.id))
  const evidenceIds = new Set(facts.flatMap(f => f.evidence_ids))
  const records = result.evidence.filter(r => evidenceIds.has(r.id))
  const claim = result.explanation.claims.find(c => c.finding_id === finding.id)
  const rawDossier = (result as ReviewResult & { legal_reasoning?: unknown }).legal_reasoning
  const dossier = isLegalReasoning(rawDossier, result) ? rawDossier : undefined
  const reasoning = dossier?.entries.find(e => e.finding_id === finding.id)
  return <article className="min-w-0 rounded-xl border bg-card" data-testid="procurement-finding">
    <div className="space-y-3 p-5 sm:p-6"><div className="flex flex-wrap items-start justify-between gap-2"><h2 className="text-lg font-semibold tracking-tight">{finding.title}</h2><ReviewStatusBadge status={finding.status} /></div><p className="text-sm leading-relaxed text-muted-foreground">{finding.observation}</p></div>
    <Tabs defaultValue="assessment" className="gap-0">
      <TabsList variant="line" aria-label="Bulgu ayrıntısı" className="mx-3 mb-0 grid h-10 w-auto grid-cols-3 gap-0 sm:mx-6 sm:flex sm:w-fit sm:gap-1"><TabsTrigger value="assessment" className="gap-1 px-1 text-xs sm:gap-1.5 sm:px-1.5 sm:text-sm"><Check aria-hidden />Değerlendirme</TabsTrigger><TabsTrigger value="records" className="gap-1 px-1 text-xs sm:gap-1.5 sm:px-1.5 sm:text-sm"><FileText aria-hidden />Kayıtlar <span className="text-xs">({records.length})</span></TabsTrigger><TabsTrigger value="law" className="gap-1 px-1 text-xs sm:gap-1.5 sm:px-1.5 sm:text-sm"><Scale aria-hidden />Mevzuat</TabsTrigger></TabsList>
      <TabsContent value="assessment" className="space-y-5 border-t p-5 sm:p-6">
        {reasoning && <ReasoningSummary entry={reasoning} />}
        <dl className="divide-y rounded-lg border bg-muted/15">{facts.map(f => <div key={f.id} className="flex flex-wrap justify-between gap-2 px-4 py-3 text-sm"><dt className="text-muted-foreground">{f.label}</dt><dd className="break-all font-semibold tabular-nums">{f.value}</dd></div>)}</dl>
        {result.explanation.mode === 'llm_draft' && claim && <div className="rounded-lg bg-teal-50/70 p-4 dark:bg-teal-950/30"><h3 className="mb-2 text-xs font-semibold text-teal-800 dark:text-teal-200">Yapay zekâ açıklama taslağı · uzman incelemesi gerekir</h3><p className="text-sm leading-relaxed">{claim.statement}</p></div>}
        {finding.threshold_pattern && <p className="rounded-lg bg-muted/40 p-4 text-sm leading-relaxed">{finding.threshold_pattern.status === 'compared' ? (finding.threshold_pattern.each_at_or_below && finding.threshold_pattern.combined_above ? 'Alımlar tek tek aynı limitin altında; toplamları limiti aşıyor. İhtiyaçların bağımsızlığı ve bölünme amacı ayrıca incelenmeli.' : 'Tek tek limitin altında, toplamda limitin üstünde olma örüntüsü bulunmadı. Tarih yakınlığı bölünme amacını tek başına göstermez.') : finding.threshold_pattern.reason}</p>}
        <div><h3 className="mb-2 flex items-center gap-2 text-sm font-semibold"><CircleHelp className="size-4 text-muted-foreground" aria-hidden />Kontrol edilmesi gerekenler</h3><ul className="list-disc space-y-2 pl-5 text-sm leading-relaxed text-muted-foreground">{finding.missing_information.map(t => <li key={t}>{t}</li>)}</ul></div>
        <details className="border-t pt-3"><summary className="cursor-pointer text-sm font-medium">Başka bir açıklaması olabilir mi?</summary><ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-relaxed text-muted-foreground">{finding.alternative_explanations.map(t => <li key={t}>{t}</li>)}</ul></details>
      </TabsContent>
      <TabsContent value="records" className="space-y-3 border-t p-5 sm:p-6"><p className="text-sm text-muted-foreground">Yalnız bu bulguyla ilişkilendirilen kayıtlar gösteriliyor; ilişki, tek başına doğrulama değildir.</p><EvidenceRecords records={records} /></TabsContent>
      <TabsContent value="law" className="space-y-4 border-t p-5 sm:p-6">{rawDossier && !dossier ? <p role="alert" className="rounded-lg border p-4 text-sm">Gerekçelendirme bağlantıları doğrulanamadı. Kayıtları yeniden inceleyin.</p> : dossier && reasoning ? <ProcurementReasoning dossier={dossier} entry={reasoning} finding={finding} result={result} /> : <><p className="text-xs leading-relaxed text-muted-foreground">İlgili düzenleme, doğrulanan hüküm ve kurum kapsamı birlikte gösterilir. Kaynak eşleşmesi kesin ihlal kararı değildir.</p>{finding.legal_references.length ? finding.legal_references.map(ref => {
        const source = result.sources.find(s => s.id === ref.source_id)
        return source ? <LegalReferenceView key={ref.source_id} source={source} reference={ref} /> : null
      }) : <div className="rounded-lg border border-dashed p-5 text-sm leading-relaxed text-muted-foreground">Bu bulgu için yeterli mevzuat dayanağı belirlenmedi. Önce asıl belgeyi ve kurum/işlem kapsamını doğrulayın.</div>}</>}</TabsContent>
    </Tabs>
  </article>
}
