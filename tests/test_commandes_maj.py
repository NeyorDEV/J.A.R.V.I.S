"""« affiche / montre / cherche les mises à jour » ouvre le gestionnaire de mises à jour (et plus Chrome via le routeur d'intentions)."""
import asyncio
import os
import sys

import pytest

pytest.importorskip("edge_tts")   # le chargement des commandes locales tire la synthèse vocale : ignoré là où elle n'est pas installée (CI)
pytest.importorskip("pygame")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))


def _repond(texte):
    from module import commandes_locales as cl
    return str(asyncio.run(cl.traiter_commandes_locales(texte)))


def test_les_verbes_d_affichage_ouvrent_les_mises_a_jour():
    for t in ("affiche les mises à jour", "affiche les mises à jours", "montre-moi les mises à jour", "cherche les mises à jour"):
        assert "gestionnaire" in _repond(t), t


def test_la_vue_de_dieu_garde_son_propre_resolver():
    assert "gestionnaire" not in _repond("affiche les mises à jour de la vue de dieu")
