"""Deterministic lexical semantic screen for accepted explanation drafts.

The screen compares an accepted draft (``case_summary`` + ``connections``)
with the exact packet that was sent to the model. It reports *flags that need
human attention*; it never declares a draft semantically or legally correct.
Every output therefore carries ``semantic_validation: False`` and
``legal_validation: False``.

Checks (thresholds fixed before any expert data; see docs/SEMANTIC_SCREEN_V1_2026-12-16.md
for the development history of the rules):

* ``number_not_in_packet``    a number/date in the prose is absent from the packet
* ``definite_verdict``        the existing narrow verdict guard fires
* ``uncited_law_reference``   a law number / article in a connection is not in its cited sources
* ``absence_claim``           the prose asserts a document/delivery (not merely an ERP record) does not exist
* ``polarity_flip``           the summary negates a verb that the finding does not negate
* ``low_grounding``           too many content words are not found anywhere in the packet
* ``unsupported_sentence``    one sentence is mostly made of content words absent from the packet
* ``weak_source_support``     a connection shares too few content words with its cited sources/facts
* ``no_hedge``                a connection body contains no conditional / review language
* ``fact_values_missing``     none of the cited facts' values are reflected in the prose
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from datetime import datetime
import re

import snowballstemmer

from procurement_rag.prose_checks import definite_verdict

SCREEN_VERSION = 'semantic_screen_v1'
LOW_GROUNDING_THRESHOLD = 0.25
WEAK_SUPPORT_THRESHOLD = 0.30
SENTENCE_UNSUPPORTED_THRESHOLD = 0.40
SENTENCE_MIN_UNSUPPORTED = 3
PREFIXES = (
    'Hükmün bütün koşulları asıl belgelerle doğrulanırsa, ',
    'Bu hüküm yalnız fatura kimliği için bağlam sağlar; ',
)
# Words the policy instructions themselves put into the model's mouth. They are
# not facts, so they must not count as "unsupported" content.
POLICY_VOCABULARY = '''
satın alma karar destek kanıt açıklama taslak kayıt sorgu mevzuat metin veri talimat harici bilgi olay belge kişi
hesaplama hüküm olgu özet gözlem bağlantı resmî resmi ilişki uygulama somut koşul doğrulama doğrulanmalı
doğrulanması gereken gerekir gerekmektedir sözcük benzerlik madde hukuken kurum işlem kapsam beyan asıl anomali
tek başına ihlal kaynak kimlik rakam değer aynen eksik erp fiziksel yokluk mal referans avans mahsup kısmi aktarım
alternatif stoklama aciliyet ayrı yön ürün liste dışlama alıntı ihtiyat uygunluk suç ceza kamu zarar karar yeterli
açık kontrol soru incelenecek konu inceleme incelenmeli incelenmesi değerlendirme değerlendirilebilir değerlendirilmeli
diğer sağlanmış anlam fatura bağlam ilgili ilişkili olabilir durum husus bu nedenle ancak ayrıca ise ile ve veya
çerçeve kapsamında açısından bakımından gereği uyarınca uyum usul usulüne uygun belirtilen tarih tutar toplam sayı
oluşup oluşmadığı olup olmadığı nitelik niteliği taşıyıp taşımadığı netleştirilmeli teyit edilmeli gösterir göstermektedir
görülmektedir anlaşılmaktadır işaret eder sıra süreç aşama hak sahibi ödeme emri gerçekleştirme kanun sayılı
'''
# Turkish renderings of the English event/table codes used inside packets
# (order, acceptance, invoice, payment, transition, duration ...) and neutral
# reporting verbs. They describe the packet; they are not new facts.
DOMAIN_GLOSSARY = '''
sipariş kabul fatura ödeme tahsilat banka tedarikçi alıcı geçiş süre süresi gün günlük takvim analiz analizi sonuç
sonucunda tespit kayıt kaydı kaydedilmiştir sistem sistemdeki ölçüm ölçümler ardından boyunca üzerinde üzerindedir
ortaya koymaktadır sürmüştür aşmıştır aşmaktadır eşik referans bekleme nicelik sayısı adet işlem toplam miktar fiyat
satır kalem komisyon muayene teslim onay piyasa araştırma doğrudan temin tıbbi ilaç
'''
STOPWORDS = set('''
ve veya ile ama ancak fakat de da ki bu şu o bir iki üç her hiç çok az daha en gibi için kadar göre sonra önce
olarak olan olup olması olduğu olduğunu olduğundan ise mi mı mu mü ne neden nasıl hangi tüm bütün aynı ayrıca
yalnız sadece hem ya yani dolayı üzere karşı arasında içinde üzerinde altında tarafından itibaren rağmen
'''.split())
_STEMMER = snowballstemmer.stemmer('turkish')
_WORD = re.compile(r'[a-zçğıöşüâîû]+', re.I)
_NUMBER = re.compile(r'\d[\d.,:/%\-]*')
_LAW = re.compile(r'(\d{3,4})\s+sayılı', re.I)
_ARTICLE = re.compile(r'(?:\bm\.\s*(\d{1,3})|(\d{1,3})\s*\.?\s*madde(?:si|sinin|sine|sinde)?)', re.I)
_ABSENCE = re.compile(
    r'\b\w*(?:bulunmamaktadır|bulunmamakta|bulunmuyor|bulunmamıştır|mevcut\s+değil(?:dir)?|yoktur|'
    r'yapılmamıştır|düzenlenmemiştir|düzenlenmemiş|alınmamıştır|eksiktir|kaydedilmemiştir)\b', re.I)
_RECORD_LEVEL = re.compile(r'\bkay[ıi]t|\bkayd[ıi]', re.I)
_HEDGE = re.compile(
    r'(?:olabil|ebil|abil|doğrulan|incelen|değerlendiril|gerek|koşul|teyit|kontrol edil|netleştiril|'
    r'kanıtlamaz|anlamına gelmez|kesinleşmedi|ihtimal|araştırıl)', re.I)
_NEGATED_VERB = re.compile(r'^([a-zçğıöşü]{2,}?)(?:mamakta|memekte|mamış|memiş|mıyor|miyor|muyor|müyor|maz|mez)', re.I)


def _lower(text: str) -> str:
    return text.replace('I', 'ı').replace('İ', 'i').lower()


def _tokens(text: str) -> list[str]:
    return [w for w in _WORD.findall(_lower(text)) if len(w) > 2 and w not in STOPWORDS]


def _keys(token: str) -> set[str]:
    stem = _STEMMER.stemWord(token)
    keys = {token, stem}
    if len(token) >= 5:
        keys.add('p5:' + token[:5])
    return keys


def _vocab(texts) -> set[str]:
    vocab: set[str] = set()
    for text in texts:
        for tok in _tokens(text):
            vocab |= _keys(tok)
    return vocab


def _supported(token: str, vocab: set[str]) -> bool:
    stem = _STEMMER.stemWord(token)
    if token in vocab or stem in vocab:
        return True
    return len(token) >= 5 and ('p5:' + token[:5]) in vocab


def _strings(value, skip=('retrievals', 'source_gate_rejections', 'request', 'document_sha256',
                          'text_sha256', 'analysis_sha256', 'url', 'document_urls')):
    if isinstance(value, dict):
        for k, v in value.items():
            if k in skip:
                continue
            yield from _strings(v, skip)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v, skip)
    elif isinstance(value, (str, int, float)) and not isinstance(value, bool):
        yield str(value)


def normalise_number(token: str) -> str:
    token = token.rstrip('.,:-/')
    if re.fullmatch(r'\d{2}\.\d{2}\.\d{4}', token):
        try:
            return datetime.strptime(token, '%d.%m.%Y').date().isoformat()
        except ValueError:
            return token
    if re.fullmatch(r'\d{1,3}(?:\.\d{3})+,\d+', token) or re.fullmatch(r'\d+,\d+', token):
        token = token.replace('.', '').replace(',', '.')
    elif re.fullmatch(r'\d{1,3}(?:,\d{3})+(?:\.\d+)?', token):
        token = token.replace(',', '')
    elif re.fullmatch(r'\d{1,3}(?:\.\d{3})+', token):
        token = token.replace('.', '')
    if re.fullmatch(r'\d+(?:\.\d+)?', token):
        try:
            return format(Decimal(token).normalize(), 'f')
        except InvalidOperation:
            return token
    return token


def numbers(text: str) -> set[str]:
    out = set()
    for tok in _NUMBER.findall(text):
        tok = tok.rstrip('.,:-/')
        if not tok:
            continue
        out.add(normalise_number(tok))
        # "2026-10-08" style dates also contribute their parts (e.g. "10. gün").
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', tok):
            out.update(str(int(p)) for p in tok.split('-'))
    return out


def _strip_prefix(text: str) -> str:
    for prefix in PREFIXES:
        if text.startswith(prefix):
            return text[len(prefix):]
    return text


def _source_text(source: dict) -> list[str]:
    parts = [source.get(k, '') for k in ('law', 'article', 'title', 'mapping_limit', 'finding_connection', 'source_id')]
    parts += [e.get('text', '') for e in source.get('excerpts', []) if isinstance(e, dict)]
    return [str(p) for p in parts if p]


def _fact_text(packet: dict, fact_ids) -> list[str]:
    facts = [f for f in packet.get('facts', []) if f.get('id') in set(fact_ids)]
    evidence = {e for f in facts for e in [*f.get('evidence_ids', []), *f.get('event_ids', [])]}
    texts = [f"{f.get('label', '')} {f.get('value', '')}" for f in facts]
    for rec in packet.get('records', []) + packet.get('events', []):
        if isinstance(rec, dict) and (rec.get('id') in evidence or not evidence):
            texts.extend(_strings(rec))
    return texts


def _polarity_flip(summary: str, reference: str) -> list[str]:
    """Negated verbs in the summary whose root is not negated in the finding itself."""
    ref_negated_roots = {m.group(1) for m in map(_NEGATED_VERB.match, _tokens(reference)) if m}
    hits = []
    for tok in _tokens(summary):
        m = _NEGATED_VERB.match(tok)
        if m and not any(m.group(1).startswith(r) or r.startswith(m.group(1)) for r in ref_negated_roots):
            hits.append(tok)
    return hits


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r'(?<=[.!?])\s+', text) if s.strip()]


def screen(packet: dict, output: dict) -> dict:
    """Return the deterministic screen result for one accepted draft."""
    sources = {s['source_id']: s for s in packet.get('sources', []) if isinstance(s, dict) and 'source_id' in s}
    packet_strings = list(_strings(packet))
    packet_numbers = set().union(*(numbers(s) for s in packet_strings)) if packet_strings else set()
    packet_vocab = _vocab(packet_strings) | _vocab([POLICY_VOCABULARY, DOMAIN_GLOSSARY])
    summary = str(output.get('case_summary', ''))
    connections = [c for c in output.get('connections', []) if isinstance(c, dict)]
    flags: list[dict] = []

    def flag(code, where, detail=None):
        flags.append({'code': code, 'where': where, **({'detail': detail} if detail is not None else {})})

    all_prose = [('case_summary', summary)] + [(f'connections[{i}]', c.get('explanation', '')) for i, c in enumerate(connections)]
    unsupported_total = content_total = 0
    for where, text in all_prose:
        body = _strip_prefix(text)
        bad = sorted(n for n in numbers(body) if n not in packet_numbers)
        if bad:
            flag('number_not_in_packet', where, bad)
        if definite_verdict(text):
            flag('definite_verdict', where)
        # Saying that an ERP *record* is absent restates the finding itself;
        # the risk is presenting a document or delivery as physically absent.
        absent = [m.group(0) for sentence in _sentences(body) if not _RECORD_LEVEL.search(sentence)
                  for m in _ABSENCE.finditer(sentence)]
        if absent:
            flag('absence_claim', where, absent)
        toks = _tokens(body)
        unsup = [t for t in toks if not _supported(t, packet_vocab)]
        unsupported_total += len(unsup)
        content_total += len(toks)
        for sentence in _sentences(body):
            s_toks = _tokens(sentence)
            s_unsup = [t for t in s_toks if not _supported(t, packet_vocab)]
            if len(s_unsup) >= SENTENCE_MIN_UNSUPPORTED and len(s_unsup) / len(s_toks) > SENTENCE_UNSUPPORTED_THRESHOLD:
                flag('unsupported_sentence', where, s_unsup)

    reference = ' '.join([str(packet.get('observation', '')), str(packet.get('finding_reason', ''))]
                         + [str(f.get('label', '')) for f in packet.get('facts', [])])
    flipped = _polarity_flip(summary, reference)
    if flipped:
        flag('polarity_flip', 'case_summary', flipped)

    connection_support = []
    for i, conn in enumerate(connections):
        where = f'connections[{i}]'
        body = _strip_prefix(str(conn.get('explanation', '')))
        cited = [sources[s] for s in conn.get('source_ids', []) if s in sources]
        cited_text = [t for s in cited for t in _source_text(s)]
        cited_vocab = _vocab(cited_text + _fact_text(packet, conn.get('fact_ids', [])) + [reference]) | _vocab([POLICY_VOCABULARY, DOMAIN_GLOSSARY])
        toks = _tokens(body)
        support = (sum(_supported(t, cited_vocab) for t in toks) / len(toks)) if toks else 1.0
        connection_support.append(round(support, 4))
        if support < 1 - WEAK_SUPPORT_THRESHOLD:
            flag('weak_source_support', where, round(support, 4))
        cited_laws = set().union(*(set(_LAW.findall(' '.join(_source_text(s)))) | set(re.findall(r'\d{3,4}', s['source_id'])) for s in cited)) if cited else set()
        cited_articles = set()
        for s in cited:
            cited_articles |= set(re.findall(r'\d{1,3}', f"{s.get('article', '')} {s['source_id']}"))
        laws = set(_LAW.findall(body))
        arts = {a or b for a, b in _ARTICLE.findall(body)}
        wrong = sorted((laws - cited_laws) | {f'm.{a}' for a in arts - cited_articles})
        if wrong:
            flag('uncited_law_reference', where, wrong)
        if not _HEDGE.search(body):
            flag('no_hedge', where)

    fact_values = []
    for f in packet.get('facts', []):
        fact_values.extend(n for n in numbers(str(f.get('value', ''))) if len(n) > 1)
    prose_numbers = set().union(*(numbers(t) for _, t in all_prose)) if all_prose else set()
    coverage = (sum(v in prose_numbers for v in set(fact_values)) / len(set(fact_values))) if fact_values else None
    if coverage == 0:
        flag('fact_values_missing', 'all')

    unsupported_ratio = (unsupported_total / content_total) if content_total else 0.0
    if unsupported_ratio > LOW_GROUNDING_THRESHOLD:
        flag('low_grounding', 'all', round(unsupported_ratio, 4))

    codes = sorted({f['code'] for f in flags})
    return {
        'screen_version': SCREEN_VERSION,
        'status': 'needs_attention' if codes else 'no_flag',
        'flag_codes': codes,
        'flags': flags,
        'metrics': {
            'unsupported_content_ratio': round(unsupported_ratio, 4),
            'content_tokens': content_total,
            'connection_source_support': connection_support,
            'fact_value_coverage': None if coverage is None else round(coverage, 4),
        },
        'semantic_validation': False,
        'legal_validation': False,
    }
