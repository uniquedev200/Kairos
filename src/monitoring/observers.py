"""Langfuse and LangSmith callback adapters with client registration and explicit flush."""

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
_ACTIVE_LANGFUSE_CLIENTS: list[Any] = []
_ACTIVE_LANGSMITH_CLIENTS: list[Any] = []
_ACTIVE_LANGSMITH_TRACERS: list[Any] = []


def invalidate_callbacks_cache() -> None:
    """Clear cached callback handlers when observability settings change."""
    global _CACHED_CB_KEY
    with _CB_LOCK:
        _CACHED_CB_KEY = None


def init_observability_callbacks() -> dict[str, Any]:
    """Configure LangSmith tracers and Langfuse CallbackHandlers when credentials are set."""
    global _CACHED_CB_KEY, _CACHED_STATUS

    langfuse_pub = str(config.get_session_value("langfuse_public_key", config.LANGFUSE_PUBLIC_KEY) or "").strip()
    langfuse_sec = str(config.get_session_value("langfuse_secret_key", config.LANGFUSE_SECRET_KEY) or "").strip()
    langfuse_host = str(config.get_session_value("langfuse_host", config.LANGFUSE_HOST) or "").strip()
    langfuse_on = bool(config.get_session_value("langfuse_enabled", bool(langfuse_pub and langfuse_sec)))
    langsmith_key = str(config.get_session_value("langsmith_api_key", config.LANGSMITH_API_KEY) or "").strip()
    langsmith_project = str(config.get_session_value("langsmith_project", config.LANGSMITH_PROJECT) or "").strip()
    langsmith_on = bool(config.get_session_value("langsmith_enabled", bool(langsmith_key)))

    cache_key = (
        f"{langfuse_on}:{langfuse_pub}:{langfuse_sec}:{langfuse_host}",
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
        _ACTIVE_LANGFUSE_CLIENTS.clear()
        _ACTIVE_LANGSMITH_CLIENTS.clear()
        _ACTIVE_LANGSMITH_TRACERS.clear()

        if langfuse_on and langfuse_pub and langfuse_sec:
            os.environ["LANGFUSE_PUBLIC_KEY"] = langfuse_pub
            os.environ["LANGFUSE_SECRET_KEY"] = langfuse_sec
            if langfuse_host:
                os.environ["LANGFUSE_HOST"] = langfuse_host
                os.environ["LANGFUSE_BASE_URL"] = langfuse_host
            try:
                from langfuse import Langfuse
                from langfuse.langchain import CallbackHandler

                lf_kwargs: dict[str, Any] = {
                    "public_key": langfuse_pub,
                    "secret_key": langfuse_sec,
                }
                if langfuse_host:
                    lf_kwargs["base_url"] = langfuse_host
                lf_client = Langfuse(**lf_kwargs)
                _ACTIVE_LANGFUSE_CLIENTS.append(lf_client)

                handler = CallbackHandler(public_key=langfuse_pub)
                status["callbacks"].append(handler)
                status["langfuse_enabled"] = True
            except Exception as exc:
                status["langfuse_error"] = str(exc)

        if langsmith_on and langsmith_key:
            proj = langsmith_project or "agentware-inbox-agent"
            os.environ["LANGCHAIN_TRACING_V2"] = "true"
            os.environ["LANGSMITH_TRACING"] = "true"
            os.environ["LANGSMITH_API_KEY"] = langsmith_key
            os.environ["LANGCHAIN_API_KEY"] = langsmith_key
            os.environ["LANGCHAIN_PROJECT"] = proj
            os.environ["LANGSMITH_PROJECT"] = proj
            try:
                from langchain_core.tracers.langchain import LangChainTracer
                from langsmith import Client as LangSmithClient

                ls_client = LangSmithClient(api_key=langsmith_key)
                tracer_cb = LangChainTracer(project_name=proj, client=ls_client)
                _ACTIVE_LANGSMITH_CLIENTS.append(ls_client)
                _ACTIVE_LANGSMITH_TRACERS.append(tracer_cb)
                status["callbacks"].append(tracer_cb)
                status["langsmith_enabled"] = True
            except Exception as exc:
                status["langsmith_error"] = str(exc)

        _CACHED_CB_KEY = cache_key
        _CACHED_STATUS = status
        return status


def get_langchain_callbacks() -> list[Any]:
    """Return active cached LangChain callback handlers."""
    return list(init_observability_callbacks()["callbacks"])


def flush_observability_callbacks() -> None:
    """Explicitly flush pending Langfuse & LangSmith trace batches after each agent turn."""
    if config._running_under_pytest():
        return
    with _CB_LOCK:
        lf_clients = list(_ACTIVE_LANGFUSE_CLIENTS)
        ls_tracers = list(_ACTIVE_LANGSMITH_TRACERS)
        ls_clients = list(_ACTIVE_LANGSMITH_CLIENTS)
    for tr in ls_tracers:
        try:
            tr.wait_for_futures()
        except Exception:
            pass
    for lc in ls_clients:
        try:
            lc.flush()
        except Exception:
            pass
    for lf in lf_clients:
        try:
            lf.flush()
        except Exception:
            pass
