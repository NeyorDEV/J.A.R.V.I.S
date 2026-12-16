"""agent_pc_resolver.py — lance l'agent PC (module/agent_pc.py) : phrase canonique « agent pc : <tâche> » (routeur d'intentions, action JSON `pc_agent_task`,
« lance l'autopilote … »). « arrête l'agent » et « où en est l'agent » sont gérés par agent_web_resolver (ils couvrent les deux agents). Refusé à l'invité.
"""
from core import parole
import asyncio
import builtins
import re
import sys

from core.interlocuteur import nom_virgule
from module import agent_pc
from module.agent_pc_script import annuler, dernier_lot_a
from module.ecran_contexte import norm

_TACHE = re.compile(r"^\s*agent pc\s*:\s*(.+)$", re.I | re.S)
_en_cours: set = set()
# « dans le fichier budget ajoute… », « modifie mon excel… », « ouvre le word lettre et corrige… » (texte sans accents)
_FICHIER = r"(?:le |mon |ce )(?:fichier|document|word|excel|classeur|tableur|pdf)"
_VERBES = r"(?:ajoute|remplace|modifie|supprime|change|corrige|mets|complete|retire|ecris|renomme|trie|calcule)"
_MODIF = re.compile(rf"^(?:jarvis[, ]+)?(?:dans {_FICHIER}\b.+?\b{_VERBES}\b|(?:modifie|corrige|complete) {_FICHIER}\b|ouvre {_FICHIER}\b.+? et {_VERBES}\b)")
_ANNULE = re.compile(r"(?:jarvis[, ]+)?annule la derniere modification")
# « non, fais-le autrement », « refais-le en bleu », « reprends la tâche : … » : seulement dans les 15 minutes après une tâche de l'agent PC
_REPRISE = re.compile(r"(?:jarvis[, ]+)?(?:non[, ]+)?(?:(?:reprends|continue) (?:la|ta) (?:derniere )?tache|(?:re)?fais[- ]le autrement|refais[- ]le)\b[ ,:]*(.*)")


async def _executer(tache: str, origine: str = ""):
    try:
        texte = await agent_pc.lancer(tache, **({"origine": origine} if origine else {}))
        if texte is None:   # Gemini inactif : l'agent ne peut pas démarrer
            texte = f"L'agent PC a besoin de Gemini, qui est désactivé ou sans clé{nom_virgule()}."
        if texte:
            parole.parler(texte)
    except Exception as e:  # noqa: BLE001
        print(f"[AGENT PC] Erreur : {e}")


_AJOUT = re.compile(r"^(?:jarvis[\s,]+)?(?:ajoute|ajoutes) (?:à|a) (?:la|ta) t[âa]che\s*[:,]?\s*(.+)$", re.IGNORECASE)
_CONCLURE = re.compile(r"^(?:jarvis[\s,]+)?(?:conclus|termine|finis)(?: ta t[âa]che)? maintenant[\s.!?]*$", re.IGNORECASE)


async def resoudre_agent_pc(cmd: str):
    if (a := _AJOUT.match(cmd.strip())) and agent_pc.ajouter(a[1]):
        return f"C'est ajouté à la tâche{nom_virgule()}."
    if _CONCLURE.match(cmd.strip()) and agent_pc.conclure():
        return "Je conclus avec ce que j'ai."
    t = norm(cmd).strip(" .!?")
    if _ANNULE.fullmatch(t):
        dev = sys.modules.get("plugins.developer_resolver")
        if dev and dev.derniere_modification() > dernier_lot_a():
            return None   # le code de JARVIS a changé après : c'est au mode développeur d'annuler
        return await asyncio.to_thread(annuler)
    m = _TACHE.match(cmd)
    r = _REPRISE.fullmatch(t)
    reprise = agent_pc.reprise(r.group(1).strip()) if r and not m else None
    if r and not m and not reprise and ("tache" in t or "autrement" in t):   # « refais-le » seul reste libre pour les autres resolvers
        return f"Je n'ai pas de tâche récente de l'agent PC à reprendre{nom_virgule()}."
    if not m and not reprise and not _MODIF.match(t):
        return None
    from module import atelier
    if atelier.atelier_actif():
        return f"L'atelier 3D travaille encore{nom_virgule()} : dites « arrête l'atelier » d'abord."
    demande = m.group(1).strip() if m else reprise[0] if reprise else cmd.strip()
    from core import module_catalogue
    module_catalogue.annoncer("SYSTÈME", "Applications")
    tache = asyncio.create_task(_executer(demande, reprise[1]) if reprise else _executer(demande))   # en arrière-plan : le verrou de traitement est libéré pour « arrête l'agent » et pour la confirmation
    _en_cours.add(tache)
    tache.add_done_callback(_en_cours.discard)
    return f"Très bien{nom_virgule()}, je m'en occupe."


builtins.resoudre_agent_pc = resoudre_agent_pc
