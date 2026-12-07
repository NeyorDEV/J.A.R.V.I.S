"""Overlay de l'écran annoté : parties sans tkinter (couleurs, placement des légendes). Le dessin réel est vérifié par scratch/outils_test/banc_overlay_ecran.py."""
from module import ecran_overlay as O

T = O.Trace


def test_couleur_par_type():
    assert O.couleur("info") == "#00e5ff"
    assert O.couleur("attention") == "#ffb020"
    assert O.couleur("erreur") == "#ff4060"
    assert O.couleur("inconnu") == "#00e5ff"


def test_legende_au_dessus_par_defaut():
    assert O.place_legende(T(100, 200, 300, 260, "x", "info"), (80, 20), (1920, 1080)) == (100, 176)


def test_legende_en_dessous_si_pas_de_place_en_haut():
    assert O.place_legende(T(100, 10, 300, 60, "x", "info"), (80, 20), (1920, 1080)) == (100, 64)


def test_legende_dans_le_cadre_si_ni_haut_ni_bas():
    assert O.place_legende(T(0, 10, 300, 1075, "x", "info"), (80, 20), (1920, 1080)) == (0, 14)


def test_legende_ne_sort_pas_de_l_ecran_a_droite():
    x, _ = O.place_legende(T(1900, 200, 1919, 260, "x", "info"), (80, 20), (1920, 1080))
    assert x == 1840


def test_afficher_sans_traces_n_ouvre_rien():
    class Faux(O.Overlay):
        def _ouvrir(self):
            raise AssertionError("ne doit pas ouvrir")
    assert Faux().afficher([]) is True


def test_overlay_indisponible_rend_false():
    class Faux(O.Overlay):
        def _ouvrir(self):
            return False
    o = Faux()
    assert o.afficher([T(1, 1, 50, 50, "x", "info")]) is False
    assert o.actif() is False
    o.effacer()   # sans effet, sans erreur
