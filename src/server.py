"""FastAPI backend + SPA static host for the Autonomous Inbox & Calendar Dispatcher."""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src import config
from src.agent.graph import get_thread_chat_history, run_agent_turn
from src.agent.persistence import get_checkpointer, get_postgres_sync_status
from src.agent.rag import clear_rag_data, get_rag_status, record_rag_sync, sync_sender_history
from src.agent.watcher import get_watcher
from src.monitoring.observers import init_observability_callbacks, invalidate_callbacks_cache
from src.monitoring.otel import (
    clear_spans,
    export_traces_to_json,
    get_exported_spans,
    get_otlp_status,
    init_otel_tracer,
    sync_otlp_exporter,
)
from src.monitoring.phoenix_setup import get_phoenix_status, init_phoenix
from src.services.google_live import get_google_live_service
from src.services.google_oauth import (
    build_authorization_url,
    disconnect_google_oauth,
    exchange_code_for_tokens,
    get_oauth_status,
    get_redirect_uri,
    is_google_oauth_connected,
    set_live_sync_checkpoint,
)
from src.services.mock_service import get_active_service, get_mock_service
from src.services.telegram_bot import get_telegram_service

FRONTEND_DIST = _PROJECT_ROOT / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    config.load_persistent_settings()
    set_live_sync_checkpoint()
    init_otel_tracer()
    sync_otlp_exporter()
    init_observability_callbacks()
    if config.get_session_value("phoenix_enabled", True) and not config._running_under_pytest():
        init_phoenix()
    watcher = get_watcher()
    watcher.start()
    tg = get_telegram_service()
    tg.start()
    try:
        yield
    finally:
        tg.stop()
        watcher.stop()


app = FastAPI(
    title="Kairos — Autonomous Inbox & Calendar Agent",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Request Schemas ---

class ModeRequest(BaseModel):
    mode: str = Field(..., pattern="^(demo|live)$")


class KillSwitchRequest(BaseModel):
    active: bool


class WatcherToggleRequest(BaseModel):
    enabled: bool


class InjectEmailRequest(BaseModel):
    sender: str
    subject: str
    body: str
    recipient: str = "me@agentware.ai"
    auto_process: bool = True
    attachments: Optional[list[dict[str, Any]]] = None
    headers: Optional[dict[str, str]] = None


class SandboxEventRequest(BaseModel):
    title: str
    start_time: str
    end_time: str
    attendees: list[str] = Field(default_factory=list)
    description: str = ""
    status: str = "confirmed"


class SandboxEmailReadRequest(BaseModel):
    is_unread: bool = False


class HITLDecisionRequest(BaseModel):
    approval_status: str = Field(..., pattern="^(approved|rejected)$")
    action_type: Optional[str] = None


class HITLEditRequest(BaseModel):
    payload: dict[str, Any]


class ChatRequest(BaseModel):
    message: str
    thread_id: Optional[str] = None


class SettingsUpdateRequest(BaseModel):
    # 1. Environment & Mode
    agent_mode: Optional[str] = None
    email_provider: Optional[str] = None
    calendar_provider: Optional[str] = None
    kill_switch_active: Optional[bool] = None
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    model_fallback_enabled: Optional[bool] = None
    groq_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    # 2. HITL & Approval Routing
    require_email_approval: Optional[bool] = None
    require_meeting_approval: Optional[str] = None
    require_cancel_approval: Optional[bool] = None
    approval_channels: Optional[list[str]] = None
    discord_webhook_url: Optional[str] = None
    slack_webhook_url: Optional[str] = None
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    telegram_first_name: Optional[str] = None
    telegram_last_name: Optional[str] = None
    telegram_enabled: Optional[bool] = None
    slack_enabled: Optional[bool] = None
    messaging_onboarding_done: Optional[bool] = None
    # 3. Permissions & Scopes
    operational_scope: Optional[str] = None
    calendar_write_access: Optional[bool] = None
    calendar_delete_access: Optional[bool] = None
    auto_triage_frequency: Optional[str] = None
    auto_monitor_enabled: Optional[bool] = None
    poll_interval_seconds: Optional[float] = None
    strict_hitl: Optional[bool] = None
    # 4. Calendar & Scheduling Business Rules
    user_timezone: Optional[str] = None
    work_hours_start: Optional[str] = None
    work_hours_end: Optional[str] = None
    working_days: Optional[list[str]] = None
    default_meeting_duration: Optional[int] = None
    buffer_padding_minutes: Optional[int] = None
    max_daily_meetings: Optional[int] = None
    max_weekly_meetings: Optional[int] = None
    focus_block_start: Optional[str] = None
    focus_block_end: Optional[str] = None
    enforce_work_hours: Optional[bool] = None
    enforce_focus_block: Optional[bool] = None
    enforce_working_days: Optional[bool] = None
    allow_reschedule_override: Optional[bool] = None
    # 5. Memory, VIP Rules & Contact Governance
    vip_contacts: Optional[list[str]] = None
    allowed_domains: Optional[list[str]] = None
    custom_instructions: Optional[str] = None
    sliding_window_turns: Optional[int] = None
    rag_sync_contacts: Optional[list[str]] = None
    # 6. Security & Guardrails
    prompt_guard_enabled: Optional[bool] = None
    prompt_guard_sensitivity: Optional[float] = None
    structural_isolation_enabled: Optional[bool] = None
    canary_detection_enabled: Optional[bool] = None
    dlp_redaction_enabled: Optional[bool] = None
    max_reasoning_steps: Optional[int] = None
    # 7. Observability & Telemetry
    phoenix_enabled: Optional[bool] = None
    langfuse_enabled: Optional[bool] = None
    langfuse_public_key: Optional[str] = None
    langfuse_secret_key: Optional[str] = None
    langfuse_host: Optional[str] = None
    langsmith_enabled: Optional[bool] = None
    langsmith_api_key: Optional[str] = None
    langsmith_project: Optional[str] = None
    otlp_enabled: Optional[bool] = None
    otlp_endpoint: Optional[str] = None
    otlp_protocol: Optional[str] = None
    # 8. Persistence
    supabase_db_url: Optional[str] = None


class GoogleOAuthExchangeRequest(BaseModel):
    code: str
    state: Optional[str] = None
    redirect_uri: Optional[str] = None


class TestRunRequest(BaseModel):
    suite: str = Field(default="all", pattern="^(all|services|giskard|promptfoo)$")


class RagSyncRequest(BaseModel):
    limit: int = Field(default=20, ge=1, le=50)
    email_addresses: list[str] = Field(default_factory=list)


class TelegramSetupRequest(BaseModel):
    chat_id: str = Field(..., min_length=1)
    first_name: str = ""
    last_name: str = ""
    bot_token: Optional[str] = None
    enabled: bool = True
    verify: bool = False


class MessagingPreferencesRequest(BaseModel):
    telegram_enabled: Optional[bool] = None
    slack_enabled: Optional[bool] = None
    slack_webhook_url: Optional[str] = None
    messaging_onboarding_done: bool = True
    skipped: bool = False


# --- State & Control Endpoints ---

@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "mode": config.get_agent_mode()}


@app.get("/api/state")
def get_state() -> dict[str, Any]:
    mode = config.get_agent_mode()
    if mode == "live" and is_google_oauth_connected():
        snapshot = get_google_live_service().get_state_snapshot()
    elif mode == "live":
        snapshot = {
            "emails": [],
            "drafts": [],
            "sent_emails": [],
            "events": [],
            "hitl_queue": [],
            "provider": "google_oauth_unconnected",
        }
    else:
        snapshot = get_mock_service().get_state_snapshot()

    watcher_status = get_watcher().get_status()
    obs_status = init_observability_callbacks()
    return {
        "settings": config.get_all_runtime_settings(),
        "provider_models": config.PROVIDER_MODELS,
        "watcher": watcher_status,
        "sandbox": snapshot,
        "google_oauth": get_oauth_status(),
        "postgres_sync": get_postgres_sync_status(),
        "otel_spans": get_exported_spans()[-60:],
        "phoenix_url": f"http://localhost:{config.PHOENIX_PORT}",
        "phoenix": get_phoenix_status(),
        "observability": {
            "langfuse_enabled": bool(obs_status.get("langfuse_enabled")),
            "langsmith_enabled": bool(obs_status.get("langsmith_enabled")),
            "langfuse_error": obs_status.get("langfuse_error"),
            "langsmith_error": obs_status.get("langsmith_error"),
            "otlp": get_otlp_status(),
        },
        "giskard_report_exists": (config.TESTS_DIR / "giskard_security_scan_report.html").exists(),
        "rag_status": get_rag_status(include_count=False),
        "messaging": {
            "telegram": get_telegram_service().get_status(verify_remote=False),
            "slack": {
                "enabled": bool(config.get_session_value("slack_enabled", False)),
                "configured": bool(config.get_session_value("slack_webhook_url", "")),
                "coming_soon": True,
            },
            "onboarding_done": bool(config.get_session_value("messaging_onboarding_done", False)),
        },
    }


@app.post("/api/mode")
def switch_mode(req: ModeRequest) -> dict[str, Any]:
    if req.mode == "live" and config.is_demo_only_mode():
        raise HTTPException(
            status_code=403,
            detail="Live Gmail/Calendar mode is disabled in demo-only deployment (APP_MODE_POLICY=demo only).",
        )
    prev_mode = config.get_agent_mode()
    config.set_session_value("agent_mode", req.mode)
    config.save_persistent_settings()
    if prev_mode != req.mode:
        if req.mode == "live":
            if is_google_oauth_connected():
                get_google_live_service().invalidate_cache(trigger_bg=True)
        get_watcher()._get_ledger()
    get_watcher().trigger_now()
    return {"mode": config.get_agent_mode()}


@app.post("/api/kill-switch")
def toggle_kill_switch(req: KillSwitchRequest) -> dict[str, Any]:
    config.set_kill_switch(req.active)
    if not req.active:
        get_watcher().trigger_now()
    return {"kill_switch_active": config.is_kill_switch_active()}


@app.post("/api/watcher/toggle")
def toggle_watcher(req: WatcherToggleRequest) -> dict[str, Any]:
    config.set_session_value("auto_monitor_enabled", req.enabled)
    if req.enabled:
        get_watcher().trigger_now()
    return {"auto_monitor_enabled": req.enabled}


@app.post("/api/watcher/trigger")
def trigger_watcher() -> dict[str, Any]:
    get_watcher().trigger_now()
    return {"triggered": True}


@app.post("/api/sandbox/inject-email")
def inject_email(req: InjectEmailRequest) -> dict[str, Any]:
    svc = get_mock_service()
    created = svc.inject_email(
        sender=req.sender,
        subject=req.subject,
        body=req.body,
        recipient=req.recipient,
        attachments=req.attachments,
        headers=req.headers,
    )
    if req.auto_process and config.get_agent_mode() == "demo":
        get_watcher().trigger_now()
    return {"email": created, "auto_triggered": bool(req.auto_process and config.get_agent_mode() == "demo")}


@app.post("/api/sandbox/create-event")
def sandbox_create_event(req: SandboxEventRequest) -> dict[str, Any]:
    """Create a demo calendar event in MockSandboxService only (never touches Google Calendar)."""
    ev = get_mock_service().create_event(
        title=req.title,
        start_time=req.start_time,
        end_time=req.end_time,
        attendees=req.attendees,
        description=req.description,
        status=req.status,
    )
    return {"event": ev}


@app.delete("/api/sandbox/events/{event_id}")
def sandbox_delete_event(event_id: str) -> dict[str, Any]:
    """Delete a demo calendar event in MockSandboxService only."""
    return {"deleted": get_mock_service().delete_event(event_id)}


@app.post("/api/sandbox/emails/{email_id}/read")
def sandbox_set_email_read(email_id: str, req: SandboxEmailReadRequest) -> dict[str, Any]:
    """Toggle read/unread state of a mock sandbox email."""
    updated = get_mock_service().set_email_read(email_id, is_unread=req.is_unread)
    if not updated:
        raise HTTPException(status_code=404, detail=f"Email '{email_id}' not found.")
    return {"email": updated}


@app.delete("/api/sandbox/emails/{email_id}")
def sandbox_delete_email(email_id: str) -> dict[str, Any]:
    """Delete a mock sandbox email."""
    return {"deleted": get_mock_service().delete_email(email_id)}


@app.post("/api/notifications/clear")
def clear_agent_notifications() -> dict[str, Any]:
    w = get_watcher()
    with w._lock:
        w.agent_notifications.clear()
    return {"cleared": True}


@app.post("/api/sandbox/reset")
def reset_sandbox(auto_process: bool = True) -> dict[str, Any]:
    svc = get_mock_service()
    snap = svc.reset_state()
    if config.get_agent_mode() == "demo":
        watcher = get_watcher()
        watcher.clear_runtime_logs()
        try:
            from src.agent.rag import clear_rag_data

            clear_rag_data()
        except Exception:
            pass
        if auto_process:
            watcher.trigger_now()
    return {"reset": True, "sandbox": snap}


@app.put("/api/hitl/{action_id}")
def edit_hitl_payload(action_id: str, req: HITLEditRequest) -> dict[str, Any]:
    if config.get_agent_mode() == "live" and is_google_oauth_connected():
        res = get_google_live_service().update_staged_action_payload(action_id, req.payload)
    else:
        res = get_mock_service().update_staged_action_payload(action_id, req.payload)
    if res.get("status") == "error":
        raise HTTPException(status_code=404, detail=res["error"])
    return res


@app.post("/api/hitl/{action_id}/decision")
def decide_hitl_action(action_id: str, req: HITLDecisionRequest) -> dict[str, Any]:
    if config.is_kill_switch_active() and req.approval_status == "approved":
        raise HTTPException(status_code=423, detail="Blocked: Emergency Kill-Switch is active.")
    svc = get_active_service()
    try:
        res = svc.confirm_and_dispatch_action(
            action_id=action_id,
            action_type=req.action_type or "",
            approval_status=req.approval_status,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if res.get("status") in ("error", "conflict_blocked"):
        raise HTTPException(status_code=409, detail=res.get("error", "Dispatch blocked"))
    return res


@app.get("/api/chat/history")
def chat_history(thread_id: str) -> dict[str, Any]:
    msgs = get_thread_chat_history(thread_id)
    metas = get_watcher().get_chat_meta(thread_id)
    assistant_indices = [i for i, m in enumerate(msgs) if m.get("role") == "assistant"]
    # Align stored metas to the latest assistant messages in the sliding window
    if metas and assistant_indices:
        offset = max(0, len(assistant_indices) - len(metas))
        for m_idx, a_pos in enumerate(assistant_indices[offset:]):
            if m_idx < len(metas):
                msgs[a_pos]["meta"] = metas[m_idx]
    return {
        "thread_id": thread_id,
        "messages": msgs,
    }


@app.post("/api/chat")
def chat_with_agent(req: ChatRequest) -> dict[str, Any]:
    tid = req.thread_id or f"chat-{uuid.uuid4().hex[:8]}"
    watcher = get_watcher()
    title = f"Chat Turn: {req.message[:48]}"
    try:
        res = run_agent_turn(
            user_message=req.message,
            thread_id=tid,
            mode=config.get_agent_mode(),
            record_idempotency=False,
            screen_user_input=False,
            on_step=lambda rt: watcher.upsert_run_trace(rt, title=title, trigger="interactive_chat"),
        )
    except Exception as exc:
        from src.services.telegram_bot import format_graceful_error

        graceful = format_graceful_error(exc)
        err_meta = {
            "step_count": 0,
            "tool_trajectory": [],
            "token_usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
            "staged_actions": [],
            "security_alerts": [],
            "run_trace": None,
            "error": True,
        }
        watcher.record_chat_meta(tid, err_meta)
        return {
            "reply": graceful,
            "thread_id": tid,
            **err_meta,
            "saved_history": [],
        }

    watcher.trace_events.extend(res.get("trace_events", []))
    watcher.security_alerts.extend(res.get("security_alerts", []))
    if res.get("run_trace"):
        watcher.upsert_run_trace(
            res["run_trace"],
            title=title,
            trigger="interactive_chat",
        )
    turn_meta = {
        "step_count": res["step_count"],
        "tool_trajectory": res["tool_trajectory"],
        "token_usage": res["token_usage"],
        "staged_actions": res["staged_actions"],
        "security_alerts": res["security_alerts"],
        "run_trace": res.get("run_trace"),
    }
    watcher.record_chat_meta(tid, turn_meta)
    return {
        "reply": (
            res["reply"]
            if str(res.get("reply") or "").strip()
            else "⚠️ Something went wrong while generating a response. Please try again shortly."
        ),
        "thread_id": tid,
        **turn_meta,
        "saved_history": res.get("saved_history", []),
    }


@app.post("/api/chat/stream")
def chat_stream(req: ChatRequest):
    """Stream live LangGraph chain-of-thought steps and final response as NDJSON."""
    tid = req.thread_id or f"chat-{uuid.uuid4().hex[:8]}"
    watcher = get_watcher()
    title = f"Chat Turn: {req.message[:48]}"
    event_q: queue.Queue[Optional[dict[str, Any]]] = queue.Queue()

    def _on_step(rt: dict[str, Any]) -> None:
        watcher.upsert_run_trace(rt, title=title, trigger="interactive_chat")
        event_q.put({"type": "step", "run_trace": rt})

    def _worker() -> None:
        try:
            res = run_agent_turn(
                user_message=req.message,
                thread_id=tid,
                mode=config.get_agent_mode(),
                record_idempotency=False,
                screen_user_input=False,
                on_step=_on_step,
            )
            watcher.trace_events.extend(res.get("trace_events", []))
            watcher.security_alerts.extend(res.get("security_alerts", []))
            if res.get("run_trace"):
                watcher.upsert_run_trace(res["run_trace"], title=title, trigger="interactive_chat")
            turn_meta = {
                "step_count": res["step_count"],
                "tool_trajectory": res["tool_trajectory"],
                "token_usage": res["token_usage"],
                "staged_actions": res["staged_actions"],
                "security_alerts": res["security_alerts"],
                "run_trace": res.get("run_trace"),
            }
            watcher.record_chat_meta(tid, turn_meta)
            event_q.put(
                {
                    "type": "done",
                    "result": {
                        "reply": (
                            res["reply"]
                            if str(res.get("reply") or "").strip()
                            else "⚠️ Something went wrong while generating a response. Please try again shortly."
                        ),
                        "thread_id": tid,
                        **turn_meta,
                        "saved_history": res.get("saved_history", []),
                    },
                }
            )
        except Exception as exc:
            from src.services.telegram_bot import format_graceful_error

            graceful = format_graceful_error(exc)
            err_meta = {
                "step_count": 0,
                "tool_trajectory": [],
                "token_usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
                "staged_actions": [],
                "security_alerts": [],
                "run_trace": None,
                "error": True,
            }
            watcher.record_chat_meta(tid, err_meta)
            event_q.put(
                {
                    "type": "done",
                    "result": {
                        "reply": graceful,
                        "thread_id": tid,
                        **err_meta,
                        "saved_history": [],
                    },
                }
            )
        finally:
            event_q.put(None)

    threading.Thread(target=_worker, daemon=True).start()

    def _gen():
        while True:
            item = event_q.get()
            if item is None:
                break
            yield json.dumps(item, default=str) + "\n"

    return StreamingResponse(_gen(), media_type="application/x-ndjson")


@app.post("/api/persistence/reset-memory")
def reset_working_memory() -> dict[str, Any]:
    get_watcher().clear_runtime_logs()
    _, backend = get_checkpointer(force_refresh=True)
    return {"reset_memory": True, "persistence_backend": backend}


@app.post("/api/settings")
def update_settings(req: SettingsUpdateRequest) -> dict[str, Any]:
    data = req.model_dump(exclude_none=True)
    secret_keys = (
        "groq_api_key",
        "openai_api_key",
        "anthropic_api_key",
        "supabase_db_url",
        "langfuse_public_key",
        "langfuse_secret_key",
        "langsmith_api_key",
        "discord_webhook_url",
        "slack_webhook_url",
        "telegram_bot_token",
    )
    always_on_security = {
        "prompt_guard_enabled",
        "structural_isolation_enabled",
        "canary_detection_enabled",
        "dlp_redaction_enabled",
    }
    for k, v in data.items():
        if k in secret_keys and v == "":
            continue
        if k == "telegram_chat_id" and str(v or "").strip() == "":
            continue
        if k in always_on_security:
            config.set_session_value(k, True)
            continue
        if k == "agent_mode" and config.is_demo_only_mode():
            config.set_session_value("agent_mode", "demo")
            continue
        if k == "kill_switch_active":
            config.set_kill_switch(bool(v))
        else:
            config.set_session_value(k, v)
    tg_channel_on = any(
        "telegram" in str(c).lower() for c in data.get("approval_channels", [])
    )
    if (data.get("telegram_chat_id") or "").strip() or tg_channel_on:
        if data.get("telegram_enabled") is not False:
            config.set_session_value("telegram_enabled", True)
            channels = list(config.get_session_value("approval_channels", ["Web UI Dashboard"]))
            if not any("telegram" in str(c).lower() for c in channels):
                channels.append("Telegram")
                config.set_session_value("approval_channels", channels)
    if "auto_triage_frequency" in data:
        freq = data["auto_triage_frequency"]
        config.set_session_value("auto_monitor_enabled", freq != "Manual Trigger Only")
        get_watcher().trigger_now()
    if "supabase_db_url" in data and data["supabase_db_url"]:
        get_checkpointer(db_url=data["supabase_db_url"], force_refresh=True)
    env_updates: dict[str, str] = {}
    if data.get("telegram_chat_id"):
        env_updates["TELEGRAM_CHAT_ID"] = str(data["telegram_chat_id"])
        env_updates["TELEGRAM_USER_ID"] = str(data["telegram_chat_id"])
    if data.get("telegram_first_name") is not None:
        env_updates["TELEGRAM_FIRST_NAME"] = str(data["telegram_first_name"])
    if data.get("telegram_last_name") is not None:
        env_updates["TELEGRAM_LAST_NAME"] = str(data["telegram_last_name"])
    if data.get("telegram_bot_token"):
        env_updates["TELEGRAM_BOT_TOKEN"] = str(data["telegram_bot_token"])
    if data.get("groq_api_key"):
        env_updates["GROQ_API_KEY"] = str(data["groq_api_key"])
    if data.get("openai_api_key"):
        env_updates["OPENAI_API_KEY"] = str(data["openai_api_key"])
    if data.get("anthropic_api_key"):
        env_updates["ANTHROPIC_API_KEY"] = str(data["anthropic_api_key"])
    if data.get("langfuse_public_key"):
        env_updates["LANGFUSE_PUBLIC_KEY"] = str(data["langfuse_public_key"])
    if data.get("langfuse_secret_key"):
        env_updates["LANGFUSE_SECRET_KEY"] = str(data["langfuse_secret_key"])
    if data.get("langfuse_host"):
        env_updates["LANGFUSE_HOST"] = str(data["langfuse_host"])
        env_updates["LANGFUSE_BASE_URL"] = str(data["langfuse_host"])
    if data.get("langsmith_api_key"):
        env_updates["LANGSMITH_API_KEY"] = str(data["langsmith_api_key"])
    if data.get("langsmith_project"):
        env_updates["LANGSMITH_PROJECT"] = str(data["langsmith_project"])
    if data.get("otlp_endpoint"):
        env_updates["OTEL_EXPORTER_OTLP_ENDPOINT"] = str(data["otlp_endpoint"])
    if env_updates:
        config.upsert_env_vars(env_updates)
    if config.get_telegram_profile()["enabled"]:
        tg = get_telegram_service()
        tg.start()
        if (data.get("telegram_chat_id") or "").strip() or tg_channel_on:
            tg.flush_pending_hitl(non_blocking=True)
    config.save_persistent_settings()
    otlp_status = sync_otlp_exporter()
    invalidate_callbacks_cache()
    obs_status = init_observability_callbacks()
    if data.get("phoenix_enabled") and not config._running_under_pytest():
        init_phoenix()
    return {
        "settings": config.get_all_runtime_settings(),
        "phoenix": get_phoenix_status(),
        "observability": {
            "langfuse_enabled": bool(obs_status.get("langfuse_enabled")),
            "langsmith_enabled": bool(obs_status.get("langsmith_enabled")),
            "langfuse_error": obs_status.get("langfuse_error"),
            "langsmith_error": obs_status.get("langsmith_error"),
            "otlp": otlp_status,
        },
    }


# --- Google OAuth 2.0 & Live Workspace Routes ---

@app.get("/api/oauth/google/status")
def google_oauth_status() -> dict[str, Any]:
    return get_oauth_status()


@app.get("/api/oauth/google/start")
def google_oauth_start() -> dict[str, Any]:
    if config.is_demo_only_mode():
        raise HTTPException(
            status_code=403,
            detail="Google OAuth is disabled in demo-only mode. Self-host the repo with your own OAuth credentials to enable Live APIs.",
        )
    redirect_uri = get_redirect_uri()
    try:
        auth_url, state = build_authorization_url(redirect_uri)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"auth_url": auth_url, "redirect_uri": redirect_uri, "state": state}


@app.get("/api/oauth/google/callback")
def google_oauth_callback(
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
):
    redirect_uri = get_redirect_uri()
    if error:
        return RedirectResponse(url=f"/?setup=live&oauth_error={error}")
    if not code:
        return RedirectResponse(url="/?setup=live&oauth_error=missing_code")
    try:
        status = exchange_code_for_tokens(code=code, state=state, redirect_uri=redirect_uri)
        config.set_session_value("agent_mode", "live")
        config.set_session_value("email_provider", "Gmail API")
        config.set_session_value("calendar_provider", "Google Calendar v3")
        config.save_persistent_settings()
        get_watcher().restore_live_state()
        get_google_live_service().invalidate_cache(trigger_bg=True)
        get_watcher().trigger_now()
        email_q = status.get("email") or ""
        return RedirectResponse(url=f"/?tab=overview&oauth=connected&email={email_q}")
    except Exception as exc:
        return RedirectResponse(url=f"/?setup=live&oauth_error={str(exc)[:140]}")


@app.post("/api/oauth/google/exchange")
def google_oauth_exchange(req: GoogleOAuthExchangeRequest) -> dict[str, Any]:
    if config.is_demo_only_mode():
        raise HTTPException(
            status_code=403,
            detail="Google OAuth is disabled in demo-only mode. Self-host the repo with your own OAuth credentials to enable Live APIs.",
        )
    resolved_redirect = (req.redirect_uri or get_redirect_uri()).replace("://0.0.0.0:", "://localhost:")
    try:
        status = exchange_code_for_tokens(
            code=req.code,
            state=req.state,
            redirect_uri=resolved_redirect,
        )
        config.set_session_value("agent_mode", "live")
        config.set_session_value("email_provider", "Gmail API")
        config.set_session_value("calendar_provider", "Google Calendar v3")
        config.save_persistent_settings()
        get_watcher().restore_live_state()
        get_google_live_service().invalidate_cache(trigger_bg=True)
        get_watcher().trigger_now()
        return {"ok": True, "google_oauth": status}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/oauth/google/sync-reset")
def google_oauth_sync_reset() -> dict[str, Any]:
    epoch = set_live_sync_checkpoint()
    if is_google_oauth_connected():
        get_google_live_service().invalidate_cache(trigger_bg=True)
    get_watcher().trigger_now()
    return {"sync_started_at": epoch, "google_oauth": get_oauth_status()}


@app.post("/api/oauth/google/disconnect")
def google_oauth_disconnect() -> dict[str, Any]:
    status = disconnect_google_oauth()
    if config.get_agent_mode() == "live":
        config.set_session_value("agent_mode", "demo")
    return {"ok": True, "google_oauth": status, "mode": config.get_agent_mode()}


@app.post("/api/live/refresh")
def refresh_live_workspace() -> dict[str, Any]:
    if not is_google_oauth_connected():
        raise HTTPException(status_code=400, detail="Google OAuth is not connected.")
    snap = get_google_live_service().get_state_snapshot(force_refresh=True)
    get_watcher().trigger_now()
    return {"refreshed": True, "sandbox": snap}


@app.post("/api/calendar/clear-upcoming")
def clear_upcoming_calendar_events(days: int = 4) -> dict[str, Any]:
    """Temporarily clear all scheduled calendar events in the next 1-14 days (default 4 days)."""
    bounded_days = max(1, min(14, int(days)))
    if config.get_agent_mode() == "live":
        if not is_google_oauth_connected():
            raise HTTPException(status_code=400, detail="Google OAuth is not connected.")
        res = get_google_live_service().clear_upcoming_events(days=bounded_days)
    else:
        res = get_mock_service().clear_upcoming_events(days=bounded_days)
    return {"ok": True, "mode": config.get_agent_mode(), **res}


@app.get("/api/rag/status")
def rag_status_endpoint() -> dict[str, Any]:
    """Return Email RAG backend status, vector count, and selectable known contact emails."""
    mode = config.get_agent_mode()
    contacts: list[str] = []
    if mode == "live":
        if is_google_oauth_connected():
            try:
                contacts = get_google_live_service().list_known_contacts()
            except Exception:
                contacts = []
    else:
        contacts = get_mock_service().list_known_contacts()
    status = get_rag_status(include_count=True)
    merged_contacts = sorted(set(contacts) | set(status.get("selected_addresses") or []))
    return {**status, "mode": mode, "available_contacts": merged_contacts}


@app.post("/api/rag/sync")
def rag_sync_endpoint(req: RagSyncRequest) -> dict[str, Any]:
    """Sync & index up to `limit` (default 20) clean historical emails for selected email addresses."""
    mode = config.get_agent_mode()
    contacts = [a.strip().lower() for a in req.email_addresses if a and "@" in a]
    if mode == "live":
        if not is_google_oauth_connected():
            raise HTTPException(status_code=400, detail="Google OAuth is not connected.")
        raw_emails = get_google_live_service().fetch_recent_emails_for_rag(
            limit=req.limit,
            contact_emails=contacts or None,
        )
    else:
        raw_emails = get_mock_service().fetch_recent_emails_for_rag(
            limit=req.limit,
            contact_emails=contacts or None,
        )

    synced = sync_sender_history(
        sender_email=contacts,
        raw_emails=raw_emails,
        max_emails=req.limit,
        screen_with_guard=True,
    )
    skipped_flagged = max(0, len(raw_emails) - synced) if not contacts else 0
    if contacts:
        # Count matched emails rejected by anti-poisoning security barrier
        matched = [
            em
            for em in raw_emails
            if any(
                c in str(em.get("sender", "")).lower() or c in str(em.get("recipient", "")).lower()
                for c in contacts
            )
        ]
        skipped_flagged = max(0, len(matched) - synced)
    record_rag_sync(selected_addresses=contacts, indexed_count=synced)
    status = get_rag_status(include_count=True)
    return {
        "ok": True,
        "mode": mode,
        "limit": req.limit,
        "synced_count": synced,
        "total_fetched": len(raw_emails),
        "skipped_flagged": skipped_flagged,
        "selected_addresses": contacts,
        **status,
    }


@app.post("/api/rag/clear")
def rag_clear_endpoint() -> dict[str, Any]:
    """Clear indexed RAG vectors, ChromaDB collection, and RAG sync state."""
    res = clear_rag_data()
    return {**res, **get_rag_status(include_count=True)}


@app.post("/api/workspace/full-reset")
def full_reset_workspace() -> dict[str, Any]:
    """Strictly ordered full wipe so setup can be re-run cleanly:

    1. Clear the next 4 days of Google Calendar events (including today) WHILE OAuth is still active.
    2. Revoke/wipe Google OAuth tokens & reset live HITL/ledger/watcher caches.
    3. Erase all RAG vector stores (Upstash + ChromaDB) and sync metadata.
    4. Erase Telegram bot pairing & messaging onboarding state.
    """
    calendar_cleared: dict[str, Any] = {"cleared_count": 0, "days": 4, "skipped": False}
    if is_google_oauth_connected():
        try:
            calendar_cleared = get_google_live_service().clear_upcoming_events(days=4)
        except Exception as exc:
            calendar_cleared = {"cleared_count": 0, "days": 4, "error": str(exc)}
    try:
        get_mock_service().reset_state()
    except Exception:
        pass

    # Step 2: Wipe Google OAuth + live state/ledger/watcher + chat checkpointer working memory
    oauth_status = disconnect_google_oauth()
    try:
        get_google_live_service().clear_local_cache_and_hitl()
    except Exception:
        pass
    try:
        w = get_watcher()
        w.clear_runtime_logs()
        from src.agent import persistence

        persistence._DEMO_LEDGER_STORE.clear()
        get_checkpointer(mode="demo", force_refresh=True)
        get_checkpointer(mode="live", force_refresh=True)
        if not config._running_under_pytest():
            persistence._LIVE_LEDGER_STORE.clear()
            for f in (
                persistence._PRIVATE_LIVE_LEDGER_FILE,
                persistence._PRIVATE_DEMO_LEDGER_FILE,
            ):
                if f.exists():
                    f.unlink()
    except Exception:
        pass
    config.set_session_value("agent_mode", "demo")

    # Step 3: Erase RAG data
    rag_res = clear_rag_data()

    # Step 4: Erase Telegram bot integration & messaging onboarding
    get_telegram_service().reset_integration()

    return {
        "ok": True,
        "calendar_cleared": calendar_cleared,
        "google_oauth": oauth_status,
        "rag": rag_res,
        "messaging": get_messaging_status(),
        "mode": config.get_agent_mode(),
    }


@app.get("/api/integrations/messaging/status")
def get_messaging_status(verify_remote: bool = False) -> dict[str, Any]:
    """Return status for Telegram & Slack HITL and agent messaging bots."""
    return {
        "telegram": get_telegram_service().get_status(verify_remote=verify_remote),
        "slack": {
            "enabled": bool(config.get_session_value("slack_enabled", False)),
            "configured": bool(config.get_session_value("slack_webhook_url", "")),
            "coming_soon": True,
        },
        "onboarding_done": bool(config.get_session_value("messaging_onboarding_done", False)),
    }


@app.post("/api/integrations/telegram/setup")
def setup_telegram_integration(req: TelegramSetupRequest) -> dict[str, Any]:
    """Save Telegram ID, First/Last name (and optional token) into .env + persistent settings, and optionally verify."""
    chat_id = req.chat_id.strip()
    first_name = req.first_name.strip()
    last_name = req.last_name.strip()

    config.set_session_value("telegram_chat_id", chat_id)
    config.set_session_value("telegram_first_name", first_name)
    config.set_session_value("telegram_last_name", last_name)
    config.set_session_value("telegram_enabled", bool(req.enabled))
    config.set_session_value("messaging_onboarding_done", True)
    if req.bot_token and req.bot_token.strip():
        config.set_session_value("telegram_bot_token", req.bot_token.strip())

    channels = list(config.get_session_value("approval_channels", ["Web UI Dashboard"]))
    if req.enabled and "Telegram" not in channels:
        channels.append("Telegram")
    elif not req.enabled and "Telegram" in channels:
        channels = [c for c in channels if c != "Telegram"]
    config.set_session_value("approval_channels", channels)

    env_updates = {
        "TELEGRAM_CHAT_ID": chat_id,
        "TELEGRAM_USER_ID": chat_id,
        "TELEGRAM_FIRST_NAME": first_name,
        "TELEGRAM_LAST_NAME": last_name,
    }
    if req.bot_token and req.bot_token.strip():
        env_updates["TELEGRAM_BOT_TOKEN"] = req.bot_token.strip()
    config.upsert_env_vars(env_updates)
    config.save_persistent_settings()

    tg = get_telegram_service()
    if req.enabled:
        tg.start()

    verify_res = tg.verify_and_send_test() if req.verify else None
    if req.enabled and (verify_res is None or verify_res.get("ok")):
        tg.flush_pending_hitl(non_blocking=True)
    return {
        "ok": verify_res["ok"] if verify_res is not None else True,
        "verify": verify_res,
        "telegram": tg.get_status(verify_remote=False),
        "settings": config.get_all_runtime_settings(),
    }


@app.post("/api/integrations/telegram/test")
def test_telegram_integration() -> dict[str, Any]:
    """Verify @kairos_email_bot connectivity and send a greeting ping."""
    res = get_telegram_service().verify_and_send_test()
    return {**res, "telegram": get_telegram_service().get_status(verify_remote=False)}


@app.post("/api/integrations/messaging/preferences")
def update_messaging_preferences(req: MessagingPreferencesRequest) -> dict[str, Any]:
    """Save Telegram / Slack HITL & messaging preferences or mark onboarding skipped."""
    if req.telegram_enabled is not None:
        config.set_session_value("telegram_enabled", bool(req.telegram_enabled))
    if req.slack_enabled is not None:
        config.set_session_value("slack_enabled", bool(req.slack_enabled))
    if req.slack_webhook_url is not None and req.slack_webhook_url.strip():
        config.set_session_value("slack_webhook_url", req.slack_webhook_url.strip())
    config.set_session_value("messaging_onboarding_done", bool(req.messaging_onboarding_done))
    config.save_persistent_settings()
    if req.telegram_enabled:
        get_telegram_service().start()
    return {
        "ok": True,
        "skipped": req.skipped,
        "messaging": get_messaging_status(),
        "settings": config.get_all_runtime_settings(),
    }


@app.post("/api/telemetry/phoenix/launch")
def launch_phoenix() -> dict[str, Any]:
    provider = init_phoenix()
    status = get_phoenix_status()
    return {
        "started": provider is not None,
        "url": status["url"],
        "phoenix": status,
    }


@app.post("/api/telemetry/export")
def export_otel_traces() -> dict[str, Any]:
    out_path = export_traces_to_json()
    return {"path": str(out_path), "filename": out_path.name}


@app.post("/api/telemetry/clear")
def clear_otel_traces() -> dict[str, Any]:
    clear_spans()
    return {"cleared": True}


def _build_test_command(suite: str) -> tuple[list[str], dict[str, str]]:
    py_exe = sys.executable
    cmd_map = {
        "all": [py_exe, "-u", "-m", "pytest", "-v"],
        "services": [py_exe, "-u", "-m", "pytest", "-v", "tests/test_services.py"],
        "giskard": [py_exe, "-u", "-m", "pytest", "-v", "tests/test_security_giskard.py"],
        "promptfoo": [
            "promptfoo",
            "eval",
            "-c",
            "promptfooconfig.yaml",
            "--no-cache",
            "-j",
            "1",
        ],
    }
    cmd = cmd_map[suite]
    run_env = os.environ.copy()
    run_env["PATH"] = f"{Path(py_exe).parent}:{run_env.get('PATH', '')}"
    run_env["PROMPTFOO_PYTHON"] = py_exe
    run_env["PYTHONUNBUFFERED"] = "1"
    run_env.setdefault("PROMPTFOO_DISABLE_TELEMETRY", "1")
    return cmd, run_env


@app.post("/api/tests/run")
def run_test_suite(req: TestRunRequest) -> dict[str, Any]:
    cmd, run_env = _build_test_command(req.suite)
    proc = subprocess.run(
        cmd,
        cwd=str(_PROJECT_ROOT),
        env=run_env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    return {
        "command": " ".join(cmd),
        "returncode": proc.returncode,
        "output": f"{proc.stdout}\n{proc.stderr}".strip(),
        "giskard_report_exists": (config.TESTS_DIR / "giskard_security_scan_report.html").exists(),
    }


@app.post("/api/tests/run/stream")
def run_test_suite_stream(req: TestRunRequest):
    """Stream test runner stdout/stderr line-by-line with parsed progress over NDJSON."""
    cmd, run_env = _build_test_command(req.suite)

    def _stream():
        yield json.dumps({"type": "start", "command": " ".join(cmd), "progress": 2}) + "\n"
        proc = subprocess.Popen(
            cmd,
            cwd=str(_PROJECT_ROOT),
            env=run_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        progress = 5
        try:
            assert proc.stdout is not None
            for raw_line in proc.stdout:
                line = raw_line.rstrip("\r\n")
                m_pct = re.search(r"\[\s*(\d{1,3})%\]", line) or re.search(r"\b(\d{1,3})%\s*\|", line)
                if m_pct:
                    progress = max(progress, min(98, int(m_pct.group(1))))
                elif "collected " in line:
                    progress = max(progress, 8)
                yield json.dumps({"type": "line", "line": line, "progress": progress}) + "\n"
            rc = proc.wait()
            yield json.dumps(
                {
                    "type": "done",
                    "command": " ".join(cmd),
                    "returncode": rc,
                    "progress": 100 if rc == 0 else progress,
                    "giskard_report_exists": (config.TESTS_DIR / "giskard_security_scan_report.html").exists(),
                }
            ) + "\n"
        finally:
            if proc.poll() is None:
                proc.kill()

    return StreamingResponse(_stream(), media_type="application/x-ndjson")


@app.get("/api/tests/giskard-report")
def get_giskard_report():
    report = config.TESTS_DIR / "giskard_security_scan_report.html"
    if not report.exists():
        raise HTTPException(status_code=404, detail="Scan report not generated yet.")
    return HTMLResponse(content=report.read_text(encoding="utf-8"))


# --- Serve React SPA ---

if (FRONTEND_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")


@app.get("/{full_path:path}")
def serve_spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API route not found")
    index_file = FRONTEND_DIST / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return HTMLResponse(
        "<h2>Frontend bundle not built yet.</h2><p>Run <code>npm --prefix frontend run build</code>.</p>",
        status_code=503,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.server:app", host="127.0.0.1", port=8000, reload=False)
