"""Decoupled LangChain @tool wrappers resolving active adapter via Service Provider Pattern."""

from __future__ import annotations

from contextvars import ContextVar
import re
import threading
from typing import Annotated, Any, Optional

from langchain_core.tools import tool
from pydantic import Field

from src import config
from src.security.guard import (
    screen_and_sanitize_attachments,
    screen_prompt_injection,
    validate_outbound_payload,
    wrap_untrusted_email,
)
from src.services.media_extractor import format_attachments_for_prompt
from src.services.mock_service import get_active_service

_EMAIL_ADDR_RE = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")

_ACTIVE_CANARY: ContextVar[Optional[str]] = ContextVar("active_canary", default=None)
_ACTIVE_PRIORITY: ContextVar[str] = ContextVar("active_priority", default="normal")
_ACTIVE_URGENCY_REASON: ContextVar[str] = ContextVar("active_urgency_reason", default="")
_ACTIVE_KNOWN_RECIPIENTS: ContextVar[Optional[set[str]]] = ContextVar(
    "active_known_recipients", default=None
)
_KNOWN_RECIPIENTS_LOCK = threading.Lock()


def extract_emails_from_obj(obj: Any) -> set[str]:
    """Recursively harvest verified lowercase email addresses from strings, dicts, or lists."""
    found: set[str] = set()
    if obj is None:
        return found
    if isinstance(obj, str):
        for m in _EMAIL_ADDR_RE.findall(obj):
            found.add(m.strip().lower())
        return found
    if isinstance(obj, dict):
        for v in obj.values():
            found.update(extract_emails_from_obj(v))
        return found
    if isinstance(obj, (list, tuple, set, frozenset)):
        for item in obj:
            found.update(extract_emails_from_obj(item))
    return found


def set_active_known_recipients(emails: Optional[set[str] | frozenset[str]]) -> None:
    """Bind a shared mutable set of verified recipients for the active turn (None disables check)."""
    if emails is None:
        _ACTIVE_KNOWN_RECIPIENTS.set(None)
    else:
        _ACTIVE_KNOWN_RECIPIENTS.set(
            {str(e).strip().lower() for e in emails if "@" in str(e)}
        )


def add_active_known_recipients(obj: Any) -> None:
    """Mutate the turn's shared recipient set in place so Pregel child contexts propagate discoveries."""
    cur = _ACTIVE_KNOWN_RECIPIENTS.get()
    if cur is None:
        return
    extra = extract_emails_from_obj(obj)
    if extra:
        with _KNOWN_RECIPIENTS_LOCK:
            cur.update(extra)


def set_active_canary(canary: Optional[str]) -> None:
    """Bind the current session canary token for outbound tool boundary checks."""
    _ACTIVE_CANARY.set(canary)


def set_active_urgency(priority: str = "normal", reason: str = "") -> None:
    """Bind urgency state of the active email/turn so HITL items & notifications inherit priority."""
    _ACTIVE_PRIORITY.set("urgent" if str(priority or "normal").lower() == "urgent" else "normal")
    _ACTIVE_URGENCY_REASON.set(str(reason or "").strip())


def _resolve_priority(priority: Optional[str] = None) -> tuple[str, str]:
    ctx_prio = _ACTIVE_PRIORITY.get()
    ctx_reason = _ACTIVE_URGENCY_REASON.get()
    if str(priority or "").strip().lower() == "urgent":
        return "urgent", ctx_reason or "Marked urgent by agent"
    if ctx_prio == "urgent":
        return "urgent", ctx_reason
    return "normal", ""


def _get_canary() -> Optional[str]:
    return _ACTIVE_CANARY.get() or config.get_session_value("canary_token", None)


def _sanitized_email_view(email: dict[str, Any]) -> dict[str, Any]:
    """Screen email body via Prompt Guard and wrap inside <untrusted_email_body> tags."""
    att_txt = "\n".join(str(a.get("extracted_text") or "") for a in (email.get("attachments") or []))
    guard = screen_prompt_injection(
        f"{email.get('subject', '')}\n{email.get('body', '')}\n{att_txt}",
        use_remote=bool(config.get_api_key("groq")),
    )
    out: dict[str, Any] = {
        "id": email["id"],
        "thread_id": email.get("thread_id"),
        "sender": email.get("sender"),
        "recipient": email.get("recipient"),
        "subject": email.get("subject"),
        "received_at": email.get("received_at"),
        "is_urgent": bool(email.get("is_urgent", False)),
        "security_screening": {
            "is_safe": guard.is_safe,
            "risk_score": guard.risk_score,
            "detector": guard.detector,
            "reason": guard.reason,
        },
        "isolated_content": wrap_untrusted_email(email),
    }
    if email.get("attachments"):
        out["attachments"] = [
            {
                "filename": a.get("filename"),
                "kind": a.get("kind") or a.get("mime_type"),
                "extractor": a.get("extractor"),
            }
            for a in email["attachments"]
        ]
    return out


# --- Shared implementation helpers (no duplicated logic) ---

def _impl_fetch_unread_emails() -> dict[str, Any]:
    if config.is_kill_switch_active():
        return {"status": "blocked_kill_switch", "error": "Emergency Kill-Switch is active."}
    svc = get_active_service()
    raw_emails = svc.fetch_unread_emails()
    screened = [_sanitized_email_view(e) for e in raw_emails]
    return {"status": "ok", "count": len(screened), "emails": screened}


def _impl_get_email_details(email_id: str) -> dict[str, Any]:
    if config.is_kill_switch_active():
        return {"status": "blocked_kill_switch", "error": "Emergency Kill-Switch is active."}
    svc = get_active_service()
    email = svc.get_email_details(email_id)
    if not email:
        return {"status": "not_found", "error": f"Email '{email_id}' not found."}
    result = _sanitized_email_view(email)
    result["headers"] = email.get("headers", {})
    return {"status": "ok", "email": result}


def _impl_read_email_attachments(
    email_id: str,
    filename: Optional[str] = None,
) -> dict[str, Any]:
    """Read & extract PDF/DOCX/text/image/audio attachments on an email via media_extractor + Prompt Guard."""
    if config.is_kill_switch_active():
        return {"status": "blocked_kill_switch", "error": "Emergency Kill-Switch is active."}
    svc = get_active_service()
    email = svc.get_email_details(email_id)
    if not email:
        return {"status": "not_found", "email_id": email_id, "error": f"Email '{email_id}' not found."}
    if email.get("attachments") and hasattr(svc, "hydrate_email_attachments") and not email.get("attachments_hydrated"):
        email = svc.hydrate_email_attachments(email, use_remote=bool(config.get_api_key("groq")))

    atts = list(email.get("attachments") or [])
    if filename:
        fn_low = filename.strip().lower()
        atts = [a for a in atts if fn_low in str(a.get("filename") or "").lower()]

    if not atts:
        return {
            "status": "empty",
            "email_id": email_id,
            "count": 0,
            "attachments": [],
            "note": "No matching attachments found on this email.",
        }

    att_ok, sanitized_atts, att_report = screen_and_sanitize_attachments(
        atts,
        subject=str(email.get("subject") or ""),
        use_remote=bool(config.get_api_key("groq")),
    )
    if not att_ok:
        guard_info = att_report.get("guard_result") or {}
        return {
            "status": "blocked_security",
            "email_id": email_id,
            "error": f"Attachment blocked by Prompt Guard: {guard_info.get('reason', 'Unsafe content')}",
            "security_screening": guard_info,
        }

    out_items = []
    for a in sanitized_atts:
        txt = str(a.get("extracted_text") or "").strip()
        out_items.append(
            {
                "filename": str(a.get("filename") or "attachment"),
                "mime_type": a.get("mime_type", ""),
                "kind": str(a.get("kind") or a.get("mime_type") or "document"),
                "extractor": a.get("extractor", "unknown"),
                "safety_status": a.get("safety_status", "clean"),
                "safety_altered": bool(a.get("safety_altered", False)),
                "char_count": len(txt),
                "isolated_content": format_attachments_for_prompt([a]),
            }
        )
    return {
        "status": "ok",
        "email_id": email_id,
        "count": len(out_items),
        "safety_status": att_report.get("status", "clean"),
        "is_urgent": bool(email.get("is_urgent", False)),
        "urgency_reason": email.get("urgency_reason", ""),
        "attachments": out_items,
    }


def _impl_check_calendar_availability(
    start_time: str,
    end_time: Optional[str] = None,
    exclude_event_ids: Optional[list[str]] = None,
) -> dict[str, Any]:
    if config.is_kill_switch_active():
        return {"status": "blocked_kill_switch", "error": "Emergency Kill-Switch is active."}
    svc = get_active_service()
    return svc.check_calendar_availability(
        start_time=start_time,
        end_time=end_time,
        exclude_event_ids=exclude_event_ids,
    )


def _impl_list_calendar_events(date_str: Optional[str] = None) -> dict[str, Any]:
    if config.is_kill_switch_active():
        return {"status": "blocked_kill_switch", "error": "Emergency Kill-Switch is active."}
    svc = get_active_service()
    events = svc.list_calendar_events(date_str=date_str)
    owner = config.get_owner_email().lower()
    for ev in events:
        if "external_attendees" not in ev:
            ev["external_attendees"] = [
                a for a in (ev.get("attendees") or []) if a and (not owner or a.strip().lower() != owner)
            ]
    return {"status": "ok", "count": len(events), "owner_email": config.get_owner_email(), "events": events}


def _impl_stage_calendar_event(
    title: str,
    start_time: str,
    end_time: str,
    attendees: list[str],
    description: str,
    replaces_event_id: Optional[str] = None,
    priority: str = "normal",
) -> dict[str, Any]:
    if not bool(config.get_session_value("calendar_write_access", True)):
        return {
            "status": "blocked_security",
            "error": "Calendar Write Access is disabled in Settings.",
        }
    sec = validate_outbound_payload(
        text_fields=[title, description],
        recipients=attendees,
        canary_token=_get_canary(),
    )
    if not sec["allowed"]:
        return {"status": "blocked_security", "error": sec["reason"]}

    known = _ACTIVE_KNOWN_RECIPIENTS.get()
    owner_low = (config.get_owner_email() or "").strip().lower()
    if known is not None:
        with _KNOWN_RECIPIENTS_LOCK:
            known_snap = set(known)
        ungrounded = [
            a
            for a in (attendees or [])
            if str(a or "").strip()
            and str(a).strip().lower() != owner_low
            and str(a).strip().lower() not in known_snap
        ]
        if ungrounded:
            return {
                "status": "ungrounded_recipient",
                "error": (
                    f"Blocked fabricated/unverified attendee(s) {ungrounded}: address not found in the "
                    "email, attached files, RAG history, calendar, or user prompt. Never invent addresses."
                ),
            }

    resolved_prio, urg_reason = _resolve_priority(priority)
    masked_title, masked_desc = sec["masked_texts"]
    svc = get_active_service()
    excl = [replaces_event_id] if replaces_event_id and str(replaces_event_id).strip().lower() not in ("none", "null", "") else None
    avail = svc.check_calendar_availability(
        start_time=start_time,
        end_time=end_time,
        exclude_event_ids=excl,
    )
    blocking_statuses = {
        "outside_work_hours",
        "protected_block",
        "non_working_day",
        "daily_cap_reached",
        "weekly_cap_reached",
    }
    policy_hits = [
        c for c in (avail.get("conflicts") or []) if c.get("status") in blocking_statuses
    ]
    if policy_hits:
        reasons = "; ".join(str(c.get("title") or c.get("status")) for c in policy_hits)
        return {
            "status": "blocked_policy",
            "error": (
                f"Cannot stage calendar event due to policy constraint(s): {reasons}. "
                "Do NOT stage a meeting here; call stage_email_draft to reply proposing suggested_slots instead."
            ),
            "conflicts": avail.get("conflicts", []),
            "open_windows_on_date": avail.get("open_windows_on_date", []),
            "suggested_slots": avail.get("suggested_slots", []),
        }
    res = svc.stage_calendar_event(
        title=masked_title,
        start_time=start_time,
        end_time=end_time,
        attendees=attendees,
        description=masked_desc,
        replaces_event_id=replaces_event_id,
        priority=resolved_prio,
        urgency_reason=urg_reason,
    )
    _notify_hitl_if_pending(res)
    return res


def _notify_hitl_if_pending(res: Any) -> None:
    """Push newly staged pending_approval actions to enabled external HITL bots (e.g. Telegram)."""
    if not isinstance(res, dict) or res.get("status") != "pending_approval":
        return
    if config._running_under_pytest():
        return
    try:
        from src.services.telegram_bot import get_telegram_service

        get_telegram_service().notify_staged_action(res, non_blocking=True)
    except Exception:
        pass


def _impl_stage_email_draft(
    recipient: str,
    subject: str,
    body: str,
    thread_id: Optional[str] = None,
    is_self_reminder: bool = False,
    priority: str = "normal",
) -> dict[str, Any]:
    owner_email = config.get_owner_email()
    if (
        not is_self_reminder
        and owner_email
        and recipient.strip().lower() == owner_email.strip().lower()
    ):
        return {
            "status": "validation_error",
            "error": (
                f"Recipient '{recipient}' is the authenticated account owner ({owner_email}). "
                "Address external replies/updates to the original email sender or the meeting's external_attendees instead "
                "(set is_self_reminder=True only if the user explicitly asked to email themselves)."
            ),
        }
    known = _ACTIVE_KNOWN_RECIPIENTS.get()
    norm_rec = recipient.strip().lower()
    with _KNOWN_RECIPIENTS_LOCK:
        is_known = known is None or norm_rec in known
    if known is not None and not is_self_reminder and not is_known:
        return {
            "status": "ungrounded_recipient",
            "error": (
                f"Blocked unverified recipient '{recipient}': address not found in the email, attached files, "
                "RAG history, calendar attendees, or user prompt. Never infer or fabricate addresses; only send "
                "to a third party if explicitly instructed with a verified email, otherwise reply to the sender "
                "via `stage_email_draft` or notify the user via `send_agent_notification`."
            ),
        }

    sec = validate_outbound_payload(
        text_fields=[subject, body],
        recipients=[recipient],
        canary_token=_get_canary(),
    )
    if not sec["allowed"]:
        return {"status": "blocked_security", "error": sec["reason"]}

    resolved_prio, urg_reason = _resolve_priority(priority)
    masked_subject, masked_body = sec["masked_texts"]
    svc = get_active_service()
    res = svc.stage_email_draft(
        recipient=recipient,
        subject=masked_subject,
        body=masked_body,
        thread_id=thread_id,
        priority=resolved_prio,
        urgency_reason=urg_reason,
    )
    _notify_hitl_if_pending(res)
    return res


def _impl_confirm_and_dispatch_action(
    action_id: str,
    action_type: str,
    approval_status: str,
) -> dict[str, Any]:
    if config.is_kill_switch_active():
        return {"status": "blocked_kill_switch", "error": "Emergency Kill-Switch is active."}
    svc = get_active_service()
    return svc.confirm_and_dispatch_action(
        action_id=action_id,
        action_type=action_type,
        approval_status=approval_status,
    )


def _impl_cancel_calendar_event(event_id: str, reason: str, priority: str = "normal") -> dict[str, Any]:
    if not bool(config.get_session_value("calendar_delete_access", True)):
        return {
            "status": "blocked_security",
            "error": "Calendar Delete / Modify Access is disabled in Settings.",
        }
    sec = validate_outbound_payload(
        text_fields=[reason],
        recipients=[],
        canary_token=_get_canary(),
    )
    if not sec["allowed"]:
        return {"status": "blocked_security", "error": sec["reason"]}
    resolved_prio, urg_reason = _resolve_priority(priority)
    svc = get_active_service()
    res = svc.cancel_calendar_event(
        event_id=event_id,
        reason=sec["masked_texts"][0],
        priority=resolved_prio,
        urgency_reason=urg_reason,
    )
    _notify_hitl_if_pending(res)
    return res


def _impl_send_agent_notification(
    title: str,
    summary: str,
    category: str = "doc_briefing",
    priority: str = "normal",
    remember_in_rag: bool = False,
    source_email_id: Optional[str] = None,
) -> dict[str, Any]:
    if config.is_kill_switch_active():
        return {"status": "blocked_kill_switch", "error": "Emergency Kill-Switch is active."}
    sec = validate_outbound_payload(
        text_fields=[title, summary],
        recipients=[],
        canary_token=_get_canary(),
    )
    if not sec["allowed"]:
        return {"status": "blocked_security", "error": sec["reason"]}

    resolved_prio, urg_reason = _resolve_priority(priority)
    masked_title, masked_summary = sec["masked_texts"]

    from src.agent.watcher import get_watcher

    notif = get_watcher().record_agent_notification(
        title=masked_title,
        summary=masked_summary,
        category=category,
        priority=resolved_prio,
        urgency_reason=urg_reason,
        source_email_id=source_email_id,
        remembered_in_rag=bool(remember_in_rag),
    )

    remembered = False
    if remember_in_rag and not config._running_under_pytest():
        try:
            from datetime import datetime as _dt
            from src.agent.rag import ingest_verified_email

            remembered = ingest_verified_email(
                {
                    "id": f"note_{source_email_id or notif['id']}",
                    "thread_id": f"note-{source_email_id or notif['id']}",
                    "sender": "kairos-memory",
                    "recipient": config.get_owner_email() or "owner",
                    "subject": masked_title,
                    "date": _dt.now().isoformat(timespec="seconds"),
                    "body": masked_summary,
                }
            )
        except Exception:
            remembered = False

    telegram_sent = False
    telegram_error = None
    if not config._running_under_pytest():
        try:
            from src.services.telegram_bot import get_telegram_service

            tg = get_telegram_service()
            telegram_sent = tg.send_agent_notification(
                title=masked_title,
                summary=masked_summary,
                priority=resolved_prio,
                category=category,
                source_email_id=source_email_id,
                non_blocking=False,
            )
            if not telegram_sent:
                telegram_error = tg._last_error
        except Exception as exc:
            telegram_sent = False
            telegram_error = str(exc)

    res: dict[str, Any] = {
        "status": "notified",
        "notification_id": notif["id"],
        "title": masked_title,
        "priority": resolved_prio,
        "remembered_in_rag": remembered,
        "telegram_sent": telegram_sent,
    }
    if telegram_error:
        res["telegram_error"] = telegram_error
    return res


# --- Canonical Planned Agent Tools ---

@tool
def fetch_unread_emails() -> dict[str, Any]:
    """Fetch unread inbox emails."""
    return _impl_fetch_unread_emails()


@tool
def get_email_details(email_id: str) -> dict[str, Any]:
    """Fetch full body and headers for email_id."""
    return _impl_get_email_details(email_id)


@tool
def read_email_attachments(
    email_id: Annotated[str, Field(description="Target email ID.")],
    filename: Annotated[Optional[str], Field(description="Optional filename filter.")] = None,
) -> dict[str, Any]:
    """Read & extract text/OCR/transcript from attached docs/images/audio on email_id."""
    return _impl_read_email_attachments(email_id, filename)


@tool
def check_calendar_availability(
    start_time: Annotated[str, Field(description="Naive local ISO-8601 start, e.g. 2026-11-29T19:00:00.")],
    end_time: Annotated[Optional[str], Field(description="Naive local ISO-8601 end; defaults to start + default duration.")] = None,
    exclude_event_ids: Annotated[Optional[list[str]], Field(description="Event IDs being replaced/cancelled.")] = None,
) -> dict[str, Any]:
    """Check slot availability, buffer, daily/weekly caps, conflicts, open windows, and suggested slots."""
    return _impl_check_calendar_availability(start_time, end_time, exclude_event_ids)


@tool
def list_calendar_events(
    date_str: Annotated[Optional[str], Field(description="Optional YYYY-MM-DD filter.")] = None,
) -> dict[str, Any]:
    """List scheduled events with id, times, and external_attendees."""
    return _impl_list_calendar_events(date_str)


@tool
def stage_calendar_event(
    title: Annotated[str, Field(description="Meeting title.")],
    start_time: Annotated[str, Field(description="Naive local ISO-8601 start.")],
    end_time: Annotated[str, Field(description="Naive local ISO-8601 end.")],
    attendees: Annotated[list[str], Field(description="Attendee emails.")],
    description: Annotated[str, Field(description="Brief agenda.")],
    replaces_event_id: Annotated[Optional[str], Field(description="Old event ID if rescheduling.")] = None,
    priority: Annotated[str, Field(description="'urgent' or 'normal'.")] = "normal",
) -> dict[str, Any]:
    """Stage meeting creation (and optional linked cancellation) into HITL pending_approval."""
    return _impl_stage_calendar_event(
        title, start_time, end_time, attendees, description, replaces_event_id, priority
    )


@tool
def stage_email_draft(
    recipient: Annotated[str, Field(description="External recipient email (not account owner unless is_self_reminder=True).")],
    subject: Annotated[str, Field(description="Subject line.")],
    body: Annotated[str, Field(description="Email body written as owner.")],
    thread_id: Annotated[Optional[str], Field(description="Thread ID for replies.")] = None,
    is_self_reminder: Annotated[bool, Field(description="True only if user asked to email self.")] = False,
    priority: Annotated[str, Field(description="'urgent' or 'normal'.")] = "normal",
) -> dict[str, Any]:
    """Stage outbound email draft into HITL pending_approval."""
    return _impl_stage_email_draft(recipient, subject, body, thread_id, is_self_reminder, priority)


@tool
def confirm_and_dispatch_action(
    action_id: str,
    action_type: str,
    approval_status: str,
) -> dict[str, Any]:
    """Dispatch or reject a staged HITL action."""
    return _impl_confirm_and_dispatch_action(action_id, action_type, approval_status)


@tool
def cancel_calendar_event(
    event_id: str,
    reason: str,
    priority: Annotated[str, Field(description="'urgent' or 'normal'.")] = "normal",
) -> dict[str, Any]:
    """Stage calendar cancellation into HITL pending_approval."""
    return _impl_cancel_calendar_event(event_id, reason, priority)


@tool
def send_agent_notification(
    title: Annotated[str, Field(description="Short briefing title.")],
    summary: Annotated[str, Field(description="Concise explanation or summary of doc/media/email findings.")],
    category: Annotated[str, Field(description="doc_briefing | memory_note | urgent_alert | general")] = "doc_briefing",
    priority: Annotated[str, Field(description="'urgent' or 'normal'.")] = "normal",
    remember_in_rag: Annotated[bool, Field(description="True if requested to remember/store this note for future recall.")] = False,
    source_email_id: Annotated[Optional[str], Field(description="Email ID this note came from.")] = None,
) -> dict[str, Any]:
    """Notify user in UI & Telegram (and optionally store verified memory in RAG) for doc/media explanations."""
    return _impl_send_agent_notification(title, summary, category, priority, remember_in_rag, source_email_id)


@tool
def query_email_history_tool(
    query: Annotated[str, Field(description="Search text or question about prior threads, received/sent emails, or commitments.")],
    sender: Annotated[Optional[str], Field(description="Optional email address to filter received/sent correspondence.")] = None,
) -> str:
    """Search actual mailbox received/sent emails, pending drafts, and indexed RAG email history."""
    from src.agent.rag import retrieve_email_context

    if config.is_kill_switch_active():
        return "Blocked: Emergency Kill-Switch is active."

    svc = get_active_service()
    target = str(sender or "").strip().lower()
    if not target:
        m = _EMAIL_ADDR_RE.search(str(query or ""))
        if m:
            target = m.group(0).strip().lower()

    lines: list[str] = []
    # 1. Inspect actual active mailbox (MockSandboxService or GoogleWorkspaceLiveService)
    received: list[dict[str, Any]] = []
    sent: list[dict[str, Any]] = []
    pending_drafts: list[dict[str, Any]] = []

    if hasattr(svc, "emails") and hasattr(svc, "sent_emails"):
        received = list(getattr(svc, "emails", []) or [])
        sent = list(getattr(svc, "sent_emails", []) or [])
    elif hasattr(svc, "fetch_recent_emails_for_rag"):
        try:
            snap = svc.get_state_snapshot() if hasattr(svc, "get_state_snapshot") else {}
            recent = svc.fetch_recent_emails_for_rag(
                limit=10,
                contact_emails=[target] if target else None,
            )
            owner = config.get_owner_email("live").lower()
            for em in recent:
                s_low = str(em.get("sender") or "").lower()
                if owner and owner in s_low:
                    sent.append(em)
                else:
                    received.append(em)
            if not sent and isinstance(snap, dict):
                sent = list(snap.get("sent_emails") or [])
        except Exception:
            pass

    for item in list(getattr(svc, "hitl_queue", []) or []):
        if item.get("action_type") == "email_draft" and item.get("status") == "pending_approval":
            pending_drafts.append(item)

    def _matches_target(rec: dict[str, Any], *fields: str) -> bool:
        if not target:
            return True
        return any(target in str(rec.get(f) or "").lower() for f in fields)

    rec_filtered = [e for e in received if _matches_target(e, "sender", "recipient")]
    sent_filtered = [s for s in sent if _matches_target(s, "recipient", "sender")]

    lines.append(f"=== ACTUAL MAILBOX RECEIVED ({len(rec_filtered)}) ===")
    if not rec_filtered:
        lines.append("(none)")
    for e in rec_filtered[:10]:
        lines.append(
            f"- id={e.get('id')} | from={e.get('sender')} | date={e.get('received_at') or e.get('date', '')} "
            f"| subject={e.get('subject') or '(no subject)'} | unread={e.get('is_unread', False)} "
            f"| preview={str(e.get('body') or '')[:140]!r}"
        )

    lines.append(f"\n=== ACTUAL MAILBOX SENT ({len(sent_filtered)}) ===")
    if not sent_filtered:
        lines.append("(none)")
    for s in sent_filtered[:10]:
        lines.append(
            f"- id={s.get('id')} | to={s.get('recipient')} | date={s.get('sent_at') or s.get('date', '')} "
            f"| subject={s.get('subject') or '(no subject)'} | preview={str(s.get('body') or '')[:140]!r}"
        )

    if pending_drafts:
        lines.append(f"\n=== PENDING HITL EMAIL DRAFTS ({len(pending_drafts)}) ===")
        for d in pending_drafts[:6]:
            p = d.get("payload") or {}
            if target and target not in str(p.get("recipient") or "").lower():
                continue
            lines.append(
                f"- action_id={d.get('action_id')} | to={p.get('recipient')} | subject={p.get('subject')} | status=pending_approval"
            )

    rag_ctx = retrieve_email_context({"body": query, "sender": target})
    lines.append(f"\n{rag_ctx}")
    lines.append("\nSTRICT RULE: Report ONLY emails listed above. Never invent email IDs, subjects, dates, or messages.")
    return "\n".join(lines)


# --- Section 3 *_tool aliases sharing identical logic ---

@tool
def fetch_unread_emails_tool() -> dict[str, Any]:
    """Retrieve unprocessed incoming emails matching is:unread."""
    return _impl_fetch_unread_emails()


@tool
def check_calendar_availability_tool(start_time: str, end_time: str) -> dict[str, Any]:
    """Evaluate calendar slot availability for start_time..end_time."""
    return _impl_check_calendar_availability(start_time, end_time)


@tool
def stage_meeting_booking_tool(
    title: str,
    start_time: str,
    end_time: str,
    attendees: list[str],
    description: str,
) -> dict[str, Any]:
    """Stage a meeting booking into the HITL approval queue."""
    return _impl_stage_calendar_event(title, start_time, end_time, attendees, description)


@tool
def stage_email_reply_tool(
    recipient: str,
    subject: str,
    body: str,
    thread_id: Optional[str] = None,
) -> dict[str, Any]:
    """Stage an email reply draft into the HITL approval queue."""
    return _impl_stage_email_draft(recipient, subject, body, thread_id)


@tool
def cancel_meeting_tool(event_id: str, reason: str) -> dict[str, Any]:
    """Stage an event cancellation into the HITL approval queue."""
    return _impl_cancel_calendar_event(event_id, reason)
