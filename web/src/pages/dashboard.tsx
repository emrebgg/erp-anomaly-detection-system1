import { ArrowRight, Info } from 'lucide-react'
import { Link } from 'react-router-dom'

import { ColumnChart } from '@/components/lazy-charts'
import { PageHeader } from '@/components/layout/app-shell'
import { BarList, ChartCard, Loadable, Meter, Section, StatTile } from '@/components/primitives'
import { EntriesTable } from '@/components/tables'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useApp } from '@/context/app-state'
import { useApi } from '@/hooks/use-api'
import type { Summary } from '@/lib/api'
import { formatAmount, formatDateTime, formatInteger, formatMonth } from '@/lib/format'

export function DashboardPage() {
  const { dataset, meta } = useApp()
  const state = useApi<Summary>(`/api/datasets/${encodeURIComponent(dataset)}/summary`)
  const high = meta?.tiers.find((tier) => tier.key === 'high')
  return (
    <>
      <PageHeader title="Genel risk özeti" description="Tamamlanmış muhasebe fişlerinin geriye dönük denetimi. Risk seviyeleri, doğrulama döneminde dondurulmuş üç eşikten gelir." />
      <Loadable state={state} rows={6}>
        {(summary) => (
          <div className="flex flex-col gap-5">
            <p className="text-sm text-muted-foreground">
              {summary.dataset.name} · bilgi kesim zamanı {formatDateTime(summary.dataset.audit_as_of)}
              {meta && ` · ${meta.model.feature_count} özellikli model ve ${meta.model.components.length - 1} açık kontrol`}
            </p>
            {summary.dataset.warnings.map((warning) => (
              <Alert key={warning}>
                <Info />
                <AlertTitle>Yüklenen dosya hakkında</AlertTitle>
                <AlertDescription>{warning}</AlertDescription>
              </Alert>
            ))}
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
              <StatTile label="Toplam fiş" value={formatInteger(summary.total)} />
              <StatTile
                label="Şüpheli fiş"
                value={formatInteger(summary.alarms)}
                hint={`Yüksek ve orta risk · her 1.000 fişte ${((summary.alarms / Math.max(1, summary.total)) * 1000).toLocaleString('tr-TR', { maximumFractionDigits: 1 })}`}
              />
              <StatTile label="Yüksek risk" value={formatInteger(summary.tiers.high)} hint={high ? `Skor ≥ ${high.threshold.toLocaleString('tr-TR', { maximumFractionDigits: 3 })}` : undefined} />
              <StatTile label="İzleme listesi" value={formatInteger(summary.tiers.watch)} hint="Alarm eşiğinin altında, kapsamlı incelemede" />
              <StatTile label="Karar verilen" value={`${formatInteger(summary.reviewed_alarms)} / ${formatInteger(summary.alarms)}`} hint="Şüpheli fişlerde denetçi kararı">
                <Meter value={summary.reviewed_alarms} max={summary.alarms} label="Karar verilen şüpheli fişlerin payı" />
              </StatTile>
            </div>
            <div className="grid gap-4 lg:grid-cols-3">
              <ChartCard
                className="lg:col-span-2"
                title="Aylara göre şüpheli fiş"
                description="Fişin sisteme giriş ayına göre yüksek ve orta riskli fiş sayısı."
                chart={<ColumnChart data={summary.by_month} category="month" series={[{ key: 'alarms', name: 'Şüpheli fiş', color: 'var(--series-1)' }]} height={330} labelFormat={formatMonth} ariaLabel="Aylara göre şüpheli fiş sayısı" />}
                table={
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Ay</TableHead>
                        <TableHead className="text-right">Şüpheli fiş</TableHead>
                        <TableHead className="text-right">Toplam fiş</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {summary.by_month.map((row) => (
                        <TableRow key={row.month}>
                          <TableCell>{formatMonth(row.month)}</TableCell>
                          <TableCell className="tabular text-right">{formatInteger(row.alarms)}</TableCell>
                          <TableCell className="tabular text-right">{formatInteger(row.entries)}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                }
              />
              <div className="flex flex-col gap-4">
                <Section title="Alarm kanalı" description="Şüpheli fişi en yüksek skorla işaretleyen kanal.">
                  <BarList unit="fiş" items={summary.by_channel.map((item) => ({ key: item.detector, name: item.name, value: item.alarms }))} />
                </Section>
                <Section title="Kullanıcıya göre şüpheli fiş" description={`Şüpheli fişlerin toplam borç tutarı ${formatAmount(summary.alarm_gross)}.`}>
                  <BarList unit="fiş" items={summary.by_user.map((item) => ({ key: item.user, name: item.user, value: item.alarms, hint: `${formatInteger(item.entries)} fişten` }))} />
                </Section>
              </div>
            </div>
            <Section
              title="Şüpheli işlemler"
              description="En yüksek skorlu sekiz fiş."
              action={
                <Button variant="outline" size="sm" asChild>
                  <Link to="/inceleme">
                    Tüm kuyruk <ArrowRight />
                  </Link>
                </Button>
              }
            >
              <EntriesTable rows={summary.top} />
            </Section>
          </div>
        )}
      </Loadable>
    </>
  )
}
