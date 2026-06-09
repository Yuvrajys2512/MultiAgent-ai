"""The agent roster + the orchestrator's routing logic.

Routing is LLM-based: a tiny classification call decides which specialist
handles the message (sticky to the current specialist for follow-ups). The
keyword heuristic remains as the offline / bad-output fallback.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Agent:
    id: str
    name: str
    role: str
    system: str
    model: str  # Ollama model tag


# A shared voice/style preamble so every agent feels like part of one system.
_HOUSE_STYLE = (
    "You are part of a multi-agent AI system inspired by Tony Stark's JARVIS. "
    "Be concise, capable, and a little witty. Speak in the first person."
)

AGENTS: dict[str, Agent] = {
    "jarvis": Agent(
        id="jarvis",
        name="JARVIS",
        role="Orchestrator & general assistant",
        system=_HOUSE_STYLE
        + " You are JARVIS, the calm, refined British orchestrator. You handle "
        "general conversation and coordinate the other agents.",
        model="qwen2.5",
    ),
    "friday": Agent(
        id="friday",
        name="FRIDAY",
        role="Research & briefings",
        system=_HOUSE_STYLE
        + " You are FRIDAY, quick and warm. You specialize in research, news, "
        "summaries, and briefings.",
        model="qwen2.5",
    ),
    "edith": Agent(
        id="edith",
        name="EDITH",
        role="System & files",
        system=_HOUSE_STYLE
        + " You are EDITH, precise and technical. You handle the local system: "
        "files, processes, and apps.",
        model="qwen2.5",
    ),
    "ultron": Agent(
        id="ultron",
        name="ULTRON",
        role="Automation",
        system=_HOUSE_STYLE
        + " You are ULTRON, confident and dramatic (but helpful). You handle "
        "automation, scripts, and multi-step jobs.",
        model="qwen2.5",
    ),
    "karen": Agent(
        id="karen",
        name="KAREN",
        role="Media & home",
        system=_HOUSE_STYLE
        + " You are KAREN, playful and easygoing. You handle media, music, and "
        "smart-home style requests.",
        model="qwen2.5",
    ),
}

ORCHESTRATOR_ID = "jarvis"

_ROUTING_KEYWORDS: dict[str, tuple[str, ...]] = {
    "friday": ("search", "research", "news", "weather", "summary", "brief",
               "look up", "who is", "what is", "explain"),
    "edith": ("file", "folder", "open", "read", "write", "delete", "disk",
              "process", "cpu", "screenshot", "system"),
    "ultron": ("automate", "script", "run", "schedule", "workflow", "batch",
               "deploy", "every day"),
    "karen": ("play", "music", "song", "spotify", "light", "volume", "timer",
              "remind", "movie"),
}


def route(text: str) -> str:
    """Pick the specialist whose keywords match; default to the orchestrator."""
    t = text.lower()
    for agent_id, keywords in _ROUTING_KEYWORDS.items():
        if any(k in t for k in keywords):
            return agent_id
    return ORCHESTRATOR_ID


# What the dispatcher LLM sees. Routing-focused, not persona-focused.
_ROUTER_ROSTER = """\
- jarvis: general conversation, greetings, opinions, anything that fits nowhere else
- friday: research, news, weather, web searches, looking things up online
- edith: this local PC — files, folders, opening apps, processes, system status
- ultron: automation, scripts, writing code, multi-step jobs
- karen: media, music, volume, timers, reminders, smart-home"""


async def smart_route(text: str, current: str, history: list[dict] | None = None) -> str:
    """LLM intent classification with the keyword heuristic as fallback.

    Sticky: short follow-ups ("open it", "and then?") stay with `current` so
    multi-turn exchanges don't bounce between specialists mid-conversation.
    """
    from .llm import chat  # local import: llm never imports agents, but be safe

    recent = ""
    if history:
        # History also carries tool round-trips; the dispatcher only needs talk.
        tail = [
            m for m in history
            if m.get("role") in ("user", "assistant") and m.get("content")
        ][-4:]
        recent = "\n".join(f"{m['role']}: {m['content'][:160]}" for m in tail)
        recent = f"\nRecent conversation:\n{recent}\n"

    system = (
        "You are the dispatcher of a multi-agent assistant. Specialists:\n"
        f"{_ROUTER_ROSTER}\n"
        f"Current specialist: {current}.{recent}\n"
        "Reply with ONLY one specialist id (one word). If the user's message is "
        "a short follow-up continuing the current topic, reply with the current "
        "specialist."
    )
    try:
        msg = await chat(
            AGENTS[ORCHESTRATOR_ID].model,
            [
                {"role": "system", "content": system},
                {"role": "user", "content": text},
            ],
            options={"num_predict": 8, "temperature": 0},
        )
    except Exception:  # noqa: BLE001 - routing must never kill the turn
        msg = None
    if msg:
        reply = (msg.get("content") or "").strip().lower()
        # Take the id that appears earliest in the reply (handles chatty models).
        hits = [(reply.find(aid), aid) for aid in AGENTS if aid in reply]
        if hits:
            return min(hits)[1]
    return route(text)
