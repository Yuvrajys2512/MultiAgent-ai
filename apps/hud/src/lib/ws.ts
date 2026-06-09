"use client";

// WebSocket client that bridges the HUD to the Python brain.
// Protocol mirrors backend/app/protocol.py.

import { type AgentId } from "./agents";
import { type Status, useHud } from "./store";

const DEFAULT_URL =
  process.env.NEXT_PUBLIC_WS_URL ?? "ws://127.0.0.1:8000/ws";

let socket: WebSocket | null = null;
let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

interface ServerEvent {
  type: string;
  status?: Status;
  agent?: AgentId;
  role?: "user" | "agent";
  text?: string;
  message?: string;
  name?: string; // tool name
  phase?: "call" | "result"; // tool lifecycle
  summary?: string; // short tool description
  // telemetry (live system %, any may be absent)
  cpu?: number;
  mem?: number;
  disk?: number;
  gpu?: number;
  vram?: number;
}

function handleEvent(msg: ServerEvent) {
  const s = useHud.getState();
  switch (msg.type) {
    case "status":
      if (msg.status) s.setStatus(msg.status);
      break;
    case "route":
      // The orchestrator picked a specialist — recolor the reactor to it and
      // open a fresh streaming caption.
      if (msg.agent) {
        s.setActiveAgent(msg.agent);
        s.beginStream(msg.agent);
      }
      break;
    case "token":
      if (msg.text) s.appendStream(msg.text);
      break;
    case "message":
      s.endStream(msg.text);
      break;
    case "transcript":
      if (msg.text) s.pushCaption({ role: msg.role ?? "user", text: msg.text });
      break;
    case "tool":
      // The agent took a real action — show it so you can watch JARVIS work.
      if (msg.phase === "call") {
        const label = msg.summary || msg.name?.replace(/_/g, " ") || "working";
        s.pushCaption({
          role: "agent",
          agent: msg.agent ?? s.activeAgent,
          text: `⚙ ${label}…`,
        });
      } else if (msg.phase === "result" && msg.summary) {
        s.pushCaption({
          role: "agent",
          agent: msg.agent ?? s.activeAgent,
          text: `→ ${msg.summary}`,
        });
      }
      break;
    case "telemetry":
      // Real machine metrics — the Telemetry panel stops faking it.
      s.setTelemetry({
        cpu: msg.cpu,
        mem: msg.mem,
        disk: msg.disk,
        gpu: msg.gpu,
        vram: msg.vram,
      });
      break;
    case "error":
      s.pushCaption({
        role: "agent",
        agent: s.activeAgent,
        text: `⚠ ${msg.message ?? "unknown error"}`,
      });
      break;
  }
}

export function connectWS(url: string = DEFAULT_URL) {
  if (
    socket &&
    (socket.readyState === WebSocket.OPEN ||
      socket.readyState === WebSocket.CONNECTING)
  ) {
    return;
  }
  try {
    socket = new WebSocket(url);
  } catch {
    scheduleReconnect(url);
    return;
  }

  socket.onopen = () => useHud.getState().setConnected(true);
  socket.onmessage = (ev) => {
    try {
      handleEvent(JSON.parse(ev.data));
    } catch {
      /* ignore malformed frames */
    }
  };
  socket.onclose = () => {
    useHud.getState().setConnected(false);
    scheduleReconnect(url);
  };
  socket.onerror = () => socket?.close();
}

function scheduleReconnect(url: string) {
  if (reconnectTimer) return;
  reconnectTimer = setTimeout(() => {
    reconnectTimer = null;
    connectWS(url);
  }, 2000);
}

/** Send a typed/spoken command to the brain. Returns false if not connected. */
export function sendUserText(text: string): boolean {
  if (socket && socket.readyState === WebSocket.OPEN) {
    socket.send(JSON.stringify({ type: "user_text", text }));
    return true;
  }
  return false;
}
