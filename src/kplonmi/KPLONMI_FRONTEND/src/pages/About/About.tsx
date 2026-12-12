import { getConfig } from "@/config/config";
import { facts } from "./About.utils";
import "./About.css";

export default function About() {
  const cfg = getConfig();
  return (
    <div className="container page narrow-lg stack-lg">
      <h1>À propos</h1>
      <div className="card">
        <h2>{cfg.projectName}</h2>
        <p>
          {cfg.projectName} est une plateforme de mentorat qui met en relation les nouveaux bacheliers admis à l'université avec des
          mentors : des étudiants qui ont déjà validé leur première année dans la même filière. L'accompagnement dure des vacances
          précédant la rentrée jusqu'à la fin de la première année.
        </p>
        <p className="mb-0">L'objectif : réduire l'incertitude des premiers mois grâce à un repère humain, en petit groupe, animé par un pair.</p>
      </div>
      <div className="card">
        <h3>Nos principes</h3>
        <ul>
          <li><strong>Anonymat</strong> : seuls le nom d'utilisateur et la photo sont publics.</li>
          <li><strong>Données minimales</strong> : on ne collecte que le nécessaire, et rien n'est revendu.</li>
          <li><strong>Mobile d'abord</strong> : pensé pour un téléphone et une connexion fragile.</li>
        </ul>
      </div>
      <div className="card">
        <h3>Informations</h3>
        <dl className="about-facts">
          {facts(cfg.projectName).map((f) => (
            <div key={f.label}><dt>{f.label}</dt><dd>{f.value}</dd></div>
          ))}
        </dl>
        {cfg.supportEmail && <p className="mt-4 mb-0">Contact : <a href={`mailto:${cfg.supportEmail}`}>{cfg.supportEmail}</a></p>}
      </div>
    </div>
  );
}
