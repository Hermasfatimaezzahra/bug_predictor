# Bug Predictor

Prédit automatiquement les fichiers à risque d'un projet C ou C++. Chaque fonction reçoit un score de risque
calculé par un modèle unique (un Ensemble : régression logistique + Extra Trees), entraîné sur les
5 datasets NASA PROMISE ; les fichiers sont ensuite classés du plus risqué au moins risqué.

Le code à analyser peut être **collé dans l'interface**, **envoyé** (fichier ou archive ZIP) ou pris
**sur un dépôt Git**. L'analyse est disponible dans l'interface Streamlit et par une **API REST**.

## Organisation du projet (POO)

```
bug_predictor/
├── data/
│   ├── brutes/            données brutes : cm1, jm1, kc1, kc2, pc1 (NASA PROMISE, 17 442 modules)
│   └── modele/            modèle entraîné (.joblib) et sa fiche (variables, seuils, performances)
├── core/                  classes essentielles de l'IA
│   ├── jeu_donnees.py     JeuDonneesNASA : charger, nettoyer, découper (la classe Dataset)
│   ├── modele.py          ModeleEnsemble : construit le pipeline du modèle retenu
│   └── bug_predictor.py   BugPredictor : mesure les fonctions (17 métriques), score, agrégation par fichier
├── pipeline/              coordination
│   ├── trainer.py         Entraineur : seuils des 3 modes, entraînement final, sauvegarde
│   ├── evaluator.py       Evaluateur : test 80/20 et projet inconnu (Leave-One-Project-Out)
│   └── predictor.py       Predicteur : importe un projet (code collé, fichier, Git) et l'analyse
├── utils/                 outils réutilisables, sans IA
│   ├── preprocessing.py   harmonisation et nettoyage des données NASA
│   ├── metrics.py         PR-AUC, ROC-AUC, rappel top 20 %, Brier, seuils
│   └── fichiers.py        archives ZIP et dossiers temporaires
├── app/                   ce que l'utilisateur final utilise
│   ├── api.py             API REST (FastAPI) pour les applications externes
│   ├── interface_utilisateur.py   interface Streamlit
│   └── base_donnees.py    comptes et historique des analyses (SQLite)
├── notebooks/             analyse complète, exécutée sur Google Colab
├── tests/                 tests automatiques, reliés aux cas de test CT
└── tests_manuels/         fichiers C d'exemple
```

**Où a eu lieu l'apprentissage ?** L'analyse des données, la comparaison des modèles et leur évaluation
ont été faites dans le notebook `notebooks/bug_predictor_v3_propre.ipynb`, exécuté à distance sur Google Colab.
C'est lui qui a produit le modèle de `data/modele/`. Le dossier `pipeline/` reprend, en classes, les étapes
retenues par le notebook (nettoyage, modèle gagnant, seuils, évaluation) : `python -m pipeline.trainer`
reproduit le même modèle à l'identique (seuils identiques, probabilités identiques à 10⁻¹³ près).

## Installation

    pip install -r requirements.txt

## Lancer l'interface

    streamlit run app/interface_utilisateur.py

L'application s'ouvre sur http://localhost:8501. Créez votre compte avec l'onglet « Créer un compte ».
Le premier administrateur se crée en ligne de commande :

    python -m app.base_donnees creer-compte admin@email.com administrateur

## Lancer l'API REST

    uvicorn app.api:app --port 8000

Documentation interactive : http://localhost:8000/docs. Toutes les routes, sauf `/sante`, demandent
un compte de l'application (HTTP Basic, mêmes identifiants que l'interface).

| Méthode | Route | Rôle |
| --- | --- | --- |
| GET | `/sante` | le service répond |
| GET | `/modele` | fiche du modèle : variables, seuils, performances |
| POST | `/predire/code` | analyse du code collé (JSON : `code`, `langage`, `mode`) |
| POST | `/predire/fichier` | analyse d'un fichier source ou d'une archive ZIP (formulaire : `fichier`, `mode`) |
| POST | `/predire/git` | analyse d'un dépôt Git public (JSON : `lien`, `mode`) |
| GET | `/analyses` | historique du compte |
| GET | `/analyses/{id}` | classement des fichiers d'une analyse |
| DELETE | `/analyses/{id}` | supprimer une analyse |

Exemple :

    curl -u vous@exemple.com:motdepasse -F "fichier=@projet.zip" -F "mode=equilibre" http://localhost:8000/predire/fichier

## Réentraîner et évaluer le modèle

    python -m pipeline.evaluator                        # mesures sur le jeu de test et sur projet inconnu
    python -m pipeline.trainer                          # écrit dans data/modele_reentraine/
    python -m pipeline.trainer --sortie data/modele     # remplace le modèle de l'application

## Tests

    python -m pytest tests -m "not reseau"    # 68 tests, sans Internet
    python -m pytest tests                    # 71 tests, clone libuv depuis GitHub

## Lancer avec Docker

    docker compose up -d
    docker compose exec interface python -m app.base_donnees creer-compte admin@email.com administrateur

Interface : http://localhost:8501 — API : http://localhost:8000/docs. Les deux services partagent la base
SQLite du volume `bug_predictor_data`. L'image publiée par la CD : `ghcr.io/hermasfatimaezzahra/bug_predictor:latest`.

## Workflow Git

- **Branches** : tout travail se fait sur une branche `feature/<domaine>` créée depuis `main`
  (par exemple `feature/auth-base-donnees-comptes`). Personne ne fait de commit directement sur `main`.
- **Commits** : messages au format Conventional Commits, avec une portée et la user story concernée,
  par exemple `feat(api): import, analyse et classement des bugs (US2 à US5)`.
- **Pull requests** : chaque branche entre dans `main` par une pull request, relue et approuvée par un autre
  membre de l'équipe (au moins un commentaire de revue), après le passage au vert de la CI.
- **CI** (`.github/workflows/ci.yml`) : analyse statique avec ruff et tests pytest à chaque push et pull request.
- **CD** (`.github/workflows/cd.yml`) : construction et test de l'image Docker (interface et API) ; publication
  sur ghcr.io à chaque fusion dans `main` et pour chaque version `vX.Y.Z`.
