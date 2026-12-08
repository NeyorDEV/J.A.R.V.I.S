"""Applications personnalisées des Paramètres (custom_apps) : ajoutées au catalogue de lancement, retirées au rechargement."""
import json
import os

import pytest

from controller import app_launcher as L


def _config(monkeypatch, tmp_path, apps):
    f = tmp_path / "jarvis_config.json"
    f.write_text(json.dumps({"custom_apps": apps}), encoding="utf-8")
    vrai_open = open
    monkeypatch.setattr("builtins.open", lambda p, *a, **k: vrai_open(f if str(p).endswith("jarvis_config.json") else p, *a, **k))


@pytest.mark.skipif(os.name != "nt", reason="chemins Windows")
def test_app_perso_ajoutee_puis_retiree(monkeypatch, tmp_path):
    _config(monkeypatch, tmp_path, [{"id": "monjeu", "label": "Mon Jeu", "exe_path": r"D:\Jeux\monjeu.exe"}])
    L._charger_custom_apps()
    assert L._APPS_CATALOGUE["mon jeu"] == {"label": "Mon Jeu", "noms": ["monjeu.exe"], "hints": [r"D:\Jeux\monjeu.exe"]}
    _config(monkeypatch, tmp_path, [])
    L._charger_custom_apps()
    assert "mon jeu" not in L._APPS_CATALOGUE


def test_app_integree_reste_prioritaire(monkeypatch, tmp_path):
    avant = dict(L._APPS_CATALOGUE["chrome"])
    _config(monkeypatch, tmp_path, [{"label": "Chrome", "exe_path": r"D:\faux\chrome.exe"}])
    L._charger_custom_apps()
    assert L._APPS_CATALOGUE["chrome"] == avant


def test_nom_de_projet_en_double_garde_le_dernier_mot(tmp_path):
    from module.studio_projets import Projets
    p = Projets.__new__(Projets)
    p.racine = str(tmp_path)
    p._demarrer_suivi = lambda *a: None
    assert p.creer("fais-moi un script qui compte les mots") == "fais-moi-un-script-qui-compte-les-mots"
    assert p.creer("fais-moi un script qui compte les mots") == "fais-moi-un-script-qui-compte-les-mots-2"
