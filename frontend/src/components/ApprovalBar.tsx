import { useState } from "react";
import type { Run } from "../types";
import { FeedbackForm } from "./FeedbackForm";

interface Props {
  run: Run;
  busy: boolean;
  onAction: (action: "approvePlan" | "approve" | "reject" | "retry") => void;
  onFeedback: (kind: "revisePlan" | "requestChanges", text: string) => void;
}

export function ApprovalBar({ run, busy, onAction, onFeedback }: Props) {
  const [mode, setMode] = useState<"" | "revise" | "changes">("");

  if (run.status === "failed") {
    return (
      <div className="approval bad">
        <div>
          <strong>The run failed.</strong>
          <p>{run.error}</p>
        </div>
        <button className="btn primary" disabled={busy} onClick={() => onAction("retry")}>
          Retry
        </button>
      </div>
    );
  }

  const planStage = run.status === "awaiting_plan_approval";
  const finalStage = run.status === "awaiting_final_approval";
  if (!planStage && !finalStage) return null;

  const lastTest = run.state.test_runs[run.state.test_runs.length - 1];
  return (
    <div className="approval warn">
      <div className="approval-head">
        <div>
          <strong>{planStage ? "Checkpoint 1: review the plan" : "Checkpoint 2: review the code"}</strong>
          <p>
            {planStage
              ? "Approve to start development, or ask the Planner to revise."
              : lastTest
                ? lastTest.passed
                  ? `All ${lastTest.passed_count} generated tests pass in the ${lastTest.sandbox} sandbox.`
                  : `${lastTest.failed_count} test(s) still failing, so look closely before approving.`
                : "Review the generated files before approving."}
          </p>
        </div>
        {!mode && (
          <div className="row">
            <button
              className="btn primary"
              disabled={busy}
              onClick={() => onAction(planStage ? "approvePlan" : "approve")}
            >
              {planStage ? "Approve plan" : "Approve code"}
            </button>
            <button className="btn" disabled={busy} onClick={() => setMode(planStage ? "revise" : "changes")}>
              {planStage ? "Revise plan…" : "Request changes…"}
            </button>
            <button className="btn danger" disabled={busy} onClick={() => onAction("reject")}>
              Reject
            </button>
          </div>
        )}
      </div>
      {mode && (
        <FeedbackForm
          label={mode === "revise" ? "What should change in the plan?" : "What should the developer change?"}
          placeholder={
            mode === "revise"
              ? "e.g. Add a CSV export task and drop the CLI"
              : "e.g. Validate SKU format and add a delete_item method"
          }
          submitLabel={mode === "revise" ? "Send to Planner" : "Send to Developer"}
          busy={busy}
          onCancel={() => setMode("")}
          onSubmit={(t) => {
            onFeedback(mode === "revise" ? "revisePlan" : "requestChanges", t);
            setMode("");
          }}
        />
      )}
    </div>
  );
}
