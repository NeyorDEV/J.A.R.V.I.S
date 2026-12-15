"""Atelier 3D : projets, versions, retour arrière, export."""
import pytest

from module.atelier_projets import Projets


@pytest.fixture
def p(tmp_path):
    return Projets(tmp_path / "atelier")


def _stl(tmp_path, nom="a.stl", octets=b"solid"):
    f = tmp_path / nom
    f.write_bytes(octets)
    return f


def test_creer_nom_unique(p):
    assert p.creer("Torx T7") == "torx-t7"
    assert p.creer("Torx T7") == "torx-t7-2"


def test_nom_avec_chemin_refuse(p):
    with pytest.raises(ValueError):
        p.creer("../../x")
    with pytest.raises(ValueError):
        p.versions("../x")


def test_enregistrer_numerote(p, tmp_path):
    nom = p.creer("cube")
    assert p.enregistrer(nom, "A = 1.0\n", _stl(tmp_path), {"volume": 1}) == 1
    assert p.enregistrer(nom, "A = 2.0\n", _stl(tmp_path), {"volume": 8}) == 2
    assert [v["n"] for v in p.versions(nom)] == [1, 2]
    code, stl = p.lire(nom)
    assert code == "A = 2.0\n" and stl.read_bytes() == b"solid"
    assert p.lire(nom, 1)[0] == "A = 1.0\n"


def test_revenir_cree_une_version_sans_rien_effacer(p, tmp_path):
    nom = p.creer("cube")
    p.enregistrer(nom, "A = 1.0\n", _stl(tmp_path), {"volume": 1})
    p.enregistrer(nom, "A = 2.0\n", _stl(tmp_path), {"volume": 8})
    assert p.revenir(nom, 1) == 3
    assert p.lire(nom)[0] == "A = 1.0\n"
    assert p.lire(nom, 2)[0] == "A = 2.0\n"


def test_revenir_version_inconnue(p):
    nom = p.creer("cube")
    with pytest.raises(ValueError):
        p.revenir(nom, 9)


def test_exporter_ne_ecrase_pas(p, tmp_path):
    nom = p.creer("cube")
    p.enregistrer(nom, "A = 1.0\n", _stl(tmp_path), {"volume": 1})
    dest = tmp_path / "docs"
    a = p.exporter(nom, 1, dest)
    b = p.exporter(nom, 1, dest)
    assert a != b and a.exists() and b.exists() and a.name == "cube-v1.stl"
