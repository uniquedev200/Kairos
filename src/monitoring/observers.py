"""Langfuse and LangSmith callback adapters with client caching."""

from __future__ import annotations

import os
import threading
from typing import Any

from src import config

_CB_LOCK = threading.Lock()
_CACHED_CB_KEY: tuple[str, str, str] | None = None
_CACHED_STATUS: dict[str, Any] = {
    "langfuse_enabled": False,
    "langsmith_enabled": False,
    "callbacks": [],
}


def invalidate_callbacks_cache() -> None:
    """Clear cached callback handlers when observability settings change."""
    global _CACHED_CB_KEY
    with _CB_LOCK:
        _CACHED_CB_KEY = None


def init_observability_callbacks() -> dict[str, Any]:
    """Configure LangSmith env flags and return cached Langfuse CallbackHandler when keys exist."""
    global _CACHED_CB_KEY, _CACHED_STATUS

    langfuse_pub = str(config.get_session_value("langfuse_public_key", config.LANGFUSE_PUBLIC_KEY) or "")
    langfuse_sec = str(config.get_session_value("langfuse_secret_key", config.LANGFUSE_SECRET_KEY) or "")
    langfuse_host = str(config.get_session_value("langfuse_host", config.LANGFUSE_HOST) or "")
    langfuse_on = bool(config.get_session_value("langfuse_enabled", bool(langfuse_pub and langfuse_sec)))
    langsmith_key = str(config.get_session_value("langsmith_api_key", config.LANGSMITH_API_KEY) or "")
    langsmith_project = str(config.get_session_value("langsmith_project", config.LANGSMITH_PROJECT) or "")
    langsmith_on = bool(config.get_session_value("langsmith_enabled", bool(langsmith_key)))

    cache_key = (
        f"{langfuse_on}:{langfuse_pub}:{langfuse_host}",
        f"{langsmith_on}:{langsmith_key}",
        langsmith_project,
    )

    with _CB_LOCK:
        if _CACHED_CB_KEY == cache_key:
            return _CACHED_STATUS

        status: dict[str, Any] = {
            "langfuse_enabled": False,
            "langsmith_enabled": False,
            "callbacks": [],
        }

        if langfuse_on and langfuse_pub and langfuse_sec:
            os.environ["LANGFUSE_PUBLIC_KEY"] = langfuse_pub
            os.environ["LANGFUSE_SECRET_KEY"] = langfuse_sec
            if langfuse_host:
                os.environ["LANGFUSE_HOST"] = langfuse_host
            try:
                from langfuse.langchain import CallbackHandler

                handler = CallbackHandler(public_key=langfuse_pub)
                status["callbacks"].append(handler)
                status["langfuse_enabled"] = True
            except Exception as exc:
                status["langfuse_error"] = str(exc)

        if langsmith_on and langsmith_key:
            os.environ["LANGCHAIN_TRACING_V2"] = "true"
            os.environ["LANGSMITH_TRACING"] = "true"
            os.environ["LANGSMITH_API_KEY"] = langsmith_key
            os.environ["LANGCHAIN_API_KEY"] = langsmith_key
            os.environ["LANGCHAIN_PROJECT"] = langsmith_project or "agentware-inbox-agent"
            os.environ["LANGSMITH_PROJECT"] = langsmith_project or "agentware-inbox-agent"
            status["langsmith_enabled"] = True

        _CACHED_CB_KEY = cache_key
        _CACHED_STATUS = status
        return status


def get_langchain_callbacks() -> list[Any]:
    """Return active cached LangChain callback handlers."""
    return init_observability_callbacks()["callbacks"]
