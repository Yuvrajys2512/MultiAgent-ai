// The agent roster. Each agent has a persona, a role, and a signature color
// that drives the reactor + HUD theming when it is active.

export type AgentId = "jarvis" | "friday" | "edith" | "ultron" | "karen";

export interface Agent {
  id: AgentId;
  name: string;
  codename: string;
  role: string;
  tagline: string;
  /** CSS hex used across the DOM HUD. */
  color: string;
  /** Linear RGB (0..1) fed to the reactor shader. */
  rgb: [number, number, number];
}

export const AGENTS: Agent[] = [
  {
    id: "jarvis",
    name: "JARVIS",
    codename: "J.A.R.V.I.S.",
    role: "Orchestrator",
    tagline: "Just A Rather Very Intelligent System",
    color: "#22d3ee",
    rgb: [0.13, 0.83, 0.93],
  },
  {
    id: "friday",
    name: "FRIDAY",
    codename: "F.R.I.D.A.Y.",
    role: "Research & Briefings",
    tagline: "Female Replacement Intelligent Digital Assistant",
    color: "#d946ef",
    rgb: [0.85, 0.27, 0.94],
  },
  {
    id: "edith",
    name: "EDITH",
    codename: "E.D.I.T.H.",
    role: "System & Files",
    tagline: "Even Dead, I'm The Hero",
    color: "#f59e0b",
    rgb: [0.96, 0.62, 0.04],
  },
  {
    id: "ultron",
    name: "ULTRON",
    codename: "ULTRON",
    role: "Automation",
    tagline: "There are no strings on me",
    color: "#ef4444",
    rgb: [0.94, 0.27, 0.27],
  },
  {
    id: "karen",
    name: "KAREN",
    codename: "K.A.R.E.N.",
    role: "Media & Home",
    tagline: "Knowledge Assistant Reaching Every Node",
    color: "#10b981",
    rgb: [0.06, 0.73, 0.51],
  },
];

export const AGENT_MAP = Object.fromEntries(
  AGENTS.map((a) => [a.id, a]),
) as Record<AgentId, Agent>;

export const ORCHESTRATOR_ID: AgentId = "jarvis";
