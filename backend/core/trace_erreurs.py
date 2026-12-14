"""Trace des erreurs volontairement ignorées (`except Exception: …`).

Avant, ces erreurs disparaissaient sans laisser de trace. `noter` écrit une ligne dans la console (donc dans data/jarvis_run.log) :
la première fois pour un endroit du code, puis une fois sur 100, pour qu'une boucle qui échoue 10 fois par seconde ne noie pas le journal.
Aucun import au niveau du module et aucune exception possible : on peut l'appeler depuis n'importe quel `except`.
"""

_compteurs: dict = {}
CADENCE = 100   # après la première, une ligne sur CADENCE


def noter(lieu: str, erreur: BaseException = None) -> bool:
    """Écrit « [IGNORÉ] lieu : Type : message » ; renvoie True si une ligne a été écrite."""
    try:
        n = _compteurs.get(lieu, 0) + 1
        _compteurs[lieu] = n
        if n != 1 and n % CADENCE:
            return False
        detail = f"{type(erreur).__name__} : {str(erreur)[:160]}" if erreur is not None else "erreur ignorée"
        suffixe = f" (x{n})" if n > 1 else ""
        print(f"[IGNORÉ] {lieu} : {detail}{suffixe}")
        return True
    except Exception:
        return False
