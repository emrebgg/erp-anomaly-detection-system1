from html import escape
from .core import ACTIVITIES

ORIGINS = {'workflow_rule':'Bildirilen süreç kuralı','machine_learning':'ML modeli','process_mining':'Süreç madenciliği'}
EXCLUSIONS = {'incomplete_history':'Geçmişin tamlığı bildirilmedi','complex_or_reversed_trace':'Avans, iptal, ters kayıt veya karmaşık iz',
    'not_fully_settled':'Tam kapanmış ödeme izi yok','missing_invoice_identity':'Fatura kimliği eksik','mixed_currency':'Para birimleri farklı',
    'invoice_identity_crosses_partitions':'Aynı belge kimliği farklı dönemlerde birlikte görünüyor',
    'invoice_identity_shared_by_processes':'Bir belge kimliği farklı süreçlere dağılıyor; bağımsız süreç sayılmadı'}
REASONS = {'reversed_first_stage_order':'Bildirilen ilk aşama sırası ters görünüyor.', 'same_day_order_unknown':'Olaylar aynı gün; gün içi sıra bilinmiyor.',
    'missing_stage':'Sıra kıyası için aşama kaydı eksik.', 'complex_trace':'Karmaşık iz nedeniyle kesin sıra değerlendirilmedi.',
    'multiple_events_need_document_matching':'Birden fazla kabul veya ödeme var; ilk olay sırası bütün belge bağlantılarını doğrulamaz.',
    'missing_stage_in_declared_complete_history':'Tam olduğu bildirilen geçmişte önceki aşama kaydı görülmüyor.'}


def observation(finding):
    value=finding['calculation']
    if finding['control']=='isolation_forest':
        return f"Geçmiş kayıtlarda kalibre edilen ML inceleme eşiği aşıldı: skor {value['score']:.4f}, eşik {value['threshold']:.4f}. Skor olasılık veya doğruluk oranı değildir."
    if finding['control']=='reference_wait':
        return f"{ACTIVITIES[value['from_activity']]} → {ACTIVITIES[value['to_activity']]} arasında {value['days']} gün gözlendi. Ayrı kalibrasyon dönemindeki {len(value['reference_processes'])} sürecin yüzde 95 eşiği {value['reference_quantile_days']} gün. Bu değer hukuki süre değildir."
    return REASONS.get(finding['reason'],'Kaynak kayıtlar ve hesaplama birlikte incelenmeli.')


def fragments(result):
    review=result['process_review']; esc=lambda v:escape(str(v),quote=True)
    findings={}
    for finding in review['findings']: findings.setdefault(finding['process_id'],[]).append(finding)
    parts=['<section><h2>Süreç madenciliği ve ML incelemesi</h2><p class="notice">Takvim günü hassasiyetinde geriye dönük inceleme. Aynı gün içindeki sıra bilinmez. İstatistiksel eşik hukuki süre veya doğruluk oranı değildir.</p>'
        '<p>Model eğitimi yalnız eklenen geçmiş kayıtlardan yapılır. İncelenen kayıtlar eğitim veya kalibrasyona katılmaz. Kaynakların tamlığı bağımsız doğrulanmadı.</p></section>']
    for model in review['learning']['models']:
        state={'fitted':'Model hesaplandı','insufficient_reference':'Referans sayısı yetersiz; ML puanı üretilmedi','constant_reference':'Geçmiş özellikleri sabit; ML puanı üretilmedi'}[model['state']]
        parts.append('<section><h3>Geçmişten öğrenme</h3><p>'+esc(' · '.join(model['cohort']))+'</p><p>'+esc(f"{len(model['train_process_ids'])} öğrenme / {len(model['calibration_process_ids'])} kalibrasyon süreci. {state}.")+'</p></section>')
    for process in review['processes']:
        body='<h3>Sipariş '+esc(process['order_id'])+'</h3><p>İlk–son kayıt: '+esc(process['start'])+' / '+esc(process['end'])+'</p>'
        body+='<table><tr><th>Tarih</th><th>Aynı gün grubu · sıra varsayılmaz</th><th>Kaynak kayıtlar</th></tr>'
        for group in process['daily_groups']:
            text=' · '.join(ACTIVITIES[a]+' × '+str(count) for a,count in group['activities'].items())
            body+='<tr><td>'+esc(group['date'])+'</td><td>'+esc(text)+'</td><td>'+esc(', '.join(group['event_ids']))+'</td></tr>'
        body+='</table><p>ML kıyası: '+('Bağlı ve kapanmış iz; puan üretilmesi ayrıca yeterli geçmiş gerektirir.' if process['model_eligible'] else esc(' · '.join(EXCLUSIONS.get(v,v) for v in process['model_exclusions'])))+'</p>'
        for finding in findings.get(process['id'],[]):
            status='İnceleme adayı' if finding['status']=='review_candidate' else 'Kanıt eksik'
            body+='<h4>'+esc(finding['title'])+'</h4><p>'+esc(ORIGINS[finding['origin']])+' · '+status+'</p><p>'+esc(observation(finding))+'</p><p class="small">Kaynak olaylar: '+esc(', '.join(finding['event_ids']))+'</p>'
        parts.append('<section>'+body+'</section>')
    return parts
