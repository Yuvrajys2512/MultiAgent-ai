"use client";

import { useEffect, useState } from "react";
import { AGENT_MAP } from "@/lib/agents";
import { type Telemetry as Metrics, useHud } from "@/lib/store";

// Each row reads a real metric from the backend; the label keeps the Stark vibe.
const ROWS: { label: string; key: keyof Metrics }[] = [
  { label: "CPU·CORE", key: "cpu" },
  { label: "MEMORY", key: "mem" },
  { label: "GPU·3050", key: "gpu" },
  { label: "VRAM", key: "vram" },
  { label: "DISK", key: "disk" },
];

export function Telemetry() {
  const activeAgent = useHud((s) => s.activeAgent);
  const connected = useHud((s) => s.connected);
  const telemetry = useHud((s) => s.telemetry);
  const accent = AGENT_MAP[activeAgent].color;
  const [fake, setFake] = useState<number[]>(() => ROWS.map(() => 60));

  // Simulated drift — only shown until real metrics arrive from the backend.
  const live = connected && telemetry != null;
  useEffect(() => {
    if (live) return;
    const id = setInterval(() => {
      setFake((prev) => prev.map((v) => clamp(v + (Math.random() - 0.5) * 18)));
    }, 900);
    return () => clearInterval(id);
  }, [live]);

  const vals = ROWS.map(({ key }, i) =>
    live && telemetry[key] != null ? telemetry[key]! : fake[i],
  );

  return (
    <div
      className="absolute right-6 top-1/2 z-30 w-56 -translate-y-1/2 space-y-3"
      style={{ ["--accent" as string]: accent }}
    >
      <div className="panel corner rounded-md p-3">
        <div className="font-display mb-3 flex justify-between text-[10px] tracking-[0.25em] text-cyan-200/70">
          <span>SYSTEM TELEMETRY</span>
          <span style={{ color: live ? accent : undefined, opacity: 0.8 }}>
            {live ? "LIVE" : "SIM"}
          </span>
        </div>
        <div className="space-y-2.5">
          {ROWS.map((row, i) => (
            <div key={row.label}>
              <div className="mb-1 flex justify-between text-[10px] text-cyan-200/60">
                <span>{row.label}</span>
                <span style={{ color: accent }}>{Math.round(vals[i])}%</span>
              </div>
              <div className="h-1 w-full overflow-hidden rounded-full bg-cyan-200/10">
                <div
                  className="h-full rounded-full transition-all duration-700"
                  style={{ width: `${vals[i]}%`, background: accent }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="panel corner flex items-end justify-between gap-1 rounded-md p-3">
        {Array.from({ length: 16 }).map((_, i) => (
          <span
            key={i}
            className="w-1 rounded-sm"
            style={{
              height: `${8 + Math.abs(Math.sin(i * 1.3)) * 26}px`,
              background: accent,
              opacity: 0.4 + (i % 4) * 0.15,
              animation: `pulse-soft ${1 + (i % 5) * 0.25}s ease-in-out infinite`,
            }}
          />
        ))}
      </div>
    </div>
  );
}

function clamp(v: number) {
  return Math.max(8, Math.min(99, v));
}
