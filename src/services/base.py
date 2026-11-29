"""Abstract base classes for decoupled Email and Calendar providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional


def sort_hitl_queue(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Prioritize pending_approval items marked 'urgent' at the top while keeping chronological order."""
    def _rank(item: dict[str, Any]) -> tuple[int, int]:
        is_pending = 0 if item.get("status") == "pending_approval" else 1
        is_urgent = 0 if str(item.get("priority", "normal")).lower() == "urgent" else 1
        return (is_pending, is_urgent)

    return sorted(items, key=_rank)


class BaseEmailService(ABC):
    """Abstract interface for email inbox, drafting, and dispatch operations."""

    @abstractmethod
    def fetch_unread_emails(self) -> list[dict[str, Any]]:
        """Retrieve unprocessed incoming emails matching is:unread."""

    @abstractmethod
    def get_email_details(self, email_id: str) -> Optional[dict[str, Any]]:
        """Return full body, headers, and participant metadata for a target message."""

    def hydrate_email_attachments(
        self,
        email: dict[str, Any],
        use_remote: Optional[bool] = None,
    ) -> dict[str, Any]:
        """Lazily hydrate attachment contents when attachments exist (no-op by default)."""
        return email

    @abstractmethod
    def stage_email_draft(
        self,
        recipient: str,
        subject: str,
        body: str,
        thread_id: Optional[str] = None,
        priority: str = "normal",
        urgency_reason: str = "",
    ) -> dict[str, Any]:
        """Stage an email reply or outreach into the HITL queue with status pending_approval."""

    @abstractmethod
    def send_staged_email(self, action_id: str) -> dict[str, Any]:
        """Dispatch an approved staged email draft."""


class BaseCalendarService(ABC):
    """Abstract interface for calendar queries, conflict checks, and HITL mutations."""

    @abstractmethod
    def check_calendar_availability(
        self,
        start_time: str,
        end_time: Optional[str] = None,
        buffer_minutes: Optional[int] = None,
        exclude_event_ids: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        """Evaluate slot availability, accounting for confirmed events, tentative holds, and buffer padding."""

    @abstractmethod
    def list_calendar_events(self, date_str: Optional[str] = None) -> list[dict[str, Any]]:
        """Query scheduled agenda items, optionally filtered by YYYY-MM-DD."""

    @abstractmethod
    def stage_calendar_event(
        self,
        title: str,
        start_time: str,
        end_time: str,
        attendees: list[str],
        description: str,
        replaces_event_id: Optional[str] = None,
        priority: str = "normal",
        urgency_reason: str = "",
    ) -> dict[str, Any]:
        """Validate parameters and stage a meeting creation payload into the HITL queue."""

    @abstractmethod
    def cancel_calendar_event(
        self,
        event_id: str,
        reason: str,
        priority: str = "normal",
        urgency_reason: str = "",
    ) -> dict[str, Any]:
        """Stage an event cancellation into the HITL queue with status pending_approval."""

    @abstractmethod
    def confirm_and_dispatch_action(
        self,
        action_id: str,
        action_type: str,
        approval_status: str,
    ) -> dict[str, Any]:
        """Execute an approved staged action or mark it rejected."""
