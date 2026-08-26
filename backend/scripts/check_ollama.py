"""M1 verification: prove the Ollama client actually works against a live server.

Run from the repo root:  python backend/scripts/check_ollama.py [model]

Checks, in order: Ollama is reachable, the configured model is pulled, a plain
chat returns text, streaming yields incremental chunks, and the model can both
call a tool and use the result it gets back. The tool-calling check matters
most — the whole agent design rests on it.
"""

from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.config import load_config
from backend.llm.ollama_client import (
    Message,
    OllamaClient,
    OllamaError,
    OllamaModelMissing,
)

WEATHER_TOOL = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "Get the current temperature for a city.",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string", "description": "City name"}},
            "required": ["city"],
        },
    },
}


def ok(label: str, detail: str = "") -> None:
    print(f"  [PASS] {label}" + (f" — {detail}" if detail else ""))


def fail(label: str, detail: str = "") -> None:
    print(f"  [FAIL] {label}" + (f" — {detail}" if detail else ""))


async def main() -> int:
    config = load_config()
    model = sys.argv[1] if len(sys.argv) > 1 else config.agent("router").model

    print(f"\nOllama:    {config.ollama.base_url}")
    print(f"Model:     {model}")
    print(f"Workspace: {config.workspace_root}\n")

    failures = 0
    async with OllamaClient(
        base_url=config.ollama.base_url, timeout=config.ollama.request_timeout_seconds
    ) as client:
        # 1. Reachable
        if await client.is_available():
            ok("Ollama is reachable")
        else:
            fail("Ollama is not reachable", "start it with `ollama serve`")
            return 1

        # 2. Model present
        models = await client.list_models()
        if model in models:
            ok("Model is pulled")
        else:
            fail("Model is not pulled", f"run: ollama pull {model}")
            print(f"\n  Available: {', '.join(models) or 'none'}")
            return 1

        # 3. Plain chat
        try:
            started = time.monotonic()
            response = await client.chat(
                model,
                [Message.user("Reply with exactly the word: pong")],
                think=False,
            )
            elapsed = time.monotonic() - started
            reply = response.message.content.strip()
            if reply:
                ok(
                    "Chat returns text",
                    f"{reply[:40]!r} in {elapsed:.1f}s "
                    f"({response.tokens_per_second:.0f} tok/s)",
                )
            else:
                fail("Chat returned empty content")
                failures += 1
        except OllamaModelMissing as exc:
            fail("Chat failed", str(exc))
            return 1
        except OllamaError as exc:
            fail("Chat failed", str(exc))
            failures += 1

        # 4. Streaming
        try:
            chunks = 0
            streamed = ""
            started = time.monotonic()
            first_token_at = None
            async for chunk in client.stream_chat(
                model,
                [Message.user("Count from 1 to 5, separated by spaces.")],
                think=False,
            ):
                if chunk.content_delta:
                    chunks += 1
                    if first_token_at is None:
                        first_token_at = time.monotonic() - started
                if chunk.done and chunk.message:
                    streamed = chunk.message.content.strip()

            if chunks > 1 and streamed:
                ok(
                    "Streaming yields incremental chunks",
                    f"{chunks} chunks, first token in {first_token_at:.1f}s",
                )
            else:
                fail("Streaming did not deliver incremental content", f"{chunks} chunks")
                failures += 1
        except OllamaError as exc:
            fail("Streaming failed", str(exc))
            failures += 1

        # 5. Tool calling — the capability the agent design depends on
        try:
            messages = [Message.user("What is the weather in Tokyo? Use the tool.")]
            response = await client.chat(model, messages, tools=[WEATHER_TOOL], think=False)
            calls = response.message.tool_calls

            if not calls:
                fail(
                    "Model did not call the tool",
                    f"said {response.message.content[:60]!r} instead",
                )
                failures += 1
            elif calls[0].name != "get_weather":
                fail("Model called the wrong tool", calls[0].name)
                failures += 1
            else:
                ok("Model emits a tool call", f"{calls[0].name}({calls[0].arguments})")

                # 6. Round-trip: does it use what the tool returned?
                messages.append(response.message)
                messages.append(Message.tool_result("get_weather", "18°C and raining"))
                followup = await client.chat(model, messages, tools=[WEATHER_TOOL], think=False)
                answer = followup.message.content.strip()
                if "18" in answer:
                    ok("Model uses the tool result", f"{answer[:70]!r}")
                else:
                    fail("Model ignored the tool result", f"{answer[:70]!r}")
                    failures += 1
        except OllamaError as exc:
            fail("Tool calling failed", str(exc))
            failures += 1

    print()
    if failures:
        print(f"{failures} check(s) failed.\n")
        return 1
    print("All checks passed.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
