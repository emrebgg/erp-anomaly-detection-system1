"""Printable audit report of a finished run (one self-contained HTML page).

Each alert carries what an auditor needs on paper: the engine's finding and
computed facts, the source records, the legal provisions valid on the transaction
date with their official excerpts, the accepted LLM rationale (if any, with its
text warnings) and the auditor's decision. The page prints to A4; the browser's
"Save as PDF" makes the PDF. Nothing here is a legal verdict.
"""
import secrets
import time
from html import escape

from .detect import TYPES
from .service import TRIAGE_LABELS, NotReady, _decisions, alert_key, detail

MAX_ALERTS = 300
STATUSES = ('open', 'reviewed', 'false_alarm', 'escalated')
RECORD_FIELDS = {
    'orders': (('need_id', 'İhtiyaç'), ('method', 'Yöntem'), ('limit_location', 'Limit yeri'),
               ('approval_date', 'Onay tarihi'), ('market_research_date', 'Fiyat araştırması tarihi')),
    'invoices': (('invoice_no', 'Belge no'), ('order_id', 'Sipariş'), ('status', 'Durum')),
    'payments': (('invoice_id', 'Fatura'), ('bank_reference', 'Banka işlem no'), ('kind', 'Tür'), ('status', 'Durum')),
    'receipts': (('order_id', 'Sipariş'), ('accepted', 'Kabul')),
}
# Same wording as the screen (ErpAuditPage VALUE_TEXT).
VALUE_TEXT = {'issued': 'Düzenlendi', 'cancelled': 'İptal', 'credit': 'Alacak', 'completed': 'Tamamlandı',
              'reversed': 'Ters kayıt', 'pending': 'Bekliyor', 'settlement': 'Kesin ödeme', 'advance': 'Avans',
              'unknown': 'Bilinmiyor', 'direct_22d': '22/d', 'open': 'Açık ihale', 'metropolitan': 'büyükşehir',
              'other': 'diğer', 'True': 'Evet', 'False': 'Hayır'}
TABLE_LABEL = {'orders': 'Sipariş', 'invoices': 'Fatura', 'payments': 'Ödeme', 'receipts': 'Kabul'}
TEMPORAL = {'verified': 'işlem tarihinde yürürlükte (doğrulandı)'}

CSS = """
@page { size: A4; margin: 16mm 14mm; }
* { box-sizing: border-box; }
body { font: 10.5pt/1.45 "Segoe UI", system-ui, sans-serif; color: #1c1b19; margin: 0 auto; max-width: 190mm; padding: 8mm 0; }
h1 { font-size: 17pt; margin: 0 0 2mm; }
h2 { font-size: 12pt; margin: 0 0 1.5mm; }
h3 { font-size: 10pt; margin: 3mm 0 1mm; text-transform: uppercase; letter-spacing: .04em; color: #5b5750; }
p { margin: 1mm 0; }
.muted { color: #5b5750; font-size: 9pt; }
.box { border: 1px solid #d8d3c8; border-radius: 3px; padding: 3mm 4mm; margin: 3mm 0; }
.note { background: #faf6ea; border-color: #e3d3a1; }
.warn { background: #fdf1e7; border-color: #e7b98f; }
table { width: 100%; border-collapse: collapse; margin: 1mm 0; font-size: 9.5pt; }
th, td { text-align: left; padding: 1mm 2mm 1mm 0; border-bottom: 1px solid #e6e1d6; vertical-align: top; }
th { font-weight: 600; color: #5b5750; font-size: 8.5pt; }
.finding-table th { width: 22mm; white-space: nowrap; }
td.n { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
blockquote { margin: 1mm 0; padding: 1mm 3mm; border-left: 2px solid #b89a4e; font-size: 9.5pt; }
.alert { border-top: 2px solid #1c1b19; padding-top: 3mm; margin-top: 6mm; break-inside: avoid-page; }
.signals { border-top: 2px solid #1c1b19; padding-top: 3mm; margin-top: 6mm; }
.tag { display: inline-block; border: 1px solid #c9c2b2; border-radius: 9px; padding: 0 2mm; font-size: 8.5pt; margin-right: 1mm; }
.toolbar { position: sticky; top: 0; background: #fff; padding: 2mm 0; border-bottom: 1px solid #e6e1d6; margin-bottom: 3mm; }
.toolbar button { font: inherit; padding: 1.5mm 4mm; cursor: pointer; }
@media print { .toolbar { display: none; } body { padding: 0; } }
"""


def _e(value):
    return escape('' if value is None else str(value))


def money(amount, currency):
    text = f'{float(amount):,.2f}'.replace(',', ' ').replace('.', ',').replace(' ', '.')
    return f'₺{text}' if currency == 'TRY' else f'{text} {currency}'


def day(iso):
    return '.'.join(reversed(str(iso)[:10].split('-'))) if iso else '—'


def _link(url):
    url = str(url or '')
    if url.startswith(('https://', 'http://')):
        return f'<a href="{_e(url)}">{_e(url)}</a>'
    return _e(url)


def _source_label(run):
    src = run.source or {}
    if src.get('kind') == 'sample':
        return f"Örnek sentetik hastane defteri (tohum {src.get('seed')})"
    return f"Yüklenen defter: {src.get('name', 'defter.json')}"


def _alert_section(d, alert):
    a = d['alert']
    parts = [f'<section class="alert" id="{_e(a["id"])}">',
             f'<h2>{_e(a["id"])} · {_e(TYPES[a["type"]])}</h2>']
    af = d.get('audit_finding')
    if af:
        if af.get('criteria'):
            criteria_html = '<br>'.join(
                f'{_e(c["law"])} m.{_e(c["article"])} · {_e(c["title"])}' for c in af['criteria']
            )
        else:
            criteria_html = _e(af.get('criteria_note') or '—')
        eff = af['effect']
        effect_html = f'{_e(eff["label"])}: {_e(money(eff["amount"], eff["currency"]))}'
        rationale_text = 'yerel model gerekçesi aşağıda' if af.get('rationale_status') == 'accepted' else 'henüz yazılmadı'
        parts.append(
            '<div class="box"><h3>Denetim bulgusu</h3><table class="finding-table">'
            f'<tr><th>Tespit</th><td>{_e(af.get("condition"))}</td></tr>'
            f'<tr><th>Kriter</th><td>{criteria_html}</td></tr>'
            f'<tr><th>Etki</th><td>{effect_html}</td></tr>'
            f'<tr><th>Neden</th><td>{_e(af.get("cause"))}</td></tr>'
            f'<tr><th>Öneri</th><td>{_e(af.get("recommendation"))}</td></tr>'
            '</table>'
            f'<p class="muted">Bulgu taslağıdır; hukuki karar değildir. Gerekçe: {rationale_text}</p></div>'
        )
    parts.append(f'<p><span class="tag">{_e(money(a["risk_amount"], a["currency"]))}</span>'
                 f'<span class="tag">{_e(day(a["date"]))}</span><span class="tag">Tedarikçi {_e(a["supplier_id"])}</span>'
                 f'<span class="tag">{ {"engine": "Kural motoru teyit etti", "rule_candidate": "ERP kuralı adayı"}.get(d["finding"]["origin"], "Model adayı")}'
                 + (f' · olasılık {a["probability"]:.3f}' if a.get('probability') is not None else '') + '</span>'
                 '<span class="tag">Hukuki hüküm verilmedi</span></p>')
    triage = d.get('triage')
    label = TRIAGE_LABELS[triage['status'] if triage else 'open']
    parts.append(f'<div class="box note"><strong>Denetçi kararı:</strong> {_e(label)}'
                 + (f' · {_e(triage["updated"][:16].replace("T", " "))}<br>{_e(triage["note"])}' if triage and triage.get('note')
                    else (f' · {_e(triage["updated"][:16].replace("T", " "))}' if triage else ' (henüz karar verilmedi)'))
                 + '</div>')
    parts.append(f'<h3>Bulgu</h3><p><strong>{_e(d["finding"]["title"])}</strong></p><p>{_e(d["finding"]["observation"])}</p>')
    if d['facts']:
        parts.append('<h3>Hesaplanan olgular</h3><table><tr><th>Kimlik</th><th>Olgu</th><th>Değer</th></tr>'
                     + ''.join(f'<tr><td>{_e(f["id"])}</td><td>{_e(f["label"])}</td><td class="n">{_e(f["value"])}</td></tr>'
                               for f in d['facts']) + '</table>')
    rows = []
    for ev in d['records']:
        rec, table = ev['record'], ev['table']
        extra = ' · '.join(f'{label}: {VALUE_TEXT.get(str(rec[k]), rec[k])}' for k, label in RECORD_FIELDS.get(table, ())
                           if rec.get(k) not in (None, ''))
        amount = money(rec['amount'], rec.get('currency', a['currency'])) if rec.get('amount') not in (None, '') else '—'
        rows.append(f'<tr><td>{_e(TABLE_LABEL.get(table, table))}</td><td>{_e(rec.get("id"))}</td><td>{_e(day(rec.get("date")))}</td>'
                    f'<td class="n">{_e(amount)}</td><td>{_e(extra)}</td></tr>')
    parts.append('<h3>Kaynak kayıtlar</h3><table><tr><th>Tür</th><th>Kayıt</th><th>Tarih</th><th>Tutar</th><th>Ayrıntı</th></tr>'
                 + ''.join(rows) + '</table>')
    legal = d['legal']
    parts.append('<h3>İşlem tarihinde geçerli mevzuat dayanağı</h3>')
    if not legal['sources']:
        parts.append(f'<p class="muted">Kaynak bağlanmadı{": " + _e(legal["abstention_reason"]) if legal.get("abstention_reason") else "."}</p>')
    for s in legal['sources']:
        status = '; '.join(f'{day(r["date"])}: {TEMPORAL.get(r["status"], r["status"])}' for r in s['resolutions'])
        parts.append(f'<div class="box"><p><strong>{_e(s["law"])} · {_e(s["article"])}</strong> — {_e(s["title"])}</p>'
                     f'<p class="muted">Sürüm {_e(s["version_id"])} · {_e(status)}</p>'
                     + ''.join(f'<blockquote>{_e(x["text"])}</blockquote>' for x in s['excerpts'])
                     + f'<p><em>Bulguyla bağlantı:</em> {_e(s["finding_connection"])}</p>'
                     f'<p class="muted">Eşleme sınırı: {_e(s["mapping_limit"])}<br>Kaynak: {_link(s["url"])}</p></div>')
    ex = d.get('explanation')
    parts.append('<h3>Yerel LLM gerekçesi</h3>')
    if ex and ex.get('status') == 'llm_draft' and isinstance(ex.get('output'), dict):
        out = ex['output']
        parts.append(f'<p>{_e(out.get("case_summary"))}</p>'
                     + ''.join(f'<p>{_e(c["explanation"])} <span class="muted">[{_e(", ".join(c["source_ids"]))} · '
                               f'{_e(", ".join(c["fact_ids"]))}]</span></p>' for c in out.get('connections', []))
                     + f'<p class="muted">V3 denetiminden geçti (şema, olgu/kaynak bağları, sayılar, koşullu dil, kesin hüküm yasağı) · '
                     f'{_e((ex.get("model_identity") or {}).get("model"))}. Hukuki görüş değildir.</p>')
        if ex.get('lint'):
            parts.append('<div class="box warn"><strong>Metin uyarısı:</strong><ul>'
                         + ''.join(f'<li>{_e(w["message"])}</li>' for w in ex['lint']) + '</ul></div>')
        audit = (ex.get('text_audit') or {}).get('warnings') or []
        if audit:
            parts.append('<div class="box warn"><strong>Ek metin denetimi:</strong><ul>'
                         + ''.join(f'<li>{_e(w["message"])} <span class="muted">“{_e(w["excerpt"])}”</span></li>' for w in audit)
                         + '</ul></div>')
    else:
        parts.append(f'<p class="muted">Gerekçe üretilmedi{f" (son deneme: {_e(ex.get("status"))})" if ex else ""}.</p>')
    finding = d['finding']
    if finding['missing_information'] or finding['alternative_explanations']:
        parts.append('<h3>Kesinleşmeden önce</h3><ul>' + ''.join(f'<li>{_e(m)}</li>' for m in finding['missing_information']) + '</ul>'
                     + ''.join(f'<p class="muted">Başka açıklama: {_e(m)}</p>' for m in finding['alternative_explanations']))
    parts.append('</section>')
    return ''.join(parts)


def report_html(manager, run, types=None, statuses=None, supplier=None, date_from=None, date_to=None, min_amount=None):
    """Return (html, content_security_policy) for the run's alerts after the filters."""
    snap = run.snapshot()
    if snap['state'] != 'done':
        raise NotReady('Tarama henüz tamamlanmadı veya başarısız oldu.')
    decisions = _decisions(run)
    chosen = [a for a in snap['result']['alerts']
              if (not types or a['type'] in types) and (not supplier or a['supplier_id'] == supplier)
              and (not date_from or a['date'] >= date_from) and (not date_to or a['date'] <= date_to)
              and (min_amount is None or a['risk_amount'] >= min_amount)
              and (not statuses or (decisions.get(alert_key(a)) or {}).get('status', 'open') in statuses)]
    shown, skipped = chosen[:MAX_ALERTS], max(0, len(chosen) - MAX_ALERTS)
    sections, failed = [], []
    for a in shown:
        try:
            sections.append(_alert_section(detail(manager, run, a), a))
        except NotReady:
            failed.append(a['id'])
    ledger = run.ledger
    by_type = {}
    for a in chosen:
        by_type[a['type']] = by_type.get(a['type'], 0) + 1
    filters = []
    if types:
        filters.append('tür: ' + ', '.join(TYPES[t] for t in sorted(types)))
    if supplier:
        filters.append(f'tedarikçi: {supplier}')
    if date_from or date_to:
        filters.append(f'tarih: {day(date_from) if date_from else "…"} – {day(date_to) if date_to else "…"}')
    if min_amount is not None:
        currencies = {a['currency'] for a in chosen}
        filters.append('risk tutarı en az ' + (money(min_amount, currencies.pop()) if len(currencies) == 1 else f'{min_amount:g}'))
    if statuses:
        filters.append('durum: ' + ', '.join(TRIAGE_LABELS[s] for s in STATUSES if s in statuses))
    matcher = snap['result'].get('matcher', {})
    head = (f'<h1>ERP satın alma denetimi · uyarı raporu</h1>'
            f'<p>{_e(_source_label(run))} · denetim tarihi {_e(day(ledger["context"].get("audit_date")))} · '
            f'{len(ledger["invoices"]):,} fatura, {len(ledger["payments"]):,} ödeme, {len(ledger["orders"]):,} sipariş'.replace(',', '.')
            + '</p>'
            f'<p class="muted">Rapor {_e(time.strftime("%d.%m.%Y %H:%M"))} · tarama {_e(run.id)} · '
            f'defter özeti {_e((run.fingerprint or "")[:12])} · eşleştirici {_e(str(matcher.get("model_sha256") or "")[:12])} '
            f'eşik {_e(matcher.get("threshold"))}</p>'
            f'<div class="box"><p><strong>{len(chosen)} uyarı</strong>'
            + (f' ({_e("; ".join(filters))})' if filters else '') + ': '
            + _e(' · '.join(f'{TYPES[t]} {n}' for t, n in sorted(by_type.items()))) + '</p>'
            + (f'<p class="muted">Sayfa sınırı nedeniyle ilk {MAX_ALERTS} uyarı gösterildi; {skipped} uyarı CSV raporunda.</p>' if skipped else '')
            + (f'<p class="muted">Yeniden doğrulanamayan uyarılar: {_e(", ".join(failed))}</p>' if failed else '')
            + '<p class="muted">Uyarılar inceleme adayıdır, hukuki karar değildir. Kural uyarıları kayıtların kendisi üzerinde '
              'kural motoruyla teyit edildi; benzer numaralı mükerrer faturalar istatistiksel model adayıdır. Mevzuat bağlantıları '
              'işlem tarihinde yürürlükte olan, korpusta doğrulanmış hükümlerle sınırlıdır. LLM gerekçeleri biçim ve kaynak '
              'denetiminden geçmiş taslaklardır; hukuki doğrulama yapılmadı (legal_validation: false).</p></div>')
    nonce = secrets.token_urlsafe(16)
    page = ('<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>ERP denetim raporu · {_e(run.id)}</title><style nonce="{nonce}">{CSS}</style></head><body>'
            '<div class="toolbar"><button type="button" id="print">Yazdır / PDF olarak kaydet</button></div>'
            + head + ''.join(sections) + _signals_html(snap['result'].get('signals'))
            + f'<script nonce="{nonce}">document.getElementById("print").addEventListener("click",()=>window.print());</script>'
            '</body></html>')
    csp = (f"default-src 'none'; style-src 'nonce-{nonce}'; script-src 'nonce-{nonce}'; base-uri 'none'; "
           "form-action 'none'; frame-ancestors 'none'")
    return page, csp


def _signals_html(block):
    """Review signals (not alerts) as one table; they never reach the local model."""
    rows = (block or {}).get('signals') or []
    if not rows:
        return ''
    out = [f'<section class="signals"><h2>İnceleme işaretleri ({len(rows)})</h2>'
           '<p class="muted">Uyarı değildir ve yerel modele gönderilmez. Siparişten önce tarihli fatura için kural motorunda '
           'kontrol ve korpusta hüküm eşlemesi yoktur; diğer türlerde motor eksik belgeyi yazar, hüküm vermez. '
           'Süzgeçler bu tabloya uygulanmaz.</p><table>'
           '<tr><th>İşaret</th><th>Tür</th><th>Tarih</th><th>Tedarikçi</th><th>Tutar</th><th>Kayıtlar</th><th>Motor</th></tr>']
    for s in rows[:MAX_ALERTS]:
        engine = s['engine']
        missing = (engine.get('missing_information') or [''])[0]
        out.append(f'<tr><td>{_e(s["id"])}</td><td>{_e(s["title"])}</td><td>{_e(s["date"])}</td><td>{_e(s["supplier_id"])}</td>'
                   f'<td class="n">{_e(money(s["amount"], s["currency"]))}</td>'
                   f'<td>{_e(" ".join([*s["invoices"], *s["orders"], *s["payments"]]))}</td>'
                   f'<td>{_e(engine.get("status"))}{"; " + _e(missing) if missing else ""}</td></tr>')
        if engine.get('status') == 'control_standard':
            ref_parts = []
            for src in engine.get('sources') or []:
                for ex in src.get('excerpts') or []:
                    ref_parts.append(f'<blockquote>{_e(ex.get("text"))}</blockquote>')
                if src.get('instrument'):
                    ref_parts.append(f'<p class="muted">{_e(src["instrument"])}</p>')
            if engine.get('note'):
                ref_parts.append(f'<p class="muted">{_e(engine["note"])}</p>')
            if ref_parts:
                out.append(f'<tr><td colspan="7">{"".join(ref_parts)}</td></tr>')
    if len(rows) > MAX_ALERTS:
        out.append(f'<tr><td colspan="7" class="muted">İlk {MAX_ALERTS} işaret gösterildi; tamamı işaret CSV dosyasında.</td></tr>')
    return ''.join(out) + '</table></section>'
