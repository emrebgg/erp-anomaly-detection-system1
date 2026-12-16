import { useRouteError, isRouteErrorResponse } from 'react-router'
import { RotateCcw, Copy } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { copyText } from '@/lib/download'

export function RouteError() {
  const err = useRouteError()
  const message = isRouteErrorResponse(err) ? `${err.status} ${err.statusText}` : err instanceof Error ? err.message : String(err)
  const stale = /dynamically imported module|Failed to fetch|Importing a module script failed/i.test(message)
  return (
    <div className="grid min-h-dvh place-items-center bg-bg px-6">
      <div className="max-w-lg text-center">
        <p className="eyebrow">Beklenmeyen durum</p>
        <h1 className="display mt-3 text-3xl text-ink">Çalışma alanı açılamadı.</h1>
        <p className="mt-4 text-muted">
          {stale
            ? 'Uygulama güncellenmiş görünüyor. Sayfayı yenilemeniz yeterli.'
            : 'Kayıtlarınız bu bilgisayarda güvende. Uygulamayı yeniden açmayı deneyin.'}
        </p>
        <pre className="mt-6 max-h-32 overflow-auto rounded-md border border-line bg-surface p-3 text-left font-mono text-xs text-muted">{message}</pre>
        <div className="mt-6 flex justify-center gap-2">
          <Button variant="primary" icon={<RotateCcw />} onClick={() => (location.href = '/')}>
            Uygulamayı yeniden aç
          </Button>
          <Button icon={<Copy />} onClick={() => copyText(`${message}\n${navigator.userAgent}\n${new Date().toISOString()}`)}>
            Tanılama bilgisini kopyala
          </Button>
        </div>
      </div>
    </div>
  )
}
