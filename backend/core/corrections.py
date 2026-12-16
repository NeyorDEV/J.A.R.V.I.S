"""Mots mal entendus par la reconnaissance vocale : `corrections_vocales` de jarvis_config.json, apprises à la voix."""
import os
import re

from core import reglages

_cache: tuple = (None, {})


def table() -> dict:
    global _cache
    try:
        date = (reglages.FICHIER, os.path.getmtime(reglages.FICHIER))
    except OSError:
        return {}
    if _cache[0] != date:
        _cache = (date, reglages.lire().get("corrections_vocales", {}))
    return _cache[1]


def corriger(texte: str) -> str:
    for faux, juste in table().items():
        texte = re.sub(rf"(?<!\w){re.escape(faux)}(?!\w)", lambda _: juste, texte, flags=re.IGNORECASE)
    return texte


def apprendre(faux: str, juste: str) -> bool:
    return reglages.ecrire({"corrections_vocales": {**reglages.lire().get("corrections_vocales", {}), faux.lower(): juste}})
