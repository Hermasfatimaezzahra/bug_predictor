"""pipeline/trainer.py : entraîne le modèle final et produit ses deux fichiers (étapes 8 et 12 du notebook).

  1. les seuils des trois modes sont calculés sur des scores hors-plis de l'entraînement (80 %) ;
  2. le modèle est réentraîné sur 100 % des données propres ;
  3. bug_predictor_model.joblib et bug_predictor_metadata.json sont écrits.

Le modèle livré dans data/modele/ a été produit par le notebook, exécuté sur Google Colab.
Ce script refait le même entraînement en local ; par défaut il écrit dans un autre dossier
pour ne jamais écraser le modèle livré.

Lancer :  python -m pipeline.trainer                       (écrit dans data/modele_reentraine/)
          python -m pipeline.trainer --sortie data/modele  (remplace le modèle de l'application)
"""
import argparse
import json
import platform
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from core.jeu_donnees import JeuDonneesNASA
from core.modele import ModeleEnsemble
from pipeline.evaluator import Evaluateur
from utils.metrics import seuils_de_decision
from utils.preprocessing import VARIABLES

RACINE = Path(__file__).resolve().parent.parent


class Entraineur:
    def __init__(self, fabrique=None, graine=42):
        self.fabrique = fabrique or ModeleEnsemble(graine=graine)
        self.graine = graine

    def calculer_seuils(self, X_train, y_train):
        """Scores hors-plis : chaque module est noté par un modèle qui ne l'a pas vu."""
        plis = StratifiedKFold(5, shuffle=True, random_state=self.graine + 2)
        scores = cross_val_predict(self.fabrique.construire(), X_train, y_train, cv=plis,
                                   method="predict_proba", n_jobs=-1)[:, 1]
        return seuils_de_decision(y_train.to_numpy(), scores)

    def entrainer(self, jeu, evaluer=True):
        """Renvoie (modele, metadonnees)."""
        X_train, _, y_train, _, _, _ = jeu.decouper(graine=self.graine)
        seuils = self.calculer_seuils(X_train, y_train)
        modele = self.fabrique.construire().fit(jeu.X, jeu.y)
        meta = {"modele": self.fabrique.NOM, "calibration": self.fabrique.CALIBRATION,
                "variables": VARIABLES, "seuils": seuils, "seuil_par_defaut": "equilibre",
                "taux_de_bugs_entrainement": float(jeu.y.mean())}
        if evaluer:
            resultat = Evaluateur(self.fabrique, self.graine).evaluer(jeu)
            meta["test_projets_connus"] = {k: round(v, 4) for k, v in resultat["test_projets_connus"].items()}
            meta["test_tri_par_taille"] = {k: round(v, 4) for k, v in resultat["test_tri_par_taille"].items()}
            meta["projet_inconnu_moyenne"] = resultat["projet_inconnu_moyenne"]
        meta["versions"] = {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
                            "numpy": np.__version__, "pandas": pd.__version__}
        return modele, meta

    @staticmethod
    def sauvegarder(modele, meta, dossier):
        dossier = Path(dossier)
        dossier.mkdir(parents=True, exist_ok=True)
        joblib.dump(modele, dossier / "bug_predictor_model.joblib", compress=3)
        with open(dossier / "bug_predictor_metadata.json", "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)
        return dossier


def main(arguments=None):
    parseur = argparse.ArgumentParser(description="Entraîne le modèle Bug Predictor sur les datasets NASA.")
    parseur.add_argument("--sortie", default=str(RACINE / "data" / "modele_reentraine"),
                         help="dossier où écrire le modèle et sa fiche")
    parseur.add_argument("--sans-evaluation", action="store_true", help="ne pas mesurer les performances")
    options = parseur.parse_args(arguments)
    warnings.filterwarnings("ignore", message="Unknown solver options")   # avertissement sans effet de scipy

    jeu = JeuDonneesNASA().nettoyer()
    print(f"Données : {jeu.resume()}")
    modele, meta = Entraineur().entrainer(jeu, evaluer=not options.sans_evaluation)
    dossier = Entraineur.sauvegarder(modele, meta, options.sortie)
    print("Seuils :", {k: round(v, 3) for k, v in meta["seuils"].items()})
    if "test_projets_connus" in meta:
        print("Test, projets connus :", meta["test_projets_connus"])
        print("Projet inconnu, moyenne :", meta["projet_inconnu_moyenne"])
    print(f"Modèle écrit dans {dossier}")


if __name__ == "__main__":
    main()
