import type React from "react";
import { Link } from "react-router-dom";
import { useInstall } from "@/hooks/useInstall";
import { useAuth } from "@/context/AuthContext";
import { getConfig } from "@/config/config";
import { ROLE_LABEL } from "@/api/format";
import Icon from "@/components/Icons";
import { quickLinks } from "./Home.utils";
import "./Home.css";

const UNIVERSITIES = [
  { code: "UAC", city: "Abomey-Calavi" },
  { code: "UNA", city: "Porto-Novo" },
  { code: "UP", city: "Parakou" },
  { code: "UNSTIM", city: "Abomey" },
];

const PROCESS_STEPS = [
  {
    num: "1",
    title: "Crée ton profil",
    text: "Dis-nous ton université et ta filière. UAC, UNA, UP, UNSTIM... On couvre les universités publiques du Bénin.",
    badge: "Choix de 45+ filières académiques",
    icon: "school" as const,
  },
  {
    num: "2",
    title: "Rejoins ton groupe",
    text: "On t'associe à un groupe de 5 à 7 bacheliers avec un mentor qui a validé la même filière que toi.",
    badge: "Cohortes à taille humaine",
    icon: "groups" as const,
  },
  {
    num: "3",
    title: "Échange et apprends",
    text: "Pose tes questions, reçois des conseils et accède aux annales et fiches de révision dans le hub.",
    badge: "Suivi continu jusqu'aux partiels",
    icon: "chat" as const,
  },
];

export default function Home() {
  const { user } = useAuth();
  const cfg = getConfig();
  const { canInstall, install } = useInstall();

  if (user) {
    return (
      <div className="container page stack-lg">
        <div className="page-head">
          <div>
            <h1 className="home-greet">Bonjour {user.username}</h1>
            <p className="muted mb-0">Connecté en tant que {ROLE_LABEL[user.acount_type]} · {cfg.projectName}</p>
          </div>
        </div>
        <div className="grid grid-auto">
          {quickLinks(user.acount_type).map((q) => (
            <Link key={q.to} to={q.to} className="card card-clickable home-quick">
              <div className="home-icon">{q.icon}</div>
              <h3>{q.label}</h3>
              <p className="muted small mb-0">{q.hint}</p>
            </Link>
          ))}
        </div>
        <p className="muted small">
          Astuce : appuie sur <kbd>?</kbd> pour voir tous les raccourcis clavier.
        </p>
      </div>
    );
  }

  return (
    <div className="home-landing">
      {/* HERO */}
      <section className="home-hero">
        <div className="container hero-grid">
          <div className="hero-copy">
            <div className="hero-pill">
              <span className="hero-dot" aria-hidden="true" />
              <span>Rentrée Universitaire Bénin</span>
            </div>
            <h1>
              <span className="accent">L'université</span> c'est beaucoup plus facile quand quelqu'un{" "}
              <span className="accent">t'apprend comment faire</span>
            </h1>
            <p className="hero-lead">
              Trouve un mentor étudiant dans ta filière au Bénin. Il a déjà fait la L1, il connaît les galères, les
              difficultés, les astuces et il est là pour t'éviter les mêmes erreurs.
            </p>
            <div className="home-cta">
              <Link to="/signup?role=mentore" className="btn btn-primary btn-lg">
                <span>Je suis Nouveau Bachelier</span>
                <Icon name="arrowRight" size={18} />
              </Link>
              <Link to="/signup?role=mentor" className="btn btn-lg hero-btn-secondary">
                Je veux être Mentor
              </Link>
              {canInstall && (
                <button className="btn btn-lg btn-ghost" onClick={install}>
                  <Icon name="install" size={18} />
                  <span>Installer l'appli</span>
                </button>
              )}
            </div>
            <div className="hero-proof">
              <div className="proof-avatars" aria-hidden="true">
                <span className="proof-av av-1">KA</span>
                <span className="proof-av av-2">CD</span>
                <span className="proof-av av-3">MA</span>
                <span className="proof-av av-4">+140</span>
              </div>
              <div className="proof-meta">
                <div className="proof-stars">
                  <Icon name="star" size={15} />
                  <Icon name="star" size={15} />
                  <Icon name="star" size={15} />
                  <Icon name="star" size={15} />
                  <Icon name="star" size={15} />
                  <strong>4.9/5</strong>
                </div>
                <span>Plusieurs bacheliers déjà accompagnés</span>
              </div>
            </div>
          </div>

          <div className="hero-chat-wrap">
            <div className="hero-float-badge">
              <Icon name="school" size={18} />
              <span>IFRI · L2 Major</span>
            </div>
            <div className="hero-chat" aria-hidden="true">
              <div className="hero-chat-head">
                <span className="group-icon">
                  <Icon name="groups" size={22} />
                </span>
                <div className="grow">
                  <div className="hero-chat-title">
                    <strong>Groupe 1</strong>
                    <span className="verified-tag">Validé</span>
                  </div>
                  <div className="muted xs">10 membres · IFRI - UAC</div>
                  <div className="mentor-sub">Mentor : Kossi AGOSSOU (L2)</div>
                </div>
              </div>
              <div className="hero-chat-body">
                <div className="hero-msg mine" style={{ "--i": 0 } as React.CSSProperties}>
                  <div className="bubble">
                    <span className="who">Caroline (Nouveau Bac D)</span>
                    Bonjour à tous ! J'ai eu le BAC D cette année et je suis inscrite à l'IFRI en Génie Logiciel.
                  </div>
                </div>
                <div className="hero-msg" style={{ "--i": 1 } as React.CSSProperties}>
                  <span className="avatar avatar-sm"><span className="avatar-fallback">M</span></span>
                  <div className="bubble">
                    <span className="who">Malik</span>
                    Salut ici ! Bac C pour moi, pareil en GL. Très soulagé qu'on ait un mentor attitré avant la rentrée.
                  </div>
                </div>
                <div className="hero-msg" style={{ "--i": 2 } as React.CSSProperties}>
                  <span className="avatar avatar-sm"><span className="avatar-fallback">K</span></span>
                  <div className="bubble">
                    <span className="who">Kossi (Mentor L2)</span>
                    Bonsoir et félicitations ! Je vous prépare la liste des polycopiés et les 3 matières pièges du 1er semestre.
                  </div>
                </div>
                <div className="hero-msg" style={{ "--i": 3 } as React.CSSProperties}>
                  <span className="muted xs">Malik écrit</span>
                  <span className="hero-typing"><i /><i /><i /></span>
                </div>
              </div>
              <div className="hero-chat-foot">
                <span className="hero-chat-input">Pose une question à Kossi…</span>
                <span className="hero-chat-send"><Icon name="send" size={16} /></span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* UNIVERSITÉS PARTENAIRES */}
      <section className="home-strip">
        <div className="container strip-inner">
          <div className="strip-label">
            <Icon name="school" size={20} />
            <span>Universités Nationales Partenaires</span>
          </div>
          <div className="strip-items">
            {UNIVERSITIES.map((u) => (
              <div key={u.code} className="strip-chip">
                <strong>{u.code}</strong>
                <span>{u.city}</span>
              </div>
            ))}
            <span className="strip-extra">+ IFRI · FSS · FAST · ENEAM · FASEG</span>
          </div>
        </div>
      </section>

      {/* 3 ÉTAPES */}
      <section className="container home-section">
        <div className="section-head">
          <span className="section-kicker">Méthodologie simple</span>
          <h2>Commence en 3 étapes</h2>
          <p className="muted">Pas de prise de tête. Tu t'inscris, on te trouve un mentor, et c'est parti.</p>
        </div>
        <div className="grid grid-3">
          {PROCESS_STEPS.map((s) => (
            <div key={s.num} className="card step-card">
              <div>
                <div className="step-num">{s.num}</div>
                <h3>{s.title}</h3>
                <p className="muted small mb-0">{s.text}</p>
              </div>
              <div className="step-foot">
                <Icon name={s.icon} size={18} />
                <span>{s.badge}</span>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* ENCADREMENT & BENTO MENTORS */}
      <section className="home-band">
        <div className="container band-grid">
          <div className="stack">
            <span className="section-kicker">Un encadrement fraternel</span>
            <h2>Des aînés qui sont passés par là l'année dernière.</h2>
            <p className="muted">
              À l'université au Bénin, la majorité des difficultés en première année viennent du manque de repères, des
              mauvais choix de supports et du stress des examens d'amphi. Les mentors KPLON MI sont sélectionnés pour
              leur pédagogie et leurs résultats validés.
            </p>
            <div className="stack-sm">
              <div className="pillar">
                <span className="pillar-ico"><Icon name="shield" size={18} /></span>
                <div>
                  <strong>Mentors rigoureusement vérifiés</strong>
                  <p className="muted small mb-0">Parcours L1 validés dans les universités et filières ciblées.</p>
                </div>
              </div>
              <div className="pillar">
                <span className="pillar-ico"><Icon name="hub" size={18} /></span>
                <div>
                  <strong>Banque d'annales &amp; fiches</strong>
                  <p className="muted small mb-0">Accès direct aux anciens sujets, TD corrigés et fiches de révision dans le hub.</p>
                </div>
              </div>
            </div>
          </div>
          <div className="grid grid-2 bento-grid">
            <div className="card mentor-card">
              <div className="row">
                <span className="mentor-monogram m-1">KA</span>
                <div>
                  <strong className="block">Kossi AGOSSOU</strong>
                  <span className="xs mentor-role">L2 Génie Logiciel · IFRI UAC</span>
                </div>
              </div>
              <p className="muted small italic mb-0">
                « J'ai vu tellement de camarades lâcher à cause des modules de C++ et d'Algèbre. Mon rôle : les préparer dès le jour 1. »
              </p>
            </div>
            <div className="card mentor-card">
              <div className="row">
                <span className="mentor-monogram m-2">FA</span>
                <div>
                  <strong className="block">Fadila ALAPINI</strong>
                  <span className="xs mentor-role">L2 Médecine · FSS Cotonou</span>
                </div>
              </div>
              <p className="muted small italic mb-0">
                « En médecine, le rythme est intense. Je transmets mes fiches d'Anatomie et mes plannings de révision. »
              </p>
            </div>
            <div className="card stat-highlight">
              <div className="stat-big">94.2%</div>
              <p className="small mb-0">Taux de validation au 1er semestre des bacheliers mentorés</p>
            </div>
            <div className="card stat-plain">
              <div className="stat-big">&lt; 15 min</div>
              <p className="muted small mb-0">Délai moyen de réponse des mentors dans les groupes</p>
            </div>
          </div>
        </div>
      </section>

      {/* TARIFS & FORMULES */}
      <section className="container home-section" id="tarifs">
        <div className="section-head">
          <span className="section-kicker">Tarifs &amp; Formules</span>
          <h2>Un investissement adapté aux réalités des familles</h2>
          <p className="muted">Moins cher qu'une heure de répétiteur privé. Choisis ta formule dès l'inscription.</p>
        </div>
        <div className="grid grid-3 pricing-grid">
          <div className="card pricing-card">
            <div>
              <div className="row-between mb-2">
                <strong>Gratuit</strong>
                <span className="badge">Découverte</span>
              </div>
              <p className="muted small">Pour découvrir la plateforme et obtenir les informations essentielles sur ta rentrée.</p>
              <div className="price-row">
                <span className="price-val">0</span>
                <span className="price-unit">FCFA</span>
                <span className="muted xs">/ essai</span>
              </div>
              <ul className="price-list">
                <li><Icon name="check" size={16} /> Accès au hub public &amp; fiches L1</li>
                <li><Icon name="check" size={16} /> Communautés d'entraide</li>
                <li><Icon name="check" size={16} /> Questionnaires mensuels</li>
              </ul>
            </div>
            <Link to="/signup?role=mentore" className="btn btn-block">Commencer gratuitement</Link>
          </div>

          <div className="card pricing-card is-featured">
            <div>
              <div className="row-between mb-2">
                <strong>Cohorte (5 à 7 étudiants)</strong>
                <span className="badge badge-primary">Recommandée</span>
              </div>
              <p className="muted small">Un mentor L2 dédié à ton petit groupe, échanges réguliers et révisions communes.</p>
              <div className="price-row">
                <span className="price-val">500</span>
                <span className="price-unit">FCFA</span>
                <span className="muted xs">/ mois</span>
              </div>
              <ul className="price-list">
                <li><Icon name="check" size={16} /> Groupe de 5 à 7 bacheliers</li>
                <li><Icon name="check" size={16} /> Mentor de ta filière attitré</li>
                <li><Icon name="check" size={16} /> Annales &amp; corrigés du groupe</li>
              </ul>
            </div>
            <Link to="/signup?role=mentore" className="btn btn-primary btn-block">Choisir cette formule</Link>
          </div>

          <div className="card pricing-card">
            <div>
              <div className="row-between mb-2">
                <strong>Premium</strong>
                <span className="badge">Accompagnement +</span>
              </div>
              <p className="muted small">Suivi renforcé, prioritaire dans les échanges et ressources complètes de préparation.</p>
              <div className="price-row">
                <span className="price-val">700</span>
                <span className="price-unit">FCFA</span>
                <span className="muted xs">/ mois</span>
              </div>
              <ul className="price-list">
                <li><Icon name="check" size={16} /> Tout le suivi Cohorte inclus</li>
                <li><Icon name="check" size={16} /> Relecture &amp; conseils personnalisés</li>
                <li><Icon name="check" size={16} /> Support prioritaire avant partiels</li>
              </ul>
            </div>
            <Link to="/signup?role=mentore" className="btn btn-block">Choisir Premium</Link>
          </div>
        </div>
      </section>
    </div>
  );
}
