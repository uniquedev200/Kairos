"""LangGraph workflow, nodes, multi-provider LLM factory, routing, and step limits."""

from __future__ import annotations

import json
import time
from datetime import datetime
from typing import Any, Optional

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, RemoveMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph

from src import config
from src.agent.persistence import PostgresIdempotencyLedger, get_checkpointer, sync_turn_to_postgres_async
from src.agent.prompts import build_system_prompt
from src.agent.state import AgentState
from src.monitoring.observers import get_langchain_callbacks
from src.monitoring.otel import get_tracer
from src.security.dlp import contains_canary_leak, mask_pii
from src.security.guard import screen_prompt_injection
from src.tools.office_tools import set_active_canary
from src.tools.registry import bind_tools_to_llm, get_tool_map


def build_llm(
    provider: Optional[str] = None,
    model_name: Optional[str] = None,
    api_key: Optional[str] = None,
    temperature: float = 0.0,
) -> Any:
    """Instantiate a LangChain chat model for Groq (default), OpenAI, or Anthropic."""
    default_provider, default_model = config.get_llm_settings()
    resolved_provider = (provider or default_provider).lower()
    resolved_model = model_name or (
        default_model
        if resolved_provider == default_provider
        else config.PROVIDER_MODELS.get(resolved_provider, [default_model])[0]
    )
    resolved_key = api_key or config.get_api_key(resolved_provider)

    if resolved_provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=resolved_model,
            api_key=resolved_key or None,
            temperature=temperature,
            timeout=25.0,
            max_retries=1,
        )

    if resolved_provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model=resolved_model,
            api_key=resolved_key or None,
            temperature=temperature,
            timeout=25.0,
            max_retries=1,
        )

    from langchain_groq import ChatGroq

    return ChatGroq(
        model=resolved_model,
        api_key=resolved_key or None,
        temperature=temperature,
        request_timeout=20.0,
        max_retries=1,
    )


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


def _build_windowed_llm_messages(
    messages: list[AnyMessage], window_turns: Optional[int] = None
) -> list[AnyMessage]:
    """Inject only the last `window_turns` completed turns (Human + final AI) plus the active turn."""
    k = window_turns if window_turns is not None else _get_sliding_window_turns()
    turns = _split_into_turns(list(messages))
    if not turns:
        return []
    if len(turns) == 1:
        return turns[0]

    prior_turns = turns[:-1][-k:]
    active_turn = turns[-1]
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


def build_agent_graph(
    llm: Optional[Any] = None,
    checkpointer: Optional[Any] = None,
    allow_auto_dispatch: bool = False,
    screen_user_input: bool = True,
    preflight_guard_override: Optional[dict[str, Any]] = None,
):
    """Build and compile the hardened LangGraph Inbox & Calendar Dispatcher."""
    tracer = get_tracer()
    tool_map = get_tool_map(allow_auto_dispatch=True)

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
                        "status": "agent_reason",
                        "detail": "Email preflight passed -> should_continue=True -> routing to agent_reason",
                        "output": {"should_continue": True, "next_node": "agent_reason"},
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
                        "status": "agent_reason",
                        "detail": "Preflight passed -> should_continue=True -> routing to agent_reason",
                        "output": {"should_continue": True, "next_node": "agent_reason"},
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
                    "status": "agent_reason",
                    "detail": "Preflight passed -> should_continue=True -> routing to agent_reason",
                    "output": {"should_continue": True, "next_node": "agent_reason"},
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

            span.set_attribute("llm.provider", provider)
            span.set_attribute("llm.model", model_name)
            span.set_attribute("agent.step", step)

            active_llm = llm or build_llm(provider=provider, model_name=model_name)
            bound_llm = bind_tools_to_llm(active_llm, allow_auto_dispatch=allow_auto_dispatch)

            sys_prompt = build_system_prompt(canary_token=canary, mode=mode)
            windowed_msgs = _build_windowed_llm_messages(list(state.get("messages", [])))
            msg_list = [SystemMessage(content=sys_prompt)] + windowed_msgs

            callbacks = get_langchain_callbacks()
            invoke_cfg = {"callbacks": callbacks} if callbacks else {}
            active_model = model_name
            fallback_from: Optional[str] = None
            try:
                response: AIMessage = bound_llm.invoke(msg_list, config=invoke_cfg)
            except Exception as exc:
                err_str = str(exc)
                fallback_on = bool(config.get_session_value("model_fallback_enabled", config.MODEL_FALLBACK_ENABLED))
                is_recoverable = (
                    "model_not_found" in err_str
                    or "rate_limit_exceeded" in err_str
                    or "429" in err_str
                )
                if llm is None and fallback_on and is_recoverable:
                    provider_catalog = config.PROVIDER_MODELS.get(provider, [])
                    candidates = [
                        m for m in provider_catalog
                        if m != model_name and m != "llama-3.3-70b-versatile"
                    ]
                    # Prefer models with tool calling support first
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
                        if output.get("status") in ("blocked_security", "blocked_kill_switch"):
                            alerts.append(
                                {
                                    "severity": "high",
                                    "source": f"tool:{name}",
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
                            content=json.dumps(output, default=str),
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
        return "agent_reason"

    def route_after_reason(state: AgentState) -> str:
        if state.get("kill_switch_active"):
            return END
        if int(state.get("step_count", 0)) >= int(state.get("max_steps", config.MAX_AGENT_STEPS)):
            return END
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and getattr(last, "tool_calls", None):
            return "execute_tools"
        return END

    graph = StateGraph(AgentState)
    graph.add_node("security_preflight", security_preflight)
    graph.add_node("agent_reason", agent_reason)
    graph.add_node("execute_tools", execute_tools)

    graph.add_edge(START, "security_preflight")
    graph.add_conditional_edges(
        "security_preflight",
        route_after_preflight,
        {"agent_reason": "agent_reason", END: END},
    )
    graph.add_conditional_edges(
        "agent_reason",
        route_after_reason,
        {"execute_tools": "execute_tools", END: END},
    )
    graph.add_edge("execute_tools", "agent_reason")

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
        "security_alerts": [],
        "staged_actions": [],
        "trace_events": [],
        "tool_trajectory": [],
        "triaged_email_ids": [],
    }
    if existing_canary:
        initial_input["canary_token"] = existing_canary

    tracer = get_tracer()
    started_at = datetime.now().isoformat(timespec="seconds")
    t_run0 = time.perf_counter()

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

        for chunk in compiled.stream(
            initial_input,
            config={"configurable": {"thread_id": thread_id}},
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

    # Read final checkpointed messages so saved_history reflects RemoveMessage pruning
    try:
        final_snap = compiled.get_state({"configurable": {"thread_id": thread_id}})
        final_state = dict(final_snap.values) if final_snap and final_snap.values else live_state
    except Exception:
        final_state = live_state

    ended_at = datetime.now().isoformat(timespec="seconds")
    total_duration_ms = round((time.perf_counter() - t_run0) * 1000, 1)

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

    messages = final_state.get("messages", [])
    final_reply = ""
    for msg in reversed(messages):
        if isinstance(msg, AIMessage) and msg.content:
            final_reply = str(msg.content)
            break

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

    # Sync finished turn summary to Supabase Postgres asynchronously at the end of the turn
    if checkpointer is None:
        sync_turn_to_postgres_async(
            thread_id=thread_id,
            mode=resolved_mode,
            user_preview=user_message,
            reply_preview=final_reply,
            step_count=final_state.get("step_count", 0),
        )

    saved_history: list[dict[str, Any]] = []
    for msg in messages:
        if isinstance(msg, HumanMessage):
            saved_history.append({"role": "user", "content": str(msg.content)})
        elif isinstance(msg, AIMessage) and str(msg.content or "").strip() and not getattr(msg, "tool_calls", None):
            saved_history.append({"role": "assistant", "content": str(msg.content)})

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
