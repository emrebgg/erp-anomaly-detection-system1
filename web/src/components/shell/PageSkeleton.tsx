import { Skeleton } from '@/components/ui/primitives'

export function PageSkeleton() {
  return (
    <div className="mx-auto w-full max-w-[1400px] px-4 py-8 sm:px-6 lg:px-10" aria-busy="true" aria-label="Yükleniyor">
      <Skeleton className="h-3 w-28" />
      <Skeleton className="mt-4 h-10 w-80 max-w-full" />
      <Skeleton className="mt-3 h-4 w-[32rem] max-w-full" />
      <div className="mt-10 grid gap-4 md:grid-cols-3">
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} className="h-32" />
        ))}
      </div>
      <Skeleton className="mt-6 h-72" />
    </div>
  )
}

export function Page({ children, wide }: { children: React.ReactNode; wide?: boolean }) {
  return (
    <div className={`mx-auto w-full ${wide ? 'max-w-[1600px]' : 'max-w-[1400px]'} animate-fade px-4 py-8 sm:px-6 lg:px-10`}>
      {children}
    </div>
  )
}

export function PageHeader({
  eyebrow,
  title,
  lead,
  actions,
  children,
}: {
  eyebrow?: React.ReactNode
  title: React.ReactNode
  lead?: React.ReactNode
  actions?: React.ReactNode
  children?: React.ReactNode
}) {
  return (
    <header className="mb-8">
      <div className="flex flex-wrap items-end justify-between gap-6">
        <div className="min-w-0 max-w-3xl">
          {eyebrow && <div className="eyebrow mb-3 flex items-center gap-2">{eyebrow}</div>}
          <h1 className="display text-[2.5rem] text-ink sm:text-[3rem]">{title}</h1>
          {lead && <p className="mt-3 text-[0.9375rem] leading-relaxed text-muted">{lead}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
      {children}
    </header>
  )
}
