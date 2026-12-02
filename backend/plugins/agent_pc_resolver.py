"""agent_pc_resolver.py — lance l'agent PC (module/agent_pc.py) : phrase canonique « agent pc : <tâche> » (routeur d'intentions, action JSON `pc_agent_task`,
« lance l'autopilote … »). « arrête l'agent » et « où en est l'agent » sont gérés par agent_web_resolver (ils couvrent les deux agents). Refusé à l'invité.
"""
import asyncio
import builtins
import re

from core.interlocuteur import nom_virgule
from module import agent_pc

_TACHE = re.compile(r"^\s*agent pc\s*:\s*(.+)$", re.I | re.S)
_en_cours: set = set()


async def _executer(tache: str):
    try:
        texte = None if agent_pc.ancien_actif() else await agent_pc.lancer(tache)
        if texte is None:   # réglage « ancien », ou Gemini inactif : l'ancien autopilote (liste d'actions générée d'un coup)
            from module.os_autopilot_agent import lancer_autopilote
            texte = await lancer_autopilote(tache)
        if texte:
            builtins.parler(texte)
    except Exception as e:  # noqa: BLE001
        print(f"[AGENT PC] Erreur : {e}")


async def resoudre_agent_pc(cmd: str):
    m = _TACHE.match(cmd)
    if not m:
        return None
    from core import module_catalogue
    module_catalogue.annoncer("SYSTÈME", "Applications")
    tache = asyncio.create_task(_executer(m.group(1).strip()))   # en arrière-plan : le verrou de traitement est libéré pour « arrête l'agent » et pour la confirmation
    _en_cours.add(tache)
    tache.add_done_callback(_en_cours.discard)
    return f"Très bien{nom_virgule()}, je m'en occupe."


builtins.resoudre_agent_pc = resoudre_agent_pc
