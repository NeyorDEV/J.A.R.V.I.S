"""Studio, tâche 4 : boucle de l'agent développeur avec faux modèle, faux exécuteur, vrai dossier temporaire."""
import asyncio
import os
import shutil

import pytest

# CI minimale (pytest, requests, defusedxml seulement) : sans les dépendances de l'appli, ces tests s'ignorent
pytest.importorskip("google.genai")
pytest.importorskip("chess")

from agent_pc_faux import FauxModele
from module import studio
from module.studio_outils import OutilsDev
from module.studio_projets import Projets
from studio_faux import FauxExecuteur, ecrire_site_complet

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git absent")


def _agent(tmp_path, scenario, docker="absent", **kw):
    P = Projets(str(tmp_path))
    n = P.creer("t")

    async def confirmer(q):
        return True
    outils = OutilsDev(P, n, confirmer, lambda ev, **d: None, executeur=FauxExecuteur(), ctx_docker=lambda: docker)
    modele = FauxModele(scenario)
    return studio.AgentDev(outils, modele, ["faux"], **kw), modele, P, n


def run(c):
    return asyncio.run(c)


SITE_PROPRE = '<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Club</title><meta name="viewport" content="width=device-width"><meta name="description" content="Le club de lecture"></head><body><h1>Club</h1><a href="#bas">Bas</a><p id="bas">Bienvenue</p></body></html>'


def test_ecrit_un_fichier_puis_termine(tmp_path):
    a, m, P, n = _agent(tmp_path, [("ecrire", {"chemin": "hello.py", "texte": "print('salut')"}), ("terminer", {"resume": "Script créé."})])
    assert run(a.executer("fais un script")).startswith("Script créé.")
    assert open(os.path.join(P.dossier(n), "hello.py"), encoding="utf-8").read() == "print('salut')"


def test_arret_demande(tmp_path):
    a, *_ = _agent(tmp_path, [("terminer", {"resume": "x"})])
    a.arret.set()
    assert run(a.executer("x")) == "Agent arrêté sur votre demande."


def test_budget_etapes_conclut(tmp_path):
    a, *_ = _agent(tmp_path, [("noter", {"texte": "n"})], max_etapes=2)
    assert run(a.executer("x")).startswith("Je m'arrête")


def test_outils_d_execution_selon_docker():
    def noms(avec):
        return {d.name for t in studio._declarations(avec) for d in t.function_declarations}
    assert "executer" not in noms(False) and "ecrire" in noms(False) and "activer_execution" in noms(False)
    assert {"executer", "tester", "installer_paquets"} <= noms(True) and "activer_execution" not in noms(True)
    assert {"apercu", "capture_apercu", "verifier_site", "generer_image"} <= noms(False) <= noms(True) | {"activer_execution"}


def test_la_vue_liste_les_fichiers_et_dit_docker(tmp_path):
    a, m, P, n = _agent(tmp_path, [("ecrire", {"chemin": "a.txt", "texte": "x"}), ("terminer", {"resume": "ok"})])
    run(a.executer("x"))
    v = a.vue()
    assert "a.txt" in v and "INDISPONIBLE" in v


def test_le_panneau_recoit_l_etat(tmp_path):
    recus = []
    a, *_ = _agent(tmp_path, [("terminer", {"resume": "ok"})], panneau=recus.append)
    run(a.executer("x"))
    assert recus[-1]["actif"] is False and {"projet", "fichiers", "docker", "apercu", "sortie", "version"} <= set(recus[-1])


# ── qualité : gabarit, tests exigés, contrôle de syntaxe, CI ─────────────────────────────────────
def test_terminer_refuse_sans_test_puis_accepte_apres_deux_refus(tmp_path):
    a, m, P, n = _agent(tmp_path, [("ecrire", {"chemin": "main.py", "texte": "print(1)"}), ("terminer", {"resume": "Fait."})])
    r = run(a.executer("x"))
    assert r.startswith("Fait.") and "Tests : aucun." in r
    assert sum(1 for h in a.historique if h.startswith("terminer : Refusé")) == 2


def test_terminer_accepte_avec_un_test_et_ecrit_la_ci(tmp_path):
    a, m, P, n = _agent(tmp_path, [("ecrire", {"chemin": "main.py", "texte": "print(1)"}),
                                   ("ecrire", {"chemin": "tests/test_main.py", "texte": "def test_a():\n    assert True\n"}), ("terminer", {"resume": "Fait."})])
    r = run(a.executer("x"))
    assert "Tests : écrits mais non exécutés (Docker indisponible)." in r and "CI GitHub écrite" in r
    assert os.path.exists(os.path.join(P.dossier(n), ".github", "workflows", "ci.yml"))
    assert not P.modifie(n)   # version figée à la fin


def test_site_statique_n_exige_pas_de_tests(tmp_path):
    a, m, P, n = _agent(tmp_path, [("terminer", {"resume": "Fait."})])
    ecrire_site_complet(P.dossier(n))
    a.outils.essai_indisponible = True
    r = run(a.executer("x"))
    assert "sans objet" in r and not any(h.startswith("terminer : Refusé") for h in a.historique)
    assert not os.path.exists(os.path.join(P.dossier(n), ".github"))


def test_docker_pret_exige_que_les_tests_passent(tmp_path):
    from module.studio_execution import Resultat
    a, m, P, n = _agent(tmp_path, [("ecrire", {"chemin": "main.py", "texte": "x=1"}), ("ecrire", {"chemin": "tests/test_a.py", "texte": "t"}),
                                   ("terminer", {"resume": "Fait."}), ("tester", {}), ("terminer", {"resume": "Fait."})], docker="pret")
    a.outils.executeur.resultats = [Resultat(0, "OK", 0.1)]
    r = run(a.executer("x"))
    assert "Tests : réussis." in r
    assert any(h.startswith("terminer : Refusé") and "n'ont pas passé" in h for h in a.historique)


def test_modifier_apres_les_tests_les_invalide(tmp_path):
    from module.studio_execution import Resultat
    a, m, P, n = _agent(tmp_path, [("ecrire", {"chemin": "tests/test_a.py", "texte": "t"}), ("tester", {}), ("ecrire", {"chemin": "main.py", "texte": "y"})], docker="pret", max_etapes=3)
    a.outils.executeur.resultats = [Resultat(0, "OK", 0.1)]
    run(a.executer("x"))
    assert a.outils.tests_lances and not a.outils.tests_ok


def test_figer_version_refuse_si_le_controle_echoue_sauf_force(tmp_path):
    from module.studio_execution import Resultat
    a, m, P, n = _agent(tmp_path, [("noter", {"texte": "x"})], docker="pret")
    o = a.outils
    run(o.executer("ecrire", {"chemin": "main.py", "texte": "def (:"}))
    o.executeur.resultats = [Resultat(1, "SyntaxError", 0.1)]
    r = run(o.executer("figer_version", {"message": "wip"}))
    assert r.startswith("Refusé") and "SyntaxError" in r and "compileall" in o.executeur.appels[0][1]
    assert run(o.executer("figer_version", {"message": "wip", "force": True})).startswith("Version figée")


def test_le_prompt_contient_les_conventions():
    assert "snake_case" in studio._SYSTEME and "tests/" in studio._SYSTEME and "README.md" in studio._SYSTEME
