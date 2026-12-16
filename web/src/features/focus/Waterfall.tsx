import { cn } from '@/lib/cn'
import type { EvidencePack } from '@/lib/api/focus'
import { f, logit, sigmoid, waterfall } from './focus'

const TICKS: [number, string][] = [
  [0.0001, '%0,01'], [0.001, '%0,1'], [0.01, '%1'], [0.1, '%10'], [0.5, '%50'], [0.9, '%90'], [0.99, '%99'], [0.999, '%99,9'],
]

const barTone = {
  base: 'bg-line-strong',
  up: 'bg-critical',
  down: 'bg-good',
  other: 'bg-muted/60',
  total: 'bg-ink',
} as const

/**
 * The score of one transaction, built step by step: the base risk, each of the
 * six strongest factors, the remaining factors, and the final score. Bars are
 * in log-odds so steps add up; the axis is labelled in probability.
 */
export function Waterfall({
  pack,
  active,
  onActive,
}: {
  pack: EvidencePack
  active?: string | null
  onActive?: (id: string | null) => void
}) {
  const steps = waterfall(pack)
  const high = pack.decision.threshold_high
  const review = pack.decision.threshold_review
  const values = steps.flatMap((s) => [s.start, s.end]).concat([high, review])
  const lo = Math.min(...values) - 0.6
  const hi = Math.max(...values) + 0.6
  const x = (v: number) => ((v - lo) / (hi - lo)) * 100
  const ticks = TICKS.filter(([p]) => logit(p) > lo && logit(p) < hi)

  return (
    <figure className="min-w-0" aria-label="İşlem skorunun etkenlere göre oluşumu">
      <div className="grid grid-cols-[minmax(0,17rem)_minmax(0,1fr)_4.5rem] gap-x-3 text-[0.8125rem] max-sm:grid-cols-[minmax(0,8rem)_minmax(0,1fr)_3.75rem]">
        {steps.map((step) => {
          const left = x(Math.min(step.start, step.end))
          const width = Math.max(0.6, Math.abs(x(step.end) - x(step.start)))
          const isActive = active === step.id
          const delta = step.end - step.start
          return (
            <div
              key={step.id}
              className={cn(
                'col-span-3 grid grid-cols-subgrid items-center rounded-md py-1.5 transition-colors',
                step.kind === 'total' && 'mt-1 border-t border-line pt-2.5',
                isActive && 'bg-brass-soft',
              )}
              onMouseEnter={() => onActive?.(step.id)}
              onMouseLeave={() => onActive?.(null)}
            >
              <div className="min-w-0 pl-2">
                <div className={cn('truncate', step.kind === 'total' ? 'font-bold text-ink' : 'text-ink-2')} title={step.label}>
                  {step.id.startsWith('F') && <span className="mr-1.5 font-mono text-xs text-muted">{step.id}</span>}
                  {step.label}
                </div>
                {step.detail && step.id.startsWith('F') && <div className="text-xs leading-snug text-muted">{step.detail}</div>}
              </div>
              <div className="relative h-5">
                <div className="absolute inset-y-0 border-l border-dashed border-ink/50" style={{ left: `${x(high)}%` }} />
                <div className="absolute inset-y-0 border-l border-dashed border-muted/60" style={{ left: `${x(review)}%` }} />
                {step.kind === 'base' ? (
                  <div className="absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full bg-line-strong" style={{ left: `${x(step.end)}%` }} />
                ) : (
                  <div
                    className={cn('absolute top-1/2 h-3 -translate-y-1/2 rounded-sm', barTone[step.kind])}
                    style={{ left: `${left}%`, width: `${width}%` }}
                  />
                )}
              </div>
              <div className="tnum pr-2 text-right font-semibold text-ink">
                {step.kind === 'total' || step.kind === 'base' ? f.prob(sigmoid(step.end)) : f.signed(delta)}
              </div>
            </div>
          )
        })}
        <div />
        <div className="relative mt-1 h-9 text-[0.6875rem] text-muted">
          {ticks.map(([p, text]) => (
            <span key={p} className="tnum absolute top-0 -translate-x-1/2 whitespace-nowrap" style={{ left: `${x(logit(p))}%` }}>
              {text}
            </span>
          ))}
          <span className="absolute top-4 -translate-x-1/2 whitespace-nowrap font-semibold text-ink-2" style={{ left: `${x(high)}%` }}>
            yüksek güven
          </span>
          <span className="absolute top-4 -translate-x-full whitespace-nowrap pr-1" style={{ left: `${x(review)}%` }}>
            inceleme
          </span>
        </div>
        <div />
      </div>
      <figcaption className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        <span className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-critical" /> riski artırıyor</span>
        <span className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-good" /> riski azaltıyor</span>
        <span>Sağdaki sayılar log-olasılık katkısıdır; toplamları skoru birebir verir.</span>
      </figcaption>
    </figure>
  )
}
