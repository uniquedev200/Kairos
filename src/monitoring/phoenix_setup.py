"""Arize Phoenix in-process server and OpenInference + OTel HTTP trace exporter."""

from __future__ import annotations

import os
import threading
from typing import Any

from src import config
from src.monitoring.otel import init_otel_tracer

_PHOENIX_LOCK = threading.Lock()
_PHOENIX_INITIALIZED = False
_PHOENIX_PROVIDER = None
_PHOENIX_SESSION = None
_PHOENIX_ERROR: str | None = None


def get_phoenix_status() -> dict[str, Any]:
    """Return current Arize Phoenix server & OpenInference instrumentation status."""
    return {
        "initialized": bool(_PHOENIX_INITIALIZED),
        "running": bool(_PHOENIX_INITIALIZED and _PHOENIX_SESSION is not None),
        "url": f"http://localhost:{config.PHOENIX_PORT}",
        "error": _PHOENIX_ERROR,
    }


def init_phoenix():
    """Launch Arize Phoenix UI on http://localhost:6006 and stream OpenTelemetry + LangChain spans."""
    global _PHOENIX_INITIALIZED, _PHOENIX_PROVIDER, _PHOENIX_SESSION, _PHOENIX_ERROR
    with _PHOENIX_LOCK:
        if _PHOENIX_INITIALIZED and _PHOENIX_PROVIDER is not None:
            return _PHOENIX_PROVIDER
        try:
            import phoenix as px
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
            from opentelemetry.sdk.trace.export import SimpleSpanProcessor

            os.environ["PHOENIX_PORT"] = str(config.PHOENIX_PORT)
            if _PHOENIX_SESSION is None:
                _PHOENIX_SESSION = px.launch_app()

            endpoint = f"http://localhost:{config.PHOENIX_PORT}/v1/traces"
            otel_provider = init_otel_tracer()
            otel_provider.add_span_processor(
                SimpleSpanProcessor(OTLPSpanExporter(endpoint=endpoint))
            )

            try:
                from openinference.instrumentation.langchain import LangChainInstrumentor

                inst = LangChainInstrumentor()
                if not inst.is_instrumented_by_opentelemetry:
                    inst.instrument(tracer_provider=otel_provider)
            except Exception:
                pass

            _PHOENIX_PROVIDER = otel_provider
            _PHOENIX_INITIALIZED = True
            _PHOENIX_ERROR = None
            return otel_provider
        except Exception as exc:
            _PHOENIX_ERROR = str(exc)
            return None
