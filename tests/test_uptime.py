"""« Depuis combien de temps le PC est allumé ? » : durée depuis le démarrage de Windows."""
import asyncio
import time

import pytest

pytest.importorskip("pyautogui")
psutil = pytest.importorskip("psutil")
from plugins import system_resolver as sr  # noqa: E402


def _demander(monkeypatch, phrase, secondes):
    monkeypatch.setattr(psutil, "boot_time", lambda: time.time() - secondes)
    return asyncio.run(sr.traiter_infos_systeme(phrase))


@pytest.mark.parametrize("phrase", ["Depuis combien de temps le PC est allumé ?", "depuis quand le pc est allumé", "Quel est l'uptime ?",
                                    "le pc est allumé depuis combien de temps", "depuis combien de temps l'ordinateur tourne"])
def test_question_reconnue(monkeypatch, phrase):
    assert "allumé depuis" in _demander(monkeypatch, phrase, 3 * 3600 + 25 * 60)


@pytest.mark.parametrize("secondes,attendu", [(40, "moins d'une minute"), (60, "1 minute"), (25 * 60, "25 minutes"), (3600, "1 heure"),
                                             (3 * 3600 + 60, "3 heures et 1 minute"), (26 * 3600, "1 jour et 2 heures"),
                                             (50 * 3600 + 30 * 60, "2 jours et 2 heures")])
def test_duree_en_francais(monkeypatch, secondes, attendu):
    assert attendu in _demander(monkeypatch, "depuis combien de temps le pc est allumé", secondes)


@pytest.mark.parametrize("phrase", ["allume le pc", "depuis combien de temps tu me connais", "éteins la lumière", "depuis quand il pleut"])
def test_autres_phrases_ignorees(monkeypatch, phrase):
    assert _demander(monkeypatch, phrase, 3600) is None
