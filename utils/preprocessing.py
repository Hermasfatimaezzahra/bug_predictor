"""utils/preprocessing.py : nettoyage des datasets NASA (étapes 3 et 4 du notebook).

Fonctions utilitaires, sans IA : elles préparent les données avant l'entraînement.
"""
import pandas as pd

# Les 21 métriques des fichiers NASA, dans le même ordre pour tous les projets
COLONNES_METRIQUES = ["loc", "v(g)", "ev(g)", "iv(g)", "n", "v", "l", "d", "i", "e", "b", "t",
                      "locode", "locomment", "loblank", "loccodeandcomment",
                      "uniq_op", "uniq_opnd", "total_op", "total_opnd", "branchcount"]

# t et b sont des formules d'autres colonnes ; ev(g) et iv(g) ne se calculent pas sur du vrai code
VARIABLES_RETIREES = ("t", "b", "ev(g)", "iv(g)")
VARIABLES = [c for c in COLONNES_METRIQUES if c not in VARIABLES_RETIREES]   # les 17 variables du modèle


def harmoniser(df, projet):
    """Mêmes noms et même ordre de colonnes pour tous les projets ; cible convertie en 0/1."""
    df = df.copy()
    df.columns = df.columns.str.lower()
    df = df.rename(columns={"problems": "defects", "locodeandcomment": "loccodeandcomment"})
    cible = df["defects"].astype(str).str.lower().map({"true": 1, "yes": 1, "false": 0, "no": 0})
    if cible.isna().any():
        raise ValueError(f"{projet} : valeur de cible inconnue")
    df = df[COLONNES_METRIQUES].apply(pd.to_numeric, errors="coerce")
    df["defects"] = cible.astype(int)
    df["projet"] = projet
    return df


def regles_de_nettoyage(brut):
    """Lignes à retirer, règle par règle (Shepperd et al., 2013)."""
    sentinelle_1 = (brut["loc"] == 1.1) & (brut["v(g)"] == 1.4) & (brut["n"] == 1.3)
    sentinelle_2 = (brut[COLONNES_METRIQUES] == 1).all(axis=1)
    return {
        "valeurs manquantes ou négatives": brut[COLONNES_METRIQUES].isna().any(axis=1)
                                           | (brut[COLONNES_METRIQUES] < 0).any(axis=1),
        "lignes parasites": sentinelle_1 | sentinelle_2,
        "Halstead non calculé (n = 0)": brut["n"] == 0,
        "loc = 0": brut["loc"] == 0,
        "n ≠ total_op + total_opnd": (brut["n"] - brut["total_op"] - brut["total_opnd"]).abs() > 1e-6,
    }


def nettoyer(brut):
    """Applique les règles, retire les conflits de cible et les doublons (Gray et al., 2011).

    Renvoie (propre, suivi) : le tableau propre et le nombre de lignes restantes après chaque étape.
    """
    compter = lambda df: df.groupby("projet").size()   # noqa: E731
    suivi = {"brut": compter(brut)}
    propre = brut.copy()
    for regle, masque in regles_de_nettoyage(brut).items():
        propre = propre[~masque.loc[propre.index]]
        suivi[regle] = compter(propre)

    nb_cibles = propre.groupby(COLONNES_METRIQUES)["defects"].transform("nunique")
    propre = propre[nb_cibles == 1]
    suivi["cibles contradictoires"] = compter(propre)
    propre = propre.drop_duplicates(subset=COLONNES_METRIQUES).reset_index(drop=True)
    suivi["doublons"] = compter(propre)

    verifier(propre)
    return propre, pd.DataFrame(suivi).T.fillna(0).astype(int)


def verifier(propre):
    """Contrôles automatiques : lève une erreur si les données ne sont pas propres."""
    if propre[COLONNES_METRIQUES].isna().any().any():
        raise ValueError("valeurs manquantes restantes")
    if propre.duplicated(subset=COLONNES_METRIQUES).any():
        raise ValueError("doublons restants")
    if not ((propre["loc"] > 0).all() and (propre["n"] > 0).all()):
        raise ValueError("modules vides restants")
    if not propre["defects"].isin([0, 1]).all():
        raise ValueError("cible différente de 0 / 1")
