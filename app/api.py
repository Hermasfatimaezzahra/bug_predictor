"""app/api.py : logique de l'application (import d'un projet, analyse, classement).

Cette couche ne dépend ni de l'interface ni de la base de données :
elle reçoit un projet, le place dans un dossier, appelle le modèle et renvoie les résultats.

Stories couvertes : US2 (import d'un fichier), US3 (import par lien Git),
US4 (probabilité de bogue), US5 (classement des fichiers).
"""
import os
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

from core.bug_predictor import EXTENSIONS, BugPredictor

DOSSIER_MODELE = Path(__file__).resolve().parent.parent / "data" / "modele"
MODES = ("prioritaire", "equilibre", "sensible")
DELAI_CLONAGE = 300  # secondes
MOTIF_LIEN_GIT = re.compile(r"^https://[\w.-]+/[\w.-]+/[\w.-]+?(\.git)?/?$")


class ErreurImport(Exception):
    """Le projet n'a pas pu être importé : le message est destiné à l'utilisateur."""


# ---------- US2 : import d'un fichier ----------

def importer_fichier(nom, contenu):
    """Place un fichier source, ou une archive ZIP, dans un nouveau dossier et renvoie ce dossier."""
    if not contenu:
        raise ErreurImport("Le fichier est vide.")
    dossier = Path(tempfile.mkdtemp(prefix="projet_"))
    nom = Path(nom).name
    if nom.lower().endswith(".zip"):
        _extraire_zip(contenu, dossier)
    elif nom.lower().endswith(EXTENSIONS):
        (dossier / nom).write_bytes(contenu)
    else:
        raise ErreurImport(f"Format non pris en charge : {nom}. Formats acceptés : .zip, {', '.join(EXTENSIONS)}")
    if not _contient_du_code(dossier):
        raise ErreurImport("Aucun fichier C ou C++ trouvé dans le projet.")
    return dossier


def _extraire_zip(contenu, dossier):
    archive = dossier / "archive.zip"
    archive.write_bytes(contenu)
    try:
        with zipfile.ZipFile(archive) as z:
            for membre in z.namelist():
                cible = (dossier / membre).resolve()
                if not cible.is_relative_to(dossier.resolve()):   # refuse « ../ » qui sortirait du dossier
                    raise ErreurImport("L'archive contient un chemin dangereux.")
            z.extractall(dossier)
    except zipfile.BadZipFile:
        raise ErreurImport("L'archive ZIP est illisible.")
    finally:
        archive.unlink(missing_ok=True)


# ---------- US3 : import par lien Git ----------

def importer_git(lien):
    """Clone un dépôt Git public dans un nouveau dossier et renvoie ce dossier."""
    lien = (lien or "").strip()
    if not MOTIF_LIEN_GIT.match(lien):
        raise ErreurImport("Ce n'est pas un lien de dépôt valide (exemple : https://github.com/libuv/libuv).")
    dossier = Path(tempfile.mkdtemp(prefix="depot_"))
    try:
        subprocess.run(["git", "clone", "--quiet", "--depth", "1", lien, str(dossier)],
                       check=True, capture_output=True, timeout=DELAI_CLONAGE,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    except subprocess.CalledProcessError:
        raise ErreurImport("Dépôt introuvable ou inaccessible.")
    except subprocess.TimeoutExpired:
        raise ErreurImport("Le téléchargement du dépôt a pris trop de temps.")
    if not _contient_du_code(dossier):
        raise ErreurImport("Aucun fichier C ou C++ trouvé dans le dépôt.")
    return dossier


# ---------- US4 et US5 : analyse et classement ----------

_predicteur = None


def predicteur():
    """Charge le modèle une seule fois (il pèse environ 19 Mo)."""
    global _predicteur
    if _predicteur is None:
        _predicteur = BugPredictor(DOSSIER_MODELE / "bug_predictor_model.joblib",
                                   DOSSIER_MODELE / "bug_predictor_metadata.json")
    return _predicteur


def analyser(dossier, mode="equilibre"):
    """Renvoie (fonctions, fichiers) : un tableau par fonction et un tableau par fichier.

    fonctions : risque (probabilité de bogue), a_risque, rang          -> US4
    fichiers  : déjà triés du plus risqué au moins risqué              -> US5
    """
    if mode not in MODES:
        raise ValueError(f"Mode inconnu : {mode}. Modes possibles : {', '.join(MODES)}")
    fonctions, fichiers = predicteur().analyser(str(dossier), mode)
    if fonctions.empty:
        raise ErreurImport("Aucune fonction analysable dans ce projet.")
    return fonctions, fichiers


def _contient_du_code(dossier):
    return any(f.suffix.lower() in EXTENSIONS for f in Path(dossier).rglob("*") if f.is_file())

