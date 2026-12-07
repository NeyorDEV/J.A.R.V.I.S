"""Écran annoté, logique pure (module/ecran_annote.py) : lecture de la réponse de Gemini, conversion en pixels, règles de disparition."""
import json

import pytest

from module import ecran_annote as A

C = A.Cadre


def _rep(cadres, reponse="Voilà."):
    return json.dumps({"reponse": reponse, "cadres": cadres})


def _cadre(boite=(100, 200, 300, 400), **kw):
    return {"boite": list(boite), "legende": "x", "type": "info", "garder": "discussion", **kw}


def test_lire_json_propre():
    rep, cadres = A.lire_reponse(_rep([_cadre(legende="Erreur ici", type="erreur", garder="discussion")], "Une erreur."))
    assert rep == "Une erreur."
    assert cadres == [C(boite=(0.1, 0.2, 0.3, 0.4), legende="Erreur ici", type="erreur", garder="discussion")]


def test_lire_json_dans_bloc_markdown_avec_texte_autour():
    texte = "Bien sûr :\n```json\n" + _rep([_cadre()], "Ok.") + "\n```\nVoilà."
    rep, cadres = A.lire_reponse(texte)
    assert rep == "Ok." and len(cadres) == 1


def test_lire_sans_json_garde_la_parole():
    assert A.lire_reponse("Voilà ce que je vois.") == ("Voilà ce que je vois.", [])
    assert A.lire_reponse("") == ("", [])
    assert A.lire_reponse("{pas du json") == ("{pas du json", [])


def test_boite_inversee_ou_hors_bornes_ecartee():
    rep, cadres = A.lire_reponse(_rep([_cadre((900, 100, 100, 200)), _cadre((0, 0, 2000, 5)), _cadre((-5, 0, 10, 10)), _cadre((1, 2, 3)), _cadre(("a", 1, 2, 3)), _cadre((10, 10, 20, 20))]))
    assert [c.boite for c in cadres] == [(0.01, 0.01, 0.02, 0.02)]


def test_au_plus_10_cadres():
    _, cadres = A.lire_reponse(_rep([_cadre((i, i, i + 5, i + 5)) for i in range(20)]))
    assert len(cadres) == 10


def test_legende_coupee_a_60_et_type_inconnu_devient_info():
    _, cadres = A.lire_reponse(_rep([_cadre(legende="z" * 100, type="bizarre")]))
    assert len(cadres[0].legende) <= 60 and cadres[0].type == "info"


def test_garder_inconnu_devient_court():
    _, cadres = A.lire_reponse(_rep([_cadre(garder="longtemps")]))
    assert cadres[0].garder == "court"


def test_cadres_pas_une_liste_ou_reponse_absente():
    assert A.lire_reponse(json.dumps({"reponse": "Ok.", "cadres": "non"})) == ("Ok.", [])
    assert A.lire_reponse(json.dumps({"cadres": []}))[0] == ""


def test_vers_ecran_zone_decalee():
    zone = (100, 50, 1100, 650)
    assert A.vers_ecran(C((0, 0, 1, 1), "", "info", "court"), zone) == (100, 50, 1100, 650)
    assert A.vers_ecran(C((0.5, 0.5, 1, 1), "", "info", "court"), zone) == (600, 350, 1100, 650)


def _etat(cadres, debut=0.0, titre="t", rect=(0, 0, 10, 10)):
    return A.EtatCadres(debut=debut, titre=titre, rect=rect, cadres=cadres)


def test_court_expire_a_30s_discussion_reste():
    court, longue = C((0, 0, 1, 1), "a", "info", "court"), C((0, 0, 1, 1), "b", "erreur", "discussion")
    e = _etat([court, longue])
    assert A.cadres_visibles(e, 29.9) == [court, longue]
    assert A.cadres_visibles(e, 30.1) == [longue]


def test_disparait_si_le_titre_change():
    e = _etat([C((0, 0, 1, 1), "", "info", "discussion")])
    assert not A.doit_disparaitre(e, 1, "t")
    assert A.doit_disparaitre(e, 1, "autre")


def test_disparait_apres_90s_et_quand_tout_est_court_et_expire():
    e = _etat([C((0, 0, 1, 1), "", "info", "discussion")])
    assert not A.doit_disparaitre(e, 89, "t")
    assert A.doit_disparaitre(e, 91, "t")
    assert A.doit_disparaitre(_etat([C((0, 0, 1, 1), "", "info", "court")]), 31, "t")


@pytest.mark.parametrize("phrase,attendu", [("c'est bon", True), ("efface les cadres", True), ("enleve les cadres", True), ("merci", True), ("ca va ?", False),
                                            ("montre la meteo", False), ("c'est bon pour la meteo demain", False)])
def test_est_effacer(phrase, attendu):
    assert A.est_effacer(phrase) is attendu


def test_prompt_contient_la_consigne_et_le_format():
    p = A.prompt_annoter("regarde mon écran, l'erreur en bas")
    assert "l'erreur en bas" in p and "ymin" in p and "0-1000" in p and "10" in p
