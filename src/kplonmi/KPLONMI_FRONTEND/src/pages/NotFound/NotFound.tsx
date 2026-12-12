import { Link } from "react-router-dom";
import { NOT_FOUND_TEXT } from "./NotFound.utils";
import "./NotFound.css";

export default function NotFound() {
  return (
    <div className="container notfound">
      <div className="notfound-code">404</div>
      <h1>Page introuvable</h1>
      <p className="muted">{NOT_FOUND_TEXT}</p>
      <Link to="/" className="btn btn-primary">Retour à l'accueil</Link>
    </div>
  );
}
