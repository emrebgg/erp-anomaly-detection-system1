"""Evaluate transparent business controls against external synthetic example labels."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .controls import score_controls
from .controls_source import SOURCE_PAGE, UPSTREAM_COMMIT, load, source_paths, obtain
from .integrity import register, verify, write_json
from .metrics import evaluate
from .source import digest

CODE = [f'invoice_benchmark/{name}.py' for name in ('source', 'metrics', 'integrity', 'controls_source', 'controls', 'controls_pipeline')]
LIMITATIONS = [
    'Yayıncının 50 sentetik uygunluk örneğidir; bağımsız makine öğrenmesi testi veya gerçek fraud sonucu değildir.',
    'PDF/OCR değerlendirilmez: yayıncının doğru yapılandırılmış fatura alanları oracle girdi olarak kullanılır.',
    'Karar etiketi auto_approve dışındaki review/reject durumudur. İstisna/eksik belge, doğrulanmış hile anlamına gelmez.',
    'İş kuralları yayıncının açık politikasından uygulanmıştır; sonuç bu spesifikasyonun tanımlı örneklerdeki uygunluğunu ölçer.',
    '50 örnekte yüksek oran yeni şirket, farklı politika veya farklı fatura düzenine genelleme kanıtı değildir.',
    'Kümülatif miktar ve mükerrerlik geçmişi dosya adı sırasıyla işletilir; bu sıra kaynağın örnek değerlendirme sırasıdır.',
]


def run(root, output=None):
    root = Path(root).resolve()
    output = Path(output or root / 'outputs/invoice_controls_v1').resolve()
    if (output / 'manifest.json').exists():
        return verify(root, output, 'invoice_controls_v1')
    if output.exists() and any(output.iterdir()):
        raise ValueError('Preserve incomplete invoice-control output')
    obtain(root)
    inputs, purchase_orders, receipts, gold = load(root)
    source_files = source_paths(root)
    code = {name: digest(root / name) for name in CODE}
    sources = {name: digest(root / name) for name in source_files}
    output.mkdir(parents=True, exist_ok=True)
    freeze = {'version': 'v1', 'code': code, 'source': sources,
              'upstream_commit': UPSTREAM_COMMIT, 'oracle_fields': True,
              'evaluation_kind': 'external_synthetic_business_control_conformance',
              'labels_passed_to_detector': False, 'thresholds_fit_on_examples': False,
              'detector_order': 'pinned source filenames, ascending'}
    write_json(output / 'freeze.json', freeze)
    predictions = score_controls(inputs, purchase_orders, receipts)
    if {item['record_id'] for item in predictions} != {item['record_id'] for item in inputs} or len(predictions) != len(inputs):
        raise ValueError('Invoice control output identity mismatch')
    expected = {item['record_id']: item for item in gold}
    raw = {item['record_id']: item['invoice'] for item in inputs}
    cases = []
    for item in predictions:
        cases.append({**item, **expected[item['record_id']], 'invoice': raw[item['record_id']]})
    labels = np.asarray([item['expected_decision'] != 'auto_approve' for item in cases], dtype=int)
    flags = np.asarray([item['decision'] != 'auto_approve' for item in cases], dtype=int)
    for item in cases:
        item['predicted_decision'] = item.pop('decision')
    metrics = evaluate(labels, flags.astype(float), .5)
    report = {**metrics, 'version': 'v1', 'dataset': {'name': 'Invoice-agent · temel iş kuralı uygunluk örnekleri',
               'source_url': SOURCE_PAGE, 'license': 'Apache-2.0', 'synthetic': True},
              'source_url': SOURCE_PAGE, 'decisions_correct': sum(item['expected_decision'] == item['predicted_decision'] for item in cases),
              'oracle_fields': True, 'real_fraud_precision': None, 'real_fraud_recall': None,
              'evaluation_kind': 'external_synthetic_business_control_conformance',
              'limitations': LIMITATIONS}
    write_json(output / 'cases.json', cases)
    write_json(output / 'report.json', report)
    if code != {name: digest(root / name) for name in CODE} or sources != {name: digest(root / name) for name in source_files}:
        raise ValueError('Invoice control dependencies changed after freeze')
    manifest = register(root, output, 'invoice_controls_v1', source_files, CODE)
    verify(root, output, 'invoice_controls_v1')
    print({'analysis_id': manifest['analysis_id'], 'metrics': metrics,
           'decisions_correct': report['decisions_correct']}, flush=True)
    return manifest


if __name__ == '__main__':
    run(Path(__file__).resolve().parents[1])
