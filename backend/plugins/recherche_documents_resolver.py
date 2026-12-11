"""recherche_documents_resolver.py — « retrouve la facture… », « que dit mon contrat sur… » (module/recherche_documents.py).
La recherche tourne en fond ; « arrête la recherche » et « ouvre le deuxième » ne valent qu'après une recherche."""
from core import parole
import asyncio
import builtins
import os
import re
import threading

from core.interlocuteur import nom_virgule
from module import recherche_documents as rd

_STOP = re.compile(r"(?:jarvis )?(?:arrete|stop|stoppe|annule)(?: la)? recherche")
_OUVRE = re.compile(r"(?:jarvis )?ouvre (?:le |la )?(premier|deuxieme|second|troisieme|quatrieme|cinquieme)")
_RANGS = {"premier": 0, "deuxieme": 1, "second": 1, "troisieme": 2, "quatrieme": 3, "cinquieme": 4}
_en_cours: tuple | None = None   # (tâche, événement d'arrêt)


class _Effets:
    async def demander(self, prompt):
        from core.ai_clients import client_gemini
        from core.config import CHOSEN_MODEL
        try:
            r = await asyncio.wait_for(client_gemini.aio.models.generate_content(model=CHOSEN_MODEL, contents=[prompt]), 30)
            return (r.text or "").strip() or None
        except Exception as e:  # noqa: BLE001 — la recherche par mots marche sans IA
            print(f"[DOCUMENTS] IA indisponible ({type(e).__name__})")
            return None

    def dire(self, texte):
        parole.parler(texte)

    def ouvrir(self, chemin):
        from module.file_manager import ouvrir_fichier_ou_dossier
        ouvrir_fichier_ou_dossier(chemin)


def _racines(lieu):
    """(dossiers à fouiller, None) ou (None, phrase d'explication)."""
    from core.dossiers import dossier_connu
    personnels = [dossier_connu(n) for n in ("documents", "bureau", "telechargements")]
    if lieu is None:
        return personnels, None
    genre, nom = lieu
    if genre == "disque":
        if not nom:
            return None, f"Quel disque{nom_virgule()} ? Dites par exemple « sur le disque D »."
        racine = f"{nom.upper()}:\\"
        return ([racine], None) if os.path.isdir(racine) else (None, f"Je ne trouve pas le disque {nom.upper()}{nom_virgule()}.")
    connu = dossier_connu(nom)
    if connu:
        return [connu], None
    for base in personnels:
        for dossier, sous, _ in os.walk(base):
            for s in sous:
                if rd.norm(s) == nom:
                    return [os.path.join(dossier, s)], None
    return None, f"Je ne trouve pas le dossier {nom} dans vos documents{nom_virgule()}."


async def resoudre_documents(cmd: str):
    global _en_cours
    t = rd.norm(cmd).strip(" .!?")
    actif = _en_cours is not None and not _en_cours[0].done()
    if actif and _STOP.fullmatch(t):
        _en_cours[1].set()
        _en_cours[0].cancel()
        return f"Recherche arrêtée{nom_virgule()}."
    m = _OUVRE.fullmatch(t)
    if m and _RANGS[m[1]] < len(rd.derniers):
        doc = rd.derniers[_RANGS[m[1]]]
        await asyncio.to_thread(_Effets().ouvrir, doc.chemin)
        return f"J'ouvre {doc.nom}."
    demande = rd.analyser(t)
    if demande is None:
        return None
    if actif:
        return f"Je cherche encore{nom_virgule()} : dites « arrête la recherche » pour l'interrompre."
    racines, probleme = await asyncio.to_thread(_racines, demande.lieu)
    if probleme:
        return probleme
    stop = threading.Event()
    _en_cours = (asyncio.get_running_loop().create_task(rd.executer(demande, racines, _Effets(), stop=stop)), stop)
    return f"Je cherche{nom_virgule()}."


builtins.resoudre_documents = resoudre_documents
