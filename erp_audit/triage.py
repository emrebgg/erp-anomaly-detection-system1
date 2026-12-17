"""Auditor triage of alerts, kept on this computer.

A run lives in memory, but a decision on an alert ("reviewed", "false alarm",
"escalated") must survive a restart and a re-scan of the same ledger. Entries are
keyed by the ledger's fingerprint and by the alert's type and records, never by
the run-local alert id (E00001 ...).
"""
import hashlib
import json
import logging
import os
import threading
import time
from pathlib import Path

logger = logging.getLogger(__name__)

STATUSES = ('reviewed', 'false_alarm', 'escalated')
MAX_NOTE = 1000
MAX_PER_LEDGER = 20_000
VERSION = 1


def fingerprint(ledger):
    """Stable id of a ledger's content (labels excluded: they are not ledger data)."""
    body = {k: v for k, v in ledger.items() if k != 'labels'}
    raw = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(',', ':'), default=str)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def alert_key(alert):
    records = sorted([*alert['invoices'], *alert['orders'], *([alert['payment']] if alert.get('payment') else [])])
    return f"{alert['type']}:{','.join(records)}"


class TriageError(ValueError):
    pass


class TriageStore:
    def __init__(self, folder):
        self.path = Path(folder) / 'erp_audit' / 'triage.json'
        self.lock = threading.Lock()
        self._data = None

    def _load(self):
        if self._data is not None:
            return self._data
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
            if not (isinstance(data, dict) and data.get('version') == VERSION and isinstance(data.get('ledgers'), dict)):
                raise ValueError('unexpected shape')
        except FileNotFoundError:
            data = {'version': VERSION, 'ledgers': {}}
        except (OSError, ValueError) as exc:
            # Never overwrite a file we cannot read: keep it aside and start empty.
            aside = self.path.with_name(f'triage.unreadable-{int(time.time())}.json')
            logger.error('erp_audit triage file unreadable (%s); kept as %s', exc, aside.name)
            try:
                self.path.replace(aside)
            except OSError:
                raise TriageError('İnceleme kayıtları okunamadı ve kenara alınamadı.') from None
            data = {'version': VERSION, 'ledgers': {}}
        self._data = data
        return data

    def _save(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
        os.replace(tmp, self.path)

    def entries(self, ledger_fp):
        with self.lock:
            return {k: dict(v) for k, v in self._load()['ledgers'].get(ledger_fp, {}).items()}

    def set(self, ledger_fp, key, status, note=''):
        """Record a decision; status None clears it. Returns the stored entry or None."""
        if status is not None and status not in STATUSES:
            raise TriageError('Geçersiz inceleme durumu.')
        note = (note or '').strip()
        if len(note) > MAX_NOTE:
            raise TriageError(f'Not en çok {MAX_NOTE} karakter olabilir.')
        with self.lock:
            data = self._load()
            ledger = data['ledgers'].setdefault(ledger_fp, {})
            if status is None:
                ledger.pop(key, None)
                entry = None
            else:
                if key not in ledger and len(ledger) >= MAX_PER_LEDGER:
                    raise TriageError('Bu defter için inceleme kaydı sınırına ulaşıldı.')
                entry = {'status': status, 'note': note, 'updated': time.strftime('%Y-%m-%dT%H:%M:%S%z')}
                ledger[key] = entry
            if not ledger:
                data['ledgers'].pop(ledger_fp, None)
            try:
                self._save(data)
            except OSError:
                self._data = None  # memory must not drift from disk; reload on next read
                logger.exception('erp_audit triage write failed')
                raise TriageError('İnceleme kaydı diske yazılamadı.') from None
            return dict(entry) if entry else None
