"use client";

import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { AGENT_MAP } from "@/lib/agents";
import { useHud } from "@/lib/store";
import { sendUserText } from "@/lib/ws";

export function Captions() {
  const captions = useHud((s) => s.captions);
  const activeAgent = useHud((s) => s.activeAgent);
  const pushCaption = useHud((s) => s.pushCaption);
  const setStatus = useHud((s) => s.setStatus);
  const accent = AGENT_MAP[activeAgent].color;
  const [draft, setDraft] = useState("");
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight });
  }, [captions]);

  const send = () => {
    const text = draft.trim();
    if (!text) return;
    setDraft("");
    pushCaption({ role: "user", text });

    // When the brain is connected it drives routing, streaming, and status.
    if (sendUserText(text)) return;

    // Offline fallback: the backend isn't running.
    setStatus("thinking");
    const agent = AGENT_MAP[activeAgent];
    setTimeout(() => {
      setStatus("speaking");
      pushCaption({
        role: "agent",
        agent: agent.id,
        text: `[${agent.name} · offline] Start the brain (backend/run.py) and I'll come online.`,
      });
      setTimeout(() => setStatus("idle"), 1600);
    }, 700);
  };

  return (
    <div className="absolute inset-x-0 bottom-6 z-30 flex flex-col items-center px-6">
      <div
        className="panel corner w-full max-w-2xl rounded-lg p-4"
        style={{ ["--accent" as string]: accent }}
      >
        <div
          ref={scroller}
          className="mb-3 max-h-40 space-y-2 overflow-y-auto pr-1 text-sm"
        >
          <AnimatePresence initial={false}>
            {captions.map((c) => {
              const color =
                c.role === "agent" && c.agent
                  ? AGENT_MAP[c.agent].color
                  : "#9ad8ff";
              return (
                <motion.div
                  key={c.id}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="flex gap-2"
                >
                  <span
                    className="font-display shrink-0 text-[10px] uppercase tracking-wider"
                    style={{ color }}
                  >
                    {c.role === "user"
                      ? "YOU"
                      : (c.agent && AGENT_MAP[c.agent].name) || "SYS"}
                  </span>
                  <span className="text-cyan-100/90">{c.text}</span>
                </motion.div>
              );
            })}
          </AnimatePresence>
        </div>

        <div className="flex items-center gap-2">
          <span style={{ color: accent }} className="font-display text-xs">
            ›
          </span>
          <input
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && send()}
            placeholder="Type a command…  (voice arrives in Phase 3)"
            className="flex-1 bg-transparent text-sm text-cyan-50 outline-none placeholder:text-cyan-200/30"
          />
          <button
            onClick={send}
            className="font-display cursor-pointer rounded px-3 py-1 text-[10px] tracking-widest transition"
            style={{ color: accent, border: `1px solid ${accent}55` }}
          >
            SEND
          </button>
        </div>
      </div>
    </div>
  );
}
