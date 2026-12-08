"""Annotation d'écran : image réduite et réflexion courte pour Gemini ; les autres analyses d'écran restent inchangées."""
import pytest

pytest.importorskip("PIL")

import asyncio

from PIL import Image

from core import ai_clients
from module import ecran_contexte as E


class _Client:
    def __init__(self):
        self.aio, self.models, self.vus = self, self, []

    async def generate_content(self, **k):
        self.vus.append(k)
        return type("R", (), {"text": "ok"})()


def _envoyer(monkeypatch, image, **k):
    client = _Client()
    monkeypatch.setattr(ai_clients, "client_gemini", client)
    assert asyncio.run(E._interroger("p", image, **k)) == "ok"
    return client.vus[0]


def test_rapide_reduit_l_image_et_la_reflexion(monkeypatch):
    original = Image.new("RGB", (2560, 1400))
    vu = _envoyer(monkeypatch, original, rapide=True)
    lg, ht = vu["contents"][1].size
    assert lg * ht <= 1600 * 900 and abs(lg / ht - 2560 / 1400) < 0.01
    assert vu["config"].thinking_config.thinking_level.value.lower() == "low"
    assert original.size == (2560, 1400)   # le suivi des cadres compare à l'image d'origine


def test_rapide_ne_grossit_pas_une_petite_image(monkeypatch):
    assert _envoyer(monkeypatch, Image.new("RGB", (800, 600)), rapide=True)["contents"][1].size == (800, 600)


def test_sans_rapide_rien_ne_change(monkeypatch):
    vu = _envoyer(monkeypatch, Image.new("RGB", (2560, 1400)))
    assert vu["contents"][1].size == (2560, 1400) and vu.get("config") is None


def test_panne_du_serveur_reessaie_avec_le_modele_leger(monkeypatch):
    from google.genai import errors

    class Panne(_Client):
        async def generate_content(self, **k):
            if not self.vus:
                self.vus.append(k)
                raise errors.ServerError(503, {"error": {"message": "overloaded", "status": "UNAVAILABLE"}})
            return await super().generate_content(**k)

    client = Panne()
    monkeypatch.setattr(ai_clients, "client_gemini", client)
    assert asyncio.run(E._interroger("p", Image.new("RGB", (800, 600)), rapide=True)) == "ok"
    assert client.vus[1]["model"] == E.MODELE_RELECTURE and client.vus[1].get("config") is None
