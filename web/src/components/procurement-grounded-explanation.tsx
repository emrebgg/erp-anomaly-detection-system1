import { useEffect, useRef, useState } from 'react'
import { Download, LoaderCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { groundedExplanation, type GroundedExplanation } from '@/lib/procurement-grounding'
import type { CaseInput, ReviewResult } from '@/lib/procurement-legal'

const dimensionNames: Record<string, string> = { quantity: 'Miktar', unit_price: 'Birim fiyat', money: 'Tutar', date: 'Tarih', document_reference: 'Belge referansı', unclassified: 'Hesaplanan gözlem' }

export function ProcurementGroundedExplanation({ input, result }: { input: CaseInput; result: ReviewResult }) {
  const [answer, setAnswer] = useState<GroundedExplanation>()
  const [modelStyle, setModelStyle] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const pending = useRef<AbortController | null>(null)
  useEffect(() => () => pending.current?.abort(), [])
  async function run() {
    if (busy) return
    pending.current?.abort()
    const controller = new AbortController(); pending.current = controller
    setBusy(true); setError(''); setAnswer(undefined)
    try {
      const next = await groundedExplanation(input, result, modelStyle, controller.signal)
      if (!controller.signal.aborted) setAnswer(next)
    } catch (e) { if (!controller.signal.aborted) setError(e instanceof Error ? e.message : 'Açıklama hazırlanamadı.') }
    finally { if (!controller.signal.aborted) setBusy(false) }
  }
  function download() {
    const url = URL.createObjectURL(new Blob([JSON.stringify(answer, null, 2)], { type: 'application/json' }))
    const a = document.createElement('a'); a.href = url; a.download = 'kanita-bagli-aciklama.json'; a.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return <details className="rounded-xl border bg-card p-4 sm:p-5" data-testid="grounded-explanation">
    <summary className="cursor-pointer text-sm font-semibold">Kanıta bağlı açıklama</summary>
    <div className="mt-4 space-y-4">
      <p className="max-w-3xl text-sm leading-relaxed text-muted-foreground">Ölçü türünü ve hangi belge referansının mevcut olduğunu koruyan açıklama. Yerel model seçeneğinde model yalnız sunumu seçer; açıklamanın olguları hesaplanan kayıtlardan gelir.</p>
      {result.findings.length ? <><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={modelStyle} disabled={busy} onChange={e => setModelStyle(e.target.checked)} />Sunumu yerel model seçsin</label>
        <div className="flex flex-wrap gap-2"><Button variant="outline" size="sm" disabled={busy} onClick={run}>{busy && <LoaderCircle className="animate-spin" />}{busy ? 'Açıklama hazırlanıyor…' : 'Kanıta bağlı açıklamayı hazırla'}</Button>{answer && <Button variant="outline" size="sm" onClick={download}><Download />Kanıtlı açıklamayı indir</Button>}</div></> : <p className="text-sm text-muted-foreground">Ek açıklama gerektiren bulgu yok.</p>}
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      {answer && <div className="space-y-3" data-testid="grounded-claims">
        <p role="status" className="text-xs text-muted-foreground">{answer.mode === 'evidence_llm_style' ? 'Sunumu yerel model seçti.' : answer.mode === 'evidence_fallback' ? 'Sunum seçimi tamamlanamadı; hesaplanan açıklama gösteriliyor.' : 'Açıklama model çağrılmadan hazırlandı.'} Hukuki sonuç ve metnin bütün anlamı doğrulanmış sayılmaz.</p>
        {answer.claims.map(c => <article key={c.finding_id} className="rounded-lg border p-4" data-testid="grounded-claim"><Badge variant="outline">{dimensionNames[c.dimension]}</Badge><p className="mt-3 text-sm leading-relaxed">{c.statement}</p><p className="mt-2 text-xs leading-relaxed text-muted-foreground">{c.source_note}</p>{c.document_states.map(s => <div key={s.evidence_id} className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted-foreground"><span>Onay: {s.approval_reference === 'present' ? 'Referans mevcut' : 'Aktarımda referans yok'}</span><span>Piyasa araştırması: {s.research_reference === 'present' ? 'Referans mevcut' : 'Aktarımda referans yok'}</span></div>)}</article>)}
      </div>}
    </div>
  </details>
}
