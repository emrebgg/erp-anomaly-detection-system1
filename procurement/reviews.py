import sqlite3
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd


def connect(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    database = sqlite3.connect(path)
    database.execute("CREATE TABLE IF NOT EXISTS reviews (case_id TEXT PRIMARY KEY, verdict TEXT NOT NULL, note TEXT NOT NULL, reviewer TEXT NOT NULL, updated_at TEXT NOT NULL)")
    return database


def save_review(path: Path, case_id, verdict, note="", reviewer=""):
    if verdict not in {"anomaly", "normal", "uncertain"}:
        raise ValueError("Bilinmeyen inceleme kararı.")
    with connect(path) as database:
        database.execute("INSERT INTO reviews VALUES (?,?,?,?,?) ON CONFLICT(case_id) DO UPDATE SET verdict=excluded.verdict,note=excluded.note,reviewer=excluded.reviewer,updated_at=excluded.updated_at",
                         (case_id, verdict, note, reviewer, datetime.now(timezone.utc).isoformat()))


def load_reviews(path: Path):
    with connect(path) as database:
        return pd.read_sql_query("SELECT * FROM reviews ORDER BY updated_at DESC", database)
