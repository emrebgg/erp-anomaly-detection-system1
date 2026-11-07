"""Printable, script-restricted HTML. All record and note values are escaped."""
from html import escape
from secrets import token_urlsafe

STATUSES={'open':'Açık','in_review':'İnceleniyor','awaiting_documents':'Belge bekleniyor','closed':'Kapatıldı'}


def printable(case):
    from .history import is_historical, run_historical
    if is_historical(case['snapshot']['result']):
        html, csp = run_historical('report', case)
        notice = '<p class="notice">Arşiv incelemesi: bu rapor, kayıtlı eski motor ve mevzuat sürümüyle doğrulandı. Güncel değerlendirme için kayıtları yeniden inceleyin; eski sonuç değiştirilmedi.</p>'
        try: version = tuple(int(part) for part in str(case['snapshot'].get('app_version', '')).split('.'))
        except ValueError: version = ()
        if len(version) == 3 and (1, 0, 0) <= version < (1, 9, 2):
            notice += '<p class="notice">Önceki sürümlerde bazı kayıt durumları otomatik doldurulabiliyordu. Yeniden incelemeden önce durumları asıl kayıtlarla karşılaştırın; kaydedilen sonuç hangi durumların otomatik doldurulduğunu göstermeyebilir.</p>'
        return html.replace('<body>', '<body>' + notice, 1), csp
    from .validation import validate_snapshot
    validate_snapshot(case['snapshot'])
    result=case['snapshot']['result']; nonce=token_urlsafe(24)
    esc=lambda value: escape(str(value),quote=True)
    source={s['id']:s for s in result['sources']}
    facts={f['id']:f for f in result['facts']}
    claims={c['finding_id']:c for c in result['explanation']['claims']}
    dossier=result.get('legal_reasoning')
    tender=result.get('tender_review')
    contract=result.get('contract_review')
    payment=result.get('payment_review')
    budget=result.get('budget_review')
    if budget:
        from procurement_budget.runtime import validate_review as validate_budget
        validate_budget(budget,result['analysis_sha256'],result['context'])
    if payment:
        from .batching import validate_review
        validate_review('payment',payment,result['analysis_sha256'],result['context'])
    if contract:
        from .batching import validate_review
        validate_review('contract',contract,result['analysis_sha256'],result['context'])
    if tender:
        from .batching import validate_review
        validate_review('tender',tender,result['analysis_sha256'],result['context'])
    if dossier:
        from .batching import validate_dossier
        validate_dossier(dossier,result)
    reasoning={e['finding_id']:e for e in dossier['entries']} if dossier else {}
    records={e['id']:e for e in result['evidence']}
    states={'conditional_concern':'Koşullu aykırılık şüphesi','context_only':'Yalnız bağlam sağlayan hüküm',
            'insufficient_basis':'Hukuki dayanak tamamlanmadı','no_legal_basis':'Mevzuat eşlemesi yapılmadı'}
    parts=[]
    for finding in result['findings']:
        claim=claims.get(finding['id'])
        body=f'<p>{esc(claim["statement"] if claim else finding["observation"])}</p>'
        body+='<table><thead><tr><th>Hesaplanan olgu</th><th>Değer</th><th>İlgili kayıt kimlikleri</th></tr></thead><tbody>'
        for fid in finding['fact_ids']:
            fact=facts[fid]
            record_names=[records[e]['table']+' / '+str(records[e]['record']['id']) for e in fact['evidence_ids'] if e in records]
            body+=f'<tr><td>{esc(fact["label"])}</td><td>{esc(fact["value"])}</td><td class="small">{esc(", ".join(record_names))}</td></tr>'
        body+='</tbody></table>'
        entry=reasoning.get(finding['id'])
        if entry and dossier.get('generation'):
            body += '<p class="small">' + ('Bu bulguda yerel modelin seçimi kullanıldı.' if entry.get('selection_origin') == 'llm' else 'Bu bulgu hesaplanan olgu ve kaynaklarla hazırlandı.') + '</p>'
        if entry: body+=f'<p class="tag">Bulgu düzeyinde değerlendirme: {esc(states[entry["state"]])}</p>'
        if entry and entry['unmapped_reason']: body+=f'<p>{esc(entry["unmapped_reason"])}</p>'
        for ref in finding['legal_references']:
            s=source[ref['source_id']]; app=ref['applicability']
            argument=next((a for a in entry['arguments'] if a['source_id']==ref['source_id']),None) if entry else None
            state='Tarih ve kapsam için seçili kaynak' if app['eligibility']=='candidate' and app['temporal_status']=='verified' else 'Tarih veya kapsam dayanağı tamamlanmadı'
            role='<br>Bu dayanağın durumu: '+esc(states[argument['state']]) if argument else ''
            body+=f'<p class="small"><b>{esc(s["law"])} · {esc(s["article"])}</b>{role}<br>{esc(state)}<br><a href="{esc(s["url"])}" target="_blank" rel="noopener noreferrer">{esc(s["url"])}</a></p>'
            body+='<ul class="small">'+''.join('<li>'+esc(reason)+'</li>' for reason in app['reasons'])+'</ul>'
            body+=f'<p><b>Bulgu–hüküm bağlantısı:</b> {esc(ref.get("connection","Bağlantı açıklaması kayıtta yok."))}</p>'
            if argument:
                body+=f'<p><b>Hükmün koşulu · kaynak özeti:</b> {esc(argument["norm_paraphrase"])}</p>'
                body+=f'<p><b>Koşullu uygulama ve sınır:</b> {esc(argument["conditional_application"])}</p>'
                if argument['state'] in ('conditional_concern','context_only'):
                    for excerpt in argument['source_excerpts']:
                        body+=f'<blockquote class="small">{esc(excerpt["text"])}</blockquote>'
                body+=f'<p class="small">{esc(argument["mapping_limit"])}</p>'
        body+='<h3>Doğrulanması gereken eksik unsurlar</h3><ul>'+''.join('<li>'+esc(t)+'</li>' for t in finding.get('missing_information',[]))+'</ul>'
        body+='<h3>Sonucu değiştirebilecek açıklamalar</h3><ul>'+''.join('<li>'+esc(t)+'</li>' for t in finding.get('alternative_explanations',[]))+'</ul>'
        status='İnceleme adayı' if finding['status']=='review_candidate' else 'Kanıt eksik'
        parts.append(f'<section><h2>{esc(finding["title"])}</h2><p class="tag">{status}</p>{body}</section>')
    if tender:
        from procurement_tender.report import fragments
        parts+=fragments(tender)
    if contract:
        from procurement_contract.report import fragments
        parts+=fragments(contract)
    if payment:
        from procurement_payment.report import fragments
        parts+=fragments(payment)
    if budget:
        from procurement_budget.report import fragments
        parts+=fragments(budget)
    if result.get('model_rationales'):
        from procurement_reasoning.draft_report import fragments as draft_fragments
        parts += draft_fragments(result)
    if result.get('rag_rationales'):
        from procurement_rag.report import fragments as rag_fragments
        parts += rag_fragments(result)
    if result.get('process_review'):
        from procurement_process.report import fragments as process_fragments
        parts += process_fragments(result)
    if result.get('process_rag_rationales'):
        from procurement_rag.process_report import fragments as process_rag_fragments
        parts += process_rag_fragments(result)
    if not parts: parts=['<section><h2>İnceleme bulgusu oluşmadı</h2><p>Bu sonuç bütün işlemlerin hukuka uygun olduğunu göstermez. Kayıtların ve aktarımın tamlığı ayrıca değerlendirilmelidir.</p></section>']
    counts=[('İnceleme adayı',sum(f['status']=='review_candidate' for f in result['findings'])),('Kanıt eksik',sum(f['status']=='insufficient_evidence' for f in result['findings']))]
    if tender: counts=[(label,count+sum(e['status']==status for e in tender['entries'])) for (label,count),status in zip(counts,('review_candidate','insufficient_evidence'))]
    if contract: counts=[(label,count+sum(e['status']==status for e in contract['entries'])) for (label,count),status in zip(counts,('review_candidate','insufficient_evidence'))]
    if payment: counts=[(label,count+sum(e['status']==status for e in payment['entries'])) for (label,count),status in zip(counts,('review_candidate','insufficient_evidence'))]
    if budget: counts=[(label,count+sum(e['status']==status for e in budget['entries'])) for (label,count),status in zip(counts,('review_candidate','insufficient_evidence'))]
    if result.get('process_review'):
        counts=[(label,count+sum(e['status']==status for e in result['process_review']['findings'])) for (label,count),status in zip(counts,('review_candidate','insufficient_evidence'))]
    origin='Örnek / sentetik veri' if result['context']['data_origin']!='user_supplied' else 'Kullanıcının yüklediği kayıtlar'
    restored='<p class="notice">Yedekten aktarılan kayıt. Bu içerik yükleme sırasında yeniden hesaplanmadı. Güncel inceleme için kayıtları yeniden inceleyin.</p>' if case['origin']=='backup' else ''
    mode=('Yerel model yalnız ödeme mutabakatında belge isteme önceliğini seçti; mevzuat hükmü seçmedi.' if payment and payment['mode'] in ('llm_selection','llm_partial')
          else 'Bu kayıt önceki gerekçe sürümündendir; yeni mevzuat gerekçesi için kayıtları yeniden inceleyin.' if not dossier
          else 'Yerel model bazı bulgularda seçim yaptı; kullanılan kapsam aşağıda gösteriliyor.' if any(v and v.get('mode')=='llm_partial' for v in (dossier,tender,contract,budget))
          else 'Yerel model dayanak ve belge önceliği seçti.' if dossier['mode']=='llm_selection' or tender and tender['mode']=='llm_selection' or contract and contract['mode']=='llm_selection' or budget and budget['mode']=='llm_selection'
          else 'Temel kural gerekçesi hesaplanan olgu ve kaynaklardan LLM çağrılmadan hazırlandı; LLM seçimi doğrulanmış sayılmadı.')
    if result.get('rag_rationales'):
        from procurement_rag.rationales import latest
        rows=result['rag_rationales']['attempts']
        drafts=sum(row['status']=='llm_draft' for row in latest(result['rag_rationales']))
        mode+=f" Ayrı RAG bölümünde {drafts} bulguda kabul edilmiş model taslağı gösteriliyor; kayıtlı LLM isteği denemesi: {sum(row['attempts'] for row in rows)}."
    generation_summaries=''.join(report_summary(v) for v in (dossier,tender,contract,payment,budget) if v)
    if result.get('process_review') or not any((tender,contract,payment,budget)):
        from .progress import report_notice
        generation_summaries+=report_notice(result)
    if result.get('process_rag_rationales'):
        mode+=' Süreç bulgularının ayrı model açıklamaları ve hukuki dayanak sınırları aşağıda gösteriliyor.'
    html=f'''<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{esc(case['title'])} · Ön inceleme raporu</title><style nonce="{nonce}">
    *{{box-sizing:border-box}}body{{font:15px/1.6 Arial,sans-serif;color:#132b3c;max-width:920px;margin:36px auto;padding:0 24px}}h1{{font-size:29px;line-height:1.2}}h2{{font-size:18px;color:#115e59}}header{{border-bottom:3px solid #115e59;padding-bottom:20px}}section{{margin:25px 0;padding-bottom:15px;border-bottom:1px solid #dde5e7;break-inside:avoid}}table{{width:100%;border-collapse:collapse}}th,td{{padding:8px;border-bottom:1px solid #dde5e7;text-align:left;vertical-align:top}}.small{{font-size:12px;overflow-wrap:anywhere;color:#526571}}.tag{{font-size:12px;font-weight:bold}}.notice{{background:#f0f7f5;padding:15px}}button{{padding:10px 18px;background:#115e59;color:white;border:0;border-radius:6px;cursor:pointer}}pre{{font:inherit;white-space:pre-wrap;overflow-wrap:anywhere}}@media print{{body{{margin:0;max-width:none}}button{{display:none}}a{{color:inherit}}}}@page{{margin:18mm}}</style></head>
    <body><button id="print">Yazdır / PDF olarak kaydet</button><header><p class="small">SATIN ALMA İNCELEMESİ · KAYITLI RAPOR</p><h1>{esc(case['title'])}</h1><p>{esc(origin)} · {esc(STATUSES[case['status']])}</p><p class="small">Kaydedildi: {esc(case['created_at'])}<br>İnceleme tarihi: {esc(result['context']['audit_date'])}<br>Dosya: {esc(case['id'])} · Kayıt sürümü: {case['revision']}</p></header>
    <p class="notice"><b>Ön inceleme raporu.</b> Kesin hukuki sonuç belirlenmedi. Bu rapor kaydedildiği andaki kayıtları ve kaynak durumunu gösterir. Eksik belge veya işaret bulunmaması uygunluk kararı değildir.</p>
    {restored}<p class="small">{esc(mode)} Seçim denetimi hukuki veya anlamsal doğruluk doğrulaması değildir.</p>{generation_summaries}<p>{' · '.join(f'{label}: {count}' for label,count in counts)}</p>{''.join(parts)}
    <section><h2>Kullanıcı notu</h2><pre>{esc(case['notes'] or 'Not eklenmedi.')}</pre><p class="small">Bu not kullanıcıya aittir; uzman veya hukuki doğrulama sayılmaz.</p></section>
    <footer class="small">Kaydedilmiş hesaplanan bulgular ve kaynak bağlantıları. Giriş ve kurumlar arası yetkilendirme içermeyen tek bilgisayar sürümü.</footer>
    <script nonce="{nonce}">document.getElementById('print').addEventListener('click',()=>window.print());</script></body></html>'''
    csp=f"default-src 'none'; style-src 'nonce-{nonce}'; script-src 'nonce-{nonce}'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    return html,csp


def report_summary(value):
    from html import escape
    meta = value.get('generation')
    if not meta: return ''
    role = 'belge önceliği' if value.get('llm_role') == 'follow_up_selection_only' else 'dayanak/belge önceliği'
    text = (f"Yerel model {meta['eligible_findings']} uygun bulgunun {meta['model_findings']} tanesinde {role} seçti. "
            f"{meta['template_findings']} bulgu hesaplanan olgu ve kaynaklarla hazırlandı. "
            f"Model isteği denemesi: {meta['post_attempts']}.")
    return '<p class="notice">' + escape(text) + '</p>'
