"""Separate authenticated invoice archive; existing legal dossiers stay intact."""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import hmac
import json
from pathlib import Path
import sqlite3
import threading
from uuid import UUID

import numpy as np
import pandas as pd

from . import invoice_workflow as flow, live_invoice_model as engine
from .dataset_library.storage import Cache


class Conflict(ValueError): pass
class Missing(LookupError): pass


class Store:
    def __init__(self, folder):
        root = Path(folder).resolve(); self.folder = root/'live-invoices'
        if not self.folder.resolve().is_relative_to(root): raise ValueError('invoice_storage_path')
        self.folder.mkdir(exist_ok=True); self.lock = threading.RLock(); self.archive_lock = threading.RLock()
        self.cached = None; self.state_cache = {}
        with self.connection() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY,title TEXT NOT NULL,created_at TEXT NOT NULL,state TEXT NOT NULL,
                    total INTEGER NOT NULL,processed INTEGER NOT NULL,error TEXT,input_sha256 TEXT NOT NULL,model_sha256 TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS dossiers (run_id TEXT NOT NULL REFERENCES runs(id),record_id TEXT NOT NULL,
                    revision INTEGER NOT NULL,payload TEXT NOT NULL,signature TEXT NOT NULL,llm_state TEXT NOT NULL,human_state TEXT NOT NULL,
                    PRIMARY KEY(run_id,record_id));
                CREATE TABLE IF NOT EXISTS events (run_id TEXT NOT NULL,record_id TEXT NOT NULL,revision INTEGER NOT NULL,payload TEXT NOT NULL,
                    signature TEXT NOT NULL,PRIMARY KEY(run_id,record_id,revision));
                CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY,payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS evaluation_artifacts (id TEXT PRIMARY KEY,run_id TEXT NOT NULL,
                    kind TEXT NOT NULL,payload TEXT NOT NULL,signature TEXT NOT NULL,created_at TEXT NOT NULL);
            ''')
            db.execute("UPDATE runs SET state='interrupted',error='Uygulama hazırlanırken kapandı. Hazırlamayı aynı çalışmadan sürdürebilirsiniz.' WHERE state='preparing'")
            for row in db.execute('SELECT id,payload FROM jobs').fetchall():
                value = json.loads(row['payload'])
                if value['status'] in ('running', 'cancelling'):
                    value.update(status='interrupted', active_record=None)
                    db.execute('UPDATE jobs SET payload=? WHERE id=?', (flow.canonical(value), row['id']))

    @contextmanager
    def connection(self):
        with self.lock:
            db = sqlite3.connect(self.folder/'incelemeler.sqlite3', timeout=15); db.row_factory = sqlite3.Row
            db.execute('PRAGMA foreign_keys=ON'); db.execute('PRAGMA journal_mode=WAL')
            try:
                with db: yield db
            finally: db.close()

    def cache(self, identity): return Cache(self.folder/'runs'/str(UUID(str(identity))))

    def signature(self, run_id, value):
        key = self.cache(run_id)._key(create=False)
        return hmac.new(key, flow.canonical(value).encode(), sha256).hexdigest()

    def save_run(self, job, title):
        identity = job['state']['run_id']; summary = job['state']['summary']
        with self.connection() as db:
            old = db.execute('SELECT input_sha256,model_sha256 FROM runs WHERE id=?', (identity,)).fetchone()
        if old:
            if (old['input_sha256'], old['model_sha256']) != (summary['input_sha256'], summary['model_sha256']): raise ValueError('invoice_run_rebound')
            return
        columns = engine.load()[1]['columns']
        payload = {'version': 1, 'job': job['state'], 'records': job['records'], 'columns': columns,
                   'features': job['features'].loc[:, columns].to_numpy(dtype=object).tolist(),
                   'traces': job['traces'].astype(object).where(pd.notna(job['traces']), None).to_dict('records'), 'scores': job['values'].tolist(),
                   'labels': job['labels']}
        self.cache(identity).write(payload)
        with self.connection() as db:
            db.execute('INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?)', (identity, title, flow.now(), 'preparing',
                int(job['predicted'].sum()), 0, None, summary['input_sha256'], summary['model_sha256']))
        with self.archive_lock: self.cached = (identity, job)

    def archive(self, identity):
        identity = str(UUID(str(identity)))
        with self.archive_lock:
            if self.cached and self.cached[0] == identity: return self.cached[1]
            value = self.cache(identity).read()
            if value is None: raise Missing('invoice_run_missing')
            state = value['job']; summary = state['summary']; model, data = engine.load()
            if state['run_id'] != identity or state['status'] != 'completed' or value['columns'] != data['columns']:
                raise ValueError('invoice_archive_shape')
            if summary['model_sha256'] != model['model_sha256'] or summary['threshold'] != model['threshold']:
                raise ValueError('invoice_archive_model')
            # Cache canonicalization sorts object keys; restore the validated
            # input schema's order before reproducing the original input hash.
            from .live_invoices import Batch
            records = [r.model_dump() for r in Batch.model_validate({'records': value['records']}).records]
            ids = [r['transaction_id'] for r in records]
            if len(set(ids)) != len(ids) or len(records) != summary['records']: raise ValueError('invoice_archive_ids')
            raw = json.dumps(records, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
            if sha256(raw).hexdigest() != summary['input_sha256']: raise ValueError('invoice_archive_input')
            features = pd.DataFrame(value['features'], index=ids, columns=value['columns'])
            scores = np.asarray(value['scores'], dtype=float)
            if scores.shape != (len(records),) or not np.allclose(engine.scores(features), scores, rtol=0, atol=1e-12):
                raise ValueError('invoice_archive_scores')
            job = {'state': state, 'records': records, 'features': features, 'traces': pd.DataFrame(value['traces']),
                   'values': scores, 'predicted': scores >= model['threshold'], 'labels': value['labels'],
                   'index': {identity: i for i, identity in enumerate(ids)}}
            self.cached = (identity, job)
            return job

    def set_run(self, identity, **changes):
        if set(changes)-{'state', 'processed', 'error', 'total'}: raise ValueError('invoice_run_update')
        with self.connection() as db:
            db.execute('UPDATE runs SET '+','.join(k+'=?' for k in changes)+' WHERE id=?', [*changes.values(), identity])

    def runs(self):
        with self.connection() as db:
            return [dict(r) for r in db.execute('SELECT * FROM runs ORDER BY created_at DESC')]

    def summary(self, identity):
        with self.connection() as db:
            run = db.execute('SELECT * FROM runs WHERE id=?', (str(identity),)).fetchone()
            if not run: raise Missing('invoice_run_missing')
            rows = db.execute('SELECT * FROM dossiers WHERE run_id=?', (str(identity),)).fetchall()
        states = [self.checked_state(row) for row in rows]; n = len(states)
        return {**dict(run), 'dossiers': n, 'llm_accepted': sum(a == 'accepted' for a, _ in states),
                'model_candidate_dossiers': sum(bool(json.loads(r['payload'])['packet']['inference']['predicted']) for r in rows),
                'manual_review_dossiers': sum(not json.loads(r['payload'])['packet']['inference']['predicted'] for r in rows),
                'llm_failed': sum(a == 'failed' for a, _ in states),
                'human_complete': sum(b == 'self_reported_form_complete' for _, b in states),
                'legal_scope_abstentions': n, 'rag_retrieved': 0, 'reports_available': n,
                'semantic_accuracy': None, 'legal_accuracy': None, 'expert_identity_verified': False}

    def identities(self, identity):
        with self.connection() as db:
            return [r[0] for r in db.execute('SELECT record_id FROM dossiers WHERE run_id=? ORDER BY record_id', (str(identity),))]

    def page(self, identity, offset=0, limit=30):
        with self.connection() as db:
            rows = db.execute('SELECT * FROM dossiers WHERE run_id=? ORDER BY record_id LIMIT ? OFFSET ?',
                              (str(identity), limit, offset)).fetchall()
        for row in rows: self.checked_state(row)
        return {'total': len(self.identities(identity)), 'rows': [{k:r[k] for k in ('record_id','revision','llm_state','human_state')} for r in rows]}

    def checked_state(self, row):
        key = (row['run_id'], row['record_id'])
        stamp = tuple(row[k] for k in ('payload','signature','revision','llm_state','human_state'))
        if self.state_cache.get(key) == stamp: return row['llm_state'], row['human_state']
        value = json.loads(row['payload'])
        actual = value['attempts'][-1]['state'] if value['attempts'] else 'not_requested'
        if (not hmac.compare_digest(row['signature'], self.signature(row['run_id'], value))
                or value['revision'] != row['revision'] or actual != row['llm_state']
                or value['review']['status'] != row['human_state'] or value['packet']['record_id'] != row['record_id']
                or value['packet']['run_id'] != row['run_id']): raise ValueError('invoice_state_changed')
        self.state_cache[key] = stamp
        return actual, value['review']['status']

    @staticmethod
    def basis(value):
        attempts = value['attempts']
        return attempts[-1]['explanation_sha256'] if attempts and attempts[-1]['state'] == 'accepted' else value['packet']['packet_sha256']

    def put(self, packet):
        flow.validate_packet(packet)
        run, record = packet['run_id'], packet['record_id']
        with self.connection() as db:
            if db.execute('SELECT 1 FROM dossiers WHERE run_id=? AND record_id=?', (run, record)).fetchone(): return False
            value = {'packet': packet, 'attempts': [], 'review': flow.review_export(flow.empty_review(), packet['packet_sha256']), 'revision': 1}
            self._write(db, run, record, value, 'prepared')
        return True

    def _write(self, db, run, record, value, kind, previous_review=None):
        active = value['attempts'][-1]['state'] if value['attempts'] else 'not_requested'
        db.execute('INSERT OR REPLACE INTO dossiers VALUES (?,?,?,?,?,?,?)', (run, record, value['revision'], flow.canonical(value),
                   self.signature(run, value), active, value['review']['status']))
        event = {'revision': value['revision'], 'kind': kind, 'at': flow.now(), 'run_id': run, 'record_id': record,
                 'basis_sha256': self.basis(value), 'review': value['review'] if kind == 'reviewed' else previous_review}
        db.execute('INSERT INTO events VALUES (?,?,?,?,?)', (run, record, value['revision'], flow.canonical(event), self.signature(run, event)))

    def get(self, run, record):
        run = str(run)
        with self.connection() as db:
            row = db.execute('SELECT * FROM dossiers WHERE run_id=? AND record_id=?', (run, record)).fetchone()
            if not row: raise Missing('invoice_dossier_missing')
            events = db.execute('SELECT * FROM events WHERE run_id=? AND record_id=? ORDER BY revision', (run, record)).fetchall()
        value = json.loads(row['payload'])
        if not hmac.compare_digest(row['signature'], self.signature(run, value)): raise ValueError('invoice_dossier_changed')
        self.checked_state(row)
        if value['revision'] != row['revision'] or len(events) != row['revision']: raise ValueError('invoice_revision_changed')
        packet = flow.validate_packet(value['packet'])
        if packet['run_id'] != run or packet['record_id'] != record: raise ValueError('invoice_dossier_rebound')
        job = self.archive(run); i = job['index'][record]
        detail = packet['inference']
        if (detail['record'] != job['records'][i] or detail['features'] != job['features'].iloc[i].to_dict()
                or abs(detail['score']-job['values'][i]) > 1e-12): raise ValueError('invoice_dossier_input_changed')
        for receipt in value['attempts']: flow.validate_receipt(receipt, packet)
        review = value['review']; expected = flow.review_export({k: review[k] for k in ('reviewer','notes','answers')}, self.basis(value))
        if review != expected: raise ValueError('invoice_review_rebound')
        history = []
        for revision, event in enumerate(events, 1):
            item = json.loads(event['payload'])
            if item['revision'] != revision or not hmac.compare_digest(event['signature'], self.signature(run, item)):
                raise ValueError('invoice_history_changed')
            history.append(item)
        return {**value, 'history': history}

    def append_attempt(self, run, record, receipt):
        with self.connection() as db:
            value = self.get(run, record); value.pop('history')
            flow.validate_receipt(receipt, value['packet'])
            if len(value['attempts']) >= 3: raise ValueError('invoice_attempt_limit')
            old_review = deepcopy(value['review']); value['attempts'].append(receipt); value['revision'] += 1
            value['review'] = flow.review_export(flow.empty_review(), self.basis(value))
            self._write(db, str(run), record, value, 'model_attempt', old_review)

    def review(self, run, record, expected_revision, expected_basis, review):
        with self.connection() as db:
            value = self.get(run, record); value.pop('history')
            if value['revision'] != expected_revision or self.basis(value) != expected_basis: raise Conflict('invoice_review_conflict')
            value['review'] = flow.review_export(review, self.basis(value)); value['revision'] += 1
            self._write(db, str(run), record, value, 'reviewed')
        return self.get(run, record)

    def save_job(self, value):
        with self.connection() as db:
            db.execute('INSERT OR REPLACE INTO jobs VALUES (?,?)', (value['id'], flow.canonical(value)))

    def jobs(self, run):
        with self.connection() as db: values = [json.loads(r[0]) for r in db.execute('SELECT payload FROM jobs ORDER BY rowid DESC')]
        return [v for v in values if v['run_id'] == str(run)]

    def artifact(self, value):
        with self.connection() as db:
            old = db.execute('SELECT payload FROM evaluation_artifacts WHERE id=?', (value['id'],)).fetchone()
            if old:
                if old['payload'] != flow.canonical(value): raise Conflict('evaluation_artifact_immutable')
                return value
            db.execute('INSERT INTO evaluation_artifacts VALUES (?,?,?,?,?,?)', (value['id'], value['run_id'], value['kind'],
                       flow.canonical(value), self.signature(value['run_id'], value), value['created_at']))
        return value

    def artifacts(self, run, kind):
        with self.connection() as db:
            rows = db.execute('SELECT * FROM evaluation_artifacts WHERE run_id=? AND kind=? ORDER BY rowid DESC', (str(run), kind)).fetchall()
        values = []
        for row in rows:
            value = json.loads(row['payload'])
            if (not hmac.compare_digest(row['signature'], self.signature(str(run), value)) or value['id'] != row['id']
                    or value['run_id'] != str(run) or value['kind'] != kind or value['created_at'] != row['created_at']):
                raise ValueError('evaluation_artifact_changed')
            values.append(value)
        return values

    def evaluation_basis(self, run):
        with self.connection() as db:
            rows = db.execute('SELECT * FROM dossiers WHERE run_id=? ORDER BY record_id', (str(run),)).fetchall()
        basis = []
        for row in rows:
            self.checked_state(row); value = json.loads(row['payload'])
            latest = value['attempts'][-1] if value['attempts'] else None
            basis.append([row['record_id'], value['packet']['packet_sha256'], latest['explanation_sha256'] if latest else None])
        return flow.digest(basis)
