"""Demandes courantes qui partaient au mauvais endroit (audit des fonctions, 16/12/2026). Aucun effet réel."""
import pytest

from module import macros


@pytest.mark.parametrize("phrase", ["quand je dis mode cinéma baisse le volume", "quand je dis mode cinéma, baisse le volume"])
def test_macro_avec_ou_sans_virgule(phrase):
    statut, macro = macros.analyser_creation(phrase)
    assert statut == "ok" and macro["nom"] == "mode cinema" and len(macro["etapes"]) == 1


@pytest.mark.parametrize("phrase,ville", [("météo à lyon", "Lyon"), ("quel temps fait-il à Tokyo demain", "Tokyo"),
                                          ("quel temps fait-il", None), ("est-ce qu'il va pleuvoir ce soir", None),
                                          ("quelle météo pour demain", None), ("météo en soirée", None)])
def test_meteo_d_une_autre_ville(monkeypatch, phrase, ville):
    pytest.importorskip("websockets")   # CI : aucune dépendance de l'application
    import asyncio
    import builtins

    import module.globe_local as gl
    import module.weather_music_service as ws
    from plugins import dom_controller_resolver as dom

    demandees = []

    async def lieu(nom, strict=False):
        return {"lat": 1.0, "lon": 2.0}

    async def previsions(lat, lon, nom):
        demandees.append(nom)
        return None

    async def rien(*a, **k):
        return None

    monkeypatch.setattr(builtins, "send_web_action", rien, raising=False)
    monkeypatch.setattr(dom, "_action", rien)
    monkeypatch.setattr(gl, "_lieu_fiable", lieu)
    monkeypatch.setattr(ws, "get_forecast", previsions)
    monkeypatch.setattr(ws, "diffuser_prevision", rien)
    asyncio.run(dom.resoudre_dom_hud(phrase))
    assert demandees == ([ville] if ville else [])
