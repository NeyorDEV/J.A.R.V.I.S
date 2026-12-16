"""Annulation commune : vrais fichiers temporaires."""
from core import annulation
from module import file_manager


def test_renommage_puis_deplacement_annules(tmp_path):
    annulation.vider()
    (tmp_path / "a.txt").write_text("x")
    assert file_manager.changer_nom_fichier("a.txt", "b.txt", str(tmp_path))[0]
    assert file_manager.transferer_fichier("b.txt", "rangé", str(tmp_path))[0]
    assert "b.txt" in annulation.annuler() and (tmp_path / "b.txt").exists()
    annulation.annuler()
    assert (tmp_path / "a.txt").exists() and not annulation.disponible()


def test_tri_annule_en_une_fois(tmp_path, monkeypatch):
    monkeypatch.setattr(file_manager, "_tri_interdit", lambda c: None)   # le dossier temporaire est sous AppData
    annulation.vider()
    for n in ("a.txt", "b.png"):
        (tmp_path / n).write_text("x")
    assert file_manager.classer_par_type(str(tmp_path))[0]
    assert not (tmp_path / "a.txt").exists()
    annulation.annuler()
    assert (tmp_path / "a.txt").exists() and (tmp_path / "b.png").exists()


def test_n_ecrase_jamais(tmp_path):
    annulation.vider()
    (tmp_path / "a.txt").write_text("ancien")
    file_manager.changer_nom_fichier("a.txt", "b.txt", str(tmp_path))
    (tmp_path / "a.txt").write_text("neuf")
    assert "pas pu" in annulation.annuler() and (tmp_path / "a.txt").read_text() == "neuf"
