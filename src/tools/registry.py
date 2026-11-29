"""Dynamic tool registration and binding helpers."""

from __future__ import annotations

from typing import Any

from langchain_core.tools import BaseTool

from src.tools.office_tools import (
    cancel_calendar_event,
    check_calendar_availability,
    confirm_and_dispatch_action,
    fetch_unread_emails,
    get_email_details,
    list_calendar_events,
    query_email_history_tool,
    read_email_attachments,
    send_agent_notification,
    stage_calendar_event,
    stage_email_draft,
)


def get_registered_tools(
    allow_auto_dispatch: bool = False,
    include_fetch_unread: bool = True,
    include_email_read_tools: bool = True,
) -> list[BaseTool]:
    """Return canonical tools bound to the reasoning LLM.

    Note: `confirm_and_dispatch_action` is only exposed to the autonomous model if
    `allow_auto_dispatch=True`; by default, staging tools halt at HITL approval.
    """
    tools: list[BaseTool] = []
    if include_fetch_unread:
        tools.append(fetch_unread_emails)
    if include_email_read_tools:
        tools.extend([get_email_details, read_email_attachments])
    tools.extend(
        [
            check_calendar_availability,
            list_calendar_events,
            stage_calendar_event,
            stage_email_draft,
            cancel_calendar_event,
            send_agent_notification,
            query_email_history_tool,
        ]
    )
    if allow_auto_dispatch:
        tools.append(confirm_and_dispatch_action)
    return tools


def get_tool_map(allow_auto_dispatch: bool = True) -> dict[str, BaseTool]:
    """Map tool names to executable LangChain tool instances."""
    return {t.name: t for t in get_registered_tools(allow_auto_dispatch=allow_auto_dispatch)}


def bind_tools_to_llm(
    llm: Any,
    allow_auto_dispatch: bool = False,
    include_fetch_unread: bool = True,
    include_email_read_tools: bool = True,
) -> Any:
    """Bind registered tools onto any LangChain chat model supporting tool calling."""
    return llm.bind_tools(
        get_registered_tools(
            allow_auto_dispatch=allow_auto_dispatch,
            include_fetch_unread=include_fetch_unread,
            include_email_read_tools=include_email_read_tools,
        )
    )
