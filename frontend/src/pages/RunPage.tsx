import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { ApprovalBar } from "../components/ApprovalBar";
import { EventLog } from "../components/EventLog";
import { FileViewer } from "../components/FileViewer";
import { ArchitecturePanel, PlanPanel, ReviewPanel, TestPanel } from "../components/Panels";
import { PublishPanel } from "../components/PublishDialog";
import { StatusBadge } from "../components/StatusBadge";
import { Stepper } from "../components/Stepper";
import { TaskBoard } from "../components/TaskBoard";
import { Tabs } from "../components/Tabs";
import { usePolling } from "../hooks/usePolling";
import type { AppConfig, Run, RunEvent } from "../types";
import { isActive, pipelineSteps } from "../utils";

export function RunPage({ id, config, onChanged }: { id: number; config: AppConfig | null; onChanged: () => void }) {
  const [tab, setTab] = useState("tasks");
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState("");
  const [events, setEvents] = useState<RunEvent[]>([]);
  const lastEvent = useRef(0);

  const { data: run, error, refresh, setData } = usePolling<Run>(() => api.getRun(id), 1500, [id], true);
  const active = run ? isActive(run.status) : true;

  // Reset the log when switching runs.
  useEffect(() => {
    setEvents([]);
    lastEvent.current = 0;
    setTab("tasks");
    setActionError("");
  }, [id]);

  // Incrementally fetch the execution log.
  usePolling(
    async () => {
      const fresh = await api.events(id, lastEvent.current);
      if (fresh.length) {
        lastEvent.current = fresh[fresh.length - 1].id;
        setEvents((prev) => [...prev, ...fresh]);
      }
      return fresh.length;
    },
    1500,
    [id],
    true,
  );

  async function act(fn: () => Promise<Run>) {
    setBusy(true);
    setActionError("");
    try {
      setData(await fn());
      onChanged();
    } catch (e) {
      setActionError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  if (error && !run) return <p className="error">Could not load run: {error}</p>;
  if (!run) return <p className="muted">Loading…</p>;

  const s = run.state;
  const steps = pipelineSteps(run.status, s, run.tasks_done, run.tasks_total);
  const lastTest = s.test_runs[s.test_runs.length - 1];

  const tabs = [
    { key: "tasks", label: "Tasks", badge: run.tasks_total ? `${run.tasks_done}/${run.tasks_total}` : undefined,
      content: <TaskBoard tasks={s.plan?.tasks ?? []} /> },
    { key: "plan", label: "Plan", content: <PlanPanel plan={s.plan} /> },
    { key: "arch", label: "Architecture", content: <ArchitecturePanel arch={s.architecture} /> },
    { key: "code", label: "Code", badge: String(Object.keys(s.files).length), content: <FileViewer files={s.files} /> },
    { key: "review", label: "Review", badge: s.reviews.length ? String(s.reviews.length) : undefined,
      content: <ReviewPanel reviews={s.reviews} /> },
    { key: "tests", label: "Tests", badge: lastTest ? (lastTest.passed ? "✓" : "✗") : undefined,
      content: <TestPanel runs={s.test_runs} /> },
    { key: "log", label: "Log", badge: String(events.length), content: <EventLog events={events} /> },
  ];

  return (
    <div className="run">
      <header className="run-head">
        <div>
          <h2>{run.title}</h2>
          <p className="muted">Run #{run.id}</p>
        </div>
        <div className="row">
          <StatusBadge status={run.status} />
          {Object.keys(s.files).length > 0 && (
            <button
              className="btn"
              onClick={async () => {
                const url = URL.createObjectURL(await api.download(run.id));
                const a = document.createElement("a");
                a.href = url;
                a.download = `project-${run.id}.zip`;
                a.click();
                URL.revokeObjectURL(url);
              }}
            >
              Download .zip
            </button>
          )}
        </div>
      </header>

      <Stepper steps={steps} />
      {active && <div className="progress" aria-hidden />}

      <ApprovalBar
        run={run}
        busy={busy}
        onAction={(a) =>
          void act(() =>
            a === "approvePlan" ? api.approvePlan(id) : a === "approve" ? api.approve(id) : a === "retry" ? api.retry(id) : api.reject(id),
          )
        }
        onFeedback={(k, text) => void act(() => (k === "revisePlan" ? api.revisePlan(id, text) : api.requestChanges(id, text)))}
      />
      {actionError && <p className="error">{actionError}</p>}
      {run.status === "completed" && (
        <PublishPanel run={run} enabled={!!config?.publish_enabled} onPublished={() => void refresh()} />
      )}

      <Tabs tabs={tabs} active={tab} onChange={setTab} />
    </div>
  );
}
