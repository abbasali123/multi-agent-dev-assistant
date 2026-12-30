import { useState } from "react";

export function FileViewer({ files }: { files: Record<string, string> }) {
  const paths = Object.keys(files).sort();
  const [selected, setSelected] = useState<string>("");
  const current = selected && files[selected] !== undefined ? selected : (paths[0] ?? "");
  if (!paths.length) return <p className="muted">No files generated yet.</p>;
  return (
    <div className="viewer">
      <ul className="tree" aria-label="Generated files">
        {paths.map((p) => (
          <li key={p}>
            <button className={p === current ? "active" : ""} onClick={() => setSelected(p)}>
              {p}
            </button>
          </li>
        ))}
      </ul>
      <div className="code">
        <div className="code-head">{current}</div>
        <pre>
          <code>{files[current]}</code>
        </pre>
      </div>
    </div>
  );
}
