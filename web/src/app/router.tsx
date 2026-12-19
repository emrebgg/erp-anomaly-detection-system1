import { lazy } from 'react'
import { createBrowserRouter, Navigate } from 'react-router'
import { Layout } from '@/components/shell/Layout'
import { AdminOnly } from '@/components/shell/AdminOnly'
import { usePrefs } from '@/stores/prefs'
import { RouteError } from './RouteError'

const StartPage = lazy(() => import('@/features/start/StartPage'))
const Focus = lazy(() => import('@/features/focus/FocusPage'))
const ErpAudit = lazy(() => import('@/features/erpAudit/ErpAuditPage'))
const Home = lazy(() => import('@/features/home/HomePage'))
const Dataset = lazy(() => import('@/features/dataset/DatasetPage'))
const FullDataset = lazy(() => import('@/features/dataset/FullDatasetPage'))
const Library = lazy(() => import('@/features/dataset/LibraryPage'))
const Performance = lazy(() => import('@/features/dataset/PerformancePage'))
const ResearchHub = lazy(() => import('@/features/research/ResearchHubPage'))
const Research = lazy(() => import('@/features/dataset/ResearchDesk'))
const LiveInvoices = lazy(() => import('@/features/dataset/LiveInvoicesPage'))
const InvoiceDossiers = lazy(() => import('@/features/invoiceWorkflow/InvoiceDossiersPage'))
const Researcher = lazy(() => import('@/features/researcherEvaluation/ResearcherPage'))
const Review = lazy(() => import('@/features/review/ReviewPage'))
const Cases = lazy(() => import('@/features/cases/CasesPage'))
const CaseDetail = lazy(() => import('@/features/cases/CaseDetailPage'))
const Evaluation = lazy(() => import('@/features/evaluation/EvaluationPage'))
const Comparison = lazy(() => import('@/features/evaluation/ComparisonPage'))
const Legislation = lazy(() => import('@/features/legislation/LegislationPage'))
const Help = lazy(() => import('@/features/help/HelpPage'))
const Preferences = lazy(() => import('@/features/help/PreferencesPage'))
const Showcase = import.meta.env.DEV ? lazy(() => import('@/features/dev/Showcase')) : null

function ModeIndex() {
  const mode = usePrefs((s) => s.mode)
  return mode === 'user' ? <Navigate to="/basla" replace /> : <Focus />
}

export const router = createBrowserRouter([
  {
    path: '/',
    element: <Layout />,
    errorElement: <RouteError />,
    children: [
      { index: true, element: <ModeIndex /> },
      { path: 'basla', element: <StartPage /> },
      { path: 'erp-denetimi', element: <ErpAudit /> },
      { path: 'baslangic', element: <AdminOnly><Home /></AdminOnly> },
      { path: 'arastirma', element: <AdminOnly><ResearchHub /></AdminOnly> },
      { path: 'veri-analizi', element: <AdminOnly><Dataset /></AdminOnly> },
      { path: 'tam-veri-analizi', element: <AdminOnly><FullDataset /></AdminOnly> },
      { path: 'veri-kutuphanesi', element: <AdminOnly><Library /></AdminOnly> },
      { path: 'model-basarimi', element: <AdminOnly><Performance /></AdminOnly> },
      { path: 'arastirma-masasi', element: <AdminOnly><Research /></AdminOnly> },
      { path: 'canli-fatura-analizi', element: <AdminOnly><LiveInvoices /></AdminOnly> },
      { path: 'fatura-dosyalari', element: <AdminOnly><InvoiceDossiers /></AdminOnly> },
      { path: 'arastirmaci-kontrolu', element: <AdminOnly><Researcher /></AdminOnly> },
      { path: 'satin-alma-inceleme', element: <Review key="procurement" module="procurement" /> },
      { path: 'ihale-inceleme', element: <Review key="tender" module="tender" /> },
      { path: 'sozlesme-inceleme', element: <Review key="contract" module="contract" /> },
      { path: 'odeme-mutabakat', element: <Review key="payment" module="payment" /> },
      { path: 'yillik-alim-siniri', element: <Review key="budget" module="budget" /> },
      { path: 'dosyalar', element: <Cases /> },
      { path: 'dosyalar/:id', element: <CaseDetail /> },
      { path: 'degerlendirme', element: <AdminOnly><Evaluation /></AdminOnly> },
      { path: 'degerlendirme/karsilastir', element: <AdminOnly><Comparison /></AdminOnly> },
      { path: 'mevzuat', element: <Legislation /> },
      { path: 'yardim', element: <Help /> },
      { path: 'tercihler', element: <Preferences /> },
      ...(Showcase ? [{ path: '_ui', element: <Showcase /> }] : []),
      { path: '*', element: <Navigate to="/" replace /> },
    ],
  },
])
