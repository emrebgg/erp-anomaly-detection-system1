import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { toast } from 'sonner'
import { BookOpen, Search, ExternalLink, ShieldCheck, Download, FileDown, FileText, Library, ChevronDown, TriangleAlert } from 'lucide-react'
import { useCatalog } from '@/lib/queries'
import { endpoints, type ModuleId } from '@/lib/api/endpoints'
import { errorMessage } from '@/lib/api/client'
import type { RetrieveResult, SourceCard } from '@/lib/api/types'
import { eligibility, institutionType, scope as scopeLabel, temporal } from '@/lib/labels'
import { fmt } from '@/lib/format'
import { cn } from '@/lib/cn'
import { saveBlob, saveJson } from '@/lib/download'
import { defaultContext } from '@/stores/workspace'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Badge, Card, CardHeader, EmptyState, Field, Input, NativeSelect, Notice, Skeleton } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/overlay'

const OPERATIONS: Record<string, string> = {
  procurement: 'Satın alma (genel)',
  invoice: 'Fatura',
  payment: 'Ödeme',
  goods_tender: 'İhale ile mal alımı',
  direct_22d: 'Doğrudan temin · 22/d',
  direct_22f: 'Doğrudan temin · 22/f',
  unknown: 'Bilinmiyor',
}

function SourceRow({ s }: { s: SourceCard }) {
  const [open, setOpen] = useState(false)
  const ok = s.source_integrity === 'verified'
  return (
    <li className="px-5 py-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-semibold text-ink">
            {s.law} <span className="text-brass">· m.{s.article}</span>
          </p>
          <p className="mt-0.5 text-sm text-ink-2">{s.title}</p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <Badge tone={ok ? 'good' : 'warning'} dot>{ok ? 'Bütünlük doğrulandı' : 'Doğrulanamadı'}</Badge>
            {s.verified_through && <Badge>Son doğrulama {fmt.date(String(s.verified_through))}</Badge>}
            {s.effective_from && <Badge>Yürürlük {fmt.date(s.effective_from)}{s.effective_to ? ` – ${fmt.date(s.effective_to)}` : ''}</Badge>}
            {s.scope && <Badge>{String(s.scope)}</Badge>}
          </div>
        </div>
        <div className="flex items-center gap-1">
          {s.url && (
            <Button asChild size="sm" variant="ghost">
              <a href={s.url} target="_blank" rel="noreferrer noopener"><ExternalLink /> Resmî belgeyi aç</a>
            </Button>
          )}
          <Button size="icon-sm" variant="ghost" aria-label="Ayrıntı" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
            <ChevronDown className={cn('transition-transform', open && 'rotate-180')} />
          </Button>
        </div>
      </div>
      {open && (
        <div className="mt-3 space-y-2 rounded-md bg-surface-2/60 p-3 text-sm leading-relaxed text-ink-2 animate-fade">
          {s.summary && <p>{s.summary}</p>}
          {s.mapping_limit && <p className="text-xs text-muted"><strong className="text-ink-2">Eşleme sınırı:</strong> {s.mapping_limit}</p>}
          {s.edition && <p className="text-xs text-muted"><strong className="text-ink-2">Nüsha:</strong> {String(s.edition)}</p>}
          {s.authority && <p className="text-xs text-muted"><strong className="text-ink-2">Kurum:</strong> {String(s.authority)}</p>}
        </div>
      )}
    </li>
  )
}

function ModuleSource({ m, title }: { m: ModuleId; title: string }) {
  const q = useQuery({ queryKey: ['module-source', m], queryFn: () => endpoints.module.source(m), staleTime: Infinity, retry: 0 })
  if (q.isLoading) return <Skeleton className="h-24" />
  if (q.isError) return <Notice tone="warning" title={title}>Kaynak bilgisi alınamadı.</Notice>
  const s = q.data ?? {}
  const docs = s.documents && typeof s.documents === 'object' ? Object.values(s.documents as Record<string, { url?: string; file?: string }>) : []
  return (
    <Card>
      <CardHeader eyebrow={title} title={<>{s.law ?? '—'} <span className="text-brass">{s.article ? `· m.${s.article}` : ''}</span></>} description={s.temporal_basis} />
      <div className="flex flex-wrap items-center gap-2 px-5 py-3">
        {s.verified_through && <Badge tone="good" dot>Son doğrulama {fmt.date(String(s.verified_through))}</Badge>}
        {s.effective_from && <Badge>Yürürlük {fmt.date(String(s.effective_from))}</Badge>}
        {docs.slice(0, 4).map((d, i) =>
          d.url ? (
            <a key={i} href={d.url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 text-xs font-semibold text-brass hover:underline">
              <ExternalLink className="size-3" /> {d.file ?? 'Belge'}
            </a>
          ) : null,
        )}
      </div>
    </Card>
  )
}

export default function LegislationPage() {
  const [params, setParams] = useSearchParams()
  const catalog = useCatalog()
  const [filter, setFilter] = useState('')
  const [law, setLaw] = useState('')
  const [tab, setTab] = useState(params.get('q') ? 'search' : 'library')
  const [form, setForm] = useState({
    query: params.get('q') ?? '',
    operation: 'procurement',
    transaction_date: fmt.today(),
    ...(() => {
      const c = defaultContext()
      return { institution_type: c.institution_type, procurement_scope: c.procurement_scope, budget_scope: c.budget_scope, country: c.country }
    })(),
    limit: 3,
  })
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<RetrieveResult | null>(null)

  const sources = catalog.data?.sources ?? []
  const laws = useMemo(() => [...new Set(sources.map((s) => s.law))], [sources])
  const shown = sources.filter((s) => (!law || s.law === law) && (!filter || `${s.law} ${s.article} ${s.title} ${s.summary ?? ''}`.toLocaleLowerCase('tr-TR').includes(filter.toLocaleLowerCase('tr-TR'))))
  const verifiedDocs = ((catalog.data?.verification as any)?.documents ?? []) as { verified: boolean }[]

  const search = async () => {
    if (form.query.trim().length < 3) return toast('En az 3 karakter yazın')
    setBusy(true)
    try {
      const c = defaultContext()
      const r = await endpoints.retrieve({
        query: form.query.trim(),
        context: { ...c, institution_type: form.institution_type, procurement_scope: form.procurement_scope, budget_scope: form.budget_scope, country: form.country, audit_date: form.transaction_date },
        transaction_date: form.transaction_date,
        operation: form.operation,
        limit: form.limit,
      })
      setResult(r)
      setParams(new URLSearchParams({ q: form.query.trim() }), { replace: true })
    } catch (e) {
      toast.error('Arama yapılamadı', { description: errorMessage(e) })
    } finally {
      setBusy(false)
    }
  }
  useEffect(() => {
    if (params.get('q') && !result) search()
  }, [])

  const exportSearch = async (format: 'pdf' | 'docx') => {
    if (!result) return
    const t = toast.loading('Belge hazırlanıyor…')
    try {
      if (format === 'docx') {
        const d = await import('docx')
        const kids = [
          new d.Paragraph({ text: 'Mevzuat araması', heading: d.HeadingLevel.HEADING_1 }),
          new d.Paragraph({ children: [new d.TextRun({ text: `“${form.query}” · ${OPERATIONS[form.operation]} · ${fmt.dateLong(form.transaction_date)}`, color: '8A6A35' })] }),
          ...result.matches.flatMap((m) => [
            new d.Paragraph({ text: `${m.law} m.${m.article}`, heading: d.HeadingLevel.HEADING_2 }),
            new d.Paragraph({ children: [new d.TextRun({ text: m.title, bold: true })] }),
            ...m.excerpts.map((x) => new d.Paragraph({ children: [new d.TextRun({ text: x.text, italics: true })], indent: { left: 360 } })),
            ...(m.url ? [new d.Paragraph({ children: [new d.TextRun({ text: m.url, color: '8A6A35', size: 16 })] })] : []),
          ]),
        ]
        saveBlob(await d.Packer.toBlob(new d.Document({ sections: [{ children: kids }] })), `mevzuat-arama-${fmt.today()}.docx`)
      } else {
        const { buildSearchPdf } = await import('./searchPdf')
        saveBlob(await buildSearchPdf(form.query, OPERATIONS[form.operation], form.transaction_date, result), `mevzuat-arama-${fmt.today()}.pdf`)
      }
      toast.success('Belge indirildi', { id: t })
    } catch (e) {
      toast.error('Belge üretilemedi', { id: t, description: (e as Error).message })
    }
  }

  return (
    <Page wide>
      <PageHeader
        eyebrow={<><BookOpen className="size-3.5 text-brass" /> Kaynaklar ve destek</>}
        title="Mevzuat kaynakları"
        lead="Kontrollerin dayandığı resmî metinler, yürürlük aralıkları ve son doğrulama tarihleri. İşleme uygun hükümleri arayıp kaynak kaydıyla birlikte indirin."
        actions={
          verifiedDocs.length > 0 && (
            <Badge tone={verifiedDocs.every((d) => d.verified) ? 'good' : 'warning'} dot className="h-8 px-3 text-sm">
              <ShieldCheck className="size-3.5" /> {verifiedDocs.filter((d) => d.verified).length} / {verifiedDocs.length} belge doğrulandı
            </Badge>
          )
        }
      />
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="mb-6">
          <TabsTrigger value="library" count={sources.length}>Mevzuat kütüphanesi</TabsTrigger>
          <TabsTrigger value="search">Mevzuatta ara</TabsTrigger>
          <TabsTrigger value="modules">İnceleme alanı kaynakları</TabsTrigger>
        </TabsList>

        <TabsContent value="library">
          <div className="mb-4 flex flex-wrap gap-3">
            <div className="relative min-w-64 flex-1 sm:max-w-sm">
              <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
              <Input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Kanun, madde veya konu…" className="pl-9" aria-label="Kaynaklarda ara" />
            </div>
            <NativeSelect value={law} onChange={setLaw} options={[['', 'Tüm kaynaklar'], ...laws.map((l) => [l, l] as [string, string])]} className="max-w-full sm:w-auto sm:max-w-sm" aria-label="Kaynak türü" />
          </div>
          <Card className="overflow-hidden">
            {catalog.isLoading ? (
              <div className="space-y-3 p-5">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-16" />)}</div>
            ) : catalog.isError ? (
              <EmptyState icon={<TriangleAlert />} title="Mevzuat dosyaları doğrulanamadı" description={errorMessage(catalog.error)} />
            ) : (
              <ul className="divide-y divide-line">{shown.map((s) => <SourceRow key={s.id} s={s} />)}</ul>
            )}
          </Card>
        </TabsContent>

        <TabsContent value="search">
          <div className="grid gap-6 xl:grid-cols-[24rem_1fr]">
            <Card className="h-fit p-5">
              <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); search() }}>
                <Field label="Konu" htmlFor="rq" hint="ör. doğrudan temin fiyat araştırması, kabul olmadan ödeme">
                  <Input id="rq" value={form.query} onChange={(e) => setForm({ ...form, query: e.target.value })} minLength={3} maxLength={2000} autoFocus />
                </Field>
                <div className="grid grid-cols-2 gap-3">
                  <Field label="İşlem türü" htmlFor="rop"><NativeSelect id="rop" value={form.operation} onChange={(v) => setForm({ ...form, operation: v })} options={OPERATIONS} /></Field>
                  <Field label="İşlem tarihi" htmlFor="rdt"><Input id="rdt" type="date" value={form.transaction_date} onChange={(e) => setForm({ ...form, transaction_date: e.target.value })} /></Field>
                  <Field label="Kurum türü" htmlFor="rin"><NativeSelect id="rin" value={form.institution_type} onChange={(v) => setForm({ ...form, institution_type: v as any })} options={institutionType} /></Field>
                  <Field label="4734 kapsamı" htmlFor="rsc"><NativeSelect id="rsc" value={form.procurement_scope} onChange={(v) => setForm({ ...form, procurement_scope: v as any })} options={scopeLabel} /></Field>
                  <Field label="5018 kapsamı" htmlFor="rbs"><NativeSelect id="rbs" value={form.budget_scope} onChange={(v) => setForm({ ...form, budget_scope: v as any })} options={scopeLabel} /></Field>
                  <Field label="Sonuç sayısı" htmlFor="rlm"><NativeSelect id="rlm" value={String(form.limit)} onChange={(v) => setForm({ ...form, limit: Number(v) })} options={[['1', '1'], ['2', '2'], ['3', '3'], ['4', '4'], ['5', '5']]} /></Field>
                </div>
                <Button type="submit" variant="primary" className="w-full" icon={<Search />} loading={busy}>İşleme uygun kaynakları getir</Button>
              </form>
            </Card>
            <div className="min-w-0 space-y-4">
              {!result ? (
                <Card><EmptyState icon={<Library />} title="Arama yapın" description="Sonuçlar, işlem tarihine ve kurum kapsamına göre uygunluk açıklamasıyla listelenir. Yerel model kullanılmaz." /></Card>
              ) : (
                <>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <p className="text-sm text-muted">
                      {result.status === 'abstained' ? 'Uygun kaynak bulunamadı; arama çekimser kaldı.' : `${result.matches.length} uygun kaynak`}
                      {result.excluded?.length ? ` · ${result.excluded.length} kaynak kapsam/tarih nedeniyle dışarıda` : ''}
                    </p>
                    <div className="flex gap-2">
                      <Button size="sm" icon={<FileDown />} onClick={() => exportSearch('pdf')}>PDF</Button>
                      <Button size="sm" icon={<FileText />} onClick={() => exportSearch('docx')}>Word</Button>
                      <Button size="sm" variant="ghost" icon={<Download />} onClick={() => saveJson({ request: form, result }, 'mevzuat-kaynak-arama.json')}>Arama ve kaynak kaydını indir</Button>
                    </div>
                  </div>
                  {result.matches.map((m, i) => (
                    <Card key={m.source_id} className="animate-rise" style={{ animationDelay: `${i * 50}ms` }}>
                      <CardHeader
                        eyebrow={`Eşleşme ${i + 1} · skor ${m.score.toFixed(2)}`}
                        title={<>{m.law} <span className="text-brass">· m.{m.article}</span></>}
                        description={m.title}
                        actions={m.url && <Button asChild size="sm" variant="ghost"><a href={m.url} target="_blank" rel="noreferrer noopener"><ExternalLink /> Resmî metin</a></Button>}
                      />
                      <div className="space-y-3 px-5 py-4">
                        <div className="flex flex-wrap gap-1.5">
                          {m.applicability && <Badge tone={temporal[m.applicability.temporal_status]?.tone}>{temporal[m.applicability.temporal_status]?.label}</Badge>}
                          {m.applicability && <Badge>{eligibility[m.applicability.eligibility]}</Badge>}
                          {m.matched_terms?.slice(0, 6).map((t) => <Badge key={t} tone="brass">{t}</Badge>)}
                        </div>
                        {m.excerpts.map((x) => (
                          <blockquote key={x.id} className="border-l-2 border-brass/60 pl-4 text-sm italic leading-relaxed text-ink-2">{x.text}</blockquote>
                        ))}
                        {m.mapping_limit && <p className="text-xs text-muted"><strong>Eşleme sınırı:</strong> {m.mapping_limit}</p>}
                      </div>
                    </Card>
                  ))}
                </>
              )}
            </div>
          </div>
        </TabsContent>

        <TabsContent value="modules">
          <div className="grid gap-4 lg:grid-cols-2">
            <ModuleSource m="tender" title="İhale süreci" />
            <ModuleSource m="contract" title="Sözleşme uygulaması" />
            <ModuleSource m="payment" title="Banka / ERP mutabakatı" />
            <ModuleSource m="budget" title="Yıllık alım sınırı" />
          </div>
        </TabsContent>
      </Tabs>
    </Page>
  )
}
