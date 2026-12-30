import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { ApprovalBar } from "./components/ApprovalBar";
import { TaskBoard } from "./components/TaskBoard";
import type { Run, Task } from "./types";

const baseRun = (o: Partial<Run> = {}): Run => ({
  id: 1, title: "Inventory", status: "awaiting_plan_approval", phase: "plan",
  created_at: "2025-01-01T00:00:00Z", updated_at: "2025-01-01T00:00:00Z",
  requirement: "Build an inventory management system", error: null, published_url: null,
  tasks_total: 1, tasks_done: 0,
  state: { requirement: "", phase: "plan", plan: null, architecture: null, files: {}, reviews: [],
           test_runs: [], review_rounds: 0, test_fixes: 0 },
  ...o,
});

describe("TaskBoard", () => {
  it("groups tasks by status", () => {
    const t = (id: string, status: Task["status"]): Task => ({ id, title: `Task ${id}`, description: "", depends_on: [], files: [], status });
    render(<TaskBoard tasks={[t("T1", "done"), t("T2", "in_progress"), t("T3", "pending")]} />);
    expect(screen.getByRole("region", { name: "Done" })).toHaveTextContent("Task T1");
    expect(screen.getByRole("region", { name: "In progress" })).toHaveTextContent("Task T2");
    expect(screen.getByRole("region", { name: "To do" })).toHaveTextContent("Task T3");
  });
});

describe("ApprovalBar", () => {
  it("offers plan approval and revision with feedback", async () => {
    const onAction = vi.fn();
    const onFeedback = vi.fn();
    render(<ApprovalBar run={baseRun()} busy={false} onAction={onAction} onFeedback={onFeedback} />);
    await userEvent.click(screen.getByRole("button", { name: "Approve plan" }));
    expect(onAction).toHaveBeenCalledWith("approvePlan");
    await userEvent.click(screen.getByRole("button", { name: /Revise plan/ }));
    const send = screen.getByRole("button", { name: "Send to Planner" });
    expect(send).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/What should change/), "Add CSV export");
    await userEvent.click(send);
    expect(onFeedback).toHaveBeenCalledWith("revisePlan", "Add CSV export");
  });

  it("shows retry for failed runs and nothing while running", () => {
    const onAction = vi.fn();
    const { rerender, container } = render(
      <ApprovalBar run={baseRun({ status: "failed", error: "boom" })} busy={false} onAction={onAction} onFeedback={vi.fn()} />,
    );
    expect(screen.getByText("boom")).toBeInTheDocument();
    rerender(<ApprovalBar run={baseRun({ status: "running" })} busy={false} onAction={onAction} onFeedback={vi.fn()} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("App", () => {
  beforeEach(() => {
    window.location.hash = "";
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      const body = url.endsWith("/config")
        ? { sandbox: "subprocess", publish_enabled: false, max_review_rounds: 2, max_test_fixes: 2, auth_required: false }
        : url.endsWith("/runs")
          ? [baseRun()]
          : [];
      return new Response(JSON.stringify(body), { status: 200 });
    }));
  });
  afterEach(() => vi.unstubAllGlobals());

  it("renders the home page and the run list", async () => {
    render(<App />);
    expect(screen.getByRole("heading", { name: /What should the team build/ })).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: /Inventory/ })).toBeInTheDocument();
    const start = screen.getByRole("button", { name: "Start run" });
    expect(start).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Requirement"), "Build an inventory management system");
    await waitFor(() => expect(start).toBeEnabled());
  });
});
