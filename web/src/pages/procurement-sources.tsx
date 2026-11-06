import { ExternalLink, Search } from 'lucide-react'
import { useState } from 'react'
import { PageHeader } from '@/components/layout/app-shell'
import { Loadable } from '@/components/primitives'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { useApi } from '@/hooks/use-api'
import { PROCUREMENT_VERSION, type Source, type SourceVerification } from '@/lib/procurement-legal'
import { ProcurementProcessSources } from '@/components/procurement-process-sources'
import { RagSourceSearch } from '@/components/rag-source-search'

type Catalog = { version: string; sources: Source[]; verification: SourceVerification; legal_validation: false }
export function ProcurementSourcesPage({ localMode = false }: { localMode?: boolean }) {
  const state = useApi<Catalog>('/api/procurement-legal/catalog')
  const [search, setSearch] = useState('')
  const valid = state.data && state.data.version === PROCUREMENT_VERSION && state.data.legal_validation === false
    && state.data.verification && Array.isArray(state.data.verification.documents) && state.data.verification.total_documents === state.data.verification.documents.length
    && state.data.verification.verified_documents === state.data.verification.documents.filter(d => d.verified === true).length
    && Array.isArray(state.data.sources) && state.data.sources.every(s => s && typeof s.id === 'string' && typeof s.law === 'string' && typeof s.summary === 'string' && typeof s.verification_scope === 'string' && typeof s.mapping_limit === 'string' && typeof s.edition === 'string' && /^https:\/\/[^/]+\.gov\.tr\//.test(s.url) && ['verified', 'failed'].includes(s.source_integrity) && typeof s.temporal_validation === 'boolean'
      && (!s.temporal_validation || (s.source_integrity === 'verified' && typeof s.document_sha256 === 'string' && /^[a-f0-9]{64}$/.test(s.document_sha256) && Array.isArray(s.source_excerpts) && s.source_excerpts.length > 0 && s.source_excerpts.every(e => e.verified === true))))
  const checked = { ...state, data: valid && !state.error ? state.data : undefined, error: state.error ?? (state.data && !valid ? new Error('Mevzuat kaynakları doğrulanamadı.') : undefined) }
  return <div className="mx-auto w-full max-w-5xl space-y-6"><PageHeader title="Mevzuat kütüphanesi" description="İncelemede kullanılan resmî kaynaklar ve doğrulanan hükümlerin kapsamı." /><Loadable state={checked} rows={5}>{data => <>
    <div className="flex flex-wrap items-center justify-between gap-4"><p className="text-sm text-muted-foreground">{data.verification.verified_documents}/{data.verification.total_documents} dosya doğrulandı · kaynak kontrolü {data.verification.checked_on}</p><div className="relative w-full sm:w-72"><Search className="absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden /><Input aria-label="Mevzuatta ara" value={search} onChange={e => setSearch(e.target.value)} placeholder="Kanun veya konu ara" className="pl-9" /></div></div>
    <RagSourceSearch registry={data.verification.registry_sha256} sources={data.sources} />
    <p className="rounded-lg bg-muted/40 p-4 text-sm leading-relaxed text-muted-foreground">Doğrulama yalnız belirtilen hükümleri kapsar. Kurumun kapsamı ve somut işlem belgeleri, her incelemede ayrıca değerlendirilir.</p>
    <div className="divide-y rounded-xl border bg-card">{data.sources.filter(s => `${s.law} ${s.article} ${s.title}`.toLocaleLowerCase('tr-TR').includes(search.toLocaleLowerCase('tr-TR'))).map(s => <details key={s.id} className="group p-5"><summary className="flex cursor-pointer list-none flex-wrap items-start justify-between gap-3"><div className="min-w-0 flex-1"><h2 className="text-sm font-semibold">{s.title}</h2><p className="mt-1 text-xs leading-relaxed text-muted-foreground">{s.law} · {s.article}</p></div><Badge variant="outline">{s.source_integrity !== 'verified' ? 'Dosya doğrulanamadı' : s.effective_to && !s.effective_from ? 'Kaldırılan hüküm' : s.temporal_validation ? 'Seçili hüküm doğrulandı' : 'Tarih zinciri bekliyor'}</Badge></summary><div className="mt-4 max-w-3xl space-y-4 text-sm leading-relaxed"><p>{s.summary}</p><div className="space-y-2 border-l-2 border-teal-700 pl-4 text-muted-foreground"><p>{s.verification_scope}</p><p>{s.mapping_limit}</p></div><p className="text-xs text-muted-foreground">{s.edition}</p><a href={s.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 font-medium underline underline-offset-4">Resmî belgeyi aç<ExternalLink className="size-3.5" aria-hidden /></a></div></details>)}</div>
  </>}</Loadable>{localMode && <ProcurementProcessSources search={search} />}</div>
}
