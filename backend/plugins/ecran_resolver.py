"""ecran_resolver.py — « explique-moi cette erreur », « résume cette page », « regarde mon écran » : JARVIS lit la fenêtre active (module/ecran_contexte.py) et,
pour « regarde mon écran… », entoure ce qui compte (module/ecran_annote.py, ecran_session.py). « C'est bon / efface » enlève les cadres."""
import builtins

from core.interlocuteur import nom_virgule
from module import ecran_annote
from module import ecran_contexte as ec
from module import ecran_session


async def resoudre_ecran(cmd: str):
    t = ec.norm(cmd)
    if ecran_annote.est_effacer(t):
        s = ecran_session.session()
        if not s.actif():
            return None
        s.effacer()
        return f"C'est effacé{nom_virgule()}."
    if ec.demande_action(t):   # « regarde … et remplis … » : à l'agent PC, sur cette fenêtre
        introuvable = await ec.viser_pour_agir(cmd.strip())
        return introuvable or await builtins.resoudre_agent_pc("agent pc : " + cmd.strip())
    analyse = ec.analyser(t)
    if analyse is None:
        return None
    return await ec.comprendre(analyse, cmd.strip())


builtins.resoudre_ecran = resoudre_ecran
