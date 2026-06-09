# Backend — the brain

FastAPI + WebSocket server that the HUD talks to. Routes your commands through
the orchestrator to a specialist agent and streams the reply back.

## Setup (Python 3.11, already on this machine)

```powershell
cd backend
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -U pip -r requirements.txt
```

### Voice engine (optional, for TTS/STT)

The Piper TTS engine + neural voices are not committed (large binaries). Fetch
them with:

```powershell
.venv\Scripts\python scripts\setup_piper.py
```

## Run

```powershell
.venv\Scripts\python run.py
# WebSocket:  ws://127.0.0.1:8000/ws
# Health:     http://127.0.0.1:8000/health
```

Works immediately in **offline mode** (canned replies). To enable real
reasoning, install [Ollama](https://ollama.com) and pull a model:

```powershell
ollama pull qwen2.5
```

The server auto-detects Ollama at `http://127.0.0.1:11434` and switches over —
no code change, no restart needed.

## WebSocket protocol

Client → server: `{type:"user_text", text}` · `{type:"ping"}`
Server → client: `status` · `route` · `token` · `message` · `transcript` · `error` · `pong`

See `app/protocol.py` (kept in sync with `apps/hud/src/lib/ws.ts`).
