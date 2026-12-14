"""« Crée ma maison : … » et « corrige ma maison : … » : la maison 3D décrite à la voix (module/maison.py)."""

import builtins
import json
import re

from core.interlocuteur import nom_virgule
from module import maison

_DEBUT = r"^\s*(?:jarvis[ ,]+)?"
_MAISON = r"(?:ma|la) maison(?:\s+(?:en\s+)?3\s?d)?"
_CREER = re.compile(_DEBUT + r"(?:cr[ée]{1,2}r?|construis|configure|dessine|refais)\s+" + _MAISON + r"\b\s*[:,.]?\s*(.*)$", re.I | re.S)
_CORRIGER = re.compile(_DEBUT + r"(?:corrige|modifie|change)\s+" + _MAISON + r"\b\s*[:,.]?\s*(.*)$", re.I | re.S)
_DANS = re.compile(_DEBUT + r"((?:ajoute|supprime|enl[èe]ve|d[ée]place|renomme|agrandis)\b.+?)\s+(?:(?:dans|[àa]|de)\s+)ma maison(?:\s+3\s?d)?\s*[.!]?$", re.I)

AVERTISSEMENT = "Ce plan est approximatif : des corrections seront à faire. Dites par exemple « corrige ma maison : la cuisine est à droite du salon »."


async def _afficher():
    from core.web_bridge import _safe_ws_send
    _safe_ws_send(maison.message_hud())
    _safe_ws_send(json.dumps({"action": "open_domotic_map"}))


async def resoudre_maison(cmd: str):
    creer, corriger, dans = _CREER.match(cmd), _CORRIGER.match(cmd), _DANS.match(cmd)
    if not (creer or corriger or dans):
        return None
    description = (creer or corriger or dans).group(1).strip()
    plan = maison.charger()
    existe = bool(plan["pieces"])
    if len(description) < 4:
        if creer:
            return (f"Décrivez-la dans la même phrase{nom_virgule()}, par exemple « crée ma maison : en bas un salon et une cuisine, "
                    "à l'étage deux chambres ». Le plan sera approximatif : des corrections seront à faire.")
        return f"Dites ce qu'il faut corriger{nom_virgule()}, par exemple « corrige ma maison : la cuisine est à droite du salon »."
    if not creer and not existe:
        return f"Vous n'avez pas encore de maison{nom_virgule()}. Dites « crée ma maison : » puis décrivez vos pièces."
    if creer and existe:
        from core.confirmation import demander_confirmation
        if not await demander_confirmation(None, "Remplacer votre maison 3D actuelle par une nouvelle ?"):
            return f"D'accord{nom_virgule()}, je garde votre maison."
    try:
        nouveau = await maison.construire(description, None if creer else plan)
    except Exception as e:
        print(f"[MAISON] Plan non construit : {e}")
        return f"Je n'ai pas réussi à dessiner ce plan{nom_virgule()}. Votre maison n'a pas changé."
    from core import module_catalogue
    module_catalogue.annoncer("JEUX ET 3D", "Maison 3D")
    await _afficher()
    n = len(nouveau["pieces"])
    debut = "Voilà un premier plan" if creer else "Plan corrigé"
    return f"{debut} avec {n} pièce{'s' if n > 1 else ''}{nom_virgule()}. {AVERTISSEMENT}"


builtins.resoudre_maison = resoudre_maison
