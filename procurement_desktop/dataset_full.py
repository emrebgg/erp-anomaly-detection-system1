"""Bounded-memory, live scan of the pinned original BPI source, without pandas.

Only a completed, hash-verified scan exposes results. All candidates retain
their complete original history; unflagged/excluded examples are explicitly capped.
"""
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
import gzip
from hashlib import sha256
from pathlib import Path
import threading
import time
from uuid import UUID, uuid4
import xml.etree.ElementTree as ET

from fastapi import APIRouter, HTTPException

from . import dataset_demo as demo

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATHS = (ROOT / 'data/bpi2019/raw/BPI_Challenge_2019.xes',
                Path(__file__).parent / 'datasets/BPI_Challenge_2019.xes.gz')
SOURCE_SHA256 = 'af63bc687fc4152f2123b05c3af7772b37ef3fce2d3f67f812666c9e356baae7'
SOURCE_COUNTS = {'cases': 251734, 'events': 1595923, 'purchase_documents': 76349}
EXAMPLE_LIMIT = 12
MAX_RETAINED_EVENTS = 100000


def source_path():
    return next((p for p in SOURCE_PATHS if p.is_file()), None)


def engine_identity():
    return demo.digest({p.name: sha256(p.read_bytes()).hexdigest()
                        for p in (Path(__file__), Path(demo.__file__))})


def json_numbers(value):
    """Keep whole-number facts identical across Python and browser JSON writers."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, list):
        return [json_numbers(v) for v in value]
    if isinstance(value, dict):
        return {k: json_numbers(v) for k, v in value.items()}
    return value


def availability():
    provenance = demo.load_sample()['provenance']
    return {'available': source_path() is not None, 'counts': SOURCE_COUNTS,
            'source_sha256': SOURCE_SHA256, 'provenance': provenance,
            'example_limit': EXAMPLE_LIMIT,
            'message': 'Özgün XES bu bilgisayarda hazır. Bütün kalemler yeniden hesaplanır.' if source_path()
            else 'Tam kaynak bu kurulumda yok. Tam veri içeren Cerno paketini açın veya 87 kalemlik hızlı gösterimi kullanın.'}


class Cancelled(Exception):
    pass


class HashReader:
    def __init__(self, stream):
        self.stream = stream
        self.hash = sha256()

    def read(self, size=-1):
        block = self.stream.read(size)
        self.hash.update(block)
        return block


def _tag(element):
    return element.tag.rsplit('}', 1)[-1]


def _attrs(element):
    return {child.attrib['key']: child.attrib.get('value', '') for child in element
            if _tag(child) != 'event' and 'key' in child.attrib}


def _case(element):
    values = _attrs(element)
    case_id = values['concept:name']
    case = {dest: values[source] for source, dest in (
        ('Purchasing Document', 'purchase_document'), ('Item Category', 'item_category'),
        ('Vendor', 'vendor'), ('Spend area text', 'spend_area'))}
    case.update(case_id=case_id, goods_receipt_required=values['Goods Receipt'] == 'true', events=[])
    for i, child in enumerate(c for c in element if _tag(c) == 'event'):
        a = _attrs(child)
        case['events'].append({'event_id': f'{case_id}:{i}', 'activity': a['concept:name'],
            'timestamp': a['time:timestamp'], 'resource': a.get('org:resource', 'NONE'), 'source_order': i})
    return case


def scan(path, progress, cancelled):
    """Hash the very bytes parsed; never read saved predictions or result files."""
    started = time.monotonic()
    engine = engine_identity()
    source_stat = path.stat()
    source_identity = (source_stat.st_size, source_stat.st_mtime_ns, source_stat.st_ino)
    counts, evaluated, flagged = Counter(), Counter(), Counter()
    documents, ids, retained_cases, rows = set(), set(), [], []
    example_counts = Counter()
    retained_events = 0
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'rb') as stream:
        reader = HashReader(stream)
        context = ET.iterparse(reader, events=('start', 'end'))
        _, root = next(context)
        for event, element in context:
            if event != 'end' or _tag(element) != 'trace':
                continue
            if cancelled.is_set():
                raise Cancelled()
            case = _case(element)
            if case['case_id'] in ids:
                raise ValueError('Kaynakta tekrarlanan kalem kimliği var; sonuç yayımlanmadı.')
            ids.add(case['case_id'])
            documents.add(case['purchase_document'])
            row = demo.analyze_case(case)
            counts['cases'] += 1
            counts['events'] += len(case['events'])
            if counts['cases'] > SOURCE_COUNTS['cases'] or counts['events'] > SOURCE_COUNTS['events']:
                raise ValueError('Kaynak beklenen kayıt sınırını aşıyor; sonuç yayımlanmadı.')
            counts[row['status']] += 1
            counts['findings'] += len(row['findings'])
            evaluated.update(row['evaluated_controls'])
            flagged.update(f['control'] for f in row['findings'])
            if row['status'] == 'review_candidate' or example_counts[row['status']] < EXAMPLE_LIMIT:
                retained_events += len(case['events'])
                if retained_events > MAX_RETAINED_EVENTS:
                    raise ValueError('Kaynak dayanak olaylarının bellek sınırını aşıyor; sonuç yayımlanmadı.')
                retained_cases.append(case)
                rows.append(row)
                example_counts[row['status']] += 1
            if counts['cases'] % 500 == 0:
                progress({'processed_cases': counts['cases'], 'processed_events': counts['events']})
            element.clear()
            root.clear()
        while reader.read(1024 * 1024):
            if cancelled.is_set():
                raise Cancelled()
        actual_hash = reader.hash.hexdigest()
    if cancelled.is_set():
        raise Cancelled()
    progress({'stage': 'verifying', 'processed_cases': counts['cases'], 'processed_events': counts['events']})
    actual_counts = {k: counts[k] for k in ('cases', 'events')}
    actual_counts['purchase_documents'] = len(documents)
    if actual_hash != SOURCE_SHA256 or actual_counts != SOURCE_COUNTS:
        raise ValueError('Özgün kaynak kimliği veya kayıt sayısı eşleşmedi; sonuç yayımlanmadı.')
    final_stat = path.stat()
    if (final_stat.st_size, final_stat.st_mtime_ns, final_stat.st_ino) != source_identity or engine_identity() != engine:
        raise ValueError('Kaynak veya kontrol motoru tarama sırasında değişti; yeniden çalıştırın.')
    provenance = {**demo.load_sample()['provenance'],
        'selection': 'Özgün XES içindeki bütün kalemler ve bütün olaylar tarandı; örneklem kullanılmadı.',
        'transformations': 'Olay adı, zamanı, kaynağı ve sıra numarası korunur. Her adayın bütün olayları rapora alınır. İşaretsiz ve kapsam dışı kalemlerden kaynak sırasıyla ilk 12 örnek gösterilir.'}
    result = {'scope': 'full_source', 'input_sha256': actual_hash, 'engine_sha256': engine,
        'input_hash_domain': 'original_uncompressed_xes_bytes',
        'analysis_hash_excludes': ['analysis_sha256', 'executed_at', 'duration_seconds', 'run_id'],
        'counts': {**actual_counts, 'candidates': counts['review_candidate'], 'no_signal': counts['no_signal'],
                   'excluded': counts['excluded'], 'findings': counts['findings']},
        'controls': [{'id': code, 'title': title, 'expected': expected,
                      'evaluated': evaluated[code], 'flagged': flagged[code]}
                     for code, (title, expected) in demo.RULES.items()],
        'rows': rows, 'cases': retained_cases, 'displayed_counts': dict(example_counts),
        'provenance': provenance,
        'method': 'Altı deterministik süreç kontrolü, özgün XES olaylarından bu çalıştırmada hesaplandı.',
        'limitations': ['İnceleme adayları doğrulanmış hata, hile veya mevzuat ihlali değildir.',
            'Uzman etiketi yok; precision/recall ve hukuki doğruluk ölçülmez.',
            'Tarama öğrenilmiş model kullanmaz; hesaplanan bulgulara seçili aday için ayrıca yerel model taslağı eklenebilir.',
            'İptal/değişiklik içeren veya başlangıcı eksik kalemler kapsam dışında tutulur.',
            'Olay sırası kontrolü, tutar mutabakatı veya belge düzeyinde eşleştirme yapmaz.'],
        'legal_violation_confirmed': False, 'fraud_confirmed': False}
    result = json_numbers(result)
    result['analysis_sha256'] = demo.digest(result)
    result.update(executed_at=datetime.now(timezone.utc).isoformat(), duration_seconds=round(time.monotonic()-started, 3))
    return result


class Scanner:
    """One active scan per application; bounded retention, no user-store writes."""
    def __init__(self):
        self.lock = threading.Lock()
        self.job = None
        self.cancelled = threading.Event()
        self.completed_callback = None
        self.persistence = {'state':'not_saved','reason':'Henüz saklanmış tam tarama yok.'}

    def start(self):
        with self.lock:
            if self.job and self.job['status'] == 'running':
                return deepcopy(self.job)
            path = source_path()
            if path is None:
                raise HTTPException(409, availability()['message'])
            self.cancelled = threading.Event()
            self.persistence = {'state':'not_saved','reason':'Yeni tam tarama tamamlanınca saklanır.'}
            self.job = {'job_id': str(uuid4()), 'status': 'running', 'stage': 'scanning',
                        'started_at': datetime.now(timezone.utc).isoformat(),
                        'processed_cases': 0, 'processed_events': 0, 'total_cases': SOURCE_COUNTS['cases']}
            snapshot = deepcopy(self.job)
            threading.Thread(target=self._work, args=(path,), daemon=True, name='bpi-full-scan').start()
            return snapshot

    def _progress(self, values):
        with self.lock:
            self.job.update(values)

    def _work(self, path):
        try:
            result = scan(path, self._progress, self.cancelled)
            completed = None
            with self.lock:
                if self.cancelled.is_set():
                    self.job.update(status='cancelled', stage='cancelled')
                else:
                    result['run_id'] = self.job['job_id']
                    self.job.update(status='completed', stage='completed', result=result)
                    completed = dict(self.job)
            if completed and self.completed_callback:
                try:
                    self.completed_callback(completed)
                except Exception:
                    # Persistence is optional; a verified calculation stays
                    # completed even if its storage callback fails.
                    with self.lock:
                        if self.job['job_id'] == completed['job_id']:
                            self.persistence = {'state':'failed','reason':'Sonuç bu açılışta var; kalıcı kayıt tamamlanamadı. Kapatmadan raporu indirin.'}
        except Cancelled:
            self._progress({'status': 'cancelled', 'stage': 'cancelled'})
        except (OSError, ValueError, KeyError, ET.ParseError, EOFError) as exc:
            message = str(exc) if isinstance(exc, ValueError) and str(exc).startswith(('Özgün', 'Kaynak')) else 'Kaynak okunamadı veya doğrulanamadı. Tam veri paketini kontrol edip yeniden deneyin.'
            self._progress({'status': 'failed', 'stage': 'failed', 'error': message})
        except Exception:
            self._progress({'status': 'failed', 'stage': 'failed', 'error': 'Tarama tamamlanamadı. Uygulamayı yeniden başlatıp tekrar deneyin.'})

    def get(self, identity):
        with self.lock:
            if not self.job or self.job['job_id'] != str(identity):
                raise HTTPException(404, 'Bu tarama bulunamadı. Yeni bir tarama başlatın.')
            # A completed result is immutable. Avoid copying its full evidence
            # under the progress lock for every HTTP reader.
            return dict(self.job)

    def current_id(self):
        with self.lock:
            return self.job['job_id'] if self.job else None

    def cancel(self, identity):
        self.get(identity)
        with self.lock:
            # Check again under the same lock used by start: an old cancellation
            # must never cancel a newer scan.
            if self.job['job_id'] != str(identity):
                raise HTTPException(404, 'Bu tarama bulunamadı.')
            if self.job['status'] == 'running':
                self.cancelled.set()
                self.job['cancel_requested'] = True
        return self.get(identity)


def register(app):
    scanner = Scanner()
    router = APIRouter(prefix='/api/operator/dataset-full')

    @router.get('')
    def info():
        return {**availability(), 'current_job_id': scanner.current_id(),'persistence':dict(scanner.persistence)}

    @router.post('/analyze', status_code=202)
    def start():
        return scanner.start()

    @router.get('/{identity}')
    def status(identity: UUID):
        return scanner.get(identity)

    @router.post('/{identity}/cancel')
    def cancel(identity: UUID):
        return scanner.cancel(identity)

    app.include_router(router)
    return scanner
