import json
import random

import pytest

from explanation_validation.agreement import cohen_kappa, gwet_ac1, krippendorff_alpha, percent_agreement
from explanation_validation.harvest import harvest
from explanation_validation.mutations import ERROR_CLASSES, EXPECTED_FLAG, mutate
from explanation_validation.screen import normalise_number, screen

PACKET = {
    'version': 'procurement_rag_rationales_v3',
    'control': 'payment_repeat',
    'observation': 'Ayrı banka referanslı birden çok ödemenin toplamı bağlı fatura tutarını aşıyor.',
    'facts': [
        {'id': 'F2', 'label': 'Tamamlanmış ayrı banka işlemlerinin toplamı', 'value': '24000.00 TRY', 'evidence_ids': ['P1', 'P2']},
        {'id': 'F3', 'label': 'Bağlı faturanın toplamı', 'value': '12000.00 TRY', 'evidence_ids': ['I1']},
    ],
    'records': [{'id': 'I1', 'table': 'invoices', 'record': {'amount': '12000.00', 'date': '2026-10-12'}},
                {'id': 'P1', 'table': 'payments', 'record': {'amount': '12000.00', 'date': '2026-10-15'}},
                {'id': 'P2', 'table': 'payments', 'record': {'amount': '12000.00', 'date': '2026-10-16'}}],
    'sources': [{'source_id': 'TR-5018-71', 'law': '5018 sayılı Kamu Malî Yönetimi ve Kontrol Kanunu',
                 'article': '71 · birinci fıkra ve ikinci fıkra (a), (b)', 'title': 'Kamu zararı koşulları',
                 'mapping_limit': 'ERP tutar farkı kamu zararını kanıtlamaz; avans ve mahsup ayrıca incelenir.',
                 'finding_connection': 'Fatura karşılığı ile banka ödemeleri arasındaki aşım m.71/2(a) ölçütüyle ilişkilidir.',
                 'excerpts': [{'id': 'x', 'text': 'Mal veya hizmet karşılığında belirlenen tutardan fazla ödeme yapılması kamu zararının belirlenmesinde esas alınır.'}]}],
    'questions': [{'id': 'Q1', 'text': 'Avans, iade ve mahsup doğrulaması'}],
    'alternative_explanations': ['Belgeli avans olabilir.'],
}
OUTPUT = {
    'case_summary': 'Ayrı banka referanslı iki ödemenin toplamı (24.000,00 TRY), bağlı faturanın tutarını (12.000,00 TRY) aşmaktadır.',
    'connections': [{'explanation': 'Hükmün bütün koşulları asıl belgelerle doğrulanırsa, fatura tutarından fazla ödeme '
                                    'kamu zararı koşulları bakımından incelenebilir; avans veya mahsup olup olmadığı doğrulanmalıdır.',
                     'fact_ids': ['F2', 'F3'], 'source_ids': ['TR-5018-71']}],
    'question_ids': ['Q1'],
}


def test_clean_draft_has_no_flags_and_never_claims_validation():
    result = screen(PACKET, OUTPUT)
    assert result['flag_codes'] == []
    assert result['semantic_validation'] is False and result['legal_validation'] is False
    assert result['metrics']['fact_value_coverage'] == 1.0


@pytest.mark.parametrize('error_class', ERROR_CLASSES)
def test_each_planted_error_raises_its_expected_flag(error_class):
    mutated = mutate(PACKET, OUTPUT, error_class)
    assert mutated is not None and mutated != OUTPUT
    assert EXPECTED_FLAG[error_class] in screen(PACKET, mutated)['flag_codes']
    assert OUTPUT['case_summary'].startswith('Ayrı')  # original untouched


def test_number_normalisation_turkish_and_english_formats():
    assert normalise_number('24.000,00') == normalise_number('24000.00') == '24000'
    assert normalise_number('12,5') == '12.5'
    assert normalise_number('08.10.2026') == '2026-10-08'


def test_krippendorff_alpha_matches_published_reference_values():
    # Krippendorff (2011) "Computing Krippendorff's alpha-reliability", worked example.
    n = None
    a = [1, 2, 3, 3, 2, 1, 4, 1, 2, n, n, n]
    b = [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, n, 3]
    c = [n, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, n]
    d = [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, n]
    data = [list(r) for r in zip(a, b, c, d)]
    assert round(krippendorff_alpha(data, 'nominal'), 3) == 0.743
    assert round(krippendorff_alpha(data, 'ordinal'), 3) == 0.815
    assert round(krippendorff_alpha(data, 'interval'), 3) == 0.849


def test_cohen_kappa_matches_sklearn():
    sklearn = pytest.importorskip('sklearn.metrics')
    rng = random.Random(7)
    a = [rng.randint(1, 4) for _ in range(60)]
    b = [min(4, max(1, x + rng.choice([-1, 0, 0, 1]))) for x in a]
    for w in (None, 'linear', 'quadratic'):
        assert cohen_kappa(a, b, w) == pytest.approx(sklearn.cohen_kappa_score(a, b, weights=w))


def test_ac1_and_agreement_on_perfect_and_missing_data():
    data = [['Kabul', 'Kabul'], ['Ret', 'Ret'], ['Kabul', None]]
    assert gwet_ac1(data) == pytest.approx(1.0)
    assert percent_agreement(data) == 1.0
    assert krippendorff_alpha([[1, 1], [1, 1]]) is None  # no variation -> undefined, not 1.0


def test_harvest_finds_stored_real_drafts_without_duplicates():
    drafts = harvest()
    assert len(drafts) >= 40
    assert len({d['output_sha256'] for d in drafts}) == len(drafts)
    assert all(d['packet'] and d['output'].get('case_summary') for d in drafts)


def test_sample_is_deterministic_blinded_and_end_to_end_scorable(tmp_path):
    openpyxl = pytest.importorskip('openpyxl')
    from explanation_validation.rubric import DIMENSIONS, PLANTED_TAG
    from explanation_validation.sample_set import build, write_form
    from explanation_validation.scoring import load_forms, score

    sample, key = build()
    again, _ = build()
    assert sample['sample_sha256'] == again['sample_sha256']
    text = json.dumps(sample, ensure_ascii=False)
    for secret in ('planted', 'planted_error', 'base_draft_id', 'flag_codes'):
        assert secret not in text
    assert sample['expert_evaluation_performed'] is False
    for item_id, meta in key['items'].items():
        if meta['stratum'] == 'planted':
            base = next(i for i, m in key['items'].items() if m.get('draft_id') == meta['base_draft_id'])
            assert key['items'][base]['session'] != meta['session']

    # Two synthetic raters fill the form; this only exercises the pipeline.
    path = tmp_path / 'form.xlsx'
    write_form(sample, path)
    files = []
    for rater, noise in (('R1', 0), ('R2', 1)):
        wb = openpyxl.load_workbook(path)
        wb['Bilgi']['B3'] = rater
        rng = random.Random(noise)
        ws = wb['B_Taslaklar']
        header = [c.value for c in ws[1]]
        for row in ws.iter_rows(min_row=2):
            meta = key['items'][row[0].value]
            for code, _, _ in DIMENSIONS:
                row[header.index(code)].value = str(rng.choice([3, 4]) if meta['stratum'] == 'draft' else 1)
            row[header.index('B_genel')].value = 'Kabul' if meta['stratum'] == 'draft' else 'Ret'
            if meta['stratum'] == 'planted':
                row[header.index(PLANTED_TAG[meta['planted_error']])].value = 'X'
        for row in wb['C_Cekimserlik'].iter_rows(min_row=2):
            row[1].value = 'Uygun'
        for row in wb['A_Kayitlar'].iter_rows(min_row=2):
            row[1].value = 'Evet' if key['items'][row[0].value]['system_flagged'] else 'Hayır'
        out = tmp_path / f'{rater}.xlsx'
        wb.save(out)
        files.append(out)
    report = score(load_forms(files), key)
    assert report['expert_evaluation_performed'] is True
    assert report['legal_validation'] is False
    assert report['planted_detection_rate_by_rater'] == {'R1': 1.0, 'R2': 1.0}
    assert report['overall']['acceptable_share'] == 1.0
    assert report['phase_a']['system_not_flagged']['distribution'] == {'Hayır': 4}
    assert report['abstention']['distribution'] == {'Uygun': 20}
