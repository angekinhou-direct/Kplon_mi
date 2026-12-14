#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Création du compte ADMIN de KPLON MI (un seul admin possible, garanti par la base).

Les informations sont lues, dans cet ordre :
  1. les arguments de la ligne de commande (--username, --email, ...) ;
  2. les variables d'environnement / le fichier .env (ADMIN_USERNAME, ADMIN_EMAIL, ...) ;
  3. sinon, le script les demande (les mots de passe sont saisis sans affichage).

Usage :
    python scripts/create_admin.py                      # interactif
    python scripts/create_admin.py --non-interactive    # tout vient de l'env, sinon erreur
    python scripts/create_admin.py --db /chemin/vers/kplonmi.db

Voir USERS.md pour la liste des variables.
"""

import os
import sys
import asyncio
import argparse
import getpass
import re
from pathlib import Path

# Permet de lancer le script sans « pip install -e . »
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
load_dotenv(ROOT / ".env.admin")   # infos du compte admin (voir .env.admin.exemple)

from kplonmi.configs.config import DB_FILE, DEFAULT_PROFILE, PASSWORD_MIN_LEN  # noqa: E402
from kplonmi.managers.db_manager import DBManager  # noqa: E402
from kplonmi.managers.db_errors import DBError  # noqa: E402
from kplonmi.utils.crypto_utils import ahashpw  # noqa: E402


# (clé, variable d'environnement, libellé, secret ?, obligatoire ?)
FIELDS = [
    ("nom",              "ADMIN_NOM",              "Nom",                                   False, True),
    ("prenom",           "ADMIN_PRENOM",           "Prénom",                                False, True),
    ("username",         "ADMIN_USERNAME",         "Nom d'utilisateur (pseudo public)",     False, True),
    ("email",            "ADMIN_EMAIL",            "Email",                                 False, True),
    ("telephone",        "ADMIN_TELEPHONE",        "Téléphone (ex: +22901xxxxxxxx)",        False, True),
    ("filiere",          "ADMIN_FILIERE",          "Filière / fonction",                    False, False),
    ("password",         "ADMIN_PASSWORD",         "Mot de passe",                          True,  True),
    ("secret1",          "ADMIN_SECRET1",          "Phrase secrète n°1",                    True,  True),
    ("secret_question1", "ADMIN_SECRET_QUESTION1", "Question d'aide pour la phrase n°1",    False, False),
    ("secret2",          "ADMIN_SECRET2",          "Phrase secrète n°2",                    True,  True),
    ("secret_question2", "ADMIN_SECRET_QUESTION2", "Question d'aide pour la phrase n°2",    False, False),
]
DEFAULTS = {"filiere": "Administration"}


def parse_args():
    p = argparse.ArgumentParser(description="Crée le compte admin de KPLON MI.")
    for key, env, label, secret, _ in FIELDS:
        if secret:
            continue  # jamais de mot de passe dans la ligne de commande (visible dans l'historique)
        p.add_argument(f"--{key.replace('_', '-')}", dest=key, help=f"{label} (env : {env})")
    p.add_argument("--db", default=DB_FILE, help=f"Fichier SQLite (défaut : {DB_FILE})")
    p.add_argument("--non-interactive", action="store_true",
                   help="Ne rien demander : tout doit venir des arguments / de l'env.")
    return p.parse_args()


def collect(args) -> dict:
    values = {}
    for key, env, label, secret, required in FIELDS:
        v = getattr(args, key, None) if not secret else None
        v = v or os.getenv(env)
        if not v and not args.non_interactive:
            default = DEFAULTS.get(key)
            suffix = f" [{default}]" if default else ("" if required else " (facultatif)")
            prompt = f"{label}{suffix} : "
            v = getpass.getpass(prompt) if secret else input(prompt)
            v = v.strip() if not secret else v
            if key == "password" and v and getpass.getpass("Confirmez le mot de passe : ") != v:
                sys.exit("❌ Les deux saisies du mot de passe sont différentes.")
            if not v:
                v = default
        if not v and key in DEFAULTS:
            v = DEFAULTS[key]
        if not v and required:
            sys.exit(f"❌ Valeur manquante : {label} (variable {env}).")
        values[key] = v
    return values


def validate(v: dict) -> list[str]:
    errors = []
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v["email"]):
        errors.append("Email invalide.")
    if not re.fullmatch(r"\+?[0-9 ]{8,20}", v["telephone"]):
        errors.append("Téléphone invalide (chiffres, éventuellement précédés de +).")
    if len(v["password"]) < PASSWORD_MIN_LEN:
        errors.append(f"Le mot de passe doit faire au moins {PASSWORD_MIN_LEN} caractères.")
    if not v["secret1"].strip() or not v["secret2"].strip():
        errors.append("Les deux phrases secrètes sont obligatoires.")
    if v["secret1"] == v["secret2"]:
        errors.append("Les deux phrases secrètes doivent être différentes.")
    if v["password"] in (v["secret1"], v["secret2"]):
        errors.append("Le mot de passe ne doit pas être identique à une phrase secrète.")
    return errors


async def main() -> int:
    args = parse_args()
    values = collect(args)

    errors = validate(values)
    if errors:
        print("❌ Informations refusées :")
        for e in errors:
            print(f"   - {e}")
        return 1

    db = DBManager(f"sqlite+aiosqlite:///{args.db}")

    if await db.admin_exists():
        print("⚠️  Un compte admin existe déjà : un seul est autorisé. Rien n'a été créé.")
        return 2
    for label, exists in (
        ("username", db.username_exists(values["username"])),
        ("email", db.email_exists(values["email"])),
        ("téléphone", db.telephone_exists(values["telephone"])),
    ):
        if await exists:
            print(f"❌ Ce {label} est déjà utilisé par un autre compte.")
            return 1

    try:
        admin = await db.create_user(
            "admin",
            nom=values["nom"], prenom=values["prenom"], username=values["username"],
            email=values["email"], telephone=values["telephone"], filiere=values["filiere"],
            plan=None,
            password_hash=(await ahashpw(values["password"])).decode(),
            secret_hash=(await ahashpw(values["secret1"])).decode(),
            secret_question=values["secret_question1"],
            secret_hash2=(await ahashpw(values["secret2"])).decode(),
            secret_question2=values["secret_question2"],
            profile_path=DEFAULT_PROFILE,
        )
    except DBError as e:
        print(f"❌ {e.user_message}")
        return 1

    if admin is None:
        print("❌ Création impossible (voir les messages ci-dessus).")
        return 1

    print(f"✅ Admin créé : {admin.username} (id={admin.id}) dans {args.db}")
    print("ℹ️  Pour se connecter à l'espace admin il faut AUSSI le mot de passe du .env "
          "(KPLONMI_ADMIN_SECRET_KEY) : voir USERS.md.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
