"use client";

import { useEffect, useState } from "react";
import { AGENT_MAP } from "@/lib/agents";
import { useHud } from "@/lib/store";

const ROWS = ["NEURAL", "MEMORY", "VOICE", "NETWORK", "GPU·3050"];

export function Telemetry() {
  const activeAgent = useHud((s) => s.activeAgent);
  const accent = AGENT_MAP[activeAgent].color;
  const [vals, setVals] = useState<number[]>(() => ROWS.map(() => 60));

  useEffect(() => {
    const id = setInterval(() => {
      setVals((prev) => prev.map((v) => clamp(v + (Math.random() - 0.5) * 18)));
    }, 900);
    return () => clearInterval(id);
  }, []);

  return (
    <div
      className="absolute right-6 top-1/2 z-30 w-56 -translate-y-1/2 space-y-3"
      style={{ ["--accent" as string]: accent }}
    >
      <div className="panel corner rounded-md p-3">
        <div className="font-display mb-3 text-[10px] tracking-[0.25em] text-cyan-200/70">
          SYSTEM TELEMETRY
        </div>
        <div className="space-y-2.5">
          {ROWS.map((row, i) => (
            <div key={row}>
              <div className="mb-1 flex justify-between text-[10px] text-cyan-200/60">
                <span>{row}</span>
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
