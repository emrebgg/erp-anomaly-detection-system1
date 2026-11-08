import { QueryClient, useQuery, keepPreviousData } from '@tanstack/react-query'
import { endpoints } from './api/endpoints'
import { ApiError } from './api/client'
import type { CaseStatus } from './api/types'

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      refetchOnWindowFocus: true,
      retry: (n, e) => n < 2 && !(e instanceof ApiError && e.status >= 400 && e.status < 500),
    },
  },
})

export const qk = {
  profile: ['profile'] as const,
  health: ['health'] as const,
  model: ['model-status'] as const,
  coverage: ['coverage'] as const,
  examples: ['examples'] as const,
  catalog: ['catalog'] as const,
  cases: (p: object) => ['cases', p] as const,
  case: (id: string) => ['case', id] as const,
  moduleSource: (m: string) => ['module-source', m] as const,
}

export const useProfile = () =>
  useQuery({ queryKey: qk.profile, queryFn: ({ signal }) => endpoints.profile({ signal }), refetchInterval: 30_000, staleTime: 25_000 })

export const useHealth = (poll = true) =>
  useQuery({
    queryKey: qk.health,
    queryFn: ({ signal }) => endpoints.health({ signal }),
    refetchInterval: poll ? 12_000 : false,
    retry: 0,
  })

export const useModelStatus = () =>
  useQuery({ queryKey: qk.model, queryFn: ({ signal }) => endpoints.modelStatus({ signal }), refetchInterval: 60_000, staleTime: 50_000 })

export const useCoverage = () => useQuery({ queryKey: qk.coverage, queryFn: endpoints.coverage, staleTime: Infinity })
export const useExamples = () => useQuery({ queryKey: qk.examples, queryFn: endpoints.examples, staleTime: Infinity })
export const useCatalog = () => useQuery({ queryKey: qk.catalog, queryFn: endpoints.catalog, staleTime: Infinity })

export const useCases = (p: { q?: string; status?: CaseStatus | ''; limit?: number; offset?: number }) =>
  useQuery({
    queryKey: qk.cases(p),
    queryFn: ({ signal }) => endpoints.cases.list(p, { signal }),
    placeholderData: keepPreviousData,
  })

export const useCase = (id: string | undefined) =>
  useQuery({ queryKey: qk.case(id ?? ''), queryFn: () => endpoints.cases.get(id!), enabled: !!id })

export function invalidateCases() {
  queryClient.invalidateQueries({ queryKey: ['cases'] })
  queryClient.invalidateQueries({ queryKey: qk.health })
}

export async function fetchAllCases() {
  const first = await endpoints.cases.list({ limit: 100, offset: 0 })
  const items = [...first.items]
  for (let off = 100; off < first.total && off < 2000; off += 100) {
    const page = await endpoints.cases.list({ limit: 100, offset: off })
    items.push(...page.items)
  }
  return { ...first, items }
}

export const useAllCases = () => useQuery({ queryKey: ['cases', 'all'], queryFn: fetchAllCases, staleTime: 20_000 })
