"""Escaped printable invoice evidence, draft and self-reported human review."""
from html import escape
import json
from secrets import token_urlsafe

from .invoice_workflow import validate_packet


def printable(value):
    packet = validate_packet(value['packet']); detail = packet['inference']; nonce = token_urlsafe(24)
    esc = lambda v: escape(str(v), quote=True)
    dump = lambda v: esc(json.dumps(v, ensure_ascii=False, indent=2))
    checks = ''.join(f'<tr><td>{esc(c["label"])}</td><td>Kapsam doğrulanamadı</td><td>{esc(c["reason"])}<br>{esc(", ".join(c["missing_fields"]))}</td></tr>' for c in packet['scope_checks'])
    refs = ''.join('<pre>'+dump(r)+'</pre>' for r in detail['references']) or '<p>Uygun daha eski eş işlem yok.</p>'
    attempts = value['attempts']; latest = attempts[-1] if attempts else None
    drafts = '<p>Yerel model çağrılmadı.</p>'
    if latest:
        drafts = f'<p>Son model isteği: {esc(latest["state"])} · Model: {esc(latest["request"]["model"])} · {esc(latest["executed_at"])}</p>'
        if latest['state'] == 'accepted':
            drafts += ''.join(f'<article><h3>Yazılı gerekçe taslağı</h3><p>{esc(d["text"])}</p><p>{esc(d["legal_context"])}</p><p>{esc(d["missing_information"])}</p><p>Kanıtlar: {esc(", ".join(d["evidence_ids"]))}</p></article>' for d in latest['draft'])
        else: drafts += '<p>Model yanıtı kabul edilmedi; geçerli açıklama sayılmaz.</p>'
    review = value['review']
    html = f'''<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>Fatura inceleme raporu</title>
    <style nonce="{nonce}">body{{font:15px/1.55 system-ui;margin:36px auto;max-width:1000px;padding:0 24px;color:#222}}h1{{font-size:28px}}table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #bbb;padding:8px;text-align:left;vertical-align:top}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px}}.notice{{padding:14px;border:1px solid #a87922;background:#fff8e9}}article{{border-left:3px solid #aa8c56;padding:0 16px}}@media print{{body{{margin:0;padding:0}}h2,h3{{break-after:avoid}}pre,tr,article{{break-inside:avoid}}}}</style></head><body>
    <h1>Canlı fatura inceleme raporu</h1><p class="notice">Sentetik veriyle eğitilmiş model. Gerçek şirkette bağımsız doğrulama, hukuki hüküm veya doğrulanmış uzman onayı içermez.</p>
    <p>İşlem: {esc(packet['record_id'])}<br>Hazırlama: {esc(packet['prepared_at'])} · Dosya sürümü: {esc(value['revision'])}</p>
    <h2>Gözlem ve karar</h2><p>{esc(packet['observation'])}</p><p>{esc(packet['follow_up'])}</p>
    <p>Skor: {esc(detail['score'])} · Sabit eşik: {esc(detail['threshold'])}</p>
    <h2>Kaynak kayıt</h2><pre>{dump(detail['record'])}</pre><h2>Daha eski eş işlemler</h2>{refs}
    <h2>Hesaplanan geçmiş</h2><pre>{dump(detail['context'])}</pre>
    <h2>Girdi karşılaştırmaları</h2><p>{esc(detail['explanation_limit'])}</p><pre>{dump(detail['sensitivity'])}</pre>
    <h2>Mevzuat ve modül kapsamı</h2><p>{esc(packet['rag']['reason'])}</p><table><thead><tr><th>Kontrol</th><th>Durum</th><th>Gerekçe ve gerekli bilgi</th></tr></thead><tbody>{checks}</tbody></table>
    <h2>Yerel model</h2>{drafts}
    <h2>İnsan incelemesi</h2><p>İnceleyen: {esc(review['reviewer'] or 'Henüz belirtilmedi')} · Durum: {esc(review['status'])}</p>
    <p class="notice">Kimlik ve uzmanlık doğrulanmadı. Formun tamamlanması hukuk veya anlam doğruluğu yüzdesi üretmez.</p><pre>{dump(review)}</pre>
    <h2>Kanıt kimlikleri</h2><pre>{dump({k:packet[k] for k in ('run_id','input_sha256','model_sha256','packet_sha256')})}</pre>
    <h2>İşlem geçmişi</h2><pre>{dump(value['history'])}</pre>
    <details><summary>Ham model istek ve yanıtları</summary><pre>{dump(attempts)}</pre></details></body></html>'''
    return html, f"default-src 'none'; style-src 'nonce-{nonce}'; base-uri 'none'; frame-ancestors 'none'"
