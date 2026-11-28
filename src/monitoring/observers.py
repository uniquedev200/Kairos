"""Langfuse and LangSmith callback adapters."""

from __future__ import annotations

import os
from typing import Any

from src import config


def init_observability_callbacks() -> dict[str, Any]:
    """Configure LangSmith env flags and build Langfuse CallbackHandler when keys exist."""
    status: dict[str, Any] = {
        "langfuse_enabled": False,
        "langsmith_enabled": False,
        "callbacks": [],
    }

    langfuse_pub = config.get_session_value("langfuse_public_key", config.LANGFUSE_PUBLIC_KEY)
    langfuse_sec = config.get_session_value("langfuse_secret_key", config.LANGFUSE_SECRET_KEY)
    langfuse_host = config.get_session_value("langfuse_host", config.LANGFUSE_HOST)

    if langfuse_pub and langfuse_sec:
        os.environ["LANGFUSE_PUBLIC_KEY"] = str(langfuse_pub)
        os.environ["LANGFUSE_SECRET_KEY"] = str(langfuse_sec)
        if langfuse_host:
            os.environ["LANGFUSE_HOST"] = str(langfuse_host)
        try:
            from langfuse.langchain import CallbackHandler

            handler = CallbackHandler(public_key=str(langfuse_pub))
            status["callbacks"].append(handler)
            status["langfuse_enabled"] = True
        except Exception as exc:
            status["langfuse_error"] = str(exc)

    langsmith_key = config.get_session_value("langsmith_api_key", config.LANGSMITH_API_KEY)
    langsmith_project = config.get_session_value("langsmith_project", config.LANGSMITH_PROJECT)
    if langsmith_key:
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGSMITH_TRACING"] = "true"
        os.environ["LANGSMITH_API_KEY"] = str(langsmith_key)
        os.environ["LANGCHAIN_API_KEY"] = str(langsmith_key)
        os.environ["LANGCHAIN_PROJECT"] = str(langsmith_project or "agentware-inbox-agent")
        os.environ["LANGSMITH_PROJECT"] = str(langsmith_project or "agentware-inbox-agent")
        status["langsmith_enabled"] = True

    return status


def get_langchain_callbacks() -> list[Any]:
    """Return active LangChain callback handlers (Langfuse, etc.)."""
    return init_observability_callbacks()["callbacks"]
