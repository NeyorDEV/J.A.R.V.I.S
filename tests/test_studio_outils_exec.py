"""Studio, tâche 8 : outils d'exécution, paquets, réseau, Docker absent (faux exécuteur, aucun Docker)."""
import asyncio
import os
import shutil

import pytest

from module.studio_execution import Resultat
from module.studio_outils import OutilsDev
from module.studio_projets import Projets
from studio_faux import FauxExecuteur

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git absent")


def _faire(tmp_path, docker="pret", reponse=True, resultats=None, preparer=None):
    questions, journal = [], []

    async def confirmer(q):
        questions.append(q)
        return reponse
    P = Projets(str(tmp_path))
    n = P.creer("t")
    ex = FauxExecuteur(resultats)
    o = OutilsDev(P, n, confirmer, lambda ev, **d: journal.append((ev, d)), executeur=ex, ctx_docker=lambda: docker, preparer=preparer)
    return o, ex, questions, journal, P, n


def run(o, nom, **a):
    return asyncio.run(o.executer(nom, a))


def test_executer_sans_docker_rend_impossible_sans_exception(tmp_path):
    async def preparer(conf):
        return "absent", "Docker est absent."
    o, ex, q, *_ = _faire(tmp_path, docker="absent", preparer=preparer)
    r = run(o, "executer", commande="python x.py")
    assert r.startswith("Impossible") and ex.appels == []


def test_docker_propose_une_seule_fois_par_tache(tmp_path):
    appels = []

    async def preparer(conf):
        appels.append(1)
        return "absent", "refusé"
    o, *_ = _faire(tmp_path, docker="absent", preparer=preparer)
    run(o, "executer", commande="a")
    run(o, "executer", commande="b")
    run(o, "tester")
    assert len(appels) == 1


def test_activer_execution_prete_apres_demarrage(tmp_path):
    etat = {"d": "arrete"}

    async def preparer(conf):
        etat["d"] = "pret"
        return "pret", "Docker est prêt."
    o, ex, *_ = _faire(tmp_path, docker="arrete", preparer=preparer)
    o.ctx_docker = lambda: etat["d"]
    assert run(o, "activer_execution").startswith("Docker est prêt")
    assert run(o, "executer", commande="python a.py").startswith("Code de sortie 0")


def test_executer_lance_dans_le_projet_sans_reseau(tmp_path):
    o, ex, q, j, P, n = _faire(tmp_path, resultats=[Resultat(0, "bonjour", 0.5)])
    r = run(o, "executer", commande="python a.py")
    assert "bonjour" in r and r.startswith("Code de sortie 0")
    assert ex.appels == [(P.dossier(n), "python a.py", False)] and q == []
    assert o.derniere_sortie == "bonjour"
    ev = next(d for e, d in j if e == "studio_execution")
    assert ev["commande"] == "python a.py" and ev["code"] == 0 and "bonjour" not in repr(ev)


def test_commande_tronquee_au_journal(tmp_path):
    o, ex, q, j, *_ = _faire(tmp_path)
    run(o, "executer", commande="x" * 1500)
    assert len(next(d for e, d in j if e == "studio_execution")["commande"]) == 200


def test_reseau_demande_l_autorisation_puis_la_retient(tmp_path):
    o, ex, q, *_ = _faire(tmp_path)
    run(o, "executer", commande="curl x", reseau=True)
    run(o, "executer", commande="curl y", reseau=True)
    assert len(q) == 1 and [a[2] for a in ex.appels] == [True, True]


def test_reseau_refuse_ne_lance_pas(tmp_path):
    o, ex, q, *_ = _faire(tmp_path, reponse=False)
    assert run(o, "executer", commande="curl x", reseau=True).startswith("Refusé") and ex.appels == []


def test_delai_depasse_est_dit(tmp_path):
    o, *_ = _faire(tmp_path, resultats=[Resultat(124, "Délai dépassé : la commande a été arrêtée.", 120.0, True)])
    assert run(o, "executer", commande="boucle").startswith("Délai dépassé")


def test_installer_paquets_pip_cible_deps(tmp_path):
    o, ex, q, *_ = _faire(tmp_path)
    run(o, "installer_paquets", gestionnaire="pip", paquets=["requests", "pytest==8.0.0"])
    _, cmd, reseau = ex.appels[0]
    assert cmd == "pip install --no-cache-dir --target /work/.deps requests pytest==8.0.0" and reseau is True and len(q) == 1


@pytest.mark.parametrize("p", ["a b", "x;rm", "--index-url", "git+https://x/y", "http://x", "$(x)", ""])
def test_noms_de_paquets_suspects_refuses(tmp_path, p):
    o, ex, q, *_ = _faire(tmp_path)
    assert run(o, "installer_paquets", gestionnaire="pip", paquets=[p]).startswith("Refusé") and ex.appels == []


def test_gestionnaire_inconnu_refuse(tmp_path):
    o, ex, *_ = _faire(tmp_path)
    assert run(o, "installer_paquets", gestionnaire="apt", paquets=["x"]).startswith("Refusé")


def test_tester_detecte_unittest_pytest_npm_ou_rien(tmp_path):
    o, ex, q, j, P, n = _faire(tmp_path)
    assert run(o, "tester").startswith("Aucun test")
    run(o, "ecrire", chemin="test_a.py", texte="x")
    run(o, "tester")
    assert ex.appels[-1][1] == "python -m unittest discover -q"
    os.makedirs(os.path.join(P.dossier(n), ".deps", "pytest"))
    run(o, "tester")
    assert ex.appels[-1][1] == "python -m pytest -q"
    run(o, "ecrire", chemin="package.json", texte="{}")
    run(o, "tester")
    assert ex.appels[-1][1] == "npm test"


def test_chercher_doc_appelle_la_recherche(tmp_path, monkeypatch):
    monkeypatch.setattr("module.recherche_web.resume_recherche_web", lambda r: "Résultats : " + r)
    o, *_ = _faire(tmp_path)
    assert run(o, "chercher_doc", requete="requests timeout") == "Résultats : requests timeout"


def test_question_docker_previent_le_panneau(tmp_path):
    etats = []

    async def preparer(conf):
        await conf("Docker est arrêté. Démarrer Docker Desktop ?")
        return "arrete", "refusé"
    o, *_ = _faire(tmp_path, docker="arrete", preparer=preparer)
    o.sur_attente = lambda en_attente, question="": etats.append((en_attente, question))
    run(o, "executer", commande="a")
    assert etats == [(True, "Docker est arrêté. Démarrer Docker Desktop ?"), (False, "")]
