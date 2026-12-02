"""Mémoire vivante, lot 4 : le graphe vu par le cortex et la voix (lecture, fiche parlée, oubli, correction, « pourquoi tu as dit ça »).

Aucun appel IA ici. Les identifiants de nœuds envoyés au HUD sont « e<id> » (id de la table entites).
"""

import re
import time
from datetime import datetime

from module.mv_base import Base, normaliser

_dernier_rappel: dict = {}   # dernier rappel injecté dans un prompt : {"question", "entites", "faits", "quand"}


def _date(t: float) -> str:
    return datetime.fromtimestamp(t).strftime("%d/%m/%Y")


def graphe(base: Base) -> dict:
    """Nœuds (une entité chacun, avec sa fiche) et liens (relations actives) au format du cortex."""
    nodes, links = [], []
    for eid, nom, type_, imp, usages, premier, dernier in base._tous("SELECT id, nom, type, importance, usages, premier, dernier FROM entites ORDER BY id"):
        faits = [{"id": f[0], "texte": f[1], "source": f[2], "date": _date(f[3]), "confirme": bool(f[4])} for f in base._tous(
            "SELECT f.id, f.texte, f.source, f.horodatage, f.confirme FROM faits f JOIN fait_entites fe ON fe.fait_id=f.id "
            "WHERE fe.entite_id=? AND f.etat='actif' ORDER BY f.horodatage DESC, f.id DESC", (eid,))]
        rels = [{"type": t, "autre": n, "sens": "sortante"} for t, n in base._tous(
            "SELECT r.type, e.nom FROM relations r JOIN entites e ON e.id=r.b WHERE r.a=? AND r.etat='actif'", (eid,))]
        rels += [{"type": t, "autre": n, "sens": "entrante"} for t, n in base._tous(
            "SELECT r.type, e.nom FROM relations r JOIN entites e ON e.id=r.a WHERE r.b=? AND r.etat='actif'", (eid,))]
        alias = [r[0] for r in base._tous("SELECT alias_norm FROM entite_alias WHERE entite_id=?", (eid,))]
        nodes.append({"id": f"e{eid}", "type": "entite", "nom": nom, "etype": type_, "importance": imp, "usages": usages, "dernier": dernier, "alias": alias,
                      "faits": faits, "relations": rels, "user": nom, "assistant": "", "timestamp": _date(premier)})
    for a, b, t in base._tous("SELECT a, b, type FROM relations WHERE etat='actif'"):
        links.append({"from": f"e{a}", "to": f"e{b}", "type": t})
    return {"nodes": nodes, "links": links}


def chercher(base: Base, texte: str):
    """Id de la première entité citée dans le texte (nom ou alias), ou None."""
    ids = base.trouver_entites(texte)
    return ids[0] if ids else None


def resume_parle(base: Base, texte: str):
    """Phrase dite pour « que sais-tu sur X » ; None si X est inconnu."""
    eid = chercher(base, texte)
    if eid is None:
        return None
    v = base.voisinage(eid, 6)
    e = v["entite"]
    morceaux = [f"{e['nom']}, {e['type']}."]
    morceaux += [f.rstrip(".") + "." for f in v["faits"]]
    deja = {normaliser(f) for f in v["faits"]}
    for type_, autre, sortante in v["relations"][:5]:
        phrase = f"{e['nom']} {type_} {autre}" if sortante else f"{autre} {type_} {e['nom']}"
        if normaliser(phrase) not in deja:
            morceaux.append(phrase + ".")
    if len(morceaux) == 1:
        morceaux.append("Je n'en sais rien d'autre pour l'instant.")
    return " ".join(morceaux)


def compter(base: Base, eid: int) -> dict:
    """Ce que « oublie tout sur X » effacerait."""
    return {"entites": 1 if base._un("SELECT 1 FROM entites WHERE id=?", (eid,)) else 0,
            "faits": base._un("SELECT COUNT(*) FROM fait_entites WHERE entite_id=?", (eid,))[0],
            "relations": base._un("SELECT COUNT(*) FROM relations WHERE a=? OR b=?", (eid, eid))[0]}


def _supprimer_documents_chroma(nom: str) -> int:
    """Efface les souvenirs vectoriels (Chroma) qui citent le nom en mots entiers."""
    try:
        import module.vector_memory as vm
        coll = vm._get_collection()
        if coll is None:
            return 0
        res = coll.get()
        cible = normaliser(nom)
        motif = re.compile(r"(?<!\w)" + re.escape(cible) + r"(?!\w)")
        ids = [i for i, d in zip(res.get("ids", []), res.get("documents", [])) if motif.search(normaliser(d or ""))]
        if ids:
            coll.delete(ids=ids)
        return len(ids)
    except Exception as e:  # noqa: BLE001
        print(f"[MÉMOIRE VIVANTE] Documents non effacés ({type(e).__name__})")
        return 0


def oublier_entite(base: Base, eid: int, supprimer_documents=None) -> dict:
    """Efface l'entité, ses alias, les faits et relations qui la citent, la file d'extraction qui la nomme et les souvenirs Chroma. Définitif."""
    ligne = base._un("SELECT nom, nom_norm FROM entites WHERE id=?", (eid,))
    if not ligne:
        return {"entites": 0, "faits": 0, "relations": 0, "documents": 0}
    nom, nom_norm = ligne
    c = compter(base, eid)
    alias = [r[0] for r in base._tous("SELECT alias_norm FROM entite_alias WHERE entite_id=?", (eid,))]
    with base._verrou:
        fids = [r[0] for r in base._c.execute("SELECT fait_id FROM fait_entites WHERE entite_id=?", (eid,)).fetchall()]
        for fid in fids:
            base._c.execute("DELETE FROM evenements WHERE fait_id=?", (fid,))
            base._c.execute("DELETE FROM fait_entites WHERE fait_id=?", (fid,))
            base._c.execute("DELETE FROM faits WHERE id=?", (fid,))
        base._c.execute("DELETE FROM relations WHERE a=? OR b=?", (eid, eid))
        base._c.execute("DELETE FROM entite_alias WHERE entite_id=?", (eid,))
        base._c.execute("DELETE FROM entites WHERE id=?", (eid,))
        motifs = [re.compile(r"(?<!\w)" + re.escape(n) + r"(?!\w)") for n in [nom_norm] + alias]
        for qid, texte in base._c.execute("SELECT id, texte FROM file_extraction").fetchall():
            if any(m.search(normaliser(texte)) for m in motifs):
                base._c.execute("DELETE FROM file_extraction WHERE id=?", (qid,))
        base._c.commit()
    docs = (supprimer_documents or _supprimer_documents_chroma)(nom)
    return {**c, "documents": docs}


def oublier_fait(base: Base, fait_id: int) -> bool:
    with base._verrou:
        base._c.execute("DELETE FROM evenements WHERE fait_id=?", (fait_id,))
        base._c.execute("DELETE FROM fait_entites WHERE fait_id=?", (fait_id,))
        n = base._c.execute("DELETE FROM faits WHERE id=?", (fait_id,)).rowcount
        base._c.commit()
    return n > 0


_PLUS = re.compile(r"^(.+?)\s+(?:n |ne )?(\w+)\s+plus\s+(?:(?:a|au|aux|chez|en|dans|sur|avec|de)\s+)?(.+)$")


def corriger(base: Base, texte: str):
    """« Anne n'habite plus à Lyon » : retire le lien et les faits qui disent le contraire. None si rien ne correspond."""
    t = normaliser(re.sub(r"[’'`]", " ", texte))
    m = _PLUS.match(t)
    if not m:
        return None
    x, y = chercher(base, m.group(1)), chercher(base, m.group(3))
    if x is None or y is None or x == y:
        return None
    racine = m.group(2)[:5]
    changes = 0
    with base._verrou:
        for rid, type_ in base._c.execute("SELECT id, type FROM relations WHERE etat='actif' AND ((a=? AND b=?) OR (a=? AND b=?))", (x, y, y, x)).fetchall():
            if racine in normaliser(type_):
                base._c.execute("UPDATE relations SET etat='remplace' WHERE id=?", (rid,))
                changes += 1
        for fid, ftexte in base._c.execute(
                "SELECT f.id, f.texte FROM faits f WHERE f.etat='actif' AND EXISTS (SELECT 1 FROM fait_entites WHERE fait_id=f.id AND entite_id=?) "
                "AND EXISTS (SELECT 1 FROM fait_entites WHERE fait_id=f.id AND entite_id=?)", (x, y)).fetchall():
            if racine in normaliser(ftexte):
                base._c.execute("UPDATE faits SET etat='remplace' WHERE id=?", (fid,))
                changes += 1
        base._c.commit()
    if not changes:
        return None
    nx, ny = base._un("SELECT nom FROM entites WHERE id=?", (x,))[0], base._un("SELECT nom FROM entites WHERE id=?", (y,))[0]
    return f"C'est corrigé : j'oublie le lien entre {nx} et {ny}."


def noter_rappel(question: str, entite_ids, faits_textes) -> None:
    """Appelé par mv_rappel.composer : garde de quoi répondre à « pourquoi tu as dit ça »."""
    _dernier_rappel.clear()
    _dernier_rappel.update({"question": question, "entites": list(entite_ids), "faits": list(faits_textes), "quand": time.time()})


def pourquoi(base: Base):
    """Souvenirs utilisés pour la dernière réponse : {"question", "entites", "faits": [{id, texte, source, date}]} ; None si aucun."""
    if not _dernier_rappel:
        return None
    faits = []
    for texte in _dernier_rappel["faits"]:
        r = base._un("SELECT id, texte, source, horodatage FROM faits WHERE texte=? ORDER BY id LIMIT 1", (texte,))
        faits.append({"id": r[0], "texte": r[1], "source": r[2], "date": _date(r[3])} if r else {"id": None, "texte": texte, "source": "?", "date": ""})
    return {"question": _dernier_rappel["question"], "entites": _dernier_rappel["entites"], "faits": faits}
