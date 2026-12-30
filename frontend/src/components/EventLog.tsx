import { useEffect, useRef } from "react";
import type { RunEvent } from "../types";
import { AGENT_LABEL, formatTime } from "../utils";

export function EventLog({ events }: { events: RunEvent[] }) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    end.current?.scrollIntoView?.({ block: "nearest" });
  }, [events.length]);
  return (
    <div className="log" role="log" aria-label="Execution log">
      {events.map((e) => (
        <div key={e.id} className={`log-row ${e.kind}`}>
          <time>{formatTime(e.at)}</time>
          <span className={`agent a-${e.agent}`}>{AGENT_LABEL[e.agent] ?? e.agent}</span>
          <span className="msg">{e.message}</span>
        </div>
      ))}
      {!events.length && <p className="muted">No events yet.</p>}
      <div ref={end} />
    </div>
  );
}
