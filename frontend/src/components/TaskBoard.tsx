import type { Task, TaskStatus } from "../types";

const COLUMNS: { key: TaskStatus; title: string }[] = [
  { key: "pending", title: "To do" },
  { key: "in_progress", title: "In progress" },
  { key: "done", title: "Done" },
];

export function TaskBoard({ tasks }: { tasks: Task[] }) {
  if (!tasks.length) return <p className="muted">No tasks yet.</p>;
  return (
    <div className="board">
      {COLUMNS.map((col) => {
        const items = tasks.filter((t) => t.status === col.key);
        return (
          <section key={col.key} className="column" aria-label={col.title}>
            <h4>
              {col.title} <span className="count">{items.length}</span>
            </h4>
            {items.map((t) => (
              <article key={t.id} className={`card task ${t.status}`}>
                <div className="task-head">
                  <span className="task-id">{t.id}</span>
                  <strong>{t.title}</strong>
                </div>
                {t.description && <p>{t.description}</p>}
                {t.files.length > 0 && <code className="files">{t.files.join(", ")}</code>}
              </article>
            ))}
          </section>
        );
      })}
    </div>
  );
}
