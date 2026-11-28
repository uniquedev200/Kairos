"""HITL notification channel stubs for Discord, Slack, Telegram, and WebUI."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseHITLNotifier(ABC):
    """Interface for dispatching pending HITL approval cards to external channels."""

    @abstractmethod
    def notify_pending_action(self, staged_action: dict[str, Any]) -> dict[str, Any]:
        """Deliver an approval prompt for a staged HITL item."""


class WebUIHITLNotifier(BaseHITLNotifier):
    """Built-in Streamlit WebUI HITL drawer notifier."""

    def notify_pending_action(self, staged_action: dict[str, Any]) -> dict[str, Any]:
        return {
            "channel": "webui",
            "delivered": True,
            "action_id": staged_action.get("action_id"),
            "message": "Queued in Streamlit HITL Approvals Drawer.",
        }


class SlackHITLNotifier(BaseHITLNotifier):
    """Stub for Slack Block Kit interactive approval webhook."""

    def __init__(self, webhook_url: str = "") -> None:
        self.webhook_url = webhook_url

    def notify_pending_action(self, staged_action: dict[str, Any]) -> dict[str, Any]:
        if not self.webhook_url:
            return {
                "channel": "slack",
                "delivered": False,
                "reason": "SLACK_WEBHOOK_URL not configured (stub).",
            }
        return {"channel": "slack", "delivered": True, "action_id": staged_action.get("action_id")}


class DiscordHITLNotifier(BaseHITLNotifier):
    """Stub for Discord interactive webhook embeds."""

    def __init__(self, webhook_url: str = "") -> None:
        self.webhook_url = webhook_url

    def notify_pending_action(self, staged_action: dict[str, Any]) -> dict[str, Any]:
        if not self.webhook_url:
            return {
                "channel": "discord",
                "delivered": False,
                "reason": "DISCORD_WEBHOOK_URL not configured (stub).",
            }
        return {"channel": "discord", "delivered": True, "action_id": staged_action.get("action_id")}


class TelegramHITLNotifier(BaseHITLNotifier):
    """Stub for Telegram Bot inline keyboard approvals."""

    def __init__(self, bot_token: str = "", chat_id: str = "") -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id

    def notify_pending_action(self, staged_action: dict[str, Any]) -> dict[str, Any]:
        if not (self.bot_token and self.chat_id):
            return {
                "channel": "telegram",
                "delivered": False,
                "reason": "TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not configured (stub).",
            }
        return {"channel": "telegram", "delivered": True, "action_id": staged_action.get("action_id")}
