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


def test_telegram_html_formatting_strips_asterisks_and_handles_graceful_errors(monkeypatch):
    from src.services.telegram_bot import format_telegram_html

    # 1. Markdown asterisks/headings are cleanly converted to structured HTML with zero stray '*'
    html_out, plain_out = format_telegram_html(
        "### Meeting Rescheduled\n"
        "* **Time**: Tomorrow at *5:00 PM*\n"
        "* **Participant**: `pradeep_rajeet@gmail.com`\n"
        "- Status: Pending HITL"
    )
    assert "*" not in html_out
    assert "*" not in plain_out
    assert "<b>Meeting Rescheduled</b>" in html_out
    assert "<b>Time</b>:" in html_out
    assert "• <b>Participant</b>: <code>pradeep_rajeet@gmail.com</code>" in html_out
    assert "pradeep_rajeet@gmail.com" in html_out

    # 2. Telegram chat gracefully replies with 'Something went wrong' instead of crashing
    config.set_session_value("telegram_chat_id", "6817651844")
    config.set_session_value("telegram_enabled", True)
    config.set_session_value("telegram_bot_token", "dummy-test-token")
    tg = TelegramBotService()
    sent_payloads: list[dict] = []
    monkeypatch.setattr(tg, "_api", lambda method, payload=None, token=None: sent_payloads.append(dict(payload or {})) or {"message_id": 1})
    monkeypatch.setattr(
        "src.agent.graph.run_agent_turn",
        lambda **kwargs: (_ for _ in ()).throw(RuntimeError("upstream model failure")),
    )
    res_status = tg.handle_update(
        {"message": {"text": "Reschedule my meeting", "chat": {"id": 6817651844}, "from": {"id": 6817651844, "first_name": "Suraj"}}}
    )
    assert res_status == "chat_error"
    assert any("Something went wrong" in str(p.get("text", "")) for p in sent_payloads)

    # 3. Web Agent Chat (/api/chat and /api/chat/stream) also return graceful 'Something went wrong' replies
    import src.server as server_mod

    monkeypatch.setattr(
        server_mod,
        "run_agent_turn",
        lambda **kwargs: (_ for _ in ()).throw(RuntimeError("upstream model failure")),
    )
    client = TestClient(server_mod.app)
    r_chat = client.post("/api/chat", json={"message": "Hi", "thread_id": "err-chat-1"})
    assert r_chat.status_code == 200
    assert "Something went wrong" in r_chat.json()["reply"]
    assert r_chat.json().get("error") is True


def test_full_workspace_reset_executes_in_order(monkeypatch):
    import src.server as server_mod

    call_order: list[str] = []

    class _FakeLiveCal:
        def clear_upcoming_events(self, days: int = 4):
            call_order.append(f"clear_calendar:{days}")
            return {"cleared_count": 3, "deleted_ids": ["e1", "e2", "e3"], "days": days}

        def clear_local_cache_and_hitl(self):
            call_order.append("clear_live_cache")

    def _fake_disconnect():
        call_order.append("disconnect_oauth")
        return {"connected": False, "configured": True, "email": None}

    def _fake_clear_rag():
        call_order.append("clear_rag")
        return {"cleared": True, "upstash_cleared": True, "chroma_cleared": True}

    config.set_session_value("telegram_chat_id", "6817651844")
    config.set_session_value("telegram_first_name", "Suraj")
    config.set_session_value("telegram_enabled", True)
    config.set_session_value("messaging_onboarding_done", True)
    config.set_session_value("rag_sync_contacts", ["pradeeprajeet@gmail.com"])
    config.set_session_value("agent_mode", "live")

    monkeypatch.setattr(server_mod, "is_google_oauth_connected", lambda: True)
    monkeypatch.setattr(server_mod, "get_google_live_service", lambda: _FakeLiveCal())
    monkeypatch.setattr(server_mod, "disconnect_google_oauth", _fake_disconnect)
    monkeypatch.setattr(server_mod, "clear_rag_data", _fake_clear_rag)

    # Also populate Demo Sandbox mailbox, sent emails, HITL queue, and >4-day calendar events
    mock_svc = get_mock_service()
    mock_svc.reset_state()
    mock_svc.inject_email("sender@company.com", "Demo Subject", "Demo body")
    mock_svc.create_event(
        title="Demo Future Event",
        start_time=(datetime.now() + timedelta(days=10)).strftime("%Y-%m-%dT10:00:00"),
        end_time=(datetime.now() + timedelta(days=10)).strftime("%Y-%m-%dT10:30:00"),
    )
    mock_svc.stage_email_draft("sender@company.com", "Re: Demo", "Reply", thread_id="t1")

    client = TestClient(server_mod.app)
    resp = client.post("/api/workspace/full-reset")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["calendar_cleared"]["cleared_count"] == 3
    assert body["rag"]["cleared"] is True
    assert body["messaging"]["telegram"]["configured"] is False
    assert body["messaging"]["telegram"]["enabled"] is False
    assert body["messaging"]["onboarding_done"] is False
    assert body["mode"] == "demo"

    # Demo Sandbox emails, sent emails, drafts, HITL queue, and calendar events must also be wiped
    demo_snap = mock_svc.get_state_snapshot()
    assert demo_snap["emails"] == []
    assert demo_snap["events"] == []
    assert demo_snap["drafts"] == []
    assert demo_snap["sent_emails"] == []
    assert demo_snap["hitl_queue"] == []

    # Strict invariant: 4-day Google Calendar wipe MUST happen BEFORE OAuth revocation!
    assert call_order.index("clear_calendar:4") < call_order.index("disconnect_oauth")
    assert "clear_rag" in call_order


def test_telegram_late_setup_after_skip_stays_enabled_and_flushes(monkeypatch):
    from fastapi.testclient import TestClient
    from src import config
    from src.server import app
    from src.services.telegram_bot import get_telegram_service

    client = TestClient(app)
    tg = get_telegram_service()
    orig_runtime = dict(config._RUNTIME_SETTINGS)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:TEST_TOKEN")

    try:
        # 1. Simulate reset / skip onboarding leaving telegram_enabled=False
        client.post(
            "/api/integrations/messaging/preferences",
            json={"telegram_enabled": False, "messaging_onboarding_done": True, "skipped": True},
        )
        assert config.get_telegram_profile()["enabled"] is False

        # 2. Configure Telegram later with chat_id -> stays enabled & adds Telegram channel
        res_setup = client.post(
            "/api/integrations/telegram/setup",
            json={"chat_id": "999888777", "first_name": "Alex", "last_name": "Doe", "enabled": True, "verify": False},
        )
        assert res_setup.status_code == 200
        prof = config.get_telegram_profile()
        assert prof["enabled"] is True
        assert prof["chat_id"] == "999888777"
        assert "Telegram" in config.get_session_value("approval_channels", [])

        # 3. Saving SettingsView with empty telegram_chat_id must NOT wipe saved chat_id or disable Telegram
        res_save = client.post(
            "/api/settings",
            json={"agent_mode": "demo", "telegram_chat_id": "", "approval_channels": ["Web UI Dashboard", "Telegram"]},
        )
        assert res_save.status_code == 200
        assert config.get_telegram_profile()["chat_id"] == "999888777"
        assert config.get_telegram_profile()["enabled"] is True
    finally:
        config._RUNTIME_SETTINGS.clear()
        config._RUNTIME_SETTINGS.update(orig_runtime)
        tg._notified_action_ids.clear()
