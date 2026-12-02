"""Mémoire vivante, tâche 6 : rejeu unique de l'existant (faits clé-valeur et échanges Chroma) dans la file d'extraction."""
from module.mv_base import Base
from module.mv_reprise import rejouer_existant

FAITS = {f"fait {i}": {"valeur": f"valeur {i}", "timestamp": "01/12/2026 10:00"} for i in range(16)}
DOCS = [{"id": "m1", "document": "Date: 2026-05-01 10:00:00\nUser: Clara habite à Lyon\nAssistant: Noté.", "metadata": {}}]


def _base(tmp_path):
    return Base(str(tmp_path / "mv.db"))


def test_reprise_enfile_les_faits_et_les_echanges(tmp_path):
    b = _base(tmp_path)
    assert rejouer_existant(b, faits=FAITS, souvenirs=DOCS) == 17
    textes = [x["texte"] for x in b.prochains(50)]
    assert "fait 3 : valeur 3" in textes
    assert "Utilisateur : Clara habite à Lyon\nJARVIS : Noté." in textes
    assert {x["source"] for x in b.prochains(50)} == {"reprise"}


def test_reprise_une_seule_fois(tmp_path):
    b = _base(tmp_path)
    rejouer_existant(b, faits=FAITS, souvenirs=DOCS)
    assert rejouer_existant(b, faits=FAITS, souvenirs=DOCS) == 0
    assert len(b.prochains(50)) == 17


def test_reprise_sans_chroma_ne_casse_pas(tmp_path):
    b = _base(tmp_path)

    def casse():
        raise RuntimeError("chroma absent")
    assert rejouer_existant(b, faits=FAITS, souvenirs=casse) == 16
