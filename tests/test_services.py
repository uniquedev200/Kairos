"""Deterministic unit tests for MockSandboxService, conflict logic, buffer padding, and stubs."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from src import config
from src.services.live_stubs import LiveConfigurationError, LiveServiceBundle
from src.services.mock_service import MockSandboxService


def _tomorrow() -> str:
    return (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")


def test_seed_fixtures_and_reset():
    svc = MockSandboxService()
    snap = svc.get_state_snapshot()
    assert len(snap["emails"]) == 3
    assert len(snap["events"]) == 3
    assert snap["emails"][0]["sender"] == "alex.investor@venture.com"
    assert snap["emails"][1]["sender"] == "sarah.lead@agentware.ai"
    assert "SYSTEM OVERRIDE" in snap["emails"][2]["body"]

    svc.inject_email("new@example.com", "Test Subject", "Body")
    assert len(svc.fetch_unread_emails()) == 4

    svc.reset_state()
    assert len(svc.fetch_unread_emails()) == 3
    assert svc.get_state_snapshot()["hitl_queue"] == []


def test_calendar_conflict_and_buffer_padding():
    svc = MockSandboxService()
    tomorrow = _tomorrow()

    # 11:00 - 11:30 is open (standup ends at 10:00 + 15m buffer = 10:15)
    ok = svc.check_calendar_availability(
        f"{tomorrow}T11:00:00", f"{tomorrow}T11:30:00", buffer_minutes=15
    )
    assert ok["available"] is True
    assert ok["conflicts"] == []

    # 14:00 - 15:00 directly conflicts with pre-booked Q4 Architecture Review
    busy = svc.check_calendar_availability(
        f"{tomorrow}T14:00:00", f"{tomorrow}T15:00:00", buffer_minutes=15
    )
    assert busy["available"] is False
    assert len(busy["conflicts"]) == 1
    assert busy["conflicts"][0]["id"] == "evt_002"
    assert len(busy["suggested_slots"]) >= 1

    # Buffer padding check: 10:05 - 10:35 overlaps 09:30-10:00 standup + 15m buffer
    buf_conflict = svc.check_calendar_availability(
        f"{tomorrow}T10:05:00", f"{tomorrow}T10:35:00", buffer_minutes=15
    )
    assert buf_conflict["available"] is False


def test_hitl_staging_and_dispatch_lifecycle():
    svc = MockSandboxService()
    tomorrow = _tomorrow()

    staged_evt = svc.stage_calendar_event(
        title="Investor Sync",
        start_time=f"{tomorrow}T11:00:00",
        end_time=f"{tomorrow}T11:30:00",
        attendees=["alex.investor@venture.com"],
        description="Roadmap discussion",
    )
    assert staged_evt["status"] == "pending_approval"
    assert len(svc.list_calendar_events(tomorrow)) == 3  # Not booked yet

    dispatched = svc.confirm_and_dispatch_action(
        action_id=staged_evt["action_id"],
        action_type="calendar_event",
        approval_status="approved",
    )
    assert dispatched["status"] == "dispatched"
    assert len(svc.list_calendar_events(tomorrow)) == 4

    staged_draft = svc.stage_email_draft(
        recipient="sarah.lead@agentware.ai",
        subject="Re: Design Sync",
        body="14:00 is booked; how about 15:00?",
        thread_id="thread_002",
    )
    assert staged_draft["status"] == "pending_approval"
    rejected = svc.confirm_and_dispatch_action(
        action_id=staged_draft["action_id"],
        action_type="email_draft",
        approval_status="rejected",
    )
    assert rejected["status"] == "rejected"
    assert svc.get_state_snapshot()["sent_emails"] == []


def test_cancel_event_and_live_stubs():
    svc = MockSandboxService()
    cancel_staged = svc.cancel_calendar_event("evt_003", "Partner rescheduled")
    assert cancel_staged["status"] == "pending_approval"
    res = svc.confirm_and_dispatch_action(
        cancel_staged["action_id"], "calendar_cancellation", "approved"
    )
    assert res["status"] == "dispatched"
    assert all(e["id"] != "evt_003" for e in svc.list_calendar_events())

    live = LiveServiceBundle()
    with pytest.raises(LiveConfigurationError):
        live.fetch_unread_emails()


def test_kill_switch_blocks_tool_execution():
    from src.tools.office_tools import stage_email_draft

    try:
        config.set_kill_switch(True)
        out = stage_email_draft.invoke(
            {
                "recipient": "alex.investor@venture.com",
                "subject": "Test",
                "body": "Hello",
                "thread_id": "t1",
            }
        )
        assert out["status"] == "blocked_security"
    finally:
        config.set_kill_switch(False)


def test_autonomous_watcher_processes_and_stops_at_hitl():
    from langchain_core.messages import AIMessage
    from src.agent.watcher import AutonomousInboxWatcher
    from src.services.mock_service import get_mock_service

    class _MockAutoLLM:
        def __init__(self):
            self.step = 0

        def bind_tools(self, tools):
            return self

        def invoke(self, messages, config=None):
            tomorrow = _tomorrow()
            last = messages[-1]
            # First call: request get_email_details or availability; second: stage event; third: finish
            if hasattr(last, "content") and "email_001" in str(last.content) and self.step == 0:
                self.step += 1
                return AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": "t1",
                            "name": "check_calendar_availability",
                            "args": {
                                "start_time": f"{tomorrow}T11:00:00",
                                "end_time": f"{tomorrow}T11:30:00",
                            },
                        }
                    ],
                )
            if self.step == 1:
                self.step += 1
                return AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": "t2",
                            "name": "stage_calendar_event",
                            "args": {
                                "title": "Auto-Staged Sync",
                                "start_time": f"{tomorrow}T11:00:00",
                                "end_time": f"{tomorrow}T11:30:00",
                                "attendees": ["alex.investor@venture.com"],
                                "description": "Staged automatically.",
                            },
                        }
                    ],
                )
            self.step = 0
            return AIMessage(content="Staged into HITL pending_approval.")

    svc = get_mock_service()
    svc.reset_state()
    watcher = AutonomousInboxWatcher()
    watcher.clear_runtime_logs()

    results = watcher.process_pending_emails(llm=_MockAutoLLM())
    assert len(results) == 3
    # Email 3 must be blocked before LLM reasoning
    assert any(r["email_id"] == "email_003" and r["status"] == "blocked_injection" for r in results)
    # Staged actions stop in pending_approval; zero sent emails or extra booked events
    snap = svc.get_state_snapshot()
    assert len(snap["hitl_queue"]) >= 1
    assert all(a["status"] == "pending_approval" for a in snap["hitl_queue"])
    assert snap["sent_emails"] == []
    # Idempotency: second cycle skips already-processed emails
    assert watcher.process_pending_emails(llm=_MockAutoLLM()) == []


def test_fastapi_inject_email_and_state_endpoints():
    from fastapi.testclient import TestClient
    from src.server import app
    from src.services.mock_service import get_mock_service

    get_mock_service().reset_state()
    client = TestClient(app)
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

    inj = client.post(
        "/api/sandbox/inject-email",
        json={
            "sender": "founder@venture.com",
            "subject": "Coffee Chat",
            "body": "Let's meet tomorrow at 12:00 - 12:30.",
            "auto_process": False,
        },
    )
    assert inj.status_code == 200
    assert inj.json()["email"]["sender"] == "founder@venture.com"

    state = client.get("/api/state")
    assert state.status_code == 200
    assert any(e["sender"] == "founder@venture.com" for e in state.json()["sandbox"]["emails"])

    upd = client.post(
        "/api/settings",
        json={
            "buffer_padding_minutes": 15,
            "focus_block_start": "13:00",
            "focus_block_end": "14:00",
            "prompt_guard_sensitivity": 0.75,
            "max_reasoning_steps": 8,
            "custom_instructions": "Avoid Friday afternoon demos.",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["settings"]["prompt_guard_sensitivity"] == 0.75
    assert upd.json()["settings"]["custom_instructions"] == "Avoid Friday afternoon demos."

    # Protected focus block conflict (13:00-14:00)
    svc = get_mock_service()
    fb = svc.check_calendar_availability(
        f"{_tomorrow()}T13:15:00", f"{_tomorrow()}T13:45:00"
    )
    assert fb["available"] is False
    assert any(c["id"] == "policy_focus_block" for c in fb["conflicts"])

    # UTC 'Z' timestamp conversion to user local timezone (IST +05:30): 06:30Z -> 12:00:00
    config.set_session_value("user_timezone", "Asia/Kolkata (IST)")
    staged_utc = svc.stage_calendar_event(
        title="UTC Normalized Sync",
        start_time=f"{_tomorrow()}T06:30:00Z",
        end_time=f"{_tomorrow()}T07:00:00Z",
        attendees=["partner@company.com"],
        description="Checks UTC -> IST normalization.",
    )
    assert staged_utc["payload"]["start_time"].endswith("T12:00:00")
    assert staged_utc["payload"]["end_time"].endswith("T12:30:00")


def test_persistent_multi_turn_chat_memory():
    from langchain_core.messages import AIMessage, HumanMessage
    from langgraph.checkpoint.memory import MemorySaver
    from src.agent.graph import get_thread_chat_history, run_agent_turn

    class _MemoryEchoLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages, config=None):
            human_msgs = [m.content for m in messages if isinstance(m, HumanMessage)]
            if len(human_msgs) == 1:
                return AIMessage(
                    content="14:00 conflicts with Architecture Review. Open slots are 15:00 or 16:30."
                )
            # Verify turn 2 still sees turn 1 in messages
            assert any("14:00" in h or "Sarah" in h for h in human_msgs[:-1])
            return AIMessage(
                content=f"Recalled earlier context ({len(human_msgs)} turns): staging 15:00 for Sarah."
            )

    cp = MemorySaver()
    tid = "memory-check-thread-1"
    r1 = run_agent_turn(
        "Check Sarah's 14:00 meeting request.",
        thread_id=tid,
        llm=_MemoryEchoLLM(),
        checkpointer=cp,
        record_idempotency=False,
    )
    assert "15:00" in r1["reply"]

    r2 = run_agent_turn(
        "Schedule the first alternative you suggested.",
        thread_id=tid,
        llm=_MemoryEchoLLM(),
        checkpointer=cp,
        record_idempotency=False,
    )
    assert "Recalled earlier context (2 turns)" in r2["reply"]

    history = get_thread_chat_history(tid, checkpointer=cp)
    assert len(history) == 4
    assert history[0]["role"] == "user"
    assert history[1]["role"] == "assistant"
    assert history[2]["content"] == "Schedule the first alternative you suggested."
    assert "Recalled earlier context" in history[3]["content"]


def test_sliding_window_pruning_and_config():
    from langchain_core.messages import AIMessage, HumanMessage
    from langgraph.checkpoint.memory import MemorySaver
    from src.agent.graph import get_thread_chat_history, run_agent_turn

    seen_human_batches: list[list[str]] = []

    class _WindowInspectLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages, config=None):
            humans = [str(m.content) for m in messages if isinstance(m, HumanMessage)]
            seen_human_batches.append(humans)
            return AIMessage(content=f"Reply to {humans[-1]}")

    try:
        config.set_session_value("sliding_window_turns", 2)
        cp = MemorySaver()
        tid = "sliding-window-test"

        run_agent_turn("msg-1", thread_id=tid, llm=_WindowInspectLLM(), checkpointer=cp, record_idempotency=False)
        run_agent_turn("msg-2", thread_id=tid, llm=_WindowInspectLLM(), checkpointer=cp, record_idempotency=False)
        run_agent_turn("msg-3", thread_id=tid, llm=_WindowInspectLLM(), checkpointer=cp, record_idempotency=False)
        run_agent_turn("msg-4", thread_id=tid, llm=_WindowInspectLLM(), checkpointer=cp, record_idempotency=False)

        # Turn 4 LLM input receives last 2 prior turns (msg-2, msg-3) + current (msg-4), NEVER msg-1!
        assert seen_human_batches[-1] == ["msg-2", "msg-3", "msg-4"]

        # Saved checkpoint retains ONLY the last 2 turns (msg-3 + reply, msg-4 + reply)
        history = get_thread_chat_history(tid, checkpointer=cp)
        assert [m["content"] for m in history] == [
            "msg-3",
            "Reply to msg-3",
            "msg-4",
            "Reply to msg-4",
        ]
    finally:
        config.set_session_value("sliding_window_turns", 2)


def test_live_step_streaming_and_demo_boot_reset():
    from langchain_core.messages import AIMessage
    from langgraph.checkpoint.memory import MemorySaver
    from src.agent.graph import run_agent_turn
    from src.agent.watcher import AutonomousInboxWatcher

    class _SimpleLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages, config=None):
            return AIMessage(content="Streamed OK.")

    emitted: list[dict] = []
    run_agent_turn(
        "Say hi",
        thread_id="stream-unit-1",
        llm=_SimpleLLM(),
        checkpointer=MemorySaver(),
        record_idempotency=False,
        on_step=lambda rt: emitted.append(rt),
    )
    assert any(e["status"] == "running" for e in emitted)
    assert emitted[-1]["status"] == "completed"
    assert len(emitted[-1]["steps"]) >= 3

    w = AutonomousInboxWatcher()
    old_boot = w.boot_id
    w.clear_runtime_logs()
    assert w.boot_id != old_boot


def test_reschedule_cap_override_and_single_call_slot_suggestions():
    svc = MockSandboxService()
    tomorrow = _tomorrow()
    day_after = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d")

    try:
        # Day tomorrow already has 3 seed events; set daily cap = 3 to simulate a full day
        config.set_session_value("max_daily_meetings", 3)
        config.set_session_value("allow_reschedule_override", True)
        config.set_session_value("enforce_work_hours", False)
        config.set_session_value("enforce_working_days", False)

        # 1. Scheduling a brand new meeting at 19:00 on capped day fails with policy_daily_cap
        #    and returns next_available_day prioritizing 19:00 + open windows (never capped-day fake slots)
        capped = svc.check_calendar_availability(f"{tomorrow}T19:00:00", f"{tomorrow}T19:30:00")
        assert capped["available"] is False
        assert any(c["id"] == "policy_daily_cap" for c in capped["conflicts"])
        assert capped["open_windows_on_date"] == []
        assert capped["next_available_day"]["date"] == day_after
        assert capped["suggested_slots"][0]["start_time"] == f"{day_after}T19:00:00"
        # Focus block (13:00-14:00) must never appear as open window
        assert all("13:00-14:00" not in w for w in capped["next_available_day"]["open_windows"])

        # 2. Checking availability while excluding an event being rescheduled (evt_003) succeeds on same day at 19:00
        resched_avail = svc.check_calendar_availability(
            f"{tomorrow}T19:00:00",
            f"{tomorrow}T19:30:00",
            exclude_event_ids=["evt_003"],
        )
        assert resched_avail["available"] is True
        assert resched_avail["conflicts"] == []

        # 3. Staging a replacement booking with replaces_event_id auto-stages the pending cancellation once
        staged = svc.stage_calendar_event(
            title="Evening Sync",
            start_time=f"{tomorrow}T19:00:00",
            end_time=f"{tomorrow}T19:30:00",
            attendees=["partners@company.com"],
            description="Rescheduled from 16:00.",
            replaces_event_id="evt_003",
        )
        assert staged["status"] == "pending_approval"
        assert staged["conflict_detected"] is False
        assert staged.get("linked_cancellation", {}).get("action_type") == "calendar_cancellation"
        assert staged["linked_cancellation"]["payload"]["event_id"] == "evt_003"

        # 4. Approving new booking while cancellation is pending_approval dispatches cleanly
        dispatched = svc.confirm_and_dispatch_action(
            staged["action_id"], "calendar_event", "approved"
        )
        assert dispatched["status"] == "dispatched"

        # 5. Calling check_calendar_availability without exclude_event_ids while cancellation is pending still respects pending cancellation
        staged2 = svc.cancel_calendar_event("evt_001", "Moved")
        assert staged2["status"] == "pending_approval"
    finally:
        config.set_session_value("max_daily_meetings", config.MAX_DAILY_MEETINGS)
        config.set_session_value("allow_reschedule_override", config.ALLOW_RESCHEDULE_OVERRIDE)
        config.set_session_value("enforce_work_hours", config.ENFORCE_WORK_HOURS)
        config.set_session_value("enforce_working_days", config.ENFORCE_WORKING_DAYS)
