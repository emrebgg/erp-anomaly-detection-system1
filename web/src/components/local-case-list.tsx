import { ArrowRight, FileText } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { CASE_STATUS, type CaseList } from '@/lib/local-workspace'

export function CaseRows({ data }: { data: CaseList }) {
  return <div className="workspace-case-list">{data.items.map(item => <Link key={item.id} to={`/dosyalar/${item.id}`} className="workspace-case-row">
    <span className="workspace-case-icon"><FileText size={20} strokeWidth={1.6} aria-hidden="true" /></span>
    <span className="min-w-0 flex-1"><span className="block break-words text-sm font-medium">{item.title}</span><span className="mt-1 block text-xs text-muted-foreground">{new Date(item.updated_at).toLocaleString('tr-TR', { dateStyle: 'medium', timeStyle: 'short' })}{item.origin === 'backup' ? ' · Yedekten aktarıldı' : ''}</span></span>
    <Badge variant="outline" className={item.status === 'awaiting_documents' ? 'border-amber-300 text-amber-800 dark:text-amber-300' : item.status === 'closed' ? 'text-muted-foreground' : 'border-teal-300 text-teal-800 dark:text-teal-300'}>{CASE_STATUS[item.status]}</Badge>
    <ArrowRight size={16} className="shrink-0 text-muted-foreground" aria-hidden="true" />
  </Link>)}</div>
}
