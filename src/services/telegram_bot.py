"""Two-way Telegram Bot service for HITL inline approvals and conversational Kairos agent messaging."""

from __future__ import annotations

import os
import threading
import time
from typing import Any, Optional

import httpx

from src import config
from src.services.mock_service import get_active_service

TELEGRAM_API_BASE = "https://api.telegram.org"
DEFAULT_BOT_USERNAME = "kairos_email_bot"


def _format_hitl_message(record: dict[str, Any], mode: str) -> str:
    action_id = str(record.get("action_id", ""))
    action_type = str(record.get("action_type", ""))
    payload = record.get("payload") or {}
    mode_tag = mode.upper()
    is_urgent = str(record.get("priority", "normal")).lower() == "urgent"
    urgent_banner = "🚨 URGENT PRIORITY HITL APPROVAL 🚨\n" if is_urgent else ""
    urgency_line = (
        f"Priority: URGENT ({record.get('urgency_reason')})\n"
        if is_urgent and record.get("urgency_reason")
        else ("Priority: URGENT\n" if is_urgent else "")
    )

    if action_type == "calendar_event":
        attendees = ", ".join(payload.get("attendees") or []) or "None"
        extra = f"\nReplaces Event: {payload.get('replaces_event_id')}" if payload.get("replaces_event_id") else ""
        return (
            f"{urgent_banner}📅 HITL Calendar Approval ({mode_tag})\n"
            f"{urgency_line}"
            f"Action ID: {action_id}\n"
            f"Title: {payload.get('title', 'Meeting')}\n"
            f"Time: {payload.get('start_time', '')} → {payload.get('end_time', '')}\n"
            f"Attendees: {attendees}{extra}\n"
            f"Agenda: {str(payload.get('description', ''))[:240]}"
        )
    if action_type == "email_draft":
        body_preview = str(payload.get("body", ""))[:400]
        return (
            f"{urgent_banner}✉️ HITL Email Draft Approval ({mode_tag})\n"
            f"{urgency_line}"
            f"Action ID: {action_id}\n"
            f"To: {payload.get('recipient', '')}\n"
            f"Subject: {payload.get('subject', '')}\n\n"
            f"{body_preview}"
        )
    if action_type == "calendar_cancellation":
        return (
            f"{urgent_banner}🗓️ HITL Cancellation Approval ({mode_tag})\n"
            f"{urgency_line}"
            f"Action ID: {action_id}\n"
            f"Event: {payload.get('event_title') or payload.get('event_id', '')}\n"
            f"Reason: {payload.get('reason', 'Schedule update')}"
        )
    return (
        f"{urgent_banner}🔔 HITL Approval Required ({mode_tag})\n"
        f"{urgency_line}"
        f"Action ID: {action_id}\nType: {action_type}"
    )


class TelegramBotService:
    """Manages Telegram Bot notifications, inline HITL approve/reject callbacks, and chat commands."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._offset: int = 0
        self._notified_action_ids: set[str] = set()
        self._bot_username: str = DEFAULT_BOT_USERNAME
        self._last_error: Optional[str] = None
        self._running: bool = False
        self._http = httpx.Client(timeout=20.0)

    def _api(self, method: str, payload: Optional[dict[str, Any]] = None, token: Optional[str] = None) -> dict[str, Any]:
        bot_token = token or config.get_telegram_bot_token()
        if not bot_token:
            raise RuntimeError("Telegram bot token is not configured.")
        url = f"{TELEGRAM_API_BASE}/bot{bot_token}/{method}"
        resp = self._http.post(url, json=payload or {})
        data = resp.json() if resp.content else {}
        if not resp.is_success or not data.get("ok"):
            desc = data.get("description") or f"HTTP {resp.status_code}"
            raise RuntimeError(desc)
        return data.get("result")

    def start(self) -> None:
        if config._running_under_pytest():
            return
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._running = True
            self._thread = threading.Thread(
                target=self._poll_loop,
                name="telegram-hitl-poller",
                daemon=True,
            )
            self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        with self._lock:
            t = self._thread
            self._running = False
        if t is not None and t.is_alive():
            t.join(timeout=2.5)

    def get_status(self, verify_remote: bool = False) -> dict[str, Any]:
        prof = config.get_telegram_profile()
        if verify_remote and prof["bot_token_present"]:
            try:
                me = self._api("getMe")
                if isinstance(me, dict) and me.get("username"):
                    self._bot_username = str(me["username"])
                self._last_error = None
            except Exception as exc:
                self._last_error = str(exc)
        return {
            **prof,
            "bot_username": self._bot_username,
            "polling": bool(self._thread is not None and self._thread.is_alive()),
            "last_error": self._last_error,
        }

    def send_message(
        self,
        text: str,
        chat_id: Optional[str] = None,
        reply_markup: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        target_chat = str(chat_id or config.get_telegram_profile()["chat_id"] or "").strip()
        if not target_chat:
            raise RuntimeError("Telegram chat/user ID is not set.")
        payload: dict[str, Any] = {
            "chat_id": target_chat,
            "text": text[:4000],
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        return self._api("sendMessage", payload)

    def _send_async_or_sync(
        self,
        text: str,
        chat_id: str,
        reply_markup: Optional[dict[str, Any]] = None,
        non_blocking: bool = False,
    ) -> bool:
        def _deliver() -> bool:
            try:
                self.send_message(text, chat_id=chat_id, reply_markup=reply_markup)
                self._last_error = None
                return True
            except Exception as exc:
                self._last_error = str(exc)
                return False

        if non_blocking:
            threading.Thread(target=_deliver, name="tg-async-send", daemon=True).start()
            return True
        return _deliver()

    def notify_staged_action(
        self,
        record: dict[str, Any],
        mode: Optional[str] = None,
        non_blocking: bool = False,
    ) -> bool:
        """Push an inline Approve/Reject HITL card to Telegram for any pending_approval action."""
        if not isinstance(record, dict) or record.get("status") != "pending_approval":
            return False
        action_id = str(record.get("action_id") or "")
        if not action_id:
            return False

        # Also notify linked cancellation if present
        linked = record.get("linked_cancellation")
        if isinstance(linked, dict) and linked.get("status") == "pending_approval":
            self.notify_staged_action(linked, mode=mode, non_blocking=non_blocking)

        prof = config.get_telegram_profile()
        if not (prof["enabled"] and prof["configured"]):
            return False

        with self._lock:
            if action_id in self._notified_action_ids:
                return False
            self._notified_action_ids.add(action_id)

        action_type = str(record.get("action_type") or "")
        resolved_mode = mode or config.get_agent_mode()
        msg_text = _format_hitl_message(record, mode=resolved_mode)
        keyboard = {
            "inline_keyboard": [
                [
                    {
                        "text": "✅ Approve & Dispatch",
                        "callback_data": f"hitl:approve:{action_id}:{action_type}",
                    },
                    {
                        "text": "❌ Reject",
                        "callback_data": f"hitl:reject:{action_id}:{action_type}",
                    },
                ]
            ]
        }
        return self._send_async_or_sync(
            msg_text, chat_id=prof["chat_id"], reply_markup=keyboard, non_blocking=non_blocking
        )

    def send_agent_notification(
        self,
        title: str,
        summary: str,
        priority: str = "normal",
        category: str = "doc_briefing",
        source_email_id: Optional[str] = None,
        non_blocking: bool = False,
    ) -> bool:
        """Send an informational / document-memory briefing alert to Telegram if enabled."""
        prof = config.get_telegram_profile()
        if not (prof["enabled"] and prof["configured"]):
            return False
        is_urgent = str(priority or "normal").lower() == "urgent"
        prefix = "🚨 URGENT AGENT NOTIFICATION 🚨" if is_urgent else "📌 Kairos Agent Notification"
        src_line = f"\nSource Email ID: {source_email_id}" if source_email_id else ""
        msg_text = (
            f"{prefix} ({config.get_agent_mode().upper()})\n"
            f"[{category.replace('_', ' ').title()}] {title}{src_line}\n\n"
            f"{summary[:3000]}"
        )
        return self._send_async_or_sync(msg_text, chat_id=prof["chat_id"], non_blocking=non_blocking)

    def verify_and_send_test(self) -> dict[str, Any]:
        """Verify bot token with getMe and send a greeting to the configured user chat."""
        prof = config.get_telegram_profile()
        if not prof["bot_token_present"]:
            return {
                "ok": False,
                "needs_user_start": False,
                "bot_username": self._bot_username,
                "detail": "Telegram Bot Token is not configured in .env.",
            }
        try:
            me = self._api("getMe")
            if isinstance(me, dict) and me.get("username"):
                self._bot_username = str(me["username"])
        except Exception as exc:
            self._last_error = str(exc)
            return {
                "ok": False,
                "needs_user_start": False,
                "bot_username": self._bot_username,
                "detail": f"Invalid Telegram Bot Token: {exc}",
            }

        if not prof["chat_id"]:
            return {
                "ok": False,
                "needs_user_start": False,
                "bot_username": self._bot_username,
                "detail": "Enter your Telegram User ID (from @userinfobot) first.",
            }

        greeting_name = prof["first_name"] or "there"
        try:
            self.send_message(
                f"🟢 Hey {greeting_name}! Kairos (@{self._bot_username}) is connected.\n\n"
                f"You'll receive interactive Approve / Reject cards for pending HITL emails & meetings here, "
                f"and you can message me directly anytime (try /status, /hitl, or ask me to check your schedule)."
            )
            self._last_error = None
            self.start()
            return {
                "ok": True,
                "needs_user_start": False,
                "bot_username": self._bot_username,
                "detail": f"Sent verification ping to {greeting_name} ({prof['chat_id']}) via @{self._bot_username}.",
            }
        except Exception as exc:
            err = str(exc)
            self._last_error = err
            needs_start = any(
                k in err.lower() for k in ("chat not found", "bot was blocked", "can't initiate", "forbidden")
            )
            return {
                "ok": False,
                "needs_user_start": needs_start,
                "bot_username": self._bot_username,
                "detail": (
                    f"Open Telegram, go to @{self._bot_username}, send /start once, and click Verify again ({err})."
                    if needs_start
                    else err
                ),
            }

    def _is_authorized(self, user_id: Any, chat_id: Any) -> bool:
        expected = str(config.get_telegram_profile()["chat_id"] or "").strip()
        if not expected:
            return False
        return str(user_id or "") == expected or str(chat_id or "") == expected

    def handle_update(self, update: dict[str, Any]) -> Optional[str]:
        """Process a single Telegram Bot API update (inline HITL button callback or agent chat message)."""
        if not isinstance(update, dict):
            return None

        if "callback_query" in update:
            cq = update["callback_query"] or {}
            cq_id = cq.get("id")
            from_id = (cq.get("from") or {}).get("id")
            msg = cq.get("message") or {}
            chat_id = (msg.get("chat") or {}).get("id")
            msg_id = msg.get("message_id")
            data = str(cq.get("data") or "")

            if not self._is_authorized(from_id, chat_id):
                if cq_id:
                    try:
                        self._api("answerCallbackQuery", {"callback_query_id": cq_id, "text": "Unauthorized user.", "show_alert": True})
                    except Exception:
                        pass
                return "unauthorized"

            if not data.startswith("hitl:"):
                return "ignored"

            parts = data.split(":", 3)
            decision = parts[1] if len(parts) > 1 else ""
            action_id = parts[2] if len(parts) > 2 else ""
            action_type = parts[3] if len(parts) > 3 else ""
            approval_status = "approved" if decision == "approve" else "rejected"

            if approval_status == "approved" and config.is_kill_switch_active():
                try:
                    self._api(
                        "answerCallbackQuery",
                        {
                            "callback_query_id": cq_id,
                            "text": "Blocked: Emergency Kill-Switch is active.",
                            "show_alert": True,
                        },
                    )
                except Exception:
                    pass
                return "blocked_kill_switch"

            svc = get_active_service()
            res = svc.confirm_and_dispatch_action(
                action_id=action_id,
                action_type=action_type,
                approval_status=approval_status,
            )
            status = res.get("status", "unknown")
            label = (
                f"✅ Approved & Dispatched ({action_id})"
                if status == "dispatched"
                else f"❌ Rejected ({action_id})"
                if status == "rejected"
                else f"⚠️ {res.get('error', status)}"
            )
            if cq_id:
                try:
                    self._api("answerCallbackQuery", {"callback_query_id": cq_id, "text": label[:180]})
                except Exception:
                    pass
            if chat_id and msg_id and status in ("dispatched", "rejected"):
                orig_text = str(msg.get("text") or "")
                try:
                    self._api(
                        "editMessageText",
                        {
                            "chat_id": chat_id,
                            "message_id": msg_id,
                            "text": f"{orig_text}\n\n{label}"[:4000],
                        },
                    )
                except Exception:
                    pass
            return status

        message = update.get("message") or {}
        text = str(message.get("text") or "").strip()
        if not text:
            return None

        from_user = message.get("from") or {}
        chat_id = str((message.get("chat") or {}).get("id") or "")
        user_id = str(from_user.get("id") or "")
        if not self._is_authorized(user_id, chat_id):
            try:
                self.send_message(
                    f"⛔ Unauthorized Telegram ID ({user_id}). Add this ID in Kairos Setup / Settings to authorize.",
                    chat_id=chat_id,
                )
            except Exception:
                pass
            return "unauthorized"

        prof = config.get_telegram_profile()
        first = prof.get("first_name") or from_user.get("first_name") or "there"
        mode = config.get_agent_mode()
        svc = get_active_service(mode)

        if text.startswith("/start"):
            pending_count = len([a for a in getattr(svc, "hitl_queue", []) if a.get("status") == "pending_approval"])
            self.send_message(
                f"Hey {first}! Green Kairos Slime is online in {mode.upper()} mode.\n"
                f"• Pending HITL approvals: {pending_count}\n"
                f"• Commands: /status, /hitl, /help\n"
                f"Or simply message me in natural language (e.g. 'Check my free slots tomorrow' or 'List unread emails').",
                chat_id=chat_id,
            )
            return "started"

        if text.startswith("/help"):
            self.send_message(
                "Kairos Telegram Commands:\n"
                "/status — View mode, watcher state & pending HITL count\n"
                "/hitl — Re-send pending approval buttons\n"
                "Or ask anything directly to run Kairos Agent Chat (stops safely at HITL approval).",
                chat_id=chat_id,
            )
            return "help"

        if text.startswith("/status"):
            from src.agent.watcher import get_watcher

            w = get_watcher().get_status()
            pending = [a for a in getattr(svc, "hitl_queue", []) if a.get("status") == "pending_approval"]
            self.send_message(
                f"📊 Kairos Status\n"
                f"• Mode: {mode.upper()}\n"
                f"• Watcher: {w.get('state', 'idle')}\n"
                f"• Processed Emails: {w.get('emails_processed_count', 0)}\n"
                f"• Pending HITL Queue: {len(pending)}\n"
                f"• Kill Switch: {'ACTIVE' if config.is_kill_switch_active() else 'Off'}",
                chat_id=chat_id,
            )
            return "status"

        if text.startswith("/hitl"):
            pending = [a for a in getattr(svc, "hitl_queue", []) if a.get("status") == "pending_approval"]
            if not pending:
                self.send_message("✅ No pending HITL items awaiting approval right now.", chat_id=chat_id)
                return "hitl_empty"
            # Force send inline cards for all pending items
            with self._lock:
                for a in pending:
                    self._notified_action_ids.discard(str(a.get("action_id", "")))
            for a in pending[:5]:
                self.notify_staged_action(a, mode=mode)
            return f"hitl_{len(pending)}"

        if config.is_kill_switch_active():
            self.send_message("⛔ Execution halted: Emergency Kill-Switch is active.", chat_id=chat_id)
            return "blocked_kill_switch"

        try:
            self._api("sendChatAction", {"chat_id": chat_id, "action": "typing"})
        except Exception:
            pass

        from src.agent.graph import run_agent_turn
        from src.agent.watcher import get_watcher

        watcher = get_watcher()
        tid = f"tg-{chat_id}"
        title = f"Telegram ({first}): {text[:44]}"
        res = run_agent_turn(
            user_message=text,
            thread_id=tid,
            mode=mode,
            on_step=lambda rt: watcher.upsert_run_trace(rt, title=title, trigger="telegram_bot"),
        )
        if res.get("run_trace"):
            watcher.upsert_run_trace(res["run_trace"], title=title, trigger="telegram_bot")

        reply_text = str(res.get("reply") or "Done.").strip()
        self.send_message(reply_text, chat_id=chat_id)
        for staged in res.get("staged_actions") or []:
            self.notify_staged_action(staged, mode=mode)
        return "chat_completed"

    def _poll_loop(self) -> None:
        while not self._stop_event.is_set():
            prof = config.get_telegram_profile()
            if not (prof["enabled"] and prof["configured"]):
                self._stop_event.wait(timeout=3.0)
                continue
            try:
                updates = self._api(
                    "getUpdates",
                    {
                        "offset": self._offset,
                        "timeout": 10,
                        "allowed_updates": ["message", "callback_query"],
                    },
                )
                self._last_error = None
                if isinstance(updates, list):
                    for upd in updates:
                        uid = int(upd.get("update_id", 0))
                        self._offset = max(self._offset, uid + 1)
                        try:
                            self.handle_update(upd)
                        except Exception as inner_exc:
                            self._last_error = str(inner_exc)
            except Exception as exc:
                self._last_error = str(exc)
                self._stop_event.wait(timeout=4.0)


_TELEGRAM_SERVICE: Optional[TelegramBotService] = None
_TG_LOCK = threading.Lock()


def get_telegram_service() -> TelegramBotService:
    """Return singleton TelegramBotService."""
    global _TELEGRAM_SERVICE
    with _TG_LOCK:
        if _TELEGRAM_SERVICE is None:
            _TELEGRAM_SERVICE = TelegramBotService()
        return _TELEGRAM_SERVICE
