"""Lecture et écriture de jarvis_config.json (sans dépendance lourde : utilisable partout)."""
import json
import os

from core.trace_erreurs import noter

FICHIER = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "jarvis_config.json")


def lire() -> dict:
    """Dictionnaire vide si le fichier manque ou est abîmé."""
    try:
        if os.path.exists(FICHIER):
            with open(FICHIER, encoding="utf-8") as f:
                return json.load(f)
    except (OSError, ValueError) as e:
        noter("core/reglages.py:lire", e)
    return {}


def ecrire(donnees: dict) -> bool:
    """Ajoute ou remplace ces clés. Un fichier illisible n'est jamais écrasé ; écriture par fichier temporaire puis remplacement."""
    try:
        config = lire()
        if not config and os.path.exists(FICHIER) and os.path.getsize(FICHIER) > 2:
            print("[CONFIG] jarvis_config.json illisible : écriture annulée (elle remplaçait tout le fichier).")
            return False
        config.update(donnees)
        with open(FICHIER + ".tmp", "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        os.replace(FICHIER + ".tmp", FICHIER)
        return True
    except OSError as e:
        noter("core/reglages.py:ecrire", e)
        return False
