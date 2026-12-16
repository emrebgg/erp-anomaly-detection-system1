"""Score returned expert forms against the confidential key.

Input: two or more filled ``rater_form.xlsx`` files (or the equivalent CSV
exports, one per sheet) and ``answer_key.json``. Output: a JSON report with
score distributions, agreement, planted-error detection by raters, abstention
judgements and the validity of the automated screen against expert tags.

The report sets ``expert_evaluation_performed`` to ``True`` only when at least
two distinct rater codes returned phase-B scores. It never sets
``legal_validation`` to ``True``: agreement among a few experts on synthetic
cases is evidence about explanation quality, not a legal ruling.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median

from .agreement import bootstrap_ci, cohen_kappa, gwet_ac1, krippendorff_alpha, percent_agreement
from .rubric import DIMENSIONS, ERROR_TAGS, FLAG_TAG, OVERALL, PLANTED_TAG

DIM_CODES = [c for c, _, _ in DIMENSIONS]
TAG_CODES = [c for c, _ in ERROR_TAGS]


def _norm(v):
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    v = str(v).strip()
    return v or None


def read_form(path) -> dict:
    """Return {'rater': code, 'A': {item: row}, 'B': {...}, 'C': {...}}."""
    from openpyxl import load_workbook

    wb = load_workbook(path, data_only=True)
    info = {_norm(r[0].value): _norm(r[1].value) for r in wb['Bilgi'].iter_rows(min_row=1, max_col=2) if r[0].value}
    rater = info.get('Değerlendirici kodu')
    if not rater:
        raise ValueError(f'{path}: "Değerlendirici kodu" boş')
    out = {'rater': rater, 'expertise': info.get('Uzmanlık alanı'), 'path': str(path)}
    for key, sheet in (('A', 'A_Kayitlar'), ('B', 'B_Taslaklar'), ('C', 'C_Cekimserlik')):
        ws = wb[sheet]
        header = [_norm(c.value) for c in ws[1]]
        rows = {}
        for r in ws.iter_rows(min_row=2, values_only=True):
            row = dict(zip(header, (_norm(v) for v in r)))
            if row.get('item_id'):
                rows[row['item_id']] = row
        out[key] = rows
    return out


def _score(v):
    return int(v) if v in ('1', '2', '3', '4') else None


def score(forms: list[dict], key: dict) -> dict:
    items = key['items']
    raters = sorted({f['rater'] for f in forms})
    if len(raters) != len(forms):
        raise ValueError('duplicate rater code across forms')
    by_rater = {f['rater']: f for f in forms}
    draft_ids = sorted(i for i, m in items.items() if m['stratum'] in ('draft', 'planted'))
    real_ids = [i for i in draft_ids if items[i]['stratum'] == 'draft']

    def matrix(ids, getter):
        return [[getter(by_rater[r], i) for r in raters] for i in ids]

    dims = {}
    for code in DIM_CODES:
        data = matrix(real_ids, lambda f, i: _score((f['B'].get(i) or {}).get(code)))
        flat = [v for row in data for v in row if v is not None]
        not_rated = sum(1 for r in raters for i in real_ids if (by_rater[r]['B'].get(i) or {}).get(code) == 'DY')
        entry = {
            'n_scores': len(flat), 'not_rated': not_rated,
            'mean': round(mean(flat), 3) if flat else None, 'median': median(flat) if flat else None,
            'distribution': {str(k): flat.count(k) for k in (1, 2, 3, 4)},
            'share_ge_3': round(sum(v >= 3 for v in flat) / len(flat), 4) if flat else None,
            'krippendorff_alpha_ordinal': _r(krippendorff_alpha(data, 'ordinal')),
            'alpha_ordinal_ci95': bootstrap_ci(data, lambda d: krippendorff_alpha(d, 'ordinal')),
            'percent_agreement_exact': _r(percent_agreement(data)),
        }
        if len(raters) == 2:
            a, b = zip(*data) if data else ((), ())
            entry['cohen_kappa_quadratic'] = _r(cohen_kappa(list(a), list(b), 'quadratic', categories=[1, 2, 3, 4]))
        dims[code] = entry

    overall_data = matrix(real_ids, lambda f, i: (f['B'].get(i) or {}).get('B_genel') if (f['B'].get(i) or {}).get('B_genel') in OVERALL else None)
    overall_flat = [v for row in overall_data for v in row if v]
    overall = {
        'distribution': {o: overall_flat.count(o) for o in OVERALL},
        'gwet_ac1': _r(gwet_ac1(overall_data, OVERALL)),
        'ac1_ci95': bootstrap_ci(overall_data, lambda d: gwet_ac1(d, OVERALL)),
        'krippendorff_alpha_nominal': _r(krippendorff_alpha(overall_data, 'nominal')),
        'acceptable_share': round(sum(v != 'Ret' for v in overall_flat) / len(overall_flat), 4) if overall_flat else None,
    }

    # Planted errors: did raters reject / tag them?
    planted = []
    for i in draft_ids:
        meta = items[i]
        if meta['stratum'] != 'planted':
            continue
        tag = PLANTED_TAG[meta['planted_error']]
        per = {}
        for r in raters:
            row = by_rater[r]['B'].get(i) or {}
            per[r] = {'tagged': bool(row.get(tag)), 'overall': row.get('B_genel'), 'any_tag': any(row.get(t) for t in TAG_CODES)}
        planted.append({'item_id': i, 'error': meta['planted_error'], 'expected_tag': tag,
                        'screen_flagged': bool(meta.get('screen', {}).get('flag_codes')), 'raters': per})
    planted_rate = {r: (sum(p['raters'][r]['tagged'] or p['raters'][r]['overall'] == 'Ret' for p in planted) / len(planted)) if planted else None
                    for r in raters}

    # Screen validity: expert consensus tag (any rater / majority) vs screen flags on real drafts.
    validity = {}
    for flag, tags in FLAG_TAG.items():
        tp = fp = fn = tn = 0
        for i in real_ids:
            flagged = flag in items[i].get('screen', {}).get('flag_codes', [])
            votes = sum(any((by_rater[r]['B'].get(i) or {}).get(t) for t in tags) for r in raters)
            expert = votes * 2 > len(raters)
            tp += flagged and expert
            fp += flagged and not expert
            fn += (not flagged) and expert
            tn += (not flagged) and (not expert)
        validity[flag] = {'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn,
                          'precision': _r(tp / (tp + fp)) if tp + fp else None,
                          'recall': _r(tp / (tp + fn)) if tp + fn else None}
    any_flag = [bool(items[i].get('screen', {}).get('flag_codes')) for i in real_ids]
    rejected = [sum((by_rater[r]['B'].get(i) or {}).get('B_genel') == 'Ret' for r in raters) * 2 > len(raters) for i in real_ids]
    validity['any_flag_vs_majority_reject'] = {
        'tp': sum(a and b for a, b in zip(any_flag, rejected)), 'fp': sum(a and not b for a, b in zip(any_flag, rejected)),
        'fn': sum(b and not a for a, b in zip(any_flag, rejected)), 'tn': sum(not a and not b for a, b in zip(any_flag, rejected))}

    # Phase A and abstentions.
    phase_a = {}
    units = [u for u, m in items.items() if m['stratum'] == 'phase_a_unit']
    for label, flagged in (('system_flagged', True), ('system_not_flagged', False)):
        ids = [u for u in units if items[u]['system_flagged'] is flagged]
        data = matrix(ids, lambda f, i: (f['A'].get(i) or {}).get('A1_inceleme_isareti'))
        flat = [v for row in data for v in row if v]
        phase_a[label] = {'n_units': len(ids), 'distribution': dict(Counter(flat)),
                          'gwet_ac1': _r(gwet_ac1(data, ('Evet', 'Hayır', 'Belirsiz')))}
    abst_ids = [i for i, m in items.items() if m['stratum'] == 'abstention']
    abst_data = matrix(abst_ids, lambda f, i: (f['C'].get(i) or {}).get('C1_cekimserlik_uygun'))
    abst_flat = [v for row in abst_data for v in row if v]
    by_reason = defaultdict(Counter)
    for i, row in zip(abst_ids, abst_data):
        by_reason[items[i]['abstention_reason']].update(v for v in row if v)
    abstention = {'distribution': dict(Counter(abst_flat)), 'by_reason': {k: dict(v) for k, v in by_reason.items()},
                  'gwet_ac1': _r(gwet_ac1(abst_data, ('Uygun', 'Uygun değil', 'Belirsiz')))}

    by_version = defaultdict(list)
    for i in real_ids:
        for r in raters:
            v = (by_rater[r]['B'].get(i) or {}).get('B_genel')
            if v in OVERALL:
                by_version[items[i]['policy_version']].append(v)
    rated_b = [r for r in raters if any(_score(row.get(c)) for row in by_rater[r]['B'].values() for c in DIM_CODES)]
    return {
        'version': 'expert_validation_scores_v1',
        'sample_sha256': key.get('sample_sha256'),
        'raters': [{'code': r, 'expertise': by_rater[r].get('expertise')} for r in raters],
        'n_real_drafts': len(real_ids),
        'dimensions': dims,
        'overall': overall,
        'overall_by_policy_version': {k: dict(Counter(v)) for k, v in sorted(by_version.items())},
        'planted_errors': planted,
        'planted_detection_rate_by_rater': {r: _r(v) for r, v in planted_rate.items()},
        'screen_validity': validity,
        'phase_a': phase_a,
        'abstention': abstention,
        'expert_evaluation_performed': len(rated_b) >= 2,
        # Human semantic review counts only with >=2 independent raters.
        'semantic_validation': len(rated_b) >= 2,
        'legal_validation': False,
        'note': 'Uzman uyumu sentetik vakalardaki açıklama kalitesine dair kanıttır; hukuki hüküm veya gerçek kurum başarımı değildir.',
    }


def _r(v):
    return None if v is None else round(v, 4)


def load_forms(paths) -> list[dict]:
    return [read_form(Path(p)) for p in paths]
