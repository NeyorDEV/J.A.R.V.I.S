"""agent_web_resolver.py — « arrête l'agent », « où en est l'agent » (module/agent_web.py). Refusé à l'invité."""
import asyncio
import builtins
import re
import unicodedata

from core.interlocuteur import nom_virgule
from module import agent_web


def _norm(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.lower().replace("’", "'")) if unicodedata.category(c) != "Mn")


_ARRET = re.compile(r"\b(?:arrete|stoppe|stop|annule|interromps|coupe)\b.{0,20}\bagent\b")
_ETAT = re.compile(r"\b(?:ou en est|ou il en est|ou ca en est|etat de)\b.{0,15}\bagent\b|\bagent\b.{0,15}\b(?:avance|en est)\b")


_TACHE = re.compile(r"^\s*agent web\s*:\s*(.+)$", re.I | re.S)   # phrase canonique du routeur d'intentions (core/intent_dispatcher.py)
_en_cours: set = set()


async def _executer(tache: str):
    try:
        texte = await agent_web.tache_complete(tache)
        if texte:
            if not agent_web.panneau_envoye:   # pas de liste structurée : le texte reste au moins affiché à l'écran (la voix seule se perd)
                try:
                    from core.web_bridge import diffuser_web_sync
                    diffuser_web_sync({"action": "ctx_card", "title": "Agent web : résultat", "text": texte[:900], "type": "info", "icon": "◈", "duration": 60000})
                except Exception:
                    pass
            builtins.parler(texte)
    except Exception as e:
        print(f"[AGENT WEB] Erreur : {e}")


async def resoudre_agent_web(cmd: str):
    m = _TACHE.match(cmd)
    if m:
        from core import module_catalogue
        module_catalogue.annoncer("INTERNET", "Agent web")
        tache = asyncio.create_task(_executer(m.group(1).strip()))   # en arrière-plan : le verrou de traitement est libéré pour « arrête l'agent » et pour la confirmation
        _en_cours.add(tache)
        tache.add_done_callback(_en_cours.discard)
        return f"Très bien{nom_virgule()}, je m'en occupe."
    t = _norm(cmd.strip())
    if _ARRET.search(t):   # « arrête l'agent » arrête celui des deux agents (web ou PC) qui tourne
        from module import agent_pc, studio
        if studio.arreter():
            return f"J'interromps le studio{nom_virgule()}."
        if agent_pc.arreter():
            return f"J'interromps l'agent PC{nom_virgule()}."
        return f"J'interromps l'agent web{nom_virgule()}." if agent_web.arreter() else f"Aucun agent n'est en cours{nom_virgule()}."
    if _ETAT.search(t):
        from module import agent_pc, studio
        e = studio.etat() or agent_pc.etat() or agent_web.etat()
        return f"L'agent est à l'{e}{nom_virgule()}." if e else f"Aucun agent n'est en cours{nom_virgule()}."
    return None


builtins.resoudre_agent_web = resoudre_agent_web
