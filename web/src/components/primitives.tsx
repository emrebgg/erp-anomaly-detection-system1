import { ChevronLeft, ChevronRight, CircleAlert, Table2, ChartColumn } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { ApiError } from '@/lib/api'
import { formatInteger } from '@/lib/format'
import { cn } from '@/lib/utils'

/** One headline number. Proportional figures: tabular digits look loose at this size. */
export function StatTile({ label, value, hint, children }: { label: string; value: string; hint?: ReactNode; children?: ReactNode }) {
  return (
    <Card size="sm">
      <CardContent className="flex flex-col gap-1">
        <span className="text-sm text-muted-foreground">{label}</span>
        <span className="text-3xl leading-tight font-semibold tracking-tight">{value}</span>
        {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
        {children}
      </CardContent>
    </Card>
  )
}

/** Share of a limit; the track is a lighter step of the fill so the whole bar reads as one state. */
export function Meter({ value, max, label }: { value: number; max: number; label: string }) {
  const ratio = max > 0 ? Math.min(1, value / max) : 0
  return (
    <div
      role="meter"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={value}
      className="h-1.5 w-full overflow-hidden rounded-full bg-series-1/20"
    >
      <div className="h-full rounded-full bg-series-1" style={{ width: `${ratio * 100}%` }} />
    </div>
  )
}

export interface BarItem {
  key: string
  name: string
  value: number
  hint?: string
}

/** Horizontal magnitude bars for nominal categories: one color, value at the tip, baseline end square. */
export function BarList({ items, unit }: { items: BarItem[]; unit: string }) {
  const max = Math.max(1, ...items.map((item) => item.value))
  return (
    <ul className="flex flex-col gap-2.5">
      {items.map((item) => (
        <li key={item.key} className="grid grid-cols-[minmax(0,1.3fr)_1fr_auto] items-center gap-3 text-sm" title={`${item.name}: ${formatInteger(item.value)} ${unit}${item.hint ? ` · ${item.hint}` : ''}`}>
          <span className="truncate">{item.name}</span>
          <span className="h-2.5">
            <span className="block h-full min-w-0.5 rounded-r-[4px] bg-series-1" style={{ width: `${(item.value / max) * 100}%` }} />
          </span>
          <span className="tabular w-10 text-right font-medium">{formatInteger(item.value)}</span>
        </li>
      ))}
    </ul>
  )
}

/** A chart with its table twin: the same values stay reachable without hovering. */
export function ChartCard({ title, description, chart, table, className }: { title: string; description?: string; chart: ReactNode; table: ReactNode; className?: string }) {
  const [view, setView] = useState<'chart' | 'table'>('chart')
  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        {description && <CardDescription>{description}</CardDescription>}
        <CardAction>
          <Button variant="ghost" size="sm" onClick={() => setView(view === 'chart' ? 'table' : 'chart')} aria-pressed={view === 'table'}>
            {view === 'chart' ? <Table2 /> : <ChartColumn />}
            {view === 'chart' ? 'Tablo' : 'Grafik'}
          </Button>
        </CardAction>
      </CardHeader>
      <CardContent>{view === 'chart' ? chart : table}</CardContent>
    </Card>
  )
}

export function Section({ title, description, action, children, className }: { title: string; description?: ReactNode; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <Card className={className}>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        {description && <CardDescription>{description}</CardDescription>}
        {action && <CardAction>{action}</CardAction>}
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  )
}

export function Legend({ items }: { items: { name: string; color: string }[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
      {items.map((item) => (
        <li key={item.name} className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-[2px]" style={{ background: item.color }} aria-hidden />
          {item.name}
        </li>
      ))}
    </ul>
  )
}

export function LoadingBlock({ rows = 4 }: { rows?: number }) {
  return (
    <div className="flex flex-col gap-3" aria-busy="true" aria-label="Yükleniyor">
      {Array.from({ length: rows }, (_, index) => (
        <Skeleton key={index} className="h-9 w-full" />
      ))}
    </div>
  )
}

export function ErrorBlock({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  const missing = error instanceof ApiError && error.status === 503
  return (
    <Alert variant="destructive">
      <CircleAlert />
      <AlertTitle>{missing ? 'Model dosyaları bu makinede yok' : 'Veri alınamadı'}</AlertTitle>
      <AlertDescription>
        <p>{error.message}</p>
        {!missing && <p>API sunucusunun çalıştığını kontrol edin (run_web.ps1).</p>}
        {onRetry && (
          <Button variant="outline" size="sm" className="mt-2" onClick={onRetry}>
            Yeniden dene
          </Button>
        )}
      </AlertDescription>
    </Alert>
  )
}

/** Renders children once data exists and keeps the last render dimmed while it refreshes. */
export function Loadable<T>({ state, rows, children }: { state: { data: T | undefined; error: Error | undefined; loading: boolean; reload: () => void }; rows?: number; children: (data: T) => ReactNode }) {
  if (state.error && !state.data) return <ErrorBlock error={state.error} onRetry={state.reload} />
  if (!state.data) return <LoadingBlock rows={rows} />
  return (
    <div className="flex flex-col gap-3">
      {state.error && <ErrorBlock error={state.error} onRetry={state.reload} />}
      <div className={cn('transition-opacity', state.loading && 'opacity-60')} aria-busy={state.loading || undefined}>
        {children(state.data)}
      </div>
    </div>
  )
}

export function Pagination({ page, pageSize, total, onPage }: { page: number; pageSize: number; total: number; onPage: (page: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / pageSize))
  const first = total === 0 ? 0 : (page - 1) * pageSize + 1
  return (
    <div className="flex items-center justify-between gap-3 pt-3 text-sm text-muted-foreground">
      <span className="tabular">
        {formatInteger(first)}–{formatInteger(Math.min(total, page * pageSize))} / {formatInteger(total)}
      </span>
      <div className="flex items-center gap-1">
        <Button variant="outline" size="icon-sm" disabled={page <= 1} onClick={() => onPage(page - 1)} aria-label="Önceki sayfa">
          <ChevronLeft />
        </Button>
        <span className="tabular px-2">
          {page} / {pages}
        </span>
        <Button variant="outline" size="icon-sm" disabled={page >= pages} onClick={() => onPage(page + 1)} aria-label="Sonraki sayfa">
          <ChevronRight />
        </Button>
      </div>
    </div>
  )
}
