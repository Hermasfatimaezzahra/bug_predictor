"""Tests de la base de données (CT1, CT2, CT5, CT11, CT13)."""
import pandas as pd
import pytest

from app import base_donnees as bd


@pytest.fixture
def base(tmp_path):
    chemin = tmp_path / "test.db"
    bd.creer_compte("sara@exemple.com", "secret123", chemin=chemin)
    return chemin


def test_ct1_identifiants_valides(base):
    utilisateur = bd.authentifier("sara@exemple.com", "secret123", chemin=base)
    assert utilisateur["email"] == "sara@exemple.com" and utilisateur["role"] == "utilisateur"


def test_ct2_mot_de_passe_faux(base):
    assert bd.authentifier("sara@exemple.com", "mauvais", chemin=base) is None
    assert bd.authentifier("inconnu@exemple.com", "secret123", chemin=base) is None


def test_mot_de_passe_jamais_en_clair(base):
    with bd.connexion(base) as c:
        stocke = c.execute("SELECT mot_de_passe FROM utilisateur").fetchone()[0]
    assert "secret123" not in stocke


def test_ct5_ct11_ct13_analyse_enregistree_puis_relue(base):
    fichiers = pd.DataFrame({
        "fonctions": [2, 5], "lignes": [20, 80], "risque_fichier": [0.4, 1.7], "risque_max": [0.3, 0.6],
        "fonctions_a_risque": [0, 3], "fonction_la_plus_risquee": ["f (l. 1)", "g (l. 9)"]},
        index=pd.Index(["a.c", "b.c"], name="fichier"))
    id_sara = bd.authentifier("sara@exemple.com", "secret123", chemin=base)["id"]
    id_prediction = bd.enregistrer_analyse(id_sara, "projet.zip", "FICHIER", None, "equilibre", "Ensemble",
                                           fichiers, chemin=base)

    analyses = bd.analyses_de(id_sara, chemin=base)
    assert list(analyses["nom"]) == ["projet.zip"] and analyses.loc[0, "nb_fichiers"] == 2

    classement = bd.classement_enregistre(id_prediction, chemin=base)
    assert list(classement["chemin"]) == ["b.c", "a.c"]   # du plus risqué au moins risqué


def test_changer_mot_de_passe(base):
    assert bd.changer_mot_de_passe("sara@exemple.com", "nouveau-mot-de-passe", chemin=base)
    assert bd.authentifier("sara@exemple.com", "nouveau-mot-de-passe", chemin=base)
    assert bd.authentifier("sara@exemple.com", "secret123", chemin=base) is None
    assert not bd.changer_mot_de_passe("inconnu@exemple.com", "assez-long-1", chemin=base)


def test_ligne_de_commande_demande_le_mot_de_passe(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bd, "CHEMIN_BASE", tmp_path / "cli.db")
    monkeypatch.setattr(bd.getpass, "getpass", lambda invite="": "mot-de-passe-test")
    bd._ligne_de_commande(["creer-compte", "Nouveau@Exemple.com"])
    bd._ligne_de_commande(["creer-compte", "nouveau@exemple.com"])          # déjà existant
    bd._ligne_de_commande(["changer-mot-de-passe", "nouveau@exemple.com"])
    sortie = capsys.readouterr().out
    assert sortie.count("Vérification : connexion réussie.") == 2
    assert "existe déjà" in sortie
    assert bd.authentifier("nouveau@exemple.com", "mot-de-passe-test")


# ---------- US11 : inscription, et gestion des comptes ----------

@pytest.mark.parametrize("email", ["", "sara", "sara@", "sara@exemple", "sa ra@exemple.com"])
def test_email_invalide_refuse(base, email):
    with pytest.raises(bd.ErreurCompte, match="email invalide"):
        bd.creer_compte(email, "motdepasse1", chemin=base)


def test_mot_de_passe_trop_court_refuse(base):
    with pytest.raises(bd.ErreurCompte, match="au moins 8"):
        bd.creer_compte("nouveau@exemple.com", "court", chemin=base)
    with pytest.raises(bd.ErreurCompte, match="au moins 8"):
        bd.changer_mot_de_passe("sara@exemple.com", "court", chemin=base)


def test_compte_en_double_refuse(base):
    with pytest.raises(bd.ErreurCompte, match="existe déjà"):
        bd.creer_compte("SARA@exemple.com", "motdepasse1", chemin=base)


def _analyse(base, email, mot_de_passe):
    fichiers = pd.DataFrame({"fonctions": [1], "lignes": [5], "risque_fichier": [0.1], "risque_max": [0.1],
                             "fonctions_a_risque": [0], "fonction_la_plus_risquee": ["f (l. 1)"]},
                            index=pd.Index(["a.c"], name="fichier"))
    id_u = bd.authentifier(email, mot_de_passe, chemin=base)["id"]
    return id_u, bd.enregistrer_analyse(id_u, "p.c", "FICHIER", None, "equilibre", "Ensemble", fichiers, chemin=base)


def test_supprimer_sa_propre_analyse_seulement(base):
    id_sara, id_prediction = _analyse(base, "sara@exemple.com", "secret123")
    bd.creer_compte("autre@exemple.com", "motdepasse1", chemin=base)
    id_autre = bd.authentifier("autre@exemple.com", "motdepasse1", chemin=base)["id"]
    assert not bd.supprimer_analyse(id_prediction, id_autre, chemin=base)      # pas la sienne
    assert bd.supprimer_analyse(id_prediction, id_sara, chemin=base)
    assert bd.analyses_de(id_sara, chemin=base).empty
    assert bd.classement_enregistre(id_prediction, chemin=base).empty


def test_administration_des_comptes(base):
    id_sara, _ = _analyse(base, "sara@exemple.com", "secret123")
    liste = bd.comptes(chemin=base)
    assert list(liste["email"]) == ["sara@exemple.com"] and liste.loc[0, "nb_analyses"] == 1
    bd.changer_role(id_sara, "administrateur", chemin=base)
    assert bd.authentifier("sara@exemple.com", "secret123", chemin=base)["role"] == "administrateur"
    bd.supprimer_compte(id_sara, chemin=base)
    assert bd.comptes(chemin=base).empty
