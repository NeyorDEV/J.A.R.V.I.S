"""« regarde mon écran de gauche / 2 / principal » : s'adapte au nombre d'écrans. Aucune vraie capture."""
import asyncio

import pytest
pytest.importorskip("cv2")

from module import ecran_contexte as E
from module import ecran_session as S
from plugins import ecran_resolver as R

G, M, D = (-1920, 0, 0, 1080), (0, 0, 1920, 1080), (1920, 0, 3840, 1080)
TROIS = [(M, True), (D, False), (G, False)]   # ordre de Windows, pas de gauche à droite
DEUX = [(M, True), (D, False)]
UN = [(M, True)]
EMPILES = [(M, True), ((0, -1080, 1920, 0), False)]


@pytest.mark.parametrize("phrase,choix,reste", [
    ("regarde mon ecran", None, "regarde mon ecran"),
    ("regarde mon ecran de gauche", "gauche", "regarde mon ecran"),
    ("regarde l'ecran du milieu", "milieu", "regarde l'ecran"),
    ("regarde mon ecran droit, l'erreur", "droite", "regarde mon ecran, l'erreur"),
    ("regarde mon ecran principal", "principal", "regarde mon ecran"),
    ("regarde mon ecran 2", 2, "regarde mon ecran"),
    ("regarde mon ecran numero trois", 3, "regarde mon ecran"),
    ("regarde mon deuxieme ecran", 2, "regarde mon ecran"),
    ("regarde mon ecran, l'erreur a gauche", None, "regarde mon ecran, l'erreur a gauche"),
    ("regarde mon ecran en bas il y a un bug", None, "regarde mon ecran en bas il y a un bug"),
])
def test_extraire_ecran(phrase, choix, reste):
    assert E.extraire_ecran(phrase) == (choix, reste)


@pytest.mark.parametrize("choix,ecrans,attendu", [
    ("gauche", TROIS, G), ("milieu", TROIS, M), ("droite", TROIS, D), ("principal", TROIS, M), (1, TROIS, G), (3, TROIS, D),
    ("gauche", DEUX, M), ("droite", DEUX, D), ("milieu", DEUX, None), (3, DEUX, None),
    ("gauche", UN, M), (1, UN, M), (2, UN, None),
    ("haut", EMPILES, (0, -1080, 1920, 0)), ("bas", EMPILES, M), ("gauche", EMPILES, None),
])
def test_rect_ecran(choix, ecrans, attendu):
    assert E.rect_ecran(choix, ecrans) == attendu


@pytest.mark.parametrize("phrase", ["regarde mon deuxième écran", "regarde mon écran de gauche", "regarde l'écran 3"])
def test_analyse_reconnait_l_ecran_nomme(phrase):
    assert E.analyser(E.norm(phrase))[0] == "annoter"


class Session:
    def __init__(self):
        self.demarres = []

    def demarrer(self, titre, rect, zone, cadres, image, cible=None, relire=None):
        self.demarres.append((rect, zone, cible))
        return True

    def lancer_surveillance(self):
        pass

    def actif(self):
        return False


def _doubles(monkeypatch, ecrans=TROIS, titres=()):
    vus, session = {}, Session()
    monkeypatch.setattr(E, "_ecrans", lambda: ecrans)
    monkeypatch.setattr(E, "_observateur", lambda: None)
    monkeypatch.setattr(E, "_ouvertes", lambda: [])
    monkeypatch.setattr(E, "_titres_sur", lambda rect: list(titres))
    monkeypatch.setattr(E, "_mettre_devant", lambda ecran=None: vus.setdefault("devant", ecran))
    monkeypatch.setattr(E, "_fenetre_active", lambda: pytest.fail("écran nommé : la fenêtre active ne compte pas"))
    monkeypatch.setattr(E, "_capturer", lambda rect, jarvis: vus.setdefault("capture", rect))
    monkeypatch.setattr(E, "_zone", lambda rect, jarvis: rect)
    monkeypatch.setattr(S, "session", lambda: session)

    async def faux(prompt, image, rapide=False):
        vus["prompt"] = prompt
        return '{"reponse": "Vu.", "cadres": [{"boite": [1, 1, 50, 50], "legende": "x", "type": "info", "garder": "discussion"}]}'

    monkeypatch.setattr(E, "_interroger", faux)
    return vus, session


def test_capture_l_ecran_demande_et_y_pose_les_cadres(monkeypatch):
    vus, s = _doubles(monkeypatch)
    assert asyncio.run(R.resoudre_ecran("regarde mon écran de gauche")) == "Vu."
    assert vus["capture"] == G and vus["devant"] == G
    rect, zone, cible = s.demarres[0]
    assert rect == zone == G and cible.observer() == (G, "", False) and cible.capturer(G, False) is None


def test_ecran_absent_ne_capture_rien(monkeypatch):
    vus, _ = _doubles(monkeypatch, ecrans=DEUX)
    rep = asyncio.run(R.resoudre_ecran("regarde mon écran 3"))
    assert "2" in rep and "capture" not in vus and "prompt" not in vus


def test_ecran_avec_fenetre_sensible_jamais_envoye(monkeypatch):
    vus, _ = _doubles(monkeypatch, titres=["Bloc-notes", "KeePass - base.kdbx"])
    assert "sensible" in asyncio.run(R.resoudre_ecran("regarde mon écran de droite"))
    assert "capture" not in vus
