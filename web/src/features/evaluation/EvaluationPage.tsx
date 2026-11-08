import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router'
import { toast } from 'sonner'
import { get as idbGet, set as idbSet, del as idbDel } from 'idb-keyval'
import { ClipboardCheck, Download, GitCompare, FileUp, Database, X, Plus, ShieldAlert, Search } from 'lucide-react'
import { DOMAINS, GRADES, SIGNALS, assessmentTexts, availability, inspectPacket, packetJson, progress, readPacket, type Assessment, type Packet } from '@/lib/reviewPacket'
import { findingStatus } from '@/lib/labels'
import { saveText } from '@/lib/download'
import { fmt } from '@/lib/format'
import { cn } from '@/lib/cn'
import { usePrefs } from '@/stores/prefs'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Badge, Card, CardHeader, EmptyState, Field, Input, NativeSelect, Notice, Textarea } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { Dialog, Sheet } from '@/components/ui/overlay'

const KEY = 'masa.eval.current'

function ChipPicker({ label, options, value, onChange }: { label: string; options: { id: string; label: string }[]; value: string[]; onChange: (v: string[]) => void }) {
  const [open, setOpen] = useState(false)
  const [q, setQ] = useState('')
  const filtered = options.filter((o) => !q || o.label.toLocaleLowerCase('tr-TR').includes(q.toLocaleLowerCase('tr-TR'))).slice(0, 80)
  return (
    <div>
      <p className="mb-1.5 text-[0.8125rem] font-semibold text-ink-2">{label}</p>
      <div className="flex flex-wrap items-center gap-1.5">
        {value.map((v) => (
          <span key={v} className="inline-flex items-center gap-1 rounded-full bg-brass-soft px-2 py-0.5 text-xs font-medium text-brass-strong">
            {options.find((o) => o.id === v)?.label ?? v}
            <button onClick={() => onChange(value.filter((x) => x !== v))} aria-label="Kaldır"><X className="size-3" /></button>
          </span>
        ))}
        <Button size="sm" variant="ghost" icon={<Plus />} onClick={() => setOpen(true)}>Seç</Button>
      </div>
      <Dialog open={open} onOpenChange={setOpen} title={label} size="md">
        <div className="relative mb-3">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ara…" className="pl-9" autoFocus />
        </div>
        <ul className="max-h-96 divide-y divide-line overflow-y-auto rounded-md border border-line">
          {filtered.map((o) => (
            <li key={o.id}>
              <label className="flex cursor-pointer items-center gap-3 px-3 py-2 text-sm hover:bg-surface-2">
                <input type="checkbox" className="size-4 accent-[var(--brass)]" checked={value.includes(o.id)} onChange={(e) => onChange(e.target.checked ? [...value, o.id] : value.filter((x) => x !== o.id))} />
                <span className="min-w-0 truncate">{o.label}</span>
              </label>
            </li>
          ))}
        </ul>
      </Dialog>
    </div>
  )
}

function ListInput({ label, value, onChange, max }: { label: string; value: string[]; onChange: (v: string[]) => void; max: number }) {
  const [t, setT] = useState('')
  return (
    <div>
      <p className="mb-1.5 text-[0.8125rem] font-semibold text-ink-2">{label}</p>
      <ul className="mb-2 space-y-1">
        {value.map((v, i) => (
          <li key={i} className="flex items-center gap-2 rounded bg-surface-2 px-2 py-1 text-xs">
            <span className="flex-1">{v}</span>
            <button onClick={() => onChange(value.filter((_, j) => j !== i))} aria-label="Kaldır"><X className="size-3" /></button>
          </li>
        ))}
      </ul>
      <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (t.trim()) { onChange([...value, t.trim().slice(0, max)].slice(0, 20)); setT('') } }}>
        <Input value={t} onChange={(e) => setT(e.target.value)} className="h-9" placeholder="Ekleyip Enter’a basın" />
        <Button size="sm" type="submit" icon={<Plus />}>Ekle</Button>
      </form>
    </div>
  )
}

function AssessmentForm({ p, id, a, onChange, title, subtitle, auto }: { p: Packet; id: string; a: Assessment; onChange: (a: Assessment) => void; title: string; subtitle?: string; auto?: string }) {
  const av = availability(p, id)
  const set = (k: keyof Assessment, v: unknown) => onChange({ ...a, [k]: v })
  const sig = Object.entries(SIGNALS)
  const grade = (enabled: boolean) => (enabled ? Object.entries(GRADES).filter(([k]) => k !== 'not_available') : Object.entries(GRADES).filter(([k]) => k === 'not_assessed' || k === 'not_available'))
  const records = p.evidence.records.map((r) => ({ id: r.id, label: `${r.table} · ${r.original_id}` }))
  const sources = p.evidence.reference_materials.map((m) => ({ id: m.id, label: m.title }))
  const filled = a.operational_signal && a.legal_relevance && a.notes?.trim()
  return (
    <Card id={`t-${id}`} className="scroll-mt-24">
      <CardHeader
        eyebrow={id === 'case' ? 'Genel' : DOMAINS[id.split(':')[0]] ?? 'Bulgu'}
        title={title}
        description={subtitle}
        actions={filled ? <Badge tone="good" dot>Dolduruldu</Badge> : <Badge dot>Eksik</Badge>}
      />
      <div className="space-y-5 p-5">
        {auto && <details className="rounded-md border-l-2 border-brass bg-surface-2/60 px-3 py-2 text-sm text-ink-2"><summary className="cursor-pointer font-semibold">Otomatik bulgu, dayanaklar ve model metni</summary><p className="mt-3 whitespace-pre-wrap break-words leading-relaxed">{auto}</p></details>}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="İşlem işareti" htmlFor={`${id}-op`} hint="Kayıtlar, işlemin incelemeye değer olduğunu destekliyor mu?">
            <NativeSelect id={`${id}-op`} value={a.operational_signal ?? ''} placeholder="Seçin…" onChange={(v) => set('operational_signal', v || null)} options={sig} />
          </Field>
          <Field label="Mevzuat ilişkisi" htmlFor={`${id}-lg`}>
            <NativeSelect id={`${id}-lg`} value={a.legal_relevance ?? ''} placeholder="Seçin…" onChange={(v) => set('legal_relevance', v || null)} options={sig} />
          </Field>
          <Field label="Otomatik gerekçe" htmlFor={`${id}-ge`}>
            <NativeSelect id={`${id}-ge`} value={a.grounded_explanation ?? ''} placeholder="Seçin…" onChange={(v) => set('grounded_explanation', v || null)} options={grade(av.explanation)} />
          </Field>
          <Field label="Model seçimi" htmlFor={`${id}-ms`}>
            <NativeSelect id={`${id}-ms`} value={a.model_selection ?? ''} placeholder="Seçin…" onChange={(v) => set('model_selection', v || null)} options={grade(av.model)} />
          </Field>
          {'model_draft' in a && (
            <Field label="Model taslağı" htmlFor={`${id}-md`}>
              <NativeSelect id={`${id}-md`} value={a.model_draft ?? ''} placeholder="Seçin…" onChange={(v) => set('model_draft', v || null)} options={grade(true)} />
            </Field>
          )}
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <ChipPicker label="Dayanak kayıtlar" options={records} value={a.record_ids} onChange={(v) => set('record_ids', v)} />
          <ChipPicker label="Mevzuat kaynakları" options={sources} value={a.source_ids} onChange={(v) => set('source_ids', v)} />
          <ListInput label="Eksik bilgiler" value={a.missing_information} onChange={(v) => set('missing_information', v)} max={400} />
          <ListInput label="Dış kaynaklar" value={a.external_references} onChange={(v) => set('external_references', v)} max={500} />
        </div>
        <Field label="Gerekçe" htmlFor={`${id}-notes`}>
          <Textarea id={`${id}-notes`} value={a.notes ?? ''} maxLength={4000} onChange={(e) => set('notes', e.target.value || null)} />
        </Field>
      </div>
    </Card>
  )
}

export default function EvaluationPage() {
  const actor = usePrefs((s) => s.actor)
  const [p, setP] = useState<Packet | null>(null)
  const [verified, setVerified] = useState(true)
  const [name, setName] = useState('')
  const [recordsOpen, setRecordsOpen] = useState(false)
  const [over, setOver] = useState(false)

  useEffect(() => {
    let live = true
    idbGet(KEY).then(async (v: any) => {
      if (v?.packet) {
        const restored = await inspectPacket(v.packet)
        if (!live) return
        setP(restored.packet)
        setVerified(restored.verified)
        setName(v.name)
      }
    }).catch(() => { idbDel(KEY) })
    return () => { live = false }
  }, [])
  useEffect(() => {
    if (!p) return
    const t = setTimeout(() => idbSet(KEY, { packet: p, verified, name }).catch(() => {}), 600)
    return () => clearTimeout(t)
  }, [p, verified, name])

  const open = async (f?: File | null) => {
    if (!f) return
    try {
      const r = await readPacket(f)
      if (!r.packet.review.reviewer.name && actor) r.packet.review.reviewer.name = actor
      setP(r.packet)
      setVerified(r.verified)
      setName(f.name)
      toast.success('Değerlendirme dosyası açıldı', { description: r.verified ? 'Bütünlük denetimi geçti.' : 'Bütünlük doğrulanamadı.' })
    } catch (e) {
      toast.error('Dosya açılamadı', { description: (e as Error).message })
    }
  }

  const prog = p ? progress(p) : null
  const autoText = useMemo(() => p ? assessmentTexts(p) : new Map<string, string>(), [p])

  const download = (draft: boolean) => {
    if (!p) return
    try {
      saveText(packetJson(p), `insan-gorusu-${p.evidence.case_reference.saved_case_id.slice(0, 8)}${draft ? '-taslak' : ''}.json`, 'application/json')
      toast.success(draft ? 'Taslak görüş indirildi' : 'Görüş dosyası indirildi')
    } catch (e) {
      toast.error('İndirilemedi', { description: (e as Error).message })
    }
  }

  return (
    <Page>
      <PageHeader
        eyebrow={<><ClipboardCheck className="size-3.5 text-brass" /> Kaynaklar ve destek</>}
        title="İnsan değerlendirmesi"
        lead="Kayıtlı bir incelemeden hazırlanan değerlendirme dosyasını açın, her bölümü puanlayın ve görüş dosyanızı indirin. Dosya bu tarayıcıda işlenir; sunucuya gönderilmez."
        actions={
          <>
            <Button asChild icon={<GitCompare />}>
              <Link to="/degerlendirme/karsilastir"><GitCompare /> İki görüşü karşılaştır</Link>
            </Button>
            {p && (
              <Button variant="ghost" onClick={() => { setP(null); idbDel(KEY) }} icon={<X />}>Dosyayı kapat</Button>
            )}
          </>
        }
      />

      {!p ? (
        <Card
          onDragOver={(e) => { e.preventDefault(); setOver(true) }}
          onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); open(e.dataTransfer.files?.[0]) }}
          className={cn('transition-colors', over && 'border-brass bg-brass-soft/40')}
        >
          <EmptyState
            icon={<FileUp />}
            title="Değerlendirme dosyasını açın"
            description="Kayıtlı dosyalar → bir inceleme → “İnsan değerlendirmesi için dosya hazırla” ile oluşturulan JSON dosyası (en fazla 8 MiB). Sürükleyip bırakabilirsiniz."
            action={
              <label>
                <input type="file" accept=".json" className="sr-only" onChange={(e) => open(e.target.files?.[0])} />
                <span className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-md bg-ink px-4 text-sm font-semibold text-bg dark:bg-brass dark:text-brass-ink"><FileUp className="size-4" /> Dosya seç</span>
              </label>
            }
          />
        </Card>
      ) : (
        <div className="grid gap-6 xl:grid-cols-[1fr_20rem]">
          <div className="min-w-0 space-y-6">
            {!verified && (
              <Notice tone="warning" title="Bütünlük doğrulanamadı">
                <ShieldAlert className="hidden" />Dosyadaki kayıtlar veya sonuçlar hazırlandıktan sonra değişmiş olabilir. Görüşünüzü bu bilgiyle birlikte değerlendirin.
              </Notice>
            )}
            <Card className="p-5">
              <p className="eyebrow mb-3">Değerlendiren</p>
              <div className="grid gap-4 sm:grid-cols-3">
                <Field label="Ad soyad" htmlFor="rv-name"><Input id="rv-name" value={p.review.reviewer.name ?? ''} maxLength={120} onChange={(e) => setP({ ...p, review: { ...p.review, reviewer: { ...p.review.reviewer, name: e.target.value || null } } })} /></Field>
                <Field label="Görev / uzmanlık" htmlFor="rv-q"><Input id="rv-q" value={p.review.reviewer.qualification ?? ''} maxLength={400} onChange={(e) => setP({ ...p, review: { ...p.review, reviewer: { ...p.review.reviewer, qualification: e.target.value || null } } })} /></Field>
                <Field label="Değerlendirme tarihi" htmlFor="rv-d"><Input id="rv-d" type="date" max={fmt.today()} value={p.review.reviewer.reviewed_on ?? ''} onChange={(e) => setP({ ...p, review: { ...p.review, reviewer: { ...p.review.reviewer, reviewed_on: e.target.value || null } } })} /></Field>
              </div>
            </Card>
            <AssessmentForm p={p} id="case" a={p.review.case_assessment} title="İncelemenin bütünü" subtitle={p.mode === 'records_only' ? 'Yalnız kayıtlar ve kaynaklar · otomatik sonuçlar gizli' : 'Otomatik sonuç dahil'} onChange={(a) => setP({ ...p, review: { ...p.review, case_assessment: a } })} />
            {p.review.findings.map((f, i) => {
              const t = p.analysis?.targets.find((x) => x.id === f.target_id)
              return (
                <AssessmentForm
                  key={f.target_id}
                  p={p}
                  id={f.target_id!}
                  a={f}
                  title={t?.title ?? f.target_id!}
                  subtitle={`${t ? (findingStatus[t.status]?.label ?? t.status) : ''} · ${f.target_id}`}
                  auto={autoText.get(f.target_id!)}
                  onChange={(a) => {
                    const findings = p.review.findings.slice()
                    findings[i] = a
                    setP({ ...p, review: { ...p.review, findings } })
                  }}
                />
              )
            })}
          </div>
          <aside className="space-y-4 xl:sticky xl:top-24 xl:self-start">
            <Card className="p-5">
              <p className="eyebrow">İlerleme</p>
              <p className="tnum mt-2 text-3xl font-bold text-ink">{prog!.completed} / {prog!.total}</p>
              <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-surface-2">
                <div className="h-full rounded-full bg-brass transition-[width] duration-500" style={{ width: `${(prog!.completed / prog!.total) * 100}%` }} />
              </div>
              <p className="mt-2 text-xs text-muted">Tamamlanmış sayılması için ad, görev ve tarih ile her bölümde işlem işareti, mevzuat ilişkisi ve gerekçe gerekir.</p>
              <div className="mt-4 space-y-2">
                <Button variant="primary" className="w-full" icon={<Download />} onClick={() => download(!prog!.complete)}>
                  {prog!.complete ? 'Görüş dosyasını indir' : 'Taslak olarak indir'}
                </Button>
                <Button variant="ghost" className="w-full" icon={<Database />} onClick={() => setRecordsOpen(true)}>Kayıtları görüntüle ({p.evidence.records.length})</Button>
              </div>
              <p className="mt-3 truncate text-[0.6875rem] text-muted">{name} · notlar bu tarayıcıda saklanır</p>
            </Card>
            <Card className="p-3">
              <p className="eyebrow px-2 pb-2">Bölümler</p>
              <ul className="max-h-[50vh] overflow-y-auto text-sm">
                {[{ id: 'case', title: 'İncelemenin bütünü', a: p.review.case_assessment }, ...p.review.findings.map((f) => ({ id: f.target_id!, title: p.analysis?.targets.find((t) => t.id === f.target_id)?.title ?? f.target_id!, a: f }))].map((s) => (
                  <li key={s.id}>
                    <a href={`#t-${s.id}`} className="flex items-center gap-2 rounded px-2 py-1.5 text-ink-2 hover:bg-surface-2">
                      <span className={cn('size-1.5 shrink-0 rounded-full', s.a.operational_signal && s.a.legal_relevance && s.a.notes?.trim() ? 'bg-good' : 'bg-line-strong')} />
                      <span className="truncate">{s.title}</span>
                    </a>
                  </li>
                ))}
              </ul>
            </Card>
          </aside>
        </div>
      )}

      <Sheet open={recordsOpen} onOpenChange={setRecordsOpen} title="Paketteki kayıtlar" width="max-w-3xl">
        <div className="space-y-2">
          {p?.evidence.records.map((r) => (
            <details key={r.id} className="rounded-md border border-line px-3 py-2 text-sm">
              <summary className="cursor-pointer font-semibold text-ink">{DOMAINS[r.domain] ?? r.domain} · {r.table} · <span className="font-mono">{r.original_id}</span></summary>
              <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-xs">
                {Object.entries(r.fields).filter(([, v]) => v !== null && v !== '').map(([k, v]) => (
                  <div key={k} className="contents"><dt className="font-mono text-muted">{k}</dt><dd className="break-all">{String(v)}</dd></div>
                ))}
              </dl>
            </details>
          ))}
        </div>
      </Sheet>
    </Page>
  )
}
