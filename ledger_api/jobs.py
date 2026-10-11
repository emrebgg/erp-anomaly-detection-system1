"""Bounded background scoring with persisted, truthful progress states."""
from __future__ import annotations

import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from .store import ALARM_TIERS


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def upload_result(workspace, dataset):
    table = workspace.table(dataset)
    return {'key': dataset.key, 'name': dataset.name, 'entries': len(table),
            'alarms': int(table.tier.isin(ALARM_TIERS).sum()), 'audit_as_of': dataset.audit_as_of,
            'warnings': list(dataset.warnings), 'provenance': dataset.provenance}


class JobsBusy(RuntimeError):
    pass


class UploadReservation:
    """Admission covers receiving, parsing and scoring, with one release owner."""
    def __init__(self, semaphore):
        self.semaphore = semaphore
        self.transferred = False
        self.released = False
        self.lock = threading.Lock()

    def release(self):
        with self.lock:
            if not self.released:
                self.released = True
                self.semaphore.release()


class UploadJobs:
    def __init__(self, workspace):
        self.workspace = workspace
        self.root = workspace.reviews_path.parent / 'ledger_jobs'
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix='ledger-upload')
        self.slots = threading.BoundedSemaphore(2)
        self.lock = threading.RLock()
        self.jobs = {}
        if self.root.exists():
            for path in self.root.glob('*.json'):
                try:
                    record = json.loads(path.read_text(encoding='utf-8'))
                    if record['status'] in ('running', 'queued'):
                        record.update(status='failed', error='Sunucu yeniden başladı; tamamlanmamış dosyayı yeniden yükleyin.',
                                      finished_at=utc_now(), phase='Yeniden başlatmada kesildi')
                    self.jobs[record['id']] = record
                except (OSError, ValueError, KeyError):
                    continue

    def _update(self, job_id, **changes):
        with self.lock:
            self.jobs[job_id].update(changes)
            self.root.mkdir(parents=True, exist_ok=True)
            target = self.root / f'{job_id}.json'
            temporary = target.with_suffix('.partial')
            temporary.write_text(json.dumps(self.jobs[job_id], ensure_ascii=False), encoding='utf-8')
            temporary.replace(target)

    def get(self, job_id):
        with self.lock:
            return json.loads(json.dumps(self.jobs[job_id]))

    def reserve(self):
        if not self.slots.acquire(blocking=False):
            raise JobsBusy('İki yükleme zaten işleniyor; biri tamamlandıktan sonra yeniden deneyin.')
        return UploadReservation(self.slots)

    def submit(self, name: str, content: bytes, as_of: str | None, company_id: str, history_scope: str,
               history_content: bytes | None = None, *, reservation=None):
        reservation = reservation or self.reserve()
        job_id = uuid.uuid4().hex
        with self.lock:
            self.jobs[job_id] = {'id': job_id, 'status': 'queued', 'progress': 0, 'phase': 'Sıraya alındı',
                                 'created_at': utc_now(), 'finished_at': None, 'result': None, 'error': None}
        try:
            self._update(job_id)
            reservation.transferred = True
            self.executor.submit(self._run, job_id, name, content, as_of, company_id, history_scope, history_content, reservation)
        except BaseException:
            reservation.release()
            raise
        return self.get(job_id)

    def _run(self, job_id, name, content, as_of, company_id, history_scope, history_content, reservation):
        try:
            self._update(job_id, status='running', progress=5, phase='Model hazırlanıyor')
            dataset = self.workspace.add_upload(name, content, as_of, company_id, history_scope,
                                               progress=lambda percent, phase: self._update(job_id, progress=percent, phase=phase),
                                               history_content=history_content)
            self._update(job_id, status='completed', progress=100, phase='Tamamlandı',
                         result=upload_result(self.workspace, dataset), finished_at=utc_now())
        except Exception as exc:
            self._update(job_id, status='failed', error=str(exc), phase='İşlem başarısız', finished_at=utc_now())
        finally:
            reservation.release()

    def close(self):
        self.executor.shutdown(wait=True, cancel_futures=False)
