"""Real NHS procurement notice feasibility pilot. Risk candidates have NO fraud labels."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
from urllib.parse import urlparse

import numpy as np
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .pipeline import write
from .source import digest

INITIAL_URL = ('https://www.contractsfinder.service.gov.uk/Published/Notices/OCDS/Search'
               '?publishedFrom=2025-01-01T00:00:00&publishedTo=2025-01-31T23:59:59&stages=award&limit=100')
HOST = 'www.contractsfinder.service.gov.uk'
COHORT_MIN = 20
BUYER = re.compile(r'\bnhs\b|hospital|health board', re.I)


def snapshot(root):
    folder = Path(root) / 'data/hospital_procurement/nhs_2025_01'
    manifest_path = folder / 'snapshot.json'
    if manifest_path.exists():
        saved = json.loads(manifest_path.read_text(encoding='utf8'))
        if saved['initial_url'] != INITIAL_URL:
            raise ValueError('Different historical procurement window')
        for name, checksum in saved['pages_sha256'].items():
            if digest(folder / name) != checksum:
                raise ValueError('Changed hospital procurement snapshot')
        return folder, saved
    if folder.exists() and any(folder.iterdir()):
        raise ValueError('Incomplete hospital download preserved; use a new folder after investigating')
    folder.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.mount('https://', HTTPAdapter(max_retries=Retry(total=3, backoff_factor=.5, status_forcelist=[429, 500, 502, 503, 504])))
    url, pages, page_urls, seen, licenses = INITIAL_URL, {}, [], set(), set()
    for i in range(100):
        parsed = urlparse(url)
        if parsed.scheme != 'https' or parsed.netloc != HOST or parsed.path != '/Published/Notices/OCDS/Search' or url in seen:
            raise ValueError('Unexpected/looping procurement pagination URL')
        seen.add(url)
        response = session.get(url, timeout=45)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload.get('releases'), list):
            raise ValueError('Invalid OCDS release package')
        name = f'page_{i:03d}.json'
        (folder / name).write_bytes(response.content)
        pages[name] = digest(folder / name)
        page_urls.append(url)
        licenses.add(payload.get('license'))
        print('NHS source page', i + 1, len(payload['releases']), flush=True)
        url = payload.get('links', {}).get('next')
        if not url:
            break
    saved = {'initial_url': INITIAL_URL, 'captured_at': datetime.now(timezone.utc).isoformat(),
             'pages_sha256': pages, 'page_urls': page_urls, 'license_urls': sorted(x for x in licenses if x),
             'pagination_complete': not bool(url), 'remaining_url': url,
             'scope': 'API award notices published January 2025, not all NHS purchases or paid invoices'}
    write(manifest_path, saved)
    return folder, saved


def normalized_awards(releases):
    """Latest in-window release per OCID/award ID; never conflate awards with invoices/payments."""
    rows, selected_releases = {}, 0
    for release in sorted(releases, key=lambda r: (r.get('date', ''), r.get('id', ''))):
        buyer = release.get('buyer') or {}
        if not BUYER.search(buyer.get('name', '')):
            continue
        selected_releases += 1
        tender = release.get('tender') or {}
        cpv = (tender.get('classification') or {}).get('id')
        if not cpv:
            cpv = next((str((item.get('classification') or {}).get('id')) for item in tender.get('items', []) if (item.get('classification') or {}).get('id')), None)
        for award in release.get('awards') or []:
            if not award.get('id') or not release.get('ocid'):
                continue
            key = release['ocid'] + ':' + str(award['id'])
            rows.pop(key, None)
            if award.get('status') != 'active':
                continue
            value = award.get('value') or {}
            amount = value.get('amount')
            if isinstance(amount, bool) or not isinstance(amount, (float, int)) or not np.isfinite(amount) or amount <= 0 or not value.get('currency'):
                continue
            rows[key] = {'id': key, 'ocid': release['ocid'], 'release_id': release.get('id'), 'publication_date': release.get('date'),
                'buyer': buyer.get('name'), 'buyer_id': buyer.get('id'), 'title': tender.get('title'),
                'award_amount': float(amount), 'currency': value['currency'], 'cpv': str(cpv) if cpv else None,
                'procurement_method': tender.get('procurementMethod'), 'procurement_method_details': tender.get('procurementMethodDetails'),
                'suppliers': [{'id': s.get('id'), 'name': s.get('name')} for s in award.get('suppliers', [])],
                'period': award.get('contractPeriod'), 'label': None}
            # Stable official OCDS record URL, without guessing a notice UUID from a release ID.
            rows[key]['source_url'] = f'https://www.contractsfinder.service.gov.uk/Published/OCDS/Record/{release["ocid"]}'
    return list(rows.values()), selected_releases


def score_awards(rows):
    groups = {}
    for row in rows:
        # Procurement method and CPV division align broad award scope; no unit-price interpretation.
        cpv = row.get('cpv')
        key = (row['currency'], cpv[:2] if cpv and cpv.isdigit() and len(cpv) == 8 else None, row.get('procurement_method'))
        if key[1] and key[2]:
            groups.setdefault(key, []).append(row)
    scored = []
    for key, peers in groups.items():
        if len(peers) < COHORT_MIN:
            continue
        amounts = np.log1p([r['award_amount'] for r in peers])
        median = float(np.median(amounts))
        mad = float(np.median(np.abs(amounts - median)))
        if mad <= 1e-12:
            continue
        for row, amount in zip(peers, amounts):
            scored.append({**row, 'peer_group': list(key), 'peer_count': len(peers),
                'peer_median_award_amount': float(np.expm1(median)),
                'score': float(max(0, (amount - median) / (1.4826 * mad))),
                'interpretation': 'Unusually large total award vs broad peers; contract size/scope can explain it. Not confirmed fraud or overpricing.'})
    scored.sort(key=lambda r: (-r['score'], r['id']))
    budget = math.ceil(len(scored) * .05)
    candidates = [r for r in scored[:budget] if r['score'] >= 3.5]
    return scored, candidates


def run(root):
    root = Path(root).resolve()
    folder, source = snapshot(root)
    releases = []
    for name in source['pages_sha256']:
        releases.extend(json.loads((folder / name).read_text(encoding='utf8'))['releases'])
    rows, selected = normalized_awards(releases)
    scored, candidates = score_awards(rows)
    output = root / 'outputs/hospital_procurement_v1'
    output.mkdir(parents=True, exist_ok=True)
    report = {'version': 'nhs_procurement_feasibility_v1', 'source': source,
        'total_api_releases': len(releases), 'nhs_hospital_releases': selected, 'valid_unique_active_awards': len(rows),
        'scorable_awards': len(scored), 'candidate_count': len(candidates), 'labels_available': False,
        'precision': None, 'recall': None, 'confirmed_frauds': None,
        'scope': 'NHS/hospital/health-board buyer-name cohort. Public award notices, not hospital ERP logs, purchase orders, unit prices or paid invoices.',
        'method': 'Unlabelled descriptive batch: positive robust log-total-award deviation within currency/CPV2/procurement-method peers, min20, MAD>0; top5% budget AND score>=3.5',
        'limitations': ['NHS cohort includes central services and other NHS bodies, not only individual hospitals.',
            'All fields and labels may be incomplete; a missing field is not a violation.',
            'Award totals have different scope/volume. This is not a unit-price or overpayment detector.',
            'A source notice can cover frameworks/lots. No total here is verified spend, fraud loss or recovery.',
            'No true anomaly labels or expert review: precision/recall cannot be calculated.',
            'Self-included peer statistics describe this batch; no temporal/generalization performance claim.'],
        'code_sha256': {'general_benchmark/hospital.py': digest(root / 'general_benchmark/hospital.py')}}
    for name, content in [('report.json', report), ('awards.json', rows), ('scored.json', scored), ('candidates.json', candidates)]:
        path = output / name
        if path.exists() and json.loads(path.read_text(encoding='utf8')) != content:
            raise ValueError('Preserve different hospital pilot output: ' + name)
        write(path, content)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    args = parser.parse_args()
    report = run(args.root)
    print(json.dumps({k: report[k] for k in ('total_api_releases', 'nhs_hospital_releases', 'valid_unique_active_awards', 'scorable_awards', 'candidate_count', 'precision', 'recall')}, indent=2))
