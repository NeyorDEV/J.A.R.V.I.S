"""Studio, tâche 4 : lancer / arrêter, un seul agent à la fois, journal, mémoire vivante."""
import asyncio
import shutil
import types

import pytest

# CI minimale (pytest, requests, defusedxml seulement) : sans les dépendances de l'appli, ces tests s'ignorent
pytest.importorskip("google.genai")
pytest.importorskip("chess")

import core.shared as shared
from agent_pc_faux import FauxModele
from module import agent_pc, agent_web, mv_sources, studio, studio_execution
from studio_faux import FauxExecuteur

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git absent")


def run(c):
    return asyncio.run(c)


@pytest.fixture
def env(monkeypatch, tmp_path):
    journal, alimentes = [], []
    monkeypatch.setattr(shared, "gemini_actif", True, raising=False)
    monkeypatch.setattr(shared, "MODELS_LIST", ["m1", "m2", "m3", "m4"], raising=False)
    monkeypatch.setattr("core.audit_log.consigner", lambda ev, **d: journal.append((ev, d)))
    monkeypatch.setattr(mv_sources, "alimenter", lambda s, t: alimentes.append((s, t)) or True)
    monkeypatch.setattr(mv_sources, "_config_path", lambda: str(tmp_path / "jarvis_config.json"))
    monkeypatch.setattr(studio, "racine_projets", lambda: str(tmp_path / "sandbox"))
    monkeypatch.setattr(studio_execution, "ExecuteurDocker", FauxExecuteur, raising=False)
    monkeypatch.setattr(studio_execution, "etat_docker", lambda *a, **k: "absent", raising=False)

    async def confirmer(ws, q, **kw):
        return True
    monkeypatch.setattr("core.confirmation.demander_confirmation", confirmer)

    def regler(scenario):
        monkeypatch.setattr(shared, "client", FauxModele(scenario), raising=False)
    return types.SimpleNamespace(journal=journal, alimentes=alimentes, regler=regler, racine=tmp_path / "sandbox")


def test_lancer_cree_le_projet_journalise_et_apprend(env):
    env.regler([("ecrire", {"chemin": "a.py", "texte": "1"}), ("terminer", {"resume": "Fait."})])
    assert run(studio.lancer("un outil qui compte les mots")).startswith("Fait.")
    noms = [e for e, _ in env.journal]
    assert "studio_debut" in noms and "studio_fin" in noms
    assert env.alimentes and env.alimentes[0][0] == "studio"
    assert any((env.racine / d / "a.py").exists() for d in __import__("os").listdir(env.racine))
    assert not studio.studio_actif()


def test_reprise_d_un_projet_inconnu(env):
    env.regler([("terminer", {"resume": "x"})])
    assert "ne trouve pas" in run(studio.lancer("modifie", projet="inexistant"))


def test_rend_none_sans_gemini(env, monkeypatch):
    monkeypatch.setattr(shared, "gemini_actif", False, raising=False)
    assert run(studio.lancer("x")) is None


def test_refuse_si_un_autre_agent_tourne(env, monkeypatch):
    env.regler([("terminer", {"resume": "x"})])
    monkeypatch.setattr(agent_pc, "_courant", object())
    assert "déjà en cours" in run(studio.lancer("x"))
    monkeypatch.setattr(agent_pc, "_courant", None)
    monkeypatch.setattr(agent_web, "_courant", object())
    assert "déjà en cours" in run(studio.lancer("x"))


def test_les_autres_agents_refusent_pendant_le_studio(env, monkeypatch):
    monkeypatch.setattr(studio, "_courant", object())
    assert "déjà en cours" in run(agent_pc.lancer("x"))
    assert "déjà en cours" in run(agent_web.lancer("x"))


def test_arreter_sans_agent_rend_faux():
    assert studio.arreter() is False and studio.etat() == ""


def test_arreter_coupe_les_conteneurs(env, monkeypatch):
    ex = FauxExecuteur()
    ag = types.SimpleNamespace(arret=asyncio.Event(), outils=types.SimpleNamespace(executeur=ex, arreter_apercu_sync=lambda: None))
    monkeypatch.setattr(studio, "_courant", ag)
    assert studio.arreter() is True and ag.arret.is_set() and ex.arretes == 1


def test_nouveau_projet_recoit_un_readme_de_depart(env):
    env.regler([("terminer", {"resume": "Fait."})])
    run(studio.lancer("un outil qui compte les mots"))
    import os
    d = next(iter(os.listdir(env.racine)))
    txt = (env.racine / d / "README.md").read_text(encoding="utf-8")
    assert "compte les mots" in txt and "## Tests" in txt
