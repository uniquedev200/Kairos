"""Arize Phoenix in-process server and OpenInference tracer hooks."""

from __future__ import annotations

import os
import threading

from src import config

_PHOENIX_LOCK = threading.Lock()
_PHOENIX_INITIALIZED = False
_PHOENIX_PROVIDER = None


def init_phoenix():
    """Launch Arize Phoenix UI on http://localhost:6006 and register OpenInference hooks."""
    global _PHOENIX_INITIALIZED, _PHOENIX_PROVIDER
    with _PHOENIX_LOCK:
        if _PHOENIX_INITIALIZED:
            return _PHOENIX_PROVIDER
        try:
            import phoenix as px
            from phoenix.otel import register

            os.environ.setdefault("PHOENIX_PORT", str(config.PHOENIX_PORT))
            px.launch_app(port=config.PHOENIX_PORT)
            tracer_provider = register(
                project_name="inbox-calendar-agent",
                set_global_tracer_provider=False,
            )
            try:
                from openinference.instrumentation.langchain import LangChainInstrumentor

                LangChainInstrumentor().instrument(tracer_provider=tracer_provider)
            except Exception:
                pass

            _PHOENIX_PROVIDER = tracer_provider
            _PHOENIX_INITIALIZED = True
            return tracer_provider
        except Exception:
            return None
