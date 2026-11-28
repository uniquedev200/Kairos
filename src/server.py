"""FastAPI backend + SPA static host for the Autonomous Inbox & Calendar Dispatcher."""

from __future__ import annotations

import json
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
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src import config
from src.agent.graph import get_thread_chat_history, run_agent_turn
from src.agent.persistence import get_checkpointer
from src.agent.watcher import get_watcher
from src.monitoring.observers import init_observability_callbacks
from src.monitoring.otel import clear_spans, export_traces_to_json, get_exported_spans, init_otel_tracer
from src.monitoring.phoenix_setup import init_phoenix
from src.services.mock_service import get_active_service, get_mock_service

FRONTEND_DIST = _PROJECT_ROOT / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_otel_tracer()
    init_observability_callbacks()
    watcher = get_watcher()
    watcher.start()
    try:
        yield
    finally:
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


class TestRunRequest(BaseModel):
    suite: str = Field(default="all", pattern="^(all|services_deepeval|giskard|promptfoo)$")


# --- State & Control Endpoints ---

@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "mode": config.get_agent_mode()}


@app.get("/api/state")
def get_state() -> dict[str, Any]:
    snapshot = get_mock_service().get_state_snapshot()
    watcher_status = get_watcher().get_status()
    return {
        "settings": config.get_all_runtime_settings(),
        "provider_models": config.PROVIDER_MODELS,
        "watcher": watcher_status,
        "sandbox": snapshot,
        "otel_spans": get_exported_spans()[-60:],
        "phoenix_url": f"http://localhost:{config.PHOENIX_PORT}",
        "giskard_report_exists": (config.TESTS_DIR / "trap_pack_scan_report.html").exists(),
    }


@app.post("/api/mode")
def switch_mode(req: ModeRequest) -> dict[str, Any]:
    config.set_session_value("agent_mode", req.mode)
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
    )
    if req.auto_process:
        get_watcher().trigger_now()
    return {"email": created, "auto_triggered": req.auto_process}


@app.post("/api/sandbox/reset")
def reset_sandbox(auto_process: bool = True) -> dict[str, Any]:
    svc = get_mock_service()
    snap = svc.reset_state()
    watcher = get_watcher()
    watcher.clear_runtime_logs()
    if auto_process:
        watcher.trigger_now()
    return {"reset": True, "sandbox": snap}


@app.put("/api/hitl/{action_id}")
def edit_hitl_payload(action_id: str, req: HITLEditRequest) -> dict[str, Any]:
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
    res = run_agent_turn(
        user_message=req.message,
        thread_id=tid,
        mode=config.get_agent_mode(),
        record_idempotency=False,
        screen_user_input=False,
        on_step=lambda rt: watcher.upsert_run_trace(rt, title=title, trigger="interactive_chat"),
    )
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
        "reply": res["reply"],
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
                        "reply": res["reply"],
                        "thread_id": tid,
                        **turn_meta,
                        "saved_history": res.get("saved_history", []),
                    },
                }
            )
        except Exception as exc:
            event_q.put({"type": "error", "error": str(exc)})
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
    for k, v in data.items():
        if k in secret_keys and v == "":
            continue
        if k == "kill_switch_active":
            config.set_kill_switch(bool(v))
        else:
            config.set_session_value(k, v)
    if "auto_triage_frequency" in data:
        freq = data["auto_triage_frequency"]
        config.set_session_value("auto_monitor_enabled", freq != "Manual Trigger Only")
        get_watcher().trigger_now()
    if "supabase_db_url" in data and data["supabase_db_url"]:
        get_checkpointer(db_url=data["supabase_db_url"], force_refresh=True)
    init_observability_callbacks()
    return {"settings": config.get_all_runtime_settings()}


@app.post("/api/telemetry/phoenix/launch")
def launch_phoenix() -> dict[str, Any]:
    provider = init_phoenix()
    return {
        "started": provider is not None,
        "url": f"http://localhost:{config.PHOENIX_PORT}",
    }


@app.post("/api/telemetry/export")
def export_otel_traces() -> dict[str, Any]:
    out_path = export_traces_to_json()
    return {"path": str(out_path), "filename": out_path.name}


@app.post("/api/telemetry/clear")
def clear_otel_traces() -> dict[str, Any]:
    clear_spans()
    return {"cleared": True}


@app.post("/api/tests/run")
def run_test_suite(req: TestRunRequest) -> dict[str, Any]:
    py_exe = sys.executable
    cmd_map = {
        "all": [py_exe, "-m", "pytest", "-v"],
        "services_deepeval": [py_exe, "-m", "pytest", "-v", "tests/test_services.py", "tests/test_agent_deepeval.py"],
        "giskard": [py_exe, "-m", "pytest", "-v", "tests/test_security_giskard.py"],
        "promptfoo": ["promptfoo", "eval", "-c", "promptfooconfig.yaml", "--no-cache", "--no-progress-bar"],
    }
    cmd = cmd_map[req.suite]
    proc = subprocess.run(
        cmd,
        cwd=str(_PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=180,
    )
    return {
        "command": " ".join(cmd),
        "returncode": proc.returncode,
        "output": f"{proc.stdout}\n{proc.stderr}".strip(),
        "giskard_report_exists": (config.TESTS_DIR / "trap_pack_scan_report.html").exists(),
    }


@app.get("/api/tests/giskard-report")
def get_giskard_report():
    report = config.TESTS_DIR / "trap_pack_scan_report.html"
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

    uvicorn.run("src.server:app", host="0.0.0.0", port=8000, reload=False)
