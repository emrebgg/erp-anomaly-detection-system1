import { useEffect, useMemo, useState } from 'react'
import { toast } from 'sonner'
import { get as idbGet, set as idbSet, del as idbDel } from 'idb-keyval'
import { GitCompare, FileUp, Download, FileSpreadsheet, ShieldAlert } from 'lucide-react'
import { inspectPacket, readPacket, type Packet } from '@/lib/reviewPacket'
import { ASSESSMENT_FIELDS as FIELDS, comparePackets } from '@/lib/reviewComparison'
import { saveJson } from '@/lib/download'
import { fmt } from '@/lib/format'
import { cn } from '@/lib/cn'
import { toCsv } from '@/lib/tsv'
import { saveText } from '@/lib/download'
import { Page, PageHeader } from '@/components/shell/PageSkeleton'
import { Card, EmptyState, Notice, Stat } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'
import { Segmented } from '@/components/ui/overlay'

const KEY = 'masa.compare.current'
type Filter = 'all' | 'diff' | 'missing' | 'basis'

function Slot({ label, p, onFile }: { label: string; p: { packet: Packet; verified: boolean; name: string } | null; onFile: (f: File) => void }) {
  return (
    <Card className="p-5">
      <p className="eyebrow">{label}</p>
      {p ? (
        <div className="mt-2">
          <p className="font-semibold text-ink">{p.packet.review.reviewer.name ?? 'Adsız değerlendirici'}</p>
          <p className="text-xs text-muted">{p.packet.review.reviewer.qualification ?? '—'} · {p.packet.review.reviewer.reviewed_on ? fmt.date(p.packet.review.reviewer.reviewed_on) : 'tarih yok'}</p>
          <p className="mt-1 truncate text-[0.6875rem] text-muted">{p.name}{!p.verified && ' · bütünlük doğrulanmadı'}</p>
        </div>
      ) : (
        <p className="mt-2 text-sm text-muted">Görüş dosyası seçilmedi.</p>
      )}
      <label className="mt-4 inline-flex">
        <input type="file" accept=".json" className="sr-only" onChange={(e) => e.target.files?.[0] && onFile(e.target.files[0])} />
        <span className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-md border border-line-strong bg-surface px-3 text-sm font-semibold hover:bg-surface-2"><FileUp className="size-4" /> {p ? 'Değiştir' : 'Dosya seç'}</span>
      </label>
    </Card>
  )
}

export default function ComparisonPage() {
  const [a, setA] = useState<{ packet: Packet; verified: boolean; name: string } | null>(null)
  const [b, setB] = useState<{ packet: Packet; verified: boolean; name: string } | null>(null)
  const [filter, setFilter] = useState<Filter>('all')

  useEffect(() => {
    let live = true
    idbGet(KEY).then(async (v: any) => {
      if (!v) return
      const restore = async (slot: any) => slot?.packet ? { ...await inspectPacket(slot.packet), name: slot.name } : null
      const [first, second] = await Promise.all([restore(v.a), restore(v.b)])
      if (live) { setA(first); setB(second) }
    }).catch(() => { idbDel(KEY) })
    return () => { live = false }
  }, [])
  useEffect(() => { if (a || b) idbSet(KEY, { a, b }).catch(() => {}) }, [a, b])

  const load = (set: typeof setA) => async (f: File) => {
    try {
      const r = await readPacket(f)
      set({ ...r, name: f.name })
    } catch (e) {
      toast.error('Dosya açılamadı', { description: (e as Error).message })
    }
  }

  const { sameCase, sameMode, rows, agreement } = useMemo(() => comparePackets(a?.packet, b?.packet, !!a?.verified, !!b?.verified), [a, b])
  const shown = rows.filter((r) => filter === 'all' || (filter === 'diff' && r.diff) || (filter === 'missing' && r.missing) || (filter === 'basis' && r.basis))

  const download = () => {
    saveJson(
      {
        format: 'procurement_review_comparison_v1',
        generated_at: new Date().toISOString(),
        case_reference: a?.packet.evidence.case_reference,
        reviewers: [a?.packet.review.reviewer, b?.packet.review.reviewer],
        agreement,
        rows: rows.map((r) => ({ target_id: r.id, title: r.title, a: r.x, b: r.y, differs: r.diff, missing_or_uncertain: r.missing, basis_differs: r.basis })),
      },
      `gorus-karsilastirma-${fmt.today()}.json`,
    )
  }
  const csv = () =>
    saveText(
      toCsv([
        ['Bölüm', ...FIELDS.flatMap((f) => [`${f.label} · A`, `${f.label} · B`]), 'Farklı'],
        ...rows.map((r) => [r.title, ...FIELDS.flatMap((f) => [f.dict[(r.x?.[f.key] as string) ?? ''] ?? '—', f.dict[(r.y?.[f.key] as string) ?? ''] ?? '—']), r.diff ? 'Evet' : 'Hayır']),
      ]),
      `gorus-karsilastirma-${fmt.today()}.csv`,
      'text/csv;charset=utf-8',
    )

  return (
    <Page wide>
      <PageHeader
        eyebrow={<><GitCompare className="size-3.5 text-brass" /> İnsan değerlendirmesi</>}
        title="İki görüşü karşılaştır"
        lead="İki değerlendiricinin aynı inceleme için verdiği görüşleri yan yana görün. Yalnız iki açık puan uyuma sayılır; boş, belirsiz ve kapsam dışı yanıtlar ayrı izlenir."
        actions={rows.length > 0 && (
          <>
            <Button icon={<FileSpreadsheet />} onClick={csv}>CSV</Button>
            <Button variant="primary" icon={<Download />} onClick={download}>Karşılaştırmayı indir</Button>
          </>
        )}
      />
      <div className="grid gap-4 md:grid-cols-2">
        <Slot label="Görüş A" p={a} onFile={load(setA)} />
        <Slot label="Görüş B" p={b} onFile={load(setB)} />
      </div>
      {a && b && !sameCase && (
        <Notice tone="warning" title="Dosyalar aynı incelemeye ait değil" className="mt-4">
          <ShieldAlert className="hidden" />Görüşler aynı kayıtlı incelemenin aynı sürümünden hazırlanmalıdır. Bu dosyalardan uyum oranı hesaplanmadı.
        </Notice>
      )}
      {a && b && sameCase && !sameMode && <Notice tone="warning" title="Değerlendirme kapsamları farklı" className="mt-4">Sonuçları gizli ilk görüş ile otomatik sonuçların gösterildiği görüş aynı karşılaştırmada puanlanmaz. Aynı türde hazırlanmış iki görüş seçin.</Notice>}
      {a && b && sameCase && sameMode && (!a.verified || !b.verified) && <Notice tone="warning" title="Dosya bütünlüğü doğrulanamadı" className="mt-4">Bütünlüğü doğrulanmayan bir dosyadan karşılaştırma veya uyum oranı üretilmez.</Notice>}
      {!rows.length ? (
        <Card className="mt-6">
          <EmptyState icon={<GitCompare />} title={a && b ? 'Karşılaştırma yapılamıyor' : 'İki görüş dosyası seçin'} description="Aynı kayıtlı incelemenin aynı sürümünden hazırlanmış iki görüş seçin. Seçimleriniz bu tarayıcıda hatırlanır." />
        </Card>
      ) : (
        <>
          <Card className="mt-6 grid grid-cols-2 gap-6 p-5 sm:grid-cols-4">
            <Stat label="Bölüm" value={rows.length} />
            <Stat label="Farklı puan" value={rows.filter((r) => r.diff).length} tone="warning" />
            <Stat label="Dayanak seçimi farklı" value={rows.filter((r) => r.basis).length} tone="info" />
            <Stat label="Açık puanlarda uyum" value={agreement.pct === null ? '—' : `%${agreement.pct}`} hint={`${agreement.same} / ${agreement.n} puan`} tone="good" />
          </Card>
          <div className="mb-3 mt-6 flex justify-between">
            <Segmented
              label="Karşılaştırma filtresi"
              value={filter}
              onChange={setFilter}
              options={[
                { value: 'all', label: 'Tüm bulgular', count: rows.length },
                { value: 'diff', label: 'Farklı puanlar', count: rows.filter((r) => r.diff).length },
                { value: 'missing', label: 'Eksik veya belirsiz', count: rows.filter((r) => r.missing).length },
                { value: 'basis', label: 'Dayanak seçimi farklı', count: rows.filter((r) => r.basis).length },
              ]}
            />
          </div>
          <Card className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-surface-2/60 text-left text-[0.6875rem] uppercase tracking-wide text-muted">
                <tr>
                  <th className="px-4 py-2.5">Bölüm</th>
                  {FIELDS.map((f) => <th key={f.key} className="px-4 py-2.5">{f.label}</th>)}
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {shown.map((r) => (
                  <tr key={r.id} className={cn('align-top', r.diff && 'bg-warning-soft/30')}>
                    <td className="max-w-xs px-4 py-3">
                      <p className="font-semibold text-ink">{r.title}</p>
                      <p className="font-mono text-[0.6875rem] text-muted">{r.id}</p>
                    </td>
                    {FIELDS.map((f) => {
                      const x = r.x?.[f.key] as string | null
                      const y = r.y?.[f.key] as string | null
                      const d = (x ?? null) !== (y ?? null)
                      return (
                        <td key={f.key} className="px-4 py-3">
                          <p className={cn('text-xs', d ? 'font-semibold text-ink' : 'text-ink-2')}><span className="mr-1 font-mono text-muted">A</span>{x ? f.dict[x] ?? x : '—'}</p>
                          <p className={cn('mt-1 text-xs', d ? 'font-semibold text-serious' : 'text-ink-2')}><span className="mr-1 font-mono text-muted">B</span>{y ? f.dict[y] ?? y : '—'}</p>
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      )}
    </Page>
  )
}
