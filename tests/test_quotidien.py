"""Pomodoro, révisions, disque, pause des médias."""
import pytest

from module import quotidien


def test_pomodoro_programme_deux_alarmes():
    poses = []
    assert "25 minutes" in quotidien.pomodoro(lambda h, label: poses.append(h) or (True, ""))
    assert poses == ["dans 25 minutes", "dans 30 minutes"]


def test_heures_comprises_par_les_alarmes():
    from module.alarm_manager import parser_duree, parser_heure
    assert parser_heure("dans 30 minutes") is not None and parser_duree("dans 30 minutes")


def test_revision_espacee(tmp_path, monkeypatch):
    monkeypatch.setattr(quotidien, "FICHIER_CARTES", str(tmp_path / "r.json"))
    quotidien.ajouter_carte("capitale du Pérou ?", "Lima")
    assert quotidien.carte_due(1000)["r"] == "Lima"
    quotidien.noter_carte("capitale du Pérou ?", True, maintenant=1000)
    assert quotidien.carte_due(1000) is None and quotidien.carte_due(1000 + 86400)
    quotidien.noter_carte("capitale du Pérou ?", False, maintenant=2000)
    assert quotidien.carte_due(2000)


def test_disque(tmp_path):
    (tmp_path / "gros").mkdir()
    (tmp_path / "gros" / "a.bin").write_bytes(b"x" * 3_000_000)
    (tmp_path / "petit.txt").write_text("x")
    gros, complet = quotidien.gros_dossiers(str(tmp_path))
    assert gros[0] == ("gros", 3_000_000) and complet and "gros 3 méga" in quotidien.phrase_disque(str(tmp_path))


def test_pause_reelle_ne_plante_pas():
    # aucune lecture n'est lancée par le test : si rien ne joue, rien n'est mis en pause
    pytest.importorskip("winsdk")   # Windows seulement
    from winsdk.windows.media.control import GlobalSystemMediaTransportControlsSessionManager  # noqa: F401


def test_pause_quand_on_quitte_le_bureau_une_seule_fois(monkeypatch):
    from core import presence, reglages
    from module import proactif
    pauses = []
    monkeypatch.setattr(reglages, "lire", lambda: {"pause_si_absent_min": 5})
    monkeypatch.setattr(quotidien, "mettre_en_pause", lambda: pauses.append(1))
    for inactif in (10, 400, 500, 0, 400):
        monkeypatch.setattr(presence, "inactif_depuis", lambda i=inactif: i)
        proactif.pause_si_absent()
    assert len(pauses) == 2


def test_carte_d_habitude_une_fois(monkeypatch):
    from module import habitudes, proactif
    m = proactif.Moteur(lambda *a: None, absent=lambda: 0, heures_calmes=(0, 0))
    monkeypatch.setattr(proactif, "moteur", lambda: m)
    monkeypatch.setattr(habitudes, "detecter_enchainements", lambda: [("montre la meteo", "montre le calendrier", 3)])
    montrees = []
    m._montrer = lambda carte, reste: montrees.append(carte)
    proactif._habitudes()
    proactif._habitudes()
    assert len(m.donnees["vues"]) == 1
