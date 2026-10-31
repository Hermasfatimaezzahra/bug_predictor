"""ArbreDecision : hérite de ModeleRisque."""
from sklearn.tree import DecisionTreeClassifier
from core.model import ModeleRisque


class ArbreDecision(ModeleRisque):
    def __init__(self):
        super().__init__("Arbre de décision")
        self.modele = DecisionTreeClassifier(class_weight="balanced")

    def entrainer(self, X, y):
        self.modele.fit(X, y)

    def predire_proba(self, X):
        return self.modele.predict_proba(X)[:, 1]
