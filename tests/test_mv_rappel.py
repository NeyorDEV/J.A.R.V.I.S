"""Mémoire vivante, tâche 4 : rappel par voisinage d'entité, ajouté au rappel Chroma sans jamais le casser."""
import asyncio

import pytest

# CI minimale (pytest, requests, defusedxml seulement) : sans les dépendances de l'appli, ces tests s'ignorent
pytest.importorskip("chromadb")

from module.mv_base import Base
from module.mv_rappel import composer


def _base(tmp_path):
    b = Base(str(tmp_path / "mv.db"))
    c, p = b.upsert_entite("Clara", "personne"), b.upsert_entite("Cortex", "projet")
    b.ajouter_fait("Clara teste le cortex", [c, p], "conversation")
    b.ajouter_relation(c, "travaille sur", p, "conversation")
    return b


def test_bloc_contient_faits_et_relations(tmp_path):
    bloc, noms = composer(_base(tmp_path), "on en est où avec Clara ?")
    assert noms == ["Clara"]
    assert "MÉMOIRE VIVANTE" in bloc and "Clara (personne)" in bloc and "Clara teste le cortex" in bloc and "travaille sur Cortex" in bloc


def test_relation_entrante_dite_dans_l_autre_sens(tmp_path):
    bloc, _ = composer(_base(tmp_path), "parle-moi du cortex")
    assert "Clara travaille sur" in bloc or "(de) Clara" in bloc or "Clara — travaille sur" in bloc


def test_aucune_entite_renvoie_vide(tmp_path):
    assert composer(_base(tmp_path), "quelle heure est-il") == ("", [])


def test_limites_de_taille(tmp_path):
    b = Base(str(tmp_path / "gros.db"))
    c = b.upsert_entite("Clara", "personne")
    for i in range(50):
        b.ajouter_fait(f"fait numéro {i} " + "mot " * 30, [c], "conversation", horodatage=i)
    bloc, _ = composer(b, "Clara")
    assert len(bloc) <= 1200


def test_usage_est_note(tmp_path):
    b = _base(tmp_path)
    composer(b, "Clara")
    assert b._un("SELECT usages FROM entites WHERE nom='Clara'")[0] == 1


@pytest.fixture
def vm(monkeypatch):
    import module.vector_memory as vm
    monkeypatch.setattr(vm, "_prechargee", None)
    monkeypatch.setattr(vm, "rechercher_souvenirs", lambda texte, *a, **k: "\n[SOUVENIRS DU PASSÉ RETROUVÉS]\nX\n")
    return vm


def test_souvenirs_async_ajoute_le_bloc(tmp_path, vm, monkeypatch):
    monkeypatch.setattr(vm, "_base_vivante", _base(tmp_path))
    r = asyncio.run(vm.souvenirs_async("Clara ?"))
    assert "SOUVENIRS DU PASSÉ" in r and "MÉMOIRE VIVANTE" in r


def test_sans_base_le_resultat_chroma_est_inchange(vm, monkeypatch):
    monkeypatch.setattr(vm, "_base_vivante", None)
    assert asyncio.run(vm.souvenirs_async("Clara ?")) == "\n[SOUVENIRS DU PASSÉ RETROUVÉS]\nX\n"


def test_erreur_du_rappel_vivant_ne_casse_pas_chroma(vm, monkeypatch):
    class Casse:
        def trouver_entites(self, texte):
            raise RuntimeError("base cassée")
    monkeypatch.setattr(vm, "_base_vivante", Casse())
    assert asyncio.run(vm.souvenirs_async("Clara ?")) == "\n[SOUVENIRS DU PASSÉ RETROUVÉS]\nX\n"


def test_relation_deja_dite_par_un_fait_n_est_pas_repetee(tmp_path):
    b = Base(str(tmp_path / "dup.db"))
    c, l = b.upsert_entite("Clara", "personne"), b.upsert_entite("Lyon", "lieu")
    b.ajouter_fait("Clara habite à Lyon", [c, l], "conversation")
    b.ajouter_relation(c, "habite à", l, "conversation")
    bloc, _ = composer(b, "Clara")
    assert bloc.count("Clara habite à Lyon") == 1
