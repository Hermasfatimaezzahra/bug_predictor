"""utils/fichiers.py : dossiers temporaires et archives ZIP.

Fonctions utilitaires réutilisées par pipeline/predictor.py.
"""
import os
import shutil
import stat
import zipfile
from pathlib import Path


class ArchiveInvalide(ValueError):
    """L'archive ZIP est illisible ou contient un chemin dangereux."""


def extraire_zip(contenu, dossier):
    """Écrit l'archive dans le dossier puis l'extrait, en refusant les chemins « ../ »."""
    dossier = Path(dossier)
    archive = dossier / "archive.zip"
    archive.write_bytes(contenu)
    try:
        with zipfile.ZipFile(archive) as z:
            for membre in z.namelist():
                cible = (dossier / membre).resolve()
                if not cible.is_relative_to(dossier.resolve()):   # « ../ » sortirait du dossier
                    raise ArchiveInvalide("L'archive contient un chemin dangereux.")
            z.extractall(dossier)
    except zipfile.BadZipFile:
        raise ArchiveInvalide("L'archive ZIP est illisible.")
    finally:
        archive.unlink(missing_ok=True)


def contient_du_code(dossier, extensions):
    """Vrai si le dossier contient au moins un fichier avec l'une des extensions."""
    return any(f.suffix.lower() in extensions for f in Path(dossier).rglob("*") if f.is_file())


def supprimer_dossier(dossier):
    """Supprime un dossier temporaire, y compris les fichiers en lecture seule de Git sous Windows."""
    def rendre_modifiable(fonction, chemin, _):
        os.chmod(chemin, stat.S_IWRITE)
        fonction(chemin)
    if Path(dossier).exists():
        shutil.rmtree(dossier, onerror=rendre_modifiable)
