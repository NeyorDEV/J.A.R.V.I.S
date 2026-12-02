"""Agent PC, tâche 6 : resolver vocal, arrêt commun avec l'agent web, branchement dans la chaîne."""
import asyncio

import pytest

# CI minimale (pytest, requests, defusedxml seulement) : sans les dépendances de l'appli, ces tests s'ignorent
pytest.importorskip("google.genai")
pytest.importorskip("chess")

from core import traitement
from module import agent_pc, agent_web
from plugins import agent_pc_resolver as R
from plugins import agent_web_resolver as W


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def lances(monkeypatch):
    """Remplace le lancement réel : on note les tâches reçues. La tâche de fond est exécutée tout de suite."""
    reçues, dites = [], []

    async def faux_lancer(tache):
        reçues.append(tache)
        return "Rangé."
    monkeypatch.setattr(agent_pc, "lancer", faux_lancer)
    monkeypatch.setattr(R.builtins, "parler", lambda t, *a, **k: dites.append(t), raising=False)
    monkeypatch.setattr(agent_pc, "ancien_actif", lambda: False)

    async def attendre_les_taches():
        await asyncio.gather(*list(R._en_cours))
    return reçues, dites, attendre_les_taches


def test_phrase_canonique_lance_en_arriere_plan(lances):
    reçues, dites, attendre = lances

    async def scenario():
        r = await R.resoudre_agent_pc("agent pc : range mes téléchargements")
        await attendre()
        return r
    assert "je m'en occupe" in run(scenario())
    assert reçues == ["range mes téléchargements"] and dites == ["Rangé."]


def test_phrase_etrangere_ignoree(lances):
    assert run(R.resoudre_agent_pc("quelle heure est-il")) is None
    assert run(R.resoudre_agent_pc("agent web : trouve un médecin")) is None


def test_sans_gemini_retombe_sur_l_ancien_autopilote(lances, monkeypatch):
    reçues, dites, attendre = lances
    appels = []

    async def rien(tache):
        return None

    async def ancien(tache):
        appels.append(tache)
        return "Fait à l'ancienne."
    monkeypatch.setattr(agent_pc, "lancer", rien)
    monkeypatch.setattr("module.os_autopilot_agent.lancer_autopilote", ancien)

    async def scenario():
        await R.resoudre_agent_pc("agent pc : ouvre le bloc-notes")
        await attendre()
    run(scenario())
    assert appels == ["ouvre le bloc-notes"] and dites == ["Fait à l'ancienne."]


def test_ancien_actif_va_direct_a_l_ancien_autopilote(lances, monkeypatch):
    reçues, dites, attendre = lances
    appels = []

    async def ancien(tache):
        appels.append(tache)
        return "ancien"
    monkeypatch.setattr(agent_pc, "ancien_actif", lambda: True)
    monkeypatch.setattr("module.os_autopilot_agent.lancer_autopilote", ancien)

    async def scenario():
        await R.resoudre_agent_pc("agent pc : tâche")
        await attendre()
    run(scenario())
    assert appels == ["tâche"] and reçues == []


def test_arrete_l_agent_arrete_celui_qui_tourne(monkeypatch):
    arretes = []
    monkeypatch.setattr(agent_web, "arreter", lambda: False)
    monkeypatch.setattr(agent_pc, "arreter", lambda: arretes.append("pc") or True)
    assert "interromps" in run(W.resoudre_agent_web("arrête l'agent")).lower() and arretes == ["pc"]
    monkeypatch.setattr(agent_web, "arreter", lambda: arretes.append("web") or True)
    monkeypatch.setattr(agent_pc, "arreter", lambda: False)
    run(W.resoudre_agent_web("stop l'agent"))
    assert arretes == ["pc", "web"]
    monkeypatch.setattr(agent_web, "arreter", lambda: False)
    assert "aucun agent" in run(W.resoudre_agent_web("arrête l'agent")).lower()


def test_etat_de_l_agent(monkeypatch):
    monkeypatch.setattr(agent_web, "etat", lambda: "")
    monkeypatch.setattr(agent_pc, "etat", lambda: "étape 4")
    assert "étape 4" in run(W.resoudre_agent_web("où en est l'agent"))


def test_autopilote_delegue_a_l_agent_pc(monkeypatch):
    from plugins import os_autopilot_resolver as O
    recus = []

    async def faux(cmd):
        recus.append(cmd)
        return "Très bien, je m'en occupe."
    monkeypatch.setattr(R, "resoudre_agent_pc", faux)
    monkeypatch.setattr(agent_pc, "ancien_actif", lambda: False)
    assert run(O.resoudre_os_autopilot("lance l'autopilote range mes téléchargements")) == "Très bien, je m'en occupe."
    assert recus == ["agent pc : range mes téléchargements"]


def test_branchement_dans_la_chaine():
    ordre = traitement._ORDRE_RESOLVEURS
    assert "resoudre_agent_pc" in ordre and ordre.index("resoudre_agent_pc") < ordre.index("resoudre_os_autopilot")
    assert "resoudre_agent_pc" in traitement._INTERDITS_INVITE
    from core.chargement_plugins import _PLUGINS
    assert "plugins.agent_pc_resolver" in _PLUGINS


def test_intent_dispatcher_traduit_tache_pc():
    from core import intent_dispatcher as D
    assert D._phrase_canonique("tache_pc", {"tache": "range mes téléchargements"}) == "agent pc : range mes téléchargements"
    assert D._phrase_canonique("tache_pc", {"tache": " "}) is None
    assert any(f["name"] == "tache_pc" for f in D._FUNCTION_DECLARATIONS)
