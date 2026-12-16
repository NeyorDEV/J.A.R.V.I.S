"""Mémoire vivante : retire ou refuse les données sensibles avant tout envoi à Gemini.

Règle du design : jamais d'IBAN, de numéro de carte, de code à usage unique, de mot de passe, de jeton ni de texte d'une fenêtre coffre / banque.
"""

from core.masquage import masquer
from module.ecran_contexte import fenetre_sensible


def nettoyer(texte: str, fenetre: str = "") -> str | None:
    """Texte sans donnée sensible, ou None si rien ne doit partir (texte vide ou fenêtre coffre / banque)."""
    if not (texte or "").strip():
        return None
    if fenetre and fenetre_sensible(fenetre):
        return None
    return masquer(texte)
