import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { useTheme, THEMES } from "@/context/ThemeContext";
import { getConfig } from "@/config/config";
import { useHotkeys } from "@/hooks/useHotkeys";
import Avatar from "./Avatar";
import Icon from "./Icons";
import { useUnread } from "@/context/UnreadContext";
import { useInstall } from "@/hooks/useInstall";
import ShortcutsModal from "./ShortcutsModal";
import "./Layout.css";

export default function Layout() {
  const { user, signOut, isAdmin } = useAuth();
  const { total } = useUnread();
  const { canInstall, install } = useInstall();
  const badge = total > 0 ? <span className="nav-badge" aria-label={`${total} message${total > 1 ? "s" : ""} non lu${total > 1 ? "s" : ""}`}>{total > 99 ? "99+" : total}</span> : null;
  const { choice, setTheme, cycle } = useTheme();
  const nav = useNavigate();
  const loc = useLocation();
  const [menu, setMenu] = useState(false);
  const [help, setHelp] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const name = getConfig().projectName;

  useEffect(() => setMenu(false), [loc.pathname]);
  useEffect(() => {
    const close = (e: MouseEvent) => menuRef.current && !menuRef.current.contains(e.target as Node) && setMenu(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  const go = (path: string, needAuth = true) => () => nav(needAuth && !user ? "/login" : path);
  useHotkeys({
    "?": () => setHelp((v) => !v),
    t: cycle,
    "/": () => document.querySelector<HTMLInputElement>("[data-search]")?.focus(),
    "g h": go("/", false),
    "g c": go("/conversations"),
    "g p": go("/public"),
    "g q": go("/questionnaires"),
    "g n": go("/questionnaires/new"),
    "g d": go("/dashboard"),
    "g u": go("/profile"),
    "g a": go(isAdmin ? "/admin" : "/"),
    "g i": go("/help", false),
    "g f": go("/faq", false),
  });

  const link = ({ isActive }: { isActive: boolean }) => `nav-link ${isActive ? "is-active" : ""}`;

  return (
    <div className="shell">
      <a href="#main" className="skip-link">
        Aller au contenu
      </a>
      <header className="topbar">
        <div className="container topbar-inner">
          <Link to="/" className="brand">
            <img className="brand-wordmark brand-wordmark--light" src="/logo-wordmark.png" alt={name} />
            <img className="brand-wordmark brand-wordmark--dark" src="/logo-wordmark-dark.png" alt="" aria-hidden="true" />
          </Link>

          <nav className="nav-desktop" aria-label="Navigation principale">
            <NavLink to="/" end className={link}>
              Accueil
            </NavLink>
            {user && (
              <>
                <NavLink to="/conversations" className={link}>
                  Conversations{badge}
                </NavLink>
                <NavLink to="/public" className={link}>
                  Hub public
                </NavLink>
                <NavLink to="/questionnaires" className={link}>
                  Questionnaires
                </NavLink>
                <NavLink to="/dashboard" className={link}>
                  Tableau de bord
                </NavLink>
                {isAdmin && (
                  <NavLink to="/admin" className={link}>
                    Admin
                  </NavLink>
                )}
              </>
            )}
            <NavLink to="/help" className={link}>
              Aide
            </NavLink>
          </nav>

          <div className="topbar-actions">
            <button className="btn btn-ghost btn-icon kbd-btn" onClick={() => setHelp(true)} aria-label="Raccourcis clavier" title="Raccourcis (?)">
              <Icon name="keyboard" size={20} />
            </button>
            {user ? (
              <div className="usermenu" ref={menuRef}>
                <button className="usermenu-btn" onClick={() => setMenu((v) => !v)} aria-haspopup="menu" aria-expanded={menu}>
                  <Avatar path={user.profile_path} name={user.username} size="sm" />
                  <span className="usermenu-name">{user.username}</span>
                </button>
                {menu && (
                  <div className="menu" role="menu">
                    <Link role="menuitem" to="/profile">
                      <Icon name="user" size={18} />
                      Mon profil
                    </Link>
                    <Link role="menuitem" to="/dashboard">
                      <Icon name="dash" size={18} />
                      Tableau de bord
                    </Link>
                    <div className="menu-sep" />
                    <div className="menu-label">Thème</div>
                    <div className="theme-grid">
                      <button className={`theme-dot ${choice === "auto" ? "is-active" : ""}`} onClick={() => setTheme("auto")} title="Automatique">
                        A
                      </button>
                      {THEMES.map((t) => (
                        <button
                          key={t.id}
                          className={`theme-dot ${choice === t.id ? "is-active" : ""}`}
                          style={{ background: t.swatch }}
                          onClick={() => setTheme(t.id)}
                          title={t.label}
                          aria-label={`Thème ${t.label}`}
                        />
                      ))}
                    </div>
                    <div className="menu-sep" />
                    {canInstall && (
                      <button role="menuitem" onClick={() => { setMenu(false); install(); }}>
                        <Icon name="install" size={18} />
                        Installer l'appli
                      </button>
                    )}
                    <Link role="menuitem" to="/faq">
                      <Icon name="help" size={18} />
                      FAQ
                    </Link>
                    <Link role="menuitem" to="/about">
                      <Icon name="info" size={18} />
                      À propos
                    </Link>
                    <button
                      role="menuitem"
                      onClick={() => {
                        signOut();
                        nav("/");
                      }}
                    >
                      <Icon name="logout" size={18} />
                      Déconnexion
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <>
                <button className="btn btn-ghost btn-icon theme-cycle" onClick={cycle} aria-label="Changer de thème" title="Changer de thème (t)">
                  <Icon name="palette" size={20} />
                </button>
                <select className="theme-select" value={choice} onChange={(e) => setTheme(e.target.value as any)} aria-label="Thème">
                  <option value="auto">Thème auto</option>
                  {THEMES.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.label}
                    </option>
                  ))}
                </select>
                <Link to="/login" className="btn btn-sm">
                  Connexion
                </Link>
                <Link to="/signup" className="btn btn-sm btn-primary">
                  S'inscrire
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main id="main" className="main">
        <Outlet />
      </main>

      <footer className="footer">
        <div className="container footer-inner">
          <span>
            © {new Date().getFullYear()} {name}
          </span>
          <nav aria-label="Liens utiles">
            <Link to="/help">Aide</Link>
            <Link to="/faq">FAQ</Link>
            <Link to="/about">À propos</Link>
          </nav>
        </div>
      </footer>

      {user && (
        <nav className="nav-mobile" aria-label="Navigation mobile">
          <NavLink to="/" end className={link}>
            <Icon name="home" />Accueil
          </NavLink>
          <NavLink to="/conversations" className={link}>
            <span className="nav-ico"><Icon name="chat" />{badge}</span>Messages
          </NavLink>
          <NavLink to="/public" className={link}>
            <Icon name="hub" />Public
          </NavLink>
          <NavLink to="/questionnaires" className={link}>
            <Icon name="quiz" />Questions
          </NavLink>
          <NavLink to={isAdmin ? "/admin" : "/dashboard"} className={link}>
            <Icon name={isAdmin ? "admin" : "dash"} />
            {isAdmin ? "Admin" : "Suivi"}
          </NavLink>
          <NavLink to="/profile" className={link}>
            <Icon name="user" />Profil
          </NavLink>
        </nav>
      )}

      <ShortcutsModal open={help} onClose={() => setHelp(false)} />
    </div>
  );
}
