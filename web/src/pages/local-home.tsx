import { ArrowDownToLine, ArrowRight, BookOpen, Building2, ChevronDown, FileCheck2, FileSearch, Files, FileSpreadsheet, FolderOpen, HandCoins, Landmark, Layers3, ShieldCheck, WalletCards } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useState } from 'react'
import { CaseRows } from '@/components/local-case-list'
import { Loadable } from '@/components/primitives'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/use-api'
import { clearLocalDraft, getLocalDraft, isCaseList, type LocalHealth } from '@/lib/local-workspace'

const reviewTypes = [
  { to: '/ihale-inceleme', title: 'İhale süreci', description: 'İhale adımları ve belge tutarlılığı', Icon: Landmark },
  { to: '/sozlesme-inceleme', title: 'Sözleşme uygulaması', description: 'İş artışı, teslim ve kabul kayıtları', Icon: HandCoins },
  { to: '/odeme-mutabakat', title: 'Banka / ERP mutabakatı', description: 'Banka hareketleri ve ödeme eşleşmeleri', Icon: WalletCards },
  { to: '/yillik-alim-siniri', title: 'Yıllık alım sınırı', description: 'Ödenek ve yıl içindeki alımlar', Icon: Building2 },
]

export function LocalHome() {
  const [today] = useState(() => new Date().toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', year: 'numeric' }))
  const state = useApi<unknown>('/api/operator/cases?limit=5')
  const health = useApi<LocalHealth>('/api/operator/health')
  const checked = { ...state, data: isCaseList(state.data) ? state.data : undefined, error: state.error ?? (state.data && !isCaseList(state.data) ? new Error('Dosya listesi okunamadı.') : undefined) }
  const draft = getLocalDraft()
  const hasDraft = draft && (draft.result || [draft.input.orders, draft.input.invoices, draft.input.payments, draft.input.receipts].some(rows => rows.length > 0))

  return <div className="workspace-home" data-testid="local-home">
    <div className="workspace-page-intro"><div><p className="workspace-eyebrow">SATIN ALMA İNCELEME MASASI</p><h1>Her bulgunun bir dayanağı olsun.</h1><p>Kayıtlarınızı bir araya getirin, bulguları belgeleriyle takip edin.</p></div><span className="workspace-date">{today}</span></div>

    <section className="workspace-hero" aria-labelledby="start-title">
      <div className="workspace-hero-copy"><span className="workspace-section-label"><FileSearch size={15} aria-hidden="true" />KAYITTAN KANITA</span><h2 id="start-title">Satın alma kayıtlarınız,<br /><span>aynı inceleme dosyasında.</span></h2><p>Sipariş, fatura, ödeme ve kabul kayıtlarını birlikte kontrol edin. Eksik belgeleri görün, incelemenizi kaydedip takibe alın.</p><div className="workspace-hero-actions"><Button asChild size="lg"><Link to="/satin-alma-inceleme"><FileSearch />{hasDraft ? 'İncelemeye devam et' : 'Dosyamı incele'}<ArrowRight /></Link></Button><Button asChild variant="outline" size="lg"><Link to="/satin-alma-inceleme?example=line_signals" onClick={event => { if (!clearLocalDraft()) event.preventDefault() }}>Örnekle dene</Link></Button></div><span className="workspace-format-note"><FileSpreadsheet size={14} aria-hidden="true" />Excel veya JSON · En fazla 1 MB</span></div>
      <div className="workspace-evidence" aria-label="İnceleme akışı: kayıtlar, bulgular ve dayanaklar">
        <div className="workspace-evidence-head"><span>İNCELEME AKIŞI</span><Layers3 size={16} aria-hidden="true" /></div>
        <div className="workspace-evidence-step"><span className="workspace-evidence-icon"><Files size={20} aria-hidden="true" /></span><div><strong>Kayıtları birleştirin</strong><small>Sipariş · Fatura · Ödeme · Kabul</small></div><span className="workspace-step-number">01</span></div>
        <div className="workspace-evidence-step"><span className="workspace-evidence-icon"><FileSearch size={20} aria-hidden="true" /></span><div><strong>Bulguları inceleyin</strong><small>Tutarsızlıklar ve eksik belgeler</small></div><span className="workspace-step-number">02</span></div>
        <div className="workspace-evidence-step"><span className="workspace-evidence-icon"><FileCheck2 size={20} aria-hidden="true" /></span><div><strong>Dayanağıyla kaydedin</strong><small>Kaynaklar, notlar ve sonraki adımlar</small></div><span className="workspace-step-number">03</span></div>
        <div className="workspace-evidence-foot"><ShieldCheck size={15} aria-hidden="true" />Kayıtlar bu bilgisayarda saklanır.</div>
      </div>
    </section>

    {health.data?.sources?.ready === false && <div role="alert" className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950 dark:bg-amber-950/30 dark:text-amber-200">Mevzuat dosyaları doğrulanamadı. İnceleme yapmadan önce <Link to="/yardim" className="underline">kurulum durumunu kontrol edin.</Link></div>}
    {health.error && <div role="alert" className="rounded-xl border p-4 text-sm">Uygulama durumu alınamadı. <button type="button" onClick={health.reload} className="font-medium underline">Yeniden kontrol et</button></div>}

    <section aria-labelledby="review-types-title"><div className="workspace-section-heading"><div><h2 id="review-types-title">Diğer inceleme alanları</h2><p>Kontrol etmek istediğiniz sürece doğrudan geçin.</p></div></div><div className="workspace-review-grid">{reviewTypes.map(({ to, title, description, Icon }) => <Link key={to} to={to} className="workspace-review-card"><Icon size={22} strokeWidth={1.6} aria-hidden="true" /><h3>{title}</h3><p>{description}</p><ArrowRight className="workspace-review-arrow" size={17} aria-hidden="true" /></Link>)}</div></section>

    <div className="workspace-home-bottom">
      <section aria-labelledby="recent-title"><div className="workspace-section-heading"><h2 id="recent-title">Son incelemeler{checked.data ? <span className="workspace-count">{checked.data.total}</span> : null}</h2><Link to="/dosyalar">Tümünü gör<ArrowRight size={14} aria-hidden="true" /></Link></div><Loadable state={checked} rows={3}>{data => data.items.length ? <CaseRows data={data} /> : <div className="workspace-empty"><span className="workspace-empty-icon"><FolderOpen size={27} strokeWidth={1.4} aria-hidden="true" /></span><h3>İlk incelemeniz için hazır.</h3><p>Henüz kaydedilmiş inceleme yok. Dosyanızı inceleyip “İncelemeyi kaydet” düğmesiyle burada takibe alın.</p><Link to="/satin-alma-inceleme">Yeni inceleme aç<ArrowRight size={15} aria-hidden="true" /></Link></div>}</Loadable></section>

      <section className="workspace-quick-start" aria-labelledby="first-review-title" data-testid="first-review-guide"><span className="workspace-guide-icon"><BookOpen size={19} aria-hidden="true" /></span><h2 id="first-review-title">İlk incelemeniz için</h2><p>Dosyanızı üç adımda hazırlayın.</p><ol><li><span>1</span><div><a download href="/api/procurement-legal/templates/blank">Boş Excel şablonunu indirin<ArrowDownToLine size={14} aria-hidden="true" /></a><p>Kayıtları, kurum kapsamını ve işlem tarihlerini ekleyin.</p></div></li><li><span>2</span><div><Link to="/satin-alma-inceleme">Dosyanızı yükleyip incelemeyi başlatın</Link><p>Bulguları ve ilgili kayıtları birlikte inceleyin.</p></div></li><li><span>3</span><div><strong>Kaydedin ve takibe alın</strong><p>Not ekleyin, rapor alın ve yedeğinizi saklayın.</p></div></li></ol><details className="workspace-guide-details"><summary>Mevzuat ve yazılı açıklamalar<ChevronDown size={14} aria-hidden="true" /></summary><p>Mevzuat yalnız doğrulanmış seçili hükümler ve tarih aralıklarıyla kullanılır. Kaynak dosyasının okunabilmesi güncellik onayı değildir.</p><Link to="/mevzuat">Hükümlerin tarih ve kapsam sınırlarını görün.</Link><p>Yazılı LLM açıklaması için <Link to="/yardim#yerel-model">yerel modelin kurulu ve açık olması</Link> gerekir. Kayıt ve süreç hesapları modelsiz çalışır; ML için ayrı geçmiş dosyası ve kalibrasyon başlangıcı gerekir.</p></details></section>
    </div>
    <div className="workspace-scope-note"><ShieldCheck size={17} aria-hidden="true" /><p>Bulgular inceleme adayıdır; tek başına mevzuat ihlali veya kesin hukuki karar sayılmaz. Dosyalar yalnız kaydettiğinizde bu bilgisayarda saklanır. Kaydedilmemiş çalışma sayfa yenilendiğinde kaybolur.</p></div>
  </div>
}
