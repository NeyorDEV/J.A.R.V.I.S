"""Écran annoté, session de cadres (module/ecran_session.py) : affichage, expirations, effacement. Faux overlay, fausse fenêtre, faux temps."""
import pytest

pytest.importorskip("PIL")

import asyncio

from PIL import Image

from ecran_faux import FauxOverlay
from module import ecran_annote as A
from module import ecran_session as S

ZONE = (100, 50, 1100, 650)
RECT = (100, 50, 1100, 650)


def _cadre(garder="discussion", boite=(0.0, 0.0, 0.5, 0.5)):
    return A.Cadre(boite, "x", "erreur", garder)


class Monde:
    """Fenêtre active, miniature courante et horloge réglables."""
    def __init__(self):
        self.titre, self.rect, self.couleur, self.t = "Terminal", RECT, "black", 0.0

    def fenetre(self):
        return self.rect, self.titre, False

    def miniature(self, rect, est_jarvis):
        return Image.new("RGB", (200, 100), self.couleur)

    def session(self, overlay=None):
        return S.SessionCadres(overlay or FauxOverlay(), self.fenetre, self.miniature, lambda: self.t)


def _demarrer(m, cadres=None, overlay=None):
    s = m.session(overlay)
    ok = s.demarrer("Terminal", RECT, ZONE, cadres or [_cadre()], Image.new("RGB", (200, 100), "black"))
    return s, ok


def test_demarrer_affiche_les_cadres_convertis_en_pixels_ecran():
    m, ov = Monde(), FauxOverlay()
    s, ok = _demarrer(m, [_cadre(boite=(0.0, 0.0, 1.0, 1.0))], ov)
    assert ok and s.actif()
    traces = ov.appels[0][1]
    assert (traces[0].x0, traces[0].y0, traces[0].x1, traces[0].y1) == (100, 50, 1100, 650)
    assert traces[0].type == "erreur"


def test_overlay_indisponible_rend_false_et_ne_garde_rien():
    s, ok = _demarrer(Monde(), overlay=FauxOverlay(ouvre=False))
    assert not ok and not s.actif()


def test_titre_change_efface():
    m, ov = Monde(), FauxOverlay()
    s, _ = _demarrer(m, overlay=ov)
    m.titre = "Navigateur"
    asyncio.run(s.verifier())
    assert not s.actif() and ov.appels[-1] == ("effacer",)


def test_fenetre_deplacee_les_cadres_suivent():
    m, ov = Monde(), FauxOverlay()
    s = S.SessionCadres(ov, m.fenetre, m.miniature, lambda: m.t, zone_de=lambda rect, jarvis: rect)
    s.demarrer("Terminal", RECT, ZONE, [_cadre(boite=(0.0, 0.0, 1.0, 1.0))], m.miniature(RECT, False))
    m.rect = (500, 300, 1500, 900)
    asyncio.run(s.verifier())
    assert s.actif()
    ordre, traces = ov.appels[-1]
    assert ordre == "deplacer" and (traces[0].x0, traces[0].y0, traces[0].x1, traces[0].y1) == (500, 300, 1500, 900)


def test_rien_ne_change_garde_les_cadres():
    m = Monde()
    s, _ = _demarrer(m)
    m.t = 30
    asyncio.run(s.verifier())
    assert s.actif()


def test_cadre_court_retire_apres_30s_les_autres_restent():
    m, ov = Monde(), FauxOverlay()
    s, _ = _demarrer(m, [_cadre("court"), _cadre("discussion", (0.5, 0.5, 1, 1))], ov)
    m.t = 31
    asyncio.run(s.verifier())
    assert s.actif()
    dernier = ov.appels[-1]
    assert dernier[0] == "deplacer" and len(dernier[1]) == 1


def test_tout_efface_apres_90s():
    m = Monde()
    s, _ = _demarrer(m)
    m.t = 91
    asyncio.run(s.verifier())
    assert not s.actif()


def test_nouvelle_demande_remplace_les_cadres():
    m, ov = Monde(), FauxOverlay()
    s, _ = _demarrer(m, overlay=ov)
    assert s.demarrer("Terminal", RECT, ZONE, [_cadre(boite=(0.5, 0.5, 1, 1))], Image.new("RGB", (200, 100), "black"))
    assert s.actif() and ov.appels[-1][0] == "afficher"


def test_effacer_sans_cadres_ne_plante_pas():
    s = Monde().session()
    s.effacer()
    asyncio.run(s.verifier())
    assert not s.actif()


def test_erreur_pendant_la_verification_efface_par_prudence():
    m = Monde()
    s, _ = _demarrer(m)
    m.fenetre = lambda: (_ for _ in ()).throw(OSError("fenêtre disparue"))
    s._fenetre_active = m.fenetre
    asyncio.run(s.verifier())
    assert not s.actif()


def test_commande_locale_efface_si_actif_et_sans_session_ne_plante_pas(monkeypatch):
    monkeypatch.setattr(S, "_session", None)
    S.commande_locale()   # aucune session : sans effet
    m = Monde()
    s, _ = _demarrer(m)
    monkeypatch.setattr(S, "_session", s)
    S.commande_locale()
    assert not s.actif()
