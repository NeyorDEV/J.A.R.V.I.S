"""Situation, traces, corrections, autorisations, journal chaîné, modèle par usage."""
import json

from core import audit_log, autorisations, corrections, reglages, situation, traces
from module.agent_boucle import modeles_pour


def test_corrections_mot_entier(tmp_path, monkeypatch):
    monkeypatch.setattr(reglages, "FICHIER", str(tmp_path / "c.json"))
    assert corrections.apprendre("diseur", "Deezer")
    assert corrections.corriger("lance Diseur et le diseurisme") == "lance Deezer et le diseurisme"


def test_autorisations(tmp_path, monkeypatch):
    monkeypatch.setattr(reglages, "FICHIER", str(tmp_path / "c.json"))
    assert autorisations.lire("mcp:github") == "demander"
    assert autorisations.regler("mcp:github", "toujours") and autorisations.lire("mcp:github") == "toujours"
    assert not autorisations.regler("mcp:github", "parfois")


def test_config_abimee_jamais_ecrasee(tmp_path, monkeypatch):
    (tmp_path / "c.json").write_text("{abîmé")
    monkeypatch.setattr(reglages, "FICHIER", str(tmp_path / "c.json"))
    assert not corrections.apprendre("a", "b") and not autorisations.regler("x", "jamais")


def test_traces(tmp_path, monkeypatch):
    monkeypatch.setattr(traces, "FICHIER", str(tmp_path / "t.jsonl"))
    traces.tracer("resoudre_temps", 0.2)
    traces.tracer("resoudre_temps", 0.4, ok=False)
    n, moyenne, echecs = traces.bilan()["resoudre_temps"]
    assert (n, round(moyenne, 1), echecs) == (2, 0.3, 1) and "1 en erreur" in traces.resume_parle()


def test_journal_chaine_detecte_la_modification(tmp_path, monkeypatch):
    chemin = tmp_path / "a.log"
    chemin.write_text(json.dumps({"ts": "2026-01-01 00:00:00", "event": "ancien"}) + "\n", encoding="utf-8")   # lignes d'avant la chaîne
    monkeypatch.setattr(audit_log, "_LOG_PATH", str(chemin))
    for i in range(3):
        audit_log.consigner("commande", texte=str(i))
    assert audit_log.verifier_chaine() is None
    lignes = chemin.read_text(encoding="utf-8").splitlines()
    chemin.write_text("\n".join([lignes[0], lignes[1], lignes[3]]) + "\n", encoding="utf-8")   # une ligne retirée
    assert audit_log.verifier_chaine() == 3


def test_situation(monkeypatch):
    from core import annulation
    annulation.vider()
    assert "annul" not in situation.decrire()
    annulation.noter("x", lambda: None)
    assert "annul" in situation.decrire()
    annulation.vider()


def test_modele_par_usage(monkeypatch):
    monkeypatch.setattr(reglages, "lire", lambda: {"modeles_usage": {"studio": "gemini-x"}})
    assert modeles_pour("studio", ["a", "gemini-x"]) == ["gemini-x", "a"] and modeles_pour("agent_pc", ["a"]) == ["a"]
