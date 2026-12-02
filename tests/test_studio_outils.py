import asyncio
import os
import shutil

import pytest

from module.studio_outils import OutilsDev
from module.studio_projets import Projets

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git absent")


def _faire(tmp_path, reponse=True):
    questions, journal = [], []

    async def confirmer(q):
        questions.append(q)
        return reponse
    P = Projets(str(tmp_path))
    n = P.creer("t")
    return OutilsDev(P, n, confirmer, lambda ev, **d: journal.append((ev, d))), P, n, questions, journal


def run(o, nom, **a):
    return asyncio.run(o.executer(nom, a))


def test_ecrire_lire_dans_le_projet(tmp_path):
    o, P, n, *_ = _faire(tmp_path)
    assert run(o, "ecrire", chemin="src/a.py", texte="print('é')\n").startswith("Écrit")
    assert run(o, "lire", chemin="src/a.py") == "print('é')\n"
    assert "src/a.py" in run(o, "lister_projet")


@pytest.mark.parametrize("c", ["../x.txt", "C:\\x.txt", ".git/config", ".versions/a"])
def test_ecrire_hors_projet_ou_reserve_refuse(tmp_path, c):
    o, P, n, *_ = _faire(tmp_path)
    assert run(o, "ecrire", chemin=c, texte="x").startswith("Refusé")
    assert not os.path.exists(os.path.join(str(tmp_path), "x.txt"))


def test_lire_tronque_a_8000(tmp_path):
    o, *_ = _faire(tmp_path)
    run(o, "ecrire", chemin="g.txt", texte="a" * 9000)
    r = run(o, "lire", chemin="g.txt")
    assert r.startswith("a" * 8000) and "tronqué" in r and len(r) < 8100


def test_lire_absent(tmp_path):
    o, *_ = _faire(tmp_path)
    assert run(o, "lire", chemin="nope.txt").startswith("Aucun")


def test_renommer_et_supprimer(tmp_path):
    o, P, n, *_ = _faire(tmp_path)
    run(o, "ecrire", chemin="a.txt", texte="1")
    assert run(o, "renommer", chemin="a.txt", nouveau_chemin="d/b.txt") == "Renommé."
    assert run(o, "supprimer", chemin="d/b.txt") == "Supprimé."
    assert run(o, "supprimer", chemin=".").startswith("Refusé")


def test_figer_et_versions(tmp_path):
    o, *_ = _faire(tmp_path)
    run(o, "ecrire", chemin="a.txt", texte="1")
    assert run(o, "figer_version", message="un").startswith("Version figée")
    assert run(o, "figer_version", message="deux").startswith("Rien")
    assert "un" in run(o, "versions")


def test_revenir_sans_changement_ne_demande_rien(tmp_path):
    o, P, n, q, _ = _faire(tmp_path)
    run(o, "ecrire", chemin="a.txt", texte="1")
    v = P.figer(n, "un")
    run(o, "ecrire", chemin="a.txt", texte="2")
    P.figer(n, "deux")
    assert run(o, "revenir", version=v).startswith("Projet ramené")
    assert q == []


def test_revenir_avec_changement_demande_l_autorisation(tmp_path):
    o, P, n, q, _ = _faire(tmp_path, reponse=False)
    run(o, "ecrire", chemin="a.txt", texte="1")
    v = P.figer(n, "un")
    run(o, "ecrire", chemin="a.txt", texte="non figé")
    assert run(o, "revenir", version=v).startswith("Refusé")
    assert len(q) == 1 and run(o, "lire", chemin="a.txt") == "non figé"


def test_journal_sans_contenu(tmp_path):
    o, P, n, q, j = _faire(tmp_path)
    run(o, "ecrire", chemin="a.txt", texte="SECRET-CONTENU")
    assert j and "SECRET-CONTENU" not in repr(j)


def test_outil_inconnu_et_indisponible(tmp_path):
    o, *_ = _faire(tmp_path)
    assert run(o, "format_c").startswith("Erreur")
    assert run(o, "nommer_projet").startswith("Impossible")


def test_supprimer_projet_demande_et_supprime(tmp_path):
    o, P, n, q, _ = _faire(tmp_path)
    assert run(o, "supprimer_projet").startswith("Projet supprimé") and len(q) == 1
    assert P.lister() == []
