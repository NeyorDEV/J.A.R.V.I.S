"""Mémoire vivante, lot 3 : vie du graphe.

Fusion des doublons, oubli progressif (les vieux faits peu utilisés passent en archive, jamais supprimés), contradictions (une adresse qui change
remplace l'ancienne) et passage de nuit. Seule la commande « oublie » (lot 4) supprime vraiment.
"""

import math
import time
from datetime import datetime
from difflib import SequenceMatcher

from module.mv_base import MAX_TENTATIVES, Base, normaliser

JOUR = 86400.0
SEUIL_ARCHIVE = 0.15      # score d'un fait sous lequel il passe en archive
DEMI_VIE_FAIT_J = 90      # un fait non revu, de entité non citée, perd la moitié de son poids tous les 90 jours
DEMI_VIE_ENTITE_J = 180
SEUIL_ANNONCE = 0.5       # importance minimale d'une entité pour que JARVIS signale un changement la concernant
GARDER_ABANDONNES_J = 7

# relations qui ne peuvent avoir qu'une seule valeur à la fois : la nouvelle remplace l'ancienne
EXCLUSIVES = {normaliser(x) for x in (
    "habite à", "habite en", "habite dans", "vit à", "vit en", "réside à", "travaille chez", "travaille pour", "est marié à", "est marié avec", "est en couple avec")}


# ── doublons ──

def _a_fusionner(e1, e2, prenoms_uniques) -> tuple | None:
    """(à garder, à absorber) si les deux entités (id, nom_norm, type, usages) sont le même objet, sinon None."""
    if e1[2] != e2[2]:
        return None
    t1, t2 = e1[1].split(), e2[1].split()
    court, long_ = (e1, e2) if len(t1) <= len(t2) else (e2, e1)
    if e1[2] == "personne" and len(court[1].split()) == 1 and len(long_[1].split()) >= 2 and long_[1].split()[0] == court[1] and prenoms_uniques.get(court[1], 0) == 1:
        return long_, court   # « Clara » et « Clara Martin » (un seul Clara complet connu)
    if min(len(e1[1]), len(e2[1])) >= 6 and SequenceMatcher(None, e1[1], e2[1]).ratio() >= 0.92:
        return (e1, e2) if (e1[3], -e1[0]) >= (e2[3], -e2[0]) else (e2, e1)   # faute de frappe : on garde le plus utilisé
    return None


def fusionner_doublons(base: Base) -> int:
    n = 0
    while True:
        ents = base._tous("SELECT id, nom_norm, type, usages FROM entites ORDER BY id")
        prenoms = {}
        for e in ents:
            if e[2] == "personne" and len(e[1].split()) >= 2:
                prenoms[e[1].split()[0]] = prenoms.get(e[1].split()[0], 0) + 1
        trouve = None
        for i, e1 in enumerate(ents):
            for e2 in ents[i + 1:]:
                trouve = _a_fusionner(e1, e2, prenoms)
                if trouve:
                    break
            if trouve:
                break
        if not trouve:
            return n
        base.fusionner(trouve[0][0], trouve[1][0])
        n += 1


# ── oubli progressif et importance ──

def estomper(base: Base, maintenant: float | None = None) -> int:
    """Recalcule l'importance des entités et archive les faits trop anciens et peu utilisés (sauf ceux confirmés). Renvoie le nombre de faits archivés."""
    maintenant = time.time() if maintenant is None else maintenant
    for eid, usages, dernier in base._tous("SELECT id, usages, dernier FROM entites"):
        nb = base._un("SELECT COUNT(*) FROM fait_entites fe JOIN faits f ON f.id=fe.fait_id WHERE fe.entite_id=? AND f.etat='actif'", (eid,))[0]
        brut = 0.15 + 0.5 * min(1.0, math.log1p(usages) / math.log1p(20)) + 0.2 * min(nb, 5) / 5
        recence = 0.5 ** (max(0.0, maintenant - dernier) / JOUR / DEMI_VIE_ENTITE_J)
        base._ecrire("UPDATE entites SET importance=? WHERE id=?", (round(max(0.0, min(1.0, brut * (0.3 + 0.7 * recence))), 3), eid))
    archives = 0
    for fid, confiance, horo, usages in base._tous("SELECT id, confiance, horodatage, usages FROM faits WHERE etat='actif' AND confirme=0"):
        dernier_usage = base._un("SELECT MAX(e.dernier) FROM entites e JOIN fait_entites fe ON fe.entite_id=e.id WHERE fe.fait_id=?", (fid,))[0] or 0
        age_j = max(0.0, maintenant - max(horo, dernier_usage)) / JOUR
        if confiance * 0.5 ** (age_j / DEMI_VIE_FAIT_J) * min(2.0, 1 + 0.2 * (usages - 1)) < SEUIL_ARCHIVE:
            base._ecrire("UPDATE faits SET etat='archive' WHERE id=?", (fid,))
            archives += 1
    return archives


def confirmer_les_repetes(base: Base, fois: int = 3) -> int:
    """Un fait revu `fois` fois est une certitude : il ne s'estompe plus. C'est ainsi que JARVIS retient seul, sans validation."""
    sources = "source IN ('conversation', 'fait')"   # un agenda ou un mail rejoué, ou un élément de file repris après un plantage, n'est pas l'utilisateur qui se répète
    n = base._un(f"SELECT COUNT(*) FROM faits WHERE etat='actif' AND confirme=0 AND usages>=? AND {sources}", (fois,))[0]
    if n:
        base._ecrire(f"UPDATE faits SET confirme=1 WHERE etat='actif' AND confirme=0 AND usages>=? AND {sources}", (fois,))
    return n


def archiver_le_bruit(base: Base) -> int:
    """Passe à l'archive (jamais supprimé) les faits automatiques qui ne sont pas durables : même filtre qu'à l'extraction, appliqué aux anciens faits. Les faits confirmés et ceux du profil restent."""
    from module.mv_extraction import fait_durable
    n = 0
    for fid, texte, source in base._tous("SELECT id, texte, source FROM faits WHERE etat='actif' AND confirme=0 AND source NOT IN ('profil', 'fait')"):
        if not fait_durable(texte, source):
            base._ecrire("UPDATE faits SET etat='archive' WHERE id=?", (fid,))
            n += 1
    return n


def nettoyer_vides(base: Base, maintenant: float | None = None, jours: float = 3) -> int:
    """Supprime les entités sans aucun fait actif ni relation, créées il y a plus de `jours` jours : boules isolées sans information."""
    maintenant = time.time() if maintenant is None else maintenant
    vides = base._tous("SELECT id FROM entites WHERE premier<? AND id NOT IN (SELECT fe.entite_id FROM fait_entites fe JOIN faits f ON f.id=fe.fait_id WHERE f.etat='actif') "
                       "AND id NOT IN (SELECT a FROM relations WHERE etat='actif') AND id NOT IN (SELECT b FROM relations WHERE etat='actif')", (maintenant - jours * JOUR,))
    for (eid,) in vides:
        base._ecrire("DELETE FROM entite_alias WHERE entite_id=?", (eid,))
        base._ecrire("DELETE FROM fait_entites WHERE entite_id=?", (eid,))
        base._ecrire("DELETE FROM entites WHERE id=?", (eid,))
    return len(vides)


# ── contradictions ──

def appliquer_contradiction(base: Base, a: int, type_: str, b: int) -> str | None:
    """Pour une relation exclusive (« habite à »), l'ancienne valeur et les faits qui la disent passent `remplace`. Renvoie la phrase de changement, ou None."""
    if normaliser(type_) not in EXCLUSIVES:
        return None
    anciens = base._tous("SELECT r.id, r.b, e.nom FROM relations r JOIN entites e ON e.id=r.b WHERE r.a=? AND r.type=? AND r.b<>? AND r.etat='actif'", (a, type_, b))
    if not anciens:
        return None
    nom_a = base._un("SELECT nom FROM entites WHERE id=?", (a,))[0]
    nom_b = base._un("SELECT nom FROM entites WHERE id=?", (b,))[0]
    messages = []
    for rid, ancien_b, nom_ancien in anciens:
        base._ecrire("UPDATE relations SET etat='remplace' WHERE id=?", (rid,))
        for (fid,) in base._tous("SELECT f.id FROM faits f JOIN fait_entites x ON x.fait_id=f.id AND x.entite_id=? JOIN fait_entites y ON y.fait_id=f.id AND y.entite_id=? WHERE f.etat='actif'", (a, ancien_b)):
            base._ecrire("UPDATE faits SET etat='remplace' WHERE id=?", (fid,))
        messages.append(f"{nom_a} {type_} maintenant {nom_b} (avant : {nom_ancien})")
    a_signaler = base.meta("a_signaler") or []
    a_signaler += [{"sujet": nom_a, "entite_id": a, "texte": m} for m in messages]
    base.definir_meta("a_signaler", a_signaler[-50:])
    return messages[0]


def signaler(base: Base, envoyer) -> int:
    """Carte du HUD pour chaque changement qui concerne une entité importante ; la liste est vidée dans tous les cas. Renvoie le nombre de cartes."""
    en_attente = base.meta("a_signaler") or []
    if not en_attente:
        return 0
    base.definir_meta("a_signaler", [])
    n = 0
    for p in en_attente:
        r = base._un("SELECT importance FROM entites WHERE id=?", (p["entite_id"],))
        if r and r[0] >= SEUIL_ANNONCE:
            envoyer({"action": "ctx_card", "title": "Mémoire vivante", "text": "J'ai mis à jour : " + p["texte"], "type": "info", "icon": "◈", "duration": 12000})
            n += 1
    return n


# ── file et passage de nuit ──

def purger_file(base: Base, maintenant: float | None = None, jours: int = GARDER_ABANDONNES_J) -> int:
    """Supprime de la file les éléments abandonnés (échecs répétés) depuis plus de `jours` jours."""
    maintenant = time.time() if maintenant is None else maintenant
    return base.purger_abandonnes(maintenant - jours * JOUR, MAX_TENTATIVES)


def consolider(base: Base, maintenant: datetime | None = None):
    """Passage quotidien : doublons, oubli progressif, purge de la file. Une seule fois par jour ; renvoie le bilan, ou None (déjà fait ce jour, ou erreur)."""
    maintenant = maintenant or datetime.now()
    jour = maintenant.date().isoformat()
    try:
        if base.meta("consolide_le") == jour:
            return None
        bilan = {"doublons": fusionner_doublons(base), "bruit": archiver_le_bruit(base), "confirmes": confirmer_les_repetes(base), "archives": estomper(base, maintenant.timestamp()),
                 "vides": nettoyer_vides(base, maintenant.timestamp()), "purges": purger_file(base, maintenant.timestamp())}
        base.definir_meta("consolide_le", jour)
        return bilan
    except Exception as e:  # noqa: BLE001
        print(f"[MÉMOIRE VIVANTE] Consolidation ignorée ({type(e).__name__})")
        return None
