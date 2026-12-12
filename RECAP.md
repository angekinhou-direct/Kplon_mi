# KPLON MI : récapitulatif du backend (état au 8 novembre 2026)

## 1. Architecture

| Couche | Fichiers | Rôle |
|---|---|---|
| Modèles | `managers/models.py` | Une table `kplonmi_user` (colonne `acount_type`), conversations, groupes, messages, hub, questionnaires |
| Erreurs | `managers/db_errors.py` | ~40 erreurs nommées (`DBError` et sous-classes) |
| Données | `managers/db_manager.py` | Toute la logique métier DB (créations, listes, règles, suppressions, maintenance) |
| HTTP | `api/auth_router.py` (public), `api/router.py` (protégé), `api/ws_router.py` (WebSocket par ticket) | 3 routers séparés |
| Identité | `api/current_user.py` | `Depends(get_current_user)` : utilisateur déduit du token |
| Temps réel | `api/ws_manager.py`, `api/ws_router.py` | Diffusion aux connectés |
| Maintenance | `utils/periodic_tasks.py` | Tâches périodiques lancées dans le `lifespan` |

## 2. Erreurs nommées
Les routes font `except DBError as e: raise db_error_to_http(e)` (`utils/http_errors.py`). Réponse : `{"detail": {"message": "...", "code": "NomDeLErreur"}}`.

| Famille | Statut | Exemples |
|---|---|---|
| `NotFoundError` | 404 | `UserNotFoundError`, `GroupNotFoundError`, `ConversationNotFoundError` |
| `AccessDeniedError` | 403 | `NotInGroupError`, `NotInConversationError`, `AdminOnlyError`, `NotOwnerError`, `AdminProtectedError` |
| `StateConflictError`, `DuplicateObject` | 409 | `GroupFullError`, `MentorGroupLimitError`, `ConversationClosedError`, `AlreadyRespondedError`, `ObjectInUseError` |
| `DBValidationError`, `InvalidArgumentTypeError` | 422 | `MissingFieldError`, `InvalidMessageError`, `InvalidReferenceError`, `InvalidGroupError` |

Compatibilité : les erreurs de validation héritent aussi de `ValueError`, celles de type de `TypeError`.

## 3. Règles métier
- **Mentor** : au plus `MAX_GROUPS_PER_MENTOR` groupes de mentorat (défaut 1, `config.py`). Les communautés ne comptent pas.
- **Bachelier** : peut être dans plusieurs groupes. Seuls les bacheliers sont membres d'un groupe de mentorat.
- **Groupe de mentorat** : 7 bacheliers max (`GroupFullError`). Le choix du groupe est fait par le frontend ; le serveur re-vérifie à l'entrée.
- **Communautés** : accès par rôle (mentors / bacheliers / ouvert, l'admin partout), sans plafond ni liste de membres.
- **Messages** : texte non vide, sans limite en base. Plafond du transport : `ws_max_size=65536` (`state.py`).
- **Message système** : `sender_id = None` (accueil du mentor, départ du mentor). Le frontend l'affiche avec le nom de la plateforme.

## 4. Messagerie
- `POST /message/list` accepte `after_id` : rattrapage après une coupure (messages d'id supérieur, du plus ancien au plus récent).
- WebSocket `/ws/conv?ticket=` et `/ws/group?ticket=` (ticket de `POST /ws_ticket`, voir §8) : envoi de texte et réception en direct. Une connexion par appareil. Messages JSON entrants : `ping`, ou `{type:"message", conversation_id|group_id, sender_id, content, client_id}`. Sortants : `ack`, `message`, `notification` (`mentor_joined`), `error`, `pong`.
- Fichiers : envoyés par HTTP (`/uploads/conv_group_docs`), puis diffusés aux connectés.
- Fonctionnement côté frontend : **à la (re)connexion, appeler `/message/list` avec `after_id`, puis laisser le WebSocket pousser le reste.**

## 5. Départs et suppressions (logique temporaire, à valider avec le client)
| Action | Route | Qui | Effet |
|---|---|---|---|
| Quitter une conversation | `/conv/leave` | participant | Ferme la conversation (l'autre relit, n'écrit plus). Quand le second part : suppression + fichiers |
| Quitter un groupe | `/group/leave` | membre | Sort du groupe ; si c'est le mentor : message système, groupe sans mentor. Pas pour les communautés |
| Supprimer un groupe / communauté | `/group/delete` | admin | Supprime messages et documents ; questionnaires clos et détachés |
| Supprimer un document du hub | `/hub/delete` | propriétaire ou admin | Supprime la ligne et le fichier |
| Supprimer un compte | `/user/delete` | lui-même ou admin | Anonymisation (voir ci-dessous) |

**Pourquoi anonymiser et pas supprimer ?** Un compte est référencé par ses messages, ses conversations, ses documents. Les mettre à `NULL` est impossible (colonnes non nulles) ou trompeur : `sender_id = NULL` est notre marqueur de message système. L'anonymisation garde l'historique cohérent (« Utilisateur supprimé »). Ses questionnaires passent à l'admin, ses marqueurs « a répondu » sont effacés. Les comptes plus référencés sont supprimés pour de bon par la tâche périodique.

## 6. Questionnaires anonymes
- `Responses` ne contient **ni utilisateur ni date précise** (seulement le mois).
- « A répondu » est dans `QuestionParticipant` (table sans rowid, sans date) : empêche le double vote sans permettre de rattacher une réponse à une personne.
- Résultats agrégés refusés sous `MIN_RESPONSES_FOR_RESULTS` (3) réponses. Les commentaires sont renvoyés dans un ordre aléatoire.
- Un utilisateur **ne peut pas relire ses propres réponses** : aucun lien n'existe. Le frontend affiche « Merci » et `has_responded`.

## 7. Tâches périodiques (`PeriodicTasks`)
Lancées dans `lifespan` (`main_api.py`), arrêtées proprement à la fermeture. Intervalles dans `config.py`.
- `purge_orphan_files` : fichiers du disque sans ligne en base. Jamais le fichier de profil par défaut, jamais un fichier de moins d'une heure (upload en cours). Aucune suppression si la requête DB échoue.
- `purge_deleted_users` : comptes anonymisés que plus rien ne référence (les clés étrangères décident).
- `optimize_db` : checkpoint du WAL + `PRAGMA optimize`.
- Ajouter une tâche : `periodic.register("nom", coroutine, intervalle_en_secondes)`.

## 8. Identité et droits
**L'identité vient du token, jamais du corps de la requête** : `Depends(get_current_user)` (username du token → utilisateur en base ; un compte supprimé est refusé, 401). Toutes les routes concernées l'utilisent, les champs `sender_id`, `user_id`, `owner_id`, `respondent_id`, `actor_id` ont disparu des corps.

| Domaine | Règle |
|---|---|
| Groupes | `/group/create`, `add_users`, `remove_users`, `move_user`, `add_mentor` : **admin uniquement**. Chacun rejoint pour soi-même (`/group/join`). Renommer : admin ou mentor du groupe (`/group/rename`). Supprimer : admin |
| Inscription | Le bachelier choisit un groupe (`group_id`) ou envoie `new_group_name` : le serveur crée le groupe et l'ajoute comme 1er membre, dans la même transaction que le compte. Un mentor reçoit un groupe d'attente. Nom vide ou trop long : rien n'est créé. **Le client ne peut pas mentir** : si `new_group_name` est envoyé alors que des groupes sont disponibles (bachelier : groupes de mentorat avec place ; mentor : groupes sans mentor), le serveur refuse (`code: GroupsAvailable`) et renvoie la liste à afficher |
| Messages | Lire/écrire seulement dans ses conversations et ses groupes. **L'admin lit et écrit dans tous les groupes** (et reçoit leurs messages en direct). `/message/list` exige `conversation_id` ou `group_id` |
| Profils | Nom, prénom, email, téléphone : visibles seulement par l'intéressé et l'admin. Les autres voient **username, photo, filière, rôle** (anonymat) |
| Questionnaires | Créer : admin (groupe ou public) ou mentor pour **son** groupe. **Lire** (`/question/get`, `/question/list`) : public = tout connecté ; ciblé sur un groupe = membres du groupe, auteur, admin. Clore, supprimer, **résultats : auteur ou admin** (jamais les réponses individuelles : elles n'ont aucun lien avec un compte) |
| Hubs | **Public : tout connecté lit et publie.** Groupe : membres + admin (lecture et publication). Communauté : tous les membres du rôle concerné + admin. Supprimer un document : son auteur ou l'admin |
| Uploads | L'expéditeur est le token ; pour une conversation ou un groupe, il doit en faire partie |
| `/hub/create` | Enregistre un fichier **déjà envoyé** : `path` doit être un simple nom de fichier présent dans le bon dossier (public ou hub de groupe) et pas déjà enregistré dans un hub. (Les routes d'upload créent déjà la ligne ; `/hub/create` ne sert qu'à rattacher un fichier existant) |
| `/download` | Profil et hub public : tout connecté. Hub de groupe : membres + admin. Fichier de discussion de groupe : membres + admin. **Fichier de conversation privée : les deux participants seulement (même pas l'admin)**. Fichier sans ligne en base : admin seulement |

**WebSocket authentifié par ticket** : `POST /ws_ticket` (avec le token) renvoie un ticket aléatoire, **à usage unique, valable 30 s**. Le client ouvre `/ws/conv?ticket=...` ou `/ws/group?ticket=...`. Le token ne passe jamais dans l'URL (donc pas dans les logs). L'en-tête `Origin` est aussi vérifié (`ALLOWED_ORIGINS`, les WebSockets n'étant pas protégées par CORS).

**Limite de débit** : `SIGNUP_LIMIT = "5/minute"` par IP sur l'inscription (chaque inscription peut créer un groupe). Derrière un reverse proxy, configurer l'IP réelle (`X-Forwarded-For`).
Les autres routes (`LIMITE` par minute) sont limitées **par utilisateur connecté** (token vérifié ; sans token valide : par IP). Tout est dans `utils/limiter.py` : la variable `limiter` pointe sur `user_limiter` ; pour revenir à l'ancien comportement (par IP), remplacer la dernière ligne par `limiter = ip_limiter`. Rien d'autre à changer.

**À faire avant la mise en ligne** :
- `ALLOWED_ORIGINS = ["*"]` : remplacer par la liste exacte des origines.
- Les mentors ne sont pas validés (choix v1) ; l'inscription « mentor » est ouverte à tous.
- Le token porte le `username` : un compte supprimé puis recréé avec le même username pourrait réutiliser un ancien token jusqu'à son expiration (ajouter l'id dans le token règle le cas).
- `/auth/*` : limiter plus finement le login (force brute) : il reste limité par IP.
- Usernames sensibles à la casse (`Bob` et `bob` = deux comptes).

## 9. Mise en route
- **Base de dev à recréer** : de nouvelles colonnes ont été ajoutées (`is_deleted`, `sender_left`, `receiver_left`, `Questions.*`, `HubDoc` dates).
- Tests : depuis `kplonmi/tests`, `pytest test_access_rules.py test_auth_keys.py test_db_v2.py test_routes_v2.py test_ws.py test_periodic.py test_signup_group.py test_routes.py test_db_manager.py` (189 tests). Lancer les fichiers ainsi, pas le dossier entier (conflit de collecte déjà présent avant).
- Frontend : voir `KPLONMI_FRONTEND/README.md` (`npm install`, `npm run build` ; le backend sert `dist/` sur le port 8080).
- `.env.example` : noms des deux variables obligatoires (`KPLONMI_ADMIN_SECRET_KEY`, `KPLONMI_ADMIN_JWT_KEYS_ENV`, 20 caractères minimum chacune).
- Ne jamais partager le fichier `.env` ni les bases de données.

## 10. Décisions à valider avec le client
1. Quitter une conversation la ferme pour l'autre.
2. Compte supprimé = anonymisé (pas d'effacement immédiat).
3. Questionnaires d'un compte supprimé : transférés à l'admin.
4. Un bachelier peut être dans plusieurs groupes ; un mentor dans un seul (réglable).
5. Placement : le frontend liste, l'utilisateur choisit ou crée son groupe à l'inscription (le cahier v1 disait « le système place »).
6. Pas de notification WebSocket à la suppression d'un groupe ou d'une conversation.
7. Admin : il lit les messages des conversations privées (`/message/list`) mais ne télécharge pas leurs fichiers. À aligner (le plus protecteur : lui retirer la lecture).
8. Hub public ouvert à tous pour publier (pas de modération a priori) ; l'admin et l'auteur peuvent supprimer.

## 11. Mises à jour du 8 novembre 2026 (frontend + corrections)
Détail, cause et correctif de chaque erreur trouvée : **`BACKEND_BUGS.md`**. En résumé :

**Corrigé (bloquant)** : le token émis au login n'était accepté par aucune route (clés différentes) ; clé JWT instable ; mot de passe admin impossible à saisir ; durée du token 60 h au lieu de 1 h ; refresh impossible sur token expiré (désormais accepté jusqu'à `TOKEN_REFRESH_GRACE` = 7 jours après l'expiration).

**Corrigé (sécurité)** : lecture de fichiers hors du dossier via `catch_all` ; fuite d'email/téléphone/questions secrètes à un anonyme (`GroupsAvailable`) ; hubs lisibles et modifiables par tous ; `/download` sans contrôle ; `/question/get` et `/question/list` sans contrôle ; `/hub/create` acceptait n'importe quel `path` ; nom et prénom visibles de tous ; mots de passe vides ; photo de profil non contrôlée ; `os.path.exists` sur un chemin relatif à l'inscription.

**Routes ajoutées**
| Route | Rôle |
|---|---|
| `POST /auth/signup_options` (public) | Mentors disponibles (groupes, places, membres) + groupes sans mentor, profils publics seulement |
| `GET /auth/status` (public) | `admin_exists` et limites (taille de groupe, mot de passe) |
| `GET /auth/avatar/{nom}` (public) | Photo de profil utilisable dans `<img>` (cache navigateur) |
| `POST /core/user/me`, `/user/update`, `/user/change_password` | Mon profil ; mise à jour partielle (nouveau token si le username change) |
| `POST /core/user/search`, `/user/by_ids` | Recherche partielle par username ; profils publics par ids |
| `POST /core/group/mine`, `/group/detail` | Mes groupes (communautés comprises) ; un groupe avec mentor et membres |
| `POST /core/question/available`, `/question/managed` | Questionnaires à remplir (avec `has_responded`) ; ceux que je gère (avec le nombre de réponses) |
| `POST /core/dashboard/me` | Statistiques selon le rôle (admin, mentor, bachelier) |

**Autres changements** : les fichiers gardent leur nom d'origine (`dossier--uuid__nom.pdf`) ; l'admin intervient dans tous les groupes ; mot de passe 8 caractères minimum et phrases secrètes obligatoires ; la « satisfaction » du dashboard mentor ne vient que des questionnaires dont **il** est l'auteur.

**Config ajoutée** (`configs/config.py`) : `TOKEN_REFRESH_GRACE`, `INACTIVITY_DAYS`, `MIN_GROUP_SIZE`, `PASSWORD_MIN_LEN`, `PROFILE_MAX_BYTES`.
