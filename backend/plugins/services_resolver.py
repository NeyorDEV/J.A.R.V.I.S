"""services_resolver.py — « pourquoi ça a planté » puis « corrige la panne », « lis la pièce jointe », « fais-moi un rapport sur … »,
« demande à <serveur MCP> de … ». Refusé à l'invité.
"""
from core import parole
import asyncio
import builtins
import re
import time

import core.shared as shared
from core import module_catalogue
from core.interlocuteur import nom_virgule
from module.ecran_contexte import norm

_JV = r"(?:jarvis[, ]+)?"
_PANNE = re.compile(_JV + r"(?:pourquoi (?:ca|tu) (?:a |as )?plante\w*|diagnostique (?:la|ta|ma) (?:derniere )?panne|diagnostique[- ]toi|qu'?est[- ]ce qui (?:a plante|ne va pas chez toi))")
_CORRIGE = re.compile(_JV + r"(?:corrige|repare) (?:la|cette|ta) panne")
_PIECE = re.compile(_JV + r"(?:lis|resume|que dit|qu'?y a[- ]t[- ]il dans)(?:[- ]moi)? (?:la |les )?pieces? jointes?\b(.*)")
_RAPPORT = re.compile(_JV + r"(?:fais(?:[- ]moi)? un rapport (?:detaille |complet )?|(?:fais )?une recherche approfondie avec (?:un )?rapport )sur (.+)")
_MCP = re.compile(_JV + r"(?:demande a|avec le serveur) ([a-z0-9_-]+)(?: de| d'| ?:) ?(.+)")
_dernier_diagnostic = ("", 0.0)
_en_cours: set = set()


def _en_fond(coroutine):
    async def dire():
        try:
            texte = await coroutine
            if texte:
                parole.parler(texte)
        except Exception as e:  # noqa: BLE001
            print(f"[SERVICES] Erreur : {type(e).__name__} : {e}")
            parole.parler(f"Je n'ai pas réussi{nom_virgule()}.")
    tache = asyncio.create_task(dire())   # en arrière-plan : le verrou de traitement reste libre
    _en_cours.add(tache)
    tache.add_done_callback(_en_cours.discard)


def _modele():
    return shared.MODELS_LIST[1] if len(shared.MODELS_LIST) > 1 else shared.MODELS_LIST[0]


async def _diagnostic():
    global _dernier_diagnostic
    from module import diagnostic
    texte = await diagnostic.diagnostiquer(shared.client, _modele())
    _dernier_diagnostic = (texte, time.monotonic())
    return texte + " Dites « corrige la panne » pour que je la répare."


async def _pieces(question: str):
    from module import google_services, pieces_jointes
    service = await asyncio.to_thread(google_services.service_gmail)
    if not service:
        return "Gmail n'est pas disponible."
    pieces = await asyncio.to_thread(pieces_jointes.lire, service, google_services.dernier_msg_id)
    return await pieces_jointes.resumer(shared.client, _modele(), pieces, question)


async def _mcp(serveur: str, instruction: str):
    from core import mcp_client
    from core.confirmation import demander_confirmation
    from core import autorisations
    choix = autorisations.lire(f"mcp:{serveur}")
    if choix == "jamais" or (choix == "demander" and not await demander_confirmation(None, f"Envoyer à {serveur} : {instruction[:120]} ?")):
        return f"D'accord{nom_virgule()}, je n'envoie rien."
    return await mcp_client.executer_action_mcp(serveur, instruction)


async def resoudre_services(cmd: str):
    t = norm(cmd).strip(" .!?")
    if _PANNE.fullmatch(t):
        module_catalogue.annoncer("SÉCURITÉ", "Journal")
        _en_fond(_diagnostic())
        return f"Je regarde mon journal{nom_virgule()}."
    if _CORRIGE.fullmatch(t):
        texte, quand = _dernier_diagnostic
        resoudre = getattr(builtins, "resoudre_developpement", None)
        if not texte or time.monotonic() - quand > 900 or not resoudre:
            return "Demandez-moi d'abord pourquoi ça a planté."
        module_catalogue.annoncer("CRÉATION", "Code")
        return await resoudre(f"modifie le code : corrige cette panne. {texte}")
    if m := _PIECE.fullmatch(t):
        module_catalogue.annoncer("MAIL", "Lire")
        _en_fond(_pieces(m.group(1).strip()))
        return f"Je lis la pièce jointe{nom_virgule()}."
    if m := _RAPPORT.fullmatch(t):
        from core import actions_ia_services, registre_actions  # noqa: F401 — déclare les actions
        sujet = m.group(1).strip()
        module_catalogue.annoncer("INTERNET", "Recherche")
        _en_fond(registre_actions.executer("recherche_approfondie", {"query": sujet, "rapport": True}, "", cmd, ""))
        return f"Je prépare le rapport{nom_virgule()}."
    if m := _MCP.fullmatch(t):
        from core import mcp_client
        if m.group(1) in mcp_client.MCP_SERVERS and mcp_client.serveur_configure(m.group(1)):
            brut = re.split(r"(?i)(?:\bde\b|\bd'|:)", cmd, maxsplit=1)
            module_catalogue.annoncer("CRÉATION", "Projet")
            _en_fond(_mcp(m.group(1), (brut[-1] if len(brut) > 1 else m.group(2)).strip()))
            return f"Très bien{nom_virgule()}."
    return None


builtins.resoudre_services = resoudre_services
