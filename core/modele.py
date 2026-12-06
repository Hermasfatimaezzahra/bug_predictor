"""core/modele.py : le modèle retenu par le notebook (étapes 6 et 7).

Le notebook a comparé 11 à 13 algorithmes sur deux terrains (projets connus, projet inconnu).
Le gagnant est un Ensemble : la moyenne des probabilités d'une régression logistique
et d'Extra Trees, après log(1 + x) et normalisation. Aucune calibration n'est ajoutée.
"""
import numpy as np
from sklearn.ensemble import ExtraTreesClassifier, VotingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler


class ModeleEnsemble:
    """Fabrique le pipeline scikit-learn du modèle, avec les réglages trouvés dans le notebook."""

    NOM = "Ensemble"
    CALIBRATION = "aucune"

    def __init__(self, graine=42, n_arbres=300, C=0.1, min_samples_leaf=3, max_features=0.3):
        self.graine = graine
        self.n_arbres = n_arbres
        self.C = C
        self.min_samples_leaf = min_samples_leaf
        self.max_features = max_features

    def construire(self):
        """Renvoie un pipeline neuf, non entraîné : log(1 + x) → normalisation → Ensemble."""
        regression = LogisticRegression(C=self.C, max_iter=5000, random_state=self.graine)
        arbres = ExtraTreesClassifier(n_estimators=self.n_arbres, min_samples_leaf=self.min_samples_leaf,
                                      max_features=self.max_features, n_jobs=1, random_state=self.graine)
        return Pipeline([("log", FunctionTransformer(np.log1p, feature_names_out="one-to-one")),
                         ("scaler", StandardScaler()),
                         ("clf", VotingClassifier([("lr", regression), ("et", arbres)], voting="soft"))])
