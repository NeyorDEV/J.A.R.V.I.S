"""video_resolver.py — « crée une vidéo de … », « modifie la vidéo : … », « ferme la vidéo » (module/video.py). Payant, refusé à l'invité."""
import asyncio
import builtins
import re

from core.interlocuteur import nom_virgule
from module import video

_FERME = re.compile(r"^(?:jarvis[\s,]+)?(?:ferme|cache|masque)\s+la\s+vid[ée]o[\s.!?]*$", re.IGNORECASE)
_en_cours: set = set()
_affichee = False


_SANS_SUJET = re.compile(r"^(?:jarvis[\s,]+)?(?:cr[ée]e|g[ée]n[èe]re|fais)(?:[- ]moi)? une vid[ée]o[\s.!?]*$", re.IGNORECASE)


async def resoudre_video(cmd: str):
    global _affichee
    if _SANS_SUJET.match(cmd.strip()):
        return f"Une vidéo de quoi{nom_virgule()} ? Dites « crée une vidéo de » puis ce qu'elle doit montrer."
    if _affichee and _FERME.match(cmd.strip()):
        _affichee = False
        from core.web_bridge import diffuser_web_sync
        diffuser_web_sync({"action": "video", "phase": "ferme"})
        return f"Je ferme la vidéo{nom_virgule()}."
    if (a := video.analyser(cmd)) is None:
        return None
    # en tâche de fond : la confirmation attend une réponse qui passe par ce même circuit
    tache = asyncio.create_task(video.creer(a, video.EffetsReels()))
    _en_cours.add(tache)
    tache.add_done_callback(_en_cours.discard)
    _affichee = True
    from core.module_catalogue import annoncer
    annoncer("CRÉATION", "Vidéo")
    return f"Entendu{nom_virgule()}."


builtins.resoudre_video = resoudre_video
