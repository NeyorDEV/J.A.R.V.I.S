"""Les cadres suivent ce qu'ils entourent (défilement), se cachent quand il n'est plus visible et reviennent avec lui."""
import pytest

pytest.importorskip("PIL")

import asyncio
import random

from PIL import Image, ImageDraw

from core import console_ui
from ecran_faux import FauxOverlay
from module import ecran_annote as A
from module import ecran_suivi
from module.ecran_session import SessionCadres

BOITE = (0.48, 0.1, 0.62, 0.55)   # entoure les lignes dessinées autour de y = 300..360


def _page(decalage=0, efface=False):
    image = Image.new("L", (800, 600), 0)
    d = ImageDraw.Draw(image)
    alea = random.Random(1)   # « texte » : des mots de largeurs variées, comme une vraie page
    for ligne, y in enumerate(range(20, 900, 22)):
        x = 90
        while x < 440:
            large = alea.randint(8, 40)
            if not (efface and 280 <= y <= 380):
                d.rectangle((x, y + decalage, x + large, y + decalage + 8 + ligne % 3), fill=255)
            x += large + alea.randint(6, 18)
    return image


def test_retrouve_le_contenu_apres_defilement():
    ymin, xmin, ymax, xmax = ecran_suivi.retrouver(_page(), _page(-90), BOITE, BOITE)
    assert abs(ymin - (BOITE[0] - 90 / 600)) < 0.01 and abs(xmin - BOITE[1]) < 0.01
    assert abs((ymax - ymin) - (BOITE[2] - BOITE[0])) < 0.01


def test_contenu_disparu_rend_none():
    assert ecran_suivi.retrouver(_page(), _page(efface=True), BOITE, BOITE) is None


def test_zone_unie_reste_en_place():
    vide = Image.new("L", (800, 600), 0)
    assert ecran_suivi.retrouver(vide, _page(), BOITE, BOITE) == BOITE


def test_la_session_suit_cache_puis_remontre():
    vue = {"image": _page()}
    ov = FauxOverlay()
    s = SessionCadres(ov, lambda: ((0, 0, 800, 600), "t", False), lambda r, j: vue["image"], maintenant=lambda: 1.0)
    s.demarrer("t", (0, 0, 800, 600), (0, 0, 800, 600), [A.Cadre(BOITE, "x", "info", "discussion")], _page())
    y_depart = ov.appels[-1][1][0].y0

    def tour(image):
        vue["image"] = image
        asyncio.run(s.verifier())
        return ov.appels[-1]

    assert len(ov.appels) == 1 and tour(_page()) == ov.appels[0]   # rien ne bouge : rien n'est redessiné
    assert abs(tour(_page(-90))[1][0].y0 - (y_depart - 90)) <= 4
    assert tour(_page(efface=True)) == ("deplacer", [])
    assert abs(tour(_page())[1][0].y0 - y_depart) <= 4
    assert s.actif()


def test_la_console_porte_le_nom_de_jarvis():
    # reconnue par est_fenetre_jarvis, mais distincte du titre exact du HUD (lancement.FindWindowW)
    assert "j.a.r.v.i.s" in console_ui.TITRE_FENETRE.lower() and console_ui.TITRE_FENETRE != "J.A.R.V.I.S"
