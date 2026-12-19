import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { Lock } from 'lucide-react'
import { usePrefs } from '@/stores/prefs'
import { Card } from '@/components/ui/primitives'
import { Button } from '@/components/ui/button'

export function AdminOnly({ children }: { children: ReactNode }) {
  const mode = usePrefs((s) => s.mode)
  const set = usePrefs((s) => s.set)
  if (mode === 'admin') return <>{children}</>
  return (
    <div className="mx-auto flex w-full max-w-xl justify-center px-4 py-16 md:px-8">
      <Card className="w-full px-6 py-8 text-center">
        <div className="mx-auto mb-4 grid size-12 place-items-center rounded-xl border border-line bg-surface-2 text-brass">
          <Lock className="size-5" aria-hidden />
        </div>
        <h1 className="text-lg font-bold text-ink">Bu ekran yönetici modunda</h1>
        <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-muted">
          Araştırma ve ölçüm ekranları sade kullanım için gizlendi. Ayrıntıları görmek için yönetici moduna geçin.
        </p>
        <div className="mt-6 flex flex-wrap items-center justify-center gap-2">
          <Button variant="primary" onClick={() => set({ mode: 'admin' })}>
            Yönetici moduna geç
          </Button>
          <Button variant="ghost" asChild>
            <Link to="/basla">Başlangıca dön</Link>
          </Button>
        </div>
      </Card>
    </div>
  )
}
