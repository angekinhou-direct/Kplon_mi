#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Jeu de données de DÉMO pour KPLON MI : mentors, mentorés, groupes, communautés, messages,
conversations privées, documents (hubs), questionnaires et réponses anonymes.

Les scénarios couvrent les cas que l'application sait gérer (groupe plein, groupe trop petit,
groupe sans mentor, mentor inactif, conversation fermée, compte supprimé, questionnaire sous le
seuil d'anonymat, etc.) : la liste complète est dans USERS.md.

Usage :
    python scripts/create_admin.py            # 1) créer l'admin d'abord
    python scripts/seed_demo.py               # 2) puis les données de démo
    python scripts/seed_demo.py --no-admin    # sans admin (le contenu « admin » est ignoré)
    python scripts/seed_demo.py --reset       # SUPPRIME la base (admin conservé) puis recrée la démo

⚠️  Uniquement pour le développement : tous les comptes de démo partagent le même mot de passe.
"""

import argparse
import asyncio
import json
import os
import random
import struct
import sys
import unicodedata
import zlib
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from kplonmi.configs.config import (  # noqa: E402
    DB_FILE, DEFAULT_PROFILE, PROFILE_DIR, CONV_GROUP_DIR, GROUP_HUB_DIR, PUBLIC_DIR,
    UPLOAD_DIR, MAX_GROUP,
)
from kplonmi.managers.db_manager import DBManager  # noqa: E402
from kplonmi.managers.models import (  # noqa: E402
    AcountType, UsagePlan, CommunityType, MessageSource, HubDocSource,
)
from kplonmi.utils.crypto_utils import ahashpw  # noqa: E402
from kplonmi.utils.datetime_utils import utcnow  # noqa: E402
from kplonmi.utils.qr_utils import parse_questionnaire, validate_answers  # noqa: E402
from kplonmi.api.models.qr_model import AnswerItem  # noqa: E402

# =====================================================================================
# Identifiants communs à tous les comptes de démo (documentés dans USERS.md)
# =====================================================================================
SEED_PASSWORD = "Demo2026!"
SEED_SECRET1 = "manguier"
SEED_SECRET2 = "cotonou"
SEED_Q1 = "Quel arbre y a-t-il dans la cour ?"
SEED_Q2 = "Dans quelle ville a lieu la démo ?"
MANIFEST = Path(UPLOAD_DIR) / ".seed_manifest.json"
MARKER_USERNAME = "mariam_h"
ADMIN_FIELDS = ("nom", "prenom", "username", "email", "telephone", "filiere", "plan", "password_hash",
                "secret_hash", "secret_question", "secret_hash2", "secret_question2", "profile_path")

NOW = utcnow()


def ago(days: float):
    return NOW - timedelta(days=days)


# =====================================================================================
# Utilitaires : fichiers de démo (PNG, PDF, texte)
# =====================================================================================
_created_files: list[str] = []


def _png(size: int, c1: tuple, c2: tuple) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    rows = b""
    for y in range(size):
        rows += b"\x00"
        for x in range(size):
            t = (x + y) / (2 * size)
            dx, dy = x - size / 2, y - size / 2
            inside = dx * dx + dy * dy < (size * 0.28) ** 2
            col = c2 if inside else tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))
            rows += bytes(col)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def _pdf(title: str, lines: list[str]) -> bytes:
    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    stream = f"BT /F1 16 Tf 50 790 Td ({esc(title)}) Tj /F1 11 Tf 16 TL 0 -30 Td "
    stream += "".join(f"({esc(l)}) Tj T* " for l in lines) + "ET"
    stream_b = stream.encode("cp1252", "replace")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream_b) + stream_b + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % off for off in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    return out


def write_seed_file(directory: str, original: str, lines: list[str]) -> str:
    """Écrit un fichier de démo au format de l'application (`dossier--uuid__nom.ext`) et renvoie son nom."""
    name = f"{os.path.basename(directory)}--{uuid4()}__{original}"
    path = os.path.join(directory, name)
    if original.lower().endswith(".pdf"):
        data = _pdf(original.rsplit(".", 1)[0].replace("-", " "), lines)
    else:
        data = ("\n".join(lines) + "\n").encode("utf-8")
    with open(path, "wb") as f:
        f.write(data)
    _created_files.append(path)
    return name


def make_avatars(n: int = 8) -> list[str]:
    palette = [((30, 60, 114), (42, 169, 143)), ((142, 68, 173), (241, 196, 15)), ((192, 57, 43), (243, 156, 18)),
               ((22, 160, 133), (41, 128, 185)), ((44, 62, 80), (231, 76, 60)), ((39, 174, 96), (241, 196, 15)),
               ((52, 73, 94), (155, 89, 182)), ((211, 84, 0), (46, 204, 113))]
    names = []
    for i in range(n):
        name = f"seed-avatar-{i + 1}.png"
        path = os.path.join(PROFILE_DIR, name)
        with open(path, "wb") as f:
            f.write(_png(96, *palette[i % len(palette)]))
        _created_files.append(path)
        names.append(name)
    return names


# =====================================================================================
# Données : personnes
# =====================================================================================
# (clé, nom, prénom, username, filière)
MENTORS = [
    ("mariam", "Hounkpatin", "Mariam", "mariam_h", "Génie logiciel"),
    ("rod", "Agbodjan", "Rodrigue", "rod_agb", "Génie civil"),
    ("chantal", "Tossou", "Chantal", "chantal_t", "Médecine"),
    ("eric", "Gbaguidi", "Éric", "eric_gbg", "Droit"),
    ("prisca", "Zinsou", "Prisca", "prisca_z", "Économie et gestion"),
    ("nadege", "Dossou-Yovo", "Nadège", "nadege_dy", "Lettres modernes"),
    ("sam", "Kakpo", "Samuel", "sam_kakpo", "Agronomie"),
    ("idriss", "Yacoubou", "Idriss", "idriss_y", "Mathématiques"),
]

PRENOMS = ["Koffi", "Afi", "Cédric", "Pélagie", "Romuald", "Estelle", "Habib", "Nadia", "Fabrice", "Sylvie",
           "Gildas", "Rachidatou", "Merveille", "Judicaël", "Carine", "Yannick", "Laurette", "Anicet", "Flore",
           "Dieudonné", "Sènami", "Kokou", "Fatou", "Brice", "Edwige", "Tiburce", "Bénédicte", "Aristide",
           "Mireille", "Wilfried", "Ornella", "Basile", "Larissa", "Constant", "Ghislaine", "Ismaël", "Prudence",
           "Thierry", "Sandrine", "Azize", "Josiane", "Florent", "Clarisse", "Moussa"]
NOMS = ["Adjaho", "Boko", "Codjia", "Dansou", "Fagbohoun", "Glèlè", "Houngbo", "Kiki", "Lokonon", "Medenou",
        "Nouatin", "Oussou", "Quenum", "Sossou", "Tchibozo", "Vodounon", "Yessoufou", "Zannou", "Agossou",
        "Behanzin", "Chabi", "Dègla", "Eguèdji", "Folly", "Gandonou", "Hounnou", "Idohou", "Kpadonou", "Lawson",
        "Mensah", "Olodo", "Pognon", "Sagbo", "Todjinou", "Alladaye", "Biaou", "Capo-Chichi", "Djossou", "Ezin",
        "Fassinou", "Hessou", "Akpovi", "Bio-Tchané", "Dagan"]

FILIERES = {
    "pionniers": ["Génie logiciel", "Informatique de gestion", "Sécurité informatique", "Réseaux et télécoms"],
    "batisseurs": ["Génie civil", "Architecture", "Topographie", "Génie électrique"],
    "blouses": ["Médecine", "Pharmacie", "Soins infirmiers", "Biologie"],
    "plaidoiries": ["Droit privé", "Droit public", "Sciences politiques"],
    "plume": ["Lettres modernes", "Communication", "Journalisme"],
    "debrouillards": ["Économie", "Sociologie", "Gestion", "Agronomie"],
    "etoiles": ["Mathématiques", "Physique", "Chimie", "Statistiques"],
    "libres": ["Économie", "Droit", "Informatique"],
}

# Répartition des mentorés (index global m0..m36) : groupe -> indices ; certains sont dans 2 groupes
ALLOC = {
    "pionniers": [0, 1, 2, 3, 4, 5, 6],
    "batisseurs": [7, 8, 9, 10, 11, 12, 35],
    "blouses": [13, 14, 15, 16, 17],
    "plaidoiries": [18, 19, 20, 21],
    "plume": [22, 23, 24, 14],
    "debrouillards": [25, 26, 5],
    "etoiles": [27, 28, 29, 30, 31, 32],
}
LIBRES = [33, 34, 36]
N_MENTORES = 37

# =====================================================================================
# Données : discussions
# Les éléments sont (auteur, contenu, jours_écoulés). Un contenu ("file", nom, lignes) = fichier.
# Auteur : "M" = mentor du groupe, "admin", ou une clé (mentor : "mariam"...; mentoré : "m12").
# =====================================================================================
def F(name, *lines):
    return ("file", name, list(lines))


GROUPS = [
    dict(
        key="pionniers", name="Les Pionniers", mentor="mariam", welcome=28,
        thread=[
            ("M", "Bienvenue à tous dans Les Pionniers ! Présentez-vous en deux lignes : filière, ville, et ce que vous attendez du mentorat.", 27.9),
            ("m0", "Bonjour ! L2 informatique à Abomey-Calavi. Je veux progresser en Python et décrocher un stage cet été.", 27.8),
            ("m1", "Salut ! L1 génie logiciel. J'ai du mal à organiser mes révisions, surtout avec les coupures de courant 😅", 27.7),
            ("m2", "Pareil. Et j'aimerais comprendre comment choisir entre développement web et data.", 27.6),
            ("M", "Bonnes questions. Cette semaine : chacun choisit un mini-projet (calculatrice, site vitrine, script qui lit un CSV). On en reparle jeudi.", 27.4),
            ("m3", "Je prends le script CSV, j'ai les notes de ma classe à analyser.", 26.5),
            ("m4", "Moi, le site vitrine pour la boutique de ma tante à Porto-Novo.", 26.4),
            ("m5", "J'hésite entre les deux… je peux faire les deux ?", 26.3),
            ("M", "Un seul à la fois, mais terminez-le : un petit projet fini vaut mieux que trois commencés.", 26.2),
            ("M", F("Roadmap-Python-30-jours.md", "# Roadmap Python - 30 jours", "Semaine 1 : variables, boucles, fonctions", "Semaine 2 : listes, dictionnaires, fichiers", "Semaine 3 : modules, tests, git", "Semaine 4 : mini-projet et présentation"), 25),
            ("m6", "Merci pour la roadmap ! Je commence ce soir.", 24.8),
            ("m1", "Question : on utilise quel éditeur ? VS Code ou autre ?", 20),
            ("m3", "VS Code, c'est léger et ça tourne même sur mon vieux PC.", 19.9),
            ("M", "Exactement. Et pensez à créer un compte GitHub, on y mettra vos projets.", 19.5),
            ("m0", "Mon script CSV fonctionne ! Il calcule la moyenne de la classe 🎉", 12),
            ("M", "Bravo ! Montre-nous le code jeudi, on le relira ensemble.", 11.9),
            ("m4", "Mon site est en ligne (en local pour l'instant, je cherche un hébergement gratuit).", 8),
            ("m2", "Tu peux essayer GitHub Pages, c'est gratuit.", 7.8),
            ("M", "Rappel : le questionnaire de satisfaction de novembre est ouvert, il est anonyme, merci d'y répondre.", 3),
            ("m1", "C'est fait !", 2.5),
            ("m5", "Fait aussi. Merci pour tout 🙏", 2),
            ("m3", "On fait une session debug en visio dimanche ?", 0.8),
            ("M", "Oui, dimanche 20h. Je mets le lien dans le groupe.", 0.7),
        ],
        hub=[("mariam", "Exercices-algo-niveau1.pdf", ["1. Somme des n premiers entiers", "2. Nombre premier ?", "3. Inverser une chaîne", "4. Fibonacci", "5. Tri à bulles"], 24)],
    ),
    dict(
        key="batisseurs", name="Les Bâtisseurs", mentor="rod", welcome=24,
        thread=[
            ("M", "Salut les Bâtisseurs ! Ici on parle béton, plans et orientation. Qui a déjà fait un stage sur chantier ?", 23.9),
            ("m7", "Moi, un mois à Calavi l'an dernier. C'était dur mais très formateur.", 23.8),
            ("m8", "Pas encore. Comment on trouve un stage quand on ne connaît personne ?", 23.7),
            ("M", "On commence par les anciens de votre école et les bureaux d'études. Je vous donne deux contacts cette semaine.", 23.5),
            ("m35", "Je peux partager ma lettre de motivation si ça aide.", 23.4),
            ("m9", "Oui s'il te plaît !", 23.3),
            ("m10", "Quelqu'un comprend la résistance des matériaux ? Je bloque sur les poutres.", 18),
            ("m11", "Je peux t'expliquer, on fait un appel ?", 17.9),
            ("M", F("RDM-resume-poutres.pdf", "Resume RDM - poutres", "Moment fléchissant : M(x)", "Effort tranchant : T(x)", "Contrainte normale : sigma = M*y / I", "Verifier toujours les unites"), 17),
            ("m10", "Ce résumé m'a sauvé, merci 🙏", 16.8),
            ("m12", "On visite un chantier de dalles samedi, qui vient ?", 10),
            ("m7", "Je viens !", 9.9),
            ("m35", "Moi aussi, je prends mon casque.", 9.8),
            ("M", "Parfait. N'oubliez pas : chaussures fermées et casque obligatoires.", 9.5),
            ("m9", "Photos du chantier dans le hub bientôt.", 8.5),
            ("m11", "Pensez au questionnaire de satisfaction svp.", 2),
        ],
        hub=[("rod", "Plan-seance-mentorat.md", ["# Plan de séance (45 min)", "- 5 min : tour de table", "- 20 min : thème du jour", "- 15 min : questions", "- 5 min : objectifs de la semaine"], 20),
             ("m35", "Lettre-motivation-stage.pdf", ["Lettre de motivation - modele", "Objet : demande de stage", "Madame, Monsieur,", "Etudiant en genie civil, je souhaite..."], 23)],
    ),
    dict(
        key="blouses", name="Les Blouses Blanches", mentor="chantal", welcome=26,
        thread=[
            ("M", "Bienvenue ! Études de santé = marathon. Ici : méthodes, entraide, et on ose dire quand ça ne va pas.", 25.9),
            ("m13", "Merci. Je stresse déjà pour les examens de janvier.", 25.8),
            ("m14", "Moi aussi. Combien d'heures par jour vous révisez ?", 25.7),
            ("M", "La régularité compte plus que le volume : 4 h concentrées valent mieux que 9 h dispersées. Pensez aux pauses.", 25.5),
            ("m15", "J'utilise des fiches avec des QCM, ça m'aide à retenir.", 22),
            ("m16", "Tu peux les partager ?", 21.9),
            ("m15", F("QCM-anatomie-membres.pdf", "QCM anatomie - membres", "1. Quel nerf innerve le deltoide ? -> circonflexe", "2. Combien d'os au carpe ? -> 8", "3. Muscle flechisseur du coude ? -> biceps brachial"), 21.8),
            ("m17", "Merci, très utile.", 21.5),
            ("m13", "Séance de questions vendredi ? J'ai plein de doutes en physiologie.", 15),
            ("M", "Oui, vendredi 18h en visio. Préparez 2-3 questions chacun.", 14.9),
            ("m16", "Présent !", 14.8),
            ("m14", "Je serai là aussi.", 14.7),
            ("m15", "Je n'arrive plus à dormir avant les partiels… vous aussi ?", 9),
            ("M", "C'est fréquent. Couchez-vous à heure fixe, coupez les écrans 30 min avant. Si ça dure, parlez-en à un professionnel de santé.", 8.9),
            ("m13", "Merci pour le conseil. On se retrouve au prochain point ?", 8),
        ],
        hub=[("chantal", "Planning-revisions-janvier.csv", ["semaine,matiere,heures", "1,anatomie,10", "2,physiologie,10", "3,biochimie,8", "4,revisions generales,12"], 18)],
    ),
    dict(
        key="plaidoiries", name="Les Plaidoiries", mentor="eric", welcome=15,
        thread=[
            ("M", "Bonjour à tous. Ce groupe est petit pour l'instant : c'est l'occasion de se connaître mieux. Qui veut présenter un arrêt cette semaine ?", 14.9),
            ("m18", "Je prends l'arrêt sur la responsabilité du fait des choses.", 14.5),
            ("m19", "Moi je présenterai la semaine prochaine.", 14.3),
            ("M", F("Plan-fiche-arret.md", "# Plan d'une fiche d'arrêt", "1. Faits", "2. Procédure", "3. Problème de droit", "4. Solution de la Cour", "5. Portée"), 14),
            ("m20", "Merci, c'est exactement ce qu'il me manquait.", 13.8),
            ("m21", "Les cours de droit des obligations vous semblent durs aussi ?", 9),
            ("m18", "Oui, mais les exemples concrets aident beaucoup.", 8.9),
            ("m19", "Je propose un jeu de rôle : un plaide, l'autre répond.", 4),
            ("M", "Excellente idée, vendredi à 17h.", 3.9),
        ],
        hub=[],
    ),
    dict(
        key="cap", name="Cap Business", mentor="prisca", welcome=2,
        thread=[],  # groupe d'attente : aucun bachelier pour l'instant, juste le message d'accueil
        hub=[],
    ),
    dict(
        key="plume", name="Plume et Papier", mentor="nadege", welcome=40,
        thread=[
            ("M", "Bienvenue dans Plume et Papier, l'atelier d'écriture et de communication !", 39.9),
            ("m22", "Bonjour ! J'écris de la poésie, je voudrais apprendre à structurer mes textes.", 39.5),
            ("m23", "Moi je suis plutôt journalisme. Comment lancer un blog ?", 39.3),
            ("M", "Commencez par un carnet : une idée par jour. On fera le point dans deux semaines.", 38),
            ("m24", "Quelqu'un a lu des recueils d'auteurs béninois ? Je cherche des conseils.", 22),
            ("m14", "Les nouvelles de Florent Couao-Zotti sont un bon début.", 21.5),
            ("m22", "Merci ! Et pour s'entraîner à écrire des critiques ?", 21),
            ("m23", "On pourrait faire un club de lecture mensuel.", 12),
            ("m24", "Bonne idée, mais il nous faudrait un animateur…", 11.8),
            ("m22", "Notre mentor n'a pas répondu depuis un moment, quelqu'un sait si tout va bien ?", 3),
        ],
        hub=[],
    ),
    dict(
        key="debrouillards", name="Les Débrouillards", mentor=None, welcome=None,
        thread=[
            ("m25", "Bonjour ! Je viens de créer ce groupe, personne n'avait de place ailleurs.", 18),
            ("m26", "Merci de m'avoir ajouté. On n'a pas de mentor, qu'est-ce qu'on fait ?", 17.9),
            ("m25", "On avance seuls en attendant, et on demande à l'administration.", 17.8),
            ("m5", "Je suis aussi chez les Pionniers mais je rejoins avec plaisir, on peut s'entraider sur les maths.", 17),
            ("m26", "Parfait, on se fait un planning de révisions.", 16.5),
            ("m25", "Toujours en recherche de mentor… un volontaire dans le salon des mentors ?", 5),
        ],
        hub=[],
    ),
    dict(
        key="etoiles", name="Les Étoiles", mentor="idriss", welcome=35,
        thread=[
            ("M", "Bienvenue dans Les Étoiles : maths, physique, chimie. Ici on cherche, on se trompe et on recommence !", 34.9),
            ("m27", "Bonjour ! Je galère en analyse (suites et séries).", 34.5),
            ("m28", "Même problème. Quelqu'un a des annales ?", 34.4),
            ("M", F("Annales-analyse-S1.txt", "Annales Analyse S1", "Exercice 1 : limites de suites", "Exercice 2 : series numeriques", "Exercice 3 : criteres de convergence"), 34),
            ("m29", "Merci beaucoup pour les annales.", 33.8),
            ("m30", "On fait un groupe de travail le week-end ?", 28),
            ("m31", "Je suis partant.", 27.9),
            ("m32", "Moi aussi, samedi matin ?", 27.8),
            ("M", "Excellent. Je passe un moment avec vous samedi.", 27.5),
            ("m27", "Merci pour la séance de samedi, j'ai enfin compris les séries !", 20),
            ("m29", "Personne n'a de nouvelles de la suite ?", 11),
        ],
        hub=[("idriss", "Annales-maths-2025.pdf", ["Annales maths 2025", "Algebre lineaire : 3 exercices", "Analyse : 4 exercices", "Probabilites : 2 exercices"], 30)],
        mentor_leaves=True,
    ),
]

# Messages récents (< 7 jours) : fixent QUI est actif ou non au dashboard (INACTIVITY_DAYS = 7).
#   Pionniers, Bâtisseurs, Plaidoiries : tout le monde actif · Blouses : seul m17 se tait
#   Plume : mentor et 3 membres sur 4 silencieux · Débrouillards : à moitié · Étoiles : personne
EXTRA_RECENT = {
    "pionniers": [
        ("m0", "Je pousse mon code sur GitHub ce soir.", 1.5),
        ("m4", "J'ai trouvé un hébergement gratuit pour mon site 🎉", 1.2),
        ("m6", "Désolé pour mon silence, j'étais en partiels. Je rattrape !", 1.0),
        ("m2", "Je serai aussi à la session de dimanche.", 0.6),
    ],
    "batisseurs": [
        ("m7", "Les photos du chantier sont dans le hub !", 3),
        ("m8", "Je passe un test d'orientation cette semaine, je vous tiens au courant.", 2.5),
        ("m9", "Merci Rodrigue pour les contacts de stage, j'ai appelé hier.", 1.8),
        ("m10", "Les poutres, enfin compris 💪", 1.5),
        ("m12", "Je viens à la prochaine visite de samedi.", 1.0),
        ("M", "Belle énergie ce mois-ci, bravo à tous.", 0.9),
    ],
    "blouses": [
        ("m13", "Merci pour la séance de vendredi, j'ai mieux compris la physiologie.", 3),
        ("m14", "Je poste mon planning de révisions dans le hub.", 2.5),
        ("m15", "Je dors un peu mieux avec la routine proposée.", 2),
        ("m16", "Qui fait les annales de biochimie ce week-end ?", 1.5),
        ("M", "Bravo pour votre régularité, continuez !", 1),
    ],
    "plaidoiries": [
        ("m18", "Je présente mon arrêt vendredi, je suis prêt.", 2),
        ("m20", "Je me joins au jeu de rôle, ça m'aidera.", 1.5),
        ("m21", "Moi aussi, vendredi 17h !", 1),
    ],
}
for _g in GROUPS:
    _g["thread"] = _g["thread"] + EXTRA_RECENT.get(_g["key"], [])
    _g.pop("quiet", None)


COMMUNITIES = [
    dict(
        name="Annonces KPLON MI", type=CommunityType.OPEN,
        thread=[
            ("admin", "Bienvenue sur KPLON MI ! Cet espace regroupe les annonces officielles. Merci de garder des échanges respectueux.", 30),
            ("admin", "📅 Les questionnaires de satisfaction de novembre sont ouverts jusqu'au 30. Ils sont totalement anonymes.", 9),
            ("m3", "Merci pour le rappel !", 8.9),
            ("mariam", "Chez Les Pionniers, presque tout le monde a répondu 😉", 8.5),
            ("admin", "Nouveau : le hub public contient le calendrier des concours 2026-2027.", 5),
            ("m20", "Super, je le cherchais justement.", 4.9),
            ("admin", "Rappel : un groupe de mentorat compte 5 à 7 bacheliers. Si votre groupe est plus petit, contactez l'administration.", 2),
        ],
    ),
    dict(
        name="Salon des Mentors", type=CommunityType.MENTORS,
        thread=[
            ("nadege", "Je suis un peu débordée ce mois-ci, mes disponibilités seront réduites.", 21),
            ("rod", "Quelqu'un a un modèle de plan de séance ?", 20),
            ("mariam", "Je partage le mien dans le hub public.", 19.9),
            ("chantal", "Astuce : une visio de 20 min le dimanche soir, ça marche très bien chez moi.", 18),
            ("sam", "Je n'ai pas encore de groupe, je suis disponible pour en reprendre un.", 12),
            ("admin", "Sam, un groupe va bientôt chercher un mentor (Les Étoiles). On en discute en privé ?", 11.5),
            ("idriss", "Je vais devoir quitter Les Étoiles (nouvel emploi à Parakou). Désolé pour le préavis court.", 1),
            ("prisca", "Pas de souci Idriss, merci pour ton travail et bon courage.", 0.9),
        ],
    ),
    dict(
        name="Espace Mentorés", type=CommunityType.MENTORES,
        thread=[
            ("m1", "Quelqu'un révise le partiel de maths de lundi ?", 6),
            ("m9", "Oui ! Je peux partager mes fiches.", 5.9),
            ("m16", "Pareil, on peut faire un appel ce soir ?", 5.8),
            ("m30", "Je poste un résumé dans mon groupe.", 5.7),
            ("m22", "Des conseils pour une demande de bourse ?", 4),
            ("m3", "Regarde le hub public, il y a la liste des bourses.", 3.9),
            ("m13", "On peut aussi demander à nos mentors, ils connaissent les dossiers.", 3.8),
        ],
    ),
    dict(
        name="Orientation et Carrières", type=CommunityType.OPEN,
        thread=[
            ("m33", "Bonjour, je viens d'arriver, je cherche un groupe en économie.", 3),
            ("prisca", "Bienvenue ! J'anime Cap Business (économie/gestion), il est tout neuf, rejoins-nous.", 2.9),
            ("m33", "Avec plaisir, comment on rejoint ?", 2.8),
            ("prisca", "Demande à l'administration de t'ajouter, ou choisis-le dans la liste des groupes.", 2.7),
            ("eric", "Pour le droit, il reste de la place chez Les Plaidoiries.", 2.5),
            ("m36", "On peut changer de groupe plus tard ?", 2.4),
            ("admin", "Oui : l'administration peut déplacer un membre d'un groupe à l'autre.", 2.3),
        ],
    ),
]

# Conversations privées : (clé_a, clé_b, [(auteur, contenu, jours)], départ)
#   départ = None | "a" | "b" (qui quitte la conversation après coup → conversation fermée)
CONVERSATIONS = [
    ("m0", "mariam", [
        ("m0", "Bonjour madame, j'aimerais votre avis sur mon CV avant d'envoyer des candidatures de stage.", 12),
        ("mariam", "Bonjour ! Envoie-le moi, je regarde ça ce soir.", 11.9),
        ("m0", F("CV-Koffi-version1.pdf", "CV - version 1", "Formation : L2 Informatique", "Competences : Python, HTML, CSS", "Projets : script CSV, site vitrine"), 11.8),
        ("mariam", "Bon début. Mets tes projets en premier et retire les centres d'intérêt génériques. Ajoute le lien GitHub.", 11),
        ("m0", "D'accord, je corrige et je vous le renvoie demain.", 10.9),
        ("mariam", "Parfait. Courage !", 10.8),
    ], None),
    ("rod", "m8", [
        ("m8", "Bonjour, je ne suis pas sûr de rester en génie civil.", 14),
        ("rod", "Merci de m'en parler. Qu'est-ce qui te fait hésiter ?", 13.9),
        ("m8", "Je me demande si l'architecture me conviendrait mieux.", 13.8),
        ("rod", "Les deux se complètent. Je te propose d'en discuter calmement en appel cette semaine.", 13.5),
    ], "b"),  # m8 quitte la conversation : elle est fermée (rod peut relire, plus écrire)
    ("chantal", "m15", [
        ("m15", "Bonsoir, je suis très fatiguée avant les partiels, je doute de moi.", 6),
        ("chantal", "Bonsoir. C'est normal de douter à cette période. Qu'est-ce qui te pèse le plus ?", 5.9),
        ("m15", "Le volume de cours en pharmacologie.", 5.8),
        ("chantal", "On le découpe : trois chapitres par semaine, avec un point chaque dimanche. Ça te va ?", 5.7),
        ("m15", "Oui, merci beaucoup.", 5.6),
    ], None),
    ("m1", "m2", [
        ("m1", "Tu as compris la récursivité, toi ?", 9),
        ("m2", "Un peu : une fonction qui s'appelle elle-même avec un cas d'arrêt.", 8.9),
        ("m1", "Ah d'accord ! Le cas d'arrêt, c'est ce qui m'échappait.", 8.8),
    ], None),
    ("admin", "eric", [
        ("admin", "Bonjour Éric, Les Plaidoiries compte 4 membres, en dessous du minimum de 5. Pouvez-vous inviter un ou deux étudiants en droit ?", 6),
        ("eric", "Bonjour. Oui, j'en parle autour de moi cette semaine.", 5.5),
        ("admin", "Merci. Je peux aussi vous envoyer des candidats en attente.", 5.4),
    ], None),
    ("sam", "prisca", [
        ("sam", "Salut Prisca, comment se passe l'accueil de ton groupe tout neuf ?", 2),
        ("prisca", "Il est encore vide, mais je prépare le premier atelier. Et toi, tu as trouvé un groupe ?", 1.9),
        ("sam", "Pas encore, je guette Les Étoiles.", 1.8),
    ], None),
    ("m33", "mariam", [
        ("m33", "Bonjour, je voudrais rejoindre Les Pionniers.", 3),
        ("mariam", "Bonjour ! Le groupe est complet (7 membres), c'est la limite. Je te conseille Cap Business ou un groupe en cours de constitution.", 2.9),
        ("m33", "Merci, je vais voir ça.", 2.8),
    ], None),
    ("m34", "sam", [], None),  # conversation créée mais sans message
    ("m27", "idriss", [
        ("m27", "Merci pour tout monsieur, j'ai validé mon module d'analyse !", 4),
        ("idriss", "Bravo, c'est ton travail ! Je dois malheureusement quitter le groupe, mais je suis fier de vous.", 3.9),
    ], None),
    ("m36", "m21", [
        ("m36", "Salut, tu es chez Les Plaidoiries ? C'est bien ?", 2),
        ("m21", "Oui, ambiance sympa et petite taille. Tu devrais venir.", 1.9),
        ("m36", "Je vais y réfléchir, merci !", 1.8),
    ], "a"),  # m36 quitte la conversation après coup
    ("nadege", "m23", [
        ("m23", "Bonjour madame, j'aimerais votre avis sur mon projet de blog.", 25),
        ("m23", "Je me permets de relancer, mon projet avance bien.", 18),
        ("m23", "Toujours pas de nouvelle, est-ce que tout va bien ?", 10),
    ], None),  # le mentor ne répond pas : scénario « mentor inactif »
    ("m5", "m25", [
        ("m5", "Salut, je te passe le résumé de la séance de maths ?", 4),
        ("m25", "Oui merci, je n'ai pas pu venir.", 3.9),
        ("m5", F("Resume-seance-maths.md", "# Resume de la seance", "- Derivees : rappel", "- Etude de fonction : plan", "- Exercice type : f(x) = x^2 e^-x"), 3.8),
    ], None),
]

# Hub public : (clé_expéditeur, nom du fichier, lignes, jours)
PUBLIC_DOCS = [
    ("admin", "Calendrier-concours-2026-2027.csv", ["concours,date_limite,niveau", "Bourse nationale,2026-12-15,L1-L3", "Concours ecoles d'ingenieurs,2027-02-01,Bac+2", "Concours sante,2027-03-10,Bac"], 5),
    ("admin", "Guide-orientation-post-bac.pdf", ["Guide d'orientation post-bac", "1. Identifier ses centres d'interet", "2. Explorer les filieres", "3. Rencontrer un mentor", "4. Preparer son dossier"], 20),
    ("mariam", "Modele-plan-de-seance.md", ["# Modele de plan de seance", "- Tour de table", "- Theme du jour", "- Questions", "- Objectifs"], 19),
    ("eric", "Bourses-disponibles.txt", ["Bourses disponibles", "- Bourse d'excellence (bacheliers mention B)", "- Aide sociale universitaire", "- Programmes de mobilite regionaux"], 8),
    ("m9", "Fiches-methodes-revisions.pdf", ["Methodes de revision", "Fiches, repetition espacee, QCM", "Pauses regulieres de 10 min"], 6),
]

# =====================================================================================
# Questionnaires
# =====================================================================================
SAT_ITEMS = [
    {"id": "q1", "text": "Globalement, êtes-vous satisfait(e) de votre mentorat ce mois-ci ?", "kind": "rating", "choices": None, "required": True},
    {"id": "q2", "text": "Votre mentor est-il disponible quand vous en avez besoin ?", "kind": "rating", "choices": None, "required": True},
    {"id": "q3", "text": "À quelle fréquence participez-vous aux discussions du groupe ?", "kind": "choice",
     "choices": ["Chaque jour", "Plusieurs fois par semaine", "Une fois par semaine", "Rarement"], "required": True},
    {"id": "q4", "text": "Qu'aimeriez-vous améliorer ?", "kind": "text", "choices": None, "required": False},
]
SAT_COMMENTS_GOOD = ["Les séances en visio sont très utiles.", "Plus d'exercices pratiques, s'il vous plaît.", "Rien à signaler, merci !", "J'aimerais plus de partage de documents."]
SAT_COMMENTS_BAD = ["Le mentor répond trop tard.", "Pas assez de rendez-vous réguliers.", "J'aurais besoin de conseils plus personnalisés.", "Les horaires ne conviennent pas toujours."]
PLATFORM_ITEMS = [
    {"id": "q1", "text": "La plateforme est-elle facile à utiliser ?", "kind": "rating", "choices": None, "required": True},
    {"id": "q2", "text": "Quelle fonctionnalité utilisez-vous le plus ?", "kind": "choice",
     "choices": ["Messagerie de groupe", "Hub de documents", "Questionnaires", "Conversations privées"], "required": True},
    {"id": "q3", "text": "Comment jugez-vous la qualité de l'accompagnement ?", "kind": "rating", "choices": None, "required": True},
    {"id": "q4", "text": "Vos suggestions pour améliorer KPLON MI :", "kind": "text", "choices": None, "required": False},
]
ETOILES_ITEMS = [
    {"id": "q1", "text": "Que souhaitez-vous pour la suite du groupe ?", "kind": "choice",
     "choices": ["Un nouveau mentor", "Continuer en autonomie", "Fusionner avec un autre groupe"], "required": True},
    {"id": "q2", "text": "Un commentaire ?", "kind": "text", "choices": None, "required": False},
]


def sat_answers(rng: random.Random, mean: float, comments: list[str]) -> list[dict]:
    def r():
        return max(1, min(5, round(rng.gauss(mean, 0.8))))

    ans = [{"id": "q1", "value": r()}, {"id": "q2", "value": r()},
           {"id": "q3", "value": rng.choice(SAT_ITEMS[2]["choices"])}]
    if rng.random() < 0.7:
        ans.append({"id": "q4", "value": rng.choice(comments)})
    return ans


# =====================================================================================
# Programme principal
# =====================================================================================
def ascii_slug(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace("-", "").replace(" ", "")


def parse_args():
    p = argparse.ArgumentParser(description="Génère des données de démo pour KPLON MI.")
    p.add_argument("--db", default=DB_FILE, help=f"Fichier SQLite (défaut : {DB_FILE})")
    p.add_argument("--reset", action="store_true", help="Supprime la base (le compte admin est conservé) avant de recréer la démo.")
    p.add_argument("--yes", action="store_true", help="Ne pas demander de confirmation pour --reset.")
    p.add_argument("--no-admin", action="store_true", help="Continuer sans admin (le contenu admin est ignoré).")
    p.add_argument("--seed", type=int, default=2026, help="Graine aléatoire (noms, réponses) : même graine = mêmes données.")
    return p.parse_args()


def reset_everything(db_path: str):
    for suffix in ("", "-wal", "-shm", "-journal"):
        try:
            os.unlink(db_path + suffix)
        except FileNotFoundError:
            pass
    if MANIFEST.exists():
        for f in json.loads(MANIFEST.read_text()):
            try:
                os.unlink(f)
            except FileNotFoundError:
                pass
        MANIFEST.unlink()


async def main() -> int:
    args = parse_args()
    rng = random.Random(args.seed)

    saved_admin = None
    if args.reset:
        if not args.yes:
            print(f"⚠️  --reset supprime toute la base {args.db} (données réelles comprises ; le compte admin est conservé).")
            if input("Tapez 'oui' pour confirmer : ").strip().lower() != "oui":
                print("Annulé.")
                return 1
        if os.path.exists(args.db):
            old_db = DBManager(f"sqlite+aiosqlite:///{args.db}")
            found = await old_db.list_user(acount_type=AcountType.ADMIN, limit=1)
            if found:
                saved_admin = {k: getattr(found[0], k) for k in ADMIN_FIELDS}
            await old_db.engine.dispose()
        reset_everything(args.db)
        print("🧹 Base et fichiers de démo supprimés.")

    db = DBManager(f"sqlite+aiosqlite:///{args.db}")
    if saved_admin:
        await db.create_user("admin", **saved_admin)
        print(f"🔑 Compte admin conservé : {saved_admin['username']}")

    if await db.username_exists(MARKER_USERNAME):
        print("ℹ️  Les données de démo existent déjà. Relancez avec --reset pour les recréer.")
        return 2

    admins = await db.list_user(acount_type=AcountType.ADMIN, limit=1)
    admin = admins[0] if admins else None
    if admin is None and not args.no_admin:
        print("❌ Aucun admin trouvé. Lancez d'abord :  python scripts/create_admin.py\n"
              "   (ou relancez avec --no-admin pour ignorer le contenu admin).")
        return 1

    pw_hash = (await ahashpw(SEED_PASSWORD)).decode()
    s1_hash = (await ahashpw(SEED_SECRET1)).decode()
    s2_hash = (await ahashpw(SEED_SECRET2)).decode()
    avatars = make_avatars()

    used_usernames = {m[3] for m in MENTORS}
    used_phones: set[str] = set()

    def phone():
        while True:
            p = f"+229019{rng.randint(1000000, 9999999)}"
            if p not in used_phones:
                used_phones.add(p)
                return p

    users: dict[str, object] = {}
    if admin:
        users["admin"] = admin

    async def make_user(kind, key, nom, prenom, username, filiere, plan, mentor_id=None):
        u = await db.create_user(
            kind, nom=nom, prenom=prenom, username=username,
            email=f"{username}@demo.kplonmi.test", telephone=phone(), filiere=filiere, plan=plan,
            password_hash=pw_hash, secret_hash=s1_hash, secret_question=SEED_Q1,
            secret_hash2=s2_hash, secret_question2=SEED_Q2,
            profile_path=rng.choice(avatars) if rng.random() < 0.75 else DEFAULT_PROFILE,
            **({"mentor_id": mentor_id} if mentor_id else {}),
        )
        users[key] = u
        return u

    # ---------- Mentors ----------
    for key, nom, prenom, username, filiere in MENTORS:
        await make_user("mentor", key, nom, prenom, username, filiere, UsagePlan.FREE)
    print(f"👩‍🏫 {len(MENTORS)} mentors créés")

    # ---------- Mentorés ----------
    group_of: dict[int, str] = {}      # groupe « principal » de chaque mentoré
    for gkey, idxs in ALLOC.items():
        for i in idxs:
            group_of.setdefault(i, gkey)
    for i in LIBRES:
        group_of[i] = "libres"
    mentor_key_of_group = {g["key"]: g["mentor"] for g in GROUPS}

    firsts, lasts = PRENOMS[:], NOMS[:]
    rng.shuffle(firsts)
    rng.shuffle(lasts)
    plans = [UsagePlan.FREE] * 6 + [UsagePlan.STANDARD] * 3 + [UsagePlan.PREMIUM] * 1
    fil_cursor: dict[str, int] = {}
    for i in range(N_MENTORES):
        prenom, nom = firsts[i], lasts[i]
        base = {0: f"{ascii_slug(prenom)}_{ascii_slug(nom)[:3]}", 1: f"{ascii_slug(prenom)}{rng.randint(10, 99)}",
                2: f"{ascii_slug(nom)}.{ascii_slug(prenom)[0]}"}[i % 3]
        username, n = base, 1
        while username in used_usernames:
            n += 1
            username = f"{base}{n}"
        used_usernames.add(username)
        g = group_of[i]
        filiere = FILIERES[g][fil_cursor.setdefault(g, 0) % len(FILIERES[g])]
        fil_cursor[g] += 1
        mk = mentor_key_of_group.get(g)
        mentor_id = users[mk].id if mk else None
        await make_user("mentore", f"m{i}", nom, prenom, username, filiere, rng.choice(plans), mentor_id=mentor_id)
    print(f"🎓 {N_MENTORES} mentorés créés")

    # ---------- Communautés ----------
    community_groups = []
    for c in COMMUNITIES:
        # Les communautés mentors / mentorés existent déjà si l'API a démarré une fois : on les réutilise
        existing = await db.list_groups(limit=None, is_community=True, name=c["name"], community_type=c["type"])
        g = existing[0] if existing else await db.create_group(
            name=c["name"], is_community=True, community_type=c["type"], mentores_id=json.dumps([]), n_member=0)
        community_groups.append((g, c))
    # comme à l'inscription réelle : tout mentoré entre dans la communauté « mentorés »
    mentores_comm = next(g for g, c in community_groups if c["type"] == CommunityType.MENTORES)
    await db.add_to_group(mentores_comm.id, [users[f"m{i}"].id for i in range(N_MENTORES)])
    print(f"🏘️  {len(COMMUNITIES)} communautés créées")

    # ---------- Groupes de mentorat ----------
    groups: dict[str, object] = {}
    for spec in GROUPS:
        ids = [users[f"m{i}"].id for i in ALLOC.get(spec["key"], [])]
        times = [d for _, _, d in spec["thread"]] + ([spec["welcome"]] if spec["welcome"] else [])
        created = ago(max(times)) if times else ago(1)
        updated = ago(min(times)) if times else ago(1)
        g = await db.create_group(
            name=spec["name"], mentor_id=users[spec["mentor"]].id if spec["mentor"] else None,
            mentores_id=json.dumps(ids), n_member=len(ids), is_full=len(ids) >= MAX_GROUP,
            created_at=created, updated_at=updated,
        )
        groups[spec["key"]] = g
    print(f"👥 {len(GROUPS)} groupes de mentorat créés")

    # ---------- Messages ----------
    async def post(group, sender, content, when):
        receivers = [] if group.is_community else [i for i in db.group_member_ids(group) if i != (sender.id if sender else None)]
        if isinstance(content, tuple):      # fichier
            _, fname, lines = content
            stored = write_seed_file(CONV_GROUP_DIR, fname, lines)
            kw = dict(is_file=True, path=stored, content="")
        else:
            kw = dict(content=content)
        await db.create_message(
            source=MessageSource.GROUP, group_id=group.id, sender_id=sender.id if sender else None,
            receiver_id=json.dumps(receivers), created_at=when, updated_at=when, **kw,
        )

    n_msgs = 0
    for spec in GROUPS:
        g = groups[spec["key"]]
        if spec["welcome"] and spec["mentor"]:
            mentor = users[spec["mentor"]]
            await post(g, None, f"Bienvenue ! {mentor.username} est votre mentor et vient de rejoindre le groupe.", ago(spec["welcome"]))
            n_msgs += 1
        for who, content, d in sorted(spec["thread"], key=lambda t: -t[2]):
            sender = users.get(spec["mentor"] if who == "M" else who)
            if sender is None:
                continue                       # ex. admin absent
            await post(g, sender, content, ago(d))
            n_msgs += 1
        # Admin : message ponctuel dans les groupes sensibles
        if admin and spec["key"] == "debrouillards":
            await post(g, admin, "Bonjour, je suis l'administrateur. Nous cherchons un mentor pour votre groupe, patience !", ago(4))
            n_msgs += 1
        if admin and spec["key"] == "plume":
            await post(g, admin, "Bonjour, je prends contact avec votre mentor. En attendant, continuez le club de lecture !", ago(2))
            n_msgs += 1

    for g, c in community_groups:
        for who, content, d in sorted(c["thread"], key=lambda t: -t[2]):
            sender = users.get(who)
            if sender is None:
                continue
            await post(g, sender, content, ago(d))
            n_msgs += 1
    print(f"💬 {n_msgs} messages de groupe/communauté créés")

    # ---------- Conversations privées ----------
    n_conv = n_cmsgs = 0
    pending_leaves = []
    for a, b, thread, leave in CONVERSATIONS:
        ua, ub = users.get(a), users.get(b)
        if ua is None or ub is None:
            continue
        times = [d for _, _, d in thread]
        conv = await db.create_conversation(
            sender_id=ua.id, receiver_id=ub.id,
            created_at=ago(max(times)) if times else ago(1), updated_at=ago(min(times)) if times else ago(1),
        )
        n_conv += 1
        for who, content, d in sorted(thread, key=lambda t: -t[2]):
            sender = users[who]
            other = ub if sender.id == ua.id else ua
            if isinstance(content, tuple):
                _, fname, lines = content
                stored = write_seed_file(CONV_GROUP_DIR, fname, lines)
                kw = dict(is_file=True, path=stored, content="")
            else:
                kw = dict(content=content)
            await db.create_message(
                source=MessageSource.USER, conversation_id=conv.id, sender_id=sender.id,
                receiver_id=json.dumps([other.id]), created_at=ago(d), updated_at=ago(d), **kw,
            )
            n_cmsgs += 1
        if leave:
            pending_leaves.append((conv.id, (ua if leave == "a" else ub).id))
    print(f"✉️  {n_conv} conversations privées ({n_cmsgs} messages)")

    # ---------- Hubs de documents ----------
    n_docs = 0
    for spec in GROUPS:
        for sender_key, fname, lines, d in spec["hub"]:
            stored = write_seed_file(GROUP_HUB_DIR, fname, lines)
            await db.create_hub_docs(path=stored, sender_id=users[sender_key].id, source=HubDocSource.GROUP,
                                     group_id=groups[spec["key"]].id, created_at=ago(d), updated_at=ago(d))
            n_docs += 1
    for sender_key, fname, lines, d in PUBLIC_DOCS:
        if sender_key not in users:
            continue
        stored = write_seed_file(PUBLIC_DIR, fname, lines)
        await db.create_hub_docs(path=stored, sender_id=users[sender_key].id, source=HubDocSource.PUBLIC,
                                 created_at=ago(d), updated_at=ago(d))
        n_docs += 1
    print(f"📚 {n_docs} documents dans les hubs")

    # ---------- Questionnaires et réponses anonymes ----------
    members = lambda key: [users[f"m{i}"] for i in ALLOC[key]]  # noqa: E731
    n_q = n_r = 0

    async def questionnaire(owner, title, items, group=None, period="2026-11", respondents=(), answer_fn=None, close=False):
        nonlocal n_q, n_r
        content = json.dumps({"items": items}, ensure_ascii=False)
        qn = parse_questionnaire(content)       # même validation que l'API : un questionnaire invalide échoue ici
        q = await db.create_question(owner_id=owner.id, title=title, content=content,
                                     group_id=group.id if group else None, period=period)
        n_q += 1
        for u in respondents:
            # Même format que la route /question/submit : {"answers": {id_question: valeur}}
            given = validate_answers(qn, [AnswerItem(**a) for a in answer_fn()])
            await db.submit_response(q.id, u.id, json.dumps({"answers": given}, ensure_ascii=False))
            n_r += 1
        if close:
            await db.close_question(q.id)
        return q

    # 1) Satisfaction Pionniers : ouvert, 6/7 ont répondu (le 7e la voit dans « à remplir »)
    pm = members("pionniers")
    await questionnaire(users["mariam"], "Satisfaction mensuelle - Les Pionniers", SAT_ITEMS, groups["pionniers"],
                        respondents=pm[:6], answer_fn=lambda: sat_answers(rng, 4.3, SAT_COMMENTS_GOOD))
    # 2) Bâtisseurs : seulement 2 réponses (m35 dont le compte sera supprimé) → sous le seuil d'anonymat
    bm = members("batisseurs")
    await questionnaire(users["rod"], "Satisfaction mensuelle - Les Bâtisseurs", SAT_ITEMS, groups["batisseurs"],
                        respondents=[bm[0], users["m35"]], answer_fn=lambda: sat_answers(rng, 3.8, SAT_COMMENTS_GOOD))
    # 3) Blouses : clos, période précédente, résultats plus contrastés
    await questionnaire(users["chantal"], "Satisfaction d'octobre - Les Blouses Blanches", SAT_ITEMS, groups["blouses"],
                        period="2026-10", respondents=members("blouses"), answer_fn=lambda: sat_answers(rng, 3.2, SAT_COMMENTS_BAD), close=True)
    # 4) Plaidoiries : ouvert, personne n'a répondu
    await questionnaire(users["eric"], "Satisfaction mensuelle - Les Plaidoiries", SAT_ITEMS, groups["plaidoiries"])
    # 5) Plume et Papier : 1 réponse (mentor peu actif)
    await questionnaire(users["nadege"], "Satisfaction mensuelle - Plume et Papier", SAT_ITEMS, groups["plume"],
                        respondents=members("plume")[:1], answer_fn=lambda: sat_answers(rng, 2.5, SAT_COMMENTS_BAD))
    if admin:
        # 6) Admin → groupe sans mentor
        await questionnaire(admin, "Avenir du groupe Les Étoiles", ETOILES_ITEMS, groups["etoiles"],
                            respondents=members("etoiles")[:4],
                            answer_fn=lambda: [{"id": "q1", "value": rng.choice(ETOILES_ITEMS[0]["choices"])},
                                               {"id": "q2", "value": rng.choice(["Merci de nous écouter.", "On aimerait garder l'esprit d'équipe."])}])
        # 7) Enquête publique : ouverte à tout connecté, 15 répondants (mentors + mentorés)
        pool = [users[k] for k in ("mariam", "rod", "chantal", "eric", "sam")] + [users[f"m{i}"] for i in (0, 1, 2, 3, 4, 7, 9, 13, 18, 22, 25, 27)]
        await questionnaire(admin, "Enquête de satisfaction de la plateforme", PLATFORM_ITEMS, None,
                            respondents=pool[:15], answer_fn=lambda: [
                                {"id": "q1", "value": rng.choice([3, 4, 4, 5, 5])},
                                {"id": "q2", "value": rng.choice(PLATFORM_ITEMS[1]["choices"])},
                                {"id": "q3", "value": rng.choice([3, 4, 4, 5])},
                                *([{"id": "q4", "value": rng.choice(["Une application mobile.", "Notifications par SMS.", "Plus de documents dans le hub."])}] if rng.random() < 0.6 else [])])
    print(f"📝 {n_q} questionnaires, {n_r} réponses anonymes")

    # ---------- Événements « après coup » (départs, suppression) ----------
    leaves = 0
    for conv_id, uid in pending_leaves:
        await db.leave_conversation(conv_id, uid)
        leaves += 1
    await db.leave_group(groups["etoiles"].id, users["idriss"].id)       # message système « Le mentor a quitté le groupe. »
    files = await db.delete_account(users["m35"].id, users["m35"].id)    # compte anonymisé, messages conservés
    for kind, name in files:
        if kind == "profile_img":
            try:
                os.unlink(os.path.join(PROFILE_DIR, name))
            except FileNotFoundError:
                pass
    print(f"🚪 {leaves} conversation(s) quittée(s), mentor de 'Les Étoiles' parti, 1 compte supprimé (anonymisé)")

    MANIFEST.write_text(json.dumps(_created_files))
    print("\n✅ Démo prête.")
    print(f"   Mot de passe de TOUS les comptes de démo : {SEED_PASSWORD}")
    print(f"   Phrases secrètes : '{SEED_SECRET1}' et '{SEED_SECRET2}'")
    print("   Exemples : mariam_h (mentor, groupe plein) · eric_gbg (groupe trop petit) · sam_kakpo (mentor sans groupe)")
    print("   Détail de tous les scénarios : USERS.md")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
