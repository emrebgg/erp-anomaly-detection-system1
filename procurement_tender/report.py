from html import escape


def fragments(value):
    esc=lambda x: escape(str(x),quote=True)
    parts=['<section><h2>İhale sonucu bildirimi ve sözleşme aralığı</h2><p class="small">'+esc(value['limitations'][0])+'</p></section>']
    for entry in value['entries']:
        body=f'<h2>{esc(entry["title"])}</h2><p>İhale: {esc(entry["tender_id"])}</p><p>{esc(entry["observation"])}</p>'
        body+='<table><thead><tr><th>Hesaplanan olgu</th><th>Değer</th></tr></thead><tbody>'
        body+=''.join(f'<tr><td>{esc(f["label"])}</td><td>{esc(f["value"])}</td></tr>' for f in entry['facts'])+'</tbody></table>'
        for a in entry['arguments']:
            body+=f'<p><b>{esc(a["law"])} · m. {esc(a["article"])}</b></p><p><b>Koşullu uygulama:</b> {esc(a["conditional_application"])}</p>'
            for e in a['source_excerpts']: body+='<blockquote class="small">'+esc(e['text'])+'</blockquote>'
        body+='<h3>Eksik unsurlar ve belge isteme</h3><ul>'+''.join('<li>'+esc(q['text'])+'</li>' for q in entry['questions'])+'</ul>'
        body+='<h3>Alternatif açıklamalar</h3><ul>'+''.join('<li>'+esc(c['text'])+'</li>' for c in entry['counterpoints'])+'</ul>'
        parts.append('<section>'+body+'</section>')
    if not value['entries']: parts.append('<section><p>Desteklenen dar kontrollerde inceleme bulgusu oluşmadı. Kapsam dışı işlemler ve diğer imza engelleri için uygunluk sonucu çıkarılmaz.</p></section>')
    for tender in value['input']['tenders']:
        body='<section><h3>İlgili bildirim kayıtları · '+esc(tender['id'])+'</h3><table><thead><tr><th>İstekli kimliği</th><th>Tebliğ tarihi</th><th>Belge referansı</th></tr></thead><tbody>'
        body+=''.join('<tr><td>'+esc(n['recipient_id'])+'</td><td>'+esc(n.get('notice_date','Eksik'))+'</td><td>'+esc(n['reference'] or 'Eksik')+'</td></tr>' for n in tender['notices'])
        parts.append(body+'</tbody></table></section>')
    parts.append('<section><h3>Kaynak aralığı ve delil</h3><p>'+esc(value['source']['effective_from'])+' – '+esc(value['source']['verified_through'])+'</p>'+''.join('<p class="small">'+esc(d['url'])+'</p>' for d in value['source']['documents'].values())+'</section>')
    return parts
