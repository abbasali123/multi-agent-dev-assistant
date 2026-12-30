import type { Architecture, Plan, Review, TestRun } from "../types";

export function PlanPanel({ plan }: { plan: Plan | null }) {
  if (!plan) return <p className="muted">The Planner has not produced a plan yet.</p>;
  return (
    <div>
      <p className="lead">{plan.summary}</p>
      <ol className="plan">
        {plan.tasks.map((t) => (
          <li key={t.id}>
            <strong>{t.title}</strong>
            {t.depends_on.length > 0 && <span className="muted"> · after {t.depends_on.join(", ")}</span>}
            <p>{t.description}</p>
            <code className="files">{t.files.join(", ")}</code>
          </li>
        ))}
      </ol>
    </div>
  );
}

export function ArchitecturePanel({ arch }: { arch: Architecture | null }) {
  if (!arch) return <p className="muted">The Architect has not produced a design yet.</p>;
  return (
    <div className="arch">
      <p className="lead">{arch.overview}</p>
      <h4>Components</h4>
      <div className="grid">
        {arch.components.map((c) => (
          <article key={c.name} className="card">
            <strong>{c.name}</strong>
            <p>{c.responsibility}</p>
            <code className="files">{c.files.join(", ")}</code>
          </article>
        ))}
      </div>
      <h4>File layout</h4>
      <pre className="plain">{arch.file_layout.join("\n")}</pre>
      {arch.data_model && (
        <>
          <h4>Data model</h4>
          <p>{arch.data_model}</p>
        </>
      )}
      {arch.decisions.length > 0 && (
        <>
          <h4>Decisions</h4>
          <ul>
            {arch.decisions.map((d) => (
              <li key={d}>{d}</li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

export function ReviewPanel({ reviews }: { reviews: Review[] }) {
  if (!reviews.length) return <p className="muted">No review yet.</p>;
  return (
    <div className="reviews">
      {reviews.map((r, i) => (
        <article key={i} className={`card review ${r.approved ? "ok" : "changes"}`}>
          <div className="review-head">
            <strong>Round {i + 1}</strong>
            <span className={`badge ${r.approved ? "good" : "warn"}`}>
              {r.approved ? "Approved" : "Changes requested"}
            </span>
            <span className="score">{r.score}/10</span>
          </div>
          {r.summary && <p>{r.summary}</p>}
          {r.issues.map((iss, j) => (
            <div key={j} className={`issue ${iss.severity}`}>
              <span className="sev">{iss.severity}</span>
              <div>
                <code>{iss.file}</code>
                <p>{iss.description}</p>
                {iss.suggestion && <p className="muted">Suggestion: {iss.suggestion}</p>}
              </div>
            </div>
          ))}
        </article>
      ))}
    </div>
  );
}

export function TestPanel({ runs }: { runs: TestRun[] }) {
  if (!runs.length) return <p className="muted">Tests have not run yet.</p>;
  return (
    <div className="reviews">
      {runs.map((t, i) => (
        <article key={i} className={`card review ${t.passed ? "ok" : "changes"}`}>
          <div className="review-head">
            <strong>Run {i + 1}</strong>
            <span className={`badge ${t.passed ? "good" : "bad"}`}>
              {t.passed ? `${t.passed_count} passed` : `${t.failed_count} failed`}
            </span>
            <span className="muted">
              {t.sandbox} sandbox · {(t.duration_ms / 1000).toFixed(1)}s{t.timed_out ? " · timed out" : ""}
            </span>
          </div>
          <pre className="plain output">{t.output}</pre>
        </article>
      ))}
    </div>
  );
}
