"""Modification d'image (module/image_generator.py) par Nano Banana 3 : faux client, aucun appel payant."""
import base64
from types import SimpleNamespace

import pytest

pytest.importorskip("PIL")
pytest.importorskip("google.genai")

from PIL import Image

from core import usage_llm
from module import image_generator


def test_modification(monkeypatch, tmp_path):
    appels, notes = [], []

    class Client:
        def __init__(self, **_):
            self.interactions = SimpleNamespace(create=self.create)

        def create(self, **kw):
            appels.append(kw)
            return SimpleNamespace(output_image=SimpleNamespace(data=base64.b64encode(b"neuf").decode(), mime_type="image/png"))

    import google.genai
    monkeypatch.setattr(google.genai, "Client", Client)
    monkeypatch.setattr(usage_llm, "compteur", lambda: SimpleNamespace(noter=lambda *a: notes.append(a) or []))
    chemin = tmp_path / "a.jpg"
    Image.new("RGB", (4, 4)).save(chemin)
    resultat = image_generator.modifier_image_ia(str(chemin), "ajoute de la neige")
    assert resultat == "data:image/png;base64," + base64.b64encode(b"neuf").decode()
    assert appels[0]["model"] == "gemini-nano-banana-3"
    assert appels[0]["input"][0] == {"type": "text", "text": "ajoute de la neige"} and appels[0]["input"][1]["mime_type"] == "image/png"
    assert notes == [("gemini-nano-banana-3", 0, 1120)]


def test_prix_connu():
    assert usage_llm.cout_usd(usage_llm.prix_modele("gemini-nano-banana-3"), 0, 1120) == pytest.approx(0.0336)
