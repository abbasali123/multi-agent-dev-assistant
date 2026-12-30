import type { ReactNode } from "react";

export interface TabDef {
  key: string;
  label: string;
  badge?: string;
  content: ReactNode;
}

export function Tabs({ tabs, active, onChange }: { tabs: TabDef[]; active: string; onChange: (k: string) => void }) {
  const current = tabs.find((t) => t.key === active) ?? tabs[0];
  return (
    <div className="tabs">
      <div role="tablist" className="tablist">
        {tabs.map((t) => (
          <button
            key={t.key}
            role="tab"
            aria-selected={t.key === current.key}
            className={t.key === current.key ? "tab active" : "tab"}
            onClick={() => onChange(t.key)}
          >
            {t.label}
            {t.badge && <span className="count">{t.badge}</span>}
          </button>
        ))}
      </div>
      <div role="tabpanel" className="tabpanel">
        {current.content}
      </div>
    </div>
  );
}
