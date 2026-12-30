import { describe, expect, it } from "vitest";
import { parseRoute, pipelineSteps, statusTone } from "./utils";

const state = (o: Partial<{ plan: unknown; test_runs: unknown[]; phase: string }> = {}) => ({
  plan: null, test_runs: [], phase: "plan", ...o,
});
const active = (steps: ReturnType<typeof pipelineSteps>) => steps.find((s) => s.state === "active")?.key;

describe("parseRoute", () => {
  it("parses run hashes", () => {
    expect(parseRoute("#/runs/12")).toEqual({ name: "run", id: 12 });
    expect(parseRoute("")).toEqual({ name: "home" });
    expect(parseRoute("#/runs/abc")).toEqual({ name: "home" });
  });
});

describe("pipelineSteps", () => {
  it("walks through the stages", () => {
    expect(active(pipelineSteps("running", state(), 0, 0))).toBe("plan");
    expect(active(pipelineSteps("running", state({ plan: {} }), 0, 0))).toBe("architect");
    expect(active(pipelineSteps("awaiting_plan_approval", state({ plan: {} }), 0, 4))).toBe("approve-plan");
    expect(active(pipelineSteps("running", state({ phase: "build" }), 1, 4))).toBe("develop");
    expect(active(pipelineSteps("running", state({ phase: "build" }), 4, 4))).toBe("review");
    expect(active(pipelineSteps("running", state({ phase: "build", test_runs: [{}] }), 4, 4))).toBe("test");
    expect(active(pipelineSteps("awaiting_final_approval", state({ phase: "build" }), 4, 4))).toBe("approve");
  });
  it("marks everything done when completed and nothing active when failed", () => {
    expect(pipelineSteps("completed", state({ phase: "build" }), 4, 4).every((s) => s.state === "done")).toBe(true);
    expect(active(pipelineSteps("failed", state({ phase: "build" }), 1, 4))).toBeUndefined();
  });
});

describe("statusTone", () => {
  it("maps statuses", () => {
    expect(statusTone("running")).toBe("info");
    expect(statusTone("awaiting_final_approval")).toBe("warn");
    expect(statusTone("failed")).toBe("bad");
  });
});
