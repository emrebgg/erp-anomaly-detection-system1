"""Explicit local saves, immutable snapshots and revision-checked workflow."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sqlite3
import threading
import time
import zlib
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from procurement_legal.schemas import ReviewRequest

STATUSES = ('open', 'in_review', 'awaiting_documents', 'closed')
META_COLUMNS = 'id,title,status,notes,actor,revision,created_at,updated_at,snapshot_sha256,origin'
MAX_BACKUP_BYTES = 64 * 1024 * 1024
MAX_BACKUP_EXPANDED = 256 * 1024 * 1024


class CorruptRecord(RuntimeError):
    pass


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(value): return sha256(canonical(value).encode('utf-8')).hexdigest()
def now(): return datetime.now(timezone.utc).isoformat()


class Conflict(ValueError): pass
class NotFound(LookupError): pass
class Expired(LookupError): pass


class CaseUpdate(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=180)
    status: Literal['open', 'in_review', 'awaiting_documents', 'closed']
    notes: str = Field(max_length=4000)
    actor: str = Field(default='Yerel kullanıcı', max_length=120)
    expected_revision: int = Field(ge=1)


class MemoryVault:
    """Unsaved reviews live in memory only, bounded by size, age and count."""
    def __init__(self, ttl=3600, capacity=32, max_bytes=32*1024*1024):
        self.ttl, self.capacity, self.max_bytes = ttl, capacity, max_bytes
        self.items = {}; self.lock = threading.Lock()

    def put(self, value):
        raw = canonical(value)
        size = len(raw.encode('utf-8'))
        if size > self.max_bytes: raise ValueError('review_too_large')
        with self.lock:
            self._prune()
            while self.items and (len(self.items) >= self.capacity or sum(v[2] for v in self.items.values())+size > self.max_bytes):
                self.items.pop(next(iter(self.items)))
            key = str(uuid4()); self.items[key] = (time.monotonic()+self.ttl, raw, size)
            return key

    def _prune(self):
        for key in list(self.items):
            if self.items[key][0] <= time.monotonic(): self.items.pop(key)

    def get(self, key):
        with self.lock:
            self._prune()
            if key not in self.items: raise Expired('review_session_expired')
            return json.loads(self.items[key][1])


class Store:
    def __init__(self, folder):
        self.folder = Path(folder).resolve(); self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder/'incelemeler.sqlite3'
        self.lock = threading.RLock()
        with self.connection() as db:
            if db.execute('PRAGMA user_version').fetchone()[0] not in (0,1):
                raise ValueError('storage_version_unsupported')
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript('''
                CREATE TABLE IF NOT EXISTS cases (
                    id TEXT PRIMARY KEY, session_id TEXT UNIQUE NOT NULL,
                    title TEXT NOT NULL, status TEXT NOT NULL, notes TEXT NOT NULL,
                    actor TEXT NOT NULL, revision INTEGER NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                    snapshot TEXT NOT NULL, snapshot_sha256 TEXT NOT NULL,
                    origin TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS events (
                    case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                    revision INTEGER NOT NULL, kind TEXT NOT NULL, actor TEXT NOT NULL,
                    at TEXT NOT NULL, details TEXT NOT NULL,
                    PRIMARY KEY(case_id, revision));
                PRAGMA user_version=1;
            ''')

    @contextmanager
    def connection(self):
        with self.lock:
            db = sqlite3.connect(self.path, timeout=15)
            db.row_factory = sqlite3.Row
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('PRAGMA secure_delete=ON')
            try:
                with db: yield db
            finally: db.close()

    def save(self, session_id, snapshot, title, actor='Yerel kullanıcı'):
        from .validation import validate_snapshot
        validate_snapshot(snapshot)
        stamp = now(); identity = str(uuid4()); raw = canonical(snapshot)
        with self.connection() as db:
            db.execute('BEGIN IMMEDIATE')
            existing = db.execute('SELECT id FROM cases WHERE session_id=?', (session_id,)).fetchone()
            if existing: return self.get(existing['id']), False
            db.execute('INSERT INTO cases VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                (identity,session_id,title,'open','',actor,1,stamp,stamp,raw,digest(snapshot),'local'))
            self._event(db,identity,1,'saved',actor,stamp,{'status':'open'})
        return self.get(identity), True

    @staticmethod
    def _event(db, identity, revision, kind, actor, stamp, details):
        db.execute('INSERT INTO events VALUES (?,?,?,?,?,?)',(identity,revision,kind,actor,stamp,canonical(details)))

    @staticmethod
    def metadata(row):
        return {k:row[k] for k in ('id','title','status','notes','actor','revision','created_at','updated_at','snapshot_sha256','origin')}

    def list(self, query='', status=None, limit=50, offset=0):
        # LIKE wildcard escaping keeps an entered % or _ a literal search term.
        escaped = query.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')
        condition = "WHERE (title LIKE ? ESCAPE '\\' OR notes LIKE ? ESCAPE '\\')"
        args = [f'%{escaped}%',f'%{escaped}%']
        if status: condition += ' AND status=?'; args.append(status)
        with self.connection() as db:
            total = db.execute('SELECT count(*) FROM cases '+condition,args).fetchone()[0]
            rows = db.execute('SELECT '+META_COLUMNS+' FROM cases '+condition+' ORDER BY updated_at DESC,id LIMIT ? OFFSET ?',[*args,limit,offset]).fetchall()
            counts = dict(db.execute('SELECT status,count(*) FROM cases GROUP BY status').fetchall())
        return {'items':[self.metadata(r) for r in rows],'total':total,'counts':{s:counts.get(s,0) for s in STATUSES}}

    def get(self, identity):
        with self.connection() as db:
            row = db.execute('SELECT * FROM cases WHERE id=?',(identity,)).fetchone()
            if not row: raise NotFound('case_not_found')
            events = db.execute('SELECT * FROM events WHERE case_id=? ORDER BY revision',(identity,)).fetchall()
        try:
            snapshot=json.loads(row['snapshot'])
            if digest(snapshot)!=row['snapshot_sha256']: raise ValueError('saved_snapshot_changed')
            from .validation import validate_snapshot
            validate_snapshot(snapshot)
            if len(events)!=row['revision']: raise ValueError('saved_history_changed')
            history=[]
            for revision,event in enumerate(events,1):
                if (event['revision']!=revision or event['kind'] not in ('saved','updated','restored')
                        or not isinstance(event['actor'],str) or len(event['actor'])>120):
                    raise ValueError('saved_history_changed')
                datetime.fromisoformat(event['at'])
                details=json.loads(event['details'])
                if type(details) is not dict or len(event['details'])>20000:
                    raise ValueError('saved_history_changed')
                history.append({'revision':event['revision'],'kind':event['kind'],'actor':event['actor'],
                                'at':event['at'],'details':details})
        except (ValueError,TypeError,KeyError,RecursionError) as exc: raise CorruptRecord('saved_record_changed') from exc
        return {**self.metadata(row),'snapshot':snapshot,'history':history}

    def update(self, identity, change: CaseUpdate):
        stamp=now()
        with self.connection() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM cases WHERE id=?',(identity,)).fetchone()
            if not row: raise NotFound('case_not_found')
            if row['revision']!=change.expected_revision: raise Conflict('revision_changed')
            revision=row['revision']+1
            db.execute('UPDATE cases SET title=?,status=?,notes=?,actor=?,revision=?,updated_at=? WHERE id=?',
                (change.title,change.status,change.notes,change.actor or 'Yerel kullanıcı',revision,stamp,identity))
            self._event(db,identity,revision,'updated',change.actor or 'Yerel kullanıcı',stamp,
                {'status':change.status,'title':change.title,'notes':change.notes})
        return self.get(identity)

    def delete(self, identity, expected_revision):
        with self.connection() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT revision FROM cases WHERE id=?',(identity,)).fetchone()
            if not row: raise NotFound('case_not_found')
            if row['revision']!=expected_revision: raise Conflict('revision_changed')
            db.execute('DELETE FROM cases WHERE id=?',(identity,))

    def backup(self):
        # One read transaction: a backup cannot mix notes from different revisions.
        with self.connection() as db:
            db.execute('BEGIN')
            rows=db.execute('SELECT * FROM cases ORDER BY id').fetchall()
            cases=[]
            for row in rows:
                events=db.execute('SELECT * FROM events WHERE case_id=? ORDER BY revision',(row['id'],)).fetchall()
                cases.append({'case':dict(row),'events':[dict(e) for e in events]})
        data={'kind':'procurement_local_backup','version':1,'created_at':now(),'cases':cases}
        raw=canonical(data).encode('utf-8')
        if len(raw)>MAX_BACKUP_EXPANDED: raise ValueError('backup_too_large')
        packed=gzip.compress(raw,mtime=0)
        if len(packed)>MAX_BACKUP_BYTES: raise ValueError('backup_too_large')
        return packed

    def preview_restore(self, raw):
        data=validate_backup(raw)
        # Match the same two unique keys used by restore, across the full store.
        with self.connection() as db:
            rows=db.execute('SELECT id,session_id,title,actor,snapshot_sha256,revision,notes,status FROM cases').fetchall()
        existing={row['id']:row for row in rows}
        sessions={row['session_id']:row for row in rows}
        new=[]; same=[]; conflicts=[]
        for item in data['cases']:
            c=item['case']; old=existing.get(c['id'])
            if old is None and c['session_id'] in sessions:
                conflicts.append(c['id']); continue
            if not old: new.append(c['id'])
            elif all(old[k]==c[k] for k in ('session_id','snapshot_sha256','revision','notes','status','title','actor')): same.append(c['id'])
            else: conflicts.append(c['id'])
        return {'data':data,'summary':{'new':len(new),'existing':len(same),'conflicts':len(conflicts),'total':len(data['cases'])}}

    def restore(self, data):
        # Validate again; never accept a client-edited preview as a restore plan.
        data=validate_backup(gzip.compress(canonical(data).encode('utf-8'),mtime=0))
        added=skipped=0
        with self.connection() as db:
            db.execute('BEGIN IMMEDIATE')
            for item in data['cases']:
                row=deepcopy(item['case'])
                if db.execute('SELECT 1 FROM cases WHERE id=? OR session_id=?',(row['id'],row['session_id'])).fetchone():
                    skipped+=1; continue
                row['origin']='backup'; row['revision']+=1; row['updated_at']=now()
                columns=('id','session_id','title','status','notes','actor','revision','created_at','updated_at','snapshot','snapshot_sha256','origin')
                db.execute('INSERT INTO cases VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',[row[k] for k in columns])
                for event in item['events']:
                    db.execute('INSERT INTO events VALUES (?,?,?,?,?,?)',[event[k] for k in ('case_id','revision','kind','actor','at','details')])
                self._event(db,row['id'],row['revision'],'restored','Yerel kullanıcı',row['updated_at'],{'overwritten':False})
                added+=1
        return {'added':added,'skipped':skipped,'overwritten':0}


def validate_backup(raw):
    if not raw or len(raw)>MAX_BACKUP_BYTES: raise ValueError('backup_size')
    try:
        with gzip.GzipFile(fileobj=BytesIO(raw)) as archive: expanded=archive.read(MAX_BACKUP_EXPANDED+1)
        if len(expanded)>MAX_BACKUP_EXPANDED: raise ValueError('backup_expanded_size')
        def unique(pairs):
            obj={}
            for key,value in pairs:
                if key in obj: raise ValueError('duplicate_key')
                obj[key]=value
            return obj
        data=json.loads(expanded.decode('utf-8'),object_pairs_hook=unique,parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite')))
        if type(data) is not dict or data.get('kind')!='procurement_local_backup' or type(data.get('version')) is not int or data.get('version')!=1 or type(data.get('cases')) is not list or len(data['cases'])>10000:
            raise ValueError('backup_format')
        seen=set(); sessions=set()
        from .validation import validate_snapshot
        from .history import is_historical, validate_historical_batch
        from procurement_legal.corpus import Corpus
        corpus=None; historical=[]
        for item in data['cases']:
            row=item['case']; events=item['events']; UUID(row['id']); UUID(row['session_id'])
            if row['id'] in seen or row['session_id'] in sessions: raise ValueError('duplicate_case')
            seen.add(row['id']); sessions.add(row['session_id'])
            CaseUpdate(title=row['title'],status=row['status'],notes=row['notes'],actor=row['actor'],expected_revision=row['revision'])
            snapshot=json.loads(row['snapshot'])
            result=snapshot['result']
            if is_historical(result):
                historical.append(snapshot)
            else:
                if corpus is None: corpus=Corpus()
                validate_snapshot(snapshot,corpus)
            validate_saved_result(result, modules_verified=True)
            if (digest(snapshot)!=row['snapshot_sha256'] or result.get('legal_validation') is not False
                    or result.get('semantic_validation') is not False or result.get('confirmed_violation_count') is not None
                    or result['explanation'].get('generation_method')!='bounded_evidence'
                    or result['explanation'].get('legal_validation') is not False or result['explanation'].get('semantic_validation') is not False):
                raise ValueError('backup_snapshot')
            for key in ('created_at','updated_at'): datetime.fromisoformat(row[key])
            if not isinstance(events,list) or len(events)!=row['revision'] or len(events)>10000: raise ValueError('backup_history')
            for n,event in enumerate(events,1):
                if event['case_id']!=row['id'] or event['revision']!=n or event['kind'] not in ('saved','updated','restored'): raise ValueError('backup_event')
                if not isinstance(event['actor'],str) or len(event['actor'])>120: raise ValueError('backup_actor')
                datetime.fromisoformat(event['at']); details=json.loads(event['details'])
                if type(details) is not dict or len(event['details'])>20000: raise ValueError('backup_details')
        validate_historical_batch(historical)
        return data
    except (OSError, EOFError, zlib.error, AttributeError, KeyError, TypeError, UnicodeError, ValueError, RecursionError) as exc:
        raise ValueError('invalid_backup') from exc


def validate_saved_result(result, *, modules_verified=False):
    """Reject unreadable archive structures; this is not legal/semantic validation."""
    if not modules_verified and 'legal_reasoning' in result:
        from .batching import validate_dossier
        validate_dossier(result['legal_reasoning'],result)
    if not modules_verified and 'tender_review' in result:
        from .batching import validate_review
        validate_review('tender',result['tender_review'],result['analysis_sha256'],result['context'])
    if not modules_verified and 'contract_review' in result:
        from .batching import validate_review
        validate_review('contract',result['contract_review'],result['analysis_sha256'],result['context'])
    if not modules_verified and 'payment_review' in result:
        from .batching import validate_review
        validate_review('payment',result['payment_review'],result['analysis_sha256'],result['context'])
    if not modules_verified and 'budget_review' in result:
        from procurement_budget.runtime import validate_review as validate_budget
        validate_budget(result['budget_review'],result['analysis_sha256'],result['context'])
    if not modules_verified and 'model_rationales' in result:
        from procurement_reasoning.drafts import validate_bundle
        validate_bundle(result['model_rationales'], result)
    if not modules_verified and 'rag_rationales' in result:
        from procurement_rag.policy import validate_bundle as validate_rag
        validate_rag(result['rag_rationales'], result)
    if 'process_review' in result:
        if result['process_review'].get('analysis_sha256')!=result['analysis_sha256']:
            raise ValueError('process_analysis_identity')
        if not modules_verified:
            from procurement_process.core import current_input,validate_review as validate_process
            validate_process(result['process_review'],current_input(result),result['analysis_sha256'])
    if not modules_verified and 'process_rag_rationales' in result:
        from procurement_rag.process_rationales import validate_bundle as validate_process_rag
        validate_process_rag(result['process_rag_rationales'],result)
    def string(value):
        if not isinstance(value,str) or len(value)>20000: raise ValueError('backup_text')
    for key in ('analysis_sha256','engine_sha256'):
        value=result[key]
        if not isinstance(value,str) or len(value)!=64 or any(c not in '0123456789abcdef' for c in value): raise ValueError('backup_identity')
    string(result['source_verification']['registry_sha256'])
    string(result['context']['audit_date']); string(result['context']['data_origin'])
    collections={}
    for key,fields in (('facts',('id','label','value')),('sources',('id','law','article','url')),('findings',('id','title','observation'))):
        rows=result[key]
        if not isinstance(rows,list) or len(rows)>5000: raise ValueError('backup_collection')
        mapped={}
        for row in rows:
            for field in fields: string(row[field])
            if row['id'] in mapped: raise ValueError('backup_duplicate_id')
            mapped[row['id']]=row
        collections[key]=mapped
    def references(values,key):
        if not isinstance(values,list) or any(not isinstance(v,str) or v not in collections[key] for v in values): raise ValueError('backup_reference')
    for finding in result['findings']:
        if finding['status'] not in ('review_candidate','insufficient_evidence'): raise ValueError('backup_finding_status')
        references(finding['fact_ids'],'facts')
        if not isinstance(finding['legal_references'],list): raise ValueError('backup_legal_references')
        for ref in finding['legal_references']:
            references([ref['source_id']],'sources')
            string(ref['applicability']['eligibility']); string(ref['applicability']['temporal_status'])
    claims=result['explanation']['claims']
    if not isinstance(claims,list) or len(claims)>len(result['findings']): raise ValueError('backup_claims')
    for claim in claims:
        references([claim['finding_id']],'findings'); references(claim['fact_ids'],'facts'); references(claim['source_ids'],'sources'); string(claim['statement'])
