"""Quick WebSocket smoke test for the brain.

    .venv\\Scripts\\python scripts\\smoketest.py
"""

import asyncio
import json

import websockets


async def main() -> None:
    uri = "ws://127.0.0.1:8000/ws"
    async with websockets.connect(uri) as ws:
        print("<<", await ws.recv())  # initial status
        await ws.send(
            json.dumps({"type": "user_text", "text": "search the news for me"})
        )
        while True:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=90)
            except asyncio.TimeoutError:
                print("-- timeout --")
                break
            print("<<", raw)
            data = json.loads(raw)
            if data.get("type") == "status" and data.get("status") == "idle":
                break


if __name__ == "__main__":
    asyncio.run(main())
