"""proactif_resolver.py — « surveille X », « fais-le » / « ignore la carte » (module/proactif.py)."""
import asyncio
import builtins
import re

from core import module_catalogue
from core.interlocuteur import nom_virgule
from module import proactif

_DEBUT = r"^(?:jarvis[\s,]+)?"
_SURVEILLE = re.compile(_DEBUT + r"surveille (?:le sujet |l'actualité (?:de |sur |d')?)(.+?)[\s.!?]*$", re.IGNORECASE)
_ARRETE = re.compile(_DEBUT + r"(?:arr[êe]te|cesse) de surveiller (?:le sujet )?(.+?)[\s.!?]*$", re.IGNORECASE)
_LISTE = re.compile(_DEBUT + r"(?:qu'est[- ]ce que tu surveilles|quels sujets (?:tu surveilles|surveilles[- ]tu))", re.IGNORECASE)
_OUI = re.compile(_DEBUT + r"(?:fais[- ]le|vas[- ]y|oui fais[- ]le)[\s.!?]*$", re.IGNORECASE)
_NON = re.compile(_DEBUT + r"(?:ignore(?:[- ]la)?(?: carte)?)[\s.!?]*$", re.IGNORECASE)
_REACTIVE = re.compile(_DEBUT + r"r[ée]active les (?:cartes|suggestions)[\s.!?]*$", re.IGNORECASE)


async def resoudre_proactif(cmd: str):
    t, m = cmd.strip().replace("’", "'"), proactif.moteur()
    if s := _SURVEILLE.match(t):
        module_catalogue.annoncer("INTERNET", "Sujets surveillés")
        m.surveiller(s[1])
        return f"Je surveille « {s[1]} » et je vous préviens quand il y a du nouveau{nom_virgule()}."
    if s := _ARRETE.match(t):
        module_catalogue.annoncer("INTERNET", "Sujets surveillés")
        ote = m.oublier_sujet(s[1])
        return f"J'arrête de surveiller « {ote} »." if ote else f"Je ne surveille rien de ce nom{nom_virgule()}."
    if _LISTE.match(t):
        module_catalogue.annoncer("INTERNET", "Sujets surveillés")
        sujets = list(m.donnees["sujets"])
        return "Je surveille : " + ", ".join(sujets) + "." if sujets else f"Aucun sujet surveillé{nom_virgule()}."
    if _REACTIVE.match(t):
        module_catalogue.annoncer("JARVIS", "Cartes")
        m.reactiver()
        return "Toutes les suggestions sont réactivées."
    if m.en_attente() and (_OUI.match(t) or _NON.match(t)):
        action = m.repondre(None, bool(_OUI.match(t)))
        if action:
            from core.traitement import gerer_reponse_ia
            asyncio.get_running_loop().call_soon(lambda: asyncio.ensure_future(gerer_reponse_ia(action, de_confiance=True)))
            return "Entendu."
        return f"D'accord, j'ignore{nom_virgule()}."
    return None


builtins.resoudre_proactif = resoudre_proactif
