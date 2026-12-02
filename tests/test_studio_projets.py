import os
import shutil

import pytest

from module.studio_projets import Projets

GIT = shutil.which("git") is not None


def _sans_git(args, cwd):
    raise FileNotFoundError("git")


@pytest.fixture(params=["git", "copies"])
def P(request, tmp_path):
    if request.param == "git":
        if not GIT:
            pytest.skip("git absent")
        return Projets(str(tmp_path))
    return Projets(str(tmp_path), git=_sans_git)


def _ecrire(P, nom, rel, txt):
    with open(os.path.join(P.dossier(nom), rel), "w", encoding="utf-8") as f:
        f.write(txt)


def test_creer_et_lister(P):
    n = P.creer("Mon Outil é")
    assert n == "mon-outil-e"
    assert P.creer("Mon Outil é") == "mon-outil-e-2"
    assert [p["nom"] for p in P.lister()] == ["mon-outil-e", "mon-outil-e-2"]
    assert len(P.versions(n)) == 1


def test_figer_puis_versions(P):
    n = P.creer("a")
    _ecrire(P, n, "x.py", "print(1)")
    v = P.figer(n, "premier script")
    assert v != "rien"
    assert P.versions(n)[0]["message"] == "premier script"
    assert len(P.versions(n)) == 2


def test_figer_sans_changement_rend_rien(P):
    n = P.creer("a")
    assert P.figer(n, "x") == "rien"


def test_modifie_detecte_un_fichier_change(P):
    n = P.creer("a")
    assert not P.modifie(n)
    _ecrire(P, n, "x.py", "1")
    assert P.modifie(n)
    P.figer(n, "m")
    assert not P.modifie(n)


def test_revenir_restaure_le_contenu(P):
    n = P.creer("a")
    _ecrire(P, n, "x.py", "v1")
    v1 = P.figer(n, "v1")
    _ecrire(P, n, "x.py", "v2")
    _ecrire(P, n, "y.py", "nouveau")
    P.figer(n, "v2")
    P.revenir(n, v1)
    assert open(os.path.join(P.dossier(n), "x.py"), encoding="utf-8").read() == "v1"
    assert not os.path.exists(os.path.join(P.dossier(n), "y.py"))
    assert not P.modifie(n)


def test_revenir_version_dangereuse_refusee(P):
    n = P.creer("a")
    for v in ("--hard", "../x", "zzzz", ""):
        with pytest.raises(ValueError):
            P.revenir(n, v)


def test_comparer_mentionne_le_fichier_change(P):
    n = P.creer("a")
    v0 = P.versions(n)[0]["id"]
    _ecrire(P, n, "x.py", "un")
    v1 = P.figer(n, "m")
    assert "x.py" in P.comparer(n, v0, v1)


def test_dossier_existant_de_l_essaim_est_repris(P):
    os.makedirs(os.path.join(P.racine, "site-club"))
    with open(os.path.join(P.racine, "site-club", "index.html"), "w") as f:
        f.write("<p>x")
    assert {"nom": "site-club", "versions": 0, "modifie": False} in P.lister()
    P.ouvrir("site-club")
    assert len(P.versions("site-club")) == 1


def test_nom_dangereux_refuse(P):
    for n in ("../x", "a/b", "A", ""):
        with pytest.raises(ValueError):
            P.dossier(n)


def test_inconnu(P):
    with pytest.raises(FileNotFoundError):
        P.dossier("nexiste-pas")


def test_supprimer(P):
    n = P.creer("a")
    P.supprimer(n)
    assert P.lister() == []


def test_skills_n_est_pas_un_projet(P):
    os.makedirs(os.path.join(P.racine, "skills"))
    assert P.lister() == []
