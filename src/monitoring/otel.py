"""OpenTelemetry TracerProvider, SimpleSpanProcessor, InMemorySpanExporter, and JSON export."""

from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from src import config

_LOCK = threading.Lock()
_EXPORTER: InMemorySpanExporter | None = None
_PROVIDER: TracerProvider | None = None
_CONFIGURED_OTLP_KEYS: set[tuple[str, str]] = set()
_OTLP_STATUS: dict[str, Any] = {
    "enabled": False,
    "endpoint": "",
    "protocol": "gRPC",
    "error": None,
}


def init_otel_tracer(service_name: str = "inbox-calendar-agent") -> TracerProvider:
    """Initialize global OpenTelemetry TracerProvider with InMemorySpanExporter."""
    global _EXPORTER, _PROVIDER
    with _LOCK:
        if _PROVIDER is not None:
            return _PROVIDER

        _EXPORTER = InMemorySpanExporter()
        resource = Resource.create({"service.name": service_name})
        current = trace.get_tracer_provider()
        if isinstance(current, TracerProvider):
            provider = current
        else:
            provider = TracerProvider(resource=resource)
            trace.set_tracer_provider(provider)

        provider.add_span_processor(SimpleSpanProcessor(_EXPORTER))
        _PROVIDER = provider
        return _PROVIDER


def get_tracer(name: str = "agentware.inbox_calendar"):
    """Return an OpenTelemetry tracer, initializing the provider if necessary."""
    init_otel_tracer()
    return trace.get_tracer(name)


def get_exported_spans() -> list[dict[str, Any]]:
    """Serialize all in-memory OpenTelemetry spans into JSON-friendly dictionaries."""
    init_otel_tracer()
    assert _EXPORTER is not None
    spans = _EXPORTER.get_finished_spans()
    serialized: list[dict[str, Any]] = []
    for sp in spans:
        ctx = sp.get_span_context()
        parent_id = f"{sp.parent.span_id:016x}" if sp.parent else None
        duration_ms = (
            round((sp.end_time - sp.start_time) / 1_000_000, 3)
            if sp.end_time and sp.start_time
            else 0.0
        )
        serialized.append(
            {
                "name": sp.name,
                "trace_id": f"{ctx.trace_id:032x}",
                "span_id": f"{ctx.span_id:016x}",
                "parent_span_id": parent_id,
                "start_time_ns": sp.start_time,
                "end_time_ns": sp.end_time,
                "duration_ms": duration_ms,
                "status": sp.status.status_code.name if sp.status else "UNSET",
                "attributes": dict(sp.attributes) if sp.attributes else {},
                "events": [
                    {
                        "name": ev.name,
                        "timestamp_ns": ev.timestamp,
                        "attributes": dict(ev.attributes) if ev.attributes else {},
                    }
                    for ev in (sp.events or [])
                ],
            }
        )
    return serialized


def clear_spans() -> None:
    """Clear accumulated in-memory spans."""
    if _EXPORTER is not None:
        _EXPORTER.clear()


def export_traces_to_json(traces_dir: Path | None = None) -> Path:
    """Write all in-memory OTel spans to traces/trace_<timestamp>.json."""
    target_dir = traces_dir or config.TRACES_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = target_dir / f"trace_{ts}.json"
    payload = {
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "span_count": len(get_exported_spans()),
        "spans": get_exported_spans(),
    }
    out_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return out_path


def get_otlp_status() -> dict[str, Any]:
    """Return active OTLP exporter configuration status."""
    return dict(_OTLP_STATUS)


def sync_otlp_exporter() -> dict[str, Any]:
    """Attach an OTLP gRPC or HTTP/protobuf span exporter when otlp_enabled is True."""
    global _OTLP_STATUS
    enabled = bool(config.get_session_value("otlp_enabled", False))
    endpoint = str(config.get_session_value("otlp_endpoint", "http://localhost:4317") or "").strip()
    protocol = str(config.get_session_value("otlp_protocol", "gRPC") or "gRPC").strip()

    if not enabled or not endpoint or config._running_under_pytest():
        _OTLP_STATUS = {
            "enabled": False,
            "endpoint": endpoint,
            "protocol": protocol,
            "error": None,
        }
        return get_otlp_status()

    provider = init_otel_tracer()
    key = (protocol.lower(), endpoint)
    with _LOCK:
        if key not in _CONFIGURED_OTLP_KEYS:
            try:
                if "http" in protocol.lower():
                    from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                        OTLPSpanExporter as HttpOTLPExporter,
                    )

                    ep = endpoint if endpoint.rstrip("/").endswith("/v1/traces") else f"{endpoint.rstrip('/')}/v1/traces"
                    exporter = HttpOTLPExporter(endpoint=ep)
                else:
                    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
                        OTLPSpanExporter as GrpcOTLPExporter,
                    )

                    exporter = GrpcOTLPExporter(endpoint=endpoint, insecure=endpoint.startswith("http://"))

                provider.add_span_processor(SimpleSpanProcessor(exporter))
                _CONFIGURED_OTLP_KEYS.add(key)
                _OTLP_STATUS = {
                    "enabled": True,
                    "endpoint": endpoint,
                    "protocol": protocol,
                    "error": None,
                }
            except Exception as exc:
                _OTLP_STATUS = {
                    "enabled": False,
                    "endpoint": endpoint,
                    "protocol": protocol,
                    "error": str(exc),
                }
        else:
            _OTLP_STATUS = {
                "enabled": True,
                "endpoint": endpoint,
                "protocol": protocol,
                "error": None,
            }
    return get_otlp_status()


def force_flush_otel() -> None:
    """Flush active OTel tracer provider spans cleanly."""
    if _PROVIDER is not None and not config._running_under_pytest():
        try:
            _PROVIDER.force_flush(timeout_millis=1500)
        except Exception:
            pass
