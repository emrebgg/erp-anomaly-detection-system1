import { ArrowRight } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { ReviewBadge, RiskBadge } from '@/components/badges'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import type { EntryRow, Line } from '@/lib/api'
import { formatAmount, formatDateTime, formatPercent, formatScore } from '@/lib/format'
import { entryPath } from '@/lib/verdicts'

export function EmptyRow({ columns, children }: { columns: number; children: ReactNode }) {
  return (
    <TableRow>
      <TableCell colSpan={columns} className="py-8 text-center text-muted-foreground">
        {children}
      </TableCell>
    </TableRow>
  )
}

/** Queue rows. `extra` adds columns for the labelled benchmark report only. */
export function EntriesTable<T extends EntryRow>({ rows, compact = false, extra }: { rows: T[]; compact?: boolean; extra?: { header: string; cell: (row: T) => ReactNode }[] }) {
  const columns = (compact ? 6 : 9) + (extra?.length ?? 0)
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Fiş</TableHead>
          <TableHead className="text-right">Skor</TableHead>
          <TableHead>Risk</TableHead>
          {!compact && <TableHead>Alarm kanalı</TableHead>}
          <TableHead>Kullanıcı</TableHead>
          <TableHead>Giriş zamanı</TableHead>
          {!compact && <TableHead className="text-right">Tutar</TableHead>}
          {!compact && <TableHead>Karar</TableHead>}
          {extra?.map((column) => <TableHead key={column.header}>{column.header}</TableHead>)}
          <TableHead className="text-right">
            <span className="sr-only">Aç</span>
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.length === 0 && <EmptyRow columns={columns}>Bu görünümde kayıt yok.</EmptyRow>}
        {rows.map((row) => (
          <TableRow key={row.entry_id}>
            <TableCell className="font-medium">
              <Link to={entryPath(row.entry_id)} className="underline-offset-4 hover:underline">
                {row.entry_id}
              </Link>
              {!compact && row.text && <span className="ml-2 text-muted-foreground">{row.text}</span>}
            </TableCell>
            <TableCell className="tabular text-right">{formatScore(row.score)}</TableCell>
            <TableCell>
              <RiskBadge tier={row.tier} />
            </TableCell>
            {!compact && <TableCell className="text-muted-foreground">{row.detector_label}</TableCell>}
            <TableCell>{row.user ?? '–'}</TableCell>
            <TableCell className="tabular whitespace-nowrap">{formatDateTime(row.entered)}</TableCell>
            {!compact && <TableCell className="tabular text-right">{formatAmount(row.gross)}</TableCell>}
            {!compact && (
              <TableCell>
                <ReviewBadge verdict={row.review} />
              </TableCell>
            )}
            {extra?.map((column) => <TableCell key={column.header}>{column.cell(row)}</TableCell>)}
            <TableCell className="text-right">
              <Link to={entryPath(row.entry_id)} className="inline-flex items-center gap-1 font-medium whitespace-nowrap underline-offset-4 hover:underline">
                İncele <ArrowRight className="size-3.5" aria-hidden />
              </Link>
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

export function LinesTable({ lines }: { lines: Line[] }) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Hesap</TableHead>
          <TableHead className="text-right">Borç</TableHead>
          <TableHead className="text-right">Alacak</TableHead>
          <TableHead>Kullanıcı</TableHead>
          <TableHead className="text-right">Vergi oranı</TableHead>
          <TableHead>Açıklama</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {lines.map((line, index) => (
          <TableRow key={index}>
            <TableCell>
              <span className="tabular font-medium">{line.gl_account}</span>
              {line.gl_account_name && <span className="ml-2 text-muted-foreground">{line.gl_account_name}</span>}
            </TableCell>
            <TableCell className="tabular text-right">{line.cd_flag === 'D' ? formatAmount(line.amount) : ''}</TableCell>
            <TableCell className="tabular text-right">{line.cd_flag === 'C' ? formatAmount(line.amount) : ''}</TableCell>
            <TableCell>{line.user ?? '–'}</TableCell>
            <TableCell className="tabular text-right">{formatPercent(line.tax_rate, 0)}</TableCell>
            <TableCell className="text-muted-foreground">{line.text ?? ''}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
