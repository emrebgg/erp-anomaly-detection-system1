import { lazy } from 'react'
import { createBrowserRouter, Navigate } from 'react-router'
import { Layout } from '@/components/shell/Layout'
import { RouteError } from './RouteError'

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

export const router = createBrowserRouter([
  {
    path: '/',
    element: <Layout />,
    errorElement: <RouteError />,
    children: [
      { index: true, element: <Focus /> },
      { path: 'erp-denetimi', element: <ErpAudit /> },
      { path: 'baslangic', element: <Home /> },
      { path: 'arastirma', element: <ResearchHub /> },
      { path: 'veri-analizi', element: <Dataset /> },
      { path: 'tam-veri-analizi', element: <FullDataset /> },
      { path: 'veri-kutuphanesi', element: <Library /> },
      { path: 'model-basarimi', element: <Performance /> },
      { path: 'arastirma-masasi', element: <Research /> },
      { path: 'canli-fatura-analizi', element: <LiveInvoices /> },
      { path: 'fatura-dosyalari', element: <InvoiceDossiers /> },
      { path: 'arastirmaci-kontrolu', element: <Researcher /> },
      { path: 'satin-alma-inceleme', element: <Review key="procurement" module="procurement" /> },
      { path: 'ihale-inceleme', element: <Review key="tender" module="tender" /> },
      { path: 'sozlesme-inceleme', element: <Review key="contract" module="contract" /> },
      { path: 'odeme-mutabakat', element: <Review key="payment" module="payment" /> },
      { path: 'yillik-alim-siniri', element: <Review key="budget" module="budget" /> },
      { path: 'dosyalar', element: <Cases /> },
      { path: 'dosyalar/:id', element: <CaseDetail /> },
      { path: 'degerlendirme', element: <Evaluation /> },
      { path: 'degerlendirme/karsilastir', element: <Comparison /> },
      { path: 'mevzuat', element: <Legislation /> },
      { path: 'yardim', element: <Help /> },
      { path: 'tercihler', element: <Preferences /> },
      ...(Showcase ? [{ path: '_ui', element: <Showcase /> }] : []),
      { path: '*', element: <Navigate to="/" replace /> },
    ],
  },
])
