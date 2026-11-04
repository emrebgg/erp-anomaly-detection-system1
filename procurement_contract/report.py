from html import escape


def fragments(value):
    esc = lambda v: escape(str(v), quote=True)
    parts = ['<section><h2>Sözleşme uygulaması · iş artışı ve devir</h2><p class="small">' + esc(value['limitations'][0]) + '</p></section>']
    labels = {'review_candidate': 'İnceleme adayı', 'insufficient_evidence': 'Kanıt eksik',
              'no_signal': 'Bu dar kontrolde işaret yok', 'excluded': 'Kapsam dışında'}
    for c in value['checks']:
        parts.append('<section><h3>' + esc(c['contract_id'] + ' · ' + c['title']) + '</h3><p>' + esc(labels[c['status']]) + '</p><p>' + esc(c['reason']) + '</p></section>')
    for e in value['entries']:
        body = '<h2>' + esc(e['contract_id'] + ' · ' + e['title']) + '</h2><p>' + esc(e['observation']) + '</p>'
        body += '<table><thead><tr><th>Olgu</th><th>Değer</th><th>Kayıt kimlikleri</th></tr></thead><tbody>'
        body += ''.join('<tr><td>' + esc(f['label']) + '</td><td>' + esc(f['value']) + '</td><td>' + esc(', '.join(f['evidence_ids'])) + '</td></tr>' for f in e['facts']) + '</tbody></table>'
        selection = e['selection']
        if selection:
            body += '<p class="small">' + ('Yerel modelin belge öncelikleri' if (e.get('selection_origin') == 'llm' if value.get('generation') else value['mode'] == 'llm_selection') else 'Belge öncelikleri') + ': '
            body += esc('; '.join(q['text'] for q in e['questions'] if q['id'] in selection['question_ids'])) + '</p>'
        for a in e['arguments']:
            body += '<h3>' + esc(a['law'] + ' · m. ' + a['article']) + '</h3><p>' + esc(a['norm_paraphrase']) + '</p><p><b>Bulgu–hüküm bağlantısı:</b> ' + esc(a['rule_connection']) + '</p><p><b>Koşullu uygulama:</b> ' + esc(a['conditional_application']) + '</p>'
            for x in a['source_excerpts']: body += '<blockquote class="small">' + esc(x['text']) + '</blockquote>'
        body += '<h3>Doğrulanması gerekenler</h3><ul>' + ''.join('<li>' + esc(q['text']) + '</li>' for q in e['questions']) + '</ul>'
        body += '<h3>Alternatif açıklamalar</h3><ul>' + ''.join('<li>' + esc(q['text']) + '</li>' for q in e['counterpoints']) + '</ul>'
        parts.append('<section>' + body + '</section>')
    import json
    parts.append('<section><h3>İlgili kaynak kayıtlar</h3>' + ''.join('<p class="small">' + esc(r['id'] + ' · ' + r['table']) + '</p><pre class="small">' + esc(json.dumps(r['record'], ensure_ascii=False, indent=2)) + '</pre>' for r in value['evidence']) + '</section>')
    parts.append('<section><h3>Kaynak ve tarih dayanağı</h3><p class="small">' + esc(value['source']['temporal_basis']) + '</p>' + ''.join('<p class="small">' + esc(d['url']) + '</p>' for d in value['source']['documents'].values()) + '</section>')
    return parts
