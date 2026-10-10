import { Download, Search } from 'lucide-react'
import { useEffect, useState } from 'react'

import { Loadable, Pagination, Section } from '@/components/primitives'
import { EntriesTable } from '@/components/tables'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useApp } from '@/context/app-state'
import { useApi } from '@/hooks/use-api'
import { entriesUrl, type EntryPage } from '@/lib/api'
import { formatInteger } from '@/lib/format'

export interface TierFilter {
  key: string
  name: string
}

const SORTS = [
  { key: '-score', name: 'Skor (yüksekten)' },
  { key: 'score', name: 'Skor (düşükten)' },
  { key: '-entered', name: 'Giriş zamanı (yeniden)' },
  { key: 'entered', name: 'Giriş zamanı (eskiden)' },
  { key: '-gross', name: 'Tutar (büyükten)' },
]
const REVIEW_FILTERS = [
  { key: 'any', name: 'Tüm kararlar' },
  { key: 'open', name: 'Karar bekleyen' },
  { key: 'done', name: 'Karar verilen' },
]
const PAGE_SIZE = 25

/** One filter row scoping the table below it: risk tier, review state, search and sort. */
export function EntryBrowser(props: { title: string; description: string; tiers: TierFilter[]; initialTier: string }) {
  const { dataset } = useApp()
  // A different data set starts from a clean filter state.
  return <Browser key={dataset} dataset={dataset} {...props} />
}

function Browser({ dataset, title, description, tiers, initialTier }: { dataset: string; title: string; description: string; tiers: TierFilter[]; initialTier: string }) {
  const [tier, setTier] = useState(initialTier)
  const [review, setReview] = useState('any')
  const [sort, setSort] = useState('-score')
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)

  // Typing should not fire a request per keystroke.
  useEffect(() => {
    const timer = setTimeout(() => {
      setQuery(search)
      setPage(1)
    }, 250)
    return () => clearTimeout(timer)
  }, [search])
  const filter = (apply: (value: string) => void) => (value: string) => {
    apply(value)
    setPage(1)
  }

  const state = useApi<EntryPage>(entriesUrl(dataset, { tier, review, sort, q: query, page, page_size: PAGE_SIZE }))
  return (
    <Section
      title={title}
      description={description}
      action={
        <Button variant="outline" size="sm" asChild>
          <a href={`/api/datasets/${encodeURIComponent(dataset)}/export.csv?tier=${tier}`}>
            <Download /> CSV indir
          </a>
        </Button>
      }
    >
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <div className="flex flex-wrap gap-1" role="group" aria-label="Risk seviyesi">
          {tiers.map((item) => (
            <Button key={item.key} size="sm" variant={tier === item.key ? 'default' : 'outline'} aria-pressed={tier === item.key} onClick={() => filter(setTier)(item.key)}>
              {item.name}
            </Button>
          ))}
        </div>
        <Select value={review} onValueChange={filter(setReview)}>
          <SelectTrigger size="sm" aria-label="Karar durumu">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {REVIEW_FILTERS.map((item) => (
              <SelectItem key={item.key} value={item.key}>
                {item.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Select value={sort} onValueChange={filter(setSort)}>
          <SelectTrigger size="sm" aria-label="Sıralama">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {SORTS.map((item) => (
              <SelectItem key={item.key} value={item.key}>
                {item.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <div className="relative ml-auto w-full sm:w-64">
          <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Fiş, kullanıcı, açıklama ara" className="h-7 pl-8" aria-label="Ara" />
        </div>
      </div>
      <Loadable state={state} rows={8}>
        {(result) => (
          <>
            <p className="mb-2 text-sm text-muted-foreground">{formatInteger(result.total)} fiş</p>
            <EntriesTable rows={result.items} />
            <Pagination page={result.page} pageSize={result.page_size} total={result.total} onPage={setPage} />
          </>
        )}
      </Loadable>
    </Section>
  )
}
