"""guide_resolver.py — « montre-moi comment … » lance le guide pas à pas (module/guide.py) ; « suivant » et « arrête le guide » ne valent que pendant un guide."""
import asyncio
import builtins
import re

from core.interlocuteur import nom_virgule
from module import ecran_contexte as ec
from module import guide

_SUIVANT = re.compile(r"(?:jarvis )?(?:suivant|etape suivante|ensuite|c'est fait)")
_STOP = re.compile(r"(?:jarvis )?(?:arrete|stop|stoppe|annule|quitte|ferme)(?: le)? guide|(?:jarvis )?arrete de me guider")


async def resoudre_guide(cmd: str):
    t = ec.norm(cmd).strip(" .!?")
    if guide.actif():
        if _STOP.fullmatch(t):
            guide.arreter()
            return f"Guide arrêté{nom_virgule()}."
        if _SUIVANT.fullmatch(t):
            guide.suivant()
            return "Je regarde."
    but = guide.but_de(t)
    if but is None:
        return None
    from module import agent_pc, ecran_session
    if agent_pc.agent_actif():
        return f"L'agent PC travaille encore{nom_virgule()} : arrêtez-le avant de lancer un guide."
    hwnd, nom = ec.choisir_par_nom(t, await asyncio.to_thread(ec._ouvertes))
    choix = ec.extraire_ecran(t)[0]
    if hwnd:
        await asyncio.to_thread(ec._premier_plan, hwnd)
        rect = (await asyncio.to_thread(ec._observer_fenetre, hwnd))[0]
    elif choix is not None:
        rect = ec.rect_ecran(choix, await asyncio.to_thread(ec._ecrans))
    elif await asyncio.to_thread(ec._jarvis_devant):
        return (f"Quelle fenêtre{nom_virgule()} ? Redemandez en la nommant, par exemple « montre-moi comment … dans la fenêtre Word », "
                "ou dites-le à la voix avec la fenêtre devant.")
    else:
        rect = (await asyncio.to_thread(ec._fenetre_active))[0]
    ecran = guide.ecran_de(rect, await asyncio.to_thread(ec._ecrans)) if rect else None
    if ecran is None:
        return f"Je ne trouve pas cette fenêtre{nom_virgule()}."
    ecran_session.commande_locale()
    guide.lancer(but, guide.EffetsPC(ecran))
    return f"Très bien{nom_virgule()}, je vous guide."


builtins.resoudre_guide = resoudre_guide
