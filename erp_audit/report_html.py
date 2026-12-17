"""Printable audit report (HTML, print to PDF from the browser) for a finished ledger scan.

For each selected alert: type, records, computed facts, the legal provision in force on the transaction date
with its official excerpts, the checked LLM rationale if one exists, the supplementary text-audit warnings and
the auditor's triage status and note (server-side record; a client-sent map is used only when none exists). Every value is escaped; the page loads nothing from outside.
"""
from datetime import datetime, timezone
from html import escape

from . import VERSION
from .procedure import ALL_TYPES as TYPES
from .service import NotReady, _decisions, detail
from .triage import alert_key

REVIEW = {'reviewed': 'İncelendi', 'false_alarm': 'Yanlış alarm', 'escalated': 'Devredildi'}
MAX_ALERTS = 500
FIELDS = (('invoice_no', 'belge no'), ('date', 'tarih'), ('amount', 'tutar'), ('currency', 'para'), ('order_id', 'sipariş'),
          ('need_id', 'ihtiyaç'), ('bank_reference', 'banka işlem no'), ('status', 'durum'), ('kind', 'tür'),
          ('accepted', 'kabul'))

CSS = """
body{font:13px/1.45 system-ui,-apple-system,'Segoe UI',sans-serif;color:#1d1d1f;margin:24px auto;max-width:960px;padding:0 16px}
h1{font-size:20px;margin:0 0 4px}h2{font-size:15px;margin:0 0 6px}h3{font-size:12px;margin:10px 0 4px;text-transform:uppercase;
letter-spacing:.04em;color:#555}.muted{color:#666}.note{border:1px solid #c9a227;background:#fdf8e7;padding:8px 10px;border-radius:6px}
.alert{border:1px solid #ccc;border-radius:8px;padding:12px 14px;margin:14px 0;break-inside:avoid-page}
table{border-collapse:collapse;width:100%;font-size:12px}td,th{border-top:1px solid #ddd;padding:3px 6px;text-align:left;vertical-align:top}
blockquote{margin:4px 0;padding-left:8px;border-left:3px solid #c9a227;font-style:italic}
.warn{color:#8a4b00}.tag{display:inline-block;border:1px solid #999;border-radius:10px;padding:0 7px;font-size:11px;margin-right:4px}
@media print{body{margin:0}.noprint{display:none}a{color:inherit}}
"""


def _e(value):
    return escape('' if value is None else str(value))


def _money(value, currency):
    text = f'{value:,.2f}'.replace(',', '\x00').replace('.', ',').replace('\x00', '.')
    return f'{text} {currency}'


def _alert_html(d, review, note=None):
    a, legal, expl = d['alert'], d['legal'], d['explanation'] or {}
    parts = [f"<section class='alert' id='{_e(a['id'])}'>",
             f"<h2>{_e(a['id'])} · {_e(TYPES[a['type']])} · {_e(_money(a['risk_amount'], a['currency']))}</h2>",
             f"<p><span class='tag'>{'Kural motoru teyitli' if d['finding']['origin'] == 'engine' else 'Model adayı'}</span>"
             f"<span class='tag'>Hukuki karar: belirlenmedi (inceleme adayı)</span>"
             + (f"<span class='tag'>İnceleme: {_e(REVIEW[review])}</span>" if review in REVIEW else '')
             + f"</p><p>{_e(d['finding']['title'])}. {_e(d['finding']['observation'])}</p>"
             + (f"<p class='muted'>Denetçi notu: {_e(note)}</p>" if note else ''),
             f"<p class='muted'>Tarih {_e(a['date'])} · tedarikçi {_e(a['supplier_id'])}</p>",
             '<h3>Hesaplanan olgular</h3><table>']
    parts += [f"<tr><td>{_e(f['id'])}</td><td>{_e(f['label'])}</td><td>{_e(f['value'])}</td></tr>" for f in d['facts']]
    parts.append('</table><h3>Kaynak kayıtlar</h3><table>')
    for r in d['records']:
        rec = r['record']
        fields = ' · '.join(f'{label}: {rec[k]}' for k, label in FIELDS if k in rec)
        parts.append(f"<tr><td>{_e(r['id'])}</td><td>{_e(r['table'])} {_e(rec.get('id'))}</td><td>{_e(fields)}</td></tr>")
    parts.append('</table><h3>İşlem tarihinde geçerli mevzuat</h3>')
    if not legal['sources']:
        parts.append(f"<p class='muted'>Mevzuat paketi kurulmadı ({_e(legal['abstention_reason'])}).</p>")
    for s in legal['sources']:
        res = (s['resolutions'] or [{}])[0]
        parts.append(f"<p><b>{_e(s['law'])} · m.{_e(s['article'])}</b> {_e(s['title'])}<br>{_e(s['finding_connection'])}</p>")
        parts += [f'<blockquote>{_e(x["text"])}</blockquote>' for x in s['excerpts'][:3]]
        parts.append(f"<p class='muted'>Sürüm {_e(s['version_id'])} · yürürlük {_e(res.get('effective_from'))} · "
                     f"doğrulama {_e(res.get('verified_through'))} · {_e(s['url'])}<br>Sınır: {_e(s['mapping_limit'])}</p>")
    parts.append('<h3>Yerel model gerekçesi</h3>')
    if expl.get('status') == 'llm_draft' and expl.get('output'):
        out = expl['output']
        parts.append(f"<p>{_e(out['case_summary'])}</p>")
        parts += [f"<p>{_e(c['explanation'])} <span class='muted'>[{_e(', '.join(c['source_ids']))}; "
                  f"{_e(', '.join(c['fact_ids']))}]</span></p>" for c in out['connections']]
        questions = {q['id']: q['text'] for q in legal['questions']}
        parts.append('<ul>' + ''.join(f'<li>{_e(questions.get(q, q))}</li>' for q in out['question_ids']) + '</ul>')
        warnings = (expl.get('text_audit') or {}).get('warnings') or []
        parts += [f"<p class='warn'>Ek metin denetimi: {_e(w['message'])} “{_e(w['excerpt'])}”</p>" for w in warnings]
        parts.append(f"<p class='muted'>{_e((expl.get('model_identity') or {}).get('model'))} · V3 doğrulayıcısından geçti"
                     f"{'' if warnings else ' · ek metin denetiminde uyarı yok'}</p>")
    else:
        parts.append(f"<p class='muted'>Gerekçe yok ({_e(expl.get('status') or 'üretilmedi')}).</p>")
    parts.append('<h3>Kesinleşmeden önce</h3><ul>'
                 + ''.join(f'<li>{_e(m)}</li>' for m in d['finding']['missing_information']) + '</ul></section>')
    return ''.join(parts)


def report_html(manager, run, ids=None, review=None):
    snap = run.snapshot()
    if snap['state'] != 'done':
        raise NotReady('Tarama henüz tamamlanmadı veya başarısız oldu.')
    alerts = snap['result']['alerts']
    decisions = _decisions(run)
    notes = {}
    if decisions:
        review = {}
        for a in alerts:
            entry = decisions.get(alert_key(a))
            if entry and entry.get('status') in REVIEW:
                review[a['id']] = entry['status']
            if entry and entry.get('note'):
                notes[a['id']] = entry['note']
    review = review or {}
    if ids is not None:
        wanted = set(ids)
        alerts = [a for a in alerts if a['id'] in wanted]
    alerts = alerts[:MAX_ALERTS]
    source = run.source.get('name') or f"örnek defter {run.source.get('seed')}"
    counts = {k: sum(1 for v in review.values() if v == k) for k in REVIEW}
    head = (f"<!DOCTYPE html><html lang='tr'><head><meta charset='utf-8'><title>ERP denetim raporu</title>"
            f"<style>{CSS}</style></head><body>"
            f"<p class='noprint muted'>Yazdırmak veya PDF olarak kaydetmek için tarayıcının Yazdır komutunu kullanın (Ctrl+P).</p>"
            f"<h1>ERP satın alma denetim raporu</h1>"
            f"<p class='muted'>{_e(source)} · {len(run.ledger['invoices'])} fatura · {len(run.ledger['payments'])} ödeme · "
            f"{len(alerts)} uyarı · oluşturma {_e(datetime.now(timezone.utc).strftime('%d.%m.%Y %H:%M'))} UTC · {_e(VERSION)}"
            f" · defter özeti {_e((run.fingerprint or '')[:16])}</p>"
            f"<p class='note'>Bu rapor inceleme adaylarını listeler; hukuki karar değildir. Mevzuat bağlantıları işlem tarihinde "
            f"yürürlükteki hükme otomatik olarak kurulmuştur. Yerel model gerekçeleri mekanik denetimden geçmiştir, hukuki veya "
            f"anlamsal doğrulukları uzmanca değerlendirilmemiştir (legal_validation: false, semantic_validation: false).</p>"
            + (f"<p>İnceleme durumu: {counts['reviewed']} incelendi · {counts['false_alarm']} yanlış alarm · "
               f"{counts['escalated']} devredildi.</p>" if review else ''))
    body = ''.join(_alert_html(detail(manager, run, a), review.get(a['id']), notes.get(a['id'])) for a in alerts)
    if not alerts:
        body = '<p>Seçili süzgeçte uyarı yok.</p>'
    return head + body + _signals_html(snap['result'].get('signals')) + '</body></html>'


def _signals_html(block):
    rows = (block or {}).get('signals') or []
    if not rows:
        return ''
    out = [f"<section class='alert'><h2>İnceleme işaretleri ({len(rows)})</h2>"
           "<p class='muted'>Uyarı değildir ve yerel modele gönderilmez. Siparişten önce tarihli fatura için kural motorunda "
           "kontrol ve korpusta hüküm eşlemesi yoktur; diğer iki türde motor eksik belgeyi yazar, hüküm vermez.</p><table>"
           "<tr><th>İşaret</th><th>Tür</th><th>Tarih</th><th>Tedarikçi</th><th>Tutar</th><th>Kayıtlar</th><th>Motor</th></tr>"]
    for s in rows[:MAX_ALERTS]:
        engine = s['engine']
        out.append(f"<tr><td>{_e(s['id'])}</td><td>{_e(s['title'])}</td><td>{_e(s['date'])}</td><td>{_e(s['supplier_id'])}</td>"
                   f"<td>{_e(_money(s['amount'], s['currency']))}</td>"
                   f"<td>{_e(' '.join([*s['invoices'], *s['orders'], *s['payments']]))}</td>"
                   f"<td>{_e(engine.get('status'))}{'; ' + _e((engine.get('missing_information') or [''])[0]) if engine.get('missing_information') else ''}</td></tr>")
    return ''.join(out) + '</table></section>'
