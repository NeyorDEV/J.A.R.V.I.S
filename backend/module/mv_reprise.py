"""Mémoire vivante : rejeu unique de l'existant (faits clé-valeur, échanges Chroma) dans la file d'extraction.

L'extraction réelle reste faite par le travailleur, au rythme du plafond de dépense : la reprise ne fait qu'enfiler.
"""

from module.mv_base import Base

_DRAPEAU = "reprise_faite"


def _echange(doc: str) -> str | None:
    """« Utilisateur : … / JARVIS : … » depuis un document Chroma (« Date: … / User: … / Assistant: … »)."""
    user = assistant = ""
    for ligne in (doc or "").split("\n"):
        if ligne.startswith("User: "):
            user = ligne[6:].strip()
        elif ligne.startswith("Assistant: "):
            assistant = ligne[11:].strip()
    return f"Utilisateur : {user}\nJARVIS : {assistant}" if user else None


def rejouer_existant(base: Base, faits=None, souvenirs=None) -> int:
    """Enfile (source « reprise ») les faits clé-valeur et les échanges Chroma, une seule fois ; renvoie le nombre d'éléments enfilés.
    `faits` : dict comme jarvis_memoire.json ; `souvenirs` : liste de documents Chroma, ou fonction qui la renvoie (défauts : la vraie mémoire)."""
    if base.meta(_DRAPEAU):
        return 0
    n = 0
    try:
        if faits is None:
            from module.memory_manager import relire_memoire
            faits = relire_memoire()
        for cle, obj in (faits or {}).items():
            valeur = obj.get("valeur", "") if isinstance(obj, dict) else str(obj)
            if valeur:
                base.enfiler(f"{cle} : {valeur}", "reprise")
                n += 1
    except Exception as e:  # noqa: BLE001
        print(f"[MÉMOIRE VIVANTE] Reprise des faits impossible ({type(e).__name__})")
    try:
        if souvenirs is None:
            from module.vector_memory import lister_souvenirs_complets as souvenirs
        docs = souvenirs() if callable(souvenirs) else souvenirs
        for s in docs or []:
            texte = _echange(s.get("document", ""))
            if texte:
                base.enfiler(texte, "reprise")
                n += 1
    except Exception as e:  # noqa: BLE001
        print(f"[MÉMOIRE VIVANTE] Reprise de Chroma impossible ({type(e).__name__})")
    base.definir_meta(_DRAPEAU, True)
    return n
