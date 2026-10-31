"""Classe abstraite ModeleRisque (patron Stratégie)."""
from abc import ABC, abstractmethod


class ModeleRisque(ABC):
    def __init__(self, nom):
        self.nom = nom
        self.f1 = self.rappel = self.auc = None
        self.date_entrainement = None

    @abstractmethod
    def entrainer(self, X, y):
        """Entraîne le modèle sur les métriques X et les étiquettes y."""

    @abstractmethod
    def predire_proba(self, X):
        """Retourne la probabilité de bogue pour chaque ligne de X."""
