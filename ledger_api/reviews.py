"""Reviewer verdicts for ledger entries, kept in a small local SQLite file."""
import sqlite3
import json
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

VERDICTS = ('anomaly', 'normal', 'uncertain')


def _connect(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    database = sqlite3.connect(path)
    database.execute('CREATE TABLE IF NOT EXISTS reviews (dataset TEXT NOT NULL, entry_id TEXT NOT NULL, '
                     'verdict TEXT NOT NULL, note TEXT NOT NULL, reviewer TEXT NOT NULL, updated_at TEXT NOT NULL, '
                     'PRIMARY KEY (dataset, entry_id))')
    database.execute('CREATE TABLE IF NOT EXISTS review_events (id INTEGER PRIMARY KEY AUTOINCREMENT, '
                     'dataset TEXT NOT NULL, entry_id TEXT NOT NULL, action TEXT NOT NULL, '
                     'verdict TEXT, note TEXT NOT NULL, reviewer TEXT NOT NULL, updated_at TEXT NOT NULL, previous TEXT)')
    # Preserve decisions made by earlier releases; migration never creates fabricated history.
    database.execute("INSERT INTO review_events (dataset,entry_id,action,verdict,note,reviewer,updated_at) "
                     "SELECT r.dataset,r.entry_id,'legacy_snapshot',r.verdict,r.note,r.reviewer,r.updated_at "
                     "FROM reviews r WHERE NOT EXISTS (SELECT 1 FROM review_events e "
                     "WHERE e.dataset=r.dataset AND e.entry_id=r.entry_id)")
    database.execute('CREATE INDEX IF NOT EXISTS review_event_lookup ON review_events(dataset,entry_id,id)')
    database.commit()
    return database


def save(path: Path, dataset: str, entry_id: str, verdict: str, note: str = '', reviewer: str = '') -> dict:
    if verdict not in VERDICTS:
        raise ValueError('Bilinmeyen inceleme kararı.')
    record = {'dataset': dataset, 'entry_id': entry_id, 'verdict': verdict, 'note': note.strip()[:2000],
              'reviewer': reviewer.strip()[:120], 'updated_at': datetime.now(timezone.utc).isoformat()}
    with closing(_connect(path)) as database, database:
        database.execute('BEGIN IMMEDIATE')
        previous = database.execute('SELECT verdict,note,reviewer,updated_at FROM reviews WHERE dataset=? AND entry_id=?',
                                    (dataset, entry_id)).fetchone()
        database.execute('INSERT INTO review_events (dataset,entry_id,action,verdict,note,reviewer,updated_at,previous) '
                         'VALUES (:dataset,:entry_id,:action,:verdict,:note,:reviewer,:updated_at,:previous)',
                         {**record, 'action': 'update' if previous else 'create',
                          'previous': json.dumps(dict(zip(('verdict','note','reviewer','updated_at'), previous)),
                                                 ensure_ascii=False) if previous else None})
        database.execute('INSERT INTO reviews VALUES (:dataset,:entry_id,:verdict,:note,:reviewer,:updated_at) '
                         'ON CONFLICT(dataset, entry_id) DO UPDATE SET verdict=excluded.verdict, note=excluded.note, '
                         'reviewer=excluded.reviewer, updated_at=excluded.updated_at', record)
    return record


def delete(path: Path, dataset: str, entry_id: str, reviewer: str = '') -> None:
    with closing(_connect(path)) as database, database:
        database.execute('BEGIN IMMEDIATE')
        previous = database.execute('SELECT verdict,note,reviewer,updated_at FROM reviews WHERE dataset=? AND entry_id=?',
                                    (dataset, entry_id)).fetchone()
        if previous is None:
            return
        database.execute('INSERT INTO review_events (dataset,entry_id,action,verdict,note,reviewer,updated_at,previous) '
                         'VALUES (?,?,?,?,?,?,?,?)',
                         (dataset, entry_id, 'delete', None, '', reviewer.strip()[:120], datetime.now(timezone.utc).isoformat(),
                          json.dumps(dict(zip(('verdict','note','reviewer','updated_at'), previous)), ensure_ascii=False)))
        database.execute('DELETE FROM reviews WHERE dataset=? AND entry_id=?', (dataset, entry_id))


def history(path: Path, dataset: str, entry_id: str) -> list[dict]:
    with closing(_connect(path)) as database:
        database.row_factory = sqlite3.Row
        rows = database.execute('SELECT * FROM review_events WHERE dataset=? AND entry_id=? ORDER BY id',
                                (dataset, entry_id)).fetchall()
    return [{**dict(row), 'previous': json.loads(row['previous']) if row['previous'] else None} for row in rows]


def for_dataset(path: Path, dataset: str) -> dict[str, dict]:
    """All verdicts of one dataset, keyed by entry."""
    if not path.exists():
        return {}
    with closing(_connect(path)) as database:
        rows = database.execute('SELECT entry_id, verdict, note, reviewer, updated_at FROM reviews WHERE dataset=?',
                                (dataset,)).fetchall()
    return {entry_id: {'verdict': verdict, 'note': note, 'reviewer': reviewer, 'updated_at': updated_at}
            for entry_id, verdict, note, reviewer, updated_at in rows}
