"""Bounded, complete-entry CSV parsing shared by current and supplied history."""
import io

import pandas as pd

from ledger_benchmark.context import _id, _ref
from ledger_benchmark.core import prepare_cents_lines
from ledger_benchmark.explain import FIELDS

MAX_ROWS = 300_000
MAX_BYTES = 40 * 1024 * 1024


def read_lines(content: bytes, company_id: str) -> pd.DataFrame:
    if not content:
        raise ValueError('Dosya boş.')
    if len(content) > MAX_BYTES:
        raise ValueError('Dosya en fazla 40 MiB olabilir.')
    try:
        raw = pd.read_csv(io.BytesIO(content), sep=None, engine='python', encoding='utf-8-sig',
                          dtype={'posting_id': str, 'ref_id': str}, nrows=MAX_ROWS + 1)
    except (pd.errors.ParserError, UnicodeDecodeError, ValueError) as exc:
        raise ValueError(f'CSV okunamadı: {exc}') from exc
    if len(raw) > MAX_ROWS:
        raise ValueError('En fazla 300.000 posting satırı yüklenebilir.')
    missing = [name for name in FIELDS if name not in raw.columns]
    if missing:
        raise ValueError('Eksik alanlar: ' + ', '.join(missing))
    if raw.empty:
        raise ValueError('Dosyada fiş satırı yok.')
    if 'company_id' in raw and not raw.company_id.fillna('').astype(str).str.strip().eq(company_id).all():
        raise ValueError('Dosyadaki şirket kimlikleri seçilen şirket kapsamıyla uyuşmuyor.')
    company_check = 'csv_matches_declared_company' if 'company_id' in raw else 'operator_declared_only'
    raw = raw[[name for name in [*FIELDS, 'gl_account_name', 'text'] if name in raw.columns]].copy()
    raw['posting_id'], raw['ref_id'] = raw.posting_id.map(_id), raw.ref_id.map(_ref)
    for name in ('posting_id', 'gl_account', 'user'):
        if raw[name].fillna('').astype(str).str.strip().eq('').any():
            raise ValueError(f'{name} alanında boş değer olamaz.')
    raw['cd_flag'] = raw.cd_flag.fillna('').astype(str).str.strip().str.upper()
    if not raw.cd_flag.isin(['D', 'C']).all():
        raise ValueError('cd_flag yalnız D veya C olabilir.')
    for name in ('entered_date', 'document_date', 'posting_date'):
        dates = pd.to_datetime(raw[name], errors='raise')
        if dates.isna().any():
            raise ValueError(f'{name} alanında boş tarih olamaz.')
        if dates.dt.tz is not None:
            raise ValueError('Fiş tarihleri şirketin yerel saatinde ve saat dilimi eki olmadan verilmeli.')
    # Validate monetary scale without changing source line order in legacy analyses.
    normalized = prepare_cents_lines(raw)
    raw['amount'] = normalized.amount
    raw.attrs['company_scope_validation'] = company_check
    return raw
