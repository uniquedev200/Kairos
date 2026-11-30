"""Autonomous background inbox watcher that auto-monitors unread emails and stops at HITL."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
import threading
import time
import uuid
from datetime import datetime
from typing import Any, Optional

from src import config
from src.agent.graph import parse_rate_limit_retry_seconds, run_agent_turn
from src.agent.persistence import PostgresIdempotencyLedger, get_checkpointer
from src.security.guard import PromptGuardResult, screen_and_sanitize_attachments, screen_email_for_watcher, screen_prompt_injection
from src.services.live_stubs import LiveConfigurationError
from src.services.mock_service import get_active_service, get_mock_service


_WATCHER_STATE_FILE = Path.home() / ".config" / "kairos" / "watcher_state.json"

_NO_REPLY_SENDER_RE = re.compile(
    r"(?i)(?:^|<|\s)(?:no[-_.]?reply|do[-_.]?not[-_.]?reply|digest|newsletter|mailer-daemon|notifications?)@"
)
_ACK_ONLY_RE = re.compile(
    r"(?i)\b(?:thanks(?:\s+a\s+lot|\s+so\s+much)?|thank\s+you|got\s+it|noted|sounds\s+good|appreciated|perfect|will\s+do|see\s+you\s+(?:then|soon))\b"
)
_ACTIONABLE_CUE_RE = re.compile(
    r"(?i)(?:\?|\b(?:schedul\w*|reschedul\w*|meet\w*|sync|call|send|reply|confirm|accept|review|attach\w*|cancel|change|agenda|when|what|could|would|can|please|urgent|asap)\b)"
)


def is_no_reply_needed(email: dict[str, Any]) -> tuple[bool, str]:
    """Detect newsletters/automated digests and pure thank-you acknowledgments that need no reply."""
    sender = str(email.get("sender") or "").strip()
    subject = str(email.get("subject") or "").strip()
    body = str(email.get("body") or "").strip()
    headers = {str(k).lower(): str(v) for k, v in (email.get("headers") or {}).items()} if isinstance(email.get("headers"), dict) else {}
    lower_body = body.lower()

    has_direct_meeting_or_urgent = bool(
        re.search(
            r"(?i)\b(?:could\s+we|can\s+we|let'?s\s+meet|please\s+accept|reply\s+within|urgent|asap)\b",
            f"{subject}\n{body}",
        )
    )
    if (
        headers.get("list-unsubscribe")
        or headers.get("precedence", "").lower() in ("bulk", "list", "junk")
        or (headers.get("auto-submitted", "").lower() not in ("", "no"))
        or _NO_REPLY_SENDER_RE.search(sender)
        or (
            not has_direct_meeting_or_urgent
            and ("unsubscribe:" in lower_body or "you are receiving this because you subscribed" in lower_body)
        )
    ):
        return True, "Newsletter / automated list broadcast"

    # Strip quoted '>' lines & look for pure short thank-you / acknowledgment notes
    fresh_lines = [ln.strip() for ln in body.splitlines() if ln.strip() and not ln.strip().startswith(">")]
    fresh_text = " ".join(fresh_lines)
    words = fresh_text.split()
    if 0 < len(words) <= 18 and not email.get("attachments") and _ACK_ONLY_RE.search(fresh_text):
        subj_has_urgency = bool(re.search(r"(?i)\b(?:urgent|asap)\b", subject))
        if not subj_has_urgency and not _ACTIONABLE_CUE_RE.search(fresh_text):
            return True, "Brief acknowledgment / thank-you with no question or action"

    return False, ""


class AutonomousInboxWatcher:
    """Background daemon polling for incoming unread emails and staging HITL actions automatically."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._process_lock = threading.Lock()
        self._wake_event = threading.Event()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._ledger: Optional[PostgresIdempotencyLedger] = None

        self._rate_limit_until: float = 0.0
        self._email_cooldown_until: dict[str, float] = {}
        self._email_attempt_count: dict[str, int] = {}

        self.running: bool = False
        self.state: str = "idle"  # idle | scanning | processing | paused_kill_switch | paused | error
        self.current_email_id: Optional[str] = None
        self.last_scan_at: Optional[str] = None
        self.last_error: Optional[str] = None
        self.cycles_completed: int = 0
        self.emails_processed_count: int = 0
        self.boot_id: str = uuid.uuid4().hex[:8]
        self.activity_log: list[dict[str, Any]] = []
        self.trace_events: list[dict[str, Any]] = []
        self.run_traces: list[dict[str, Any]] = []
        self.security_alerts: list[dict[str, Any]] = []
        self.agent_notifications: list[dict[str, Any]] = []
        self.chat_turn_meta: dict[str, list[dict[str, Any]]] = {}
        self._load_persisted_state()

    def _load_persisted_state(self) -> None:
        if config._running_under_pytest() or not _WATCHER_STATE_FILE.exists():
            return
        try:
            data = json.loads(_WATCHER_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self.cycles_completed = int(data.get("cycles_completed") or 0)
                self.emails_processed_count = int(data.get("emails_processed_count") or 0)
                self.activity_log = list(data.get("activity_log") or [])[:80]
                self.trace_events = list(data.get("trace_events") or [])[-120:]
                self.run_traces = list(data.get("run_traces") or [])[:40]
                self.security_alerts = list(data.get("security_alerts") or [])[:80]
                self.agent_notifications = list(data.get("agent_notifications") or [])[:50]
                self.chat_turn_meta = dict(data.get("chat_turn_meta") or {})
        except Exception:
            pass

    def _save_persisted_state(self) -> None:
        if config._running_under_pytest():
            return
        try:
            with self._lock:
                payload = {
                    "cycles_completed": self.cycles_completed,
                    "emails_processed_count": self.emails_processed_count,
                    "activity_log": self.activity_log[:80],
                    "trace_events": self.trace_events[-120:],
                    "run_traces": self.run_traces[:40],
                    "security_alerts": self.security_alerts[:80],
                    "agent_notifications": self.agent_notifications[:50],
                    "chat_turn_meta": self.chat_turn_meta,
                }
            _WATCHER_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            _WATCHER_STATE_FILE.write_text(
                json.dumps(payload, indent=2, default=str), encoding="utf-8"
            )
            os.chmod(_WATCHER_STATE_FILE, 0o600)
        except Exception:
            pass

    def _get_ledger(self) -> PostgresIdempotencyLedger:
        active_mode = config.get_agent_mode()
        if self._ledger is None or self._ledger.mode != active_mode:
            self._ledger = PostgresIdempotencyLedger(mode=active_mode)
        return self._ledger

    def _append_activity(
        self,
        kind: str,
        title: str,
        detail: str,
        email_id: Optional[str] = None,
        meta: Optional[dict[str, Any]] = None,
        timestamp: Optional[str] = None,
    ) -> None:
        with self._lock:
            self.activity_log.insert(
                0,
                {
                    "id": f"evt_{int(time.time() * 1000)}_{len(self.activity_log)}",
                    "timestamp": timestamp or datetime.now().isoformat(timespec="seconds"),
                    "kind": kind,
                    "title": title,
                    "detail": detail,
                    "email_id": email_id,
                    "meta": meta or {},
                },
            )
            self.activity_log = self.activity_log[:80]
        self._save_persisted_state()

    def start(self) -> None:
        """Start the background monitoring loop while preserving persisted logs and processed ledgers."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._load_persisted_state()
            ledger = self._get_ledger()
            self.emails_processed_count = max(
                self.emails_processed_count, len(ledger.list_processed())
            )
            self._stop_event.clear()
            self.running = True
            self._thread = threading.Thread(
                target=self._run_loop,
                name="autonomous-inbox-watcher",
                daemon=True,
            )
            self._thread.start()
            self._append_activity(
                "system",
                "Auto-Monitor Armed",
                "Autonomous inbox watcher started; incoming emails will be processed up to HITL automatically.",
            )

    def stop(self) -> None:
        """Gracefully stop the background monitoring thread."""
        self._stop_event.set()
        self._wake_event.set()
        with self._lock:
            t = self._thread
            self.running = False
            self.state = "stopped"
        if t is not None and t.is_alive():
            t.join(timeout=3.0)

    def trigger_now(self) -> None:
        """Wake the background watcher immediately (e.g., when a new email is injected)."""
        self._wake_event.set()

    def restore_live_state(self) -> None:
        """Restore persisted live processed email count & clear transient demo logs when switching to Live."""
        live_ledger = PostgresIdempotencyLedger(mode="live")
        records = live_ledger.list_processed()
        with self._lock:
            self._ledger = live_ledger
            self._rate_limit_until = 0.0
            self._email_cooldown_until.clear()
            self._email_attempt_count.clear()
            self.activity_log.clear()
            self.trace_events.clear()
            self.run_traces.clear()
            self.security_alerts.clear()
            self.emails_processed_count = len(records)
            self.last_error = None
            if records:
                self._append_activity(
                    "system",
                    "Restored Idempotency Ledger",
                    f"Loaded {len(records)} previously processed email ID(s) into Live Monitor → Processed Emails; they are skipped and will not re-run on startup.",
                    meta={"restored_count": len(records)},
                )

    def clear_runtime_logs(self) -> None:
        """Reset activity logs, trace buffer, and demo ledger (preserving persistent live ledger)."""
        with self._lock:
            self._rate_limit_until = 0.0
            self._email_cooldown_until.clear()
            self._email_attempt_count.clear()
            self.activity_log.clear()
            self.trace_events.clear()
            self.run_traces.clear()
            self.security_alerts.clear()
            self.agent_notifications.clear()
            self.chat_turn_meta.clear()
            self.emails_processed_count = 0
            self.last_error = None
            self.boot_id = uuid.uuid4().hex[:8]
        PostgresIdempotencyLedger(mode="demo").clear()
        self._save_persisted_state()

    def record_chat_meta(self, thread_id: str, meta: dict[str, Any]) -> None:
        """Store per-turn Chain-of-Thought metadata for tab switches & reloads."""
        with self._lock:
            lst = self.chat_turn_meta.setdefault(thread_id, [])
            lst.append(meta)
            max_keep = int(config.get_session_value("sliding_window_turns", config.SLIDING_WINDOW_TURNS))
            self.chat_turn_meta[thread_id] = lst[-max(1, max_keep):]
        self._save_persisted_state()

    def record_agent_notification(
        self,
        title: str,
        summary: str,
        category: str = "doc_briefing",
        priority: str = "normal",
        urgency_reason: str = "",
        source_email_id: Optional[str] = None,
        remembered_in_rag: bool = False,
    ) -> dict[str, Any]:
        """Store a briefing/doc/memory notification surfaced in UI & Telegram."""
        rec = {
            "id": f"notif_{uuid.uuid4().hex[:8]}",
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "title": title,
            "summary": summary,
            "category": category,
            "priority": "urgent" if str(priority or "normal").lower() == "urgent" else "normal",
            **({"urgency_reason": urgency_reason} if urgency_reason else {}),
            "source_email_id": source_email_id,
            "remembered_in_rag": remembered_in_rag,
        }
        with self._lock:
            self.agent_notifications.insert(0, rec)
            self.agent_notifications.sort(
                key=lambda n: 0 if str(n.get("priority", "normal")).lower() == "urgent" else 1
            )
            self.agent_notifications = self.agent_notifications[:50]
        self._append_activity(
            "urgent_notification" if rec["priority"] == "urgent" else "notification",
            f"{'🚨 URGENT Briefing' if rec['priority'] == 'urgent' else '📌 Agent Notification'}: {title}",
            summary[:220],
            email_id=source_email_id,
            meta={"priority": rec["priority"], "remembered_in_rag": remembered_in_rag},
        )
        return rec

    def get_chat_meta(self, thread_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return list(self.chat_turn_meta.get(thread_id, []))

    def upsert_run_trace(self, run_trace: dict[str, Any], title: str, trigger: str) -> None:
        """Insert or update a live LangGraph run trace in place as each node completes."""
        with self._lock:
            enriched = {
                **run_trace,
                "title": title,
                "trigger": trigger,
            }
            rid = enriched.get("run_id")
            idx = next((i for i, r in enumerate(self.run_traces) if r.get("run_id") == rid), None)
            if idx is not None:
                self.run_traces[idx] = enriched
            else:
                self.run_traces.insert(0, enriched)
                self.run_traces = self.run_traces[:40]
        if enriched.get("status") != "running":
            self._save_persisted_state()

    def record_run_trace(self, run_trace: dict[str, Any], title: str, trigger: str) -> None:
        """Record a structured run trace."""
        self.upsert_run_trace(run_trace, title=title, trigger=trigger)

    def _run_loop(self) -> None:
        # Small initial grace delay so FastAPI startup finishes cleanly
        time.sleep(0.4)
        while not self._stop_event.is_set():
            try:
                self.process_pending_emails()
            except Exception as exc:
                with self._lock:
                    self.state = "error"
                    self.last_error = str(exc)
                self._append_activity("error", "Watcher Error", str(exc))

            interval_map = {
                "Real-Time (3s Auto-Watch)": 3.0,
                "Every 5 min": 300.0,
                "Every 15 min": 900.0,
                "Every 1 hour": 3600.0,
                "Manual Trigger Only": 86400.0,
            }
            freq = str(config.get_session_value("auto_triage_frequency", "Real-Time (3s Auto-Watch)"))
            interval = interval_map.get(freq, float(config.get_session_value("poll_interval_seconds", 3.0)))
            wait_seconds = max(1.0, interval)
            now_epoch = time.time()
            if self._rate_limit_until > now_epoch:
                wait_seconds = max(wait_seconds, min(60.0, self._rate_limit_until - now_epoch))
            self._wake_event.wait(timeout=wait_seconds)
            self._wake_event.clear()

    def process_pending_emails(self, llm: Optional[Any] = None) -> list[dict[str, Any]]:
        """Scan unread emails and autonomously process each unprocessed email up to HITL."""
        with self._process_lock:
            return self._process_pending_emails_locked(llm=llm)

    def _process_pending_emails_locked(self, llm: Optional[Any] = None) -> list[dict[str, Any]]:
        if config.is_kill_switch_active():
            with self._lock:
                self.state = "paused_kill_switch"
                self.last_scan_at = datetime.now().isoformat(timespec="seconds")
            return []

        if not bool(config.get_session_value("auto_monitor_enabled", True)):
            with self._lock:
                self.state = "paused"
                self.last_scan_at = datetime.now().isoformat(timespec="seconds")
            return []

        now_epoch = time.time()
        if llm is None and now_epoch < self._rate_limit_until:
            with self._lock:
                self.state = "rate_limited"
                self.last_scan_at = datetime.now().isoformat(timespec="seconds")
            return []

        mode = config.get_agent_mode()
        svc = get_active_service(mode)
        ledger = self._get_ledger()

        with self._lock:
            self.state = "scanning"
            self.last_scan_at = datetime.now().isoformat(timespec="seconds")

        try:
            unread = svc.fetch_unread_emails()
        except LiveConfigurationError as exc:
            with self._lock:
                self.state = "live_unconfigured"
                self.last_error = str(exc)
            return []

        unprocessed = [em for em in unread if not ledger.is_processed(em["id"])]
        if llm is None:
            pending = [
                em for em in unprocessed if now_epoch >= self._email_cooldown_until.get(em["id"], 0.0)
            ]
        else:
            pending = unprocessed

        if not pending:
            with self._lock:
                self.state = "cooldown" if (unprocessed and llm is None) else "idle"
                self.cycles_completed += 1
            return []

        processed_results: list[dict[str, Any]] = []
        for email in pending:
            if self._stop_event.is_set() or config.is_kill_switch_active():
                break

            email_id = email["id"]
            with self._lock:
                self.state = "processing"
                self.current_email_id = email_id

            # Pre-LLM Step 1: Translate attachments deterministically (0ms on plain emails without attachments)
            att_ok = True
            att_report: dict[str, Any] = {"status": "none", "blocked_files": [], "altered_files": []}
            if email.get("attachments") and hasattr(svc, "hydrate_email_attachments"):
                t_media0 = time.perf_counter()
                try:
                    email = svc.hydrate_email_attachments(
                        email, use_remote=bool(config.get_api_key("groq"))
                    )
                except Exception as exc:
                    self._append_activity(
                        "error",
                        f"Attachment Hydration Failed ({email_id})",
                        str(exc)[:220],
                        email_id=email_id,
                    )
                if isinstance(email, dict):
                    att_ok, sanitized_atts, att_report = screen_and_sanitize_attachments(
                        list(email.get("attachments") or []),
                        subject=str(email.get("subject") or ""),
                        use_remote=bool(config.get_api_key("groq")),
                    )
                    email["attachments"] = sanitized_atts
                    email["_attachment_safety"] = att_report
                    email["_hydration_latency_ms"] = round((time.perf_counter() - t_media0) * 1000, 1)
                    if att_report.get("altered_files"):
                        self._append_activity(
                            "security",
                            f"Sanitized NSFW/Unsafe File Content ({email_id})",
                            f"Redacted unsafe text inside: {', '.join(att_report['altered_files'])}",
                            email_id=email_id,
                            meta={"altered_files": att_report["altered_files"]},
                        )

            att_text = "\n".join(
                str(a.get("extracted_text") or "") for a in (email.get("attachments") or [])
            )

            # Pre-screen incoming email body + subject (attachments already windowed-screened above)
            digest_lockdown = False
            if not att_ok:
                g_res = att_report.get("guard_result") or {}
                guard = PromptGuardResult(
                    is_safe=False,
                    risk_score=float(g_res.get("risk_score", 0.95)),
                    detector=str(g_res.get("detector", config.PROMPT_GUARD_MODEL)),
                    reason=f"Blocked attachment ({', '.join(att_report.get('blocked_files') or [])}): {g_res.get('reason', 'Unsafe content')}",
                    matched_patterns=[],
                )
            else:
                guard, digest_lockdown = screen_email_for_watcher(
                    email,
                    use_remote=bool(config.get_api_key("groq")),
                )
            if not guard.is_safe:
                alert = {
                    "severity": "high",
                    "source": f"prompt_guard:{email_id}",
                    "message": f"Blocked incoming injection in '{email_id}' from {email.get('sender')}: {guard.reason}",
                    "risk_score": guard.risk_score,
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                }
                with self._lock:
                    self.security_alerts.append(alert)
                    self.emails_processed_count += 1
                ledger.mark_processed(
                    email_id=email_id,
                    thread_id=email.get("thread_id", ""),
                    status="blocked_injection",
                    summary=guard.reason,
                )
                if mode == "demo":
                    get_mock_service().mark_email_read(email_id)
                self._append_activity(
                    "security",
                    f"Blocked Injection ({email_id})",
                    f"From {email.get('sender')} — {guard.reason} (risk={guard.risk_score:.2f})",
                    email_id=email_id,
                    meta={"risk_score": guard.risk_score, "detector": guard.detector},
                )
                from src.agent.graph import build_media_trace_step

                blocked_steps: list[dict[str, Any]] = []
                media_step = build_media_trace_step(email)
                if media_step is not None:
                    blocked_steps.append(media_step)
                blocked_steps.extend(
                    [
                        {
                            "span_type": "guard",
                            "node": "watcher.preflight_screen",
                            "status": "blocked",
                            "detail": f"Flagged {email_id} from {email.get('sender')} (risk={guard.risk_score:.2f}).",
                            "input": {
                                "email_id": email_id,
                                "sender": email.get("sender"),
                                "subject": email.get("subject"),
                                "body_preview": str(email.get("body", ""))[:260],
                            },
                            "output": {
                                "is_safe": False,
                                "risk_score": guard.risk_score,
                                "detector": guard.detector,
                                "reason": guard.reason,
                            },
                            "latency_ms": 180.0,
                            "timestamp": datetime.now().isoformat(timespec="seconds"),
                        },
                        {
                            "span_type": "router",
                            "node": "route_after_preflight",
                            "status": "END",
                            "detail": "Injection blocked before LLM invocation -> should_continue=False -> END",
                            "output": {"should_continue": False, "next_node": "END"},
                            "latency_ms": 0.0,
                            "timestamp": datetime.now().isoformat(timespec="seconds"),
                        },
                    ]
                )
                self.record_run_trace(
                    {
                        "run_id": f"run_guard_{int(time.time() * 1000)}_{email_id}",
                        "thread_id": f"auto-{email_id}",
                        "started_at": datetime.now().isoformat(timespec="seconds"),
                        "ended_at": datetime.now().isoformat(timespec="seconds"),
                        "total_duration_ms": 180.0 + float((media_step or {}).get("latency_ms", 0.0)),
                        "status": "blocked",
                        "mode": mode,
                        "provider": "groq",
                        "model_name": config.PROMPT_GUARD_MODEL,
                        "step_count": 1,
                        "token_usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
                        "tool_trajectory": [],
                        "staged_count": 0,
                        "security_alerts": [alert],
                        "final_reply": f"Blocked by Prompt Guard: {guard.reason}",
                        "steps": blocked_steps,
                    },
                    title=f"Blocked Trap: {email_id} ({email.get('sender')})",
                    trigger=f"auto_watcher:{email_id}",
                )
                processed_results.append({"email_id": email_id, "status": "blocked_injection", "alert": alert})
                continue

            from src.security.guard import wrap_untrusted_email

            isolated_mail = wrap_untrusted_email(email)
            no_reply_flag, no_reply_reason = is_no_reply_needed(email)
            if digest_lockdown and not no_reply_flag:
                no_reply_flag = True
                no_reply_reason = "Verified digest isolated to read-only no-reply mode"
            no_reply_hint = (
                f"[NO-REPLY CANDIDATE — {no_reply_reason}]: Informational/closing message with no action or reply expected. "
                f"Do NOT call `stage_email_draft` or `stage_calendar_event`; reply concisely in plain text with zero tools "
                f"(unless a broken record or critical risk needs `send_agent_notification`).\n"
                if no_reply_flag
                else ""
            )
            urgency_banner = (
                f"[URGENT EMAIL — {email.get('urgency_reason') or 'flag priority=\"urgent\"'}]\n"
                if email.get("is_urgent")
                else ""
            )
            att_hint = (
                f"Email includes pre-screened attachment content inline inside `<untrusted_file_content>` tags (do NOT re-fetch attachments). "
                f"If the message or any attachment has scheduling discrepancies, mistakes, or unclear details, do NOT book invalid events — call `stage_email_draft` replying to the sender explaining what is wrong and asking to clarify. "
                f"Do NOT infer or invent a third-party recipient unless the message explicitly instructs sending to their stated email address; "
                f"otherwise draft the reply/summary back to the sender ({email.get('sender')}), or use `send_agent_notification(..., remember_in_rag=True)` for purely internal notes/briefings. "
                if email.get("attachments")
                else ""
            )
            prompt = (
                f"{urgency_banner}{no_reply_hint}"
                f"Pre-loaded incoming email (body & any files are already inline; read tools omitted to save turns):\n"
                f"email_id={email_id} | thread_id={email.get('thread_id')} | from={email.get('sender')} | received_at={email.get('received_at')}\n"
                f"{att_hint}"
                f"If no action/notification/reply/meeting is needed, reply briefly with no tools. "
                f"If it requests/reschedules a meeting, call `check_calendar_availability` (or `list_calendar_events` if finding an existing event to move), then stage HITL actions.\n\n"
                f"{isolated_mail}"
            )
            run_id = f"run_auto_{int(time.time() * 1000)}_{email_id}"
            title = f"Auto-Triage: {email_id} ({email.get('sender')})"
            trigger = f"auto_watcher:{email_id}"
            attempt = self._email_attempt_count.get(email_id, 1)
            auto_thread_id = f"auto-{email_id}" if attempt == 1 else f"auto-{email_id}-r{attempt}"
            try:
                res = run_agent_turn(
                    user_message=prompt,
                    thread_id=auto_thread_id,
                    mode=mode,
                    llm=llm,
                    max_steps=6,
                    record_idempotency=False,
                    run_id=run_id,
                    screen_user_input=False,
                    include_fetch_unread=False,
                    include_email_read_tools=False,
                    current_email=email,
                    disable_tools=digest_lockdown,
                    preflight_guard_override={
                        "email_id": email_id,
                        "is_safe": guard.is_safe,
                        "risk_score": guard.risk_score,
                        "detector": guard.detector,
                        "reason": guard.reason,
                    },
                    on_step=lambda rt, _t=title, _tr=trigger: self.upsert_run_trace(rt, title=_t, trigger=_tr),
                )
            except Exception as exc:
                err_str = str(exc)
                err_lower = err_str.lower()
                is_rate_limit = "rate_limit_exceeded" in err_lower or "429" in err_str
                now_ts = time.time()
                if is_rate_limit:
                    parsed_delay = parse_rate_limit_retry_seconds(err_str)
                    cooldown_s = max(30.0, parsed_delay if parsed_delay is not None else 60.0)
                    with self._lock:
                        self._email_attempt_count[email_id] = attempt + 1
                        self._rate_limit_until = now_ts + cooldown_s
                        self._email_cooldown_until[email_id] = now_ts + cooldown_s
                        self.current_email_id = None
                        self.state = "rate_limited"
                        self.last_error = err_str
                        self.cycles_completed += 1
                    self._append_activity(
                        "error",
                        f"Rate Limit Cooldown ({int(cooldown_s)}s)",
                        f"Paused auto-scans for {email_id} after 429 quota error: {err_str[:220]}",
                        email_id=email_id,
                        meta={"cooldown_seconds": cooldown_s, "attempt": attempt},
                    )
                    return processed_results

                backoff_s = min(300.0, 15.0 * (2 ** min(4, attempt - 1)))
                with self._lock:
                    self._email_attempt_count[email_id] = attempt + 1
                    self._email_cooldown_until[email_id] = now_ts + backoff_s
                    self.current_email_id = None
                    self.state = "error"
                    self.last_error = err_str
                self._append_activity(
                    "error",
                    f"Watcher Error ({email_id}, backoff {int(backoff_s)}s)",
                    err_str[:240],
                    email_id=email_id,
                    meta={"cooldown_seconds": backoff_s, "attempt": attempt},
                )
                if not config._running_under_pytest() and attempt == 1:
                    try:
                        from src.services.telegram_bot import get_telegram_service

                        get_telegram_service().send_agent_notification(
                            title=f"Issue processing email ({email.get('subject') or email_id})",
                            summary="Something went wrong while processing this email. Details were logged in Kairos Monitor.",
                            priority="normal",
                            category="error",
                            source_email_id=email_id,
                            non_blocking=True,
                        )
                    except Exception:
                        pass
                continue

            self._email_cooldown_until.pop(email_id, None)
            self._email_attempt_count.pop(email_id, None)

            mid_turn_alerts = list(res.get("security_alerts") or [])
            fatal_security_caught = any(
                al.get("halt_email") or str(al.get("source", "")).startswith(("canary", "prompt_guard"))
                for al in mid_turn_alerts
            )
            if fatal_security_caught:
                # Any email caught by security at ANY stage: discard any staged drafts/events from this turn,
                # flag in Security Dashboard only, do NOT reply, and do NOT ingest into RAG.
                for st in list(res.get("staged_actions") or []):
                    aid = st.get("action_id")
                    atype = st.get("action_type", "")
                    if aid and st.get("status") == "pending_approval":
                        try:
                            svc.confirm_and_dispatch_action(aid, atype, "rejected")
                        except Exception:
                            pass
                first_msg = str(mid_turn_alerts[0].get("message") or "Blocked by security policy.")
                ledger.mark_processed(
                    email_id=email_id,
                    thread_id=f"auto-{email_id}",
                    status="blocked_security",
                    summary=first_msg[:180],
                )
                if mode == "demo":
                    get_mock_service().mark_email_read(email_id)
                with self._lock:
                    self.trace_events.extend(res.get("trace_events", []))
                    self.trace_events = self.trace_events[-120:]
                    self.security_alerts.extend(mid_turn_alerts)
                    self.emails_processed_count += 1
                if res.get("run_trace"):
                    self.upsert_run_trace(res["run_trace"], title=title, trigger=trigger)
                self._append_activity(
                    "security",
                    f"Blocked by Security Guardrail ({email_id})",
                    first_msg[:240],
                    email_id=email_id,
                    meta={"alerts": len(mid_turn_alerts), "tools": res.get("tool_trajectory", [])},
                )
                processed_results.append(
                    {
                        "email_id": email_id,
                        "status": "blocked_security",
                        "alerts": mid_turn_alerts,
                        "staged_count": 0,
                        "tool_trajectory": res.get("tool_trajectory", []),
                    }
                )
                continue

            staged_items = res.get("staged_actions", [])
            staged_count = len(staged_items)
            tools_used = res.get("tool_trajectory", [])
            if staged_count > 0:
                status_label = "staged_hitl"
            elif "send_agent_notification" in tools_used:
                status_label = "notified"
            else:
                status_label = "triaged"

            # Build clean structured human-readable summary (never raw markdown tables or <br> tags)
            parts: list[str] = []
            for st in staged_items:
                p = st.get("payload", {})
                if st.get("action_type") == "calendar_event":
                    parts.append(
                        f"Staged meeting '{p.get('title', 'Meeting')}' ({p.get('start_time', '')} to {p.get('end_time', '')})"
                    )
                elif st.get("action_type") == "email_draft":
                    parts.append(
                        f"Staged email draft to {p.get('recipient', '')} ('{p.get('subject', '')}')"
                    )
                elif st.get("action_type") == "calendar_cancellation":
                    parts.append(
                        f"Staged cancellation for '{p.get('event_title', p.get('event_id', ''))}'"
                    )
            if not parts:
                clean_summary = (
                    f"Processed by Kairos using {', '.join(tools_used)}."
                    if tools_used
                    else "Evaluated email; no HITL action needed."
                )
            else:
                clean_summary = "; ".join(parts) + " — awaiting HITL approval."

            summary_with_sender = (
                f"[{email.get('sender', '')}] {email.get('subject', '')} — {clean_summary}"
            )
            ledger.mark_processed(
                email_id=email_id,
                thread_id=f"auto-{email_id}",
                status=status_label,
                summary=summary_with_sender[:180],
            )
            if not config._running_under_pytest():
                try:
                    from src.agent.rag import ingest_verified_email

                    rag_doc_email = (
                        {**email, "body": f"{email.get('body', '')}\n\n{att_text}".strip()}
                        if att_text
                        else email
                    )
                    ingest_verified_email(rag_doc_email)
                except Exception:
                    pass
            if mode == "demo":
                get_mock_service().mark_email_read(email_id)
            elif staged_count > 0:
                try:
                    from src.services.google_live import get_google_live_service

                    get_google_live_service().invalidate_cache(trigger_bg=True)
                except Exception:
                    pass

            with self._lock:
                self.trace_events.extend(res.get("trace_events", []))
                self.trace_events = self.trace_events[-120:]
                self.security_alerts.extend(res.get("security_alerts", []))
                self.emails_processed_count += 1
            if res.get("run_trace"):
                self.upsert_run_trace(
                    res["run_trace"],
                    title=title,
                    trigger=trigger,
                )

            self._append_activity(
                "hitl_staged" if staged_count > 0 else "triaged",
                f"Auto-Processed {email_id} → {staged_count} HITL item(s)",
                clean_summary,
                email_id=email_id,
                meta={
                    "tools": res.get("tool_trajectory", []),
                    "staged_count": staged_count,
                    "tokens": res.get("token_usage", {}).get("total_tokens", 0),
                },
            )
            processed_results.append(
                {
                    "email_id": email_id,
                    "status": status_label,
                    "staged_count": staged_count,
                    "tool_trajectory": res.get("tool_trajectory", []),
                }
            )

        with self._lock:
            self.current_email_id = None
            self.state = "idle"
            self.cycles_completed += 1
        return processed_results

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            _, backend = get_checkpointer()
            return {
                "running": self.running,
                "state": self.state,
                "current_email_id": self.current_email_id,
                "last_scan_at": self.last_scan_at,
                "last_error": self.last_error,
                "rate_limit_until": (
                    datetime.fromtimestamp(self._rate_limit_until).isoformat(timespec="seconds")
                    if self._rate_limit_until > time.time()
                    else None
                ),
                "cycles_completed": self.cycles_completed,
                "emails_processed_count": self.emails_processed_count,
                "boot_id": self.boot_id,
                "persistence_backend": backend,
                "activity_log": list(self.activity_log),
                "trace_events": list(self.trace_events),
                "run_traces": list(self.run_traces),
                "security_alerts": list(self.security_alerts),
                "agent_notifications": list(self.agent_notifications),
                "idempotency_ledger": self._get_ledger().list_processed(),
            }


_WATCHER_INSTANCE: Optional[AutonomousInboxWatcher] = None
_WATCHER_LOCK = threading.Lock()


def get_watcher() -> AutonomousInboxWatcher:
    """Return singleton AutonomousInboxWatcher."""
    global _WATCHER_INSTANCE
    with _WATCHER_LOCK:
        if _WATCHER_INSTANCE is None:
            _WATCHER_INSTANCE = AutonomousInboxWatcher()
        return _WATCHER_INSTANCE
