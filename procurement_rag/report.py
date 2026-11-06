"""Escaped HTML for saved RAG evidence, model prose and abstentions."""
from html import escape
from .rationales import latest


def fragments(result):
    esc = lambda x: escape(str(x), quote=True)
    documents = {d['id']: d for d in result['source_verification']['documents']}
    rows = []
    for attempt in latest(result['rag_rationales']):
        last_attempt = next(a for a in reversed(result['rag_rationales']['attempts']) if a['finding_id'] == attempt['finding_id'])
        packet = attempt['packet']
        body = '<p class="notice">Kaynak getirme ve atıf denetimleri hukuki veya anlamsal doğruluk onayı değildir. Kesin ihlal sonucu çıkarılmadı.</p>'
        if attempt['status'] == 'llm_draft':
            output = attempt['output']
            for source in packet['sources']:
                body += '<p class="notice"><b>Kaynağın uygulama sınırı · ' + esc(source['law']) + '</b><br>' + esc(source['mapping_limit']) + '</p>'
            body += '<h3>Olgunun açıklaması</h3><p>' + esc(output['case_summary']) + '</p>'
            for connection in output['connections']:
                body += '<p>' + esc(connection['explanation']) + '</p><p class="small">Olgular: ' + esc(', '.join(connection['fact_ids'])) + ' · Kaynaklar: ' + esc(', '.join(connection['source_ids'])) + '</p>'
            questions = sorted(packet['questions'], key=lambda q: q['id'] not in output['question_ids'])
            body += '<h3>Doğrulama konuları · modelin seçtikleri önce</h3><ul>' + ''.join('<li>' + esc(q['text']) + '</li>' for q in questions) + '</ul>'
        else:
            body += '<p>Bu denemede LLM açıklaması kabul edilmedi; hesaplanan bulgu korunur. Durum: ' + esc(attempt['status']) + ' · ' + esc(attempt['failure_code']) + '</p>'
        for fact in packet.get('facts', []):
            body += '<p class="small">' + esc(fact['id']) + ' · ' + esc(fact['label']) + ': ' + esc(fact['value']) + '</p>'
        for source in packet.get('sources', []):
            body += '<h3>' + esc(source['law']) + ' · ' + esc(source['article']) + '</h3><p class="small">Sürüm: ' + esc(source['version_id']) + ' · İşlem tarihleri: ' + esc(', '.join(source['transaction_dates'])) + '</p>'
            for excerpt in source['excerpts']:
                body += '<blockquote>' + esc(excerpt['text']) + '</blockquote>'
                doc = documents.get(excerpt['document_id'])
                if doc and doc['verified'] and doc['sha256'] == excerpt['document_sha256']:
                    body += '<p class="small"><a href="' + esc(doc['url']) + '" target="_blank" rel="noopener noreferrer">Resmî metin · ' + esc(excerpt['id']) + '</a></p>'
            body += '<p class="small">' + esc(source['mapping_limit']) + '</p>'
        body += '<p class="small">Kanıt paketi: ' + esc(attempt['packet_sha256']) + ' · Üretim: ' + esc(attempt['generated_at']) + '</p>'
        if attempt['status'] == 'llm_draft' and last_attempt['status'] != 'llm_draft':
            body += '<p class="notice">Bu bulgunun son denemesi başarısız; önceki kabul edilmiş taslak gösteriliyor.</p>'
        rows.append('<section><h2>RAG ile kaynaklı LLM açıklaması · ' + esc(attempt['finding_id']) + '</h2>' + body + '</section>')
    return rows
