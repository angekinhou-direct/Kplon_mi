import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { EmptyState } from "@/components/Ui";
import { FAQ } from "./Faq.utils";
import "./Faq.css";

export default function Faq() {
  const [q, setQ] = useState("");
  const items = useMemo(() => {
    const s = q.trim().toLowerCase();
    return s ? FAQ.filter((f) => (f.q + f.a).toLowerCase().includes(s)) : FAQ;
  }, [q]);
  return (
    <div className="container page narrow-lg stack">
      <div className="page-head">
        <h1>Questions fréquentes</h1>
        <Link to="/help" className="btn btn-sm">Guide d'aide</Link>
      </div>
      <input data-search className="input" type="search" placeholder="Rechercher une question…  ( / )" value={q} onChange={(e) => setQ(e.target.value)} />
      {items.length === 0 && <EmptyState icon="🔎" title="Aucun résultat">Essaie un autre mot, ou consulte le guide d'aide.</EmptyState>}
      {items.map((f) => (
        <details key={f.q} className="faq-item">
          <summary>{f.q}</summary>
          <div className="faq-answer">{f.a}</div>
        </details>
      ))}
    </div>
  );
}
