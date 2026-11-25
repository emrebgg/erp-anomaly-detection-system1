from functools import lru_cache
import gzip
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / 'procurement_desktop/datasets/library/catalog.json'
INDEX_SHA256 = 'c53dc2f56ccaf4ead8ba307769fe017061cc5b31e5c7d01b04be7194d286247e'


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def index():
    raw = INDEX.read_bytes()
    if sha256(raw).hexdigest() != INDEX_SHA256:
        raise ValueError('Veri kütüphanesinin kaynak kataloğu doğrulanamadı.')
    return json.loads(raw)


def spec(identity):
    return next((s for s in index()['datasets'] if s['id'] == identity), None)


def path_for(entry, field='input_file'):
    filename = entry.get(field)
    if filename is None or Path(filename).name != filename:
        raise ValueError('Geçersiz veri dosyası.')
    return next((p for p in (ROOT / 'data/dataset_library' / filename, INDEX.parent / filename) if p.is_file()), None)


@lru_cache(maxsize=2)
def _load(path, expected, size, modified):
    raw = Path(path).read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError('Veri dosyasının kimliği kaynak kataloğuyla eşleşmedi.')
    # Refuse decompression beyond the prepared corpus's bounded input size.
    with gzip.open(path, 'rb') as stream:
        decoded = stream.read(160 * 1024 * 1024 + 1)
    if len(decoded) > 160 * 1024 * 1024:
        raise ValueError('Veri dosyası bellek sınırını aşıyor.')
    return json.loads(decoded)


def load(entry, labels=False):
    field = 'labels_file' if labels else 'input_file'
    path = path_for(entry, field)
    if path is None:
        raise ValueError('Bu veri dosyası kurulumda yok. Veri kütüphaneli paketi kullanın.')
    stat = path.stat()
    return _load(str(path), entry['labels_sha256' if labels else 'input_sha256'], stat.st_size, stat.st_mtime_ns)


def catalog():
    data = index()
    from procurement_desktop.dataset_full import source_path
    return {**data, 'datasets': [{**entry, 'available': path_for(entry) is not None if 'input_file' in entry else source_path() is not None}
                                for entry in data['datasets']]}
