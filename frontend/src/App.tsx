import { useCallback, useEffect, useState } from "react";
import { api, getApiKey, setApiKey } from "./api";
import { StatusBadge } from "./components/StatusBadge";
import { usePolling } from "./hooks/usePolling";
import { Home } from "./pages/Home";
import { RunPage } from "./pages/RunPage";
import type { AppConfig } from "./types";
import { parseRoute } from "./utils";

export default function App() {
  const [route, setRoute] = useState(() => parseRoute(window.location.hash));
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [needsKey, setNeedsKey] = useState(false);
  const [keyInput, setKeyInput] = useState(getApiKey());

  useEffect(() => {
    const on = () => setRoute(parseRoute(window.location.hash));
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);

  const loadConfig = useCallback(() => {
    api
      .config()
      .then((c) => {
        setConfig(c);
        setNeedsKey(false);
      })
      .catch((e: { status?: number }) => setNeedsKey(e.status === 401));
  }, []);
  useEffect(loadConfig, [loadConfig]);

  const { data: runs, refresh } = usePolling(() => api.listRuns(), 4000, [needsKey], !needsKey);
  const go = (hash: string) => {
    window.location.hash = hash;
  };

  return (
    <div className="shell">
      <aside className="sidebar">
        <a className="brand" href="#/">
          <span className="logo">⛓</span> Dev Team
        </a>
        <button className="btn primary block" onClick={() => go("#/")}>
          + New run
        </button>
        <nav aria-label="Runs">
          {(runs ?? []).map((r) => (
            <a key={r.id} href={`#/runs/${r.id}`} className={route.name === "run" && route.id === r.id ? "run-link active" : "run-link"}>
              <span className="run-title">{r.title}</span>
              <StatusBadge status={r.status} />
            </a>
          ))}
          {runs && runs.length === 0 && <p className="muted small">No runs yet.</p>}
        </nav>
        <details className="settings">
          <summary>Settings</summary>
          <label htmlFor="apikey">API key</label>
          <input
            id="apikey"
            type="password"
            value={keyInput}
            placeholder={config?.auth_required ? "required" : "optional"}
            onChange={(e) => setKeyInput(e.target.value)}
          />
          <button
            className="btn small"
            onClick={() => {
              setApiKey(keyInput);
              loadConfig();
              void refresh();
            }}
          >
            Save
          </button>
          {config && (
            <p className="muted small">
              Sandbox: {config.sandbox} · Publish: {config.publish_enabled ? "on" : "off"}
            </p>
          )}
        </details>
      </aside>
      <main className="main">
        {needsKey ? (
          <p className="error">This server requires an API key. Enter it under Settings.</p>
        ) : route.name === "run" ? (
          <RunPage id={route.id} config={config} onChanged={() => void refresh()} />
        ) : (
          <Home onCreated={(id) => { void refresh(); go(`#/runs/${id}`); }} />
        )}
      </main>
    </div>
  );
}
