import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import type { CaseDetail } from '@/lib/local-workspace'
import type { ReviewMode } from '@/lib/local-review-packet'

export function LocalReviewExport({ data }: { data: CaseDetail }) {
  const navigate = useNavigate()
  const [mode, setMode] = useState<ReviewMode>('records_only'), [busy, setBusy] = useState(false), [error, setError] = useState('')
  const generation = useRef(0)
  useEffect(() => () => { generation.current++ }, [])
  async function prepare(open: boolean) {
    const current = ++generation.current
    setBusy(true); setError('')
    try {
      const { keepReviewSession, localReviewJSON, makeLocalReviewPacket } = await import('@/lib/local-review-packet')
      const packet = await makeLocalReviewPacket(data, open ? 'reasoning_review' : mode)
      if (current !== generation.current) return
      if (open) { keepReviewSession({ packet, expectedCase: structuredClone(data), dirty: false }); navigate('/degerlendirme'); return }
      const url = URL.createObjectURL(new Blob([localReviewJSON(packet)], { type: 'application/json' }))
      const link = document.createElement('a'); link.href = url; link.download = `inceleme-${data.id}-${mode}.json`; link.click(); setTimeout(() => URL.revokeObjectURL(url),1000)
    } catch (e) { if (current === generation.current) setError(e instanceof Error ? e.message : 'Değerlendirme paketi hazırlanamadı.') }
    finally { if (current === generation.current) setBusy(false) }
  }
  return <details className="space-y-4 rounded-xl border p-5"><summary className="cursor-pointer text-sm font-semibold">İnsan değerlendirmesi için dosya hazırla</summary>
    <p className="mt-4 text-sm leading-7 text-muted-foreground">Kayıtları ve otomatik sonucu ayrı incelemeye verebilirsiniz. İnsan görüşü boş başlar; uzman kimliği veya hukuki doğruluk onayı oluşturulmaz.</p>
    <label className="block space-y-2 text-sm"><span>Değerlendirme dosyasının içeriği</span><select aria-label="Değerlendirme dosyasının içeriği" className="w-full rounded-md border bg-background px-3 py-2" value={mode} disabled={busy} onChange={e => setMode(e.target.value as ReviewMode)}><option value="records_only">Yalnız kayıtlar ve kaynaklar · otomatik sonuç gizli</option><option value="reasoning_review">Otomatik sonuç, mevzuat gerekçesi ve model seçimi dahil</option></select></label>
    <div className="flex flex-wrap gap-3"><Button variant="outline" disabled={busy} onClick={() => prepare(false)}>Değerlendirme dosyasını indir</Button><Button variant="outline" disabled={busy} onClick={() => prepare(true)}>Bu sonucu değerlendir</Button></div>
    <p className="text-xs leading-6 text-muted-foreground">Paket bu kaydın özgün sürümünü taşır. Dosya indirmek model çağırmaz. Dosyada kurum kayıtları bulunur; paylaşmadan önce erişim yetkisini ve içeriği kontrol edin. Kayıtları gizlemek, vaka seçimini bağımsız hale getirmez.</p>
    {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
  </details>
}
