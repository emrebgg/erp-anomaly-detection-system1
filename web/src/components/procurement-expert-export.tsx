import { lazy, Suspense, useState } from 'react'
import { Download, LoaderCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { makeExpertPacket, expertPacketJSON, type ExpertPacketMode } from '@/lib/procurement-expert-packet'
import type { ReviewResult } from '@/lib/procurement-legal'

const ExpertReview = lazy(() => import('@/components/procurement-expert-review'))

export function ProcurementExpertExport({ result }: { result: ReviewResult }) {
  const [mode, setMode] = useState<ExpertPacketMode>('records_only'), [busy, setBusy] = useState(false), [error, setError] = useState('')
  const [tab, setTab] = useState<'prepare' | 'review'>('prepare')
  const [reviewOpened, setReviewOpened] = useState(false)
  async function download() {
    setBusy(true); setError('')
    try {
      const packet = await makeExpertPacket(result, mode)
      const url = URL.createObjectURL(new Blob([expertPacketJSON(packet)], { type: 'application/json' }))
      const link = document.createElement('a'); link.href = url; link.download = `uzman-inceleme-${mode}-${result.case_sha256.slice(0, 12)}.json`; link.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (e) { setError(e instanceof Error ? e.message : 'Uzman paketi hazırlanamadı.') }
    finally { setBusy(false) }
  }
  return <details className="rounded-xl border bg-card p-4"><summary className="cursor-pointer text-sm font-medium">Uzman değerlendirmesi için paket hazırla</summary><div className="mt-4 space-y-4">
    <div className="flex flex-wrap gap-2" aria-label="Uzman değerlendirme işlemi"><Button type="button" variant={tab === 'prepare' ? 'secondary' : 'ghost'} size="sm" aria-pressed={tab === 'prepare'} onClick={() => setTab('prepare')}>Paket hazırla</Button><Button type="button" variant={tab === 'review' ? 'secondary' : 'ghost'} size="sm" aria-pressed={tab === 'review'} onClick={() => { setReviewOpened(true); setTab('review') }}>İnsan görüşü yaz / yükle</Button></div>
    <div hidden={tab !== 'prepare'} className="space-y-4">
    <p className="max-w-3xl text-sm leading-relaxed text-muted-foreground">Asıl kayıtları ve boş değerlendirme alanlarını dışa aktarın. Kaynak kayıtları içerir; paylaşmadan önce kurum bilgilerini kontrol edin. Paket sunucuya kaydedilmez ve yeni model çağrısı yapmaz.</p>
    <label className="block max-w-xl space-y-2 text-sm font-medium">Uzman paketinin içeriği<select aria-label="Uzman paketinin içeriği" className="w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm" value={mode} disabled={busy} onChange={e => setMode(e.target.value as ExpertPacketMode)}><option value="records_only">Model çıktısını gizle · önce kayıtları değerlendir</option><option value="reasoning_review">Bulguları ve açıklama taslağını da ekle</option></select></label>
    <p className="max-w-3xl text-xs leading-relaxed text-muted-foreground">{mode === 'records_only' ? 'Model sınıfı, skoru, otomatik bulgular ve açıklama taslağı eklenmez. Seçim model alarmına dayanmış olabileceğinden bağımsız kör test sayılmaz.' : 'Kontroller, bulgular ve mevcut açıklama eklenir. Bu çıktı uzman değerlendirmesi öncesindeki taslaktır.'} İnsan değerlendirmesi için alanlar boş bırakılır; sonuçlara otomatik başarı oranı eklenmez.</p>
    <Button type="button" variant="outline" onClick={download} disabled={busy}>{busy ? <LoaderCircle className="animate-spin" /> : <Download />}Uzman paketini indir</Button>
    {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
    </div>
    {reviewOpened && <div hidden={tab !== 'review'}><Suspense fallback={<p className="text-sm text-muted-foreground">İnsan değerlendirme alanı açılıyor…</p>}><ExpertReview result={result} /></Suspense></div>}
  </div></details>
}
