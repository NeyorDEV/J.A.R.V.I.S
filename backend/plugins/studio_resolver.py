"""studio_resolver.py — Studio de création (module/studio.py) : « studio : <demande> », « crée-moi un outil qui … », « modifie le projet X : … », « liste mes projets ».
Les demandes de site web restent à l'essaim (dev_swarm_resolver), « avec l'essaim » aussi. Refusé à l'invité.
"""
from core import parole
import asyncio
import builtins
import re
import unicodedata

from core.interlocuteur import nom_virgule
from module import studio


def _norm(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.lower().replace("’", "'")) if unicodedata.category(c) != "Mn")


_CANON = re.compile(r"^\s*studio(?:\s+([a-z0-9_-]+))?\s*:\s*(.+)$", re.I | re.S)   # phrase canonique (routeur d'intentions, action studio_task)
_CREE = re.compile(r"^\s*(?:cree|fais|developpe|code|programme|ecris)(?:\s*-?\s*moi)?\s+(?:un|une)\s+(?:outil|programme|script|appli|application|bot|logiciel|utilitaire)\b", re.I)
_MODIFIE = re.compile(r"^\s*modifie\s+le\s+projet\s+([a-z0-9 _-]+?)\s*:\s*(.+)$", re.I | re.S)
_LISTE = re.compile(r"^\s*(?:liste|montre|affiche)\s+(?:moi\s+)?(?:mes|les)\s+projets\b|^\s*quels sont mes projets\b")
_SITE_OU_ESSAIM = re.compile(r"\bsite\b|\bessaim\b|\bpage web\b")
_en_cours: set = set()


async def _executer(demande: str, projet=None):
    try:
        texte = await studio.lancer(demande, projet)
        if texte is None:
            texte = "Le studio a besoin de Gemini, qui n'est pas actif."
        parole.parler(texte)
    except Exception as e:  # noqa: BLE001
        print(f"[STUDIO] Erreur : {e}")


def _lancer_en_tache(demande: str, projet=None) -> str:
    from module import atelier
    if atelier.atelier_actif():
        return f"L'atelier 3D travaille encore{nom_virgule()} : dites « arrête l'atelier » d'abord."
    tache = asyncio.create_task(_executer(demande, projet))   # en arrière-plan : le verrou de traitement est libéré pour « arrête l'agent » et les confirmations
    _en_cours.add(tache)
    tache.add_done_callback(_en_cours.discard)
    return f"Très bien{nom_virgule()}, le studio s'en occupe."


def _liste_projets() -> str:
    from module.studio_projets import Projets
    projets = Projets(studio.racine_projets()).lister()
    if not projets:
        return f"Vous n'avez encore aucun projet{nom_virgule()}."
    noms = ", ".join(f"{p['nom']} ({p['versions']} version{'s' if p['versions'] > 1 else ''})" for p in projets[:10])
    return f"Vous avez {len(projets)} projet{'s' if len(projets) > 1 else ''}{nom_virgule()} : {noms}."


_MONTRE = re.compile(r"^\s*(?:montre|affiche|ouvre)(?:\s+moi)?\s+le\s+projet\s+([a-z0-9 _-]+?)\s*$")
_REVIENS = re.compile(r"^\s*reviens?\s+(?:a|en arriere a)\s+la\s+version\s+(precedente|d.?hier|[0-9a-f]{4,40}|\d{8}-\d{6}(?:-\d+)?)(?:\s+du\s+projet\s+([a-z0-9 _-]+?))?\s*$")
_ARRETE = re.compile(r"^\s*(?:arrete|stoppe|coupe)\s+(?:le|mon)\s+projet\b")
_COMPETENCE = re.compile(r"^\s*mets?\s+(?:ca|ce projet|le projet)\s+dans\s+mes\s+competences\b")
_SUPPRIME = re.compile(r"^\s*supprime\s+le\s+projet\s+([a-z0-9 _-]+?)\s*$")


def _projets():
    from module.studio_projets import Projets
    return Projets(studio.racine_projets())


def _resoudre_nom(P, nom):
    """Le projet nommé (slug), ou le dernier travaillé, ou le plus récemment modifié. None si aucun."""
    import os

    from module.studio_regles import slugifier
    if nom:
        n = slugifier(nom)
        return n if any(p["nom"] == n for p in P.lister()) else None
    if studio.dernier_projet and any(p["nom"] == studio.dernier_projet for p in P.lister()):
        return studio.dernier_projet
    noms = [p["nom"] for p in P.lister()]
    return max(noms, key=lambda x: os.path.getmtime(P.dossier(x))) if noms else None


def _choisir_version(P, nom, spec):
    """Id de version visé par « précédente » / « d'hier » / un identifiant ; None si introuvable."""
    import datetime
    v = P.versions(nom)
    if spec == "precedente":
        return (v[0] if P.modifie(nom) else v[1])["id"] if len(v) > (0 if P.modifie(nom) else 1) else None
    if spec.startswith("d") and "hier" in spec:
        aujourdhui = datetime.date.today().strftime("%Y%m%d")
        return next((x["id"] for x in v if x["date"][:10].replace("-", "") < aujourdhui), None)
    return spec if any(x["id"] == spec for x in v) else None


async def _revenir(spec: str, nom) -> str:
    from core.confirmation import demander_confirmation
    P = _projets()
    n = _resoudre_nom(P, nom)
    if n is None:
        return f"Je ne trouve pas ce projet{nom_virgule()}."
    if studio.studio_actif():
        return f"Le studio travaille encore, dites « arrête l'agent » d'abord{nom_virgule()}."
    cible = _choisir_version(P, n, spec)
    if cible is None:
        return f"Je ne trouve pas cette version du projet {n}{nom_virgule()}."
    if P.modifie(n) and not await demander_confirmation(None, f"Revenir à la version {cible} écrasera les changements non figés du projet {n}. Continuer ?", timeout=60.0):
        return f"Très bien{nom_virgule()}, je ne touche à rien."
    P.revenir(n, cible)
    return f"Le projet {n} est revenu à la version {cible}{nom_virgule()}."


async def _supprimer(nom: str) -> str:
    from core.confirmation import demander_confirmation
    P = _projets()
    n = _resoudre_nom(P, nom)
    if n is None:
        return f"Je ne trouve pas ce projet{nom_virgule()}."
    if studio.studio_actif():
        return f"Le studio travaille encore, dites « arrête l'agent » d'abord{nom_virgule()}."
    if not await demander_confirmation(None, f"Supprimer définitivement le projet {n} et tout son historique ? Il n'ira pas à la corbeille.", timeout=60.0):
        return f"Très bien{nom_virgule()}, je garde le projet {n}."
    P.supprimer(n)
    return f"Le projet {n} est supprimé{nom_virgule()}."


def _montrer(nom: str) -> str:
    P = _projets()
    n = _resoudre_nom(P, nom)
    if n is None:
        return f"Je ne trouve pas ce projet{nom_virgule()}."
    v = P.versions(n)
    dernier = f", dernière version : {v[0]['message']}" if v else ""
    modif = " Il a des changements non figés." if P.modifie(n) else ""
    return f"Le projet {n} a {len(v)} version{'s' if len(v) > 1 else ''}{dernier}.{modif}"


async def resoudre_studio(cmd: str):
    from core import module_catalogue
    t = _norm(cmd.strip())
    m = _MONTRE.match(t)
    if m:
        return _montrer(m.group(1))
    m = _REVIENS.match(t)
    if m:
        return await _revenir(m.group(1), m.group(2))
    if _ARRETE.match(t):
        if studio.arreter():
            return f"J'interromps le studio{nom_virgule()}."
        from module.studio_execution import ExecuteurDocker
        await asyncio.to_thread(ExecuteurDocker().arreter_tout)
        return f"Les projets lancés sont arrêtés{nom_virgule()}."
    if _COMPETENCE.match(t):
        P = _projets()
        n = _resoudre_nom(P, None)
        if n is None:
            return f"Je n'ai pas de projet à proposer{nom_virgule()}."
        module_catalogue.annoncer("SYSTÈME", "Applications")
        return _lancer_en_tache("Mets ce projet dans mes compétences JARVIS : appelle promouvoir_competence avec un nom court, une description et le script principal.", n)
    m = _SUPPRIME.match(t)
    if m:
        return await _supprimer(m.group(1))
    m = _CANON.match(t)
    if m:
        module_catalogue.annoncer("SYSTÈME", "Applications")
        return _lancer_en_tache(m.group(2).strip(), m.group(1))
    m = _MODIFIE.match(t)
    if m:
        module_catalogue.annoncer("SYSTÈME", "Applications")
        return _lancer_en_tache(m.group(2).strip(), m.group(1).strip())
    if _CREE.match(t) and not _SITE_OU_ESSAIM.search(t):
        module_catalogue.annoncer("SYSTÈME", "Applications")
        return _lancer_en_tache(cmd.strip())
    if _LISTE.match(t):
        return _liste_projets()
    return None


builtins.resoudre_studio = resoudre_studio
