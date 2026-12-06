"""core/jeu_donnees.py : la classe Dataset du projet (les 5 datasets NASA PROMISE).

Les fichiers bruts sont dans data/brutes/. S'il en manque un, il est téléchargé depuis le dépôt public
utilisé par le notebook (étape 2), puis gardé dans data/brutes/.
"""
import time
import urllib.request
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

from utils.preprocessing import VARIABLES, harmoniser, nettoyer

DOSSIER_BRUTES = Path(__file__).resolve().parent.parent / "data" / "brutes"
SOURCES = ["https://raw.githubusercontent.com/ApoorvaKrisna/NASA-promise-dataset-repository/main/",
           "https://cdn.jsdelivr.net/gh/ApoorvaKrisna/NASA-promise-dataset-repository@main/"]


class JeuDonneesNASA:
    """Charge, nettoie et découpe les datasets NASA. Une ligne = un module (une fonction)."""

    PROJETS = ("CM1", "JM1", "KC1", "KC2", "PC1")
    LIGNES_ATTENDUES = {"CM1": 498, "JM1": 13204, "KC1": 2109, "KC2": 522, "PC1": 1109}

    def __init__(self, dossier=DOSSIER_BRUTES, telecharger=True):
        self.dossier = Path(dossier)
        self.telecharger = telecharger
        self.brut = None      # 17 442 lignes, colonnes harmonisées
        self.propre = None    # 10 491 lignes après nettoyage
        self.suivi = None     # lignes restantes après chaque règle

    # ---------- import ----------

    def _chemin(self, projet):
        return self.dossier / f"{projet.lower()}.csv"

    def _telecharger(self, projet):
        self.dossier.mkdir(parents=True, exist_ok=True)
        chemin, derniere_erreur = self._chemin(projet), None
        for base in SOURCES:
            for essai in range(3):
                try:
                    urllib.request.urlretrieve(base + chemin.name, chemin.with_suffix(".tmp"))
                    chemin.with_suffix(".tmp").replace(chemin)
                    return
                except Exception as erreur:
                    derniere_erreur = erreur
                    time.sleep(2 * (essai + 1))
        raise RuntimeError(f"Impossible de télécharger {projet} ({derniere_erreur}). "
                           f"Déposez {chemin.name} dans {self.dossier}.")

    def charger(self):
        """Lit les 5 fichiers CSV et harmonise leurs colonnes."""
        tableaux = []
        for projet in self.PROJETS:
            if not self._chemin(projet).exists():
                if not self.telecharger:
                    raise FileNotFoundError(f"{self._chemin(projet)} est absent.")
                self._telecharger(projet)
            df = pd.read_csv(self._chemin(projet))
            if len(df) != self.LIGNES_ATTENDUES[projet]:
                print(f"[attention] {projet} : {len(df)} lignes au lieu de {self.LIGNES_ATTENDUES[projet]}.")
            tableaux.append(harmoniser(df, projet))
        self.brut = pd.concat(tableaux, ignore_index=True)
        return self

    # ---------- prétraitement ----------

    def nettoyer(self):
        """Applique les règles de utils/preprocessing.py."""
        if self.brut is None:
            self.charger()
        self.propre, self.suivi = nettoyer(self.brut)
        return self

    # ---------- accès aux données ----------

    def _donnees(self):
        if self.propre is None:
            self.nettoyer()
        return self.propre

    @property
    def X(self):
        """Les 17 variables du modèle."""
        return self._donnees()[VARIABLES]

    @property
    def y(self):
        """La cible : 1 si au moins un défaut a été signalé."""
        return self._donnees()["defects"]

    @property
    def projets(self):
        return self._donnees()["projet"]

    def decouper(self, part_test=0.20, graine=42):
        """Découpage reproductible 80 / 20, stratifié par projet et par cible (étape 5 du notebook).

        Renvoie X_train, X_test, y_train, y_test, projets_train, projets_test.
        """
        strates = self.projets + "_" + self.y.astype(str)
        return train_test_split(self.X, self.y, self.projets, test_size=part_test,
                                random_state=graine, stratify=strates)

    def resume(self):
        d = self._donnees()
        return f"{len(d)} modules, {d['defects'].mean():.1%} avec bug, {d['projet'].nunique()} projets"
