from html import escape
import json


def fragments(value):
    esc = lambda v: escape(str(v), quote=True)
    labels = {'review_candidate': 'İnceleme adayı', 'insufficient_evidence': 'Kanıt eksik',
              'no_signal': 'Bu dar kontrolde işaret yok', 'excluded': 'Kapsam dışında'}
    parts = ['<section><h2>Yıllık 21/f ve 22/d · ödenek incelemesi</h2><p>' + esc(value['limitations'][0]) + '</p>']
    table = '<table><thead><tr><th>Bütçe grubu</th><th>Tarih</th><th>Durum</th><th>Yıllık harcama</th></tr></thead><tbody>'
    for check in value['checks']:
        total = next(f['value'] for f in check['facts'] if 'karşılaştırılabilir' in f['label'])
        table += '<tr>'+''.join('<td>'+esc(v)+'</td>' for v in (check['budget_id'], check['date'], labels[check['status']], total))+'</tr>'
    parts[0] += table+'</tbody></table></section>'
    for entry in value['entries']:
        body = '<h2>'+esc(entry['budget_id']+' · '+entry['finding_id'].rsplit(':',1)[-1])+'</h2><p>'+esc(labels[entry['status']])+'</p><p>'+esc(entry['observation'])+'</p>'
        body += '<table><thead><tr><th>Olgu</th><th>Değer</th><th>Kaynak kayıtlar</th></tr></thead><tbody>'
        body += ''.join('<tr><td>'+esc(f['label'])+'</td><td>'+esc(f['value'])+'</td><td>'+esc(', '.join(f['evidence_ids']))+'</td></tr>' for f in entry['facts'])+'</tbody></table>'
        selection = entry['selection']
        if entry.get('selection_origin') == 'llm': body += '<p>Bu bulguda yerel model dayanak ve belge önceliği seçti.</p>'
        else: body += '<p>Bu bulgunun gerekçesi hesaplanan olgu ve kaynaklarla hazırlandı.</p>'
        for argument in entry['arguments']:
            if entry.get('selection_origin') == 'llm' and argument['id'] in selection['argument_ids']:
                body += '<p class="tag">Yerel modelin önceliklendirdiği dayanak</p>'
            body += '<h3>'+esc(argument['law']+' · m. '+argument['article'])+'</h3><p>'+esc(argument['norm_paraphrase'])+'</p><p><b>Bulgu ile ilişkisi:</b> '+esc(argument['rule_connection'])+'</p><p><b>Koşullu uygulama:</b> '+esc(argument['conditional_application'])+'</p>'
            for excerpt in argument['source_excerpts']: body += '<blockquote class="small">'+esc(excerpt['text'])+'</blockquote>'
        body += '<h3>Doğrulanması gerekenler</h3><ul>'+''.join('<li>'+esc(q['text'])+'</li>' for q in entry['questions'])+'</ul>'
        body += '<h3>Sonucu değiştirebilecek açıklamalar</h3><ul>'+''.join('<li>'+esc(c['text'])+'</li>' for c in entry['counterpoints'])+'</ul>'
        parts.append('<section>'+body+'</section>')
    parts.append('<section><h3>Kaynak ve sınırlar</h3>'+''.join('<p>'+esc(t)+'</p>' for t in value['limitations'])+
                 ''.join('<p class="small">'+esc(d['url'])+'</p>' for d in value['source']['documents'].values())+'</section>')
    parts.append('<section><h3>İlgili kaynak kayıtlar</h3>'+''.join('<p>'+esc(r['id']+' · '+r['table'])+'</p><pre class="small">'+esc(json.dumps(r['record'], ensure_ascii=False, indent=2))+'</pre>' for r in value['evidence'])+'</section>')
    return parts
