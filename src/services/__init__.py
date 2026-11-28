"""Service Provider Pattern interfaces and adapters."""

from src.services.base import BaseCalendarService, BaseEmailService
from src.services.live_stubs import (
    GmailServiceStub,
    GoogleCalendarServiceStub,
    LiveServiceBundle,
    MicrosoftCalendarServiceStub,
    OutlookEmailServiceStub,
)
from src.services.mock_service import MockSandboxService, get_active_service, get_mock_service

__all__ = [
    "BaseEmailService",
    "BaseCalendarService",
    "MockSandboxService",
    "LiveServiceBundle",
    "GmailServiceStub",
    "OutlookEmailServiceStub",
    "GoogleCalendarServiceStub",
    "MicrosoftCalendarServiceStub",
    "get_mock_service",
    "get_active_service",
]
