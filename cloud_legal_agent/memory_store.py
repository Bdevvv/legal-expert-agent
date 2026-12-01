"""
memory_store.py
Persistent, Zero-Cost SQLite Memory & Context Engine for Legal Advisor Bot.
Features:
  - Thread-level state persistence across restarts (SQLite WAL mode)
  - Chronological multi-turn dialogue memory for Discord subthreads
  - Extracted case facts ledger (Headcount, Tenure, Location, Covenants)
  - Zero external cloud/vector DB dependencies (100% private, sub-millisecond)
"""

import json
import logging
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from config import MEMORY_DB_PATH

logger = logging.getLogger("legal_bot.memory")

_db_lock = threading.Lock()
_initialized_paths = set()


def _get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    target_path = Path(db_path or MEMORY_DB_PATH).resolve()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target_path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_memory_db(db_path: Optional[Path] = None) -> None:
    """Initializes the SQLite memory tables."""
    global _initialized_paths
    target_path = str(Path(db_path or MEMORY_DB_PATH).resolve())
    with _db_lock:
        conn = _get_connection(db_path)
        try:
            with conn:
                conn.execute("""
                CREATE TABLE IF NOT EXISTS thread_sessions (
                    thread_id TEXT PRIMARY KEY,
                    parent_channel_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    initial_query TEXT NOT NULL,
                    initial_verdict TEXT,
                    initial_status TEXT,
                    suggested_template TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """)
                conn.execute("""
                CREATE TABLE IF NOT EXISTS thread_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    thread_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    verdict_status TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (thread_id) REFERENCES thread_sessions(thread_id) ON DELETE CASCADE
                );
                """)
                conn.execute("""
                CREATE TABLE IF NOT EXISTS case_facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    thread_id TEXT NOT NULL,
                    fact_key TEXT NOT NULL,
                    fact_value TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(thread_id, fact_key),
                    FOREIGN KEY (thread_id) REFERENCES thread_sessions(thread_id) ON DELETE CASCADE
                );
                """)
                conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_thread ON thread_messages(thread_id, id);")
                conn.execute("CREATE INDEX IF NOT EXISTS idx_facts_thread ON case_facts(thread_id);")
            _initialized_paths.add(target_path)
            logger.info("Initialized Legal Memory SQLite Store successfully.")
        finally:
            conn.close()


def ensure_initialized(db_path: Optional[Path] = None) -> None:
    target_path = str(Path(db_path or MEMORY_DB_PATH).resolve())
    if target_path not in _initialized_paths:
        init_memory_db(db_path)


def register_thread_session(
    thread_id: str,
    user_id: str,
    parent_channel_id: str,
    title: str,
    initial_query: str,
    initial_opinion: Dict[str, Any],
    db_path: Optional[Path] = None
) -> bool:
    """Registers an initial legal advisory opinion to a newly created Discord subthread."""
    ensure_initialized(db_path)
    now_iso = datetime.now(timezone.utc).isoformat()
    with _db_lock:
        conn = _get_connection(db_path)
        try:
            with conn:
                conn.execute("""
                INSERT INTO thread_sessions (
                    thread_id, parent_channel_id, user_id, title,
                    initial_query, initial_verdict, initial_status,
                    suggested_template, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(thread_id) DO UPDATE SET
                    title=excluded.title,
                    updated_at=excluded.updated_at;
                """, (
                    str(thread_id),
                    str(parent_channel_id),
                    str(user_id),
                    str(title)[:100],
                    str(initial_query),
                    str(initial_opinion.get("pre_action_verdict", "N/A")),
                    str(initial_opinion.get("conclusion_status", "N/A")),
                    str(initial_opinion.get("suggested_template", "")),
                    now_iso,
                    now_iso
                ))

                # Also insert initial turn into thread_messages
                conn.execute("""
                INSERT INTO thread_messages (thread_id, role, content, verdict_status, created_at)
                VALUES (?, ?, ?, ?, ?);
                """, (
                    str(thread_id),
                    "user",
                    str(initial_query),
                    None,
                    now_iso
                ))
                conn.execute("""
                INSERT INTO thread_messages (thread_id, role, content, verdict_status, created_at)
                VALUES (?, ?, ?, ?, ?);
                """, (
                    str(thread_id),
                    "assistant",
                    str(initial_opinion.get("summary", "")),
                    str(initial_opinion.get("pre_action_verdict", "")),
                    now_iso
                ))
            return True
        except Exception as e:
            logger.error(f"Error registering thread session {thread_id}: {e}")
            return False
        finally:
            conn.close()


def is_tracked_thread(thread_id: str, db_path: Optional[Path] = None) -> bool:
    """Checks whether an incoming Discord channel/thread ID is registered as an active case."""
    ensure_initialized(db_path)
    with _db_lock:
        conn = _get_connection(db_path)
        try:
            cur = conn.execute("SELECT 1 FROM thread_sessions WHERE thread_id = ? LIMIT 1;", (str(thread_id),))
            return cur.fetchone() is not None
        finally:
            conn.close()


def add_thread_turn(
    thread_id: str,
    role: str,
    content: str,
    verdict_status: Optional[str] = None,
    db_path: Optional[Path] = None
) -> bool:
    """Appends a user or assistant dialogue turn to the thread memory."""
    ensure_initialized(db_path)
    now_iso = datetime.now(timezone.utc).isoformat()
    with _db_lock:
        conn = _get_connection(db_path)
        try:
            with conn:
                conn.execute("""
                INSERT INTO thread_messages (thread_id, role, content, verdict_status, created_at)
                VALUES (?, ?, ?, ?, ?);
                """, (str(thread_id), role, content, verdict_status, now_iso))
                conn.execute("""
                UPDATE thread_sessions SET updated_at = ? WHERE thread_id = ?;
                """, (now_iso, str(thread_id)))
            return True
        except Exception as e:
            logger.error(f"Error appending turn to thread {thread_id}: {e}")
            return False
        finally:
            conn.close()


def record_case_fact(
    thread_id: str,
    fact_key: str,
    fact_value: str,
    db_path: Optional[Path] = None
) -> bool:
    """Records an operational fact disclosed during conversation."""
    ensure_initialized(db_path)
    now_iso = datetime.now(timezone.utc).isoformat()
    with _db_lock:
        conn = _get_connection(db_path)
        try:
            with conn:
                conn.execute("""
                INSERT INTO case_facts (thread_id, fact_key, fact_value, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(thread_id, fact_key) DO UPDATE SET
                    fact_value = excluded.fact_value,
                    updated_at = excluded.updated_at;
                """, (str(thread_id), str(fact_key).strip().lower(), str(fact_value).strip(), now_iso))
            return True
        except Exception as e:
            logger.error(f"Error recording case fact for thread {thread_id}: {e}")
            return False
        finally:
            conn.close()


def get_thread_context(
    thread_id: str,
    max_turns: int = 6,
    db_path: Optional[Path] = None
) -> Optional[Dict[str, Any]]:
    """
    Retrieves the complete legal case context for a thread:
    Returns {
        'session': {title, initial_query, initial_verdict, initial_status, suggested_template},
        'facts': {key: value, ...},
        'history': [{'role': 'user'|'assistant', 'content': '...', 'verdict': '...'}, ...]
    }
    """
    ensure_initialized(db_path)
    with _db_lock:
        conn = _get_connection(db_path)
        try:
            # 1. Fetch Session
            cur = conn.execute("SELECT * FROM thread_sessions WHERE thread_id = ?;", (str(thread_id),))
            session_row = cur.fetchone()
            if not session_row:
                return None

            session = dict(session_row)

            # 2. Fetch Facts
            cur = conn.execute("SELECT fact_key, fact_value FROM case_facts WHERE thread_id = ?;", (str(thread_id),))
            facts = {r["fact_key"]: r["fact_value"] for r in cur.fetchall()}

            # 3. Fetch Recent Dialogue Turns
            cur = conn.execute("""
            SELECT role, content, verdict_status, created_at
            FROM thread_messages
            WHERE thread_id = ?
            ORDER BY id DESC
            LIMIT ?;
            """, (str(thread_id), max_turns))
            history = [dict(r) for r in reversed(cur.fetchall())]

            return {
                "session": session,
                "facts": facts,
                "history": history
            }
        finally:
            conn.close()
