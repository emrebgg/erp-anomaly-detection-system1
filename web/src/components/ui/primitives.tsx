import { useState, type HTMLAttributes, type ReactNode, forwardRef, type InputHTMLAttributes, type TextareaHTMLAttributes } from 'react'
import { Check, Copy, Info, TriangleAlert, CircleAlert, CircleCheck } from 'lucide-react'
import { cn } from '@/lib/cn'
import type { Tone } from '@/lib/labels'
import { copyText } from '@/lib/download'

const toneCls: Record<Tone, string> = {
  neutral: 'bg-surface-2 text-ink-2 border-line',
  brass: 'bg-brass-soft text-brass-strong border-brass/30',
  critical: 'bg-critical-soft text-critical border-critical/25',
  serious: 'bg-serious-soft text-serious border-serious/25',
  warning: 'bg-warning-soft text-warning border-warning/25',
  good: 'bg-good-soft text-good border-good/25',
  info: 'bg-info-soft text-info border-info/25',
}
const dotCls: Record<Tone, string> = {
  neutral: 'bg-muted',
  brass: 'bg-brass',
  critical: 'bg-critical',
  serious: 'bg-serious',
  warning: 'bg-warning',
  good: 'bg-good',
  info: 'bg-info',
}

export function Badge({
  tone = 'neutral',
  dot,
  className,
  children,
  ...p
}: HTMLAttributes<HTMLSpanElement> & { tone?: Tone; dot?: boolean }) {
  return (
    <span
      className={cn(
        'inline-flex h-6 items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 text-xs font-semibold',
        toneCls[tone],
        className,
      )}
      {...p}
    >
      {dot && <span className={cn('size-1.5 rounded-full', dotCls[tone])} aria-hidden />}
      {children}
    </span>
  )
}

export function Dot({ tone = 'neutral', className }: { tone?: Tone; className?: string }) {
  return <span className={cn('inline-block size-2 rounded-full', dotCls[tone], className)} aria-hidden />
}

export function Kbd({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <kbd
      className={cn(
        'inline-flex h-5 min-w-5 items-center justify-center rounded border border-current/20 bg-current/5 px-1 font-mono text-[0.6875rem] font-medium leading-none',
        className,
      )}
    >
      {children}
    </kbd>
  )
}

export const Card = forwardRef<HTMLDivElement, HTMLAttributes<HTMLDivElement> & { interactive?: boolean }>(function Card(
  { className, interactive, ...p },
  ref,
) {
  return (
    <div
      ref={ref}
      className={cn(
        'surface print-plain min-w-0',
        interactive &&
          'transition-[border-color,box-shadow] duration-200 ease-[var(--ease)] hover:border-line-strong hover:shadow-soft',
        className,
      )}
      {...p}
    />
  )
})

export function CardHeader({
  title,
  eyebrow,
  description,
  actions,
  className,
  as: Heading = 'h3',
}: {
  title: ReactNode
  eyebrow?: ReactNode
  description?: ReactNode
  as?: 'h2' | 'h3'
  actions?: ReactNode
  className?: string
}) {
  return (
    <div className={cn('flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-4', className)}>
      <div className="min-w-0">
        <Heading className="text-[0.9375rem] font-bold text-ink">{title}</Heading>
        {description && <p className="mt-0.5 text-sm text-muted">{description}</p>}
        {eyebrow && <div className="mt-0.5 text-xs text-muted">{eyebrow}</div>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('skeleton h-4', className)} aria-hidden />
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: {
  icon?: ReactNode
  title: ReactNode
  description?: ReactNode
  action?: ReactNode
  className?: string
}) {
  return (
    <div className={cn('flex flex-col items-center px-6 py-12 text-center', className)}>
      {icon && (
        <div className="mb-4 grid size-12 place-items-center rounded-xl border border-line bg-surface-2 text-brass [&_svg]:size-5">
          {icon}
        </div>
      )}
      <p className="font-semibold text-ink">{title}</p>
      {description && <p className="mt-1 max-w-md text-sm text-muted">{description}</p>}
      {action && <div className="mt-5 flex flex-wrap justify-center gap-2">{action}</div>}
    </div>
  )
}

export function Notice({
  tone = 'info',
  title,
  children,
  action,
  className,
}: {
  tone?: 'info' | 'warning' | 'critical' | 'good' | 'neutral' | 'brass'
  title?: ReactNode
  children?: ReactNode
  action?: ReactNode
  className?: string
}) {
  const Icon = tone === 'critical' ? CircleAlert : tone === 'warning' ? TriangleAlert : tone === 'good' ? CircleCheck : Info
  return (
    <div
      role={tone === 'critical' ? 'alert' : 'status'}
      className={cn('flex gap-3 rounded-lg border px-4 py-3 text-sm', toneCls[tone], className)}
    >
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1 text-ink-2">
        {title && <p className="font-semibold text-ink">{title}</p>}
        {children && <div className={cn(title && 'mt-0.5')}>{children}</div>}
      </div>
      {action && <div className="shrink-0 self-center">{action}</div>}
    </div>
  )
}

export function Disclaimer({ className, children }: { className?: string; children?: ReactNode }) {
  return (
    <p className={cn('flex items-start gap-2 text-xs leading-relaxed text-muted', className)}>
      <span className="mt-1.5 h-px w-4 shrink-0 bg-brass" aria-hidden />
      {children ??
        'Sonuçlar inceleme adayıdır; kesin ihlal veya hukuki uygunluk kararı değildir. Model metni hukuk onayı yerine geçmez.'}
    </p>
  )
}

export function Label({ className, ...p }: HTMLAttributes<HTMLLabelElement> & { htmlFor?: string }) {
  return <label className={cn('text-[0.8125rem] font-semibold text-ink-2', className)} {...p} />
}

export function Field({
  label,
  hint,
  error,
  htmlFor,
  children,
  className,
  optional,
}: {
  label: ReactNode
  hint?: ReactNode
  error?: ReactNode
  htmlFor?: string
  children: ReactNode
  className?: string
  optional?: boolean
}) {
  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      <Label htmlFor={htmlFor}>
        {label}
        {optional && <span className="ml-1 font-normal text-muted">(isteğe bağlı)</span>}
      </Label>
      {children}
      {error ? (
        <p className="text-xs font-medium text-critical" role="alert">
          {error}
        </p>
      ) : hint ? (
        <p className="text-xs text-muted">{hint}</p>
      ) : null}
    </div>
  )
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input(
  { className, ...p },
  ref,
) {
  return <input ref={ref} className={cn('field', className)} {...p} />
})

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea(
  { className, ...p },
  ref,
) {
  return <textarea ref={ref} className={cn('field min-h-24 resize-y leading-relaxed', className)} {...p} />
})

export function NativeSelect({
  value,
  onChange,
  options,
  className,
  placeholder,
  ...p
}: Omit<React.SelectHTMLAttributes<HTMLSelectElement>, 'onChange'> & {
  value: string
  onChange: (v: string) => void
  options: Record<string, string> | [string, string][]
  placeholder?: string
}) {
  const entries = Array.isArray(options) ? options : Object.entries(options)
  return (
    <select className={cn('field pr-8', className)} value={value} onChange={(e) => onChange(e.target.value)} {...p}>
      {placeholder !== undefined && (
        <option value="" disabled>
          {placeholder}
        </option>
      )}
      {entries.map(([k, v]) => (
        <option key={k} value={k}>
          {v}
        </option>
      ))}
    </select>
  )
}

export function CopyId({ value, label, className }: { value: string; label?: string; className?: string }) {
  const [done, setDone] = useState(false)
  return (
    <button
      type="button"
      onClick={async () => {
        await copyText(value)
        setDone(true)
        setTimeout(() => setDone(false), 1400)
      }}
      className={cn(
        'group inline-flex items-center gap-1 rounded px-1 font-mono text-xs text-muted transition-colors hover:bg-surface-2 hover:text-ink',
        className,
      )}
      aria-label={`${label ?? value} kimliğini kopyala`}
      title="Kopyala"
    >
      {label ?? value}
      {done ? <Check className="size-3 text-good" /> : <Copy className="size-3 opacity-0 group-hover:opacity-100" />}
    </button>
  )
}

export function Stat({
  label,
  value,
  hint,
  tone,
  className,
}: {
  label: ReactNode
  value: ReactNode
  hint?: ReactNode
  tone?: Tone
  className?: string
}) {
  return (
    <div className={cn('flex flex-col gap-1', className)}>
      <span className="eyebrow flex items-center gap-1.5">
        {tone && <Dot tone={tone} />}
        {label}
      </span>
      <span className="tnum text-2xl font-bold tracking-tight text-ink">{value}</span>
      {hint && <span className="text-xs text-muted">{hint}</span>}
    </div>
  )
}

export function SectionTitle({
  eyebrow,
  title,
  description,
  actions,
  className,
}: {
  eyebrow?: ReactNode
  title: ReactNode
  description?: ReactNode
  actions?: ReactNode
  className?: string
}) {
  return (
    <div className={cn('flex flex-wrap items-end justify-between gap-4', className)}>
      <div className="min-w-0">
        <h2 className="text-lg font-bold text-ink">{title}</h2>
        {description && <p className="mt-1 max-w-2xl text-sm text-muted">{description}</p>}
        {eyebrow && <div className="mt-1 text-xs text-muted">{eyebrow}</div>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}
