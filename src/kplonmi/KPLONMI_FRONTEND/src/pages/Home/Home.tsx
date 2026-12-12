import type React from "react";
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
            <h1 className="home-greet">Bonjour {user.username} 👋</h1>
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
    <>
      <section className="home-hero">
        <div className="container hero-grid">
          <div>
            <h1>Réussis ta première année, pas seul·e.</h1>
            <p className="hero-lead">{cfg.tagline} Un mentor et un petit groupe t'accompagnent de l'été avant la rentrée jusqu'aux partiels.</p>
            <div className="home-cta">
              <Link to="/signup" className="btn btn-primary btn-lg">Créer mon compte</Link>
              <Link to="/login" className="btn btn-lg">Me connecter</Link>
              {canInstall && <button className="btn btn-lg btn-ghost" onClick={install}>📲 Installer l'appli</button>}
            </div>
          </div>
          <div className="hero-chat" aria-hidden="true">
            <div className="hero-chat-head">
              <span className="group-icon">👥</span>
              <div>
                <div className="strong">Groupe Maths-Info</div>
                <div className="muted xs">1 mentor · 6 bacheliers</div>
              </div>
            </div>
            <div className="hero-chat-body">
              <div className="hero-msg" style={{ "--i": 0 } as React.CSSProperties}>
                <span className="avatar avatar-sm"><span className="avatar-fallback">AM</span></span>
                <div className="bubble"><span className="who">Amina · mentor</span>Bienvenue ! Posez-moi toutes vos questions sur les TD. 😊</div>
              </div>
              <div className="hero-msg mine" style={{ "--i": 1 } as React.CSSProperties}>
                <div className="bubble">Comment organiser mes révisions de partiels ?</div>
              </div>
              <div className="hero-msg" style={{ "--i": 2 } as React.CSSProperties}>
                <span className="avatar avatar-sm"><span className="avatar-fallback">AM</span></span>
                <div className="bubble"><span className="who">Amina · mentor</span>Je t'ai ajouté mes fiches dans le hub 📚</div>
              </div>
              <div className="hero-msg" style={{ "--i": 3 } as React.CSSProperties}>
                <span className="avatar avatar-sm"><span className="avatar-fallback">KO</span></span>
                <span className="hero-typing"><i /><i /><i /></span>
              </div>
            </div>
          </div>
        </div>
      </section>
      <div className="container page stack-lg">
        <div className="grid grid-2">
          {FEATURES.map((f) => (
            <div key={f.title} className="card home-feature">
              <div className="home-icon">{f.icon}</div>
              <h3>{f.title}</h3>
              <p className="muted mb-0">{f.text}</p>
            </div>
          ))}
        </div>
        <div className="card">
          <h2>Comment ça marche ?</h2>
          <ol className="home-steps">
            {STEPS.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ol>
        </div>
      </div>
    </>
  );
}
