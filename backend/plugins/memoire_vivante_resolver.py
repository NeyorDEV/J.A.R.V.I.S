"""memoire_vivante_resolver.py — mémoire vivante : « arrête d'apprendre depuis mes mails », « reprends l'apprentissage des mails », « sur quoi tu apprends » (module/mv_sources.py, lot 2) ;
« que sais-tu sur X », « oublie tout sur X » (confirmation voix + HUD), « pourquoi tu as dit ça », « corrige : X n'habite plus à Y », « montre-moi la mémoire » (module/mv_graphe.py, lot 4). Refusé à l'invité.
"""
import asyncio
import builtins
import re
import unicodedata

from core.audit_log import consigner
from core.confirmation import demander_confirmation
from core.interlocuteur import nom_virgule
from module import mv_graphe, mv_sources

_SAVOIR = re.compile(r"\b(?:que sais tu|ce que tu sais|que sais je)\s+(?:sur|de|d|a propos de|au sujet de)\s+(.+)$")
_OUBLIER = re.compile(r"\b(?:oublie|efface|supprime)\s+tout\s+(?:ce que tu sais\s+)?(?:sur|de|d|a propos de)\s+(.+)$")
_POURQUOI = re.compile(r"\bpourquoi\s+(?:tu\s+)?(?:m\s+as\s+|as\s+|me\s+)?(?:dit|dis|repondu|reponds)\s+(?:ca|cela)\b|\bd ou (?:tu tiens|tiens tu|tu sais|sais tu)\s+(?:ca|cela)\b|\bsur quoi (?:tu te bases|te bases tu)\b")
_CORRIGE = re.compile(r"\bcorrige[\s:]+(?:que\s+)?(.+)$")
_MONTRER = re.compile(r"\b(?:montre|affiche|ouvre)(?: moi)?\s+(?:la |ma |ta |tes )?(?:memoire vivante|memoire|graphe de memoire)\b")


def _base():
    import module.vector_memory as vm
    return vm._base_vivante


def _annoncer(categorie: str, sous: str) -> None:
    """Le cylindre se place sur la bonne catégorie (sinon la phrase retombe sur « question libre »)."""
    try:
        from core import module_catalogue
        module_catalogue.annoncer(categorie, sous)
    except Exception as _exc_silencieuse:  # noqa: BLE001
        from core.trace_erreurs import noter
        noter("plugins/memoire_vivante_resolver.py:31", _exc_silencieuse)


def _diffuser(msg: dict) -> None:
    try:
        from core.web_bridge import diffuser_web_sync
        diffuser_web_sync(msg)
    except Exception as _exc_silencieuse:  # noqa: BLE001
        from core.trace_erreurs import noter
        noter("plugins/memoire_vivante_resolver.py:39", _exc_silencieuse)

# mot de la phrase -> source (une phrase peut en citer plusieurs)
_MOTS = [
    ("mails", r"\b(?:mails?|courriels?|messagerie|e-?mails?)\b"),
    ("agenda", r"\b(?:agenda|calendrier|rendez-vous)\b"),
    ("colis", r"\b(?:colis|factures?)\b"),
    ("reunion", r"\breunions?\b"),
    ("ecran", r"\becran\b"),
    ("journal", r"\bjournal\b"),
    ("habitudes", r"\bhabitudes?\b"),
    ("agent_web", r"\bagent web\b|\brecherches? web\b"),
    ("agent_pc", r"\bagent pc\b"),
    ("studio", r"\bstudio\b"),
    ("conversation", r"\b(?:conversations?|discussions?|echanges?)\b"),
]
_ARRET = re.compile(r"\b(?:arrete\w*|cesse\w*)\s+d apprendre|\bn apprends plus\b|\bne retiens plus\b|\b(?:desactive|coupe)\s+l apprentissage")
_REPRISE = re.compile(r"\b(?:reprends|recommence\w*|reactive|active)\s+l apprentissage|\bapprends\s+(?:de nouveau|a nouveau|encore)\b|\breprends d apprendre\b")
_ETAT = re.compile(r"\b(?:que|qu est ce que|sur quoi|de quoi)\s+(?:tu\s+)?apprend\w*|\bquelles?\s+sources?\s+d apprentissage\b|\bce que tu apprends\b")


def _norm(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[’'`]", " ", t.replace("-", " ").replace(" - ", " "))).strip()


def analyser(cmd: str):
    """('etat',), ('regler', [sources], actif), ('savoir', X), ('oublier', X), ('pourquoi',), ('corriger', phrase), ('montrer',) ou None."""
    t = _norm(cmd)
    for cle, motif in (("oublier", _OUBLIER), ("savoir", _SAVOIR), ("corriger", _CORRIGE)):
        m = motif.search(t)
        if m:
            return (cle, m.group(1).strip())
    if _POURQUOI.search(t):
        return ("pourquoi",)
    if _MONTRER.search(t):
        return ("montrer",)
    # le tiret de « rendez-vous » et « e-mail » a été remplacé par une espace : on retrouve les mots composés
    t_mots = t.replace("rendez vous", "rendez-vous").replace("e mail", "email")
    if _ETAT.search(t):
        return ("etat",)
    actif = bool(_REPRISE.search(t))
    if not actif and not _ARRET.search(t):
        return None
    trouvees = [s for s, motif in _MOTS if re.search(motif, t_mots)]
    return ("regler", trouvees or list(mv_sources.SOURCES), actif)


async def resoudre_memoire_vivante(cmd: str):
    a = analyser(cmd)
    if a is None:
        return None
    if a[0] in ("etat", "regler"):
        _annoncer("MÉMOIRE", "Souvenirs")
        return _sources(a)
    if a[0] == "montrer":
        _annoncer("JEUX ET 3D", "Cortex")
        _diffuser({"action": "open_cortex"})
        return f"Voici ma mémoire vivante{nom_virgule()}. Cliquez sur une boule pour voir sa fiche."
    base = _base()
    if base is None:
        return None
    if a[0] == "pourquoi":
        _annoncer("MÉMOIRE", "Souvenirs")
        w = mv_graphe.pourquoi(base)
        if not w or not w["faits"]:
            return "Je n'ai utilisé aucun souvenir de ma mémoire pour ma dernière réponse."
        _diffuser({"action": "cortex_pourquoi", "question": w["question"], "entites": [f"e{i}" for i in w["entites"]], "faits": w["faits"]})
        liste = " ; ".join(f["texte"].rstrip(".") for f in w["faits"][:3])
        return f"Je me suis appuyé sur {len(w['faits'])} souvenir{'s' if len(w['faits']) > 1 else ''} : {liste}."
    if a[0] == "corriger":
        _annoncer("MÉMOIRE", "Souvenirs")
        msg =await asyncio.to_thread(mv_graphe.corriger, base, a[1])
        if msg:
            _diffuser({"action": "cortex_refresh"})
            return msg
        from module import mv_extraction
        if mv_extraction.travailleur is None:
            return None
        mv_extraction.travailleur.enfiler(f"Correction de l'utilisateur : {a[1]}", "conversation")
        return f"Je note votre correction{nom_virgule()} et je la range dans ma mémoire."
    eid = mv_graphe.chercher(base, a[1], avec_locuteur=(a[0] == "savoir"))   # « oublie tout sur moi » n'efface jamais la personne qui parle par raccourci
    if eid is None:
        return None   # inconnu de la mémoire vivante : « que sais-tu sur la météo » reste une question pour le LLM
    nom = base._un("SELECT nom FROM entites WHERE id=?", (eid,))[0]
    if a[0] == "savoir":
        _annoncer("MÉMOIRE", "Souvenirs")
        mv_graphe.noter_rappel(cmd, [eid], base.voisinage(eid, 6)["faits"])   # « pourquoi tu as dit ça » juste après explique cette réponse
        return mv_graphe.resume_parle(base, nom, moi=bool(mv_graphe._PREMIERE_PERSONNE.search(a[1])))
    _annoncer("MÉMOIRE", "Oublier")
    return await oublier_confirme(base, eid)


async def oublier_confirme(base, eid: int, websocket=None) -> str:
    """« Oublie tout sur X » (voix ou bouton du cortex) : confirmation voix + HUD, effacement définitif, ligne sans contenu au journal."""
    nom = base._un("SELECT nom FROM entites WHERE id=?", (eid,))[0]
    c = mv_graphe.compter(base, eid)
    if not await demander_confirmation(websocket, f"Effacer tout ce que je sais sur {nom} ?", details=[{"t": nom, "d": f"{c['faits']} fait(s), {c['relations']} relation(s), souvenirs liés"}]):
        return f"D'accord{nom_virgule()}, je n'efface rien."
    r = await asyncio.to_thread(mv_graphe.oublier_entite, base, eid)
    consigner("memoire_oubli", faits=r["faits"], relations=r["relations"], documents=r["documents"])
    _diffuser({"action": "cortex_update", "deleted_id": f"e{eid}"})
    return f"C'est fait{nom_virgule()}, j'ai tout oublié sur {nom}."


def _sources(a):
    if a[0] == "etat":
        actives = mv_sources.actives()
        lignes = [f"{libelle.lower() if i else libelle} : {'oui' if actives[s] else 'coupé'}" for i, (s, libelle) in enumerate(mv_sources.SOURCES.items())]
        return f"Voici ce que j'apprends{nom_virgule()}. " + " ; ".join(lignes) + ". Dites « arrête d'apprendre depuis les mails » pour couper une source."
    _, sources, actif = a
    for s in sources:
        mv_sources.regler(s, actif)
    noms = ", ".join(mv_sources.SOURCES[s].lower() for s in sources)
    return (f"C'est noté{nom_virgule()}, j'apprends de nouveau : {noms}." if actif
            else f"C'est noté{nom_virgule()}, j'arrête d'apprendre de : {noms}. Ce que je sais déjà reste en mémoire.")


builtins.resoudre_memoire_vivante = resoudre_memoire_vivante
