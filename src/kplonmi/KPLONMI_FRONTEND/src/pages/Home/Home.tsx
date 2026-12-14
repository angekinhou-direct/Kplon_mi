import { Link } from "react-router-dom";
import { useInstall } from "@/hooks/useInstall";
import { useAuth } from "@/context/AuthContext";
import { getConfig } from "@/config/config";
import { ROLE_LABEL } from "@/api/format";
import { FEATURES, STEPS, quickLinks } from "./Home.utils";
import "./Home.css";

export default function Home() {
  const { user } = useAuth();
  const cfg = getConfig();
  const { canInstall, install } = useInstall();

  if (user) {
    return (
      <div className="container page stack-lg">
        <div className="page-head">
          <div>
            <h1>Bonjour {user.username}</h1>
            <p className="muted mb-0">Connecté en tant que {ROLE_LABEL[user.acount_type]} · {cfg.projectName}</p>
          </div>
        </div>
        <nav className="quick-list" aria-label="Accès rapides">
          {quickLinks(user.acount_type).map((q) => (
            <Link key={q.to} to={q.to} className="quick-item">
              <strong>{q.label}</strong>
              <span className="muted small">{q.hint}</span>
            </Link>
          ))}
        </nav>
        <p className="muted small">
          Astuce : appuie sur <kbd>?</kbd> pour voir tous les raccourcis clavier.
        </p>
      </div>
    );
  }

  return (
    <>
      <section className="home-hero">
        <div className="container hero-grid">
          <div className="hero-text">
            <h1>Un étudiant de ta filière t'aide à réussir ta première année.</h1>
            <p className="hero-lead">
              Tu rejoins un groupe de 5 à 7 bacheliers, guidé par un mentor qui a déjà validé sa première année.
              Du dernier été avant la rentrée jusqu'aux partiels.
            </p>
            <div className="home-cta">
              <Link to="/signup" className="btn btn-primary btn-lg">Créer mon compte</Link>
              <Link to="/login" className="btn btn-lg">Me connecter</Link>
              {canInstall && <button className="btn btn-lg btn-ghost" onClick={install}>Installer l'appli</button>}
            </div>
          </div>
          <figure className="hero-figure">
            <img src="/logo-mark.png" width={343} height={345} alt="Deux personnes gravissent une pente : l'une tend la main à l'autre." />
          </figure>
        </div>
      </section>

      <section className="home-section"><div className="container home-split">
        <h2>Comment ça marche</h2>
        <ol className="home-steps">
          {STEPS.map((s) => (
            <li key={s}>{s}</li>
          ))}
        </ol>
      </div></section>

      <section className="home-section"><div className="container home-split">
        <h2>Ce que tu trouves dans l'appli</h2>
        <dl className="home-features">
          {FEATURES.map((f) => (
            <div key={f.title}>
              <dt>{f.title}</dt>
              <dd>{f.text}</dd>
            </div>
          ))}
        </dl>
      </div></section>

      <section className="home-final">
        <div className="container home-final-inner">
          <p>Tu entres à l'université cette année ? Ton groupe t'attend.</p>
          <Link to="/signup" className="btn btn-primary btn-lg">Créer mon compte</Link>
        </div>
      </section>
    </>
  );
}
