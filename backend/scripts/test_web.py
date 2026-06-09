"""End-to-end: knowledge questions that should trigger web tools.

Run: .venv\\Scripts\\python scripts\\test_web.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.server import Session, process_turn  # noqa: E402

PROMPTS = [
    "search the web for the latest news about NASA",
    "what year did the first Iron Man movie come out?",
]


async def main():
    session = Session()
    for prompt in PROMPTS:
        print(f"\n{'='*70}\nUSER: {prompt}\n{'-'*70}")
        events: list[dict] = []

        async def send(ev, _e=events):
            _e.append(ev)
            if ev.get("type") == "route":
                print(f"  routed -> {ev['agent']}")
            elif ev.get("type") == "tool":
                print(f"  [tool] {ev['name']} ({ev['phase']}): {ev.get('summary')}")
            elif ev.get("type") == "error":
                print(f"  ERROR: {ev['message']}")

        await process_turn(send, prompt, session, speak=False)
        final = next((e["text"] for e in reversed(events) if e.get("type") == "message"), "")
        used = [e["name"] for e in events if e.get("type") == "tool" and e["phase"] == "call"]
        print(f"  REPLY: {final[:400]}")
        print(f"  (tools used: {used})")


if __name__ == "__main__":
    asyncio.run(main())
