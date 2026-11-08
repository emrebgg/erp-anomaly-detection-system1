import { Link } from 'react-router'
import { RefreshCw, Cpu } from 'lucide-react'
import { useQueryClient } from '@tanstack/react-query'
import { useModelStatus, qk } from '@/lib/queries'
import { modelState } from '@/lib/labels'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/overlay'
import { Button } from '@/components/ui/button'
import { Dot } from '@/components/ui/primitives'
import { fmt } from '@/lib/format'
import { cn } from '@/lib/cn'

export function ModelBadge({ compact }: { compact?: boolean }) {
  const q = useModelStatus()
  const qc = useQueryClient()
  const st = q.data ? modelState[q.data.state] : null
  return (
    <Popover>
      <PopoverTrigger asChild>
        <button
          type="button"
          className={cn(
            'inline-flex h-9 items-center gap-2 rounded-md border border-line bg-surface px-2.5 text-xs font-semibold text-ink-2 transition-colors hover:border-line-strong hover:text-ink',
          )}
          aria-label={`Yerel model: ${st?.label ?? 'kontrol ediliyor'}`}
        >
          <Cpu className="size-3.5 text-muted" />
          <Dot tone={st?.tone ?? 'neutral'} className={cn(q.isFetching && 'animate-pulse')} />
          {!compact && <span className="hidden whitespace-nowrap 2xl:inline">{st?.label ?? 'Model…'}</span>}
        </button>
      </PopoverTrigger>
      <PopoverContent>
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="eyebrow">Yerel model</p>
            <p className="mt-1 font-semibold text-ink">{st?.label ?? 'Kontrol ediliyor'}</p>
          </div>
          <Button
            size="icon-sm"
            variant="ghost"
            aria-label="Model durumunu yenile"
            onClick={() => qc.invalidateQueries({ queryKey: qk.model })}
          >
            <RefreshCw className={cn(q.isFetching && 'animate-spin')} />
          </Button>
        </div>
        <p className="mt-2 text-sm text-muted">{st?.hint}</p>
        {q.data && (
          <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
            <dt className="text-muted">Model</dt>
            <dd className="truncate font-mono text-ink-2">{q.data.model}</dd>
            <dt className="text-muted">Kontrol</dt>
            <dd className="text-ink-2">{fmt.dateTime(q.data.checked_at)}</dd>
          </dl>
        )}
        <p className="mt-3 border-t border-line pt-3 text-xs text-muted">
          Kural tabanlı inceleme modelsiz çalışır. Yazılı açıklamalar için yerel model gerekir.{' '}
          <Link to="/yardim#yerel-model" className="font-semibold text-brass hover:underline">
            Kurulum
          </Link>
        </p>
      </PopoverContent>
    </Popover>
  )
}
