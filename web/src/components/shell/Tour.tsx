import { useEffect, useLayoutEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Button } from '@/components/ui/button'
import { usePrefs } from '@/stores/prefs'

const STEPS = [
  { target: '[data-tour="search"]', title: 'Komut paleti', text: 'Ctrl K ile her ekrana, işleme ve kayıtlı incelemeye yazarak ulaşın.' },
  { target: '[data-tour="new"]', title: 'Yeni inceleme', text: 'Beş inceleme türünden birini başlatın veya örnekle deneyin.' },
  { target: '[data-tour="quick"]', title: 'Hızlı işlem çubuğu', text: 'Sık kullandığınız işlemler tek tıkta. Dişli simgesinden düzenleyebilirsiniz.' },
  { target: '[data-tour="model"]', title: 'Yerel model durumu', text: 'Yazılı açıklamalar için yerel modelin hazır olup olmadığını buradan görün.' },
  { target: '[data-tour="nav"]', title: 'İnceleme alanları', text: 'Satın alma, ihale, sözleşme, banka/ERP ve yıllık sınır incelemeleri. Kaydedilmemiş iş pirinç noktayla işaretlenir.' },
  { target: '[data-tour="shortcuts"]', title: 'Kısayollar', text: 'Tüm klavye kısayolları burada; ? tuşu da listeyi açar.' },
]

export function Tour() {
  const done = usePrefs((s) => s.tourDone)
  const whatsNew = usePrefs((s) => s.whatsNewSeen)
  const set = usePrefs((s) => s.set)
  const [i, setI] = useState(0)
  const [rect, setRect] = useState<DOMRect | null>(null)
  const active = !done && !!whatsNew
  const step = STEPS[i]

  useLayoutEffect(() => {
    if (!active) return
    const find = () => {
      const el = document.querySelector(step.target) as HTMLElement | null
      if (!el || el.offsetParent === null) {
        if (i < STEPS.length - 1) setI(i + 1)
        else set({ tourDone: true })
        return
      }
      setRect(el.getBoundingClientRect())
    }
    find()
    window.addEventListener('resize', find)
    return () => window.removeEventListener('resize', find)
  }, [active, i, step, set])

  useEffect(() => {
    if (!active) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') set({ tourDone: true })
      if (e.key === 'ArrowRight') setI((n) => Math.min(STEPS.length - 1, n + 1))
      if (e.key === 'ArrowLeft') setI((n) => Math.max(0, n - 1))
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [active, set])

  if (!active || !rect) return null
  const pad = 6
  const below = rect.bottom + 220 < window.innerHeight
  const left = Math.min(Math.max(16, rect.left), window.innerWidth - 336)
  return createPortal(
    <div className="fixed inset-0 z-[80]" role="dialog" aria-label="Tanıtım turu" aria-modal="true">
      <div
        className="pointer-events-none absolute rounded-lg ring-2 ring-brass transition-all duration-300 ease-[var(--ease)]"
        style={{ top: rect.top - pad, left: rect.left - pad, width: rect.width + pad * 2, height: rect.height + pad * 2, boxShadow: '0 0 0 9999px rgb(8 9 10 / 0.55)' }}
      />
      <div
        className="absolute w-80 animate-rise rounded-xl border border-line bg-surface p-5 shadow-float"
        style={below ? { top: rect.bottom + 14, left } : { top: Math.max(16, rect.top - 200), left: Math.min(rect.right + 16, window.innerWidth - 336) }}
      >
        <p className="font-mono text-[0.6875rem] font-bold text-brass">{i + 1} / {STEPS.length}</p>
        <p className="mt-1 font-bold text-ink">{step.title}</p>
        <p className="mt-1.5 text-sm leading-relaxed text-muted">{step.text}</p>
        <div className="mt-4 flex items-center justify-between">
          <Button size="sm" variant="ghost" onClick={() => set({ tourDone: true })}>Turu geç</Button>
          <div className="flex gap-2">
            {i > 0 && <Button size="sm" onClick={() => setI(i - 1)}>Geri</Button>}
            <Button size="sm" variant="primary" onClick={() => (i < STEPS.length - 1 ? setI(i + 1) : set({ tourDone: true }))}>
              {i < STEPS.length - 1 ? 'İleri' : 'Bitir'}
            </Button>
          </div>
        </div>
      </div>
    </div>,
    document.body,
  )
}
