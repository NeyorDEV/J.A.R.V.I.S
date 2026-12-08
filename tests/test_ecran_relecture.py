"""Défilement : quand la page s'arrête sur du contenu nouveau, elle est relue et des cadres s'ajoutent (5 fois au plus)."""
import pytest

pytest.importorskip("cv2")

import asyncio

from ecran_faux import FauxOverlay
from module import ecran_annote as A
from module import ecran_suivi
from module.ecran_session import SessionCadres
from test_ecran_defilement import BOITE, _page

NOUVEAU = A.Cadre((0.55, 0.1, 0.70, 0.55), "neuf", "info", "court")


def test_part_nouvelle():
    assert ecran_suivi.part_nouvelle([_page()], _page()) == 0
    assert ecran_suivi.part_nouvelle([_page()], _page(-90)) < ecran_suivi.NOUVEAU
    assert ecran_suivi.part_nouvelle([_page()], _page(-400)) >= ecran_suivi.NOUVEAU
    assert ecran_suivi.part_nouvelle([_page(), _page(-400)], _page()) == 0   # déjà vu


def _scenario(images, devant=True, reponse=(NOUVEAU,)):
    """Un tour de surveillance par image ; rend (overlay, images relues, session)."""
    relues, vue = [], {"image": _page(), "t": 1.0}

    class Cible:
        def observer(self):
            return (0, 0, 800, 600), "t", False

        def capturer(self, rect, est_jarvis):
            return vue["image"]

        def visible(self, x, y):
            return devant

    async def relire(image):
        relues.append(image)
        return list(reponse)

    ov = FauxOverlay()
    s = SessionCadres(ov, lambda: None, lambda r, j: None, maintenant=lambda: vue["t"])

    async def derouler():
        s.demarrer("t", (0, 0, 800, 600), (0, 0, 800, 600), [A.Cadre(BOITE, "x", "info", "discussion")], _page(), cible=Cible(), relire=relire)
        for image in images:
            vue["image"], vue["t"] = image, vue["t"] + 0.4
            await s.verifier()
            await asyncio.sleep(0)   # laisse la relecture se faire

    asyncio.run(derouler())
    return ov, relues, s


def test_page_arretee_sur_du_nouveau_relue_une_fois_et_cadre_ajoute():
    ov, relues, _ = _scenario([_page(-400)] * 8)
    assert len(relues) == 1
    assert [t.legende for t in ov.appels[-1][1]] == ["neuf"]   # « x » est sorti de la vue


def test_pas_de_relecture_pendant_le_defilement_ni_pour_un_petit_decalage():
    assert _scenario([_page(-d) for d in (100, 200, 300, 400, 500)])[1] == []
    assert _scenario([_page(-90)] * 8)[1] == []


def test_pas_de_relecture_si_recouverte():
    assert _scenario([_page(-400)] * 8, devant=False)[1] == []


def test_cinq_relectures_au_plus():
    pages = [_page(-400), _page(efface=True).rotate(180), _page().transpose(0), _page().rotate(180), _page(-400).transpose(0), _page(-400).rotate(180), _page(-700).transpose(0)]
    relues = _scenario([p for page in pages for p in [page] * 4], reponse=())[1]
    assert len(relues) == 5


def test_un_cadre_deja_affiche_n_est_pas_double():
    meme = A.Cadre(BOITE, "encore x", "info", "discussion")
    ov, relues, s = _scenario([_page(-400)] * 8, reponse=(NOUVEAU, NOUVEAU, meme))
    assert len(ov.appels[-1][1]) == 2   # « neuf » une fois ; « encore x » est à une autre place que « x », sorti de la vue
