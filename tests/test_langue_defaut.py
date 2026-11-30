"""Langue par défaut (core/i18n.py) : anglais pour une nouvelle installation, français pour une installation déjà en service, et jamais de retour au français après l'assistant de premier lancement."""
import json

from core import i18n


def _config(monkeypatch, tmp_path, contenu=None):
    chemin = tmp_path / "config_langue.json"
    if contenu is not None:
        chemin.write_text(json.dumps(contenu), encoding="utf-8")
    monkeypatch.setattr(i18n, "_CONFIG", str(chemin))
    return chemin


def test_nouvelle_installation_en_anglais(monkeypatch, tmp_path):
    _config(monkeypatch, tmp_path)   # aucun fichier
    assert i18n._lire_langue() == "en"
    _config(monkeypatch, tmp_path, {"mic_device_index": 1})   # fichier sans « assistant_termine »
    assert i18n._lire_langue() == "en"


def test_installation_existante_garde_le_francais(monkeypatch, tmp_path):
    _config(monkeypatch, tmp_path, {"assistant_termine": True, "user_name": "Neyor"})
    assert i18n._lire_langue() == "fr"


def test_la_langue_enregistree_prime(monkeypatch, tmp_path):
    _config(monkeypatch, tmp_path, {"langue": "fr"})
    assert i18n._lire_langue() == "fr"
    _config(monkeypatch, tmp_path, {"langue": "en", "assistant_termine": True})
    assert i18n._lire_langue() == "en"
    _config(monkeypatch, tmp_path, {"langue": "klingon"})
    assert i18n._lire_langue() == "en"   # valeur inconnue : comme pour une nouvelle installation


def test_la_langue_est_figee_au_premier_demarrage(monkeypatch, tmp_path):
    chemin = _config(monkeypatch, tmp_path)
    monkeypatch.setattr(i18n, "_langue", i18n._lire_langue())
    i18n.figer_langue_initiale()
    assert json.loads(chemin.read_text(encoding="utf-8"))["langue"] == "en"
    # l'assistant de premier lancement enregistre ses réponses sans la clé : la langue ne repasse pas en français
    cfg = json.loads(chemin.read_text(encoding="utf-8"))
    cfg["assistant_termine"] = True
    chemin.write_text(json.dumps(cfg), encoding="utf-8")
    assert i18n._lire_langue() == "en"


def test_figer_ne_touche_pas_a_une_langue_deja_choisie(monkeypatch, tmp_path):
    chemin = _config(monkeypatch, tmp_path, {"langue": "fr", "x": 1})
    monkeypatch.setattr(i18n, "_langue", "en")
    i18n.figer_langue_initiale()
    assert json.loads(chemin.read_text(encoding="utf-8")) == {"langue": "fr", "x": 1}
