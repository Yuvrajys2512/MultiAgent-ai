"use client";

import { useEffect, useState } from "react";
import { AGENT_MAP } from "@/lib/agents";
import { useHud } from "@/lib/store";

const STATUS_LABEL: Record<string, string> = {
  booting: "BOOTING",
  idle: "STANDBY",
  listening: "LISTENING",
  thinking: "PROCESSING",
  speaking: "RESPONDING",
};

export function TopBar() {
  const status = useHud((s) => s.status);
  const activeAgent = useHud((s) => s.activeAgent);
  const micEnabled = useHud((s) => s.micEnabled);
  const connected = useHud((s) => s.connected);
  const agent = AGENT_MAP[activeAgent];
  const [clock, setClock] = useState<string>("--:--:--");

  useEffect(() => {
    const tick = () =>
      setClock(
        new Date().toLocaleTimeString("en-GB", { hour12: false }),
      );
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, []);

  return (
    // data-tauri-drag-region: in the desktop shell (frameless window) the top
    // bar doubles as the drag handle. Inert in the browser.
    <div
      data-tauri-drag-region
      className="pointer-events-auto absolute inset-x-0 top-0 z-30 flex items-start justify-between p-6"
    >
      <div data-tauri-drag-region className="panel corner rounded-md px-4 py-2.5">
        <div className="font-display text-sm text-cyan-200 glow">
          MULTI-AGENT CORE
        </div>
        <div className="mt-1 flex items-center gap-2 text-[11px] text-cyan-200/60">
          <span
            className="inline-block h-1.5 w-1.5 rounded-full pulse"
            style={{ background: agent.color }}
          />
          <span>ACTIVE: {agent.name}</span>
          <span className="text-cyan-200/30">|</span>
          <span>{agent.role}</span>
        </div>
      </div>

      <div
        data-tauri-drag-region
        className="panel corner rounded-md px-4 py-2.5 text-right"
        style={{ ["--accent" as string]: agent.color }}
      >
        <div className="font-display text-sm tracking-[0.25em] text-cyan-100">
          {clock}
        </div>
        <div className="mt-1 flex items-center justify-end gap-2 text-[11px]">
          <span
            className="font-display"
            style={{ color: agent.color }}
          >
            {STATUS_LABEL[status] ?? status.toUpperCase()}
          </span>
          <span className="text-cyan-200/30">|</span>
          <span className={micEnabled ? "text-emerald-400" : "text-rose-400"}>
            MIC {micEnabled ? "●" : "○"}
          </span>
          <span className="text-cyan-200/30">|</span>
          <span className={connected ? "text-emerald-400" : "text-rose-400"}>
            LINK {connected ? "●" : "○"}
          </span>
        </div>
      </div>
    </div>
  );
}
