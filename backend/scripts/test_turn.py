"""End-to-end: drive process_turn with the real LLM and watch tools fire.

Run: .venv\\Scripts\\python scripts\\test_turn.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.server import Session, process_turn  # noqa: E402

PROMPTS = [
    "how's my system doing? cpu and memory",
    "make a folder called jarvis_demo in my home directory and put a file note.txt in it that says hi",
    "what files are in the jarvis_demo folder?",
    "now delete the jarvis_demo folder",
]


async def main():
    session = Session()  # shared across prompts: later ones rely on memory
    for prompt in PROMPTS:
        print(f"\n{'='*70}\nUSER: {prompt}\n{'-'*70}")
        events: list[dict] = []

        async def send(ev, _events=events):
            _events.append(ev)
            t = ev.get("type")
            if t == "route":
                print(f"  routed -> {ev['agent']}")
            elif t == "tool":
                print(f"  [tool] {ev['name']} ({ev['phase']}): {ev.get('summary')}")
            elif t == "error":
                print(f"  ERROR: {ev['message']}")

        await process_turn(send, prompt, session, speak=False)
        final = next((e["text"] for e in reversed(events) if e.get("type") == "message"), "")
        tool_calls = [e for e in events if e.get("type") == "tool" and e["phase"] == "call"]
        print(f"  REPLY: {final}")
        print(f"  (tools used: {len(tool_calls)})")


if __name__ == "__main__":
    asyncio.run(main())
