"""Pile d'annulation commune : toute action réversible y dépose son inverse ; « annule » défait la dernière."""
import time

_DUREE_S = 1800
_pile: list = []   # (instant, libellé, inverse)


def noter(libelle: str, inverse) -> None:
    _pile.append((time.time(), libelle, inverse))
    del _pile[:-20]


def disponible() -> bool:
    while _pile and time.time() - _pile[-1][0] > _DUREE_S:
        _pile.pop()
    return bool(_pile)


def annuler() -> str:
    if not disponible():
        return "Je n'ai rien de récent à annuler."
    _, libelle, inverse = _pile.pop()
    try:
        inverse()
    except Exception as e:  # noqa: BLE001 — fichier déplacé depuis, appareil injoignable…
        print(f"[ANNULATION] {libelle} : {type(e).__name__} : {e}")
        return f"Je n'ai pas pu annuler : {libelle}."
    return f"Annulé : {libelle}."


def vider() -> None:
    _pile.clear()
