"use client";

import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useState } from "react";
import { useHud } from "@/lib/store";

const LINES = [
  "INITIALIZING NEURAL CORE",
  "MOUNTING AGENT MATRIX  ·  JARVIS · FRIDAY · EDITH · ULTRON · KAREN",
  "CALIBRATING VOICE INTERFACE",
  "ESTABLISHING SECURE LINK",
  "ALL SYSTEMS ONLINE",
];

export function BootSequence({ onInitialize }: { onInitialize: () => void }) {
  const booted = useHud((s) => s.booted);
  const [shown, setShown] = useState(0);

  useEffect(() => {
    if (shown >= LINES.length) return;
    const t = setTimeout(() => setShown((n) => n + 1), 460);
    return () => clearTimeout(t);
  }, [shown]);

  const ready = shown >= LINES.length;

  return (
    <AnimatePresence>
      {!booted && (
        <motion.div
          className="absolute inset-0 z-50 flex flex-col items-center justify-center bg-[#03060a]"
          initial={{ opacity: 1 }}
          exit={{ opacity: 0, transition: { duration: 0.8 } }}
        >
          <div className="w-full max-w-xl px-8">
            <div className="font-display text-cyan-300 glow mb-8 text-center text-2xl">
              J.A.R.V.I.S.
            </div>
            <div className="space-y-2 text-sm text-cyan-200/80">
              {LINES.slice(0, shown).map((line, i) => (
                <motion.div
                  key={line}
                  initial={{ opacity: 0, x: -8 }}
                  animate={{ opacity: 1, x: 0 }}
                  className="flex items-center gap-3"
                >
                  <span className="text-cyan-400">›</span>
                  <span className="flex-1">{line}</span>
                  <span className="text-emerald-400">
                    {i === LINES.length - 1 ? "✓" : "OK"}
                  </span>
                </motion.div>
              ))}
            </div>

            <AnimatePresence>
              {ready && (
                <motion.button
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  onClick={onInitialize}
                  className="font-display panel corner mt-12 w-full cursor-pointer rounded-md py-4 text-center text-sm tracking-[0.3em] text-cyan-200 transition hover:text-white"
                  style={{ ["--accent" as string]: "#22d3ee" }}
                >
                  ▶ INITIALIZE INTERFACE
                </motion.button>
              )}
            </AnimatePresence>
            <p className="mt-4 text-center text-[11px] text-cyan-200/40">
              grants microphone access for voice reactivity
            </p>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
