"""FastAPI app: a WebSocket the HUD speaks, the shared turn pipeline, and the
always-on local voice engine."""

from __future__ import annotations

import asyncio
import json
import os
import traceback
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from . import protocol as p
from . import tools
from .agents import AGENTS, ORCHESTRATOR_ID, route
from .llm import chat, ollama_available, stream_chat

# How many tool round-trips a single turn may take before we force an answer.
MAX_TOOL_STEPS = 5

# Appended to every agent's system prompt so the model knows its hands are real.
_TOOL_PREAMBLE = (
    " You have real tools that control this Windows PC and its files. When the "
    "user asks you to DO something — open an app, change the volume, read/list/"
    "search/create/move/delete files, check the system — call the matching tool "
    "instead of describing it. Delete sends files to the Recycle Bin (it is "
    "undoable). After tools run, reply briefly in your own voice about what you "
    "did. For pure conversation, just answer; don't call tools. Refer to the "
    "user's home folder as ~ (e.g. ~/Desktop); never guess the Windows username."
)

# Connected HUD clients + the running loop (so the voice thread can reach them).
_clients: set[WebSocket] = set()
_loop: asyncio.AbstractEventLoop | None = None
_voice = None


async def _broadcast(event: dict) -> None:
    for client in list(_clients):
        try:
            await client.send_json(event)
        except Exception:
            _clients.discard(client)


Sender = Callable[[dict], Awaitable[None]]


def _summarize_call(name: str, args: dict) -> str:
    """A short human label for a tool invocation, for the HUD caption."""
    key = next((args[k] for k in ("name", "path", "query", "url", "command", "source")
                if isinstance(args.get(k), str)), None)
    if name == "set_volume":
        if args.get("mute") is True:
            return "muting audio"
        if args.get("mute") is False:
            return "unmuting audio"
        if "level" in args:
            return f"setting volume to {args['level']}"
        return "checking volume"
    pretty = name.replace("_", " ")
    return f"{pretty}: {key}" if key else pretty


def _summarize_result(result: dict) -> str:
    """A short human label for a tool result."""
    if "error" in result:
        return f"⚠ {result['error']}"
    if "results" in result:
        return f"{result.get('count', 0)} web results"
    if "content" in result and "title" in result:
        return f"read “{(result.get('title') or result['url'])[:50]}”"
    if "count" in result:
        return f"{result['count']} items"
    if "processes" in result:
        return f"{len(result['processes'])} processes"
    if "cpu_percent" in result:
        return f"CPU {result['cpu_percent']}%, RAM {result['memory']['percent']}%"
    if result.get("recycled"):
        return "moved to Recycle Bin"
    if "volume" in result or "muted" in result:
        return "done"
    if result.get("ok"):
        return "done"
    return "ok"


def _extract_tool_calls(content: str) -> list[dict]:
    """Fallback: pull ``{"name", "arguments"}`` tool calls out of plain content.

    Some models (qwen2.5-coder here) emit tool calls as JSON text instead of in
    Ollama's structured ``tool_calls`` field. We scan for balanced JSON objects
    and keep the ones naming a real tool, so tool use works regardless.
    """
    calls: list[dict] = []
    depth = 0
    start: int | None = None
    for i, ch in enumerate(content):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth > 0:
            depth -= 1
            if depth == 0 and start is not None:
                try:
                    obj = json.loads(content[start : i + 1])
                except json.JSONDecodeError:
                    start = None
                    continue
                name = obj.get("name")
                args = obj.get("arguments", obj.get("parameters", {}))
                if name in tools.TOOL_NAMES:
                    calls.append(
                        {"function": {"name": name,
                                      "arguments": args if isinstance(args, dict) else {}}}
                    )
                start = None
    return calls


async def _emit_as_tokens(send: Sender, agent_id: str, text: str) -> None:
    """Fake-stream a finished answer to the HUD so the reactor still pulses."""
    for word in text.split(" "):
        if word:
            await send(p.token(agent_id, word + " "))
            await asyncio.sleep(0.02)


async def _run_tool_loop(send: Sender, agent, text: str) -> str:
    """Let the model call tools until it produces a final answer. Returns the text."""
    system = agent.system + _TOOL_PREAMBLE
    messages: list[dict] = [
        {"role": "system", "content": system},
        {"role": "user", "content": text},
    ]
    for _ in range(MAX_TOOL_STEPS):
        msg = await chat(agent.model, messages, tools=tools.SPECS)
        if msg is None:  # no local model — fall back to the mock stream
            parts: list[str] = []
            async for tok in stream_chat(agent.model, agent.system, text):
                parts.append(tok)
                await send(p.token(agent.id, tok))
            return "".join(parts)

        content = (msg.get("content") or "").strip()
        calls = msg.get("tool_calls") or []
        if not calls:
            # Model may have emitted tool calls as JSON text instead.
            calls = _extract_tool_calls(content)
        if not calls:
            await _emit_as_tokens(send, agent.id, content)
            return content

        messages.append(msg)
        for call in calls:
            fn = call.get("function", {})
            name = fn.get("name", "")
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            await send(p.tool(agent.id, name, "call", _summarize_call(name, args)))
            result = tools.run_tool(name, args)
            await send(p.tool(agent.id, name, "result", _summarize_result(result)))
            messages.append(
                {"role": "tool", "tool_name": name, "content": json.dumps(result)[:4000]}
            )

    # Ran out of steps — ask once more for a plain answer.
    messages.append({"role": "user", "content": "Summarize what you did, briefly."})
    final = await chat(agent.model, messages)
    content = (final or {}).get("content", "").strip() if final else ""
    await _emit_as_tokens(send, agent.id, content)
    return content


async def process_turn(
    send: Sender,
    text: str,
    *,
    speak: bool = False,
    emit_transcript: bool = False,
) -> None:
    """Route a turn to a specialist, let it act via tools, stream/speak the reply."""
    if emit_transcript:
        await send(p.transcript(text))
    await send(p.status("thinking"))

    agent_id = route(text)
    if agent_id not in AGENTS:
        agent_id = ORCHESTRATOR_ID
    agent = AGENTS[agent_id]
    await send(p.route(agent_id))

    await send(p.status("speaking"))
    full = ""
    try:
        full = await _run_tool_loop(send, agent, text)
    except Exception as exc:  # noqa: BLE001
        await send(p.error(f"{agent.name} failed: {exc}"))
    await send(p.message(agent_id, full))

    if speak and full.strip():
        try:
            from .voice import tts

            await tts.speak(full, agent_id)
        except Exception as exc:  # noqa: BLE001
            await send(p.error(f"TTS failed: {exc}"))

    await send(p.status("idle"))


# --- bridges the voice thread -> asyncio loop --------------------------------
def _emit_threadsafe(event: dict) -> None:
    if _loop is not None:
        asyncio.run_coroutine_threadsafe(_broadcast(event), _loop)


def _submit_turn(text: str) -> None:
    if _loop is not None:
        asyncio.run_coroutine_threadsafe(
            process_turn(_broadcast, text, speak=True, emit_transcript=True),
            _loop,
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _loop, _voice
    _loop = asyncio.get_running_loop()
    if os.getenv("VOICE", "1") != "0":
        try:
            from .voice.engine import VoiceEngine

            _voice = VoiceEngine(submit_turn=_submit_turn, emit=_emit_threadsafe)
            _voice.start()
        except Exception:
            traceback.print_exc()
    yield
    if _voice is not None:
        _voice.stop()


app = FastAPI(title="Multi-Agent Core", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict:
    return {
        "ok": True,
        "ollama": await ollama_available(),
        "agents": list(AGENTS),
        "voice": {
            "enabled": _voice is not None,
            "ready": bool(_voice and _voice.ready),
            "device": _voice.device_desc if _voice else "",
        },
    }


@app.websocket("/ws")
async def ws(socket: WebSocket) -> None:
    await socket.accept()
    _clients.add(socket)
    await socket.send_json(p.status("idle"))
    try:
        while True:
            data = await socket.receive_json()
            kind = data.get("type")
            if kind == p.C_PING:
                await socket.send_json({"type": p.S_PONG})
            elif kind == p.C_USER_TEXT:
                text = (data.get("text") or "").strip()
                if text:
                    # Typed text: the HUD already shows the user line, so no
                    # transcript echo. Don't speak typed input by default.
                    await process_turn(socket.send_json, text)
    except WebSocketDisconnect:
        pass
    finally:
        _clients.discard(socket)
