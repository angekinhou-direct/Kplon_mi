# USERS.md — Comptes, admin et données de démo

Ce document décrit les deux scripts qui préparent une base KPLON MI utilisable en développement :

| Script | Rôle |
|---|---|
| `scripts/create_admin.py` | Crée **le compte admin** (un seul possible). Lit les infos depuis les arguments, l'env / `.env` / `.env.admin` (modèle : `.env.admin.exemple`), ou les demande. |
| `scripts/seed_demo.py` | Crée **des données de démo** : mentors, mentorés, groupes, communautés, messages, conversations, documents, questionnaires et réponses anonymes, avec des scénarios variés. |

> ⚠️ **Développement uniquement.** Tous les comptes de démo partagent le même mot de passe (voir §3). Ne jamais lancer `seed_demo.py` sur une base de production.

---

## 1. Démarrage rapide

```bash
# 0) Dépendances (une fois)
pip install -r requirements.lock && pip install -e .

# 1) Le .env du backend (deux variables obligatoires, 20 caractères minimum, différentes)
cp .env.example .env     # puis éditer KPLONMI_ADMIN_SECRET_KEY et KPLONMI_ADMIN_JWT_KEYS_ENV

# 2) L'admin
python scripts/create_admin.py

# 3) Les données de démo
python scripts/seed_demo.py

# 4) Lancer l'API
python -m kplonmi.api.run_api
```

Les deux scripts écrivent dans `src/kplonmi/database/kplonmi.db` par défaut (option `--db` pour viser un autre fichier). Les fichiers de démo (photos, PDF, CSV…) sont écrits dans `src/kplonmi/upload_files/` (ignoré par Git).

---

## 2. `create_admin.py` — créer le compte admin

### 2.1 Pourquoi un script
L'inscription publique permet de créer un admin, mais seulement avec le mot de passe admin du `.env`. Ce script est le chemin « officiel » hors interface : il écrit directement dans la base, avec les mêmes règles de hachage que l'API : `bcrypt(sha256(secret))`, calculé dans un thread.

### 2.2 D'où viennent les informations
Pour chaque champ, dans cet ordre : **argument** → **variable d'environnement** (ou `.env` / `.env.admin` à la racine) → **question posée** (les mots de passe sont saisis sans affichage). Avec `--non-interactive`, rien n'est demandé : une valeur manquante arrête le script.

| Champ | Variable d'env | Argument | Obligatoire | Notes |
|---|---|---|---|---|
| Nom | `ADMIN_NOM` | `--nom` | oui | |
| Prénom | `ADMIN_PRENOM` | `--prenom` | oui | |
| Nom d'utilisateur | `ADMIN_USERNAME` | `--username` | oui | Unique, sensible à la casse |
| Email | `ADMIN_EMAIL` | `--email` | oui | Unique, format vérifié |
| Téléphone | `ADMIN_TELEPHONE` | `--telephone` | oui | Unique, ex. `+22901xxxxxxxx` |
| Filière / fonction | `ADMIN_FILIERE` | `--filiere` | non | Défaut : `Administration` |
| Mot de passe | `ADMIN_PASSWORD` | *(aucun)* | oui | 8 caractères minimum (`PASSWORD_MIN_LEN`) |
| Phrase secrète n°1 | `ADMIN_SECRET1` | *(aucun)* | oui | Sert à la réinitialisation du mot de passe |
| Question d'aide n°1 | `ADMIN_SECRET_QUESTION1` | `--secret-question1` | non | |
| Phrase secrète n°2 | `ADMIN_SECRET2` | *(aucun)* | oui | Différente de la n°1 |
| Question d'aide n°2 | `ADMIN_SECRET_QUESTION2` | `--secret-question2` | non | |

En interactif, le mot de passe est demandé deux fois (confirmation). Les mots de passe et phrases secrètes n’ont volontairement **pas** d'argument de ligne de commande (ils resteraient dans l'historique du shell). Autres options : `--db CHEMIN`, `--non-interactive`.

### 2.3 Exemples

```bash
# Interactif
python scripts/create_admin.py

# Depuis l'environnement (CI, Docker, premier déploiement)
ADMIN_NOM=Hounsou ADMIN_PRENOM=Samuel ADMIN_USERNAME=admin_kplon \
ADMIN_EMAIL=admin@exemple.org ADMIN_TELEPHONE=+2290190000000 \
ADMIN_PASSWORD='MotDePasseSolide1' ADMIN_SECRET1='phrase un' ADMIN_SECRET2='phrase deux' \
python scripts/create_admin.py --non-interactive
```

### 2.4 Contrôles et codes de sortie

| Situation | Message | Code |
|---|---|---|
| Admin créé | `✅ Admin créé : … (id=…)` | `0` |
| Un admin existe déjà (un seul autorisé, garanti par un index unique en base) | `⚠️ Un compte admin existe déjà…` | `2` |
| Entrée refusée (mot de passe trop court, email invalide, secrets identiques, valeur manquante) | liste des problèmes | `1` |
| Username / email / téléphone déjà pris | `❌ Ce … est déjà utilisé…` | `1` |

Plus de limite de 72 octets : le secret est d'abord passé dans SHA-256 (64 caractères), puis bcrypt.

### 2.5 Se connecter en admin : DEUX mots de passe
La connexion admin demande **le mot de passe du compte** *et* **le mot de passe admin du `.env`** (`KPLONMI_ADMIN_SECRET_KEY`), envoyé dans `admin_password`. Le second n'est jamais stocké en base : il vit uniquement dans le `.env` du serveur.

```json
POST /api/auth/login
{ "username": "admin_kplon", "tel_or_email": "admin@exemple.org", "is_mail": true,
  "password": "MotDePasseSolide1", "admin_password": "<valeur de KPLONMI_ADMIN_SECRET_KEY>" }
```

---

## 3. `seed_demo.py` — données de démo

### 3.1 Utilisation

```bash
python scripts/seed_demo.py              # crée la démo (l'admin doit exister)
python scripts/seed_demo.py --no-admin   # sans admin : le contenu « admin » est ignoré
python scripts/seed_demo.py --reset      # supprime la base (admin conservé) puis recrée la démo
python scripts/seed_demo.py --reset --yes   # idem sans confirmation
python scripts/seed_demo.py --seed 7     # autres noms / réponses (même graine = mêmes données)
python scripts/seed_demo.py --db /tmp/essai.db
```

- Sans `--reset`, si la démo existe déjà (compte `mariam_h` présent), le script s'arrête (code `2`) sans rien modifier.
- `--reset` supprime **toute** la base (données réelles comprises), recopie le compte admin dans la base neuve et efface les fichiers créés par la démo (liste dans `src/kplonmi/upload_files/.seed_manifest.json`). Une confirmation est demandée sauf avec `--yes`.
- Les dates des messages sont relatives au moment du lancement (« il y a 3 jours »…). Les questionnaires, eux, portent des périodes fixes (`2026-11`, `2026-10`).

### 3.2 Identifiants des comptes de démo

| Élément | Valeur |
|---|---|
| Mot de passe de **tous** les comptes | `Demo2026!` |
| Phrase secrète 1 / 2 | `manguier` / `cotonou` |
| Email | `<username>@demo.kplonmi.test` |
| Téléphone | généré (`+229019xxxxxxx`) ; se connecter plutôt par email (`is_mail: true`) |
| Photo | une des 8 images générées (`seed-avatar-N.png`) ou la photo par défaut |

### 3.3 Ce qui est créé

| Objet | Quantité |
|---|---|
| Mentors | 8 |
| Mentorés (bacheliers) | 37 (dont 1 supprimé/anonymisé en fin de script) |
| Groupes de mentorat | 8 |
| Communautés | 4 |
| Messages de groupe / communauté | ≈ 146 (dont 8 messages système, 5 fichiers) |
| Conversations privées | 12 (≈ 38 messages, 2 fichiers) |
| Documents de hub | 10 (5 publics, 5 de groupe) |
| Questionnaires | 7 (33 réponses anonymes) |

Les noms des mentorés sont tirés de listes béninoises avec la graine `2026` (donc identiques d'un lancement à l'autre avec la même version de Python). Les usernames sont des pseudonymes, comme dans l'application (les vrais noms ne sont visibles que de l'intéressé et de l'admin).

---

## 4. Les comptes

### 4.1 Mentors

| Username | Nom | Filière | Situation |
|---|---|---|---|
| `mariam_h` | Hounkpatin Mariam | Génie logiciel | Groupe **plein** (7), très actif |
| `rod_agb` | Agbodjan Rodrigue | Génie civil | Groupe de 6, un membre part en cours de route |
| `chantal_t` | Tossou Chantal | Médecine | Groupe de **5** (minimum exact) |
| `eric_gbg` | Gbaguidi Éric | Droit | Groupe **trop petit** (4 < 5), l'admin lui écrit |
| `prisca_z` | Zinsou Prisca | Économie et gestion | Groupe **vide** (en attente de bacheliers) |
| `nadege_dy` | Dossou-Yovo Nadège | Lettres modernes | Mentor **inactif** : ses mentorés n'ont plus de nouvelles |
| `sam_kakpo` | Kakpo Samuel | Agronomie | **Aucun groupe** (disponible, ne voit que les communautés) |
| `idriss_y` | Yacoubou Idriss | Mathématiques | **Quitte** Les Étoiles à la fin du script |

Plan : `free` pour tous les mentors (comme à l'inscription réelle). L'admin n'a pas de plan.

### 4.2 Mentorés par groupe

Un mentoré porte `mentor_id` = le mentor de son groupe principal (comme à l'inscription par la page « choisir un mentor »).

| Groupe | Mentor | Membres (username) |
|---|---|---|
| Les Pionniers | `mariam_h` | `afi_nou`, `florent50`, `glele.b`, `thierry_hes`, `gildas57`, **`boko.l`**, `sandrine_law` |
| Les Bâtisseurs | `rod_agb` | `azize41`, `sagbo.d`, `josiane_cod`, `nadia86`, `adjaho.t`, `anicet_fas` + 1 compte supprimé |
| Les Blouses Blanches | `chantal_t` | `fabrice59`, **`fagbohoun.h`**, `pelagie_ezi`, `yannick73`, `gandonou.m` |
| Les Plaidoiries | `eric_gbg` | `cedric_pog`, `judicael15`, `chabi.c`, `brice_hou` |
| Cap Business | `prisca_z` | *(vide)* |
| Plume et Papier | `nadege_dy` | `rachidatou59`, `alladaye.a`, `koffi_que`, **`fagbohoun.h`** |
| Les Débrouillards | *(aucun)* | `basile51`, `akpovi.c`, **`boko.l`** |
| Les Étoiles | *(aucun — Idriss est parti)* | `ornella_zan`, `clarisse13`, `vodounon.s`, `mireille_deg`, `sylvie22`, `kiki.w` |
| *Sans groupe de mentorat* | — | `prudence_bio` (Économie), `flore47` (Droit), `ismael_olo` (Informatique) |

En **gras** : les deux mentorés présents dans **deux groupes** (`boko.l` : Pionniers + Débrouillards ; `fagbohoun.h` : Blouses + Plume). Les plans (`free` / `standard` / `premium`) sont répartis environ 60 % / 25 % / 15 %.

Tous les mentorés sont aussi comptés dans la communauté « Espace Mentorés », comme le fait l'inscription réelle.

---

## 5. Les groupes et ce qu'ils testent

| Groupe | Taille | Scénario |
|---|---|---|
| Les Pionniers | 7/7 **plein** | `is_full = true` : le groupe n'apparaît plus dans les choix à l'inscription ; `GroupFullError` si on tente d'ajouter un 8ᵉ. Discussion longue, **tous les membres actifs** cette semaine, un fichier partagé (roadmap) et un document au hub. |
| Les Bâtisseurs | 6 | Groupe dans la fourchette normale (5 à 7), tous actifs. Contient un compte qui sera supprimé (messages conservés sous « Utilisateur supprimé »). |
| Les Blouses Blanches | 5 | Taille minimale. Seul `gandonou.m` n'a **plus écrit depuis plus de 7 jours** → signalé inactif au dashboard mentor. Échange sur le stress des examens. |
| Les Plaidoiries | 4 | **Sous le minimum** (`MIN_GROUP_SIZE = 5`) → remonte dans « groupes trop petits » côté admin, alors que le groupe est actif. |
| Cap Business | 0 | Groupe **d'attente** créé pour un mentor sans mentoré (cas d'un mentor qui s'inscrit sans choisir de groupe). Un seul message : l'accueil. |
| Plume et Papier | 4 | **Mentor inactif** : le dernier message de `nadege_dy` date de plus de 30 jours ; seul `rachidatou59` écrit encore cette semaine et les membres s'en inquiètent. L'admin passe un message. |
| Les Débrouillards | 3 | **Sans mentor** (groupe créé par un mentoré avec `new_group_name`). Apparaît dans « groupes sans mentor ». Activité partielle : `basile51` écrit, les deux autres non. |
| Les Étoiles | 6 | **Mentor parti** : à la fin du script, `leave_group` retire `idriss_y` et poste « Le mentor a quitté le groupe. » (message système). Le groupe est sans mentor et **inactif** (plus de message récent). Son questionnaire d'orientation est posé par l'admin. |

### Communautés (accès par rôle, pas de liste de membres)

| Communauté | Type | Qui y accède | Contenu |
|---|---|---|---|
| Annonces KPLON MI | `open` | mentors + mentorés (+ admin) | Annonces de l'admin et réactions |
| Salon des Mentors | `mentors` | mentors (+ admin) | Entraide entre mentors, annonce du départ d'Idriss |
| Espace Mentorés | `mentores` | mentorés (+ admin) | Révisions, bourses |
| Orientation et Carrières | `open` | mentors + mentorés (+ admin) | Questions de nouveaux arrivants (`prudence_bio`, `ismael_olo`) |

Pour tester les droits : un mentoré ne voit **pas** « Salon des Mentors », un mentor ne voit **pas** « Espace Mentorés ».

---

## 6. Messages et conversations privées

### 6.1 Messages de groupe
- Chaque groupe de mentorat commence par un **message système** (`sender_id = NULL`) : « Bienvenue ! … est votre mentor… ».
- Dates étalées de quelques heures à plus d’un mois, pour tester le tri, le rattrapage (`after_id`) et l’inactivité.
- Fichiers : un message avec `is_file = true`, `path` au format de l'application (`conv_group_docs--<uuid>__Nom.ext`) et un vrai fichier sur disque (PDF d'une page, `.md`, `.txt`).

### 6.2 Conversations privées

| Participants | Scénario |
|---|---|
| `afi_nou` ↔ `mariam_h` | Relecture de CV, avec un **PDF** partagé |
| `rod_agb` ↔ `sagbo.d` | **Conversation fermée** : `sagbo.d` l'a quittée (rod relit, ne peut plus écrire) |
| `chantal_t` ↔ `pelagie_ezi` | Accompagnement d'une étudiante stressée |
| `florent50` ↔ `glele.b` | Échange entre pairs |
| admin ↔ `eric_gbg` | L'admin demande de recruter pour atteindre 5 membres *(ignoré sans admin)* |
| `sam_kakpo` ↔ `prisca_z` | Échange mentor ↔ mentor |
| `prudence_bio` ↔ `mariam_h` | Demande de rejoindre un groupe **plein**, réorientée |
| `flore47` ↔ `sam_kakpo` | Conversation **créée sans aucun message** |
| `ornella_zan` ↔ `idriss_y` | Remerciements avant le départ du mentor |
| `ismael_olo` ↔ `brice_hou` | Conversation que `ismael_olo` **quitte** (fermée pour l'autre) |
| `alladaye.a` ↔ `nadege_dy` | **Trois messages sans réponse** (mentor injoignable) |
| `boko.l` ↔ `basile51` | Pairs de deux groupes, avec un résumé `.md` partagé |

---

## 7. Hubs de documents

| Hub | Document | Déposé par |
|---|---|---|
| Public | `Calendrier-concours-2026-2027.csv`, `Guide-orientation-post-bac.pdf` | admin |
| Public | `Modele-plan-de-seance.md` | `mariam_h` |
| Public | `Bourses-disponibles.txt` | `eric_gbg` |
| Public | `Fiches-methodes-revisions.pdf` | un mentoré (le hub public est ouvert à tout connecté) |
| Pionniers | `Exercices-algo-niveau1.pdf` | `mariam_h` |
| Bâtisseurs | `Plan-seance-mentorat.md` (mentor) et `Lettre-motivation-stage.pdf` (compte supprimé) | — |
| Blouses | `Planning-revisions-janvier.csv` | `chantal_t` |
| Étoiles | `Annales-maths-2025.pdf` | `idriss_y` (document conservé malgré son départ) |

Les documents publics déposés par l'admin sont ignorés avec `--no-admin`.

---

## 8. Questionnaires et réponses anonymes

Rappel du modèle : une réponse n'est liée **ni à un utilisateur ni à une date précise** ; « a répondu » est tenu à part (`QuestionParticipant`). Les résultats ne s'affichent qu'à partir de **3 réponses** (`MIN_RESPONSES_FOR_RESULTS`). Les réponses sont validées avec les mêmes fonctions que l'API (`parse_questionnaire`, `validate_answers`).

| # | Titre | Auteur | Cible | Période | État | Réponses | Ce que ça teste |
|---|---|---|---|---|---|---|---|
| 1 | Satisfaction mensuelle — Les Pionniers | `mariam_h` | Pionniers | 2026-11 | ouvert | **6 / 7** | Résultats visibles ; `sandrine_law` le voit encore dans « à remplir » |
| 2 | Satisfaction mensuelle — Les Bâtisseurs | `rod_agb` | Bâtisseurs | 2026-11 | ouvert | **2** | **Sous le seuil** : `NotEnoughResponsesError` (409) sur les résultats. Un des deux répondants est le compte supprimé : sa réponse reste, son marqueur « a répondu » est effacé |
| 3 | Satisfaction d'octobre — Les Blouses Blanches | `chantal_t` | Blouses | 2026-10 | **clos** | 5 / 5 | Questionnaire clos, notes plus basses, commentaires critiques |
| 4 | Satisfaction mensuelle — Les Plaidoiries | `eric_gbg` | Plaidoiries | 2026-11 | ouvert | **0** | Aucun résultat, tous les membres le voient à remplir |
| 5 | Satisfaction mensuelle — Plume et Papier | `nadege_dy` | Plume | 2026-11 | ouvert | **1** | Faible participation / mentor peu actif |
| 6 | Avenir du groupe Les Étoiles | admin | Étoiles | 2026-11 | ouvert | 4 / 6 | Questionnaire de l'admin vers un groupe sans mentor *(ignoré sans admin)* |
| 7 | Enquête de satisfaction de la plateforme | admin | **public** (aucun groupe) | 2026-11 | ouvert | **15** | Questionnaire ouvert à tout connecté, répondants mentors + mentorés *(ignoré sans admin)* |

Trois types de questions sont utilisés : `rating` (note de 1 à 5), `choice` (choix parmi une liste) et `text` (commentaire libre, facultatif).

---

## 9. Événements « après coup »

Exécutés en toute fin de script, via les mêmes méthodes que l'API :

1. **Conversations quittées** : `sagbo.d` (avec Rodrigue) et `ismael_olo` (avec `brice_hou`) → `leave_conversation` : conversation fermée, l'autre peut relire mais plus écrire.
2. **Mentor qui part** : `idriss_y` quitte Les Étoiles (`leave_group`) → message système, groupe sans mentor.
3. **Compte supprimé** : un membre des Bâtisseurs supprime son compte (`delete_account`) → anonymisé (`deleted_<id>`, « Utilisateur supprimé »), identifiants libérés, messages et réponses conservés, sorti du groupe (qui repasse de 7 à 6 membres).

---

## 10. Règles métier à connaître

| Règle | Valeur | Réglage |
|---|---|---|
| Bacheliers par groupe de mentorat | 7 max | `MAX_GROUP` |
| Taille recommandée | 5 à 7 | `MIN_GROUP_SIZE` |
| Groupes de mentorat par mentor | 1 | `MAX_GROUPS_PER_MENTOR` (les communautés ne comptent pas) |
| Un bachelier | peut être dans plusieurs groupes | — |
| Seuil d'anonymat des résultats | 3 réponses | `MIN_RESPONSES_FOR_RESULTS` |
| Inactivité signalée | aucun message depuis 7 jours | `INACTIVITY_DAYS` |
| Mot de passe | 8 caractères minimum | `PASSWORD_MIN_LEN` |
| Un seul admin | garanti par un index unique | — |

(`src/kplonmi/configs/config.py`)

---

## 11. Quel compte ouvrir pour voir quoi ?

| Je veux voir… | Compte |
|---|---|
| Le tableau de bord admin (stats, inactifs, groupes sans mentor / trop petits) | admin |
| Un groupe plein, très actif | `mariam_h` ou `afi_nou` |
| Les résultats d'un questionnaire avec assez de réponses | `mariam_h` (#1), `chantal_t` (#3) |
| Le refus de résultats sous le seuil | `rod_agb` (#2) |
| Un questionnaire à remplir | `sandrine_law` (#1), tout membre des Plaidoiries (#4), tout connecté (#7) |
| Un mentor sans groupe et le choix de groupes disponibles | `sam_kakpo` |
| Un groupe sans mentor | `basile51` (Débrouillards), `ornella_zan` (Étoiles) |
| Un mentor injoignable vu côté mentoré | `alladaye.a` |
| Une conversation fermée | `rod_agb` (lecture seule) |
| Un nouvel arrivant sans groupe | `prudence_bio`, `flore47`, `ismael_olo` |
| Un mentoré dans deux groupes | `boko.l`, `fagbohoun.h` |

---

## 12. Remise à zéro et nettoyage

- **Recréer la démo** : `python scripts/seed_demo.py --reset`.
- **Tout effacer à la main** : supprimer `src/kplonmi/database/kplonmi.db*` et `src/kplonmi/upload_files/`, puis relancer `create_admin.py`.
- Le tâche périodique `purge_orphan_files` supprime les fichiers du disque qui n'ont plus de ligne en base (et plus d'une heure d'âge) : les fichiers de démo restent tant que la base les référence.

## 13. Dépannage

| Symptôme | Cause probable |
|---|---|
| `❌ VARIABLE OBLIGATOIRE MANQUANTE` au lancement de l'API | `.env` absent ou incomplet (`KPLONMI_ADMIN_SECRET_KEY`, `KPLONMI_ADMIN_JWT_KEYS_ENV`) — les scripts de ce document n'en ont pas besoin, l'API oui |
| `❌ Aucun admin trouvé` | Lancer `create_admin.py` d'abord, ou utiliser `--no-admin` |
| `Les données de démo existent déjà` | Utiliser `--reset` |
| Connexion admin refusée | Il faut aussi `admin_password` = valeur de `KPLONMI_ADMIN_SECRET_KEY` (§2.5) |
| Photo de profil cassée pour certains comptes | Le fichier `default.jpeg` (photo par défaut) n'est pas fourni par le dépôt ; les avatars `seed-avatar-N.png` sont, eux, générés par la démo |
| `ModuleNotFoundError: kplonmi` | Les scripts ajoutent `src/` au chemin eux-mêmes ; vérifier qu'on les lance depuis le dépôt (`python scripts/…`) |


---

## Communautés et admin

- Les deux communautés permanentes (**Salon des Mentors**, **Espace Mentorés**) sont créées **au démarrage de l'API** si elles n'existent pas. `seed_demo.py` les réutilise.
- L'accès se fait par **rôle** : l'admin voit et écrit dans toutes les communautés sans en être « membre ». `create_admin.py` n'a donc pas à l'y ajouter.
