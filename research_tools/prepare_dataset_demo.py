"""Rebuild the small, attributed BPI demonstration from the pinned original XES.

Run from repository root: python -m research_tools.prepare_dataset_demo
The existing audit selects illustrative traces only; no predictions enter the bundle.
Runtime analysis recomputes every control from the original events.
"""
from pathlib import Path
import hashlib
import json
import xml.etree.ElementTree as ET

import pandas as pd

from procurement.ingest import CASE_FIELDS, DOI, SOURCE_PAGE, attrs, tag
from procurement.analysis import RULES
from procurement_legal.datasets import BPI_SHA256


def prepare(root):
    raw = root / 'data/bpi2019/raw/BPI_Challenge_2019.xes'
    with raw.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != BPI_SHA256:
            raise ValueError('Original BPI source hash mismatch')
    audit = pd.read_parquet(root / 'outputs/bpi2019/audit.parquet').sort_values('case_id')
    chosen = set()
    for code in RULES:
        chosen.update(audit.loc[audit[code], 'case_id'].head(8))
    chosen.update(audit.loc[audit.control_eligible & ~audit.control_flag, 'case_id'].head(48))
    chosen.update(audit.loc[~audit.control_eligible, 'case_id'].head(12))
    traces = []
    context = ET.iterparse(raw, events=('start', 'end'))
    _, document = next(context)
    for event, element in context:
        if event != 'end' or tag(element) != 'trace':
            continue
        values = attrs(element)
        if values.get('concept:name') in chosen:
            record = {dest: values.get(source, 'UNKNOWN') for source, dest in CASE_FIELDS.items()}
            record['goods_receipt_required'] = values.get('Goods Receipt') == 'true'
            record['gr_based_invoice'] = values.get('GR-Based Inv. Verif.') == 'true'
            record['events'] = []
            for index, child in enumerate(c for c in element if tag(c) == 'event'):
                a = attrs(child)
                record['events'].append({'event_id': f"{record['case_id']}:{index}",
                    'activity': a.get('concept:name', 'UNKNOWN'), 'timestamp': a['time:timestamp'],
                    'resource': a.get('org:resource', 'NONE'), 'source_order': index})
            traces.append(record)
        element.clear()
        document.clear()
    if {t['case_id'] for t in traces} != chosen:
        raise ValueError('Selected traces not found in original source')
    payload = {'schema_version': 1, 'provenance': {
        'name': 'BPI Challenge 2019', 'citation': 'van Dongen, B.F. (2019). BPI Challenge 2019. 4TU.ResearchData.',
        'source_url': DOI, 'description_url': SOURCE_PAGE, 'license': 'CC BY 4.0',
        'source_sha256': BPI_SHA256, 'source_cases': 251734, 'source_events': 1595923,
        'kind': 'real_public', 'labels_available': False,
        'selection': 'Amaçlı gösterim örneklemi: mevcut altı süreç kontrolünün her birinden kimlik sırasıyla en fazla 8 işaretli kalem, 48 işaretsiz kalem ve 12 kapsam dışı kalem; tekrarlar çıkarılır. Rastgele veya temsili örneklem değildir.',
        'transformations': 'Seçilen izlerin bütün olayları korunur. Alan adları sadeleştirilir; olay kimliği özgün iz kimliği ve olay sıra numarasından oluşturulur. Olay adı, zaman ve kaynak değerleri değiştirilmez. Diğer XES alanları bu gösterime alınmaz.',
    }, 'cases': sorted(traces, key=lambda r: r['case_id'])}
    target = root / 'procurement_desktop/datasets/bpi2019_sample.json'
    target.parent.mkdir(exist_ok=True)
    # The pinned bundle uses CRLF bytes. Keep it reproducible on every platform.
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n')
    print(json.dumps({'cases': len(traces), 'events': sum(len(t['events']) for t in traces),
        'sha256': hashlib.sha256(target.read_bytes()).hexdigest()}))


if __name__ == '__main__':
    prepare(Path(__file__).resolve().parents[1])
