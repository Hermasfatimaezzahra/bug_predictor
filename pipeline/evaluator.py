"""pipeline/evaluator.py : mesure les performances du modèle (étapes 9 et 10 du notebook).

Deux terrains :
  - projets connus : le modèle est entraîné sur 80 % des modules et testé sur les 20 % restants ;
  - projet inconnu : entraîné sur 4 projets NASA, testé sur le 5e (Leave-One-Project-Out).
Chaque fois, il est comparé au simple tri des modules par taille (loc).

Lancer :  python -m pipeline.evaluator
"""
import pandas as pd
from sklearn.base import clone

from core.jeu_donnees import JeuDonneesNASA
from core.modele import ModeleEnsemble
from utils.metrics import classement, decision, toutes


class Evaluateur:
    def __init__(self, fabrique=None, graine=42):
        self.fabrique = fabrique or ModeleEnsemble(graine=graine)
        self.graine = graine

    def evaluer_test(self, jeu, seuils=None):
        """Projets connus : 80 % pour entraîner, 20 % jamais vus pour tester."""
        X_train, X_test, y_train, y_test, _, _ = jeu.decouper(graine=self.graine)
        modele = self.fabrique.construire().fit(X_train, y_train)
        proba = modele.predict_proba(X_test)[:, 1]
        resultat = {"modules_test": len(y_test),
                    "test_projets_connus": toutes(y_test, proba),
                    "test_tri_par_taille": classement(y_test, X_test["loc"])}
        if seuils:
            resultat["decisions"] = {mode: {"seuil": s, **decision(y_test, proba, s)} for mode, s in seuils.items()}
        return resultat

    def evaluer_projet_inconnu(self, jeu):
        """Leave-One-Project-Out : une ligne par projet testé, plus la moyenne."""
        X, y, projets = jeu.X, jeu.y, jeu.projets
        modele_vide = self.fabrique.construire()
        lignes = []
        for projet in jeu.PROJETS:
            masque = (projets == projet).to_numpy()
            modele = clone(modele_vide).fit(X[~masque], y[~masque])
            scores = modele.predict_proba(X[masque])[:, 1]
            r, t = classement(y[masque], scores), classement(y[masque], X[masque]["loc"])
            lignes.append({"projet_teste": projet, "modules": int(masque.sum()),
                           "PR_AUC": r["PR_AUC"], "ROC_AUC": r["ROC_AUC"], "Top20": r["Rappel_top20"],
                           "PR_AUC_taille": t["PR_AUC"], "ROC_AUC_taille": t["ROC_AUC"],
                           "Top20_taille": t["Rappel_top20"]})
        return pd.DataFrame(lignes)

    def evaluer(self, jeu, seuils=None):
        """Les deux terrains ; le format est celui de bug_predictor_metadata.json."""
        resultat = self.evaluer_test(jeu, seuils)
        lopo = self.evaluer_projet_inconnu(jeu)
        resultat["projet_inconnu_moyenne"] = {k: round(float(lopo[k].mean()), 4) for k in
                                              ["PR_AUC", "ROC_AUC", "Top20", "PR_AUC_taille",
                                               "ROC_AUC_taille", "Top20_taille"]}
        resultat["projet_inconnu"] = lopo
        return resultat


def afficher(resultat):
    connus, taille = resultat["test_projets_connus"], resultat["test_tri_par_taille"]
    print(f"Projets connus ({resultat['modules_test']} modules de test)")
    for k in ("PR_AUC", "ROC_AUC", "Rappel_top20"):
        print(f"  {k:<13} modèle {connus[k]:.3f}   tri par taille {taille[k]:.3f}")
    print(f"  {'Brier':<13} modèle {connus['Brier']:.3f}")
    for mode, d in resultat.get("decisions", {}).items():
        print(f"  mode {mode:<11} seuil {d['seuil']:.3f} : {d['Modules_signales']:.0%} signalés, "
              f"rappel {d['Rappel']:.0%}, précision {d['Precision']:.0%}")
    print("\nProjet inconnu (Leave-One-Project-Out)")
    print(resultat["projet_inconnu"].round(3).to_string(index=False))
    m = resultat["projet_inconnu_moyenne"]
    print(f"  moyenne : PR-AUC {m['PR_AUC']:.3f} (taille {m['PR_AUC_taille']:.3f}), "
          f"ROC-AUC {m['ROC_AUC']:.3f} (taille {m['ROC_AUC_taille']:.3f})")


if __name__ == "__main__":
    from pipeline.trainer import Entraineur

    jeu = JeuDonneesNASA().nettoyer()
    print(f"Données : {jeu.resume()}\n")
    X_train, _, y_train, _, _, _ = jeu.decouper()
    afficher(Evaluateur().evaluer(jeu, Entraineur().calculer_seuils(X_train, y_train)))
