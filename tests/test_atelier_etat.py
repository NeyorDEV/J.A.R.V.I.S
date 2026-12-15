"""Atelier 3D : message HUD atelier_etat et messages venus du HUD (réglage, version, export)."""
import asyncio
import base64

import pytest

from module import atelier, atelier_ws
from module.atelier_projets import Projets
from tests.atelier_faux import FauxEffets, bloc, pret


@pytest.fixture
def projets(tmp_path):
    p = Projets(tmp_path / "atelier")
    asyncio.run(atelier.modeliser("un cube", FauxEffets([pret("cube"), bloc()]), p))
    return p


def test_etat_contient_cotes_versions_et_stl(projets):
    e = atelier.etat_atelier("cube", projets)
    assert e["projet"] == "cube" and e["version"] == 1 and e["actif"] is False
    assert e["cotes"]["SIDE"]["valeur"] == 10.0
    assert 0 < e["cotes"]["SIDE"]["min"] < 10.0 < e["cotes"]["SIDE"]["max"] <= 500
    assert base64.b64decode(e["stl_b64"]) == b"solid"
    assert [v["n"] for v in e["versions"]] == [1]


def test_etat_stl_trop_gros_non_envoye(projets, monkeypatch):
    monkeypatch.setattr(atelier, "STL_MAX_OCTETS", 2)
    e = atelier.etat_atelier("cube", projets)
    assert e["stl_b64"] == "" and e["trop_gros"] is True


def test_lancer_diffuse_l_etat_final(projets, tmp_path):
    f = FauxEffets([pret("autre"), bloc()])
    r = asyncio.run(atelier.lancer("un autre", f, projets))
    assert r["ok"] and f.etats[-1]["projet"] == "autre" and f.etats[-1]["stl_b64"]


def test_regler_via_hud_diffuse_une_nouvelle_version(projets):
    f = FauxEffets([])
    asyncio.run(atelier_ws.gerer({"type": "atelier_regler", "projet": "cube", "valeurs": {"SIDE": 20}}, f, projets))
    assert f.etats[-1]["version"] == 2 and f.etats[-1]["cotes"]["SIDE"]["valeur"] == 20.0


def test_regler_valeur_absurde_ne_change_rien(projets):
    f = FauxEffets([])
    asyncio.run(atelier_ws.gerer({"type": "atelier_regler", "projet": "cube", "valeurs": {"SIDE": 99999}}, f, projets))
    assert [v["n"] for v in projets.versions("cube")] == [1] and f.dit  # l'utilisateur est prévenu


def test_regler_valeurs_mal_formees(projets):
    f = FauxEffets([])
    for valeurs in ("x", {"SIDE": "abc"}, {"SIDE": None}, None):
        asyncio.run(atelier_ws.gerer({"type": "atelier_regler", "projet": "cube", "valeurs": valeurs}, f, projets))
    assert [v["n"] for v in projets.versions("cube")] == [1]


def test_version_revient_sans_rien_effacer(projets):
    f = FauxEffets([])
    asyncio.run(atelier_ws.gerer({"type": "atelier_regler", "projet": "cube", "valeurs": {"SIDE": 20}}, f, projets))
    asyncio.run(atelier_ws.gerer({"type": "atelier_version", "projet": "cube", "n": 1}, f, projets))
    assert f.etats[-1]["version"] == 3 and f.etats[-1]["cotes"]["SIDE"]["valeur"] == 10.0


def test_projet_inconnu_ou_nom_pirate(projets):
    f = FauxEffets([])
    for nom in ("../x", "inconnu", 5):
        asyncio.run(atelier_ws.gerer({"type": "atelier_version", "projet": nom, "n": 1}, f, projets))
    assert f.etats == []


def test_export_dans_le_dossier_donne(projets, tmp_path):
    f = FauxEffets([])
    asyncio.run(atelier_ws.gerer({"type": "atelier_export", "projet": "cube"}, f, projets, dossier_export=tmp_path / "docs"))
    assert (tmp_path / "docs" / "cube-v1.stl").exists() and f.dit
