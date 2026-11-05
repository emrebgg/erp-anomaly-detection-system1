"""Escaped display of model prose with its original fact and source references."""
from html import escape
from .drafts import latest_attempts, packet, render_reference


def fragments(result):
    bundle = result.get('model_rationales')
    if not bundle:
        return []
    esc = lambda value: escape(str(value), quote=True)
    pieces = []
    names = {'main': 'Satın alma', 'tender': 'İhale bildirimi',
             'contract': 'Sözleşme uygulaması', 'budget': 'Yıllık alım sınırı'}
    for attempt in latest_attempts(bundle):
        context = packet(result, attempt['section'], attempt['finding_id'], attempt['argument_id'])
        argument = context['arguments'][0]
        title = f'Modelin kaynaklı gerekçe taslağı · {names[attempt["section"]]} · {attempt["finding_id"]} · {argument["law"]} · {argument["article"]}'
        origin = 'Açıklama metnini yerel model yazdı; dayanak adı uygulama kaydından dolduruldu. ' if attempt['mode'] == 'llm_draft' else ''
        body = '<p class="notice">'+origin+'Kaynak ve olgu bağlantıları denetlendi; metnin anlamı ve hukuki yeterliliği bağımsız doğrulanmadı. Kesin hukuki sonuç değildir.</p>'
        body += f'<p class="notice"><b>Bu dayanağın koşulları · kaynaklı uygulama açıklaması</b><br>{esc(argument["conditional_application"])}</p>'
        if attempt['mode'] != 'llm_draft':
            body += '<p>Model taslağı kabul edilmedi; mevcut hesaplanan bulgu ve kaynaklı değerlendirme korunur.</p>'
        else:
            prose = attempt['body']
            for key, label in [('case_summary', 'Olgunun açıklaması'), ('rule_application', 'Hükmün olguya uygulanması'), ('uncertainty', 'Eksikler ve alternatif açıklama')]:
                body += f'<h3>{label}</h3><p>{esc(render_reference(prose[key], context))}</p>'
            body += '<h3>Modele verilen hesaplanan olgular</h3><ul>'
            for fact in context['facts']:
                if fact['id'] in prose['fact_ids']:
                    body += f'<li>{esc(fact["id"])} · {esc(fact["label"])}: {esc(fact["value"])}</li>'
            body += '</ul><h3>Modele verilen resmî hüküm parçaları</h3>'
            for argument in context['arguments']:
                if argument['id'] not in prose['argument_ids']:
                    continue
                body += f'<p><b>{esc(argument["law"])} · {esc(argument["article"])}</b> · {esc(argument["source_id"])}</p>'
                for excerpt in argument['official_texts']:
                    body += f'<blockquote class="small">{esc(excerpt["id"])} · {esc(excerpt["text"])}</blockquote>'
        telemetry = attempt['telemetry'] or {}
        last = next(a for a in reversed(bundle['attempts']) if (a['section'], a['finding_id'], a['argument_id']) == (attempt['section'], attempt['finding_id'], attempt['argument_id']))
        if last['mode'] == 'fallback' and attempt['mode'] == 'llm_draft':
            body += '<p class="small">Son model denemesi kabul edilmedi; gösterilen metin önceki kabul edilmiş taslaktır.</p>'
        body += f'<p class="small">Üretim: {esc(attempt["generated_at"])} · Model: {esc(attempt["request"]["model"])}<br>Model özeti: {esc(telemetry.get("model_digest") or "Doğrulanamadı")}<br>Kanıt paketi: {esc(attempt["packet_sha256"])}</p>'
        pieces.append(f'<section><h2>{esc(title)}</h2>{body}</section>')
    return pieces
