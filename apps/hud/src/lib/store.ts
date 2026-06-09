"use client";

import { create } from "zustand";
import { type AgentId, ORCHESTRATOR_ID } from "./agents";

export type Status = "booting" | "idle" | "listening" | "thinking" | "speaking";

export interface Caption {
  id: string;
  role: "user" | "agent";
  agent?: AgentId;
  text: string;
}

/** Live system metrics from the backend (percentages). */
export interface Telemetry {
  cpu?: number;
  mem?: number;
  disk?: number;
  gpu?: number;
  vram?: number;
}

interface HudState {
  booted: boolean;
  status: Status;
  activeAgent: AgentId;
  micEnabled: boolean;
  connected: boolean;
  captions: Caption[];
  streamId: string | null;
  telemetry: Telemetry | null;
  setBooted: (b: boolean) => void;
  setStatus: (s: Status) => void;
  setActiveAgent: (a: AgentId) => void;
  setMicEnabled: (b: boolean) => void;
  setConnected: (b: boolean) => void;
  pushCaption: (c: Omit<Caption, "id">) => void;
  beginStream: (agent: AgentId) => void;
  appendStream: (text: string) => void;
  endStream: (fullText?: string) => void;
  clearCaptions: () => void;
  setTelemetry: (t: Telemetry) => void;
}

export const useHud = create<HudState>((set) => ({
  booted: false,
  status: "booting",
  activeAgent: ORCHESTRATOR_ID,
  micEnabled: false,
  connected: false,
  streamId: null,
  telemetry: null,
  captions: [
    {
      id: "seed",
      role: "agent",
      agent: "jarvis",
      text: "Systems online. I am at your service.",
    },
  ],
  setBooted: (booted) => set({ booted }),
  setStatus: (status) => set({ status }),
  setActiveAgent: (activeAgent) => set({ activeAgent }),
  setMicEnabled: (micEnabled) => set({ micEnabled }),
  setConnected: (connected) => set({ connected }),
  pushCaption: (c) =>
    set((s) => ({
      captions: [...s.captions, { ...c, id: crypto.randomUUID() }].slice(-40),
    })),
  beginStream: (agent) =>
    set((s) => {
      const id = crypto.randomUUID();
      return {
        streamId: id,
        captions: [
          ...s.captions,
          { id, role: "agent" as const, agent, text: "" },
        ].slice(-40),
      };
    }),
  appendStream: (text) =>
    set((s) => ({
      captions: s.captions.map((c) =>
        c.id === s.streamId ? { ...c, text: c.text + text } : c,
      ),
    })),
  endStream: (fullText) =>
    set((s) => ({
      streamId: null,
      captions:
        fullText != null
          ? s.captions.map((c) =>
              c.id === s.streamId ? { ...c, text: fullText } : c,
            )
          : s.captions,
    })),
  clearCaptions: () => set({ captions: [], streamId: null }),
  setTelemetry: (telemetry) => set({ telemetry }),
}));
