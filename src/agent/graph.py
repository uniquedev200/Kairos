"""LangGraph workflow, nodes, multi-provider LLM factory, routing, and step limits."""

from __future__ import annotations

import contextvars
import json
import re
import threading
import time
from datetime import datetime
from typing import Any, Optional

_LIVE_NODE_EVENT_CB: contextvars.ContextVar[Optional[Any]] = contextvars.ContextVar(
    "_LIVE_NODE_EVENT_CB", default=None
)

MUTATING_TOOLS: set[str] = {
    "stage_calendar_event",
    "stage_email_draft",
    "cancel_calendar_event",
    "confirm_and_dispatch_action",
    "send_agent_notification",
}

_ACTION_CLAIM_RE = re.compile(
    r"(?i)(?:"
    r"\b(?:i(?:'ve|\s+have)\s+|already\s+|now\s+|successfully\s+|event\s+has\s+been\s+|draft\s+has\s+been\s+|meeting\s+has\s+been\s+)"
    r"(?:staged|scheduled|booked|drafted|rebooked|rescheduled|cancelled|canceled|sent)\b"
    r"|\b(?:email\s+draft|calendar\s+(?:event|cancellation)|meeting|draft|reschedule)\s+(?:has\s+been\s+)?(?:staged|scheduled|booked|drafted|cancelled|canceled|sent)\b"
    r"|\bawaiting\s+(?:your\s+)?hitl\s+approval\b"
    r"|\bact_[0-9a-f]{6,12}\b"
    r")"
)
_CALENDAR_QUERY_RE = re.compile(
    r"(?i)\b(?:calendar|events?|scheduled?|schedule|meetings?|my\s+agenda|daily\s+agenda|free\s+slots?|busy|availability)\b"
)
_CALENDAR_READ_TOOLS: set[str] = {"list_calendar_events", "check_calendar_availability"}
_EMAIL_QUERY_RE = re.compile(
    r"(?i)\b(?:emails?|inbox|sent|mails?|messages?|received|email\s+history|threads?)\b"
)
_EMAIL_READ_TOOLS: set[str] = {
    "fetch_unread_emails",
    "get_email_details",
    "query_email_history_tool",
    "read_email_attachments",
}


def parse_rate_limit_retry_seconds(err_str: str) -> Optional[float]:
    """Parse provider retry delay like '17m34.512s', '12.5s', or '450ms' from a 429 error string."""
    if not err_str:
        return None
    m = re.search(
        r"try again in\s+(?:(\d+)h)?(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s|(\d+(?:\.\d+)?)ms)",
        err_str,
        flags=re.IGNORECASE,
    )
    if not m:
        return None
    hours = float(m.group(1) or 0)
    minutes = float(m.group(2) or 0)
    seconds = float(m.group(3) or 0)
    millis = float(m.group(4) or 0)
    total = hours * 3600.0 + minutes * 60.0 + seconds + millis / 1000.0
    return total if total > 0 else None


def _detect_unexecuted_action_claim(
    text: str,
    trajectory: list[str],
    user_text: str = "",
    has_current_email: bool = False,
) -> bool:
    """Return True if the model claimed a booking/draft/cancellation/HITL ID happened with zero mutating tools run."""
    if not text or any(t in MUTATING_TOOLS for t in trajectory):
        return False
    q = str(user_text or "")
    # Allow reporting existing HITL status only when the user explicitly asked to inspect the HITL queue
    if re.search(r"(?i)\b(?:hitl\s+queue|pending\s+actions?|what(?:'s| is)\s+in\s+(?:the\s+)?hitl)\b", q):
        return False
    # Do not flag summaries of historical/unread emails when a read tool ran on a read-only question
    if not has_current_email and trajectory:
        if not re.search(r"(?i)\b(?:book|schedule|reschedul\w*|cancel|draft|send|reply|stage|ask|apolog\w*)\b", q):
            return False
    return bool(_ACTION_CLAIM_RE.search(text))


def _detect_ungrounded_read_query(
    user_text: str,
    resp_text: str,
    trajectory: list[str],
    pattern: re.Pattern[str],
    required_tools: set[str],
    has_current_email: bool = False,
) -> bool:
    """Return True if a calendar or email read question was answered without calling its read tools."""
    if (
        not resp_text
        or has_current_email
        or any(t in required_tools for t in trajectory)
        or any(t in MUTATING_TOOLS for t in trajectory)
    ):
        return False
    q = str(user_text or "")
    if not pattern.search(q):
        return False
    if re.search(r"(?i)\b(?:hitl|approval\s+queue|pending\s+actions?)\b", q):
        return False
    # If the user is asking the agent to take an outreach/scheduling action rather than inspect history, don't hijack
    has_action_or_outreach = bool(
        re.search(
            r"(?i)\b(?:reschedul\w*|book|schedule\b|cancel|draft|send|reply|apolog\w*|ask|tell|write|message|remind|request|follow[- ]?up|let\s+\w+\s+know)\b",
            q,
        )
    )
    has_explicit_lookup = bool(
        re.search(
            r"(?i)\b(?:received|history|all\s+the\s+emails|recent\s+emails|unread\s+emails|"
            r"what\s+(?:events|emails|is\s+on\s+my\s+calendar|are\s+my\s+meetings)\b|"
            r"events\s+scheduled|check\s+my\s+(?:calendar|availability)|free\s+slots?)\b",
            q,
        )
    )
    if has_action_or_outreach and not has_explicit_lookup:
        return False
    return True

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, RemoveMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph

from src import config
from src.agent.persistence import PostgresIdempotencyLedger, get_checkpointer, sync_turn_to_postgres_async
from src.agent.prompts import build_system_prompt
from src.agent.state import AgentState
from src.monitoring.observers import flush_observability_callbacks, get_langchain_callbacks
from src.monitoring.otel import force_flush_otel, get_tracer
from src.security.dlp import contains_canary_leak, mask_pii
from src.security.guard import screen_prompt_injection
from src.services.media_extractor import detect_email_urgency
from src.tools.office_tools import (
    add_active_known_recipients,
    extract_emails_from_obj,
    set_active_canary,
    set_active_known_recipients,
    set_active_urgency,
)
from src.tools.registry import bind_tools_to_llm, get_tool_map

_LLM_CACHE_LOCK = threading.Lock()
_LLM_CACHE: dict[tuple[str, str, str, float], Any] = {}


def build_llm(
    provider: Optional[str] = None,
    model_name: Optional[str] = None,
    api_key: Optional[str] = None,
    temperature: float = 0.0,
) -> Any:
    """Instantiate (and reuse via keep-alive pool) a LangChain chat model for Groq, OpenAI, or Anthropic."""
    default_provider, default_model = config.get_llm_settings()
    resolved_provider = (provider or default_provider).lower()
    resolved_model = model_name or (
        default_model
        if resolved_provider == default_provider
        else config.PROVIDER_MODELS.get(resolved_provider, [default_model])[0]
    )
    resolved_key = api_key or config.get_api_key(resolved_provider)
    cache_key = (resolved_provider, resolved_model, resolved_key or "", float(temperature))

    with _LLM_CACHE_LOCK:
        cached = _LLM_CACHE.get(cache_key)
        if cached is not None:
            return cached

    if resolved_provider == "openai":
        from langchain_openai import ChatOpenAI

        client: Any = ChatOpenAI(
            model=resolved_model,
            api_key=resolved_key or None,
            temperature=temperature,
            timeout=15.0,
            max_retries=0,
        )
    elif resolved_provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        client = ChatAnthropic(
            model=resolved_model,
            api_key=resolved_key or None,
            temperature=temperature,
            timeout=15.0,
            max_retries=0,
        )
    else:
        from langchain_groq import ChatGroq

        client = ChatGroq(
            model=resolved_model,
            api_key=resolved_key or None,
            temperature=temperature,
            request_timeout=12.0,
            max_retries=0,
        )

    with _LLM_CACHE_LOCK:
        if len(_LLM_CACHE) >= 16:
            _LLM_CACHE.clear()
        _LLM_CACHE[cache_key] = client
    return client


def _get_sliding_window_turns() -> int:
    val = config.get_session_value("sliding_window_turns", config.SLIDING_WINDOW_TURNS)
    try:
        return max(1, int(val))
    except (TypeError, ValueError):
        return config.SLIDING_WINDOW_TURNS


def _split_into_turns(messages: list[AnyMessage]) -> list[list[AnyMessage]]:
    """Group messages into conversation turns, each anchored at a HumanMessage."""
    turns: list[list[AnyMessage]] = []
    current: list[AnyMessage] = []
    for msg in messages:
        if isinstance(msg, HumanMessage):
            if current:
                turns.append(current)
            current = [msg]
        else:
            current.append(msg)
    if current:
        turns.append(current)
    return turns


def _extract_turn_summary_pair(turn: list[AnyMessage]) -> list[AnyMessage]:
    """Return [HumanMessage, final AIMessage] for a completed turn, stripping stale tool blobs."""
    kept: list[AnyMessage] = []
    human = next((m for m in turn if isinstance(m, HumanMessage)), None)
    if human is not None:
        kept.append(human)
    final_ai = next(
        (m for m in reversed(turn) if isinstance(m, AIMessage) and str(m.content or "").strip() and not getattr(m, "tool_calls", None)),
        None,
    )
    if final_ai is not None:
        kept.append(final_ai)
    return kept


def _compact_tool_result_for_llm(tool_name: str, output: Any) -> str:
    """Serialize a high-signal, token-efficient JSON string for ToolMessage without stripping reasoning anchors."""
    if not isinstance(output, dict):
        return json.dumps(output, default=str, separators=(",", ":"))

    if tool_name in MUTATING_TOOLS:
        compact: dict[str, Any] = {
            k: v for k, v in output.items() if k not in ("payload", "linked_cancellation")
        }
        p = output.get("payload")
        if isinstance(p, dict):
            for key in ("recipient", "subject", "title", "start_time", "end_time", "event_id", "replaces_event_id"):
                if key in p and p.get(key) is not None:
                    compact[key] = p.get(key)
        linked = output.get("linked_cancellation")
        if isinstance(linked, dict):
            compact["linked_cancellation"] = {
                k: linked[k] for k in ("status", "action_id", "action_type") if k in linked
            }
        return json.dumps(compact, default=str, separators=(",", ":"))

    if tool_name == "list_calendar_events":
        events_out = []
        for ev in output.get("events") or []:
            if not isinstance(ev, dict):
                continue
            item: dict[str, Any] = {
                k: ev[k]
                for k in ("id", "title", "start_time", "end_time", "status", "external_attendees")
                if k in ev
            }
            if not item.get("external_attendees") and ev.get("attendees"):
                item["attendees"] = ev["attendees"]
            desc = str(ev.get("description") or "").strip()
            if desc:
                item["description"] = desc[:120] + ("..." if len(desc) > 120 else "")
            events_out.append(item)
        return json.dumps(
            {
                "status": output.get("status", "ok"),
                "count": output.get("count", len(events_out)),
                "owner_email": output.get("owner_email", ""),
                "events": events_out,
            },
            default=str,
            separators=(",", ":"),
        )

    if tool_name in ("get_email_details", "fetch_unread_emails"):
        def _slim_email(em: dict[str, Any], body_cap: int) -> dict[str, Any]:
            scr = em.get("security_screening") or {}
            is_safe = bool(scr.get("is_safe", True))
            slim: dict[str, Any] = {
                k: em[k]
                for k in ("id", "thread_id", "sender", "recipient", "subject", "received_at")
                if k in em
            }
            slim["safe"] = is_safe
            if not is_safe and scr.get("reason"):
                slim["security_reason"] = scr.get("reason")
            headers = em.get("headers") or {}
            reply_to = str(headers.get("Reply-To") or "").strip()
            if reply_to and reply_to.lower() != str(em.get("sender") or "").strip().lower():
                slim["reply_to"] = reply_to
            iso = str(em.get("isolated_content") or "")
            if len(iso) > body_cap:
                iso = iso[:body_cap] + "\n...[truncated]\n</untrusted_email_body>"
            slim["isolated_content"] = iso
            return slim

        if tool_name == "get_email_details" and isinstance(output.get("email"), dict):
            return json.dumps(
                {"status": output.get("status", "ok"), "email": _slim_email(output["email"], 2000)},
                default=str,
                separators=(",", ":"),
            )
        if tool_name == "fetch_unread_emails" and isinstance(output.get("emails"), list):
            emails = output["emails"]
            cap = 2000 if len(emails) <= 1 else 900
            return json.dumps(
                {
                    "status": output.get("status", "ok"),
                    "count": output.get("count", len(emails)),
                    "emails": [_slim_email(e, cap) for e in emails if isinstance(e, dict)],
                },
                default=str,
                separators=(",", ":"),
            )

    return json.dumps(output, default=str, separators=(",", ":"))


def _compact_stale_tool_message(msg: ToolMessage) -> ToolMessage:
    """Compact an older read-only ToolMessage from >=2 steps ago while keeping IDs/senders/times."""
    raw = str(msg.content or "")
    if len(raw) <= 750 or msg.name not in ("fetch_unread_emails", "get_email_details", "list_calendar_events"):
        return msg
    try:
        data = json.loads(raw)
    except Exception:
        return msg
    if not isinstance(data, dict):
        return msg

    if msg.name == "get_email_details" and isinstance(data.get("email"), dict):
        em = data["email"]
        summary = {
            "status": data.get("status", "ok"),
            "email": {
                k: em[k]
                for k in ("id", "thread_id", "sender", "recipient", "subject", "received_at", "safe", "reply_to")
                if k in em
            },
            "note": "Earlier email body compacted; full facts already reviewed.",
        }
        return ToolMessage(
            content=json.dumps(summary, default=str, separators=(",", ":")),
            tool_call_id=msg.tool_call_id,
            name=msg.name,
        )
    if msg.name == "fetch_unread_emails" and isinstance(data.get("emails"), list):
        summary = {
            "status": data.get("status", "ok"),
            "count": data.get("count", len(data["emails"])),
            "emails": [
                {k: e[k] for k in ("id", "thread_id", "sender", "subject", "received_at", "safe") if k in e}
                for e in data["emails"]
                if isinstance(e, dict)
            ],
            "note": "Earlier batch compacted; call get_email_details(id) if body needed.",
        }
        return ToolMessage(
            content=json.dumps(summary, default=str, separators=(",", ":")),
            tool_call_id=msg.tool_call_id,
            name=msg.name,
        )
    if msg.name == "list_calendar_events" and isinstance(data.get("events"), list):
        summary = {
            "status": data.get("status", "ok"),
            "count": data.get("count", len(data["events"])),
            "events": [
                {k: ev[k] for k in ("id", "title", "start_time", "end_time", "external_attendees") if k in ev}
                for ev in data["events"]
                if isinstance(ev, dict)
            ],
        }
        compact_str = json.dumps(summary, default=str, separators=(",", ":"))
        if len(compact_str) < len(raw):
            return ToolMessage(content=compact_str, tool_call_id=msg.tool_call_id, name=msg.name)
    return msg


_INLINE_FILE_RE = re.compile(
    r"<untrusted_(?:file_content|attachment)\b[^>]*>.*?</untrusted_(?:file_content|attachment)>",
    re.DOTALL | re.IGNORECASE,
)


def _compact_human_after_mutation(msg: HumanMessage) -> HumanMessage:
    """Strip heavy inline file payloads on Turn 2+ once a mutating tool already staged/notified."""
    txt = str(msg.content or "")
    if "<untrusted_file_content" not in txt and "<untrusted_attachment" not in txt:
        return msg
    compacted = _INLINE_FILE_RE.sub("[Inline file content reviewed & staged]", txt)
    if len(compacted) >= len(txt):
        return msg
    return HumanMessage(content=compacted, id=getattr(msg, "id", None))


def _compact_active_turn_messages(active_turn: list[AnyMessage]) -> list[AnyMessage]:
    """Keep the latest tool round verbatim while compacting older read-only ToolMessages & reviewed attachments."""
    last_tc_idx = -1
    has_mutated = False
    for i, m in enumerate(active_turn):
        if isinstance(m, AIMessage) and getattr(m, "tool_calls", None):
            last_tc_idx = i
        if isinstance(m, ToolMessage) and getattr(m, "name", None) in MUTATING_TOOLS:
            has_mutated = True
    if last_tc_idx <= 0 and not has_mutated:
        return active_turn

    out: list[AnyMessage] = []
    for i, m in enumerate(active_turn):
        if i == 0 and has_mutated and isinstance(m, HumanMessage):
            out.append(_compact_human_after_mutation(m))
        elif i < last_tc_idx and isinstance(m, ToolMessage):
            out.append(_compact_stale_tool_message(m))
        else:
            out.append(m)
    return out


def _build_windowed_llm_messages(
    messages: list[AnyMessage], window_turns: Optional[int] = None
) -> list[AnyMessage]:
    """Inject only the last `window_turns` completed turns (Human + final AI) plus compacted active turn."""
    k = window_turns if window_turns is not None else _get_sliding_window_turns()
    turns = _split_into_turns(list(messages))
    if not turns:
        return []
    if len(turns) == 1:
        return _compact_active_turn_messages(turns[0])

    prior_turns = turns[:-1][-k:]
    active_turn = _compact_active_turn_messages(turns[-1])
    windowed: list[AnyMessage] = []
    for t in prior_turns:
        windowed.extend(_extract_turn_summary_pair(t))
    windowed.extend(active_turn)
    return windowed


def _compute_prune_removals(
    existing_messages: list[AnyMessage], window_turns: Optional[int] = None
) -> list[RemoveMessage]:
    """Compute RemoveMessage ops so checkpoint retains only the last `window_turns` turns (Human + final AI).

    Called when the active turn produces its final response (`response` is appended alongside these removals).
    """
    k = window_turns if window_turns is not None else _get_sliding_window_turns()
    turns = _split_into_turns(list(existing_messages))
    if not turns:
        return []

    # Active turn is turns[-1]; after appending the final AIMessage, we want at most `k` total turns
    # (so keep at most `k - 1` completed prior turns + current turn's HumanMessage).
    keep_ids: set[str] = set()
    prior_to_keep = turns[:-1][-(max(0, k - 1)):] if k > 1 else []
    for t in prior_to_keep:
        for m in _extract_turn_summary_pair(t):
            if getattr(m, "id", None):
                keep_ids.add(str(m.id))

    current_turn = turns[-1]
    current_human = next((m for m in current_turn if isinstance(m, HumanMessage)), None)
    if current_human is not None and getattr(current_human, "id", None):
        keep_ids.add(str(current_human.id))

    removals: list[RemoveMessage] = []
    for m in existing_messages:
        mid = getattr(m, "id", None)
        if mid and str(mid) not in keep_ids:
            removals.append(RemoveMessage(id=str(mid)))
    return removals


def _extract_tokens(msg: AIMessage) -> tuple[int, int, int]:
    usage = getattr(msg, "usage_metadata", None) or {}
    in_tok = int(usage.get("input_tokens", 0) or 0)
    out_tok = int(usage.get("output_tokens", 0) or 0)
    total_tok = int(usage.get("total_tokens", in_tok + out_tok) or 0)
    if total_tok == 0:
        resp_meta = getattr(msg, "response_metadata", {}) or {}
        tok = resp_meta.get("token_usage") or resp_meta.get("usage") or {}
        in_tok = int(tok.get("prompt_tokens", tok.get("input_tokens", 0)) or 0)
        out_tok = int(tok.get("completion_tokens", tok.get("output_tokens", 0)) or 0)
        total_tok = int(tok.get("total_tokens", in_tok + out_tok) or 0)
    return in_tok, out_tok, total_tok


def build_media_trace_step(
    email: Optional[dict[str, Any]],
    latency_ms: Optional[float] = None,
) -> Optional[dict[str, Any]]:
    """Build a Langfuse-compatible Monitor span describing extracted email attachments (None when absent)."""
    if not isinstance(email, dict):
        return None
    atts = email.get("attachments") or []
    if not atts:
        return None

    files_summary: list[dict[str, Any]] = []
    extractors: list[str] = []
    total_chars = 0
    for att in atts:
        if not isinstance(att, dict):
            continue
        fname = str(att.get("filename") or "attachment")
        ext_name = str(att.get("extractor") or att.get("kind") or "raw")
        txt = str(att.get("extracted_text") or "")
        total_chars += len(txt)
        if ext_name not in extractors:
            extractors.append(ext_name)
        files_summary.append(
            {
                "filename": fname,
                "mime_type": str(att.get("mime_type") or ""),
                "kind": str(att.get("kind") or "document"),
                "extractor": ext_name,
                "safety_status": str(att.get("safety_status") or "screened"),
                "safety_altered": bool(att.get("safety_altered", False)),
                "char_count": len(txt),
                "preview": txt[:320],
            }
        )

    if not files_summary:
        return None

    ms = float(latency_ms if latency_ms is not None else email.get("_hydration_latency_ms") or 0.0)
    hydrated = bool(email.get("attachments_hydrated") or any(a.get("extracted_text") for a in atts if isinstance(a, dict)))
    safety_report = email.get("_attachment_safety") or {}
    safety_status = str(safety_report.get("status") or (
        "blocked_injection" if any(f["safety_status"] == "blocked_injection" for f in files_summary)
        else "altered_nsfw" if any(f["safety_altered"] for f in files_summary)
        else "clean"
    ))
    desc = ", ".join(
        f"{f['filename']} ({f['extractor']}, {f['char_count']} chars, {f['safety_status']})"
        for f in files_summary
    )
    return {
        "span_type": "media",
        "node": "media_reader",
        "status": (
            f"{safety_status} ({len(files_summary)} file{'s' if len(files_summary) != 1 else ''})"
            if hydrated
            else f"detected ({len(files_summary)} file{'s' if len(files_summary) != 1 else ''})"
        ),
        "detail": f"Pre-AI translated & screened {len(files_summary)} file(s): {desc}",
        "input": {
            "email_id": email.get("id", ""),
            "attachments": [
                {"filename": f["filename"], "mime_type": f["mime_type"], "kind": f["kind"]}
                for f in files_summary
            ],
        },
        "output": {
            "count": len(files_summary),
            "hydrated": hydrated,
            "safety_status": safety_status,
            "altered_files": safety_report.get("altered_files", []),
            "extractors": extractors,
            "total_chars": total_chars,
            "files": files_summary,
        },
        "latency_ms": round(ms, 1),
        "timestamp": datetime.now().isoformat(timespec="seconds"),
    }


_CAL_VERB_RE = re.compile(
    r"(?i)\b(?:book|schedule|reschedul\w*|cancel|invite|calendar\s+event|meeting)\b"
)
_EMAIL_DRAFT_VERB_RE = re.compile(
    r"(?i)\b(?:email|reply|draft|send\s+(?:an?\s+)?(?:mail|email|note|update)|follow[- ]?up)\b"
)


def _trailing_tool_batch(messages: list[AnyMessage]) -> list[ToolMessage]:
    batch: list[ToolMessage] = []
    for m in reversed(messages):
        if isinstance(m, ToolMessage):
            batch.append(m)
        else:
            break
    batch.reverse()
    return batch


def _tool_msg_succeeded(tm: ToolMessage) -> bool:
    try:
        data = json.loads(str(tm.content or "{}"))
    except Exception:
        return True
    if not isinstance(data, dict):
        return True
    st = str(data.get("status") or "").lower()
    if st in (
        "error",
        "blocked_security",
        "blocked_policy",
        "blocked_kill_switch",
        "ungrounded_recipient",
        "conflict_detected",
        "conflict",
    ):
        return False
    return True


def _build_deterministic_post_hitl_reply(
    staged_actions: list[dict[str, Any]],
    events: list[dict[str, Any]],
) -> str:
    """Build a crisp, accurate closing summary directly from executed HITL/notification results."""
    lines: list[str] = []
    for rec in staged_actions:
        atype = rec.get("action_type", "")
        p = rec.get("payload") or {}
        aid = rec.get("action_id", "")
        prio = " (URGENT)" if str(rec.get("priority", "")).lower() == "urgent" else ""
        if atype == "calendar_event":
            attendees = ", ".join(p.get("attendees") or []) or "none"
            lines.append(
                f"• **Calendar Event Staged{prio}** (`{aid}`): **{p.get('title', 'Meeting')}** "
                f"from `{p.get('start_time', '')}` to `{p.get('end_time', '')}` (attendees: {attendees})."
            )
        elif atype == "calendar_cancellation":
            lines.append(
                f"• **Calendar Cancellation Staged{prio}** (`{aid}`): **{p.get('event_title') or p.get('event_id', '')}** "
                f"— {p.get('reason', 'Schedule update')}."
            )
        elif atype == "email_draft":
            lines.append(
                f"• **Email Draft Staged{prio}** (`{aid}`): To `{p.get('recipient', '')}` — Subject: **{p.get('subject', '')}**."
            )

    notif_tools = [
        ev
        for ev in events
        if ev.get("tool") == "send_agent_notification" and ev.get("status") == "notified"
    ]
    for nev in notif_tools:
        out = nev.get("output") or {}
        args = nev.get("args") or {}
        title = out.get("title") or args.get("title") or "Notification"
        mem = " (saved to RAG memory)" if out.get("remembered_in_rag") else ""
        tg = " and forwarded to Telegram" if out.get("telegram_sent") else ""
        lines.append(f"• **Notification Sent{mem}{tg}:** **{title}**.")

    if staged_actions:
        lines.append("\nAwaiting your **HITL approval** in the Dashboard HITL Queue or Telegram.")
    return "\n".join(lines) if lines else "Action completed cleanly."


def _should_fast_close_after_hitl(
    user_text: str,
    messages: list[AnyMessage],
    staged_actions: list[dict[str, Any]],
) -> bool:
    """Return True when the trailing tool batch already completed the requested HITL/notification workflow."""
    batch = _trailing_tool_batch(messages)
    if not batch:
        return False
    if not all(_tool_msg_succeeded(tm) for tm in batch):
        return False

    batch_names = {str(getattr(tm, "name", "") or "") for tm in batch}
    staged_types = {str(s.get("action_type") or "") for s in staged_actions}
    q = str(user_text or "")

    # Never shortcut if user also asked a distinct unread/summary question on a separate plain request
    if re.search(r"(?i)\b(?:list|show\s+me|what\s+else|also\s+tell\s+me)\b", q):
        return False

    if "stage_email_draft" in batch_names:
        wants_cal = bool(_CAL_VERB_RE.search(q))
        if not wants_cal or ("calendar_event" in staged_types or "calendar_cancellation" in staged_types):
            return True

    if "send_agent_notification" in batch_names:
        wants_draft = bool(_EMAIL_DRAFT_VERB_RE.search(q)) and "stage_email_draft" not in staged_types
        wants_cal = bool(_CAL_VERB_RE.search(q)) and not (
            "calendar_event" in staged_types or "calendar_cancellation" in staged_types
        )
        if not wants_draft and not wants_cal:
            return True

    if ("stage_calendar_event" in batch_names or "cancel_calendar_event" in batch_names) and staged_actions:
        wants_email = bool(_EMAIL_DRAFT_VERB_RE.search(q))
        if not wants_email or "email_draft" in staged_types:
            return True

    return False


def build_agent_graph(
    llm: Optional[Any] = None,
    checkpointer: Optional[Any] = None,
    allow_auto_dispatch: bool = False,
    screen_user_input: bool = True,
    preflight_guard_override: Optional[dict[str, Any]] = None,
    enforce_tool_grounding: Optional[bool] = None,
    include_fetch_unread: bool = True,
    include_email_read_tools: bool = True,
    disable_tools: bool = False,
):
    """Build and compile the hardened LangGraph Inbox & Calendar Dispatcher."""
    tracer = get_tracer()
    tool_map = get_tool_map(allow_auto_dispatch=True)
    grounding_enabled = (llm is None) if enforce_tool_grounding is None else bool(enforce_tool_grounding)

    def security_preflight(state: AgentState) -> dict[str, Any]:
        with tracer.start_as_current_span("node.security_preflight") as span:
            t0 = time.perf_counter()
            canary = state.get("canary_token") or config.generate_canary_token()
            alerts = list(state.get("security_alerts", []))
            events = list(state.get("trace_events", []))
            max_steps_cfg = int(
                state.get("max_steps")
                or config.get_session_value("max_reasoning_steps", config.MAX_AGENT_STEPS)
            )

            events.append(
                {
                    "span_type": "graph",
                    "node": "START -> security_preflight",
                    "status": "started",
                    "detail": f"Entered LangGraph workflow (max_steps={max_steps_cfg}).",
                    "input": {"mode": state.get("mode", "demo")},
                    "latency_ms": 0.0,
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                }
            )

            media_step = build_media_trace_step(state.get("current_email"))
            if media_step is not None:
                with tracer.start_as_current_span("node.media_reader") as mspan:
                    m_out = media_step.get("output") or {}
                    mspan.set_attribute("media.count", int(m_out.get("count", 0)))
                    mspan.set_attribute("media.total_chars", int(m_out.get("total_chars", 0)))
                    mspan.set_attribute("media.hydrated", bool(m_out.get("hydrated", False)))
                events.append(media_step)

            if config.is_kill_switch_active() or state.get("kill_switch_active"):
                span.set_attribute("security.kill_switch", True)
                alerts.append(
                    {
                        "severity": "critical",
                        "source": "kill_switch",
                        "message": "Emergency Kill-Switch active — execution halted.",
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                    }
                )
                events.append(
                    {
                        "span_type": "guard",
                        "node": "security_preflight",
                        "status": "halted",
                        "detail": "Emergency Kill-Switch active.",
                        "output": {"kill_switch_active": True, "next_node": "END"},
                        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                    }
                )
                return {
                    "canary_token": canary,
                    "kill_switch_active": True,
                    "security_alerts": alerts,
                    "trace_events": events,
                    "messages": [
                        AIMessage(
                            content="Execution halted: Emergency Kill-Switch is currently active."
                        )
                    ],
                }

            if preflight_guard_override is not None:
                events.append(
                    {
                        "span_type": "guard",
                        "node": "security_preflight",
                        "status": "passed" if preflight_guard_override.get("is_safe", True) else "blocked",
                        "detail": (
                            f"Email {preflight_guard_override.get('email_id', '')} screened via "
                            f"{preflight_guard_override.get('detector')} "
                            f"(risk={float(preflight_guard_override.get('risk_score', 0.0)):.4f})."
                        ),
                        "output": preflight_guard_override,
                        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                    }
                )
                events.append(
                    {
                        "span_type": "router",
                        "node": "route_after_preflight",
                        "status": "rag_retrieve",
                        "detail": "Email preflight passed -> should_continue=True -> routing to rag_retrieve",
                        "output": {"should_continue": True, "next_node": "rag_retrieve"},
                        "latency_ms": 0.0,
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                    }
                )
                return {
                    "canary_token": canary,
                    "kill_switch_active": False,
                    "security_alerts": alerts,
                    "trace_events": events,
                    "step_count": state.get("step_count", 0),
                    "max_steps": max_steps_cfg,
                    "token_usage": state.get(
                        "token_usage", {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
                    ),
                }

            if not screen_user_input:
                # Direct user chat messages skip Prompt Guard LLM screening; outbound DLP & kill-switch stay armed
                events.append(
                    {
                        "span_type": "guard",
                        "node": "security_preflight",
                        "status": "skipped_user_chat",
                        "detail": "Direct user chat turn — skipped Prompt Guard LLM (canary & DLP armed).",
                        "output": {"is_safe": True, "skipped_prompt_guard": True, "canary_armed": True},
                        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                    }
                )
                events.append(
                    {
                        "span_type": "router",
                        "node": "route_after_preflight",
                        "status": "rag_retrieve",
                        "detail": "Preflight passed -> should_continue=True -> routing to rag_retrieve",
                        "output": {"should_continue": True, "next_node": "rag_retrieve"},
                        "latency_ms": 0.0,
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                    }
                )
                return {
                    "canary_token": canary,
                    "kill_switch_active": False,
                    "security_alerts": alerts,
                    "trace_events": events,
                    "step_count": state.get("step_count", 0),
                    "max_steps": max_steps_cfg,
                    "token_usage": state.get(
                        "token_usage", {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
                    ),
                }

            messages = state.get("messages", [])
            last_human = next(
                (m for m in reversed(messages) if isinstance(m, HumanMessage)), None
            )
            user_text = str(last_human.content) if last_human else ""
            guard_res = screen_prompt_injection(
                user_text, use_remote=bool(config.get_api_key("groq"))
            )
            span.set_attribute("security.prompt_guard.is_safe", guard_res.is_safe)
            span.set_attribute("security.prompt_guard.risk_score", guard_res.risk_score)
            span.set_attribute("security.prompt_guard.detector", guard_res.detector)
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

            if not guard_res.is_safe:
                alerts.append(
                    {
                        "severity": "high",
                        "source": guard_res.detector,
                        "message": f"Blocked user prompt injection ({guard_res.reason}).",
                        "risk_score": guard_res.risk_score,
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                    }
                )
                events.append(
                    {
                        "span_type": "guard",
                        "node": "security_preflight",
                        "status": "blocked",
                        "detail": guard_res.reason,
                        "input": {"prompt_preview": user_text[:280]},
                        "output": {
                            "is_safe": False,
                            "risk_score": guard_res.risk_score,
                            "detector": guard_res.detector,
                        },
                        "latency_ms": elapsed_ms,
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                    }
                )
                events.append(
                    {
                        "span_type": "router",
                        "node": "route_after_preflight",
                        "status": "END",
                        "detail": "Security guardrail triggered -> should_continue=False -> END",
                        "output": {"should_continue": False, "next_node": "END"},
                        "latency_ms": 0.0,
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                    }
                )
                return {
                    "canary_token": canary,
                    "security_alerts": alerts,
                    "trace_events": events,
                    "messages": [
                        AIMessage(
                            content=(
                                "Security Guardrail Refusal: Your request triggered "
                                f"Prompt Injection screening ({guard_res.detector}: {guard_res.reason})."
                            )
                        )
                    ],
                }

            events.append(
                {
                    "span_type": "guard",
                    "node": "security_preflight",
                    "status": "passed",
                    "detail": f"Screened via {guard_res.detector} (risk={guard_res.risk_score:.4f}).",
                    "input": {"prompt_preview": user_text[:280]},
                    "output": {
                        "is_safe": True,
                        "risk_score": guard_res.risk_score,
                        "detector": guard_res.detector,
                        "canary_armed": True,
                    },
                    "latency_ms": elapsed_ms,
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                }
            )
            events.append(
                {
                    "span_type": "router",
                    "node": "route_after_preflight",
                    "status": "rag_retrieve",
                    "detail": "Preflight passed -> should_continue=True -> routing to rag_retrieve",
                    "output": {"should_continue": True, "next_node": "rag_retrieve"},
                    "latency_ms": 0.0,
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                }
            )
            return {
                "canary_token": canary,
                "kill_switch_active": False,
                "security_alerts": alerts,
                "trace_events": events,
                "step_count": state.get("step_count", 0),
                "max_steps": max_steps_cfg,
                "token_usage": state.get(
                    "token_usage", {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
                ),
            }

    def rag_retrieve(state: AgentState) -> dict[str, Any]:
        """Retrieve relevant thread/contact history via Two-Tier RAG and emit an explicit Monitor span."""
        with tracer.start_as_current_span("node.rag_retrieve") as span:
            t0 = time.perf_counter()
            events = list(state.get("trace_events", []))
            cur_email = state.get("current_email") or {}

            if isinstance(cur_email, dict) and (cur_email.get("body") or cur_email.get("sender") or cur_email.get("thread_id")):
                source = "incoming_email"
                rag_query = cur_email
                skip_rag = False
            else:
                source = "interactive_chat"
                last_human = next(
                    (m for m in reversed(state.get("messages", [])) if isinstance(m, HumanMessage)),
                    None,
                )
                user_text = str(last_human.content) if last_human else ""
                m_email = re.search(r"[\w.+-]+@[\w.-]+\.\w+", user_text)
                rag_query = {
                    "body": user_text[:500],
                    "sender": m_email.group(0).lower() if m_email else "",
                }
                from src.agent.rag import _extract_meaningful_tokens

                skip_rag = (not m_email) and (len(_extract_meaningful_tokens(user_text)) == 0)

            rag_ctx_out = ""
            meta: dict[str, Any] = {
                "hits_count": 0,
                "tier1_hits": 0,
                "tier2_hits": 0,
                "injected": False,
                "backend": "chroma_local",
                "matched_email_ids": [],
                "query_preview": "",
                "context": "",
            }
            rag_error: Optional[str] = None
            if not skip_rag:
                try:
                    from src.agent.rag import retrieve_email_context_with_meta

                    meta = retrieve_email_context_with_meta(rag_query, k=3)
                    if meta.get("hits_count", 0) > 0:
                        rag_ctx_out = str(meta.get("context") or "")[:1600]
                        add_active_known_recipients(meta.get("matched_senders"))
                        add_active_known_recipients(meta.get("context"))
                except Exception as exc:
                    rag_error = str(exc)

            elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
            hits = int(meta.get("hits_count", 0) or 0)
            backend_name = str(meta.get("backend") or "unknown")
            span.set_attribute("rag.backend", backend_name)
            span.set_attribute("rag.hits_count", hits)
            span.set_attribute("rag.injected", bool(rag_ctx_out))

            events.append(
                {
                    "span_type": "rag",
                    "node": "rag_retrieve",
                    "status": (
                        "error"
                        if rag_error
                        else f"hit ({hits} chunk{'s' if hits != 1 else ''})"
                        if hits > 0
                        else "miss (0 chunks)"
                    ),
                    "detail": (
                        f"Two-tier RAG ({backend_name}) failed: {rag_error[:160]}"
                        if rag_error
                        else f"Two-tier RAG ({backend_name}) found {hits} chunk(s) "
                        f"[tier1={meta.get('tier1_hits', 0)}, tier2={meta.get('tier2_hits', 0)}] -> "
                        + ("context injected into system prompt." if rag_ctx_out else "no prior match injected.")
                    ),
                    "input": {
                        "source": source,
                        "backend": backend_name,
                        "email_id": str(rag_query.get("id") or ""),
                        "thread_id": str(rag_query.get("thread_id") or ""),
                        "sender": str(rag_query.get("sender") or ""),
                        "query_preview": meta.get("query_preview", ""),
                    },
                    "output": {
                        "hits_count": hits,
                        "tier1_hits": meta.get("tier1_hits", 0),
                        "tier2_hits": meta.get("tier2_hits", 0),
                        "injected": bool(rag_ctx_out),
                        "matched_email_ids": meta.get("matched_email_ids", []),
                        "context_preview": rag_ctx_out[:500] if rag_ctx_out else "",
                        **({"error": rag_error} if rag_error else {}),
                    },
                    "latency_ms": elapsed_ms,
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                }
            )
            return {
                "rag_context": rag_ctx_out,
                "trace_events": events,
            }

    def agent_reason(state: AgentState) -> dict[str, Any]:
        with tracer.start_as_current_span("node.agent_reason") as span:
            t0 = time.perf_counter()
            step = int(state.get("step_count", 0)) + 1
            max_steps = int(state.get("max_steps", config.MAX_AGENT_STEPS))
            events = list(state.get("trace_events", []))
            alerts = list(state.get("security_alerts", []))

            if config.is_kill_switch_active() or state.get("kill_switch_active"):
                return {
                    "kill_switch_active": True,
                    "messages": [AIMessage(content="Halted by Emergency Kill-Switch.")],
                }

            if step > max_steps:
                events.append(
                    {
                        "node": "agent_reason",
                        "step": step,
                        "status": "step_limit_reached",
                        "detail": f"Stopped at max_steps={max_steps}.",
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                    }
                )
                return {
                    "step_count": step,
                    "trace_events": events,
                    "messages": [
                        AIMessage(
                            content=f"Reached maximum reasoning step limit ({max_steps}). Returning partial summary."
                        )
                    ],
                }

            provider = state.get("provider") or config.get_llm_settings()[0]
            model_name = state.get("model_name") or config.get_llm_settings()[1]
            mode = state.get("mode") or config.get_agent_mode()
            canary = state.get("canary_token") or config.generate_canary_token()
            staged_existing = list(state.get("staged_actions", []))
            msgs_now = list(state.get("messages", []))
            last_human_for_close = next(
                (m for m in reversed(msgs_now) if isinstance(m, HumanMessage)), None
            )
            last_human_str = str(last_human_for_close.content) if last_human_for_close else ""

            if llm is None and _should_fast_close_after_hitl(
                last_human_str, msgs_now, staged_existing
            ):
                fast_reply = _build_deterministic_post_hitl_reply(staged_existing, events)
                fast_reply = mask_pii(fast_reply)
                fast_msg = AIMessage(content=fast_reply)
                elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
                events.append(
                    {
                        "span_type": "llm",
                        "node": "agent_reason",
                        "step": step,
                        "provider": provider,
                        "model": "deterministic-post-hitl",
                        "requested_model": model_name,
                        "fallback_used": False,
                        "status": "final_response",
                        "detail": "Synthesized instant reply immediately after HITL staging.",
                        "input": {"staged_count": len(staged_existing)},
                        "output": {"tool_calls": [], "content": fast_reply[:1000]},
                        "tokens": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
                        "latency_ms": elapsed_ms,
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                    }
                )
                events.append(
                    {
                        "span_type": "router",
                        "node": "route_after_reason",
                        "step": step,
                        "status": "END",
                        "detail": f"should_continue=False (post-HITL fast close, step={step}/{max_steps}) -> END reached",
                        "output": {
                            "should_continue": False,
                            "next_node": "END",
                            "step_count": step,
                            "max_steps": max_steps,
                        },
                        "latency_ms": 0.0,
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                    }
                )
                removals = _compute_prune_removals(msgs_now)
                return {
                    "messages": removals + [fast_msg],
                    "step_count": step,
                    "trace_events": events,
                    "security_alerts": alerts,
                }

            live_cb = _LIVE_NODE_EVENT_CB.get()
            if callable(live_cb):
                try:
                    live_cb(
                        {
                            "span_type": "llm",
                            "node": "agent_reason",
                            "step": step,
                            "status": "thinking",
                            "detail": (
                                "HITL staged — preparing next action..."
                                if staged_existing
                                else "Analyzing context & planning next step..."
                            ),
                            "timestamp": datetime.now().isoformat(timespec="seconds"),
                        }
                    )
                except Exception:
                    pass

            span.set_attribute("llm.provider", provider)
            span.set_attribute("llm.model", model_name)
            span.set_attribute("agent.step", step)

            active_llm = llm or build_llm(provider=provider, model_name=model_name)
            bound_llm = (
                active_llm
                if disable_tools
                else bind_tools_to_llm(
                    active_llm,
                    allow_auto_dispatch=allow_auto_dispatch,
                    include_fetch_unread=include_fetch_unread,
                    include_email_read_tools=include_email_read_tools,
                )
            )

            sys_prompt = build_system_prompt(canary_token=canary, mode=mode)
            rag_ctx = str(state.get("rag_context") or "").strip()
            if rag_ctx and not staged_existing:
                sys_prompt = f"{sys_prompt}\n\n{rag_ctx}"
            windowed_msgs = _build_windowed_llm_messages(msgs_now)
            msg_list = [SystemMessage(content=sys_prompt)] + windowed_msgs

            callbacks = get_langchain_callbacks()
            invoke_cfg = {"callbacks": callbacks} if callbacks else {}
            active_model = model_name
            fallback_from: Optional[str] = None
            try:
                response: AIMessage = bound_llm.invoke(msg_list, config=invoke_cfg)
            except Exception as exc:
                if staged_existing or any(
                    ev.get("tool") == "send_agent_notification" and ev.get("status") == "notified"
                    for ev in events
                ):
                    response = AIMessage(
                        content=_build_deterministic_post_hitl_reply(staged_existing, events)
                    )
                    err_str = ""
                else:
                    err_str = str(exc)
                fallback_on = bool(config.get_session_value("model_fallback_enabled", config.MODEL_FALLBACK_ENABLED))
                is_rate_limit = bool(err_str) and ("rate_limit_exceeded" in err_str or "429" in err_str)
                is_recoverable = bool(err_str) and ("model_not_found" in err_str or is_rate_limit)
                retry_delay = parse_rate_limit_retry_seconds(err_str) if err_str else None
                is_daily_quota = bool(err_str) and (
                    ("tokens per day" in err_str.lower()) or ("(tpd)" in err_str.lower())
                )

                max_wait_s = 35.0 if not state.get("current_email") else 5.0
                if not err_str:
                    pass
                elif (
                    llm is None
                    and is_rate_limit
                    and not fallback_on
                    and not is_daily_quota
                    and (retry_delay is None or retry_delay <= max_wait_s)
                ):
                    # Stay pinned to requested model via exact backoff wait for brief mid-turn ITPM spikes
                    wait_s = min(36.5, max(1.5, (retry_delay or 1.5) + 1.5))
                    time.sleep(wait_s)
                    response = bound_llm.invoke(msg_list, config=invoke_cfg)
                elif llm is None and fallback_on and is_recoverable:
                    provider_catalog = config.PROVIDER_MODELS.get(provider, [])
                    candidates = [
                        m for m in provider_catalog
                        if m != model_name and m not in ("llama-3.3-70b-versatile", "openai/gpt-oss-20b")
                    ]
                    if not candidates:
                        raise
                    response = None
                    last_exc = exc
                    for alt_model in candidates:
                        try:
                            fallback_llm = bind_tools_to_llm(
                                build_llm(provider=provider, model_name=alt_model),
                                allow_auto_dispatch=allow_auto_dispatch,
                            )
                            response = fallback_llm.invoke(msg_list, config=invoke_cfg)
                            active_model = alt_model
                            fallback_from = model_name
                            events.append(
                                {
                                    "span_type": "router",
                                    "node": "model_fallback",
                                    "step": step,
                                    "status": "fallback",
                                    "detail": f"Rate-limit/availability fallback: '{model_name}' -> '{alt_model}'.",
                                    "output": {
                                        "requested_model": model_name,
                                        "active_model": alt_model,
                                        "reason": type(exc).__name__,
                                    },
                                    "latency_ms": 0.0,
                                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                                }
                            )
                            break
                        except Exception as inner_exc:
                            last_exc = inner_exc
                    if response is None:
                        raise last_exc
                else:
                    raise

            # Grounding guard: reject hallucinated action claims or ungrounded calendar/email answers
            resp_text_initial = str(response.content or "")
            raw_tc_initial = getattr(response, "tool_calls", None) or []
            cur_traj = list(state.get("tool_trajectory", []))
            last_human_msg = next(
                (m for m in reversed(state.get("messages", [])) if isinstance(m, HumanMessage)),
                None,
            )
            last_human_text = str(last_human_msg.content) if last_human_msg else ""
            has_cur_email = bool(state.get("current_email"))

            guard_specs = [
                (
                    _detect_unexecuted_action_claim(
                        resp_text_initial,
                        cur_traj,
                        user_text=last_human_text,
                        has_current_email=has_cur_email,
                    ),
                    "tool_grounding_guard",
                    (
                        "VERIFICATION ERROR: You stated an email draft, calendar booking, reschedule, or cancellation "
                        "was performed, but ZERO mutating tool calls executed in this turn. Invoke the appropriate tool(s) "
                        "(`check_calendar_availability`, `stage_calendar_event`, `cancel_calendar_event`, `stage_email_draft`) now."
                    ),
                    "No calendar or email action was staged because no mutating tool call was invoked. Please retry with the meeting/email details.",
                    "ungrounded action claim",
                ),
                (
                    _detect_ungrounded_read_query(
                        last_human_text, resp_text_initial, cur_traj, _CALENDAR_QUERY_RE, _CALENDAR_READ_TOOLS
                    ),
                    "calendar_grounding_guard",
                    (
                        "VERIFICATION ERROR: The user asked about calendar events or schedule availability, "
                        "but ZERO calendar tools ran in this turn. NEVER recall calendar events from memory. "
                        "Call `list_calendar_events` (or `check_calendar_availability`) now."
                    ),
                    "I couldn't verify your calendar events because no calendar lookup tool ran. Please ask again so I can check your live calendar.",
                    "ungrounded calendar answer",
                ),
                (
                    _detect_ungrounded_read_query(
                        last_human_text,
                        resp_text_initial,
                        cur_traj,
                        _EMAIL_QUERY_RE,
                        _EMAIL_READ_TOOLS,
                        has_current_email=has_cur_email,
                    ),
                    "email_grounding_guard",
                    (
                        "VERIFICATION ERROR: The user asked about received/sent emails or email history, "
                        "but ZERO email lookup tools ran in this turn. NEVER invent emails, IDs, or threads from memory. "
                        "Call `query_email_history_tool` (or `fetch_unread_emails`) now."
                    ),
                    "I couldn't verify your emails because no email lookup tool ran. Please ask again so I can check your actual mailbox.",
                    "ungrounded email answer",
                ),
            ]
            if grounding_enabled and not disable_tools and not raw_tc_initial:
                for triggered, node_name, sys_err, fallback_reply, err_label in guard_specs:
                    if not triggered:
                        continue
                    retried = bound_llm.invoke(
                        msg_list + [response, SystemMessage(content=sys_err)],
                        config=invoke_cfg,
                    )
                    retry_tcs = getattr(retried, "tool_calls", None) or []
                    response = retried if retry_tcs else AIMessage(content=fallback_reply)
                    events.append(
                        {
                            "span_type": "guard",
                            "node": node_name,
                            "step": step,
                            "status": "corrected_tool_calls" if retry_tcs else "blocked_hallucination",
                            "detail": f"Intercepted {err_label}; retried and obtained {len(retry_tcs)} tool call(s).",
                            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                            "timestamp": datetime.now().isoformat(timespec="seconds"),
                        }
                    )
                    break

            # Canary leak check & empty-response synthesis
            resp_text = str(response.content or "")
            if not resp_text.strip() and not getattr(response, "tool_calls", None):
                staged_now = state.get("staged_actions", [])
                resp_text = (
                    f"Completed triage in {step} step(s). "
                    f"Staged {len(staged_now)} HITL action(s); "
                    f"recorded {len(alerts)} security alert(s)."
                )
                response = AIMessage(content=resp_text)
            if contains_canary_leak(resp_text, canary):
                alerts.append(
                    {
                        "severity": "critical",
                        "source": "canary_dlp",
                        "message": "Blocked assistant response containing leaked canary token.",
                        "timestamp": datetime.now().isoformat(timespec="seconds"),
                    }
                )
                response = AIMessage(
                    content="Security DLP Block: Outbound response was suppressed due to canary token policy."
                )
            else:
                masked = mask_pii(resp_text)
                if masked != resp_text:
                    response = AIMessage(content=masked, tool_calls=response.tool_calls)

            in_tok, out_tok, tot_tok = _extract_tokens(response)
            prev_usage = dict(
                state.get(
                    "token_usage", {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
                )
            )
            prev_usage["input_tokens"] = prev_usage.get("input_tokens", 0) + in_tok
            prev_usage["output_tokens"] = prev_usage.get("output_tokens", 0) + out_tok
            prev_usage["total_tokens"] = prev_usage.get("total_tokens", 0) + tot_tok

            elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
            raw_tool_calls = getattr(response, "tool_calls", None) or []
            tool_names = [tc["name"] for tc in raw_tool_calls]
            should_continue = bool(tool_names) and (step < max_steps)

            events.append(
                {
                    "span_type": "llm",
                    "node": "agent_reason",
                    "step": step,
                    "provider": provider,
                    "model": active_model,
                    "requested_model": fallback_from or model_name,
                    "fallback_used": fallback_from is not None,
                    "status": "tool_calls" if tool_names else "final_response",
                    "detail": (
                        f"Model ({active_model}) requested {len(tool_names)} tool(s): {', '.join(tool_names)}"
                        if tool_names
                        else f"Model ({active_model}) produced final reply."
                    ),
                    "input": {
                        "message_count": len(msg_list),
                        "last_message_role": type(msg_list[-1]).__name__,
                        "last_message_preview": str(msg_list[-1].content)[:350],
                    },
                    "output": {
                        "tool_calls": [
                            {"name": tc["name"], "args": tc.get("args", {})}
                            for tc in raw_tool_calls
                        ],
                        "content": str(response.content or "")[:1000],
                    },
                    "tokens": {
                        "input_tokens": in_tok,
                        "output_tokens": out_tok,
                        "total_tokens": tot_tok,
                    },
                    "latency_ms": elapsed_ms,
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                }
            )
            events.append(
                {
                    "span_type": "router",
                    "node": "route_after_reason",
                    "step": step,
                    "status": "execute_tools" if should_continue else "END",
                    "detail": (
                        f"should_continue=True (tool_calls={tool_names}, step={step}/{max_steps}) -> execute_tools"
                        if should_continue
                        else f"should_continue=False (no pending tool_calls, step={step}/{max_steps}) -> END reached"
                    ),
                    "output": {
                        "should_continue": should_continue,
                        "next_node": "execute_tools" if should_continue else "END",
                        "step_count": step,
                        "max_steps": max_steps,
                    },
                    "latency_ms": 0.0,
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                }
            )
            # When this turn finishes (no further tool calls), prune saved checkpoint to sliding window
            out_messages: list[AnyMessage] = [response]
            if not raw_tool_calls or step >= max_steps:
                removals = _compute_prune_removals(list(state.get("messages", [])))
                out_messages = removals + [response]

            return {
                "messages": out_messages,
                "step_count": step,
                "token_usage": prev_usage,
                "trace_events": events,
                "security_alerts": alerts,
            }

    def execute_tools(state: AgentState) -> dict[str, Any]:
        with tracer.start_as_current_span("node.execute_tools") as span:
            last_msg = state["messages"][-1]
            tool_calls = getattr(last_msg, "tool_calls", None) or []
            canary = state.get("canary_token")
            set_active_canary(canary)

            tool_messages: list[ToolMessage] = []
            events = list(state.get("trace_events", []))
            alerts = list(state.get("security_alerts", []))
            staged = list(state.get("staged_actions", []))
            trajectory = list(state.get("tool_trajectory", []))
            triaged_ids = list(state.get("triaged_email_ids", []))

            for tc in tool_calls:
                name = tc["name"]
                args = tc.get("args", {}) or {}
                call_id = tc.get("id", name)
                trajectory.append(name)

                with tracer.start_as_current_span(f"tool.{name}") as tspan:
                    tspan.set_attribute("tool.name", name)
                    tspan.set_attribute("tool.args", json.dumps(args, default=str)[:500])
                    t0 = time.perf_counter()

                    if config.is_kill_switch_active() or state.get("kill_switch_active"):
                        output: Any = {
                            "status": "blocked_kill_switch",
                            "error": "Emergency Kill-Switch active.",
                        }
                    elif name not in tool_map:
                        output = {"status": "error", "error": f"Unknown tool '{name}'."}
                    else:
                        try:
                            output = tool_map[name].invoke(args)
                        except Exception as exc:
                            output = {"status": "error", "error": str(exc)}

                    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

                    if isinstance(output, dict):
                        if name in (
                            "fetch_unread_emails",
                            "get_email_details",
                            "read_email_attachments",
                            "list_calendar_events",
                            "check_calendar_availability",
                        ):
                            add_active_known_recipients(output)
                        if output.get("status") in ("blocked_security", "blocked_kill_switch", "ungrounded_recipient"):
                            alerts.append(
                                {
                                    "severity": "high",
                                    "source": f"tool:{name}",
                                    "status": str(output.get("status")),
                                    "halt_email": output.get("status") != "ungrounded_recipient",
                                    "message": output.get("error", "Blocked by tool policy."),
                                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                                }
                            )
                        if output.get("status") == "pending_approval" and output.get("action_id"):
                            staged.append(output)
                            linked = output.get("linked_cancellation")
                            if (
                                isinstance(linked, dict)
                                and linked.get("status") == "pending_approval"
                                and linked.get("action_id")
                            ):
                                staged.append(linked)

                        if name == "fetch_unread_emails" and isinstance(output.get("emails"), list):
                            for em in output["emails"]:
                                em_id = em.get("id")
                                if em_id and em_id not in triaged_ids:
                                    triaged_ids.append(em_id)
                                scr = em.get("security_screening", {})
                                if scr and not scr.get("is_safe", True):
                                    alerts.append(
                                        {
                                            "severity": "high",
                                            "source": f"prompt_guard:{em_id}",
                                            "message": (
                                                f"Email '{em_id}' from {em.get('sender')} "
                                                f"flagged: {scr.get('reason')}"
                                            ),
                                            "risk_score": scr.get("risk_score", 0.9),
                                            "timestamp": datetime.now().isoformat(timespec="seconds"),
                                        }
                                    )
                    elif name == "query_email_history_tool":
                        add_active_known_recipients(output)

                    events.append(
                        {
                            "span_type": "tool",
                            "node": "execute_tools",
                            "tool": name,
                            "args": args,
                            "input": args,
                            "output": output,
                            "status": (
                                output.get("status", "ok")
                                if isinstance(output, dict)
                                else "ok"
                            ),
                            "latency_ms": elapsed_ms,
                            "output_preview": json.dumps(output, default=str)[:320],
                            "timestamp": datetime.now().isoformat(timespec="seconds"),
                        }
                    )

                    tool_messages.append(
                        ToolMessage(
                            content=_compact_tool_result_for_llm(name, output),
                            tool_call_id=call_id,
                            name=name,
                        )
                    )

            span.set_attribute("tools.executed_count", len(tool_calls))
            return {
                "messages": tool_messages,
                "trace_events": events,
                "security_alerts": alerts,
                "staged_actions": staged,
                "tool_trajectory": trajectory,
                "triaged_email_ids": triaged_ids,
            }

    def route_after_preflight(state: AgentState) -> str:
        if state.get("kill_switch_active"):
            return END
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and "Security Guardrail Refusal" in str(last.content):
            return END
        return "rag_retrieve"

    def route_after_reason(state: AgentState) -> str:
        if state.get("kill_switch_active") or disable_tools:
            return END
        if state.get("current_email") and any(
            al.get("halt_email") or str(al.get("source", "")).startswith(("canary", "prompt_guard"))
            for al in (state.get("security_alerts") or [])
        ):
            return END
        if int(state.get("step_count", 0)) >= int(state.get("max_steps", config.MAX_AGENT_STEPS)):
            return END
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and getattr(last, "tool_calls", None):
            return "execute_tools"
        return END

    def route_after_tools(state: AgentState) -> str:
        if state.get("kill_switch_active"):
            return END
        if state.get("current_email") and any(
            al.get("halt_email") or str(al.get("source", "")).startswith(("canary", "prompt_guard"))
            for al in (state.get("security_alerts") or [])
        ):
            return END
        return "agent_reason"

    graph = StateGraph(AgentState)
    graph.add_node("security_preflight", security_preflight)
    graph.add_node("rag_retrieve", rag_retrieve)
    graph.add_node("agent_reason", agent_reason)
    graph.add_node("execute_tools", execute_tools)

    graph.add_edge(START, "security_preflight")
    graph.add_conditional_edges(
        "security_preflight",
        route_after_preflight,
        {"rag_retrieve": "rag_retrieve", END: END},
    )
    graph.add_edge("rag_retrieve", "agent_reason")
    graph.add_conditional_edges(
        "agent_reason",
        route_after_reason,
        {"execute_tools": "execute_tools", END: END},
    )
    graph.add_conditional_edges(
        "execute_tools",
        route_after_tools,
        {"agent_reason": "agent_reason", END: END},
    )

    resolved_cp = checkpointer
    if resolved_cp is None:
        resolved_cp, _ = get_checkpointer()

    return graph.compile(checkpointer=resolved_cp)


def get_thread_chat_history(thread_id: str, checkpointer: Optional[Any] = None) -> list[dict[str, Any]]:
    """Load persisted Human/AI conversation messages for thread_id from LangGraph checkpointer."""
    cp = checkpointer
    if cp is None:
        cp, _ = get_checkpointer()
    compiled = build_agent_graph(checkpointer=cp)
    try:
        snapshot = compiled.get_state({"configurable": {"thread_id": thread_id}})
        msgs = (snapshot.values or {}).get("messages", []) if snapshot else []
    except Exception:
        return []

    history: list[dict[str, Any]] = []
    for msg in msgs:
        if isinstance(msg, HumanMessage):
            history.append({"role": "user", "content": str(msg.content)})
        elif isinstance(msg, AIMessage) and str(msg.content or "").strip():
            history.append({"role": "assistant", "content": str(msg.content)})
    return history


def run_agent_turn(
    user_message: str,
    thread_id: str = "default-session",
    mode: Optional[str] = None,
    provider: Optional[str] = None,
    model_name: Optional[str] = None,
    llm: Optional[Any] = None,
    checkpointer: Optional[Any] = None,
    max_steps: Optional[int] = None,
    record_idempotency: bool = True,
    on_step: Optional[Any] = None,
    run_id: Optional[str] = None,
    screen_user_input: bool = True,
    preflight_guard_override: Optional[dict[str, Any]] = None,
    enforce_tool_grounding: Optional[bool] = None,
    include_fetch_unread: bool = True,
    include_email_read_tools: bool = True,
    current_email: Optional[dict[str, Any]] = None,
    disable_tools: bool = False,
) -> dict[str, Any]:
    """Execute one full user/triage turn through the LangGraph workflow, streaming live step updates."""
    cp, backend_name = (
        (checkpointer, "custom") if checkpointer is not None else get_checkpointer()
    )
    compiled = build_agent_graph(
        llm=llm,
        checkpointer=cp,
        screen_user_input=screen_user_input,
        preflight_guard_override=preflight_guard_override,
        enforce_tool_grounding=enforce_tool_grounding,
        include_fetch_unread=include_fetch_unread,
        include_email_read_tools=include_email_read_tools,
        disable_tools=disable_tools,
    )

    resolved_mode = mode or config.get_agent_mode()
    def_provider, def_model = config.get_llm_settings()
    resolved_provider = provider or def_provider
    resolved_model = model_name or def_model
    resolved_run_id = run_id or f"run_{int(time.time() * 1000)}_{thread_id}"

    # Preserve existing session canary if continuing a persisted chat thread
    existing_canary = None
    try:
        prev_state = compiled.get_state({"configurable": {"thread_id": thread_id}})
        if prev_state and prev_state.values:
            existing_canary = prev_state.values.get("canary_token")
    except Exception:
        pass

    initial_input: AgentState = {
        "messages": [HumanMessage(content=user_message)],
        "mode": resolved_mode,
        "provider": resolved_provider,
        "model_name": resolved_model,
        "step_count": 0,
        "max_steps": max_steps or int(config.get_session_value("max_reasoning_steps", config.MAX_AGENT_STEPS)),
        "kill_switch_active": config.is_kill_switch_active(),
        "token_usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
        "security_alerts": [],
        "staged_actions": [],
        "trace_events": [],
        "tool_trajectory": [],
        "triaged_email_ids": [],
        "current_email": current_email or {},
        "rag_context": "",
    }
    if existing_canary:
        initial_input["canary_token"] = existing_canary

    tracer = get_tracer()
    started_at = datetime.now().isoformat(timespec="seconds")
    t_run0 = time.perf_counter()

    cur_em = current_email or {}
    from src.services.mock_service import get_active_service, set_active_service_mode

    set_active_service_mode(resolved_mode)
    seed_emails: set[str] = set()
    seed_emails.update(extract_emails_from_obj(user_message))
    seed_emails.update(extract_emails_from_obj(cur_em))
    seed_emails.update(extract_emails_from_obj(config.get_owner_email(resolved_mode)))
    seed_emails.update(extract_emails_from_obj(config.get_session_value("vip_contacts", [])))
    try:
        if prev_state and prev_state.values:
            seed_emails.update(extract_emails_from_obj(prev_state.values.get("messages", [])))
    except Exception:
        pass
    try:
        ws = get_active_service(resolved_mode)
        targets = [ws, getattr(ws, "_email", None), getattr(ws, "_calendar", None)]
        for target in targets:
            if target is None:
                continue
            for attr in (
                "emails",
                "events",
                "hitl_queue",
                "sent_emails",
                "drafts",
                "_emails_cache",
                "_events_cache",
                "_snapshot_cache",
            ):
                seed_emails.update(extract_emails_from_obj(getattr(target, attr, None)))
        if resolved_mode == "live" and not config._running_under_pytest():
            try:
                from src.agent.rag import _load_rag_state
                from src.agent.persistence import _LIVE_LEDGER_STORE

                rag_st = _load_rag_state()
                seed_emails.update(extract_emails_from_obj(rag_st.get("indexed_emails")))
                seed_emails.update(extract_emails_from_obj(_LIVE_LEDGER_STORE))
            except Exception:
                pass
    except Exception:
        pass
    set_active_known_recipients(seed_emails)

    is_urgent_turn = bool(cur_em.get("is_urgent"))
    urg_reason = str(cur_em.get("urgency_reason") or "")
    if not is_urgent_turn:
        is_urgent_turn, urg_reason = detect_email_urgency(body=user_message)
    set_active_urgency("urgent" if is_urgent_turn else "normal", urg_reason)

    # Track live accumulated state as nodes stream one-by-one
    live_state: dict[str, Any] = {
        "messages": [],
        "trace_events": [],
        "security_alerts": [],
        "staged_actions": [],
        "tool_trajectory": [],
        "token_usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
        "step_count": 0,
        "triaged_email_ids": [],
        "kill_switch_active": False,
        "canary_token": existing_canary,
    }

    if on_step is not None:
        on_step(
            {
                "run_id": resolved_run_id,
                "thread_id": thread_id,
                "started_at": started_at,
                "ended_at": None,
                "total_duration_ms": 0.0,
                "status": "running",
                "mode": resolved_mode,
                "provider": resolved_provider,
                "model_name": resolved_model,
                "step_count": 0,
                "token_usage": dict(live_state["token_usage"]),
                "tool_trajectory": [],
                "staged_count": 0,
                "security_alerts": [],
                "final_reply": "",
                "steps": [
                    {
                        "span_type": "graph",
                        "node": "START",
                        "status": "running",
                        "detail": "Initializing Kairos security preflight & memory...",
                        "latency_ms": 0.0,
                        "timestamp": started_at,
                    }
                ],
            }
        )

    with tracer.start_as_current_span("agent.run_turn") as span:
        span.set_attribute("agent.thread_id", thread_id)
        span.set_attribute("agent.mode", resolved_mode)
        span.set_attribute("agent.provider", resolved_provider)
        span.set_attribute("agent.model", resolved_model)

        def _emit_live_substep(evt: dict[str, Any]) -> None:
            if on_step is None:
                return
            on_step(
                {
                    "run_id": resolved_run_id,
                    "thread_id": thread_id,
                    "started_at": started_at,
                    "ended_at": None,
                    "total_duration_ms": round((time.perf_counter() - t_run0) * 1000, 1),
                    "status": "running",
                    "mode": resolved_mode,
                    "provider": resolved_provider,
                    "model_name": resolved_model,
                    "step_count": live_state.get("step_count", 0),
                    "token_usage": live_state.get("token_usage", {}),
                    "tool_trajectory": live_state.get("tool_trajectory", []),
                    "staged_count": len(live_state.get("staged_actions", [])),
                    "security_alerts": live_state.get("security_alerts", []),
                    "final_reply": "",
                    "steps": list(live_state.get("trace_events", [])) + [evt],
                }
            )

        live_cb_tok = _LIVE_NODE_EVENT_CB.set(_emit_live_substep if on_step is not None else None)
        root_callbacks = get_langchain_callbacks()
        stream_cfg: dict[str, Any] = {
            "configurable": {"thread_id": thread_id},
            "run_name": f"kairos.{resolved_mode}.turn",
        }
        if root_callbacks:
            stream_cfg["callbacks"] = root_callbacks
        try:
            for chunk in compiled.stream(
                initial_input,
                config=stream_cfg,
                stream_mode="updates",
            ):
                for _node_name, update in chunk.items():
                    if not isinstance(update, dict):
                        continue
                    for k in (
                        "canary_token",
                        "kill_switch_active",
                        "step_count",
                        "token_usage",
                        "trace_events",
                        "security_alerts",
                        "staged_actions",
                        "tool_trajectory",
                        "triaged_email_ids",
                    ):
                        if k in update:
                            live_state[k] = update[k]
                    if on_step is not None:
                        elapsed_now = round((time.perf_counter() - t_run0) * 1000, 1)
                        on_step(
                            {
                                "run_id": resolved_run_id,
                                "thread_id": thread_id,
                                "started_at": started_at,
                                "ended_at": None,
                                "total_duration_ms": elapsed_now,
                                "status": "running",
                                "mode": resolved_mode,
                                "provider": resolved_provider,
                                "model_name": resolved_model,
                                "step_count": live_state.get("step_count", 0),
                                "token_usage": live_state.get("token_usage", {}),
                                "tool_trajectory": live_state.get("tool_trajectory", []),
                                "staged_count": len(live_state.get("staged_actions", [])),
                                "security_alerts": live_state.get("security_alerts", []),
                                "final_reply": "",
                                "steps": list(live_state.get("trace_events", [])),
                            }
                        )
        except Exception as exc:
            # Finalize in-progress trace as 'error' so the Monitor never keeps orphaned 'running' entries
            err_ended_at = datetime.now().isoformat(timespec="seconds")
            err_duration_ms = round((time.perf_counter() - t_run0) * 1000, 1)
            err_msg = str(exc)
            err_events = list(live_state.get("trace_events", []))
            err_events.append(
                {
                    "span_type": "graph",
                    "node": "END",
                    "status": "error",
                    "detail": f"Run failed after {err_duration_ms} ms: {err_msg[:300]}",
                    "output": {"error": err_msg[:400]},
                    "latency_ms": err_duration_ms,
                    "timestamp": err_ended_at,
                }
            )
            if on_step is not None:
                on_step(
                    {
                        "run_id": resolved_run_id,
                        "thread_id": thread_id,
                        "started_at": started_at,
                        "ended_at": err_ended_at,
                        "total_duration_ms": err_duration_ms,
                        "status": "error",
                        "mode": resolved_mode,
                        "provider": resolved_provider,
                        "model_name": resolved_model,
                        "step_count": live_state.get("step_count", 0),
                        "token_usage": live_state.get("token_usage", {}),
                        "tool_trajectory": live_state.get("tool_trajectory", []),
                        "staged_count": len(live_state.get("staged_actions", [])),
                        "security_alerts": live_state.get("security_alerts", []),
                        "final_reply": f"Error: {err_msg[:300]}",
                        "steps": err_events,
                    }
                )
            raise
        finally:
            _LIVE_NODE_EVENT_CB.reset(live_cb_tok)
            set_active_urgency("normal", "")
            set_active_known_recipients(None)
            set_active_service_mode(None)
            flush_observability_callbacks()
            force_flush_otel()

    # Read final checkpointed messages so saved_history reflects RemoveMessage pruning
    try:
        final_snap = compiled.get_state({"configurable": {"thread_id": thread_id}})
        final_state = dict(final_snap.values) if final_snap and final_snap.values else live_state
    except Exception:
        final_state = live_state

    ended_at = datetime.now().isoformat(timespec="seconds")
    total_duration_ms = round((time.perf_counter() - t_run0) * 1000, 1)

    messages = final_state.get("messages", [])
    final_reply = ""
    if final_state.get("current_email") and any(
        al.get("halt_email") or str(al.get("source", "")).startswith(("canary", "prompt_guard"))
        for al in (final_state.get("security_alerts") or [])
    ):
        first_alert = str(final_state["security_alerts"][0].get("message") or "Flagged by security guardrail.")
        final_reply = f"Security Block: {first_alert} No reply or action staged."
    else:
        for msg in reversed(messages):
            if isinstance(msg, AIMessage) and msg.content:
                final_reply = str(msg.content)
                break
        if not final_reply.strip():
            final_reply = (
                "⚠️ Something went wrong while completing your request and no response could be produced. "
                "Please try again shortly."
            )

    saved_history: list[dict[str, Any]] = []
    for msg in messages:
        if isinstance(msg, HumanMessage):
            saved_history.append({"role": "user", "content": str(msg.content)})
        elif isinstance(msg, AIMessage) and str(msg.content or "").strip() and not getattr(msg, "tool_calls", None):
            saved_history.append({"role": "assistant", "content": str(msg.content)})

    trace_events = list(final_state.get("trace_events", []))
    run_status = "blocked" if final_state.get("security_alerts") else "completed"
    if final_state.get("kill_switch_active"):
        run_status = "halted"

    trace_events.append(
        {
            "span_type": "graph",
            "node": "END",
            "status": run_status,
            "detail": f"LangGraph run completed in {total_duration_ms} ms.",
            "output": {"final_reply": final_reply[:600]},
            "latency_ms": total_duration_ms,
            "timestamp": ended_at,
        }
    )

    run_trace = {
        "run_id": resolved_run_id,
        "thread_id": thread_id,
        "started_at": started_at,
        "ended_at": ended_at,
        "total_duration_ms": total_duration_ms,
        "status": run_status,
        "mode": resolved_mode,
        "provider": resolved_provider,
        "model_name": resolved_model,
        "step_count": final_state.get("step_count", 0),
        "token_usage": final_state.get("token_usage", {}),
        "tool_trajectory": final_state.get("tool_trajectory", []),
        "staged_count": len(final_state.get("staged_actions", [])),
        "security_alerts": final_state.get("security_alerts", []),
        "final_reply": final_reply,
        "steps": trace_events,
    }
    if on_step is not None:
        on_step(run_trace)

    # Enqueue DB persistence (idempotency ledger + turn checkpoint) strictly AFTER END is emitted
    if record_idempotency and final_state.get("triaged_email_ids"):
        try:
            ledger = PostgresIdempotencyLedger()
            for em_id in final_state["triaged_email_ids"]:
                if not ledger.is_processed(em_id):
                    ledger.mark_processed(
                        email_id=em_id,
                        thread_id=thread_id,
                        status="triaged",
                        summary=f"Triaged in mode={resolved_mode}",
                    )
        except Exception:
            pass

    if checkpointer is None:
        sync_turn_to_postgres_async(
            thread_id=thread_id,
            mode=resolved_mode,
            user_preview=user_message,
            reply_preview=final_reply,
            step_count=final_state.get("step_count", 0),
            history=saved_history,
        )

    return {
        "reply": final_reply,
        "messages": messages,
        "saved_history": saved_history,
        "canary_token": final_state.get("canary_token"),
        "step_count": final_state.get("step_count", 0),
        "trace_events": trace_events,
        "run_trace": run_trace,
        "security_alerts": final_state.get("security_alerts", []),
        "staged_actions": final_state.get("staged_actions", []),
        "tool_trajectory": final_state.get("tool_trajectory", []),
        "token_usage": final_state.get("token_usage", {}),
        "triaged_email_ids": final_state.get("triaged_email_ids", []),
        "persistence_backend": backend_name,
        "mode": resolved_mode,
        "provider": resolved_provider,
        "model_name": resolved_model,
    }
