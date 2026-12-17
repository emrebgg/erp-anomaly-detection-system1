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


BACKUP_KIND = 'erp_audit_triage_backup'
MAX_BACKUP_BYTES = 16 * 1024 * 1024
MAX_LEDGERS = 1000
_HEX = set('0123456789abcdef')


def _valid_backup(data):
    """Strict shape check of a decisions backup; returns {fingerprint: {key: entry}}."""
    if (type(data) is not dict or data.get('kind') != BACKUP_KIND or data.get('version') != VERSION
            or type(data.get('ledgers')) is not dict or len(data['ledgers']) > MAX_LEDGERS):
        raise TriageError('Dosya bir denetçi kararları yedeği değil.')
    out = {}
    for fp, entries in data['ledgers'].items():
        if type(fp) is not str or len(fp) != 64 or set(fp) - _HEX or type(entries) is not dict or len(entries) > MAX_PER_LEDGER:
            raise TriageError('Yedekteki defter kaydı geçersiz.')
        clean = {}
        for key, entry in entries.items():
            if (type(key) is not str or not 0 < len(key) <= 20_000 or type(entry) is not dict
                    or set(entry) != {'status', 'note', 'updated'} or entry['status'] not in STATUSES
                    or type(entry['note']) is not str or len(entry['note']) > MAX_NOTE
                    or type(entry['updated']) is not str or len(entry['updated']) > 40):
                raise TriageError('Yedekteki karar kaydı geçersiz.')
            clean[key] = dict(entry)
        out[fp] = clean
    return out


def parse_backup(raw):
    if not raw or len(raw) > MAX_BACKUP_BYTES:
        raise TriageError('Yedek dosyası boş veya 16 MB sınırını aşıyor.')
    try:
        data = json.loads(raw.decode('utf-8-sig'))
    except (UnicodeDecodeError, ValueError):
        raise TriageError('Yedek dosyası JSON olarak okunamadı.') from None
    return _valid_backup(data)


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

    def export(self):
        with self.lock:
            ledgers = {fp: {k: dict(v) for k, v in rows.items()} for fp, rows in self._load()['ledgers'].items()}
        return {'kind': BACKUP_KIND, 'version': VERSION, 'created_at': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                'ledgers': ledgers}

    def _compare(self, incoming):
        current = self._load()['ledgers']
        new = same = conflicts = 0
        for fp, entries in incoming.items():
            have = current.get(fp, {})
            for key, entry in entries.items():
                if key not in have:
                    new += 1
                elif have[key] == entry:
                    same += 1
                else:
                    conflicts += 1
        return {'new': new, 'existing': same, 'conflicts': conflicts,
                'total': sum(len(e) for e in incoming.values()), 'ledgers': len(incoming)}

    def preview(self, incoming):
        with self.lock:
            return self._compare(incoming)

    def merge(self, incoming):
        """Add decisions that are not here yet. An existing decision is never overwritten."""
        with self.lock:
            summary = self._compare(incoming)
            data = self._load()
            before = json.loads(json.dumps(data))
            added = 0
            for fp, entries in incoming.items():
                have = data['ledgers'].setdefault(fp, {})
                for key, entry in entries.items():
                    if key in have:
                        continue
                    if len(have) >= MAX_PER_LEDGER:
                        self._data = before
                        raise TriageError('Bir defter için inceleme kaydı sınırı aşılıyor; hiçbir şey eklenmedi.')
                    have[key] = dict(entry)
                    added += 1
                if not have:
                    data['ledgers'].pop(fp, None)
            if added:
                try:
                    self._save(data)
                except OSError:
                    self._data = None
                    logger.exception('erp_audit triage merge write failed')
                    raise TriageError('Kararlar diske yazılamadı; hiçbir şey eklenmedi.') from None
            return {'added': added, 'skipped_same': summary['existing'], 'kept_existing': summary['conflicts'],
                    'overwritten': 0}
