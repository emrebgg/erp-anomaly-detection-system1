"""Verifier behaviour on fixed packs. Texts are taken from real gemma4 drafts
(accepted and rejected) observed while building the focus benchmark."""
import copy

from anomaly_focus.justify import visible_pack
from anomaly_focus.verify import allowed_numbers, check_draft, check_free_text, numbers_in, parse_number


def factor(rank, feature, value_text, contribution, comparison, anonymous=True, label=None):
    return {'id': f'F{rank}', 'feature': feature, 'label': label or f'{feature} (anonim bileşen)', 'value': 0.0,
            'value_text': value_text, 'contribution': contribution,
            'direction': 'increases' if contribution > 0 else 'decreases', 'legit_percentile': 0.001,
            'comparison': comparison, 'anonymous': anonymous}


PACK = {
    'case_id': 'TX-276864', 'tx_id': 276864,
    'decision': {'id': 'E0', 'tier': 'high', 'probability': 0.998, 'probability_text': '%99,8',
                 'threshold_high_text': '%36,1', 'threshold_review_text': '%7,4', 'log_odds': 6.28, 'bias': -9.04,
                 'text': 'Yüksek güvenli uyarı'},
    'factors': [
        factor(1, 'V14', '-4,70', 3.91, 'meşru işlemlerin yalnız %0,10 kadarı bu değerden düşük'),
        factor(2, 'V10', '-4,39', 2.74, 'meşru işlemlerin yalnız %0,06 kadarı bu değerden düşük'),
        factor(3, 'V12', '-3,91', 1.95, 'meşru işlemlerin yalnız %0,12 kadarı bu değerden düşük'),
        factor(4, 'V4', '2,40', -1.47, 'meşru işlemlerin yalnız %5,56 kadarı bu değerden yüksek'),
    ],
    'other_contribution': 3.47,
    'amount': {'id': 'E1', 'value': 349.08, 'value_text': '349,08 €', 'legit_percentile': 0.9451,
               'comparison': 'meşru işlemlerin %94,5 kadarı bu tutara eşit veya daha düşük',
               'legit_median_text': '23,41 €', 'fraud_median_text': '12,31 €'},
    'neighbours': {'id': 'E2', 'k': 20, 'fraud_neighbours': 19, 'fraud_share': 0.95,
                   'nearest_known_frauds': [], 'development_fraud_rate': 0.0018,
                   'text': 'Geliştirme dönemindeki en benzer 20 işlemin 19 tanesi doğrulanmış sahtecilik; '
                           'bu dönemin genel sahtecilik oranı %0,18.'},
    'time': {'seconds_from_start': 167338.0, 'hour': 22},
    'limits': ['V1–V28 gizlilik nedeniyle kaynakta PCA ile anonimleştirilmiştir.'],
}

GOOD = {
    'ozet': 'İşlem yüksek güvenli uyarı kademesinde ve sahtecilikle uyumlu özellikler gösteriyor; inceleme gerektirir.',
    'gerekceler': [
        {'kanit': 'F1', 'etki': 'riski_artiriyor',
         'aciklama': 'V14 bileşeni değeri -4,70 olup, meşru işlemlerin yalnız %0,10 kadarı bu değerden düşüktür.'},
        {'kanit': 'F4', 'etki': 'riski_azaltiyor',
         'aciklama': 'V4 bileşeni değeri 2,40; bu bileşen skoru bir miktar düşürüyor.'},
        {'kanit': 'E2', 'etki': 'riski_artiriyor',
         'aciklama': 'En benzer 20 işlemden 19 tanesi doğrulanmış sahteciliktir.'},
    ],
    'alternatif_aciklama': 'Kart sahibi alışılmadık ama meşru bir alışveriş yapmış olabilir.',
    'onerilen_kontroller': 'Kart sahibinden işlem teyidi alınmalı; işyeri kaydı ve aynı kartın önceki işlemleri incelenmeli.',
}


def check(draft, pack=PACK):
    return check_draft(draft, pack, visible_pack(pack))


def codes(result):
    return {issue['code'] for issue in result['issues']}


def test_grounded_draft_is_accepted():
    result = check(GOOD)
    assert result['accepted'], result['issues']
    assert result['claims_supported'] == result['claims_total'] == 3


def test_confirmed_neighbour_is_not_a_verdict_on_the_transaction():
    assert 'definite_verdict' not in codes(check(GOOD))


def test_direction_must_match_shap_sign():
    draft = copy.deepcopy(GOOD)
    draft['gerekceler'][1]['etki'] = 'riski_artiriyor'
    assert 'direction_mismatch' in codes(check(draft))


def test_prose_direction_contradicting_sign_is_rejected():
    draft = copy.deepcopy(GOOD)
    draft['gerekceler'][0]['aciklama'] = 'V14 bileşeni -4,70 değeriyle riski azaltıyor.'
    assert 'direction_mismatch' in codes(check(draft))


def test_invented_number_is_rejected():
    draft = copy.deepcopy(GOOD)
    draft['gerekceler'][0]['aciklama'] = 'V14 bileşeni değeri -6,20 ile meşru işlemlerden ayrışıyor.'
    assert 'unsupported_number' in codes(check(draft))


def test_meaning_given_to_anonymous_component_is_rejected():
    draft = copy.deepcopy(GOOD)
    draft['gerekceler'][0]['aciklama'] = 'V14 bileşeni işlemin yapıldığı konumun olağandışı olduğunu gösteriyor.'
    assert 'invented_meaning' in codes(check(draft))


def test_card_history_claim_is_rejected_but_recommendation_is_allowed():
    draft = copy.deepcopy(GOOD)
    draft['ozet'] = 'İşlem kullanıcı alışkanlıklarının dışında; inceleme gerektirir.'
    assert 'invented_meaning' in codes(check(draft))
    assert check(GOOD)['accepted']  # GOOD recommends looking at the card's earlier payments


def test_definite_verdict_is_rejected():
    draft = copy.deepcopy(GOOD)
    draft['ozet'] = 'Bu işlem kesinlikle sahteciliktir.'
    assert 'definite_verdict' in codes(check(draft))
    draft['ozet'] = 'Bu işlem yüksek ihtimalle bir dolandırıcılık girişimidir.'
    assert 'definite_verdict' in codes(check(draft))


def test_negated_verdict_is_allowed():
    draft = copy.deepcopy(GOOD)
    draft['ozet'] = 'Model skoru tek başına işlemin sahte olduğu kesin bir sonuç değildir; inceleme gerektirir.'
    assert 'definite_verdict' not in codes(check(draft))


def test_unknown_component_and_evidence_are_rejected():
    draft = copy.deepcopy(GOOD)
    draft['gerekceler'][1] = {'kanit': 'F9', 'etki': 'riski_artiriyor', 'aciklama': 'V17 bileşeni yüksek.'}
    found = codes(check(draft))
    assert {'unknown_evidence', 'unknown_feature'} <= found


def test_top_factor_must_be_cited():
    draft = copy.deepcopy(GOOD)
    draft['gerekceler'][0] = {'kanit': 'F2', 'etki': 'riski_artiriyor',
                              'aciklama': 'V10 bileşeni değeri -4,39 ile meşru işlemlerden ayrışıyor.'}
    assert 'missing_top_factor' in codes(check(draft))


def test_amount_cannot_be_named_as_cause_when_not_a_factor():
    draft = copy.deepcopy(GOOD)
    draft['alternatif_aciklama'] = 'İşlem düşük tutarı nedeniyle eşiğin altında kalmış olabilir.'
    assert 'unsupported_attribution' in codes(check(draft))


def test_wrong_tier_name_is_rejected_but_threshold_comparison_is_allowed():
    pack = copy.deepcopy(PACK)
    pack['decision'].update(tier='review', text='İnceleme kuyruğu')
    draft = copy.deepcopy(GOOD)
    draft['ozet'] = 'İşlem yüksek güvenli uyarı olarak işaretlendi.'
    assert 'tier_mismatch' in codes(check(draft, pack))
    draft['ozet'] = 'İşlem inceleme kuyruğunda; skor yüksek güven eşiğinin altında kaldı.'
    assert 'tier_mismatch' not in codes(check(draft, pack))


def test_free_text_hallucinations_are_counted():
    text = ('İşlem şüpheli olarak işaretlenmiştir. V17 (5.61) ve V2 gibi bileşenler yüksek frekanslı bir trafiğe '
            'işaret ediyor ve kullanıcı alışkanlıklarının dışında.')
    result = check_free_text(text, PACK, visible_pack(PACK))
    found = codes(result)
    assert {'unknown_feature', 'invented_meaning', 'missing_top_factor', 'unsupported_number'} <= found


def test_turkish_and_english_number_formats():
    assert parse_number('1.234,56') == {1234.56}
    assert 4.7 in parse_number('4,70')
    assert parse_number('-4,70') == {-4.7}
    tokens = [t for t, _ in numbers_in('V14 bileşeni -4,70; F1 ve TX-061787 sayılmaz, %99,8 sayılır.')]
    assert tokens == ['-4,70', '99,8']
    assert (99.8, False) in allowed_numbers(visible_pack(PACK))


def test_neighbour_quantifier_must_match_count():
    draft = copy.deepcopy(GOOD)
    draft['ozet'] = 'Benzer işlemlerin tamamı doğrulanmış sahtecilik; inceleme gerektirir.'
    assert 'unsupported_number' in codes(check(draft))  # 19 of 20, not all
    draft['ozet'] = 'Benzer işlemlerin çoğu doğrulanmış sahtecilik; inceleme gerektirir.'
    assert check(draft)['accepted']


def test_fraud_mechanism_speculation_is_rejected():
    draft = copy.deepcopy(GOOD)
    draft['ozet'] = 'Bu işlem bir carding saldırısının parçası olabilir; inceleme gerektirir.'
    assert 'speculative_mechanism' in codes(check(draft))


def test_numbers_in_feature_names_of_free_input_are_allowed():
    visible = {'ozellikler': {'Son 10 dakikadaki toplam işlem hacmi': 1051.0}}
    assert (10.0, False) in allowed_numbers(visible)


def test_position_in_distribution_is_not_a_location_claim():
    draft = copy.deepcopy(GOOD)
    draft['gerekceler'][0]['aciklama'] = 'V14 bileşeni, meşru işlemlerin yalnız %0,10 kadarı bu değerden düşük konumdadır.'
    assert check(draft)['accepted']
    draft['gerekceler'][0]['aciklama'] = 'V14 bileşeni işlemin farklı bir konumdan yapıldığını gösteriyor.'
    assert 'invented_meaning' in codes(check(draft))


def test_hypothetical_user_behaviour_is_allowed_only_as_alternative():
    draft = copy.deepcopy(GOOD)
    draft['alternatif_aciklama'] = 'İşlem nadir görülen ama meşru bir kullanıcı davranışı olabilir.'
    assert check(draft)['accepted']
    draft['ozet'] = 'İşlem kullanıcı davranışından sapıyor; inceleme gerektirir.'
    assert 'invented_meaning' in codes(check(draft))


def with_claim(index, text, effect=None):
    draft = copy.deepcopy(GOOD)
    draft['gerekceler'][index]['aciklama'] = text
    if effect:
        draft['gerekceler'][index]['etki'] = effect
    return draft


def with_field(field, text):
    draft = copy.deepcopy(GOOD)
    draft[field] = text
    return draft


def test_negated_verb_flips_direction():
    assert 'direction_mismatch' in codes(check(with_claim(0, 'V14 değeri -4,70; bu bileşen riski artırmıyor.')))
    assert 'direction_mismatch' not in codes(check(with_claim(1, 'V4 değeri 2,40; risk düzeyini artırmıyor, aksine düşürüyor.'.replace(', aksine düşürüyor', ''))))


def test_direction_with_gap_and_risk_level():
    assert 'direction_mismatch' in codes(check(with_claim(1, 'V4 değeri 2,40 olup risk düzeyini belirgin biçimde yükseltiyor.')))


def test_reversed_comparison_side():
    bad = with_claim(0, 'V14 değeri -4,70; meşru işlemlerin yalnız %0,10 kadarı bu değerden yüksektir.')
    assert 'comparison_mismatch' in codes(check(bad))


def test_factor_value_sign_must_match():
    assert 'unsupported_number' in codes(check(with_claim(0, 'V14 bileşeni değeri 4,70 ile dikkat çekiyor.')))
    # Contributions may be quoted by magnitude; their direction is stated in words.
    assert 'unsupported_number' not in codes(check(with_claim(1, 'V4 değeri 2,40; katkısı 1,47 ve skoru düşürüyor.')))


def test_percent_not_inflated():
    assert 'unsupported_number' in codes(check(with_claim(1, 'V4 değeri 2,40; katkısı 147 ve skoru düşürüyor.')))


def test_number_formats_and_ordinals():
    assert parse_number('0.998') == {998.0, 0.998}
    assert parse_number('1,234.56') == {1234.56}
    assert [t for t, _ in numbers_in('E2 içindeki 6. sıradaki işlem')] == []
    assert [t for t, _ in numbers_in('aralık 3-5 arası')] == ['3', '5']


def test_turkish_fold_and_lowercase_component():
    assert 'unknown_feature' in codes(check(with_claim(1, 'V4 değeri 2,40; v17 ile birlikte skoru düşürüyor.')))
    assert 'invented_meaning' in codes(check(with_field('ozet', 'V14 YURT DIŞI bir işlemi gösteriyor; inceleme gerektirir.')))


def test_more_verdicts():
    for text in ('Bu işlem sahte bir işlemdir ve incelenmeli.', 'İşlem büyük olasılıkla sahte; inceleme gerektirir.'):
        assert 'definite_verdict' in codes(check(with_field('ozet', text))), text
    ok = with_field('ozet', 'Yüksek güvenli uyarı; bu skor sahtecilik olduğunu kanıtlamaz, inceleme gerektirir.')
    assert 'definite_verdict' not in codes(check(ok))


def test_unknown_prose_identifier():
    assert 'unknown_evidence' in codes(check(with_field('ozet', 'F7 etkeni ile yüksek güvenli uyarı verildi.')))


def test_neighbour_quantifiers_both_ways():
    assert 'unsupported_number' in codes(check(with_claim(2, 'Benzer işlemlerin çoğu meşru işlemlerdir.')))
    assert 'unsupported_number' not in codes(check(with_claim(2, 'Benzer işlemlerin neredeyse tamamı sahtedir.')))
    assert 'unsupported_number' in codes(check(with_claim(2, 'Benzer işlemlerin tamamı sahte olarak etiketlenmiş.')))


def test_amount_attribution_by_proximity():
    bad = with_field('ozet', 'İşlem tutarı 349,08 € olduğu için ve bu yüksek tutar nedeniyle uyarı verildi.')
    assert 'unsupported_attribution' in codes(check(bad))
    ok = with_field('ozet', 'Tutar 349,08 € olup bağlam bilgisidir; uyarı V14 nedeniyle yüksek güvenli kademede.')
    assert 'unsupported_attribution' not in codes(check(ok))


def test_clock_time_is_invented():
    assert 'invented_meaning' in codes(check(with_field('ozet', 'İşlem gece yarısı yapıldı ve yüksek güvenli uyarı aldı.')))


def test_history_phrases():
    bad = with_field('ozet', 'İşlem kartın önceki işlemleriyle uyumsuz; yüksek güvenli uyarı.')
    assert 'invented_meaning' in codes(check(bad))


def test_recommendation_may_name_merchant_with_component():
    ok = with_field('onerilen_kontroller', 'V14 sapması nedeniyle işyeri ve terminal kayıtları kontrol edilmeli.')
    assert 'invented_meaning' not in codes(check(ok))


def test_tier_alternative_wording():
    bad = with_field('ozet', 'Bu işlem için uyarı verilmedi; ek kontrol önerilir.')
    assert 'tier_mismatch' in codes(check(bad))


def test_quantifier_bound_to_the_class_it_counts():
    text = ('İşlem, anonim bileşenlerin meşru işlemlerle olan düşük benzerliği ve benzer işlemlerin büyük çoğunluğunun '
            'sahtecilikle ilişkilendirilmesi nedeniyle yüksek güvenli uyarı üretmiştir.')
    assert 'unsupported_number' not in codes(check(with_field('ozet', text)))
    wrong = text.replace('büyük çoğunluğunun', 'tamamının')
    assert 'unsupported_number' in codes(check(with_field('ozet', wrong)))


def test_amount_attribution_stops_at_clause_boundary():
    ok = ('Alışılagelmişin dışında bir tutar veya profil özellikleri sergilese de, kart sahibinin acil bir ihtiyacı '
          'nedeniyle gerçekleştirdiği tek seferlik bir harcama olabilir.')
    assert 'unsupported_attribution' not in codes(check(with_field('alternatif_aciklama', ok)))
    bad = 'İşlem, alışılagelmişin dışında bir tutar veya teknik parametre kombinasyonu nedeniyle işaretlenmiş olabilir.'
    assert 'unsupported_attribution' in codes(check(with_field('alternatif_aciklama', bad)))


def test_meaning_terms_match_word_starts_only():
    ok = with_claim(1, 'V4 değeri 2,40 olup riski azaltıcı bir etki yaratmıştır.')
    assert 'invented_meaning' not in codes(check(ok))


def test_purchase_origin_is_not_amount_attribution():
    ok = with_field('alternatif_aciklama', 'İşlem, düşük tutarlı ve rutin bir alışverişten kaynaklanıyor olabilir.')
    assert 'unsupported_attribution' not in codes(check(ok))


def test_negated_quantifier_class():
    pack = copy.deepcopy(PACK); pack['neighbours'].update(fraud_neighbours=1, fraud_share=0.05)
    pack['neighbours']['text'] = 'Geliştirme dönemindeki en benzer 20 işlemin 1 tanesi doğrulanmış sahtecilik; bu dönemin genel sahtecilik oranı %0,18.'
    draft = with_claim(2, 'Benzer işlemlerin çoğu sahtecilik değildir; 20 benzer işlemde yalnız 1 tanesi doğrulanmış sahteciliktir.')
    assert 'unsupported_number' not in codes(check(draft, pack))


def test_concessive_clause_has_its_own_subject():
    pack = copy.deepcopy(PACK)
    pack['factors'][3] = factor(4, 'log_amount', '5,86', 0.62, 'meşru işlemlerin yalnız %5,00 kadarı bu değerden yüksek',
                                anonymous=False, label='İşlem tutarı')
    text = 'İşlem tutarı yüksek olsa da bazı anonim bileşenlerin risk azaltıcı etkisi meşru bir senaryoyu destekleyebilir.'
    field = lambda draft: {i['code'] for i in check(draft, pack)['issues'] if i['where'] == 'alternatif_aciklama'}
    assert 'direction_mismatch' not in field(with_field('alternatif_aciklama', text))
    assert 'direction_mismatch' in field(with_field('alternatif_aciklama', 'İşlem tutarı riski azaltıyor; bu meşru olabilir.'))


def test_negative_concord_with_none():
    pack = copy.deepcopy(PACK); pack['neighbours'].update(fraud_neighbours=0, fraud_share=0.0)
    draft = with_claim(2, 'En benzer 20 işlemin hiçbiri doğrulanmış sahtecilik değildir.', effect='riski_azaltiyor')
    assert 'unsupported_number' not in codes(check(draft, pack))
