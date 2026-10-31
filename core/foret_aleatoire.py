"""ForetAleatoire : hérite de ModeleRisque."""
from sklearn.ensemble import RandomForestClassifier
from core.model import ModeleRisque


class ForetAleatoire(ModeleRisque):
    def __init__(self):
        super().__init__("Forêt aléatoire")
        self.modele = RandomForestClassifier(class_weight="balanced")

    def entrainer(self, X, y):
        self.modele.fit(X, y)

    def predire_proba(self, X):
        return self.modele.predict_proba(X)[:, 1]
