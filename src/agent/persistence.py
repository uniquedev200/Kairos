"""Supabase Postgres checkpointer factory (with MemorySaver fallback) and idempotency ledger."""

from __future__ import annotations

import atexit
import threading
from typing import Any, Optional

from langgraph.checkpoint.memory import MemorySaver

from src import config

_CHECKPOINTER_LOCK = threading.Lock()
_CACHED_POOL: Any = None
_CACHED_SAVER: Any = None
_CACHED_BACKEND: str = "memory"
_DEMO_MEMORY_SAVER: MemorySaver = MemorySaver()


def _close_cached_pool() -> None:
    global _CACHED_POOL
    if _CACHED_POOL is not None:
        try:
            _CACHED_POOL.close()
        except Exception:
            pass
        _CACHED_POOL = None


atexit.register(_close_cached_pool)


def sync_turn_to_postgres_async(
    thread_id: str,
    mode: str,
    user_preview: str,
    reply_preview: str,
    step_count: int,
    db_url: Optional[str] = None,
) -> None:
    """Persist end-of-turn summary checkpoint to Supabase Postgres asynchronously (non-blocking)."""
    resolved_url = db_url if db_url is not None else config.get_session_value("supabase_db_url", config.SUPABASE_DB_URL)
    if not (resolved_url and str(resolved_url).strip()):
        return

    def _bg() -> None:
        try:
            import psycopg

            with psycopg.connect(
                str(resolved_url).strip(),
                autocommit=True,
                prepare_threshold=None,
                connect_timeout=5,
            ) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        CREATE TABLE IF NOT EXISTS kairos_turn_checkpoints (
                            id BIGSERIAL PRIMARY KEY,
                            thread_id TEXT NOT NULL,
                            mode TEXT NOT NULL,
                            user_preview TEXT,
                            reply_preview TEXT,
                            step_count INT DEFAULT 0,
                            created_at TIMESTAMPTZ DEFAULT NOW()
                        );
                        """
                    )
                    cur.execute(
                        """
                        INSERT INTO kairos_turn_checkpoints (thread_id, mode, user_preview, reply_preview, step_count)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (thread_id, mode, user_preview[:240], reply_preview[:400], step_count),
                    )
        except Exception:
            pass

    threading.Thread(target=_bg, daemon=True).start()


def get_checkpointer(db_url: Optional[str] = None, force_refresh: bool = False) -> tuple[Any, str]:
    """Return (checkpointer, backend_label).

    Demo mode uses a shared in-memory MemorySaver during supersteps (with end-of-turn
    Postgres sync when SUPABASE_DB_URL is set) so runs stay instant and reset cleanly.
    Live mode uses Supabase PostgresSaver with automatic MemorySaver fallback.
    """
    global _CACHED_POOL, _CACHED_SAVER, _CACHED_BACKEND, _DEMO_MEMORY_SAVER

    resolved_url = db_url if db_url is not None else config.get_session_value("supabase_db_url", config.SUPABASE_DB_URL)

    if db_url is None and config.get_agent_mode() == "demo":
        with _CHECKPOINTER_LOCK:
            if force_refresh:
                _DEMO_MEMORY_SAVER = MemorySaver()
            label = "memory + supabase_sync" if (resolved_url and str(resolved_url).strip()) else "memory (demo)"
            return _DEMO_MEMORY_SAVER, label

    with _CHECKPOINTER_LOCK:
        if _CACHED_SAVER is not None and not force_refresh:
            return _CACHED_SAVER, _CACHED_BACKEND

        if resolved_url and str(resolved_url).strip():
            try:
                from langgraph.checkpoint.postgres import PostgresSaver
                from psycopg_pool import ConnectionPool

                if _CACHED_POOL is not None:
                    try:
                        _CACHED_POOL.close()
                    except Exception:
                        pass

                pool = ConnectionPool(
                    conninfo=str(resolved_url).strip(),
                    min_size=1,
                    max_size=5,
                    open=True,
                    kwargs={
                        "autocommit": True,
                        "prepare_threshold": None,
                        "connect_timeout": 5,
                    },
                )
                saver = PostgresSaver(pool)
                saver.setup()
                _CACHED_POOL = pool
                _CACHED_SAVER = saver
                _CACHED_BACKEND = "supabase_postgres"
                return _CACHED_SAVER, _CACHED_BACKEND
            except Exception as exc:
                _CACHED_SAVER = MemorySaver()
                _CACHED_BACKEND = f"memory_fallback ({type(exc).__name__})"
                return _CACHED_SAVER, _CACHED_BACKEND

        _CACHED_SAVER = MemorySaver()
        _CACHED_BACKEND = "memory"
        return _CACHED_SAVER, _CACHED_BACKEND


class PostgresIdempotencyLedger:
    """Tracks processed email IDs in Supabase Postgres (with automatic in-memory fallback)."""

    TABLE_SQL = """
    CREATE TABLE IF NOT EXISTS agent_idempotency_ledger (
        email_id TEXT PRIMARY KEY,
        thread_id TEXT,
        status TEXT NOT NULL,
        summary TEXT,
        created_at TIMESTAMPTZ DEFAULT NOW()
    );
    """

    def __init__(self, db_url: Optional[str] = None) -> None:
        self.db_url = db_url if db_url is not None else config.get_session_value("supabase_db_url", config.SUPABASE_DB_URL)
        self._memory_store: dict[str, dict[str, Any]] = {}
        self.backend = "memory"
        self._init_table()

    def _connect(self):
        import psycopg

        return psycopg.connect(
            str(self.db_url).strip(),
            autocommit=True,
            prepare_threshold=None,
            connect_timeout=5,
        )

    def _init_table(self) -> None:
        if not (self.db_url and str(self.db_url).strip()):
            return
        if config.get_agent_mode() == "demo":
            # Demo mode uses in-memory mirror during reads and syncs asynchronously on writes
            self.backend = "memory + supabase_sync"
            return
        try:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(self.TABLE_SQL)
                    cur.execute(
                        "SELECT email_id, thread_id, status, summary, created_at "
                        "FROM agent_idempotency_ledger ORDER BY created_at DESC LIMIT 100"
                    )
                    for r in cur.fetchall():
                        self._memory_store[r[0]] = {
                            "email_id": r[0],
                            "thread_id": r[1],
                            "status": r[2],
                            "summary": r[3],
                            "created_at": str(r[4]),
                        }
            self.backend = "supabase_postgres"
        except Exception:
            self.backend = "memory"

    def is_processed(self, email_id: str) -> bool:
        """Return True if email_id has already been triaged (fast O(1) memory lookup)."""
        return email_id in self._memory_store

    def mark_processed(
        self,
        email_id: str,
        thread_id: str = "",
        status: str = "triaged",
        summary: str = "",
    ) -> None:
        """Record email_id in memory mirror and sync to Postgres when in Live mode."""
        self._memory_store[email_id] = {
            "email_id": email_id,
            "thread_id": thread_id,
            "status": status,
            "summary": summary,
        }
        if self.backend in ("supabase_postgres", "memory + supabase_sync"):
            def _bg_write():
                try:
                    with self._connect() as conn:
                        with conn.cursor() as cur:
                            cur.execute(self.TABLE_SQL)
                            cur.execute(
                                """
                                INSERT INTO agent_idempotency_ledger (email_id, thread_id, status, summary)
                                VALUES (%s, %s, %s, %s)
                                ON CONFLICT (email_id) DO UPDATE
                                SET status = EXCLUDED.status, summary = EXCLUDED.summary
                                """,
                                (email_id, thread_id, status, summary),
                            )
                except Exception:
                    pass

            threading.Thread(target=_bg_write, daemon=True).start()

    def list_processed(self) -> list[dict[str, Any]]:
        """List all recorded ledger entries instantly from memory mirror without blocking /api/state."""
        return list(self._memory_store.values())

    def clear(self) -> None:
        """Clear ledger entries (async DB cleanup when Postgres sync is enabled)."""
        self._memory_store.clear()
        if self.backend in ("supabase_postgres", "memory + supabase_sync"):
            def _bg_clear() -> None:
                try:
                    with self._connect() as conn:
                        with conn.cursor() as cur:
                            cur.execute("DELETE FROM agent_idempotency_ledger")
                except Exception:
                    pass

            threading.Thread(target=_bg_clear, daemon=True).start()
