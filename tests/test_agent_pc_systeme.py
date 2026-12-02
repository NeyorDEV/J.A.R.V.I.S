"""Agent PC, tâche 2 : le faux bureau et le vrai système (sur un dossier temporaire seulement)."""
import os

import pytest

# CI minimale (pytest, requests, defusedxml seulement) : sans les dépendances de l'appli, ces tests s'ignorent
pytest.importorskip("google.genai")
pytest.importorskip("chess")

from agent_pc_faux import FauxSysteme
from module.agent_pc_systeme import SystemeReel


# ── faux bureau ──
def test_faux_deplacer_puis_lister():
    s = FauxSysteme({"C:\\a\\f.txt": "x"}, dossiers=["C:\\b"])
    s.deplacer("C:\\a\\f.txt", "C:\\b")
    assert [e["nom"] for e in s.lister("C:\\b")] == ["f.txt"] and s.lister("C:\\a") == []


def test_faux_corbeille_garde_le_contenu():
    s = FauxSysteme({"C:\\a\\f.txt": "précieux"})
    s.corbeille("C:\\a\\f.txt")
    assert "C:\\a\\f.txt" not in s.fichiers and s.corbeille_contenu["C:\\a\\f.txt"] == "précieux"


def test_faux_lire_coupe_a_max_car():
    assert FauxSysteme({"C:\\a\\f.txt": "abcdef"}).lire("C:\\a\\f.txt", 3) == "abc"


# ── vrai système, dossier temporaire seulement ──
@pytest.fixture
def reel():
    return SystemeReel()


def test_reel_fichiers(tmp_path, reel):
    d = str(tmp_path / "Été café")
    reel.creer_dossier(d)
    f = os.path.join(d, "note.txt")
    reel.ecrire(f, "bonjour é")
    assert reel.lire(f) == "bonjour é"
    assert [e["nom"] for e in reel.lister(d)] == ["note.txt"]
    reel.copier(f, os.path.join(d, "copie.txt"))
    reel.renommer(os.path.join(d, "copie.txt"), "autre.txt")
    assert sorted(e["nom"] for e in reel.lister(d)) == ["autre.txt", "note.txt"]
    assert reel.chercher(str(tmp_path), "autre") == [os.path.join(d, "autre.txt")]
    reel.deplacer(os.path.join(d, "autre.txt"), str(tmp_path))
    assert os.path.exists(str(tmp_path / "autre.txt")) and not os.path.exists(os.path.join(d, "autre.txt"))


def test_reel_corbeille_retire_le_fichier(tmp_path, reel):
    f = str(tmp_path / "jetable.txt")
    reel.ecrire(f, "x")
    reel.corbeille(f)
    assert not os.path.exists(f)


def test_reel_lire_coupe(tmp_path, reel):
    f = str(tmp_path / "long.txt")
    reel.ecrire(f, "a" * 100)
    assert len(reel.lire(f, 10)) == 10


def test_reel_lecture_seule_des_fenetres_et_de_l_info(reel):
    assert isinstance(reel.fenetres(), list) and isinstance(reel.processus(), list)
    assert {"systeme", "memoire_go", "disques"} <= set(reel.info())


def test_reel_powershell_lecture(reel):
    assert "20" in reel.powershell("Get-Date -Format yyyy")


def test_reel_ouvrir_applis_inconnue_rend_faux(reel):
    assert reel.ouvrir("application-qui-n-existe-pas-xyz") is False
    assert reel.fermer("application-qui-n-existe-pas-xyz") is False
