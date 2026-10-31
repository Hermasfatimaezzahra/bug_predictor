"""RegressionLogistique : hérite de ModeleRisque."""
from sklearn.linear_model import LogisticRegression
from core.model import ModeleRisque


class RegressionLogistique(ModeleRisque):
    def __init__(self):
        super().__init__("Régression logistique")
        self.modele = LogisticRegression(max_iter=1000, class_weight="balanced")

    def entrainer(self, X, y):
        self.modele.fit(X, y)

    def predire_proba(self, X):
        return self.modele.predict_proba(X)[:, 1]
