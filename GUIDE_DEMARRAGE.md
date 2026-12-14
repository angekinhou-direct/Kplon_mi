# 🚀 Guide de démarrage — KPLON MI

Ce guide explique, pas à pas, comment **lancer l'application**, **créer le compte admin** et **générer des comptes de test** avec les scripts du dépôt.

> ⚠️ **Développement uniquement.** Les comptes de démo partagent tous le même mot de passe. Ne jamais lancer `seed_demo.py` sur une base de production.

---

## 1. Prérequis

- Python 3.12+ et `git`
- (Facultatif) Node.js, uniquement si tu veux reconstruire le frontend

```bash
git clone https://github.com/hounsoubenny-cyber/kplonmi.git
cd kplonmi
python -m venv .venv && source .venv/bin/activate     # recommandé
pip install -r requirements.lock && pip install -e .
```

> 📱 Sous **Termux** : utilise `requirements-termux.lock` à la place de `requirements.lock`.

---

## 2. Configurer le backend (`.env`)

L'API refuse de démarrer sans deux clés secrètes (20 caractères minimum chacune, et différentes entre elles).

```bash
cp .env.example .env
```

Édite `.env` :

```env
KPLONMI_ADMIN_SECRET_KEY=un-mot-de-passe-admin-long-et-secret
KPLONMI_ADMIN_JWT_KEYS_ENV=une-cle-de-signature-des-tokens-longue
```

- `KPLONMI_ADMIN_SECRET_KEY` : second mot de passe demandé à la connexion **admin** (jamais stocké en base).
- `KPLONMI_ADMIN_JWT_KEYS_ENV` : clé de signature des tokens (la changer déconnecte tout le monde).

⛔ Le fichier `.env` n'est jamais commité (il est dans le `.gitignore`).

---

## 3. Créer le compte admin

Un seul admin est possible, garanti par la base.

### 3.1 Préparer les informations

```bash
cp .env.admin.exemple .env.admin
```

Édite `.env.admin` avec tes valeurs (nom, prénom, pseudo, email, téléphone, mot de passe, deux phrases secrètes). Si tu ne crées pas ce fichier, le script te pose les questions une par une.

> ℹ️ `.env.admin.exemple` est seulement un **modèle** : il n'est jamais lu par le script. Seul `.env.admin` l'est. Ce fichier est ignoré par Git.

### 3.2 Lancer le script

```bash
python scripts/create_admin.py                      # interactif
python scripts/create_admin.py --non-interactive    # tout vient de .env.admin
python scripts/create_admin.py --db /chemin/vers/autre.db   # autre base
```

Résultat attendu : `✅ Admin créé : <pseudo> (id=1)`.

| Code de sortie | Signification |
|---|---|
| `0` | Admin créé |
| `1` | Informations refusées (mot de passe trop court, email invalide, doublon…) |
| `2` | Un admin existe déjà : rien n'a été créé |

> 🔁 Pour repartir de zéro : supprime `src/kplonmi/database/kplonmi.db` puis relance le script.

---

## 4. Créer les comptes de test (données de démo)

```bash
python scripts/seed_demo.py
```

Le script crée (l'admin doit exister) :

- 8 mentors et 37 mentorés répartis en groupes de mentorat
- les communautés, des messages, des conversations privées
- des documents de hub (PDF et CSV), des questionnaires et leurs réponses anonymes
- des **fichiers de démo** écrits dans `src/kplonmi/upload_files/` : 8 petites images PNG d'avatars (`seed-avatar-N.png`, couleurs générées par le script), des PDF et des CSV

### Options utiles

```bash
python scripts/seed_demo.py --reset         # supprime la base (admin conservé) puis recrée la démo
python scripts/seed_demo.py --reset --yes   # idem, sans confirmation
python scripts/seed_demo.py --no-admin      # sans admin
python scripts/seed_demo.py --seed 7        # autres noms / réponses
python scripts/seed_demo.py --db /tmp/essai.db
```

Sans `--reset`, si la démo existe déjà, le script s'arrête sans rien modifier.

### Identifiants des comptes de démo

| Élément | Valeur |
|---|---|
| Mot de passe de **tous** les comptes | `Demo2026!` |
| Phrases secrètes | `manguier` et `cotonou` |
| Email | `<pseudo>@demo.kplonmi.test` |

Comptes pratiques pour tester :

| Je veux voir… | Compte |
|---|---|
| Un groupe plein et très actif (mentor) | `mariam_h` |
| Un mentor sans groupe | `sam_kakpo` |
| Un mentoré dans un groupe actif | `afi_nou` |
| Un nouvel arrivant sans groupe | `prudence_bio` |

La liste complète des comptes et des scénarios est dans [`USERS.md`](USERS.md).

---

## 5. Lancer l'application

```bash
python -m kplonmi.api.run_api
```

En arrière-plan, avec les logs dans un fichier :

```bash
nohup python -m kplonmi.api.run_api > log.txt 2>&1 &
tail -f log.txt          # suivre les logs
kill %1                  # arrêter (ou kill <PID>)
```

> ⚠️ Écris bien `> log.txt 2>&1` (dans cet ordre) : l'inverse laisse les erreurs s'afficher dans le terminal au lieu du fichier.

Au démarrage, l'API crée automatiquement, si elles n'existent pas, les deux **communautés permanentes** : *Salon des Mentors* et *Espace Mentorés*. L'accès aux communautés se fait par rôle : l'admin les voit toutes sans y être ajouté.

Ouvre ensuite :

- L'application : <http://127.0.0.1:8080>
- La documentation de l'API : <http://127.0.0.1:8080/api/docs>

---

## 6. Se connecter

| Rôle | Identifiant | Mot de passe | Champ supplémentaire |
|---|---|---|---|
| Mentor ou mentoré de démo | email ou pseudo | `Demo2026!` | aucun |
| **Admin** | celui choisi à l'étape 3 | mot de passe admin choisi | **mot de passe admin du `.env`** (`KPLONMI_ADMIN_SECRET_KEY`) |

---

## 7. Frontend (optionnel)

Le backend sert directement le frontend déjà compilé (`src/kplonmi/KPLONMI_FRONTEND/dist`). Pour le reconstruire après une modification :

```bash
cd src/kplonmi/KPLONMI_FRONTEND
npm install
npm run build
cd ../../..
bash bump-sw-version.sh      # change la version du service worker pour vider le cache PWA
```

---

## 8. Dépannage

| Problème | Cause probable |
|---|---|
| `VARIABLE OBLIGATOIRE MANQUANTE` au lancement de l'API | `.env` absent ou incomplet |
| `Un compte admin existe déjà` | La base contient déjà un admin : supprime `kplonmi.db` pour repartir de zéro |
| Connexion refusée avec d'anciens comptes | Les mots de passe sont maintenant hachés en `bcrypt(sha256)` : recrée la base (admin + `seed_demo.py --reset`) |
| `Address already in use` (port 8080) | Une ancienne instance tourne encore : `kill %1` ou `pkill -f run_api` |
| `Aucun admin trouvé` au seed | Lance d'abord `create_admin.py` (ou `seed_demo.py --no-admin`) |

---

## 9. Récapitulatif express

```bash
pip install -r requirements.lock && pip install -e .
cp .env.example .env            # puis éditer les 2 clés
cp .env.admin.exemple .env.admin   # puis éditer
python scripts/create_admin.py --non-interactive
python scripts/seed_demo.py
python -m kplonmi.api.run_api
```
