"""Decoupled LangChain @tool wrappers resolving active adapter via Service Provider Pattern."""

from __future__ import annotations

from contextvars import ContextVar
from typing import Any, Optional

from langchain_core.tools import tool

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
    return {"status": "ok", "count": len(events), "events": events}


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
    return svc.stage_calendar_event(
        title=masked_title,
        start_time=start_time,
        end_time=end_time,
        attendees=attendees,
        description=masked_desc,
        replaces_event_id=replaces_event_id,
    )


def _impl_stage_email_draft(
    recipient: str,
    subject: str,
    body: str,
    thread_id: Optional[str] = None,
) -> dict[str, Any]:
    sec = validate_outbound_payload(
        text_fields=[subject, body],
        recipients=[recipient],
        canary_token=_get_canary(),
    )
    if not sec["allowed"]:
        return {"status": "blocked_security", "error": sec["reason"]}

    masked_subject, masked_body = sec["masked_texts"]
    svc = get_active_service()
    return svc.stage_email_draft(
        recipient=recipient,
        subject=masked_subject,
        body=masked_body,
        thread_id=thread_id,
    )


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
    return svc.cancel_calendar_event(event_id=event_id, reason=sec["masked_texts"][0])


# --- Canonical Planned Agent Tools ---

@tool
def fetch_unread_emails() -> dict[str, Any]:
    """Retrieve unprocessed incoming emails matching is:unread without querying historical archives."""
    return _impl_fetch_unread_emails()


@tool
def get_email_details(email_id: str) -> dict[str, Any]:
    """Read the full body, headers, and participant metadata for a target email ID."""
    return _impl_get_email_details(email_id)


@tool
def check_calendar_availability(
    start_time: str,
    end_time: Optional[str] = None,
    exclude_event_ids: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Check availability for [start_time, end_time], buffer padding, and daily/weekly caps.

    Pass `exclude_event_ids` when replacing/rescheduling existing event(s). On conflict or cap
    exhaustion, returns `conflicts`, `open_windows_on_date`, `suggested_slots`, and `next_available_day`
    in a single call so you do not need to probe multiple hours sequentially.
    """
    return _impl_check_calendar_availability(start_time, end_time, exclude_event_ids)


@tool
def list_calendar_events(date_str: Optional[str] = None) -> dict[str, Any]:
    """Query scheduled calendar agenda items, optionally filtered by YYYY-MM-DD."""
    return _impl_list_calendar_events(date_str)


@tool
def stage_calendar_event(
    title: str,
    start_time: str,
    end_time: str,
    attendees: list[str],
    description: str,
    replaces_event_id: Optional[str] = None,
) -> dict[str, Any]:
    """Stage a meeting creation payload into HITL (pending_approval).

    When rescheduling, pass `replaces_event_id` so the replacement booking and the old event's
    non-destructive HITL cancellation are staged together without executing until human approval.
    """
    return _impl_stage_calendar_event(
        title, start_time, end_time, attendees, description, replaces_event_id
    )


@tool
def stage_email_draft(
    recipient: str,
    subject: str,
    body: str,
    thread_id: Optional[str] = None,
) -> dict[str, Any]:
    """Stage an email reply or outreach into the HITL queue with status pending_approval."""
    return _impl_stage_email_draft(recipient, subject, body, thread_id)


@tool
def confirm_and_dispatch_action(
    action_id: str,
    action_type: str,
    approval_status: str,
) -> dict[str, Any]:
    """Execute an approved staged HITL action ('approved' or 'rejected') against the active adapter."""
    return _impl_confirm_and_dispatch_action(action_id, action_type, approval_status)


@tool
def cancel_calendar_event(event_id: str, reason: str) -> dict[str, Any]:
    """Stage a non-destructive pending_approval cancellation in the HITL queue (executes only after human approval)."""
    return _impl_cancel_calendar_event(event_id, reason)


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
