"""Mémoire vivante, tâche 5 : les sources du lot 1 (conversations, faits dits) alimentent la file ; la base est sauvegardée."""
import os

import pytest

# CI minimale (pytest, requests, defusedxml seulement) : sans les dépendances de l'appli, ces tests s'ignorent
pytest.importorskip("chromadb")

import core.shared as shared
from module import mv_extraction
from module.mv_base import Base


class FauxTravailleur:
    def __init__(self):
        self.echanges, self.faits = [], []

    def enfiler_echange(self, user, assistant, source="conversation"):
        self.echanges.append((user, assistant, source))

    def enfiler_fait(self, cle, valeur):
        self.faits.append((cle, valeur))


@pytest.fixture
def faux(monkeypatch):
    f = FauxTravailleur()
    monkeypatch.setattr(mv_extraction, "travailleur", f)
    monkeypatch.setattr(shared, "ACTIVE_SPEAKER", "neyor", raising=False)
    import module.vector_memory as vm
    monkeypatch.setattr(vm, "_get_collection", lambda: None)   # pas de Chroma dans les tests
    return f


def test_ajouter_souvenir_enfile_un_echange(faux):
    import module.vector_memory as vm
    vm.ajouter_souvenir("Clara travaille sur le cortex", "Bien noté, c'est un beau projet.")
    assert faux.echanges == [("Clara travaille sur le cortex", "Bien noté, c'est un beau projet.", "conversation")]


def test_echange_exclu_n_est_pas_enfile(faux):
    import module.vector_memory as vm
    vm.ajouter_souvenir("mets de la musique", "Voilà.")
    assert faux.echanges == []


def test_voix_invitee_n_est_pas_enfilee(faux, monkeypatch):
    import module.vector_memory as vm
    monkeypatch.setattr(shared, "ACTIVE_SPEAKER", "guest", raising=False)
    vm.ajouter_souvenir("Clara travaille sur le cortex", "Bien noté.")
    assert faux.echanges == []


def test_noter_en_memoire_enfile_le_fait(faux, monkeypatch, tmp_path):
    import module.memory_manager as mm
    monkeypatch.setattr(mm, "MEMOIRE_FILE", str(tmp_path / "m.json"))
    mm.noter_en_memoire("couleur préférée", "bleu")
    assert faux.faits == [("couleur préférée", "bleu")]


def test_sans_travailleur_rien_ne_casse(monkeypatch, tmp_path):
    import module.memory_manager as mm
    import module.vector_memory as vm
    monkeypatch.setattr(mv_extraction, "travailleur", None)
    monkeypatch.setattr(shared, "ACTIVE_SPEAKER", "neyor", raising=False)
    monkeypatch.setattr(vm, "_get_collection", lambda: None)
    monkeypatch.setattr(mm, "MEMOIRE_FILE", str(tmp_path / "m.json"))
    vm.ajouter_souvenir("Clara travaille sur le cortex", "Bien noté.")
    mm.noter_en_memoire("a", "b")


def test_travailleur_enfiler_fait(tmp_path):
    b = Base(str(tmp_path / "mv.db"))
    mv_extraction.Travailleur(b).enfiler_fait("couleur préférée", "bleu")
    assert b.prochains(5)[0]["texte"] == "couleur préférée : bleu" and b.prochains(5)[0]["source"] == "fait"


def test_sauvegarde_inclut_la_base(tmp_path):
    from core import sauvegarde
    Base(str(tmp_path / "memoire_vivante.db")).upsert_entite("Clara", "personne")
    cible = tmp_path / "copie"
    assert "memoire_vivante.db" in sauvegarde._copier(str(tmp_path), str(cible))
    assert os.path.isfile(cible / "memoire_vivante.db")
    assert Base(str(cible / "memoire_vivante.db")).trouver_entites("clara")
