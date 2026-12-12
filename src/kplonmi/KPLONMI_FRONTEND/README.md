# KPLON MI — Frontend (React + Vite + TypeScript)

CSS écrit à la main, sans bibliothèque d'interface. Seules dépendances : `react`, `react-dom`, `react-router-dom`.

## Lancer
```bash
cd kplonmi/KPLONMI_FRONTEND
npm install
npm run build        # produit dist/ : le backend le sert tout seul (http://127.0.0.1:8080)
npm run dev          # développement : http://localhost:5173 (relaie /api vers le port 8080)
```
Le backend cherche le build dans `kplonmi/KPLONMI_FRONTEND/dist` (réglage `frontend_config.py`).

## Configuration — `public/config.json` (modifiable sans recompiler)
| Clé | Rôle |
|---|---|
| `projectName` | nom affiché partout |
| `apiUrl`, `apiPort` | serveur de l'API. **Absents ou vides : les requêtes deviennent simplement `/api/...`** |
| `apiPrefix` | préfixe des routes (`/api`) |
| `allowAdminSignup` | `true` active la page cachée `/admin/setup` (création de l'admin, une seule fois) |

Connexion de l'admin : page de connexion normale, case « Accès administrateur » (ou `Ctrl+Maj+A`, ou `/login?admin`).

## Organisation
```
src/
  api/http.ts        fetchGet et fetchPost (la base), fetchPostAuth / fetchUpload / fetchBlob construits autour
  api/session.ts     token + callApi : lance l'appel, recharge le token s'il est expiré, réessaie une fois
  styles/indice.css  CSS global (variables, thèmes, composants) : les autres CSS s'appuient dessus
  pages/<Page>/      <Page>.tsx  <Page>.utils.ts (fonctions, basées sur api/)  <Page>.types.ts  <Page>.css
  realtime/          WebSocket (ticket, reconnexion automatique, file d'attente hors ligne)
```
Polices : Bricolage Grotesque (titres) et Figtree (texte), installées via `@fontsource-variable/*` (aucune requête externe). Pour les changer : `--font-display` / `--font` dans `indice.css` + les imports de `src/main.tsx`.
Design : tout passe par les variables de `indice.css` (couleurs, dégradé de marque `--grad`, halos `--mesh-1/2`, rayons, ombres).
Thèmes : clair, sombre, océan, forêt, aurore, contraste élevé, automatique. Pour en ajouter un : un bloc `[data-theme="..."]`
dans `indice.css` + une ligne dans `context/ThemeContext.tsx`.

## Pages
| Route | Page | Accès |
|---|---|---|
| `/` | Accueil (liens rapides si connecté) | tous |
| `/login`, `/signup`, `/reset` | Connexion (+ accès admin) ; inscription en 4 étapes avec mentors/groupes disponibles ; mot de passe oublié, changer une phrase secrète, retrouver une question secrète | public |
| `/admin/setup` | Création du compte admin (cachée, `allowAdminSignup` + aucun admin existant) | public, cachée |
| `/profile`, `/profile/:id` | Mon profil modifiable (touche `E`), sécurité (mot de passe, phrases, questions secrètes), suppression ; profil public des autres | connecté |
| `/public` | Hub public : tout le monde lit et publie | connecté |
| `/conversations` | Groupes, communautés, messages privés. Onglets **Discussion** et **Hub** (groupe/communauté : documents du hub + fichiers de la discussion) ou **Fichiers** (conversation privée) | connecté |
| `/questionnaires`, `/questionnaires/new` | Répondre, gérer, résultats ; créer (mentor : son groupe ; admin : groupe ou public) | connecté ; création : mentor, admin |
| `/dashboard` | Statistiques selon le rôle | connecté |
| `/admin` | Vue d'ensemble, utilisateurs, groupes (créer, attribuer, déplacer, supprimer), hubs, questionnaires | admin |
| `/help`, `/faq`, `/about` | Aide, FAQ, à propos | tous |

## Comportements à connaître
- **Token** : valable 1 h, rechargé automatiquement (avant l'appel s'il expire dans moins d'une minute, ou après un `TOKEN_EXPIRED`). Si le rechargement échoue, retour à la connexion.
- **Messages** : envoi par WebSocket ; hors ligne, ils restent « en attente » et repartent seuls (reconnexion en 1 s, 2 s… 20 s max).
- **Dates** : le backend envoie parfois sans fuseau ; `parseDate()` (`api/format.ts`) les lit comme de l'UTC.
- **Limite de débit** : par utilisateur connecté côté backend (`utils/limiter.py`).
- **Fichiers protégés** : téléchargés en `blob` via `POST /core/download` ; les photos de profil passent par la route publique `/auth/avatar/{nom}`.

## Pistes pour reprendre (non faites)
- Sortir la logique des `.tsx` (états, gestionnaires, `try/catch`) dans un hook `use<Page>.ts` par page ; seul `Conversations/useChat.ts` le fait.
- Remplacer les quelques `style={{...}}` restants par des classes dans les `.css`.
- Déplacer les fonctions partagées entre pages dans `src/api/` (`accountSecrets.ts` le fait déjà ; restent `Admin` → `Conversations.utils`, `AdminSetup` → `Signup.utils`) et sortir `AdminView` de `Dashboard.tsx`.
- Signaler un message (cahier des charges) : pas de route backend, donc pas d'interface.

## Raccourcis
`?` liste complète · `g` puis `h c p q n d u a i f` pour naviguer · `t` thème · `/` recherche · `Alt+↑/↓` conversation suivante/précédente.

## Test de la couche réseau (facultatif)
`scripts/smoke.ts` exécute une soixantaine de vérifications contre un backend lancé sur une base vide (voir l'en-tête du fichier ; `npm i --no-save tsx`).

## Ajouts récents
- Pastille de messages non lus (navigation + titre de l'onglet) : `src/context/UnreadContext.tsx`.
- Squelettes de chargement : composant `<Loading variant="list|cards|chat|stats|profile|page" />` dans `components/Ui.tsx`.
- Messages : bouton « ↓ nouveaux messages », toucher un message → Copier / Citer.
- Confettis : `components/confetti.ts` (inscription, questionnaire envoyé, mentor qui rejoint un groupe).
- PWA (appli installable, ouverture hors ligne) : `public/manifest.json`, `public/sw.js`, `public/icons/`. Le service worker n'est actif que dans la version construite (`npm run build`), jamais en `npm run dev`. Il ne met jamais l'API en cache. Après un déploiement qui doit forcer la mise à jour du cache, changer `VERSION` dans `sw.js`. Si le nom du projet change, modifier aussi `manifest.json` et `index.html`.
