from html import escape
import json


def fragments(value):
    esc = lambda v: escape(str(v), quote=True)
    labels = {'review_candidate': 'İnceleme adayı', 'insufficient_evidence': 'Kanıt eksik', 'no_signal': 'Bu dar kontrolde işaret yok', 'excluded': 'Kapsam dışında'}
    parts = ['<section><h2>Banka/ERP ödeme mutabakatı</h2>' + ''.join('<p class="small">' + esc(s) + '</p>' for s in value['limitations']) + '</section>']
    for c in value['checks']:
        parts.append('<section><h3>' + esc(c['title']) + '</h3><p>' + esc(labels[c['status']]) + '</p><p>' + esc(c['observation']) + '</p></section>')
    for e in value['entries']:
        body = '<h2>' + esc(e['title']) + '</h2><p>' + esc(e['observation']) + '</p><table><thead><tr><th>Olgu</th><th>Değer</th><th>Kaynak kayıt</th></tr></thead><tbody>'
        body += ''.join('<tr><td>' + esc(f['label']) + '</td><td>' + esc(f['value']) + '</td><td>' + esc(', '.join(f['evidence_ids'])) + '</td></tr>' for f in e['facts']) + '</tbody></table>'
        body += '<p><b>Mevzuat bağlantısının sınırı:</b> ' + esc(e['legal_reference']['connection']) + '</p><p class="small">Bu modül operasyonel mutabakatı inceler; kaynak metninin doğrulanması somut hukuki aykırılığı kanıtlamaz. 5018 m.33/1 koşullu uygulaması ana satın alma incelemesinde ayrıca değerlendirilir.</p>'
        questions = sorted(e['questions'], key=lambda q: (q['id'] not in e['selection']['question_ids'], e['selection']['question_ids'].index(q['id']) if q['id'] in e['selection']['question_ids'] else 0))
        body += '<h3>İstenecek belgeler</h3><ul>' + ''.join('<li>' + esc(q['text']) + (' · Modelin önceliği' if (e.get('selection_origin') == 'llm' if value.get('generation') else value['mode'] == 'llm_selection') and q['id'] in e['selection']['question_ids'] else '') + '</li>' for q in questions) + '</ul>'
        body += '<h3>Alternatif açıklamalar</h3><ul>' + ''.join('<li>' + esc(c['text']) + '</li>' for c in e['counterpoints']) + '</ul>'
        parts.append('<section>' + body + '</section>')
    parts.append('<section><h3>İlgili kaynak kayıtlar</h3>' + ''.join('<p class="small">' + esc(r['id'] + ' · ' + r['table']) + '</p><pre class="small">' + esc(json.dumps(r['record'], ensure_ascii=False, indent=2)) + '</pre>' for r in value['evidence']) + '</section>')
    return parts
