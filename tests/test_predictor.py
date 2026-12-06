"""Tests de recette de pipeline/predictor.py : import et analyse (cahier de recette : CT3 à CT13).

Lancer depuis la racine du projet :  python -m pytest tests -v
Les tests marqués « reseau » ont besoin d'Internet (clonage d'un vrai dépôt).
"""
import io
import zipfile

import pytest

from pipeline.predictor import ErreurImport, Predicteur, predicteur
from utils.fichiers import supprimer_dossier

p = predicteur()
importer_fichier, importer_git, analyser = p.importer_fichier, p.importer_git, p.analyser

CODE_C = b"""#include <stdio.h>

/* Renvoie le plus grand des deux */
int maximum(int a, int b) {
    return a > b ? a : b;
}

int somme_positifs(const int *t, int n) {
    int total = 0;   // accumulateur

    for (int i = 0; i < n; i++) {
        if (t[i] > 0 && t[i] < 1000) {
            total += t[i];
        }
    }
    return total;
}
"""

def zip_de(fichiers):
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        for nom, contenu in fichiers.items():
            z.writestr(nom, contenu)
    return tampon.getvalue()


# ---------- US2 : import d'un fichier ----------

def test_ct3_import_fichier_valide():
    dossier = importer_fichier("calcul.c", CODE_C)
    assert (dossier / "calcul.c").exists()
    supprimer_dossier(dossier)


def test_ct3_import_archive_zip():
    dossier = importer_fichier("projet.zip", zip_de({"src/calcul.c": CODE_C, "LISEZMOI.txt": b"x"}))
    assert (dossier / "src" / "calcul.c").exists()
    supprimer_dossier(dossier)


def test_ct4_fichier_vide_refuse():
    with pytest.raises(ErreurImport, match="vide"):
        importer_fichier("calcul.c", b"")


def test_ct4_format_non_pris_en_charge():
    with pytest.raises(ErreurImport, match="Format non pris en charge"):
        importer_fichier("script.py", b"print('bonjour')")


def test_ct4_archive_sans_code_c():
    with pytest.raises(ErreurImport, match="Aucun fichier C"):
        importer_fichier("projet.zip", zip_de({"LISEZMOI.txt": b"x"}))


def test_ct4_archive_dangereuse_refusee():
    with pytest.raises(ErreurImport, match="dangereux"):
        importer_fichier("projet.zip", zip_de({"../../evasion.c": CODE_C}))


def test_ct3_code_colle():
    dossier = p.importer_code(CODE_C.decode(), "c")
    assert (dossier / "code_colle.c").exists()
    fonctions, _ = analyser(dossier)
    assert set(fonctions["fonction"]) == {"maximum", "somme_positifs"}


def test_ct3_code_colle_cpp():
    dossier = p.importer_code("class A { public: int f(int x) { return x > 0 ? x : -x; } };", "cpp")
    assert (dossier / "code_colle.cpp").exists()
    supprimer_dossier(dossier)


@pytest.mark.parametrize("code, langage, message", [("   ", "c", "vide"), ("int f(){return 0;}", "java", "Langage inconnu")])
def test_ct4_code_colle_refuse(code, langage, message):
    with pytest.raises(ErreurImport, match=message):
        p.importer_code(code, langage)


def test_singleton_un_seul_modele():
    assert predicteur() is predicteur()
    assert predicteur().modele is predicteur().modele


# ---------- US3 : import par lien Git ----------

def test_ct7_lien_invalide():
    with pytest.raises(ErreurImport, match="lien de dépôt valide"):
        importer_git("bonjour")


@pytest.mark.reseau
def test_ct7_depot_inexistant():
    with pytest.raises(ErreurImport, match="introuvable"):
        importer_git("https://github.com/cet-utilisateur-nexiste-pas-12345/depot")


@pytest.mark.reseau
def test_ct6_lien_git_valide():
    dossier = importer_git("https://github.com/libuv/libuv")
    assert (dossier / "src").is_dir()
    supprimer_dossier(dossier)


# ---------- US4 : score de risque ----------

def test_ct8_probabilite_par_fonction():
    fonctions, _ = analyser(importer_fichier("calcul.c", CODE_C))
    assert set(fonctions["fonction"]) == {"maximum", "somme_positifs"}
    assert fonctions["risque"].between(0, 1).all()
    # mêmes valeurs que l'étape 12 du notebook
    risques = dict(zip(fonctions["fonction"], fonctions["risque"].round(3)))
    assert risques == {"somme_positifs": 0.079, "maximum": 0.06}


def test_ct9_decision_selon_le_mode():
    fonctions, _ = analyser(importer_fichier("calcul.c", CODE_C), mode="sensible")
    assert fonctions["a_risque"].dtype == bool


def test_ct10_mode_inconnu_refuse():
    with pytest.raises(ValueError):
        analyser(importer_fichier("calcul.c", CODE_C), mode="nimporte")


# ---------- US5 : classement ----------

def test_ct12_classement_trie_du_plus_risque():
    dossier = importer_fichier("projet.zip", zip_de({"a.c": CODE_C, "b.c": CODE_C.replace(b"maximum", b"plus_grand")
                                                     + b"\nint f(int x){ if(x>1){ if(x>2){ if(x>3){ return 3;} } } return 0; }\n"}))
    _, fichiers = analyser(dossier)
    assert list(fichiers["risque_fichier"]) == sorted(fichiers["risque_fichier"], reverse=True)
    assert fichiers.index[0] == "b.c"


# ---------- Messages clairs et nettoyage ----------

def test_fichier_sans_fonction_message_clair():
    dossier = importer_fichier("outils.h", b"#ifndef A\n#define A\nint f(int);\n#endif\n")
    with pytest.raises(ErreurImport, match="Aucune fonction trouvée"):
        analyser(dossier)


def test_dossier_temporaire_supprime_apres_analyse():
    dossier = importer_fichier("exemple.c", CODE_C)
    analyser(dossier)
    assert not dossier.exists()


@pytest.mark.parametrize("lien, nom", [("https://github.com/DaveGamble/cJSON.git", "cJSON"),
                                      ("https://github.com/libuv/libuv/", "libuv")])
def test_nom_du_depot_sans_git(lien, nom):
    assert Predicteur.nom_du_depot(lien) == nom
