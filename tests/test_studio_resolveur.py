"""Studio, tâche 5 : resolver vocal, arrêt commun, branchement dans la chaîne."""
import asyncio

import pytest

# CI minimale (pytest, requests, defusedxml seulement) : sans les dépendances de l'appli, ces tests s'ignorent
pytest.importorskip("google.genai")
pytest.importorskip("chess")

from core import chargement_plugins, traitement
from module import agent_pc, agent_web, studio
from plugins import agent_web_resolver as W
from plugins import studio_resolver as R


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def lances(monkeypatch):
    recues, dites = [], []

    async def faux_lancer(demande, projet=None):
        recues.append((demande, projet))
        return "Fait."
    monkeypatch.setattr(studio, "lancer", faux_lancer)
    monkeypatch.setattr(R.builtins, "parler", lambda t, *a, **k: dites.append(t), raising=False)

    async def tout(phrase):
        r = await R.resoudre_studio(phrase)
        if R._en_cours:
            await asyncio.gather(*list(R._en_cours))
        return r
    return recues, dites, tout


def test_phrase_canonique_lance_en_tache(lances):
    recues, dites, tout = lances
    assert "le studio s'en occupe" in run(tout("studio : un outil qui compte les mots"))
    assert recues == [("un outil qui compte les mots", None)] and dites == ["Fait."]


def test_reprise_de_projet_passe_le_nom(lances):
    recues, _, tout = lances
    run(tout("studio mon-outil : ajoute une option"))
    assert recues == [("ajoute une option", "mon-outil")]
    run(tout("Modifie le projet mon outil : corrige le bug"))
    assert recues[-1] == ("corrige le bug", "mon outil")


def test_cree_moi_un_outil_est_reconnu(lances):
    recues, _, tout = lances
    assert run(tout("Crée-moi un outil qui convertit mes vidéos")) is not None
    assert recues and "convertit mes vidéos" in recues[0][0]


@pytest.mark.parametrize("p", ["crée-moi un site pour mon club", "fais-moi un outil avec l'essaim", "quelle heure est-il", "agent pc : range"])
def test_site_essaim_et_autres_restent_ailleurs(lances, p):
    recues, _, tout = lances
    assert run(tout(p)) is None and recues == []


def test_liste_mes_projets(lances, monkeypatch, tmp_path):
    monkeypatch.setattr(studio, "racine_projets", lambda: str(tmp_path))
    assert "aucun projet" in run(R.resoudre_studio("liste mes projets"))
    (tmp_path / "outil-un").mkdir()
    assert "outil-un" in run(R.resoudre_studio("liste mes projets"))


def test_arrete_l_agent_couvre_le_studio(monkeypatch):
    monkeypatch.setattr(studio, "arreter", lambda: True)
    assert "studio" in run(W.resoudre_agent_web("arrête l'agent"))
    monkeypatch.setattr(studio, "arreter", lambda: False)
    monkeypatch.setattr(agent_pc, "arreter", lambda: False)
    monkeypatch.setattr(agent_web, "arreter", lambda: False)
    assert "Aucun agent" in run(W.resoudre_agent_web("arrête l'agent"))


def test_etat_de_l_agent_dit_le_projet(monkeypatch):
    monkeypatch.setattr(studio, "etat", lambda: "étape 3 sur le projet outil-un")
    assert "outil-un" in run(W.resoudre_agent_web("où en est l'agent"))


def test_branchement_dans_la_chaine():
    assert "resoudre_studio" in traitement._ORDRE_RESOLVEURS
    assert traitement._ORDRE_RESOLVEURS.index("resoudre_studio") < traitement._ORDRE_RESOLVEURS.index("resoudre_dev_swarm")
    assert "resoudre_studio" in traitement._INTERDITS_INVITE
    assert "plugins.studio_resolver" in chargement_plugins._PLUGINS


# ── commandes de projet (tâche 13) ───────────────────────────────────────────────────────────────
import os  # noqa: E402
import shutil  # noqa: E402

from module.studio_projets import Projets  # noqa: E402

_git = pytest.mark.skipif(shutil.which("git") is None, reason="git absent")


@pytest.fixture
def projets(monkeypatch, tmp_path):
    monkeypatch.setattr(studio, "racine_projets", lambda: str(tmp_path))
    monkeypatch.setattr(studio, "dernier_projet", None)
    questions = []

    async def confirmer(ws, q, **kw):
        questions.append(q)
        return confirmer.reponse
    confirmer.reponse = True
    monkeypatch.setattr("core.confirmation.demander_confirmation", confirmer)
    P = Projets(str(tmp_path))
    return P, questions, confirmer


@_git
def test_montre_le_projet(projets):
    P, *_ = projets
    n = P.creer("mon outil")
    assert f"Le projet {n} a 1 version" in run(R.resoudre_studio("montre le projet mon outil"))
    assert "ne trouve pas" in run(R.resoudre_studio("montre le projet inconnu"))


@_git
def test_reviens_a_la_version_precedente(projets):
    P, q, _ = projets
    n = P.creer("a")
    with open(os.path.join(P.dossier(n), "x.txt"), "w") as f:
        f.write("v1")
    P.figer(n, "v1")
    with open(os.path.join(P.dossier(n), "x.txt"), "w") as f:
        f.write("v2")
    P.figer(n, "v2")
    assert "est revenu" in run(R.resoudre_studio("reviens à la version précédente"))
    assert open(os.path.join(P.dossier(n), "x.txt")).read() == "v1" and q == []


@_git
def test_revenir_avec_changements_demande_l_autorisation(projets):
    P, q, confirmer = projets
    n = P.creer("a")
    with open(os.path.join(P.dossier(n), "x.txt"), "w") as f:
        f.write("v1")
    P.figer(n, "v1")
    with open(os.path.join(P.dossier(n), "x.txt"), "w") as f:
        f.write("non figé")
    confirmer.reponse = False
    assert "je ne touche à rien" in run(R.resoudre_studio("reviens à la version précédente du projet a"))
    assert len(q) == 1 and open(os.path.join(P.dossier(n), "x.txt")).read() == "non figé"


@_git
def test_supprimer_projet_demande_l_autorisation_et_le_dit_definitif(projets):
    P, q, confirmer = projets
    P.creer("a")
    confirmer.reponse = False
    assert "je garde" in run(R.resoudre_studio("supprime le projet a")) and P.lister()
    confirmer.reponse = True
    assert "est supprimé" in run(R.resoudre_studio("supprime le projet a"))
    assert P.lister() == [] and "définitivement" in q[0] and "corbeille" in q[0]


def test_arrete_le_projet_coupe_les_conteneurs(monkeypatch):
    appels = []
    monkeypatch.setattr(studio, "arreter", lambda: False)
    monkeypatch.setattr("module.studio_execution.ExecuteurDocker.arreter_tout", lambda self: appels.append(1))
    assert "arrêtés" in run(R.resoudre_studio("arrête le projet")) and appels == [1]
    monkeypatch.setattr(studio, "arreter", lambda: True)
    assert "interromps" in run(R.resoudre_studio("arrête le projet"))


def test_projet_inconnu_repond_proprement(projets):
    assert "ne trouve pas" in run(R.resoudre_studio("supprime le projet fantome"))
    assert "ne trouve pas" in run(R.resoudre_studio("reviens à la version précédente"))
    assert "pas de projet" in run(R.resoudre_studio("mets ça dans mes compétences"))


@_git
def test_mets_ca_dans_mes_competences_lance_le_studio_sur_le_dernier_projet(projets, lances):
    P, *_ = projets
    P.creer("a")
    recues, _, tout = lances
    run(tout("mets ça dans mes compétences"))
    assert recues and recues[0][1] == "a" and "promouvoir_competence" in recues[0][0]
