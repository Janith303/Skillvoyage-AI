"""Client for any OpenAI-compatible chat endpoint (Gemini, Groq, Qwen/DashScope, ...)."""

import json
from collections.abc import Sequence
from typing import Any

import openai
from openai import OpenAI

from skillvoyage.config import ProviderSettings
from skillvoyage.errors import LLMError
from skillvoyage.llm.base import ChatMessage, LLMResponse, ToolCall, ToolSpec

_TIMEOUT_SECONDS = 45.0
_MAX_RETRIES = 1


def _to_payload(message: ChatMessage) -> dict[str, Any]:
    """Convert a neutral message to the OpenAI wire format."""
    if message.role == "tool":
        return {
            "role": "tool",
            "tool_call_id": message.tool_call_id,
            "content": message.content,
        }
    payload: dict[str, Any] = {"role": message.role, "content": message.content}
    if message.tool_calls:
        payload["tool_calls"] = [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": json.dumps(call.arguments)},
            }
            for call in message.tool_calls
        ]
    return payload


def _tool_payload(spec: ToolSpec) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": spec.name,
            "description": spec.description,
            "parameters": spec.parameters,
        },
    }


def _parse_arguments(raw: str | None, tool_name: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw or "{}")
    except json.JSONDecodeError as exc:
        msg = f"Model sent invalid JSON arguments for tool {tool_name!r}"
        raise LLMError(msg) from exc
    if not isinstance(parsed, dict):
        msg = f"Model sent non-object arguments for tool {tool_name!r}"
        raise LLMError(msg)
    return parsed


class OpenAICompatClient:
    """Chat client built on the ``openai`` SDK with a configurable base URL."""

    def __init__(self, settings: ProviderSettings) -> None:
        self.name = settings.name
        self._model = settings.model
        self._client = OpenAI(
            api_key=settings.api_key,
            base_url=settings.base_url,
            timeout=_TIMEOUT_SECONDS,
            max_retries=_MAX_RETRIES,
        )

    def chat(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolSpec] = (),
        *,
        json_mode: bool = False,
        temperature: float | None = None,
    ) -> LLMResponse:
        """Send a chat request and convert the reply to neutral types."""
        kwargs: dict[str, Any] = {
            "model": self._model,
            "messages": [_to_payload(m) for m in messages],
        }
        if temperature is not None:
            kwargs["temperature"] = temperature
        if tools:
            kwargs["tools"] = [_tool_payload(t) for t in tools]
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        try:
            completion = self._client.chat.completions.create(**kwargs)
        except openai.OpenAIError as exc:
            msg = f"{self.name} request failed: {exc}"
            raise LLMError(msg) from exc

        if not completion.choices:
            msg = f"{self.name} returned no choices"
            raise LLMError(msg)
        reply = completion.choices[0].message
        calls = tuple(
            ToolCall(
                id=call.id,
                name=call.function.name,
                arguments=_parse_arguments(call.function.arguments, call.function.name),
            )
            for call in (reply.tool_calls or [])
            if call.type == "function"
        )
        return LLMResponse(content=reply.content or "", tool_calls=calls)
