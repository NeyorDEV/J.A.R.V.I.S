"""Toute phrase de la palette de commandes (hud/aide_commandes.ts) figure dans tools/banc_routage/reference_palette.json.
Rapide : le vrai passage dans la chaîne de resolvers est dans test_banc_routage.py (JARVIS_BANC=1)."""
import json
import os
import sys

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "banc_routage")
sys.path.insert(0, DOSSIER)
import phrases_palette as pp  # noqa: E402


def test_la_palette_est_lisible():
    assert len(pp.extraire()) > 300


def test_chaque_phrase_de_la_palette_a_sa_reference():
    with open(pp.REFERENCE, encoding="utf-8") as f:
        reference = json.load(f)
    manquantes = [p for p in pp.extraire() if p not in reference]
    assert not manquantes, f"{len(manquantes)} phrases sans référence, ex. {manquantes[:3]} : python tools/banc_routage/phrases_palette.py"
