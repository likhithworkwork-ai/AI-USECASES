# db.py
import sqlite3
import os
from typing import List, Tuple

DB_PATH = os.getenv("SQL_OPTIMIZER_DB", "queries_db.db")


def init_db(db_path: str = DB_PATH):
    """Initialize SQLite DB and create table if missing."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS queries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT,
            legacy TEXT,
            analysis TEXT,
            c1 TEXT,
            c2 TEXT,
            c3 TEXT,
            best_idx INTEGER,
            best_sql TEXT,
            explanation TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def insert_candidates(
    ts: str,
    legacy: str,
    analysis: str,
    c1: str,
    c2: str,
    c3: str,
    best_idx: int,
    best_sql: str,
    explanation: str,
    db_path: str = DB_PATH,
) -> int:
    """Insert a single optimization record and return inserted row id."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO queries (ts, legacy, analysis, c1, c2, c3, best_idx, best_sql, explanation)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (ts, legacy, analysis, c1, c2, c3, best_idx, best_sql, explanation),
    )
    conn.commit()
    rowid = cur.lastrowid
    conn.close()
    return rowid


def fetch_all_queries(limit: int = 10, db_path: str = DB_PATH) -> List[Tuple]:
    """Fetch recent queries ordered by id desc (most recent first)."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, ts, legacy, analysis, c1, c2, c3, best_idx, best_sql, explanation
        FROM queries
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    )
    rows = cur.fetchall()
    conn.close()
    return rows