"""Unit & API tests for Two-Way Telegram HITL approvals, agent chat routing, and secret hygiene."""

from __future__ import annotations

from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from src import config
from src.services.mock_service import get_mock_service
from src.services.telegram_bot import TelegramBotService


def test_telegram_hitl_notifications_inline_callbacks_and_authorization(monkeypatch):
    svc = get_mock_service()
    svc.reset_state()
    config.set_session_value("agent_mode", "demo")
    config.set_kill_switch(False)
    config.set_session_value("telegram_chat_id", "6817651844")
    config.set_session_value("telegram_first_name", "Suraj")
    config.set_session_value("telegram_enabled", True)
    config.set_session_value("telegram_bot_token", "dummy-test-token")
    config.set_session_value("approval_channels", ["Web UI Dashboard", "Telegram"])

    # Secret token must NEVER leak via runtime settings or API responses
    pub_settings = config.get_all_runtime_settings()
    assert "telegram_bot_token" not in pub_settings
    assert pub_settings["telegram_bot_configured"] is True

    tg = TelegramBotService()
    sent_calls: list[tuple[str, dict]] = []

    def _fake_api(method: str, payload=None, token=None):
        sent_calls.append((method, dict(payload or {})))
        if method == "getMe":
            return {"username": "Kairos_email_bot"}
        return {"message_id": 101}

    monkeypatch.setattr(tg, "_api", _fake_api)

    # 1. Stage a HITL event & notify Telegram with inline approve/reject buttons
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    staged = svc.stage_calendar_event(
        title="Telegram Reviewed Sync",
        start_time=f"{tomorrow}T11:00:00",
        end_time=f"{tomorrow}T11:30:00",
        attendees=["alex.investor@venture.com"],
        description="Sync agenda",
    )
    aid = staged["action_id"]
    assert tg.notify_staged_action(staged, mode="demo") is True
    # Deduplicated repeat send returns False
    assert tg.notify_staged_action(staged, mode="demo") is False
    msg_calls = [c for c in sent_calls if c[0] == "sendMessage"]
    assert len(msg_calls) == 1
    kb = msg_calls[0][1]["reply_markup"]["inline_keyboard"][0]
    assert kb[0]["callback_data"] == f"hitl:approve:{aid}:calendar_event"
    assert kb[1]["callback_data"] == f"hitl:reject:{aid}:calendar_event"

    # 2. Unauthorized Telegram user must be rejected cleanly
    unauth_res = tg.handle_update(
        {
            "callback_query": {
                "id": "cq_bad",
                "from": {"id": 99999999},
                "message": {"chat": {"id": 99999999}, "message_id": 1},
                "data": f"hitl:approve:{aid}:calendar_event",
            }
        }
    )
    assert unauth_res == "unauthorized"
    assert any(a["action_id"] == aid and a["status"] == "pending_approval" for a in svc.hitl_queue)

    # 3. Authorized user tapping Approve dispatches the HITL item cleanly
    ok_res = tg.handle_update(
        {
            "callback_query": {
                "id": "cq_ok",
                "from": {"id": 6817651844},
                "message": {"chat": {"id": 6817651844}, "message_id": 101, "text": "HITL card"},
                "data": f"hitl:approve:{aid}:calendar_event",
            }
        }
    )
    assert ok_res == "dispatched"
    assert any(a["action_id"] == aid and a["status"] == "dispatched" for a in svc.hitl_queue)


def test_telegram_chat_routing_and_setup_endpoints(monkeypatch):
    from src.server import app

    config.set_session_value("agent_mode", "demo")
    config.set_kill_switch(False)
    config.set_session_value("telegram_chat_id", "6817651844")
    config.set_session_value("telegram_first_name", "Suraj")
    config.set_session_value("telegram_enabled", True)
    config.set_session_value("telegram_bot_token", "dummy-test-token")

    tg = TelegramBotService()
    replies: list[str] = []
    monkeypatch.setattr(tg, "_api", lambda method, payload=None, token=None: {"ok": True})
    monkeypatch.setattr(tg, "send_message", lambda text, chat_id=None, reply_markup=None: replies.append(text) or {})

    assert tg.handle_update({"message": {"text": "/start", "chat": {"id": 6817651844}, "from": {"id": 6817651844, "first_name": "Suraj"}}}) == "started"
    assert "Hey Suraj!" in replies[-1]

    assert tg.handle_update({"message": {"text": "/status", "chat": {"id": 6817651844}, "from": {"id": 6817651844}}}) == "status"
    assert "Kairos Status" in replies[-1]

    # Natural language message routes through run_agent_turn
    monkeypatch.setattr(
        "src.agent.graph.run_agent_turn",
        lambda **kwargs: {
            "reply": "You have open slots at 10:00 and 15:00 tomorrow.",
            "staged_actions": [],
            "run_trace": {"run_id": "tg_run_1", "status": "completed", "steps": []},
        },
    )
    chat_res = tg.handle_update(
        {"message": {"text": "Check free slots tomorrow", "chat": {"id": 6817651844}, "from": {"id": 6817651844, "first_name": "Suraj"}}}
    )
    assert chat_res == "chat_completed"
    assert "10:00 and 15:00" in replies[-1]

    # FastAPI endpoints save onboarding/profile & never leak bot token
    client = TestClient(app)
    r_setup = client.post(
        "/api/integrations/telegram/setup",
        json={
            "chat_id": "6817651844",
            "first_name": "Suraj",
            "last_name": "Pradeep",
            "enabled": True,
            "verify": False,
        },
    )
    assert r_setup.status_code == 200
    body = r_setup.json()
    assert body["telegram"]["first_name"] == "Suraj"
    assert body["telegram"]["last_name"] == "Pradeep"
    assert "dummy-test-token" not in str(body)

    r_skip = client.post(
        "/api/integrations/messaging/preferences",
        json={"slack_enabled": True, "skipped": True, "messaging_onboarding_done": True},
    )
    assert r_skip.status_code == 200
    assert r_skip.json()["messaging"]["slack"]["enabled"] is True
    assert r_skip.json()["messaging"]["onboarding_done"] is True
