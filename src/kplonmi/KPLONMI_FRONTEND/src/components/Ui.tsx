import type { ReactNode } from "react";

export const Spinner = ({ label = "Chargement…" }: { label?: string }) => (
  <div className="spinner-wrap" role="status">
    <span className="spinner" />
    <span className="muted">{label}</span>
  </div>
);

export type LoadingVariant = "page" | "list" | "cards" | "chat" | "stats" | "profile" | "chatshell";
const Row = () => (
  <div className="sk-row"><span className="sk sk-circle" /><div className="sk-col"><span className="sk sk-line w-60" /><span className="sk sk-line w-40" /></div></div>
);
/** Écran de chargement « squelette » : reprend la forme de ce qui va s'afficher. */
export function Loading({ variant = "page", label = "Chargement…" }: { variant?: LoadingVariant; label?: string }) {
  const rows = (n: number) => Array.from({ length: n }, (_, i) => <Row key={i} />);
  const card = (i: number) => (
    <div className="sk-card" key={i}><span className="sk sk-icon" /><span className="sk sk-line w-60" /><span className="sk sk-line w-90" /><span className="sk sk-line w-40" /></div>
  );
  let body: ReactNode;
  if (variant === "list") body = rows(5);
  else if (variant === "cards") body = <div className="sk-cards">{[0, 1, 2, 3, 4, 5].map(card)}</div>;
  else if (variant === "stats") body = <><div className="sk-stats">{[0, 1, 2, 3].map((i) => <div className="sk-card" key={i}><span className="sk sk-title w-40" /><span className="sk sk-line w-60" /></div>)}</div><div className="sk-card"><span className="sk sk-block" /></div></>;
  else if (variant === "chat") body = <div className="sk-chat">{["left w-60", "right w-40", "left w-80", "right w-60", "left w-40"].map((c, i) => <span key={i} className={`sk sk-bubble ${c}`} />)}</div>;
  else if (variant === "profile") body = <><div className="sk-row sk-profile"><span className="sk sk-circle sk-xl" /><div className="sk-col"><span className="sk sk-title w-40" /><span className="sk sk-line w-60" /></div></div><div className="sk-card"><span className="sk sk-line w-90" /><span className="sk sk-line w-80" /><span className="sk sk-line w-60" /></div></>;
  else if (variant === "chatshell") body = (
    <div className="chat-shell"><aside className="chat-side"><div className="chat-side-head"><span className="sk sk-input" /></div><div className="chat-side-body">{rows(6)}</div></aside>
      <section className="chat-main"><div className="sk-chat">{["left w-60", "right w-40", "left w-80"].map((c, i) => <span key={i} className={`sk sk-bubble ${c}`} />)}</div></section></div>
  );
  else body = <><span className="sk sk-title w-40" /><span className="sk sk-line w-90" /><span className="sk sk-line w-80" /><div className="sk-card"><span className="sk sk-block" /></div></>;
  return (
    <div className={`sk-wrap sk-${variant} ${variant === "page" || variant === "profile" ? "sk-pad" : ""}`} role="status" aria-busy="true">
      {body}
      <span className="sr-only">{label}</span>
    </div>
  );
}

export const EmptyState = ({ icon = "🗂️", title, children }: { icon?: string; title: string; children?: ReactNode }) => (
  <div className="empty">
    <div className="empty-icon" aria-hidden>
      {icon}
    </div>
    <h3>{title}</h3>
    {children && <div className="muted">{children}</div>}
  </div>
);

export const Alert = ({ kind = "error", children }: { kind?: "error" | "success" | "info" | "warning"; children: ReactNode }) => (
  <div className={`alert alert-${kind}`} role={kind === "error" ? "alert" : "status"}>
    {children}
  </div>
);

export const Badge = ({ children, tone = "neutral" }: { children: ReactNode; tone?: "neutral" | "primary" | "success" | "warning" | "danger" }) => (
  <span className={`badge badge-${tone}`}>{children}</span>
);

export function Tabs<T extends string>({
  tabs,
  value,
  onChange,
}: {
  tabs: { id: T; label: string; count?: number }[];
  value: T;
  onChange: (t: T) => void;
}) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map((t) => (
        <button key={t.id} role="tab" aria-selected={value === t.id} className={`tab ${value === t.id ? "is-active" : ""}`} onClick={() => onChange(t.id)}>
          {t.label}
          {t.count !== undefined && <span className="tab-count">{t.count}</span>}
        </button>
      ))}
    </div>
  );
}

export const Stat = ({ label, value, hint, tone }: { label: string; value: ReactNode; hint?: string; tone?: "warning" | "danger" | "success" }) => (
  <div className={`stat ${tone ? `stat-${tone}` : ""}`}>
    <div className="stat-value">{value}</div>
    <div className="stat-label">{label}</div>
    {hint && <div className="stat-hint">{hint}</div>}
  </div>
);
