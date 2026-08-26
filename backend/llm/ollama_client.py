"""Thin Ollama wrapper: chat(), stream_chat(), and tool-calling.

Deliberately thin — it speaks Ollama's /api/chat shape and converts it to typed
objects, and does nothing about agent behaviour. The agent loop that decides
what to do with a tool call lives in agents/base.py (M3).

Two details worth knowing, both learned from Ollama's own docs and the
long-running issues around them:

* Tool calls arrive spread across streamed chunks, so stream_chat accumulates
  them and only surfaces them on the final chunk. Executing a tool before the
  stream finishes risks acting on a half-parsed call.
* Thinking models (qwen3, deepseek-r1) reason before answering by default,
  which multiplies latency across a multi-hop agent pipeline. Pass think=False
  to turn that off; thinking text, when enabled, arrives separately from the
  answer and never lands in message.content.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Any

import httpx


class OllamaError(Exception):
    """Base class for every failure this client raises."""


class OllamaUnavailable(OllamaError):
    """Ollama isn't reachable — not running, or the wrong base_url."""


class OllamaTimeout(OllamaError):
    """A request outlived request_timeout_seconds."""


class OllamaModelMissing(OllamaError):
    """The requested model isn't pulled on this machine."""


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict[str, Any]


@dataclass
class Message:
    role: str
    content: str = ""
    thinking: str = ""
    tool_calls: tuple[ToolCall, ...] = ()
    tool_name: str | None = None

    @classmethod
    def system(cls, content: str) -> Message:
        return cls(role="system", content=content)

    @classmethod
    def user(cls, content: str) -> Message:
        return cls(role="user", content=content)

    @classmethod
    def assistant(cls, content: str) -> Message:
        return cls(role="assistant", content=content)

    @classmethod
    def tool_result(cls, tool_name: str, content: str) -> Message:
        """A tool's output, fed back so the model can use it.

        Ollama requires tool_name here to match the result to the call.
        """
        return cls(role="tool", content=content, tool_name=tool_name)

    def to_wire(self) -> dict[str, Any]:
        wire: dict[str, Any] = {"role": self.role, "content": self.content}
        if self.tool_calls:
            wire["tool_calls"] = [
                {"function": {"name": call.name, "arguments": call.arguments}}
                for call in self.tool_calls
            ]
        if self.tool_name is not None:
            wire["tool_name"] = self.tool_name
        return wire

    @classmethod
    def from_wire(cls, wire: dict[str, Any]) -> Message:
        return cls(
            role=wire.get("role", "assistant"),
            content=wire.get("content", "") or "",
            thinking=wire.get("thinking", "") or "",
            tool_calls=_parse_tool_calls(wire.get("tool_calls")),
            tool_name=wire.get("tool_name"),
        )


@dataclass
class ChatResponse:
    message: Message
    model: str
    done_reason: str | None = None
    eval_count: int = 0
    total_duration_ms: float = 0.0

    @property
    def tokens_per_second(self) -> float:
        if not self.eval_count or self.total_duration_ms <= 0:
            return 0.0
        return self.eval_count / (self.total_duration_ms / 1000)


@dataclass
class StreamChunk:
    """One streamed step.

    Every chunk carries whatever text arrived with it. Only the final chunk
    (done=True) carries `message`, holding the fully accumulated reply and any
    tool calls the model decided on.
    """

    content_delta: str = ""
    thinking_delta: str = ""
    done: bool = False
    message: Message | None = None
    response: ChatResponse | None = None


def _parse_tool_calls(raw: Any) -> tuple[ToolCall, ...]:
    """Normalize Ollama's tool_calls into typed calls.

    Arguments usually arrive as an object, but some models emit a JSON string;
    a call whose arguments can't be parsed is dropped rather than crashing the
    turn, and the agent loop treats the absent call as a malformed response.
    """
    if not raw:
        return ()

    calls: list[ToolCall] = []
    for entry in raw:
        function = entry.get("function") or {}
        name = function.get("name")
        if not name:
            continue

        arguments = function.get("arguments", {})
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except json.JSONDecodeError:
                continue
        if not isinstance(arguments, dict):
            continue

        calls.append(ToolCall(name=name, arguments=arguments))
    return tuple(calls)


class OllamaClient:
    """Async client for a local Ollama server."""

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        timeout: float = 120.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._client = client or httpx.AsyncClient(timeout=timeout)
        self._owns_client = client is None

    async def __aenter__(self) -> OllamaClient:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def is_available(self) -> bool:
        """Whether Ollama answers at all. Never raises."""
        try:
            response = await self._client.get(f"{self.base_url}/api/tags", timeout=5.0)
            return response.status_code == 200
        except httpx.HTTPError:
            return False

    async def list_models(self) -> list[str]:
        """Names of every model pulled on this machine."""
        payload = await self._get("/api/tags")
        return [model["name"] for model in payload.get("models", [])]

    async def chat(
        self,
        model: str,
        messages: Sequence[Message],
        *,
        tools: Sequence[dict[str, Any]] | None = None,
        think: bool | str | None = None,
        options: dict[str, Any] | None = None,
        keep_alive: str | None = None,
    ) -> ChatResponse:
        """One non-streaming turn. Returns the reply and any tool calls it wants."""
        payload = self._build_payload(
            model, messages, tools=tools, think=think, options=options,
            keep_alive=keep_alive, stream=False,
        )
        body = await self._post("/api/chat", payload)
        return _to_chat_response(body, model)

    async def stream_chat(
        self,
        model: str,
        messages: Sequence[Message],
        *,
        tools: Sequence[dict[str, Any]] | None = None,
        think: bool | str | None = None,
        options: dict[str, Any] | None = None,
        keep_alive: str | None = None,
    ) -> AsyncIterator[StreamChunk]:
        """One streaming turn, yielding text as it arrives.

        Tool calls are accumulated across chunks and surfaced only on the final
        chunk, so callers never act on a partially-parsed call.
        """
        payload = self._build_payload(
            model, messages, tools=tools, think=think, options=options,
            keep_alive=keep_alive, stream=True,
        )

        content = []
        thinking = []
        tool_calls: list[ToolCall] = []

        try:
            async with self._client.stream(
                "POST", f"{self.base_url}/api/chat", json=payload, timeout=self.timeout
            ) as response:
                await self._raise_for_status(response, model, stream=True)

                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        body = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    message = body.get("message") or {}
                    content_delta = message.get("content", "") or ""
                    thinking_delta = message.get("thinking", "") or ""

                    content.append(content_delta)
                    thinking.append(thinking_delta)
                    tool_calls.extend(_parse_tool_calls(message.get("tool_calls")))

                    if body.get("done"):
                        final = Message(
                            role=message.get("role", "assistant"),
                            content="".join(content),
                            thinking="".join(thinking),
                            tool_calls=tuple(tool_calls),
                        )
                        yield StreamChunk(
                            content_delta=content_delta,
                            thinking_delta=thinking_delta,
                            done=True,
                            message=final,
                            response=ChatResponse(
                                message=final,
                                model=body.get("model", model),
                                done_reason=body.get("done_reason"),
                                eval_count=body.get("eval_count", 0),
                                total_duration_ms=body.get("total_duration", 0) / 1_000_000,
                            ),
                        )
                        return

                    if content_delta or thinking_delta:
                        yield StreamChunk(
                            content_delta=content_delta, thinking_delta=thinking_delta
                        )
        except httpx.TimeoutException as exc:
            raise OllamaTimeout(
                f"Ollama did not respond within {self.timeout}s while streaming {model!r}."
            ) from exc
        except httpx.ConnectError as exc:
            raise OllamaUnavailable(
                f"Cannot reach Ollama at {self.base_url}. Is it running?"
            ) from exc

    def _build_payload(
        self,
        model: str,
        messages: Sequence[Message],
        *,
        tools: Sequence[dict[str, Any]] | None,
        think: bool | str | None,
        options: dict[str, Any] | None,
        keep_alive: str | None,
        stream: bool,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model,
            "messages": [message.to_wire() for message in messages],
            "stream": stream,
        }
        if tools:
            payload["tools"] = list(tools)
        if think is not None:
            payload["think"] = think
        if options:
            payload["options"] = options
        if keep_alive is not None:
            payload["keep_alive"] = keep_alive
        return payload

    async def _get(self, path: str) -> dict[str, Any]:
        try:
            response = await self._client.get(f"{self.base_url}{path}")
            response.raise_for_status()
            return response.json()
        except httpx.TimeoutException as exc:
            raise OllamaTimeout(f"Ollama did not respond within {self.timeout}s.") from exc
        except httpx.ConnectError as exc:
            raise OllamaUnavailable(
                f"Cannot reach Ollama at {self.base_url}. Is it running?"
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise OllamaError(f"Ollama returned {exc.response.status_code} for {path}.") from exc

    async def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            response = await self._client.post(f"{self.base_url}{path}", json=payload)
            await self._raise_for_status(response, payload.get("model", ""))
            return response.json()
        except httpx.TimeoutException as exc:
            raise OllamaTimeout(f"Ollama did not respond within {self.timeout}s.") from exc
        except httpx.ConnectError as exc:
            raise OllamaUnavailable(
                f"Cannot reach Ollama at {self.base_url}. Is it running?"
            ) from exc

    async def _raise_for_status(
        self, response: httpx.Response, model: str, *, stream: bool = False
    ) -> None:
        if response.status_code == 200:
            return

        if stream:
            await response.aread()
        detail = response.text.strip()

        if response.status_code == 404 and "not found" in detail.lower():
            raise OllamaModelMissing(
                f"Model {model!r} is not pulled. Run: ollama pull {model}"
            )
        raise OllamaError(f"Ollama returned {response.status_code}: {detail}")


def _to_chat_response(body: dict[str, Any], model: str) -> ChatResponse:
    return ChatResponse(
        message=Message.from_wire(body.get("message") or {}),
        model=body.get("model", model),
        done_reason=body.get("done_reason"),
        eval_count=body.get("eval_count", 0),
        total_duration_ms=body.get("total_duration", 0) / 1_000_000,
    )
