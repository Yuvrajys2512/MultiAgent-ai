"""Swappable LLM provider.

Defaults to a local Ollama server; if Ollama isn't running it falls back to a
built-in mock so the whole system works end-to-end with zero setup. The
requested model name is auto-resolved to whatever is actually installed (e.g.
"qwen2.5" -> "qwen2.5-coder:7b"). To use a free cloud tier later (Groq,
Gemini), just reimplement `stream_chat`.
"""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import AsyncIterator

import httpx

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")

_resolved_model: str | None = None


async def _list_models() -> list[str]:
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(f"{OLLAMA_URL}/api/tags")
            if resp.status_code != 200:
                return []
            return [m["name"] for m in resp.json().get("models", [])]
    except Exception:
        return []


async def ollama_available() -> bool:
    return bool(await _list_models())


async def resolve_model(preferred: str) -> str | None:
    """Map a preferred model name onto something actually installed."""
    global _resolved_model
    if _resolved_model is not None:
        return _resolved_model
    models = await _list_models()
    if not models:
        return None
    chosen = models[0]
    if preferred in models:
        chosen = preferred
    else:
        for m in models:
            if m.startswith(preferred) or m.split(":")[0] == preferred:
                chosen = m
                break
    _resolved_model = chosen
    return chosen


async def stream_chat(model: str, system: str, user: str) -> AsyncIterator[str]:
    """Yield response chunks for a single user turn."""
    resolved = await resolve_model(model)
    if resolved is None:
        async for chunk in _mock_stream(user):
            yield chunk
        return
    async for chunk in _ollama_stream(resolved, system, user):
        yield chunk


async def chat(
    model: str,
    messages: list[dict],
    tools: list[dict] | None = None,
    options: dict | None = None,
) -> dict | None:
    """One non-streaming turn over a full message list, optionally with tools.

    Returns the assistant ``message`` dict (which may carry ``tool_calls``), or
    ``None`` if no local model is available (caller should fall back to mock).
    ``options`` passes Ollama generation options (e.g. num_predict, temperature).
    """
    resolved = await resolve_model(model)
    if resolved is None:
        return None
    payload: dict = {"model": resolved, "messages": messages, "stream": False}
    if tools:
        payload["tools"] = tools
    if options:
        payload["options"] = options
    async with httpx.AsyncClient(timeout=None) as client:
        resp = await client.post(f"{OLLAMA_URL}/api/chat", json=payload)
        resp.raise_for_status()
        data = resp.json()
    if "error" in data:
        return {"role": "assistant", "content": f"[model error: {data['error']}]"}
    return data.get("message", {"role": "assistant", "content": ""})


async def _ollama_stream(model: str, system: str, user: str) -> AsyncIterator[str]:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": True,
    }
    async with httpx.AsyncClient(timeout=None) as client:
        async with client.stream(
            "POST", f"{OLLAMA_URL}/api/chat", json=payload
        ) as resp:
            async for line in resp.aiter_lines():
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if "error" in data:
                    yield f"[model error: {data['error']}]"
                    return
                content = data.get("message", {}).get("content")
                if content:
                    yield content
                if data.get("done"):
                    break


async def _mock_stream(user: str) -> AsyncIterator[str]:
    reply = (
        f"(offline mode) I heard: “{user}”. Install Ollama and run "
        "'ollama pull qwen2.5' to bring my full reasoning online."
    )
    for word in reply.split(" "):
        await asyncio.sleep(0.035)
        yield word + " "
