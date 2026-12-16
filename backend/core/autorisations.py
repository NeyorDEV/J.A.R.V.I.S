"""Autorisations réglables pour les envois vers un service externe (MCP) : toujours / demander / jamais.

Jamais pour les actions destructrices ni payantes : celles-là repassent par la confirmation à chaque fois.
"""
from core import reglages

CHOIX = ("toujours", "demander", "jamais")


def lire(cle: str) -> str:
    choix = reglages.lire().get("autorisations", {}).get(cle)
    return choix if choix in CHOIX else "demander"


def regler(cle: str, choix: str) -> bool:
    return choix in CHOIX and reglages.ecrire({"autorisations": {**reglages.lire().get("autorisations", {}), cle: choix}})
