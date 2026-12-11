"""Racine de projet jetable pour les bancs : le backend est copié dans un dossier temporaire.

Chaque module calcule ses chemins (data/, jarvis_config.json, ...) à partir de son propre fichier :
exécuté depuis la copie, il écrit dans la copie et jamais dans le vrai data/ ni la vraie config.
Ni .env, ni config/ (clés ADB, credentials), ni modèles .onnx ne sont copiés.
Usage en tête d'un banc :  import racine_isolee; RACINE = racine_isolee.creer()
"""
import glob
import os
import shutil
import tempfile

VRAIE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def creer() -> str:
    dest = tempfile.mkdtemp(prefix="jarvis_banc_")
    shutil.copytree(os.path.join(VRAIE, "backend"), os.path.join(dest, "backend"),
                    ignore=shutil.ignore_patterns("__pycache__", "sandbox", "*.onnx"))
    os.makedirs(os.path.join(dest, "tools"))
    for f in glob.glob(os.path.join(VRAIE, "tools", "*.py")):
        shutil.copy2(f, os.path.join(dest, "tools"))
    os.makedirs(os.path.join(dest, "data"))
    for f in ("jarvis_config.json",):
        if os.path.exists(os.path.join(VRAIE, f)):
            shutil.copy2(os.path.join(VRAIE, f), dest)
    return dest
