"""Chaque sous-catégorie du cylindre a une commande au clic (sinon « sous-catégorie catégorie » part à l'IA)."""
import os
import re

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "interfaces", "frontend", "src")


def _lire(*chemin):
    with open(os.path.join(SRC, *chemin), encoding="utf-8") as f:
        return f.read()


def test_toutes_les_sous_categories_ont_une_commande():
    themes, menu = _lire("cylindre_themes.ts"), _lire("hud", "menu_roue.ts")
    morceaux = re.split(r'\{ nom: "([^"]+)",', themes.split("CATEGORIES: Categorie[] = [")[1])[1:]
    sous = [f"{cat}|{nom}" for cat, bloc in zip(morceaux[::2], morceaux[1::2]) for nom in re.findall(r'\bs\("([^"]+)"', bloc)]
    assert len(sous) > 120
    assert [c for c in sous if f'"{c}":' not in menu] == []


def test_les_phrases_du_clic_repondent_sans_rien_lancer():
    import asyncio

    from core import annulation
    from plugins import annulation_resolver, video_resolver
    annulation.vider()
    assert "rien" in asyncio.run(annulation_resolver.resoudre_annulation("annule la dernière action")).lower()
    assert asyncio.run(annulation_resolver.resoudre_annulation("annule")) is None
    assert "de quoi" in asyncio.run(video_resolver.resoudre_video("crée une vidéo"))
