from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
from uuid import uuid4


class ChatLogger:
    def __init__(self, db_path: Optional[str] = None) -> None:
        project_root = Path(__file__).resolve().parents[1]
        default_db_path = project_root / "outputs" / "conversations.db"

        self.db_path = Path(db_path) if db_path else default_db_path
        if not self.db_path.is_absolute():
            self.db_path = project_root / self.db_path

        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self._create_tables()

    def _create_tables(self) -> None:
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                project_id TEXT,
                intent TEXT,
                status TEXT,
                start_ts TEXT,
                end_ts TEXT,
                metadata TEXT
            )
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS participants (
                participant_id TEXT PRIMARY KEY,
                name TEXT,
                role TEXT,
                meta TEXT
            )
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS conversation_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                actor TEXT,
                role TEXT,
                actor_type TEXT,
                message_type TEXT,
                message TEXT,
                metadata TEXT,
                created_at TEXT,
                FOREIGN KEY(session_id) REFERENCES sessions(session_id)
            )
            """
        )
        self.conn.commit()

    def close(self) -> None:
        try:
            self.conn.commit()
            self.conn.close()
        except Exception:
            pass

    def log_session(
        self,
        session_id: Optional[str] = None,
        *,
        project_id: Optional[str] = None,
        intent: Optional[str] = None,
        status: str = "running",
        start_ts: Optional[str] = None,
        end_ts: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        session_id = session_id or str(uuid4())
        now = start_ts or datetime.utcnow().isoformat()
        self.conn.execute(
            """
            INSERT INTO sessions (session_id, project_id, intent, status, start_ts, end_ts, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                project_id=excluded.project_id,
                intent=excluded.intent,
                status=excluded.status,
                start_ts=excluded.start_ts,
                end_ts=excluded.end_ts,
                metadata=excluded.metadata
            """,
            (
                session_id,
                project_id,
                intent,
                status,
                now,
                end_ts,
                json.dumps(metadata or {}),
            ),
        )
        self.conn.commit()
        return session_id

    def update_session_status(self, session_id: str, status: str, end_ts: Optional[str] = None) -> None:
        now = end_ts or datetime.utcnow().isoformat()
        self.conn.execute(
            """
            UPDATE sessions
            SET status = ?, end_ts = ?, metadata = metadata
            WHERE session_id = ?
            """,
            (status, now, session_id),
        )
        self.conn.commit()

    def log_participant(
        self,
        participant_id: str,
        name: Optional[str] = None,
        role: Optional[str] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO participants (participant_id, name, role, meta)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(participant_id) DO UPDATE SET
                name = excluded.name,
                role = excluded.role,
                meta = excluded.meta
            """,
            (participant_id, name or "", role or "", json.dumps(meta or {})),
        )
        self.conn.commit()

    def log_chat(
        self,
        session_id: str,
        actor: str,
        role: str,
        actor_type: str,
        message_type: str,
        message: str,
        metadata: Optional[Dict[str, Any]] = None,
        created_at: Optional[str] = None,
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO conversation_logs
            (session_id, actor, role, actor_type, message_type, message, metadata, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                actor,
                role,
                actor_type,
                message_type,
                message,
                json.dumps(metadata or {}),
                created_at or datetime.utcnow().isoformat(),
            ),
        )
        self.conn.commit()

    def query_conversations(self, session_id: Optional[str] = None) -> list[sqlite3.Row]:
        if session_id:
            cursor = self.conn.execute(
                "SELECT * FROM conversation_logs WHERE session_id = ? ORDER BY id",
                (session_id,),
            )
        else:
            cursor = self.conn.execute("SELECT * FROM conversation_logs ORDER BY id")
        return cursor.fetchall()
