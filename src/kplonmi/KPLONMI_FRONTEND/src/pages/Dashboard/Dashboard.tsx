import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errMsg, timeAgo } from "@/api/format";
import Avatar from "@/components/Avatar";
import { Alert, Badge, EmptyState, Loading, Stat } from "@/components/Ui";
import type { DashAdmin, DashData, DashMentee, DashMentor } from "./Dashboard.types";
import { loadDashboard, satisfactionTone } from "./Dashboard.utils";
import "./Dashboard.css";

function MentorView({ d }: { d: DashMentor }) {
  if (!d.groups.length) return <EmptyState icon="🧭" title="Aucun groupe pour l'instant">Rejoins un groupe sans mentor pour commencer.</EmptyState>;
  return (
    <div className="stack-lg">
      {d.groups.map((g) => (
        <section key={g.group.id} className="card dash-group stack">
          <h2>{g.group.name}<Badge tone={g.group.n_member < d.min_group_size ? "warning" : "success"}>{g.group.n_member}/{d.max_group} bacheliers</Badge></h2>
          <div className="grid grid-4">
            <Stat label={`Messages (${d.since_days} j)`} value={g.messages_recent} />
            <Stat label="Messages au total" value={g.messages_total} />
            <Stat label="Membres inactifs" value={g.inactive_count} tone={g.inactive_count ? "warning" : "success"} hint={`aucun message en ${d.since_days} j`} />
            <Stat label="Satisfaction" value={g.satisfaction ? `${g.satisfaction.average}/5` : "—"} tone={g.satisfaction ? satisfactionTone(g.satisfaction.average) : undefined} hint={g.satisfaction ? `${g.satisfaction.n_responses} réponses` : `dès ${d.min_responses} réponses`} />
          </div>
          <div className="table-wrap"><table className="table">
            <thead><tr><th>Membre</th><th>Messages ({d.since_days} j)</th><th>Total</th><th>Dernier message</th><th></th></tr></thead>
            <tbody>{g.members.map((m) => (
              <tr key={m.user.id}><td><Link to={`/profile/${m.user.id}`} className="row"><Avatar path={m.user.profile_path} name={m.user.username} size="sm" />{m.user.username}{m.is_mentor && <Badge tone="primary">Mentor</Badge>}</Link></td>
                <td>{m.messages_recent}</td><td>{m.messages_total}</td><td>{timeAgo(m.last_at)}</td><td>{m.inactive && !m.is_mentor && <Badge tone="warning">Inactif</Badge>}</td></tr>
            ))}</tbody>
          </table></div>
          <p className="muted small mb-0">Questionnaires : {g.questions.open} ouvert(s) sur {g.questions.total}. <Link to="/questionnaires/new">En créer un</Link></p>
        </section>
      ))}
    </div>
  );
}

function MenteeView({ d }: { d: DashMentee }) {
  return (
    <div className="stack-lg">
      <div className="grid grid-3">
        <Stat label="Questionnaires à remplir" value={d.pending_questions} tone={d.pending_questions ? "warning" : "success"} />
        <Stat label="Conversations privées" value={d.conversations} />
        <Stat label="Mes groupes" value={d.groups.length} />
      </div>
      {d.pending_questions > 0 && <div className="dash-alert"><span>📝 {d.pending_questions} questionnaire(s) t'attendent.</span><Link className="btn btn-sm btn-primary" to="/questionnaires">Répondre</Link></div>}
      {d.groups.length === 0 ? <EmptyState icon="👥" title="Tu n'es dans aucun groupe">Contacte l'administrateur pour être placé.</EmptyState> : d.groups.map((g) => (
        <div key={g.group.id} className="card stack-sm">
          <h3>{g.group.name}</h3>
          <div className="grid grid-3">
            <Stat label={`Mes messages (${d.since_days} j)`} value={g.my_messages_recent} />
            <Stat label="Activité du groupe" value={g.group_messages_recent} hint={`messages en ${d.since_days} j`} />
            <Stat label="Mon dernier message" value={<span className="stat-value-sm">{timeAgo(g.my_last_at)}</span>} />
          </div>
          <div><Link to={`/conversations?g=${g.group.id}`} className="btn btn-sm">Ouvrir la discussion</Link></div>
        </div>
      ))}
    </div>
  );
}

export function AdminView({ d, onManageGroup }: { d: DashAdmin; onManageGroup?: (groupId: number) => void }) {
  const s = d.stats;
  const roles: [string, string][] = [["mentoré", "Bacheliers"], ["mentor", "Mentors"], ["admin", "Admin"]];
  return (
    <div className="stack-lg">
      <div className="grid grid-4">
        {roles.map(([k, l]) => <Stat key={k} label={l} value={s.users[k] ?? 0} />)}
        <Stat label="Groupes de mentorat" value={s.groups.mentoring} hint={`${s.groups.communities} communauté(s)`} />
        <Stat label={`Messages (${d.since_days} j)`} value={s.messages.recent} hint={`${s.messages.total} au total`} />
        <Stat label="Hub : documents" value={s.hub.public + s.hub.group} hint={`${s.hub.public} publics`} />
        <Stat label="Questionnaires ouverts" value={s.questions.open} hint={`${s.questions.responses} réponses`} />
        <Stat label="Conversations privées" value={s.conversations} />
      </div>
      <div className="grid grid-3">
        <Stat label="Groupes sans mentor" value={s.groups.without_mentor} tone={s.groups.without_mentor ? "danger" : "success"} />
        <Stat label={`Groupes de moins de ${d.min_group_size}`} value={s.groups.below_min} tone={s.groups.below_min ? "warning" : "success"} />
        <Stat label="Groupes complets" value={s.groups.full} />
      </div>
      <div className="card stack-sm">
        <h2>Alertes</h2>
        {d.alerts.length === 0 ? <p className="muted mb-0">Rien à signaler</p> : d.alerts.map((a, i) => (
          <div key={`${a.group_id}-${a.kind}-${i}`} className="dash-alert">
            <span>{a.kind === "no_mentor" ? "🧭 Pas de mentor" : `👥 Petit groupe (${a.n_member})`} : <strong>{a.group_name}</strong></span>
            {onManageGroup ? (
              <button type="button" className="btn btn-sm" onClick={() => onManageGroup(a.group_id)}>Gérer</button>
            ) : (
              <Link to={`/admin?tab=groups&manage=${a.group_id}`} className="btn btn-sm">Gérer</Link>
            )}
          </div>
        ))}
      </div>
      <div className="grid grid-2">
        {([["mentor", "Mentors inactifs"], ["mentoré", "Bacheliers inactifs"]] as const).map(([k, l]) => (
          <div key={k} className="card stack-sm"><h3>{l} ({s.inactive[k]?.length ?? 0})</h3><p className="muted xs">Aucun message depuis {d.since_days} jours.</p>
            {(s.inactive[k] ?? []).slice(0, 12).map((u) => <Link key={u.id} to={`/profile/${u.id}`} className="row"><Avatar path={u.profile_path} name={u.username} size="sm" />{u.username}</Link>)}
          </div>
        ))}
      </div>
    </div>
  );
}

export default function Dashboard() {
  const [d, setD] = useState<DashData | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { loadDashboard().then((r) => setD(r.data)).catch((e) => setErr(errMsg(e))); }, []);
  return (
    <div className="container page stack">
      <div className="page-head"><h1>Tableau de bord</h1>{d?.role === "admin" && <Link to="/admin" className="btn btn-primary">Espace admin</Link>}</div>
      {err && <Alert>{err}</Alert>}
      {!d && !err && <Loading variant="stats" />}
      {d?.role === "mentor" && <MentorView d={d} />}
      {d?.role === "mentore" && <MenteeView d={d} />}
      {d?.role === "admin" && <AdminView d={d} />}
    </div>
  );
}
