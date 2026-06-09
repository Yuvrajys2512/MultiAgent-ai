"use client";

import { motion } from "framer-motion";
import { AGENTS } from "@/lib/agents";
import { useHud } from "@/lib/store";

export function AgentDock() {
  const activeAgent = useHud((s) => s.activeAgent);
  const setActiveAgent = useHud((s) => s.setActiveAgent);
  const status = useHud((s) => s.status);

  return (
    <div className="absolute left-6 top-1/2 z-30 flex -translate-y-1/2 flex-col gap-3">
      {AGENTS.map((agent, i) => {
        const active = agent.id === activeAgent;
        return (
          <motion.button
            key={agent.id}
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.1 * i }}
            onClick={() => setActiveAgent(agent.id)}
            className="panel corner group flex w-52 cursor-pointer items-center gap-3 rounded-md px-3 py-2.5 text-left transition"
            style={{
              ["--accent" as string]: agent.color,
              opacity: active ? 1 : 0.55,
            }}
          >
            <span
              className="relative flex h-8 w-8 items-center justify-center rounded-full border text-[10px] font-bold"
              style={{
                borderColor: agent.color,
                color: agent.color,
                boxShadow: active
                  ? `0 0 14px -2px ${agent.color}`
                  : "none",
              }}
            >
              {agent.name.slice(0, 2)}
              {active && (
                <span
                  className="absolute -inset-1 rounded-full border opacity-60 spin-slow"
                  style={{ borderColor: `${agent.color}`, borderTopColor: "transparent" }}
                />
              )}
            </span>
            <span className="min-w-0 flex-1">
              <span
                className="font-display block text-xs tracking-wider"
                style={{ color: active ? agent.color : undefined }}
              >
                {agent.name}
              </span>
              <span className="block truncate text-[10px] text-cyan-200/50">
                {agent.role}
              </span>
            </span>
            {active && (
              <span
                className="font-display text-[9px] tracking-widest"
                style={{ color: agent.color }}
              >
                {status === "thinking" ? "···" : "◆"}
              </span>
            )}
          </motion.button>
        );
      })}
    </div>
  );
}
