"""sources_resolver.py — notifications Windows (« ai-je une réponse sur Discord ? », « préviens-moi si Paul écrit ») et import d'historique."""
import asyncio
import builtins
import os
import re
from urllib.parse import quote

from core import module_catalogue
from core.interlocuteur import nom_virgule
from module import notifications_windows as nw

_DEBUT = r"^(?:jarvis[\s,]+)?"
_LIRE = re.compile(_DEBUT + r"(?:lis|montre)[- ]?(?:moi )?mes notifications[\s.!?]*$", re.IGNORECASE)
_DE = re.compile(_DEBUT + r"(?:ai[- ]je|j'ai|est[- ]ce que j'ai) (?:une r[ée]ponse|un message|des messages|des nouvelles) (?:sur|de|d')\s*(.+?)[\s.!?]*$", re.IGNORECASE)
_GUET = re.compile(_DEBUT + r"pr[ée]viens[- ]moi (?:si|quand|d[èe]s que) (.+?) (?:m')?(?:[ée]crit|r[ée]pond|envoie un message|appelle)[\s.!?]*$", re.IGNORECASE)
_IMPORT = re.compile(_DEBUT + r"importe (?:mon historique(?: de (?:conversations|discussions))?|mes conversations)(?: (?:chat ?gpt|claude))?[\s.!?]*$", re.IGNORECASE)
_WHATSAPP = re.compile(_DEBUT + r"(?:r[ée]ponds|[ée]cris|pr[ée]pare un message) (?:à|a) (.+?) sur whats ?app\s*(?::|,| que )\s*(.+)$", re.IGNORECASE)


async def resoudre_sources(cmd: str):
    t = cmd.strip().replace("’", "'")
    if m := _WHATSAPP.match(t):
        module_catalogue.annoncer("DISCORD", "WhatsApp")
        await asyncio.to_thread(os.startfile, "whatsapp://send?text=" + quote(m[2].strip()))   # brouillon : rien ne part sans l'utilisateur
        return f"Le message est prêt : choisissez {m[1]} et envoyez-le{nom_virgule()}."
    if _LIRE.match(t):
        return nw.resumer(await asyncio.to_thread(nw.lire))
    if m := _DE.match(t):
        return nw.resumer(await asyncio.to_thread(nw.lire), m[1])
    if m := _GUET.match(t):
        from module import proactif
        vus = [n["id"] for n in await asyncio.to_thread(nw.lire)]
        proactif.moteur().guetter(m[1], vus)
        return f"Je vous préviens dès que {m[1]} se manifeste{nom_virgule()}."
    if _IMPORT.match(t):
        module_catalogue.annoncer("MÉMOIRE", "Historique")
        from core.dossiers import dossier_connu
        from module import import_historique
        chemin = await asyncio.to_thread(import_historique.trouver, dossier_connu("telechargements"))
        if not chemin:
            return f"Je ne trouve pas d'export dans vos Téléchargements{nom_virgule()} : demandez-le à ChatGPT ou Claude puis laissez-le là."
        nombre = await asyncio.to_thread(import_historique.importer, chemin)
        return f"{nombre} conversations mises en file : je les apprends petit à petit." if nombre else "Rien n'a été importé : la mémoire est coupée ou l'export est vide."
    return None


builtins.resoudre_sources = resoudre_sources
