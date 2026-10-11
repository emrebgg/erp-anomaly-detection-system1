import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'

import { AppShell } from '@/components/layout/app-shell'
import { ErrorBlock, LoadingBlock } from '@/components/primitives'
import { TooltipProvider } from '@/components/ui/tooltip'
import { AppProvider } from '@/context/app-context'
import { useApp } from '@/context/app-state'

const DashboardPage = lazy(() => import('@/pages/dashboard').then((module) => ({ default: module.DashboardPage })))
const EntryDetailPage = lazy(() => import('@/pages/entry-detail').then((module) => ({ default: module.EntryDetailPage })))
const LegislationPage = lazy(() => import('@/pages/legislation').then((module) => ({ default: module.LegislationPage })))
const ReportsPage = lazy(() => import('@/pages/reports').then((module) => ({ default: module.ReportsPage })))
const ReviewQueuePage = lazy(() => import('@/pages/review-queue').then((module) => ({ default: module.ReviewQueuePage })))
const TransactionsPage = lazy(() => import('@/pages/transactions').then((module) => ({ default: module.TransactionsPage })))
const RealDataPage = lazy(() => import('@/pages/real-data').then((module) => ({ default: module.RealDataPage })))

function Pages() {
  const { metaError, meta, reloadMeta } = useApp()
  // Without the released model files no page has anything to show; say so once, in place.
  if (metaError && !meta) {
    return (
      <main className="mx-auto max-w-2xl p-6">
        <ErrorBlock error={metaError} onRetry={reloadMeta} />
      </main>
    )
  }
  return (
    <Suspense fallback={<main className="mx-auto w-full max-w-2xl p-6"><LoadingBlock rows={6} /></main>}>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<DashboardPage />} />
          <Route path="islemler" element={<TransactionsPage />} />
          <Route path="gercek-veri" element={<RealDataPage />} />
          <Route path="inceleme" element={<ReviewQueuePage />} />
          <Route path="inceleme/:entryId" element={<EntryDetailPage />} />
          <Route path="mevzuat" element={<LegislationPage />} />
          <Route path="raporlar" element={<ReportsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </Suspense>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AppProvider>
        <TooltipProvider>
          <Pages />
        </TooltipProvider>
      </AppProvider>
    </BrowserRouter>
  )
}
