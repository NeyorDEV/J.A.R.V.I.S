"""Agent PC, tâche 5 : lancer / arrêter, un seul agent à la fois, journal, mémoire vivante."""
import asyncio

import pytest

# CI minimale (pytest, requests, defusedxml seulement) : sans les dépendances de l'appli, ces tests s'ignorent
pytest.importorskip("google.genai")
pytest.importorskip("chess")

import core.shared as shared
from agent_pc_faux import FauxModele, FauxSysteme
from module import agent_pc, agent_web, mv_sources

DL = "C:\\Users\\neyor\\Téléchargements"


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def env(monkeypatch, tmp_path):
    journal, questions, alimentes = [], [], []
    monkeypatch.setattr(shared, "gemini_actif", True, raising=False)
    monkeypatch.setattr(shared, "MODELS_LIST", ["m1", "m2", "m3", "m4"], raising=False)
    monkeypatch.setattr("core.audit_log.consigner", lambda ev, **d: journal.append((ev, d)))
    monkeypatch.setattr(mv_sources, "alimenter", lambda source, texte: alimentes.append((source, texte)) or True)
    monkeypatch.setattr(mv_sources, "_config_path", lambda: str(tmp_path / "jarvis_config.json"))

    async def confirmer(ws, q, **kw):
        questions.append(q)
        return True
    monkeypatch.setattr("core.confirmation.demander_confirmation", confirmer)
    systeme = FauxSysteme(fichiers={DL + "\\a.pdf": "A"}, dossiers=[DL, "C:\\Users\\neyor\\Documents"],
                          fenetres=[{"titre": "Explorateur", "processus": "explorer.exe", "premier_plan": True}])
    monkeypatch.setattr(agent_pc, "_fabrique_systeme", lambda: systeme)
    monkeypatch.setattr("module.agent_pc_repere.montrer", lambda etat: None)   # jamais de cadre sur le vrai écran

    def regler(scenario):
        monkeypatch.setattr(shared, "client", FauxModele(scenario), raising=False)
    return SimpleEnv(journal, questions, alimentes, systeme, regler)


class SimpleEnv:
    def __init__(self, journal, questions, alimentes, systeme, regler):
        self.journal, self.questions, self.alimentes, self.systeme, self.regler = journal, questions, alimentes, systeme, regler


def test_lancer_rend_le_compte_rendu_et_journalise(env):
    env.regler([("deplacer", {"src": DL + "\\a.pdf", "dst": "C:\\Users\\neyor\\Documents"}), ("terminer", {"resume": "Rangé."})])
    assert run(agent_pc.lancer("range a.pdf dans Documents")) == "Rangé."
    noms = [e for e, _ in env.journal]
    assert "agent_pc_debut" in noms and "agent_pc_fin" in noms
    assert env.systeme.fichiers == {"C:\\Users\\neyor\\Documents\\a.pdf": "A"} and env.questions == []


def test_le_journal_coupe_la_tache_a_200_caracteres(env):
    env.regler([("terminer", {"resume": "ok"})])
    run(agent_pc.lancer("x" * 500))
    debut = next(d for e, d in env.journal if e == "agent_pc_debut")
    assert len(debut["tache"]) == 200


def test_le_resultat_alimente_la_memoire_vivante(env):
    env.regler([("terminer", {"resume": "Rangé."})])
    run(agent_pc.lancer("range"))
    assert env.alimentes and env.alimentes[0][0] == "agent_pc" and "Rangé." in env.alimentes[0][1]
    assert "agent_pc" in mv_sources.actives()


def test_un_seul_agent_a_la_fois(env, monkeypatch):
    env.regler([("terminer", {"resume": "ok"})])
    monkeypatch.setattr(agent_pc, "_courant", object())
    assert "déjà en cours" in run(agent_pc.lancer("tâche"))
    monkeypatch.setattr(agent_pc, "_courant", None)
    monkeypatch.setattr(agent_web, "_courant", object())   # un agent web tourne : l'agent PC démarre quand même, sans l'écran
    assert run(agent_pc.lancer("tâche")) == "ok"
    monkeypatch.setattr(agent_web, "_courant", None)


def test_arreter_et_etat(env):
    holder = {}

    def scenario(n, contenus):
        if n == 1:
            assert agent_pc.agent_actif() and agent_pc.etat().startswith("étape")
            holder["arrete"] = agent_pc.arreter()
        return ("liste_fenetres", {})
    env.regler(scenario)
    assert run(agent_pc.lancer("tâche")) == "Agent arrêté sur votre demande."
    assert holder["arrete"] is True and agent_pc.arreter() is False and agent_pc.etat() == "" and not agent_pc.agent_actif()


def test_sans_gemini_lancer_rend_none(env, monkeypatch):
    monkeypatch.setattr(shared, "gemini_actif", False, raising=False)
    assert run(agent_pc.lancer("tâche")) is None


def test_ancien_actif_lit_le_reglage(tmp_path, monkeypatch):
    from core import i18n
    monkeypatch.setattr(i18n, "_CONFIG", str(tmp_path / "c.json"))
    assert agent_pc.ancien_actif() is False
    (tmp_path / "c.json").write_text('{"agent_pc_ancien": true}', encoding="utf-8")
    assert agent_pc.ancien_actif() is True
