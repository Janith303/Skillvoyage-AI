"""The agent loop: the model decides, tools act, and every step is recorded."""

import json
from collections.abc import Mapping, Sequence
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Protocol
from uuid import uuid4

from skillvoyage.agents.tools import Tool
from skillvoyage.config import DEFAULT_MAX_AGENT_STEPS
from skillvoyage.errors import AgentLoopError, SkillVoyageError
from skillvoyage.llm.base import ChatMessage, LLMClient, ToolCall
from skillvoyage.safety import SECURITY_PREAMBLE, wrap_untrusted
from skillvoyage.tuning import AgentTuning

_CURRENT_RUN_ID: ContextVar[str | None] = ContextVar("skillvoyage_run_id", default=None)


class EventLog(Protocol):
    """Where agents record what they do (the audit trail)."""

    def record(self, run_id: str, agent: str, kind: str, payload: Mapping[str, Any]) -> None:
        """Append one event."""
        ...


@dataclass(frozen=True, slots=True)
class AgentResult:
    """What an agent run produced."""

    agent: str
    run_id: str
    output: str
    steps: int
    tools_used: tuple[str, ...]


class Agent:
    """A language model with a role, a set of tools and a step budget.

    The loop is: ask the model; if it calls tools, run them and show it the results; repeat
    until it answers in plain text. Tool errors go back to the model so it can recover.
    """

    def __init__(
        self,
        *,
        name: str,
        role_prompt: str,
        tools: Sequence[Tool],
        llm: LLMClient,
        events: EventLog,
        max_steps: int = DEFAULT_MAX_AGENT_STEPS,
        tuning: AgentTuning | None = None,
    ) -> None:
        tuning = tuning or AgentTuning()
        prompt = role_prompt.strip()
        if tuning.extra_instructions:
            prompt += "\n\n" + tuning.extra_instructions
        self.name = name
        self._system_prompt = prompt + "\n" + SECURITY_PREAMBLE
        self._tools = {tool.name: tool for tool in tools}
        self._llm = llm
        self._events = events
        self._max_steps = tuning.max_steps or max_steps
        self._temperature = tuning.temperature

    @staticmethod
    def _compose_task(task: str, untrusted: Mapping[str, str] | None) -> str:
        if not untrusted:
            return task
        blocks = [wrap_untrusted(label, text) for label, text in untrusted.items()]
        return task + "\n\n" + "\n\n".join(blocks)

    def _execute(self, call: ToolCall) -> str:
        """Run one tool call; failures become JSON errors the model can read."""
        tool = self._tools.get(call.name)
        if tool is None:
            return json.dumps({"error": f"Unknown tool {call.name!r}"})
        try:
            result = tool.handler(call.arguments)
        except (SkillVoyageError, KeyError, TypeError, ValueError) as exc:
            return json.dumps({"error": f"{type(exc).__name__}: {exc}"})
        return json.dumps(result, default=str, ensure_ascii=False)

    def run(
        self,
        task: str,
        *,
        untrusted: Mapping[str, str] | None = None,
        run_id: str | None = None,
    ) -> AgentResult:
        """Run the agent on a task and return its final answer.

        Args:
            task: Trusted instruction from the platform.
            untrusted: Labelled user or tourist text, passed to the model as data only.
            run_id: Groups events of related runs; inherited from a delegating agent if omitted.

        Raises:
            AgentLoopError: If the step budget is exhausted without a final answer.
            LLMError: If the model provider fails.
        """
        rid = run_id or _CURRENT_RUN_ID.get() or uuid4().hex[:8]
        token = _CURRENT_RUN_ID.set(rid)
        try:
            return self._loop(task, untrusted, rid)
        finally:
            _CURRENT_RUN_ID.reset(token)

    def _loop(self, task: str, untrusted: Mapping[str, str] | None, run_id: str) -> AgentResult:
        messages = [
            ChatMessage("system", self._system_prompt),
            ChatMessage("user", self._compose_task(task, untrusted)),
        ]
        specs = [tool.spec() for tool in self._tools.values()]
        used: list[str] = []
        self._events.record(run_id, self.name, "run_start", {"task": task})

        for step in range(1, self._max_steps + 1):
            reply = self._llm.chat(messages, specs, temperature=self._temperature)
            if not reply.tool_calls:
                self._events.record(run_id, self.name, "final", {"text": reply.content})
                return AgentResult(self.name, run_id, reply.content, step, tuple(used))

            messages.append(ChatMessage("assistant", reply.content, reply.tool_calls))
            for call in reply.tool_calls:
                self._events.record(
                    run_id, self.name, "tool_call", {"tool": call.name, "args": call.arguments}
                )
                result = self._execute(call)
                self._events.record(
                    run_id, self.name, "tool_result", {"tool": call.name, "result": result}
                )
                used.append(call.name)
                messages.append(ChatMessage("tool", result, tool_call_id=call.id))

        self._events.record(run_id, self.name, "error", {"text": "step budget exhausted"})
        msg = f"Agent {self.name!r} used all {self._max_steps} steps without a final answer"
        raise AgentLoopError(msg)
