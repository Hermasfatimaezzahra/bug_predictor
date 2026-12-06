"""Tests de la partie apprentissage : utils (nettoyage, mesures), core (données, modèle), pipeline (seuils)."""
import numpy as np
import pandas as pd
import pytest

from core.jeu_donnees import JeuDonneesNASA
from core.modele import ModeleEnsemble
from pipeline.trainer import Entraineur
from utils.metrics import decision, meilleur_seuil, rappel_top, seuils_de_decision
from utils.preprocessing import COLONNES_METRIQUES, VARIABLES, harmoniser, nettoyer


# ---------- utils/metrics.py (même vérification que l'étape 5 du notebook) ----------

def test_mesures_sur_un_cas_connu():
    y, s = np.array([1, 0, 1, 0, 0, 0, 0, 0, 0, 0]), np.array([.9, .8, .7, .1, .1, .1, .1, .1, .1, .1])
    assert rappel_top(y, s, 0.2) == 0.5 and rappel_top(y, s, 0.3) == 1.0
    d = decision(y, s, 0.75)
    assert d["Precision"] == pytest.approx(0.5) and d["Rappel"] == pytest.approx(0.5)


def test_trois_seuils_ordonnes():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 500)
    s = np.clip(0.3 * y + rng.normal(0.3, 0.15, 500), 0, 1)
    seuils = seuils_de_decision(y, s)
    assert set(seuils) == {"prioritaire", "equilibre", "sensible"}
    assert seuils["prioritaire"] == pytest.approx(np.quantile(s, 0.90))
    assert (s[y == 1] >= seuils["sensible"]).mean() == pytest.approx(0.75, abs=0.01)
    assert seuils["equilibre"] == meilleur_seuil(y, s)


# ---------- utils/preprocessing.py ----------

def ligne(**valeurs):
    base = dict(zip(COLONNES_METRIQUES, [10.0] * len(COLONNES_METRIQUES)))
    base.update({"n": 20.0, "total_op": 12.0, "total_opnd": 8.0})
    base.update(valeurs)
    return base


def test_harmoniser_noms_et_cible():
    df = pd.DataFrame([{**{k.upper(): v for k, v in ligne().items()}, "problems": "yes"}])
    df = df.rename(columns={"LOCCODEANDCOMMENT": "locCodeAndComment"})
    sortie = harmoniser(df, "KC2")
    assert list(sortie.columns[:21]) == COLONNES_METRIQUES
    assert sortie["defects"].tolist() == [1] and sortie["projet"].tolist() == ["KC2"]


def test_nettoyer_retire_lignes_impossibles_conflits_et_doublons():
    brut = pd.DataFrame([ligne(loc=5.0), ligne(loc=5.0),          # doublon
                         ligne(loc=7.0), ligne(loc=7.0),          # même mesures, cibles différentes
                         ligne(loc=0.0),                          # loc = 0
                         ligne(loc=9.0, n=0.0),                   # Halstead non calculé
                         ligne(loc=11.0, n=99.0)])                # n ≠ total_op + total_opnd
    brut["defects"] = [0, 0, 0, 1, 0, 0, 0]
    brut["projet"] = "CM1"
    propre, suivi = nettoyer(brut)
    assert propre["loc"].tolist() == [5.0]
    assert suivi.loc["brut", "CM1"] == 7 and suivi.loc["doublons", "CM1"] == 1


# ---------- core : données NASA et modèle ----------

def test_jeu_nasa_nettoye_comme_le_notebook():
    jeu = JeuDonneesNASA(telecharger=False).nettoyer()
    assert len(jeu.brut) == 17442 and len(jeu.propre) == 10491
    assert list(jeu.X.columns) == VARIABLES and len(VARIABLES) == 17
    X_train, X_test, *_ = jeu.decouper()
    assert len(X_test) == 2099 and len(X_train) + len(X_test) == 10491


def test_modele_ensemble_construit_un_pipeline_neuf():
    a, b = ModeleEnsemble().construire(), ModeleEnsemble().construire()
    assert a is not b
    assert [nom for nom, _ in a.steps] == ["log", "scaler", "clf"]
    assert a.named_steps["clf"].voting == "soft"


def test_entraineur_retrouve_les_seuils_du_notebook():
    """Les seuils recalculés en local sont ceux du modèle livré, produit par le notebook sur Colab."""
    from pipeline.predictor import predicteur
    jeu = JeuDonneesNASA(telecharger=False).nettoyer()
    X_train, _, y_train, _, _, _ = jeu.decouper()
    seuils = Entraineur(ModeleEnsemble(n_arbres=300)).calculer_seuils(X_train, y_train)
    for mode, valeur in predicteur().meta["seuils"].items():
        assert seuils[mode] == pytest.approx(valeur, abs=1e-6)
