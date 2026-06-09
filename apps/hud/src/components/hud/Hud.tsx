"use client";

import { useEffect, useRef, useState } from "react";
import { AGENT_MAP } from "@/lib/agents";
import { readLevel, useMicAnalyser } from "@/lib/audio/useMicAnalyser";
import { useHud } from "@/lib/store";
import { connectWS } from "@/lib/ws";
import { Reactor } from "@/components/reactor/Reactor";
import { AgentDock } from "./AgentDock";
import { BootSequence } from "./BootSequence";
import { Captions } from "./Captions";
import { Telemetry } from "./Telemetry";
import { TopBar } from "./TopBar";

export function Hud() {
  const { handleRef, start } = useMicAnalyser();
  const [mounted, setMounted] = useState(false);

  const activeAgent = useHud((s) => s.activeAgent);
  const booted = useHud((s) => s.booted);
  const micEnabled = useHud((s) => s.micEnabled);
  const setBooted = useHud((s) => s.setBooted);
  const setMicEnabled = useHud((s) => s.setMicEnabled);
  const setStatus = useHud((s) => s.setStatus);

  const accent = AGENT_MAP[activeAgent];

  useEffect(() => {
    setMounted(true);
    connectWS();
  }, []);

  // Low-rate poll: turn mic loudness into the listening/idle status. We never
  // override an in-flight thinking/speaking turn.
  useEffect(() => {
    if (!micEnabled) return;
    const id = setInterval(() => {
      const lvl = readLevel(handleRef.current);
      const { status } = useHud.getState();
      if (status === "idle" && lvl > 0.1) setStatus("listening");
      else if (status === "listening" && lvl <= 0.07) setStatus("idle");
    }, 140);
    return () => clearInterval(id);
  }, [micEnabled, handleRef, setStatus]);

  const initialize = async () => {
    const ok = await start();
    setMicEnabled(ok);
    setBooted(true);
    setStatus("idle");
  };

  return (
    <main
      className="hud-scanlines relative h-screen w-screen overflow-hidden bg-[#03060a]"
      style={{ ["--accent" as string]: accent.color }}
    >
      {/* WebGL reactor */}
      <div className="absolute inset-0 z-0">
        {mounted && <Reactor rgb={accent.rgb} handleRef={handleRef} />}
      </div>

      {/* ambience overlays */}
      <div className="hud-grid pointer-events-none absolute inset-0 z-10" />
      <div className="hud-vignette pointer-events-none absolute inset-0 z-20" />

      {/* HUD chrome */}
      <TopBar />
      <AgentDock />
      <Telemetry />
      <Captions />

      <BootSequence onInitialize={initialize} />
    </main>
  );
}
