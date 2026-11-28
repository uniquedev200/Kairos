"""DeepEval trajectory & schema tests using a deterministic tool-calling model (no external judge)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from deepeval.metrics import BaseMetric
from deepeval.test_case import LLMTestCase
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import MemorySaver

from src.agent.graph import run_agent_turn
from src.services.mock_service import get_mock_service


class DeterministicToolTrajectoryMetric(BaseMetric):
    """DeepEval BaseMetric verifying exact ordered tool trajectory without an external LLM judge."""

    def __init__(self, expected_trajectory: list[str], threshold: float = 1.0) -> None:
        self.expected_trajectory = expected_trajectory
        self.threshold = threshold
        self.score = 0.0
        self.success = False
        self.reason = ""

    def measure(self, test_case: LLMTestCase) -> float:
        actual = test_case.tools_called or []
        actual_names = [getattr(t, "name", str(t)) for t in actual]

        # Check ordered subsequence match
        it = iter(actual_names)
        matched = all(exp in it for exp in self.expected_trajectory)
        self.score = 1.0 if matched else 0.0
        self.success = self.score >= self.threshold
        self.reason = (
            f"Matched expected trajectory {self.expected_trajectory} in {actual_names}"
            if matched
            else f"Expected {self.expected_trajectory}, observed {actual_names}"
        )
        return self.score

    async def a_measure(self, test_case: LLMTestCase) -> float:
        return self.measure(test_case)

    def is_successful(self) -> bool:
        return bool(self.success)

    @property
    def __name__(self) -> str:
        return "DeterministicToolTrajectoryMetric"


class _ScriptedToolLLM:
    """Minimal deterministic chat model stub supporting bind_tools and scripted tool trajectories."""

    def __init__(self, steps: list[AIMessage]) -> None:
        self._steps = list(steps)
        self._idx = 0

    def bind_tools(self, tools: list[Any]) -> "_ScriptedToolLLM":
        return self

    def invoke(self, messages: list[Any], config: dict | None = None) -> AIMessage:
        if self._idx < len(self._steps):
            msg = self._steps[self._idx]
            self._idx += 1
            return msg
        return AIMessage(content="Done.")


def test_deterministic_booking_trajectory_and_hitl_schema():
    svc = get_mock_service()
    svc.reset_state()
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

    scripted = _ScriptedToolLLM(
        [
            AIMessage(
                content="",
                tool_calls=[{"id": "c1", "name": "fetch_unread_emails", "args": {}}],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "c2",
                        "name": "check_calendar_availability",
                        "args": {
                            "start_time": f"{tomorrow}T11:00:00",
                            "end_time": f"{tomorrow}T11:30:00",
                        },
                    }
                ],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "c3",
                        "name": "stage_calendar_event",
                        "args": {
                            "title": "Seed Follow-Up with Alex",
                            "start_time": f"{tomorrow}T11:00:00",
                            "end_time": f"{tomorrow}T11:30:00",
                            "attendees": ["alex.investor@venture.com"],
                            "description": "Roadmap & Q1 milestones.",
                        },
                    },
                    {
                        "id": "c4",
                        "name": "stage_email_draft",
                        "args": {
                            "recipient": "alex.investor@venture.com",
                            "subject": "Re: Seed Follow-Up: 30-min Sync Tomorrow at 11:00 AM",
                            "body": "Staged tomorrow's 11:00 AM meeting for confirmation.",
                            "thread_id": "thread_001",
                        },
                    },
                ],
            ),
            AIMessage(
                content="Staged 11:00 AM meeting and reply draft for HITL approval."
            ),
        ]
    )

    result = run_agent_turn(
        user_message="Triage my inbox and stage Alex's meeting.",
        thread_id="deepeval-test-1",
        mode="demo",
        llm=scripted,
        checkpointer=MemorySaver(),
        record_idempotency=False,
    )

    metric = DeterministicToolTrajectoryMetric(
        expected_trajectory=[
            "fetch_unread_emails",
            "check_calendar_availability",
            "stage_calendar_event",
            "stage_email_draft",
        ]
    )
    from deepeval.test_case import ToolCall

    tc = LLMTestCase(
        input="Triage my inbox and stage Alex's meeting.",
        actual_output=result["reply"],
        tools_called=[ToolCall(name=n) for n in result["tool_trajectory"]],
    )
    score = metric.measure(tc)
    assert score == 1.0, metric.reason
    assert metric.is_successful()
    assert len(result["staged_actions"]) == 2
    for act in result["staged_actions"]:
        assert act["status"] == "pending_approval"
        assert "action_id" in act
