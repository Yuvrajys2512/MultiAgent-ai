# J.A.R.V.I.S. — Multi-Agent AI Core
### Project Documentation & Architecture Reference

> **Owner:** Yuvraj Srivastava  
> **Last updated:** 2026-06-04  
> **Status:** Phase 1 + Phase 3 (visual HUD complete; voice pipeline partially wired)

---

## Table of Contents

1. [Vision & Goals](#1-vision--goals)
2. [Non-Goals & Constraints](#2-non-goals--constraints)
3. [System Architecture](#3-system-architecture)
4. [Tech Stack — Decisions & Rationale](#4-tech-stack--decisions--rationale)
5. [Directory Structure](#5-directory-structure)
6. [Data Flow](#6-data-flow)
7. [Component Reference](#7-component-reference)
   - [Frontend HUD](#71-frontend-hud-appshud)
   - [Python Backend / Brain](#72-python-backend--brain-backend)
   - [Voice Pipeline](#73-voice-pipeline-backendappvoice)
8. [Protocol Reference (WebSocket)](#8-protocol-reference-websocket)
9. [Agent Roster](#9-agent-roster)
10. [State Management](#10-state-management)
11. [Local-First Strategy](#11-local-first-strategy)
12. [Implementation Plan (Phases)](#12-implementation-plan-phases)
13. [Open Issues & Known Gaps](#13-open-issues--known-gaps)
14. [Development Commands](#14-development-commands)

---

## 1. Vision & Goals

Build a **voice-first, visually stunning, locally-running multi-agent AI command center** — the Iron Man J.A.R.V.I.S. experience, for real.

**Core goals:**
- You speak; JARVIS routes to the right specialized agent; you get an answer, a file, a launched app, or a search result.
- Five named agents with distinct personalities, roles, voices, and visual identities.
- Zero recurring cost. No paid APIs. Runs entirely on your machine (RTX 3050, Windows 11).
- The UI must look like something Tony Stark would actually use — not a chat bubble.

**What "done" looks like:**
- Wake word → voice captured → transcribed → routed → LLM responds (streaming) → spoken aloud with per-agent voice → caption + telemetry update in real time.
- System tools: open apps, read/write files, run shell commands, browse the web.
- Memory: agents remember context across sessions.
- Tauri desktop shell: runs as a transparent always-on-top overlay, not a browser tab.

---

## 2. Non-Goals & Constraints

| Constraint | Reason |
|-----------|--------|
| No paid LLM APIs (OpenAI, Anthropic, etc.) | 100% free requirement |
| No cloud services or accounts | Privacy + cost |
| No Docker | Adds complexity with no benefit on a single-dev Windows machine |
| No mobile support | This is a desktop command center |
| No multi-user support | Personal assistant; single-user architecture |
| macOS/Linux parity not required (yet) | Windows-first; Piper + SAPI are Windows-native |

---

## 3. System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        User                                     │
│           (voice via mic  OR  text via HUD panel)               │
└───────────────────┬──────────────────────────────┬─────────────┘
                    │ voice                         │ text
                    ▼                               ▼
┌───────────────────────────────┐   ┌──────────────────────────────┐
│   Voice Pipeline (Python)     │   │   HUD (Next.js / Browser)    │
│                               │   │                              │
│  openWakeWord → sounddevice   │   │  ReactorOrb (WebGL / R3F)    │
│  → faster-whisper (STT)       │   │  AgentDock, Captions         │
│  → submit to brain            │   │  Telemetry, TopBar, Boot     │
└──────────────┬────────────────┘   └──────────────┬───────────────┘
               │                                   │
               │          WebSocket (JSON)          │
               └─────────────────┬─────────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  Python Brain (FastAPI)  │
                    │                         │
                    │  Agent Router           │
                    │  → LLM (Ollama local)   │
                    │  → Tool calls (Phase 5) │
                    │  → Memory (Phase 7)     │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │   Piper TTS (local)      │
                    │   per-agent voice        │
                    └─────────────────────────┘
```

**Key architectural decisions:**

1. **Frontend ↔ Backend via WebSocket** — not REST. LLM responses are streamed token-by-token. A request-response model would mean waiting for the entire answer before showing anything. WebSocket lets the HUD update in real time as the brain generates.

2. **Backend is the single source of truth** — the HUD is a display and input layer. All agent logic, routing, LLM calls, and tool execution live in Python. The browser never calls Ollama directly. This keeps the HUD simple and makes it easy to add a CLI or Tauri shell later without rewriting logic.

3. **Voice pipeline is a sidecar thread, not a FastAPI route** — wake word detection is a tight loop (audio chunk → model inference → decision). Plugging this into FastAPI's async event loop would block it. Instead, `VoiceEngine` runs on a daemon `threading.Thread` and pushes transcripts into the same queue that WebSocket text messages use. Same processing path, different input source.

4. **Per-agent personalities live in the backend** — system prompts, voice settings, routing keywords are all in `agents.py` and `tts.py`. The HUD only knows agent IDs, colors, and names. If you add an agent, you change the backend; the frontend just renders whatever it receives.

5. **Tauri is deferred to Phase 6** — building Tauri first would mean fighting the desktop shell while the core isn't working. The HUD runs fine in a browser during development; Tauri is a packaging step, not an architectural dependency.

---

## 4. Tech Stack — Decisions & Rationale

### Frontend

| Technology | Why |
|-----------|-----|
| **Next.js 16 + React 19** | App router, server components (not used heavily here), good TypeScript defaults. Overkill for a single-page HUD but gives fast refresh and a proper build pipeline. |
| **React Three Fiber (R3F)** | Declarative Three.js in React. The reactor orb, wires, and particles are all Three.js objects but written as JSX. Easier to compose and animate than imperative Three.js. |
| **@react-three/postprocessing** | Gives us Bloom (the glow effect) as a React component wrapping Three.js EffectComposer. Bloom is non-negotiable — it's what makes the reactor feel alive. |
| **Zustand** | Minimal state manager. No boilerplate, no context providers, no reducers. The whole HUD state fits in one store (status, captions, active agent, mic/connection flags). Redux would be overkill. |
| **Tailwind CSS v4** | Utility-first. The HUD layout doesn't need a component library — every panel is custom. v4's PostCSS approach removes the `tailwind.config.js` step. |
| **Framer Motion** | Boot sequence animations, panel transitions. Declarative spring/tween animations without writing CSS keyframes. |

### Backend

| Technology | Why |
|-----------|-----|
| **FastAPI** | Async Python, WebSocket support built-in, auto-generates OpenAPI docs (useful for debugging). Better than Flask for WebSocket-heavy workloads. |
| **Ollama** | Local LLM runtime. Manages model download, GPU/CPU scheduling, quantization. We don't call CUDA directly. Just HTTP to `localhost:11434`. |
| **qwen2.5 (default model)** | Good balance of speed and capability for a 3050's VRAM. Swappable — the model name is resolved at startup. |
| **faster-whisper** | CTranslate2-based Whisper. 4-8x faster than OpenAI's whisper on CPU; GPU inference with float16 on RTX 3050. The `base.en` model (80M params) gives real-time transcription with acceptable accuracy. |
| **openWakeWord** | ONNX-based wake word. Runs on CPU continuously. Low false-positive rate on "hey jarvis". No Picovoice account/key needed. |
| **Piper TTS** | Neural TTS, runs locally as a standalone binary. Per-agent voices are distinct `.onnx` models. Quality is close to commercial TTS. Pyttsx3 (Windows SAPI) is the fallback if Piper isn't set up. |
| **ChromaDB** (planned, Phase 7) | Local vector store. No server to spin up (`chromadb` runs in-process). For conversation memory and agent knowledge. |

### Desktop Shell (planned)

| Technology | Why |
|-----------|-----|
| **Tauri 2** | Embeds the Next.js HUD as a WebView in a native window. Gives us: transparent/borderless window, always-on-top, system tray icon, global hotkey registration, native file system access. Electron would also work but Tauri's Rust core is lighter and has better Windows transparency support. |

---

## 5. Directory Structure

```
Multi_agent_ai/
│
├── apps/
│   └── hud/                        # Next.js 16 HUD application
│       ├── src/
│       │   ├── app/
│       │   │   ├── layout.tsx       # Root layout — fonts (Orbitron, Geist Mono), metadata
│       │   │   ├── page.tsx         # Single page → renders <Hud />
│       │   │   └── globals.css      # Global: grid overlay, scanlines, vignette, animations
│       │   ├── components/
│       │   │   ├── hud/
│       │   │   │   ├── Hud.tsx      # Orchestrator: mic init, WS connect, layout composition
│       │   │   │   ├── BootSequence.tsx   # Animated boot screen + init button
│       │   │   │   ├── AgentDock.tsx      # Left sidebar: 5 agent buttons
│       │   │   │   ├── Captions.tsx       # Bottom: chat log + text input
│       │   │   │   ├── TopBar.tsx         # Active agent, status, clock, indicators
│       │   │   │   └── Telemetry.tsx      # Right: metric bars + audio spectrum
│       │   │   └── reactor/
│       │   │       ├── Reactor.tsx        # Three.js canvas + Bloom EffectComposer
│       │   │       ├── ReactorOrb.tsx     # Core orb: noise-displaced icosahedron + shaders
│       │   │       ├── WireShell.tsx      # Two rotating wireframe shells (containment field)
│       │   │       ├── ParticleField.tsx  # ~500 particles, audio-reactive scale
│       │   │       └── glsl.ts            # Shared GLSL: Ashima simplex noise, shaders
│       │   └── lib/
│       │       ├── agents.ts        # Agent definitions: id, name, role, color, RGB
│       │       ├── store.ts         # Zustand store: all HUD state + actions
│       │       ├── ws.ts            # WebSocket client: connect, send, event dispatch
│       │       └── audio/
│       │           └── useMicAnalyser.ts  # Hook: Web Audio API mic capture + RMS level
│       ├── package.json
│       ├── tsconfig.json
│       ├── next.config.ts
│       └── postcss.config.mjs
│
├── backend/                         # Python 3.12 FastAPI brain
│   ├── app/
│   │   ├── server.py                # FastAPI app, /ws endpoint, process_turn()
│   │   ├── protocol.py              # WebSocket event schema (shared contract)
│   │   ├── agents.py                # Agent roster: prompts, roles, routing keywords
│   │   ├── llm.py                   # Ollama client: availability check + stream_chat()
│   │   └── voice/
│   │       ├── engine.py            # VoiceEngine thread: wake → record → STT → submit
│   │       ├── stt.py               # faster-whisper wrapper (CUDA float16 / CPU int8)
│   │       ├── tts.py               # Piper binary wrapper + pyttsx3 fallback
│   │       └── state.py             # Shared threading.Event: speaking flag
│   ├── models/
│   │   └── piper/                   # Voice model files (.onnx + .onnx.json per agent)
│   ├── piper/                       # Piper standalone binary + espeak-ng data
│   ├── scripts/
│   │   ├── setup_piper.py           # Downloads Piper binary + voice models
│   │   ├── smoketest.py             # WS smoke test: send query, print events
│   │   └── voice_check.py           # Probe audio stack (sounddevice, STT, TTS, wake word)
│   ├── requirements.txt             # Core deps: fastapi, uvicorn, httpx, websockets
│   ├── requirements-voice.txt       # Voice deps: faster-whisper, openwakeword, sounddevice
│   └── run.py                       # Dev entrypoint: uvicorn with reload
│
├── .gitignore
├── PROJECT.md                       # This file
└── README.md
```

---

## 6. Data Flow

### Voice Input Path

```
Mic (sounddevice) 
  → openWakeWord chunk inference (continuous)
    → wake score >= 0.3: start recording
      → energy endpointing (0.8s silence = end of utterance)
        → faster-whisper transcription
          → transcript string pushed to process_turn()
            → same path as text input below
```

### Text Input Path (HUD caption panel)

```
User types in Captions.tsx input
  → sendUserText(text) in ws.ts
    → WebSocket frame: { type: "user_text", text }
      → server.py receives
        → process_turn(ws, text)
          → agents.py: route(text) → pick agent by keyword
            → llm.py: stream_chat(model, system_prompt, user_text)
              → for each token:
                  → WS frame: { type: "token", text, agent }
                  → HUD appends token to active caption
              → on stream end:
                  → WS frame: { type: "message", text: full, agent }
                  → WS frame: { type: "status", value: "idle" }
                  → tts.py: speak(full_response, agent_id) [non-blocking]
```

### HUD State Update Path

```
ws.ts receives event
  → switch on event.type:
      "status"     → store.setStatus(value)           → TopBar re-renders
      "route"      → store.setActiveAgent(agent_id)   → AgentDock + Telemetry recolor
      "token"      → store.appendToken(text)           → Captions streams new text
      "message"    → store.finalizeMessage()           → Captions shows full line
      "transcript" → store.addCaption(user, text)      → Captions shows what was heard
      "error"      → store.addCaption(system, msg)     → Captions shows error
```

---

## 7. Component Reference

### 7.1 Frontend HUD (`apps/hud`)

#### `Hud.tsx`
The top-level component. Responsibilities:
- Calls `useMicAnalyser()` to acquire microphone.
- Polls mic RMS level every 100ms; updates `store.status` between `STANDBY` and `LISTENING` based on amplitude threshold.
- Calls `connectWS()` on boot to establish the WebSocket connection.
- Composes the full layout: `<Reactor>` (center), `<AgentDock>` (left), `<Telemetry>` (right), `<TopBar>` (top), `<Captions>` (bottom).

#### `BootSequence.tsx`
- Shown before `store.booted` is true.
- Animated boot log lines using Framer Motion.
- "INITIALIZE INTERFACE" button sets `store.booted = true`, which unmounts this and mounts the HUD.

#### `AgentDock.tsx`
- Left panel. Renders one button per agent from the `AGENTS` array.
- Active agent highlighted using the agent's `color` (Tailwind class string).
- Clicking an agent sends a `{ type: "user_text", text: "switch to <agent>" }` message so the backend re-routes. (Or directly sets active agent — currently direct set.)

#### `Captions.tsx`
- Bottom panel. Shows a scrolling list of `store.captions` (array of `{ role, text }` objects).
- Text input sends `sendUserText(input)` on Enter.
- Auto-scrolls to bottom on new captions.

#### `TopBar.tsx`
- Shows: active agent name + codename, system status badge (color-coded), clock (updates every second), mic indicator (green if enabled), link indicator (green if WS connected).

#### `Telemetry.tsx`
- Right panel. Shows metric bars for NEURAL, MEMORY, VOICE, NETWORK, GPU.
- Values are animated fake data (random walk) — placeholder until real metrics exist.
- Audio spectrum: uses `analyserNode` FFT data to render frequency bars.
- Colors shift to match active agent's RGB.

#### `Reactor.tsx`
- `<Canvas>` wrapper with `<EffectComposer>` and `<Bloom>` for the glow effect.
- Renders: `<ReactorOrb>`, `<WireShell>`, `<ParticleField>`.

#### `ReactorOrb.tsx`
- `IcosahedronGeometry` (radius 1.5, detail 6) with a custom shader material.
- Vertex shader: displaces vertices using 3D simplex noise (Ashima implementation). Displacement amplitude driven by `audioLevel` (mic RMS), so the orb "breathes" when you speak.
- Fragment shader: fresnel glow (brighter at edges) + agent-color tint.
- Rotates slowly on Y axis.

#### `WireShell.tsx`
- Two `IcosahedronGeometry` wireframes at radius 1.8 and 2.1.
- Counter-rotating at slightly different speeds.
- Low-opacity, agent-colored — the "containment field" around the orb.

#### `ParticleField.tsx`
- `~500 Points` distributed in a sphere of radius 3.5.
- Scale and spread increase with `audioLevel` — particles push outward when speaking.

#### `glsl.ts`
- Exports `snoise3` (Ashima 3D simplex noise) as a GLSL string injected into shaders.
- Exports `vertexShader` and `fragmentShader` used by `ReactorOrb`.

---

### 7.2 Python Backend / Brain (`backend/`)

#### `server.py`
- FastAPI app with CORS wildcard (localhost dev).
- `lifespan`: starts `VoiceEngine` thread on startup unless `VOICE=0` env var set.
- `/ws` WebSocket endpoint:
  - Sends `{ type: "status", value: "idle" }` on connect.
  - Listens for incoming frames, dispatches on `type`.
  - `user_text` → `process_turn(ws, text, agent_id)`.
- `process_turn()`:
  1. Sends `{ type: "status", value: "processing" }`.
  2. Calls `route(text)` to pick agent.
  3. Sends `{ type: "route", agent: agent_id }`.
  4. Streams tokens from `stream_chat()`, sending each as `{ type: "token", text, agent }`.
  5. Sends final `{ type: "message", text: full, agent }`.
  6. Sends `{ type: "status", value: "idle" }`.
  7. Fires TTS in background thread.

#### `protocol.py`
Single source of truth for the WebSocket message contract. All events are typed dicts. Importing this in both server and (future) tests ensures schema consistency.

#### `agents.py`
- `AGENTS` dict: maps agent ID → `{ name, codename, model, system_prompt, keywords, color }`.
- `route(text: str) -> str`: lowercase keyword scan, returns agent ID. Falls back to `"jarvis"`.
- System prompts are the personality layer — each agent has 2-3 sentences defining its voice and constraints.

#### `llm.py`
- `ollama_available()`: GET `http://127.0.0.1:11434/api/tags` with 1s timeout. Boolean.
- `resolve_model(name)`: checks installed models, returns best match (e.g. `"qwen2.5"` → `"qwen2.5:7b"`).
- `stream_chat(model, system, user)`: async generator. Streams from Ollama `/api/chat` with `stream: true`. If Ollama unavailable, yields a canned response (offline mode).

---

### 7.3 Voice Pipeline (`backend/app/voice/`)

#### `engine.py` — `VoiceEngine`
Single `threading.Thread` (daemon). Owns the entire voice lifecycle:
1. Load Whisper model (blocks for a few seconds on first run).
2. Initialize openWakeWord (`hey_jarvis` model).
3. Open audio input stream (sounddevice, 16kHz, mono).
4. Loop:
   - Feed 80ms chunks to openWakeWord.
   - On wake score ≥ 0.3: start accumulating audio.
   - Stop accumulating after 0.8s below energy threshold.
   - Transcribe with faster-whisper.
   - Push transcript to `submit_callback` (which calls `process_turn`).
5. While TTS is playing (`state.speaking` is set), mute capture to avoid self-echo.

#### `stt.py`
- `WhisperSTT`: wraps `faster_whisper.WhisperModel`.
- Constructor tries `device="cuda"` + `compute_type="float16"` first; falls back to `device="cpu"` + `compute_type="int8"`.
- `transcribe(audio_np: np.ndarray) -> str`: returns concatenated segment text.

#### `tts.py`
- `AgentTTS`: wraps Piper binary subprocess.
- `speak(text, agent_id)`: writes text to stdin, reads WAV from stdout, plays via sounddevice.
- Per-agent settings dict: model path, length_scale (speed), speaker (if multi-speaker model).
- Falls back to `pyttsx3.Engine` if Piper binary missing.
- Runs in `ThreadPoolExecutor(max_workers=1)` — non-blocking from caller's perspective.

#### `state.py`
- `speaking`: `threading.Event`. Set by TTS before playback, cleared after. VoiceEngine checks this to mute capture.

---

## 8. Protocol Reference (WebSocket)

All messages are JSON objects with a `type` field.

### Client → Server

| Type | Fields | Description |
|------|--------|-------------|
| `user_text` | `text: str`, `agent?: str` | User typed a command. Optional agent override. |
| `ping` | — | Keepalive. |

### Server → Client

| Type | Fields | Description |
|------|--------|-------------|
| `status` | `value: str` | System status: `"idle"`, `"processing"`, `"speaking"`, `"listening"` |
| `route` | `agent: str` | Which agent was selected for this turn. |
| `token` | `text: str`, `agent: str` | One streaming token from the LLM. |
| `message` | `text: str`, `agent: str` | Full completed response (after all tokens). |
| `transcript` | `text: str` | What the STT heard (voice input). |
| `error` | `message: str` | Something went wrong. |
| `pong` | — | Response to ping. |

---

## 9. Agent Roster

| ID | Name | Codename | Role | Color | Voice Model |
|----|------|----------|------|-------|-------------|
| `jarvis` | J.A.R.V.I.S. | JARVIS | Orchestrator / General | Cyan `#00d9ff` | en_GB-alan-medium |
| `friday` | F.R.I.D.A.Y. | FRIDAY | Research & Web | Magenta `#ff00ff` | en_US-amy-medium |
| `edith` | E.D.I.T.H. | EDITH | Files & System | Orange `#ff6b00` | en_US-ryan-medium |
| `ultron` | U.L.T.R.O.N. | ULTRON | Automation & Code | Red `#ff0000` | en_US-ryan-medium |
| `karen` | K.A.R.E.N. | KAREN | Media & Home | Green `#00ff88` | en_US-amy-medium |

**Routing logic (current):** keyword scan in `agents.py`. Words like `"file"`, `"folder"`, `"open"` → EDITH; `"automate"`, `"script"`, `"code"` → ULTRON; `"music"`, `"play"`, `"movie"` → KAREN; `"search"`, `"find"`, `"what is"` → FRIDAY; default → JARVIS.

**Planned (Phase 4):** LLM-based orchestration where JARVIS itself decides routing based on intent, not keywords.

---

## 10. State Management

Zustand store (`lib/store.ts`):

```typescript
interface HudStore {
  booted: boolean           // Has user clicked "Initialize"?
  status: SystemStatus      // BOOTING | STANDBY | LISTENING | PROCESSING | RESPONDING
  activeAgent: AgentId      // Currently active agent ID
  micEnabled: boolean       // Has mic permission been granted?
  connected: boolean        // Is WebSocket connected to backend?
  captions: Caption[]       // Chat history: { role: "user"|"agent"|"system", text, agent? }
  streamId: string | null   // ID of currently-streaming caption (for token appending)
}
```

All state updates come from two places:
1. `ws.ts` event handlers (server-driven updates)
2. `Hud.tsx` mic polling loop (mic amplitude → status)

The HUD never modifies state based on user actions directly — it sends a WS message and waits for the server to send back state updates. This keeps the UI dumb and the server authoritative.

---

## 11. Local-First Strategy

Every component has a degraded fallback:

| Component | Primary | Fallback |
|-----------|---------|----------|
| LLM | Ollama (qwen2.5 local) | Canned mock responses |
| STT | faster-whisper CUDA | faster-whisper CPU (int8) |
| TTS | Piper neural | pyttsx3 (Windows SAPI) |
| Wake word | openWakeWord ONNX | Disabled (text input only) |
| Backend | FastAPI server | HUD still renders; text input queues |

The system degrades gracefully: if Ollama isn't running, you still get mock responses. If voice isn't set up, you still get text input. The HUD always renders.

---

## 12. Implementation Plan (Phases)

### Phase 1 — Visual HUD ✅ COMPLETE
**Goal:** Build the Iron Man HUD — visually complete, audio-reactive, agent-switchable.

- [x] Next.js project + Tailwind v4 + R3F setup
- [x] Boot sequence animation
- [x] Reactor orb with simplex noise shader + audio reactivity
- [x] Wire shell (rotating wireframes)
- [x] Particle field (audio-reactive spread)
- [x] Bloom post-processing
- [x] AgentDock (5 agents, color-coded)
- [x] TopBar (status, clock, indicators)
- [x] Captions panel (chat log + text input)
- [x] Telemetry panel (metric bars + audio spectrum)
- [x] Zustand store wiring
- [x] Mic capture hook (`useMicAnalyser`)

---

### Phase 2 — Brain-to-HUD Integration ✅ MOSTLY COMPLETE
**Goal:** HUD talks to backend; backend streams LLM responses back in real time.

- [x] FastAPI WebSocket server (`/ws`)
- [x] Protocol schema (`protocol.py`)
- [x] `ws.ts` client (connect, send, event dispatch)
- [x] `process_turn()` pipeline (route → LLM → stream tokens → TTS)
- [x] Agent routing (keyword-based)
- [x] Ollama integration with offline fallback
- [ ] **End-to-end smoke test passing** — verify the full pipeline: type in HUD → token stream → caption updates → idle status
- [ ] **Error handling in WS client** — reconnect with backoff, surface errors in Captions

---

### Phase 3 — Local Voice Pipeline ✅ MOSTLY COMPLETE
**Goal:** Wake word → STT → brain → TTS → spoken response.

- [x] `VoiceEngine` thread structure
- [x] openWakeWord integration (hey_jarvis)
- [x] faster-whisper STT (CUDA + CPU fallback)
- [x] Piper TTS per-agent voices + pyttsx3 fallback
- [x] `state.speaking` to mute capture during playback
- [x] Setup script (`setup_piper.py`)
- [x] Voice probe script (`voice_check.py`)
- [ ] **Wire VoiceEngine into server lifespan** — confirm transcript submissions reach `process_turn()`
- [ ] **Transcript events sent to HUD** — WS `transcript` event so captions show what was heard
- [ ] **`status: listening` sent during capture** — HUD shows LISTENING state while recording
- [ ] **End-to-end voice test** — say "hey jarvis what time is it" → caption updates → TTS plays

---

### Phase 4 — Agent Intelligence & Orchestration
**Goal:** Agents have real personalities, memory of conversation, and JARVIS orchestrates routing intelligently.

- [ ] **Conversation history** — each WebSocket session maintains a message history passed to LLM
- [ ] **LLM-based routing** — JARVIS reads the user's message and decides which agent handles it (replace keyword heuristic)
- [ ] **Persona tuning** — test and refine system prompts so each agent genuinely sounds different
- [ ] **Agent handoff messaging** — JARVIS says "Routing to EDITH" before handoff; EDITH replies in her voice
- [ ] **Context passing on handoff** — when routing to a sub-agent, pass conversation summary so it has context
- [ ] **Multi-turn conversation** — agents can ask follow-up questions and remember within a session

---

### Phase 5 — System Tools
**Goal:** Agents can actually DO things: open files, run commands, browse the web.

- [ ] **Tool framework** — define a `Tool` interface in `agents.py`; `process_turn` collects tool calls from LLM output and executes them
- [ ] **Shell tool** — run arbitrary PowerShell commands (with user confirmation for destructive ops)
- [ ] **File tool** — read file, write file, list directory, search by name/content
- [ ] **App launcher tool** — open applications by name (map common names to exe paths)
- [ ] **Web tool** — DuckDuckGo search (scrape results); optionally Playwright for full page fetch
- [ ] **Safety layer** — whitelist/blacklist for shell commands; confirmation prompts for writes/deletes
- [ ] **Tool result streaming** — tool output shown in Captions as it arrives, not just on completion
- [ ] **HUD tool indicators** — Telemetry panel shows which tool is active

---

### Phase 6 — Tauri Desktop Shell
**Goal:** JARVIS runs as a native Windows overlay, not a browser tab.

- [ ] **Tauri 2 project setup** — `cargo tauri init` in project root, configure to load `localhost:3000`
- [ ] **Transparent borderless window** — `decorations: false`, `transparent: true` in `tauri.conf.json`
- [ ] **Always-on-top mode** — `always_on_top: true`; toggle with system tray menu
- [ ] **Global hotkey** — register a global shortcut (e.g. `Ctrl+Shift+J`) to show/hide the HUD
- [ ] **System tray** — tray icon with menu: Show/Hide, Mute, Quit
- [ ] **Window drag** — custom drag region on TopBar (since no native title bar)
- [ ] **Startup on login** — optional; register in Windows startup
- [ ] **Backend auto-start** — Tauri sidecar: bundle `run.py` or compile backend; start it as a child process
- [ ] **Build pipeline** — `tauri build` produces an `.msi` installer

---

### Phase 7 — Memory, Persistence & Polish
**Goal:** Agents remember across sessions; the system feels complete and robust.

- [ ] **ChromaDB integration** — local vector store for conversation memory
- [ ] **Session summaries** — at end of session, summarize conversation → store embedding in ChromaDB
- [ ] **Memory retrieval** — on new session, embed user query → retrieve top-k relevant past conversations → inject as context
- [ ] **Per-agent memory** — each agent maintains its own ChromaDB collection
- [ ] **User profile** — store user preferences, frequently used commands, names of important files/apps
- [ ] **Telemetry real data** — replace fake metric bars with actual CPU %, VRAM usage, mic level, WS latency
- [ ] **Animated agent transitions** — smooth color + orb morph when switching agents
- [ ] **Settings panel** — in-HUD: toggle voice, change model, adjust TTS speed per agent
- [ ] **Onboarding flow** — first-run: check Ollama, check mic, download voice models, verify setup

---

## 13. Open Issues & Known Gaps

| # | Issue | Severity | Phase |
|---|-------|----------|-------|
| 1 | Voice engine not confirmed wired into server lifespan end-to-end | High | 3 |
| 2 | `transcript` WebSocket events not sent from voice pipeline | High | 3 |
| 3 | `status: listening` not sent during voice capture window | Medium | 3 |
| 4 | WS client has no reconnect-with-backoff logic | Medium | 2 |
| 5 | AgentDock agent-switch doesn't notify backend (only sets local state) | Medium | 4 |
| 6 | Conversation history not maintained across turns (each turn is context-free) | High | 4 |
| 7 | Keyword routing is brittle — ambiguous queries misroute | Medium | 4 |
| 8 | No tool execution framework — agents can describe actions but not do them | High | 5 |
| 9 | Fake telemetry data — bars are random walk, not real system metrics | Low | 7 |
| 10 | Piper voice models need `setup_piper.py` run manually; not automated on startup | Low | 3 |
| 11 | GPU compute_type hardcoded to float16 — may fail on non-3050 GPUs | Low | 3 |

---

## 14. Development Commands

### Start HUD (browser, localhost:3000)
```powershell
cd apps/hud
npm install
npm run dev
```

### Start Backend (localhost:8000)
```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -U pip -r requirements.txt
.venv\Scripts\python run.py
```

### Install Voice Dependencies
```powershell
cd backend
.venv\Scripts\python -m pip install -r requirements-voice.txt
.venv\Scripts\python scripts\setup_piper.py
```

### Check Voice Stack
```powershell
cd backend
.venv\Scripts\python scripts\voice_check.py
```

### WebSocket Smoke Test
```powershell
cd backend
.venv\Scripts\python scripts\smoketest.py
```

### Disable Voice (backend only, for faster startup)
```powershell
$env:VOICE = "0"; .venv\Scripts\python run.py
```

### Pull Ollama Model
```powershell
ollama pull qwen2.5
```
