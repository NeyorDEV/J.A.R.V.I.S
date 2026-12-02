import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from module import studio_regles as r  # noqa: E402


def test_chemin_relatif_ok(tmp_path):
    assert r.chemin_dans_projet(str(tmp_path), "src/a.py") == os.path.realpath(str(tmp_path / "src" / "a.py"))


@pytest.mark.parametrize("c", ["../x", "a/../../x", "C:\\Windows", "/etc/passwd", "\\x", "", "D:x"])
def test_chemin_sort_du_projet_refuse(tmp_path, c):
    with pytest.raises(ValueError):
        r.chemin_dans_projet(str(tmp_path), c)


def test_lien_symbolique_vers_dehors_refuse(tmp_path):
    dehors = tmp_path / "dehors"
    dehors.mkdir()
    proj = tmp_path / "p"
    proj.mkdir()
    try:
        os.symlink(str(dehors), str(proj / "lien"), target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink non permis")
    with pytest.raises(ValueError):
        r.chemin_dans_projet(str(proj), "lien/x.txt")


def test_nom_projet_slug():
    for mauvais in ("../x", "", "a/b", "Mon Outil", "a" * 41):
        with pytest.raises(ValueError):
            r.nom_projet_valide(mauvais)
    assert r.nom_projet_valide("outil-1") == "outil-1"
    assert r.slugifier("Mon Outil é") == "mon-outil-e"
    assert r.slugifier("../../x") == "x"
    assert r.slugifier("???") == "projet"


def test_classement():
    pret = {"docker": "pret", "reseau_autorise": False, "modifie": False}
    for o in ("ecrire", "lire", "lister_projet", "figer_version", "executer", "tester"):
        assert r.classer(o, {}, pret)[0] == r.LIBRE
    assert r.classer("executer", {}, {**pret, "docker": "absent"})[0] == r.LIBRE
    assert r.classer("executer", {"reseau": True}, pret)[0] == r.AUTORISER
    assert r.classer("executer", {"reseau": True}, {**pret, "reseau_autorise": True})[0] == r.LIBRE
    assert r.classer("installer_paquets", {}, pret)[0] == r.AUTORISER
    assert r.classer("installer_paquets", {}, {**pret, "reseau_autorise": True})[0] == r.LIBRE
    for o in ("supprimer_projet", "promouvoir_competence"):
        assert r.classer(o, {}, pret)[0] == r.AUTORISER
    assert r.classer("apercu", {"type": "serveur"}, pret)[0] == r.AUTORISER
    assert r.classer("apercu", {"type": "site"}, pret)[0] == r.LIBRE
    assert r.classer("revenir", {}, pret)[0] == r.LIBRE
    assert r.classer("revenir", {}, {**pret, "modifie": True})[0] == r.AUTORISER
    assert r.classer("rm_rf", {}, pret)[0] == r.INTERDIT
