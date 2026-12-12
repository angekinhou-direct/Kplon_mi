import { Link } from "react-router-dom";
import { SHORTCUTS } from "@/hooks/shortcuts";
import { HELP } from "./Help.utils";
import "./Help.css";

export default function Help() {
  return (
    <div className="container page narrow-lg stack-lg">
      <div className="page-head">
        <h1>Aide</h1>
        <Link to="/faq" className="btn btn-sm">Voir la FAQ</Link>
      </div>
      <div className="help-nav">
        {HELP.map((s) => (
          <a key={s.id} href={`#${s.id}`} className="btn btn-sm btn-soft">{s.icon} {s.title}</a>
        ))}
        <a href="#raccourcis" className="btn btn-sm btn-soft">⌨️ Raccourcis</a>
      </div>
      {HELP.map((s) => (
        <section key={s.id} id={s.id} className="card help-section">
          <h2>{s.icon} {s.title}</h2>
          <ul>
            {s.body.map((b) => (
              <li key={b}>{b}</li>
            ))}
          </ul>
        </section>
      ))}
      <section id="raccourcis" className="card help-section">
        <h2>⌨️ Raccourcis clavier</h2>
        <div className="shortcuts">
          {SHORTCUTS.map((g) => (
            <div key={g.group}>
              <h3>{g.group}</h3>
              <dl>
                {g.items.map((s) => (
                  <div className="shortcut" key={s.keys.join()}>
                    <dt>{s.keys.map((k, i) => (<span key={i}>{i > 0 && " puis "}<kbd>{k}</kbd></span>))}</dt>
                    <dd>{s.label}</dd>
                  </div>
                ))}
              </dl>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
