"""« regarde la fenêtre YouTube », « analyse Discord », « regarde le HUD ». Aucune vraie fenêtre."""
import asyncio

import pytest
pytest.importorskip("cv2")

from module import ecran_contexte as E
from module import ecran_session as S
from plugins import ecran_resolver as R

HUD, CONSOLE, YT, DISCORD, CODE = 1, 2, 3, 4, 5
OUVERTES = [(HUD, "J.A.R.V.I.S", True), (CONSOLE, "J.A.R.V.I.S - console", True),
            (YT, "Ma vidéo - YouTube - Opera", False), (DISCORD, "#général | Serveur - Discord", False),
            (CODE, "main.py - JARVIS - Visual Studio Code", False)]


@pytest.mark.parametrize("phrase,attendu", [
    ("regarde mon écran et analyse la fenêtre youtube ouverte", (YT, "youtube")),
    ("regarde mon écran et analyse discord", (DISCORD, "discord")),
    ("regarde la fenêtre code", (CODE, "code")),
    ("regarde le HUD", (HUD, "le HUD")),
    ("jarvis regarde jarvis", (HUD, "le HUD")),
    ("regarde la fenêtre spotify", (None, "spotify")),
    ("jarvis regarde mon écran", (None, None)),                 # le mot d'éveil ne désigne aucune fenêtre
    ("regarde mon écran, l'erreur dans le code", (None, None)),
    ("explique cette fenêtre", (None, None)),
])
def test_choisir_par_nom(phrase, attendu):
    assert E.choisir_par_nom(E.norm(phrase), OUVERTES) == attendu


def test_depot_github_dont_le_titre_ne_dit_pas_github():
    ouvertes = [(7, "NeyorDEV/J.A.R.V.I.S: Intelligent voice assistant. Python + TypeScript. – Opera", False)]
    assert E.choisir_par_nom("regarde la fenetre github", ouvertes) == (7, "github")


@pytest.mark.parametrize("phrase", ["regarde la fenêtre youtube", "regarde le hud", "jarvis regarde ma fenêtre discord"])
def test_analyse_reconnait_la_fenetre_nommee(phrase):
    assert E.analyser(E.norm(phrase))[0] == "annoter"


def _doubles(monkeypatch, ouvertes=OUVERTES):
    vus = {}
    monkeypatch.setattr(E, "_observateur", lambda: None)
    monkeypatch.setattr(E, "_ouvertes", lambda: ouvertes)
    monkeypatch.setattr(E, "_imprimer", lambda h: vus.setdefault("capture", h))
    monkeypatch.setattr(E, "_premier_plan", lambda h: vus.setdefault("devant", h))
    monkeypatch.setattr(E, "_observer_fenetre", lambda h: ((0, 0, 800, 600), dict((a, b) for a, b, _ in ouvertes)[h], False))
    monkeypatch.setattr(E, "_mettre_devant", lambda ecran=None: pytest.fail("fenêtre nommée : pas de choix automatique"))
    monkeypatch.setattr(E, "_capturer", lambda rect, jarvis: vus.setdefault("capture", (rect, jarvis)))
    monkeypatch.setattr(S, "session", lambda: None)

    async def faux(prompt, image, rapide=False):
        vus["prompt"] = prompt
        return "Vu."

    monkeypatch.setattr(E, "_interroger", faux)
    return vus


@pytest.mark.parametrize("phrase,hwnd", [("regarde la fenêtre youtube", YT), ("regarde le hud", HUD)])
def test_la_fenetre_nommee_passe_devant_et_est_capturee(monkeypatch, phrase, hwnd):
    vus = _doubles(monkeypatch)
    assert asyncio.run(R.resoudre_ecran(phrase)) == "Vu."
    assert vus["devant"] == hwnd and vus["capture"] == hwnd


def test_fenetre_introuvable_ne_capture_rien(monkeypatch):
    vus = _doubles(monkeypatch)
    rep = asyncio.run(R.resoudre_ecran("regarde la fenêtre spotify"))
    assert "spotify" in rep and "capture" not in vus and "devant" not in vus


def test_fenetre_nommee_sensible_refusee(monkeypatch):
    vus = _doubles(monkeypatch, ouvertes=[(9, "Coffre - Bitwarden", False)])
    assert "sensible" in asyncio.run(R.resoudre_ecran("regarde mon écran et analyse bitwarden"))
    assert "capture" not in vus
