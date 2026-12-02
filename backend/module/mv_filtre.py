"""Mémoire vivante : retire ou refuse les données sensibles avant tout envoi à Gemini.

Règle du design : jamais d'IBAN, de numéro de carte, de code à usage unique, de mot de passe, de jeton ni de texte d'une fenêtre coffre / banque.
"""

import re

from module.ecran_contexte import fenetre_sensible

_MASQUE = "[masqué]"
_REGLES = [re.compile(p, re.IGNORECASE) for p in (
    r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){3,7}(?:[ ]?[A-Z0-9]{1,3})?\b",                                # IBAN
    r"\b(?:\d[ -]?){12,18}\d\b",                                                                       # carte (13 à 19 chiffres)
    r"\b(?:code|otp|pin)\b[^\d\n]{0,25}\d{4,8}\b",                                                     # code à usage unique
    r"\bmots? de passe\b.{0,40}?\b(?:est|:|=)\s*\S+",                                                  # mot de passe
    r"\b(?:sk|pk|rk)-[A-Za-z0-9_-]{16,}",                                                              # clés type OpenAI
    r"\bgh[pousr]_[A-Za-z0-9]{20,}",                                                                   # jetons GitHub
    r"\bAIza[0-9A-Za-z_-]{20,}",                                                                       # clés Google
    r"\b[0-9a-f]{32,}\b",                                                                              # chaînes hexa (clés, empreintes)
)]


def nettoyer(texte: str, fenetre: str = "") -> str | None:
    """Texte sans donnée sensible, ou None si rien ne doit partir (texte vide ou fenêtre coffre / banque)."""
    if not (texte or "").strip():
        return None
    if fenetre and fenetre_sensible(fenetre):
        return None
    for r in _REGLES:
        texte = r.sub(_MASQUE, texte)
    return texte
