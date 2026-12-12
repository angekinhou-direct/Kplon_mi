import Avatar from "@/components/Avatar";
import { Badge, EmptyState } from "@/components/Ui";
import type { SignupGroup, SignupOptions } from "@/api/types";
import type { Placement, SignupRole } from "./Signup.types";

interface Props {
  role: SignupRole;
  options: SignupOptions;
  filiere: string;
  value: Placement;
  nameMax: number;
  onChange: (p: Placement) => void;
}

function GroupRow({ g, mentorId, selected, onPick, max }: { g: SignupGroup; mentorId: number | null; selected: boolean; onPick: () => void; max: number }) {
  return (
    <div className={`placement-group ${selected ? "is-selected" : ""}`} role="radio" aria-checked={selected} tabIndex={0} onClick={onPick} onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onPick())}>
      <div className="row-between">
        <strong>{g.name}</strong>
        <Badge tone={g.rest <= 2 ? "warning" : "success"}>{g.rest} place{g.rest > 1 ? "s" : ""} · {g.n_member}/{max}</Badge>
      </div>
      {g.members.length > 0 ? (
        <div className="placement-members">
          {g.members.map((m) => (
            <span key={m.id} className="placement-member">
              <Avatar path={m.profile_path} name={m.username} size="xs" /> {m.username}
              <span className="muted">· {m.filiere}</span>
            </span>
          ))}
        </div>
      ) : (
        <span className="muted xs">Aucun membre pour l'instant : tu serais le premier.</span>
      )}
      <input type="radio" className="sr-only" readOnly checked={selected} aria-label={`Choisir ${g.name}`} data-mentor={mentorId ?? ""} />
    </div>
  );
}

/** Étape « placement » : mentors disponibles (bachelier) et groupes sans mentor, avec leurs membres. */
export default function PlacementPicker({ role, options, filiere, value, nameMax, onChange }: Props) {
  const max = Math.max(7, ...options.mentors.flatMap((m) => m.groups.map((g) => g.n_member + g.rest)), ...options.groups_without_mentor.map((g) => g.n_member + g.rest));
  const fil = filiere.trim().toLowerCase();
  const mentors = [...options.mentors].sort((a, b) => Number(b.mentor.filiere.toLowerCase() === fil) - Number(a.mentor.filiere.toLowerCase() === fil));
  const showMentors = role === "mentoré";
  const orphans = options.groups_without_mentor;
  const nothing = (showMentors ? mentors.length : 0) + orphans.length === 0;
  const selected = (id: number) => value?.kind === "group" && value.groupId === id;

  return (
    <div className="stack">
      {showMentors && (
        <section className="stack-sm">
          <h3>Mentors disponibles</h3>
          {mentors.length === 0 && <p className="muted small">Aucun mentor n'a de place pour l'instant.</p>}
          {mentors.map((m) => (
            <div key={m.mentor_id} className="card card-sm card-flat stack-sm">
              <div className="row">
                <Avatar path={m.mentor.profile_path} name={m.mentor.username} size="md" />
                <div className="grow">
                  <strong>{m.mentor.username}</strong> <Badge tone="primary">Mentor</Badge>
                  <div className="muted small">Filière : {m.mentor.filiere}{m.mentor.filiere.toLowerCase() === fil && fil ? " ✅ comme toi" : ""}</div>
                </div>
                <Badge tone="success">{m.rest} place{m.rest > 1 ? "s" : ""}</Badge>
              </div>
              {m.groups.map((g) => (
                <GroupRow key={g.id} g={g} mentorId={m.mentor_id} max={max} selected={selected(g.id)} onPick={() => onChange({ kind: "group", groupId: g.id, mentorId: m.mentor_id })} />
              ))}
            </div>
          ))}
        </section>
      )}

      <section className="stack-sm">
        <h3>{showMentors ? "Groupes qui attendent un mentor" : "Groupes qui attendent un mentor : choisis le tien"}</h3>
        {role === "mentor" && orphans.length > 0 && <p className="muted small">Ces bacheliers n'ont pas encore de mentor. Tu seras annoncé dans le groupe à ton arrivée.</p>}
        {orphans.length === 0 && <p className="muted small">Aucun groupe sans mentor pour l'instant.</p>}
        {orphans.map((g) => (
          <GroupRow key={g.id} g={g} mentorId={null} max={max} selected={selected(g.id)} onPick={() => onChange({ kind: "group", groupId: g.id, mentorId: null })} />
        ))}
      </section>

      {nothing ? (
        <section className="card card-sm card-flat stack-sm">
          <EmptyState icon="🌱" title="Aucun groupe disponible">Crée le tien : {role === "mentor" ? "il t'attendra avec tes futurs bacheliers." : "un mentor pourra l'animer ensuite."}</EmptyState>
          <div className="field">
            <label htmlFor="gname">Nom du groupe</label>
            <input id="gname" className="input" maxLength={nameMax} value={value?.kind === "new" ? value.name : ""} onChange={(e) => onChange({ kind: "new", name: e.target.value })} placeholder="Ex. Génie logiciel – promo 2026" />
          </div>
        </section>
      ) : (
        <p className="hint">La création d'un nouveau groupe n'est possible que lorsqu'aucun groupe n'est disponible.</p>
      )}
    </div>
  );
}
