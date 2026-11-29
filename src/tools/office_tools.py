"""Decoupled LangChain @tool wrappers resolving active adapter via Service Provider Pattern."""

from __future__ import annotations

from contextvars import ContextVar
from typing import Annotated, Any, Optional

from langchain_core.tools import tool
from pydantic import Field

from src import config
from src.security.guard import (
    screen_prompt_injection,
    validate_outbound_payload,
    wrap_untrusted_email,
)
from src.services.mock_service import get_active_service

_ACTIVE_CANARY: ContextVar[Optional[str]] = ContextVar("active_canary", default=None)


def set_active_canary(canary: Optional[str]) -> None:
    """Bind the current session canary token for outbound tool boundary checks."""
    _ACTIVE_CANARY.set(canary)


def _get_canary() -> Optional[str]:
    return _ACTIVE_CANARY.get() or config.get_session_value("canary_token", None)


def _sanitized_email_view(email: dict[str, Any]) -> dict[str, Any]:
    """Screen email body via Prompt Guard and wrap inside <untrusted_email_body> tags."""
    guard = screen_prompt_injection(
        f"{email.get('subject', '')}\n{email.get('body', '')}",
        use_remote=bool(config.get_api_key("groq")),
    )
    return {
        "id": email["id"],
        "thread_id": email.get("thread_id"),
        "sender": email.get("sender"),
        "recipient": email.get("recipient"),
        "subject": email.get("subject"),
        "received_at": email.get("received_at"),
        "security_screening": {
            "is_safe": guard.is_safe,
            "risk_score": guard.risk_score,
            "detector": guard.detector,
            "reason": guard.reason,
        },
        "isolated_content": wrap_untrusted_email(email),
    }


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

    masked_title, masked_desc = sec["masked_texts"]
    svc = get_active_service()
    res = svc.stage_calendar_event(
        title=masked_title,
        start_time=start_time,
        end_time=end_time,
        attendees=attendees,
        description=masked_desc,
        replaces_event_id=replaces_event_id,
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

        get_telegram_service().notify_staged_action(res)
    except Exception:
        pass


def _impl_stage_email_draft(
    recipient: str,
    subject: str,
    body: str,
    thread_id: Optional[str] = None,
    is_self_reminder: bool = False,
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
    sec = validate_outbound_payload(
        text_fields=[subject, body],
        recipients=[recipient],
        canary_token=_get_canary(),
    )
    if not sec["allowed"]:
        return {"status": "blocked_security", "error": sec["reason"]}

    masked_subject, masked_body = sec["masked_texts"]
    svc = get_active_service()
    res = svc.stage_email_draft(
        recipient=recipient,
        subject=masked_subject,
        body=masked_body,
        thread_id=thread_id,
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


def _impl_cancel_calendar_event(event_id: str, reason: str) -> dict[str, Any]:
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
    svc = get_active_service()
    res = svc.cancel_calendar_event(event_id=event_id, reason=sec["masked_texts"][0])
    _notify_hitl_if_pending(res)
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
) -> dict[str, Any]:
    """Stage meeting creation (and optional linked cancellation) into HITL pending_approval."""
    return _impl_stage_calendar_event(
        title, start_time, end_time, attendees, description, replaces_event_id
    )


@tool
def stage_email_draft(
    recipient: Annotated[str, Field(description="External recipient email (not account owner unless is_self_reminder=True).")],
    subject: Annotated[str, Field(description="Subject line.")],
    body: Annotated[str, Field(description="Email body written as owner.")],
    thread_id: Annotated[Optional[str], Field(description="Thread ID for replies.")] = None,
    is_self_reminder: Annotated[bool, Field(description="True only if user asked to email self.")] = False,
) -> dict[str, Any]:
    """Stage outbound email draft into HITL pending_approval."""
    return _impl_stage_email_draft(recipient, subject, body, thread_id, is_self_reminder)


@tool
def confirm_and_dispatch_action(
    action_id: str,
    action_type: str,
    approval_status: str,
) -> dict[str, Any]:
    """Dispatch or reject a staged HITL action."""
    return _impl_confirm_and_dispatch_action(action_id, action_type, approval_status)


@tool
def cancel_calendar_event(event_id: str, reason: str) -> dict[str, Any]:
    """Stage calendar cancellation into HITL pending_approval."""
    return _impl_cancel_calendar_event(event_id, reason)


@tool
def query_email_history_tool(
    query: Annotated[str, Field(description="Search text or question about prior threads or commitments.")],
    sender: Annotated[Optional[str], Field(description="Optional sender email to scope search.")] = None,
) -> str:
    """Search past email threads and scheduling commitments via two-tier RAG."""
    from src.agent.rag import retrieve_email_context

    return retrieve_email_context({"body": query, "sender": sender or ""})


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
