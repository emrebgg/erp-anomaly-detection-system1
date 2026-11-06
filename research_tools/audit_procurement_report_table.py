"""Bind observed report cells and check arithmetic, without inventing ERP events."""
import argparse
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP
from hashlib import sha256
import json
from pathlib import Path
import re

from pydantic import ValidationError

from payables_system2.protocol import digest
from procurement_contract.schemas import Contract
from procurement_contract import schemas as contract_schemas
from procurement_desktop import VERSION as APP_VERSION
from .procurement_statute_reasoning import unique

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'docs/benchmarks/official_procurement_tables_v1/tokat_2024.json'
ROLES = ['contract_amount', 'total_change_amount', 'total_change_reported_percent',
         'increased_work_amount', 'increased_work_reported_percent', 'net_increase_amount', 'net_increase_reported_percent']
NUMBER = r'(?:0|[1-9]\d{0,2}(?:\.\d{3})*),\d{2}'


def number(value):
    if type(value) is not str or re.fullmatch(NUMBER, value) is None:
        raise ValueError('report_number_format')
    return Decimal(value.replace('.', '').replace(',', '.'))


def validate(data):
    if type(data) is not dict or set(data) != {'version', 'source', 'admission', 'table', 'narrative_boundaries'}:
        raise ValueError('report_fixture_shape')
    if data['version'] != 'official_procurement_report_table_v1':
        raise ValueError('report_fixture_version')
    admission, table = data['admission'], data['table']
    if any(admission[k] is not False for k in ('erp_reconstruction', 'independent_transaction_gold', 'legal_validation', 'llm_evaluation_performed')):
        raise ValueError('report_evidence_promoted')
    if table['column_roles'] != ROLES or table['vat_basis'] != 'not_stated' or table['currency'] != 'TRY':
        raise ValueError('report_column_meaning')
    if type(table['rows']) is not list or not table['rows']:
        raise ValueError('report_rows')
    seen = set()
    for row in table['rows']:
        if type(row) is not dict or set(row) != {'locator', 'label', 'raw_cells'} or row['locator'] in seen:
            raise ValueError('report_row_shape')
        seen.add(row['locator'])
        if not isinstance(row['label'], str) or not row['label'].strip() or len(row['raw_cells']) != len(ROLES):
            raise ValueError('report_row_shape')
        values = list(map(number, row['raw_cells']))
        if values[0] <= 0:
            raise ValueError('report_zero_denominator')
    return data


def audit(data):
    validate(data)
    rows = []
    for row in data['table']['rows']:
        values = dict(zip(ROLES, map(number, row['raw_cells']), strict=True))
        percentages = []
        for amount_role, percent_role in zip(ROLES[1::2], ROLES[2::2], strict=True):
            exact = values[amount_role] / values['contract_amount'] * 100
            half_up, truncated = (exact.quantize(Decimal('.01'), rounding=mode) for mode in (ROUND_HALF_UP, ROUND_DOWN))
            percentages.append({'amount_role': amount_role, 'reported_percent': str(values[percent_role]),
                                'computed_percent': str(exact), 'half_up_2dp': str(half_up), 'truncated_2dp': str(truncated),
                                'matches_half_up': values[percent_role] == half_up,
                                'matches_truncated': values[percent_role] == truncated})
        # An arithmetic reconciliation hypothesis only; not reconstructed
        # negative events, a payable amount or a statutory violation test.
        difference = values['total_change_amount'] - (2 * values['increased_work_amount'] - values['net_increase_amount'])
        available = {'subject': 'construction', 'pricing': 'lump_sum', 'amount': values['contract_amount'], 'currency': 'TRY'}
        try:
            Contract.model_validate(available)
        except ValidationError as exc:
            missing = sorted(e['loc'][0] for e in exc.errors() if e['type'] == 'missing')
        else:
            raise ValueError('report_rows_unexpectedly_accepted_as_operational_contract')
        rows.append({'locator': row['locator'], 'percentages': percentages,
                     'total_minus_twice_increase_plus_net': str(difference),
                     'reconciliation_is_exact': difference == 0,
                     'exact_net_percent_below_ten': values['net_increase_amount'] * 100 < values['contract_amount'] * 10,
                     'operational_contract_validation': 'rejected_missing_required_fields', 'missing_required_fields': missing,
                     'legal_verdict': 'not_determined'})
    return {'fixture_sha256_canonical': digest(data), 'rows': rows, 'legal_validation': False,
            'erp_reconstruction': False, 'independent_detection_score': None,
            'operational_schema_app_version': APP_VERSION,
            'operational_schema_sha256': sha256(Path(contract_schemas.__file__).read_bytes()).hexdigest(),
            'rounding_policy_known': False, 'arithmetic_difference_is_not_legal_violation': True,
            'current_scope_gap': 'Operational contract control supports unit-price goods/services; this published table concerns turnkey lump-sum construction and lacks contract/event dates.'}


def verify_pdf(data, path):
    from pypdf import PdfReader

    validate(data)
    raw = Path(path).read_bytes()
    if len(raw) != data['source']['bytes'] or sha256(raw).hexdigest() != data['source']['sha256']:
        raise ValueError('report_pdf_changed')
    reader = PdfReader(path)
    if len(reader.pages) != data['source']['pdf_pages']:
        raise ValueError('report_page_count')
    text = reader.pages[data['table']['pdf_page'] - 1].extract_text()
    title = 'Tablo 5:'
    start = text.index(title)
    observed = re.findall(NUMBER, text[start:])
    expected = [cell for row in data['table']['rows'] for cell in row['raw_cells']]
    if observed != expected:
        raise ValueError('report_table_cells_or_order_changed')
    return {'pdf_sha256': sha256(raw).hexdigest(), 'pdf_pages': len(reader.pages),
            'table_pdf_page': data['table']['pdf_page'], 'numeric_cells_exact_in_order': len(observed),
            'visual_review_separate_from_text_extraction': True}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fixture', type=Path, default=FIXTURE)
    p.add_argument('--pdf', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    data = json.loads(a.fixture.read_text(encoding='utf8'), object_pairs_hook=unique)
    result = {'source_verification': verify_pdf(data, a.pdf), **audit(data)}
    a.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps({'rows': len(result['rows']), **result['source_verification'], 'erp_reconstruction': False, 'legal_validation': False}))
