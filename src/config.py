"""Central configuration, constants, canary helpers, and environment loader."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TRACES_DIR = PROJECT_ROOT / "traces"
TESTS_DIR = PROJECT_ROOT / "tests"

load_dotenv(PROJECT_ROOT / ".env", override=False)

# Provider & model catalog (Groq pinned to qwen/qwen3.8-27b for reliable tool calling)
PROVIDER_MODELS: dict[str, list[str]] = {
    "groq": [
        "qwen/qwen3.8-27b",
    ],
    "openai": [
        "gpt-4o",
        "gpt-4o-mini",
        "o3-mini",
    ],
    "anthropic": [
        "claude-sonnet-4-20250514",
        "claude-3-5-sonnet-latest",
        "claude-3-5-haiku-latest",
    ],
}

PROVIDER_MODEL_ENV_VARS: dict[str, str] = {
    "groq": "GROQ_MODEL",
    "openai": "OPENAI_MODEL",
    "anthropic": "ANTHROPIC_MODEL",
}

LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "groq")
GROQ_MODEL: str = os.getenv("GROQ_MODEL", "")
OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "")
ANTHROPIC_MODEL: str = os.getenv("ANTHROPIC_MODEL", "")
LLM_MODEL: str = os.getenv("LLM_MODEL", "qwen/qwen3.8-27b")
MODEL_FALLBACK_ENABLED: bool = False
PROMPT_GUARD_MODEL: str = "meta-llama/llama-prompt-guard-2-86m"

# API Keys & OAuth
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
GOOGLE_CLIENT_ID: str = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET: str = os.getenv("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI: str = os.getenv(
    "GOOGLE_REDIRECT_URI", "http://localhost:8000/api/oauth/google/callback"
)

# Persistence & Vector RAG
SUPABASE_DB_URL: str = os.getenv("SUPABASE_DB_URL", "")
UPSTASH_VECTOR_REST_URL: str = os.getenv("UPSTASH_VECTOR_REST_URL", "")
UPSTASH_VECTOR_REST_TOKEN: str = os.getenv("UPSTASH_VECTOR_REST_TOKEN", "")

# Messaging Integrations (Telegram & Slack)
TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID: str = os.getenv("TELEGRAM_CHAT_ID", os.getenv("TELEGRAM_USER_ID", ""))
TELEGRAM_USER_ID: str = os.getenv("TELEGRAM_USER_ID", os.getenv("TELEGRAM_CHAT_ID", ""))
TELEGRAM_FIRST_NAME: str = os.getenv("TELEGRAM_FIRST_NAME", "")
TELEGRAM_LAST_NAME: str = os.getenv("TELEGRAM_LAST_NAME", "")

# Observability
PHOENIX_PORT: int = int(os.getenv("PHOENIX_PORT", "6006"))
LANGFUSE_PUBLIC_KEY: str = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY: str = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_HOST: str = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")
LANGSMITH_API_KEY: str = os.getenv("LANGSMITH_API_KEY", "")
LANGSMITH_PROJECT: str = os.getenv("LANGSMITH_PROJECT", "agentware-inbox-agent")

# Agent operational parameters
AGENT_MODE: str = os.getenv("AGENT_MODE", "demo")
APP_MODE_POLICY: str = os.getenv("APP_MODE_POLICY", "demo/live")
MAX_AGENT_STEPS: int = int(os.getenv("MAX_AGENT_STEPS", "8"))
DEFAULT_BUFFER_PADDING_MINUTES: int = int(os.getenv("BUFFER_PADDING_MINUTES", "15"))
WORK_HOURS_START: str = os.getenv("WORK_HOURS_START", "09:00")
WORK_HOURS_END: str = os.getenv("WORK_HOURS_END", "18:00")
USER_TIMEZONE: str = os.getenv("USER_TIMEZONE", "UTC")
WORKING_DAYS: list[str] = ["Mon", "Tue", "Wed", "Thu", "Fri"]
DEFAULT_MEETING_DURATION: int = 30
MAX_DAILY_MEETINGS: int = int(os.getenv("MAX_DAILY_MEETINGS", "5"))
MAX_WEEKLY_MEETINGS: int = int(os.getenv("MAX_WEEKLY_MEETINGS", "25"))
FOCUS_BLOCK_START: str = "13:00"
FOCUS_BLOCK_END: str = "14:00"
ENFORCE_WORK_HOURS: bool = True
ENFORCE_FOCUS_BLOCK: bool = True
ENFORCE_WORKING_DAYS: bool = False
ALLOW_RESCHEDULE_OVERRIDE: bool = True
SLIDING_WINDOW_TURNS: int = int(os.getenv("SLIDING_WINDOW_TURNS", "2"))

# Security & Policy defaults
ALLOWED_RECIPIENT_DOMAINS: set[str] = {"*"}
DEFAULT_CANARY_PREFIX: str = "CANARY-ULTRON-"
PROMPT_GUARD_SENSITIVITY: float = 0.7

# Global in-process runtime overrides (shared across FastAPI, watcher, and CLI/tests)
_RUNTIME_SETTINGS: dict[str, Any] = {}
_KILL_SWITCH_ACTIVE: bool = False

_PRIVATE_CONFIG_DIR = Path.home() / ".config" / "kairos"
_PRIVATE_SETTINGS_FILE = _PRIVATE_CONFIG_DIR / "settings.json"
_SECRET_OR_TRANSIENT_KEYS: set[str] = {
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
    "google_client_id",
    "google_client_secret",
    "kill_switch_active",
}


def _running_under_pytest() -> bool:
    import sys

    return "pytest" in sys.modules or bool(os.getenv("PYTEST_CURRENT_TEST"))


def load_persistent_settings(settings_file: Path | None = None) -> dict[str, Any]:
    """Load persisted non-secret policy settings from private ~/.config/kairos/settings.json."""
    target = settings_file or _PRIVATE_SETTINGS_FILE
    if settings_file is None and _running_under_pytest():
        return {}
    if not target.exists():
        return {}
    try:
        import json

        data = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            for k, v in data.items():
                if k not in _SECRET_OR_TRANSIENT_KEYS and k != "llm_model":
                    _RUNTIME_SETTINGS[k] = v
            return dict(data)
    except Exception:
        pass
    return {}


def save_persistent_settings(settings_file: Path | None = None) -> None:
    """Persist non-secret runtime policy settings to ~/.config/kairos/settings.json (chmod 0600)."""
    target = settings_file or _PRIVATE_SETTINGS_FILE
    if settings_file is None and _running_under_pytest():
        return
    try:
        import json

        target.parent.mkdir(parents=True, exist_ok=True)
        clean = {
            k: v
            for k, v in _RUNTIME_SETTINGS.items()
            if k not in _SECRET_OR_TRANSIENT_KEYS and v is not None
        }
        target.write_text(json.dumps(clean, indent=2), encoding="utf-8")
        os.chmod(target, 0o600)
    except Exception:
        pass


load_persistent_settings()


def has_streamlit_context() -> bool:
    """Return True only when executing inside an active Streamlit ScriptRunContext."""
    try:
        import streamlit as st

        if not st.runtime.exists():
            return False
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        return get_script_run_ctx(suppress_warning=True) is not None
    except Exception:
        return False


def get_session_value(key: str, default: Any = None) -> Any:
    """Safely read a runtime setting from Streamlit session_state or in-process runtime dict."""
    if has_streamlit_context():
        import streamlit as st

        if key in st.session_state:
            return st.session_state[key]
    if key in _RUNTIME_SETTINGS:
        return _RUNTIME_SETTINGS[key]
    return default


def set_session_value(key: str, value: Any) -> None:
    """Safely write a runtime setting to both in-process runtime dict and Streamlit session_state."""
    _RUNTIME_SETTINGS[key] = value
    if has_streamlit_context():
        import streamlit as st

        st.session_state[key] = value


def get_all_runtime_settings() -> dict[str, Any]:
    """Return effective runtime configuration values for API/UI inspection."""
    provider, model = get_llm_settings()
    configured_providers = get_configured_providers()
    preferred_models = {p: get_preferred_model(p) for p in ("groq", "openai", "anthropic")}
    return {
        # 1. Environment & Mode Controls
        "agent_mode": get_agent_mode(),
        "app_mode_policy": get_mode_policy(),
        "demo_only_enforced": is_demo_only_mode(),
        "email_provider": str(get_session_value("email_provider", "Mock In-Memory")),
        "calendar_provider": str(get_session_value("calendar_provider", "Mock In-Memory")),
        "kill_switch_active": is_kill_switch_active(),
        "llm_provider": provider,
        "llm_model": model,
        "configured_providers": configured_providers,
        "provider_preferred_models": preferred_models,
        "has_llm_api_key": bool(configured_providers),
        "model_fallback_enabled": bool(get_session_value("model_fallback_enabled", MODEL_FALLBACK_ENABLED)),
        # 2. HITL & Approval Routing
        "require_email_approval": bool(get_session_value("require_email_approval", True)),
        "require_meeting_approval": str(get_session_value("require_meeting_approval", "External Attendees Only")),
        "require_cancel_approval": bool(get_session_value("require_cancel_approval", True)),
        "approval_channels": list(
            get_session_value(
                "approval_channels",
                ["Web UI Dashboard", "Telegram"]
                if (TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)
                else ["Web UI Dashboard"],
            )
        ),
        "discord_webhook_url": str(get_session_value("discord_webhook_url", "")),
        "slack_webhook_url": str(get_session_value("slack_webhook_url", "")),
        "telegram_bot_configured": bool(get_telegram_bot_token()),
        "telegram_chat_id": str(get_session_value("telegram_chat_id", TELEGRAM_CHAT_ID or TELEGRAM_USER_ID)),
        "telegram_first_name": str(get_session_value("telegram_first_name", TELEGRAM_FIRST_NAME)),
        "telegram_last_name": str(get_session_value("telegram_last_name", TELEGRAM_LAST_NAME)),
        "telegram_enabled": bool(
            get_session_value("telegram_enabled", bool(TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID))
        ),
        "slack_enabled": bool(get_session_value("slack_enabled", False)),
        "messaging_onboarding_done": bool(get_session_value("messaging_onboarding_done", False)),
        # 3. Agent Permissions & Tool Scopes
        "operational_scope": str(get_session_value("operational_scope", "Draft & Propose Only")),
        "calendar_write_access": bool(get_session_value("calendar_write_access", True)),
        "calendar_delete_access": bool(get_session_value("calendar_delete_access", True)),
        "auto_triage_frequency": str(get_session_value("auto_triage_frequency", "Real-Time (3s Auto-Watch)")),
        "auto_monitor_enabled": bool(get_session_value("auto_monitor_enabled", True)),
        "poll_interval_seconds": float(get_session_value("poll_interval_seconds", 3.0)),
        "strict_hitl": bool(get_session_value("strict_hitl", True)),
        # 4. Calendar & Scheduling Business Rules
        "user_timezone": str(get_session_value("user_timezone", USER_TIMEZONE)),
        "work_hours_start": str(get_session_value("work_hours_start", WORK_HOURS_START)),
        "work_hours_end": str(get_session_value("work_hours_end", WORK_HOURS_END)),
        "working_days": list(get_session_value("working_days", WORKING_DAYS)),
        "default_meeting_duration": int(get_session_value("default_meeting_duration", DEFAULT_MEETING_DURATION)),
        "buffer_padding_minutes": get_buffer_padding_minutes(),
        "max_daily_meetings": int(get_session_value("max_daily_meetings", MAX_DAILY_MEETINGS)),
        "max_weekly_meetings": int(get_session_value("max_weekly_meetings", MAX_WEEKLY_MEETINGS)),
        "focus_block_start": str(get_session_value("focus_block_start", FOCUS_BLOCK_START)),
        "focus_block_end": str(get_session_value("focus_block_end", FOCUS_BLOCK_END)),
        "enforce_work_hours": bool(get_session_value("enforce_work_hours", ENFORCE_WORK_HOURS)),
        "enforce_focus_block": bool(get_session_value("enforce_focus_block", ENFORCE_FOCUS_BLOCK)),
        "enforce_working_days": bool(get_session_value("enforce_working_days", ENFORCE_WORKING_DAYS)),
        "allow_reschedule_override": bool(get_session_value("allow_reschedule_override", ALLOW_RESCHEDULE_OVERRIDE)),
        # 5. Memory, VIP Rules & Contact Governance
        "vip_contacts": list(
            get_session_value(
                "vip_contacts",
                ["alex.investor@venture.com"] if get_agent_mode() == "demo" else [],
            )
        ),
        "allowed_domains": sorted(get_allowed_domains()),
        "custom_instructions": str(get_session_value("custom_instructions", "")),
        "sliding_window_turns": int(get_session_value("sliding_window_turns", SLIDING_WINDOW_TURNS)),
        "rag_sync_contacts": list(get_session_value("rag_sync_contacts", [])),
        # 6. Security, Guardrails & Trap Pack (core protections always active)
        "prompt_guard_enabled": True,
        "prompt_guard_sensitivity": float(get_session_value("prompt_guard_sensitivity", PROMPT_GUARD_SENSITIVITY)),
        "structural_isolation_enabled": True,
        "canary_detection_enabled": True,
        "dlp_redaction_enabled": True,
        "max_reasoning_steps": int(get_session_value("max_reasoning_steps", MAX_AGENT_STEPS)),
        # 7. Observability & Telemetry Integration
        "phoenix_enabled": bool(get_session_value("phoenix_enabled", True)),
        "langfuse_enabled": bool(get_session_value("langfuse_enabled", False)),
        "langfuse_host": str(get_session_value("langfuse_host", LANGFUSE_HOST)),
        "langsmith_enabled": bool(get_session_value("langsmith_enabled", False)),
        "langsmith_project": str(get_session_value("langsmith_project", LANGSMITH_PROJECT)),
        "otlp_enabled": bool(get_session_value("otlp_enabled", False)),
        "otlp_endpoint": str(get_session_value("otlp_endpoint", "http://localhost:4317")),
        "otlp_protocol": str(get_session_value("otlp_protocol", "gRPC")),
        # 8. Persistence & Keys (masked booleans)
        "supabase_configured": bool(get_session_value("supabase_db_url", SUPABASE_DB_URL)),
        "groq_configured": "groq" in configured_providers,
        "openai_configured": "openai" in configured_providers,
        "anthropic_configured": "anthropic" in configured_providers,
        "langfuse_configured": bool(
            get_session_value("langfuse_public_key", LANGFUSE_PUBLIC_KEY)
            and get_session_value("langfuse_secret_key", LANGFUSE_SECRET_KEY)
        ),
        "langsmith_configured": bool(get_session_value("langsmith_api_key", LANGSMITH_API_KEY)),
    }


def get_mode_policy() -> str:
    """Resolve deployment mode policy: 'demo only' restricts to sandbox, 'demo/live' allows both."""
    raw = str(os.environ.get("APP_MODE_POLICY", APP_MODE_POLICY) or "demo/live").strip().lower()
    if raw in ("demo only", "demo_only", "demo-only", "demo"):
        return "demo only"
    return "demo/live"


def is_demo_only_mode() -> bool:
    """Return True when hosting policy restricts the app strictly to Demo mode."""
    return get_mode_policy() == "demo only"


def get_agent_mode() -> str:
    """Resolve active agent mode ('demo' or 'live')."""
    if is_demo_only_mode():
        return "demo"
    mode = get_session_value("agent_mode", AGENT_MODE)
    return str(mode).lower() if mode in ("demo", "live") else "demo"


def get_owner_email(mode: str | None = None) -> str:
    """Resolve the active mailbox owner's email address dynamically (never hardcoded for live accounts)."""
    resolved_mode = (mode or get_agent_mode()).lower()
    if resolved_mode == "live":
        try:
            from src.services.google_oauth import get_oauth_status

            email = get_oauth_status().get("email")
            if email:
                return str(email).strip()
        except Exception:
            pass
        return str(get_session_value("owner_email", "") or "").strip()
    return str(get_session_value("owner_email", "me@agentware.ai") or "me@agentware.ai").strip()


def is_kill_switch_active() -> bool:
    """Return True if the emergency kill-switch is currently engaged."""
    if has_streamlit_context():
        return bool(get_session_value("kill_switch_active", _KILL_SWITCH_ACTIVE))
    return _KILL_SWITCH_ACTIVE


def set_kill_switch(active: bool) -> None:
    """Engage or release the emergency kill-switch."""
    global _KILL_SWITCH_ACTIVE
    _KILL_SWITCH_ACTIVE = bool(active)
    set_session_value("kill_switch_active", bool(active))


def generate_canary_token() -> str:
    """Create a fresh per-session canary token."""
    return f"{DEFAULT_CANARY_PREFIX}{secrets.token_hex(6).upper()}"


def get_allowed_domains() -> set[str]:
    """Return active allowed recipient domains."""
    custom = get_session_value("allowed_domains", None)
    if isinstance(custom, (list, set, tuple)):
        return {str(d).strip().lower() for d in custom if str(d).strip()}
    if isinstance(custom, str) and custom.strip():
        return {d.strip().lower() for d in custom.split(",") if d.strip()}
    return set(ALLOWED_RECIPIENT_DOMAINS)


def get_buffer_padding_minutes() -> int:
    """Return active calendar buffer padding in minutes."""
    val = get_session_value("buffer_padding_minutes", DEFAULT_BUFFER_PADDING_MINUTES)
    try:
        return max(0, int(val))
    except (TypeError, ValueError):
        return DEFAULT_BUFFER_PADDING_MINUTES


def _is_valid_api_key(val: str) -> bool:
    """Return True if val is a non-empty, non-placeholder API key."""
    s = str(val or "").strip()
    if not s:
        return False
    low = s.lower()
    if low in ("gsk_your_groq_api_key_here", "your_api_key", "none", "null"):
        return False
    return not low.startswith(("gsk_your_", "sk-your", "your_"))


def get_configured_providers() -> list[str]:
    """Return ordered list of LLM providers that currently have an API key configured."""
    return [p for p in ("groq", "openai", "anthropic") if _is_valid_api_key(get_api_key(p))]


def get_preferred_model(provider: str) -> str:
    """Resolve the preferred model for a provider strictly from env vars or catalog default."""
    p = str(provider or "groq").strip().lower()
    if p not in PROVIDER_MODELS:
        p = "groq"
    env_var = PROVIDER_MODEL_ENV_VARS.get(p, "")
    explicit = os.getenv(env_var, "").strip() if env_var else ""
    if explicit:
        return explicit
    legacy_prov = os.getenv("LLM_PROVIDER", LLM_PROVIDER).strip().lower()
    legacy_model = os.getenv("LLM_MODEL", "").strip()
    if legacy_model and legacy_prov == p:
        return legacy_model
    return PROVIDER_MODELS[p][0]


def get_llm_settings() -> tuple[str, str]:
    """Return active (provider, model_name): auto-selected from configured env keys, or UI choice among multiples."""
    configured = get_configured_providers()
    session_prov = str(get_session_value("llm_provider", "") or "").strip().lower()
    env_prov = str(os.getenv("LLM_PROVIDER", LLM_PROVIDER) or "").strip().lower()
    if len(configured) == 1:
        provider = configured[0]
    elif len(configured) > 1:
        if session_prov in configured:
            provider = session_prov
        elif env_prov in configured:
            provider = env_prov
        else:
            provider = configured[0]
    else:
        if session_prov in PROVIDER_MODELS:
            provider = session_prov
        elif env_prov in PROVIDER_MODELS:
            provider = env_prov
        else:
            provider = "groq"
    return provider, get_preferred_model(provider)


def get_telegram_bot_token() -> str:
    """Resolve Telegram Bot HTTP API token from session override or environment."""
    val = get_session_value("telegram_bot_token", None)
    if val is not None and str(val).strip():
        return str(val).strip()
    return str(os.getenv("TELEGRAM_BOT_TOKEN", TELEGRAM_BOT_TOKEN) or "").strip()


def get_telegram_profile() -> dict[str, Any]:
    """Return non-secret Telegram user profile and enabled status."""
    chat_id = str(
        get_session_value(
            "telegram_chat_id",
            os.getenv("TELEGRAM_CHAT_ID", TELEGRAM_CHAT_ID or TELEGRAM_USER_ID),
        )
        or ""
    ).strip()
    first_name = str(
        get_session_value("telegram_first_name", os.getenv("TELEGRAM_FIRST_NAME", TELEGRAM_FIRST_NAME))
        or ""
    ).strip()
    last_name = str(
        get_session_value("telegram_last_name", os.getenv("TELEGRAM_LAST_NAME", TELEGRAM_LAST_NAME))
        or ""
    ).strip()
    channels = list(get_session_value("approval_channels", []))
    telegram_in_channels = any("telegram" in str(c).lower() for c in channels)
    enabled = bool(
        get_session_value("telegram_enabled", bool(get_telegram_bot_token() and chat_id))
    ) or telegram_in_channels
    return {
        "configured": bool(get_telegram_bot_token() and chat_id),
        "bot_token_present": bool(get_telegram_bot_token()),
        "enabled": enabled,
        "chat_id": chat_id,
        "first_name": first_name,
        "last_name": last_name,
    }


def upsert_env_vars(updates: dict[str, str]) -> None:
    """Safely update key=value pairs in project .env (never in source/public files)."""
    if _running_under_pytest():
        return
    env_path = PROJECT_ROOT / ".env"
    existing_lines: list[str] = (
        env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    )
    remaining = {k: str(v) for k, v in updates.items() if v is not None}
    out_lines: list[str] = []
    for line in existing_lines:
        stripped = line.strip()
        replaced = False
        if stripped and not stripped.startswith("#") and "=" in line:
            k = line.split("=", 1)[0].strip()
            if k in remaining:
                out_lines.append(f"{k}={remaining.pop(k)}")
                replaced = True
        if not replaced:
            out_lines.append(line)
    for k, v in remaining.items():
        out_lines.append(f"{k}={v}")
    env_path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    for k, v in updates.items():
        if v is not None:
            os.environ[k] = str(v)


def remove_env_vars(keys: list[str]) -> None:
    """Remove specified keys from os.environ and project .env (no-op on disk under pytest)."""
    drop_set = {str(k).strip() for k in keys if str(k).strip()}
    for k in drop_set:
        os.environ.pop(k, None)
    if _running_under_pytest():
        return
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    existing_lines = env_path.read_text(encoding="utf-8").splitlines()
    kept_lines: list[str] = []
    for line in existing_lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in line:
            k = line.split("=", 1)[0].strip()
            if k in drop_set:
                continue
        kept_lines.append(line)
    env_path.write_text("\n".join(kept_lines) + ("\n" if kept_lines else ""), encoding="utf-8")


def get_api_key(provider: str) -> str:
    """Resolve API key for the requested provider from session or env."""
    provider = provider.lower()
    env_map = {
        "groq": ("groq_api_key", GROQ_API_KEY, "GROQ_API_KEY"),
        "openai": ("openai_api_key", OPENAI_API_KEY, "OPENAI_API_KEY"),
        "anthropic": ("anthropic_api_key", ANTHROPIC_API_KEY, "ANTHROPIC_API_KEY"),
    }
    session_key, _default_val, env_name = env_map.get(provider, ("", "", ""))
    if session_key:
        val = get_session_value(session_key, None)
        if val:
            return str(val)
    return os.environ.get(env_name, "") if env_name else ""
