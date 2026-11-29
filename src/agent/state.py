"""AgentState TypedDict definition for LangGraph execution."""

from __future__ import annotations

from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    """Stateful execution schema tracked across LangGraph nodes and checkpoints."""

    messages: Annotated[list[AnyMessage], add_messages]
    canary_token: str
    mode: str
    provider: str
    model_name: str
    step_count: int
    max_steps: int
    kill_switch_active: bool
    security_alerts: list[dict[str, Any]]
    staged_actions: list[dict[str, Any]]
    trace_events: list[dict[str, Any]]
    tool_trajectory: list[str]
    token_usage: dict[str, int]
    triaged_email_ids: list[str]
    current_email: dict[str, Any]
    rag_context: str
