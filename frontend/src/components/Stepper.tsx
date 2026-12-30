import type { Step } from "../utils";

export function Stepper({ steps }: { steps: Step[] }) {
  return (
    <ol className="stepper" aria-label="Pipeline progress">
      {steps.map((s, i) => (
        <li key={s.key} className={`step ${s.state}`} data-state={s.state}>
          <span className="dot">{s.state === "done" ? "✓" : i + 1}</span>
          <span className="label">{s.label}</span>
        </li>
      ))}
    </ol>
  );
}
