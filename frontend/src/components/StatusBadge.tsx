import type { RunStatus } from "../types";
import { STATUS_LABEL, isActive, statusTone } from "../utils";

export function StatusBadge({ status }: { status: RunStatus }) {
  return (
    <span className={`badge ${statusTone(status)}`}>
      {isActive(status) && <span className="pulse" aria-hidden />}
      {STATUS_LABEL[status]}
    </span>
  );
}
