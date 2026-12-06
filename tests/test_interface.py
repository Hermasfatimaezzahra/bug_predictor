"""Tests de l'interface Streamlit, sans navigateur (streamlit.testing)."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app import base_donnees as bd

SCRIPT = str(Path(__file__).resolve().parent.parent / "app" / "interface_utilisateur.py")


@pytest.fixture(autouse=True)
def base_de_test(tmp_path, monkeypatch):
    monkeypatch.setattr(bd, "CHEMIN_BASE", tmp_path / "test.db")
    bd.creer_compte("sara@exemple.com", "secret123")


def connecte():
    app = AppTest.from_file(SCRIPT, default_timeout=60).run()
    app.text_input[0].input("sara@exemple.com")
    app.text_input[1].input("secret123")
    app.button[0].click().run()
    return app


def test_ct2_connexion_refusee():
    app = AppTest.from_file(SCRIPT, default_timeout=60).run()
    app.text_input[0].input("sara@exemple.com")
    app.text_input[1].input("faux")
    app.button[0].click().run()
    assert "incorrect" in app.error[0].value


def test_ct1_connexion_puis_menu():
    app = connecte()
    assert not app.exception
    assert app.sidebar.radio[0].options == ["Analyser un projet", "Mes analyses", "Fiabilité du modèle", "Mon compte"]


def test_ct7_lien_invalide_affiche_une_erreur():
    app = connecte()
    app.text_input[0].input("bonjour")
    [b for b in app.button if b.label == "Analyser"][0].click().run()
    assert "lien de dépôt valide" in app.error[0].value


def test_ct16_page_fiabilite():
    app = connecte()
    app.sidebar.radio[0].set_value("Fiabilité du modèle").run()
    assert not app.exception
    assert [m.label for m in app.metric][0].startswith("AUC")


@pytest.mark.reseau
def test_ct6_ct8_ct12_analyse_depot_git_complete():
    app = connecte()
    app.text_input[0].input("https://github.com/libuv/libuv")
    [b for b in app.button if b.label == "Analyser"][0].click().run(timeout=300)
    assert not app.exception and not app.error
    assert int(app.metric[0].value) > 0 and int(app.metric[1].value) > 0
    app.sidebar.radio[0].set_value("Mes analyses").run()
    assert len(app.dataframe) == 1      # l'analyse est relue depuis la base (CT13)


def test_ct13_mes_analyses_lisible():
    import pandas as pd
    fichiers = pd.DataFrame({"fonctions": [2], "lignes": [20], "risque_fichier": [0.4], "risque_max": [0.3],
                             "fonctions_a_risque": [0], "fonction_la_plus_risquee": ["f (l. 1)"]},
                            index=pd.Index(["a.c"], name="fichier"))
    id_sara = bd.authentifier("sara@exemple.com", "secret123")["id"]
    bd.enregistrer_analyse(id_sara, "demo.zip", "FICHIER", None, "equilibre", "Ensemble", fichiers)
    app = connecte()
    app.sidebar.radio[0].set_value("Mes analyses").run()
    assert not app.exception
    libelle = app.selectbox[0].options[0]
    assert "mode équilibré" in libelle and "T" not in libelle.split("·")[0]
    assert list(app.dataframe[0].value.columns)[:3] == ["Fichier", "Fonctions", "Lignes"]



# ---------- US11 : inscription ; mon compte ; administration ; US8 export ; suppression ----------

def bouton(app, libelle):
    return [b for b in app.button if b.label == libelle][0]


def inscrire(email, mot_de_passe, confirmation=None):
    app = AppTest.from_file(SCRIPT, default_timeout=60).run()
    app.text_input[2].input(email)
    app.text_input[3].input(mot_de_passe)
    app.text_input[4].input(confirmation if confirmation is not None else mot_de_passe)
    bouton(app, "Créer mon compte").click().run()
    return app


def test_inscription_puis_connexion_automatique():
    app = inscrire("nouveau@exemple.com", "motdepasse1")
    assert not app.exception and not app.error
    assert "Mon compte" in app.sidebar.radio[0].options
    assert bd.authentifier("nouveau@exemple.com", "motdepasse1")["role"] == "utilisateur"


@pytest.mark.parametrize("email, mdp, confirmation, message", [
    ("pas-un-email", "motdepasse1", "motdepasse1", "email invalide"),
    ("ok@exemple.com", "court", "court", "au moins 8"),
    ("ok@exemple.com", "motdepasse1", "autre-chose1", "différents"),
    ("sara@exemple.com", "motdepasse1", "motdepasse1", "existe déjà"),
])
def test_inscription_refusee_avec_message(email, mdp, confirmation, message):
    app = inscrire(email, mdp, confirmation)
    assert message in app.error[0].value


def test_changer_son_mot_de_passe():
    app = connecte()
    app.sidebar.radio[0].set_value("Mon compte").run()
    app.text_input[0].input("secret123")
    app.text_input[1].input("nouveau-mdp-1")
    app.text_input[2].input("nouveau-mdp-1")
    bouton(app, "Changer le mot de passe").click().run()
    assert app.success and bd.authentifier("sara@exemple.com", "nouveau-mdp-1")


def test_page_administration_reservee_aux_administrateurs():
    app = connecte()
    assert "Administration" not in app.sidebar.radio[0].options
    bd.creer_compte("admin@exemple.com", "admin-mdp-1", role="administrateur")
    app = AppTest.from_file(SCRIPT, default_timeout=60).run()
    app.text_input[0].input("admin@exemple.com")
    app.text_input[1].input("admin-mdp-1")
    app.button[0].click().run()
    app.sidebar.radio[0].set_value("Administration").run()
    assert not app.exception
    assert len(app.dataframe[0].value) == 2


def _une_analyse():
    import pandas as pd
    fichiers = pd.DataFrame({"fonctions": [2], "lignes": [20], "risque_fichier": [0.4], "risque_max": [0.3],
                             "fonctions_a_risque": [0], "fonction_la_plus_risquee": ["f (l. 1)"]},
                            index=pd.Index(["a.c"], name="fichier"))
    id_sara = bd.authentifier("sara@exemple.com", "secret123")["id"]
    bd.enregistrer_analyse(id_sara, "demo.zip", "FICHIER", None, "equilibre", "Ensemble", fichiers)
    return id_sara


def test_mes_analyses_export_affiche_et_suppression():
    id_sara = _une_analyse()
    app = connecte()
    app.sidebar.radio[0].set_value("Mes analyses").run()
    assert not app.exception
    bouton(app, "Confirmer la suppression").click().run()
    assert bd.analyses_de(id_sara).empty


def test_ct3_coller_du_code_puis_analyser():
    app = connecte()
    app.text_area[0].input("int maximum(int a, int b) {\n    return a > b ? a : b;\n}\n")
    [b for b in app.button if b.label == "Analyser"][0].click().run()
    assert not app.exception and not app.error
    assert int(app.metric[0].value) == 1          # une fonction analysée
    analyses = bd.analyses_de(1)
    assert analyses.loc[0, "source"] == "CODE"
