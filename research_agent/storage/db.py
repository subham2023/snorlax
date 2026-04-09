"""
SQLite database layer for research-agent.
Stores download history and search sessions.
"""

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from storage.config import Config


def _get_db_path() -> Path:
    cfg = Config()
    return cfg.db_path


def _connect() -> sqlite3.Connection:
    db_path = _get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    """Create tables if they don't exist."""
    conn = _connect()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                query TEXT NOT NULL,
                intent_json TEXT,
                result_count INTEGER DEFAULT 0,
                timestamp TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS downloads (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                doi TEXT,
                authors TEXT,
                year INTEGER,
                source TEXT,
                paper_type TEXT,
                local_path TEXT,
                download_date TEXT NOT NULL,
                relevance_score INTEGER DEFAULT 0,
                session_id TEXT,
                FOREIGN KEY (session_id) REFERENCES sessions(id)
            );
        """)
        conn.commit()
    finally:
        conn.close()


def log_session(query: str, intent: dict[str, Any], result_count: int) -> str:
    """Log a search session. Returns the generated session ID."""
    conn = _connect()
    try:
        session_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO sessions (id, query, intent_json, result_count, timestamp) VALUES (?, ?, ?, ?, ?)",
            (
                session_id,
                query,
                json.dumps(intent, ensure_ascii=False),
                result_count,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
        return session_id
    finally:
        conn.close()


def log_download(
    title: str,
    doi: str | None,
    authors: str,
    year: int | None,
    source: str,
    paper_type: str,
    local_path: str,
    relevance_score: int,
    session_id: str,
) -> str:
    """Log a downloaded paper. Returns the generated download ID."""
    conn = _connect()
    try:
        download_id = str(uuid.uuid4())
        conn.execute(
            """INSERT INTO downloads 
               (id, title, doi, authors, year, source, paper_type, local_path, 
                download_date, relevance_score, session_id) 
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                download_id,
                title,
                doi,
                authors,
                year,
                source,
                paper_type,
                local_path,
                datetime.now(timezone.utc).isoformat(),
                relevance_score,
                session_id,
            ),
        )
        conn.commit()
        return download_id
    finally:
        conn.close()


def get_history(limit: int = 20) -> list[dict[str, Any]]:
    """Return recent search sessions with download counts."""
    conn = _connect()
    try:
        rows = conn.execute(
            """SELECT s.id, s.query, s.result_count, s.timestamp,
                      COUNT(d.id) as download_count
               FROM sessions s
               LEFT JOIN downloads d ON d.session_id = s.id
               GROUP BY s.id
               ORDER BY s.timestamp DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_session(session_id: str) -> dict[str, Any] | None:
    """Retrieve a single session by ID."""
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_session_downloads(session_id: str) -> list[dict[str, Any]]:
    """Retrieve all downloads for a given session."""
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT * FROM downloads WHERE session_id = ? ORDER BY relevance_score DESC",
            (session_id,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_recent_downloads(limit: int = 20) -> list[dict[str, Any]]:
    """Return recent downloads, ordered by download date descending."""
    conn = _connect()
    try:
        rows = conn.execute(
            """SELECT id, title, doi, authors, year, source, paper_type,
                      local_path, download_date, relevance_score, session_id
               FROM downloads
               ORDER BY download_date DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def clear_db() -> None:
    """Wipe all data from both tables."""
    conn = _connect()
    try:
        conn.executescript("""
            DELETE FROM downloads;
            DELETE FROM sessions;
        """)
        conn.commit()
    finally:
        conn.close()
