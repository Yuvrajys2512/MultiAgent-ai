# Multi-Agent AI Core — "J.A.R.V.I.S."

A voice-activated, visually-stunning command center with multiple specialized
agentic AIs (JARVIS, FRIDAY, EDITH, ULTRON, KAREN). An orchestrator routes your
spoken commands to the right specialist, each with its own persona, voice, and
color. Built to run **fully local and 100% free** — no paid APIs, no accounts.

## The stack (all free / open-source)

| Layer | Tech |
|---|---|
| Desktop shell | Tauri 2 (Rust) |
| HUD | Next.js 16 · React 19 · React Three Fiber · Bloom · Framer Motion · Tailwind v4 |
| Wake word | openWakeWord ("Jarvis") |
| Voice activity | silero-vad |
| Speech → text | faster-whisper (GPU) |
| Text → speech | Piper (a voice per agent) |
| Brain | Ollama (local LLM, swappable) |
| Backend | Python 3.12 · FastAPI · WebSocket |
| Memory | ChromaDB (local) |

## Repo layout

```
apps/hud/        Next.js HUD — the visual layer (DONE)
backend/         Python brain + voice pipeline (next)
src-tauri/       Tauri desktop shell (later)
```

## Run the HUD (works today)

```bash
cd apps/hud
npm run dev
# open http://localhost:3000 → click "INITIALIZE INTERFACE"
```

Click an agent in the left dock to recolor the whole reactor. The orb reacts to
your microphone in real time. The text box drives the HUD state machine with an
offline stub until the brain is wired in (Phase 4).

## Roadmap

- [x] **Phase 1+3 — Visual HUD**: audio-reactive 3D reactor, boot sequence, agent dock, telemetry, captions, state choreography.
- [ ] **Phase 2 — Python backend**: FastAPI + WebSocket protocol to the HUD.
- [ ] **Phase 3 — Local voice**: openWakeWord → silero-vad → faster-whisper → Piper.
- [ ] **Phase 4 — Agents**: orchestrator router + specialists on Ollama.
- [ ] **Phase 5 — System tools**: shell / files / apps / web, with guardrails.
- [ ] **Phase 6 — Tauri shell** + packaging to `.exe`.
- [ ] **Phase 7 — Memory + personas + polish**.

## Prerequisites for later phases

```powershell
winget install Rustlang.Rustup                      # Tauri (Phase 6)
winget install Microsoft.VisualStudio.2022.BuildTools  # + "Desktop development with C++"
winget install Python.Python.3.12                   # backend venv (3.14 is too new for the ML stack)
# Ollama: download from https://ollama.com  → then: ollama pull qwen2.5
```
