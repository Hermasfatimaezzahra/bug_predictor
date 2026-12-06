"""pipeline/predictor.py : utilise le modèle pour analyser un nouveau projet.

Façade entre les applications (app/api.py, app/interface_utilisateur.py) et le cœur (core/) :
elle reçoit un projet, le place dans un dossier temporaire, appelle le modèle et renvoie les résultats.

Trois sources possibles, comme le demande le sujet :
  - du code collé dans l'interface (importer_code) ;
  - un fichier ou une archive ZIP envoyés depuis l'interface (importer_fichier) ;
  - un dépôt disponible sur Git (importer_git).

Stories couvertes : US2 (import d'un fichier ou de code collé), US3 (import par lien Git),
US4 (score de risque), US5 (classement des fichiers).

Le score de risque est la sortie du modèle (entre 0 et 1). Il sert à classer les fonctions :
ce n'est pas une probabilité calibrée qu'une fonction contienne un bogue.
"""
import os
import re
import subprocess
import tempfile
from pathlib import Path

from core.bug_predictor import EXTENSIONS, BugPredictor, analyser_depot
from utils.fichiers import ArchiveInvalide, contient_du_code, extraire_zip, supprimer_dossier

DOSSIER_MODELE = Path(__file__).resolve().parent.parent / "data" / "modele"
MODES = ("prioritaire", "equilibre", "sensible")
LANGAGES = {"c": ".c", "cpp": ".cpp"}      # langage du code collé -> extension du fichier créé
TAILLE_MAX_CODE = 2_000_000                # caractères acceptés pour du code collé
DELAI_CLONAGE = 300                        # secondes
MOTIF_LIEN_GIT = re.compile(r"^https://[\w.-]+/[\w.-]+/[\w.-]+?(\.git)?/?$")


class ErreurImport(Exception):
    """Le projet n'a pas pu être importé ou analysé : le message est destiné à l'utilisateur."""


class Predicteur:
    """Importe un projet et le fait analyser par le modèle unique de l'application."""

    def __init__(self, dossier_modele=DOSSIER_MODELE):
        self.dossier_modele = Path(dossier_modele)
        self._modele = None

    @property
    def modele(self):
        """Le BugPredictor, chargé au premier usage seulement (le fichier pèse environ 19 Mo)."""
        if self._modele is None:
            self._modele = BugPredictor(self.dossier_modele / "bug_predictor_model.joblib",
                                        self.dossier_modele / "bug_predictor_metadata.json")
        return self._modele

    @property
    def meta(self):
        """La fiche du modèle : nom, variables, seuils, performances mesurées."""
        return self.modele.meta

    # ---------- US2 : code collé, fichier ou archive ZIP ----------

    def importer_code(self, code, langage="c"):
        """Écrit le code collé dans un fichier source, dans un nouveau dossier, et renvoie ce dossier."""
        if langage not in LANGAGES:
            raise ErreurImport(f"Langage inconnu : {langage}. Langages possibles : {', '.join(LANGAGES)}")
        if not (code or "").strip():
            raise ErreurImport("Le code est vide.")
        if len(code) > TAILLE_MAX_CODE:
            raise ErreurImport("Le code collé est trop long : importez plutôt un fichier ou une archive ZIP.")
        return self.importer_fichier("code_colle" + LANGAGES[langage], code.encode("utf-8"))

    def importer_fichier(self, nom, contenu):
        """Place un fichier source, ou une archive ZIP, dans un nouveau dossier et renvoie ce dossier."""
        if not contenu:
            raise ErreurImport("Le fichier est vide.")
        nom = Path(nom).name
        if not nom.lower().endswith((".zip",) + EXTENSIONS):
            raise ErreurImport(f"Format non pris en charge : {nom}. Formats acceptés : .zip, {', '.join(EXTENSIONS)}")
        dossier = Path(tempfile.mkdtemp(prefix="projet_"))
        try:
            if nom.lower().endswith(".zip"):
                extraire_zip(contenu, dossier)
            else:
                (dossier / nom).write_bytes(contenu)
        except ArchiveInvalide as erreur:
            supprimer_dossier(dossier)
            raise ErreurImport(str(erreur))
        if not contient_du_code(dossier, EXTENSIONS):
            supprimer_dossier(dossier)
            raise ErreurImport("Aucun fichier C ou C++ trouvé dans le projet.")
        return dossier

    # ---------- US3 : import par lien Git ----------

    def importer_git(self, lien):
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
            supprimer_dossier(dossier)
            raise ErreurImport("Dépôt introuvable ou inaccessible.")
        except subprocess.TimeoutExpired:
            supprimer_dossier(dossier)
            raise ErreurImport("Le téléchargement du dépôt a pris trop de temps.")
        if not contient_du_code(dossier, EXTENSIONS):
            supprimer_dossier(dossier)
            raise ErreurImport("Aucun fichier C ou C++ trouvé dans le dépôt.")
        return dossier

    @staticmethod
    def nom_du_depot(lien):
        """Nom lisible d'un dépôt : « https://github.com/DaveGamble/cJSON.git » -> « cJSON »."""
        nom = (lien or "").strip().rstrip("/").split("/")[-1]
        return nom[:-4] if nom.lower().endswith(".git") else nom

    # ---------- US4 et US5 : analyse et classement ----------

    def analyser(self, dossier, mode="equilibre", supprimer=True):
        """Renvoie (fonctions, fichiers) : un tableau par fonction et un tableau par fichier.

        fonctions : risque (score de risque), a_risque, rang               -> US4
        fichiers  : déjà triés du plus risqué au moins risqué              -> US5
        Le dossier temporaire du projet est supprimé à la fin (supprimer=True).
        """
        try:
            if mode not in MODES:
                raise ValueError(f"Mode inconnu : {mode}. Modes possibles : {', '.join(MODES)}")
            mesures = analyser_depot(str(dossier))
            if mesures.empty or not (mesures["n"] > 0).any():
                raise ErreurImport("Aucune fonction trouvée dans ce projet : les fichiers ne contiennent que des "
                                   "déclarations (fichiers d'en-tête, variables, prototypes).")
            fonctions = self.modele.scorer_fonctions(mesures, mode)
            return fonctions, self.modele.agreger_fichiers(fonctions)
        finally:
            if supprimer:
                supprimer_dossier(dossier)


_instance = None


def predicteur():
    """Singleton : toute l'application partage le même Predicteur, donc le même modèle chargé une fois."""
    global _instance
    if _instance is None:
        _instance = Predicteur()
    return _instance
