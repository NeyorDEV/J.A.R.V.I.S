"""agent_web_resolver.py — « arrête l'agent », « où en est l'agent » (module/agent_web.py). Refusé à l'invité."""
from core import parole
import asyncio
import builtins
import re
import unicodedata

from core.interlocuteur import nom_virgule
from module import agent_web


def _norm(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.lower().replace("’", "'")) if unicodedata.category(c) != "Mn")


_ARRET = re.compile(r"\b(?:arrete|stoppe|stop|annule|interromps|coupe)\b.{0,20}\b(?:agents?|autopilote)\b(?: (web|pc)\b)?")   # « stop l'autopilote » : sans cela le mot « autopilote » le lançait
_ARRET_TOUT = re.compile(r"(?:jarvis[, ]+)?(?:arrete|stoppe|stop) tout")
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
                except Exception as _exc_silencieuse:
                    from core.trace_erreurs import noter
                    noter("plugins/agent_web_resolver.py:33", _exc_silencieuse)
            parole.parler(texte)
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
    arret, tout = _ARRET.search(t), _ARRET_TOUT.fullmatch(t.strip(" .!?"))
    if arret or tout:   # « arrête l'agent web / PC » : celui-là ; « arrête l'agent » ou « arrête tout » : tous ceux qui tournent
        from module import agent_pc, atelier, studio
        cible = arret.group(1) if arret else None
        agents = [("le studio", studio, None), ("l'agent PC", agent_pc, "pc"), ("l'agent web", agent_web, "web"), ("l'atelier 3D", atelier, None)]
        arretes = [nom for nom, m, cle in agents if (cible is None or cle == cible) and m.arreter()]
        if arretes:
            return f"J'interromps {' et '.join(arretes)}{nom_virgule()}."
        return f"Aucun agent n'est en cours{nom_virgule()}." if arret else None   # « arrête tout » sans agent : une autre commande
    if _ETAT.search(t):
        from module import agent_pc, studio
        etats = [f"{nom} est à l'{e}" for nom, e in (("Le studio", studio.etat()), ("L'agent PC", agent_pc.etat()), ("L'agent web", agent_web.etat())) if e]
        return f"{'. '.join(etats)}{nom_virgule()}." if etats else f"Aucun agent n'est en cours{nom_virgule()}."
    return None


builtins.resoudre_agent_web = resoudre_agent_web
