# Erreurs backend trouvées (et corrigées) — kplonmi

Trouvées en lisant tout le backend puis en lançant **la vraie application** (les tests existants
passaient quand même : voir bug 1). Chaque point dit où, quel symptôme, et ce qui a été fait.

## 🔴 Bloquants (l'application ne pouvait pas fonctionner)

**1. Aucun token de login n'était accepté** — `api/_state.py`, `api/state.py`
La clé qui *signe* le token (`ADMIN_JWT_KEYS`) et celle qui le *vérifie* (`ADMIN_JWT_KEYS_ENV`, c'est-à-dire le **nom**
de la variable d'environnement !) étaient différentes. Résultat : après un login réussi, toutes les routes `/api/core/*`
répondaient `401 Token invlide`. Les tests passaient car ils fabriquent leurs tokens avec `get_auth_depends().key`.
→ Les deux utilisent maintenant `ADMIN_JWT_KEYS`. Test de non-régression : `tests/test_auth_keys.py`.

**2. La clé JWT venait de la mauvaise variable et changeait à chaque démarrage** — `api/_state.py`
Elle était lue dans `KPLONMI_ADMIN_SECRET_KEY` (la clé admin) au lieu de `KPLONMI_ADMIN_JWT_KEYS_ENV`, puis hachée avec
bcrypt (sel aléatoire) : nouvelle clé à chaque démarrage, donc tous les tokens invalidés au redémarrage (et incompatible
avec plusieurs workers). → SHA-256 déterministe de la bonne variable.

**3. Impossible de créer ou connecter l'admin** — `api/_state.py`, `api/auth_router.py`
`checkpw(mot_de_passe_saisi, bcrypt(sha256(clé).digest()))` compare un texte tapé à 32 octets bruts : jamais égal.
Si la clé fait plus de 72 octets (la tienne : 86), bcrypt lève `ValueError` → erreur 500.
→ `check_admin_password()` compare `sha256(saisie).hexdigest()` (64 caractères) et ne lève jamais.

**4. Durée du token : 60 h au lieu de 1 h** — `utils/jwt_utils.py`
`timedelta(minutes=exp)` avec `TOKEN_LIFETIME = 3600` (secondes). → `seconds=`.

**5. Le refresh refusait les tokens expirés** — `api/auth_router.py`
`/token/refresh` vérifiait l'expiration, donc ne pouvait rafraîchir… que des tokens encore valides.
→ Il accepte un token à signature valide expiré depuis moins de `TOKEN_REFRESH_GRACE` (7 jours, dans `config.py`).

**6. L'inscription ne pouvait pas afficher les mentors disponibles** — `api/router.py`
`/group/list_available_mentors` et `/group/list_without_mentor` exigent un token… qu'on n'a pas avant de s'inscrire.
→ Nouvelle route publique `POST /api/auth/signup_options` (profils publics seulement : username, photo, filière, rôle).

## 🟠 Sécurité et confidentialité

**7. Fuite de données à un anonyme** — `api/auth_router.py` (`GroupsAvailable`)
La réponse d'inscription contenait l'objet utilisateur brut des mentors : email, téléphone, **questions secrètes**.
→ Profils publics seulement.

**8. Lecture de fichiers hors du dossier + fichiers statiques remplacés** — `api/main_api.py` (`catch_all`)
`os.path.join(BUILD_DIR, "build/../../../.env")` sans contrôle : sous Windows (ou si un dossier `build/` existe) on pouvait
lire `kplonmi/.env`. Et `config.json` / `favicon` à la racine du build renvoyaient `index.html`.
→ Tout passe par `safe_file()` ; chemins avec `..` refusés ; un fichier absent donne un vrai 404.

**9. Hubs : lecture et publication sans contrôle** — `api/router.py`
N'importe quel connecté pouvait lister/lire le hub de n'importe quel groupe et y publier.
→ Règle (la tienne) : **hub public ouvert à tous** (lecture et publication) ; **hub de groupe : membres et admin** ;
**communauté : tous les membres du rôle** (+ admin).

**9 bis. `/download` sans contrôle d'accès** — `api/router.py`
Tout connecté pouvait télécharger tout fichier dont il connaissait le nom. → Profil et hub public : tout connecté ;
hub de groupe et fichiers de discussion de groupe : membres + admin ; **conversation privée : les deux participants
seulement** ; fichier sans ligne en base : admin.

**9 ter. `/question/get` et `/question/list` sans contrôle** — `api/router.py`
→ Public : tout le monde ; ciblé sur un groupe : membres du groupe, auteur, admin (la liste est filtrée de même).
Les résultats restent réservés à l'auteur et à l'admin ; aucune route ne renvoie de réponse individuelle.

**9 quater. Le dashboard mentor affichait la satisfaction de questionnaires qu'il n'avait pas écrits** — `api/extra_router.py`
(Introduit par mon propre `/dashboard/me`, corrigé dans la foulée.) → Seulement les questionnaires dont il est l'auteur.

**9 quinquies. `/hub/create` acceptait n'importe quel `path`** — `api/router.py`
Le client donnait un nom de fichier sans vérification : un nom inexistant, déjà utilisé par un autre document (supprimer
l'un supprimait le fichier des deux), ou contenant un chemin. → Simple nom de fichier, présent dans le bon dossier
(public ou hub de groupe), pas déjà enregistré.

**10. Le vrai nom était visible de tous** — `api/router.py`, `managers/db_manager.py`
`nom` et `prénom` étaient renvoyés à tout le monde, et le message d'accueil du mentor affichait « Prénom Nom ».
Contraire à l'anonymat voulu. → Visibles par soi-même et l'admin seulement ; le message d'accueil utilise le username.

**11. Mots de passe vides acceptés** — `api/auth_router.py`
Aucune règle à l'inscription ni au reset (un mot de passe vide passait). → 8 caractères minimum, phrases secrètes obligatoires.

**12. Photo de profil : aucun contrôle** — `api/auth_router.py`
Route publique sans limite. → Image uniquement, 5 Mo max (`PROFILE_MAX_BYTES`).

## 🟡 Fonctionnement

**13. L'admin ne pouvait pas écrire dans les groupes de mentorat** — `managers/db_manager.py` (`can_access_group`)
Il ne passait que dans les communautés ; et il ne recevait pas les messages en direct. → Admin partout (écriture et temps réel).

**14. Pas de mise à jour de profil** (demandé) — nouveau `api/extra_router.py` :
`/user/me`, `/user/update` (renvoie un nouveau token si le username change), `/user/change_password`.

**15. Routes manquantes pour le front** — `api/extra_router.py` :
`/user/search` (recherche partielle), `/user/by_ids`, `/group/mine` (`/group/list` ne renvoie pas les communautés
accessibles par rôle), `/group/detail`, `/question/available`, `/question/managed`, `/dashboard/me`.
Publiques : `GET /auth/status`, `GET /auth/avatar/{nom}` (utilisable dans `<img>`).

**15 bis. `os.path.exists(data.profile_path)` à l'inscription** — `api/auth_router.py`
Le chemin était relatif au dossier courant (jamais le bon fichier) et la condition était inversée. → `PROFILE_DIR` est joint d'abord, puis le fichier doit exister.

**15 ter. Limiter par utilisateur** (demandé) — `utils/limiter.py`
`ip_limiter` (ancien) et `user_limiter` (token vérifié, sinon IP) ; la variable `limiter` pointe sur l'un des deux. Bascule en changeant la dernière ligne du fichier.

**16. Les fichiers perdaient leur nom** — `utils/upload_file.py`
Tout devenait `dossier--uuid`. → `dossier--uuid__nom.pdf` (le téléchargement sort avec le bon nom).

**17. `/group/create`** n'appliquait pas `clean_group_name` (nom vide ou trop long). → appliqué.

**18. La photo choisie à l'inscription n'était jamais enregistrée** — `api/auth_router.py` (`create_account`)
`profile_path` est déclaré `exclude=True` dans `CreateAccountData` : `data.model_dump(...)` l'omettait, donc le dictionnaire
de création n'avait pas la photo (vérifiée puis jetée) et le compte recevait toujours la photo par défaut. Aucun test ne
regardait la photo après l'inscription. → `d["profile_path"] = data.profile_path` après le `model_dump`.
Test : `TestSignupProfilePhoto` dans `tests/test_signup_group.py` (échoue sans le correctif).
Les comptes déjà créés avec une photo gardent l'image par défaut : voir « réparer » dans la réponse du chat (UPDATE du champ).

## ⚪ Constatés, non modifiés (à décider)

- `utils/datetime_utils.py` : `dt.replace(tzinfo=None)` n'a aucun effet (résultat jeté). J'ai essayé de le corriger :
  ça casse SQLModel (dates avec fuseau exigées). Laissé tel quel ; le front lit les deux formats.
- Le login reste limité par IP (force brute) : à renforcer par compte si besoin.
- Les usernames sont sensibles à la casse (`Bob` et `bob` sont deux comptes).
- L'admin lit les messages des conversations privées (`/message/list`) mais ne télécharge pas leurs fichiers : incohérent, à trancher.
- Ton zip contenait `.env` et la base de dev : ne les partage plus, et change les clés si le zip a circulé.

## Tests
3 tests existants encodaient l'ancien comportement et ont été adaptés (mot de passe admin, message d'accueil, publication publique).
Ajoutés : `tests/test_auth_keys.py` (clés et tokens) et `tests/test_access_rules.py` (hubs, téléchargements, questionnaires, limiter). 4 tests de `/download` reçoivent maintenant un utilisateur (la route est protégée). Résultat : 192 tests passent (lancer les fichiers comme avant, pas le dossier entier).
