"""Atomic, versioned analysis snapshots. No uploaded Python objects are loaded."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
import threading
from pathlib import Path

import pandas as pd

MAX_PERSISTED_ANALYSES = 200
MAX_PERSISTED_BYTES = 2 * 1024 ** 3

def sha256(path: Path) -> str:
    with path.open('rb') as handle:
        digest = hashlib.file_digest(handle, 'sha256')
    return digest.hexdigest()


class AnalysisStorage:
    def __init__(self, root: Path):
        self.root = root
        self.lock = threading.RLock()

    def path(self, key: str) -> Path:
        if not re.fullmatch(r'u-[0-9a-f]{64}', key):
            raise KeyError(key)
        return self.root / key

    def catalog(self) -> list[dict]:
        if not self.root.exists():
            return []
        items = []
        for path in sorted(self.root.glob('u-*/manifest.json')):
            try:
                manifest = json.loads(path.read_text(encoding='utf-8'))
                identity = {name: value for name, value in manifest['provenance'].items() if name != 'analysis_id'}
                expected = 'u-' + hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
                valid = (manifest['key'] == expected == manifest['provenance']['analysis_id']
                         and manifest['audit_as_of'] == manifest['provenance']['audit_as_of']
                         and manifest['entries'] >= 0 and isinstance(manifest['name'], str)
                         and isinstance(manifest['provenance']['company_id'], str))
                if valid and path.parent == self.path(manifest['key']):
                    items.append(manifest)
            except (ValueError, KeyError, TypeError, OSError):
                continue
        return items

    def save(self, dataset, content: bytes, history_content: bytes | None = None) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        target = self.path(dataset.key)
        if target.exists():
            return  # immutable; a repeat request refers to the same analysis
        temporary = Path(tempfile.mkdtemp(prefix='analysis-', dir=self.root))
        try:
            dataset.lines.to_parquet(temporary / 'lines.parquet', index=False)
            dataset.evidence_lines.to_parquet(temporary / 'evidence.parquet', index=False)
            dataset.scores.to_parquet(temporary / 'scores.parquet')
            (temporary / 'input.csv').write_bytes(content)
            if history_content is not None:
                (temporary / 'provided_history.csv').write_bytes(history_content)
            names = ['lines.parquet', 'evidence.parquet', 'scores.parquet', 'input.csv']
            if history_content is not None:
                names.append('provided_history.csv')
            manifest = {'schema_version': '2.0', 'key': dataset.key, 'name': dataset.name,
                        'entries': len(dataset.scores), 'audit_as_of': dataset.audit_as_of,
                        'warnings': list(dataset.warnings), 'provenance': dataset.provenance,
                        'model': dataset.model_meta,
                        'checksums': {name: sha256(temporary / name) for name in names}}
            (temporary / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
            with self.lock:
                if target.exists():
                    return
                existing = [path for path in self.root.glob('u-*') if path.is_dir()]
                size = sum(path.stat().st_size for folder in [*existing, temporary]
                           for path in folder.rglob('*') if path.is_file())
                if len(existing) >= MAX_PERSISTED_ANALYSES or size > MAX_PERSISTED_BYTES:
                    raise ValueError('Kalıcı analiz kotası doldu (200 analiz / 2 GiB). Gerekli sonuçları yedekleyip eski analizleri yönetici olarak arşivleyin.')
                temporary.rename(target)
        finally:
            # This is a directory allocated above, within the explicitly owned storage root.
            if temporary.exists() and temporary.parent.resolve() == self.root.resolve():
                shutil.rmtree(temporary)

    def load(self, key: str) -> tuple[dict, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        target = self.path(key)
        try:
            manifest = json.loads((target / 'manifest.json').read_text(encoding='utf-8'))
        except FileNotFoundError:
            raise KeyError(key) from None
        if manifest['key'] != key:
            raise ValueError('Analiz kimliği kaydedilmiş manifest ile uyuşmuyor.')
        identity = {name: value for name, value in manifest['provenance'].items() if name != 'analysis_id'}
        expected_key = 'u-' + hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        if expected_key != key or manifest['provenance']['analysis_id'] != key:
            raise ValueError('Analiz kapsamı veya model sürümü kaydedilmiş kimlikle uyuşmuyor.')
        if manifest['audit_as_of'] != manifest['provenance']['audit_as_of']:
            raise ValueError('Kaydedilmiş denetim zamanı analiz kapsamıyla uyuşmuyor.')
        names = ['lines.parquet', 'evidence.parquet', 'scores.parquet', 'input.csv']
        if manifest['provenance'].get('history_sha256') is not None:
            names.append('provided_history.csv')
        if set(manifest['checksums']) != set(names):
            raise ValueError('Analiz dosya manifesti geçersiz.')
        for name in names:
            if sha256(target / name) != manifest['checksums'][name]:
                raise ValueError('Kaydedilmiş analiz bütünlük kontrolü başarısız: ' + name)
        if manifest['checksums']['input.csv'] != manifest['provenance']['input_sha256']:
            raise ValueError('Analiz kaynak dosyasının kimliği uyuşmuyor.')
        if 'provided_history.csv' in names and manifest['checksums']['provided_history.csv'] != manifest['provenance']['history_sha256']:
            raise ValueError('Sağlanan şirket tarihçesinin kimliği uyuşmuyor.')
        return (manifest, pd.read_parquet(target / 'lines.parquet'),
                pd.read_parquet(target / 'evidence.parquet'), pd.read_parquet(target / 'scores.parquet'))
