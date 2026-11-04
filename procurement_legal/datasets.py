"""Read-only data inventory. Public purchasing events never become Turkish-law labels."""
from functools import lru_cache
from pathlib import Path
import hashlib
import json
from . import VERSION

BPI_SHA256 = 'af63bc687fc4152f2123b05c3af7772b37ef3fce2d3f67f812666c9e356baae7'
BPI_DOI = 'https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1'


def _stat(path):
    stat = path.stat(); return stat.st_size, stat.st_mtime_ns


@lru_cache(maxsize=4)
def _verify_bpi(root, raw_stat, manifest_stat):
    root = Path(root); raw = root/'data/bpi2019/raw/BPI_Challenge_2019.xes'
    manifest = root/'data/bpi2019/normalized/manifest.json'
    meta = json.loads(manifest.read_text(encoding='utf-8'))
    expected = {'cases': 251734, 'events': 1595923, 'purchase_documents': 76349}
    valid = meta.get('sha256') == BPI_SHA256 and meta.get('doi') == BPI_DOI and meta.get('license') == 'CC BY 4.0'
    valid &= meta.get('labels_available') is False and all(meta.get(k) == v for k, v in expected.items())
    hasher = hashlib.sha256()
    with raw.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            hasher.update(block)
    valid &= hasher.hexdigest() == BPI_SHA256 and _stat(raw) == raw_stat and _stat(manifest) == manifest_stat
    return 'verified' if valid else 'integrity_failed'


def catalog(root, model_reports=None):
    root = Path(root)
    from .model_inventory import model_sources
    models = model_sources(root, model_reports)
    try:
        state = _verify_bpi(str(root.resolve()), _stat(root/'data/bpi2019/raw/BPI_Challenge_2019.xes'),
                            _stat(root/'data/bpi2019/normalized/manifest.json'))
    except (OSError, ValueError, KeyError):
        state = 'unavailable'
    return {'version': VERSION, 'turkish_legal_gold_standard_available': False, 'model_sources': models,
        'sources': [
            {'id': 'own_records', 'name': 'Kurumunuzun satın alma kayıtları', 'kind': 'user_supplied',
             'availability': 'upload_required', 'summary': 'Excel veya JSON ile sipariş, fatura, ödeme ve kabul kayıtlarını birlikte inceleyin.',
             'limitation': 'Ülke, kurum kapsamı ve belge tamlığı ayrıca bildirilir. Hasta bilgisi gerekmez.',
             'counts': None, 'source_url': None, 'license': 'Kullanıcının erişim yetkisine bağlı', 'legal_labels_available': False},
            {'id': 'bpi2019', 'name': 'BPI Challenge 2019', 'kind': 'real_public', 'availability': state,
             'summary': 'Gerçek bir işletmenin satın alma siparişleri ve bunlara bağlı süreç olayları.',
             'limitation': 'Türkiye hastane verisi değildir. Tutarlar anonimleştirilmiştir; hile veya Türk mevzuatı ihlal etiketi içermez.',
             'counts': {'purchase_documents': 76349, 'cases': 251734, 'events': 1595923},
             'source_url': BPI_DOI, 'publisher_description_url': 'https://icpmconference.org/2019/icpm-2019/contests-challenges/bpi-challenge-2019/',
             'license': 'CC BY 4.0', 'source_sha256': BPI_SHA256 if state == 'verified' else None, 'legal_labels_available': False},
            {'id': 'synthetic_models', 'name': 'SynB2B ve FinRCA model kayıtları', 'kind': 'synthetic',
             'availability': 'report_verified' if all(m['availability'] == 'report_verified' for m in models) else 'unavailable',
             'summary': 'SynB2B ve FinRCA test gruplarında tüm kayıtları, alarm verenleri veya alarm vermeyenleri inceleyin.',
             'limitation': 'Sentetik veri ve model tahmini, gerçek hastane olayı veya mevzuat ihlali sayılmaz.',
             'counts': None, 'source_url': None, 'license': 'Mevcut deneyin kaynak ve üretim kayıtları', 'legal_labels_available': False},
        ]}
