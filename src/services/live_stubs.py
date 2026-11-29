"""Production OAuth2 / REST API stubs for Gmail, Outlook, Google Calendar, and MS Calendar."""

from __future__ import annotations

from typing import Any, Optional

from src.services.base import BaseCalendarService, BaseEmailService


class LiveConfigurationError(RuntimeError):
    """Raised when Live Mode is invoked without configured OAuth2 credentials."""


class GmailServiceStub(BaseEmailService):
    """Stub for Google Gmail REST API v1."""

    GUIDANCE = (
        "Gmail Live Mode requires OAuth2 client credentials (`GOOGLE_CLIENT_ID`, "
        "`GOOGLE_CLIENT_SECRET`, and an authorized `token.json` with `gmail.readonly` "
        "and `gmail.compose` scopes). Switch to Demo Mode for zero-credential sandbox execution."
    )

    def fetch_unread_emails(self) -> list[dict[str, Any]]:
        raise LiveConfigurationError(self.GUIDANCE)

    def get_email_details(self, email_id: str) -> Optional[dict[str, Any]]:
        raise LiveConfigurationError(self.GUIDANCE)

    def stage_email_draft(
        self,
        recipient: str,
        subject: str,
        body: str,
        thread_id: Optional[str] = None,
        priority: str = "normal",
        urgency_reason: str = "",
    ) -> dict[str, Any]:
        raise LiveConfigurationError(self.GUIDANCE)

    def send_staged_email(self, action_id: str) -> dict[str, Any]:
        raise LiveConfigurationError(self.GUIDANCE)


class OutlookEmailServiceStub(BaseEmailService):
    """Stub for Microsoft Graph Mail API."""

    GUIDANCE = (
        "Outlook Live Mode requires Azure AD app registration (`MS_CLIENT_ID`, "
        "`MS_TENANT_ID`, `MS_CLIENT_SECRET`) with `Mail.Read` and `Mail.ReadWrite` permissions."
    )

    def fetch_unread_emails(self) -> list[dict[str, Any]]:
        raise LiveConfigurationError(self.GUIDANCE)

    def get_email_details(self, email_id: str) -> Optional[dict[str, Any]]:
        raise LiveConfigurationError(self.GUIDANCE)

    def stage_email_draft(
        self,
        recipient: str,
        subject: str,
        body: str,
        thread_id: Optional[str] = None,
        priority: str = "normal",
        urgency_reason: str = "",
    ) -> dict[str, Any]:
        raise LiveConfigurationError(self.GUIDANCE)

    def send_staged_email(self, action_id: str) -> dict[str, Any]:
        raise LiveConfigurationError(self.GUIDANCE)


class GoogleCalendarServiceStub(BaseCalendarService):
    """Stub for Google Calendar API v3."""

    GUIDANCE = (
        "Google Calendar Live Mode requires OAuth2 credentials with `calendar.events` "
        "and `calendar.readonly` scopes."
    )

    def check_calendar_availability(
        self,
        start_time: str,
        end_time: Optional[str] = None,
        buffer_minutes: Optional[int] = None,
        exclude_event_ids: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        raise LiveConfigurationError(self.GUIDANCE)

    def list_calendar_events(self, date_str: Optional[str] = None) -> list[dict[str, Any]]:
        raise LiveConfigurationError(self.GUIDANCE)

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
        raise LiveConfigurationError(self.GUIDANCE)

    def cancel_calendar_event(
        self,
        event_id: str,
        reason: str,
        priority: str = "normal",
        urgency_reason: str = "",
    ) -> dict[str, Any]:
        raise LiveConfigurationError(self.GUIDANCE)

    def confirm_and_dispatch_action(
        self,
        action_id: str,
        action_type: str,
        approval_status: str,
    ) -> dict[str, Any]:
        raise LiveConfigurationError(self.GUIDANCE)


class MicrosoftCalendarServiceStub(BaseCalendarService):
    """Stub for Microsoft Graph Calendar API."""

    GUIDANCE = (
        "Microsoft Calendar Live Mode requires Azure AD `Calendars.ReadWrite` Graph API credentials."
    )

    def check_calendar_availability(
        self,
        start_time: str,
        end_time: Optional[str] = None,
        buffer_minutes: Optional[int] = None,
        exclude_event_ids: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        raise LiveConfigurationError(self.GUIDANCE)

    def list_calendar_events(self, date_str: Optional[str] = None) -> list[dict[str, Any]]:
        raise LiveConfigurationError(self.GUIDANCE)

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
        raise LiveConfigurationError(self.GUIDANCE)

    def cancel_calendar_event(
        self,
        event_id: str,
        reason: str,
        priority: str = "normal",
        urgency_reason: str = "",
    ) -> dict[str, Any]:
        raise LiveConfigurationError(self.GUIDANCE)

    def confirm_and_dispatch_action(
        self,
        action_id: str,
        action_type: str,
        approval_status: str,
    ) -> dict[str, Any]:
        raise LiveConfigurationError(self.GUIDANCE)


class LiveServiceBundle(BaseEmailService, BaseCalendarService):
    """Combined Live Mode adapter delegating to live Google OAuth services or configured stubs."""

    def __init__(self, provider: str = "google") -> None:
        self.provider = provider.lower()
        if self.provider == "microsoft":
            self._email: BaseEmailService = OutlookEmailServiceStub()
            self._calendar: BaseCalendarService = MicrosoftCalendarServiceStub()
        else:
            from src.services.google_oauth import is_google_oauth_connected

            if is_google_oauth_connected():
                from src.services.google_live import get_google_live_service

                live_svc = get_google_live_service()
                self._email = live_svc
                self._calendar = live_svc
            else:
                self._email = GmailServiceStub()
                self._calendar = GoogleCalendarServiceStub()

    def fetch_unread_emails(self) -> list[dict[str, Any]]:
        return self._email.fetch_unread_emails()

    def get_email_details(self, email_id: str) -> Optional[dict[str, Any]]:
        return self._email.get_email_details(email_id)

    def hydrate_email_attachments(
        self,
        email: dict[str, Any],
        use_remote: Optional[bool] = None,
    ) -> dict[str, Any]:
        return self._email.hydrate_email_attachments(email, use_remote=use_remote)

    def stage_email_draft(
        self,
        recipient: str,
        subject: str,
        body: str,
        thread_id: Optional[str] = None,
        priority: str = "normal",
        urgency_reason: str = "",
    ) -> dict[str, Any]:
        return self._email.stage_email_draft(
            recipient,
            subject,
            body,
            thread_id,
            priority=priority,
            urgency_reason=urgency_reason,
        )

    def send_staged_email(self, action_id: str) -> dict[str, Any]:
        return self._email.send_staged_email(action_id)

    def check_calendar_availability(
        self,
        start_time: str,
        end_time: Optional[str] = None,
        buffer_minutes: Optional[int] = None,
        exclude_event_ids: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        return self._calendar.check_calendar_availability(
            start_time, end_time, buffer_minutes, exclude_event_ids
        )

    def list_calendar_events(self, date_str: Optional[str] = None) -> list[dict[str, Any]]:
        return self._calendar.list_calendar_events(date_str)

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
        return self._calendar.stage_calendar_event(
            title,
            start_time,
            end_time,
            attendees,
            description,
            replaces_event_id,
            priority=priority,
            urgency_reason=urgency_reason,
        )

    def cancel_calendar_event(
        self,
        event_id: str,
        reason: str,
        priority: str = "normal",
        urgency_reason: str = "",
    ) -> dict[str, Any]:
        return self._calendar.cancel_calendar_event(
            event_id,
            reason,
            priority=priority,
            urgency_reason=urgency_reason,
        )

    def confirm_and_dispatch_action(
        self,
        action_id: str,
        action_type: str,
        approval_status: str,
    ) -> dict[str, Any]:
        return self._calendar.confirm_and_dispatch_action(action_id, action_type, approval_status)
