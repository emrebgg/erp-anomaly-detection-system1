import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { Legend } from '@/components/primitives'
import type { ExplanationItem } from '@/lib/api'
import { formatInteger, formatNumber } from '@/lib/format'
import { cn } from '@/lib/utils'

export interface Series {
  key: string
  name: string
  color: string
}

interface TooltipLike {
  active?: boolean
  label?: string | number
  payload?: { dataKey?: string | number; value?: number | string; color?: string }[]
}

export interface ColumnChartProps {
  data: Record<string, string | number>[]
  category: string
  series: Series[]
  height?: number
  labelFormat?: (value: string) => string
  ariaLabel: string
}

function ChartTooltip({ active, label, payload, series, labelFormat }: TooltipLike & { series: Series[]; labelFormat: (value: string) => string }) {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-lg bg-popover px-3 py-2 text-xs shadow-md ring-1 ring-foreground/10">
      <div className="mb-1 text-muted-foreground">{labelFormat(String(label))}</div>
      {payload.map((item) => {
        const match = series.find((entry) => entry.key === item.dataKey)
        return (
          <div key={String(item.dataKey)} className="flex items-center gap-2">
            <span className="h-0.5 w-3 rounded-full" style={{ background: match?.color }} aria-hidden />
            <span className="tabular font-semibold text-foreground">{formatInteger(Number(item.value))}</span>
            <span className="text-muted-foreground">{match?.name}</span>
          </div>
        )
      })}
    </div>
  )
}

/** Columns from one zero baseline. One series needs no legend; several get one plus the tooltip. */
export function ColumnChart({ data, category, series, height = 240, labelFormat = (value) => value, ariaLabel }: ColumnChartProps) {
  const single = series.length === 1
  return (
    <figure aria-label={ariaLabel} className="flex flex-col gap-3">
      {!single && <Legend items={series} />}
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 18, right: 4, bottom: 0, left: 0 }} barGap={2} barCategoryGap="28%">
            <CartesianGrid vertical={false} stroke="var(--viz-grid)" />
            <XAxis dataKey={category} tickFormatter={labelFormat} tickLine={false} axisLine={{ stroke: 'var(--viz-axis)' }} tick={{ fill: 'var(--viz-muted)', fontSize: 12 }} />
            <YAxis width={36} allowDecimals={false} tickLine={false} axisLine={false} tick={{ fill: 'var(--viz-muted)', fontSize: 12 }} />
            <Tooltip cursor={{ fill: 'var(--muted)' }} content={(props) => <ChartTooltip {...(props as unknown as TooltipLike)} series={series} labelFormat={labelFormat} />} />
            {series.map((item) => (
              <Bar key={item.key} dataKey={item.key} name={item.name} fill={item.color} radius={[4, 4, 0, 0]} maxBarSize={24} isAnimationActive={false}>
                {single && <LabelList dataKey={item.key} position="top" fill="var(--foreground)" fontSize={12} />}
              </Bar>
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </figure>
  )
}

/** Signed contributions around zero: warm raises the score, cool lowers it; values stay in ink. */
export function ContributionChart({ items }: { items: ExplanationItem[] }) {
  const max = Math.max(1e-9, ...items.map((item) => Math.abs(item.contribution ?? 0)))
  return (
    <div className="flex flex-col gap-3">
      <Legend
        items={[
          { name: 'Skoru yükseltiyor', color: 'var(--raise)' },
          { name: 'Skoru düşürüyor', color: 'var(--lower)' },
        ]}
      />
      <ul className="flex flex-col gap-2">
        {items.map((item) => {
          const contribution = item.contribution ?? 0
          const width = `${(Math.abs(contribution) / max) * 50}%`
          const raises = contribution >= 0
          return (
            <li key={item.feature} className="grid grid-cols-[minmax(0,1fr)_minmax(5rem,9rem)_3.5rem] items-center gap-3 text-sm" title={`${item.feature} = ${formatNumber(item.value)}`}>
              <span className="min-w-0">
                <span className="line-clamp-2 leading-snug">{item.name}</span>
                <span className="tabular block truncate text-xs text-muted-foreground">değer {formatNumber(item.value)}</span>
              </span>
              <span className="relative h-2.5">
                <span className="absolute inset-y-[-3px] left-1/2 w-px bg-viz-axis" aria-hidden />
                <span
                  className={cn('absolute inset-y-0', raises ? 'left-1/2 rounded-r-[4px] bg-raise' : 'right-1/2 rounded-l-[4px] bg-lower')}
                  style={{ width }}
                />
              </span>
              <span className="tabular text-right font-medium">
                {raises ? '+' : '−'}
                {Math.abs(contribution).toLocaleString('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </span>
            </li>
          )
        })}
      </ul>
    </div>
  )
}
