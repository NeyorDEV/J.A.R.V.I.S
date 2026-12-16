"""Masquage des secrets : une seule liste pour la voix, la mémoire vivante, les documents et les agents.

`masquer` : avant tout envoi à un modèle. `masquer_cles` : clés et jetons seulement (speech.parler). Purs.
"""
import os
import re

MARQUE = "[masqué]"

_CLES = [re.compile(p) for p in (
    r"\b(?:sk|pk|rk)-[A-Za-z0-9_\-]{16,}",                                            # OpenAI, Anthropic (sk-ant-…)
    r"\bAIza[0-9A-Za-z_\-]{20,}",                                                     # clés Google
    r"\b(?:gsk|xai|ghp|ghu|ghr|gho|ghs|github_pat|glpat|xox[abp])[_\-][A-Za-z0-9_\-]{16,}",   # Groq, xAI, GitHub, GitLab, Slack
    r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}",              # jeton JWT
    r"(?i)\bbearer\s+[A-Za-z0-9._\-]{16,}",
    r"\b[A-Fa-f0-9]{32,}\b",                                                          # empreinte / clé hexadécimale
)]
_PERSONNEL = [re.compile(p, re.IGNORECASE) for p in (
    r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){3,7}(?:[ ]?[A-Z0-9]{1,3})?\b",               # IBAN
    r"\b(?:code|otp|pin)\b[^\d\n]{0,25}\d{4,8}\b",                                    # code à usage unique
    r"\bmots? de passe\b.{0,40}?(?:\best\b|:|=)\s*\S+",                                 # mot de passe
)]
_CARTE = re.compile(r"\b(?:\d[ -]?){12,18}\d\b")
_EN_QUATRE = re.compile(r"(?:\d{4}[ -]){3}\d{1,7}|\d{16}")   # écrit comme sur une carte : masqué même si la clé est fausse
_OPAQUE = re.compile(r"\b(?=[A-Za-z0-9+/_\-]*[A-Za-z])(?=[A-Za-z0-9+/_\-]*\d)[A-Za-z0-9+/_\-]{40,}={0,2}")
_NOM_SECRET = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|MDP", re.IGNORECASE)


def _luhn(chiffres: str) -> bool:
    """Clé de contrôle des cartes bancaires : évite de masquer les horodatages et les tailles."""
    total = 0
    for i, c in enumerate(reversed(chiffres)):
        n = int(c) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def masquer_cles(texte: str, marque: str = MARQUE) -> str:
    for motif in _CLES:
        texte = motif.sub(marque, texte)
    return texte


def masquer_cles_voix(texte: str) -> str:
    """Pour la parole : clés et longues chaînes opaques (règle trop large pour les chemins envoyés aux agents)."""
    return _OPAQUE.sub("secret masqué", masquer_cles(texte, "secret masqué")) if texte else texte


def masquer(texte: str) -> str:
    """Clés, jetons, IBAN, cartes, codes, mots de passe et valeurs secrètes de notre propre `.env`."""
    if not texte:
        return texte
    for nom, valeur in os.environ.items():
        if len(valeur) >= 8 and _NOM_SECRET.search(nom):
            texte = texte.replace(valeur, MARQUE)
    texte = masquer_cles(texte)
    for motif in _PERSONNEL:
        texte = motif.sub(MARQUE, texte)
    return _CARTE.sub(lambda m: MARQUE if _EN_QUATRE.fullmatch(m[0]) or _luhn(re.sub(r"\D", "", m[0])) else m[0], texte)
