"""Tests de l'API REST (app/api.py), sans serveur : FastAPI TestClient."""
import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from app import base_donnees as bd
from app.api import app

CODE_C = """int maximum(int a, int b) {
    return a > b ? a : b;
}

int somme_positifs(const int *t, int n) {
    int total = 0;
    for (int i = 0; i < n; i++) {
        if (t[i] > 0 && t[i] < 1000) {
            total += t[i];
        }
    }
    return total;
}
"""
COMPTE = ("sara@exemple.com", "secret123")


@pytest.fixture(autouse=True)
def base_de_test(tmp_path, monkeypatch):
    monkeypatch.setattr(bd, "CHEMIN_BASE", tmp_path / "test.db")
    bd.creer_compte(*COMPTE)


@pytest.fixture
def client():
    return TestClient(app)


def test_sante_sans_authentification(client):
    assert client.get("/sante").json() == {"statut": "ok"}


@pytest.mark.parametrize("auth", [None, ("sara@exemple.com", "mauvais"), ("inconnu@exemple.com", "secret123")])
def test_authentification_obligatoire(client, auth):
    reponse = client.post("/predire/code", json={"code": CODE_C}, auth=auth)
    assert reponse.status_code == 401


def test_fiche_du_modele(client):
    fiche = client.get("/modele", auth=COMPTE).json()
    assert fiche["modele"] == "Ensemble"
    assert len(fiche["variables"]) == 17
    assert set(fiche["seuils"]) == {"prioritaire", "equilibre", "sensible"}


def test_predire_code_colle(client):
    reponse = client.post("/predire/code", json={"code": CODE_C, "langage": "c", "mode": "sensible"}, auth=COMPTE)
    assert reponse.status_code == 200
    resultat = reponse.json()
    assert resultat["nb_fonctions"] == 2 and resultat["mode"] == "sensible"
    assert {f["fonction"] for f in resultat["fonctions"]} == {"maximum", "somme_positifs"}
    assert all(0 <= f["risque"] <= 1 for f in resultat["fonctions"])
    assert [f["rang"] for f in resultat["fonctions"]] == [1, 2]


def test_predire_fichier_zip_et_classement(client):
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        z.writestr("a.c", CODE_C)
        z.writestr("b.c", CODE_C.replace("maximum", "plus_grand")
                   + "int f(int x){ if(x>1){ if(x>2){ if(x>3){ return 3;} } } return 0; }\n")
    reponse = client.post("/predire/fichier", files={"fichier": ("projet.zip", tampon.getvalue())},
                          data={"mode": "equilibre"}, auth=COMPTE)
    assert reponse.status_code == 200
    fichiers = reponse.json()["fichiers"]
    assert fichiers[0]["fichier"] == "b.c"
    assert fichiers[0]["risque_fichier"] >= fichiers[1]["risque_fichier"]


def test_erreur_import_renvoie_422(client):
    reponse = client.post("/predire/fichier", files={"fichier": ("script.py", b"print(1)")}, auth=COMPTE)
    assert reponse.status_code == 422
    assert "Format non pris en charge" in reponse.json()["detail"]


def test_lien_git_invalide(client):
    reponse = client.post("/predire/git", json={"lien": "bonjour"}, auth=COMPTE)
    assert reponse.status_code == 422


def test_mode_inconnu_refuse(client):
    reponse = client.post("/predire/code", json={"code": CODE_C, "mode": "nimporte"}, auth=COMPTE)
    assert reponse.status_code == 422


def test_historique_puis_suppression(client):
    id_analyse = client.post("/predire/code", json={"code": CODE_C}, auth=COMPTE).json()["id_analyse"]
    analyses = client.get("/analyses", auth=COMPTE).json()
    assert [a["id_prediction"] for a in analyses] == [id_analyse]
    assert analyses[0]["source"] == "CODE"
    assert client.get(f"/analyses/{id_analyse}", auth=COMPTE).json()[0]["chemin"] == "code_colle.c"
    assert client.delete(f"/analyses/{id_analyse}", auth=COMPTE).status_code == 200
    assert client.get("/analyses", auth=COMPTE).json() == []


def test_analyse_d_un_autre_compte_introuvable(client):
    id_analyse = client.post("/predire/code", json={"code": CODE_C}, auth=COMPTE).json()["id_analyse"]
    bd.creer_compte("autre@exemple.com", "secret456")
    autre = ("autre@exemple.com", "secret456")
    assert client.get(f"/analyses/{id_analyse}", auth=autre).status_code == 404
    assert client.delete(f"/analyses/{id_analyse}", auth=autre).status_code == 404
