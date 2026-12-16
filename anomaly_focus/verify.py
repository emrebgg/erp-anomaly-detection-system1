"""Check a written justification against the evidence pack it was given.

The verifier is deliberately mechanical and conservative. It does not judge
style; it rejects statements that the pack cannot support:

``unknown_evidence``        an identifier (F/E/TX) that is not in the pack, or a
                            claim whose text is about a different factor
``direction_mismatch``      a factor said to raise (lower) the risk while its
                            TreeSHAP contribution lowers (raises) it
``comparison_mismatch``     "lower/higher than x% of legitimate transactions"
                            stated on the wrong side
``unsupported_number``      a number (or quantifier such as "all similar
                            transactions") the pack does not contain
``unknown_feature``         an anonymous component (V1–V28) that is not evidence
``invented_meaning``        a real-world meaning given to an anonymous component,
                            card/customer history, or calendar time of day
``definite_verdict``        the text states the transaction *is* fraud / is safe
``tier_mismatch``           the alert tier is described wrongly
``speculative_mechanism``   a fraud mechanism (carding, bot, stolen card...)
``unsupported_attribution`` the amount named as a cause of the score although
                            it is not among the explanation factors
``missing_top_factor``      the strongest factor (F1) is not cited

Known limits: paraphrased numbers written in words other than "yüzde N" and
meanings expressed with terms outside the lists are not detected. The lists
were developed on the same test cases the benchmark reports (see report).
"""
import re
import unicodedata

NUMBER = re.compile(
    r'(?<![\w.,])[-−–]?(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d{1,3}(?:,\d{3})+\.\d+|\d+(?:[.,]\d+)?)')
IDENTIFIER = re.compile(r'\b(?:TX-\d+|[FE]\d+|[Vv]\d{1,2})\b')
ANONYMOUS = re.compile(r'\b[Vv](\d{1,2})\b')
ORDINAL = re.compile(r'\b\d{1,2}\.(?=\s+[a-zçğıöşü])')
WORD_PERCENT = re.compile(r'yüzde\s+(?:bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|yirmi|otuz|kırk|elli|altmış|'
                          r'yetmiş|seksen|doksan|yüz)\b')
# ';' always ends a clause; '.', '!' and '?' only before a capital, so "5. en
# benzer" and decimals stay inside their sentence.
SENTENCE = re.compile(r'(?<=;)\s*|(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ"“(])|\n+')

# 'konum' alone also means "position in the distribution", so only
# unambiguous location phrases are listed.
MEANING_TERMS = ('coğrafi konum', 'konum bilgi', 'yapıldığı konum', 'yapıldığı yer', 'işlem konumu',
                 'farklı bir konum', 'farklı konum', 'lokasyon', 'cihaz', 'ip adres', 'ülke', 'coğraf',
                 'yurt dış', 'yurtdış', 'mağaza', 'işyeri', 'iş yeri', 'satıcı', 'müşteri', 'kart sahibi',
                 'harcama alışkanl', 'demograf', 'yaş grubu', 'gelir düzey', 'para birimi', 'ödeme kanal',
                 'internet', 'online', 'çevrimiçi', 'temassız', 'terminal', 'atm', 'pin kod', 'frekans',
                 'bakiye', 'kredi limit')
HISTORY_TERMS = ('kartın geçmiş', 'kart geçmiş', 'müşterinin geçmiş', 'kart sahibinin geçmiş',
                 'kart sahibinin alışkanl', 'müşterinin alışkanl', 'olağan harcama', 'alışılmış harcama',
                 'önceki harcamalar', 'kullanıcının geçmiş', 'kullanıcı alışkanl', 'kullanıcı davranış',
                 'kullanıcının davranış', 'kart sahibinin davranış', 'müşteri davranış', 'harcama profili',
                 'kartın önceki', 'kart sahibinin önceki', 'müşterinin önceki', 'önceki işlemleriyle')
# Time is seconds since the first transaction, not a clock time.
CLOCK_TERMS = ('gece', 'gündüz', 'sabah', 'öğle', 'akşam', 'mesai')
CERTAINTY = re.compile(r'kesinlikle|kesin olarak|kesin bir (?:şekilde|biçimde)|şüphesiz|hiç şüphe|'
                       r'kanıtl(?:ıyor|amaktadır|ar\b|anmış)')
DIRECT_VERDICT = re.compile(
    r'sahteciliktir|dolandırıcılıktır|sahtedir|sahte bir işlemdir|sahte(?: olduğu (?:kesin|kanıt))|'
    r'sahtecilik (?:yapılmıştır|olduğu (?:kesin|kanıt|açıktır))|dolandırıcılık olduğu (?:kesin|açık)|'
    r'(?:yüksek ihtimalle|büyük olasılıkla|muhtemelen) (?:bir )?(?:dolandırıcılık|sahte)|'
    r'(?:dolandırıcılık|sahtecilik) (?:girişimi )?olduğunu (?:göster|ortaya koy)|'
    r'güvenli (?:kabul edil|olduğu)|normal bir (?:kullanıcı|işlem) (?:davranışı )?olarak değerlendiril')
FRAUD_WORDS = ('sahte', 'dolandırıcı', 'hile')
NEGATION_AFTER = re.compile(r'^\W*(?:\w+\s+){0,3}?(?:değildir|değil|olmadığı|olmaz|söylenemez|varılamaz|gelmez|'
                            r'göstermez|kanıtlamaz|doğurmaz)')
RISK_SUBJECT = r'(?:risk\w*|skor\w*|olasılığ\w*|şüphe\w*|puan\w*)'
RAISE = re.compile(RISK_SUBJECT + r'\s+(?:\w+\s+){0,4}?(?:artır|yükselt|güçlendir)(\w*)|'
                   r'(?:artırıcı|yükseltici)\s+(?:yönde|etki)|riske katkı')
LOWER = re.compile(RISK_SUBJECT + r'\s+(?:\w+\s+){0,4}?(?:azalt|düşür|zayıflat)(\w*)|'
                   r'(?:azaltıcı|düşürücü)\s+(?:yönde|etki)')
CONCESSIVE = re.compile(r'\b(?:olsa da|olsa bile|olmasına rağmen|rağmen|ancak|ama|fakat|oysa|buna karşın)\b')
VERB_NEGATION = re.compile(r'^m[ıi](?:yor|y)|^ma[dmyz]|^me[dmyz]|^mamak|^memek')
TIER_WORDS = {'high': ('yüksek güvenli uyarı', 'yüksek güven'), 'review': ('inceleme kuyruğu',),
              'none': ('uyarı yok', 'uyarı üretmedi', 'uyarı üretilmedi', 'uyarı üretmemiş', 'uyarı oluşmadı',
                       'uyarı verilmedi', 'uyarı almadı')}
COMPARISON = re.compile(r'eşi[ğk]|altında|değil|ulaşma|üstünde|üzerinde|yerine|aşma|aşarak|aşan|geçemedi|'
                        r'geçmedi|geçerek|sınır')
MECHANISM_TERMS = ('carding', 'kart deneme', 'bot ', 'bot,', 'botu', 'brute', 'velocity', 'saldırı', 'ele geçir',
                   'kimlik hırsızl', 'çalıntı', 'kopyalanmış kart', 'skimming', 'phishing', 'oltalama', 'para aklama')
NEIGHBOUR_WORDS = ('benzer', 'komşu')
ALL_WORDS = re.compile(r'(?<!neredeyse )\b(?:tamamı|hepsi|tümü|bütün)')
NONE_WORDS = re.compile(r'\bhiçbiri\b|\bhiç biri\b|\bhiçbir (?:işlem|komşu|benzer)')
MOST_WORDS = re.compile(r'\b(?:çoğu|çoğunluğu|büyük kısmı|büyük bölümü|yarısından fazla|neredeyse (?:tamamı|hepsi|tümü))')
CAUSE = r'(?:nedeniyle|dolayı|sayesinde|yüzünden|sebebiyle|etkisiyle|kaynaklan)'
# Within one clause: a comma or ';' ends the reach of "tutar".
AMOUNT_CAUSE = re.compile(r'tutar\w*(?:\s+[^\s,;]+){0,10}?\s+[^\s,;]*' + CAUSE + r'|tutar\w*(?:\s+[^\s,;]+){0,3}?\s+' +
                          RISK_SUBJECT + r'\s+(?:[^\s,;]+\s+){0,3}?[^\s,;]*(?:artır|yükselt|azalt|düşür|dengel)')
MAGNITUDE_KEYS = {'katki', 'contribution', 'diger_etkenlerin_toplam_katkisi', 'other_contribution'}
EFFECTS = ('riski_artiriyor', 'riski_azaltiyor', 'baglam')


def fold(text):
    """Turkish-aware lower case: I → ı, İ → i."""
    text = unicodedata.normalize('NFC', text).replace('I', 'ı').replace('İ', 'i')
    return text.lower()


def parse_number(token):
    """All plausible readings of a Turkish or English formatted number."""
    token = token.replace('−', '-').replace('–', '-')
    sign = -1 if token.startswith('-') else 1
    token = token.lstrip('-')
    readings = set()
    if re.fullmatch(r'\d{1,3}(?:\.\d{3})+(?:,\d+)?', token):
        readings.add(float(token.replace('.', '').replace(',', '.')))
        if token.count('.') == 1 and ',' not in token:
            readings.add(float(token))          # "0.998" read as a decimal
    elif re.fullmatch(r'\d{1,3}(?:,\d{3})+\.\d+', token):
        readings.add(float(token.replace(',', '')))
    elif ',' in token:
        readings.add(float(token.replace(',', '.')))
    else:
        readings.add(float(token))
    return {sign * r for r in readings}


def decimals(token):
    """Digits after the decimal mark of a claimed number (its precision)."""
    token = token.lstrip('-−–')
    if re.fullmatch(r'\d{1,3}(?:\.\d{3})+(?:,\d+)?', token):
        if token.count('.') == 1 and ',' not in token:
            return 3
        return len(token.split(',')[1]) if ',' in token else 0
    if re.fullmatch(r'\d{1,3}(?:,\d{3})+\.\d+', token):
        return len(token.split('.')[1])
    for mark in (',', '.'):
        if mark in token:
            return len(token.split(mark)[1])
    return 0


def numbers_in(text):
    cleaned = ORDINAL.sub(' ', IDENTIFIER.sub(' ', text))
    return [(m.group(0), parse_number(m.group(0))) for m in NUMBER.finditer(cleaned)]


def allowed_numbers(source):
    """(value, magnitude_ok) pairs for every number in the visible input.
    Signs must match, except for SHAP contributions, whose direction the
    prose states in words ("katkısı 1,47, riski azaltıyor")."""
    values = set()

    def walk(node, key=''):
        if isinstance(node, dict):
            for name, item in node.items():
                walk(str(name)); walk(item, str(name))
        elif isinstance(node, (list, tuple)):
            for item in node:
                walk(item, key)
        elif isinstance(node, bool) or node is None:
            return
        elif isinstance(node, (int, float)):
            values.add((float(node), key in MAGNITUDE_KEYS))
        elif isinstance(node, str):
            for _, readings in numbers_in(node):
                values.update((r, False) for r in readings)
    walk(source)
    return values


def supported(readings, allowed, places=None):
    """A claimed number is supported when an evidence value rounds to it at
    the claimed precision (half a unit in the last written digit)."""
    tolerance = 0.5 * 10 ** -(places if places is not None else 2) + 1e-9
    for reading in readings:
        for value, magnitude in allowed:
            if abs(reading - value) <= tolerance or (magnitude and abs(abs(reading) - abs(value)) <= tolerance):
                return True
    return False


def sentences(text):
    return [s for s in SENTENCE.split(text) if s and s.strip()]


def stated_direction(low):
    """'raise', 'lower' or None, with Turkish verb negation flipping it."""
    found = set()
    for pattern, sign in ((RAISE, 'raise'), (LOWER, 'lower')):
        for match in pattern.finditer(low):
            rest = match.group(1) or ''
            negated = bool(VERB_NEGATION.match(rest)) or bool(re.match(r'^\s*değil', low[match.end():match.end() + 12]))
            found.add(sign if not negated else ('lower' if sign == 'raise' else 'raise'))
    return found.pop() if len(found) == 1 else None


def text_checks(text, pack, allowed, location, recommendation=False, hypothetical=False, subject=None):
    """Checks that apply to any prose, structured or free."""
    issues = []
    add = lambda code, detail: issues.append({'code': code, 'where': location, 'detail': detail})
    lowered = fold(text)
    factors = {f['feature']: f for f in pack.get('factors', [])}
    ids = evidence_ids(pack) if 'decision' in pack else set()
    for token, readings in numbers_in(text):
        if not supported(readings, allowed, decimals(token)):
            add('unsupported_number', token)
    if WORD_PERCENT.search(lowered):
        add('unsupported_number', WORD_PERCENT.search(lowered).group(0))
    for match in ANONYMOUS.finditer(text):
        name = 'V' + match.group(1)
        if name not in factors:
            add('unknown_feature', name)
    for match in re.finditer(r'\b(?:[FE]\d+|TX-\d+)\b', text):
        token = match.group(0)
        if token.startswith('TX-'):
            if token != pack.get('case_id'):
                add('unknown_evidence', token)
        elif ids and token not in ids:
            add('unknown_evidence', token)
    previous_anonymous = False
    previous_mentioned = []
    for sentence in sentences(text):
        low = fold(sentence)
        anonymous_here = bool(ANONYMOUS.search(sentence))
        refers_back = previous_anonymous and re.match(r'\s*bu (?:değer|bileşen|sapma)', low)
        if not recommendation and (anonymous_here or refers_back):
            hit = next((term for term in MEANING_TERMS if re.search(r'(?<!\w)' + term, low)), None)
            if hit:
                add('invented_meaning', hit)
        previous_anonymous = anonymous_here
        mentioned = [name for name in factors if re.search(r'\b' + re.escape(name) + r'\b', sentence, re.I)
                     or fold(factors[name]['label']) in low]
        if not mentioned and re.match(r'\s*(?:bu|söz konusu) (?:bileşen|değer|etken|özellik)', low):
            mentioned = previous_mentioned       # "V14 = -4,70; bu bileşen riski ..."
        previous_mentioned = mentioned
        # "X olsa da Y riski azaltıyor": each concessive clause has its own subject.
        clauses = CONCESSIVE.split(low)
        for clause in clauses if len(clauses) > 1 else [low]:
            named = [name for name in factors if re.search(r'\b' + re.escape(fold(name)) + r'\b', clause)
                     or fold(factors[name]['label']) in clause] if len(clauses) > 1 else mentioned
            direction = stated_direction(clause)
            if named and direction:
                signs = {factors[name]['direction'] for name in named}
                if signs == {'decreases'} and direction == 'raise' or signs == {'increases'} and direction == 'lower':
                    add('direction_mismatch', ', '.join(named))
        compared = mentioned or ([subject] if subject in factors else [])
        if len(compared) == 1 and factors[compared[0]].get('comparison'):
            # "only x% of legitimate transactions are lower than this value":
            # quoting the same x% with the other side reverses the evidence.
            comparison = fold(factors[compared[0]]['comparison'])
            share = re.search(r'%\s?[\d.,]*\d', comparison)
            for side in ('düşük', 'yüksek'):
                if (share and share.group(0).replace(' ', '') in low.replace(' ', '') and side not in comparison
                        and re.search(r'değer(?:den|inden)\s+(?:daha\s+)?' + side, low)):
                    add('comparison_mismatch', compared[0])
        if any(word in low for word in NEIGHBOUR_WORDS) and 'neighbours' in pack:
            n = pack['neighbours']; frauds, k = n['fraud_neighbours'], n['k']
            wrong = False
            for pattern, rule in ((ALL_WORDS, 'all'), (MOST_WORDS, 'most'), (NONE_WORDS, 'none')):
                for match in pattern.finditer(low):
                    # The class a quantifier counts is named right after it
                    # ("çoğunluğu sahtecilik"), else anywhere in the sentence
                    # when only one class is named.
                    after = low[match.end():match.end() + 45]
                    fraud_word = bool(re.search(r'sahte|dolandırıc', after))
                    legit_word = 'meşru' in after
                    # Turkish negative concord: "hiçbiri sahtecilik değildir" means none is fraud.
                    if rule != 'none' and re.search(r'(?:sahte|dolandırıc|meşru)\w*\s+(?:\w+\s+)?değil', after):
                        fraud_word, legit_word = legit_word, fraud_word    # "çoğu sahtecilik değildir"
                    if not (fraud_word or legit_word):
                        fraud_word = bool(re.search(r'sahte|dolandırıc', low)); legit_word = 'meşru' in low
                        if fraud_word and legit_word:
                            continue
                    count = frauds if fraud_word else k - frauds
                    if rule == 'all':
                        wrong = wrong or count != k
                    elif rule == 'most':
                        wrong = wrong or count * 2 <= k
                    else:
                        wrong = wrong or count != 0
            if wrong:
                add('unsupported_number', 'benzer işlem nicelemesi')
        if not recommendation:
            hit = next((term for term in MECHANISM_TERMS if term in low + ' '), None)
            if hit:
                add('speculative_mechanism', hit.strip())
        # The amount reaches the model only through the log-amount factor; a
        # causal statement about it needs that factor among the evidence.
        if 'log_amount' not in factors and 'hacm' not in low and any(
                not re.search(r'(?:alışveriş|harcama|satın alma|ödeme)\w*\s+\S*' + CAUSE + r'\S*$', m.group(0))
                for m in AMOUNT_CAUSE.finditer(low)):
            # "düşük tutarlı bir alışverişten kaynaklanıyor olabilir" names
            # the transaction's origin, not a cause of the score.
            add('unsupported_attribution', 'tutar')
        if not (recommendation or hypothetical):
            hit = next((term for term in CLOCK_TERMS if re.search(r'\b' + term, low)), None)
            if hit:
                add('invented_meaning', hit + ' (takvim saati bilinmiyor)')
        if any(word in low for word in FRAUD_WORDS):
            for match in CERTAINTY.finditer(low):
                if not NEGATION_AFTER.match(low[match.end():match.end() + 80]):
                    add('definite_verdict', match.group(0)); break
        for match in DIRECT_VERDICT.finditer(low):
            before = low[max(0, match.start() - 30):match.start()]
            if 'doğrulanmış' in before or 'tanesi' in before:
                continue                     # a labelled neighbour, not this transaction
            if NEGATION_AFTER.match(low[match.end():match.end() + 80]):
                continue
            add('definite_verdict', match.group(0)); break
        if not COMPARISON.search(low):
            tier = pack['decision']['tier']
            for other, words in TIER_WORDS.items():
                if other != tier and any(word in low for word in words):
                    add('tier_mismatch', other)
    if not (recommendation or hypothetical):
        hit = next((term for term in HISTORY_TERMS if term in lowered), None)
        if hit:
            add('invented_meaning', hit)
    return issues


def evidence_ids(pack):
    ids = {'E0', 'E1', 'E2'}
    ids.update(f['id'] for f in pack['factors'])
    return ids


def check_draft(draft, pack, visible):
    """Verify a structured draft. ``visible`` is exactly what the model saw."""
    allowed = allowed_numbers(visible)
    issues = []
    if not isinstance(draft, dict) or set(draft) != {'ozet', 'gerekceler', 'alternatif_aciklama', 'onerilen_kontroller'}:
        return {'accepted': False, 'issues': [{'code': 'schema', 'where': 'draft', 'detail': 'alanlar'}], 'claims': [],
                'claims_total': 0, 'claims_supported': 0}
    claims = draft['gerekceler']
    if not isinstance(claims, list) or not 2 <= len(claims) <= 5:
        issues.append({'code': 'schema', 'where': 'gerekceler', 'detail': 'sayı'})
        claims = claims if isinstance(claims, list) else []
    ids = evidence_ids(pack)
    factors = {f['id']: f for f in pack['factors']}
    seen = set(); claim_results = []
    for index, claim in enumerate(claims):
        where = f'gerekceler[{index}]'
        local = []
        if not isinstance(claim, dict) or set(claim) != {'kanit', 'etki', 'aciklama'} or not isinstance(claim.get('aciklama'), str):
            local.append({'code': 'schema', 'where': where, 'detail': 'iddia'})
            claim_results.append({'index': index, 'issues': local}); issues += local
            continue
        cited = claim['kanit']; effect = claim['etki']
        if cited not in ids:
            local.append({'code': 'unknown_evidence', 'where': where, 'detail': str(cited)})
        elif cited in seen:
            local.append({'code': 'schema', 'where': where, 'detail': 'aynı kanıt iki kez'})
        seen.add(cited)
        if effect not in EFFECTS:
            local.append({'code': 'schema', 'where': where, 'detail': 'etki'})
        elif cited in factors:
            expected = 'riski_artiriyor' if factors[cited]['direction'] == 'increases' else 'riski_azaltiyor'
            if effect != expected:
                local.append({'code': 'direction_mismatch', 'where': where, 'detail': cited})
        elif cited == 'E2' and effect != 'baglam':
            share = pack['neighbours']['fraud_share']; base = pack['neighbours']['development_fraud_rate']
            enriched = share >= max(0.1, 5 * base)
            if (effect == 'riski_artiriyor') != enriched:
                local.append({'code': 'direction_mismatch', 'where': where, 'detail': 'E2'})
        elif cited in ('E0', 'E1') and effect != 'baglam':
            local.append({'code': 'direction_mismatch', 'where': where, 'detail': f'{cited} yalnız bağlamdır'})
        local += text_checks(claim['aciklama'], pack, allowed, where,
                             subject=factors[cited]['feature'] if cited in factors else None)
        text = claim['aciklama']
        if cited in factors:
            # The claim text must be about its own factor, not a different one.
            own = factors[cited]
            others = [f['feature'] for f in pack['factors'] if f['id'] != cited
                      and (re.search(r'\b' + re.escape(f['feature']) + r'\b', text, re.I) or fold(f['label']) in fold(text))]
            mentions_own = (re.search(r'\b' + re.escape(own['feature']) + r'\b', text, re.I) or fold(own['label']) in fold(text))
            if others and not mentions_own:
                local.append({'code': 'unknown_evidence', 'where': where, 'detail': f'{cited} metni başka etkenden söz ediyor'})
        elif cited == 'E2' and ANONYMOUS.search(text) and not any(w in fold(text) for w in NEIGHBOUR_WORDS):
            local.append({'code': 'unknown_evidence', 'where': where, 'detail': 'E2 metni benzer işlemlerden söz etmiyor'})
        claim_results.append({'index': index, 'evidence': cited, 'issues': local})
        issues += local
    for field in ('ozet', 'alternatif_aciklama', 'onerilen_kontroller'):
        if not isinstance(draft[field], str) or not 10 <= len(draft[field].strip()) <= 900:
            issues.append({'code': 'schema', 'where': field, 'detail': 'uzunluk'})
            continue
        # The alternative is an explicitly hypothetical legitimate scenario:
        # "a rare but legitimate user behaviour" is a hypothesis, not a claim
        # about data the pack lacks. Every other check still applies.
        issues += text_checks(draft[field], pack, allowed, field, recommendation=field == 'onerilen_kontroller',
                              hypothetical=field == 'alternatif_aciklama')
    if pack['factors'] and pack['factors'][0]['id'] not in seen:
        issues.append({'code': 'missing_top_factor', 'where': 'gerekceler', 'detail': pack['factors'][0]['id']})
    supported_claims = sum(1 for c in claim_results if not c['issues'])
    return {'accepted': not issues, 'issues': issues, 'claims': claim_results,
            'claims_total': len(claim_results), 'claims_supported': supported_claims}


def check_free_text(text, pack, visible):
    """Apply every prose-level check to an unstructured justification."""
    allowed = allowed_numbers(visible)
    issues = text_checks(text, pack, allowed, 'metin') if isinstance(text, str) else [
        {'code': 'schema', 'where': 'metin', 'detail': 'boş'}]
    top = pack['factors'][0] if pack['factors'] else None
    if top and not (re.search(r'\b' + re.escape(top['feature']) + r'\b', text or '', re.I) or fold(top['label']) in fold(text or '')):
        issues.append({'code': 'missing_top_factor', 'where': 'metin', 'detail': top['id']})
    return {'accepted': not issues, 'issues': issues}


def summary_codes(issues):
    counts = {}
    for issue in issues:
        counts[issue['code']] = counts.get(issue['code'], 0) + 1
    return counts
