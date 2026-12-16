import { Skeleton } from '@/components/ui/primitives'

export function PageSkeleton() {
  return (
    <div className="mx-auto w-full max-w-[1400px] px-4 py-8 sm:px-6 lg:px-10" role="status" aria-busy="true" aria-label="Yükleniyor">
      <Skeleton className="h-8 w-80 max-w-full" />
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
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
        <div className="min-w-0 max-w-3xl">
          <h1 className="display text-[1.75rem] text-ink">{title}</h1>
          {lead && <p className="mt-2 max-w-[68ch] text-[0.9375rem] leading-relaxed text-muted">{lead}</p>}
          {/* The eyebrow used to sit above the title as a kicker. The breadcrumb already says where the
              user is, so it now renders only when it carries real context, as a quiet line under the lead. */}
          {eyebrow && <div className="mt-2 flex items-center gap-2 text-xs text-muted [&_svg]:hidden">{eyebrow}</div>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
      {children}
    </header>
  )
}
