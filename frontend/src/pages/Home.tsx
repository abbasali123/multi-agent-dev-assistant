import { useState } from "react";
import { api } from "../api";

const EXAMPLES = [
  "Build an inventory management system",
  "Build a library catalog with borrowing and due dates",
  "Build a command-line expense tracker with monthly reports",
];

export function Home({ onCreated }: { onCreated: (id: number) => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const valid = text.trim().length >= 10;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const run = await api.createRun(text.trim());
      onCreated(run.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setBusy(false);
    }
  }

  return (
    <div className="home">
      <h1>What should the team build?</h1>
      <p className="lead">
        A Planner, Architect, Developer, Reviewer and Testing agent turn your requirement into reviewed,
        tested code. You approve the plan and the final result.
      </p>
      <form onSubmit={submit} className="card new-run">
        <label htmlFor="req">Requirement</label>
        <textarea
          id="req"
          rows={4}
          value={text}
          maxLength={4000}
          placeholder="Describe the system in a sentence or two…"
          onChange={(e) => setText(e.target.value)}
        />
        <div className="examples">
          {EXAMPLES.map((ex) => (
            <button type="button" key={ex} className="chip" onClick={() => setText(ex)}>
              {ex}
            </button>
          ))}
        </div>
        {error && <p className="error">{error}</p>}
        <button className="btn primary" disabled={!valid || busy}>
          {busy ? "Starting…" : "Start run"}
        </button>
      </form>
    </div>
  );
}
