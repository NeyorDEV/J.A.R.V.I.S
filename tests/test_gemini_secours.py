"""Crédit Gemini épuisé : annonce claire, et l'écran analysé par Groq en secours."""
import pytest

pytest.importorskip("PIL")

import asyncio
import json

from PIL import Image

from core import credit_gemini
from module import vision_secours


class Erreur(Exception):
    code = 402


def test_reconnait_le_credit_epuise_seulement():
    assert credit_gemini.est_epuise(Erreur("402 RESOURCE_EXHAUSTED. Your prepayment credits are depleted."))
    assert not credit_gemini.est_epuise(RuntimeError("429 You exceeded your current quota"))


def test_annonce_une_seule_fois(monkeypatch):
    dit, cartes = [], []
    monkeypatch.setattr(credit_gemini, "_derniere", None)
    monkeypatch.setattr(credit_gemini, "_dire", dit.append)
    monkeypatch.setattr(credit_gemini, "signaler_panne", lambda *a, **k: cartes.append(a))
    for _ in range(3):
        credit_gemini.noter(Erreur("prepayment credits are depleted"))
    credit_gemini.noter(RuntimeError("autre"))
    assert len(dit) == 1 and len(cartes) == 1 and "crédit" in dit[0]


def test_les_cadres_sont_ramenes_a_l_image_non_carree():
    brut = json.dumps({"reponse": "ok", "cadres": [{"boite": [450, 600, 530, 900], "legende": "x"}]})
    assert json.loads(vision_secours.recadrer(brut, 1000, 600))["cadres"][0]["boite"] == [750, 600, 883, 900]


def test_texte_libre_inchange():
    assert vision_secours.recadrer("C'est une erreur 404.", 1000, 600) == "C'est une erreur 404."


def test_sans_groq_pas_de_secours(monkeypatch):
    monkeypatch.setattr(vision_secours.shared, "groq_client", None)
    assert asyncio.run(vision_secours.analyser("q", Image.new("RGB", (20, 10)))) is None


def test_envoie_une_image_carree_a_groq(monkeypatch):
    vus = {}

    class Client:
        class chat:
            class completions:
                @staticmethod
                def create(**k):
                    vus.update(k)
                    message = type("M", (), {"content": "<think>hum</think> Réponse"})
                    return type("R", (), {"choices": [type("C", (), {"message": message})]})

    monkeypatch.setattr(vision_secours.shared, "groq_client", Client)
    assert asyncio.run(vision_secours.analyser("q", Image.new("RGB", (20, 10)))) == "Réponse"
    assert vus["model"] == vision_secours.MODELE
