"""Quelles fenêtres sont JARVIS lui-même : son titre, pas toute page qui parle de lui."""
import pytest
pytest.importorskip("pyautogui")

from module import os_autopilot_agent as agent
from module.os_autopilot_agent import titre_de_jarvis


@pytest.mark.parametrize("titre,oui", [
    ("J.A.R.V.I.S", True), ("J.A.R.V.I.S - console", True), ("J.A.R.V.I.S — Opera", True), ("Administrateur : J.A.R.V.I.S", True),
    ("NeyorDEV/J.A.R.V.I.S: Intelligent voice assistant · GitHub - Opera", False),
    ("JARVIS : Explorateur de fichiers", False), ("main.py - JARVIS - Visual Studio Code", False), ("", False),
])
def test_titre_de_jarvis(titre, oui):
    assert titre_de_jarvis(titre) is oui


def test_le_terminal_qui_heberge_la_console_est_jarvis(monkeypatch):
    # Windows Terminal garde « cmd.exe » comme titre et n'est pas un parent de JARVIS
    monkeypatch.setattr(agent, "_hote_console", lambda: 4242)
    monkeypatch.setattr(agent.win32process, "GetWindowThreadProcessId", lambda h: (0, -1))
    monkeypatch.setattr(agent.win32gui, "GetWindowText", lambda h: "C:\WINDOWS\system32\cmd.exe ")
    assert agent.est_fenetre_jarvis(4242) is True
    assert agent.est_fenetre_jarvis(7) is False
