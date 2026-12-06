"""app/base_donnees.py : base de données SQLite (un seul fichier : data/bug_predictor.db).

Tables (schéma du document de conception) :
    utilisateur      : comptes et rôles (US1)
    projet           : projets importés : code collé, fichier ou lien Git (US2, US3)
    prediction       : une analyse d'un projet, avec le mode utilisé (US4)
    resultat_fichier : le résultat de chaque fichier pour une prédiction (US4, US5)

Les comptes se créent depuis l'interface (inscription). En ligne de commande, on peut aussi :
    python -m app.base_donnees creer-compte email@exemple.com [utilisateur|administrateur]
    python -m app.base_donnees changer-mot-de-passe email@exemple.com
Le mot de passe est demandé au clavier (il ne s'affiche pas et ne reste pas dans l'historique du terminal).
Le premier administrateur se crée en ligne de commande ; il gère ensuite les comptes depuis l'interface.
"""
import getpass
import hashlib
import hmac
import os
import re
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pandas as pd

# Emplacement de la base : data/bug_predictor.db, ou la variable BUG_PREDICTOR_DB (conteneur Docker)
CHEMIN_BASE = Path(os.environ.get("BUG_PREDICTOR_DB",
                                  Path(__file__).resolve().parent.parent / "data" / "bug_predictor.db"))
ROLES = ("utilisateur", "administrateur")
LONGUEUR_MIN_MOT_DE_PASSE = 8
MOTIF_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ErreurCompte(ValueError):
    """Le compte n'a pas pu être créé ou modifié : le message est destiné à l'utilisateur."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS utilisateur (
    id_utilisateur INTEGER PRIMARY KEY AUTOINCREMENT,
    email          TEXT NOT NULL UNIQUE,
    mot_de_passe   TEXT NOT NULL,
    role           TEXT NOT NULL CHECK (role IN ('utilisateur', 'administrateur'))
);
CREATE TABLE IF NOT EXISTS projet (
    id_projet      INTEGER PRIMARY KEY AUTOINCREMENT,
    id_utilisateur INTEGER NOT NULL REFERENCES utilisateur(id_utilisateur),
    nom            TEXT NOT NULL,
    source         TEXT NOT NULL CHECK (source IN ('CODE', 'FICHIER', 'GIT')),
    url_git        TEXT,
    date_import    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prediction (
    id_prediction  INTEGER PRIMARY KEY AUTOINCREMENT,
    id_projet      INTEGER NOT NULL REFERENCES projet(id_projet),
    modele         TEXT NOT NULL,
    mode           TEXT NOT NULL,
    date           TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS resultat_fichier (
    id_resultat        INTEGER PRIMARY KEY AUTOINCREMENT,
    id_prediction      INTEGER NOT NULL REFERENCES prediction(id_prediction),
    chemin             TEXT NOT NULL,
    nb_fonctions       INTEGER NOT NULL,
    nb_lignes          INTEGER NOT NULL,
    risque_fichier     REAL NOT NULL,
    risque_max         REAL NOT NULL,
    fonctions_a_risque INTEGER NOT NULL,
    fonction_la_plus_risquee TEXT
);
"""


@contextmanager
def connexion(chemin=None):
    """Ouvre la base, crée les tables si besoin, valide les changements, puis ferme toujours la connexion."""
    base = sqlite3.connect(chemin or CHEMIN_BASE)
    try:
        base.execute("PRAGMA foreign_keys = ON")
        base.executescript(SCHEMA)
        _migrer(base)
        yield base
        base.commit()
    except Exception:
        base.rollback()
        raise
    finally:
        base.close()


def _migrer(base):
    """Une base créée avant l'ajout du code collé n'accepte pas source = 'CODE' : on reconstruit la table projet."""
    schema_projet = base.execute("SELECT sql FROM sqlite_master WHERE name = 'projet'").fetchone()[0]
    if "'CODE'" in schema_projet:
        return
    nouvelle = schema_projet.replace("'FICHIER', 'GIT'", "'CODE', 'FICHIER', 'GIT'").replace("projet", "projet_neuf", 1)
    base.execute("PRAGMA foreign_keys = OFF")   # procédure de SQLite pour changer une contrainte
    base.executescript(nouvelle + "; INSERT INTO projet_neuf SELECT * FROM projet; DROP TABLE projet;"
                       " ALTER TABLE projet_neuf RENAME TO projet;")
    base.execute("PRAGMA foreign_keys = ON")


def _maintenant():
    return datetime.now().isoformat(timespec="seconds")


# ---------- Mots de passe : jamais stockés en clair ----------

def _hacher(mot_de_passe, sel=None):
    sel = sel or os.urandom(16)
    empreinte = hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode(), sel, 200_000)
    return sel.hex() + ":" + empreinte.hex()


def _verifier(mot_de_passe, stocke):
    sel, _ = stocke.split(":")
    return hmac.compare_digest(_hacher(mot_de_passe, bytes.fromhex(sel)), stocke)


# ---------- US1 et US11 : comptes et authentification ----------

def _verifier_email(email):
    email = (email or "").strip().lower()
    if not MOTIF_EMAIL.match(email):
        raise ErreurCompte("Adresse email invalide (exemple : nom@exemple.com).")
    return email


def _verifier_mot_de_passe(mot_de_passe):
    if len(mot_de_passe or "") < LONGUEUR_MIN_MOT_DE_PASSE:
        raise ErreurCompte(f"Le mot de passe doit contenir au moins {LONGUEUR_MIN_MOT_DE_PASSE} caractères.")


def creer_compte(email, mot_de_passe, role="utilisateur", chemin=None):
    """Crée un compte ; lève ErreurCompte si l'email, le mot de passe ou le rôle ne conviennent pas."""
    if role not in ROLES:
        raise ErreurCompte(f"Rôle inconnu : {role}")
    email = _verifier_email(email)
    _verifier_mot_de_passe(mot_de_passe)
    try:
        with connexion(chemin) as base:
            base.execute("INSERT INTO utilisateur (email, mot_de_passe, role) VALUES (?, ?, ?)",
                         (email, _hacher(mot_de_passe), role))
    except sqlite3.IntegrityError:
        raise ErreurCompte("Un compte existe déjà avec cet email.")


def changer_mot_de_passe(email, mot_de_passe, chemin=None):
    """Renvoie True si le compte existe et que son mot de passe a été changé."""
    _verifier_mot_de_passe(mot_de_passe)
    with connexion(chemin) as base:
        modifie = base.execute("UPDATE utilisateur SET mot_de_passe = ? WHERE email = ?",
                               (_hacher(mot_de_passe), email.strip().lower())).rowcount
    return modifie == 1


def authentifier(email, mot_de_passe, chemin=None):
    """Renvoie {"id", "email", "role"} si les identifiants sont valides, sinon None."""
    with connexion(chemin) as base:
        ligne = base.execute("SELECT id_utilisateur, email, mot_de_passe, role FROM utilisateur WHERE email = ?",
                             ((email or "").strip().lower(),)).fetchone()
    if ligne and _verifier(mot_de_passe or "", ligne[2]):
        return {"id": ligne[0], "email": ligne[1], "role": ligne[3]}
    return None


# ---------- Administration des comptes ----------

def comptes(chemin=None):
    """Liste des comptes avec leur nombre d'analyses."""
    with connexion(chemin) as base:
        return pd.read_sql_query(
            "SELECT u.id_utilisateur, u.email, u.role,"
            " (SELECT COUNT(*) FROM prediction p JOIN projet j ON j.id_projet = p.id_projet"
            "  WHERE j.id_utilisateur = u.id_utilisateur) AS nb_analyses"
            " FROM utilisateur u ORDER BY u.email", base)


def changer_role(id_utilisateur, role, chemin=None):
    if role not in ROLES:
        raise ErreurCompte(f"Rôle inconnu : {role}")
    with connexion(chemin) as base:
        base.execute("UPDATE utilisateur SET role = ? WHERE id_utilisateur = ?", (role, id_utilisateur))


def supprimer_compte(id_utilisateur, chemin=None):
    """Supprime un compte et toutes ses analyses."""
    with connexion(chemin) as base:
        projets = "SELECT id_projet FROM projet WHERE id_utilisateur = ?"
        base.execute(f"DELETE FROM resultat_fichier WHERE id_prediction IN"
                     f" (SELECT id_prediction FROM prediction WHERE id_projet IN ({projets}))", (id_utilisateur,))
        base.execute(f"DELETE FROM prediction WHERE id_projet IN ({projets})", (id_utilisateur,))
        base.execute("DELETE FROM projet WHERE id_utilisateur = ?", (id_utilisateur,))
        base.execute("DELETE FROM utilisateur WHERE id_utilisateur = ?", (id_utilisateur,))


# ---------- US2, US3, US4 : enregistrement d'une analyse ----------

def enregistrer_analyse(id_utilisateur, nom, source, url_git, mode, modele, fichiers, chemin=None):
    """Enregistre le projet, la prédiction et un résultat par fichier. Renvoie l'id de la prédiction."""
    with connexion(chemin) as base:
        id_projet = base.execute(
            "INSERT INTO projet (id_utilisateur, nom, source, url_git, date_import) VALUES (?, ?, ?, ?, ?)",
            (id_utilisateur, nom, source, url_git, _maintenant())).lastrowid
        id_prediction = base.execute(
            "INSERT INTO prediction (id_projet, modele, mode, date) VALUES (?, ?, ?, ?)",
            (id_projet, modele, mode, _maintenant())).lastrowid
        base.executemany(
            "INSERT INTO resultat_fichier (id_prediction, chemin, nb_fonctions, nb_lignes, risque_fichier, risque_max,"
            " fonctions_a_risque, fonction_la_plus_risquee) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [(id_prediction, chemin_fichier, int(r.fonctions), int(r.lignes), float(r.risque_fichier),
              float(r.risque_max), int(r.fonctions_a_risque), r.fonction_la_plus_risquee)
             for chemin_fichier, r in fichiers.iterrows()])
    return id_prediction


# ---------- US5 : relire les analyses enregistrées ----------

def analyses_de(id_utilisateur, chemin=None):
    """Liste des analyses d'un utilisateur, la plus récente en premier."""
    with connexion(chemin) as base:
        return pd.read_sql_query(
            "SELECT p.id_prediction, j.nom, j.source, p.mode, p.date,"
            " (SELECT COUNT(*) FROM resultat_fichier r WHERE r.id_prediction = p.id_prediction) AS nb_fichiers"
            " FROM prediction p JOIN projet j ON j.id_projet = p.id_projet"
            " WHERE j.id_utilisateur = ? ORDER BY p.id_prediction DESC", base, params=(id_utilisateur,))


def classement_enregistre(id_prediction, chemin=None):
    """Classement des fichiers d'une prédiction, du plus risqué au moins risqué."""
    with connexion(chemin) as base:
        return pd.read_sql_query(
            "SELECT chemin, nb_fonctions, nb_lignes, risque_fichier, risque_max, fonctions_a_risque,"
            " fonction_la_plus_risquee FROM resultat_fichier WHERE id_prediction = ?"
            " ORDER BY risque_fichier DESC", base, params=(id_prediction,))


def supprimer_analyse(id_prediction, id_utilisateur, chemin=None):
    """Supprime une analyse de l'utilisateur (et son projet s'il n'a plus d'analyse). Renvoie True si supprimée."""
    with connexion(chemin) as base:
        ligne = base.execute("SELECT p.id_projet FROM prediction p JOIN projet j ON j.id_projet = p.id_projet"
                             " WHERE p.id_prediction = ? AND j.id_utilisateur = ?",
                             (id_prediction, id_utilisateur)).fetchone()
        if not ligne:
            return False
        base.execute("DELETE FROM resultat_fichier WHERE id_prediction = ?", (id_prediction,))
        base.execute("DELETE FROM prediction WHERE id_prediction = ?", (id_prediction,))
        base.execute("DELETE FROM projet WHERE id_projet = ? AND NOT EXISTS"
                     " (SELECT 1 FROM prediction WHERE id_projet = ?)", (ligne[0], ligne[0]))
    return True


def _demander_mot_de_passe():
    while True:
        premier = getpass.getpass("Mot de passe : ")
        if len(premier) < LONGUEUR_MIN_MOT_DE_PASSE:
            print(f"Le mot de passe doit contenir au moins {LONGUEUR_MIN_MOT_DE_PASSE} caractères.")
        elif premier != getpass.getpass("Confirmez le mot de passe : "):
            print("Les deux saisies sont différentes, recommencez.")
        else:
            return premier


def _ligne_de_commande(arguments):
    if len(arguments) in (2, 3) and arguments[0] == "creer-compte":
        email, role = arguments[1], arguments[2] if len(arguments) == 3 else "utilisateur"
        mot_de_passe = _demander_mot_de_passe()
        try:
            creer_compte(email, mot_de_passe, role)
        except ErreurCompte as erreur:
            print(erreur)
            return
        print(f"Compte créé : {email}")
    elif len(arguments) == 2 and arguments[0] == "changer-mot-de-passe":
        email, mot_de_passe = arguments[1], _demander_mot_de_passe()
        if not changer_mot_de_passe(email, mot_de_passe):
            print(f"Aucun compte avec cet email : {email}")
            return
        print(f"Mot de passe changé : {email}")
    else:
        print(__doc__)
        return
    # vérification immédiate : le compte fonctionne-t-il ?
    print("Vérification : connexion réussie." if authentifier(email, mot_de_passe) else "Vérification : échec.")


if __name__ == "__main__":
    _ligne_de_commande(sys.argv[1:])
