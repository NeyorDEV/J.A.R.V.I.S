"""Quelles fenêtres sont JARVIS lui-même : son titre, pas toute page qui parle de lui."""
import pytest

from module.os_autopilot_agent import titre_de_jarvis


@pytest.mark.parametrize("titre,oui", [
    ("J.A.R.V.I.S", True), ("J.A.R.V.I.S - console", True), ("J.A.R.V.I.S — Opera", True), ("Administrateur : J.A.R.V.I.S", True),
    ("NeyorDEV/J.A.R.V.I.S: Intelligent voice assistant · GitHub - Opera", False),
    ("JARVIS : Explorateur de fichiers", False), ("main.py - JARVIS - Visual Studio Code", False), ("", False),
])
def test_titre_de_jarvis(titre, oui):
    assert titre_de_jarvis(titre) is oui
