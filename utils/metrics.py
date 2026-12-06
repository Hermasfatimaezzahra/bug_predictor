"""utils/metrics.py : mesures de performance et choix des seuils (étapes 5 et 8 du notebook).

Fonctions utilitaires, sans IA : elles mesurent ce que produit le modèle.
"""
import numpy as np
from sklearn.metrics import (average_precision_score, brier_score_loss, f1_score, matthews_corrcoef,
                             precision_score, recall_score, roc_auc_score)


def rappel_top(y_vrai, scores, part=0.20):
    """Part des bugs trouvés en relisant les part × 100 % de modules les mieux classés."""
    y_vrai = np.asarray(y_vrai)
    k = int(np.ceil(part * len(y_vrai)))
    ordre = np.argsort(-np.asarray(scores, dtype=float), kind="stable")[:k]
    return float(y_vrai[ordre].sum() / max(y_vrai.sum(), 1))


def classement(y_vrai, scores):
    """Mesures qui ne dépendent pas d'un seuil : les bugs sont-ils en haut du classement ?"""
    return {"PR_AUC": float(average_precision_score(y_vrai, scores)),
            "ROC_AUC": float(roc_auc_score(y_vrai, scores)),
            "Rappel_top20": rappel_top(y_vrai, scores)}


def toutes(y_vrai, proba):
    """Classement + score de Brier (justesse des probabilités, plus bas = mieux)."""
    return {**classement(y_vrai, proba), "Brier": float(brier_score_loss(y_vrai, proba))}


def decision(y_vrai, scores, seuil):
    """Mesures au seuil choisi : part de modules signalés, rappel, précision, F1, MCC."""
    pred = (np.asarray(scores) >= seuil).astype(int)
    return {"Modules_signales": float(pred.mean()),
            "Rappel": float(recall_score(y_vrai, pred, zero_division=0)),
            "Precision": float(precision_score(y_vrai, pred, zero_division=0)),
            "F1": float(f1_score(y_vrai, pred, zero_division=0)),
            "MCC": float(matthews_corrcoef(y_vrai, pred))}


def meilleur_seuil(y_vrai, scores, critere=matthews_corrcoef):
    """Seuil, parmi 97 quantiles des scores, qui maximise le critère."""
    candidats = np.unique(np.quantile(scores, np.linspace(0.02, 0.98, 97)))
    return float(candidats[int(np.argmax([critere(y_vrai, (scores >= c).astype(int)) for c in candidats]))])


def seuils_de_decision(y_vrai, scores):
    """Les trois modes de l'application, calculés sur des scores hors-plis.

    prioritaire : signale les 10 % de modules les plus risqués ;
    equilibre   : maximise le MCC ;
    sensible    : 75 % des modules bogués ont un score au-dessus.
    """
    y_vrai, scores = np.asarray(y_vrai), np.asarray(scores)
    return {"prioritaire": float(np.quantile(scores, 0.90)),
            "equilibre": meilleur_seuil(y_vrai, scores, matthews_corrcoef),
            "sensible": float(np.quantile(scores[y_vrai == 1], 0.25))}
