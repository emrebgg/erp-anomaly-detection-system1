import { lazy, Suspense } from 'react'

import type { ColumnChartProps } from '@/components/charts'
import type { ExplanationItem } from '@/lib/api'
import { Skeleton } from '@/components/ui/skeleton'

const ColumnChartView = lazy(() => import('@/components/charts').then((module) => ({ default: module.ColumnChart })))
const ContributionChartView = lazy(() => import('@/components/charts').then((module) => ({ default: module.ContributionChart })))

export function ColumnChart(props: ColumnChartProps) {
  return (
    <Suspense fallback={<Skeleton className="w-full" style={{ height: props.height ?? 240 }} />}>
      <ColumnChartView {...props} />
    </Suspense>
  )
}

export function ContributionChart({ items }: { items: ExplanationItem[] }) {
  return (
    <Suspense fallback={<Skeleton className="h-64 w-full" />}>
      <ContributionChartView items={items} />
    </Suspense>
  )
}
