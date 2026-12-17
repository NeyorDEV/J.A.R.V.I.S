"""Atelier 3D : reconnaissance des phrases, refus, branchement dans la chaîne des resolvers."""
import pytest

pytest.importorskip("pyatv")   # absent de la CI

import asyncio

import pytest

from core import traitement
from module import atelier
from plugins import atelier_resolver as res


def run(c):
    return asyncio.run(c)


@pytest.fixture(autouse=True)
def _propre(monkeypatch):
    monkeypatch.setattr(atelier, "projet_courant", None)
    monkeypatch.setattr(atelier, "_occupe", False)
    vus = []
    monkeypatch.setattr(res, "_lancer_en_tache", lambda demande, modif=None: vus.append((demande, modif)) or "ok lancé")
    monkeypatch.setattr(res, "_lancer_scan_en_tache", lambda: vus.append(("SCAN", None)) or "scan lancé")
    return vus


@pytest.mark.parametrize("phrase,demande", [
    ("modélise-moi un embout de tournevis torx 7", "un embout de tournevis torx 7"),
    ("jarvis modélise une turbine à 8 aubes", "une turbine à 8 aubes"),
    ("fais-moi un modèle 3D d'un support de téléphone", "un support de téléphone"),
])
def test_modelise_reconnu(_propre, phrase, demande):
    assert run(res.resoudre_atelier(phrase)) == "ok lancé"
    assert _propre == [(demande, None)]


@pytest.mark.parametrize("phrase", [
    "modélise la situation économique", "scanne le document", "fais-moi un café", "ouvre l'atelier de Paul",
    "reviens à la version précédente", "exporte en pdf", "modifie la pièce : plus fin",  # pas de pièce en cours
])
def test_phrases_etrangeres_rendent_none(phrase):
    assert run(res.resoudre_atelier(phrase)) is None


def test_modifier_la_piece_si_une_piece_est_en_cours(_propre, monkeypatch):
    monkeypatch.setattr(atelier, "projet_courant", "cube")
    assert run(res.resoudre_atelier("modifie la pièce : plus fin")) == "ok lancé"
    assert _propre == [("plus fin", "cube")]


def test_refuse_pendant_l_agent_pc(monkeypatch):
    from module import agent_pc
    monkeypatch.setattr(agent_pc, "agent_actif", lambda: True)
    assert "agent PC" in run(res.resoudre_atelier("modélise-moi un cube"))


def test_refuse_pendant_le_studio(monkeypatch):
    from module import studio
    monkeypatch.setattr(studio, "studio_actif", lambda: True)
    assert "studio" in run(res.resoudre_atelier("modélise-moi un cube"))


def test_un_seul_atelier_a_la_fois(_propre, monkeypatch):
    monkeypatch.setattr(atelier, "_occupe", True)
    assert "déjà" in run(res.resoudre_atelier("modélise-moi un cube"))
    assert _propre == []


def test_arreter_l_atelier_seulement_s_il_travaille(monkeypatch):
    assert run(res.resoudre_atelier("arrête l'atelier")) is None
    monkeypatch.setattr(atelier, "_occupe", True)
    monkeypatch.setattr(atelier, "arreter", lambda: True)
    assert "interromps" in run(res.resoudre_atelier("arrête l'atelier"))


def test_invite_refuse_et_ordre():
    assert "resoudre_atelier" in traitement._INTERDITS_INVITE
    o = traitement._ORDRE_RESOLVEURS
    assert o.index("resoudre_atelier") < o.index("resoudre_studio")


def test_catalogue_et_chargement():
    from core import chargement_plugins, module_catalogue
    assert "plugins.atelier_resolver" in chargement_plugins._PLUGINS
    assert module_catalogue.RESOLVEUR_VERS_CATEGORIE["resoudre_atelier"] == ("CRÉATION", "Projet")


def test_scanne_cet_objet(_propre):
    assert run(res.resoudre_atelier("scanne cet objet")) == "scan lancé"
    assert _propre == [("SCAN", None)]


def test_scan_refuse_pendant_l_agent_pc(_propre, monkeypatch):
    from module import agent_pc
    monkeypatch.setattr(agent_pc, "agent_actif", lambda: True)
    assert "agent PC" in run(res.resoudre_atelier("scanne cet objet")) and _propre == []


def test_phrase_canonique_du_routeur(_propre):
    assert run(res.resoudre_atelier("atelier : un support de téléphone incliné à 65 degrés")) == "ok lancé"
    assert _propre == [("un support de téléphone incliné à 65 degrés", None)]


def test_routeur_d_intentions_traduit_tache_atelier():
    from core import intent_dispatcher as d
    assert d._phrase_canonique("tache_atelier", {"demande": "un embout Torx T7"}) == "atelier : un embout Torx T7"
    assert d._phrase_canonique("tache_atelier", {"demande": " "}) is None
    assert any(f["name"] == "tache_atelier" for f in d._FUNCTION_DECLARATIONS)


def test_action_json_atelier_task_connue():
    from core import module_catalogue, traitement  # noqa: F401
    assert module_catalogue.ACTION_VERS_CATEGORIE["atelier_task"] == ("CRÉATION", "Projet")


# ── Commandes ajoutées : import, impression, dimensions, coupe, « fais comme » ──
@pytest.mark.parametrize("phrase,regle,nom", [
    ("importe le fichier support téléphone.stl", "_IMPORTE", "support telephone"), ("ouvre mon bracket stl", "_IMPORTE", "bracket"),
    ("est-ce que la pièce est imprimable", "_IMPRIMABLE", None), ("analyse l'impression de la pièce", "_IMPRIMABLE", None), ("la pièce est-elle imprimable", "_IMPRIMABLE", None),
    ("donne-moi les dimensions de la pièce", "_DIMENSIONS", None), ("mesure la pièce", "_DIMENSIONS", None),
    ("coupe la pièce", "_COUPE", None), ("coupe la pièce à 30 %", "_COUPE", None), ("enlève la coupe", "_SANS_COUPE", None),
    ("fais-moi comme le boîtier d'hier mais plus grand", "_COMME", "boitier"), ("fais comme le boîtier d'hier mais plus grand", "_COMME", "boitier"),
])
def test_nouvelles_phrases_reconnues(phrase, regle, nom):
    t = res._norm(phrase)
    m = getattr(res, regle).match(t)
    assert m, phrase
    if nom:
        assert m.group("nom") == nom


@pytest.mark.parametrize("phrase", ["coupe le son", "coupe la musique", "ouvre le fichier texte", "ouvre youtube", "importe mes contacts", "fais comme tu veux"])
def test_les_autres_commandes_ne_sont_pas_prises(phrase):
    t = res._norm(phrase)
    assert not any(getattr(res, r).match(t) for r in ("_IMPORTE", "_IMPRIMABLE", "_DIMENSIONS", "_COUPE", "_SANS_COUPE", "_COMME"))


@pytest.mark.parametrize("phrase", ["scanne cet objet en organique", "numérise cet objet en forme libre", "modélise-moi cet objet par photo", "modélise cet objet à partir d'une photo", "scanne cet objet avec une seule photo", "scanne cette figurine en une photo"])
def test_scan_organique_reconnu(phrase):
    assert res._SCAN_ORGA.match(res._norm(phrase))


def test_scan_organique_passe_avant_le_scan_normal(monkeypatch):
    vus = []
    monkeypatch.setattr(res, "_lancer_organique_en_tache", lambda: vus.append("orga") or "ok")
    monkeypatch.setattr(res, "_occupation", lambda: None)
    monkeypatch.setattr(res, "_annoncer", lambda: None)
    assert run(res.resoudre_atelier("scanne cet objet en organique")) == "ok" and vus == ["orga"]


def test_export_3mf_reconnu():
    for p in ("exporte la pièce en 3MF", "exporte en 3mf", "exporte-moi le modèle en 3mf"):
        assert res._EXPORTE_3MF.match(res._norm(p)), p
    assert not res._EXPORTE_3MF.match(res._norm("exporte la pièce"))
