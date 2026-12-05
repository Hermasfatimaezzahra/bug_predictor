"""Bug Predictor : extraction des métriques, score de risque par fonction, agrégation par fichier.

Dépendances : numpy, pandas, scikit-learn, joblib, lizard, pygments.
Le modèle doit être rechargé avec la version de scikit-learn indiquée dans bug_predictor_metadata.json.
"""
import json
import math
import os
import re
import subprocess

import joblib
import lizard
import numpy as np
import pandas as pd
from pygments.lexers import get_lexer_for_filename
from pygments.token import Token

EXTENSIONS = (".c", ".h", ".cc", ".cpp", ".cxx", ".hpp")   # le modèle a été entraîné sur du C et du C++
DOSSIERS_EXCLUS = ("test", "tests", "deps", "third_party", "vendor", "docs", "examples", "build")
MOTS_CORRECTIF = re.compile(r"\b(fix(e[sd])?|bug|crash|leak|overflow|segfault|cve|regression|use.after.free|race)\b", re.I)


def _halstead(code, lexer):
    """Mesures de Halstead : opérandes = identifiants et littéraux, opérateurs = tout le reste."""
    operateurs, operandes = {}, {}
    for type_jeton, texte in lexer.get_tokens(code):
        if type_jeton in Token.Comment or type_jeton in Token.Text or not texte.strip():
            continue
        cible = operandes if (type_jeton in Token.Name or type_jeton in Token.Literal) else operateurs
        cible[texte] = cible.get(texte, 0) + 1
    n1, n2, N1, N2 = len(operateurs), len(operandes), sum(operateurs.values()), sum(operandes.values())
    volume = (N1 + N2) * math.log2(n1 + n2) if n1 + n2 > 1 else 0.0
    difficulte = (n1 / 2) * (N2 / n2) if n2 else 0.0
    return {"n": N1 + N2, "v": volume, "l": 1 / difficulte if difficulte else 0.0, "d": difficulte,
            "i": volume / difficulte if difficulte else 0.0, "e": difficulte * volume,
            "uniq_op": n1, "uniq_opnd": n2, "total_op": N1, "total_opnd": N2}


def _lignes(lignes_source, lexer):
    """Compte les lignes de code, de commentaire, mixtes et vides d'une fonction."""
    avec_code, avec_commentaire, numero = set(), set(), 0
    for type_jeton, texte in lexer.get_tokens("\n".join(lignes_source)):
        morceaux = texte.split("\n")
        for k, morceau in enumerate(morceaux):
            if morceau.strip():
                (avec_commentaire if type_jeton in Token.Comment else avec_code).add(numero + k)
        numero += len(morceaux) - 1
    total = len(lignes_source)
    return {"loc": total, "locode": len(avec_code - avec_commentaire), "locomment": len(avec_commentaire - avec_code),
            "loccodeandcomment": len(avec_code & avec_commentaire), "loblank": total - len(avec_code | avec_commentaire)}


def metriques_code(chemin, texte):
    """Renvoie une liste de dictionnaires : une entrée par fonction trouvée dans le texte source."""
    try:
        lexer = get_lexer_for_filename(chemin)
        fonctions = lizard.analyze_file.analyze_source_code(chemin, texte).function_list
    except Exception:
        return []
    lignes_fichier, sortie = texte.split("\n"), []
    for f in fonctions:
        source = lignes_fichier[f.start_line - 1:f.end_line]
        if not source:
            continue
        m = {"fichier": chemin, "fonction": f.name, "ligne": f.start_line}
        m.update(_lignes(source, lexer))
        m["v(g)"] = f.cyclomatic_complexity
        m["branchcount"] = 2 * f.cyclomatic_complexity - 1
        m.update(_halstead("\n".join(source), lexer))
        sortie.append(m)
    return sortie


def analyser_depot(racine, extensions=EXTENSIONS, exclus=DOSSIERS_EXCLUS):
    """Parcourt un dossier et renvoie un DataFrame : une ligne par fonction."""
    lignes = []
    for dossier, sous_dossiers, fichiers in os.walk(racine):
        sous_dossiers[:] = [d for d in sous_dossiers if d not in exclus and not d.startswith(".")]
        for nom in fichiers:
            if nom.lower().endswith(extensions):
                chemin = os.path.join(dossier, nom)
                try:
                    with open(chemin, encoding="utf-8", errors="replace") as f:
                        texte = f.read()
                except OSError:
                    continue
                lignes += metriques_code(os.path.relpath(chemin, racine).replace(os.sep, "/"), texte)
    return pd.DataFrame(lignes)


class BugPredictor:
    def __init__(self, modele="bug_predictor_model.joblib", metadata="bug_predictor_metadata.json"):
        self.modele = joblib.load(modele)
        with open(metadata, encoding="utf-8") as f:
            self.meta = json.load(f)
        self.variables = self.meta["variables"]

    def scorer_fonctions(self, fonctions, mode=None):
        """Ajoute la probabilité de bug, la décision et le rang à un tableau de fonctions."""
        mode = mode or self.meta["seuil_par_defaut"]
        manquantes = [v for v in self.variables if v not in fonctions.columns]
        if manquantes:
            raise ValueError(f"Métriques manquantes : {manquantes}")
        sortie = fonctions[fonctions["n"] > 0].copy()          # même règle que le nettoyage d'entraînement
        if sortie.empty:
            return sortie.assign(risque=[], a_risque=[], rang=[])
        entree = sortie[self.variables].astype(float)
        if hasattr(self.modele, "predict_proba"):
            sortie["risque"] = self.modele.predict_proba(entree)[:, 1]
        else:
            sortie["risque"] = self.modele.decision_function(entree)
        sortie["a_risque"] = sortie["risque"] >= self.meta["seuils"][mode]
        sortie["rang"] = sortie["risque"].rank(ascending=False, method="first").astype(int)
        return sortie.sort_values("rang")

    @staticmethod
    def agreger_fichiers(fonctions_notees):
        """Un score par fichier : la somme des probabilités = nombre attendu de fonctions boguées."""
        g = fonctions_notees.groupby("fichier")
        pire = fonctions_notees.loc[g["risque"].idxmax(), ["fichier", "fonction", "ligne"]].set_index("fichier")
        t = pd.DataFrame({"fonctions": g.size(), "lignes": g["loc"].sum(), "risque_fichier": g["risque"].sum(),
                          "risque_max": g["risque"].max(), "fonctions_a_risque": g["a_risque"].sum()})
        t["fonction_la_plus_risquee"] = pire["fonction"] + " (l. " + pire["ligne"].astype(str) + ")"
        return t.sort_values("risque_fichier", ascending=False)

    def analyser(self, racine, mode=None):
        """Chaîne complète sur un dossier : renvoie (tableau des fonctions, tableau des fichiers)."""
        fonctions = self.scorer_fonctions(analyser_depot(racine), mode)
        return fonctions, self.agreger_fichiers(fonctions)


def git(depot, *arguments):
    return subprocess.run(["git", "-C", depot, *arguments], capture_output=True, text=True, errors="replace", check=True).stdout


def historique_git(depot, revisions, max_fichiers=30):
    """Une ligne par (commit, fichier). Les commits de masse (plus de max_fichiers fichiers) sont ignorés."""
    brut = git(depot, "log", "--no-merges", "--name-only", "--format=%x01%H%x02%an%x02%ct%x02%s", revisions)
    lignes = []
    for bloc in brut.split("\x01")[1:]:
        entete, _, reste = bloc.partition("\n")
        commit, auteur, date, sujet = entete.split("\x02", 3)
        fichiers = [f.strip() for f in reste.split("\n") if f.strip()]
        if len(fichiers) <= max_fichiers:
            lignes += [(commit, auteur, int(date), bool(MOTS_CORRECTIF.search(sujet)), f) for f in fichiers]
    return pd.DataFrame(lignes, columns=["commit", "auteur", "date", "correctif", "fichier"])


def activite_recente(historique, jours=365):
    """Nombre de commits par fichier sur les derniers jours de l'historique fourni."""
    if historique.empty:
        return pd.Series(dtype=float)
    recent = historique[historique["date"] > historique["date"].max() - jours * 86400]
    return recent.groupby("fichier")["commit"].nunique()
