"""Supabase Postgres post-END async sync queue + instant MemorySaver checkpointer & ledger."""

from __future__ import annotations

import atexit
import json
import queue
import threading
import time
from datetime import datetime
from typing import Any, Optional

from langgraph.checkpoint.memory import MemorySaver

from src import config

_CHECKPOINTER_LOCK = threading.Lock()
_DEMO_MEMORY_SAVER: MemorySaver = MemorySaver()
_LIVE_MEMORY_SAVER: MemorySaver = MemorySaver()

# Separate isolated stores: ephemeral demo ledger vs persistent live ledger (~/.config/kairos + Postgres)
_LEDGER_LOCK = threading.RLock()
_DEMO_LEDGER_STORE: dict[str, dict[str, Any]] = {}
_LIVE_LEDGER_STORE: dict[str, dict[str, Any]] = {}
_LEDGER_HYDRATED_URL: Optional[str] = None
_PRIVATE_LIVE_LEDGER_FILE = (
    __import__("pathlib").Path.home() / ".config" / "kairos" / "live_ledger.json"
)
_PRIVATE_DEMO_LEDGER_FILE = (
    __import__("pathlib").Path.home() / ".config" / "kairos" / "demo_ledger.json"
)
_LIVE_FILE_LOADED: bool = False
_DEMO_FILE_LOADED: bool = False
_DEMO_FIXTURE_EMAIL_IDS: set[str] = {"email_001", "email_002", "email_003", "email_004"}
_DEMO_FIXTURE_SENDERS: tuple[str, ...] = (
    "alex.investor@venture.com",
    "sarah.lead@agentware.ai",
    "security-notice@verify-update.net",
)


def _is_seeded_demo_record(email_id: str, summary: str = "") -> bool:
    if email_id in _DEMO_FIXTURE_EMAIL_IDS:
        return True
    low = str(summary or "").lower()
    return any(s in low for s in _DEMO_FIXTURE_SENDERS)


def _load_ledger_file(mode: str = "live", ledger_file: Optional[Any] = None) -> None:
    global _LIVE_FILE_LOADED, _DEMO_FILE_LOADED
    from pathlib import Path

    is_live = mode == "live"
    if ledger_file is None and config._running_under_pytest():
        if is_live:
            _LIVE_FILE_LOADED = True
        else:
            _DEMO_FILE_LOADED = True
        return
    default_file = _PRIVATE_LIVE_LEDGER_FILE if is_live else _PRIVATE_DEMO_LEDGER_FILE
    target = Path(ledger_file) if ledger_file else default_file
    already_loaded = _LIVE_FILE_LOADED if is_live else _DEMO_FILE_LOADED
    if already_loaded and ledger_file is None:
        return
    if is_live:
        _LIVE_FILE_LOADED = True
    else:
        _DEMO_FILE_LOADED = True
    if not target.exists():
        return
    store = _LIVE_LEDGER_STORE if is_live else _DEMO_LEDGER_STORE
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            cleaned = False
            for eid, rec in raw.items():
                if isinstance(rec, dict):
                    if _is_seeded_demo_record(str(eid), rec.get("summary", "")):
                        cleaned = True
                        continue
                    store.setdefault(eid, rec)
            if cleaned and ledger_file is None:
                _save_ledger_file(mode=mode)
    except Exception:
        pass


def _save_ledger_file(mode: str = "live", ledger_file: Optional[Any] = None) -> None:
    import os
    from pathlib import Path

    is_live = mode == "live"
    if ledger_file is None and config._running_under_pytest():
        return
    default_file = _PRIVATE_LIVE_LEDGER_FILE if is_live else _PRIVATE_DEMO_LEDGER_FILE
    target = Path(ledger_file) if ledger_file else default_file
    store = _LIVE_LEDGER_STORE if is_live else _DEMO_LEDGER_STORE
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(store, indent=2), encoding="utf-8")
        os.chmod(target, 0o600)
    except Exception:
        pass


def _load_live_ledger_file(ledger_file: Optional[Any] = None) -> None:
    _load_ledger_file(mode="live", ledger_file=ledger_file)


def _save_live_ledger_file(ledger_file: Optional[Any] = None) -> None:
    _save_ledger_file(mode="live", ledger_file=ledger_file)


class _PostgresSyncWorker:
    """Single-worker FIFO background queue that syncs state to Supabase strictly after END."""

    def __init__(self) -> None:
        self._queue: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=256)
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._conn: Any = None
        self._conn_url: str = ""
        self._ensured_url: str = ""
        self.pending_jobs: int = 0
        self.completed_jobs: int = 0
        self.failed_jobs: int = 0
        self.last_synced_at: Optional[str] = None
        self.last_error: Optional[str] = None

    def _ensure_started(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._thread = threading.Thread(
                target=self._run,
                name="kairos-postgres-sync-queue",
                daemon=True,
            )
            self._thread.start()

    def _get_conn(self, db_url: str):
        import psycopg

        if self._conn is not None and self._conn_url == db_url:
            if not getattr(self._conn, "closed", True):
                return self._conn
        self._close_conn()
        self._conn = psycopg.connect(
            db_url,
            autocommit=True,
            prepare_threshold=None,
            connect_timeout=5,
        )
        self._conn_url = db_url
        return self._conn

    def _close_conn(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None
            self._conn_url = ""

    def _ensure_tables(self, conn: Any, db_url: str) -> None:
        if self._ensured_url == db_url:
            return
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
                    history_json TEXT,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_idempotency_ledger (
                    email_id TEXT PRIMARY KEY,
                    thread_id TEXT,
                    status TEXT NOT NULL,
                    summary TEXT,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
                """
            )
        self._ensured_url = db_url

    def enqueue(self, job: dict[str, Any]) -> None:
        self._ensure_started()
        try:
            self._queue.put_nowait(job)
            with self._lock:
                self.pending_jobs = self._queue.qsize()
        except queue.Full:
            pass

    def _run(self) -> None:
        while True:
            job = self._queue.get()
            db_url = str(job.get("db_url") or "").strip()
            try:
                if db_url:
                    conn = self._get_conn(db_url)
                    try:
                        self._ensure_tables(conn, db_url)
                        self._execute_job(conn, job)
                    except Exception:
                        # Reconnect once on stale connection
                        self._close_conn()
                        conn = self._get_conn(db_url)
                        self._ensure_tables(conn, db_url)
                        self._execute_job(conn, job)
                    with self._lock:
                        self.completed_jobs += 1
                        self.last_synced_at = datetime.now().isoformat(timespec="seconds")
                        self.last_error = None
            except Exception as exc:
                with self._lock:
                    self.failed_jobs += 1
                    self.last_error = str(exc)[:180]
            finally:
                with self._lock:
                    self.pending_jobs = self._queue.qsize()
                self._queue.task_done()

    def _execute_job(self, conn: Any, job: dict[str, Any]) -> None:
        kind = job.get("kind")
        with conn.cursor() as cur:
            if kind == "turn_checkpoint":
                cur.execute(
                    """
                    INSERT INTO kairos_turn_checkpoints
                        (thread_id, mode, user_preview, reply_preview, step_count, history_json)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        job["thread_id"],
                        job["mode"],
                        job["user_preview"][:240],
                        job["reply_preview"][:400],
                        int(job.get("step_count", 0)),
                        json.dumps(job.get("history", [])),
                    ),
                )
            elif kind == "ledger_mark":
                cur.execute(
                    """
                    INSERT INTO agent_idempotency_ledger (email_id, thread_id, status, summary)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (email_id) DO UPDATE
                    SET status = EXCLUDED.status, summary = EXCLUDED.summary
                    """,
                    (job["email_id"], job["thread_id"], job["status"], job["summary"]),
                )
            elif kind == "ledger_clear":
                cur.execute("DELETE FROM agent_idempotency_ledger")

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "queue_depth": self._queue.qsize(),
                "completed_jobs": self.completed_jobs,
                "failed_jobs": self.failed_jobs,
                "last_synced_at": self.last_synced_at,
                "last_error": self.last_error,
            }


_SYNC_WORKER = _PostgresSyncWorker()
atexit.register(_SYNC_WORKER._close_conn)


def get_postgres_sync_status() -> dict[str, Any]:
    """Return telemetry on the post-END asynchronous PostgreSQL sync queue."""
    db_url = config.get_session_value("supabase_db_url", config.SUPABASE_DB_URL)
    return {
        "configured": bool(db_url and str(db_url).strip()),
        **_SYNC_WORKER.status(),
    }


def sync_turn_to_postgres_async(
    thread_id: str,
    mode: str,
    user_preview: str,
    reply_preview: str,
    step_count: int,
    history: Optional[list[dict[str, Any]]] = None,
    db_url: Optional[str] = None,
) -> None:
    """Enqueue an end-of-turn checkpoint sync strictly after END (never blocks agent loop)."""
    resolved_url = (
        db_url if db_url is not None else config.get_session_value("supabase_db_url", config.SUPABASE_DB_URL)
    )
    if not (resolved_url and str(resolved_url).strip()):
        return
    _SYNC_WORKER.enqueue(
        {
            "kind": "turn_checkpoint",
            "db_url": str(resolved_url).strip(),
            "thread_id": thread_id,
            "mode": mode,
            "user_preview": user_preview,
            "reply_preview": reply_preview,
            "step_count": step_count,
            "history": history or [],
        }
    )


def get_checkpointer(db_url: Optional[str] = None, force_refresh: bool = False) -> tuple[Any, str]:
    """Return an instant in-memory LangGraph checkpointer paired with post-END Postgres async queue.

    Keeping graph superstep checkpoints in RAM eliminates remote DB latency before END; when
    `SUPABASE_DB_URL` is configured, completed turns are drained sequentially by `_SYNC_WORKER`
    strictly after the agent loop finishes and emits END.
    """
    global _DEMO_MEMORY_SAVER, _LIVE_MEMORY_SAVER

    resolved_url = (
        db_url if db_url is not None else config.get_session_value("supabase_db_url", config.SUPABASE_DB_URL)
    )
    has_pg = bool(resolved_url and str(resolved_url).strip())
    mode = config.get_agent_mode()

    with _CHECKPOINTER_LOCK:
        if mode == "demo" and db_url is None:
            if force_refresh:
                _DEMO_MEMORY_SAVER = MemorySaver()
            return _DEMO_MEMORY_SAVER, ("memory + postgres_async_queue" if has_pg else "memory (demo)")

        if force_refresh:
            _LIVE_MEMORY_SAVER = MemorySaver()
        label = "postgres_post_end_queue" if has_pg else "memory (live)"
        return _LIVE_MEMORY_SAVER, label


class PostgresIdempotencyLedger:
    """Instant idempotency ledger isolated by mode (ephemeral Demo vs persistent Live + Postgres)."""

    def __init__(self, db_url: Optional[str] = None, mode: Optional[str] = None) -> None:
        self._explicit_db_url = db_url is not None
        self.db_url = (
            db_url if db_url is not None else config.get_session_value("supabase_db_url", config.SUPABASE_DB_URL)
        )
        self.mode = (mode or config.get_agent_mode()).lower()
        has_pg = bool(self.db_url and str(self.db_url).strip()) and not (
            not self._explicit_db_url and config._running_under_pytest()
        )
        if self.mode == "live":
            with _LEDGER_LOCK:
                _load_ledger_file(mode="live")
            self.backend = "postgres_post_end_queue" if has_pg else "local_persistent + memory"
            self._hydrate_once_async()
        else:
            with _LEDGER_LOCK:
                _load_ledger_file(mode="demo")
            self.backend = "local_persistent + memory"

    def _active_store(self) -> dict[str, dict[str, Any]]:
        return _LIVE_LEDGER_STORE if self.mode == "live" else _DEMO_LEDGER_STORE

    def _hydrate_once_async(self) -> None:
        global _LEDGER_HYDRATED_URL
        if (
            not (self.db_url and str(self.db_url).strip())
            or self.mode != "live"
            or (not self._explicit_db_url and config._running_under_pytest())
        ):
            return
        url_str = str(self.db_url).strip()
        with _LEDGER_LOCK:
            if _LEDGER_HYDRATED_URL == url_str:
                return
            _LEDGER_HYDRATED_URL = url_str

        def _bg_load() -> None:
            try:
                import psycopg

                with psycopg.connect(
                    url_str,
                    autocommit=True,
                    prepare_threshold=None,
                    connect_timeout=5,
                ) as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "SELECT to_regclass('public.agent_idempotency_ledger')"
                        )
                        if not cur.fetchone()[0]:
                            return
                        cur.execute(
                            "DELETE FROM agent_idempotency_ledger WHERE email_id IN ('email_001','email_002','email_003','email_004')"
                        )
                        cur.execute(
                            "SELECT email_id, thread_id, status, summary, created_at "
                            "FROM agent_idempotency_ledger ORDER BY created_at DESC LIMIT 200"
                        )
                        rows = cur.fetchall()
                with _LEDGER_LOCK:
                    for r in rows:
                        if _is_seeded_demo_record(str(r[0]), str(r[3] or "")):
                            continue
                        _LIVE_LEDGER_STORE.setdefault(
                            r[0],
                            {
                                "email_id": r[0],
                                "thread_id": r[1],
                                "status": r[2],
                                "summary": r[3],
                                "created_at": str(r[4]),
                            },
                        )
                    _save_live_ledger_file()
            except Exception:
                pass

        threading.Thread(target=_bg_load, daemon=True).start()

    def is_processed(self, email_id: str) -> bool:
        """O(1) non-blocking lookup in active mode store."""
        with _LEDGER_LOCK:
            return email_id in self._active_store()

    def mark_processed(
        self,
        email_id: str,
        thread_id: str = "",
        status: str = "triaged",
        summary: str = "",
    ) -> None:
        """Record email_id immediately (persisting to disk & async Postgres queue ONLY in non-test Live mode)."""
        if self.mode == "live" and _is_seeded_demo_record(email_id, summary):
            return
        rec = {
            "email_id": email_id,
            "thread_id": thread_id,
            "status": status,
            "summary": summary,
            "processed_at": datetime.now().isoformat(timespec="seconds"),
        }
        with _LEDGER_LOCK:
            self._active_store()[email_id] = rec
            _save_ledger_file(mode=self.mode)
        if (
            self.mode == "live"
            and self.db_url
            and str(self.db_url).strip()
            and not (not self._explicit_db_url and config._running_under_pytest())
        ):
            _SYNC_WORKER.enqueue(
                {
                    "kind": "ledger_mark",
                    "db_url": str(self.db_url).strip(),
                    "email_id": email_id,
                    "thread_id": thread_id,
                    "status": status,
                    "summary": summary,
                }
            )

    def list_processed(self) -> list[dict[str, Any]]:
        """List all recorded ledger entries instantly for active mode."""
        with _LEDGER_LOCK:
            return list(self._active_store().values())

    def clear(self) -> None:
        """Clear active mode ledger (Live also clears persistent file/DB if requested explicitly)."""
        with _LEDGER_LOCK:
            self._active_store().clear()
            _save_ledger_file(mode=self.mode)
        if (
            self.mode == "live"
            and self.db_url
            and str(self.db_url).strip()
            and not (not self._explicit_db_url and config._running_under_pytest())
        ):
            _SYNC_WORKER.enqueue(
                {
                    "kind": "ledger_clear",
                    "db_url": str(self.db_url).strip(),
                }
            )
