"""Notification poussée vers le téléphone par un bot Telegram : connexion sortante seulement, un seul destinataire.

Inactif sans `TELEGRAM_BOT_TOKEN` et `TELEGRAM_CHAT_ID` dans .env.
"""
import json
import os
import urllib.request

from core.masquage import masquer
from core.trace_erreurs import noter


def configure() -> bool:
    return bool(os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"))


def pousser(texte: str, ouvrir=urllib.request.urlopen) -> bool:
    if not configure():
        return False
    corps = json.dumps({"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": masquer(texte)[:1000]}).encode()
    requete = urllib.request.Request(f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/sendMessage",
                                     data=corps, headers={"Content-Type": "application/json"})
    try:
        with ouvrir(requete, timeout=10) as r:
            return r.status == 200
    except Exception as e:  # noqa: BLE001 — l'adresse contient le jeton : on ne note que le type
        noter("core/notifier.py", RuntimeError(type(e).__name__))
        return False
