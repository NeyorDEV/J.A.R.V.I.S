"""Tâche d'agent : reprise après redémarrage, ajout, conclusion."""
import time

from module import agent_pc


def test_reprise_apres_redemarrage(tmp_path, monkeypatch):
    monkeypatch.setattr(agent_pc, "FICHIER_TACHE", str(tmp_path / "t.json"))
    agent_pc._garder("ranger le bureau", ["2 dossiers faits"], agent_pc._INTERROMPU + " Fait : creer_dossier")
    agent_pc._dernier = None   # redémarrage
    texte, tache = agent_pc.reprise("")
    assert tache == "ranger le bureau" and "2 dossiers faits" in texte


def test_secret_jamais_ecrit(tmp_path, monkeypatch):
    monkeypatch.setattr(agent_pc, "FICHIER_TACHE", str(tmp_path / "t.json"))
    agent_pc._garder("x", ["sk-abcdefghijklmnop1234"], "fini")
    assert "sk-abcdef" not in (tmp_path / "t.json").read_text(encoding="utf-8")
    agent_pc._dernier = None


def test_tache_finie_perime_vite(tmp_path, monkeypatch):
    monkeypatch.setattr(agent_pc, "FICHIER_TACHE", str(tmp_path / "t.json"))
    agent_pc._garder("x", [], "fini")
    monkeypatch.setattr(time, "time", lambda: agent_pc._dernier["fin"] + 1000)
    assert agent_pc.reprise("") is None
    agent_pc._dernier = None


def test_ajout_sans_agent():
    assert agent_pc.ajouter("x") is False and agent_pc.conclure() is False
