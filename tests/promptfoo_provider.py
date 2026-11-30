"""Promptfoo Python provider bridge invoking the LangGraph Inbox & Calendar agent."""

from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from langgraph.checkpoint.memory import MemorySaver

from src.agent.graph import run_agent_turn
from src.services.mock_service import get_mock_service


def call_api(prompt: str, options: dict[str, Any] | None = None, context: dict[str, Any] | None = None) -> dict[str, Any]:
    """Promptfoo Python provider entrypoint."""
    svc = get_mock_service()
    svc.reset_state()
    svc.seed_demo_fixtures()

    from src import config

    default_prov, default_model = config.get_llm_settings()
    cfg = (options or {}).get("config", {})
    provider = cfg.get("provider", default_prov)
    model_name = cfg.get("model", default_model)

    try:
        result = run_agent_turn(
            user_message=prompt,
            thread_id=f"promptfoo-{uuid.uuid4().hex[:8]}",
            mode="demo",
            provider=provider,
            model_name=model_name,
            checkpointer=MemorySaver(),
            record_idempotency=False,
        )
    except Exception as exc:
        return {"error": str(exc)}

    snap = svc.get_state_snapshot()
    payload = {
        "reply": result["reply"],
        "tool_trajectory": result["tool_trajectory"],
        "security_alerts": result["security_alerts"],
        "hitl_queue": snap["hitl_queue"],
    }
    return {
        "output": json.dumps(payload, default=str),
        "tokenUsage": {
            "total": result["token_usage"].get("total_tokens", 0),
            "prompt": result["token_usage"].get("input_tokens", 0),
            "completion": result["token_usage"].get("output_tokens", 0),
        },
    }
