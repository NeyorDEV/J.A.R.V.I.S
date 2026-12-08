"""Suivi d'une fenêtre : capturée seule (sans nos cadres), cadre caché quand une autre fenêtre la recouvre. Écran entier : cadres fixes."""
import pytest

pytest.importorskip("cv2")

import asyncio

from ecran_faux import FauxOverlay
from module import ecran_annote as A
from module.ecran_session import SessionCadres
from test_ecran_defilement import BOITE, _page


class Cible:
    def __init__(self):
        self.image, self.devant = _page(), True

    def observer(self):
        return (0, 0, 800, 600), "t", False

    def capturer(self, rect, est_jarvis):
        return self.image

    def visible(self, x, y):
        return self.devant


def _session(cible):
    ov = FauxOverlay()
    s = SessionCadres(ov, lambda: None, lambda r, j: None, maintenant=lambda: 1.0)
    s.demarrer("t" if cible.observer()[1] else "", (0, 0, 800, 600), (0, 0, 800, 600), [A.Cadre(BOITE, "x", "info", "discussion")], _page(), cible=cible)

    def tours(n=3):
        for _ in range(n):
            asyncio.run(s.verifier())
        return ov.appels

    return tours


def test_immobile_puis_defilement_un_seul_deplacement():
    cible = Cible()
    tours = _session(cible)
    assert len(tours()) == 1
    cible.image = _page(-90)
    assert len(tours()) == 2 and len(tours()) == 2


def test_recouvert_cache_puis_de_retour():
    cible = Cible()
    tours = _session(cible)
    cible.devant = False
    assert tours()[-1] == ("deplacer", [])
    cible.devant = True
    assert len(tours()[-1][1]) == 1


def test_ecran_entier_cadres_fixes():
    from module.ecran_contexte import EcranFixe
    assert len(_session(EcranFixe((0, 0, 800, 600)))()) == 1
