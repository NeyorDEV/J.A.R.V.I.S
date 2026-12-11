"""Crédit prépayé Gemini épuisé : on le dit clairement (voix et carte du HUD) au lieu d'échouer en silence.
Appelé par core/mesure_gemini.py, par où passent tous les appels Gemini."""
from core import parole
import time

from core.alertes_service import signaler_panne

RAPPEL_S = 3600
_derniere = None


def est_epuise(e: Exception) -> bool:
    return "prepayment credits are depleted" in str(e) or getattr(e, "code", None) == 402


def _dire(texte: str) -> None:
    parole.parler(texte)


def noter(e: Exception) -> None:
    global _derniere
    try:
        if not est_epuise(e) or (_derniere is not None and time.monotonic() - _derniere < RAPPEL_S):
            return
        _derniere = time.monotonic()
        signaler_panne("gemini_credit", "Crédit Gemini épuisé",
                       "Rechargez le crédit dans Google AI Studio. En attendant, JARVIS utilise les moteurs de secours ; "
                       "les agents et le studio sont indisponibles.", delai_min=RAPPEL_S)
        _dire("Le crédit Gemini est épuisé. Il faut le recharger dans Google AI Studio.")
    except Exception as erreur:   # l'annonce ne doit jamais masquer l'erreur d'origine
        print(f"[GEMINI] Annonce du crédit impossible ({type(erreur).__name__})")
