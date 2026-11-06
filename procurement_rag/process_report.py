from html import escape
from .process_rationales import latest


def fragments(result):
    bundle=result['process_rag_rationales'];esc=lambda v:escape(str(v),quote=True);parts=[]
    documents={d['id']:d for d in result['source_verification']['documents']}
    for row in latest(bundle):
        context=row['packet'];source_mode=context.get('reasoning_mode')=='source_grounded'
        body='<p class="notice">'+('Seçili hüküm getirildi; bütün koşullar asıl belgelerle ayrıca doğrulanmalı.' if source_mode else 'Hukuki dayanak tamamlanmadı. Yalnız işlem kayıtları ve hesaplanan ölçüler açıklanır; mevzuat gerekçesi üretilmez.')+'</p>'
        if row['output']:
            output=row['output'];body+='<p>'+esc(output['case_summary'])+'</p>'
            for connection in output['connections']:
                body+='<p>'+esc(connection['explanation'])+'</p><p class="small">Olgular: '+esc(', '.join(connection['fact_ids']))+' · Kaynaklar: '+esc(', '.join(connection['source_ids']))+'</p>'
            questions=sorted(context['questions'],key=lambda q:q['id'] not in output['question_ids'])
            body+='<h3>Doğrulama konuları · modelin seçtikleri önce</h3><ul>'+''.join('<li>'+esc(q['text'])+'</li>' for q in questions)+'</ul>'
        else: body+='<p>Bu denemede model açıklaması kabul edilmedi; hesaplanan bulgu korunur.</p>'
        for source in context.get('sources',[]):
            body+='<h3>'+esc(source['law'])+' · '+esc(source['article'])+'</h3><p>'+esc(source['mapping_limit'])+'</p>'
            body+='<p class="small">İşlem tarihleri: '+esc(', '.join(source['transaction_dates']))+'</p>'
            for excerpt in source['excerpts']:
                body+='<blockquote>'+esc(excerpt['text'])+'</blockquote>'
                document=documents.get(excerpt['document_id'])
                if document and document['verified'] and document['sha256']==excerpt['document_sha256']:
                    body+='<p class="small"><a href="'+esc(document['url'])+'" target="_blank" rel="noopener noreferrer">Resmî metni aç</a></p>'
        for fact in context.get('facts',[]): body+='<p class="small">'+esc(fact['label'])+': '+esc(fact['value'])+'</p>'
        recent=next(a for a in reversed(bundle['attempts']) if a['finding_id']==row['finding_id'])
        if row['status']=='llm_draft' and recent['status']!='llm_draft': body+='<p>Son deneme başarısız; önceki kabul edilmiş taslak gösteriliyor.</p>'
        body+='<p class="small">Süreç ve model kaydı: '+esc(bundle['process_review_sha256'])+'<br>Kanıt paketi: '+esc(row['packet_sha256'])+'</p>'
        parts.append('<section><h2>Süreç bulgusunun LLM açıklaması · '+esc(row['finding_id'])+'</h2>'+body+'</section>')
    return parts
