"""Présence sans caméra : durée depuis la dernière frappe ou le dernier mouvement de souris (Windows)."""
import ctypes


class _Saisie(ctypes.Structure):
    _fields_ = [("taille", ctypes.c_uint), ("tic", ctypes.c_uint)]


def inactif_depuis() -> float:
    """Secondes sans clavier ni souris ; 0 si l'information manque (on considère la personne présente)."""
    try:
        s = _Saisie(ctypes.sizeof(_Saisie), 0)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(s)):
            return 0.0
        return ((ctypes.windll.kernel32.GetTickCount() - s.tic) & 0xFFFFFFFF) / 1000
    except (AttributeError, OSError):
        return 0.0
