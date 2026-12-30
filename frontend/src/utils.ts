import type { RunStatus } from "./types";

export const STATUS_LABEL: Record<RunStatus, string> = {
  queued: "Queued",
  running: "Running",
  awaiting_plan_approval: "Plan needs approval",
  awaiting_final_approval: "Code needs approval",
  completed: "Completed",
  failed: "Failed",
  rejected: "Rejected",
};

export const isActive = (s: RunStatus): boolean => s === "queued" || s === "running";
export const isTerminal = (s: RunStatus): boolean =>
  s === "completed" || s === "failed" || s === "rejected";

export const statusTone = (s: RunStatus): "info" | "warn" | "good" | "bad" | "muted" => {
  if (isActive(s)) return "info";
  if (s === "awaiting_plan_approval" || s === "awaiting_final_approval") return "warn";
  if (s === "completed") return "good";
  if (s === "failed") return "bad";
  return "muted";
};

export const AGENT_LABEL: Record<string, string> = {
  planner: "Planner",
  architect: "Architect",
  developer: "Developer",
  reviewer: "Reviewer",
  tester: "Testing",
  human: "You",
  system: "System",
};

export const formatTime = (iso: string): string =>
  new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });

/** Parse `#/runs/12` style hashes. */
export type Route = { name: "home" } | { name: "run"; id: number };
export function parseRoute(hash: string): Route {
  const m = /^#\/runs\/(\d+)$/.exec(hash);
  return m ? { name: "run", id: Number(m[1]) } : { name: "home" };
}

export type StepState = "done" | "active" | "todo";
export interface Step {
  key: string;
  label: string;
  state: StepState;
}

const STAGES: [string, string][] = [
  ["plan", "Plan"],
  ["architect", "Architecture"],
  ["approve-plan", "Plan approval"],
  ["develop", "Develop"],
  ["review", "Review"],
  ["test", "Test"],
  ["approve", "Final approval"],
];

/** Derive the pipeline stepper from run status + shared state. */
export function pipelineSteps(
  status: RunStatus,
  s: { plan: unknown; test_runs: unknown[]; phase: string },
  tasksDone: number,
  tasksTotal: number,
): Step[] {
  const allDone = tasksTotal > 0 && tasksDone === tasksTotal;
  let idx: number;
  if (status === "completed") idx = STAGES.length;
  else if (status === "awaiting_final_approval") idx = 6;
  else if (status === "awaiting_plan_approval") idx = 2;
  else if (s.phase === "build") idx = !allDone ? 3 : s.test_runs.length === 0 ? 4 : 5;
  else idx = s.plan ? 1 : 0;
  const stopped = status === "failed" || status === "rejected";
  return STAGES.map(([key, label], i) => ({
    key,
    label,
    state: i < idx ? "done" : i === idx && !stopped ? "active" : "todo",
  }));
}
