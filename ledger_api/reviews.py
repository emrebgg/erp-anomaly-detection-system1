"""Reviewer verdicts for ledger entries, kept in a small local SQLite file."""
import sqlite3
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
    return database


def save(path: Path, dataset: str, entry_id: str, verdict: str, note: str = '', reviewer: str = '') -> dict:
    if verdict not in VERDICTS:
        raise ValueError('Bilinmeyen inceleme kararı.')
    record = {'dataset': dataset, 'entry_id': entry_id, 'verdict': verdict, 'note': note.strip()[:2000],
              'reviewer': reviewer.strip()[:120], 'updated_at': datetime.now(timezone.utc).isoformat()}
    with closing(_connect(path)) as database, database:
        database.execute('INSERT INTO reviews VALUES (:dataset,:entry_id,:verdict,:note,:reviewer,:updated_at) '
                         'ON CONFLICT(dataset, entry_id) DO UPDATE SET verdict=excluded.verdict, note=excluded.note, '
                         'reviewer=excluded.reviewer, updated_at=excluded.updated_at', record)
    return record


def delete(path: Path, dataset: str, entry_id: str) -> None:
    with closing(_connect(path)) as database, database:
        database.execute('DELETE FROM reviews WHERE dataset=? AND entry_id=?', (dataset, entry_id))


def for_dataset(path: Path, dataset: str) -> dict[str, dict]:
    """All verdicts of one dataset, keyed by entry."""
    if not path.exists():
        return {}
    with closing(_connect(path)) as database:
        rows = database.execute('SELECT entry_id, verdict, note, reviewer, updated_at FROM reviews WHERE dataset=?',
                                (dataset,)).fetchall()
    return {entry_id: {'verdict': verdict, 'note': note, 'reviewer': reviewer, 'updated_at': updated_at}
            for entry_id, verdict, note, reviewer, updated_at in rows}
