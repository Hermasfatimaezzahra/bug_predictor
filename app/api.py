"""app/api.py : API REST de prédiction, pour les applications externes (FastAPI).

Lancer depuis la racine du projet :  uvicorn app.api:app --port 8000
Documentation interactive :          http://localhost:8000/docs

Chaque route, sauf /sante, demande d'être authentifié (HTTP Basic) avec un compte de l'application :
le même email et le même mot de passe que dans l'interface Streamlit.
Chaque analyse est enregistrée dans l'historique du compte, comme depuis l'interface.

Exemples :
  curl http://localhost:8000/sante
  curl -u vous@exemple.com:motdepasse -F "fichier=@projet.zip" -F "mode=equilibre" http://localhost:8000/predire/fichier
  curl -u vous@exemple.com:motdepasse -H "Content-Type: application/json" \
       -d '{"code": "int f(int a) { return a; }", "langage": "c"}' http://localhost:8000/predire/code
"""
import json
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field

from app import base_donnees as bd
from pipeline.predictor import ErreurImport, predicteur

Mode = Literal["prioritaire", "equilibre", "sensible"]

app = FastAPI(title="Bug Predictor API", version="1.0.0",
              description="Classe les fonctions et les fichiers d'un projet C ou C++ selon leur risque de bogue.")
securite = HTTPBasic()


# ---------- authentification ----------

def utilisateur_connecte(identifiants: Annotated[HTTPBasicCredentials, Depends(securite)]):
    utilisateur = bd.authentifier(identifiants.username, identifiants.password)
    if not utilisateur:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email ou mot de passe incorrect.",
                            headers={"WWW-Authenticate": "Basic"})
    return utilisateur


Utilisateur = Annotated[dict, Depends(utilisateur_connecte)]


# ---------- formats d'entrée ----------

class DemandeCode(BaseModel):
    code: str = Field(description="Code source C ou C++ collé")
    langage: Literal["c", "cpp"] = "c"
    mode: Mode = "equilibre"


class DemandeGit(BaseModel):
    lien: str = Field(description="Lien d'un dépôt Git public, par exemple https://github.com/libuv/libuv")
    mode: Mode = "equilibre"


# ---------- outils ----------

def _en_liste(tableau, colonnes=None):
    """DataFrame -> liste de dictionnaires JSON (les types numpy deviennent des nombres Python)."""
    tableau = tableau if colonnes is None else tableau[colonnes]
    return json.loads(tableau.to_json(orient="records", force_ascii=False))


def _analyser(utilisateur, importer, nom, source, url, mode):
    """Importe, analyse, enregistre dans l'historique, puis renvoie le résultat en JSON."""
    p = predicteur()
    try:
        dossier = importer()
        fonctions, fichiers = p.analyser(dossier, mode)
    except ErreurImport as erreur:
        raise HTTPException(422, str(erreur))
    id_analyse = bd.enregistrer_analyse(utilisateur["id"], nom, source, url, mode, p.meta["modele"], fichiers)
    return {"id_analyse": id_analyse, "nom": nom, "mode": mode, "seuil": p.meta["seuils"][mode],
            "modele": p.meta["modele"], "nb_fonctions": len(fonctions),
            "fonctions_a_risque": int(fonctions["a_risque"].sum()),
            "fichiers": _en_liste(fichiers.reset_index()),
            "fonctions": _en_liste(fonctions, ["rang", "fichier", "fonction", "ligne", "risque", "a_risque"])}


# ---------- routes ----------

@app.get("/sante", tags=["service"])
def sante():
    """Le service répond (utilisé par Docker pour savoir si le conteneur va bien)."""
    return {"statut": "ok"}


@app.get("/modele", tags=["service"])
def modele(utilisateur: Utilisateur):
    """La fiche du modèle unique : variables, seuils des trois modes et performances mesurées."""
    meta = predicteur().meta
    return {k: meta[k] for k in ("modele", "variables", "seuils", "seuil_par_defaut", "test_projets_connus",
                                 "test_tri_par_taille", "projet_inconnu_moyenne") if k in meta}


@app.post("/predire/fichier", tags=["prédiction"])
def predire_fichier(utilisateur: Utilisateur, fichier: UploadFile = File(...), mode: Mode = Form("equilibre")):
    """Analyse un fichier source (.c, .h, .cpp…) ou une archive ZIP."""
    contenu = fichier.file.read()
    return _analyser(utilisateur, lambda: predicteur().importer_fichier(fichier.filename, contenu),
                     fichier.filename, "FICHIER", None, mode)


@app.post("/predire/code", tags=["prédiction"])
def predire_code(utilisateur: Utilisateur, demande: DemandeCode):
    """Analyse du code collé."""
    return _analyser(utilisateur, lambda: predicteur().importer_code(demande.code, demande.langage),
                     f"Code collé ({demande.langage})", "CODE", None, demande.mode)


@app.post("/predire/git", tags=["prédiction"])
def predire_git(utilisateur: Utilisateur, demande: DemandeGit):
    """Clone un dépôt Git public et l'analyse."""
    return _analyser(utilisateur, lambda: predicteur().importer_git(demande.lien),
                     predicteur().nom_du_depot(demande.lien), "GIT", demande.lien.strip(), demande.mode)


@app.get("/analyses", tags=["historique"])
def mes_analyses(utilisateur: Utilisateur):
    """Les analyses enregistrées du compte, la plus récente en premier."""
    return _en_liste(bd.analyses_de(utilisateur["id"]))


@app.get("/analyses/{id_analyse}", tags=["historique"])
def classement(id_analyse: int, utilisateur: Utilisateur):
    """Le classement des fichiers d'une analyse du compte."""
    if id_analyse not in set(bd.analyses_de(utilisateur["id"])["id_prediction"]):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Analyse introuvable.")
    return _en_liste(bd.classement_enregistre(id_analyse))


@app.delete("/analyses/{id_analyse}", tags=["historique"])
def supprimer(id_analyse: int, utilisateur: Utilisateur):
    """Supprime une analyse du compte et ses résultats."""
    if not bd.supprimer_analyse(id_analyse, utilisateur["id"]):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Analyse introuvable.")
    return {"supprimee": id_analyse}
