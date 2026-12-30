import { useState } from "react";
import { api } from "../api";
import type { Run } from "../types";

interface Props {
  run: Run;
  enabled: boolean;
  onPublished: () => void;
}

export function PublishPanel({ run, enabled, onPublished }: Props) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("generated-project");
  const [isPrivate, setPrivate] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (run.published_url) {
    return (
      <p className="published">
        Published: <a href={run.published_url} target="_blank" rel="noreferrer">{run.published_url}</a>
      </p>
    );
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.publish(run.id, { repo_name: name, private: isPrivate, description: "" });
      setOpen(false);
      onPublished();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="publish">
      <button className="btn" disabled={!enabled} onClick={() => setOpen(!open)}
        title={enabled ? "" : "Set GITHUB_TOKEN on the server to enable publishing"}>
        Publish to GitHub…
      </button>
      {!enabled && <span className="muted"> GITHUB_TOKEN is not configured.</span>}
      {open && (
        <form className="card publish-form" onSubmit={submit}>
          <label htmlFor="repo">New repository name</label>
          <input id="repo" value={name} pattern="[A-Za-z0-9._-]{1,100}" onChange={(e) => setName(e.target.value)} required />
          <label className="check">
            <input type="checkbox" checked={isPrivate} onChange={(e) => setPrivate(e.target.checked)} /> Private repository
          </label>
          {error && <p className="error">{error}</p>}
          <p className="muted">Creates a new repo on the account that owns the server's token and uploads {Object.keys(run.state.files).length} files.</p>
          <button className="btn primary" disabled={busy}>{busy ? "Publishing…" : "Create repo and push"}</button>
        </form>
      )}
    </div>
  );
}
