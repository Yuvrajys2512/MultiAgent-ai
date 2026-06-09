"""WebSocket event protocol shared between the Python brain and the HUD.

Keep this in sync with `apps/hud/src/lib/ws.ts`.
"""

from __future__ import annotations

from typing import Any

# --- client -> server ---
C_USER_TEXT = "user_text"  # {type, text}
C_PING = "ping"

# --- server -> client ---
S_STATUS = "status"  # {type, status: idle|listening|thinking|speaking}
S_ROUTE = "route"  # {type, agent}  orchestrator picked this specialist
S_TOKEN = "token"  # {type, agent, text}  streamed chunk
S_MESSAGE = "message"  # {type, role, agent, text}  finished turn
S_TRANSCRIPT = "transcript"  # {type, role, text}  STT result (Phase 3)
S_TOOL = "tool"  # {type, agent, name, phase: call|result, summary}  agent acted
S_TELEMETRY = "telemetry"  # {type, cpu, mem, disk, gpu, vram}  live system %
S_ERROR = "error"  # {type, message}
S_PONG = "pong"


def status(value: str) -> dict[str, Any]:
    return {"type": S_STATUS, "status": value}


def route(agent: str) -> dict[str, Any]:
    return {"type": S_ROUTE, "agent": agent}


def token(agent: str, text: str) -> dict[str, Any]:
    return {"type": S_TOKEN, "agent": agent, "text": text}


def message(agent: str, text: str, role: str = "agent") -> dict[str, Any]:
    return {"type": S_MESSAGE, "role": role, "agent": agent, "text": text}


def transcript(text: str, role: str = "user") -> dict[str, Any]:
    return {"type": S_TRANSCRIPT, "role": role, "text": text}


def tool(agent: str, name: str, phase: str, summary: str = "") -> dict[str, Any]:
    """An agent invoked a tool. phase='call' (about to run) or 'result' (done)."""
    return {"type": S_TOOL, "agent": agent, "name": name, "phase": phase, "summary": summary}


def telemetry(data: dict[str, Any]) -> dict[str, Any]:
    """Live system metrics (percentages); keys absent when a probe is unavailable."""
    return {"type": S_TELEMETRY, **data}


def error(msg: str) -> dict[str, Any]:
    return {"type": S_ERROR, "message": msg}
