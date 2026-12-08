"""Les cadres tiennent à la fenêtre regardée : cliquer ailleurs (HUD, autre écran) ne les efface pas."""
import pytest
pytest.importorskip("win32gui")
import win32gui

from module import ecran_contexte as E


@pytest.mark.parametrize("reduite,existe,titre", [(False, True, "Dépôt – Opera"), (True, True, ""), (False, False, "")])
def test_observer_fenetre(monkeypatch, reduite, existe, titre):
    monkeypatch.setattr(win32gui, "GetForegroundWindow", lambda: 999)   # une autre fenêtre est devant
    monkeypatch.setattr(win32gui, "IsWindow", lambda h: existe)
    monkeypatch.setattr(win32gui, "IsIconic", lambda h: reduite)
    monkeypatch.setattr(win32gui, "GetWindowText", lambda h: "Dépôt – Opera")
    monkeypatch.setattr(win32gui, "GetWindowRect", lambda h: (0, 0, 800, 600))
    assert E._observer_fenetre(7) == ((0, 0, 800, 600), titre, False)
